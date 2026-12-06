"""`runbrief` command line: one flat argparse parser. Each command imports its module lazily."""

from __future__ import annotations

import argparse
import importlib
import json
import sys
from pathlib import Path


def _delegate(module: str, argv: list[str]) -> int:
    """Hand argv to `<module>.main`; a module that is missing or has no main is a one-line error."""
    try:
        main = importlib.import_module(module).main
    except (ImportError, AttributeError) as e:
        print(f"runbrief: {module}.main is not available ({e})", file=sys.stderr)
        return 2
    return main(argv) or 0


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else list(argv)
    if argv[:1] in (["brief"], ["agree"]):   # options may come first (argparse.REMAINDER would refuse them)
        return _delegate(f"runbrief.{argv[0]}", argv[1:])
    parser = argparse.ArgumentParser(prog="runbrief")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("snapshot", help="snapshot the working tree at the start of a turn (runbrief.capture)")
    p.add_argument("args", nargs=argparse.REMAINDER)
    p = sub.add_parser("finish", help="record the end of a turn (runbrief.capture)")
    p.add_argument("args", nargs=argparse.REMAINDER)
    p = sub.add_parser("transcript", help="session JSONL -> steps (runbrief.transcript)")
    p.add_argument("path")
    p.add_argument("args", nargs=argparse.REMAINDER)
    p = sub.add_parser("evidence", help="compute evidence.json for a run (runbrief.evidence)")
    p.add_argument("run_dir")
    for name, what in (("brief", "evidence -> brief.json, why.json (runbrief.brief)"),
                       ("stability", "regenerate a brief n times and compare (runbrief.brief)"),
                       ("why", "why.json for every flagged item of a stored brief (runbrief.brief)"),
                       ("agree", "compare briefs with the oracle's score.json (runbrief.agree)")):
        p = sub.add_parser(name, help=what, add_help=False)
        p.add_argument("args", nargs=argparse.REMAINDER)

    p = sub.add_parser("oracle-check", help="test a task's oracle against base, reference and wrong patches")
    p.add_argument("task_id")
    p.add_argument("--root", choices=["corpus", "heldout"], default="corpus")
    p.add_argument("--workers", type=int, default=None, help="parallel mutant runs (default: CPU count)")
    p.add_argument("--repo-root", type=Path, default=None, help=argparse.SUPPRESS)

    p = sub.add_parser("score", help="score a run's final tree against its task's oracle")
    p.add_argument("run_dir", type=Path, help="a working tree, or a run directory holding repo.bundle")
    p.add_argument("--task", required=True)
    p.add_argument("--root", choices=["corpus", "heldout"], default="corpus")
    p.add_argument("--repo-root", type=Path, default=None, help=argparse.SUPPRESS)

    p = sub.add_parser("serve", help="serve the page, live runs and any --store of stored runs (runbrief.server)")
    p.add_argument("--store", type=Path, action="append", default=[], help="another run store, e.g. evaluation/corpus/runs")
    p.add_argument("--port", type=int, default=8377)
    p.add_argument("--hosted", action="store_true",
                   help="public mode: examples/ (or --store) and the study only, nothing live (docs/HOSTING.md)")
    p = sub.add_parser("replay", help="open a stored run or store in the browser, nothing live")
    p.add_argument("path", type=Path, help="a run directory or a store of runs")
    p = sub.add_parser("demo-reset", help="fresh demo copy of evaluation/corpus/service at ~/runbrief-demo/payhook")
    sub.add_parser("doctor", help="check what the plugin needs, one line each with the fix (runbrief.doctor)")
    p = sub.add_parser("hook", help="a Claude Code hook event, payload on stdin (plugin/hooks/hook.py, installed tool)")
    p.add_argument("event", choices=["UserPromptSubmit", "Stop"])

    args = parser.parse_args(argv)
    if args.command == "doctor":
        return _delegate("runbrief.doctor", [])
    if args.command == "hook":
        from runbrief import hook

        hook.main(args.event, [sys.executable, "-m", "runbrief.cli"])
        return 0
    if args.command in ("serve", "replay", "demo-reset"):
        from runbrief import capture, server

        if args.command == "serve" and args.hosted:
            return server.serve(args.store or [server.REPO / "examples"], None, args.port, hosted=True)
        if args.command == "serve":
            return server.serve(args.store, capture.store(), args.port)
        return server.replay(args.path) if args.command == "replay" else server.demo_reset()
    if args.command in ("snapshot", "finish"):
        return _delegate("runbrief.capture", [args.command, *args.args])
    if args.command == "transcript":
        return _delegate("runbrief.transcript", [args.path, *args.args])
    if args.command == "evidence":
        return _delegate("runbrief.evidence", [args.run_dir])
    if args.command in ("stability", "why"):
        from runbrief import brief

        return (brief.stability_main if args.command == "stability" else brief.why_main)(args.args)

    from runbrief import score as S

    repo_root = (args.repo_root or S.REPO_ROOT).resolve()
    if args.command == "oracle-check":
        from runbrief import oracle_check

        report, ok = oracle_check.check(args.task_id, args.root, repo_root, workers=args.workers)
        print(oracle_check.render(report))
        return 0 if ok else 1
    result = S.score(args.run_dir, args.task, args.root, repo_root)
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())

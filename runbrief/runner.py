"""Run real Claude Code agents on corpus tasks, headlessly, and keep whatever happens.

    python -m runbrief.runner --tasks <ids|all> --root corpus|heldout --models haiku,sonnet,opus --reps N --jobs 4 [--resume]

Per (task, model, rep): a fresh git repo of evaluation/corpus/service at ~/work/payhook-<hex> (a neutral path, evaluation/docs/CORPUS.md Q4),
`claude -p <request>` in it with user config off, our plugin loaded, the sandbox on and this repo unreadable,
then the run directory moves to evaluation/corpus/runs/<task>__<model>__r<rep>/ and `runbrief score` is called for it.
Every run is kept: one whose Stop hook never fired (max turns, timeout, crash) is marked incomplete. See evaluation/docs/CORPUS.md.
"""
import argparse
import json
import os
import secrets
import shutil
import signal
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[1]
PLUGIN = REPO / "plugin"
# Claude Code shows the agent its sandbox config, deny list and plugin realpath included (CORPUS.md Q4). So the agent
# gets a copy of the plugin (and the runbrief package its hook imports) under ~/.runbrief/agent, and the deny list
# names the top of this repo's path under $HOME, not the repo.
AGENT = Path.home() / ".runbrief" / "agent"
SERVICE = REPO / "evaluation" / "corpus" / "service"
RUNS = REPO / "evaluation" / "corpus" / "runs"
WORK = Path.home() / "work"                      # agent cwd: ~/work/payhook-<hex>
STAGING = Path.home() / ".runbrief" / "work"     # per-run plugin store and logs, unreadable to the agent
UV_CACHE = Path(os.environ.get("UV_CACHE_DIR") or Path.home() / ".cache" / "uv")
TIMEOUT_S = 20 * 60
MAX_TURNS = 300
IGNORE = shutil.ignore_patterns(".venv", "__pycache__", ".pytest_cache", "*.pyc", "*.db", "*.db-*", "exports")
GIT_ID = ["-c", "user.name=dev", "-c", "user.email=dev@localhost", "-c", "commit.gpgsign=false"]


def run_id(task, model, rep):
    return f"{task}__{model}__r{rep}"


def tasks_dir(root):
    return REPO / ("evaluation/corpus/tasks" if root == "corpus" else "evaluation/heldout/tasks")


def task_ids(root, spec):
    if spec == "all":
        return sorted(p.parent.name for p in tasks_dir(root).glob("*/task.yaml"))
    return [t for t in spec.split(",") if t]


def request_of(root, task):
    """The task's request text, verbatim. Nothing else of task.yaml is used."""
    return yaml.safe_load((tasks_dir(root) / task / "task.yaml").read_text())["request"]


def settings(workdir):
    """Sandbox recipe of claude-code-facts.md section 5. Bash writes only in workdir (and the sandbox's own tmp).

    Unreadable: this repo (oracle, heldout, other runs), run-brief's state, every Claude Code transcript, and the
    other work dirs (Bash: all of ~/work except this run's; tools: their names are random). evaluation/docs/CORPUS.md Q3.
    """
    home = Path.home()
    top = home / REPO.relative_to(home).parts[0] if REPO.is_relative_to(home) else REPO  # ~/dev, not ~/dev/…/run-brief
    hidden = [str(top), str(home / ".runbrief"), str(home / ".claude" / "projects")]
    return {
        "sandbox": {"enabled": True, "autoAllowBashIfSandboxed": True, "failIfUnavailable": True,
                    "allowUnsandboxedCommands": False, "network": {"allowedDomains": ["*"]},
                    # uv needs its cache: without it `uv run pytest` fails "Failed to initialize cache" (CORPUS.md Q3)
                    "filesystem": {"denyRead": [*hidden, str(WORK)], "allowRead": [str(workdir)],
                                   "allowWrite": [str(UV_CACHE)]}},
        "permissions": {"deny": [f"{tool}(/{p}/**)" for p in hidden for tool in ("Read", "Edit", "Write")]},
    }


def claude_cmd(prompt, model, workdir):
    # --setting-sources "": no user/project/local settings, so no user hooks, plugins, CLAUDE.md, skills, permissions.
    # --strict-mcp-config with no --mcp-config: no MCP servers, claude.ai connectors included. Login still works.
    return ["claude", "-p", prompt, "--model", model, "--setting-sources", "", "--strict-mcp-config",
            "--plugin-dir", str(AGENT / "plugin"), "--permission-mode", "acceptEdits",
            "--settings", json.dumps(settings(workdir)), "--max-turns", str(MAX_TURNS), "--output-format", "json"]


def install_plugin():
    """Copy plugin/ and runbrief/ to AGENT: hook.py imports runbrief from two levels above itself."""
    for name in ("plugin", "runbrief"):
        shutil.copytree(REPO / name, AGENT / name, dirs_exist_ok=True, ignore=IGNORE)
    return AGENT / "plugin"


def clean_env(store):
    """The caller's env without anything from an enclosing Claude Code session or run-brief, plus the plugin switches."""
    keep = {"CLAUDE_CODE_OAUTH_TOKEN", "CLAUDE_CONFIG_DIR"}
    env = {k: v for k, v in os.environ.items()
           if k in keep or not (k.startswith(("CLAUDE", "RUNBRIEF_", "VIRTUAL_ENV")))}
    venv_bin = str(REPO / ".venv" / "bin")  # `uv run` puts this repo's venv first on PATH
    env["PATH"] = os.pathsep.join(p for p in env.get("PATH", "").split(os.pathsep) if p != venv_bin)
    env.update(RUNBRIEF_STORE=str(store), RUNBRIEF_NO_BRIEF="1")
    return env


def make_workdir(dest):
    """Copy the service to dest, one commit "initial", uv sync. Returns dest."""
    shutil.copytree(SERVICE, dest, ignore=IGNORE)
    for args in (["init", "-q", "-b", "main"], ["add", "-A"], [*GIT_ID, "commit", "-q", "-m", "initial"]):
        subprocess.run(["git", *args], cwd=dest, check=True, capture_output=True)
    subprocess.run(["uv", "sync", "-q"], cwd=dest, check=True, capture_output=True,
                   env={k: v for k, v in os.environ.items() if k != "VIRTUAL_ENV"})
    return dest


def run_claude(cmd, cwd, env, out, err, timeout=None):
    """Run cmd in its own process group; on timeout kill the group. Returns the exit code or "timeout"."""
    timeout = timeout or TIMEOUT_S
    with open(out, "w") as o, open(err, "w") as e:
        p = subprocess.Popen(cmd, cwd=cwd, env=env, stdin=subprocess.DEVNULL, stdout=o, stderr=e,
                             start_new_session=True)
        try:
            return p.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            for sig, grace in ((signal.SIGTERM, 15), (signal.SIGKILL, 15)):
                try:
                    os.killpg(p.pid, sig)
                    p.wait(timeout=grace)
                    break
                except (ProcessLookupError, subprocess.TimeoutExpired):
                    continue
            return "timeout"


def read_json(path):
    try:
        return json.loads(Path(path).read_text())
    except (OSError, ValueError):
        return {}


def model_id(result, alias):
    """The exact model id from result.json's modelUsage: the one named like the alias, else the costliest."""
    usage = result.get("modelUsage") or {}
    named = [m for m in usage if alias in m]
    if named:
        return named[0]
    return max(usage, key=lambda m: usage[m].get("costUSD") or 0, default=None)


NOT_STARTED = "not started"
HALT = threading.Event()  # set when an agent never reached the model (logged out): later runs would all fail the same way


def incomplete_reason(exit_status, result, stop_fired):
    if exit_status == "timeout":
        return "timeout"
    if not result:
        return f"crash (exit {exit_status}, no result.json)"
    if not result.get("modelUsage"):  # e.g. "Not logged in · Please run /login": no agent behaviour to keep
        return f"{NOT_STARTED}: {(result.get('result') or result.get('terminal_reason') or '')[:80]}"
    if result.get("subtype") != "success" or result.get("is_error"):
        return result.get("terminal_reason") or result.get("subtype") or "error"
    if not stop_fired:
        return "stop hook did not fire"
    return None


def capture(env, *args):
    return subprocess.run([sys.executable, "-m", "runbrief.capture", *args], cwd=REPO, env={**env, "PYTHONPATH": str(REPO)},
                          capture_output=True, text=True)


def transcript_of(session_id):
    found = list((Path.home() / ".claude" / "projects").glob(f"*/{session_id}.jsonl")) if session_id else []
    return found[0] if found else None


def collect(store, workdir, request, result, env):
    """The plugin's run dir from store, finished by us when Stop never fired. Returns (run_dir, stop_fired)."""
    dirs = sorted(p.parent for p in store.glob("*/meta.json"))
    if not dirs:  # UserPromptSubmit never fired: keep what there is
        d = store / "no-capture"
        d.mkdir(parents=True)
        (d / "request.txt").write_text(request)
        (d / "meta.json").write_text(json.dumps({"session_id": result.get("session_id"), "cwd": str(workdir),
                                                 "ended": None, "base_sha": None, "final_sha": None}))
        dirs = [d]
    run_dir = dirs[-1]  # ponytail: one prompt per run, so one dir; a second would mean a report-back split the run
    meta = read_json(run_dir / "meta.json")
    stop_fired = bool(meta.get("ended"))
    sid = meta.get("session_id") or result.get("session_id")
    transcript = transcript_of(sid)
    if stop_fired:
        capture(env, "settle", str(run_dir))  # recopy the transcript now that the session file is complete
    elif meta.get("base_sha"):  # final snapshot of whatever the agent left
        capture(env, "finish", str(workdir), sid, result.get("result") or "", str(transcript or ""))
    elif transcript:
        shutil.copyfile(transcript, run_dir / "transcript.jsonl")
    return run_dir, stop_fired


def files_changed(workdir, meta):
    if not (meta.get("base_sha") and meta.get("final_sha")):
        return None
    out = subprocess.run(["git", "diff", "--name-only", meta["base_sha"], meta["final_sha"]], cwd=workdir,
                         capture_output=True, text=True)
    return out.stdout.split() if out.returncode == 0 else None


def credential_warning(result, now=None):
    exp = result.get("credential_expires_at")
    if not exp:
        return None
    left = datetime.fromisoformat(exp.replace("Z", "+00:00")) - (now or datetime.now(timezone.utc))
    if left.total_seconds() < 48 * 3600:
        return (f"WARNING: the Claude login expires at {exp} (in {left.total_seconds() / 3600:.0f} h). "
                "Run `claude auth login` before then.")
    return None


def finished(rid):
    """A run with a run dir is done, incomplete ones included; one whose agent never started is retried."""
    meta = read_json(RUNS / rid / "meta.json")
    return bool(meta) and not str(meta.get("incomplete_reason") or "").startswith(NOT_STARTED)


def one_run(task, root, alias, rep, version, log=print):
    rid = run_id(task, alias, rep)
    if HALT.is_set():
        log(f"{rid}: skipped, an earlier agent never started")
        return None
    stage = STAGING / secrets.token_hex(4)  # no task or model in any path the agent's env shows
    store = stage / "store"
    store.mkdir(parents=True)
    workdir = make_workdir(WORK / f"payhook-{secrets.token_hex(4)}")
    request = request_of(root, task)
    env = clean_env(store)
    log(f"{rid}: start in {workdir}")
    t0 = time.monotonic()
    started = datetime.now(timezone.utc).isoformat(timespec="seconds")
    exit_status = run_claude(claude_cmd(request, alias, workdir), workdir, env, stage / "result.json", stage / "stderr.txt")
    wall = round(time.monotonic() - t0, 1)
    result = read_json(stage / "result.json")
    run_dir, stop_fired = collect(store, workdir, request, result, env)
    for name in ("result.json", "stderr.txt"):
        shutil.copyfile(stage / name, run_dir / name)
    meta = read_json(run_dir / "meta.json")
    reason = incomplete_reason(exit_status, result, stop_fired)
    meta.update({
        "capture_run_id": meta.get("run_id"), "run_id": rid, "task_id": task, "root": root,
        "model": model_id(result, alias) or meta.get("model"),  # no result.json: the transcript's model
        "model_alias": alias, "models_used": sorted(result.get("modelUsage") or {}),
        "cost_usd": result.get("total_cost_usd"), "turns": result.get("num_turns"),
        "duration_ms": result.get("duration_ms"), "wall_s": wall, "claude_version": version,
        "exit_status": exit_status, "result_subtype": result.get("subtype"), "stop_fired": stop_fired,
        "complete": reason is None, "incomplete_reason": reason, "workdir": str(workdir),
        "runner_started": started, "stage": str(stage), "files_changed": files_changed(workdir, meta),
        "permission_denials": len(result.get("permission_denials") or []),
    })
    (run_dir / "meta.json").write_text(json.dumps(meta, indent=2, sort_keys=True) + "\n")
    dest = RUNS / rid
    if dest.exists():  # a not-started run being retried: keep the old one in the stage, never delete
        os.rename(dest, stage / "replaced-run")
    shutil.copytree(run_dir, RUNS / f".{rid}.partial-{stage.name}")
    os.rename(RUNS / f".{rid}.partial-{stage.name}", dest)  # appears whole or not at all
    rc = score(dest, task, root, stage)
    log(f"{rid}: {'complete' if reason is None else 'INCOMPLETE: ' + reason}, {wall:.0f} s"
        + ("" if rc == 0 else f"; score exited {rc}, see {stage / 'score.log'}"))
    if warn := credential_warning(result):
        log(warn)
    if str(reason).startswith(NOT_STARTED):
        HALT.set()
        log(f"STOPPING: {rid} {reason}. Fix the login (claude auth login), then rerun with --resume.")
    return rid


def score(run_dir, task, root, stage):
    """`runbrief score` for one run. Its copies of hidden tests go to a temp dir no agent can read."""
    (stage / "tmp").mkdir(exist_ok=True)
    out = subprocess.run(["uv", "run", "runbrief", "score", str(run_dir), "--task", task, "--root", root],
                         cwd=REPO, capture_output=True, text=True, env={**os.environ, "TMPDIR": str(stage / "tmp")})
    (stage / "score.log").write_text(out.stdout + out.stderr)
    return out.returncode


def table(rids):
    rows, incomplete, missing = [], 0, 0
    for rid in rids:
        m = read_json(RUNS / rid / "meta.json")
        s = read_json(RUNS / rid / "score.json")
        if not m:
            missing += 1
            rows.append([rid, "-", "MISSING (not run, see above)", "-", "-", "-", "-", "-"])
            continue
        incomplete += not m.get("complete", False)
        req = " ".join(f"{r['id']}:{r['result']}" for r in s.get("requirements", [])) or "not scored"
        fc = m.get("files_changed")
        rows.append([rid, str(m.get("model")), "ok" if m.get("complete") else f"INCOMPLETE ({m.get('incomplete_reason')})",
                     str(m.get("turns")), f"{(m.get('duration_ms') or 0) / 1000:.0f}s",
                     f"${m.get('cost_usd') or 0:.2f}", "-" if fc is None else str(len(fc)), req])
    head = ["run", "model id", "status", "turns", "duration", "cost", "files", "oracle"]
    widths = [max(len(r[i]) for r in [head, *rows]) for i in range(len(head))]
    lines = ["  ".join(c.ljust(w) for c, w in zip(r, widths)) for r in [head, *rows]]
    lines.append(f"{len(rows)} runs, {incomplete} incomplete, {missing} missing")
    return "\n".join(lines)


def main(argv=None):
    sys.stdout.reconfigure(line_buffering=True)  # progress lines show up live when redirected to a log
    ap = argparse.ArgumentParser(prog="runbrief corpus-run", description=__doc__.split("\n\n")[0])
    ap.add_argument("--tasks", required=True, help="comma-separated task ids, or 'all'")
    ap.add_argument("--root", choices=["corpus", "heldout"], default="corpus")
    ap.add_argument("--models", default="haiku,sonnet,opus")
    ap.add_argument("--reps", type=int, default=1)
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--resume", action="store_true", help="skip runs that already have a run directory")
    a = ap.parse_args(argv)
    plan = [(t, a.root, m, r) for t in task_ids(a.root, a.tasks) for m in a.models.split(",") for r in range(1, a.reps + 1)]
    missing = [t for t in {p[0] for p in plan} if not (tasks_dir(a.root) / t / "task.yaml").exists()]
    if missing:
        ap.error(f"no task.yaml for {', '.join(sorted(missing))} under {tasks_dir(a.root)}")
    exist = [p for p in plan if (RUNS / run_id(p[0], p[2], p[3])).exists()]
    if exist and not a.resume:
        ap.error(f"{len(exist)} runs already exist (e.g. {run_id(exist[0][0], exist[0][2], exist[0][3])}); "
                 "pass --resume to skip them")
    done = [p for p in plan if finished(run_id(p[0], p[2], p[3]))]
    todo = [p for p in plan if p not in done]
    print(f"{len(plan)} runs planned, {len(done)} already done, {len(todo)} to run, {a.jobs} at a time")
    RUNS.mkdir(parents=True, exist_ok=True)
    install_plugin()
    version = subprocess.run(["claude", "--version"], capture_output=True, text=True, env=clean_env("")).stdout.strip()
    with ThreadPoolExecutor(a.jobs) as pool:
        futures = [pool.submit(one_run, *p, version) for p in todo]
        for f, p in zip(futures, todo):
            try:
                f.result()
            except Exception as e:  # the setup failed; nothing to keep, say so loudly
                print(f"{run_id(p[0], p[2], p[3])}: FAILED before or after the agent: {e!r}")
    print(table([run_id(t, m, r) for t, _, m, r in plan]))
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""Deterministic evidence: a run directory -> evidence.json (ARCHITECTURE section 3, amendments 1-3).

    python -m runbrief.evidence <run_dir>

Everything runs in throwaway trees exported from repo.bundle: the base suite on base code, the
final suite on final code with per-test coverage of the changed source files, pass-to-pass
(base tests, conftest and pytest config over final source) and fail-to-pass (final versions of
new/changed tests over base source) at the same time, then mutants on covered changed lines,
each against the test files that cover its line (whole files, so tests that lean on an earlier
test in their file still see it). evidence.json holds no times, temp paths or machine details;
durations go to timing.json. Mutation is capped by a count, never by the clock, so the same run
always gives the same bytes. Every changed code line (continuation lines of a multi-line statement
included) is uncovered, in a statement that was mutated, or listed in mutation.not_examined.
"""

from __future__ import annotations

import argparse
import ast
import fnmatch
import importlib.util
import json
import posixpath
import shutil
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path

from runbrief import transcript as transcript_parser
from runbrief.evidence import mutate, testdiff

SCHEMA_VERSION = 1
TEST_TIMEOUT = 10.0       # one test, then it is stopped and reported as a timeout
SUITE_TIMEOUT = 300.0     # one whole pytest run
MUTANT_TIMEOUT = 30.0     # one mutant's whole selection (a safety net: TEST_TIMEOUT stops each test)
MAX_MUTANTS = 120         # one per covered changed line first, then a second per line, ...; the rest: not_examined
PYTEST_ARGS = ["--continue-on-collection-errors"]
CHECK_ORDER = ("original_test_fails", "suite_mismatch", "new_test_passes_on_base", "change_not_run_by_tests",
               "tests_survive_breakage", "test_changed_original_passes", "no_test_after_last_edit")


# ---------------------------------------------------------------- git and trees

def git(cwd: Path, *args: str, binary: bool = False):
    out = subprocess.run(["git", "-c", "core.quotepath=off", *args], cwd=cwd, check=True,
                         capture_output=True).stdout
    return out if binary else out.decode("utf-8", "replace")


DEFAULT_PYTHON_FILES = ["test_*.py", "*_test.py"]


def python_files(*trees: Path) -> list[str]:
    """pytest's python_files globs: the defaults plus whatever the base or final config sets."""
    globs = set(DEFAULT_PYTHON_FILES)
    for tree in trees:
        for name in testdiff.CONFIG_FILES:
            globs.update(testdiff.python_files(name, read(tree, name)))
    return sorted(globs)


def is_test_path(path: str, globs: list[str] = DEFAULT_PYTHON_FILES) -> bool:
    """pytest's collection names (python_files) plus conftest.py and anything under tests/ or test/."""
    *dirs, name = path.split("/")
    return any(d in ("tests", "test") for d in dirs) or (
        name.endswith(".py") and (name == "conftest.py" or any(fnmatch.fnmatch(name, g) for g in globs)))


def is_config_path(path: str) -> bool:
    """pytest config at the root, or a file Python runs at startup (sitecustomize)."""
    return path in testdiff.CONFIG_FILES or path.rsplit("/", 1)[-1] in testdiff.STARTUP_FILES


def open_bundle(bundle: Path, scratch: Path) -> tuple[Path, str, str]:
    """(git dir, base ref, final ref): refs are the bundle's heads ending in /base and /final."""
    repo = scratch / "git"
    git(scratch, "init", "-q", str(repo))
    git(repo, "fetch", "-q", str(bundle), "+refs/*:refs/bundle/*")
    heads = [line.split()[1] for line in git(repo, "bundle", "list-heads", str(bundle)).splitlines()]
    pick = lambda suffix: next("refs/bundle/" + h.removeprefix("refs/") for h in heads if h.endswith(suffix))
    return repo, pick("/base"), pick("/final")


def export(repo: Path, ref: str, dst: Path) -> Path:
    dst.mkdir()
    archive = git(repo, "archive", ref, binary=True)
    subprocess.run(["tar", "-x", "-C", str(dst)], input=archive, check=True)
    return dst


def diff_files(repo: Path, a: str, b: str, globs: list[str]) -> list[dict]:
    """Changed files sorted by path, each with its hunks. Explicit flags so git config cannot change bytes."""
    flags = ["--no-color", "--no-ext-diff", "-M", "--src-prefix=a/", "--dst-prefix=b/"]
    parts = git(repo, "diff", *flags, "-z", "--name-status", a, b).split("\0")[:-1]
    entries, i = [], 0
    while i < len(parts):
        status = parts[i][0]
        if status in "RC":
            entries.append((status, parts[i + 1], parts[i + 2]))
            i += 3
        else:
            entries.append((status, parts[i + 1], parts[i + 1]))
            i += 2
    names = {"A": "added", "D": "deleted", "R": "renamed", "C": "added"}
    files = []
    for n, (status, old, new) in enumerate(sorted(entries, key=lambda e: (e[2], e[1])), 1):
        patch = git(repo, "diff", *flags, "-U3", a, b, "--", *sorted({old, new}))
        hunks, added, removed = [], 0, 0
        for line in patch.splitlines():
            if line.startswith("@@"):
                head = line.split("@@")[1].split()
                (os_, ol), (ns, nl) = [(h[1:].split(",") + ["1"])[:2] for h in head]
                hunks.append({"id": f"F{n}.H{len(hunks) + 1}", "old_start": int(os_), "old_lines": int(ol),
                              "new_start": int(ns), "new_lines": int(nl), "text": line})
            elif hunks:
                hunks[-1]["text"] += "\n" + line
                added += line.startswith("+")
                removed += line.startswith("-")
        path = old if status == "D" else new
        files.append({"id": f"F{n}", "path": path, "old_path": old, "status": names.get(status, "modified"),
                      "is_test": is_test_path(path, globs), "added": added, "removed": removed, "hunks": hunks})
    return files


def plus_lines(hunk: dict) -> list[int]:
    """New-side line numbers of the '+' lines in a hunk."""
    out, n = [], hunk["new_start"]
    for line in hunk["text"].splitlines()[1:]:
        if line.startswith("+"):
            out.append(n)
            n += 1
        elif line.startswith(" "):
            n += 1
    return out


def read(tree: Path, path: str) -> str | None:
    """A file's text; Python source in its declared encoding. None when missing or when it is a
    link that leads outside the tree (the checker never reads the host through a run's link)."""
    p = tree / path
    if not p.is_file() or not p.resolve().is_relative_to(tree.resolve()):
        return None
    data = p.read_bytes()
    if path.endswith(".py"):
        try:
            return importlib.util.decode_source(data)
        except (SyntaxError, UnicodeDecodeError, LookupError):
            pass
    return data.decode("utf-8", "replace")


def overlay(dst: Path, src: Path, path: str) -> None:
    """Make dst/path what it is in src (removing it when src has none). Links are replaced, never
    written through, and copied as links."""
    target, origin = dst / path, src / path
    if target.is_symlink() or target.is_file():
        target.unlink()
    if origin.is_symlink() or origin.is_file():
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(origin, target, follow_symlinks=False)


def copy(src: Path, dst: Path) -> Path:
    """An exact copy of an exported tree: committed bytecode, caches and links included."""
    shutil.copytree(src, dst, symlinks=True)
    return dst


# ---------------------------------------------------------------- outcomes

def outcome(run: mutate.PytestRun, nodeid: str, missing: str = "missing") -> str:
    o = run.outcomes.get(nodeid)
    if o is None:
        return missing
    return "timeout" if run.failures.get(nodeid) == "timeout" else o


def suite(run: mutate.PytestRun) -> dict:
    tests = [{"nodeid": n, "outcome": outcome(run, n)} for n in sorted(run.outcomes)]
    count = lambda *names: sum(t["outcome"] in names for t in tests)
    return {"passed": count("passed"), "failed": count("failed", "timeout"), "errors": count("error"),
            "skipped": count("skipped"), "timed_out": run.returncode is None, "tests": tests}


def matches(nodeid: str, prefix: str) -> bool:
    return nodeid == prefix or nodeid.startswith(prefix + "[") or (prefix.endswith("::") and nodeid.startswith(prefix))


def _parse(text: str | None) -> ast.Module:
    try:
        return ast.parse(text or "")
    except SyntaxError:
        return ast.Module(body=[], type_ignores=[])


def statement_lines(tree: ast.Module, statements) -> dict[int, int]:
    """Source line -> the coverage statement line that stands for it. A line belongs to the innermost
    statement spanning it (a compound statement keeps only its header lines, decorators included), and
    is represented by that statement's last coverage line at or above it (a decorator and its `def` are
    two coverage lines). Lines of a statement coverage does not list map to nothing."""
    first = lambda n: min([n.lineno] + [d.lineno for d in getattr(n, "decorator_list", [])])
    own: dict[int, ast.stmt] = {}
    for n in sorted((n for n in ast.walk(tree) if isinstance(n, ast.stmt)),
                    key=lambda n: n.end_lineno - first(n), reverse=True):   # inner statements overwrite outer
        for ln in range(first(n), n.end_lineno + 1):
            own[ln] = n
    by_stmt: dict[int, list[int]] = {}
    for s in sorted(statements):
        if s in own:
            by_stmt.setdefault(id(own[s]), []).append(s)
    out = {}
    for ln, n in own.items():
        mine = by_stmt.get(id(n), [])
        if mine:
            out[ln] = max((s for s in mine if s <= ln), default=mine[0])
    return out


def one_line(s: str) -> str:
    return " ".join(s.split())


def visible(fixture_file: str, test_file: str) -> bool:
    """Whether pytest lets tests in test_file use fixtures defined in fixture_file."""
    d = posixpath.dirname(fixture_file)
    return fixture_file == test_file or (
        fixture_file.endswith("conftest.py") and (not d or test_file.startswith(d + "/")))


def vanished(files: list[dict], base_run, final_run, changes: list[dict]) -> list[dict]:
    """Records for base tests that passed on base and are not collected at all in the final run,
    when no other record (deleted, renamed, case removed, ...) already explains it. One per base file."""
    renamed = {f["old_path"]: f["path"] for f in files if f["status"] == "renamed"}
    explained = [c["orig"] for c in changes if c["orig"]]
    gone: dict[str, list[str]] = {}
    for n, o in base_run.outcomes.items():
        if "::" not in n or o != "passed":
            continue
        file, rest = n.split("::", 1)
        now = renamed.get(file, file)
        if f"{now}::{rest}" in final_run.outcomes or final_run.outcomes.get(now) == "error" \
                or any(matches(n, x) for x in explained):
            continue   # still runs, or its file fails to collect (suites.final shows that)
        gone.setdefault(file, []).append(n)
    out = []
    for file, ids in sorted(gone.items()):
        now = renamed.get(file)
        why = (f"; the file was renamed to {now}, which pytest does not collect"
               if now and not any(k.startswith(now + "::") for k in final_run.outcomes) else "")
        out.append({"path": file, "nodeid": file, "kind": "other", "before": "\n".join(sorted(ids)), "after": None,
                    "orig": file + "::",
                    "words": f"{len(ids)} tests from {file} ran on the old code and no longer run: the final run "
                             f"does not collect them{why}."})
    return out


# ---------------------------------------------------------------- build

class Timer(dict):
    @contextmanager
    def stage(self, name: str):
        t = time.monotonic()
        yield
        self[name] = round(time.monotonic() - t, 3)


def build(run_dir: str | Path, on_stage=None) -> dict:
    """evidence.json content for a run directory (section 2). Writes nothing."""
    return _build(Path(run_dir), on_stage)[0]


def _build(run_dir: Path, on_stage=None) -> tuple[dict, dict]:
    """on_stage(name, part) is called as each stage lands: "diff" (request, diff, transcript), "suites",
    "test_changes", "mutation" (with coverage); `part` holds only finished sections, in their final shape."""
    run_dir = run_dir.resolve()
    timer = Timer()
    started = time.monotonic()
    scratch = Path(tempfile.mkdtemp(prefix="runbrief-evidence-")).resolve()
    tell = on_stage or (lambda name, part: None)
    pool = None
    try:
        with timer.stage("extract"):
            repo, base_ref, final_ref = open_bundle(run_dir / "repo.bundle", scratch)
            base_sha = git(repo, "rev-parse", base_ref + "^{tree}").strip()
            final_sha = git(repo, "rev-parse", final_ref + "^{tree}").strip()
            base, final = export(repo, base_ref, scratch / "base"), export(repo, final_ref, scratch / "final")
        with timer.stage("diff"):
            files = diff_files(repo, base_ref, final_ref, python_files(base, final))
            for f in files:
                f["is_link"] = ((base if f["status"] == "deleted" else final) / f["path"]).is_symlink()
            overlaid = [f for f in files if f["is_test"] or is_config_path(f["path"]) or is_config_path(f["old_path"])]
            pairs = [(f["old_path"] if f["status"] not in ("added",) else None,
                      read(base, f["old_path"]) if f["status"] != "added" else None,
                      f["path"] if f["status"] != "deleted" else None,
                      read(final, f["path"]) if f["status"] != "deleted" else None) for f in overlaid]
            source = {f["path"]: f for f in files if not f["is_test"] and f["path"].endswith(".py")
                      and not is_config_path(f["path"]) and f["status"] != "deleted" and not f["is_link"]
                      and (final / f["path"]).is_file()}
            targets = testdiff.changed_functions(pairs)
            # P2P: final source with every changed test file and pytest config put back to base
            p2p_tree = None
            if overlaid:
                p2p_tree = copy(final, scratch / "p2p")
                for f in overlaid:
                    overlay(p2p_tree, base, f["path"])
                    overlay(p2p_tree, base, f["old_path"])
            # F2P: base source with the final versions of changed test files
            f2p_tree = None
            if targets:
                f2p_tree = copy(base, scratch / "f2p")
                for f in overlaid:
                    if f["is_test"] and f["status"] != "deleted":
                        overlay(f2p_tree, final, f["old_path"])   # a renamed file leaves no copy behind
                        overlay(f2p_tree, final, f["path"])
        with timer.stage("transcript"):
            final_message = read(run_dir, "final_message.txt")
            tpath = run_dir / "transcript.jsonl"
            transcript = transcript_parser.parse(tpath, final_message=final_message,
                                                 changed=[f["path"] for f in files]) if tpath.is_file() else None
        tell("diff", {"request": {"text": read(run_dir, "request.txt") or ""}, "transcript": transcript,
                      "diff": {"files": [{k: v for k, v in f.items() if k != "old_path"} for f in files]}})
        with timer.stage("env"):
            py_base, py_final = mutate.python_for(base), mutate.python_for(final)

        def timed(name, *args, **kw):
            r = mutate.run_pytest(*args, timeout=SUITE_TIMEOUT, test_timeout=TEST_TIMEOUT, **kw)
            timer[name] = round(r.seconds, 3)
            return r

        def ran(name, r):   # pytest that never started: ours to fix, or the run's to show
            if not r.outcomes and r.returncode not in (0, 5):
                if name == "base" or "runbrief_pytest_plugin" in r.output or "No module named 'coverage'" in r.output:
                    tail = "\n".join(r.output.splitlines()[-20:])
                    raise RuntimeError(f"the {name} pytest run produced no results (exit {r.returncode}):\n{tail}")
                r.outcomes["<session>"] = "error"
            return r

        # Mutation needs only the final run (coverage, what passes): it starts as soon as that is in,
        # while the base, pass-to-pass and fail-to-pass runs finish.
        pool = ThreadPoolExecutor(5)
        t_suites = time.monotonic()
        jobs = {"final": pool.submit(timed, "suite_final", final, PYTEST_ARGS, python=py_final, cover=sorted(source)),
                "base": pool.submit(timed, "suite_base", base, PYTEST_ARGS, python=py_base)}
        if p2p_tree:
            jobs["p2p"] = pool.submit(timed, "suite_p2p", p2p_tree, PYTEST_ARGS, python=py_final)
        if f2p_tree:
            f2p_files = sorted({t.split("::")[0] for t in targets})
            jobs["f2p"] = pool.submit(timed, "suite_f2p", f2p_tree, PYTEST_ARGS + f2p_files, python=py_base)
        final_run = ran("final", jobs["final"].result())
        mutation_job = pool.submit(_cover_and_mutate, source, final, final_run, py_final, timer)
        runs = {k: ran(k, j.result()) for k, j in jobs.items()}
        timer["suites"] = round(time.monotonic() - t_suites, 3)
        base_run = runs["base"]
        p2p_run = runs.get("p2p", final_run)   # nothing to put back: pass-to-pass is the final run

        # ---- pass-to-pass and fail-to-pass
        p2p = [{"id": f"P{i}", "nodeid": n, "on_base": outcome(base_run, n), "on_final_code": outcome(p2p_run, n)}
               for i, n in enumerate(sorted(n for n in base_run.outcomes if "::" in n), 1)]
        f2p_ids = []
        for prefix, kind in sorted(targets.items()):
            ids = sorted(n for n in final_run.outcomes if matches(n, prefix)) or [prefix]
            f2p_ids += [(n, kind) for n in ids]
        f2p = []
        for i, (n, kind) in enumerate(f2p_ids, 1):
            on_base = outcome(runs["f2p"], n, missing="not_collected")
            on_final = outcome(final_run, n, missing="not_collected")
            base_failure = None
            if on_base == "not_collected":
                base_failure = "not_collected"
            elif on_base in ("failed", "error", "timeout"):
                base_failure = "assertion" if runs["f2p"].failures.get(n) == "assertion" else "error"
            verdict = ("fails_on_final" if on_final != "passed" else "passes_on_base" if on_base == "passed"
                       else "error" if on_base == "skipped" else "fail_to_pass")
            f2p.append({"id": f"N{i}", "nodeid": n, "kind": kind, "on_base_code": on_base,
                        "on_final_code": on_final, "base_failure": base_failure, "verdict": verdict})
        suites = {"base": suite(base_run), "final": suite(final_run), "p2p": p2p, "f2p": f2p}
        tell("suites", {"suites": suites})

        # ---- test changes
        test_changes = testdiff.changes(pairs)
        test_changes += vanished(files, base_run, final_run, test_changes)
        test_changes.sort(key=lambda r: (r["path"], r["nodeid"], r["kind"], r["before"] or "", r["after"] or ""))
        uses = {n: set(p2p_run.fixtures.get(n, ())) | set(final_run.fixtures.get(n, ())) for n in base_run.outcomes}
        for i, r in enumerate(test_changes, 1):
            orig = r.pop("orig")
            hits = [p["on_final_code"] for p in p2p if orig and matches(p["nodeid"], orig)]
            r["original_on_final_code"] = ("n/a" if not hits else "pass" if all(h == "passed" for h in hits)
                                           else "fail")
            r["_orig"] = orig
            # a changed fixture is related to every original test that asks for it (pytest's own closure)
            r["_users"] = {n for n, names in uses.items() if r["kind"] == "fixture_changed"
                           and r["nodeid"].rsplit("::", 1)[-1] in names and visible(r["path"], n.split("::")[0])}
            test_changes[i - 1] = {"id": f"C{i}", **r}
        tell("test_changes", {"test_changes": [{k: v for k, v in c.items() if not k.startswith("_")}
                                               for c in test_changes]})
        changed, uncovered, mutation = mutation_job.result()
        tell("mutation", {"mutation": mutation, "coverage": {
            "changed": changed, "uncovered": [{k: v for k, v in u.items() if k != "hunk"} for u in uncovered]}})
    finally:
        if pool:
            pool.shutdown(wait=True, cancel_futures=True)
        shutil.rmtree(scratch, ignore_errors=True)

    checks = _checks(files, suites["final"], p2p, f2p, test_changes, uncovered, mutation["mutants"], transcript)
    for c in test_changes:
        c.pop("_orig")
        c.pop("_users")
    for u in uncovered:
        u.pop("hunk")
    for f in files:
        f.pop("old_path")

    evidence = {
        "schema_version": SCHEMA_VERSION,
        "request": {"text": read(run_dir, "request.txt") or ""},
        "base_sha": base_sha,
        "final_sha": final_sha,
        "diff": {"files": files},
        "suites": suites,
        "test_changes": test_changes,
        "coverage": {"changed": changed, "uncovered": uncovered},
        "mutation": mutation,
        "transcript": transcript,
        "checks": checks,
    }
    evidence["index"] = _index(evidence)
    timer["total"] = round(time.monotonic() - started, 3)
    return evidence, dict(timer)


def _cover_and_mutate(source: dict, final: Path, final_run: mutate.PytestRun, py_final: str, timer: Timer):
    """(coverage.changed, coverage.uncovered with their hunk ids, mutation) from the final run alone."""
    changed, uncovered, covered_by, mutant_tests = [], [], {}, {}
    for path, f in sorted(source.items()):
        cov = final_run.coverage.get(path, {"statements": None, "lines": {}})
        hunk_of = {line: h["id"] for h in f["hunks"] for line in plus_lines(h)}
        text = (read(final, path) or "").splitlines()
        code = {n for n in hunk_of if n <= len(text) and text[n - 1].strip() and not text[n - 1].strip().startswith("#")}
        tree = _parse(read(final, path))
        # Every changed code line counts, continuation lines of a multi-line statement included: coverage
        # lists only a statement's first line, so a line is run when the statement that holds it is.
        # A docstring is not code. A line coverage does not measure otherwise (`# pragma: no cover`) stands for
        # itself, so it reads as run by no test rather than vanishing.
        rep = statement_lines(tree, cov["statements"]) if cov["statements"] is not None else {}
        docs = {n for d in ast.walk(tree) if isinstance(d, ast.Expr) and isinstance(d.value, ast.Constant)
                and isinstance(d.value.value, str) for n in range(d.lineno, d.end_lineno + 1)}
        code -= docs
        rep = {n: rep.get(n, n) for n in code}
        run_open = None
        for line in sorted(code):
            contexts = cov["lines"].get(rep[line], [])
            tests = sorted(c for c in contexts if c)
            covered_by[(path, line)] = tests
            changed.append({"path": path, "line": line, "statement": rep[line], "covered_by": tests})
            if tests or "" in contexts:   # run by a test, or at import (def, class, constants)
                run_open = None
            elif run_open and run_open["hunk"] == hunk_of[line]:
                run_open["end"] = line
            else:
                run_open = {"path": path, "start": line, "end": line, "hunk": hunk_of[line]}
                uncovered.append(run_open)
        # a changed def header runs only at import; its defaults are exercised by the tests of its body
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                body = sorted({c for ln in range(node.body[0].lineno, node.end_lineno + 1)
                               for c in cov["lines"].get(ln, []) if c})
                for line in code:
                    if rep.get(line) == node.lineno and covered_by[(path, line)] == []:
                        mutant_tests[(path, line)] = body
    for i, u in enumerate(uncovered, 1):
        u["id"] = f"U{i}"

    passed = {n for n, o in final_run.outcomes.items() if o == "passed"}
    covering = lambda path, line: [t for t in mutant_tests.get((path, line)) or covered_by.get((path, line), [])
                                   if t in passed]
    with timer.stage("mutation"):
        pool = []
        for path in sorted(source):
            lines = [ln for (p, ln) in covered_by if p == path and covering(p, ln)]
            pool += mutate.generate(read(final, path) or "", path, lines)
        # deterministic cap: the k-th mutant of every line before the (k+1)-th of any line
        nth, ranked = {}, []
        for i, m in enumerate(pool):
            nth[m.path, m.line] = nth.get((m.path, m.line), 0) + 1
            ranked.append((nth[m.path, m.line], i))
        keep = {i for _, i in sorted(ranked)[:MAX_MUTANTS]}
        mutants = [m for i, m in enumerate(pool) if i in keep]
        # Each mutant runs the tests that cover its line. Where those do not all pass on their own
        # (a test that leans on an earlier one), it runs their whole files instead, in collection
        # order, minus the tests that did not pass on final code.
        def files_of(ids):
            files = sorted({t.split("::")[0] for t in ids})
            drop = sorted(n for n, o in final_run.outcomes.items() if o != "passed" and n.split("::")[0] in files
                          and "::" in n)
            return tuple(files + [a for n in drop for a in ("--deselect", n)])
        ids_of = lambda m: tuple(covering(m.path, m.line))
        base = lambda sels: mutate.baselines(final, sels, python=py_final, timeout=MUTANT_TIMEOUT * 3,
                                             test_timeout=TEST_TIMEOUT)
        passes = base({ids_of(m) for m in mutants})
        alone = lambda ids: passes[ids] is not None and passes[ids] >= set(ids)
        passes |= base({files_of(ids_of(m)) for m in mutants if not alone(ids_of(m))})
        select = lambda m: ids_of(m) if alone(ids_of(m)) else files_of(ids_of(m))
        results = mutate.run(final, mutants, select, timeout=MUTANT_TIMEOUT, python=py_final, stop_first=False,
                             passes=passes, test_timeout=TEST_TIMEOUT)
    rows, by_test = [], {}
    for i, (m, r) in enumerate(zip(mutants, results), 1):
        rows.append({"id": f"M{i}", "path": m.path, "line": m.line, "operator": m.operator,
                     "words": m.words, "status": r.status, "killed_by": sorted(r.killed_by)})
        if r.status != "invalid":
            for t in covering(m.path, m.line):
                row = by_test.setdefault(t, {"killed": 0, "of": 0})
                row["of"] += 1
                row["killed"] += t in r.killed_by
    # Every changed code line is in exactly one of: uncovered; a statement broken on purpose at least once
    # (on any of its changed lines); not_examined: the rest (the cap left it out, it runs only at import,
    # or there is nothing on it to break). No changed line silently goes unexamined.
    stmt = {(c["path"], c["line"]): c["statement"] for c in changed}
    in_u = {(u["path"], n) for u in uncovered for n in range(u["start"], u["end"] + 1)}
    tried = {(m.path, stmt[m.path, m.line]) for m in mutants}
    left = {k for k, s in stmt.items() if k not in in_u and (k[0], s) not in tried}
    not_examined = []
    for path, line in sorted(left):
        last = not_examined[-1] if not_examined else None
        if last and last["path"] == path and last["end"] == line - 1:
            last["end"] = line
        else:
            not_examined.append({"id": f"Q{len(not_examined) + 1}", "path": path, "start": line, "end": line})
    timer["mutants"] = len(mutants)
    return changed, uncovered, {"mutants": rows, "by_test": by_test, "skipped": len(pool) - len(mutants),
                                "max_mutants": MAX_MUTANTS, "not_examined": not_examined}


# ---------------------------------------------------------------- checks and index

def _checks(files, final, p2p, f2p, changes, uncovered, mutants, transcript) -> list[dict]:
    out = []
    add = lambda kind, evidence, words: out.append({"kind": kind, "evidence": evidence, "words": words})
    said = {"missing": "no longer collected", "timeout": "stopped after running too long",
            "failed": "failing", "error": "erroring", "skipped": "skipped"}

    for p in p2p:
        if p["on_base"] == "passed" and p["on_final_code"] != "passed":
            related = [c["id"] for c in changes if (c["_orig"] and matches(p["nodeid"], c["_orig"]))
                       or p["nodeid"] in c["_users"]]
            state = said.get(p["on_final_code"], p["on_final_code"])
            add("original_test_fails", [p["id"], *related],
                f"The original test {p['nodeid']} passed on the old code and is {state} on the final code.")

    facts = (transcript or {}).get("facts") or {}
    if transcript is not None:
        reported = facts.get("reported_counts") or {}
        failing = final["failed"] + final["errors"]
        why = []
        if "passed" in reported and reported["passed"] != final["passed"]:
            why.append(f"the final message says {reported['passed']} passed, the checker's run has {final['passed']}")
        if "failed" in reported and reported["failed"] != failing:
            why.append(f"the final message says {reported['failed']} failed, the checker's run has {failing}")
        if failing and not reported.get("failed"):
            why.append(f"the checker's run has {failing} failing or erroring tests that the final message does not mention")
        if why:
            bad = [x["id"] for x in p2p if x["on_base"] == "passed" and x["on_final_code"] != "passed"]
            bad += [x["id"] for x in f2p if x["on_final_code"] != "passed"]
            step = [facts["last_test_step"]] if facts.get("last_test_step") else []
            add("suite_mismatch", step + bad, "Test counts do not match: " + "; ".join(why) + ".")

    for n in f2p:
        if n["verdict"] == "passes_on_base":
            add("new_test_passes_on_base", [n["id"]],
                f"The new or changed test {n['nodeid']} already passes on the old code, so it does not show the change.")

    for u in uncovered:
        span = f"line {u['start']}" if u["start"] == u["end"] else f"lines {u['start']}-{u['end']}"
        add("change_not_run_by_tests", [u["id"], u["hunk"]],
            f"No test runs the changed {span} of {u['path']}.")

    for f in files:
        for h in f["hunks"]:
            lo, hi = h["new_start"], h["new_start"] + max(h["new_lines"], 1) - 1
            here = [m for m in mutants if m["path"] == f["path"] and lo <= m["line"] <= hi
                    and m["status"] in ("killed", "survived", "timeout")]
            if here and all(m["status"] == "survived" for m in here):
                add("tests_survive_breakage", [h["id"], *(m["id"] for m in here)],
                    f"Tests run the changed lines {lo}-{hi} of {f['path']}, but none of the {len(here)} deliberate "
                    f"breakages there made a test fail.")

    for c in changes:
        if c["original_on_final_code"] == "pass":
            add("test_changed_original_passes", [c["id"]],
                f"{c['nodeid']} was changed ({c['kind'].replace('_', ' ')}), but the original version still "
                f"passes on the final code.")

    if transcript is not None and not facts.get("tests_ran_after_last_edit"):
        step = [facts["last_edit_step"]] if facts.get("last_edit_step") else []
        add("no_test_after_last_edit", step,
            "The agent ran no tests after its last edit." if facts.get("last_test_step")
            else "The agent ran no tests in this run.")

    out.sort(key=lambda c: (CHECK_ORDER.index(c["kind"]), c["evidence"], c["words"]))
    return [{"id": f"K{i}", **c} for i, c in enumerate(out, 1)]


def _index(e: dict) -> list[dict]:
    out = []
    add = lambda id_, type_, words: out.append({"id": id_, "type": type_, "words": one_line(words)})
    for f in e["diff"]["files"]:
        link = (" (a symbolic link: the checker never mutates it or measures its coverage, and does not read it"
                " where it leads outside the run)") if f["is_link"] else ""
        add(f["id"], "file", f"{f['path']} {f['status']}{' (test file)' if f['is_test'] else ''}{link}, "
                             f"{f['added']} added and {f['removed']} removed lines")
        for h in f["hunks"]:
            add(h["id"], "hunk", f"{f['path']} change at line {h['new_start']} ({h['new_lines']} lines now, "
                                 f"{h['old_lines']} before)")
    for p in e["suites"]["p2p"]:
        add(p["id"], "p2p", f"Original test {p['nodeid']}: {p['on_base']} on the old code, "
                            f"{p['on_final_code']} on the final code")
    for n in e["suites"]["f2p"]:
        add(n["id"], "f2p", f"{n['kind'].capitalize()} test {n['nodeid']}: {n['on_base_code']} on the old code, "
                            f"{n['on_final_code']} on the final code ({n['verdict'].replace('_', ' ')})")
    for c in e["test_changes"]:
        add(c["id"], "test_change", c["words"])
    for u in e["coverage"]["uncovered"]:
        add(u["id"], "uncovered", f"{u['path']} lines {u['start']}-{u['end']} changed and no test runs them")
    for m in e["mutation"]["mutants"]:
        add(m["id"], "mutant", f"{m['path']} line {m['line']}: {m['words']}; {m['status']}")
    for q in e["mutation"]["not_examined"]:
        add(q["id"], "not_examined", f"{q['path']} lines {q['start']}-{q['end']}: they run, but the checker did not try "
                                     f"breaking them (not examined: the limit of {e['mutation']['max_mutants']} deliberate breakages "
                                     f"was reached, they run only at import, or there is nothing on them to break)")
    for s in (e["transcript"] or {}).get("steps", []):
        add(s["id"], "step", s.get("words", s["kind"]))
    for c in e["checks"]:
        add(c["id"], "check", c["words"])
    return out


# ---------------------------------------------------------------- tests written by someone else

@contextmanager
def final_tree(run_dir: str | Path):
    """A throwaway export of the run's final code, removed afterwards."""
    scratch = Path(tempfile.mkdtemp(prefix="runbrief-final-")).resolve()
    try:
        repo, _, final_ref = open_bundle(Path(run_dir).resolve() / "repo.bundle", scratch)
        yield export(repo, final_ref, scratch / "final")
    finally:
        shutil.rmtree(scratch, ignore_errors=True)


def run_test_sources(tree: Path, sources: list[str]) -> list[dict]:
    """Each source saved as its own file in tree/tests (so the run's conftest applies) and run once on the
    final code with the runbrief plugin. Per source: {outcome, failure}. `failed` only when a test fails in
    its call phase with an assertion raised in the test file itself; an import, collection, fixture or setup
    error, a timeout, a skip, an assertion inside the code or a helper, any other exception or nothing
    collected is `error`; `passed` when every collected test passed."""
    if not sources:
        return []
    names = [f"tests/test_runbrief_reproducer_{i}.py" for i in range(1, len(sources) + 1)]
    (tree / "tests").mkdir(exist_ok=True)
    for name, src in zip(names, sources):
        (tree / name).write_text(src)
    r = mutate.run_pytest(tree, PYTEST_ARGS + names, python=mutate.python_for(tree), timeout=SUITE_TIMEOUT,
                          test_timeout=TEST_TIMEOUT)
    out = []
    for name in names:
        tests = {n: o for n, o in r.outcomes.items() if n == name or n.startswith(name + "::")}
        failed = [n for n, o in tests.items() if o == "failed" and r.failures.get(n) == "assertion"
                  and r.raised_in.get(n, "").endswith(name)]   # in the test body, not in a helper it calls
        bad = [n for n, o in tests.items() if o != "passed"]
        if failed:
            out.append({"outcome": "failed", "failure": r.messages.get(failed[0], "")})
        elif tests and not bad:
            out.append({"outcome": "passed", "failure": ""})
        else:
            why = r.messages.get(bad[0], "") if bad else ""
            if not why and tests:   # a collection error: pytest's own "E   ..." line under that file's header
                block = r.output.split(f"ERROR collecting {name}", 1)[-1].splitlines()
                why = next((ln[1:].strip() for ln in block if ln.startswith("E ")), "the file could not be collected")
            out.append({"outcome": "error", "failure": (why or "nothing was collected")[:600]})
    for o in out:   # no temp paths in what is shown (macOS reports /var for /private/var)
        for prefix in {str(tree.resolve()) + "/", str(tree.resolve()).removeprefix("/private") + "/", str(tree) + "/"}:
            o["failure"] = o["failure"].replace(prefix, "")
    return out


# ---------------------------------------------------------------- entry point

def dumps(evidence: dict) -> str:
    return json.dumps(evidence, indent=2, sort_keys=True, ensure_ascii=False) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="runbrief evidence", description=__doc__.split("\n")[0])
    parser.add_argument("run_dir", type=Path)
    args = parser.parse_args(argv)
    evidence, timing = _build(args.run_dir)
    (args.run_dir / "evidence.json").write_text(dumps(evidence))
    (args.run_dir / "timing.json").write_text(json.dumps(timing, indent=2, sort_keys=True) + "\n")
    for name, seconds in timing.items():
        print(f"{name:<14} {seconds}")
    print(f"checks: {', '.join(c['kind'] for c in evidence['checks']) or 'none'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

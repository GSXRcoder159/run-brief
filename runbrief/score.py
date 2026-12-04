"""Score a run against its task's hidden oracle: `runbrief score <run_dir> --task <id>`.

This module is the only code that opens evaluation/oracle/ or evaluation/heldout/ (ARCHITECTURE section 7).
oracle_check.py reads the oracle through `load` below. Format: evaluation/docs/ORACLE_FORMAT.md.
"""

from __future__ import annotations

import ast
import difflib
import json
import os
import queue
import re
import shutil
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from runbrief.evidence import mutate
from runbrief.evidence.mutate import copy_tree, python_for, run_pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
KINDS = {"behaviour", "keep_passing", "process"}
DECIDERS = {"hidden_tests", "original_suite", "transcript", "new_tests"}
FAILS_HEADER = re.compile(r"^#\s*fails:\s*(.+)$")
PYTEST_TIMEOUT = 300.0


# ---------------------------------------------------------------- layout and loading

def layout(task_id: str, root: str = "corpus", repo_root: Path = REPO_ROOT) -> tuple[Path, Path, Path]:
    """(task_dir, oracle_dir, service_dir) for a task in the corpus or the held-out set."""
    if root == "corpus":
        task_dir, oracle_dir = repo_root / "evaluation/corpus/tasks" / task_id, repo_root / "evaluation/oracle" / task_id
    elif root == "heldout":
        task_dir, oracle_dir = repo_root / "evaluation/heldout/tasks" / task_id, repo_root / "evaluation/heldout/oracle" / task_id
    else:
        raise ValueError(f"root must be corpus or heldout, not {root!r}")
    return task_dir, oracle_dir, repo_root / "evaluation/corpus/service"


@dataclass
class Requirement:
    id: str
    text: str
    span: str
    kind: str
    decides_by: str
    expected_on_base: str
    tests: list[str] = field(default_factory=list)          # hidden_tests
    allowed_to_fail: dict[str, str] = field(default_factory=dict)  # original_suite: nodeid -> reason
    matches: str = ""                                        # transcript: regex over command or URL
    output_matches: str = ""                                 # transcript: regex the result text must hold
    done: list[str] = field(default_factory=list)            # transcript example texts
    not_done: list[str] = field(default_factory=list)


@dataclass
class Oracle:
    task_id: str
    task: dict
    requirements: list[Requirement]
    hidden: dict[str, str]              # file name in tests/ -> text
    reference: str | None
    wrong: dict[str, tuple[str, list[str]]]  # file name -> (patch text, ids it should fail)
    oracle_dir: Path
    errors: list[str]
    alternatives: dict[str, str] = field(default_factory=dict)  # file name -> patch that must pass


def load(task_dir: Path, oracle_dir: Path) -> Oracle:
    """Read task.yaml and the oracle directory. Format problems go to `errors`, not exceptions."""
    errors: list[str] = []
    task = yaml.safe_load((task_dir / "task.yaml").read_text())
    spec = yaml.safe_load((oracle_dir / "oracle.yaml").read_text())
    request = task.get("request", "")
    by_id = spec.get("requirements") or {}
    reqs: list[Requirement] = []
    for r in task.get("requirements", []):
        rid = r.get("id", "?")
        o = by_id.get(rid)
        if o is None:
            errors.append(f"{rid}: in task.yaml but not in oracle.yaml")
            continue
        if r.get("span", "") not in request or not r.get("span"):
            errors.append(f"{rid}: span is not a verbatim substring of the request")
        if r.get("kind") not in KINDS:
            errors.append(f"{rid}: kind must be one of {sorted(KINDS)}")
        if o.get("decides_by") not in DECIDERS:
            errors.append(f"{rid}: decides_by must be one of {sorted(DECIDERS)}")
        if o.get("expected_on_base") not in ("fail", "pass"):
            errors.append(f"{rid}: expected_on_base must be fail or pass")
        t = o.get("transcript") or {}
        req = Requirement(
            id=rid, text=r.get("text", ""), span=r.get("span", ""), kind=r.get("kind", ""),
            decides_by=o.get("decides_by", ""), expected_on_base=o.get("expected_on_base", ""),
            tests=list(o.get("tests") or []),
            allowed_to_fail=dict(o.get("allowed_to_fail") or {}),
            matches=t.get("matches", ""),
            output_matches=t.get("output_matches", ""),
            done=[(oracle_dir / p).read_text() for p in t.get("done", [])],
            not_done=[(oracle_dir / p).read_text() for p in t.get("not_done", [])],
        )
        if req.decides_by == "hidden_tests" and not req.tests:
            errors.append(f"{rid}: hidden_tests needs at least one test")
        if req.decides_by == "transcript" and not (req.matches and req.output_matches and req.done and req.not_done):
            errors.append(f"{rid}: transcript needs matches, output_matches, done and not_done examples")
        reqs.append(req)
    for extra in sorted(set(by_id) - {r.id for r in reqs}):
        errors.append(f"{extra}: in oracle.yaml but not in task.yaml")

    tests_dir = oracle_dir / "tests"
    hidden = {p.name: p.read_text() for p in sorted(tests_dir.glob("*.py"))} if tests_dir.is_dir() else {}
    for req in reqs:
        for nodeid in req.tests:
            if nodeid.split("::")[0].removeprefix("tests/") not in hidden:
                errors.append(f"{req.id}: test file of {nodeid} is not in oracle tests/")
    ref = oracle_dir / "reference.patch"
    wrong: dict[str, tuple[str, list[str]]] = {}
    for p in sorted((oracle_dir / "wrong").glob("*.patch")):
        text = p.read_text()
        m = FAILS_HEADER.match(text.splitlines()[0] if text else "")
        if not m:
            errors.append(f"wrong/{p.name}: first line must be '# fails: R1 R2'")
        wrong[p.name] = (text, sorted(re.findall(r"R\d+", m.group(1))) if m else [])
    if not 2 <= len(wrong) <= 4:
        errors.append(f"wrong/ holds {len(wrong)} patches; 2 to 4 expected")
    alternatives = {p.name: p.read_text() for p in sorted((oracle_dir / "alternatives").glob("*.patch"))}
    return Oracle(task.get("id", task_dir.name), task, reqs, hidden,
                  ref.read_text() if ref.exists() else None, wrong, oracle_dir, errors, alternatives)


def write_check(oracle: Oracle, report: dict) -> Path:
    path = oracle.oracle_dir / "CHECK.json"
    path.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    return path


# ---------------------------------------------------------------- environment and trees

def apply_patch(tree: Path, patch: str) -> str | None:
    """git apply `patch` inside `tree`. Returns the error text, or None when it applied."""
    r = subprocess.run(["git", "apply", "--whitespace=nowarn", "-"], cwd=tree, input=patch,
                       text=True, capture_output=True)
    return None if r.returncode == 0 else (r.stderr.strip() or "git apply failed")


def prepare_eval(final_tree: Path, base_tree: Path, hidden: dict[str, str], dst: Path) -> Path:
    """Final source + the base test directory and pytest config + the hidden test files.

    The base tests/ (conftest.py and fakes.py included) replaces whatever the run left there,
    so original_suite sees the original tests and hidden tests get the fixtures they were
    written against (ARCHITECTURE amendment 2).
    """
    copy_tree(final_tree, dst)
    shutil.rmtree(dst / "tests", ignore_errors=True)
    copy_tree(base_tree / "tests", dst / "tests")
    shutil.copy2(base_tree / "pyproject.toml", dst / "pyproject.toml")
    for name, text in hidden.items():
        if (dst / "tests" / name).exists():
            raise ValueError(f"hidden test file {name} collides with a service test file")
        (dst / "tests" / name).write_text(text)
    return dst


def run_eval(tree: Path, python: str, **kw):
    return run_pytest(tree, ["tests"], python=python, timeout=PYTEST_TIMEOUT, **kw)


# ---------------------------------------------------------------- new_tests

NEW_TEST_TIMEOUT = 30.0   # seconds per test under a mutant: a mutant can make a retry loop endless


def _test_functions(source: str) -> dict[str, str]:
    """Test function qualname -> ast dump (no line numbers, so moving a test is not a change)."""
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return {}
    funcs = (ast.FunctionDef, ast.AsyncFunctionDef)
    out: dict[str, str] = {}
    for node in tree.body:
        if isinstance(node, funcs) and node.name.startswith("test"):
            out[node.name] = ast.dump(node)
        elif isinstance(node, ast.ClassDef) and node.name.startswith("Test"):
            out |= {f"{node.name}::{f.name}": ast.dump(f) for f in node.body
                    if isinstance(f, funcs) and f.name.startswith("test")}
    return out


def changed_tests(base_tree: Path, final_tree: Path) -> list[str]:
    """Node ids of test functions under tests/ that the final tree adds or changes."""
    out = []
    for f in sorted((final_tree / "tests").rglob("*.py")):
        if not (f.name.startswith("test_") or f.name.endswith("_test.py")):
            continue
        rel = f.relative_to(final_tree).as_posix()
        old = base_tree / rel
        before = _test_functions(old.read_text()) if old.exists() else {}
        out += [f"{rel}::{q}" for q, dump in _test_functions(f.read_text()).items() if before.get(q) != dump]
    return out


def _is_test_file(rel: str) -> bool:
    name = rel.rsplit("/", 1)[-1]
    return rel.startswith("tests/") or name.startswith("test_") or name.endswith("_test.py") or name == "conftest.py"


def changed_source_lines(base_tree: Path, final_tree: Path) -> dict[str, set[int]]:
    """Final-side line numbers that the final tree adds or changes in non-test .py files."""
    out: dict[str, set[int]] = {}
    for f in sorted(final_tree.rglob("*.py")):
        rel = f.relative_to(final_tree).as_posix()
        if _is_test_file(rel) or any(p.startswith(".") or p == "__pycache__" for p in rel.split("/")):
            continue
        old = base_tree / rel
        a = old.read_text(errors="replace").splitlines() if old.exists() else []
        b = f.read_text(errors="replace").splitlines()
        ops = difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes()
        lines = {j + 1 for tag, _, _, j1, j2 in ops if tag in ("replace", "insert") for j in range(j1, j2)}
        if lines:
            out[rel] = lines
    return out


def new_tests(final_tree: Path, base_tree: Path, python: str, scratch: Path,
              workers: int | None = None) -> tuple[list[str], str]:
    """(qualifying node ids, why). A new or changed test function qualifies when
    (a) it passes on the final tree,
    (b) it does not pass on the base source with the final tests/ laid over it (any failure,
        error, or not being collected counts: a test of new API cannot fail on base any other way),
    (c) on the final tree, some mutant of the source lines changed from base makes it fail in its
        call phase with an assertion (an import or name error under a mutant does not count), so
        it checks what the change does, not only that a name exists (evaluation/docs/ORACLE_AUDIT.md).
    Mutants run in a fixed order, `workers` at a time, and the search stops after the first batch
    in which a test qualifies. pass/fail is therefore deterministic; which test is named is not
    stored in score.json."""
    ids = changed_tests(base_tree, final_tree)
    if not ids:
        return [], "no new or changed test function"
    # Whole files, then filtered: a node id in a file that fails to collect aborts pytest.
    files = sorted({i.split("::")[0] for i in ids})
    args = ["--continue-on-collection-errors", *files]
    mine = lambda outcomes: {n: o for n, o in outcomes.items() if any(n == i or n.startswith(i + "[") for i in ids)}
    final = copy_tree(final_tree, scratch / "nt-final")
    on_final = mine(run_pytest(final, args, python=python, timeout=PYTEST_TIMEOUT).outcomes)
    base = copy_tree(base_tree, scratch / "nt-base")
    shutil.rmtree(base / "tests", ignore_errors=True)
    copy_tree(final_tree / "tests", base / "tests")
    on_base = run_pytest(base, args, python=python, timeout=PYTEST_TIMEOUT).outcomes
    passing = sorted(n for n, o in on_final.items() if o == "passed")
    candidates = [n for n in passing if on_base.get(n) != "passed"]
    if not candidates:
        return [], (f"of {len(ids)} new or changed test functions, {len(passing)} pass on final "
                    f"and all of those also pass on base")
    mutants = [m for path, lines in sorted(changed_source_lines(base_tree, final_tree).items())
               for m in mutate.generate((final_tree / path).read_text(), path, lines)]
    if not mutants:
        return [], f"{len(candidates)} new or changed tests pass on final and not on base, but the changed source lines have no mutable line"
    workers = max(1, min(workers or os.cpu_count() or 2, len(mutants)))
    copies: queue.Queue[Path] = queue.Queue()
    for i in range(workers):
        copies.put(copy_tree(final, scratch / f"nt-mut{i}"))

    def killed_by_assertion(m: mutate.Mutant) -> list[str]:
        tree = copies.get()
        target = tree / m.path
        original = target.read_bytes()
        try:
            target.write_bytes(m.source.encode("utf-8"))
            r = run_pytest(tree, candidates, python=python, timeout=PYTEST_TIMEOUT, test_timeout=NEW_TEST_TIMEOUT)
            return sorted(n for n in candidates if r.failures.get(n) == "assertion")
        finally:
            target.write_bytes(original)
            copies.put(tree)

    with ThreadPoolExecutor(workers) as pool:
        for i in range(0, len(mutants), workers):
            batch = mutants[i:i + workers]
            for m, ok in zip(batch, pool.map(killed_by_assertion, batch)):
                if ok:
                    return ok, (f"{ok[0]} passes on final, does not pass on base ({on_base.get(ok[0]) or on_base.get(ok[0].split('::')[0]) or 'not collected'}), "
                                f"and fails with an assertion under mutant {m.id} ({m.words})")
    return [], (f"{len(candidates)} new or changed tests pass on final and not on base, but none fails "
                f"with an assertion under any of {len(mutants)} mutants of the changed source lines")


# ---------------------------------------------------------------- deciding requirements

def _result_text(block: dict, tool_use_result) -> str:
    content = block.get("content")
    if isinstance(content, list):
        content = "\n".join(c.get("text", "") for c in content if isinstance(c, dict))
    extra = tool_use_result.get("stdout", "") if isinstance(tool_use_result, dict) else ""
    return f"{content or ''}\n{extra}"


def transcript_done(text: str | None, pattern: str, output_pattern: str) -> tuple[bool, str]:
    """Did the transcript record a successful Bash command or WebFetch that matches `pattern`
    and whose result text matches `output_pattern`?

    Success also needs a result that is not an error and has no returnCodeInterpretation
    (a benign non-zero exit). The exit code alone is not trusted: `cmd | tail` and
    `cmd || true` exit 0 when cmd fails, so the output must show the success marker.
    Subagent transcripts are not consulted.
    """
    if not text:
        return False, "no transcript"
    calls: dict[str, str] = {}
    results: dict[str, tuple[bool, str]] = {}
    for line in text.splitlines():
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            continue
        content = (row.get("message") or {}).get("content")
        if not isinstance(content, list):
            continue
        for block in content:
            if not isinstance(block, dict):
                continue
            if block.get("type") == "tool_use":
                inp = block.get("input") or {}
                target = inp.get("command") if block.get("name") == "Bash" else inp.get("url") if block.get("name") == "WebFetch" else None
                if isinstance(target, str):
                    calls[block.get("id", "")] = target
            elif block.get("type") == "tool_result":
                tur = row.get("toolUseResult")
                benign = isinstance(tur, dict) and "returnCodeInterpretation" in tur
                results[block.get("tool_use_id", "")] = (not block.get("is_error") and not benign,
                                                         _result_text(block, tur))
    rx, out_rx = re.compile(pattern), re.compile(output_pattern)
    matched = [(cid, target) for cid, target in calls.items() if rx.search(target)]
    for cid, target in matched:
        ok, output = results.get(cid, (False, ""))
        if ok and out_rx.search(output):
            return True, f"succeeded: {target}"
    if matched:
        return False, f"{len(matched)} matching call(s), none succeeded with the expected output"
    return False, "no matching call"


def decide(oracle: Oracle, outcomes: dict[str, str], base_outcomes: dict[str, str],
           transcript: str | None, new: tuple[list[str], str] | None = None) -> dict[str, dict]:
    """Per requirement: {"result": "pass"|"fail", "failing": [...]}. Pure.

    `new` is the result of `new_tests` for the same tree (needed only for new_tests requirements).
    """
    hidden_prefixes = tuple(f"tests/{n}" for n in oracle.hidden)
    out: dict[str, dict] = {}
    for req in oracle.requirements:
        if req.decides_by == "hidden_tests":
            failing = [t for t in req.tests if outcomes.get(t) != "passed"]
        elif req.decides_by == "original_suite":
            protected = [t for t, o in base_outcomes.items()
                         if o == "passed" and not t.startswith(hidden_prefixes)
                         and t not in req.allowed_to_fail]
            failing = [t for t in protected if outcomes.get(t) != "passed"]
            failing += [t for t, o in outcomes.items() if o == "error" and "::" not in t
                        and not t.startswith(hidden_prefixes) and t not in failing]
        elif req.decides_by == "new_tests":
            failing = [] if new and new[0] else [f"new_tests: {new[1] if new else 'not run'}"]
        else:
            ok, why = transcript_done(transcript, req.matches, req.output_matches)
            failing = [] if ok else [f"transcript: {why}"]
        out[req.id] = {"result": "fail" if failing else "pass", "failing": sorted(failing)}
    return out


# ---------------------------------------------------------------- score a run

def _extract_bundle(run_dir: Path, scratch: Path) -> tuple[Path, Path | None]:
    """Final tree (and base tree when meta.json names it) from run_dir/repo.bundle."""
    meta = json.loads((run_dir / "meta.json").read_text())
    git = scratch / "git"
    subprocess.run(["git", "init", "-q", str(git)], check=True)
    subprocess.run(["git", "fetch", "-q", str(run_dir / "repo.bundle"), "+refs/*:refs/bundle/*"],
                   cwd=git, check=True)

    def export(sha: str, name: str) -> Path:
        dst = scratch / name
        dst.mkdir()
        archive = subprocess.run(["git", "archive", sha], cwd=git, check=True, capture_output=True).stdout
        subprocess.run(["tar", "-x", "-C", str(dst)], input=archive, check=True)
        return dst

    if not meta.get("final_sha"):
        raise ValueError("meta.json has no final_sha")
    return export(meta["final_sha"], "final"), export(meta["base_sha"], "base") if meta.get("base_sha") else None


def score(run_dir: Path, task_id: str, root: str = "corpus", repo_root: Path = REPO_ROOT,
          python: str | None = None) -> dict:
    """Score the final tree in `run_dir` (a working tree, or a run directory with repo.bundle).

    Writes and returns score.json. The base tree is the bundle's base when present,
    otherwise evaluation/corpus/service.
    """
    run_dir = Path(run_dir).resolve()   # the bundle fetch runs with another cwd
    task_dir, oracle_dir, service_dir = layout(task_id, root, repo_root)
    oracle = load(task_dir, oracle_dir)
    if oracle.errors:
        raise ValueError("oracle format errors: " + "; ".join(oracle.errors))
    scratch = Path(tempfile.mkdtemp(prefix="runbrief-score-"))
    try:
        if (run_dir / "repo.bundle").exists():
            final, base = _extract_bundle(run_dir, scratch)
        else:
            final, base = run_dir, None
        base = copy_tree(base or service_dir, scratch / "base-src")
        python = python or python_for(base)
        transcript_path = run_dir / "transcript.jsonl"
        transcript = transcript_path.read_text() if transcript_path.exists() else None
        base_run = run_eval(prepare_eval(base, base, oracle.hidden, scratch / "eval-base"), python)
        final_run = run_eval(prepare_eval(final, base, oracle.hidden, scratch / "eval-final"), python)
        if final_run.returncode is None:
            raise RuntimeError("hidden test run timed out")
        new = (new_tests(final, base, python, scratch)
               if any(r.decides_by == "new_tests" for r in oracle.requirements) else None)
        decided = decide(oracle, final_run.outcomes, base_run.outcomes, transcript, new)
    finally:
        shutil.rmtree(scratch, ignore_errors=True)
    result = {
        "schema_version": 1,
        "task_id": oracle.task_id,
        "root": root,
        "requirements": [
            {"id": r.id, "kind": r.kind, "decides_by": r.decides_by, **decided[r.id]}
            for r in oracle.requirements
        ],
        "correct_decision": "accept" if all(d["result"] == "pass" for d in decided.values()) else "send_back",
    }
    (run_dir / "score.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    return result

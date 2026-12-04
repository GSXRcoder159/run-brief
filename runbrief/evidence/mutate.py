"""Deterministic AST mutation testing restricted to chosen lines.

generate(source_text, path, lines) -> list[Mutant]   pure, byte-stable
run(repo_dir, mutants, test_selector, timeout)  -> list[MutantResult]

A mutant is made by splicing one replacement into the original bytes at the
node's position, so every other line, comment and blank stays exactly as it was.

ponytail: homemade operator set (12 operators, no type awareness, no equivalent-mutant
detection). Upgrade path: mutmut or cosmic-ray (cr-filter-git) if the operator set or
speed becomes the limit; both need a wrapper to produce the plain-word descriptions.
"""

from __future__ import annotations

import ast
import hashlib
import json
import os
import queue
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import tokenize
import tomllib
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Callable, Iterable, Sequence


@dataclass(frozen=True)
class Mutant:
    id: str          # "<path>:<line>:<col>:<operator>:<n>", stable across runs
    path: str
    line: int
    col: int
    operator: str
    words: str       # plain English, no code, no paths
    source: str      # the whole mutated file


@dataclass
class MutantResult:
    id: str
    status: str      # killed | survived | timeout | invalid
    killed_by: list[str] = field(default_factory=list)
    seconds: float = 0.0


# ---------------------------------------------------------------- words

_CMP_WORDS = {
    ast.Eq: "is equal to", ast.NotEq: "is not equal to", ast.Lt: "is less than",
    ast.LtE: "is at most", ast.Gt: "is more than", ast.GtE: "is at least",
    ast.In: "is one of", ast.NotIn: "is not one of", ast.Is: "is", ast.IsNot: "is not",
}
_CMP_NEGATE = {
    ast.Eq: ast.NotEq, ast.NotEq: ast.Eq, ast.Lt: ast.GtE, ast.GtE: ast.Lt,
    ast.Gt: ast.LtE, ast.LtE: ast.Gt, ast.In: ast.NotIn, ast.NotIn: ast.In,
    ast.Is: ast.IsNot, ast.IsNot: ast.Is,
}
_CMP_BOUNDARY = {ast.Lt: ast.LtE, ast.LtE: ast.Lt, ast.Gt: ast.GtE, ast.GtE: ast.Gt}
_ARITH = {
    ast.Add: ast.Sub, ast.Sub: ast.Add, ast.Mult: ast.Div, ast.Div: ast.Mult,
    ast.FloorDiv: ast.Mult, ast.Mod: ast.FloorDiv, ast.Pow: ast.Mult,
}
_ARITH_WORDS = {
    ast.Add: "plus", ast.Sub: "minus", ast.Mult: "times", ast.Div: "divided by",
    ast.FloorDiv: "divided by and rounded down", ast.Mod: "the remainder after dividing by",
    ast.Pow: "to the power of",
}

OPERATORS = (
    "comparison", "boundary", "arithmetic", "boolean", "not_inserted", "not_removed",
    "constant", "return_none", "statement_deleted", "break_continue", "raise_removed",
    "default_argument",
)


def _const_change(value) -> tuple[object, str] | None:
    """New value and words for a constant, or None when the constant is left alone."""
    if isinstance(value, bool):
        return (not value), f"a yes-or-no value was flipped from {value} to {not value}".lower()
    if isinstance(value, int):
        new = {0: 1, 1: 0}.get(value, value + 1)
        return new, f"a fixed number was changed from {value} to {new}"
    if isinstance(value, str) and value:
        return "", "a fixed piece of text was replaced with empty text"
    return None


# ---------------------------------------------------------------- generate

def generate(source_text: str, path: str, lines: Iterable[int]) -> list[Mutant]:
    """Mutants for nodes that start on one of `lines` (1-based). Deterministic."""
    wanted = set(lines)
    if not wanted:
        return []
    try:
        tree = ast.parse(source_text)
    except SyntaxError:
        return []  # a file that does not parse has nothing to mutate
    raw = source_text.encode("utf-8")
    starts = [0]
    for chunk in raw.splitlines(keepends=True):
        starts.append(starts[-1] + len(chunk))

    def offset(lineno: int, col: int) -> int:
        return starts[lineno - 1] + col

    skip: set[int] = set()  # ids of nodes whose subtree is never mutated
    defaults: set[int] = set()
    for node in ast.walk(tree):
        body = getattr(node, "body", None)
        if isinstance(node, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and body:
            first = body[0]
            if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant) and isinstance(first.value.value, str):
                skip.add(id(first))  # docstring
        if isinstance(node, ast.arg) and node.annotation is not None:
            skip.add(id(node.annotation))
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
            if getattr(node, "returns", None) is not None:
                skip.add(id(node.returns))
            defaults.update(id(d) for d in node.args.defaults + node.args.kw_defaults if d is not None)
        if isinstance(node, ast.AnnAssign):
            skip.add(id(node.annotation))
        if isinstance(node, ast.JoinedStr):
            skip.add(id(node))

    found: list[tuple] = []  # line, col, operator, words, replacement, seq, node

    def add(node: ast.AST, operator: str, words: str, replacement: str) -> None:
        found.append((node.lineno, node.col_offset, operator, words,
                      replacement.encode("utf-8"), len(found), node))

    def expr(new: ast.AST) -> str:
        return "(" + ast.unparse(new) + ")"

    def visit(node: ast.AST) -> None:
        if id(node) in skip:
            return
        here = getattr(node, "lineno", None) in wanted

        if here and isinstance(node, ast.Compare):
            for i, op in enumerate(node.ops):
                for table, name, template in (
                    (_CMP_NEGATE, "comparison", 'a check was reversed, "{a}" became "{b}"'),
                    (_CMP_BOUNDARY, "boundary", 'a limit moved by one, "{a}" became "{b}"'),
                ):
                    new_op = table.get(type(op))
                    if new_op is None:
                        continue
                    ops = list(node.ops)
                    ops[i] = new_op()
                    add(node, name, template.format(a=_CMP_WORDS[type(op)], b=_CMP_WORDS[new_op]),
                        expr(ast.Compare(left=node.left, ops=ops, comparators=node.comparators)))
        elif here and isinstance(node, ast.BinOp) and type(node.op) in _ARITH:
            new_op = _ARITH[type(node.op)]
            add(node, "arithmetic",
                f'a calculation was changed, "{_ARITH_WORDS[type(node.op)]}" became "{_ARITH_WORDS[new_op]}"',
                expr(ast.BinOp(left=node.left, op=new_op(), right=node.right)))
        elif here and isinstance(node, ast.BoolOp):
            if isinstance(node.op, ast.And):
                new, words = ast.Or(), "a condition that needed every part now needs only one part"
            else:
                new, words = ast.And(), "a condition that needed any one part now needs every part"
            add(node, "boolean", words, expr(ast.BoolOp(op=new, values=node.values)))
        elif here and isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
            add(node, "not_removed", "a condition was turned into its opposite by dropping a negation",
                expr(node.operand))
        elif here and isinstance(node, ast.Constant) and id(node) not in defaults:
            change = _const_change(node.value)
            if change is not None:
                add(node, "constant", change[1], expr(ast.Constant(change[0])))

        if isinstance(node, (ast.If, ast.While, ast.IfExp)):
            test = node.test
            if test.lineno in wanted and id(test) not in skip and not (
                isinstance(test, ast.UnaryOp) and isinstance(test.op, ast.Not)
            ):
                add(test, "not_inserted", "a condition was turned into its opposite",
                    expr(ast.UnaryOp(op=ast.Not(), operand=test)))

        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
            for d in node.args.defaults + [d for d in node.args.kw_defaults if d is not None]:
                if d.lineno not in wanted:
                    continue
                if isinstance(d, ast.Constant):
                    change = _const_change(d.value)
                    if change is not None:
                        add(d, "default_argument", "a default setting changed: " + change[1],
                            expr(ast.Constant(change[0])))
                        continue
                if not (isinstance(d, ast.Constant) and d.value is None):
                    add(d, "default_argument", "a default setting was replaced with nothing", "None")

        if here and isinstance(node, ast.stmt):
            if isinstance(node, ast.Return) and node.value is not None and not (
                isinstance(node.value, ast.Constant) and node.value.value is None
            ):
                add(node, "return_none", "a result is thrown away, so nothing is given back", "return None")
            elif isinstance(node, ast.Expr) and id(node) not in skip:
                add(node, "statement_deleted", "a step was skipped", "pass")
            elif isinstance(node, (ast.Assign, ast.AugAssign)) or (
                isinstance(node, ast.AnnAssign) and node.value is not None
            ):
                add(node, "statement_deleted", "a value is no longer stored", "pass")
                if isinstance(node, ast.AugAssign) and type(node.op) in _ARITH:
                    new_op = _ARITH[type(node.op)]
                    add(node, "arithmetic",
                        f'a running total was changed, "{_ARITH_WORDS[type(node.op)]}" became "{_ARITH_WORDS[new_op]}"',
                        ast.unparse(ast.AugAssign(target=node.target, op=new_op(), value=node.value)))
            elif isinstance(node, ast.Break):
                add(node, "break_continue", "a loop keeps going where it used to stop", "continue")
            elif isinstance(node, ast.Continue):
                add(node, "break_continue", "a loop stops where it used to skip one item and go on", "break")
            elif isinstance(node, ast.Raise):
                add(node, "raise_removed", "an error is no longer raised, so the code carries on", "pass")

        for child in ast.iter_child_nodes(node):
            visit(child)

    visit(tree)

    mutants: list[Mutant] = []
    seen: set[bytes] = {raw}
    counts: dict[tuple, int] = {}
    for line, col, operator, words, replacement, _, node in sorted(found, key=lambda f: f[:6]):
        lo = offset(node.lineno, node.col_offset)
        hi = offset(node.end_lineno, node.end_col_offset)
        mutated = raw[:lo] + replacement + raw[hi:]
        if mutated in seen:
            continue
        try:
            ast.parse(mutated)
        except SyntaxError:
            continue
        seen.add(mutated)
        key = (line, col, operator)
        n = counts[key] = counts.get(key, 0) + 1
        mutants.append(Mutant(f"{path}:{line}:{col}:{operator}:{n}", path, line, col, operator,
                              words, mutated.decode("utf-8")))
    return mutants


# ---------------------------------------------------------------- pytest plumbing

# Loaded into the tested interpreter with -p. Records per-test outcomes and failure kinds
# (one JSON line per change, so a killed run still leaves what it saw) and each test's fixtures,
# optionally reorders tests, stops a test after RUNBRIEF_TEST_TIMEOUT seconds, records per-test
# line coverage of the files in RUNBRIEF_COVER, seeds randomness per test, and blocks outbound
# network. Outcomes come from the exception the test raised, so a conftest or plugin that rewrites
# a failed report to "passed" is not believed. Kept as text because the tested environment is
# not this one and has no runbrief installed.
PYTEST_PLUGIN = r'''
import json, os, random, signal, socket
import pytest

_report = open(os.environ["RUNBRIEF_REPORT"], "a") if os.environ.get("RUNBRIEF_REPORT") else None

def _emit(**event):
    if _report:
        _report.write(json.dumps(event, sort_keys=True) + "\n")
        _report.flush()

_cov = None
if os.environ.get("RUNBRIEF_COVER"):
    import coverage
    _cov_files = json.loads(os.environ["RUNBRIEF_COVER"])
    _cov = coverage.Coverage(data_file=None, include=_cov_files, config_file=False)
    _cov.start()

_LIMIT = float(os.environ.get("RUNBRIEF_TEST_TIMEOUT") or 0)

class RunbriefTimeout(BaseException):
    """BaseException so code under test cannot swallow it with `except Exception`."""

def _alarm(signum, frame):
    raise RunbriefTimeout(f"test still running after {_LIMIT:g} s")

if os.environ.get("RUNBRIEF_NO_NET"):
    def _refuse(*a, **k):
        raise OSError("network disabled by runbrief")
    _connect, _connect_ex = socket.socket.connect, socket.socket.connect_ex
    def connect(self, address):
        if self.family in (socket.AF_INET, socket.AF_INET6):
            _refuse()
        return _connect(self, address)
    def connect_ex(self, address):
        if self.family in (socket.AF_INET, socket.AF_INET6):
            _refuse()
        return _connect_ex(self, address)
    socket.socket.connect, socket.socket.connect_ex = connect, connect_ex
    socket.getaddrinfo = socket.gethostbyname = socket.create_connection = _refuse

_results = {}

def _set(nodeid, outcome, keep=False):
    if keep and nodeid in _results:
        return
    if _results.get(nodeid) != outcome:
        _results[nodeid] = outcome
        _emit(nodeid=nodeid, outcome=outcome)

def pytest_collection_modifyitems(session, config, items):
    _emit(fixtures={i.nodeid: sorted(getattr(i, "fixturenames", ())) for i in items})
    order = os.environ.get("RUNBRIEF_ORDER", "")
    if order == "reverse":
        files = {}
        for item in items:
            files.setdefault(item.nodeid.split("::")[0], []).append(item)
        items[:] = [i for f in reversed(list(files)) for i in files[f]]
    elif order.startswith("seed:"):
        random.Random(int(order[5:])).shuffle(items)

def pytest_collectreport(report):
    if report.failed:
        _set(report.nodeid or "<collection>", "error")

def pytest_runtest_logstart(nodeid, location):
    _emit(start=nodeid)

def pytest_runtest_logfinish(nodeid, location):
    _emit(end=nodeid)

@pytest.hookimpl(wrapper=True)
def pytest_runtest_protocol(item, nextitem):
    if _cov:
        _cov.switch_context(item.nodeid)
    if _LIMIT:
        signal.signal(signal.SIGALRM, _alarm)
        signal.setitimer(signal.ITIMER_REAL, _LIMIT)
    # ponytail: same random stream per test in every run, so random-driven flakiness gives the same
    # bytes each build; flakiness from time, threads or other RNGs (numpy, SystemRandom) is not covered
    random.seed(item.nodeid)
    urandom, os.urandom = os.urandom, random.Random(item.nodeid).randbytes
    try:
        return (yield)
    finally:
        os.urandom = urandom
        if _LIMIT:
            signal.setitimer(signal.ITIMER_REAL, 0)
        if _cov:
            _cov.switch_context("")

@pytest.hookimpl(wrapper=True, trylast=True)
def pytest_runtest_makereport(item, call):
    report = yield
    raised = call.excinfo is not None and not call.excinfo.errisinstance(pytest.skip.Exception)
    if raised:
        _raised.add((item.nodeid, call.when))
    if raised and not report.skipped and item.nodeid not in _failures:   # skipped: xfail
        e = call.excinfo
        kind = ("timeout" if e.errisinstance(RunbriefTimeout)
                else "assertion" if call.when == "call" and e.errisinstance((AssertionError, pytest.fail.Exception))
                else "error")
        _failures[item.nodeid] = kind
        # where it was raised: the innermost frame outside pytest itself (pytest.fail raises inside pytest)
        frames = [str(t.path) for t in e.traceback if "_pytest" not in str(t.path) and "/pytest/" not in str(t.path)]
        _emit(nodeid=item.nodeid, failure=kind, message=e.exconly()[:600], where=frames[-1] if frames else "")
    return report

_failures = {}
_raised = set()

def pytest_runtest_logreport(report):
    # nothing in pytest turns a raised exception into a pass; a hook that does is overruled
    if report.failed or (report.passed and (report.nodeid, report.when) in _raised):
        _set(report.nodeid, "failed" if report.when == "call" else "error")
    elif report.skipped:
        _set(report.nodeid, "skipped", keep=True)
    elif report.when == "call":
        _set(report.nodeid, "passed", keep=True)

def pytest_sessionfinish(session, exitstatus):
    if _cov:
        _cov.stop()
        data = _cov.get_data()
        out = {}
        for path in _cov_files:
            try:
                statements = _cov.analysis2(path)[1]
            except Exception:
                statements = None   # does not parse, or cannot be read
            lines = {}
            if path in data.measured_files():
                for line, ctxs in data.contexts_by_lineno(path).items():
                    lines[str(line)] = sorted(ctxs)   # '' is import time, outside any test
            out[path] = {"statements": statements, "lines": lines}
        _emit(coverage=out)
'''

_plugin_dir: str | None = None


def _plugin_path() -> str:
    global _plugin_dir
    if _plugin_dir is None:
        _plugin_dir = tempfile.mkdtemp(prefix="runbrief-plugin-")
        Path(_plugin_dir, "runbrief_pytest_plugin.py").write_text(PYTEST_PLUGIN)
    return _plugin_dir


KEEP_ENV = {"PATH", "LANG", "TMPDIR", "TZ", "TERM"}


@dataclass
class PytestRun:
    returncode: int | None        # None on timeout
    outcomes: dict[str, str]      # nodeid -> passed|failed|error|skipped
    seconds: float
    output: str
    failures: dict[str, str] = field(default_factory=dict)   # nodeid -> assertion|error|timeout
    messages: dict[str, str] = field(default_factory=dict)   # nodeid -> the exception text (first 600 chars)
    raised_in: dict[str, str] = field(default_factory=dict)  # nodeid -> file of the innermost non-pytest frame
    fixtures: dict[str, list[str]] = field(default_factory=dict)   # nodeid -> fixture names it uses
    coverage: dict[str, dict] = field(default_factory=dict)  # relpath -> {statements, lines {line: [nodeid or '']}}


def run_pytest(tree: str | Path, args: Sequence[str], *, python: str = sys.executable,
               timeout: float = 120.0, order: str = "", stop_first: bool = False,
               test_timeout: float | None = None, cover: Sequence[str] = ()) -> PytestRun:
    """Run pytest in `tree` with the runbrief plugin, network blocked, no bytecode, no cache.

    `order`: "" (as collected), "reverse" (file order reversed) or "seed:N" (shuffled).
    `test_timeout`: seconds before one test is stopped (failure kind "timeout"); `timeout`
    kills the whole run, and the test that was running is then reported as an error/timeout.
    `cover`: tree-relative files to measure per test (needs coverage in `python`'s env).
    The tree's own `src/` (if any) and root come first on sys.path, so an editable install
    elsewhere can never shadow the code under test.
    """
    tree = Path(tree)
    fd, report = tempfile.mkstemp(prefix="runbrief-report-", suffix=".jsonl")
    os.close(fd)
    path = [str(tree / "src")] if (tree / "src").is_dir() else []
    root = tree.resolve()
    # Only what Python and pytest need: tests written by the agent or the second opinion never see the user's
    # credentials (tokens, cloud keys) or home. The network block below is in-process only (a subprocess escapes it).
    env = {
        **{k: v for k, v in os.environ.items() if k in KEEP_ENV or k.startswith("LC_")},
        "HOME": tempfile.gettempdir(),
        "PYTHONPATH": os.pathsep.join(path + [str(tree), _plugin_path()]),
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTHONHASHSEED": "0",
        "RUNBRIEF_NO_NET": "1",
        "RUNBRIEF_ORDER": order,
        "RUNBRIEF_REPORT": report,
        "RUNBRIEF_TEST_TIMEOUT": str(test_timeout or ""),
        "RUNBRIEF_COVER": json.dumps([str(root / p) for p in cover]) if cover else "",
    }
    env.pop("VIRTUAL_ENV", None)
    cmd = [python, "-m", "pytest", "-q", "-p", "no:cacheprovider", "-p", "runbrief_pytest_plugin",
           *(["-x"] if stop_first else []), *args]
    started = time.monotonic()
    proc = subprocess.Popen(cmd, cwd=tree, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            text=True, start_new_session=True)
    try:
        out, _ = proc.communicate(timeout=timeout)
        code: int | None = proc.returncode
    except subprocess.TimeoutExpired:
        os.killpg(proc.pid, signal.SIGKILL)
        out, _ = proc.communicate()
        code = None
    seconds = time.monotonic() - started
    outcomes: dict[str, str] = {}
    failures: dict[str, str] = {}
    messages: dict[str, str] = {}
    raised_in: dict[str, str] = {}
    coverage: dict[str, dict] = {}
    fixtures: dict[str, list[str]] = {}
    running = None
    for line in Path(report).read_text().splitlines():
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue   # a line cut short by a kill
        if "start" in event:
            running = event["start"]
        elif "end" in event:
            running = None
        elif "outcome" in event:
            outcomes[event["nodeid"]] = event["outcome"]
        elif "failure" in event:
            failures[event["nodeid"]] = event["failure"]
            messages[event["nodeid"]] = event.get("message", "")
            raised_in[event["nodeid"]] = event.get("where", "")
        elif "fixtures" in event:
            fixtures.update(event["fixtures"])
        elif "coverage" in event:
            for file, cov in event["coverage"].items():
                coverage[Path(file).relative_to(root).as_posix()] = {
                    "statements": cov["statements"],
                    "lines": {int(k): v for k, v in cov["lines"].items()}}
    if code is None and running is not None:
        outcomes[running], failures[running] = "error", "timeout"
    os.unlink(report)
    return PytestRun(code, outcomes, seconds, out, failures=failures, messages=messages, raised_in=raised_in, coverage=coverage,
                     fixtures=fixtures)


TOOLS = ("pytest", "coverage")   # what every tested environment needs on top of the project's own


def python_for(tree: str | Path) -> str:
    """Interpreter for running a tree's tests: its dependencies plus TOOLS, never the project itself.

    Built once per (uv.lock, pyproject.toml, TOOLS) under ~/.cache/runbrief/envs; the project is
    imported from the tree under test through PYTHONPATH (see run_pytest). With uv.lock: the
    locked environment. Without: a venv with pyproject's declared dependencies (what
    `uv run --with pytest --with coverage` would give, but kept). Without uv: python3 on PATH.
    """
    tree = Path(tree)
    lock, pyproject = tree / "uv.lock", tree / "pyproject.toml"
    key = b"".join(p.read_bytes() for p in (lock, pyproject) if p.is_file()) + repr(TOOLS).encode()
    cache = (Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")) / "runbrief/envs"
             / hashlib.sha256(key).hexdigest()[:16])
    python = cache / "bin/python"
    if (cache / ".ready").exists():
        return str(python)
    if lock.is_file():   # failures raise: a wrong interpreter would turn into silent test failures
        subprocess.run(["uv", "sync", "--project", str(tree), "--frozen", "--no-install-project", "--quiet"],
                       check=True, env={**os.environ, "UV_PROJECT_ENVIRONMENT": str(cache)})
        subprocess.run(["uv", "pip", "install", "--python", str(python), "--quiet", *TOOLS], check=True)
    else:
        declared = tomllib.loads(pyproject.read_text()).get("project", {}).get("dependencies") \
            if pyproject.is_file() else None
        try:
            subprocess.run(["uv", "venv", "--quiet", "--allow-existing", str(cache)], check=True)
            subprocess.run(["uv", "pip", "install", "--python", str(python), "--quiet", *TOOLS,
                            *(["-r", str(pyproject)] if declared else [])], check=True)
        except (OSError, subprocess.CalledProcessError):
            python = Path(shutil.which("python3") or sys.executable)
            check = subprocess.run([str(python), "-c", "import " + ", ".join(TOOLS)], capture_output=True)
            if check.returncode:
                raise RuntimeError(f"no uv and {python} lacks {', '.join(TOOLS)}: cannot run the tests")
            return str(python)
    (cache / ".ready").touch()
    return str(python)


_IGNORE = shutil.ignore_patterns(".venv", ".git", "__pycache__", ".pytest_cache", "*.pyc", ".coverage*")


def copy_tree(src: str | Path, dst: str | Path) -> Path:
    """Copy a working directory without environments, caches or bytecode. Not for trees exported
    from git: there every file is committed content (run() copies those exactly)."""
    shutil.copytree(src, dst, ignore=_IGNORE, symlinks=True)
    return Path(dst)


# ---------------------------------------------------------------- run

def baselines(tree: str | Path, selections: Iterable[tuple[str, ...]], *, python: str = sys.executable,
              timeout: float = 60.0, test_timeout: float | None = None, stop_first: bool = False,
              workers: int | None = None) -> dict[tuple[str, ...], set[str] | None]:
    """Each selection run on the unmutated tree: the tests that pass, or None when none does
    (or, with stop_first, when any test fails). Runs in `tree` itself, which it does not change."""
    def one(sel):
        r = run_pytest(tree, sel, python=python, timeout=timeout, stop_first=stop_first, test_timeout=test_timeout)
        ok = {k for k, v in r.outcomes.items() if v == "passed"}
        return sel, ok if ok and (r.returncode == 0 or not stop_first) else None
    sels = sorted(set(selections))
    if not sels:
        return {}
    with ThreadPoolExecutor(max(1, min(workers or os.cpu_count() or 2, len(sels)))) as pool:
        return dict(pool.map(one, sels))


def run(repo_dir: str | Path, mutants: Sequence[Mutant],
        test_selector: Sequence[str] | Callable[[Mutant], Sequence[str]],
        timeout: float = 60.0, *, python: str = sys.executable,
        workers: int | None = None, stop_first: bool = True, baseline: bool = True,
        passes: dict[tuple[str, ...], set[str] | None] | None = None,
        test_timeout: float | None = None) -> list[MutantResult]:
    """Run each mutant against its selected tests, in parallel exact copies of `repo_dir`.

    `test_selector` is a list of pytest args (nodeids or files) or a function giving one per
    mutant. Each distinct selection first runs on the unmutated tree. With `stop_first` (pytest
    -x) it must pass entirely, else its mutants are `invalid`, since "killed" would be a lie.
    Without, every selected test runs and killed_by names exactly the tests that passed
    unmutated and do not pass mutated (a test that fails either way kills nothing); a selection
    with no passing test is `invalid`. `baseline=False` skips the unmutated run; `passes` gives
    its result (see baselines) when the caller already has it. `test_timeout` stops one test;
    a mutant caught only by tests stopped that way is a `timeout`.
    Results come back in the order of `mutants`.
    """
    repo_dir = Path(repo_dir)
    select = test_selector if callable(test_selector) else (lambda m: test_selector)
    if not mutants:
        return []
    workers = max(1, min(workers or os.cpu_count() or 2, len(mutants)))
    scratch = Path(tempfile.mkdtemp(prefix="runbrief-mutate-"))
    try:
        copies: queue.Queue[Path] = queue.Queue()
        for i in range(workers):
            shutil.copytree(repo_dir, scratch / f"w{i}", symlinks=True)
            copies.put(scratch / f"w{i}")

        if baseline and passes is None:
            passes = baselines(scratch / "w0", (tuple(select(m)) for m in mutants), python=python,
                               timeout=timeout * 3, test_timeout=test_timeout, stop_first=stop_first, workers=workers)

        def one(m: Mutant) -> MutantResult:
            sel = tuple(select(m))
            if baseline and not passes.get(sel):
                return MutantResult(m.id, "invalid")
            try:
                compile(m.source, m.path, "exec")
            except SyntaxError:
                return MutantResult(m.id, "invalid")
            tree = copies.get()
            target = tree / m.path
            if target.is_symlink():   # never write through a link: it may lead out of the tree
                copies.put(tree)
                return MutantResult(m.id, "invalid")
            original = target.read_bytes()
            try:
                encoding = tokenize.detect_encoding(iter(original.splitlines(keepends=True)).__next__)[0]
                target.write_bytes(m.source.encode(encoding))   # the file's own encoding, as Python reads it
                r = run_pytest(tree, sel, python=python, timeout=timeout, stop_first=stop_first,
                               test_timeout=test_timeout)
            except (SyntaxError, UnicodeEncodeError, LookupError):
                return MutantResult(m.id, "invalid")
            finally:
                target.write_bytes(original)
                copies.put(tree)
            if baseline and not stop_first:
                bad = sorted(t for t in passes[sel] if r.outcomes.get(t) != "passed")
            else:
                bad = sorted(k for k, v in r.outcomes.items() if v in ("failed", "error"))
            if r.returncode is None or (bad and all(r.failures.get(t) == "timeout" for t in bad)):
                status = "timeout"
            elif r.returncode not in (0, 1, 2):
                status = "invalid"
            elif bad:
                status = "killed"
            elif r.returncode == 0 or (baseline and not stop_first):
                status = "survived"
            elif r.returncode == 1:
                status = "killed"
            else:
                status = "invalid"
            return MutantResult(m.id, status, bad if status in ("killed", "timeout") else [], round(r.seconds, 3))

        # longest selections first, so the slowest runs do not start last; results in the order given
        order = sorted(range(len(mutants)), key=lambda i: -len(select(mutants[i])))
        with ThreadPoolExecutor(workers) as pool:
            done = dict(zip(order, pool.map(one, [mutants[i] for i in order])))
        return [done[i] for i in range(len(mutants))]
    finally:
        shutil.rmtree(scratch, ignore_errors=True)


def to_json(mutants: Sequence[Mutant]) -> str:
    """Canonical serialisation, used to prove byte-identical output."""
    return json.dumps([asdict(m) for m in mutants], sort_keys=True, ensure_ascii=False)

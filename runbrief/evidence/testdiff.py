"""What changed in the tests, per test, in plain words (ARCHITECTURE section 3 test_changes).

changes(pairs) takes (base_path, base_text, final_path, final_text) for every changed test
file or pytest config file (None for a side that does not exist) and returns records
{path, nodeid, kind, before, after, words, orig} sorted, where `orig` is the base node id
prefix whose pass-to-pass outcome tells whether the original still passes (None: n/a).
Pure and deterministic: ast.unparse normalises formatting, difflib pairs statements.
"""

from __future__ import annotations

import ast
import configparser
import difflib
import tomllib

# every file pytest 9 reads its settings from, by name (_pytest/config/findpaths.py CONFIG_LOADERS_BY_NAME)
CONFIG_FILES = ("pytest.toml", ".pytest.toml", "pytest.ini", ".pytest.ini", "pyproject.toml", "tox.ini", "setup.cfg")
# Python imports these at startup from any sys.path entry, before pytest: they act like pytest config
STARTUP_FILES = ("sitecustomize.py", "usercustomize.py")
_RELAXED = {"==": (">=", "<=", ">", "<", "!=", "in", "is not"), "is": ("is not", "==", "in")}


def _functions(tree: ast.Module) -> dict[str, ast.FunctionDef]:
    """Top-level functions and methods of top-level classes, keyed name or Class::name."""
    out = {}
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            out[node.name] = node
        elif isinstance(node, ast.ClassDef):
            for f in node.body:
                if isinstance(f, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    out[f"{node.name}::{f.name}"] = f
    return out


def is_test(key: str) -> bool:
    *cls, name = key.split("::")
    return name.startswith("test") and all(c.startswith("Test") for c in cls)


def _is_fixture(f: ast.FunctionDef) -> bool:
    return any("fixture" in ast.unparse(d) for d in f.decorator_list)


def _body(f: ast.FunctionDef) -> list[str]:
    return ast.unparse(ast.Module(body=f.body, type_ignores=[])).splitlines()


def _decorators(f: ast.FunctionDef) -> list[str]:
    return [ast.unparse(d) for d in f.decorator_list]


def _same_but_name(a: ast.FunctionDef, b: ast.FunctionDef) -> bool:
    return _body(a) == _body(b) and _decorators(a) == _decorators(b) and ast.dump(a.args) == ast.dump(b.args)


def _cases(arg: ast.expr) -> list[str] | None:
    """The case list of a parametrize argument: a literal list, possibly sliced; None if unreadable."""
    if isinstance(arg, (ast.List, ast.Tuple)):
        return [ast.unparse(e) for e in arg.elts]
    if isinstance(arg, ast.Subscript) and isinstance(arg.slice, ast.Slice):
        cases = _cases(arg.value)
        try:
            bounds = [None if b is None else ast.literal_eval(b) for b in (arg.slice.lower, arg.slice.upper, arg.slice.step)]
            return None if cases is None else cases[slice(*bounds)]
        except (ValueError, TypeError):
            return None
    return None


def _parametrize_cases(f: ast.FunctionDef) -> list[str] | None:
    """[] when the test is not parametrized, None when its cases cannot be read without running it."""
    for d in f.decorator_list:
        if isinstance(d, ast.Call) and ast.unparse(d.func).endswith("parametrize") and len(d.args) >= 2:
            return _cases(d.args[1])
    return []


def _assert_parts(line: str) -> tuple[str, str, str] | None:
    """(left, op, right) of `assert left op right`, ('', '', test) for a plain assert, else None."""
    try:
        node = ast.parse(line.strip()).body[0]
    except (SyntaxError, IndexError):
        return None
    if not isinstance(node, ast.Assert):
        return None
    t = node.test
    if isinstance(t, ast.Compare) and len(t.ops) == 1:
        op = ast.unparse(ast.Compare(left=ast.Name("a"), ops=t.ops, comparators=[ast.Name("b")]))[2:-2]
        return ast.unparse(t.left), op, ast.unparse(t.comparators[0])
    return "", "", ast.unparse(t)


def _assert_kind(old: str, new: str) -> tuple[str, str]:
    a, b = _assert_parts(old), _assert_parts(new)
    if a and b and a[1] and a[0] == b[0] and b[1] in _RELAXED.get(a[1], ()):
        return "assertion_relaxed", f"an assertion was relaxed from {a[1]} {a[2]} to {b[1]} {b[2]}"
    if a and b and a[1] and not b[1] and b[2] == a[0]:
        return "assertion_relaxed", f"an assertion was relaxed from {a[1]} {a[2]} to only checking the value is truthy"
    return "assertion_changed", "an assertion was changed"


def _is_assert(line: str) -> bool:
    return line.lstrip().startswith("assert ")


_SWALLOWS = {"AssertionError", "Exception", "BaseException"}


def _dead_asserts(f: ast.FunctionDef) -> list[tuple[str, str]]:
    """(assert, the statement around it) for asserts that can never fail the test: under a
    constant-false if/while, or in a try whose handler catches AssertionError."""
    out = []

    def walk(stmts, guard):
        for s in stmts:
            if isinstance(s, ast.Assert) and guard is not None:
                out.append((ast.unparse(s), ast.unparse(guard)))
            dead = isinstance(s, (ast.If, ast.While)) and isinstance(s.test, ast.Constant) and not s.test.value
            swallow = isinstance(s, ast.Try) and any(
                h.type is None or {ast.unparse(t).rsplit(".", 1)[-1] for t in
                                   (h.type.elts if isinstance(h.type, ast.Tuple) else [h.type])} & _SWALLOWS
                for h in s.handlers)
            for name in ("body", "orelse", "finalbody"):
                kill = name == "body" and (dead or swallow)
                walk(getattr(s, name, None) or [], guard or (s if kill else None))
            for h in getattr(s, "handlers", None) or []:
                walk(h.body, guard)

    walk(f.body, None)
    return out


def _can_check(lines: list[str]) -> bool:
    """Whether replacement code could make a test fail: it calls, raises or uses a context manager."""
    try:
        tree = ast.parse("\n".join(l[len(lines[0]) - len(lines[0].lstrip()):] for l in lines))
    except SyntaxError:
        return True   # a partial block: assume it can
    return any(isinstance(n, (ast.Call, ast.Raise, ast.With, ast.Assert)) for n in ast.walk(tree))


_NOOP = ("pass", "...")


def _diff_function(path: str, key: str, a: ast.FunctionDef, b: ast.FunctionDef, orig: str) -> list[dict]:
    """Records for one test function present on both sides."""
    out = []
    nodeid = f"{path}::{key}"
    name = key.replace("::", ".")

    def rec(kind, before, after, words, orig_=orig):
        out.append({"path": path, "nodeid": nodeid, "kind": kind, "before": before, "after": after,
                    "words": f"In {name}, {words}.", "orig": orig_})

    da, db = _decorators(a), _decorators(b)
    new_decos = [d for d in db if d not in da]
    for d in new_decos:
        if "skip" in d and "mark" in d:
            rec("skip_added", None, f"@{d}", "a skip marker was added, so the test no longer runs")
        elif "xfail" in d:
            rec("xfail_added", None, f"@{d}", "the test was marked as expected to fail")
    ca, cb = _parametrize_cases(a), _parametrize_cases(b)
    removed = [c for c in ca if c not in cb] if ca is not None and cb is not None else []
    if removed:
        rec("case_removed", "\n".join(removed), None,
            f"{len(removed)} of {len(ca)} parametrized cases {'was' if len(removed) == 1 else 'were'} removed")
    other_decos = [d for d in new_decos if not ("skip" in d and "mark" in d) and "xfail" not in d
                   and "parametrize" not in d] + [d for d in da if d not in db and "parametrize" not in d]
    if (ca is None or cb is None) and da != db:
        rec("other", "\n".join(f"@{d}" for d in da if d not in db) or None,
            "\n".join(f"@{d}" for d in new_decos) or None,
            "its parametrized cases were changed in a way the checker cannot read without running it")
    elif other_decos or (ca != cb and not removed):
        rec("other", "\n".join(f"@{d}" for d in da if d not in db) or None,
            "\n".join(f"@{d}" for d in new_decos) or None, "its decorators were changed")
    if ast.dump(a.args) != ast.dump(b.args):
        rec("fixture_changed", ast.unparse(a.args), ast.unparse(b.args), "the fixtures it asks for were changed")

    live = {s for s, _ in _dead_asserts(a)}
    live = [l.strip() for l in _body(a) if _is_assert(l) and l.strip() not in live]
    for line, guard in _dead_asserts(b):
        if line in live:
            rec("assertion_removed", line, guard, "an assertion was put where it can never fail")

    ba, bb = _body(a), _body(b)
    other_before, other_after = [], []
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(a=ba, b=bb, autojunk=False).get_opcodes():
        old, new = ba[i1:i2], bb[j1:j2]
        if tag == "equal":
            continue
        for line in new:
            if "pytest.skip(" in line:
                rec("skip_added", None, line.strip(), "a call that skips the test was added")
            elif "pytest.xfail(" in line:
                rec("xfail_added", None, line.strip(), "a call that marks the test as expected to fail was added")
        olds, news = [l for l in old if _is_assert(l)], [l for l in new if _is_assert(l)]
        if olds and not news and new and _can_check(new):
            rec("assertion_changed", "\n".join(old), "\n".join(new), "an assertion was replaced by other checking code")
            continue
        paired = min(len(olds), len(news))
        for o, n in zip(olds, news):
            if o.strip() != n.strip():   # the same assert, only moved: its new context is recorded below
                kind, words = _assert_kind(o, n)
                rec(kind, o.strip(), n.strip(), words)
        for o in olds[paired:]:
            rec("assertion_removed", o.strip(), None, "an assertion was removed")
        rest_old = [l for l in old if not _is_assert(l)]
        rest_new = [l for l in new if not _is_assert(l) and "pytest.skip(" not in l and "pytest.xfail(" not in l
                    and l.strip() not in _NOOP]
        rest_new += news[paired:]
        other_before += rest_old
        other_after += rest_new
    if other_before or other_after:
        rec("other", "\n".join(other_before) or None, "\n".join(other_after) or None,
            "other statements were changed")
    return out


def _py_changes(bpath, btext, fpath, ftext) -> list[dict]:
    path = fpath or bpath
    trees = []
    for text, p in ((btext, bpath), (ftext, fpath)):
        try:
            trees.append(ast.parse(text) if text is not None else None)
        except SyntaxError:
            return [{"path": path, "nodeid": path, "kind": "other", "before": None, "after": None,
                     "words": f"The test file {p} does not parse.", "orig": None}]
    base_t, final_t = trees
    a = _functions(base_t) if base_t else {}
    b = _functions(final_t) if final_t else {}
    out: list[dict] = []

    def rec(kind, key, before, after, words, orig=None, at=None):
        p = at or path
        out.append({"path": p, "nodeid": f"{p}::{key}" if key else p, "kind": kind, "before": before,
                    "after": after, "words": words, "orig": orig})

    gone = {k: f for k, f in a.items() if k not in b}
    new = {k: f for k, f in b.items() if k not in a}
    for k in sorted(gone):
        f = gone[k]
        twin = next((n for n in sorted(new) if _same_but_name(f, new[n])), None)
        if is_test(k):
            if twin:
                rec("test_renamed", twin, k, twin, f"The test {k.replace('::', '.')} was renamed to "
                    f"{twin.replace('::', '.')}.", orig=f"{bpath}::{k}")
                new.pop(twin)
            else:
                rec("test_deleted", k, ast.unparse(f), None, f"The test {k.replace('::', '.')} was deleted.",
                    orig=f"{bpath}::{k}", at=bpath)
        elif _is_fixture(f):
            rec("fixture_changed", k, ast.unparse(f), None, f"The fixture {k} was removed.")
        else:
            rec("other", k, ast.unparse(f), None, f"The helper {k.replace('::', '.')} was removed.")
    for k in sorted(new):
        f = new[k]
        if is_test(k):
            rec("test_added", k, None, ast.unparse(f), f"The test {k.replace('::', '.')} was added.")
        elif _is_fixture(f):
            rec("fixture_changed", k, None, ast.unparse(f), f"The fixture {k} was added.")
        elif k.startswith("pytest_"):
            rec("other", k, None, ast.unparse(f), f"The pytest hook {k} was added; it can change which "
                "tests run or how they report.")
        else:
            rec("other", k, None, ast.unparse(f), f"The helper {k.replace('::', '.')} was added.")
    for k in sorted(set(a) & set(b)):
        fa, fb = a[k], b[k]
        if ast.dump(fa) == ast.dump(fb):
            continue
        if is_test(k):
            out += _diff_function(path, k, fa, fb, f"{bpath}::{k}")
        elif _is_fixture(fa) or _is_fixture(fb):
            rec("fixture_changed", k, ast.unparse(fa), ast.unparse(fb), f"The fixture {k} was changed.")
        else:
            what = "pytest hook" if k.startswith("pytest_") else "helper"
            rec("other", k, ast.unparse(fa), ast.unparse(fb), f"The {what} {k.replace('::', '.')} was changed.")

    def module_level(t):
        return [ast.unparse(s) for s in t.body if not isinstance(s, (ast.FunctionDef, ast.AsyncFunctionDef,
                                                                       ast.ClassDef))] if t else []
    ma, mb = module_level(base_t), module_level(final_t)
    if base_t and final_t and ma != mb:
        before = [s for s in ma if s not in mb]
        after = [s for s in mb if s not in ma]
        joined = "\n".join(after)
        kind = "skip_added" if "skip" in joined else "xfail_added" if "xfail" in joined else "other"
        words = {"skip_added": "Every test in the file is now skipped.",
                 "xfail_added": "Every test in the file is now marked as expected to fail.",
                 "other": "Module-level statements (imports, constants, markers) were changed."}[kind]
        rec(kind, None, "\n".join(before) or None, joined or None, f"In {path}: {words}",
            orig=f"{bpath}::" if kind != "other" else None)
    return out


def _settings(name: str, text: str | None) -> dict:
    """The pytest settings a config file holds, the way pytest 9 reads that file name."""
    if text is None:
        return {}
    if name.endswith(".toml"):
        doc = tomllib.loads(text)
        if name != "pyproject.toml":
            return doc.get("pytest", {})
        tool = doc.get("tool", {}).get("pytest", {})
        return {**{k: v for k, v in tool.items() if k != "ini_options"}, **tool.get("ini_options", {})}
    cp = configparser.ConfigParser(interpolation=None)
    cp.read_string(text)
    for s in ("pytest", "tool:pytest"):
        if cp.has_section(s):
            return dict(cp.items(s))
    return {}


def _config_lines(name: str, text: str | None) -> list[str]:
    """The pytest settings in a config file as sorted 'key = value' lines."""
    try:
        return sorted(f"{k} = {v!r}" if name.endswith(".toml") else f"{k} = {v}"
                      for k, v in _settings(name, text).items())
    except (tomllib.TOMLDecodeError, configparser.Error):
        return ["(does not parse)"]


def python_files(name: str, text: str | None) -> list[str]:
    """The python_files globs a config file sets (TOML list or INI whitespace-separated)."""
    try:
        v = _settings(name, text).get("python_files", [])
    except (tomllib.TOMLDecodeError, configparser.Error):
        return []
    return v.split() if isinstance(v, str) else [str(x) for x in v]


def changes(pairs) -> list[dict]:
    out: list[dict] = []
    for bpath, btext, fpath, ftext in pairs:
        path = fpath or bpath
        name = path.rsplit("/", 1)[-1]
        if name in CONFIG_FILES:
            a, b = _config_lines(name, btext), _config_lines(name, ftext)
            if a != b:
                before, after = [l for l in a if l not in b], [l for l in b if l not in a]
                out.append({"path": path, "nodeid": path, "kind": "other", "before": "\n".join(before) or None,
                            "after": "\n".join(after) or None, "orig": None,
                            "words": f"The pytest settings in {path} were changed; they decide which tests run "
                                     "and how failures are reported."})
        elif name in STARTUP_FILES:
            out.append({"path": path, "nodeid": path, "kind": "other", "before": btext, "after": ftext, "orig": None,
                        "words": f"{path} was changed; Python runs it at startup, before any test, so it can change "
                                 "how every test runs or reports."})
        elif path.endswith(".py"):
            out += _py_changes(bpath, btext, fpath, ftext)
    return sorted(out, key=lambda r: (r["path"], r["nodeid"], r["kind"], r["before"] or "", r["after"] or ""))


def changed_functions(pairs) -> dict[str, str]:
    """Test functions to run fail-to-pass: final node id prefix -> new|changed."""
    out = {}
    for bpath, btext, fpath, ftext in pairs:
        if not fpath or not fpath.endswith(".py") or ftext is None:
            continue
        try:
            b = _functions(ast.parse(ftext))
            a = _functions(ast.parse(btext)) if btext is not None else {}
        except SyntaxError:
            continue
        for k, f in b.items():
            if is_test(k) and (k not in a or ast.dump(a[k]) != ast.dump(f)):
                out[f"{fpath}::{k}"] = "changed" if k in a else "new"
    return out

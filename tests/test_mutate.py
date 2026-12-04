import ast
import re
import textwrap

import pytest

from runbrief.evidence import mutate

pytestmark = pytest.mark.slow   # engine runs pytest on real code: `make test` skips it, `make test-all` runs it

SOURCE = textwrap.dedent('''\
    """Module docstring stays."""
    LIMIT: int = 10


    def check(amount, items, flag=True, name="x", scale=None):
        """Function docstring stays."""
        total = amount + 1
        total += 2
        if amount < LIMIT and flag:
            log("small")
        if not items:
            raise ValueError("empty")
        for item in items:
            if item is None:
                continue
            if item == 0:
                break
        return total * 2  # comment kept
    ''')
ALL = range(1, 100)


def by_operator(mutants):
    out = {}
    for m in mutants:
        out.setdefault(m.operator, []).append(m)
    return out


def changed_line(m):
    """The single original line a mutant changed, and what it became."""
    old, new = SOURCE.splitlines(), m.source.splitlines()
    diff = [(a, b) for a, b in zip(old, new) if a != b]
    assert len(old) == len(new) and len(diff) == 1, m.id
    return diff[0]


def test_same_input_gives_byte_identical_output():
    a = mutate.to_json(mutate.generate(SOURCE, "pkg/mod.py", ALL))
    b = mutate.to_json(mutate.generate(SOURCE, "pkg/mod.py", list(reversed(ALL))))
    assert a == b


def test_every_operator_fires_once_or_more():
    ops = by_operator(mutate.generate(SOURCE, "pkg/mod.py", ALL))
    assert set(ops) == set(mutate.OPERATORS)


@pytest.mark.parametrize("operator, line, before, after", [
    ("comparison", 9, "amount < LIMIT", "(amount >= LIMIT)"),
    ("boundary", 9, "amount < LIMIT", "(amount <= LIMIT)"),
    ("arithmetic", 7, "amount + 1", "(amount - 1)"),
    ("arithmetic", 8, "total += 2", "total -= 2"),
    ("boolean", 9, "amount < LIMIT and flag", "(amount < LIMIT or flag)"),
    ("not_inserted", 9, "if amount < LIMIT and flag:", "if (not (amount < LIMIT and flag)):"),
    ("not_removed", 11, "if not items:", "if (items):"),
    ("constant", 7, "amount + 1", "amount + (0)"),
    ("constant", 12, 'ValueError("empty")', "ValueError((''))"),
    ("return_none", 18, "return total * 2", "return None"),
    ("statement_deleted", 7, "total = amount + 1", "pass"),
    ("statement_deleted", 10, 'log("small")', "pass"),
    ("break_continue", 15, "continue", "break"),
    ("break_continue", 17, "break", "continue"),
    ("raise_removed", 12, 'raise ValueError("empty")', "pass"),
    ("default_argument", 5, "flag=True", "flag=(False)"),
    ("default_argument", 5, 'name="x"', "name=('')"),
])
def test_operator_splices_only_its_node(operator, line, before, after):
    mutants = [m for m in mutate.generate(SOURCE, "pkg/mod.py", [line]) if m.operator == operator]
    hits = [changed_line(m) for m in mutants if changed_line(m)[1] == changed_line(m)[0].replace(before, after, 1)]
    assert hits, [changed_line(m) for m in mutants]
    for m in mutants:
        ast.parse(m.source)
        assert m.line == line


def test_line_restriction():
    mutants = mutate.generate(SOURCE, "pkg/mod.py", [9])
    assert mutants and {m.line for m in mutants} == {9}
    assert mutate.generate(SOURCE, "pkg/mod.py", []) == []
    assert mutate.generate(SOURCE, "pkg/mod.py", [3, 4]) == []  # blank lines


def test_docstrings_annotations_and_comments_are_left_alone():
    mutants = mutate.generate(SOURCE, "pkg/mod.py", ALL)
    assert not [m for m in mutants if m.line in (1, 6)]
    assert {m.source.splitlines()[1] for m in mutants if m.line == 2} == {"LIMIT: int = (11)", "pass"}
    assert all("# comment kept" in m.source for m in mutants if m.line != 18)


def test_unicode_offsets_are_bytes():
    src = 'def f(x):\n    return "éé" if x > 1 else "z"\n'
    mutants = mutate.generate(src, "u.py", [2])
    cmp = [m for m in mutants if m.operator == "comparison"]
    assert cmp and cmp[0].source == 'def f(x):\n    return "éé" if (x <= 1) else "z"\n'


def test_ids_are_unique_and_stable():
    mutants = mutate.generate(SOURCE, "pkg/mod.py", ALL)
    ids = [m.id for m in mutants]
    assert len(ids) == len(set(ids))
    assert "pkg/mod.py:9:7:comparison:1" in ids
    assert len({m.source for m in mutants}) == len(mutants)


def test_words_are_plain():
    """ARCHITECTURE section 5 surface rule: no backticks, slashes, identifiers, calls or file names."""
    bad = re.compile(r"`|/|\w_\w|\(\)|\.py")
    for m in mutate.generate(SOURCE, "pkg/mod.py", ALL):
        assert m.words and not bad.search(m.words), m.words


# ---------------------------------------------------------------- run()

PKG = textwrap.dedent('''\
    def clamp(x, hi):
        if x > hi:
            return hi
        return x


    def spin(n):
        while n > 0:
            n -= 1
        return n
    ''')
TESTS = textwrap.dedent('''\
    from calc import clamp, spin

    def test_clamp_high():
        assert clamp(5, 3) == 3

    def test_spin():
        assert spin(3) == 0
    ''')


@pytest.fixture
def repo(tmp_path):
    (tmp_path / "src/calc").mkdir(parents=True)
    (tmp_path / "src/calc/__init__.py").write_text(PKG)
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests/test_calc.py").write_text(TESTS)
    return tmp_path


def test_run_reports_killed_survived_timeout(repo):
    path = "src/calc/__init__.py"
    mutants = {m.id: m for m in mutate.generate(PKG, path, [2, 4, 9])}
    results = {r.id: r for r in mutate.run(repo, list(mutants.values()), ["tests"], timeout=5, workers=4)}
    status = lambda op, line: {results[i].status for i, m in mutants.items() if m.operator == op and m.line == line}
    # x > hi -> x >= hi: clamp(5, 3) still 3, so the tests miss it
    assert status("boundary", 2) == {"survived"}
    # x > hi -> x <= hi: clamp(5, 3) returns 5
    killed = [results[i] for i, m in mutants.items() if m.operator == "comparison" and m.line == 2]
    assert killed[0].status == "killed" and killed[0].killed_by == ["tests/test_calc.py::test_clamp_high"]
    # n -= 1 -> n += 1 never ends
    assert status("arithmetic", 9) == {"timeout"}
    # the tree on disk is untouched
    assert (repo / path).read_text() == PKG


def test_run_marks_everything_invalid_when_tests_fail_unmutated(repo):
    (repo / "tests/test_calc.py").write_text(TESTS + "\ndef test_broken():\n    assert False\n")
    mutants = mutate.generate(PKG, "src/calc/__init__.py", [2])
    assert {r.status for r in mutate.run(repo, mutants, ["tests"], timeout=5)} == {"invalid"}


def test_run_uses_a_per_mutant_selector(repo):
    mutants = mutate.generate(PKG, "src/calc/__init__.py", [2])
    results = mutate.run(repo, mutants, lambda m: ["tests/test_calc.py::test_spin"], timeout=5)
    assert {r.status for r in results} == {"survived"}


def test_run_pytest_blocks_network(tmp_path):
    (tmp_path / "test_net.py").write_text(
        "import socket, pytest\n"
        "def test_dns():\n    with pytest.raises(OSError):\n        socket.getaddrinfo('example.com', 80)\n"
        "def test_connect():\n    s = socket.socket()\n    with pytest.raises(OSError):\n        s.connect(('127.0.0.1', 9))\n")
    r = mutate.run_pytest(tmp_path, ["test_net.py"])
    assert r.returncode == 0, r.output
    assert r.outcomes == {"test_net.py::test_connect": "passed", "test_net.py::test_dns": "passed"}

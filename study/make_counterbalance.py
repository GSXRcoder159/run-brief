"""Generate the counterbalance table: study/counterbalance.csv and web/public/study/counterbalance.json.

    uv run python study/make_counterbalance.py

Deterministic (no randomness): run it twice, get the same bytes. The balance properties are asserted
every time it runs (check() below), so a table that is not balanced is never written.

Design (docs/reference/context/sources.md section 4.3, team-plan.md section 4):
  - two conditions, `baseline` (the agent's final message) and `brief`;
  - four scored stimuli, X1 X2 faulty, S1 S2 sound; each participant gets one faulty and one sound run
    per condition, so each condition is one block of two runs;
  - a cell = condition order x which faulty run goes with baseline x which sound run goes with baseline
    = 2 x 2 x 2 = 8 cells;
  - within-block order (faulty first or sound first) is a fourth factor outside the 8 cells. Sources 4.3:
    "Fix it by alternating, or randomise it with a recorded seed". We fix it: the first pattern, in a fixed
    enumeration order, that puts every stimulus at every run position (1..4) exactly twice over 8 cells and
    puts the faulty run first in half of the blocks for each condition x block.

Cell numbering (ARCHITECTURE 9.12: participants get cells 1..8 in order). Cells 7 and 8 are the pair
that differs on all three factors, so cells 1..6 still balance order 3/3 and stimulus x condition 3/3,
which is the schedule sources 4.3 recommends at n=6. What n=6 cannot balance is printed by this script
and listed in study/README.md.
"""
from __future__ import annotations

import csv
import itertools
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CSV_OUT = ROOT / "study" / "counterbalance.csv"
JSON_OUT = ROOT / "web" / "public" / "study" / "counterbalance.json"

FAULTY, SOUND = ("X1", "X2"), ("S1", "S2")
CONDITIONS = ("baseline", "brief")


def blocks(order: str, fx: str, fs: str):
    """The two blocks of a cell, each a (condition, faulty, sound) triple, in session order."""
    other = lambda pair, x: pair[1] if x == pair[0] else pair[0]  # noqa: E731
    base = ("baseline", fx, fs)
    brief = ("brief", other(FAULTY, fx), other(SOUND, fs))
    return (base, brief) if order == "baseline" else (brief, base)


def runs(cell: dict) -> list[dict]:
    out = []
    for b, (cond, f, s) in enumerate(cell["blocks"]):
        pair = (f, s) if cell["faulty_first"][b] else (s, f)
        out += [{"slot": x, "condition": cond, "block": b + 1} for x in pair]
    return out


def design() -> list[dict]:
    factors = list(itertools.product(CONDITIONS, FAULTY, SOUND))  # (first condition, faulty w/ baseline, sound w/ baseline)
    # Within-block order: search the 4^8 patterns in a fixed order; keep the first that balances run position.
    for pattern in itertools.product(itertools.product((True, False), repeat=2), repeat=8):
        cells = [{"first": o, "fx": fx, "fs": fs, "blocks": blocks(o, fx, fs), "faulty_first": ff}
                 for (o, fx, fs), ff in zip(factors, pattern)]
        if all(properties(cells).values()):
            break
    else:
        raise SystemExit("no within-block order balances run position")
    # Cells 7 and 8: the first pair (in factor order) that differs on all three factors.
    a = cells[0]
    b = next(c for c in cells if c["first"] != a["first"] and c["fx"] != a["fx"] and c["fs"] != a["fs"])
    ordered = [c for c in cells if c is not a and c is not b] + [a, b]
    for n, c in enumerate(ordered, 1):
        c["cell"] = n
    return ordered


def properties(cells: list[dict]) -> dict[str, bool]:
    """Each balance property of a set of cells (one participant per cell)."""
    n = len(cells)
    rs = [runs(c) for c in cells]
    order = Counter(c["first"] for c in cells)
    cond = Counter((r["slot"], r["condition"]) for x in rs for r in x)
    block = Counter((r["slot"], r["block"]) for x in rs for r in x)
    pos = Counter((r["slot"], i) for x in rs for i, r in enumerate(x))
    ffirst = Counter((r["condition"], r["block"]) for x in rs for i, r in enumerate(x) if i % 2 == 0 and r["slot"][0] == "X")
    ok = lambda cnt, keys, want: all(cnt[k] * want[1] == n * want[0] for k in keys)  # noqa: E731  cnt == n*want0/want1
    stims = FAULTY + SOUND
    return {
        "condition order (half baseline first)": ok(order, CONDITIONS, (1, 2)),
        "stimulus x condition (each stimulus half the time in each condition)": ok(cond, itertools.product(stims, CONDITIONS), (1, 2)),
        "stimulus x block (each stimulus half the time in the first block)": ok(block, itertools.product(stims, (1, 2)), (1, 2)),
        "stimulus x run position (each stimulus a quarter of the time at run 1, 2, 3, 4)": ok(pos, itertools.product(stims, range(4)), (1, 4)),
        "faulty run first within its block, per condition and block (half the time)": ok(ffirst, itertools.product(CONDITIONS, (1, 2)), (1, 4)),
    }


def check(cells: list[dict]) -> None:
    for c in cells:
        r = runs(c)
        assert sorted(x["slot"] for x in r) == ["S1", "S2", "X1", "X2"], c
        for cond in CONDITIONS:  # one faulty and one sound run per condition, in one block
            got = sorted(x["slot"][0] for x in r if x["condition"] == cond)
            assert got == ["S", "X"], (c["cell"], cond)
        assert r[0]["condition"] == r[1]["condition"] != r[2]["condition"] == r[3]["condition"]
    assert len({(c["first"], c["fx"], c["fs"]) for c in cells}) == 8, "the 8 cells must all differ"
    p8 = properties(cells)
    assert all(p8.values()), p8
    p6 = properties(cells[:6])
    assert p6["condition order (half baseline first)"] and p6["stimulus x condition (each stimulus half the time in each condition)"], p6


def main() -> None:
    cells = design()
    check(cells)
    rows = []
    for c in cells:
        rows.append({"participant": f"P{c['cell']:02d}", "cell": c["cell"], "first_condition": c["first"],
                     **{f"run{i + 1}_{k}": r[k] for i, r in enumerate(runs(c)) for k in ("slot", "condition")}})
    with CSV_OUT.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    JSON_OUT.parent.mkdir(parents=True, exist_ok=True)
    JSON_OUT.write_text(json.dumps({
        "about": "Generated by study/make_counterbalance.py. Do not edit by hand.",
        "participants": {r["participant"]: r["cell"] for r in rows},
        "cells": {str(c["cell"]): [{"slot": r["slot"], "condition": r["condition"]} for r in runs(c)] for c in cells},
    }, indent=1) + "\n")
    print(f"wrote {CSV_OUT.relative_to(ROOT)} and {JSON_OUT.relative_to(ROOT)}")
    for n in (8, 6):
        print(f"\nn = {n} (cells 1..{n}):")
        for k, v in properties(cells[:n]).items():
            print(f"  {'balanced    ' if v else 'NOT balanced'}  {k}")


if __name__ == "__main__":
    main()

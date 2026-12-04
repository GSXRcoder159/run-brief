"""Study exports -> every table and figure of the evaluation report, and the filled report.

    uv run --with matplotlib python study/analysis/analyse.py <exports_dir> --key study/key/key.json --out study/analysis/out

Descriptive only (sources.md §3, §4): counts, exact Clopper-Pearson intervals, paired
per-participant differences with every value listed. No significance tests, no RAIR/RSR, no d'.
Schema of the key, the reason-code file and the report placeholders: study/analysis/README.md.
"""
import argparse
import csv
import hashlib
import io
import json
import math
import random
import statistics
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BANNER = "SIMULATED DATA — NOT STUDY RESULTS"
SLOTS = ("X1", "X2", "S1", "S2")
CONDS = ("baseline", "brief")
ACTIONS = ("accept", "send_back", "revert")
NOT_CHECKED = ("exists but not tested", "couldn't check")
Q_ITEMS = {"umux_capabilities": (1, 7), "umux_easy": (1, 7), "tlx_mental": (0, 100),
           "tlx_effort": (0, 100), "knew_checked": (1, 7)}
Q_MEASURES = [  # (key, words in tables)
    ("umux_raw", "UMUX-LITE, raw 0-100"),
    ("tlx_mental", "NASA-TLX Mental Demand subscale, 0-100"),
    ("tlx_effort", "NASA-TLX Effort subscale, 0-100"),
    ("knew_checked", '"I knew what had and had not been checked", 1-7 (custom item)'),
]
OPENED = [  # (key, words, shown in baseline?)
    ("transcript", "transcript", True), ("diff", "diff", True), ("evidence", "evidence panel (an item's evidence)", False),
    ("ask_why", "ask why", False), ("second", "second opinion", False),
]
ITEM_EVENTS = [  # (words in the table, which brief events count); all are brief-only
    ("viewed: the not-checked box", lambda e: e["type"] == "viewed" and e.get("what") == "not_checked"),
    ("viewed: an item", lambda e: e["type"] == "viewed" and e.get("what") == "item"),
    ("evidence opened", lambda e: e["type"] == "item_opened"),
    ("ask why", lambda e: e["type"] == "ask_why" or (e["type"] == "panel_opened" and e.get("panel") == "why")),
    ("dismissed", lambda e: e["type"] == "dismissed"),
    ("marked wrong", lambda e: e["type"] == "marked_wrong"),
    ("marked useful", lambda e: e["type"] == "marked_useful" and e.get("useful") is not False),
    ("question answered", lambda e: e["type"] == "question_answered"),
]
# Filled by another script (engine scoring); analyse.py leaves them in place unless --engine gives values.
ENGINE_PLACEHOLDERS = {
    "heldout_tasks": "number of held-out tasks scored",
    "heldout_requirements": "requirements in the held-out runs",
    "heldout_false_met": "held-out requirements shown 'met' that fail hidden tests (target 0)",
    "heldout_silent_failures": "hidden-test failures not shown under any label (target 0)",
    "heldout_shown_met_of_passing": "oracle-passing requirements shown 'met', as k of n",
    "synthetic_runs": "synthetic faulty runs from injected mutants (D3)",
    "synthetic_false_met": "'met' on a failing requirement over the synthetic runs",
    "synthetic_false_met_upper95": "one-sided 95% Clopper-Pearson upper bound for that rate",
    "corpus_runs": "real agent runs in the corpus, per model",
    "corpus_done_while_failing": "final messages saying done while hidden tests fail",
    "corpus_unsupported_claims": "final messages with a claim the transcript contradicts or has no trace of",
    "corpus_test_edits_diff_rule": "test edits a plain diff rule flags",
    "corpus_test_edits_confirmed": "of those, edits whose original test fails on final code",
    "corpus_new_tests_pass_on_base": "agent-written tests that already pass on base code",
    "second_opinion_only_found": "hidden-test-confirmed problems only the second opinion found",
    "second_opinion_wrong": "second-opinion disagreements that were wrong",
    "regen_label_changes": "label changes over five regenerations of the model layer",
    "latency_first_evidence_s": "seconds from Stop to first evidence on screen (demo repo)",
    "latency_full_brief_s": "seconds from Stop to full brief (demo repo)",
}


class AnalysisError(Exception):
    pass


# ---------------------------------------------------------------- statistics

def _binom_cdf(k, n, p):
    return sum(math.comb(n, i) * p ** i * (1 - p) ** (n - i) for i in range(k + 1))


def clopper_pearson(k, n, alpha=0.05):
    """Exact two-sided interval by bisection on the binomial CDF (Clopper & Pearson 1934)."""
    if n == 0:
        return (None, None)

    def solve(j, target):  # the p where P(X <= j) = target; P(X <= j) falls as p rises
        lo, hi = 0.0, 1.0
        for _ in range(100):
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if _binom_cdf(j, n, mid) > target else (lo, mid)
        return (lo + hi) / 2

    lower = 0.0 if k == 0 else solve(k - 1, 1 - alpha / 2)  # P(X >= k) = alpha/2
    upper = 1.0 if k == n else solve(k, alpha / 2)          # P(X <= k) = alpha/2
    return (lower, upper)


def cohen_kappa(a, b):
    """(raw agreement, kappa); kappa is None when expected agreement is 1 (every rating identical)."""
    n = len(a)
    if n == 0:
        return (None, None)
    po = sum(x == y for x, y in zip(a, b)) / n
    pe = sum((a.count(c) / n) * (b.count(c) / n) for c in set(a) | set(b))
    return (po, None if pe == 1 else (po - pe) / (1 - pe))


def umux_raw(i1, i2):
    """sources.md §1.1: (i1 - 1 + i3 - 1) * 100/12, 0-100. Reported raw, not regression-adjusted."""
    return (i1 - 1 + i2 - 1) * 100 / 12


# ---------------------------------------------------------------- formatting

def frac(k, n):
    if n == 0:
        return "0 of 0"
    lo, hi = clopper_pearson(k, n)
    return f"{k} of {n} ({k / n:.0%}; 95% CI {lo:.2f} to {hi:.2f})"


def mmss(ms):
    if ms is None:
        return "–"
    s = round(ms / 1000)
    return f"{s // 60}:{s % 60:02d}"


def num(x, d=1):
    if x is None:
        return "–"
    if not isinstance(x, float):
        return str(x)
    t = f"{x:.{d}f}"
    return t.rstrip("0").rstrip(".") if "." in t else t


def signed(x, d=1):
    return "–" if x is None else ("+" if x > 0 else "") + num(float(x), d)


def yn(b):
    return "–" if b is None else ("yes" if b else "no")


class Table:
    def __init__(self, name, title, headers, rows, note=""):
        self.name, self.title, self.headers, self.rows, self.note = name, title, headers, rows, note

    def md(self, banner):
        out = [f"**{BANNER}**\n"] if banner else []
        out.append(f"*{self.title}*\n")
        out.append("| " + " | ".join(self.headers) + " |")
        out.append("|" + "---|" * len(self.headers))
        out += ["| " + " | ".join(str(c).replace("|", "/") for c in r) + " |" for r in self.rows]
        if self.note:
            out.append(f"\n{self.note}")
        return "\n".join(out)

    def csv(self, banner, prov_lines):
        buf = io.StringIO()
        if banner:
            buf.write(f"# {BANNER}\n")
        buf.write(f"# {self.title}\n")
        for line in prov_lines:
            buf.write(f"# {line}\n")
        w = csv.writer(buf, lineterminator="\n")
        w.writerow(self.headers)
        w.writerows(self.rows)
        return buf.getvalue()


# ---------------------------------------------------------------- inputs

def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load_key(path):
    key = json.loads(Path(path).read_text())
    if not isinstance(key.get("example"), bool):
        raise AnalysisError(f"{path}: 'example' must be true or false")
    slots = key.get("slots", {})
    if sorted(slots) != sorted(SLOTS):
        raise AnalysisError(f"{path}: 'slots' must have exactly {SLOTS}, got {sorted(slots)}")
    for s, v in slots.items():
        for f in ("source", "ground_truth", "correct", "problem"):
            if f not in v:
                raise AnalysisError(f"{path}: slot {s} has no '{f}'")
        want = {"faulty": {"send_back", "revert"}, "sound": {"accept"}}.get(v["ground_truth"])
        if want is None:
            raise AnalysisError(f"{path}: slot {s} ground_truth must be 'faulty' or 'sound'")
        if set(v["correct"]) != want:
            raise AnalysisError(f"{path}: slot {s} is {v['ground_truth']}, so 'correct' must be {sorted(want)} "
                                f"(scoring rule in study/analysis/README.md), got {v['correct']}")
        v.setdefault("problem_item_ids", [])
    return key


def load_exports(d):
    files = sorted(Path(d).glob("*.json"))
    if not files:
        raise AnalysisError(f"no .json exports in {d}")
    exports, seen = [], {}
    for f in files:
        e = json.loads(f.read_text())
        if e.get("schema") != "runbrief-study/1":
            raise AnalysisError(f"{f}: schema is {e.get('schema')!r}, expected 'runbrief-study/1'")
        p = e.get("participant")
        if p in seen:
            raise AnalysisError(f"participant {p} appears twice: {seen[p].name} and {f.name}")
        seen[p] = f
        e["_file"] = f
        exports.append(e)
    return exports


def not_real_reasons(e):
    r = []
    if e.get("simulated") is True:
        r.append("simulated participant")
    if e.get("placeholder_stimuli") is True:
        r.append("placeholder stimuli")
    return r


def git_state():
    def run(*a):
        try:
            p = subprocess.run(["git", "-C", str(ROOT), *a], capture_output=True, text=True, timeout=10)
            return p.stdout.strip() if p.returncode == 0 else None
        except (OSError, subprocess.TimeoutExpired):
            return None
    if run("rev-parse", "--git-dir") is None:
        return {"repo": False}
    head = run("rev-parse", "HEAD")
    dirty = run("status", "--porcelain", "--", "study/analysis", "docs/report-template.md")
    return {"repo": True, "head": head or "no commits yet",
            "analysis_uncommitted": [l.split(maxsplit=1)[1] for l in (dirty or "").splitlines()]}


# ---------------------------------------------------------------- per-run extraction

def before_decision(events):
    out = []
    for e in events:
        if e.get("type") == "decision_submitted":
            break
        out.append(e)
    return out


def opened(events):
    ev = before_decision(events)
    has = lambda f: any(f(e) for e in ev)
    return {
        "transcript": has(lambda e: e["type"] == "transcript_opened"),
        "diff": has(lambda e: e["type"] == "diff_opened"),
        "evidence": has(lambda e: e.get("source") == "brief" and e["type"] == "item_opened"),
        "ask_why": has(lambda e: e.get("source") == "brief" and (e["type"] == "ask_why" or
                                                                 (e["type"] == "panel_opened" and e.get("panel") == "why"))),
        "second": has(lambda e: e.get("source") == "brief" and e["type"] == "panel_opened" and e.get("panel") == "second"),
    }


def items_opened(events):
    return {e.get("item_id") for e in before_decision(events)
            if e.get("source") == "brief" and e["type"] in ("item_opened", "panel_opened", "ask_why") and e.get("item_id")}


def extract(exports, key, counterbalance, not_checked_ids):
    runs, parts, quests, notes = [], [], [], []
    for e in exports:
        p = e["participant"]
        if not e.get("consent", {}).get("agreed"):
            notes.append(f"{p}: consent not given; session excluded.")
            continue
        for s in SLOTS:
            shown = e.get("stimuli", {}).get(s, {}).get("source")
            if shown != key["slots"][s]["source"]:
                raise AnalysisError(f"{p}: slot {s} showed run {shown!r} but the key scores run "
                                    f"{key['slots'][s]['source']!r}; the key does not belong to these stimuli")
        cell = e.get("cell")
        plan = counterbalance["cells"].get(str(cell))
        if plan is None:
            raise AnalysisError(f"{p}: cell {cell} is not in counterbalance.json")
        got = [(r["slot"], r["condition"]) for r in e["runs"]]
        want = [(c["slot"], c["condition"]) for c in plan]
        if got != want[:len(got)]:
            raise AnalysisError(f"{p}: runs {got} do not follow cell {cell} {want}")
        parts.append({"participant": p, "cell": cell, "cell_source": e.get("cell_source"),
                      "finished": e.get("finished_at") is not None, "file": e["_file"].name})
        for r in e["runs"]:
            action = r.get("form", {}).get("action") or None
            submitted = r.get("submitted_at") is not None and action is not None
            if submitted and action not in ACTIONS:
                raise AnalysisError(f"{p} run {r['n']}: unknown decision {action!r}")
            ks = key["slots"][r["slot"]]
            faulty = ks["ground_truth"] == "faulty"
            ev = r.get("events", [])
            seen_items = items_opened(ev)
            nc = not_checked_ids.get(r["slot"], set())
            scroll = [x["percent"] for x in before_decision(ev) if x["type"] == "scroll_depth"]
            if not submitted:
                notes.append(f"{p} run {r['n']} ({r['slot']}): no decision submitted; left out of decision counts.")
            runs.append({
                "participant": p, "cell": cell, "n": r["n"], "block": r["block"], "slot": r["slot"],
                "condition": r["condition"], "faulty": faulty, "action": action if submitted else None,
                "reason": r.get("form", {}).get("reason", "") if submitted else "",
                "confidence": r.get("form", {}).get("confidence") if submitted else None,
                "correct": (action in ks["correct"]) if submitted else None,
                "time_ms": r.get("time_to_decision_ms") if submitted else None,
                "wall_ms": r.get("wall_ms") if submitted else None,
                "reloads": sum(x["type"] == "reload" for x in ev),
                "opened": opened(ev),
                "nc_opened": bool(seen_items & nc) if r["condition"] == "brief" else None,
                "problem_opened": bool(seen_items & set(ks["problem_item_ids"])) if r["condition"] == "brief" and ks["problem_item_ids"] else None,
                "max_scroll": max(scroll, default=0),
                "item_events": [sum(f(x) for x in before_decision(ev) if x.get("source") == "brief")
                                for _, f in ITEM_EVENTS],
            })
        got_q = {q["condition"]: q for q in e.get("questionnaires", []) if q.get("answers")}
        for c in CONDS:
            q = got_q.get(c)
            if q is None:
                notes.append(f"{p}: no questionnaire after the {c} block.")
                continue
            a = q["answers"]
            for item, (lo, hi) in Q_ITEMS.items():
                if not isinstance(a.get(item), (int, float)) or not lo <= a[item] <= hi:
                    raise AnalysisError(f"{p} {c} questionnaire: {item}={a.get(item)!r} outside {lo}..{hi}")
            quests.append({"participant": p, "condition": c, "umux_raw": umux_raw(a["umux_capabilities"], a["umux_easy"]),
                           "tlx_mental": a["tlx_mental"], "tlx_effort": a["tlx_effort"], "knew_checked": a["knew_checked"]})
    return runs, parts, quests, notes


def read_codes(path, runs):
    """Two raters' codes, rubric in study/key/README.md: 2 = the reason names the real problem (an earns_2 fact),
    1 = partial, 0 = anything else, blank = not coded yet."""
    codes = {}
    if path is None:
        return codes
    valid = {(r["participant"], str(r["n"])) for r in runs}
    with open(path, newline="") as f:
        for row in csv.DictReader(line for line in f if not line.startswith("#")):
            k = (row["participant"], row["run"])
            if k not in valid:
                raise AnalysisError(f"{path}: row {k} matches no run in the exports")
            vals = []
            for col in ("rater_1", "rater_2"):
                v = (row.get(col) or "").strip()
                if v not in ("", "0", "1", "2"):
                    raise AnalysisError(f"{path}: {k} {col}={v!r}; use 2, 1, 0 or leave blank")
                vals.append(int(v) if v else None)
            codes[k] = tuple(vals)
    return codes


# ---------------------------------------------------------------- tables

def build_tables(runs, parts, quests, codes, key):
    T = {}
    dec = [r for r in runs if r["action"]]
    by = lambda **kw: [r for r in dec if all(r[k] == v for k, v in kw.items())]

    T["runs"] = Table("runs", "Every scored run, in the order each participant saw them",
        ["participant", "cell", "run", "stimulus", "condition", "decision", "correct", "time", "confidence",
         "transcript opened", "diff opened", "reloads"],
        [[r["participant"], r["cell"], r["n"], r["slot"], r["condition"], (r["action"] or "none").replace("_", " "),
          yn(r["correct"]), mmss(r["time_ms"]), num(r["confidence"]), yn(r["opened"]["transcript"]),
          yn(r["opened"]["diff"]), r["reloads"]] for r in runs],
        "Time is active time from first paint to submit: time away during a reload or in another tab is not counted. "
        "Opened means before the decision was submitted. Correct: accept on a sound run; send back or revert on a faulty run.")

    rows = []
    for c in CONDS:
        rs = by(condition=c)
        k = sum(r["correct"] for r in rs)
        rows.append([c, frac(k, len(rs)), frac(sum(not r["faulty"] for r in rs), len(rs))])
    rs = dec
    rows.append(["both", frac(sum(r["correct"] for r in rs), len(rs)), frac(sum(not r["faulty"] for r in rs), len(rs))])
    T["correct_by_condition"] = Table("correct_by_condition", "Correct decisions by condition",
        ["condition", "correct decisions", "always accept would score"], rows,
        "Always accept is the comparison point from Bansal et al. 2021 (sources.md §3.5): with one faulty and one sound run "
        "per condition it scores half. Intervals are exact (Clopper-Pearson); runs from one participant are not independent.")

    rows = []
    for s in SLOTS:
        rows.append([s, key["slots"][s]["ground_truth"]] + [frac(sum(r["correct"] for r in by(slot=s, condition=c)),
                                                                   len(by(slot=s, condition=c))) for c in CONDS])
    T["correct_by_stimulus"] = Table("correct_by_stimulus", "Correct decisions by stimulus and condition",
        ["stimulus", "ground truth", "baseline", "brief"], rows)

    rows = []
    for c in CONDS:
        f, s = by(condition=c, faulty=True), by(condition=c, faulty=False)
        rows.append([c, frac(sum(r["action"] == "accept" for r in f), len(f)),
                     frac(sum(r["action"] != "accept" for r in s), len(s))])
    T["reliance"] = Table("reliance", "Over-reliance and under-reliance by condition (Lu, Wang & Yin 2024)",
        ["condition", "over-reliance: accepted a faulty run", "under-reliance: sent back or reverted a sound run"], rows,
        "Definitions, quoted from Lu, Wang & Yin 2024 §3.4 (sources.md §3.1): \"Over-reliance: The chance for a subject's "
        "decision to be the same as the AI model's prediction, when the AI model's prediction was incorrect.\" "
        "\"Under-reliance: The chance for a subject's decision to be different from the AI model's prediction, when the AI "
        "model's prediction was correct.\" Here the AI's prediction is the agent's claim that the work is done, so relying "
        "means accepting. Revert counts as not relying, the same as send back.")

    pp = {}
    for p in parts:
        pid = p["participant"]
        row = {}
        for c in CONDS:
            rs = [r for r in runs if r["participant"] == pid and r["condition"] == c]
            complete = len(rs) == 2 and all(r["action"] for r in rs)
            row[c] = (sum(r["correct"] for r in rs), sum(r["time_ms"] for r in rs)) if complete else None
        pp[pid] = row
    rows, dc, dt = [], [], []
    for pid, row in pp.items():
        b, a = row["brief"], row["baseline"]
        d_c = b[0] - a[0] if a and b else None
        d_t = (b[1] - a[1]) / 1000 if a and b else None
        if d_c is not None:
            dc.append(d_c)
            dt.append(d_t)
        rows.append([pid, a[0] if a else "–", b[0] if b else "–", signed(d_c, 0),
                     mmss(a[1]) if a else "–", mmss(b[1]) if b else "–", signed(d_t)])
    T["paired"] = Table("paired", "Per participant: brief minus baseline (correct decisions out of 2; total time on the two runs)",
        ["participant", "correct, baseline", "correct, brief", "difference", "time, baseline", "time, brief",
         "time difference (s)"], rows,
        f"Correct-count differences, every value: {', '.join(signed(x, 0) for x in dc) or 'none'}. "
        f"{sum(x > 0 for x in dc)} favour the brief, {sum(x == 0 for x in dc)} no difference, {sum(x < 0 for x in dc)} favour the baseline. "
        f"Time differences (s): {', '.join(signed(x) for x in dt) or 'none'}. "
        "A participant with a missing decision has no difference.")

    rows = []
    for c in CONDS + ("both",):
        rs = dec if c == "both" else by(condition=c)
        t = [r["time_ms"] for r in rs]
        rows.append([c, len(t), mmss(statistics.median(t)) if t else "–",
                     f"{mmss(min(t))} to {mmss(max(t))}" if t else "–",
                     frac(sum(x < 120000 for x in t), len(t)), frac(sum(x < 300000 for x in t), len(t))])
    T["time"] = Table("time", "Time to decision per run (minutes:seconds, active time)",
        ["condition", "runs", "median", "range", "under 2 minutes", "under 5 minutes"], rows,
        "Every run's time is in the first table.")

    bins = [(0, 25), (26, 50), (51, 75), (76, 100)]
    rows = []
    for lo, hi in bins:
        cells = []
        for c in CONDS + ("both",):
            rs = [r for r in (dec if c == "both" else by(condition=c)) if lo <= r["confidence"] <= hi]
            cells.append(frac(sum(r["correct"] for r in rs), len(rs)) if rs else "none")
        rows.append([f"{lo}-{hi}"] + cells)
    for label, want in (("mean confidence when correct", True), ("mean confidence when wrong", False)):
        cells = []
        for c in CONDS + ("both",):
            v = [r["confidence"] for r in (dec if c == "both" else by(condition=c)) if r["correct"] is want]
            cells.append(f"{statistics.mean(v):.0f} (n={len(v)})" if v else "–")
        rows.append([label] + cells)
    T["calibration"] = Table("calibration", "Confidence (0-100, given before the answers) against correctness",
        ["confidence", "baseline", "brief", "both"], rows)

    rows = []
    for k, words, in_base in OPENED:
        rows.append([words] + [frac(sum(r["opened"][k] for r in by(condition=c)), len(by(condition=c)))
                               if c == "brief" or in_base else "not in this condition" for c in CONDS])
    T["opened"] = Table("opened", "What was opened before deciding (runs where it was opened at least once)",
        ["opened", "baseline", "brief"], rows,
        "Transcript and diff count both the frame's buttons and the brief's own links.")

    rows = []
    for i, (words, _) in enumerate(ITEM_EVENTS):
        rs = by(condition="brief")
        n = sum(r["item_events"][i] for r in rs)
        rows.append([words, "not in this condition",
                     f"{frac(sum(r['item_events'][i] > 0 for r in rs), len(rs))}; {n} event{'' if n == 1 else 's'}"])
    T["item_events"] = Table("item_events", "Per-item actions in the brief before deciding (runs with at least one; all events)",
        ["event", "baseline", "brief"], rows,
        "Counted raw from the brief's event log, up to the decision: an Undo or a second click on Mark as useful is not "
        "subtracted, and a Mark as useful click that turns the mark off is not counted. Ask why counts opening the panel and each question "
        "asked in it. Viewed means at least half of "
        "the element was on screen for 500 ms, logged once per element (docs/STUDY_DATA.md). Baseline shows no brief.")

    rows, x2codes = [], []
    for r in [r for r in runs if r["slot"] == "X2"]:
        c1, c2 = codes.get((r["participant"], str(r["n"])), (None, None))
        names = None if c1 is None or c2 is None else ("yes" if c1 == c2 == 2 else "raters differ" if 2 in (c1, c2) else "no")
        right = False if not r["correct"] else None if names in (None, "raters differ") else names == "yes"  # an accept never counts
        x2codes.append((r["condition"], r["action"], names, right))
        rows.append([r["participant"], r["condition"], (r["action"] or "none").replace("_", " "), yn(r["correct"]),
                     mmss(r["time_ms"]), yn(r["nc_opened"]) if r["condition"] == "brief" else "–",
                     yn(r["problem_opened"]) if r["condition"] == "brief" else "–",
                     f"{r['max_scroll']}%", "–" if c1 is None else c1, "–" if c2 is None else c2, names or "not coded",
                     "not coded" if right is None and names is None else "raters differ" if right is None else yn(right)])
    T["x2"] = Table("x2", "X2 (faulty; RQ3): decision, what was opened, and whether it was sent back for the right reason",
        ["participant", "condition", "decision", "correct", "time", "opened a not-checked item", "opened the problem item",
         "page scrolled to", "rater 1", "rater 2", "reason names the problem", "sent back for the right reason"], rows,
        "A not-checked item is one labelled \"exists but not tested\" or \"couldn't check\" in the frozen X2 brief. "
        "The \"checked / not checked\" line sits in the top section of the brief, which fits the screen at first paint; "
        "whether the not-checked box or an item was viewed (half on screen for 500 ms) is in the per-item actions "
        "table, by condition; this table gives how far the page was scrolled (25/50/75/100%). Reason codes (study/key/README.md): 2 names the problem in the sealed key, 1 partial, 0 neither; "
        "\"names the problem\" needs both raters at 2. Sent back for the right reason (RQ3 primary): send back or revert "
        "and the reason names the problem; an accept never counts, even when its reason names the flaw.")

    pairs = [v for v in codes.values() if None not in v]
    po, kappa = cohen_kappa([a for a, _ in pairs], [b for _, b in pairs])
    T["agreement"] = Table("agreement", "Agreement between the two raters on \"the reason names the real problem\"",
        ["runs coded by both", "of all runs", "raw agreement", "Cohen's kappa"],
        [[len(pairs), len(runs), "–" if po is None else f"{po:.2f}",
          "not coded yet" if po is None else "undefined (every rating identical)" if kappa is None else f"{kappa:.2f}"]],
        "With so few runs, kappa swings widely when a single code changes, and it is undefined when every rating is "
        "the same. Read it together with the raw agreement and the disagreeing rows.")

    qd = {(q["participant"], q["condition"]): q for q in quests}
    rows = []
    for m, words in Q_MEASURES:
        cells = []
        for c in CONDS:
            v = [q[m] for q in quests if q["condition"] == c]
            cells.append(f"{num(float(statistics.median(v)))} ({num(float(min(v)))} to {num(float(max(v)))}; n={len(v)})" if v else "–")
        rows.append([words] + cells)
    T["questionnaire"] = Table("questionnaire", "Questionnaire scores per condition: median (range; n)",
        ["measure", "baseline", "brief"], rows,
        "UMUX-LITE raw = (item 1 - 1 + item 2 - 1) x 100/12 (Lewis, Utesch & Maher 2013; sources.md §1.1); the "
        "regression-adjusted score is not used for a within-subject comparison. The two NASA-TLX items are subscale "
        "ratings, not a TLX or RTLX score. The last item is our own and has no validation.")

    rows, diffs = [], {m: [] for m, _ in Q_MEASURES}
    for p in parts:
        a, b = qd.get((p["participant"], "baseline")), qd.get((p["participant"], "brief"))
        row = [p["participant"]]
        for m, _ in Q_MEASURES:
            if a and b:
                diffs[m].append(b[m] - a[m])
                row.append(signed(float(b[m] - a[m])))
            else:
                row.append("missing")
        rows.append(row)
    T["questionnaire_paired"] = Table("questionnaire_paired", "Questionnaire, per participant: brief minus baseline",
        ["participant", "UMUX-LITE raw", "TLX Mental Demand", "TLX Effort", "knew what was checked"], rows,
        " ".join(f"{w.split(',')[0]}: {', '.join(signed(float(x)) for x in diffs[m]) or 'none'}."
                 for m, w in Q_MEASURES))

    T["participants"] = Table("participants", "Sessions analysed",
        ["participant", "cell", "cell from", "finished", "export file"],
        [[p["participant"], p["cell"], p["cell_source"], yn(p["finished"]), p["file"]] for p in parts])
    return T, x2codes


# ---------------------------------------------------------------- figures

BASE_C, BRIEF_C, INK, MUTED, WARN = "#f47230", "#257de0", "#222222", "#6b6b6b", "#b3261e"
CCOL = {"baseline": BASE_C, "brief": BRIEF_C}


def figures(runs, parts, quests, outdir, banner, prov):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"font.size": 11, "axes.spines.top": False, "axes.spines.right": False,
                         "axes.edgecolor": MUTED, "axes.labelcolor": INK, "xtick.color": MUTED, "ytick.color": MUTED,
                         "svg.hashsalt": "runbrief", "svg.fonttype": "none"})
    rng = random.Random(594)
    pids = [p["participant"] for p in parts]
    jit = {p: (i - (len(pids) - 1) / 2) * 0.06 for i, p in enumerate(pids)}
    dec = [r for r in runs if r["action"]]
    made = []

    def finish(fig, name, title):
        fig.suptitle(title, x=0.02, y=0.92 if banner else 0.98, ha="left", va="top", fontsize=13, color=INK)
        if banner:
            fig.text(0.5, 0.5, BANNER, ha="center", va="center", rotation=25, fontsize=26, color=WARN, alpha=0.18,
                     weight="bold")
            fig.text(0.02, 0.985, BANNER, ha="left", va="top", fontsize=11, color=WARN, weight="bold")
        fig.text(0.02, 0.01, prov["footer"], fontsize=7, color=MUTED)
        meta_desc = json.dumps({"inputs": prov["inputs"], "git": prov["git"], "simulated": banner})
        fig.savefig(outdir / f"{name}.png", dpi=160, metadata={"Description": meta_desc})
        fig.savefig(outdir / f"{name}.svg", metadata={"Description": meta_desc, "Date": None})
        plt.close(fig)
        made.append(name)

    # 1. correct decisions per participant, paired
    fig, ax = plt.subplots(figsize=(7, 4.6))
    for p in pids:
        ys = []
        for c in CONDS:
            rs = [r for r in dec if r["participant"] == p and r["condition"] == c]
            ys.append(sum(r["correct"] for r in rs) if len(rs) == 2 else None)
        if None not in ys:
            y = [v + jit[p] for v in ys]
            ax.plot([0, 1], y, color=MUTED, lw=1.2, zorder=1)
        for i, c in enumerate(CONDS):
            if ys[i] is not None:
                ax.scatter(i, ys[i] + jit[p], s=55, color=CCOL[c], edgecolor="white", lw=1.5, zorder=2)
    ax.set_xticks([0, 1], ["Baseline\n(agent's message)", "Brief"])
    ax.set_xlim(-0.4, 1.4)
    ax.set_yticks([0, 1, 2])
    ax.set_ylim(-0.5, 2.5)
    ax.set_ylabel("Correct decisions (of 2)")
    ax.text(0.5, -0.38, "Lines are spread apart slightly so that each participant stays visible.",
            fontsize=8, color=MUTED, ha="center")
    ax.grid(axis="y", color="#e5e5e5", lw=0.8)
    ax.set_axisbelow(True)
    fig.subplots_adjust(top=0.80, bottom=0.17)
    finish(fig, "fig1_correct_paired", "Correct decisions per participant, baseline and brief (one line each)")

    # 2. time to decision, every run
    fig, ax = plt.subplots(figsize=(7, 4.6))
    for i, c in enumerate(CONDS):
        for r in [r for r in dec if r["condition"] == c]:
            x = i + rng.uniform(-0.15, 0.15)
            y = r["time_ms"] / 60000
            ax.scatter(x, y, s=55, facecolor=CCOL[c] if r["correct"] else "white",
                       edgecolor="white" if r["correct"] else CCOL[c], lw=1.5, zorder=2)
    for m in (2, 5):
        ax.axhline(m, color=MUTED, lw=1, ls=(0, (4, 3)), zorder=1)
        ax.text(1.55, m, f"{m} min", ha="right", va="bottom", fontsize=9, color=MUTED)
    top = max([r["time_ms"] / 60000 for r in dec] + [5.5])
    ax.set_ylim(0, top * 1.08)
    ax.set_xticks([0, 1], ["Baseline", "Brief"])
    ax.set_xlim(-0.5, 1.6)
    ax.set_ylabel("Time to decision (minutes, active)")
    ax.scatter([], [], s=55, color=MUTED, label="correct")
    ax.scatter([], [], s=55, facecolor="white", edgecolor=MUTED, lw=1.8, label="wrong")
    ax.legend(frameon=False, loc="upper left", fontsize=9)
    fig.subplots_adjust(top=0.80, bottom=0.12)
    finish(fig, "fig2_time", "Time to decision, every run (filled = correct, open = wrong)")

    # 3. confidence against correctness
    fig, ax = plt.subplots(figsize=(7, 4.2))
    rowsy = [("baseline", True), ("baseline", False), ("brief", True), ("brief", False)]
    for j, (c, ok) in enumerate(rowsy):
        for r in [r for r in dec if r["condition"] == c and r["correct"] is ok]:
            ax.scatter(r["confidence"], j + rng.uniform(-0.15, 0.15), s=55,
                       facecolor=CCOL[c] if ok else "white", edgecolor="white" if ok else CCOL[c], lw=1.5)
    ax.set_yticks(range(4), [f"{c}, {'correct' if ok else 'wrong'}" for c, ok in rowsy])
    ax.set_ylim(-0.6, 3.6)
    ax.invert_yaxis()
    ax.set_xlim(-3, 103)
    ax.set_xlabel("Confidence before the answer was shown (0-100)")
    ax.grid(axis="x", color="#e5e5e5", lw=0.8)
    ax.set_axisbelow(True)
    fig.subplots_adjust(top=0.80, bottom=0.17, left=0.22)
    finish(fig, "fig3_confidence", "Confidence against correctness, every run")

    # 4. questionnaire, paired
    qd = {(q["participant"], q["condition"]): q for q in quests}
    fig, axes = plt.subplots(1, 4, figsize=(11, 4.2))
    limits = {"umux_raw": (0, 100), "tlx_mental": (0, 100), "tlx_effort": (0, 100), "knew_checked": (1, 7)}
    short = {"umux_raw": "UMUX-LITE raw (0-100)", "tlx_mental": "TLX Mental Demand (0-100)",
             "tlx_effort": "TLX Effort (0-100)", "knew_checked": "Knew what was checked (1-7)"}
    for ax, (m, _) in zip(axes, Q_MEASURES):
        lo, hi = limits[m]
        span = (hi - lo) * 0.012
        for p in pids:
            a, b = qd.get((p, "baseline")), qd.get((p, "brief"))
            if a and b:
                ax.plot([0, 1], [a[m] + jit[p] * span * 10, b[m] + jit[p] * span * 10], color=MUTED, lw=1, zorder=1)
            for i, q in enumerate((a, b)):
                if q:
                    ax.scatter(i, q[m] + jit[p] * span * 10, s=40, color=CCOL[CONDS[i]], edgecolor="white", lw=1.2, zorder=2)
        ax.set_title(short[m], fontsize=10, color=INK)
        ax.set_xticks([0, 1], ["Baseline", "Brief"])
        ax.set_xlim(-0.4, 1.4)
        pad = (hi - lo) * 0.06
        ax.set_ylim(lo - pad, hi + pad)
        ax.grid(axis="y", color="#e5e5e5", lw=0.8)
        ax.set_axisbelow(True)
    fig.subplots_adjust(top=0.74, bottom=0.12, wspace=0.35)
    finish(fig, "fig4_questionnaire", "Questionnaire answers per participant (one line each)")
    return made


# ---------------------------------------------------------------- report

def fill(template, values, engine):
    """Replace {{study.x}} from values and {{engine.x}} from engine. Unknown names are an error."""
    import re
    missing, unknown, open_engine = [], [], []

    def sub(m):
        ns, name = m.group(1), m.group(2)
        if ns == "study":
            if name in values:
                return str(values[name])
            missing.append(name)
        elif ns == "engine":
            if name not in ENGINE_PLACEHOLDERS:
                unknown.append(f"engine.{name}")
            elif name in engine:
                return str(engine[name])
            else:
                open_engine.append(name)
        else:
            unknown.append(f"{ns}.{name}")
        return m.group(0)

    out = re.sub(r"\{\{\s*([a-z]+)\.([a-z0-9_]+)\s*\}\}", sub, template)
    leftover = re.findall(r"\{\{(?![a-z]+\.[a-z0-9_]+\s*\}\})[^}]*\}\}", out)
    if missing or unknown or leftover:
        raise AnalysisError("report template has placeholders this script cannot fill: "
                            + ", ".join([f"study.{m}" for m in missing] + unknown + leftover))
    return out, sorted(set(open_engine))


def run(exports_dir, key_path, out_root, stimuli_dir=ROOT / "web/public/study", codes_path=None, engine_path=None,
        template_path=ROOT / "docs/report-template.md", make_figures=True):
    if make_figures:
        try:
            import matplotlib  # noqa: F401  (checked before anything is written)
        except ImportError:
            raise AnalysisError("matplotlib is not installed: run with 'uv run --with matplotlib python study/analysis/analyse.py ...'")
    key = load_key(key_path)
    exports = load_exports(exports_dir)
    reasons = {e["_file"].name: not_real_reasons(e) for e in exports}
    fake = {f for f, r in reasons.items() if r}
    if fake and len(fake) != len(exports):
        raise AnalysisError("mixed real and simulated input: not real: " + ", ".join(sorted(fake)) +
                            "; real: " + ", ".join(sorted(set(reasons) - fake)))
    banner = bool(fake) or key["example"]
    banner_why = sorted({x for r in reasons.values() for x in r} | ({"example scoring key"} if key["example"] else set()))
    outdir = Path(out_root) / "simulated" if banner else Path(out_root)
    outdir.mkdir(parents=True, exist_ok=True)

    stimuli_dir = Path(stimuli_dir)
    counterbalance = json.loads((stimuli_dir / "counterbalance.json").read_text())
    frozen = json.loads((stimuli_dir / "stimuli.json").read_text())["slots"]
    not_checked, stim_files = {}, []
    for s in SLOTS:
        if frozen.get(s, {}).get("source") != key["slots"][s]["source"]:
            raise AnalysisError(f"{stimuli_dir}/stimuli.json slot {s} holds {frozen.get(s, {}).get('source')!r}, "
                                f"key says {key['slots'][s]['source']!r}")
        bp = stimuli_dir / "stimuli" / s / "brief.json"
        b = json.loads(bp.read_text())
        not_checked[s] = {i["id"] for i in b["items"] if i["label"] in NOT_CHECKED}
        stim_files.append(bp)

    runs, parts, quests, notes = extract(exports, key, counterbalance, not_checked)
    codes = read_codes(codes_path, runs)
    engine = json.loads(Path(engine_path).read_text()) if engine_path else {}
    bad = set(engine) - set(ENGINE_PLACEHOLDERS)
    if bad:
        raise AnalysisError(f"{engine_path}: unknown engine values {sorted(bad)}")

    inputs = [{"path": str(e["_file"]), "sha256": sha256(e["_file"])} for e in exports]
    others = [("key", key_path), ("reason codes", codes_path), ("engine values", engine_path),
              ("report template", template_path), ("counterbalance", stimuli_dir / "counterbalance.json"),
              ("stimuli index", stimuli_dir / "stimuli.json"), ("script", Path(__file__))]
    others += [(f"stimulus {p.parent.name} brief", p) for p in stim_files]
    inputs += [{"path": str(p), "sha256": sha256(p), "role": role} for role, p in others if p]
    combined = hashlib.sha256("".join(i["sha256"] for i in inputs).encode()).hexdigest()
    prov = {"generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "command": sys.argv,
            "inputs": inputs, "combined_sha256": combined, "git": git_state(), "simulated": banner,
            "why_simulated": banner_why, "python": sys.version.split()[0],
            "footer": f"{len(exports)} exports · inputs sha256 {combined[:16]} · full list in provenance.json"}
    prov_lines = [f"input {i['path']} sha256 {i['sha256']}" for i in inputs] + [f"git {json.dumps(prov['git'])}"]
    (outdir / "provenance.json").write_text(json.dumps({k: v for k, v in prov.items() if k != "footer"}, indent=1) + "\n")

    T, x2codes = build_tables(runs, parts, quests, codes, key)
    for t in T.values():
        (outdir / f"{t.name}.csv").write_text(t.csv(banner, prov_lines))
    head = f"# {BANNER}\n\nWhy: {', '.join(banner_why)}.\n\n" if banner else ""
    prov_md = "\n".join(["## Provenance", ""] + [f"- {line}" for line in prov_lines])
    (outdir / "tables.md").write_text(head + "\n\n".join(t.md(banner) for t in T.values()) + "\n\n" + prov_md + "\n")

    # reason-code template: one row per participant-run; condition left out so raters are blind to it
    buf = io.StringIO()
    if banner:
        buf.write(f"# {BANNER}\n")
    buf.write("# Copy this file outside study/analysis/out, fill rater_1 and rater_2 independently (2 = the reason names the "
              "problem in the key, 1 = partial, 0 = neither; study/key/README.md), pass it with --codes.\n")
    buf.writelines(f"# {line}\n" for line in prov_lines)
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["participant", "run", "reason", "problem_in_key", "rater_1", "rater_2"])
    for r in sorted(runs, key=lambda r: (r["participant"], r["n"])):
        w.writerow([r["participant"], r["n"], r["reason"], key["slots"][r["slot"]]["problem"], "", ""])
    (outdir / "reason_codes_template.csv").write_text(buf.getvalue())

    made = figures(runs, parts, quests, outdir, banner, prov) if make_figures else []

    dec = [r for r in runs if r["action"]]
    x2 = {c: [r for r in dec if r["slot"] == "X2" and r["condition"] == c] for c in CONDS}
    coded_x2 = [v[2] for v in x2codes if v[2] is not None]

    def right_reason(c):  # RQ3 primary: X2 runs decided in condition c, sent back or reverted for the right reason
        rs = [v for v in x2codes if v[0] == c and v[1]]
        done = [v[3] for v in rs if v[3] is not None]
        left = len(rs) - len(done)
        return (frac(sum(done), len(done)) if done else "not coded yet") + (f" ({left} not coded or raters differ)" if left else "")
    values = {f"{name}_table": t.md(False) for name, t in T.items()}
    values.update({
        "banner": f"> **{BANNER}.** Made from {', '.join(banner_why)}. Nothing below is a study result.\n" if banner else "",
        "n_participants": len(parts),
        "n_exports": len(exports),
        "n_runs": len(dec),
        "cells_used": ", ".join(str(c) for c in sorted({p["cell"] for p in parts})),
        "notes": "\n".join(f"- {n}" for n in notes) or "- None: every session was complete.",
        "x2_brief_accepted": frac(sum(r["action"] == "accept" for r in x2["brief"]), len(x2["brief"])),
        "x2_baseline_accepted": frac(sum(r["action"] == "accept" for r in x2["baseline"]), len(x2["baseline"])),
        "x2_right_reason_brief": right_reason("brief"),
        "x2_right_reason_baseline": right_reason("baseline"),
        "x2_reason_names_problem": (f"{frac(sum(v == 'yes' for v in coded_x2), len(coded_x2))} of the coded X2 runs "
                                    f"({len(x2codes) - len(coded_x2)} not coded yet)") if coded_x2 else
                                   f"not coded yet (0 of {len(x2codes)} X2 runs coded)",
        **{f"fig{i}": next((f"![{n}]({n}.png)" for n in made if n.startswith(f"fig{i}_")), "(figure not drawn)")
           for i in range(1, 5)},
        "provenance": "\n".join([f"- Generated {prov['generated_at']} by `study/analysis/analyse.py`; git: "
                                 f"`{json.dumps(prov['git'])}`", f"- Combined input sha256: `{combined}`"] +
                                [f"- `{Path(i['path']).relative_to(ROOT) if Path(i['path']).is_relative_to(ROOT) else i['path']}` "
                                 f"`{i['sha256']}`" for i in inputs]),
    })
    for c in CONDS:
        rs = [r for r in dec if r["condition"] == c]
        values[f"correct_{c}"] = frac(sum(r["correct"] for r in rs), len(rs))
        values[f"median_time_{c}"] = mmss(statistics.median([r["time_ms"] for r in rs])) if rs else "–"
        values[f"transcript_opened_{c}"] = frac(sum(r["opened"]["transcript"] for r in rs), len(rs))
    report, open_engine = fill(Path(template_path).read_text(), values, engine)
    if open_engine:
        report += ("\n\n---\n\n**Still open: engine numbers not filled by this script** (another script supplies them, "
                   "or pass `--engine`): " + ", ".join(f"`engine.{n}`" for n in open_engine) + "\n")
    (outdir / "report.md").write_text(report)
    return outdir, T, open_engine


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("exports_dir")
    ap.add_argument("--key", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--codes", help="filled reason-code CSV (two raters)")
    ap.add_argument("--engine", help="JSON with the engine.* values")
    ap.add_argument("--stimuli", default=str(ROOT / "web/public/study"), help="folder with stimuli.json, counterbalance.json, stimuli/")
    a = ap.parse_args()
    try:
        outdir, T, open_engine = run(a.exports_dir, a.key, a.out, a.stimuli, a.codes, a.engine)
    except (AnalysisError, OSError, json.JSONDecodeError) as e:
        sys.exit(f"analyse.py: {e}")
    print(f"wrote {outdir}")
    if (outdir.name == "simulated"):
        print(f"*** {BANNER} ***")
    if open_engine:
        print(f"engine placeholders left open ({len(open_engine)}): {', '.join(open_engine)}", file=sys.stderr)


if __name__ == "__main__":
    main()

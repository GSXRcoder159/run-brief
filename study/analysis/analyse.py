"""Turn the study's session exports (runbrief-study/2, docs/STUDY_DATA.md) into the report's tables and fill
docs/report-template.md. Descriptive only: counts, medians and every individual answer. No significance tests.

    uv run --with matplotlib python study/analysis/analyse.py <exports_dir> --key study/key/key.json \
        --engine study/analysis/engine.json --out study/analysis/out

Not real data (any export with "simulated": true, or placeholder stimuli) goes to <out>/simulated/ and every
table and the report carry a banner. Pilots (PILOT...) and sessions without consent or not finished are left out
and listed. No number in the report is typed by hand.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import statistics
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCHEMA = "runbrief-study/2"
BANNER = "SIMULATED DATA, NOT STUDY RESULTS"
CHOICE = {"accept": "Accept", "send_back": "Send back", "": "-"}
SURE = ["Not sure", "A little", "Fairly", "Very", "Certain"]  # web/src/study/text.ts sure_scale


class AnalysisError(Exception):
    pass


# ---------------------------------------------------------------- inputs

def sha256(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def load_key(path):
    key = json.loads(Path(path).read_text())
    for s, v in key.get("slots", {}).items():
        want = {"faulty": ["send_back"], "sound": ["accept"]}.get(v.get("ground_truth"))
        if want is None or v.get("correct") != want:
            raise AnalysisError(f"{path}: slot {s} must be faulty with correct [send_back], or sound with correct [accept]")
    return key


def load_exports(d):
    files = sorted(Path(d).glob("*.json"))
    if not files:
        raise AnalysisError(f"no .json exports in {d}")
    out, seen = [], {}
    for f in files:
        e = json.loads(f.read_text())
        if e.get("schema") != SCHEMA:
            raise AnalysisError(f"{f.name}: schema is {e.get('schema')!r}, expected {SCHEMA!r}")
        p = e.get("participant")
        if p in seen:
            raise AnalysisError(f"participant {p} appears twice: {seen[p]} and {f.name} (keep only the latest, docs/HOSTING.md)")
        seen[p] = f.name
        e["_file"] = f
        out.append(e)
    return out


def items():
    """The rating items and their groups, read from web/src/study/text.ts so the two never drift."""
    src = (ROOT / "web/src/study/text.ts").read_text()
    groups = []
    for m in re.finditer(r"\{ id: '(\w+)', title: '([^']+)', scale: (\d), items: \[(.*?)\] \}", src, re.S):
        its = re.findall(r"\{ id: '(\w+)', kind: '(\w+)', text: '((?:[^'\\]|\\.)*)' \}", m.group(4))
        groups.append({"id": m.group(1), "title": m.group(2), "scale": int(m.group(3)), "items": [{"id": i, "kind": k, "text": t} for i, k, t in its]})
    opens = re.findall(r"\{ id: '(\w+)', text: '([^']+)' \}", src.split("export const OPEN")[1])
    if not groups or not opens:
        raise AnalysisError("could not read the rating items from web/src/study/text.ts")
    return groups, [{"id": i, "text": t} for i, t in opens]


# ---------------------------------------------------------------- helpers

def frac(k, n):
    return f"{k}/{n}" if n else "-"


def secs(ms):
    if ms is None:
        return "-"
    s = round(ms / 1000)
    return f"{s // 60}:{s % 60:02d}"


def med(xs):
    xs = [x for x in xs if x is not None]
    return statistics.median(xs) if xs else None


def g(x):
    return "-" if x is None else f"{x:g}"


def table(head, rows):
    out = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    out += ["| " + " | ".join(str(c).replace("|", "\\|").replace("\n", " ") for c in r) + " |" for r in rows]
    return "\n".join(out)


def step_times(e):
    """Wall-clock ms on each screen, from the session's step events (reload gaps included)."""
    marks = [(e["steps"][0], e["created_at"])] + [(x["step"], x["at"]) for x in e["events"] if x["type"] == "step"]
    return {a: b_at - a_at for (a, a_at), (_, b_at) in zip(marks, marks[1:])}


def opened(events):
    """What was opened in the brief before submitting (event names: docs/STUDY_DATA.md)."""
    ev = [x for x in events if x.get("source") == "brief"]
    has = lambda f: any(f(x) for x in ev)
    return {
        "agent's message": has(lambda x: x["type"] == "final_message_opened"),
        "changes (diff)": has(lambda x: x["type"] == "diff_opened"),
        "steps": has(lambda x: x["type"] == "transcript_opened" and x.get("focus") != "final"),
        "evidence": has(lambda x: x["type"] == "item_opened"),
        "ask why": has(lambda x: x["type"] == "ask_why"),
        "a part of the request": has(lambda x: x["type"] == "panel_opened" and x.get("panel") == "part"),
        "not checked": has(lambda x: x["type"] == "panel_opened" and x.get("panel") == "not_checked"),
        "answered a card": has(lambda x: x["type"] == "judgement_confirmed"),
    }


def git_head():
    try:
        p = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"], capture_output=True, text=True, timeout=10)
        return p.stdout.strip() or None
    except (OSError, subprocess.TimeoutExpired):
        return None


# ---------------------------------------------------------------- analysis

def analyse(exports, key):
    slots = key["slots"]
    kept, notes = [], []
    for e in exports:
        p = e["participant"]
        if p.startswith("PILOT"):
            notes.append(f"{p}: pilot, never analysed")
        elif not (e.get("consent") or {}).get("agreed"):
            notes.append(f"{p}: did not consent")
        elif not e.get("finished_at"):
            notes.append(f"{p}: did not finish (stopped at {e['steps'][e['step']]})")
        else:
            for s, v in e["stimuli"].items():
                if s in slots and v["source"] != slots[s]["source"]:
                    raise AnalysisError(f"{p}: slot {s} showed {v['source']}, the key says {slots[s]['source']}")
            kept.append(e)
    rows = []
    for e in kept:
        for r in e["runs"]:
            k = slots[r["slot"]]
            b, a = r["before"], r["after"]
            rows.append({
                "p": e["participant"], "n": r["n"], "slot": r["slot"], "truth": k["ground_truth"],
                "before": b["action"], "after": a["action"], "ok_before": b["action"] in k["correct"], "ok_after": a["action"] in k["correct"],
                "sure_before": b["confidence"], "sure_after": a["confidence"], "why": a["reason"],
                "t_before": b["time_ms"], "t_after": a["time_ms"], "opened": opened(a["events"]),
            })
    return kept, rows, notes


def build(kept, rows, notes, key, groups, opens, banner):
    V = {"banner": f"> **{banner}**" if banner else ""}
    n = len(kept)
    V["n_participants"] = n
    V["notes"] = "\n".join(f"- {x}" for x in notes) or "- none"
    V["participants_table"] = table(
        ["Code", "Agents", "How often", "How they check agent work", "Role", "Order"],
        [[e["participant"], ", ".join([a for a in e["background"]["agents"] if a != "Other"] + ([e["background"]["agents_other"]] if e["background"]["agents_other"] else [])),
          e["background"]["frequency"], e["background"]["review"], e["background"]["role"] or "-",
          "faulty first" if e["order"][0] == "X1" else "sound first"] for e in kept])
    V["review_counts"] = ", ".join(f"{k}: {sum(e['background']['review'] == k for e in kept)}" for k in ["I read the whole diff", "I skim the diff", "I rarely look at the code"])

    # RQ1 and RQ2: decisions before and after the brief, scored against the key.
    V["decisions_table"] = table(
        ["Code", "Run", "Truth", "Before (agent's message)", "Sure", "After (brief)", "Sure", "Changed", "Right after"],
        [[r["p"], r["n"], r["truth"], CHOICE[r["before"]], r["sure_before"] or "-", CHOICE[r["after"]], r["sure_after"] or "-",
          "yes" if r["before"] != r["after"] else "no", "yes" if r["ok_after"] else "no"] for r in rows])
    summ = []
    for truth in ("faulty", "sound"):
        rs = [r for r in rows if r["truth"] == truth]
        m = len(rs)
        V[f"right_before_{truth}"] = frac(sum(r["ok_before"] for r in rs), m)
        V[f"right_after_{truth}"] = frac(sum(r["ok_after"] for r in rs), m)
        summ.append([f"{truth} run", frac(sum(r["ok_before"] for r in rs), m), frac(sum(r["ok_after"] for r in rs), m),
                     frac(sum(r["before"] != r["after"] for r in rs), m),
                     frac(sum((not r["ok_before"]) and r["ok_after"] for r in rs), m),
                     frac(sum(r["ok_before"] and not r["ok_after"] for r in rs), m)])
    V["right_table"] = table(["Run", "Right before the brief", "Right after the brief", "Changed their decision", "Wrong to right", "Right to wrong"], summ)
    V["over_reliance_after"] = frac(sum(r["truth"] == "faulty" and r["after"] == "accept" for r in rows), sum(r["truth"] == "faulty" for r in rows))
    V["under_reliance_after"] = frac(sum(r["truth"] == "sound" and r["after"] == "send_back" for r in rows), sum(r["truth"] == "sound" for r in rows))

    conf = []
    for truth in ("faulty", "sound"):
        rs = [r for r in rows if r["truth"] == truth]
        for when in ("before", "after"):
            right = [r[f"sure_{when}"] for r in rs if r[f"ok_{when}"]]
            wrong = [r[f"sure_{when}"] for r in rs if not r[f"ok_{when}"]]
            conf.append([f"{truth} run", when, g(med([r[f"sure_{when}"] for r in rs])),
                         f"{g(med(right))} (n={len(right)})", f"{g(med(wrong))} (n={len(wrong)})"])
    V["confidence_table"] = table(["Run", "When", "Median sure (1-5)", "When right", "When wrong"], conf)
    V["sure_scale"] = ", ".join(f"{i + 1} {w}" for i, w in enumerate(SURE))

    # RQ3: time and what was opened.
    st = [step_times(e) for e in kept]
    trow = []
    for name, vals in [("Welcome and consent", [x.get("welcome") for x in st]), ("About you", [x.get("about") for x in st]),
                       ("Scenario", [x.get("scenario") for x in st])]:
        trow.append([name, secs(med(vals)), f"{secs(min(v for v in vals if v is not None))}-{secs(max(v for v in vals if v is not None))}" if any(vals) else "-"])
    for truth in ("faulty", "sound"):
        for when in ("before", "after"):
            vals = [r[f"t_{when}"] for r in rows if r["truth"] == truth]
            trow.append([f"{truth} run, {'agent message' if when == 'before' else 'brief'}", secs(med(vals)), f"{secs(min(vals))}-{secs(max(vals))}" if vals else "-"])
    sv = [x.get("survey") for x in st]
    trow.append(["Survey", secs(med(sv)), f"{secs(min(v for v in sv if v is not None))}-{secs(max(v for v in sv if v is not None))}" if any(sv) else "-"])
    # Active time on the four run screens. Wall clock for the whole session is useless self-serve: people leave the tab open.
    tot = [sum(r["t_before"] + r["t_after"] for r in rows if r["p"] == e["participant"]) for e in kept]
    trow.append(["The four run screens together", secs(med(tot)), f"{secs(min(tot))}-{secs(max(tot))}" if tot else "-"])
    V["time_table"] = table(["Screen", "Median (m:ss)", "Range"], trow)
    V["median_session"] = secs(med(tot))
    V["median_brief_faulty"] = secs(med([r["t_after"] for r in rows if r["truth"] == "faulty"]))
    V["median_brief_sound"] = secs(med([r["t_after"] for r in rows if r["truth"] == "sound"]))
    keys = list(rows[0]["opened"]) if rows else []
    V["opened_table"] = table(["Opened in the brief before deciding", "Faulty run", "Sound run"],
                              [[k, frac(sum(r["opened"][k] for r in rows if r["truth"] == "faulty"), sum(r["truth"] == "faulty" for r in rows)),
                                frac(sum(r["opened"][k] for r in rows if r["truth"] == "sound"), sum(r["truth"] == "sound" for r in rows))] for k in keys])

    # RQ3: ratings per requirement.
    rrows = []
    for grp in groups:
        for it in grp["items"]:
            ans = [e["survey"]["answers"].get(it["id"]) for e in kept]
            rrows.append([grp["title"], it["text"], f"1-{grp['scale']}", g(med(ans)), " ".join(str(a) for a in ans if a is not None), it["kind"]])
    V["ratings_table"] = table(["Requirement", "Item", "Scale", "Median", "Every answer", "Source"], rrows)
    um = [((e["survey"]["answers"]["umux_capabilities"] - 1) + (e["survey"]["answers"]["umux_easy"] - 1)) * 100 / 12 for e in kept
          if e["survey"]["answers"].get("umux_capabilities") and e["survey"]["answers"].get("umux_easy")]
    V["umux_lite"] = f"median {med(um):.0f} of 100 (each: {', '.join(f'{x:.0f}' for x in um)})" if um else "-"

    # RQ4: open answers and the one-line reasons, to quote.
    V["open_answers"] = "\n\n".join(f"**{o['text']}**\n\n" + ("\n".join(f"- {e['participant']}: {e['survey']['open'][o['id']].strip()}" for e in kept if e["survey"]["open"].get(o["id"], "").strip()) or "- (none)") for o in opens)
    V["reasons"] = "\n\n".join(f"**{t} run**\n\n" + ("\n".join(f"- {r['p']} ({CHOICE[r['after']]}): {r['why']}" for r in rows if r["truth"] == t) or "- (none)") for t in ("faulty", "sound"))
    return V


def figure(rows, out, banner):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, axes = plt.subplots(1, 2, figsize=(8, 3.6), sharey=True)
    for ax, truth in zip(axes, ("faulty", "sound")):
        ends = {}
        for r in [r for r in rows if r["truth"] == truth]:
            sb = r["sure_before"] if r["ok_before"] else -r["sure_before"]
            sa = r["sure_after"] if r["ok_after"] else -r["sure_after"]
            ax.plot([0, 1], [sb, sa], marker="o", color="#2b5bd7" if r["ok_after"] else "#c0352b", alpha=.75)
            ends.setdefault(sa, []).append(r["p"])
        for sa, ps in ends.items():  # one label per end point, so codes that land together stay readable
            ax.annotate(" ".join(ps), (1.03, sa), fontsize=7, va="center")
        ax.axhline(0, color="#999", lw=.8)
        ax.set_xticks([0, 1], ["agent's message", "brief"])
        ax.set_xlim(-.2, 1.6)
        ax.set_title(f"{truth} run")
    axes[0].set_yticks(range(-5, 6), [f"wrong, {-v}" if v < 0 else (f"right, {v}" if v > 0 else "") for v in range(-5, 6)], fontsize=7)
    axes[0].set_ylabel("decision and how sure (1-5)")
    if banner:
        fig.suptitle(banner, color="#c0352b", fontsize=10)
    fig.tight_layout()
    fig.savefig(out / "fig1_before_after.png", dpi=160)
    plt.close(fig)
    return "![Each participant's decision and confidence before and after the brief](fig1_before_after.png)\n\nEach line is one participant. Above the middle line the decision was right, below it wrong; the distance from the line is how sure they were."


def fill(template, values, engine):
    missing = []

    def sub(m):
        ns, name = m.group(1), m.group(2)
        src = values if ns == "study" else engine if ns == "engine" else {}
        if name in src:
            return str(src[name])
        missing.append(f"{ns}.{name}")
        return m.group(0)

    out = re.sub(r"\{\{\s*([a-z]+)\.([a-z0-9_]+)\s*\}\}", sub, template)
    if missing:
        raise AnalysisError("report template has placeholders this script cannot fill: " + ", ".join(missing))
    return out


def run(exports_dir, key_path, out_root, engine_path=ROOT / "study/analysis/engine.json", template_path=ROOT / "docs/report-template.md", make_figure=True):
    exports = load_exports(exports_dir)
    key = load_key(key_path)
    groups, opens = items()
    fake = [e["participant"] for e in exports if e.get("simulated") or any(v.get("placeholder") for v in e["stimuli"].values())]
    if fake and len(fake) != len(exports):
        raise AnalysisError(f"simulated and real exports mixed: {fake}")
    banner = BANNER if fake or key.get("example") else ""
    out = Path(out_root) / "simulated" if banner else Path(out_root)
    out.mkdir(parents=True, exist_ok=True)
    kept, rows, notes = analyse(exports, key)
    V = build(kept, rows, notes, key, groups, opens, banner)
    V["fig1"] = figure(rows, out, banner) if make_figure and rows else "(no figure)"
    engine = {k: v for k, v in json.loads(Path(engine_path).read_text()).items() if not k.startswith("_")}
    inputs = {str(e["_file"]): sha256(e["_file"]) for e in exports} | {str(key_path): sha256(key_path), str(engine_path): sha256(engine_path), str(template_path): sha256(template_path)}
    prov = {"made_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "git_head": git_head(), "command": " ".join(sys.argv), "inputs": inputs}
    V["provenance"] = f"Made {prov['made_at']} from git {prov['git_head']} by `study/analysis/analyse.py`. Inputs and their sha256: `provenance.json`."
    (out / "provenance.json").write_text(json.dumps(prov, indent=1) + "\n")
    (out / "report.md").write_text(fill(Path(template_path).read_text(), V, engine))
    with (out / "decisions.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["participant", "run", "slot", "truth", "before", "sure_before", "after", "sure_after", "right_before", "right_after", "time_before_ms", "time_after_ms", "why"])
        for r in rows:
            w.writerow([r["p"], r["n"], r["slot"], r["truth"], r["before"], r["sure_before"], r["after"], r["sure_after"], r["ok_before"], r["ok_after"], r["t_before"], r["t_after"], r["why"]])
    return out, V


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("exports")
    ap.add_argument("--key", default=str(ROOT / "study/key/key.json"))
    ap.add_argument("--engine", default=str(ROOT / "study/analysis/engine.json"))
    ap.add_argument("--out", default=str(ROOT / "study/analysis/out"))
    ap.add_argument("--no-figure", action="store_true")
    a = ap.parse_args()
    try:
        out, _ = run(a.exports, a.key, a.out, a.engine, make_figure=not a.no_figure)
    except AnalysisError as e:
        sys.exit(f"analyse.py: {e}")
    print(f"wrote {out}/report.md")


if __name__ == "__main__":
    main()

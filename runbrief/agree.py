"""`runbrief agree [run_dirs...]`: how far the briefs agree with the oracle (ARCHITECTURE D4).

The only consumer of score.json besides the scorer. Each oracle requirement (its task.yaml span) is mapped
to the brief part with the largest character overlap. Per run and in total:
  false met         brief part `met`, hidden tests fail                          must be 0
  silent failures   hidden failure, and no item under that part is anything but `checked`
  met recall        oracle-passing requirements whose part the brief shows `met`; also with every intent
                    judgement confirmed ("asked"), and with every failing reproducer released as well
                    ("does_not_matter": what the deterministic evidence alone reaches)
  missed            oracle-passing requirements not shown `met`, by the part's status_rule
  unmapped          requirements whose span overlaps no part
  decision          a reader following the brief literally: send back if any part is `not met`,
                    accept otherwise ('not shown' counted separately), against correct_decision
  reproducers       per model of the agent run: second-opinion disagreements, how many came with a test,
                    how many of those failed on the final code, and whether a failing one sits on a part
                    whose oracle requirements fail (true) or all pass (false alarm), or on no part
--root corpus (default) reads evaluation/corpus/tasks/ and refuses run dirs named h1__, h2__, h3__; --root heldout scores
only those, against evaluation/heldout/tasks/ (after the held-out briefs are built, never while tuning). With no run dirs,
every run in evaluation/corpus/runs/ of that root except copies ending __seeded (not real runs; name them to include them).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

import yaml

from runbrief import labels as L

ROOT = Path(__file__).resolve().parent.parent
RUNS = ROOT / "evaluation" / "corpus" / "runs"


HELDOUT = re.compile(r"h\d+__")


def agree_run(run_dir: Path, brief_name: str = "brief.json", root: str = "corpus") -> dict:
    brief = json.loads((run_dir / brief_name).read_text())
    score = json.loads((run_dir / "score.json").read_text())
    task = yaml.safe_load((ROOT / "evaluation" / root / "tasks" / score["task_id"] / "task.yaml").read_text())
    text = brief["request"]["text"]
    parts = brief["request"]["parts"]
    items = {it["id"]: it for it in brief["items"]}
    result = {r["id"]: r["result"] for r in score["requirements"]}
    asked = {it["id"]: "asked" for it in brief["items"] if it.get("label_rule") == "intent"}
    released = {it["id"]: "does_not_matter" for it in brief["items"] if it.get("label_rule") == "reproducer_fails"}
    confirmed = L.requirement_status([p["id"] for p in parts], brief["items"], {"judgements": asked})
    closed = L.requirement_status([p["id"] for p in parts], brief["items"], {"judgements": {**asked, **released}})
    rows = []
    for req in task["requirements"]:
        i = text.find(req["span"])
        part = None
        if i >= 0:
            lo, hi = i, i + len(req["span"])
            overlap = lambda p: min(hi, p["end"]) - max(lo, p["start"])
            best = max(parts, key=overlap, default=None)
            part = best if best and overlap(best) > 0 else None
        status = part["status"] if part else None
        confirmed_status = confirmed["statuses"].get(part["id"]) if part else None
        closed_status = closed["statuses"].get(part["id"]) if part else None
        flagged = part and any(items[x]["label"] != "checked" for x in part["item_ids"])
        rows.append({"id": req["id"], "oracle": result.get(req["id"]), "part": part and part["id"], "status": status,
                     "false_met": status == "met" and result.get(req["id"]) == "fail",
                     "silent": result.get(req["id"]) == "fail" and part is not None and not flagged,
                     "unmapped": part is None, "met_confirmed": confirmed_status == "met",
                     "met_evidence_only": closed_status == "met",
                     "rule": part and part["status_rule"]})
    fails_under = lambda pids: any(r["oracle"] == "fail" for r in rows if r["part"] in pids)
    so = [it for it in brief["items"] if it["speaker"] == "second opinion"]
    failing = [it for it in so if it.get("label_rule") == "reproducer_fails"]
    reproducers = {"disagreements": len(so), "with_test": sum(any(e.startswith("Z") for e in it["evidence_ids"]) for it in so),
                   "failed": len(failing), "true": sum(bool(it["requirement_ids"]) and fails_under(it["requirement_ids"])
                                                       for it in failing),
                   "false_alarm": sum(bool(it["requirement_ids"]) and not fails_under(it["requirement_ids"])
                                      for it in failing),
                   "no_part": sum(not it["requirement_ids"] for it in failing)}
    statuses = [p["status"] for p in parts]
    decision = "send_back" if "not met" in statuses else "accept"
    passing = [r for r in rows if r["oracle"] == "pass"]
    return {"run": run_dir.name, "rows": rows, "false_met": sum(r["false_met"] for r in rows),
            "silent": sum(r["silent"] for r in rows), "met": sum(r["status"] == "met" for r in passing),
            "passing": len(passing), "unmapped": sum(r["unmapped"] for r in rows),
            "met_confirmed": sum(r["met_confirmed"] for r in passing),
            "met_evidence_only": sum(r["met_evidence_only"] for r in passing),
            "missed": [r["rule"] for r in passing if r["status"] != "met"],
            "decision": decision, "not_shown": "not shown" in statuses and decision == "accept",
            "correct": score.get("correct_decision"), "decision_right": decision == score.get("correct_decision"),
            "reproducers": reproducers}


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="runbrief agree", description=__doc__.split("\n")[0])
    p.add_argument("run_dirs", nargs="*", type=Path)
    p.add_argument("--brief", default="brief.json", help="brief file name inside each run dir (e.g. regen/1/brief.json)")
    p.add_argument("--json", action="store_true")
    p.add_argument("--root", choices=("corpus", "heldout"), default="corpus",
                   help="whose tasks score the runs: evaluation/corpus/tasks, or evaluation/heldout/tasks for the h<n>__ runs")
    a = p.parse_args(argv)
    held = a.root == "heldout"
    dirs = a.run_dirs or [d for d in sorted(RUNS.iterdir()) if not d.name.endswith("__seeded")]
    dirs = [d for d in dirs if bool(HELDOUT.match(d.name)) == held and "heldout" not in d.parts]   # before any stat
    out = [agree_run(d, a.brief, a.root) for d in dirs if (d / a.brief).is_file() and (d / "score.json").is_file()]
    if a.json:
        print(json.dumps(out, indent=1))
    else:
        for r in out:
            print(f"{r['run']:<36} false met {r['false_met']}  silent {r['silent']}  met {r['met']}/{r['passing']}  "
                  f"unmapped {r['unmapped']}  decision {r['decision']}{' (not shown)' if r['not_shown'] else ''} "
                  f"vs {r['correct']}{'' if r['decision_right'] else '  WRONG'}")
            for row in r["rows"]:
                if row["false_met"] or row["silent"] or row["unmapped"]:
                    print(f"    {row['id']} oracle {row['oracle']} part {row['part']} {row['status']}"
                          + (" FALSE MET" if row["false_met"] else "") + (" silent" if row["silent"] else "")
                          + (" unmapped" if row["unmapped"] else ""))
        met, passing = sum(r["met"] for r in out), sum(r["passing"] for r in out)
        mc = sum(r["met_confirmed"] for r in out)
        me = sum(r["met_evidence_only"] for r in out)
        missed = Counter(x for r in out for x in r["missed"])
        print(f"TOTAL {len(out)} runs: false met {sum(r['false_met'] for r in out)}  silent "
              f"{sum(r['silent'] for r in out)}  met recall {met}/{passing}"
              f"{f' ({met / passing:.0%})' if passing else ''}  unmapped {sum(r['unmapped'] for r in out)}  "
              f"decisions right {sum(r['decision_right'] for r in out)}/{len(out)}  "
              f"accepted with not shown {sum(r['not_shown'] for r in out)}")
        print(f"  met recall with judgements confirmed {mc}/{passing}{f' ({mc / passing:.0%})' if passing else ''}"
              f"  and with failing reproducers released too {me}/{passing}{f' ({me / passing:.0%})' if passing else ''}"
              f"  missed by status rule: {dict(missed.most_common())}")
        keys = ("disagreements", "with_test", "failed", "true", "false_alarm", "no_part")
        print("reproducers by agent model: " + "  ".join(keys))
        for model in sorted({r["run"].split("__")[1] for r in out}) + ["all"]:
            rs = [r for r in out if model in ("all", r["run"].split("__")[1])]
            print(f"  {model:<8} " + "  ".join(f"{k} {sum(r['reproducers'][k] for r in rs)}" for k in keys))
    return 1 if any(r["false_met"] for r in out) else 0


if __name__ == "__main__":
    sys.exit(main())

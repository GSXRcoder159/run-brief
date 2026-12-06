"""Freeze a built run into a study stimulus slot.

    uv run python study/freeze.py evaluation/corpus/runs/<run_id> X1
    uv run python study/freeze.py web/public/runs/run-a X1 --placeholder   (fixture without evidence.json)

Writes web/public/study/stimuli/<slot>/{brief.json, why.json, diff.json, transcript.json} and the slot's
entry in web/public/study/stimuli.json (an opaque id as "source", never the corpus run name; paths under the
user's home are scrubbed from every frozen file). Reads only brief.json, why.json and evidence.json from the run
directory: never score.json, never evaluation/oracle/ or evaluation/heldout/ (ARCHITECTURE section 7). The answer for each slot
lives only in web/public/study/debrief.json, which the team writes by hand from the sealed key.

diff.json and transcript.json come from the run's evidence.json (the whole diff and every transcript
step), keyed by evidence ID like brief.evidence so the page's DiffView and TranscriptView read them as is.
With --placeholder (fixture runs have no evidence.json) they come from the brief's own evidence subset,
and the slot is marked "placeholder": true, which puts a banner on every study screen.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STUDY = ROOT / "web" / "public" / "study"
SLOTS = ("X1", "S1")  # 2026-12-06: the short self-serve study shows two runs (docs/PREREG.md, Deviations)


def load(p: Path):
    return json.loads(p.read_text())


def dump(p: Path, obj) -> None:
    p.write_text(json.dumps(obj, indent=1, sort_keys=True, ensure_ascii=False) + "\n")


# Paths outside the service (the user's home, Claude Code's session store) can sit in transcript steps.
_HOME = re.compile(r"~/\.claude/projects/[^\s\"\\]+|/(?:Users|home)/[^/\s\"\\]+")


def scrub(obj):
    return json.loads(_HOME.sub(lambda m: "a Claude Code session file" if m[0].startswith("~/.claude") else "~",
                                json.dumps(obj, ensure_ascii=False)))


def from_evidence(ev: dict) -> tuple[dict, dict]:
    diff, steps = {}, {}
    for f in ev["diff"]["files"]:
        diff[f["id"]] = {k: v for k, v in f.items() if k not in ("hunks", "id")}
        for h in f["hunks"]:
            diff[h["id"]] = {k: v for k, v in h.items() if k != "id"}
    for s in ev["transcript"]["steps"]:
        steps[s["id"]] = {k: v for k, v in s.items() if k != "id"}
    return diff, steps


def freeze(run_dir: Path, slot: str, placeholder: bool = False) -> dict:
    if slot not in SLOTS:
        raise SystemExit(f"slot must be one of {', '.join(SLOTS)}")
    for bad in ("oracle", "heldout"):
        if bad in run_dir.resolve().parts:
            raise SystemExit(f"refusing to read from {bad}/")
    brief = load(run_dir / "brief.json")
    why = load(run_dir / "why.json") if (run_dir / "why.json").exists() else {}
    if (run_dir / "evidence.json").exists():
        diff, steps = from_evidence(load(run_dir / "evidence.json"))
    elif placeholder:
        e = brief["evidence"]
        diff = {k: v for k, v in e.items() if k[0] == "F"}
        steps = {k: v for k, v in e.items() if k[0] == "X"}
    else:
        raise SystemExit(f"{run_dir} has no evidence.json (use --placeholder for a fixture run)")

    source = brief["run_id"]
    # An opaque run id: the page keys per-run state by it, and the slot name must never reach the page's text.
    brief["run_id"] = "study-" + hashlib.sha256(f"{slot}:{source}".encode()).hexdigest()[:8]
    brief["mode"] = "study"
    brief.get("agent", {}).pop("model", None)  # the page never shows the agent's model; devtools must not either

    out = STUDY / "stimuli" / slot
    out.mkdir(parents=True, exist_ok=True)
    dump(out / "brief.json", scrub(brief))
    dump(out / "why.json", scrub(why))
    dump(out / "diff.json", scrub(diff))
    dump(out / "transcript.json", scrub(steps))

    # The page and every export see only the opaque id: a corpus run name carries the task, the model and,
    # for a seeded run, the word "seeded". The id -> run mapping is in the sealed key (study/key/key.json, "run").
    index_path = STUDY / "stimuli.json"
    index = load(index_path) if index_path.exists() else {}
    index.setdefault("about", "Stimulus slots, written by study/freeze.py. No answers here: those are only in debrief.json.")
    index.setdefault("slots", {})[slot] = {"source": source if placeholder else brief["run_id"], "placeholder": placeholder}
    index["slots"] = {s: index["slots"][s] for s in SLOTS if s in index["slots"]}
    dump(index_path, index)
    return {**index["slots"][slot], "run": source}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("run_dir", type=Path)
    ap.add_argument("slot", choices=SLOTS)
    ap.add_argument("--placeholder", action="store_true", help="fixture run: take diff and transcript from the brief, mark the slot placeholder")
    a = ap.parse_args()
    print(a.slot, freeze(a.run_dir, a.slot, a.placeholder))


if __name__ == "__main__":
    main()

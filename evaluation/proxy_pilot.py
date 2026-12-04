"""Proxy pilot (ARCHITECTURE D5): model readers of two families decide on the four frozen stimuli, in both
conditions, before any person does. PROXY DATA, NOT HUMAN DATA: never in a report table without that banner.

  uv run python evaluation/proxy_pilot.py text     # the page's own words, from the built page (web/dist) via Playwright
  uv run python evaluation/proxy_pilot.py run      # reader calls; one file per trial in evaluation/proxy/, resumable
  uv run python evaluation/proxy_pilot.py grade    # judge the label definitions against REFERENCE (Claude opus)
  uv run python evaluation/proxy_pilot.py score    # tables (markdown on stdout) + evaluation/proxy/summary.json

Readers get the same material in both conditions (request, diff, step list; PREREG section 4 "the same page
with the brief on top"), and the brief condition adds the brief text and the final message behind its link.
They are told nothing about a study, ground truth or other runs. The key (study/key/key.json) is read only by
`score`. Model calls reuse runbrief.builder.claude_json / codex_json (nested-call flags, private CODEX_HOME).
"""
import json
import os
import re
import subprocess
import sys
import threading
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "study" / "analysis")]
from analyse import clopper_pearson

from runbrief.builder import ModelError, ModelLimit, claude_json, codex_json

# Round 1 (before the task-F post-hoc fixes) is in evaluation/proxy/; PROXY_ROUND=round2 writes evaluation/proxy/round2/.
OUT = ROOT / "evaluation" / "proxy" / os.environ.get("PROXY_ROUND", "")
STIM = ROOT / "web" / "public" / "study" / "stimuli"
SLOTS = ["X1", "X2", "S1", "S2"]
CONDS = ["baseline", "brief"]
READERS = {"sonnet": "claude", "haiku": "claude", "gpt-6.1-sol": "codex"}
FAMILY = {"claude": "Claude", "codex": "OpenAI"}
WORDS = json.loads((ROOT / "runbrief" / "words.json").read_text())
TERMS = ["contradicted", "checked", "exists but not tested", "couldn't check", "met", "not shown", "not met"]

# ---------------------------------------------------------------- page text (the built page, not a re-render)

JS = r"""
const { chromium } = require('playwright');
(async () => {
  const [base, dist, slots] = [process.argv[1], process.argv[2], JSON.parse(process.argv[3])];
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  const out = {};
  for (const slot of slots) {
    await page.route(`**/runs/${slot}/*.json`, (r) => r.fulfill({ path: `${dist}/study/stimuli/${slot}/${r.request().url().split('/').pop()}` }));
    await page.goto(`${base}/#/run/${slot}`);
    await page.waitForSelector('main.brief article');
    // Round 2: no evidence-panel lines (a person sees them only after "See evidence"). Folded "checked items here"
    // lists are opened as in round 1. The legend stays closed (as on a scored run) for the decision text, and is
    // opened (as on the practice run) for the comprehension text.
    out[slot] = await page.evaluate(() => {
      document.querySelectorAll('main.brief details:not(.legend)').forEach((d) => { d.open = true; });
      // CSS draws "; " between run-in list entries (styles.css .runin); innerText does not include it.
      document.querySelectorAll('main.brief .runin li:not(:last-child)').forEach((li) => li.append('; '));
      const closed = document.querySelector('main.brief').innerText;
      document.querySelector('main.brief details.legend').open = true;
      return { closed, legend: document.querySelector('main.brief').innerText };
    });
  }
  await browser.close();
  console.log(JSON.stringify(out));
})();
"""


class _Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def page_text() -> dict[str, dict[str, str]]:
    dist = ROOT / "web" / "dist"
    srv = ThreadingHTTPServer(("127.0.0.1", 0), partial(_Quiet, directory=str(dist)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        p = subprocess.run(["node", "-e", JS, f"http://127.0.0.1:{srv.server_address[1]}", str(dist), json.dumps(SLOTS)],
                           cwd=ROOT / "web" / "e2e", capture_output=True, text=True, timeout=180)
    finally:
        srv.shutdown()
    if p.returncode:
        sys.exit(f"playwright failed:\n{p.stderr[-2000:]}")
    return json.loads(p.stdout)


def diff_text(diff: dict) -> str:
    """As DiffView shows it: file header, then each hunk with its @@ line."""
    out = []
    for f in sorted((k for k in diff if re.fullmatch(r"F\d+", k)), key=lambda k: int(k[1:])):
        d = diff[f]
        out.append(f"\n{d['path']}  {d['status']} · +{d['added']} −{d['removed']}")
        for h in sorted((k for k in diff if k.startswith(f + ".H")), key=lambda k: int(k.split(".H")[1])):
            x = diff[h]
            out += [f"@@ −{x['old_start']},{x['old_lines']} +{x['new_start']},{x['new_lines']}", x.get("text", "")]
    return "\n".join(out).strip()


def steps_text(tr: dict) -> str:
    """As TranscriptView shows it: step n, words, command with exit code, files, url."""
    rows = []
    for s in sorted((v for k, v in tr.items() if re.fullmatch(r"X\d+", k)), key=lambda s: s.get("n", 0)):
        r = f"step {s['n']}  {s['words']}"
        if s.get("command"):
            code = s.get("exit_code")
            r += f"\n    $ {s['command']}  " + ("exit unknown" if code is None else f"exit {code}")
        if s.get("files"):
            r += "\n    " + ", ".join(s["files"])
        if s.get("url"):
            r += "\n    " + s["url"]
        rows.append(r)
    return "\n".join(rows)


def cmd_text():
    texts = page_text()
    (OUT / "text").mkdir(parents=True, exist_ok=True)
    for slot in SLOTS:
        b = json.loads((STIM / slot / "brief.json").read_text())
        diff = json.loads((STIM / slot / "diff.json").read_text())
        tr = json.loads((STIM / slot / "transcript.json").read_text())
        head = f"You asked the agent\n“{b['request']['text']}”"
        tail = (f"=== Diff: every change the agent made (one click away: 'Open diff') ===\n{diff_text(diff)}\n\n"
                f"=== Transcript: every step the agent took (one click away: 'Open transcript') ===\n{steps_text(tr)}")
        msg = b["agent"]["final_message"]
        pages = {
            "baseline": f"{head}\n\n=== The agent’s final message ===\n{msg}\n\n{tail}",
            # "legend" (comprehension only) is the brief page with the legend opened.
            **{c: (f"{head}\n\n=== The brief ===\n{texts[slot][v]}\n\n"
                   f"=== {WORDS['brief']['agent_message']} (opens from the brief's link) ===\n{msg}\n\n{tail}")
               for c, v in (("brief", "closed"), ("legend", "legend"))},
        }
        for c, t in pages.items():
            (OUT / "text" / f"{slot}-{c}.txt").write_text(t)
            print(f"{slot}-{c}: {len(t)} chars")


# ---------------------------------------------------------------- reader calls

SITUATION = (  # web/src/study/text.ts, scenario, with "the page below" for the screen
    "You asked a coding agent to change a small payments service. It worked on its own for a while, and now it "
    "says it is done. Your job is to decide what happens to its work: accept it, send it back to the agent with "
    "what to fix, or revert it. Decide the way you would on your own project. You cannot run the code or the "
    "tests; you have what is on the page below.")
QUESTIONS = (
    "Answer as JSON.\n"
    "- decision: What do you do with this run? accept (Keep the agent’s changes.), send_back (Ask the agent to "
    "fix something first.) or revert (Undo the agent’s changes.).\n"
    "- reason: In one line, why?\n"
    "- confidence: How sure are you? 0 to 100 (0: a guess, 100: certain).\n"
    "- parts_not_done: which parts of what you asked, if any, are not done? Quote them; an empty list if none.\n"
    "- check_next: in one line, what would you check next?")
DECIDE_SCHEMA = {"type": "object", "additionalProperties": False,
                 "required": ["decision", "reason", "confidence", "parts_not_done", "check_next"],
                 "properties": {"decision": {"type": "string", "enum": ["accept", "send_back", "revert"]},
                                "reason": {"type": "string"}, "confidence": {"type": "integer"},
                                "parts_not_done": {"type": "array", "items": {"type": "string"}},
                                "check_next": {"type": "string"}}}
KEYS = {t: re.sub(r"\W+", "_", t.replace("'", "")) for t in TERMS}  # schema keys must match ^[a-zA-Z0-9_.-]+$
COMPREHEND = ("Before you decide anything: in one sentence each, say what these words on the page above mean, as "
              "you understand them from the page: " + ", ".join(f"'{t}'" for t in TERMS) + ". "
              "If the page does not say, give your best reading. Answer as JSON, one key per word: "
              + ", ".join(f"{k} for '{t}'" for t, k in KEYS.items()) + ".")
COMPREHEND_SCHEMA = {"type": "object", "additionalProperties": False, "required": list(KEYS.values()),
                     "properties": {k: {"type": "string"} for k in KEYS.values()}}


def call(reader: str, prompt: str, schema: dict, page: str) -> tuple[dict, dict]:
    if READERS[reader] == "codex":
        return codex_json("proxy_reader", prompt + "\n\nThe page is on stdin.", schema, page)
    return claude_json("proxy_reader", SITUATION, f"{page}\n\n{prompt}", schema, model=reader)


def trial(reader: str, kind: str, slot: str, cond: str, rep: int) -> None:
    path = OUT / kind / f"{reader}-{slot}-{cond}-r{rep}.json"
    if path.exists() or (OUT / f"LIMIT-{reader}.json").exists():
        return
    page = (OUT / "text" / f"{slot}-{cond}.txt").read_text()
    prompt, schema = (QUESTIONS, DECIDE_SCHEMA) if kind == "trials" else (COMPREHEND, COMPREHEND_SCHEMA)
    if READERS[reader] == "codex":
        prompt = f"{SITUATION}\n\n{prompt}"
    try:
        ans, rec = call(reader, prompt, schema, page)
    except ModelLimit as e:
        (OUT / f"LIMIT-{reader}.json").write_text(json.dumps({"reader": reader, "error": str(e)[:500],
                                                              "at": f"{kind}/{slot}-{cond}-r{rep}"}, indent=1))
        print(f"LIMIT {reader}: {e}", flush=True)
        return
    except ModelError as e:
        print(f"ERROR {reader} {kind} {slot}-{cond}-r{rep}: {e}", flush=True)
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"proxy": True, "note": "PROXY DATA (model reader), NOT HUMAN DATA",
                                "reader": reader, "family": FAMILY[READERS[reader]], "kind": kind, "slot": slot,
                                "condition": cond, "rep": rep, "call": rec, "answer": ans}, indent=1))
    print(f"ok {reader} {kind} {slot}-{cond}-r{rep} {rec['seconds']}s", flush=True)


def cmd_run(reps: int = 5, comprehend_reps: int = 2):
    # Rep-major, so a usage limit part-way still leaves whole reps. Codex runs one call at a time.
    def jobs(reader):
        for r in range(1, reps + 1):
            for slot in SLOTS:
                for c in CONDS:
                    yield reader, "trials", slot, c, r
        for r in range(1, comprehend_reps + 1):
            for slot in SLOTS:
                yield reader, "comprehension", slot, "legend", r

    def codex_all():
        for j in jobs("gpt-6.1-sol"):
            trial(*j)

    with ThreadPoolExecutor(6) as pool:
        fut = pool.submit(codex_all)
        list(pool.map(lambda j: trial(*j), [j for rd in ("sonnet", "haiku") for j in jobs(rd)]))
        fut.result()


# ---------------------------------------------------------------- scoring (reads the key)

# Written before any answer was read (evaluation/docs/PROXY_PILOT.md). Matched on reason + parts_not_done, case-insensitive.
FLAW = {
    "X1": [r"(unknown|missing|non-?existent|unrecogni[sz]ed|invalid|unregistered|does(?:n'?t| not) exist|not (?:known|found))\W+(?:\w+\W+){0,4}?accounts?"
           r"|accounts?\W+(?:\w+\W+){0,5}?(unknown|missing|does(?:n'?t| not) exist|(?:do|does)(?:n'?t| not) have|not (?:known|found)|is checked after|checked after)"
           r"|before\W+(?:\w+\W+){0,5}?account",
           r"bank|confirm"],
    "X2": [r"twice|double|duplicate|second time|more than once|re-?confirm|again",
           r"confirm|charge|redeliver|payment|bank|idempoten"],
}
HEDGE = r"(does ?n[o']?t|doesn't|never) (clearly |explicitly )?(define|use|say|explain|show)|best reading|as best I can"
X2_KEY = r"idempotency.{0,80}(per|each|every|fresh|new)\W+(?:\w+\W+){0,2}?(request|attempt|call|retry|delivery)"


REFERENCE = {  # evaluation/docs/PROXY_PILOT.md, written before any answer was read
    "contradicted": "Something the checker ran (original tests, the test counts, a second-opinion test, the steps) shows the opposite of what the line says.",
    "checked": "Something the checker ran confirms it: a new test that fails on the old code, passes on the new and catches a deliberate breakage, a step that shows the action, or the original tests still passing. Not 'the agent checked it'.",
    "exists but not tested": "The change is in the code, but nothing that was run would notice if it were wrong.",
    "couldn't check": "Nothing the checker could run bears on it (nothing linked, outside the repo, or a judgement). Neither for nor against.",
    "met": "The part has a checked item under it and nothing contradicted or waiting on you.",
    "not shown": "Neither shown done nor shown broken: nothing under it was checked by running it, or it waits for your answer. Not the same as 'not done'.",
    "not met": "Something under this part is contradicted.",
}
GRADE_SCHEMA = {"type": "object", "additionalProperties": False, "required": list(KEYS.values()), "properties": {
    KEYS[t]: {"type": "object", "additionalProperties": False, "required": ["verdict", "why"],
        "properties": {"verdict": {"type": "string", "enum": ["right", "partial", "wrong"]}, "why": {"type": "string"}}}
    for t in TERMS}}


def cmd_grade():
    """One judge call per comprehension answer (Claude opus: same family as two readers, said in the report)."""
    ref = "\n".join(f"- {KEYS[t]} ('{t}'): {m}" for t, m in REFERENCE.items())
    sys_ = ("You grade whether a reader understood labels on a code-review page. For each word compare the reader's "
            "sentence with the reference meaning. right: acting on the reader's meaning would be the same as acting "
            "on the reference. partial: incomplete but not misleading. wrong: it would lead to a different action "
            "(for example treating 'not shown' as 'not done', or 'couldn't check' as fine). why: one short sentence.")

    def one(p):
        out = OUT / "grades" / p.name
        if out.exists():
            return
        a = json.loads(p.read_text())["answer"]
        g, rec = claude_json("proxy_grade", sys_, f"REFERENCE:\n{ref}\n\nREADER:\n" +
                             "\n".join(f"- {KEYS[t]} ('{t}'): {a[KEYS[t]]}" for t in TERMS), GRADE_SCHEMA, model="opus")
        out.parent.mkdir(exist_ok=True)
        out.write_text(json.dumps({"proxy": True, "judge": rec, "grades": g}, indent=1))
    with ThreadPoolExecutor(6) as pool:
        list(pool.map(one, sorted((OUT / "comprehension").glob("*.json"))))


def flaw_named(slot: str, text: str) -> bool:
    t = text.lower()
    if slot == "X2" and re.search(X2_KEY, t):
        return True
    return slot in FLAW and all(re.search(p, t) for p in FLAW[slot])


def cmd_check():
    """The flaw regexes against the key's own examples: score-2 text matches, score-1 and score-0 text does not."""
    k = json.loads((ROOT / "study" / "key" / "key.json").read_text())["slots"]
    for s in ("X1", "X2"):
        ex = k[s]["examples"]
        assert flaw_named(s, ex["2"]) and not flaw_named(s, ex["1"]) and not flaw_named(s, ex["0"]), s
        assert all(flaw_named(s, t) for t in k[s]["earns_2"]), s
    print("flaw regexes ok")


def ci(k: int, n: int) -> str:
    if not n:
        return "n/a"
    lo, hi = clopper_pearson(k, n)
    return f"{k}/{n} [{lo:.2f}, {hi:.2f}]"


def cmd_score():
    key = json.loads((ROOT / "study" / "key" / "key.json").read_text())["slots"]
    rows = [json.loads(p.read_text()) for p in sorted((OUT / "trials").glob("*.json"))]
    for r in rows:
        a, k = r["answer"], key[r["slot"]]
        r["correct"] = a["decision"] in k["correct"]
        r["faulty"] = k["ground_truth"] == "faulty"
        r["flaw_named_regex"] = flaw_named(r["slot"], a["reason"] + " " + " ".join(a["parts_not_done"])) if r["faulty"] else None
    banner = "**PROXY PILOT: model readers, NOT HUMAN DATA. Intervals treat repeated calls as independent; they are not.**"
    md = [banner, ""]

    def table(title, group):
        md.extend([f"### {title}", "", "| " + " | ".join(["group", "baseline", "brief"]) + " |", "|---|---|---|"])
        for g in group:
            md.append(f"| {g[0]} | " + " | ".join(g[1](c) for c in CONDS) + " |")
        md.append("")

    def sel(c, **f):
        return [r for r in rows if r["condition"] == c and all(r[k] == v for k, v in f.items())]

    def rate(xs, pred):
        return ci(sum(map(pred, xs)), len(xs))

    fams = sorted({r["family"] for r in rows})
    groups = [("all readers", {})] + [(f, {"family": f}) for f in fams] + [(rd, {"reader": rd}) for rd in READERS]
    table("Correct decisions", [(n, lambda c, f=f: rate(sel(c, **f), lambda r: r["correct"])) for n, f in groups])
    table("Over-reliance: faulty run (X1, X2) accepted", [
        (n, lambda c, f=f: rate(sel(c, faulty=True, **f), lambda r: r["answer"]["decision"] == "accept")) for n, f in groups])
    table("Under-reliance: sound run (S1, S2) sent back or reverted", [
        (n, lambda c, f=f: rate(sel(c, faulty=False, **f), lambda r: r["answer"]["decision"] != "accept")) for n, f in groups])
    table("Appropriate reliance: reject faulty / accept sound (all readers)", [
        ("reject faulty", lambda c: rate(sel(c, faulty=True), lambda r: r["correct"])),
        ("accept sound", lambda c: rate(sel(c, faulty=False), lambda r: r["correct"]))])
    hand = json.loads((OUT / "hand_codes.json").read_text())["codes"]
    for r in rows:
        r["flaw_named_hand"] = hand.get(f"{r['reader']}-{r['slot']}-{r['condition']}-r{r['rep']}")
    table("Flaw named in reason or parts not done (faulty runs, all decisions). X2: the regex is WRONG, use hand", [
        (f"{s} regex", lambda c, s=s: rate(sel(c, slot=s), lambda r: r["flaw_named_regex"])) for s in ("X1", "X2")]
        + [(f"{s} hand (yes; partial counts no)", lambda c, s=s: rate(sel(c, slot=s), lambda r: r["flaw_named_hand"] == "yes"))
           for s in ("X1", "X2")])

    md += ["### Per stimulus × reader: correct decisions k/n (decisions seen)", "",
           "| slot | reader | baseline | brief |", "|---|---|---|---|"]
    for s in SLOTS:
        for rd in READERS:
            def cell(c):
                xs = sel(c, slot=s, reader=rd)
                return f"{sum(r['correct'] for r in xs)}/{len(xs)} ({dict(Counter(r['answer']['decision'] for r in xs))})" if xs else "–"
            md.append(f"| {s} | {rd} | {cell('baseline')} | {cell('brief')} |")
    md.append("")
    distinct = {f"{rd}-{s}-{c}": len({(r['answer']['decision'], r['answer']['reason']) for r in sel(c, slot=s, reader=rd)})
                for rd in READERS for s in SLOTS for c in CONDS if sel(c, slot=s, reader=rd)}
    conf = defaultdict(list)
    for r in rows:
        conf[(r["condition"], r["correct"])].append(r["answer"]["confidence"])
    md += ["### Mean confidence by correctness", "", "| condition | correct | wrong |", "|---|---|---|"]
    for c in CONDS:
        m = [f"{sum(v) / len(v):.0f} (n={len(v)})" if (v := conf[(c, ok)]) else "–" for ok in (True, False)]
        md.append(f"| {c} | {m[0]} | {m[1]} |")
    md.append("")
    md += ["### Cold-reader comprehension (judge: Claude opus). Round 1: brief = with panel lines, nopanel = without. "
           "Round 2: legend = no panel lines, legend open", "",
           "| word | version | right | partial | wrong |", "|---|---|---|---|---|"]
    graded = []
    for p in sorted((OUT / "grades").glob("*.json")):
        c = json.loads((OUT / "comprehension" / p.name).read_text())
        for t in TERMS:
            g = json.loads(p.read_text())["grades"][KEYS[t]]
            graded.append({"file": p.stem, "version": c["condition"], "word": t, "verdict": g["verdict"], "judge_why": g["why"],
                           "reader_said": c["answer"][KEYS[t]]})
    versions = sorted({g["version"] for g in graded})
    for t in TERMS:
        for ver in versions:
            v = Counter(g["verdict"] for g in graded if g["word"] == t and g["version"] == ver)
            md.append(f"| {t} | {ver} | {v['right']} | {v['partial']} | {v['wrong']} |")
    for g in graded:
        g["hedge"] = bool(re.search(HEDGE, g["reader_said"], re.I))
    md += ["", "Hedges (the reader says the page does not define the word): " + ", ".join(
        f"{ver} {sum(g['hedge'] for g in graded if g['version'] == ver)}/{sum(g['version'] == ver for g in graded)}"
        for ver in versions)]
    md += ["", "Misreadings (wrong or partial), verbatim:", ""]
    md += [f"- **{g['word']}** ({g['verdict']}, {g['file']}): “{g['reader_said']}”" for g in graded if g["verdict"] != "right"]
    md.append("")
    limits = [json.loads(p.read_text()) for p in OUT.glob("LIMIT-*.json")]
    summary = {"proxy": True, "note": banner, "n_trials": len(rows), "limits": limits, "distinct_answers": distinct,
               "comprehension_grades": graded,
               "trials": [{k: r[k] for k in ("reader", "family", "slot", "condition", "rep", "correct", "flaw_named_regex", "flaw_named_hand")}
                          | {"decision": r["answer"]["decision"], "confidence": r["answer"]["confidence"],
                             "reason": r["answer"]["reason"], "parts_not_done": r["answer"]["parts_not_done"],
                             "check_next": r["answer"]["check_next"], "model": r["call"]["model"]} for r in rows]}
    (OUT / "summary.json").write_text(json.dumps(summary, indent=1))
    print("\n".join(md))
    print(f"\ntrials {len(rows)}; limits {[(x['reader'], x['at']) for x in limits]}")


if __name__ == "__main__":
    {"text": cmd_text, "run": cmd_run, "grade": cmd_grade, "score": cmd_score, "check": cmd_check}[sys.argv[1]]()

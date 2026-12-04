"""`runbrief brief <run_dir>`: evidence -> brief.json, written as each stage lands (ARCHITECTURE section 5).

Order: a first brief.json from the request, the final message and the transcript steps (also written by
`capture.finish` within a second of Stop); evidence (computed if missing) -> an evidence-only brief. Then,
in parallel: split the request, split the final message, and the second opinion (it needs neither); the
second opinion's reproducer tests run on the final code as soon as it returns. Links follow the splits,
then the plain-language words. Every write recomputes labels and statuses through labels.py, which is
the only place they are set. why.json (answers recorded ahead of time) comes last.

    runbrief brief <run_dir> [--regen] [--no-why] [--relabel] [--second-opinion]
    runbrief stability <run_dir> [-n 5]

Reads only these files of a run directory, by name: meta.json, request.txt, final_message.txt,
transcript.jsonl and repo.bundle (through the engine), evidence.json, and its own outputs. Never score*.json
(section 7).
"""

from __future__ import annotations

import argparse
import copy
import json
import os
import re
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlsplit

from runbrief import builder as M
from runbrief import labels as L
from runbrief import transcript as T

B = M.B
W = M.WORDS


def _read(path: Path, default=None):
    return json.loads(path.read_text()) if path.is_file() else default


def write_json(path: Path, data) -> None:
    """Atomic: the page polls brief.json while progress is running."""
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n")
    os.replace(tmp, path)


# ---------------------------------------------------------------- rule-written lines

def check_headline(k: dict, evidence: dict) -> str:
    tests = {**{p["id"]: p["nodeid"] for p in evidence["suites"]["p2p"]},
             **{n["id"]: n["nodeid"] for n in evidence["suites"]["f2p"]}}
    test = next((M.test_words(tests[e]) for e in k["evidence"] if e in tests), "")
    lines = sum(u["end"] - u["start"] + 1 for u in evidence["coverage"]["uncovered"] if u["id"] in k["evidence"])
    kind = k["kind"] + ("_one" if lines == 1 and k["kind"] + "_one" in B["headline"] else "")
    text = M.fmt(B["headline"].get(kind, k["words"]), test=test, n=lines)
    return text if M.surface_ok(text) else M.plain(text)


def change_words(change: dict) -> str:
    """The engine's test-change sentence without test jargon ("The fixture settings was changed.")."""
    kind = {"fixture_changed": "A shared test setup", "other": "A test helper"}.get(change["kind"])
    return f"{kind} was changed." if kind else M.plain(change["words"])


def claim_headline(text: str) -> str:
    h = M.fmt(B["headline"]["claim"], claim=M.plain(text.strip().rstrip(".")))
    return h if M.surface_ok(h) else B["headline"]["claim_generic"]


def found_by_rule(ids: list[str], evidence: dict) -> str:
    words = {e["id"]: e["words"] for e in evidence["index"]}
    got = [words[i].rstrip(".") for i in ids if i in words and not i.startswith("K")][:3]
    return (". ".join(got) + ".") if got else W["panel"]["no_evidence_ids"]


def checked_line(evidence: dict, items: list[dict], so: dict) -> dict:
    c, nc = B["checked"], B["not_checked"]
    su = evidence.get("suites") or {"p2p": [], "f2p": []}   # absent while evidence is still running
    out, notc = [], []
    if su["p2p"]:
        bad = {p["id"] for p in su["p2p"] if p["on_base"] == "passed" and p["on_final_code"] != "passed"}
        judged = {e for it in items if it["label_rule"] == "intent" for e in it["evidence_ids"]}
        result = M.fmt(c["fail_judged" if bad <= judged else "fail"], n=len(bad)) if bad else c["all_pass"]
        out.append(M.fmt(c["p2p"], n=len(su["p2p"]), result=result))
    f = su.get("final")
    if f:
        total, bad = f["passed"] + f["failed"] + f["errors"] + f["skipped"], f["failed"] + f["errors"]
        out.append(M.fmt(c["final"], n=total, result=M.fmt(c["fail"], n=bad) if bad else c["all_pass"]))
    if su["f2p"]:
        fails = sum(n["on_base_code"] != "passed" for n in su["f2p"])
        passes = len(su["f2p"]) - fails
        res = ", ".join(x for x in (M.fmt(c["fail"], n=fails) if fails else "",
                                    M.fmt(c["pass"], n=passes) if passes else "") if x)
        out.append(M.fmt(c["f2p"], n=len(su["f2p"]), result=res))
    mutation = evidence.get("mutation") or {}
    mutants = [m for m in mutation.get("mutants", []) if m["status"] != "invalid"]
    if mutants:
        out.append(M.fmt(c["mutants"], n=len(mutants), k=sum(m["status"] == "killed" for m in mutants)))
    tr = evidence.get("transcript") or {}
    if tr.get("steps"):
        out.append(M.fmt(c["steps"], n=len(tr["steps"])))
    reps = [d["reproducer"] for d in so.get("disagreements", []) if d.get("reproducer")]
    if reps:
        bad = sum(z["outcome"] == "failed" for z in reps)
        out.append(M.fmt(c["reproducers"], n=len(reps), result=M.fmt(c["fail"], n=bad) if bad else
                         ", ".join(f"{k} {v}" for k, v in (("pass", sum(z["outcome"] == "passed" for z in reps)),
                                                          ("could not run", sum(z["outcome"] == "error" for z in reps)))
                                   if v) or c["all_pass"]))

    hosts = sorted({urlsplit(s["url"]).hostname or "" for s in tr.get("steps", [])
                    if s["kind"] == "network" and s.get("is_error") and s.get("url")} - {""})
    notc += [M.fmt(nc["host"], host=h) for h in hosts]
    unc = sum(u["end"] - u["start"] + 1 for u in (evidence.get("coverage") or {}).get("uncovered", []))
    surv = sum(m["status"] == "survived" for m in mutants)
    skipped = sum(q["end"] - q["start"] + 1 for q in mutation.get("not_examined", []))
    for key, n in (("uncovered", unc), ("survived", surv), ("not_examined", skipped)):
        if n:
            notc.append(nc[key + "_one"] if n == 1 else M.fmt(nc[key], n=n))
    if tr and not (tr.get("facts") or {}).get("tests_ran_after_last_edit"):
        notc.append(nc["no_tests_run"])
    cc = sum(1 for it in items if it["label"] == L.COULDNT and it["speaker"] == "agent" and not it.get("judgement"))
    if cc:
        notc.append(nc["couldnt_one"] if cc == 1 else M.fmt(nc["couldnt"], n=cc))
    judged = sum(1 for it in items if it["label_rule"] in ("intent", "opinion_only"))
    if judged:
        notc.append(nc["model_only_one"] if judged == 1 else M.fmt(nc["model_only"], n=judged))
    if so.get("state") in ("failed", "skipped"):
        notc.append(M.fmt(nc["second_opinion"], note=M.plain(so.get("note") or so["state"])))
    return {"checked": out, "not_checked": [x if M.surface_ok(x) else M.plain(x) for x in notc]}


def decide_words(evidence: dict, statuses: dict, n_not_checked: int) -> dict:
    d = W["decide"]
    files = [f["path"] for f in evidence["diff"]["files"]]
    nm = sum(s == L.NOT_MET for s in statuses.values())
    ns = sum(s == L.NOT_SHOWN for s in statuses.values())
    parts = [M.fmt(d["accept_not_met_one"] if nm == 1 else d["accept_not_met"], n=nm) if nm else "",
             M.fmt(d["accept_not_shown_one"] if ns == 1 else d["accept_not_shown"], n=ns) if ns else ""]
    head = M.fmt(d["accept_files"], files=len(files))
    accept = (head + M.fmt(d["accept_open"], summary=d["accept_and"].join(p for p in parts if p)) if nm or ns
              else head + (d["accept_none_one"] if n_not_checked == 1 else M.fmt(d["accept_none"], k=n_not_checked)))
    revert = B["decide"]["revert_one"] if len(files) == 1 else M.fmt(B["decide"]["revert"], n=len(files))
    return {"accept": {"words": accept}, "send_back": {"words": M.fmt(d["send_back_none"], answer="")},
            "revert": {"words": revert, "files": files}}


ASKS = re.compile(r"\W*(open )?(questions?|decisions?)( for you)?\b", re.I)


def question_of(final_message: str) -> dict | None:
    """What the agent asks the user: every paragraph that ends with a question mark or opens with "Question(s)" or
    "Decision(s) for you". Not "let me know if..." offers, which nearly every message ends with."""
    paras = [p.strip() for p in final_message.strip().split("\n\n")]
    asks = [p for p in paras if p and (ASKS.match(p) or p.rstrip("*_ ").endswith("?"))]
    return {"text": "\n\n".join(asks).replace("**", "")} if asks else None   # bold markers would show as is


def evidence_subset(evidence: dict, items: list[dict], extra_checks: list[dict], reproducers=()) -> dict:
    out = {}
    tr = evidence.get("transcript") or {}
    for s in tr.get("steps", []):
        out[s["id"]] = s
    for f in evidence["diff"]["files"]:
        out[f["id"]] = {k: f[k] for k in ("path", "status", "is_test", "added", "removed")}
        for h in f["hunks"]:
            out[h["id"]] = h
    pool = {r["id"]: r for r in (*evidence["suites"]["p2p"], *evidence["suites"]["f2p"], *evidence["test_changes"],
                                 *evidence["coverage"]["uncovered"], *evidence["mutation"]["mutants"],
                                 *evidence["mutation"].get("not_examined", []), *evidence["checks"], *extra_checks,
                                 *reproducers)}
    want = {i for it in items for i in it["evidence_ids"]}
    want |= {e for i in list(want) if i.startswith("K") and i in pool for e in pool[i]["evidence"]}
    for i in sorted(want):
        if i in pool and i not in out:
            out[i] = {k: v for k, v in pool[i].items() if k != "claim"}
    return out


# ---------------------------------------------------------------- assembly (pure)

def lower_first(phrase: str) -> str:
    """'Ledger rows' -> 'ledger rows'; 'README updates', 'HTTP dates', 'Retry-After parsing' stay as written."""
    first = phrase.split(" ", 1)[0]
    return phrase[:1].lower() + phrase[1:] if re.fullmatch(r"[A-Z][a-z]+(-[a-z]+)*", first) else phrase


EMPTY_OPENER = re.compile(r"If you accept (this|the work)( as (it )?is)?, ")


def bare_consequence(text: str | None) -> str | None:
    """Drop the opener the words prompt invites ("If you accept this as is, ..."): the page already says a
    consequence is what could go wrong if you accept, and five in a row read identically."""
    m = EMPTY_OPENER.match(text or "")
    return text[m.end():][:1].upper() + text[m.end() + 1:] if m and len(text) > m.end() else text


def assemble(run_id: str, mode: str, meta: dict, evidence: dict, final_message: str, st: dict) -> dict:
    """The whole brief from what has landed so far in st. Labels and statuses only via labels.py."""
    extra = st.get("extra_checks", [])
    so = st.get("so") or {}
    reps = [d["reproducer"] for d in so.get("disagreements", []) if (d.get("reproducer") or {}).get("id")]
    ev = M.with_checks(evidence, extra)
    ev = {**ev, "reproducers": reps,
          "index": ev["index"] + [{"id": z["id"], "type": "reproducer", "words": z["words"]} for z in reps]}
    links = st.get("links") or {"parts": {}, "claims": {}, "checks": {}, "intent": {}}
    intents = {k: v["request_span"] for k, v in links["intent"].items()}
    words = st.get("words") or {}
    model = st.get("words_model")
    parts = st.get("parts") or []
    items: list[dict] = []

    def add(item_links: dict, **it):
        lab = L.item_label(item_links, ev)
        it = {"id": f"I{len(items) + 1}", **it, **lab}
        items.append(it)
        return it

    for k in evidence["checks"] + [k for k in extra if k["kind"] == "original_tests_pass"]:
        if k["kind"] == "test_changed_original_passes":
            continue   # information only (section 4): no item, no flag
        ids = [k["id"], *k["evidence"]]
        intent = links["intent"].get(k["id"])
        it = add({"evidence_ids": ids, "request_span": (intent or {}).get("request_span")},
                 key=k["id"], speaker="checker", headline=check_headline(k, evidence),
                 requirement_ids=list(links["checks"].get(k["id"], [])), evidence_ids=ids,
                 looked_for=B["looked_for"].get(k["kind"], ""), found=found_by_rule(k["evidence"], evidence))
        if it["label_rule"] == "intent":
            it["looked_for"] = B["looked_for"]["intent"]
            it["judgement"] = {"text": intent["judgement"], "model": st.get("links_model"),
                               "request_span": intent["request_span"], "needs_confirmation": True}
    for c in st.get("claims") or []:
        if "links" not in st:
            break   # a claim shows once it is linked; before that it would read "couldn't check"
        lk = links["claims"].get(c["id"], {"part_ids": [], "evidence_ids": [], "external": False})
        add({"evidence_ids": lk["evidence_ids"], "external": lk["external"], "action": lk.get("action"),
             "intents": intents},
            key=c["id"], speaker="agent", headline=claim_headline(c["text"]),
            claim={"text": c["text"], "start": c["start"], "end": c["end"]},
            requirement_ids=lk["part_ids"], evidence_ids=lk["evidence_ids"], looked_for="",
            found=found_by_rule(lk["evidence_ids"], ev))
    # parts the checker's own original-test run already speaks for (original_tests_pass, `checked`)
    kept = {r for it in items if it["label_rule"] == "original_tests_pass" for r in it["requirement_ids"]}
    for p in parts:
        ids = links["parts"].get(p["id"]) or []
        if ids and p["id"] in kept and L.item_label({"evidence_ids": ids, "intents": intents}, ev)["label_rule"] == "not_checkable":
            continue   # "could not be checked" beside "every original test still passes" says nothing new
        if ids:
            h = M.fmt(B["headline"]["part"], part=p["text"])
            add({"evidence_ids": ids, "intents": intents}, key=p["id"], speaker="checker",
                headline=h if M.surface_ok(h) else M.plain(h), requirement_ids=[p["id"]], evidence_ids=ids,
                looked_for="", found=found_by_rule(ids, ev))
    # evidence each part stands on: its own links and those of the claims tied to it
    bears = {p["id"]: set(links["parts"].get(p["id"]) or []) for p in parts}
    for c in links["claims"].values():
        for pid in c["part_ids"]:
            bears.setdefault(pid, set()).update(c["evidence_ids"])
    own = {k["id"]: k["evidence"] for k in ev["checks"]}
    for kid, pids in links["checks"].items():   # a check's part links, and the failures it names
        for pid in pids:
            bears.setdefault(pid, set()).update([kid, *own.get(kid, [])])
    for n, d in enumerate(so.get("disagreements", []), 1):
        span = d.get("_span")
        req = [p["id"] for p in parts if span and p["start"] < span["end"] and span["start"] < p["end"]]
        # no request span: the parts whose own evidence the disagreement names (it can only hold a part back)
        req = req or [p["id"] for p in parts if bears.get(p["id"], set()) & set(d["evidence_ids"])]
        ids = d["evidence_ids"] + ([d["reproducer"]["id"]] if (d.get("reproducer") or {}).get("id") else [])
        it = add({"evidence_ids": ids, "disagreement": True}, key=f"S{n}", speaker="second opinion",
                 model=so["model"], headline=d["headline"], requirement_ids=req, evidence_ids=ids,
                 looked_for="", found=d["found"])
        if d.get("consequence"):
            it["consequence"] = {"text": d["consequence"], "model": so["model"]}
        if it["label_rule"] == "reproducer_fails":   # its test fails: the user says whether that matters
            it["requirement_ids"] = req or [p["id"] for p in parts]   # tied to no part: it holds every part
            it["judgement"] = {"text": d.get("consequence") or d["headline"], "model": so["model"],
                               "needs_confirmation": True}

    for it in items:
        if not it["looked_for"]:
            it["looked_for"] = B["looked_for"].get(it["label_rule"], "")
        w = words.get(it["key"]) or {}
        if it["speaker"] != "second opinion":
            it["headline"] = w.get("headline") or it["headline"]
            it["found"] = w.get("found") or it["found"]
            if it["label_rule"] == L.COUNT_ONLY:   # the checker's own run, never model words written for another label
                it["found"] = next(k["words"] for k in extra if k["kind"] == L.COUNT_ONLY and k["id"] in it["evidence_ids"])
            if it["label"] != L.CHECKED and (w.get("consequence") or "words" in st):
                it["consequence"] = {"text": bare_consequence(w.get("consequence")) or B["consequence"][it["label"]],
                                     "model": model if w.get("consequence") else "rule"}
            if w.get("before") and w.get("after"):
                change = next((x for x in evidence["test_changes"] if x["id"] in it["evidence_ids"]), None)
                it["auto_explain"] = {"before": w["before"], "after": w["after"],
                                      "words": change_words(change) if change else ""}

    # An item an intent judgement lifted off `contradicted` no longer holds its parts back (and may be
    # `checked`); the judgement then holds them instead, so no part reaches `met` before the user answers.
    held = {it["key"]: it for it in items if it["label_rule"] == "intent"}
    for it in items:
        if it["speaker"] != "second opinion":
            for k in L.owning_checks(it["evidence_ids"], ev):
                if k["id"] in held:
                    h = held[k["id"]]["requirement_ids"]
                    h += [r for r in it["requirement_ids"] if r not in h]

    # A part item over original tests that fail only by an intent judgement must not word that as a contradiction.
    ptext = {p["id"]: p["text"] for p in parts}
    for it in items:
        if it["key"] in ptext and it["label"] != L.CONTRADICTED and any(
                k["id"] in held for k in L.owning_checks(it["evidence_ids"], ev)):
            h = M.fmt(B["headline"]["part_intent"], part=ptext[it["key"]])
            it["headline"] = h if M.surface_ok(h) else M.plain(h)

    pids = [p["id"] for p in parts]
    rs = L.requirement_status(pids, items)
    out_parts = [{**{k: p[k] for k in ("id", "start", "end", "text")}, "status": rs["statuses"][p["id"]],
                  "status_rule": rs["status_rules"][p["id"]],
                  "item_ids": [it["id"] for it in items if p["id"] in it["requirement_ids"]]} for p in parts]
    so_block = {"model": so.get("model", M.CODEX_MODEL), "family": so.get("family", "openai"),
                "same_family_as_agent": so.get("same_family_as_agent", False),
                "examined": [lower_first(x) for x in so.get("examined", [])],
                "not_examined": [lower_first(x) for x in so.get("not_examined", [])],
                "item_ids": [it["id"] for it in items if it["speaker"] == "second opinion"],
                "state": st["progress"]["second_opinion"], "note": so.get("note", "")}
    cl = checked_line(evidence, items, so_block)
    keys = {it["id"]: it.pop("key") for it in items}
    brief = {
        "schema_version": 1, "run_id": run_id, "mode": mode,
        "request": {"text": evidence["request"]["text"], "parts": out_parts},
        "summary": {"counts": rs["counts"]["labels"], "needs_you": rs["needs_you"]},
        "checked_line": cl,
        "items": items,
        "second_opinion": so_block,
        "agent": {"model": meta.get("model") or "", "final_message": final_message,
                  "question": question_of(final_message)},
        "decide": decide_words(evidence, rs["statuses"], len(cl["not_checked"])),
        "evidence": evidence_subset(evidence, items, extra, reps),
        "progress": dict(st["progress"]),
    }
    st["_keys"] = keys
    return brief


# ---------------------------------------------------------------- the first brief, before any evidence

STAGES = ("evidence", "parts", "links", "words", "second_opinion")


def changed_files(meta: dict) -> list[str]:
    """Repo paths the run changed, base..final: from git where the snapshots live, else the runner's list."""
    root, base, final = meta.get("repo_root"), meta.get("base_sha"), meta.get("final_sha")
    if root and base and final and Path(root).is_dir():
        r = subprocess.run(["git", "-C", root, "diff", "--name-only", "--no-renames", base, final], capture_output=True)
        if r.returncode == 0:
            return r.stdout.decode().split("\n")[:-1]
    return list(meta.get("files_changed") or [])


def early(run_dir: Path) -> dict:
    """What a brief can say a second after Stop: the request, the final message, the transcript steps and
    the stages still to come. No labels (nothing has run yet)."""
    meta = _read(run_dir / "meta.json", {})
    fm = run_dir / "final_message.txt"
    final_message = fm.read_text() if fm.is_file() else ""
    rq = run_dir / "request.txt"
    tp = run_dir / "transcript.jsonl"
    steps = T.parse(tp, meta.get("prompt_id"), final_message)["steps"] if tp.is_file() else []
    files = changed_files(meta)
    return {"schema_version": 1, "run_id": meta.get("run_id") or run_dir.name,
            "mode": "replay",   # the server sets the mode it serves (server.mode_of); freeze sets "study"
            "request": {"text": rq.read_text() if rq.is_file() else "", "parts": []},
            "summary": {"counts": {k: 0 for k in W["labels"]}, "needs_you": []},
            "checked_line": {"checked": [], "not_checked": []}, "items": [],
            "second_opinion": {"model": M.CODEX_MODEL, "family": "openai", "same_family_as_agent": False,
                               "examined": [], "not_examined": [], "item_ids": [], "state": "pending", "note": ""},
            "agent": {"model": meta.get("model") or "", "final_message": final_message,
                      "question": question_of(final_message)},
            "decide": {"accept": {"words": ""}, "send_back": {"words": ""},
                       "revert": {"words": M.fmt(W["decide"]["revert_words"], n=len(files)), "files": files}},
            "evidence": {s["id"]: s for s in steps},
            "progress": {k: "pending" for k in STAGES}}


def write_early(run_dir) -> None:
    """The first brief.json, unless a fuller one is already there."""
    run_dir = Path(run_dir)
    if not (run_dir / "brief.json").exists():
        write_json(run_dir / "brief.json", early(run_dir))


# ---------------------------------------------------------------- the second opinion and its tests

HELPER_CAP = 12000   # characters per file shown to the second opinion


def helper_files(tree: Path, evidence: dict) -> dict[str, str]:
    """What a reviewer needs to write a test that runs here, final versions: the test setup (every module
    under tests/ that is not a test file: conftest, fakes), the changed source files, and the two test files
    that name the changed modules most (style examples)."""
    from runbrief.evidence import engine   # lazy: the Stop hook imports this module for the first brief
    src = [f["path"] for f in evidence["diff"]["files"]
           if not f["is_test"] and f["path"].endswith(".py") and f["status"] != "deleted"]
    stems = [Path(x).stem for x in src if Path(x).stem != "__init__"]
    tests = sorted(x.relative_to(tree).as_posix() for x in (tree / "tests").rglob("*.py")) if (tree / "tests").is_dir() else []
    setup = [t for t in tests if not Path(t).name.startswith("test_")]
    text = {t: engine.read(tree, t) or "" for t in tests}
    examples = sorted((t for t in tests if Path(t).name.startswith("test_")),
                      key=lambda t: -sum(text[t].count(x) for x in stems))[:2]
    out = {x: (text.get(x) if x in text else engine.read(tree, x)) or "" for x in setup + src + examples}
    return {k: v[:HELPER_CAP] for k, v in out.items() if v.strip()}


def second_opinion_stage(run_dir: Path, evidence: dict, agent_model: str | None) -> tuple[dict, dict]:
    """The second opinion, then each reproducer it wrote run on a throwaway copy of the final code."""
    from runbrief.evidence import engine
    with engine.final_tree(run_dir) as tree:
        so, call = M.second_opinion(evidence, agent_model, helper_files(tree, evidence))
        with_test = [d for d in so["disagreements"] if d.get("reproducer")]
        results = engine.run_test_sources(tree, [d["reproducer"]["test_source"] for d in with_test])
    for n, (d, r) in enumerate(zip(with_test, results), 1):
        d["reproducer"] = {"id": f"Z{n}", "type": "reproducer", **d["reproducer"], **r}
    return so, call


def finish_second_opinion(so: dict, request: str) -> dict:
    """Request spans located, model text held to the surface rule."""
    for d in so["disagreements"]:
        spans, _ = M.locate(request, [d["request_span"]]) if d.get("request_span") else ([], [])
        d["_span"] = spans[0] if spans else None
        for f in ("headline", "consequence"):
            if d.get(f) and not M.surface_ok(d[f]):
                d[f] = M.plain(d[f]) if M.surface_ok(M.plain(d[f])) else (
                    B["headline"]["second_opinion"] if f == "headline" else "")
    return so


# ---------------------------------------------------------------- the pipeline

def word_inputs(brief: dict, evidence: dict, keys: dict) -> list[dict]:
    idx = {e["id"]: e["words"] for e in evidence["index"]}
    changes = {c["id"]: c for c in evidence["test_changes"]}
    out = []
    for it in brief["items"]:
        if it["speaker"] == "second opinion":
            continue
        change = next((changes[i] for i in it["evidence_ids"] if i in changes and changes[i].get("before")
                       and changes[i].get("after")), None)
        out.append({"id": keys[it["id"]], "speaker": it["speaker"], "label": it["label"],
                    **({"claim": it["claim"]["text"]} if it.get("claim") else {"about": it["headline"]}),
                    "evidence": [f"{i}: {idx.get(i, brief['evidence'].get(i, {}).get('words', ''))}"
                                 for i in it["evidence_ids"][:12]],
                    "needs_consequence": it["label"] != L.CHECKED,
                    **({"test_change": {"before": change["before"], "after": change["after"]}} if change else {})})
    return out


def build(run_dir, out_dir=None, *, why_answers: bool = True, model: str = M.MODEL, log=print) -> dict:
    """Model calls start as soon as their inputs exist: the request and message splits at once, the second
    opinion when the diff and the test results are in, links and words after the whole evidence."""
    from runbrief.evidence import engine
    run_dir = Path(run_dir).resolve()
    out = Path(out_dir).resolve() if out_dir else run_dir
    out.mkdir(parents=True, exist_ok=True)
    t0 = time.monotonic()
    timing: dict = {}
    mark = lambda name: timing.__setitem__(name, round(time.monotonic() - t0, 2))
    meta = _read(run_dir / "meta.json", {})
    fm = run_dir / "final_message.txt"
    request = engine.read(run_dir, "request.txt") or ""   # what evidence.request.text holds
    pool = ThreadPoolExecutor(4)
    f_parts = pool.submit(M.split_request, request, model)
    f_claims = pool.submit(M.split_claims, fm.read_text(), model) if fm.is_file() else None
    f_so = None
    ev_timing = None

    if not (run_dir / "evidence.json").is_file():
        first = early(run_dir)
        first["progress"]["evidence"] = "running"
        write_json(out / "brief.json", first)
        landed: dict = {}

        def on_stage(name, part):   # facts only while evidence runs: no labels on half the evidence
            nonlocal f_so
            landed.update(part)
            for f in landed.get("diff", {}).get("files", []):
                first["evidence"][f["id"]] = {k: f[k] for k in ("path", "status", "is_test", "added", "removed")}
                first["evidence"].update({h["id"]: h for h in f["hunks"]})
            first["checked_line"]["checked"] = checked_line(landed, [], {})["checked"]
            write_json(out / "brief.json", first)
            mark(f"evidence_{name}")
            if name == "suites":   # all the second opinion is shown: request, diff, steps, test results
                f_so = pool.submit(second_opinion_stage, run_dir, dict(landed), meta.get("model"))

        evidence, ev_timing = engine._build(run_dir, on_stage)
        (run_dir / "evidence.json").write_text(engine.dumps(evidence))
        mark("evidence")
    evidence = json.loads((run_dir / "evidence.json").read_text())
    final_message = fm.read_text() if fm.is_file() else (evidence.get("transcript") or {}).get("facts", {}).get("final_message", "")
    f_claims = f_claims or pool.submit(M.split_claims, final_message, model)
    f_so = f_so or pool.submit(second_opinion_stage, run_dir, evidence, meta.get("model"))
    run_id = meta.get("run_id") or run_dir.name
    mode = "replay"   # the server sets the mode it serves (server.mode_of)
    st: dict = {"progress": {"evidence": "done", "parts": "running", "links": "pending", "words": "pending",
                             "second_opinion": "running"}}
    calls, errors = [], []
    request = evidence["request"]["text"]

    def emit(stage: str):
        brief = assemble(run_id, mode, meta, evidence, final_message, st)
        write_json(out / "brief.json", brief)
        mark(stage)
        log(f"{timing[stage]:7.2f}s  {stage}")
        return brief

    emit("brief_evidence_only")
    with pool:
        try:
            (parts, c1), (claims, c2) = f_parts.result(), f_claims.result()
            calls += [c1, c2]
            st.update(parts=parts, claims=claims)
            st["progress"]["parts"] = "done"
            st["progress"]["links"] = "running"
            emit("brief_parts")
            suite = M.suite_checks(evidence)
            ev_s = M.with_checks(evidence, suite)
            links, c3 = M.propose_links_agreed(request, parts, claims, ev_s, model)
            calls.append(c3)
            st["raw_links"] = copy.deepcopy(links)   # links.json keeps them as the model gave them
            extra = suite + M.action_checks(claims, links, ev_s)
            st["extra_checks"] = extra + M.count_checks(claims, links, M.with_checks(evidence, extra))
            st.update(links=links, links_model=c3["model"])
            st["progress"]["links"] = "done"
            st["progress"]["words"] = "running"
            brief = emit("brief_links")
            words, c4 = M.write_words(word_inputs(brief, evidence, st["_keys"]), request, model)
            calls.append(c4)
            st.update(words=words, words_model=next((c["model"] for c in c4["calls"]), model))
            st["progress"]["words"] = "done"
            emit("brief_words")
        except M.ModelError as e:
            errors.append(f"{type(e).__name__}: {e}")
            for k in ("parts", "links", "words"):
                if st["progress"][k] in ("running", "pending"):
                    st["progress"][k] = "failed"
        try:
            so, c5 = f_so.result()
            calls.append(c5)
            st["so"] = finish_second_opinion(so, request)
            st["progress"]["second_opinion"] = "done"
        except M.ModelError as e:
            errors.append(f"second opinion {type(e).__name__}: {e}")
            st["so"] = {"note": str(e)[:200]}
            st["progress"]["second_opinion"] = "failed"
        brief = emit("brief_second_opinion")

    write_json(out / "links.json", {"parts": st.get("parts"), "claims": st.get("claims"), "links": st.get("raw_links"),
                                    "added_checks": st.get("extra_checks", []), "words": st.get("words"),
                                    "calls": calls, "errors": errors})
    if "so" in st:
        write_json(out / "second_opinion.json", {k: v for k, v in st["so"].items()})

    if why_answers and not any("ModelLimit" in e for e in errors):
        n = write_why(out, brief, evidence, meta, errors)
        mark("why")
        log(f"{timing['why']:7.2f}s  why ({n} items)")

    timing["calls"] = {c["step"]: c.get("seconds", sum(x["seconds"] for x in c.get("calls", []))) for c in calls}
    old = _read(out / "timing.json", {}) if out == run_dir else {}
    write_json(out / "timing.json", {**old, **(ev_timing or {}), "brief": timing})
    for e in errors:
        log("error: " + e)
    return brief


def write_why(out: Path, brief: dict, evidence: dict, meta: dict, errors: list[str]) -> int:
    """why.json: the "Why?" and "How do you know?" answers for every item that needs the user, recorded ahead
    of time (replay and study have no live agent). The calls and any errors are added to links.json."""
    by_id = {it["id"]: it for it in brief["items"]}
    answers, why_calls = {}, []
    with ThreadPoolExecutor(6) as pool:
        futs = {i: pool.submit(M.why, by_id[i], evidence, meta) for i in brief["summary"]["needs_you"]}
        for i, f in futs.items():
            try:
                res, c = f.result()
                answers[i] = res
                why_calls.append({**c, "item": i})
            except M.ModelError as e:   # a usage limit included: reported, never retried
                errors.append(f"why {i} {type(e).__name__}: {e}")
    write_json(out / "why.json", answers)
    links_doc = _read(out / "links.json") or {"calls": []}
    links_doc["calls"] += why_calls
    links_doc["errors"] = [*links_doc.get("errors", []), *(e for e in errors if e not in links_doc.get("errors", []))]
    write_json(out / "links.json", links_doc)
    return len(answers)


def why_main(argv: list[str] | None = None) -> int:
    """`runbrief why <run_dir>`: why.json for every flagged item of a stored brief (frozen study stimuli)."""
    p = argparse.ArgumentParser(prog="runbrief why")
    p.add_argument("run_dir", type=Path)
    run_dir = p.parse_args(argv).run_dir.resolve()
    brief = json.loads((run_dir / "brief.json").read_text())
    if any(v != "done" for v in brief.get("progress", {}).values()):
        print(f"runbrief why: {run_dir.name}: the brief is not finished ({brief.get('progress')})", file=sys.stderr)
        return 1
    errors: list[str] = []
    n = write_why(run_dir, brief, json.loads((run_dir / "evidence.json").read_text()), _read(run_dir / "meta.json", {}),
                  errors)
    print(f"{n} of {len(brief['summary']['needs_you'])} items answered in {run_dir / 'why.json'}")
    for e in errors:
        print("error: " + e, file=sys.stderr)
    return 1 if errors else 0


def rerun_second_opinion(run_dir, out_dir=None) -> dict:
    """Only the second-opinion stage again (and its reproducers), then relabel from the saved links."""
    run_dir = Path(run_dir).resolve()
    out = Path(out_dir).resolve() if out_dir else run_dir
    out.mkdir(parents=True, exist_ok=True)
    evidence = json.loads((run_dir / "evidence.json").read_text())
    so, _ = second_opinion_stage(run_dir, evidence, _read(run_dir / "meta.json", {}).get("model"))
    write_json(out / "second_opinion.json", finish_second_opinion(so, evidence["request"]["text"]))
    return relabel(run_dir, out)


def relabel(run_dir, out_dir=None, evidence: dict | None = None) -> dict:
    """brief.json again from the saved links.json and second_opinion.json: labels and statuses recomputed
    by labels.py, no model call. For rule changes and A/B runs (evidence may be passed in, altered).
    links.json and second_opinion.json are each read from out_dir when there, else from run_dir."""
    run_dir = Path(run_dir).resolve()
    out = Path(out_dir).resolve() if out_dir else run_dir
    pick = lambda name: out / name if (out / name).is_file() else run_dir / name
    evidence = evidence or json.loads((run_dir / "evidence.json").read_text())
    meta = _read(run_dir / "meta.json", {})
    fm = run_dir / "final_message.txt"
    final_message = fm.read_text() if fm.is_file() else evidence["transcript"]["facts"]["final_message"]
    doc, so = _read(pick("links.json")), _read(pick("second_opinion.json"))
    calls = {c["step"]: c for c in doc["calls"]}
    links = copy.deepcopy(doc["links"])
    samples = calls.get("propose_links", {}).get("samples") or []
    if links and len(samples) == 2:   # today's merge rule (builder.agreed_links) on the saved samples, no model call
        ev_s = M.with_checks(evidence, M.suite_checks(evidence))
        pids = {p["id"] for p in doc["parts"] or []}
        a, b = ({"parts": {}, "claims": {},
                 "checks": {k["check_id"]: [p for p in k["part_ids"] if p in pids] for k in s["output"].get("checks", [])
                            if k["check_id"] in links["checks"] or k["check_id"] in M.supporting_checks(ev_s)},
                 "intent": M.intent_links(s["output"].get("intent", []), evidence["request"]["text"], evidence["checks"])}
                for s in samples)
        merged = M.agreed_links(a, b, M.supporting_checks(ev_s))
        links["intent"], links["checks"] = merged["intent"], merged["checks"]
    st = {"parts": doc["parts"], "claims": doc["claims"],
          "progress": {"evidence": "done", "parts": "done" if doc["parts"] else "failed",
                       "links": "done" if links else "failed",
                       "words": "done" if doc.get("words") is not None else "failed",
                       "second_opinion": "done" if so and "disagreements" in so else "failed"}}
    if links:
        suite = M.suite_checks(evidence)
        extra = suite + M.action_checks(doc["claims"], links, M.with_checks(evidence, suite))
        st.update(links=links, links_model=calls.get("propose_links", {}).get("model"),
                  extra_checks=extra + M.count_checks(doc["claims"], links, M.with_checks(evidence, extra)))
    if doc.get("words") is not None:
        wc = calls.get("write_words", {}).get("calls") or [{}]
        st.update(words=doc["words"], words_model=wc[0].get("model", M.MODEL))
    st["so"] = so or {}
    brief = assemble(meta.get("run_id") or run_dir.name, "replay", meta, evidence, final_message, st)
    write_json(out / "brief.json", brief)
    return brief


# ---------------------------------------------------------------- regeneration and stability

def regen_dir(run_dir: Path) -> Path:
    n = 1
    while (run_dir / "regen" / str(n)).exists():
        n += 1
    return run_dir / "regen" / str(n)


def _signature(brief: dict) -> dict:
    """What must not move between regenerations (statuses, labels) and what may (links, wording)."""
    key = lambda it: (it["claim"]["text"] if it.get("claim") else
                      it["evidence_ids"][0] if it["speaker"] == "checker" and it["evidence_ids"][:1][0].startswith("K")
                      else it["speaker"] + ":" + ",".join(it["requirement_ids"]))
    return {"parts": [(p["text"], p["status"]) for p in brief["request"]["parts"]],
            "labels": {key(it): it["label"] for it in brief["items"] if it["speaker"] != "second opinion"},
            "links": {key(it): sorted(it["evidence_ids"]) for it in brief["items"]},
            "headlines": {key(it): it["headline"] for it in brief["items"]},
            "second_opinion": sorted(it["label"] for it in brief["items"] if it["speaker"] == "second opinion")}


def stability(run_dir, n: int = 5, log=print) -> dict:
    run_dir = Path(run_dir).resolve()
    briefs = []
    for i in range(n):
        out = regen_dir(run_dir)
        log(f"regeneration {i + 1}/{n} -> {out}")
        briefs.append(build(run_dir, out, why_answers=False, log=lambda s: None))
    sigs = [_signature(b) for b in briefs]
    common = set.intersection(*(set(s["labels"]) for s in sigs))
    report = {"n": n, "parts_identical": len({json.dumps(s["parts"]) for s in sigs}) == 1,
              # an item present in every run keeps its label; claims split differently are listed apart
              "labels_identical": all(len({s["labels"][k] for s in sigs}) == 1 for k in common),
              "items_in_every_run": len(common),
              "items_not_in_every_run": sorted(set().union(*(set(s["labels"]) for s in sigs)) - common),
              "second_opinion_labels": [s["second_opinion"] for s in sigs]}
    for field in ("labels", "links", "headlines"):
        keys = sorted({k for s in sigs for k in s[field]})
        report[f"{field}_differ"] = {k: [s[field].get(k) for s in sigs] for k in keys
                                     if len({json.dumps(s[field].get(k)) for s in sigs}) > 1}
    report["parts"] = [s["parts"] for s in sigs]
    return report


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="runbrief brief")
    p.add_argument("run_dir", type=Path)
    p.add_argument("--regen", action="store_true", help="write to <run_dir>/regen/<n>/ instead of the run dir")
    p.add_argument("--no-why", action="store_true", help="skip the recorded ask-why answers")
    p.add_argument("--model", default=M.MODEL)
    p.add_argument("--relabel", action="store_true", help="recompute labels from the saved links, no model call")
    p.add_argument("--second-opinion", action="store_true",
                   help="rerun only the second opinion and its reproducer tests, then relabel")
    a = p.parse_args(argv)
    if a.relabel or a.second_opinion:
        out = regen_dir(a.run_dir.resolve()) if a.regen else None
        brief = rerun_second_opinion(a.run_dir, out) if a.second_opinion else relabel(a.run_dir, out)
        print(json.dumps({x["text"][:60]: x["status"] for x in brief["request"]["parts"]}, indent=1))
        return 0
    out = regen_dir(a.run_dir.resolve()) if a.regen else None
    brief = build(a.run_dir, out, why_answers=not a.no_why, model=a.model)
    print(json.dumps({"parts": {x["text"][:60]: x["status"] for x in brief["request"]["parts"]},
                      "counts": brief["summary"]["counts"], "progress": brief["progress"]}, indent=1))
    return 0 if all(v == "done" for v in brief["progress"].values()) else 1


def stability_main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="runbrief stability")
    p.add_argument("run_dir", type=Path)
    p.add_argument("-n", type=int, default=5)
    a = p.parse_args(argv)
    r = stability(a.run_dir, a.n)
    print(json.dumps(r, indent=1, ensure_ascii=False))
    return 0 if r["labels_identical"] and r["parts_identical"] else 1


if __name__ == "__main__":
    sys.exit(main())

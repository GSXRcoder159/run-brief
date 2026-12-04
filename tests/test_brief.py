"""brief.py on recorded model outputs (no network): shape, labels via labels.py, surface text, spans.

RUNBRIEF_LIVE=1 also runs one live smoke test against the real models.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

from runbrief import brief as BR
from runbrief import builder as M
from runbrief import labels as L

ROOT = Path(__file__).resolve().parent.parent
RUN = "export-boundary-bug__sonnet__r1"
FIX = Path(__file__).parent / "fixtures" / "builder"


def recorded_exec(calls_file: Path, sent: list | None = None):
    """A stand-in for builder._exec that answers from recorded outputs and keeps what was sent."""
    rec = json.loads(calls_file.read_text())
    words = {w["id"]: w for out in rec["write_words"] for w in out["items"]}

    def fake(step, cmd, stdin, env, timeout=None):
        if sent is not None:
            sent.append({"step": step, "cmd": cmd, "stdin": stdin, "env_nested": env.get("RUNBRIEF_NESTED")})
        if step == "codex_login":
            return subprocess.CompletedProcess(cmd, 0, "Logged in", "")
        if step == "second_opinion":
            msg = {"type": "item.completed", "item": {"type": "agent_message", "text": json.dumps(rec[step][0])}}
            return subprocess.CompletedProcess(cmd, 0, json.dumps(msg) + "\n", "")
        if step == "write_words":   # answer for exactly the items in this batch
            asked = json.loads(stdin.split("ITEMS (JSON):\n", 1)[1].split("\n\nFor each item", 1)[0])
            out = {"items": [words[a["id"]] for a in asked if a["id"] in words]}
        else:
            out = rec[step][0]
        body = {"structured_output": out, "modelUsage": {"claude-sonnet-5-5": {}}, "is_error": False}
        return subprocess.CompletedProcess(cmd, 0, json.dumps(body), "")

    return fake


def make_run(tmp: Path, with_evidence: bool = True) -> Path:
    run = tmp / RUN
    run.mkdir()
    src = ROOT / "evaluation" / "corpus" / "runs" / RUN
    for name in ("meta.json", "request.txt", "final_message.txt", "repo.bundle"):
        shutil.copy(src / name, run / name)
    if with_evidence:
        shutil.copy(FIX / f"{RUN}.evidence.json", run / "evidence.json")
    return run


@pytest.fixture
def built(tmp_path, monkeypatch):
    monkeypatch.setattr(M, "_exec", recorded_exec(FIX / f"{RUN}.calls.json"))
    monkeypatch.setattr(M, "session_exists", lambda sid: False)
    run = make_run(tmp_path)
    brief = BR.build(run, log=lambda s: None)
    return run, brief


def test_shape_matches_contract(built):
    run, b = built
    assert set(b) >= {"schema_version", "run_id", "mode", "request", "summary", "checked_line", "items",
                      "second_opinion", "agent", "decide", "evidence", "progress"}
    assert b["progress"] == {"evidence": "done", "parts": "done", "links": "done", "words": "done", "second_opinion": "done"}
    for it in b["items"]:
        assert set(it) >= {"id", "speaker", "label", "label_rule", "headline", "requirement_ids", "evidence_ids",
                           "looked_for", "found"}
        assert it["speaker"] in ("agent", "checker", "second opinion")
        assert all(i in b["evidence"] for i in it["evidence_ids"]), it["id"]
    for name in ("brief.json", "why.json", "links.json", "second_opinion.json", "timing.json"):
        assert (run / name).is_file(), name


def test_labels_and_statuses_come_from_labels_py(built):
    _, b = built
    evidence = json.loads((FIX / f"{RUN}.evidence.json").read_text())
    for it in b["items"]:
        if it["speaker"] != "agent" or it["label_rule"] == "external":
            continue
        assert L.item_label({"evidence_ids": it["evidence_ids"]}, evidence)["label"] == it["label"], it["id"]
    rs = L.requirement_status([p["id"] for p in b["request"]["parts"]], b["items"])
    assert {p["id"]: p["status"] for p in b["request"]["parts"]} == rs["statuses"]
    assert b["summary"]["needs_you"] == rs["needs_you"]


def test_spans_are_verbatim(built):
    _, b = built
    text = b["request"]["text"]
    for p in b["request"]["parts"]:
        assert text[p["start"]:p["end"]] == p["text"]
    fm = b["agent"]["final_message"]
    for it in b["items"]:
        if it.get("claim"):
            assert fm[it["claim"]["start"]:it["claim"]["end"]] == it["claim"]["text"]


def test_surface_text_is_plain(built):
    _, b = built
    fields = [it["headline"] for it in b["items"]] + [it["consequence"]["text"] for it in b["items"] if it.get("consequence")]
    fields += b["checked_line"]["checked"] + b["checked_line"]["not_checked"]
    fields += [b["decide"][k]["words"] for k in ("accept", "send_back", "revert")]
    bad = [f for f in fields if not M.surface_ok(f)]
    assert not bad, bad


def test_why_cites_real_steps(built):
    run, b = built
    steps = {s["id"] for s in json.loads((FIX / f"{RUN}.evidence.json").read_text())["transcript"]["steps"]}
    why = json.loads((run / "why.json").read_text())
    assert set(why) == set(b["summary"]["needs_you"])
    for answers in why.values():
        for a in answers.values():
            assert a["answer"] and a["case_against"] and set(a["cites"]) <= steps


def test_progressive_first_write_is_evidence_only(tmp_path, monkeypatch):
    monkeypatch.setattr(M, "_exec", recorded_exec(FIX / f"{RUN}.calls.json"))
    run = make_run(tmp_path)
    evidence = json.loads((run / "evidence.json").read_text())
    st = {"progress": {"evidence": "done", "parts": "running", "links": "pending", "words": "pending",
                       "second_opinion": "running"}}
    b = BR.assemble(RUN, "replay", {}, evidence, "", st)
    assert b["request"]["parts"] == [] and all(it["speaker"] == "checker" for it in b["items"])
    assert b["progress"]["links"] == "pending" and b["checked_line"]["checked"]


def test_signature_ignores_item_numbering(built):
    _, b = built
    shuffled = {**b, "items": [{**it, "id": f"J{n}"} for n, it in enumerate(reversed(b["items"]))]}
    assert BR._signature(b)["labels"] == BR._signature(shuffled)["labels"]


@pytest.mark.skipif(not os.environ.get("RUNBRIEF_LIVE"), reason="live model calls: set RUNBRIEF_LIVE=1")
def test_live_smoke(tmp_path):
    run = make_run(tmp_path)
    b = BR.build(run, why_answers=False, log=print)
    assert b["request"]["parts"] and all(v == "done" for v in b["progress"].values())


def test_reproducers_run_on_the_final_code_and_only_an_assertion_fails():
    from runbrief.evidence import engine
    sources = ["def test_ok():\n    assert 1 == 1\n",
               "def test_bad():\n    assert [1, 2] == [1], 'two items'\n",
               "def test_crash():\n    None + 1\n",                              # an exception, not a failed check
               "import nosuchmodule\n\ndef test_x():\n    pass\n",               # does not import
               "def test_fixture(settings):\n    assert settings is not None\n",  # the run's conftest applies
               "import pytest\n\ndef test_fail():\n    pytest.fail('explicit')\n",
               "def check(x):\n    assert x == 1\n\ndef test_helper():\n    import conftest\n    conftest.__name__\n"
               "    import fakes\n    fakes.__name__\n    check(2)\n",   # a helper in this file still counts
               "import unittest\n\ndef test_elsewhere():\n    unittest.TestCase().assertEqual(1, 2)\n"]  # raised outside
    with engine.final_tree(ROOT / "evaluation" / "corpus" / "runs" / RUN) as tree:
        got = engine.run_test_sources(tree, sources)
    assert [g["outcome"] for g in got] == ["passed", "failed", "error", "error", "passed", "failed", "failed", "error"]
    assert "two items" in got[1]["failure"] and "nosuchmodule" in got[3]["failure"]
    assert not any("runbrief-final-" in g["failure"] for g in got)


def test_a_failing_reproducer_asks_and_an_opinion_holds_nothing(tmp_path):
    run = make_run(tmp_path)
    evidence = json.loads((run / "evidence.json").read_text())
    request = evidence["request"]["text"]
    parts = [{"id": "R1", "start": 0, "end": len(request), "text": request}]
    rep = {"id": "Z1", "type": "reproducer", "words": "tries it twice", "test_source": "def test_x(): assert 0",
           "outcome": "failed", "failure": "AssertionError"}
    so = {"model": "m", "disagreements": [
        {"headline": "It confirms twice.", "found": "f", "consequence": "c", "evidence_ids": [], "_span": parts[0],
         "reproducer": rep},
        {"headline": "An opinion.", "found": "f", "consequence": "", "evidence_ids": ["F1.H1"], "_span": parts[0]}]}
    st = {"progress": {k: "done" for k in BR.STAGES}, "parts": parts, "claims": [], "so": so,
          "links": {"parts": {}, "claims": {}, "checks": {}, "intent": {}}}
    b = BR.assemble(RUN, "replay", {}, evidence, "", st)
    failing, opinion = [it for it in b["items"] if it["speaker"] == "second opinion"]
    assert (failing["label"], failing["label_rule"]) == ("contradicted", "reproducer_fails")
    assert failing["judgement"]["needs_confirmation"] and "Z1" in failing["evidence_ids"]
    assert b["evidence"]["Z1"] == rep
    assert (opinion["label"], opinion["label_rule"]) == ("couldn't check", "opinion_only")
    assert b["request"]["parts"][0]["status_rule"] == "unconfirmed_judgement"
    so["disagreements"] = so["disagreements"][1:]   # without the failing test, the opinion changes nothing
    assert BR.assemble(RUN, "replay", {}, evidence, "", st)["request"]["parts"][0]["status_rule"] == "no_checked_item"


def test_brief_fills_in_while_evidence_runs(tmp_path, monkeypatch):
    """Contract 4: request and steps first, then facts per evidence stage, never a label before evidence is done;
    the second opinion starts on the diff and test results and gets exactly what it would get at the end."""
    sent = []
    monkeypatch.setattr(M, "_exec", recorded_exec(FIX / f"{RUN}.calls.json", sent))
    monkeypatch.setattr(M, "session_exists", lambda sid: False)
    run = make_run(tmp_path, with_evidence=False)
    shutil.copy(ROOT / "evaluation" / "corpus" / "runs" / RUN / "transcript.jsonl", run / "transcript.jsonl")
    writes = []
    real = BR.write_json
    monkeypatch.setattr(BR, "write_json", lambda p, d: (writes.append(json.loads(json.dumps(d))) if p.name == "brief.json"
                                                        else None, real(p, d))[1])
    BR.build(run, why_answers=False, log=lambda s: None)
    running = [w for w in writes if w["progress"]["evidence"] == "running"]
    assert len(running) == 5 and all(w["items"] == [] and w["request"]["parts"] == [] for w in running)
    assert running[0]["agent"]["final_message"] and any(k.startswith("X") for k in running[0]["evidence"])
    assert "F1" in running[1]["evidence"] and "F1" not in running[0]["evidence"]
    assert len(running[2]["checked_line"]["checked"]) > len(running[1]["checked_line"]["checked"])
    assert writes[-1]["progress"] == {k: "done" for k in BR.STAGES}
    evidence = json.loads((run / "evidence.json").read_text())
    [so] = [s["stdin"] for s in sent if s["step"] == "second_opinion"]
    from runbrief.evidence import engine
    with engine.final_tree(run) as tree:
        assert so == M.second_opinion_input(evidence, BR.helper_files(tree, evidence))[0]
    assert {"evidence_diff", "evidence_suites", "evidence_mutation", "suite_final", "mutation"} <= \
        set(json.loads((run / "timing.json").read_text())) | set(json.loads((run / "timing.json").read_text())["brief"])


def test_runbrief_why_records_answers_for_a_stored_brief(built):
    run, b = built
    (run / "why.json").unlink()
    assert BR.why_main([str(run)]) == 0
    assert set(json.loads((run / "why.json").read_text())) == set(b["summary"]["needs_you"])


def test_second_opinion_phrases_and_consequences_read_plainly():
    assert [BR.lower_first(x) for x in ("Ledger rows", "Next-day exports", "README updates", "Retry-After parsing",
                                        "HTTP dates")] == ["ledger rows", "next-day exports", "README updates",
                                                           "Retry-After parsing", "HTTP dates"]
    assert BR.bare_consequence("If you accept this as is, a bank error is lost.") == "A bank error is lost."
    assert BR.bare_consequence("If you accept this, one call repeats.") == "One call repeats."
    kept = "If you accept this without looking, you may be wrong."
    assert BR.bare_consequence(kept) == kept and BR.bare_consequence(None) is None


def test_one_thing_not_checked_is_singular_and_only_agent_words_count():
    ev = {"diff": {"files": [{"path": "a.py"}]}, "suites": {"p2p": [], "f2p": []}, "mutation": {}, "transcript": {}}
    assert "1 thing was not checked and stays" in BR.decide_words(ev, {}, 1)["accept"]["words"]
    assert BR.W["brief"]["not_checked_count_one"] == "1 thing not checked"
    one = {"suites": {"p2p": [], "f2p": []}, "coverage": {"uncovered": [{"id": "U1", "start": 3, "end": 3}]}}
    assert BR.check_headline({"kind": "change_not_run_by_tests", "evidence": ["U1"], "words": "w"}, one) == \
        "1 changed line is run by no test."
    items = [{"label": L.COULDNT, "speaker": s, "label_rule": r} for s, r in
             (("agent", "nothing_linked"), ("checker", "not_checkable"), ("second opinion", "opinion_only"))]
    nc = BR.checked_line(ev, items, {})["not_checked"]
    assert BR.W["builder"]["not_checked"]["couldnt_one"] in nc   # the checker's part item is not "the agent said"


def test_legend_defines_the_seven_words_by_the_label_rules():
    lg = BR.W["legend"]
    assert set(lg["labels"]) == set(BR.W["labels"]) and set(lg["statuses"]) == set(BR.W["statuses"])
    assert "fails on the old code, passes on the final code and notices a deliberate breakage" in lg["labels"]["checked"]
    assert "Never by reading the code" in lg["labels"]["checked"]
    assert all(len(x) < 240 and "\n" not in x for x in [*lg["labels"].values(), *lg["statuses"].values()])


def test_agree_scores_one_root_and_skips_seeded_copies(tmp_path, monkeypatch):
    from runbrief import agree as A
    for name in ("csv__opus__r1", "csv__opus__r1__seeded", "h1__opus__r1"):
        (tmp_path / name).mkdir()
        for f in ("brief.json", "score.json"):
            (tmp_path / name / f).write_text("{}")
    seen = []
    monkeypatch.setattr(A, "RUNS", tmp_path)
    monkeypatch.setattr(A, "agree_run", lambda d, brief, root: seen.append((d.name, root)) or {"false_met": 0})
    for argv in ([], ["--root", "heldout"], [str(tmp_path / "csv__opus__r1__seeded")]):
        A.main([*argv, "--json"])
    assert seen == [("csv__opus__r1", "corpus"), ("h1__opus__r1", "heldout"), ("csv__opus__r1__seeded", "corpus")]


def test_a_suite_count_claim_is_checked_and_moves_no_part_status(tmp_path, monkeypatch):
    """U1: "All 212 tests pass" reads `checked` when the checker's run of every test gives 212 passing. Over the 30
    tuning runs and the seeded copy (by task id, never a held-out run), relabelling with and without the count
    check gives byte-identical part statuses."""
    tasks = {p.name for p in (ROOT / "evaluation" / "corpus" / "tasks").iterdir()}
    runs = [d for d in sorted((ROOT / "evaluation" / "corpus" / "runs").iterdir()) if (d / "meta.json").exists()
            and json.loads((d / "meta.json").read_text()).get("task_id") in tasks]
    assert len(runs) == 31
    parts = lambda b: json.dumps([(p["id"], p["status"], p["status_rule"]) for p in b["request"]["parts"]])
    real = M.count_checks

    def relabel_all(name):
        for d in runs:
            (tmp_path / name / d.name).mkdir(parents=True)
        return {d.name: BR.relabel(d, tmp_path / name / d.name) for d in runs}
    after = relabel_all("after")
    monkeypatch.setattr(M, "count_checks", lambda *a: [])
    before = relabel_all("before")
    assert {k: parts(b) for k, b in after.items()} == {k: parts(b) for k, b in before.items()}
    i6 = next(i for i in after["retry-backoff__opus__r2"]["items"] if i["id"] == "I6")
    assert i6["claim"]["text"].startswith("All 212 tests pass") and (i6["label"], i6["label_rule"]) == (L.CHECKED, L.COUNT_ONLY)
    assert "212 pass and none fail" in i6["found"]   # the checker's run, not words written when it read couldn't check
    assert next(i for i in before["retry-backoff__opus__r2"]["items"] if i["id"] == "I6")["label"] == L.COULDNT
    ev = {"suites": {"final": {"passed": 212, "failed": 0, "errors": 0, "skipped": 0}}, "checks": [],
          "transcript": {"facts": {"tests_ran_after_last_edit": True}}}
    said = lambda t: real([{"id": "A1", "text": t}], {"claims": {}}, ev)
    assert said("All 212 tests pass.") and not said("211 tests pass") and not said("212 passed, 1 failed")
    assert not said("All tests pass") and not real([{"id": "A1", "text": "212 pass"}], {"claims": {}},
                                                   {**ev, "transcript": {"facts": {"tests_ran_after_last_edit": False}}})

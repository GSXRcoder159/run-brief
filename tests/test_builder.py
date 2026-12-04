"""builder.py validators and rules, with stand-in model answers (no network)."""

from __future__ import annotations

import json
import subprocess

import pytest

from runbrief import builder as M


def answer(*outputs):
    """_exec stand-in returning the given structured outputs in order; records prompts."""
    sent, queue = [], list(outputs)

    def fake(step, cmd, stdin, env, timeout=None):
        sent.append({"step": step, "cmd": cmd, "stdin": stdin, "env": env})
        out = queue.pop(0)
        if isinstance(out, subprocess.CompletedProcess):
            return out
        return subprocess.CompletedProcess(cmd, 0, json.dumps({"structured_output": out, "modelUsage": {"m": {}}}), "")
    fake.sent = sent
    return fake


EVIDENCE = {
    "request": {"text": "Fix the export. Keep the tests passing."},
    "index": [{"id": i, "type": "x", "words": i} for i in ("F1.H1", "N1", "X1", "X2", "K1")],
    "checks": [{"id": "K1", "kind": "original_test_fails", "evidence": ["P1"], "words": "w"}],
    "suites": {"p2p": [], "f2p": [], "base": {}, "final": {}},
    "transcript": {"steps": [{"id": "X1", "kind": "edit", "is_error": False, "words": "edited a file"},
                             {"id": "X2", "kind": "network", "is_error": True, "url": "https://sandbox.bank.invalid/x",
                              "words": "called the sandbox: could not connect"}],
                   "facts": {"tests_ran_after_last_edit": False}},
}


def test_surface_rule():
    for bad in ("see `x`", "in src/payhook/export.py", "calls local_timestamp", "run f()", "it looks good"):
        assert not M.surface_ok(bad), bad
    for good in ("The export now includes the last day.", "A bank 503 error is retried (3 times).", "sandbox.bank.invalid"):
        assert M.surface_ok(good), good
    assert M.surface_ok(M.plain("Changed `to_date` in src/payhook/export.py so the day is kept"))


def test_test_words():
    assert M.test_words("tests/test_w.py::test_bank_5xx_returns_502[503]") == "bank 5xx returns 502 (503)"


def test_locate_rejects_non_substrings_and_orders_repeats():
    spans, rejected = M.locate("a b a b", ["a", "a", "zz"])
    assert [(s["start"], s["end"]) for s in spans] == [(0, 1), (4, 5)] and rejected == ["zz"]


def test_split_request_keeps_only_verbatim_parts(monkeypatch):
    monkeypatch.setattr(M, "_exec", answer({"spans": ["Fix the export", "Keep tests passing", "Keep the tests passing"]}))
    parts, call = M.split_request("Fix the export. Keep the tests passing.")
    assert [p["text"] for p in parts] == ["Fix the export", "Keep the tests passing"]
    assert [p["id"] for p in parts] == ["R1", "R2"] and call["rejected"] == ["Keep tests passing"]


def test_nested_call_flags_and_env(monkeypatch):
    fake = answer({"spans": []})
    monkeypatch.setattr(M, "_exec", fake)
    M.split_claims("Done.")
    cmd, env = fake.sent[0]["cmd"], fake.sent[0]["env"]
    for flag in ("--tools", "--strict-mcp-config", "--setting-sources", "--disable-slash-commands", "--json-schema"):
        assert flag in cmd
    assert cmd[cmd.index("--tools") + 1] == "" and cmd[cmd.index("--setting-sources") + 1] == ""
    assert json.loads(cmd[cmd.index("--settings") + 1]) == {"disableAllHooks": True}
    assert env["RUNBRIEF_NESTED"] == "1"


def test_usage_limit_raises_and_is_not_retried(monkeypatch):
    limited = subprocess.CompletedProcess([], 1, json.dumps({"is_error": True, "api_error_status": 429,
                                                             "result": "usage limit reached"}), "")
    fake = answer(limited)
    monkeypatch.setattr(M, "_exec", fake)
    with pytest.raises(M.ModelLimit):
        M.split_request("x")
    assert len(fake.sent) == 1


def test_links_drop_unknown_ids_and_bad_intent_spans(monkeypatch):
    out = {"parts": [{"part_id": "R1", "evidence_ids": ["F1.H1", "N99"]}],
           "claims": [{"claim_id": "A1", "part_ids": ["R1", "R9"], "evidence_ids": ["X1", "Q7"], "action": "network",
                       "external": False}],
           "checks": [{"check_id": "K1", "part_ids": ["R2"]}],
           "intent": [{"check_id": "K1", "request_span": "not in the request", "judgement": "j"}]}
    monkeypatch.setattr(M, "_exec", answer(out))
    parts = [{"id": "R1", "text": "Fix the export"}, {"id": "R2", "text": "Keep the tests passing"}]
    links, call = M.propose_links(EVIDENCE["request"]["text"], parts, [{"id": "A1", "text": "verified"}], EVIDENCE)
    assert links["parts"]["R1"] == ["F1.H1"]
    assert links["claims"]["A1"]["evidence_ids"] == ["X1"] and links["claims"]["A1"]["part_ids"] == ["R1"]
    assert links["checks"]["K1"] == ["R2"] and links["intent"] == {}
    assert {"N99", "Q7", "R9"} <= set(call["rejected"])


def test_claimed_network_action_without_a_successful_call_is_a_check():
    links = {"claims": {"A1": {"part_ids": [], "evidence_ids": ["X1"], "action": "network", "external": False},
                        "A2": {"part_ids": [], "evidence_ids": [], "action": "none", "external": False}}}
    new = M.action_checks([{"id": "A1"}, {"id": "A2"}], links, EVIDENCE)
    assert [(k["id"], k["kind"], k["evidence"]) for k in new] == [("K2", "claimed_action_absent", ["X2"])]
    assert "K2" in links["claims"]["A1"]["evidence_ids"] and M.surface_ok(new[0]["words"])


def test_words_retry_once_then_fall_back(monkeypatch):
    item = {"id": "K1", "speaker": "checker", "label": "contradicted", "needs_consequence": True}
    bad = {"items": [{"id": "K1", "headline": "test_x in src/a.py fails", "found": "f", "consequence": "c",
                      "before": "", "after": ""}]}
    fake = answer(bad, bad)
    monkeypatch.setattr(M, "_exec", fake)
    words, meta = M.write_words([item], "req")
    assert len(fake.sent) == 2 and "broke the rules" in fake.sent[1]["stdin"]
    assert words["K1"]["headline"] is None and words["K1"]["consequence"] == "c" and meta["fallbacks"]["K1"]


def test_second_opinion_input_hides_final_message_and_checks():
    ev = {**EVIDENCE, "diff": {"files": [{"id": "F1", "path": "a.py", "status": "modified", "is_test": False,
                                          "hunks": [{"id": "F1.H1", "text": "@@ -1 +1 @@\n-a\n+b"}]}]},
          "suites": {"base": {"passed": 1, "failed": 0, "errors": 0, "skipped": 0},
                     "final": {"passed": 1, "failed": 0, "errors": 0, "skipped": 0}, "p2p": [], "f2p": []},
          "transcript": {"steps": [{"id": "X1", "kind": "edit", "words": "edited a.py"}],
                         "facts": {"final_message": "SECRET FINAL MESSAGE", "reported_counts": {"passed": 9}}}}
    text, ids = M.second_opinion_input(ev)
    assert "SECRET" not in text and "original_test_fails" not in text and ids == {"F1", "F1.H1", "X1"}


def test_second_opinion_falls_back_to_claude_same_family(monkeypatch):
    out = {"disagreements": [{"headline": "h", "found": "f", "consequence": "c", "evidence_ids": ["F1.H1", "ZZ"],
                              "request_span": None}], "examined": ["the diff"], "not_examined": []}
    fake = answer(subprocess.CompletedProcess([], 1, "", "Not logged in"), out)
    monkeypatch.setattr(M, "_exec", fake)
    ev = {**EVIDENCE, "diff": {"files": []}, "suites": {"base": {"passed": 0, "failed": 0, "errors": 0, "skipped": 0},
                                                        "final": {"passed": 0, "failed": 0, "errors": 0, "skipped": 0},
                                                        "p2p": [], "f2p": [{"id": "F1.H1", "nodeid": "t", "on_base_code": "failed", "on_final_code": "passed"}]}}
    res, call = M.second_opinion(ev, "claude-opus-5-5")
    assert res["family"] == "anthropic" and res["same_family_as_agent"] is True
    assert res["disagreements"][0]["evidence_ids"] == ["F1.H1"] and call["rejected"] == ["ZZ"]
    assert fake.sent[1]["cmd"][fake.sent[1]["cmd"].index("--model") + 1] == "sonnet"


def test_agreed_links_only_move_toward_not_shown():
    c = lambda ev, act, ext=False, parts=("R1",): {"part_ids": list(parts), "evidence_ids": ev, "action": act,
                                                    "external": ext}
    a = {"parts": {"R1": ["N1", "N2"]}, "checks": {"K1": ["R1"]}, "intent": {"K1": {"request_span": {}}},
         "claims": {"A1": c(["N1", "X1"], "ran_tests"), "A2": c(["N3"], "none")}}
    b = {"parts": {"R1": ["N2"]}, "checks": {"K1": ["R2"]}, "intent": {},
         "claims": {"A1": c(["X1"], "network", True)}}
    m = M.agreed_links(a, b)
    assert m["parts"] == {"R1": ["N2"]} and m["checks"] == {"K1": ["R1", "R2"]}
    assert m["intent"] == {"K1": {"request_span": {}}}   # a span from either sample: a judgement, never `met`
    assert m["claims"] == {"A1": c(["X1"], "none", True)}

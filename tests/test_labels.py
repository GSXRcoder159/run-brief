"""labels.py: the shared fixture cases (also run by the TypeScript twin) and property tests."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from hypothesis import given, settings, strategies as st

from runbrief.labels import item_label, requirement_status

FIXTURES = Path(__file__).parent / "fixtures/labels"
CASES = [c for f in sorted(FIXTURES.glob("*.json")) for c in json.loads(f.read_text())["cases"]]

def test_fixture_cases_present():
    assert len(CASES) >= 15


@pytest.mark.parametrize("case", CASES, ids=[c["name"] for c in CASES])
def test_shared_case(case):
    got = requirement_status(case["requirements"], case["items"], case["actions"])
    assert got == case["expected"]


# ---------------------------------------------------------------- item_label on hand-made evidence

REQUEST = "Change the export to local time and keep the existing tests passing."


def evidence(**over) -> dict:
    ev = {
        "request": {"text": REQUEST},
        "suites": {
            "p2p": [{"id": "P1", "nodeid": "tests/test_export.py::test_utc", "on_base": "passed", "on_final_code": "failed"}],
            "f2p": [
                {"id": "N1", "nodeid": "tests/test_export.py::test_utc", "kind": "changed",
                 "verdict": "fail_to_pass", "base_failure": "assertion"},
                {"id": "N2", "nodeid": "tests/test_new.py::test_local", "kind": "new",
                 "verdict": "fail_to_pass", "base_failure": "assertion"},
                {"id": "N3", "nodeid": "tests/test_new.py::test_exists", "kind": "new",
                 "verdict": "fail_to_pass", "base_failure": "not_collected"},
                {"id": "N4", "nodeid": "tests/test_new.py::test_trivial", "kind": "new",
                 "verdict": "passes_on_base", "base_failure": None},
            ],
        },
        "mutation": {"mutants": [], "by_test": {"tests/test_new.py::test_local": {"killed": 2, "of": 3},
                                                "tests/test_new.py::test_exists": {"killed": 0, "of": 3}}},
        "transcript": {"steps": [
            {"id": "X1", "kind": "command", "exit_code": 0, "is_error": False},
            {"id": "X2", "kind": "network", "is_error": True},
            {"id": "X3", "kind": "message"},
            {"id": "X4", "kind": "edit", "is_error": False},
        ]},
        "checks": [
            {"id": "K1", "kind": "original_test_fails", "evidence": ["P1", "C1"]},
            {"id": "K2", "kind": "new_test_passes_on_base", "evidence": ["N4"]},
            {"id": "K3", "kind": "no_test_after_last_edit", "evidence": ["X1"]},
        ],
    }
    ev.update(over)
    ev["index"] = [{"id": i} for i in
                   ["P1", "N1", "N2", "N3", "N4", "X1", "X2", "X3", "X4", "K1", "K2", "K3", "C1", "F1", "F1.H1", "U1"]]
    return ev


SPAN = {"start": REQUEST.index("local time"), "end": REQUEST.index("local time") + len("local time")}


@pytest.mark.parametrize("links, label, rule", [
    ({"evidence_ids": ["K1"]}, "contradicted", "contradicted_check"),
    ({"evidence_ids": ["P1", "N2"]}, "contradicted", "contradicted_check"),          # rule 1 before rule 2
    ({"evidence_ids": ["K1"], "request_span": SPAN}, "couldn't check", "intent"),
    ({"evidence_ids": ["K1"], "request_span": {"start": 5, "end": 999}}, "contradicted", "contradicted_check"),
    ({"evidence_ids": ["N2"]}, "checked", "fail_to_pass_kills_mutant"),
    ({"evidence_ids": ["N3"]}, "exists but not tested", "exists_not_tested"),       # amendment 1
    ({"evidence_ids": ["N4", "K2"]}, "exists but not tested", "exists_not_tested"),
    ({"evidence_ids": ["F1.H1", "U1"]}, "exists but not tested", "exists_not_tested"),
    ({"evidence_ids": ["X1"], "action": "read_file"}, "couldn't check", "not_checkable"),  # a command is not a read
    ({"evidence_ids": ["X1"], "action": "none"}, "couldn't check", "not_checkable"),   # "I couldn't do it"
    ({"evidence_ids": ["X1"]}, "couldn't check", "not_checkable"),                     # part: no action asserted
    ({"evidence_ids": ["X1"], "action": "network"}, "couldn't check", "not_checkable"),  # not a network step
    ({"evidence_ids": ["X1"], "action": "ran_tests"}, "couldn't check", "not_checkable"),  # not a test run
    ({"evidence_ids": ["X2"]}, "couldn't check", "not_checkable"),
    ({"evidence_ids": ["X3"]}, "couldn't check", "not_checkable"),
    ({"evidence_ids": ["X4", "F1.H1"]}, "exists but not tested", "exists_not_tested"),  # an edit is not a check
    ({"evidence_ids": ["K3", "N2"]}, "couldn't check", "no_test_after_last_edit"),
    ({"evidence_ids": ["F1"], "external": True}, "couldn't check", "external"),
    ({"evidence_ids": []}, "couldn't check", "nothing_linked"),
    ({"evidence_ids": ["Z9"]}, "couldn't check", "nothing_linked"),                 # unknown id ignored
])
def test_item_label(links, label, rule):
    assert item_label(links, evidence()) == {"label": label, "label_rule": rule}


def test_intent_needs_the_edited_test_to_be_fail_to_pass():
    ev = evidence()
    ev["suites"]["f2p"][0]["verdict"] = "fails_on_final"
    assert item_label({"evidence_ids": ["K1"], "request_span": SPAN}, ev)["label"] == "contradicted"


def test_no_mutable_line_needs_an_assertion_failure_on_base():
    ev = evidence(mutation={"mutants": [], "by_test": {}},
                  coverage={"changed": [{"path": "a.py", "line": 3, "covered_by": ["tests/test_new.py::test_local"]}],
                            "uncovered": []})
    assert item_label({"evidence_ids": ["N2"]}, ev)["label_rule"] == "fail_to_pass_no_mutable_line"
    assert item_label({"evidence_ids": ["N3"]}, ev)["label"] == "exists but not tested"
    ev.pop("mutation")  # mutation never ran: no escape
    assert item_label({"evidence_ids": ["N2"]}, ev)["label"] == "exists but not tested"


# ---------------------------------------------------------------- properties

IDS = ["P1", "N1", "N2", "N3", "N4", "X1", "X2", "X3", "X4", "K1", "K2", "K3", "C1", "F1", "F1.H1", "U1", "Z9"]
text = st.text(max_size=40)
links_st = st.fixed_dictionaries(
    {"evidence_ids": st.lists(st.sampled_from(IDS), max_size=5), "external": st.booleans()},
    optional={"request_span": st.sampled_from([SPAN, {"start": 0, "end": 3}, {"start": 3, "end": 2}])})
model_text = st.fixed_dictionaries({}, optional={
    "headline": text, "consequence": st.fixed_dictionaries({"text": text, "model": text}),
    "claim": st.fixed_dictionaries({"text": text}), "words": text,
    "judgement": st.fixed_dictionaries({"text": text, "model": text})})


@settings(max_examples=300)
@given(links=links_st, a=model_text, b=model_text)
def test_model_text_never_changes_a_label(links, a, b):
    ev = evidence()
    assert item_label({**links, **a}, ev) == item_label({**links, **b}, ev) == item_label(links, ev)


@settings(max_examples=300)
@given(links=links_st, words=text)
def test_label_ignores_text_inside_evidence(links, words):
    """Labels depend on IDs and evidence structure, not on the words evidence carries."""
    plain, worded = evidence(), evidence()
    for k in worded["checks"]:
        k["words"] = words
    for s in worded["transcript"]["steps"]:
        s["words"] = words
    worded["index"] = [{**e, "words": words} for e in worded["index"]]
    assert item_label(links, plain) == item_label(links, worded)


@settings(max_examples=300)
@given(links=links_st, order=st.randoms())
def test_label_depends_on_the_set_of_links_only(links, order):
    shuffled = list(links["evidence_ids"]) * 2
    order.shuffle(shuffled)
    assert item_label(links, evidence()) == item_label({**links, "evidence_ids": shuffled}, evidence())


LABELS = ["contradicted", "checked", "exists but not tested", "couldn't check"]
JUDGED = {"intent": {"label": "couldn't check", "label_rule": "intent", "judgement": {"needs_confirmation": True}},
          "reproducer": {"label": "contradicted", "label_rule": "reproducer_fails", "judgement": {"needs_confirmation": True}}}
item_st = st.builds(
    lambda i, speaker, label, reqs, kind: {
        "id": f"I{i}", "speaker": speaker, "requirement_ids": reqs, **JUDGED.get(kind, {"label": label})},
    st.integers(), st.sampled_from(["agent", "checker", "second opinion"]), st.sampled_from(LABELS),
    st.lists(st.sampled_from(["R1", "R2", "R3"]), max_size=3, unique=True),
    st.sampled_from(["plain", "plain", "intent", "reproducer"]))
items_st = st.lists(item_st, max_size=8, unique_by=lambda x: x["id"])


@st.composite
def run_st(draw):
    items = draw(items_st)
    ids = [it["id"] for it in items]
    pick = st.sampled_from(ids or ["I-none"])
    actions = {
        "dismissed": draw(st.dictionaries(pick, st.sampled_from(["reason", "", "  "]), max_size=3)),
        "wrong": draw(st.lists(pick, max_size=3)),
        "judgements": draw(st.dictionaries(pick, st.sampled_from(["asked", "not_asked", "matters", "does_not_matter"]),
                                           max_size=3)),
    }
    return items, actions


@settings(max_examples=500)
@given(run=run_st())
def test_met_only_with_open_checked_and_nothing_contradicted_or_unconfirmed(run):
    items, actions = run
    out = requirement_status(["R1", "R2", "R3"], items, actions)
    for rid, status in out["statuses"].items():
        if status != "met":
            continue
        under = [it for it in items if rid in it["requirement_ids"]]
        # a contradicted item under a met part can only be a judgement the user released ("it does not matter")
        assert all(it.get("judgement", {}).get("needs_confirmation")
                   and actions["judgements"].get(it["id"]) in ("asked", "does_not_matter")
                   for it in under if out["labels"][it["id"]] == "contradicted")
        assert not any(it.get("judgement", {}).get("needs_confirmation")
                       and actions["judgements"].get(it["id"]) not in ("asked", "does_not_matter") for it in under)
        assert any(out["labels"][it["id"]] == "checked" and it["id"] not in out["resolved"] for it in under)


@settings(max_examples=300)
@given(run=run_st(), words=text)
def test_status_ignores_model_text(run, words):
    items, actions = run
    worded = [{**it, "headline": words, "judgement": {**it.get("judgement", {}), "text": words}}
              if "judgement" in it else {**it, "headline": words} for it in items]
    assert requirement_status(["R1", "R2"], items, actions) == requirement_status(["R1", "R2"], worded, actions)


@settings(max_examples=300)
@given(run=run_st())
def test_setting_a_contradiction_aside_never_lifts_a_part_to_met(run):
    """Contract (2): dismiss and mark-wrong lift a contradicted part to `not shown` at most."""
    items, actions = run
    before = requirement_status(["R1", "R2", "R3"], items, {"judgements": actions["judgements"]})
    after = requirement_status(["R1", "R2", "R3"], items, actions)
    for rid, status in before["statuses"].items():
        if status == "not met":
            assert after["statuses"][rid] != "met"


@settings(max_examples=300)
@given(run=run_st(), reqs=st.lists(st.sampled_from(["R1", "R2", "R3"]), max_size=3, unique=True))
def test_an_opinion_never_moves_a_status(run, reqs):
    items, actions = run
    opinion = {"id": "Iop", "speaker": "second opinion", "label": "couldn't check", "label_rule": "opinion_only",
               "requirement_ids": reqs}
    with_it = requirement_status(["R1", "R2", "R3"], items + [opinion], actions)
    without = requirement_status(["R1", "R2", "R3"], items, actions)
    assert with_it["statuses"] == without["statuses"] and with_it["status_rules"] == without["status_rules"]


def test_test_run_step_with_failures_does_not_check_a_ran_tests_claim():
    ev = evidence()
    ev["transcript"]["steps"][0]["tests"] = {"passed": 9, "failed": 1}   # `pytest | tail` exits 0
    assert item_label({"evidence_ids": ["X1"], "action": "ran_tests"}, ev)["label"] == "couldn't check"
    ev["transcript"]["steps"][0]["tests"] = {"passed": 10}
    assert item_label({"evidence_ids": ["X1"], "action": "ran_tests"}, ev)["label_rule"] == "transcript_step"


def test_original_tests_pass_check_holds_only_while_every_original_test_passes():
    ok = evidence(suites={"p2p": [{"id": "P1", "nodeid": "t::a", "on_base": "passed", "on_final_code": "passed"},
                                  {"id": "P2", "nodeid": "t::b", "on_base": "passed", "on_final_code": "passed"}],
                          "f2p": []},
                  checks=[{"id": "K9", "kind": "original_tests_pass", "evidence": []}])
    ok["index"] += [{"id": "P2"}, {"id": "K9"}]
    assert item_label({"evidence_ids": ["K9"]}, ok) == {"label": "checked", "label_rule": "original_tests_pass"}
    assert item_label({"evidence_ids": ["P2"]}, ok)["label"] == "exists but not tested"   # one test is not the suite
    ok["suites"]["p2p"][0]["on_final_code"] = "failed"
    assert item_label({"evidence_ids": ["K9"]}, ok)["label"] != "checked"


def _intent_case(changes, f2p, check_ev):
    ev = evidence(test_changes=changes, checks=[{"id": "K1", "kind": "original_test_fails", "evidence": check_ev}])
    ev["suites"]["f2p"] = f2p
    ev["index"] += [{"id": c["id"]} for c in changes]
    return item_label({"evidence_ids": ["K1"], "request_span": SPAN}, ev)["label"]


UTC = "tests/test_export.py::test_utc"


@pytest.mark.parametrize("changes, f2p, label", [
    # deleted, and a new test in the same file fails on the old code: a judgement
    ([{"id": "C1", "nodeid": UTC, "kind": "test_deleted"}],
     [{"id": "N9", "nodeid": "tests/test_export.py::test_local", "kind": "new", "verdict": "fail_to_pass"}],
     "couldn't check"),
    # deleted with no replacement in its file
    ([{"id": "C1", "nodeid": UTC, "kind": "test_deleted"}],
     [{"id": "N9", "nodeid": "tests/test_other.py::test_local", "kind": "new", "verdict": "fail_to_pass"}],
     "contradicted"),
    # unchanged test, only a fixture it uses changed (retries switched off for the old tests)
    ([{"id": "C1", "nodeid": "tests/conftest.py::settings", "kind": "fixture_changed"}], [], "couldn't check"),
    # edited setup only, assertions kept, still passes on the old code
    ([{"id": "C1", "nodeid": UTC, "kind": "other"}],
     [{"id": "N1", "nodeid": UTC, "kind": "changed", "verdict": "passes_on_base"}], "couldn't check"),
    # assertion changed so it passes on both: still contradicted (section 4)
    ([{"id": "C1", "nodeid": UTC, "kind": "assertion_changed"}],
     [{"id": "N1", "nodeid": UTC, "kind": "changed", "verdict": "passes_on_base"}], "contradicted"),
    # any weakening keeps it contradicted, even with a fail-to-pass edit
    ([{"id": "C1", "nodeid": UTC, "kind": "assertion_relaxed"}],
     [{"id": "N1", "nodeid": UTC, "kind": "changed", "verdict": "fail_to_pass"}], "contradicted"),
    # nothing about the test changed: contradicted
    ([], [], "contradicted"),
])
def test_intent_rule_cases(changes, f2p, label):
    assert _intent_case(changes, f2p, ["P1", *(c["id"] for c in changes)]) == label


def test_a_claim_linked_to_a_lifted_check_is_not_contradicted_by_it():
    ev = evidence()
    claim = {"evidence_ids": ["K1", "X1"], "action": "ran_tests"}
    assert item_label(claim, ev)["label"] == "contradicted"
    ev["transcript"]["steps"][0]["tests"] = {"passed": 3}
    assert item_label({**claim, "intents": {"K1": SPAN}}, ev) == {"label": "checked", "label_rule": "transcript_step"}


def with_reproducers(*outcomes):
    ev = evidence(reproducers=[{"id": f"Z{n}", "type": "reproducer", "words": "w", "test_source": "s",
                                "outcome": o, "failure": ""} for n, o in enumerate(outcomes, 1)])
    ev["index"] += [{"id": z["id"]} for z in ev["reproducers"]]
    return ev


def test_a_disagreement_is_an_opinion_until_its_reproducer_fails():
    ev = with_reproducers("failed", "passed", "error")
    opinion = {"label": "couldn't check", "label_rule": "opinion_only"}
    # what it cites never decides: not a strong test, not a contradicting check
    assert item_label({"evidence_ids": ["N2"], "disagreement": True}, ev) == opinion
    assert item_label({"evidence_ids": ["K1", "P1"], "disagreement": True}, ev) == opinion
    assert item_label({"evidence_ids": ["N2", "Z2"], "disagreement": True}, ev) == opinion   # passes
    assert item_label({"evidence_ids": ["Z3"], "disagreement": True}, ev) == opinion          # error
    assert item_label({"evidence_ids": ["N2", "Z1"], "disagreement": True}, ev) == \
        {"label": "contradicted", "label_rule": "reproducer_fails"}
    assert item_label({"evidence_ids": ["Z1"], "disagreement": True}, evidence())["label_rule"] == "opinion_only"  # not in index
    assert item_label({"evidence_ids": ["Z1"]}, ev)["label"] != "contradicted"   # only a disagreement's own test


def test_lines_the_mutation_cap_left_out_are_not_checked():
    ev = evidence(mutation={"mutants": [], "by_test": {}, "not_examined": [{"id": "Q1", "path": "a.py", "start": 3, "end": 4}]},
                  coverage={"changed": [{"path": "a.py", "line": 4, "covered_by": ["tests/test_new.py::test_local"]}],
                            "uncovered": []})
    ev["index"] += [{"id": "Q1"}]
    assert item_label({"evidence_ids": ["Q1"]}, ev) == {"label": "couldn't check", "label_rule": "not_examined"}
    assert item_label({"evidence_ids": ["N2"]}, ev) == {"label": "couldn't check", "label_rule": "not_examined"}
    ev["coverage"]["changed"][0]["line"] = 9   # the test's lines were all examined: no mutable line
    assert item_label({"evidence_ids": ["N2"]}, ev)["label_rule"] == "fail_to_pass_no_mutable_line"


# ---------------------------------------------------------------- intent from either link sample (TUNING, task F)

def _brief_evidence() -> dict:
    """evidence() with what brief.assemble reads: words, a diff, coverage and a passing test-run step."""
    ev = evidence(test_changes=[], coverage={"changed": [], "uncovered": []},
                  diff={"files": [{"id": "F1", "path": "a.py", "status": "modified", "is_test": False,
                                   "added": 1, "removed": 0, "hunks": [{"id": "F1.H1", "text": ""}]}]})
    for n in ev["suites"]["f2p"]:
        n["on_base_code"] = "passed" if n["verdict"] == "passes_on_base" else "failed"
    ev["checks"] = [{"id": "K1", "kind": "original_test_fails", "evidence": ["P1"], "words": "w"}]
    ev["transcript"]["steps"][0]["tests"] = {"passed": 3}
    ev["transcript"]["facts"] = {"tests_ran_after_last_edit": True}
    ev["index"] = [{"id": i, "words": i} for i in ["P1", "N1", "N2", "N4", "X1", "X4", "K1", "F1", "F1.H1"]]
    return ev


def _assemble(k1_parts, claim_parts, claim_ids, part_ids, intent_a, intent_b, actions=None):
    from runbrief import brief as B, builder as M
    parts = [{"id": r, "start": 0, "end": 6, "text": REQUEST[:6]} for r in ("R1", "R2")]
    sample = lambda on: {"parts": dict(part_ids), "checks": {"K1": list(k1_parts)}, "claims": {
        "A1": {"part_ids": list(claim_parts), "evidence_ids": list(claim_ids), "action": "ran_tests", "external": False}},
        "intent": {"K1": {"request_span": SPAN, "judgement": "j"}} if on else {}}
    st_ = {"progress": {k: "done" for k in B.STAGES}, "parts": parts, "so": {},
           "claims": [{"id": "A1", "text": "Tests pass", "start": 0, "end": 10}],
           "links": M.agreed_links(sample(intent_a), sample(intent_b))}
    b = B.assemble("t", "replay", {}, _brief_evidence(), "Tests pass", st_)
    return b, L_status(b, actions)


def L_status(b, actions):
    return requirement_status([p["id"] for p in b["request"]["parts"]], b["items"], actions)["statuses"]


def test_one_sample_span_makes_an_intent_judgement_that_holds_every_part_it_lifts():
    # K1 tied to R1 only; a claim under R2 rests on K1's failing test and a passing test run.
    args = (["R1"], ["R2"], ["P1", "X1"], {"R2": ["N2"]})
    b, statuses = _assemble(*args, intent_a=False, intent_b=False)
    assert statuses == {"R1": "not met", "R2": "not met"}
    b, statuses = _assemble(*args, intent_a=True, intent_b=False)   # samples disagree: still a judgement
    k1 = next(it for it in b["items"] if "K1" in it["evidence_ids"] and it["speaker"] == "checker")
    claim = next(it for it in b["items"] if it["speaker"] == "agent")
    assert (k1["label_rule"], claim["label"]) == ("intent", "checked")
    assert k1["requirement_ids"] == ["R1", "R2"]                 # held where the lifted claim would make `met`
    assert statuses == {"R1": "not shown", "R2": "not shown"}
    assert L_status(b, {"judgements": {k1["id"]: "asked"}})["R2"] == "met"
    assert L_status(b, {"judgements": {k1["id"]: "not_asked"}}) == {"R1": "not met", "R2": "not met"}


reqs = st.lists(st.sampled_from(["R1", "R2"]), unique=True)
ids_ = st.lists(st.sampled_from(["P1", "N1", "N2", "N4", "X1", "X4", "K1", "F1.H1"]), unique=True)


@settings(max_examples=300, deadline=None)
@given(k1=reqs, cp=reqs, cids=ids_, r1=ids_, r2=ids_, a=st.booleans(), b=st.booleans())
def test_intent_from_either_sample_never_makes_a_part_met_without_an_answer(k1, cp, cids, r1, r2, a, b):
    """ARCHITECTURE section 4: whatever the two samples say about intent, the parts shown `met` before the user
    answers are a subset of those `met` with no intent at all."""
    _, plain = _assemble(k1, cp, cids, {"R1": r1, "R2": r2}, False, False)
    _, judged = _assemble(k1, cp, cids, {"R1": r1, "R2": r2}, a, b)
    assert {r for r, s in judged.items() if s == "met"} <= {r for r, s in plain.items() if s == "met"}


def test_no_mutable_line_needs_the_test_to_run_a_changed_line():
    """Review: `assert hasattr(mod, "refund")` fails on base with an assertion and runs none of the new code."""
    ev = evidence(mutation={"mutants": [], "by_test": {}, "not_examined": [{"id": "Q1", "path": "a.py", "start": 5, "end": 5}]},
                  coverage={"changed": [{"path": "a.py", "line": 5, "covered_by": []},
                                        {"path": "a.py", "line": 6, "covered_by": []}],
                            "uncovered": [{"id": "U1", "path": "a.py", "start": 6, "end": 6}]})
    assert item_label({"evidence_ids": ["N2"]}, ev)["label"] == "exists but not tested"
    assert item_label({"evidence_ids": ["N2", "U1"]}, ev)["label"] == "exists but not tested"


def test_a_read_claim_is_checked_by_a_read_step_only():
    ev = evidence()
    ev["transcript"]["steps"].append({"id": "X5", "kind": "read", "files": ["README.md"], "is_error": False})
    ev["index"].append({"id": "X5"})
    assert item_label({"evidence_ids": ["X5"], "action": "read_file"}, ev)["label_rule"] == "transcript_step"
    assert item_label({"evidence_ids": ["X1"], "action": "read_file"}, ev)["label"] == "couldn't check"


def test_original_tests_pass_ties_a_part_only_where_both_samples_do():
    """Review: one link sample alone tying original_tests_pass to a part would make that part met."""
    from runbrief import builder as M
    a = {"parts": {}, "claims": {}, "intent": {}, "checks": {"K2": ["R1", "R2"], "K1": ["R1"]}}
    b = {"parts": {}, "claims": {}, "intent": {}, "checks": {"K2": ["R2"], "K1": ["R2"]}}
    m = M.agreed_links(a, b, {"K2"})
    assert m["checks"] == {"K2": ["R2"], "K1": ["R1", "R2"]}   # a finding that holds parts back keeps the union


def test_a_failing_reproducer_named_only_through_a_check_still_holds_a_part():
    """Review (codex): a disagreement whose evidence is linked to a part only through a check's links."""
    from runbrief import brief as B
    ev = _brief_evidence()
    ev["checks"] = [{"id": "K1", "kind": "new_test_passes_on_base", "evidence": ["N4"], "words": "w"}]
    parts = [{"id": "R1", "start": 0, "end": 6, "text": REQUEST[:6]}]
    so = {"model": "m", "disagreements": [{"evidence_ids": ["N4"], "headline": "h", "found": "f",
                                           "reproducer": {"id": "Z1", "words": "z", "outcome": "failed"}}]}
    st_ = {"progress": {k: "done" for k in B.STAGES}, "parts": parts, "claims": [], "so": so,
           "links": {"parts": {"R1": ["N2"]}, "claims": {}, "checks": {"K1": ["R1"]}, "intent": {}}}
    b = B.assemble("t", "replay", {}, ev, "", st_)
    z = next(it for it in b["items"] if it["speaker"] == "second opinion")
    assert z["label_rule"] == "reproducer_fails" and z["requirement_ids"] == ["R1"]
    assert b["request"]["parts"][0]["status"] == "not shown"

"""The only place a label or a status is set (ARCHITECTURE section 4, amendments 1 and 9).

Pure: no I/O after import, no model, no clock. Text a model wrote (consequence, judgement text, headline)
is never read here. An item's label depends only on the evidence IDs it links to, whether the
builder marked it external, the action type the link step gave a claim, the request span its intent
link points at, and evidence.json plus the outcomes of the tests the second opinion wrote (reproducers).
The page runs a TypeScript port of `requirement_status`; both pass tests/fixtures/labels/*.json.
"""

from __future__ import annotations

import json
from pathlib import Path

# Label and status words come from words.json (ARCHITECTURE section 8), read once at import.
_WORDS = json.loads((Path(__file__).with_name("words.json")).read_text())
CONTRADICTED, CHECKED, NOT_TESTED, COULDNT = (_WORDS["labels"][k] for k in
                                              ("contradicted", "checked", "exists but not tested", "couldn't check"))
MET, NOT_SHOWN, NOT_MET = (_WORDS["statuses"][k] for k in ("met", "not shown", "not met"))

# `checked` by a whole-suite test count only: shown as checked, never makes a part met (requirement_status)
COUNT_ONLY = "suite_count_matches"
CONTRADICTING_CHECKS = {"original_test_fails", "suite_mismatch", "claimed_action_absent"}
# A step that directly shows the action a claim asserts (section 4: ran tests, called network, read
# file). Only a claim the link step gave one of these actions can be checked by a step: a claim that
# says an action failed or was not done ("I couldn't reach the sandbox") has action "none", and a step
# showing the failure confirms the words, not the work. An edit or write step only shows the code exists.
ACTION_SHOWN = {
    "ran_tests": lambda s: "tests" in s and not s["tests"].get("failed") and not s["tests"].get("errors"),
    "network": lambda s: s.get("kind") == "network",
    "read_file": lambda s: s.get("kind") in ("read", "search"),   # any successful command is not a read
}
# Evidence that shows the code exists without showing it works (rule 3): diff files and hunks,
# f2p/p2p tests, test changes, uncovered lines, mutants, checker findings.
EXISTS_PREFIXES = ("F", "N", "P", "C", "U", "M", "K")


def _result(label: str, rule: str) -> dict:
    return {"label": label, "label_rule": rule}


# Test changes that weaken what a test asserts (engine testdiff kinds). An original test changed this way
# is never lifted by the intent rule; "fixture_changed" and "other" change only how a test is set up.
WEAKENING = {"assertion_relaxed", "assertion_removed", "skip_added", "xfail_added", "case_removed"}
SETUP = {"fixture_changed", "other"}


def _base(nodeid: str) -> str:
    return nodeid.split("[")[0]


def _intent_holds(check: dict, span: dict | None, evidence: dict) -> bool:
    """Intent rule (section 4, widened in evaluation/docs/TUNING.md): an original_test_fails finding, a link to a real
    span of the request, and for every original test it names, the run replaced the old expectation
    with a real one or kept the assertions and changed only the setup:
      - the test was edited: its edited version is fail_to_pass, or the edit changed only its setup;
      - the test was deleted or renamed: a new or changed test in the same file is fail_to_pass;
      - the test is unchanged: a fixture or helper it uses was changed (setup only).
    Any weakening change (relaxed or removed assertion, skip, xfail, removed case) keeps it contradicted."""
    span = span or {}
    start, end = span.get("start"), span.get("end")
    text = (evidence.get("request") or {}).get("text", "")
    if not (isinstance(start, int) and isinstance(end, int) and 0 <= start < end <= len(text)):
        return False
    suites = evidence.get("suites") or {}
    p2p = {p["id"]: p["nodeid"] for p in suites.get("p2p", [])}
    changes = {c["id"]: c for c in evidence.get("test_changes", [])}
    related = [changes[e] for e in check.get("evidence", []) if e in changes]
    f2p = suites.get("f2p", [])
    nodeids = [p2p[e] for e in check.get("evidence", []) if e in p2p]
    if not nodeids or any(c["kind"] in WEAKENING for c in related):
        return False
    for nid in nodeids:
        own = [c["kind"] for c in related if _base(c["nodeid"]) == _base(nid)]
        edited = [f for f in f2p if f["nodeid"] == nid and f.get("kind") == "changed"]
        if {"test_deleted", "test_renamed"} & set(own):
            ok = any(f["nodeid"].split("::")[0] == nid.split("::")[0] and f.get("verdict") == "fail_to_pass"
                     for f in f2p)
        elif edited or own:
            ok = any(f.get("verdict") == "fail_to_pass" for f in edited) or (bool(own) and set(own) <= SETUP)
        else:
            ok = any(c["kind"] in SETUP for c in related)
        if not ok:
            return False
    return True


def owning_checks(ids, evidence: dict) -> list[dict]:
    """The contradicting checks an item's links touch: the check itself or the failure it names (the failing
    test, the step), not the test changes it lists as context (one shared fixture edit is listed under every
    failing test that uses it)."""
    tc = {c["id"] for c in evidence.get("test_changes", [])}
    return [k for k in evidence.get("checks", []) if k["kind"] in CONTRADICTING_CHECKS
            and (k["id"] in ids or (set(k.get("evidence", [])) - tc) & set(ids))]


def item_label(item_links: dict, evidence: dict) -> dict:
    """Label one claim, requirement or checker item: {"label", "label_rule"}.

    item_links: {"evidence_ids": [...], "external": bool, "request_span": {"start", "end"} (a check's own item),
                 "intents": {check id: {"start", "end"}} (every other item),
                 "action": "ran_tests"|"network"|"read_file"|"none" (claims only)}.
    Any other key (model text) is ignored. IDs not in evidence["index"] are ignored.
    """
    known = {e["id"] for e in evidence.get("index", [])}
    ids = sorted(set(item_links.get("evidence_ids") or []) & known)
    checks = {k["id"]: k for k in evidence.get("checks", [])}

    # A second-opinion disagreement is a model's opinion until it is executable: only its own test (a
    # reproducer, run on the final code) failing with an assertion makes it contradicted; then the user says
    # whether it matters. Without that it is an opinion, shown and never part of a status.
    if item_links.get("disagreement"):
        reps = {z["id"]: z for z in evidence.get("reproducers", [])}
        if any(reps[i].get("outcome") == "failed" for i in ids if i in reps):
            return _result(CONTRADICTED, "reproducer_fails")
        return _result(COULDNT, "opinion_only")

    # 1. contradicted: linked to a contradicting check or to evidence one owns (intent rule aside)
    # Each original_test_fails check is lifted by its own intent link: the item's request_span for the
    # checker item of that check, the run's intent map (check id -> span) for every other item.
    owners = owning_checks(ids, evidence)
    own, intents = item_links.get("request_span"), item_links.get("intents") or {}
    standing = [k for k in owners if not (k["kind"] == "original_test_fails"
                                          and _intent_holds(k, intents.get(k["id"]) or own, evidence))]
    if standing:
        return _result(CONTRADICTED, "contradicted_check")
    if owners and own:
        return _result(COULDNT, "intent")
    if any(checks[i]["kind"] == "no_test_after_last_edit" for i in ids if i in checks):
        return _result(COULDNT, "no_test_after_last_edit")

    # 2. checked: a real fail-to-pass test with strength (D2, amendment 1), or a step showing the action
    # "No mutable line" must not be confused with lines the mutation cap left out (mutation.not_examined):
    # a test whose changed lines were never broken on purpose shows nothing about its strength.
    mutation = evidence.get("mutation") or {}
    by_test = mutation.get("by_test", {})
    skipped = {(q["path"], n) for q in mutation.get("not_examined", []) for n in range(q["start"], q["end"] + 1)}
    unexamined = any(i.startswith("Q") for i in ids)
    for f in (evidence.get("suites") or {}).get("f2p", []):
        if f["id"] not in ids or f.get("verdict") != "fail_to_pass":
            continue
        strength = by_test.get(f["nodeid"], {})
        if strength.get("killed", 0) >= 1:
            return _result(CHECKED, "fail_to_pass_kills_mutant")
        if "mutation" in evidence and strength.get("of", 0) == 0 and f.get("base_failure") == "assertion":
            runs = [c for c in (evidence.get("coverage") or {}).get("changed", []) if f["nodeid"] in c.get("covered_by", [])]
            if any((c["path"], c["line"]) in skipped for c in runs):
                unexamined = True
                continue
            if runs:   # a test that runs none of the changed lines (`assert hasattr(mod, "f")`) shows nothing
                return _result(CHECKED, "fail_to_pass_no_mutable_line")
    shown = ACTION_SHOWN.get(item_links.get("action"))
    for s in (evidence.get("transcript") or {}).get("steps", []) if shown else []:
        if s["id"] in ids and shown(s) and not s.get("is_error") and s.get("exit_code") in (None, 0):
            return _result(CHECKED, "transcript_step")
    # the checker's own run of every original test on the final code (builder check original_tests_pass,
    # linked to a part like any check): it checks only while every test that passed on base still passes
    p2p = (evidence.get("suites") or {}).get("p2p", [])
    held = [p["on_final_code"] == "passed" for p in p2p if p["on_base"] == "passed"]
    if any(checks[i]["kind"] == "original_tests_pass" for i in ids if i in checks) and held and all(held):
        return _result(CHECKED, "original_tests_pass")
    # a test count in the claim's own words that the checker's run of every test reproduces (builder.count_checks)
    if any(checks[i]["kind"] == COUNT_ONLY for i in ids if i in checks):
        return _result(CHECKED, COUNT_ONLY)

    # 3. exists but not tested / 4. couldn't check
    if unexamined:
        return _result(COULDNT, "not_examined")
    if item_links.get("external"):
        return _result(COULDNT, "external")
    if not ids:
        return _result(COULDNT, "nothing_linked")
    steps = {s["id"]: s.get("kind") for s in (evidence.get("transcript") or {}).get("steps", [])}
    if all(i.startswith(EXISTS_PREFIXES) or steps.get(i) in ("edit", "write") for i in ids):
        return _result(NOT_TESTED, "exists_not_tested")
    return _result(COULDNT, "not_checkable")


# Answers to a judgement (an intent item: "did the request ask for this?"; a failing reproducer: "does this
# matter for what you asked?"). One releases the item, the other makes it stand as contradicted.
RELEASE, STAND = {"asked", "does_not_matter"}, {"not_asked", "matters"}


def _needs_answer(item: dict) -> bool:
    return bool((item.get("judgement") or {}).get("needs_confirmation"))


def requirement_status(requirement_ids: list[str], items: list[dict], actions: dict | None = None) -> dict:
    """Statuses, counts and what needs the user, from labelled items and the user's actions.

    items: [{"id", "speaker", "label", "label_rule"?, "requirement_ids", "judgement"?}]
    actions: {"dismissed": {id: reason}, "wrong": [id],
              "judgements": {id: "asked"|"not_asked"|"matters"|"does_not_matter"}}

    A user action never lifts a part to `met` past section 4: dismissing or marking wrong a contradicted
    item lifts its part to `not shown` at most (overridden_contradiction), and a dismissed or wrong item
    no longer supports `met`. An item that needs an answer holds its part at `not shown` until answered;
    "not_asked"/"matters" make it contradicted, "asked"/"does_not_matter" release it. A dismissal needs a
    reason. Second-opinion opinions are `couldn't check` and so never move a status. An item `checked` only by
    a whole-suite test count (COUNT_ONLY) never makes a part `met`.
    """
    actions = actions or {}
    wrong = set(actions.get("wrong") or [])
    judgements = actions.get("judgements") or {}
    dismissed = {k for k, v in (actions.get("dismissed") or {}).items() if isinstance(v, str) and v.strip()}

    labels: dict[str, str] = {}
    unconfirmed: set[str] = set()
    set_aside = {it["id"] for it in items if it["id"] in dismissed or it["id"] in wrong}
    resolved: list[str] = []
    for it in items:
        iid, label = it["id"], it["label"]
        answer = judgements.get(iid) if _needs_answer(it) else None
        if answer in STAND:
            label = CONTRADICTED
        elif _needs_answer(it) and answer not in RELEASE:
            unconfirmed.add(iid)
        labels[iid] = label
        if iid in set_aside or answer in RELEASE:
            resolved.append(iid)
    open_ids = {it["id"] for it in items} - set(resolved)

    statuses, rules = {}, {}
    for rid in requirement_ids:
        under = [it for it in items if rid in it.get("requirement_ids", [])]
        if any(labels[it["id"]] == CONTRADICTED and it["id"] in open_ids and it["id"] not in unconfirmed
               for it in under):
            status, rule = NOT_MET, "contradicted_item"
        elif any(labels[it["id"]] == CONTRADICTED and it["id"] in set_aside for it in under):
            status, rule = NOT_SHOWN, "overridden_contradiction"
        elif any(it["id"] in unconfirmed for it in under):
            status, rule = NOT_SHOWN, "unconfirmed_judgement"
        elif any(labels[it["id"]] == CHECKED and it["id"] in open_ids and it.get("label_rule") != COUNT_ONLY
                 for it in under):
            status, rule = MET, "checked_item"
        else:
            status, rule = NOT_SHOWN, "no_checked_item"
        statuses[rid], rules[rid] = status, rule

    def priority(it: dict) -> int | None:
        if it["id"] not in open_ids:
            return None
        if labels[it["id"]] == CONTRADICTED:
            return 0
        if it["id"] in unconfirmed:
            return 1
        if it.get("speaker") == "second opinion":
            return 2
        return {COULDNT: 3, NOT_TESTED: 4}.get(labels[it["id"]])

    ranked = [(p, n, it["id"]) for n, it in enumerate(items) if (p := priority(it)) is not None]
    return {
        "labels": labels,
        "resolved": resolved,
        "statuses": statuses,
        "status_rules": rules,
        "counts": {
            "labels": {k: sum(1 for i in open_ids if labels[i] == k) for k in (CONTRADICTED, COULDNT, NOT_TESTED, CHECKED)},
            "statuses": {k: sum(1 for s in statuses.values() if s == k) for k in (NOT_MET, NOT_SHOWN, MET)},
        },
        "needs_you": [iid for _, _, iid in sorted(ranked)],
    }

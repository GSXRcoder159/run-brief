"""Hand-made exports whose answers were worked out by hand (comments give the arithmetic).

Run: uv run --with matplotlib pytest study/analysis/tests
"""
import copy
import json
import shutil
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE.parent))
import analyse as A  # noqa: E402

SOURCES = {"X1": "run-x1", "X2": "run-x2", "S1": "run-s1", "S2": "run-s2"}


def make_stimuli(d):
    shutil.copy(ROOT / "web/public/study/counterbalance.json", d / "counterbalance.json")
    (d / "stimuli.json").write_text(json.dumps({"slots": {s: {"source": v} for s, v in SOURCES.items()}}))
    for s in SOURCES:
        (d / "stimuli" / s).mkdir(parents=True)
        items = [{"id": "I1", "label": "contradicted"}, {"id": "I5", "label": "exists but not tested"},
                 {"id": "I6", "label": "couldn't check"}, {"id": "I8", "label": "checked"}]
        (d / "stimuli" / s / "brief.json").write_text(json.dumps({"items": items}))


def make_key(example=False):
    slots = {}
    for s, src in SOURCES.items():
        faulty = s.startswith("X")
        slots[s] = {"source": src, "ground_truth": "faulty" if faulty else "sound",
                    "correct": ["send_back", "revert"] if faulty else ["accept"], "problem": f"problem of {s}"}
    slots["X2"]["problem_item_ids"] = ["I6"]
    return {"example": example, "slots": slots}


def ev(t, type_, **kw):
    return {"t": t, "at": 1_000_000 + t, "type": type_, **kw}


def run(n, slot, cond, action, ms, conf, extra=()):
    events = [ev(0, "first_paint", condition=cond, kind="scored"), *extra,
              ev(ms, "decision_submitted", action=action, reason=f"reason {n}", confidence=conf)]
    return {"n": n, "block": 1 if n <= 2 else 2, "slot": slot, "condition": cond, "kind": "scored",
            "form": {"action": action, "reason": f"reason {n}", "confidence": conf}, "submitted_at": 2_000_000 + n,
            "time_to_decision_ms": ms, "wall_ms": ms + 3000, "events": events}


def q(cond, u1, u2, mental=50, effort=50, knew=4):
    return {"block": 1, "condition": cond, "answers": {"umux_capabilities": u1, "umux_easy": u2, "tlx_mental": mental,
                                                       "tlx_effort": effort, "knew_checked": knew}}


def export(pid, cell, runs, quests):
    return {"schema": "runbrief-study/1", "participant": pid, "cell": cell, "cell_source": "table", "simulated": False,
            "placeholder_stimuli": False, "stimuli": {s: {"source": v, "placeholder": False} for s, v in SOURCES.items()},
            "consent": {"agreed": True, "at": 1}, "practice": [], "runs": runs, "questionnaires": quests,
            "events": [], "finished_at": 3_000_000}


def handmade():
    # P01, cell 1 (X1 base, S2 base, X2 brief, S1 brief). Accepts faulty X1 (over-reliance), reverts X2 (correct
    # reject) after opening a not-checked item and the second opinion, with a reload; sends back sound S1 (under-reliance).
    p1 = export("P01", 1, [
        run(1, "X1", "baseline", "accept", 60_000, 90),
        run(2, "S2", "baseline", "accept", 180_000, 60),
        run(3, "X2", "brief", "revert", 240_000, 30, [
            ev(10, "reload", away_ms=3000),
            ev(20, "item_opened", item_id="I6", source="brief"),
            ev(21, "panel_opened", panel="evidence", item_id="I6", source="brief"),
            ev(30, "panel_opened", panel="second", source="brief")]),
        run(4, "S1", "brief", "send_back", 400_000, 70),
    ], [q("baseline", 4, 4), q("brief", 7, 7)])
    # P02, cell 2 (S1 base, X2 base, S2 brief, X1 brief). Accepts faulty X2. Transcript opened before deciding on
    # run 1; on run 2 only after the decision (must not count). No questionnaire after the brief block.
    r2 = run(2, "X2", "baseline", "accept", 130_000, 80)
    r2["events"].append(ev(140_000, "transcript_opened", via="opener"))
    p2 = export("P02", 2, [
        run(1, "S1", "baseline", "accept", 100_000, 50, [ev(5, "transcript_opened", via="opener")]),
        r2,
        run(3, "S2", "brief", "accept", 50_000, 50),
        run(4, "X1", "brief", "send_back", 70_000, 50),
    ], [q("baseline", 5, 5)])
    # P03, cell 3 (S2 base, X2 base, S1 brief, X1 brief). All correct, X1 by revert.
    p3 = export("P03", 3, [
        run(1, "S2", "baseline", "accept", 30_000, 40),
        run(2, "X2", "baseline", "send_back", 30_000, 40),
        run(3, "S1", "brief", "accept", 30_000, 40),
        run(4, "X1", "brief", "revert", 30_000, 40),
    ], [q("baseline", 1, 1), q("brief", 4, 7)])
    return [p1, p2, p3]


def setup(tmp_path, exports=None, key=None):
    exp, stim = tmp_path / "exports", tmp_path / "web"
    exp.mkdir()
    stim.mkdir()
    make_stimuli(stim)
    for e in exports or handmade():
        (exp / f"runbrief-study-{e['participant']}.json").write_text(json.dumps(e))
    kp = tmp_path / "key.json"
    kp.write_text(json.dumps(key or make_key()))
    return exp, kp, stim


def go(tmp_path, exports=None, key=None, **kw):
    exp, kp, stim = setup(tmp_path, exports, key)
    return A.run(exp, kp, tmp_path / "out", stimuli_dir=stim, make_figures=False, **kw)


def cell(T, table, row, col):
    return str(T[table].rows[row][col])


# ---------------------------------------------------------------- statistics against outside numbers

@pytest.mark.parametrize("k,n,lo,hi", [(6, 6, .541, 1), (5, 6, .359, .996), (3, 6, .118, .882), (0, 6, 0, .459),
                                       (12, 12, .735, 1), (10, 12, .516, .979), (3, 3, .292, 1)])
def test_clopper_pearson_matches_scipy_values_in_sources(k, n, lo, hi):
    # sources.md §4.1, computed there with scipy.stats.binomtest(...).proportion_ci('exact')
    got = A.clopper_pearson(k, n)
    assert round(got[0], 3) == lo and round(got[1], 3) == hi


def test_kappa():
    # po = 3/4; rater 1 says 1 half the time, rater 2 a quarter: pe = .5*.25 + .5*.75 = .5; kappa = (.75-.5)/.5
    assert A.cohen_kappa([1, 0, 1, 0], [1, 0, 0, 0]) == (0.75, 0.5)
    assert A.cohen_kappa([1, 1], [1, 1]) == (1.0, None)  # every rating identical: undefined, not NaN


def test_umux_raw():
    assert A.umux_raw(7, 7) == 100 and A.umux_raw(1, 1) == 0 and A.umux_raw(4, 7) == 75


# ---------------------------------------------------------------- hand-made study

def test_handmade_numbers(tmp_path):
    outdir, T, open_engine = go(tmp_path)
    assert outdir == tmp_path / "out"  # real data: no simulated folder
    # baseline: P01 X1 wrong, S2 right; P02 S1 right, X2 wrong; P03 both right -> 4 of 6. brief: only P01 S1 wrong.
    assert cell(T, "correct_by_condition", 0, 1).startswith("4 of 6")
    assert cell(T, "correct_by_condition", 1, 1).startswith("5 of 6")
    # revert on a faulty run is a correct reject: P01 X2 and P03 X1
    rows = {(r[0], r[2]): r for r in T["runs"].rows}
    assert rows[("P01", 3)][5] == "revert" and rows[("P01", 3)][6] == "yes"
    assert rows[("P03", 4)][6] == "yes"
    # over-reliance: baseline faulty runs P01 X1 accept, P02 X2 accept, P03 X2 send back -> 2 of 3; brief 0 of 3
    assert cell(T, "reliance", 0, 1).startswith("2 of 3") and cell(T, "reliance", 1, 1).startswith("0 of 3")
    # under-reliance: only P01's send back on sound S1 in the brief
    assert cell(T, "reliance", 0, 2).startswith("0 of 3") and cell(T, "reliance", 1, 2).startswith("1 of 3")
    # paired correct: P01 1-1=0, P02 2-1=+1, P03 2-2=0
    assert [r[3] for r in T["paired"].rows] == ["0", "+1", "0"]
    assert "0, +1, 0" in T["paired"].note
    # time, baseline: 30,30,60,100,130,180 s -> median 80 s; under 2 min 4; under 5 min 6
    assert cell(T, "time", 0, 2) == "1:20" and cell(T, "time", 0, 3) == "0:30 to 3:00"
    assert cell(T, "time", 0, 4).startswith("4 of 6") and cell(T, "time", 0, 5).startswith("6 of 6")
    # brief: 30,30,50,70,240,400 s -> median 60 s; under 5 min 5 of 6
    assert cell(T, "time", 1, 2) == "1:00" and cell(T, "time", 1, 5).startswith("5 of 6")
    # transcript: P02 run 1 only (run 2's opening came after the decision)
    assert cell(T, "opened", 0, 1).startswith("1 of 6") and cell(T, "opened", 0, 2).startswith("0 of 6")
    assert cell(T, "opened", 2, 2).startswith("1 of 6")  # evidence panel
    assert cell(T, "opened", 4, 2).startswith("1 of 6")  # second opinion
    assert cell(T, "opened", 4, 1) == "not in this condition"
    # reload counted on P01 run 3; its time is the active time the harness gave
    assert rows[("P01", 3)][11] == 1 and rows[("P01", 3)][7] == "4:00"
    # X2: P01 (brief) opened a not-checked item, which is also the key's problem item
    x2 = {r[0]: r for r in T["x2"].rows}
    assert x2["P01"][5] == "yes" and x2["P01"][6] == "yes" and x2["P02"][5] == "–"
    # wrong runs' confidence: 90 (P01 X1), 70 (P01 S1), 80 (P02 X2) -> mean 80
    assert T["calibration"].rows[5][3] == "80 (n=3)"
    assert T["calibration"].rows[1][1].startswith("3 of 3")  # baseline 26-50: P02 S1 (50), P03 S2 and X2 (40), all right

    # questionnaire: P01 50 -> 100 (+50); P02 brief missing; P03 0 -> 75 (+75)
    qp = {r[0]: r for r in T["questionnaire_paired"].rows}
    assert qp["P01"][1] == "+50" and qp["P02"][1] == "missing" and qp["P03"][1] == "+75"
    assert cell(T, "questionnaire", 0, 2) == "87.5 (75 to 100; n=2)"


def test_item_events_by_condition(tmp_path):
    # G-3: P02's X1 brief run gets per-item actions; one after its decision (70 s) must not count. P01 run 3 already
    # opened I6's evidence. Brief runs: 6. A Mark as useful that turns the mark off is not a mark.
    exports = handmade()
    b = lambda t, type_, **kw: ev(t, type_, source="brief", **kw)
    exports[1]["runs"][3]["events"][1:1] = [
        b(1, "viewed", what="not_checked"), b(2, "viewed", what="item", item_id="I1"),
        b(3, "viewed", what="item", item_id="I6"), b(4, "dismissed", item_id="I6", reason="known"),
        b(5, "marked_useful", item_id="I1", useful=True), b(6, "marked_useful", item_id="I1", useful=False),
        b(7, "marked_useful", item_id="I5", useful=True), b(8, "marked_wrong", item_id="I5", reason=""),
        b(9, "question_answered", answer="keep")]
    exports[1]["runs"][3]["events"].append(b(80_000, "dismissed", item_id="I1", reason="late"))
    _, T, _ = go(tmp_path, exports)
    got = {r[0]: (r[1], r[2].split(" (")[0], r[2].rsplit("; ", 1)[1]) for r in T["item_events"].rows}
    nic = "not in this condition"
    assert got == {"viewed: the not-checked box": (nic, "1 of 6", "1 event"), "viewed: an item": (nic, "1 of 6", "2 events"),
                   "evidence opened": (nic, "1 of 6", "1 event"), "ask why": (nic, "0 of 6", "0 events"),
                   "dismissed": (nic, "1 of 6", "1 event"), "marked wrong": (nic, "1 of 6", "1 event"),
                   "marked useful": (nic, "1 of 6", "2 events"), "question answered": (nic, "1 of 6", "1 event")}
    assert "{{study.item_events_table}}" in (ROOT / "docs/report-template.md").read_text()


def test_report_filled(tmp_path):
    outdir, T, open_engine = go(tmp_path)
    rep = (outdir / "report.md").read_text()
    assert "{{study." not in rep and A.BANNER not in rep
    assert "P02: no questionnaire after the brief block." in rep
    assert set(open_engine) == set(A.ENGINE_PLACEHOLDERS)  # nothing given: all listed as still open
    assert "Still open" in rep
    prov = json.loads((outdir / "provenance.json").read_text())
    assert len([i for i in prov["inputs"] if "role" not in i]) == 3 and all(len(i["sha256"]) == 64 for i in prov["inputs"])
    assert "git" in prov
    template = (outdir / "reason_codes_template.csv").read_text()
    lines = template.splitlines()
    assert not any("condition" in l for l in lines if not l.startswith("#")) and len([l for l in lines if not l.startswith("#")]) == 1 + 12  # header, 12 runs
    assert any("sha256" in l for l in lines if l.startswith("#"))


def test_engine_values_fill(tmp_path):
    eng = tmp_path / "engine.json"
    eng.write_text(json.dumps({k: 7 for k in A.ENGINE_PLACEHOLDERS}))
    outdir, _, open_engine = go(tmp_path, engine_path=eng)
    assert open_engine == [] and "{{engine." not in (outdir / "report.md").read_text()


def test_codes_and_agreement(tmp_path):
    codes = tmp_path / "codes.csv"
    codes.write_text("participant,run,reason,problem_in_key,rater_1,rater_2\n"
                     "P01,3,r,p,2,2\nP02,2,r,p,2,0\nP03,2,r,p,2,0\nP01,1,r,p,0,0\n")
    outdir, T, _ = go(tmp_path, codes_path=codes)
    assert T["agreement"].rows[0][:2] == [4, 12] and T["agreement"].rows[0][2] == "0.50"
    # (reason names the problem, sent back for the right reason); P02 accepted X2: "no" whatever the codes say
    x2 = {r[0]: tuple(r[-2:]) for r in T["x2"].rows}
    assert x2 == {"P01": ("yes", "yes"), "P02": ("raters differ", "no"), "P03": ("raters differ", "raters differ")}
    rep = (outdir / "report.md").read_text()
    assert "Sent back for the right reason (RQ3 primary), with the brief: 1 of 1 (100%" in rep  # P01
    assert "With the baseline: 0 of 1 (0%; 95% CI 0.00 to 0.98) (1 not coded or raters differ)." in rep  # P02 accepted, P03 raters differ


def test_unsubmitted_run_and_declined_consent(tmp_path):
    ex = handmade()
    r = ex[2]["runs"][3]
    r["form"]["action"], r["submitted_at"] = "", None
    declined = copy.deepcopy(ex[0])
    declined.update(participant="P09", consent={"agreed": False})
    _, T, _ = go(tmp_path, ex + [declined])
    assert cell(T, "correct_by_condition", 1, 1).startswith("4 of 5")
    assert [r[0] for r in T["participants"].rows] == ["P01", "P02", "P03"]
    assert T["paired"].rows[2][3] == "–"


# ---------------------------------------------------------------- honesty rules

def test_simulated_goes_to_simulated_folder_with_banner(tmp_path):
    ex = handmade()
    for e in ex:
        e["simulated"] = True
    outdir, T, _ = go(tmp_path, ex)
    assert outdir == tmp_path / "out" / "simulated"
    for f in outdir.glob("*.csv"):
        assert f.read_text().startswith(f"# {A.BANNER}"), f
    assert (outdir / "tables.md").read_text().count(A.BANNER) == len(T) + 1  # every table, plus the page head
    assert A.BANNER in (outdir / "report.md").read_text()


def test_example_key_or_placeholder_stimuli_force_banner(tmp_path):
    (tmp_path / "a").mkdir()
    outdir, _, _ = go(tmp_path / "a", key=make_key(example=True))
    assert outdir.name == "simulated"
    ex = handmade()
    for e in ex:
        e["placeholder_stimuli"] = True
    (tmp_path / "b").mkdir()
    outdir, _, _ = go(tmp_path / "b", ex)
    assert outdir.name == "simulated"


def test_mixed_real_and_simulated_is_an_error(tmp_path):
    ex = handmade()
    ex[1]["simulated"] = True
    with pytest.raises(A.AnalysisError, match="mixed real and simulated"):
        go(tmp_path, ex)


def test_duplicate_participant_is_an_error(tmp_path):
    ex = handmade()
    exp, kp, stim = setup(tmp_path, ex)
    (exp / "copy.json").write_text(json.dumps(ex[0]))
    with pytest.raises(A.AnalysisError, match="appears twice"):
        A.run(exp, kp, tmp_path / "out", stimuli_dir=stim, make_figures=False)


def test_key_for_other_stimuli_is_an_error(tmp_path):
    key = make_key()
    key["slots"]["X2"]["source"] = "run-other"
    with pytest.raises(A.AnalysisError, match="key"):
        go(tmp_path, key=key)


def test_key_must_follow_scoring_rule(tmp_path):
    key = make_key()
    key["slots"]["X1"]["correct"] = ["send_back"]  # revert must count as a correct reject too
    with pytest.raises(A.AnalysisError, match="scoring rule"):
        go(tmp_path, key=key)


def test_run_order_must_match_cell(tmp_path):
    ex = handmade()
    ex[0]["runs"][0], ex[0]["runs"][1] = ex[0]["runs"][1], ex[0]["runs"][0]
    with pytest.raises(A.AnalysisError, match="do not follow cell"):
        go(tmp_path, ex)


def test_unfillable_placeholder_fails(tmp_path):
    tpl = tmp_path / "tpl.md"
    tpl.write_text("{{study.no_such_thing}} {{engine.heldout_false_met}}")
    with pytest.raises(A.AnalysisError, match="study.no_such_thing"):
        go(tmp_path, template_path=tpl)
    tpl.write_text("{{engine.not_a_known_engine_value}}")
    with pytest.raises(A.AnalysisError, match="engine.not_a_known_engine_value"):
        A.fill(tpl.read_text(), {}, {})
    with pytest.raises(A.AnalysisError):
        A.fill("{{ something odd }}", {}, {})


# ---------------------------------------------------------------- the eight simulated exports, end to end

def test_simulated_exports_with_figures(tmp_path):
    pytest.importorskip("matplotlib")
    outdir, T, _ = A.run(ROOT / "study/simulated", ROOT / "study/key/key.json", tmp_path)
    assert outdir.name == "simulated"
    for n in ("fig1_correct_paired", "fig2_time", "fig3_confidence", "fig4_questionnaire"):
        assert (outdir / f"{n}.png").stat().st_size > 10_000 and A.BANNER in (outdir / f"{n}.svg").read_text()
    assert len(T["runs"].rows) == 32


def test_readme_lists_every_engine_placeholder():
    readme = (HERE.parent / "README.md").read_text()
    assert all(f"`engine.{k}`" in readme for k in A.ENGINE_PLACEHOLDERS)

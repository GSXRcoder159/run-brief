"""uv run --with matplotlib pytest study/analysis/tests: the analysis on the simulated exports and the sealed key."""
import re
import json
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "study" / "analysis"))
import analyse  # noqa: E402

SIM = ROOT / "study" / "simulated"
KEY = ROOT / "study" / "key" / "key.json"


def exports(tmp_path, edit=None, name="in"):
    d = tmp_path / name
    d.mkdir()
    for f in sorted(SIM.glob("*.json")):
        e = json.loads(f.read_text())
        if edit:
            edit(e)
        (d / f.name).write_text(json.dumps(e))
    return d


def test_simulated_exports_fill_the_whole_report_with_a_banner(tmp_path):
    out, v = analyse.run(exports(tmp_path), KEY, tmp_path / "out", make_figure=False)
    assert out == tmp_path / "out" / "simulated"
    report = (out / "report.md").read_text()
    assert analyse.BANNER in report and not re.search(r"\{\{\s*[a-z]+\.[a-z0-9_]+\s*\}\}", report)
    assert v["n_participants"] == 6
    # Scored against the key: the faulty run is right only when sent back, the sound run only when accepted.
    rows = list((out / "decisions.csv").read_text().splitlines())[1:]
    for line in rows:
        f = line.split(",")
        truth, after, right = f[3], f[6], f[9]
        assert right == str((truth == "faulty") == (after == "send_back"))
    assert len(rows) == 12


def test_pilots_unfinished_and_declined_are_left_out_and_listed(tmp_path):
    def edit(e):
        if e["participant"] == "P01":
            e["participant"] = "PILOT1"
        elif e["participant"] == "P02":
            e["finished_at"] = None
        elif e["participant"] == "P03":
            e["consent"] = {"agreed": False, "at": 1}
    _, v = analyse.run(exports(tmp_path, edit), KEY, tmp_path / "out", make_figure=False)
    assert v["n_participants"] == 3
    assert "PILOT1: pilot" in v["notes"] and "P02: did not finish" in v["notes"] and "P03: did not consent" in v["notes"]


def test_a_participant_twice_or_the_wrong_run_is_an_error(tmp_path):
    d = exports(tmp_path)
    shutil.copy(next(d.glob("*P01*")), d / "copy.json")
    with pytest.raises(analyse.AnalysisError, match="appears twice"):
        analyse.run(d, KEY, tmp_path / "out", make_figure=False)

    def wrong(e):
        e["stimuli"]["X1"]["source"] = "study-00000000"
    with pytest.raises(analyse.AnalysisError, match="the key says"):
        analyse.run(exports(tmp_path, wrong, "in2"), KEY, tmp_path / "out2", make_figure=False)


def test_real_and_simulated_never_mix(tmp_path):
    def real(e):
        if e["participant"] == "P01":
            e["simulated"] = False
    with pytest.raises(analyse.AnalysisError, match="mixed"):
        analyse.run(exports(tmp_path, real), KEY, tmp_path / "out", make_figure=False)


def test_rating_items_are_read_from_the_page_text():
    groups, opens = analyse.items()
    assert [g["id"] for g in groups] == ["trust", "transparent", "concise", "efficient", "control", "overall"]
    assert sum(len(g["items"]) for g in groups) == 8 and len(opens) == 3

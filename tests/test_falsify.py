"""evaluation/falsify.py on 3 oracle-killed mutants of one run (D3). Real oracle, engine and relabel: about 30 s."""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "evaluation"))
import falsify as F  # noqa: E402
import pytest

pytestmark = pytest.mark.slow   # real oracle and engine: `make test` skips it, `make test-all` runs it

RUN = "export-boundary-bug__sonnet__r1"


def test_three_mutants_of_one_run(tmp_path):
    out = tmp_path / "falsify.json"
    assert F.main(["--runs", RUN, "--limit", "3", "--control", "0", "--workers", "2", "--out", str(out)]) == 0
    db = json.loads(out.read_text())
    kept = [k for k, v in db["kill"].items() if v["oracle"] == "killed"]
    assert len(kept) == 3 and all(k in db["brief"] and "error" not in db["brief"][k] for k in kept)
    s = db["summary"]
    assert s["mutants_kept"] == 3 and s["identity"] == {RUN: {}}   # rebuild of the unmutated run = stored brief
    stored = json.loads((ROOT / "evaluation/corpus/runs" / RUN / "brief.json").read_text())
    assert db["brief"][f"{RUN}|identity"]["parts"] == {p["id"]: [p["status"], p["status_rule"]]
                                                       for p in stored["request"]["parts"]}
    for k in kept:   # every broken requirement maps to a part with a status
        rows = [r for r in db["brief"][k]["rows"] if r["id"] in db["kill"][k]["broken"]]
        assert rows and all(r["status"] in ("met", "not shown", "not met") for r in rows)
    assert s["status"]["false_met"] == 0 and 0 < s["status"]["upper95"] < 1


def test_clopper_pearson_upper_bound():
    assert abs(F.cp_upper(0, 1000) - (1 - 0.025 ** (1 / 1000))) < 1e-9
    assert abs(F.cp_upper(1, 10) - 0.4450161) < 1e-6   # beta.ppf(0.975, 2, 9)


def test_remap_moves_sample_intent_ids_and_words_with_the_checks():
    import copy
    run = Path(__file__).resolve().parents[1] / "evaluation/corpus/runs/retry-backoff__opus__r2"
    old = json.loads((run / "evidence.json").read_text())
    doc = json.loads((run / "links.json").read_text())
    new = copy.deepcopy(old)   # a new failing original test sorts first: every K id moves up by one
    new["checks"] = [{"id": "K1", "kind": "original_test_fails", "evidence": ["P1"], "words": "new"}] + \
        [{**k, "id": f"K{int(k['id'][1:]) + 1}"} for k in old["checks"]]
    out, audit = F.remap_links(doc, old, new)
    assert audit["dropped_checks"] == []
    sample_ids = {it["check_id"] for c in out["calls"] if c["step"] == "propose_links"
                  for s in c["samples"] for it in s["output"].get("intent", [])}
    assert sample_ids and "K1" not in sample_ids and sample_ids <= {k["id"] for k in new["checks"]}
    assert out["words"]["K2"] == doc["words"]["K1"] and "K1" not in out["words"]

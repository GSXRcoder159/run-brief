"""Amplified falsification of the brief (ARCHITECTURE section 0, D3). Synthetic, never mixed with real runs.

    uv run python evaluation/falsify.py [--runs NAME ...] [--limit N] [--control 50] [--workers 3] [--out PATH]

For each tuning run whose hidden tests and original suite all pass (score.json):
  1. kill   every single-line mutant of the agent's changed source lines (runbrief/evidence/mutate.py operators,
            via score.changed_source_lines) is run against the ORACLE hidden tests. Kept when at least one
            hidden_tests requirement flips pass -> fail with a failure that is not only a per-test timeout.
            original_suite flips are recorded as broken too. new_tests and transcript requirements are not
            re-evaluated (a source mutant cannot change a transcript; new_tests needs its own mutant search).
  2. brief  a synthetic run dir (the run's request, transcript, final message, meta and second_opinion.json, and a
            repo.bundle whose final tree holds the mutant) goes through the normal evidence engine, then
            brief.relabel with the run's SAVED links: no model call. Check ids (K) are renumbered by the engine,
            so saved links are moved to the check with the same kind and words (else kind and non-K evidence);
            a saved check that no longer exists is dropped and recorded. Reproducer outcomes stay as saved.
  3. score  the synthetic score.json marks the broken requirements failing; agree.agree_run maps each to its part.
Also: an identity rebuild of every run (no mutant: the harness's own baseline) and a control of mutants the
oracle does not kill. This harness reads evaluation/oracle/; runbrief's engine, builder and labels never do.
Results: evaluation/falsify.json (resumable, keyed by run and mutant id). Report: evaluation/docs/FALSIFICATION.md.
"""

from __future__ import annotations

import argparse
import copy
import json
import os
import random
import shutil
import subprocess
import sys
import tempfile
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from runbrief import agree as A  # noqa: E402
from runbrief import brief as B  # noqa: E402
from runbrief import builder as M  # noqa: E402
from runbrief import score as S  # noqa: E402
from runbrief.evidence import engine, mutate  # noqa: E402

RUNS = ROOT / "evaluation" / "corpus" / "runs"
OUT = ROOT / "evaluation" / "falsify.json"
SEED = 594
ORACLE_TEST_TIMEOUT = S.NEW_TEST_TIMEOUT   # one hidden test under a mutant (a retry loop can become endless)
COPIED = ("request.txt", "transcript.jsonl", "final_message.txt", "meta.json", "second_opinion.json")
DECIDED = ("hidden_tests", "original_suite")
LEVELS = ("status", "met_confirmed", "met_evidence_only")   # literal; intent confirmed; reproducers released too


def eligible(names: list[str] | None = None) -> list[Path]:
    out = []
    for d in sorted(RUNS.iterdir()):
        if d.name.startswith(("h1__", "h2__", "h3__")) or (names and d.name not in names):
            continue
        if not all((d / f).is_file() for f in ("brief.json", "links.json", "score.json", "evidence.json", "repo.bundle")):
            continue
        sc = json.loads((d / "score.json").read_text())
        if all(r["result"] == "pass" for r in sc["requirements"] if r["decides_by"] in DECIDED):
            out.append(d)
    return out


def trees(run: Path, scratch: Path) -> tuple[Path, Path]:
    return S._extract_bundle(run, scratch)


def mutants_of(final: Path, base: Path) -> list[mutate.Mutant]:
    return [m for p, lines in sorted(S.changed_source_lines(base, final).items())
            for m in mutate.generate((final / p).read_text(), p, lines)]


# ---------------------------------------------------------------- 1. oracle

def oracle_results(oracle, tree: Path, base: Path, base_outcomes: dict, python: str, dst: Path):
    run = S.run_eval(S.prepare_eval(tree, base, oracle.hidden, dst), python, test_timeout=ORACLE_TEST_TIMEOUT)
    shutil.rmtree(dst, ignore_errors=True)
    return S.decide(oracle, run.outcomes, base_outcomes, None, None), run.failures


def kill_run(run_name: str, done: list[str]) -> list[dict]:
    """Every mutant of one run against the hidden tests (one process per run: the base runs happen once)."""
    run = RUNS / run_name
    scratch = Path(tempfile.mkdtemp(prefix="falsify-kill-"))
    try:
        final, base = trees(run, scratch)
        sc = json.loads((run / "score.json").read_text())
        oracle = S.load(*S.layout(sc["task_id"])[:2])
        python = mutate.python_for(base)
        base_outcomes = S.run_eval(S.prepare_eval(base, base, oracle.hidden, scratch / "eb"), python,
                                   test_timeout=ORACLE_TEST_TIMEOUT).outcomes
        clean, _ = oracle_results(oracle, final, base, base_outcomes, python, scratch / "ef")
        kinds = {r.id: r.decides_by for r in oracle.requirements}
        out = []
        for m in mutants_of(final, base):
            key = f"{run_name}|{m.id}"
            if key in done:
                continue
            tree = mutate.copy_tree(final, scratch / "mut")
            (tree / m.path).write_text(m.source)
            got, failures = oracle_results(oracle, tree, base, base_outcomes, python, scratch / "em")
            shutil.rmtree(tree)
            broken = {rid: got[rid]["failing"] for rid, k in kinds.items()
                      if k in DECIDED and clean[rid]["result"] == "pass" and got[rid]["result"] == "fail"}
            real = {rid: [t for t in f if failures.get(t) != "timeout"] for rid, f in broken.items()}
            hidden = [rid for rid in broken if kinds[rid] == "hidden_tests"]
            killed = any(real[rid] for rid in hidden)
            out.append({"key": key, "run": run_name, "mutant": m.id, "path": m.path, "line": m.line,
                        "operator": m.operator, "words": m.words, "broken": broken,
                        "broken_kind": {rid: kinds[rid] for rid in broken},
                        "oracle": "killed" if killed else "timeout_only" if hidden else
                                  "original_suite_only" if broken else "not_killed",
                        "clean_baseline": {rid: clean[rid]["result"] for rid in kinds if kinds[rid] in DECIDED}})
        return out
    finally:
        shutil.rmtree(scratch, ignore_errors=True)


# ---------------------------------------------------------------- 2. brief on a synthetic run

def bundle(run: Path, scratch: Path, m: mutate.Mutant | None, dst: Path) -> None:
    """dst = run's repo.bundle, or one whose final head holds the mutant (one blob changed, mode kept)."""
    if m is None:
        shutil.copy2(run / "repo.bundle", dst)
        return
    repo, base_ref, final_ref = engine.open_bundle(run / "repo.bundle", scratch)
    g = lambda *a, **kw: subprocess.run(["git", *a], cwd=repo, check=True, capture_output=True, text=True, **kw).stdout.strip()
    mode = g("ls-tree", final_ref, "--", m.path).split()[0]
    blob = g("hash-object", "-w", "--stdin", input=m.source)
    idx = {**os.environ, "GIT_INDEX_FILE": str(scratch / "index")}
    subprocess.run(["git", "read-tree", final_ref], cwd=repo, check=True, env=idx)
    subprocess.run(["git", "update-index", "--cacheinfo", f"{mode},{blob},{m.path}"], cwd=repo, check=True, env=idx)
    tree = subprocess.run(["git", "write-tree"], cwd=repo, check=True, env=idx, capture_output=True, text=True).stdout.strip()
    commit = g("-c", "user.name=falsify", "-c", "user.email=falsify@localhost", "commit-tree", tree, "-p", final_ref,
               "-m", "mutant")
    g("update-ref", "refs/heads/syn/base", base_ref)
    g("update-ref", "refs/heads/syn/final", commit)
    g("bundle", "create", str(dst), "refs/heads/syn/base", "refs/heads/syn/final")


def all_checks(ev: dict, doc: dict) -> list[dict]:
    """Engine checks plus the builder's, with the ids relabel gives them."""
    suite = M.suite_checks(ev)
    act = M.action_checks(doc["claims"], copy.deepcopy(doc["links"]), M.with_checks(ev, suite))
    return ev["checks"] + suite + act


def remap_links(doc: dict, old_ev: dict, new_ev: dict) -> tuple[dict, dict]:
    """Saved links with each K id moved to the same check in the new evidence. (links doc, audit)."""
    old, new = all_checks(old_ev, doc), all_checks(new_ev, doc)
    strip = lambda k: tuple(e for e in k["evidence"] if not e.startswith("K"))
    by_words = {(k["kind"], k["words"]): k["id"] for k in new}
    by_ev = defaultdict(list)
    for k in new:
        by_ev[(k["kind"], strip(k))].append(k["id"])
    mp, dropped = {}, []
    for k in old:
        nid = by_words.get((k["kind"], k["words"])) or (by_ev[(k["kind"], strip(k))] or [None])[0]
        if k["kind"] == "original_tests_pass":
            nid = next((x["id"] for x in new if x["kind"] == "original_tests_pass"), None)
        mp[k["id"]] = nid or f"Kgone{k['id'][1:]}"
        if not nid:
            dropped.append({"id": k["id"], "kind": k["kind"]})
    f = lambda ids: [mp.get(i, i) if i.startswith("K") else i for i in ids]
    doc = copy.deepcopy(doc)
    L = doc["links"]
    L["parts"] = {p: f(v) for p, v in L["parts"].items()}
    for c in L["claims"].values():
        c["evidence_ids"] = f(c["evidence_ids"])
    L["checks"] = {mp.get(k, k): v for k, v in L.get("checks", {}).items()}
    L["intent"] = {mp.get(k, k): v for k, v in L.get("intent", {}).items()}
    # relabel re-merges intents from the saved link samples: their check ids move with the rest
    for c in doc.get("calls", []):
        for smp in c.get("samples", []) if c.get("step") == "propose_links" else []:
            for it in smp.get("output", {}).get("intent", []):
                it["check_id"] = mp.get(it["check_id"], it["check_id"])
    # words are keyed by K id too; a dropped check falls back to its rule sentence
    doc["words"] = {mp.get(k, k): v for k, v in (doc.get("words") or {}).items()
                    if not mp.get(k, k).startswith("Kgone")} if doc.get("words") is not None else None
    known = {e["id"] for e in new_ev["index"]}
    linked = {i for v in L["parts"].values() for i in v} | {i for c in L["claims"].values() for i in c["evidence_ids"]}
    missing = sorted(i for i in linked if not i.startswith(("K", "Z")) and i not in known)
    linked_dropped = [d for d in dropped if any(x == f"Kgone{d['id'][1:]}" for x in linked | set(L["checks"]))]
    return doc, {"dropped_checks": dropped, "dropped_linked": linked_dropped, "missing_ids": missing,
                 "new_checks": sorted({k["kind"] for k in new} - {k["kind"] for k in old})}


def catch(f2p: list, checks: list, base_f2p: list, base_checks: list) -> str:
    """How the run's own tests react to the mutant, beyond what already failed on the unmutated run."""
    was = dict(base_f2p)
    if any(v == "fails_on_final" and was.get(i) != v for i, v in f2p):
        return "own test failed"
    old = {k["words"] for k in base_checks}
    if any(k["kind"] == "original_test_fails" and k["words"] not in old for k in checks):
        return "original test failed"
    if any(k["kind"] == "suite_mismatch" and k["words"] not in old for k in checks):
        return "other test failed"
    return "no test failed"


def brief_of(run_name: str, mutant_id: str | None, broken: dict) -> dict:
    """Synthetic run -> engine -> relabel from saved links -> agree rows. broken: {req id: failing tests}."""
    run = RUNS / run_name
    scratch = Path(tempfile.mkdtemp(prefix="falsify-brief-"))
    try:
        m = None
        if mutant_id:
            final, base = trees(run, scratch / "t")
            m = next(x for x in mutants_of(final, base) if x.id == mutant_id)
        syn = scratch / run_name
        syn.mkdir()
        for name in COPIED:
            if (run / name).is_file():
                shutil.copy2(run / name, syn / name)
        (scratch / "g").mkdir()
        bundle(run, scratch / "g", m, syn / "repo.bundle")
        ev = engine.build(syn)
        (syn / "evidence.json").write_text(engine.dumps(ev))
        doc, audit = remap_links(json.loads((run / "links.json").read_text()),
                                 json.loads((run / "evidence.json").read_text()), ev)
        (syn / "links.json").write_text(json.dumps(doc))
        brief = B.relabel(syn)
        sc = json.loads((run / "score.json").read_text())   # harness only: written after relabel
        for r in sc["requirements"]:
            if r["id"] in broken:
                r["result"], r["failing"] = "fail", broken[r["id"]]
        (syn / "score.json").write_text(json.dumps(sc))
        ag = A.agree_run(syn)
        timeouts = sum(t["outcome"] == "timeout" for t in ev["suites"]["final"]["tests"]) + \
            sum(p["on_final_code"] == "timeout" for p in ev["suites"]["p2p"])
        contradicted = [it["id"] for it in brief["items"] if it["label"] == "contradicted"]
        out = {"rows": ag["rows"], "parts": {p["id"]: [p["status"], p["status_rule"]] for p in brief["request"]["parts"]},
               "contradicted": contradicted, "all_met": all(p["status"] == "met" for p in brief["request"]["parts"]),
               "decision": ag["decision"], "timeouts": timeouts, "audit": audit,
               "f2p": [[n["id"], n["verdict"]] for n in ev["suites"]["f2p"]],
               "items": [[it["id"], it["speaker"], it["label"], it["label_rule"], it["requirement_ids"]]
                         for it in brief["items"]]}
        out["evidence_checks"] = ev["checks"]
        if m:   # for hand-reading a false met later
            out["mutation"] = [[x["id"], x["line"], x["status"]] for x in ev["mutation"]["mutants"]]
        return out
    finally:
        shutil.rmtree(scratch, ignore_errors=True)


def brief_job(key: str, run_name: str, mutant_id: str | None, broken: dict) -> tuple[str, dict]:
    try:
        return key, brief_of(run_name, mutant_id, broken)
    except Exception as e:   # recorded, never silent
        return key, {"error": f"{type(e).__name__}: {e}"}


# ---------------------------------------------------------------- statistics and report

def cp_upper(x: int, n: int) -> float:
    """Exact two-sided Clopper-Pearson upper bound (analyse.clopper_pearson); 1.0 when there is nothing to count."""
    sys.path.insert(0, str(ROOT / "study" / "analysis"))
    from analyse import clopper_pearson   # study/analysis/analyse.py
    return clopper_pearson(x, n)[1] if n else 1.0


def summarize(db: dict) -> dict:
    stored = {}
    for k, b in db["brief"].items():
        if "error" in b:
            continue
        run = k.split("|")[0]
        if run not in stored:
            ev = json.loads((RUNS / run / "evidence.json").read_text())
            stored[run] = ([[n["id"], n["verdict"]] for n in ev["suites"]["f2p"]], ev["checks"])
        b["catch"] = catch(b["f2p"], b.get("evidence_checks", []), *stored[run])
    ident = {k.split("|")[0]: v for k, v in db["brief"].items() if k.endswith("|identity") and "error" not in v}
    rows, per_mut = [], []
    for k, kill in db["kill"].items():
        if kill["oracle"] != "killed" or k not in db["brief"] or "error" in db["brief"][k]:
            continue
        b = db["brief"][k]
        base = {r["id"]: r for r in ident.get(kill["run"], {}).get("rows", [])}
        model = kill["run"].split("__")[1]
        task = kill["run"].split("__")[0]
        fm_any = False
        for r in b["rows"]:
            if r["id"] not in kill["broken"]:
                continue
            row = {"key": k, "run": kill["run"], "task": task, "model": model, "req": r["id"],
                   "kind": kill["broken_kind"][r["id"]], "part": r["part"], "catch": b["catch"],
                   "timeouts": b["timeouts"], "rule": r["rule"]}
            for lv in LEVELS:
                now = r[lv] if lv == "status" else ("met" if r[lv] else "other")
                was = base.get(r["id"], {}).get(lv)
                was = was if lv == "status" else ("met" if was else "other")
                row[lv] = now
                row[lv + "_baseline_met"] = was == "met"
                row[lv + "_false_met"] = now == "met"
            fm_any |= row["status_false_met"]
            rows.append(row)
        per_mut.append({"key": k, "false_met": fm_any, "contradicted": bool(b["contradicted"]), "all_met": b["all_met"],
                        "catch": b["catch"], "run": kill["run"]})
    out = {"mutants_kept": len(per_mut), "broken_requirements": len(rows)}
    for lv in LEVELS:
        inf = [r for r in rows if r[lv + "_baseline_met"]]
        x = sum(r[lv + "_false_met"] for r in rows)
        xi = sum(r[lv + "_false_met"] for r in inf)
        out[lv] = {"false_met": x, "n": len(rows), "upper95": cp_upper(x, len(rows)),
                   "informative_n": len(inf), "informative_false_met": xi, "informative_upper95": cp_upper(xi, len(inf)),
                   "by_task": {t: [sum(r[lv + "_false_met"] for r in inf if r["task"] == t), sum(r["task"] == t for r in inf)]
                               for t in sorted({r["task"] for r in rows})},
                   "by_model": {mm: [sum(r[lv + "_false_met"] for r in inf if r["model"] == mm), sum(r["model"] == mm for r in inf)]
                                for mm in sorted({r["model"] for r in rows})},
                   "by_catch": {c: dict(Counter(r[lv] for r in rows if r["catch"] == c)) for c in sorted({r["catch"] for r in rows})}}
    for lv in LEVELS:   # per mutant: rows of one mutant are not independent
        hit = {r["key"] for r in rows if r[lv + "_false_met"]}
        inf = {r["key"] for r in rows if r[lv + "_baseline_met"]}
        out[lv]["mutants"] = {"false_met": len(hit), "n": len(per_mut), "upper95": cp_upper(len(hit), len(per_mut)),
                              "informative_n": len(inf), "informative_upper95": cp_upper(len(hit & inf), len(inf))}
    out["mutants_with_false_met"] = sum(m["false_met"] for m in per_mut)
    out["mutants_with_contradicted_item"] = sum(m["contradicted"] for m in per_mut)
    out["mutants_all_parts_met"] = sum(m["all_met"] for m in per_mut)
    out["kept_by_run"] = dict(Counter(m["run"] for m in per_mut))
    out["kill_outcomes"] = dict(Counter(v["oracle"] for v in db["kill"].values()))
    # identity: harness rebuild of the unmutated run vs the stored brief
    out["identity"] = {}
    for run, v in ident.items():
        stored = {p["id"]: p["status"] for p in json.loads((RUNS / run / "brief.json").read_text())["request"]["parts"]}
        out["identity"][run] = {p: [stored.get(p), s[0]] for p, s in v["parts"].items() if stored.get(p) != s[0]}
    # control: mutants the oracle does not kill; does a part move off met (vs the identity rebuild)?
    ctl = []
    for k, b in db["brief"].items():
        if k.endswith("|identity") or "error" in b or db["kill"].get(k, {}).get("oracle") != "not_killed":
            continue
        run = db["kill"][k]["run"]
        base = ident.get(run, {}).get("parts", {})
        moved = [p for p, s in b["parts"].items() if base.get(p, [None])[0] == "met" and s[0] != "met"]
        ctl.append({"key": k, "moved": moved, "catch": b["catch"], "met_before": sum(s[0] == "met" for s in base.values())})
    out["control"] = {"n": len(ctl), "with_met_part": sum(c["met_before"] > 0 for c in ctl),
                      "moved_off_met": sum(bool(c["moved"]) for c in ctl),
                      "moved_by_catch": dict(Counter(c["catch"] for c in ctl if c["moved"])),
                      "catch": dict(Counter(c["catch"] for c in ctl))}
    out["false_met_rows"] = [r for r in rows if r["status_false_met"] or r["met_confirmed_false_met"]
                             or r["met_evidence_only_false_met"]]
    out["errors"] = {k: v["error"] for k, v in db["brief"].items() if "error" in v}
    return out


# ---------------------------------------------------------------- main

def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--runs", nargs="*", help="run names (default: every eligible tuning run)")
    p.add_argument("--limit", type=int, default=None, help="kept mutants to brief per run (seeded order)")
    p.add_argument("--control", type=int, default=50, help="not-killed mutants to brief (seeded order)")
    p.add_argument("--workers", type=int, default=3)
    p.add_argument("--out", type=Path, default=OUT)
    a = p.parse_args(argv)
    db = json.loads(a.out.read_text()) if a.out.is_file() else {"seed": SEED, "kill": {}, "brief": {}}
    save = lambda: (a.out.parent.mkdir(parents=True, exist_ok=True), a.out.write_text(json.dumps(db, indent=1, sort_keys=True)))
    runs = [r.name for r in eligible(a.runs)]
    print(f"{len(runs)} eligible runs", flush=True)

    with ProcessPoolExecutor(a.workers) as pool:   # 1. oracle, one job per run
        done = set(db["kill"])
        futs = [pool.submit(kill_run, r, sorted(done)) for r in runs]
        for f in as_completed(futs):
            for row in f.result():
                db["kill"][row["key"]] = row
            save()
            print(f"kill: {len(db['kill'])} mutants scored", flush=True)

    rng = random.Random(SEED)
    jobs = [(f"{r}|identity", r, None, {}) for r in runs]
    ctl = []
    for r in runs:
        rows = sorted((v for v in db["kill"].values() if v["run"] == r), key=lambda v: v["key"])
        rng.shuffle(rows)
        kept = [v for v in rows if v["oracle"] == "killed"][:a.limit]
        jobs += [(v["key"], r, v["mutant"], v["broken"]) for v in kept]
        ctl += [v for v in rows if v["oracle"] == "not_killed"]
    rng.shuffle(ctl)
    jobs += [(v["key"], v["run"], v["mutant"], {}) for v in ctl[:a.control]]
    jobs = [j for j in jobs if j[0] not in db["brief"] or "error" in db["brief"][j[0]]]
    print(f"brief: {len(jobs)} synthetic runs to build", flush=True)
    with ProcessPoolExecutor(a.workers) as pool:   # 2-3. engine, relabel, agree, one job per synthetic run
        for n, f in enumerate(as_completed([pool.submit(brief_job, *j) for j in jobs]), 1):
            key, res = f.result()
            db["brief"][key] = res
            save()
            print(f"brief {n}/{len(jobs)} {key} {res.get('error') or res['decision']}", flush=True)
    db["summary"] = summarize(db)
    save()
    s = db["summary"]
    print(json.dumps({k: s[k] for k in ("mutants_kept", "broken_requirements", *LEVELS, "control", "kill_outcomes",
                                        "mutants_with_false_met", "mutants_with_contradicted_item",
                                        "mutants_all_parts_met", "identity")}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())

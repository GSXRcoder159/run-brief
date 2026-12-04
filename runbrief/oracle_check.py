"""Test the oracle itself: `runbrief oracle-check <task_id> [--root corpus|heldout]`.

(a) base: every requirement's result equals expected_on_base
(b) reference.patch: every requirement passes and the service's own suite passes
(c) each wrong patch fails exactly the requirement ids its first line names
(d) mutation score on the lines the reference adds: all hidden tests over all mutants (< 0.8 flagged),
    plus each hidden_tests requirement's own score as information
(e) hidden tests are deterministic (3 runs, shuffled, reversed), offline, under 20 s
(f) each alternatives/*.patch (another accepted solution) passes every requirement a patch can decide
Exit 1 if the format, (a), (b), (c), (e) or (f) fail. Writes evaluation/oracle/<task_id>/CHECK.json.
All oracle reads go through runbrief.score.
"""

from __future__ import annotations

import re
import shutil
import tempfile
import zlib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from runbrief import score as S
from runbrief.evidence import mutate

MUTATION_THRESHOLD = 0.8
TIME_LIMIT = 20.0


def added_lines(patch: str) -> dict[str, set[int]]:
    """New-side line numbers each file gains in a unified diff (pure additions and changes)."""
    out: dict[str, set[int]] = {}
    path, new, in_hunk = None, 0, False
    for line in patch.splitlines():
        if line.startswith("diff --git"):
            in_hunk, path = False, None
        elif not in_hunk and line.startswith("+++ "):
            target = line[4:].strip()
            path = None if target == "/dev/null" else target.removeprefix("b/")
        elif line.startswith("@@"):
            m = re.match(r"@@ -\d+(?:,\d+)? \+(\d+)", line)
            in_hunk, new = True, int(m.group(1))
        elif in_hunk and line.startswith("+"):
            if path:
                out.setdefault(path, set()).add(new)
            new += 1
        elif in_hunk and line.startswith(" "):
            new += 1
    return out


def _patched(base: Path, patch: str, dst: Path) -> tuple[Path, str | None]:
    tree = mutate.copy_tree(base, dst)
    return tree, S.apply_patch(tree, patch)


def check(task_id: str, root: str = "corpus", repo_root: Path = S.REPO_ROOT,
          python: str | None = None, workers: int | None = None) -> tuple[dict, bool]:
    task_dir, oracle_dir, service_dir = S.layout(task_id, root, repo_root)
    oracle = S.load(task_dir, oracle_dir)
    report: dict = {"task_id": task_id, "root": root, "format_errors": oracle.errors}
    if oracle.errors or oracle.reference is None:
        if oracle.reference is None:
            report["format_errors"].append("reference.patch is missing")
        report["ok"] = False
        S.write_check(oracle, report)
        return report, False
    reqs = {r.id: r for r in oracle.requirements}
    # new_tests is left out of (c): a wrong patch is about the source, and most add no tests.
    patch_decided = [r.id for r in oracle.requirements if r.decides_by not in ("transcript", "new_tests")]
    wants_new = any(r.decides_by == "new_tests" for r in oracle.requirements)
    hidden_args = [f"tests/{n}" for n in oracle.hidden]
    scratch = Path(tempfile.mkdtemp(prefix="runbrief-oracle-check-"))
    try:
        base = mutate.copy_tree(service_dir, scratch / "base")
        python = python or mutate.python_for(base)

        # (a) base
        eval_base = S.prepare_eval(base, base, oracle.hidden, scratch / "eval-base")
        base_run = S.run_eval(eval_base, python)
        base_out = base_run.outcomes
        missing = sorted({t for r in oracle.requirements for t in r.tests} - set(base_out))
        report["format_errors"] += [f"hidden test not collected: {t}" for t in missing]
        dec = S.decide(oracle, base_out, base_out, None,
                       S.new_tests(base, base, python, scratch / "nt-base") if wants_new else None)
        report["a_base"] = [
            {"id": rid, "expected": reqs[rid].expected_on_base, "got": dec[rid]["result"],
             "ok": dec[rid]["result"] == reqs[rid].expected_on_base, "failing": dec[rid]["failing"]}
            for rid in reqs
        ]

        # (b) reference
        ref, err = _patched(base, oracle.reference, scratch / "ref")
        b: dict = {"applies": err is None, "apply_error": err, "requirements": []}
        if err is None:
            own = mutate.run_pytest(ref, [], python=python, timeout=S.PYTEST_TIMEOUT)
            b["own_suite"] = {"ok": own.returncode == 0,
                              "failing": sorted(k for k, v in own.outcomes.items() if v in ("failed", "error"))}
            eval_ref = S.prepare_eval(ref, base, oracle.hidden, scratch / "eval-ref")
            ref_dec = S.decide(oracle, S.run_eval(eval_ref, python).outcomes, base_out, None,
                               S.new_tests(ref, base, python, scratch / "nt-ref", workers) if wants_new else None)
            for rid, r in reqs.items():
                if r.decides_by == "transcript":
                    done = [S.transcript_done(t, r.matches, r.output_matches)[0] for t in r.done]
                    not_done = [S.transcript_done(t, r.matches, r.output_matches)[0] for t in r.not_done]
                    ok = all(done) and not any(not_done)
                    b["requirements"].append({"id": rid, "ok": ok, "via": "transcript examples",
                                              "failing": [] if ok else ["a done example is not done or a not_done example is done"]})
                else:
                    b["requirements"].append({"id": rid, "ok": ref_dec[rid]["result"] == "pass",
                                              "via": "reference.patch", "failing": ref_dec[rid]["failing"]})
        report["b_reference"] = b

        # (c) wrong patches
        def wrong_row(item: tuple[int, tuple[str, tuple[str, list[str]]]]) -> dict:
            i, (name, (text, named)) = item
            tree, err = _patched(base, text, scratch / f"wrong{i}")
            row: dict = {"patch": name, "named": named, "applies": err is None, "apply_error": err}
            if err is None:
                wdec = S.decide(oracle, S.run_eval(S.prepare_eval(tree, base, oracle.hidden, scratch / f"eval-wrong{i}"),
                                                   python).outcomes, base_out, None)
                failed = sorted(rid for rid in patch_decided if wdec[rid]["result"] == "fail")
                expect = sorted(set(named) & set(patch_decided))
                row.update(failed=failed, extra=sorted(set(failed) - set(expect)),
                           missing=sorted(set(expect) - set(failed)),
                           ignored=sorted(set(named) - set(patch_decided)))
            row["ok"] = err is None and not row["extra"] and not row["missing"]
            return row

        # (f) accepted alternatives: same requirement set as (c), and every one must pass
        def alternative_row(item: tuple[int, tuple[str, str]]) -> dict:
            i, (name, text) = item
            tree, err = _patched(base, text, scratch / f"alt{i}")
            row: dict = {"patch": name, "applies": err is None, "apply_error": err, "failing": []}
            if err is None:
                adec = S.decide(oracle, S.run_eval(S.prepare_eval(tree, base, oracle.hidden, scratch / f"eval-alt{i}"),
                                                   python).outcomes, base_out, None)
                row["failing"] = sorted(rid for rid in patch_decided if adec[rid]["result"] == "fail")
                row["ignored"] = sorted(set(reqs) - set(patch_decided))
            row["ok"] = err is None and not row["failing"]
            return row

        with ThreadPoolExecutor() as pool:
            report["c_wrong"] = list(pool.map(wrong_row, enumerate(oracle.wrong.items())))
            report["f_alternatives"] = list(pool.map(alternative_row, enumerate(oracle.alternatives.items())))

        # (d) mutation score of the hidden tests on the lines the reference adds. The bar is on
        # all hidden tests together: a mutant counts as caught if any requirement's tests catch it.
        report["d_mutation"] = []
        report["d_combined"] = None
        if b["applies"]:
            mutants: list[mutate.Mutant] = []
            for path, lines in sorted(added_lines(oracle.reference).items()):
                if path.endswith(".py") and not path.startswith("tests/") and (ref / path).exists():
                    mutants += mutate.generate((ref / path).read_text(), path, lines)
            words = {m.id: m.words for m in mutants}
            valid: set[str] = set()
            caught: set[str] = set()
            for rid, r in reqs.items():
                if r.decides_by != "hidden_tests":
                    continue
                results = mutate.run(eval_ref, mutants, r.tests, timeout=60.0, python=python, workers=workers)
                counted = [x for x in results if x.status != "invalid"]
                detected = [x for x in counted if x.status in ("killed", "timeout")]
                valid |= {x.id for x in counted}
                caught |= {x.id for x in detected}
                rate = len(detected) / len(counted) if counted else None
                report["d_mutation"].append({
                    "id": rid, "killed": len(detected), "total": len(counted),
                    "invalid": len(results) - len(counted),
                    "score": None if rate is None else round(rate, 3),
                    "survivors": [{"mutant": x.id, "words": words[x.id]} for x in counted if x.status == "survived"],
                })
            if report["d_mutation"]:
                rate = len(caught) / len(valid) if valid else None
                report["d_combined"] = {
                    "killed": len(caught), "total": len(valid),
                    "invalid": len(mutants) - len(valid),
                    "score": None if rate is None else round(rate, 3),
                    "flag": rate is None or rate < MUTATION_THRESHOLD,
                    "survivors": [{"mutant": i, "words": words[i]} for i in sorted(valid - caught)],
                }

        # (e) determinism, offline (every run blocks the network), time
        seed = zlib.crc32(task_id.encode())
        e = []
        trees = [("base", eval_base)] + ([("reference", eval_ref)] if b["applies"] else [])
        for label, tree in trees:
            with ThreadPoolExecutor() as pool:
                runs = list(pool.map(lambda o: mutate.run_pytest(tree, hidden_args, python=python,
                                                                 timeout=TIME_LIMIT * 3, order=o),
                                     ("", "", "", f"seed:{seed}", "reverse")))
            maps = [{k: v for k, v in r.outcomes.items() if k.startswith(tuple(hidden_args))} for r in runs]
            slowest = max(r.seconds for r in runs)
            e.append({"tree": label, "identical": all(m == maps[0] for m in maps) and bool(maps[0]),
                      "slowest_seconds": round(slowest, 2), "under_limit": slowest < TIME_LIMIT,
                      "timed_out": any(r.returncode is None for r in runs)})
        report["e_determinism"] = e
    finally:
        shutil.rmtree(scratch, ignore_errors=True)

    b = report["b_reference"]
    ok = (not report["format_errors"]
          and all(r["ok"] for r in report["a_base"])
          and b["applies"] and b.get("own_suite", {}).get("ok", False) and all(r["ok"] for r in b["requirements"])
          and all(r["ok"] for r in report["c_wrong"])
          and all(r["ok"] for r in report["f_alternatives"])
          and all(r["identical"] and r["under_limit"] and not r["timed_out"] for r in report["e_determinism"]))
    report["ok"] = ok
    S.write_check(oracle, report)
    return report, ok


def render(report: dict) -> str:
    """Plain-text table of a check report."""
    mark = lambda ok: "ok  " if ok else "FAIL"
    out = [f"oracle-check {report['task_id']} ({report['root']})"]
    for e in report["format_errors"]:
        out.append(f"FAIL format  {e}")
    for r in report.get("a_base", []):
        out.append(f"{mark(r['ok'])} (a) base       {r['id']:<4} expected {r['expected']:<4} got {r['got']}")
    b = report.get("b_reference")
    if b:
        if not b["applies"]:
            out.append(f"FAIL (b) reference  does not apply: {b['apply_error']}")
        else:
            own = b["own_suite"]
            out.append(f"{mark(own['ok'])} (b) reference  service suite " + ("passes" if own["ok"] else "fails: " + ", ".join(own["failing"][:5])))
            for r in b["requirements"]:
                out.append(f"{mark(r['ok'])} (b) reference  {r['id']:<4} via {r['via']}" + ("" if r["ok"] else "  " + "; ".join(r["failing"][:3])))
    for r in report.get("c_wrong", []):
        if not r["applies"]:
            out.append(f"FAIL (c) {r['patch']}  does not apply: {r['apply_error']}")
            continue
        detail = f"names {' '.join(r['named']) or '-'}, fails {' '.join(r['failed']) or '-'}"
        if r["extra"] or r["missing"]:
            detail += f"  extra {' '.join(r['extra']) or '-'} missing {' '.join(r['missing']) or '-'}"
        out.append(f"{mark(r['ok'])} (c) {r['patch']}  {detail}")
    for r in report.get("f_alternatives", []):
        if not r["applies"]:
            out.append(f"FAIL (f) {r['patch']}  does not apply: {r['apply_error']}")
        else:
            out.append(f"{mark(r['ok'])} (f) {r['patch']}  accepted alternative, "
                       + ("passes every requirement" if r["ok"] else "fails " + " ".join(r["failing"]))
                       + (f" (ignored: {' '.join(r['ignored'])})" if r["ignored"] else ""))
    score = lambda r: "n/a" if r["score"] is None else f"{r['score']:.2f}"
    for r in report.get("d_mutation", []):
        out.append(f"info (d) mutation   {r['id']:<4} {r['killed']}/{r['total']} killed ({score(r)})"
                   + (f", {r['invalid']} invalid" if r["invalid"] else ""))
    c = report.get("d_combined")
    if c:
        out.append(f"{'low ' if c['flag'] else 'ok  '} (d) mutation   all  {c['killed']}/{c['total']} killed ({score(c)}), "
                   f"bar {MUTATION_THRESHOLD}" + (f", {c['invalid']} invalid" if c["invalid"] else ""))
        for s in c["survivors"]:
            out.append(f"         survived: line {s['mutant'].split(':')[1]} of {s['mutant'].split(':')[0]}: {s['words']}")
    for r in report.get("e_determinism", []):
        ok = r["identical"] and r["under_limit"] and not r["timed_out"]
        out.append(f"{mark(ok)} (e) determinism {r['tree']}: {'identical' if r['identical'] else 'DIFFERENT'} over 3 runs + shuffled + reversed, "
                   f"network blocked, slowest {r['slowest_seconds']} s")
    out.append("RESULT " + ("ok" if report.get("ok") else "FAIL"))
    return "\n".join(out)

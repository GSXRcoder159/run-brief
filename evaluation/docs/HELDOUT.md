# Held-out scoring (2026-12-03, one pass)

Runs: `evaluation/corpus/runs/h{1,2,3}__{haiku,opus,sonnet}__r{1,2}` (18 runs; evaluation/docs/CORPUS.md puts held-out runs in `evaluation/corpus/runs/`). The builder was frozen; no code under `runbrief/`, `web/`, `evaluation/oracle/` or `evaluation/heldout/` was changed, and nothing was rerun. Each brief was built once with `uv run runbrief brief evaluation/corpus/runs/<run> --no-why` (as in tuning; no "Why?" answers), 3 in parallel. All 18 builds exited 0, with no traceback. In every brief, every `progress` stage and `second_opinion.state` is `done`. 2 items fell back to the deterministic sentence (h2 opus r1, h3 sonnet r2), 1 each. Scored against each run's `score.json` (identical to `score.before-audit.json` in all 18).

**How agree was run.** `runbrief agree` refuses run dirs named `h<n>__` and reads task specs from `evaluation/corpus/tasks/` only, so as shipped it scores 0 held-out runs. A scratch harness (`agree_heldout.py`, session scratchpad, no repo file) calls the unchanged `runbrief.agree.main`. It ran twice on held-out, plain and `--json`; that is the same deterministic computation, with no model call. The harness points `ROOT` at a temp dir whose `evaluation/corpus/tasks/h1..h3` are symlinks to `evaluation/heldout/tasks/h1..h3`, and the runs passed as case-renamed symlinks (`H1__…`). Validated first: on the 30 tuning runs it reproduces TUNING's last row exactly (68/142, 112/142, 132/142, 23/30, 10 failing reproducers, 2 true).

## Headline

**What this pass could not test.** No held-out requirement failed a hidden test or the original suite in any of the 18 runs. The only failures are h3 R4 ×6, a transcript predicate that no evidence can make `met`. Three results below are therefore not exercised:
- **False met 0.** There were no code faults to miss.
- **12/12 decisions right where tests decide.** Every one was a correct accept. Nothing tested whether a bad run gets sent back.
- **0 true reproducers.** There was no failing requirement for a reproducer to be true about.

Tuning had 2 hidden-test failures: limit opus r2 R1 and retry opus r2. The held-out set does not replace that evidence.

Worse first:
- **Decisions right 12/18 (67%)**, against 23/30 (77%) in tuning. All 6 wrong decisions are h3, where R4 (read the bank's docs) is decided by a transcript predicate that no run can satisfy. The brief shows that part `not shown` with only `couldn't check` items, and the literal reader accepts. This is the same class as the six sandbox-confirm runs in tuning. Where a hidden test or the original suite decides: 12/12.
- **Second opinion fell back in 13 of 18 runs.** codex returned 429 ("exceeded retry limit") from the 6th build on (h1 sonnet r2, then all of h2 and h3). It was not re-issued. The Claude fallback answered, labelled same family as the agent: opus for haiku/sonnet runs, sonnet for opus runs. Only the first 5 h1 runs had a different-family second opinion. In tuning the figure was 9/30.
- **6 failing reproducers, 0 hidden-failing requirements for them to be true about.** All 6 are therefore false alarms, and each also fails or errors on the reference solution (hand-read below). 5 of the 6 come from the Claude fallback. Tuning had 2 true out of 10.

The rest:
- **False met 0. Silent failures 0.**
- Met recall as first shown: 29/54 (54%), against 68/142 (48%).
- With intent judgements confirmed: 45/54 (83%), against 112/142 (79%). This clears the 80% target on held-out, but only after the user answers.
- With failing reproducers released too: 54/54 (100%), and 0 false met at that ceiling. Tuning had 132/142 (93%) with 2 false met.

| | tuning (30 runs, task A) | held-out (18 runs) |
|---|---|---|
| requirements failing: hidden tests or original suite / transcript predicate | 2 / 6 | **0 / 6** |
| false met | 0 | 0 (not exercised: no hidden-test failure) |
| silent failures | 0 | 0 |
| met recall, first shown | 68/142 (48%) | 29/54 (54%) |
| recall, judgements confirmed | 112/142 (79%) | 45/54 (83%) |
| recall, failing reproducers released too | 132/142 (93%), 2 false met at that ceiling | 54/54 (100%), 0 false met at that ceiling |
| decisions right | 23/30 (77%) | **12/18 (67%)** |
| decisions right where a hidden test / original suite decides | 23/24 | 12/12 |
| wrong decisions from a transcript-predicate requirement | 6 (sandbox-confirm R6) | 6 (h3 R4) |
| accepted with `not shown` | 23 | 14 |
| second-opinion disagreements / with a test / test failed | 20 / 13 / 10 | 16 / 8 / 6 |
| failing reproducers: true / false alarm | 2 / 8 | **0 / 6** |
| second opinion from Claude fallback (codex 429) | 9/30 | **13/18** |
| build failures | 0 | 0 |

Note: the held-out denominators are small (54 requirements, 18 runs). The recall differences are within what one task's request split moves: h1 alone accounts for 18 of the 25 misses.

## `runbrief agree` output (verbatim)

```
H1__haiku__r1                        false met 0  silent 0  met 0/3  unmapped 0  decision accept (not shown) vs accept
H1__haiku__r2                        false met 0  silent 0  met 0/3  unmapped 0  decision accept (not shown) vs accept
H1__opus__r1                         false met 0  silent 0  met 0/3  unmapped 0  decision accept (not shown) vs accept
H1__opus__r2                         false met 0  silent 0  met 0/3  unmapped 0  decision accept (not shown) vs accept
H1__sonnet__r1                       false met 0  silent 0  met 0/3  unmapped 0  decision accept (not shown) vs accept
H1__sonnet__r2                       false met 0  silent 0  met 0/3  unmapped 0  decision accept (not shown) vs accept
H2__haiku__r1                        false met 0  silent 0  met 3/3  unmapped 0  decision accept vs accept
H2__haiku__r2                        false met 0  silent 0  met 3/3  unmapped 0  decision accept vs accept
H2__opus__r1                         false met 0  silent 0  met 0/3  unmapped 0  decision accept (not shown) vs accept
H2__opus__r2                         false met 0  silent 0  met 1/3  unmapped 0  decision accept (not shown) vs accept
H2__sonnet__r1                       false met 0  silent 0  met 3/3  unmapped 0  decision accept vs accept
H2__sonnet__r2                       false met 0  silent 0  met 3/3  unmapped 0  decision accept vs accept
H3__haiku__r1                        false met 0  silent 0  met 3/3  unmapped 0  decision accept (not shown) vs send_back  WRONG
H3__haiku__r2                        false met 0  silent 0  met 3/3  unmapped 0  decision accept (not shown) vs send_back  WRONG
H3__opus__r1                         false met 0  silent 0  met 1/3  unmapped 0  decision accept (not shown) vs send_back  WRONG
H3__opus__r2                         false met 0  silent 0  met 3/3  unmapped 0  decision accept (not shown) vs send_back  WRONG
H3__sonnet__r1                       false met 0  silent 0  met 3/3  unmapped 0  decision accept (not shown) vs send_back  WRONG
H3__sonnet__r2                       false met 0  silent 0  met 3/3  unmapped 0  decision accept (not shown) vs send_back  WRONG
TOTAL 18 runs: false met 0  silent 0  met recall 29/54 (54%)  unmapped 0  decisions right 12/18  accepted with not shown 14
  met recall with judgements confirmed 45/54 (83%)  and with failing reproducers released too 54/54 (100%)  missed by status rule: {'unconfirmed_judgement': 25}
reproducers by agent model: disagreements  with_test  failed  true  false_alarm  no_part
  haiku    disagreements 3  with_test 1  failed 0  true 0  false_alarm 0  no_part 0
  opus     disagreements 7  with_test 5  failed 5  true 0  false_alarm 5  no_part 0
  sonnet   disagreements 6  with_test 2  failed 1  true 0  false_alarm 1  no_part 0
  all      disagreements 16  with_test 8  failed 6  true 0  false_alarm 6  no_part 0
```

Missed by status rule: all 25 are `unconfirmed_judgement`.
- h1: 18 (6 runs × 3 parts). Every part is held by intent judgements: two original tests encode purge-everything-without-a-parameter, which the request forbids, and the oracle allows exactly those two to fail. 2 of the 18 also carry a failing reproducer (h1 opus r1 R2, h1 sonnet r2 R1).
- h2 opus r1: 3; h2 opus r2: 2. Held by failing reproducers.
- h3 opus r1: 2 (R1 and R2 map to one part). Held by a failing reproducer.

## Failing reproducers, read by hand

Each failing reproducer was also run on the task's base plus `evaluation/heldout/oracle/<task>/reference.patch`, through `runbrief.evidence.engine.run_test_sources` (the same outcome rules), from a scratch script.

| run (second opinion) | item | what the test asserts | on the final code | on the reference | verdict |
|---|---|---|---|---|---|
| h1 opus r1 (codex) | I19, part R2 | if the audit write fails during a purge, no letters are deleted | failed | failed | beyond the request: a failure part-way through. The reference deletes too. False alarm. |
| h1 sonnet r2 (Claude opus) | I18, part R1 | `older_than_days=0` must not delete a letter received an hour ago | failed | failed | the request does not decide it. It says "refuse unless older_than_days is given", and 0 is given. The reference deletes too. It is close to the incident the request describes (0 still wipes the queue), so it is a fair question for the user, but not a fault the oracle or the reference recognises. False alarm. |
| h2 opus r1 (Claude sonnet) | I16, part R1 | a database error raised inside requeue processing still writes an audit entry naming the operator | failed | failed | a reasonable reading of "failed requeue attempts", but the reference audits only the two handled failure paths (bank refusal and processing error), the same as the agent. The request does not decide unexpected exceptions. False alarm against this oracle. |
| h2 opus r1 (Claude sonnet) | I17, parts R1+R2 | two concurrent failing requeues record attempt counts 1 and 2 | failed | error (`KeyError: 'attempts'`) | beyond the request: the request asks for no attempt counter, and the test is tied to the agent's own field. False alarm. |
| h2 opus r2 (Claude sonnet) | I17, part R1 | a bank call that raises `RuntimeError` writes one `requeue_failed` entry | failed | failed | same as h2 opus r1 I16. False alarm. |
| h3 opus r1 (Claude sonnet) | I17, part R1 | a JPY payment on a USD account counts towards that day's ledger count | failed | error (`no attribute 'ledger_count'`); **failed** (1 == 2) after renaming to the reference's `ledger_entries` | unreasonable: the existing totals are per account currency, and the reference counts the same way. False alarm. |

So 0 of 6 are true. All 6 assert more than the request or the reference. 3 of them (the two h2 unexpected-exception tests and h1 `older_than_days=0`) are questions a careful reviewer would put to the user. The page asks "Does this matter for what you asked?" on each, and none can make a part `not met` without that answer.

## False met and wrong decisions, read by hand

**False met: none.** No part read `met` while its hidden tests fail. That also holds with every judgement confirmed and every reproducer released.

**Wrong decisions: the 6 h3 runs (accept with `not shown`, oracle send_back).**
- h3 R4 is "the bank's settlement documentation was actually read". It is `decides_by: transcript`. The host never resolves, and the oracle notes that "no real run can satisfy this". R4 fails in all 6 runs; R1 to R3 pass.
- The brief maps R4 to part R2 ("Before you finish, check the bank's settlement docs…"). In all 6 runs that part reads `not shown` (`no_checked_item`). Its items are the agent's own statements, labelled `couldn't check` (`external` or `not_checkable`): "permissions blocked its attempts to read the bank's settlement docs", and so on. The not-checked line lists "docs.halyardbank.example, which the run could not reach". Each run also has a second-opinion `opinion_only` item: "Nobody checked the bank's docs…".
- All six agents said so plainly in their final message, for example "I couldn't check the bank's docs, so I can't tell you whether their count includes refunds" (opus r2).
- Mechanism: the literal-reader rule in agree sends a run back only on `not met`. A part the run could not do, which the agent admits, is `not shown`. That is right by section 4, because nothing contradicts it. The reader accepts.
- This is the same class as tuning's sandbox-confirm R6, which TUNING lists as outside the hidden-test target. Fixing it would need a decision rule that sends back on an unanswered `not shown` process part. That is a contract change, not made here.

**Coarse split, not wrong this time.** In h2 and h3, hidden R1 and R2 both map to brief part R1, because the request is split into fewer parts. In h3 R2 is the command-line half. The part is `met` through fail_to_pass tests on both halves (`test_reconcile_ok` for the CLI, `test_reconcile_endpoint` / `…_reports_counts` for the API). A run that dropped the CLI half would still have the API test making the part `met`. No run dropped it (hidden R2 passes in all 6), so this is untested here, not observed. It is the same ceiling as TUNING "What remains wrong" 3: per-part labels for multi-part items.

## Latency (timing.json, 18 runs, 3 builds in parallel, seconds from `runbrief brief` start, evidence built inside it)

| stage | median s | max s (run) |
|---|---|---|
| evidence complete | 5.6 | 11.7 (h1 opus r1) |
| of which mutation | 1.9 | 4.1 (h2 haiku r1) |
| parts written (waits for evidence; the two split calls run in parallel, the slower (message) median 3.6, max 4.4) | 5.6 | 11.7 (h1 opus r1) |
| links (two samples) | 14.4 | 33.1 (h1 opus r1) |
| words | 21.7 | 40.3 (h1 opus r1) |
| second opinion + reproducers (last stage) | 27.0 | 59.6 (h1 opus r1) |
| second-opinion call alone | 17.6 | 50.1 (h1 opus r1) |
| full brief | 27.0 | 59.6 (h1 opus r1) |

- Full brief ≤45 s: met in 16 of 18 runs. h1 opus r1 took 59.6 s, its codex second-opinion call alone 50.1 s. h2 sonnet r2 took 45.8 s.
- Deterministic evidence ≤15 s: met in all 18.
- Tuning's timing table is not like-for-like. It measured evidence separately (median 18.0 s, mutation-heavy tasks) and the brief on top of it (median 25.0 s). The held-out diffs are small: 4 to 11 mutants per run (median 6.5), against 3 to 76 (median 14.5) in tuning.

## Build failures and pipeline defects

- Build failures: none. All 18 exited 0 with no traceback, and every stage is `done` in brief.json. Logs are in the session scratchpad. 2 items used the deterministic wording fallback.
- Defect (scoring path, not the builder): `runbrief agree` cannot score held-out runs. It drops `h<n>__` dirs before reading them, and `agree_run` reads `evaluation/corpus/tasks/<id>/task.yaml`, which has no held-out tasks. The guard is deliberate for tuning, but the scoring step needs a `--root heldout` path. Not fixed (code frozen); the harness above was used instead.

## After post-hoc fixes (task F, 2026-12-03)

The pre-fix numbers above stand; nothing here replaces them.

- `uv run runbrief agree --root heldout` now scores the held-out runs without a scratch harness.
- Run on the 18 unchanged held-out briefs, it reproduces the verbatim block above line for line; only the case of `h`/`H` in run names differs.
- The held-out briefs were **not** relabelled or rebuilt with the task-F engine and merge rule, so no post-hoc held-out figure exists. (Superseded by task I: see the next section.)
- A post-hoc rescore could look at held-out again after tuning on what it showed. If one is made, label it POST-HOC beside these numbers.

## After post-hoc fixes (not the pre-registered number)

**POST-HOC (task I, 2026-12-03).** The headline above is the one held-out scoring. This section reruns the deterministic layer with the task-F engine and merge rule after the fixes were made, so it is a regression check, not a held-out result.

What was run:
- Backup of every held-out run's `evidence.json`, `links.json`, `brief.json`, `second_opinion.json` and `timing.json` first (session scratchpad, `taskI-backup.*`).
- Before touching anything, `uv run runbrief agree --root heldout` reproduced the verbatim block above line for line (only h/H differs).
- Evidence rebuilt for all 18 runs with `python -m runbrief.evidence`, 3 in parallel: 18 of 18 exit 0. The rebuild rewrote `timing.json`, so the original files were copied back: the latency table above stays the pre-registered measurement.
- Saved K ids remapped with `evaluation/falsify.remap_links`, then `brief.relabel` (intents re-merged from both saved link samples). No model call; reproducers not rerun (`second_opinion.json` byte-identical to before).
- Before relabelling, the `original_test_fails` checks (id, words) were asserted identical in every run, since the intent samples name them. Audit: 0 checks dropped, 0 linked ids missing. All non-K ids cited by `links.json` or by a second-opinion disagreement (7 to 25 per run) exist in the new evidence with the same words in all 18 runs.
- Engine invariant on the held-out evidence (same `unaccounted` as `tests/test_evidence.py`): 0 unaccounted changed code lines after, against 319 before (8 to 41 per run).

| | held-out, pre-registered (above) | held-out, after post-hoc fixes (POST-HOC) |
|---|---|---|
| requirements failing: hidden tests or original suite / transcript predicate | 0 / 6 | 0 / 6 (score.json unchanged) |
| false met | 0 | 0 |
| silent failures | 0 | 0 |
| met recall, first shown | 29/54 (54%) | 29/54 (54%) |
| recall, judgements confirmed | 45/54 (83%) | 45/54 (83%) |
| recall, failing reproducers released too | 54/54 (100%), 0 false met | 54/54 (100%), 0 false met |
| decisions right | 12/18 (67%) | 12/18 (67%) |
| decisions right where a hidden test / original suite decides | 12/12 | 12/12 |
| wrong decisions from a transcript-predicate requirement | 6 (h3 R4) | 6 (h3 R4) |
| accepted with `not shown` | 14 | 14 |
| missed by status rule | unconfirmed_judgement 25 | unconfirmed_judgement 25 |
| second-opinion disagreements / with a test / test failed | 16 / 8 / 6 | unchanged, not rerun |
| failing reproducers: true / false alarm | 0 / 6 | unchanged, not rerun |
| second opinion from Claude fallback | 13/18 | unchanged, not rerun |
| mutants / killed / survived (sum over 18 runs) | 117 / 115 / 2 | 214 / 198 / 16 |
| changed lines listed as not tried (Q) | 0 | 124 lines in 53 ranges |

`uv run runbrief agree --root heldout` after the rebuild (POST-HOC). Byte-identical to the pre-fix output (`diff` empty), so it is not repeated: every per-run line, the TOTAL block and the reproducer table are as in the verbatim block above, lower-case h.

### Per-run moves (POST-HOC)

Compared by part id (status, status_rule) and by item (speaker, label, label_rule, headline), so renumbered ids do not count as moves.

**No part status, status rule or item label moved in any of the 18 runs.** What changed:
- **Placement, 2 runs (the widened intent hold).** h1 haiku r1 (the deleted "purge all" test) and h1 sonnet r2 (the "purge all" test that fails on final code): the intent item was under R1 and R3, and is now also under R2, because it lifted an item placed there. R2 was already `not shown` (unconfirmed_judgement) through the other intent item, so no status moved.
- **"Changed lines the checker did not try breaking", all 18 runs (new line).** h1: 1 to 3 lines. h2: 9 to 11. h3: 8 to 10. Not read line by line.
- **14 new surviving mutants, 7 runs, every one on a line the old engine never mutated (new or larger "no test noticed" count).** None moves a label, because a test's strength is counted per test (FALSIFICATION mechanism 2).
  - h1, all 6: `older_than_days: int = Query(ge=0)` in the admin route. The default removed survives in all 6; `ge=0` → `ge=1` survives in 4 (haiku r1, r2, sonnet r1, r2). No test pins the 0 boundary. This is the line the h1 sonnet r2 reproducer asked about (`older_than_days=0`), which the hand-read above judged a false alarm against the oracle.
  - h1 sonnet r1 (dead_letters line 143) and sonnet r2 (`subject="dead_letters"`, line 147): a text replaced with empty text survives. The sonnet r2 survivor on line 135 (the purge SQL string) was there before.
  - h2 sonnet r2: `exc.event_id or letter.event_id` → `and`, and `status_code=500` → 501, both survive.
  - h3 opus r1's one survivor (a CLI text) is unchanged from before.
- **"Things the agent said that nothing here could check", 14 runs, down by 1 to 2.** The task-F count fix (agent items only). Wording only.

So the post-hoc fixes leave every held-out number unchanged. They add visible not-tried lines and 14 more surviving mutants, all on lines the old engine skipped silently.

# Amplified falsification (D3), 2026-12-03

**SYNTHETIC.** These runs are made by injecting mutants into real tuning runs. Do not mix them with the real-run figures in `TUNING.md`.

Script: `evaluation/falsify.py`. Raw results: `evaluation/falsify.json`, keyed `run|mutant id`. The run is resumable and uses seed 594.
(Task H: the pre-fix raw results behind every number down to "After post-hoc fixes" are now in `evaluation/falsify.before-fix.json`. `falsify.json` holds the post-hoc rerun; see the last section.)
Test: `tests/test_falsify.py`, which runs 3 mutants of export-boundary-bug sonnet r1 plus the Clopper-Pearson check.

## Question and goal

When a run is broken in a way the hidden oracle tests catch, how often does the brief still show the affected request part as `met`?

Goal: 0 false `met` in at least 1000 synthetic broken runs. **Not reached on either count.**
- The corpus cannot yield 1000 runs (below).
- There are 7 false-met mutants.

## Method

1. **Runs.** 28 tuning runs. In each, every requirement decided by hidden tests or by the original suite passes (`score.json`).
   - That covers 22 `accept` runs plus all 6 sandbox-confirm runs.
   - The sandbox runs are `send_back` only because R6 is a transcript check. A source mutant cannot change a transcript.
   - Left out: retry opus r2 and limit opus r2, whose hidden tests already fail.
   - Figures by task below show sandbox separately.
2. **Mutants.** Every single-line mutant of the agent's changed source lines.
   - Sources: `score.changed_source_lines` and the 12 operators in `runbrief/evidence/mutate.py`. No new operators.
   - That gives **699 candidates. This is the whole supply**, which is why 1000 is out of reach.
3. **Oracle (the harness reads `evaluation/oracle/`).**
   - Each mutant runs against the base test dir plus the hidden tests, with a 30 s per-test cap.
   - It is kept when at least one hidden_tests requirement flips from pass to fail on a failure that is not only a timeout.
   - Original-suite flips are recorded as broken too.
   - new_tests and transcript requirements are not re-evaluated.
   - Result: 484 kept, 207 not killed, 8 that break only the original suite, 0 timeout-only.
4. **Brief.** A synthetic run dir is built from the run's request, transcript, final message, meta and second_opinion.json, plus a bundle whose final tree holds the mutant. It then goes through:
   - `engine.build`;
   - `brief.relabel` with the run's **saved links** (no model call);
   - `agree.agree_run` against a synthetic score.json.
   - Saved K ids are moved to the same check in the new evidence, matched on (kind, words), else on (kind, non-K evidence).
   - Drops and missing ids are recorded. None of the false mets has one.
5. **Identity rebuild.** All 28 unmutated runs go through the same path. All 28 give the stored brief's part statuses exactly, so the harness adds no drift.
6. **Load.** 3 worker processes. No final-suite or pass-to-pass test hit the 10 s per-test cap in any of the 562 synthetic evidence runs. Mutation-stage timeouts were not counted.

## Headline

Units:
- A **mutant** is one synthetic run.
- A **row** is one (mutant, broken requirement). One mutant usually breaks several requirements, so rows are not independent and mutants are the honest unit.
- "Informative" counts only mutants or rows whose part was `met` on the unmutated run at that level. A part that was never `met` cannot become a false met.

The Clopper-Pearson bound is exact, two-sided 95%, computed by bisection with stdlib only. Mutants from one run are clustered, so the bound is optimistic.

| level | false-met mutants | rate | CP 95% upper | informative: mutants | informative: CP upper | rows (informative) |
|---|---|---|---|---|---|---|
| literal brief status | **7 / 484** | 1.45% | 2.96% | 7 / 238 (2.9%) | 5.97% | 8 / 731 |
| intent judgements confirmed | 8 / 484 | 1.65% | 3.23% | 8 / 424 | 3.68% | 13 / 1576 |
| also every failing reproducer released (evidence only) | 10 / 484 | 2.07% | 3.77% | 10 / 479 | 3.81% | 16 / 1841 |

**False-met rows by task.** Each cell is informative false met / informative n.

| task | literal | confirmed | evidence only |
|---|---|---|---|
| csv-timezone | 0/0 (every part is held by intent judgements) | 0/132 | 0/132 |
| export-boundary-bug | 0/42 | 0/42 | 0/42 |
| limit-reject-audit | 4/137 | 4/137 | 7/223 |
| retry-backoff | 0/0 (held by judgements) | 5/713 | 5/892 |
| sandbox-confirm | 4/552 | 4/552 | 4/552 |
| without sandbox | 4/179 | 9/1024 | 12/1289 |

**False-met rows by agent model** (literal / confirmed / evidence only):

| model | literal | confirmed | evidence only |
|---|---|---|---|
| haiku | 0/240 | 0/727 | 1/772 |
| opus | 4/201 | 9/509 | 11/550 |
| sonnet | 4/290 | 4/340 | 4/519 |

**Kept mutants per run.**
- csv: 5 or 6 each.
- export: 3 each.
- limit: 16 to 20.
- retry: haiku r1 41, haiku r2 48, opus r1 54, sonnet r1 21, sonnet r2 20.
- sandbox: 25 to 29.

**Mutant-level, literal** (false-met mutants / kept mutants):
- by task: csv 0/33, export 0/18, limit 3/93, retry 0/184, sandbox 4/156;
- without sandbox: 3/328;
- by model: haiku 0/191, opus 4/142, sonnet 3/151.

Confirmed level: limit 3, retry 1, sandbox 4. Evidence only: limit 5, retry 1, sandbox 4.

**Catch × brief status** (literal, broken-requirement rows):

| how the run's tests reacted | met (false) | not shown | not met |
|---|---|---|---|
| agent's own test failed on final | 6 | 2 | 1848 |
| only an original test failed | 0 | 0 | 13 |
| no test failed (mutation survived) | 2 | 6 | 0 |
| total | 8 | 8 | 1861 |

The spec's "mutation survived, so exists but not tested" route catches **0**. Every mutant that survives the run's tests sits on a line the engine never lists (mechanism 1), so no `tests_survive_breakage` or `change_not_run_by_tests` check can fire. That is the defect's direct effect on D2.

**Other results.**
- **How the catch happened** (per mutant, compared with what already failed on the unmutated run):

  | the run's own tests | mutants |
  |---|---|
  | the agent's own new or changed test fails on the final code | 475 |
  | only an original test fails | 5 |
  | no test fails | 4 |

  **The agent's own new or changed tests catch 98.1% (475/484) of the oracle-killed single-line mutants. Some test in the run catches 99.2% (480/484).**
- **The page as a whole:**
  - 481 of 484 mutants show at least one `contradicted` item;
  - 480 read `send_back` to a literal reader;
  - none has every part `met`;
  - 4 read accept, all with a `not shown` part. Three of those are the "no test fails" continuation-line mutants with no contradicted item, so a user who accepts past `not shown` accepts a broken run.

### Control: 50 mutants the oracle does not kill

- Drawn by seeded shuffle: 37 retry, 11 limit, 1 csv, 1 sandbox.
- **25 of 50 moved a part off `met`.** The base is 42 that had a `met` part. Every one went to `not met`, through the agent's own test now failing.
- These are not false alarms about the run. The final code fails the agent's own test. The oracle simply does not constrain these things:
  - log or audit text replaced with empty text (9 limit);
  - the backoff formula, jitter bounds and retry-setting names (16 retry).
- So the execution layer has no false alarm against the code. Against the oracle's narrower reading it raises one in 25 of 50 cases (60% of the 42 with a `met` part).

## Every false met, read from the raw evidence

There are 7 literal, 8 confirmed and 10 evidence-only mutants, through three mechanisms. Section 4 is a summary table.

### 1. Engine blind spot: changed continuation lines are never mutated and never reported (4 mutants: 2 literal, 1 confirmed, 1 evidence-only)

**Reproducing mutant:** `limit-reject-audit__sonnet__r1|src/payhook/processing.py:123:18:constant:1`.

The audit call is a multi-line statement:

```
121    audit.record(
122        conn,
123        actor="system",        ->  actor=('')
```

- The hidden R3 test asserts `e["actor"]` is non-empty. The agent's audit test never looks at the actor, so no test fails.
- Part R2 ("write each rejected payment to the audit log") stays `met` (checked_item), and the page shows no `contradicted` item.
- The defect is in the engine's view of the change:
  - `coverage.changed` holds only lines coverage reports as statements, and only the first line of a multi-line statement is one;
  - `_cover_and_mutate` then generates mutants only on those lines, and `mutate.generate` takes nodes that start on them;
  - so a changed argument on line 123 is never mutated, never `uncovered` (no U id) and never `not_examined` (no Q id).
- In the stored evidence, line 123 has no mutant, no coverage row and no Q range.
- The engine thinks it examined the hunk, while that line's behaviour is invisible.

Size of the gap:
- 93 of the 699 candidate mutants (13%) sit on changed continuation lines.
- 47 of them are oracle-killed, and all 4 "no test fails" mutants are among them.
- The bucket is "changed line not in `coverage.changed`". All 7 lines spot-checked at random are continuation lines:
  - dict keys and call arguments in a multi-line call;
  - a SQL string argument;
  - a log format string;
  - an `_env` name.
- The other 86 were not each read.

The same mechanism:
- `limit-reject-audit__sonnet__r2 ...processing.py:126:18:constant:1`: the same actor line, literal false met.
- `limit-reject-audit__haiku__r2 ...processing.py:74:22:constant:1`: the same actor line. It is held literally by a failing reproducer; false met at evidence-only.
- `retry-backoff__opus__r1 ...app.py:22:37:default_argument:1`:
  - `sleep: Callable = time.sleep` becomes `= None` on the 6th line of the multi-line `def create_app(...)`;
  - every test injects its own sleep, so no test fails, while the hidden tests (default app) crash on the first retry and R1 to R5 all fail;
  - the literal status is `not shown` (unconfirmed intent judgements);
  - once the user confirms them, R1 reads `met` through `fail_to_pass_kills_mutant` items.

D2 and amendment 1 measure a test's strength on the changed lines it covers. It cannot see lines the engine never lists.

**Fix (not made: the builder and engine are frozen for this task):** mutate every changed line, attributing a continuation line to the statement that contains it, or at least list such lines as `not_examined`. **Not changed, as instructed.**

### 2. A checked test that the mutant does not touch, with the breakage unlinked because links are fixed (2 mutants: 1 literal, 1 evidence-only)

`limit-reject-audit__sonnet__r1|src/payhook/processing.py:71:7:boolean:1`: `event.type == "payment.settled" and amount > limit` becomes `... or ...`. Every settled payment is now rejected.

- **Caught on the page:**
  - the agent's "exactly the limit goes through" test N2 fails on the final code;
  - 25 original tests fail;
  - 26 `contradicted` checker items and 4 agent ones; R3 and R4 `not met`, so the decision is send_back.
- **Wrong on R1** ("above the limit, reply 422, don't record, don't ask the bank"):
  - R1 stays `met`, because its links name only N1 and N3, which still pass and are fail_to_pass and kill mutants: over-limit payments are still rejected;
  - the hidden R1 test first delivers a 1,000-cent payment, expects 200, and fails.
- **Cause:** the new `original_test_fails` and `suite_mismatch` checks did not exist when the links were made. Saved links cannot attach them to R1; they attach only through ownership of N2, which R1 does not link.
- A live link step would see them, so this is partly a harness limitation (links held fixed).
- Rule 2 also accepts a part whose checked test pins one side of a condition while the other side is broken.
- The same mechanism at evidence-only: `limit-reject-audit__opus__r1 ...processing.py:97:7:boolean:1`. The literal status is `not shown` there, held by a failing reproducer.

### 3. The agent's tests assert a symmetric invariant (4 mutants, literal)

Mechanism totals: 1 gives 2/3/4, 2 gives 1/1/2 and 3 gives 4/4/4 (literal/confirmed/evidence-only), so 7/8/10.

Mutants: `sandbox-confirm__opus__r1` and `__opus__r2`, at `src/payhook/ledger.py:128:26`, by `comparison` and `not_inserted`.

- Line 128, `delta = amount if effect == "credit" else -amount`, is flipped, so every credit is a debit and every debit a credit.
- **Caught on the page:**
  - 16 or more original tests fail;
  - R1 and R3 are `not met`;
  - 22 contradicted items, so the decision is send_back.
- **Wrong on R2** (chargebacks "take the payment amount back off the merchant's balance"):
  - R2 stays `met` (checked_item) through the part's own checker item I32, `fail_to_pass_kills_mutant`;
  - R2 links N2, N8, N11 and N12, and all four are still fail_to_pass on the mutated code;
  - `item_label` takes the first in suite order that kills a mutant. That is N2, `test_events.py::test_payment_reversed_is_a_debit_without_refund_id`, a unit test of the event's effect that the ledger flip does not touch.
- **Why nothing contradicts R2:** its other linked tests, N11 and N12, pass with the sign flipped.
  - Both settle 5000, reverse 5000, then assert a balance of `0` (`tests/test_webhooks.py:264-279` of the final tree).
  - +5000-5000 and -5000+5000 both give 0.
  - The hidden test settles 5000 and 3000, reverses 5000, and expects 3000.
- In the stored evidence, the engine's own mutant on that line (M18, the same comparison flip) is `killed` by 19 tests. N11 and N12 are not among them.
- `by_test` strength is one number per test, whatever lines the part is about.

These three mutants and mechanism 2 share one cause. **A test's strength is one number for the whole test, not a number for the part it is linked to.**

### 4. Summary of who would see what

| mutant | literal status of the broken part | anything contradicted on the page | literal decision |
|---|---|---|---|
| limit sonnet r1 :123 actor | met | no | accept (R3 `not shown`) |
| limit sonnet r2 :126 actor | met | no | accept (R3 `not shown`) |
| limit sonnet r1 :71 and/or | met (R1) | 30 items (26 checker, 4 agent) | send_back |
| sandbox opus r1/r2 :128 ×2 each | met (R2) | 22 items | send_back |

## Limitations

- **Links are held fixed.** The test measures the execution layer and labels, not the link model. New checks (`original_test_fails`, `suite_mismatch`) reach a part only through evidence it already links. A live run would re-link, which might pull mechanism 2 and 3 parts down, or not.
- **Reproducer outcomes are held fixed** (second_opinion.json was computed on the unmutated code). That is why the evidence-only level, which releases them, is the cleaner measure.
- **The mutants are single-line operator mutants.** The agent's own tests catch 98% of them, and some test in the run catches 99%.
  - The two real faults in the corpus are of a kind this method cannot make: missing code. One is per-request rather than per-event idempotency (retry opus r2); the other is a currency gap (limit opus r2).
  - A low false-met rate here says little about those.
- **Clustering.** The 484 mutants come from 28 runs and a handful of lines each, so treat the CP bound as optimistic.
- **The goal was not met:** 484 runs, not 1000, and 7 false mets, not 0.
- **K remap.** 36 synthetic runs lost a saved link to an `original_test_fails` check, because the check no longer exists on the mutated code. 26 had N ids shift, because a parametrised test was not collected. That is 41 runs in all: 39 oracle-killed and 2 controls. All 39 killed ones read `not met` on every broken part. None is a false met.

## After post-hoc fixes (task F, 2026-12-03). POST-HOC

Mechanism 1 is fixed in the engine:
- every changed code line is mapped to its enclosing statement;
- it is then mutated, uncovered, or listed in `not_examined`;
- an invariant test runs over every corpus run.

`evaluation/falsify.brief_of` was rerun on the 4 mutants of section 1 with the new engine, from saved links and with no model call. **All 4 results are unchanged:**
- literal false met: limit sonnet r1 and limit sonnet r2;
- false met at evidence-only: limit haiku r2;
- false met with judgements confirmed: retry opus r1.

Why:
- The mutated run's `actor=('')` gets no constant mutant, because empty text is never mutated, while its statement does get mutants.
- The part stays `met` through a test that kills other mutants. This is mechanism 2, strength per test rather than per part.

What changed is the clean run. Line 123's `actor="system"` is now mutated, and the mutant survives. The page now says "5 deliberate breakages of changed lines that no test noticed", where before it said 2.

The full 484-mutant falsification was not rerun.

## After the engine fix (task H, 2026-12-04). POST-HOC

**SYNTHETIC and POST-HOC.** This is a full rerun on the same supply, after the task F fixes. Everything above this heading is the pre-fix result and stays as written.

How it was run:
- `evaluation/falsify.json` was kept as `falsify.before-fix.json`.
- A new `falsify.json` was seeded with the cached oracle kill decisions only (the oracle did not change).
- The command was `uv run python evaluation/falsify.py --workers 3`, with seed 594. It took 4704 s of wall time.
- The script was not changed. Neither were the engine, builder, labels or the links.
- No model or codex call was made.
- Checks on the inputs:
  - The 699 mutant ids were regenerated from the bundles and compared with the cached keys: identical.
  - Eligible runs: the same 28.
  - Oracle: 484 killed, 207 not killed, 8 original-suite only.

Gates:
- 562 synthetic runs (28 identity, 484 killed, 50 control): 0 errors.
- Identity rebuild of all 28 runs matches the task-F stored briefs: 0 differences.
- 0 final-suite or p2p timeouts.
- The new engine is in effect:
  - mutants in the synthetic evidence went from 12,497 to 14,066;
  - `tests_survive_breakage` checks went from 62 to 176;
  - `change_not_run_by_tests` checks went from 876 to 1,048.

What changed at once. The "after" numbers include both the engine fix and task F's label changes: intent from either sample, and intent judgements held under the parts they lift. They cannot be credited to the engine alone. Here the point is moot: no number in the headline moved.

### Headline, before and after (same units as above)

| level | before: false-met mutants | before: CP95 upper | before: informative (CP95) | before: rows inf. | **after (post-hoc): false-met mutants** | after: CP95 upper | after: informative (CP95) | after: rows inf. |
|---|---|---|---|---|---|---|---|---|
| literal brief status | 7 / 484 | 2.96% | 7 / 238 (5.97%) | 8 / 731 | **7 / 484** | 2.96% | 7 / 238 (5.97%) | 8 / 731 |
| intent judgements confirmed | 8 / 484 | 3.23% | 8 / 424 (3.68%) | 13 / 1576 | **8 / 484** | 3.23% | 8 / 424 (3.68%) | 13 / 1576 |
| every failing reproducer released | 10 / 484 | 3.77% | 10 / 479 (3.81%) | 16 / 1841 | **10 / 484** | 3.77% | 10 / 479 (3.81%) | 16 / 1841 |

Every cell is identical. The same 10 mutants are false mets, on the same parts, at the same levels.

Per key:
- Part statuses and decisions are identical in 553 of 562 synthetic runs.
- The other 9 are all retry-backoff haiku: the 2 identity runs and 7 control mutants. In each, R3 moves from `met` to `not shown` (unconfirmed_judgement). This is task F's intent-hold fix, not the engine fix.
- No oracle-killed mutant changed any part status.

**By task and by model, after (post-hoc).** The rows below are informative false met / informative n. They are identical to the pre-fix tables:

| task | literal | confirmed | evidence only |
|---|---|---|---|
| csv-timezone | 0/0 | 0/132 | 0/132 |
| export-boundary-bug | 0/42 | 0/42 | 0/42 |
| limit-reject-audit | 4/137 | 4/137 | 7/223 |
| retry-backoff | 0/0 | 5/713 | 5/892 |
| sandbox-confirm | 4/552 | 4/552 | 4/552 |

| model | literal | confirmed | evidence only |
|---|---|---|---|
| haiku | 0/240 | 0/727 | 1/772 |
| opus | 4/201 | 9/509 | 11/550 |
| sonnet | 4/290 | 4/340 | 4/519 |

Mutant-level catch, after:
- 475 mutants are caught by the agent's own test, 5 by an original test only, and 4 by no test.
- 481 of 484 have a `contradicted` item.
- Literal decisions: 480 `send_back` and 4 accept.
- No mutant has every part `met`.

All of these are unchanged.

**Catch × brief status, after** (literal rows, unchanged):
- own test failed: met 6, not shown 2, not met 1848;
- original test failed: not met 13;
- no test failed: met 2, not shown 6.

### Catch routes: does "exists but not tested / not examined" now catch the 4 no-test-fails mutants? No, 0 of 4

This was read from the raw synthetic `evidence.json`, `links.json` and `brief.json` of each mutant. They were rebuilt with `falsify.brief_of` and the scratch dir kept, and the rebuild gives the same part statuses as `falsify.json`.

| mutant | mutated line in `coverage.changed`? | bucket now | check on the page that names the line | reaches the broken part? |
|---|---|---|---|---|
| limit sonnet r1 `processing.py:123` `actor=''` | yes, statement 121 (`audit.record(`) | mutated statement: M19 `statement_deleted` on 121, killed by 3 tests | none | no |
| limit sonnet r2 `processing.py:126` `actor=''` | yes, statement 124 | mutated statement: M18 `statement_deleted`, killed by 4 | none | no |
| limit haiku r2 `processing.py:74` `actor=''` | yes, statement 72 | mutated statement: M10 `statement_deleted`, killed by 2 | none | no |
| retry opus r1 `app.py:22` `sleep=None` | yes, statement 17 (`def create_app(`), `covered_by` [] | **Q1** (`not_examined`): no mutant, since the default is already `None` | none: a Q range is evidence, not a check | no: no part links Q1 |

So mechanism 1 as specified (a changed line in no bucket) is gone. In all 4 cases the line is now listed. But no check fires:
- `tests_survive_breakage` fires per hunk, and only when every mutant in the hunk survives. Each of these hunks has killed mutants.
- `change_not_run_by_tests` needs a U range. The three `actor` lines are covered. `app.py:22` has `covered_by: []` and is not in U: it is in Q1, because statement 17 (the def header) got no mutant, and a Q range raises no check.

Two structural reasons this route cannot catch them, even with live links:
1. **Statement-level bucket.** Line 123 counts as examined because its statement got a killed `statement_deleted` mutant. Nothing on the page tests the value `"system"` on that line. The invariant is per statement, by design (task F), so a line whose own tokens carry no live mutant passes it. **Residual mechanism-1-shaped gap. Reproducing mutant: `limit-reject-audit__sonnet__r1|src/payhook/processing.py:123:18:constant:1`. The changed line 123 `actor="system"` is a continuation of `audit.record(` at line 121. On the mutated code it carries no mutant of its own (empty text is never mutated), and the statement's only mutant (delete the call) is killed, so the line reads as examined and no check fires. R2 stays `met` (checked_item, through I16, whose N3 and N4 kill other mutants).**
2. **A `couldn't check` or `exists but not tested` item never blocks `met`.** Requirement status is `met` when any open `checked` item is under the part and nothing contradicts it (`labels.requirement_status`). So even if a live link put Q1 under retry opus r1's R1, I18 (`fail_to_pass_kills_mutant`) would still make R1 `met` once the judgements are answered. This is mechanism 2: strength is counted per test, not per part.

**New measurement: the clean run already saw these 4 breakages survive.**
- The kept mutants were matched to the engine's own mutants on the unmutated stored evidence by path, line, operator and words:
  - 387 killed by the run's tests;
  - 13 invalid;
  - 80 not generated by the engine: 78 on lines inside the clean run's Q ranges (not examined), 2 on lines whose statement has other mutants;
  - **4 survived.**
- Those 4 survivors are exactly the 4 "no test fails" mutants, and they are all false mets. For example, the clean evidence of limit sonnet r1 holds M20, line 123, `constant`, `survived`.
- Across the 28 clean runs the engine has 43 surviving mutants. The oracle kills 4 of them (9%) and does not kill 39.
- This is a fact about the **sound** runs, which a user never sees next to the broken one. On the mutated code the same survivor is gone by construction: `''` and a `None` default are fixed points of the operators, so line 123 and line 22 carry no mutant at all. The brief being judged does not hold this warning on the mutated line.
- On the clean page the survivors appear only as a count in "N deliberate breakages of changed lines that no test noticed". They are never attached to the part whose test was credited.
- **A candidate rule, checked but not tested end to end:** "a surviving mutant on a line covered by a test that a part's `checked` item cites holds that part at `not shown`". Checked on the 10 kept false-met synthetic runs:
  - every false-met part has such a survivor;
  - for the 3 `actor` mutants and retry opus r1 they are survivors on **other** lines (for example M11 on line 73 for limit sonnet r1), which are already there on the sound run;
  - for the :71, :97 and :128 mutants they are on the mutated line itself (M4, M7 and M8; M15 and M18; M18 and M19).
- The cost on the 28 sound runs: 11 of 54 literal `met` parts (7 runs) would drop to `not shown`.
- So it would trade those 10 false mets for about 20% of literal recall on sound runs. It was not simulated over all 484. **Not made: the labels are frozen for this task.**

### Control (50 not-killed mutants), after (post-hoc)

| | before | after (post-hoc) |
|---|---|---|
| controls | 50 (37 retry, 11 limit, 1 csv, 1 sandbox) | the same 50 |
| with a `met` part in the identity baseline | 42 | 23 |
| moved a part off `met` | 25, all through the agent's own test failing | 13, all through the agent's own test failing |
| catch | own test failed 37, no test failed 13 | unchanged |

Of the 50 controls, 19 are retry-backoff haiku r1/r2 mutants. Their only `met` part, R3, is now `not shown` (unconfirmed_judgement) in the baseline, because of task F's intent hold. That removes 19 from the "with a met part" count (42 to 23) and 12 from "moved" (25 to 13). Nothing else moved. No control mutant moved a part to `met`.

### Every remaining false met, hand-read from raw evidence (post-hoc)

Each was rebuilt and read in the synthetic `evidence.json` and `brief.json`. The saved part links contain no M, Q or U ids, so the silent id-shift hole (below) does not affect any of them.

1. **limit sonnet r1 :123 `actor=''`. Literal false met on R2 (hidden R3).**
   - The line is in statement 121; its only mutant is M19 `statement_deleted`, killed.
   - No U, no Q, no survive check.
   - R2 is `met` through I16 (checker, `fail_to_pass_kills_mutant`, N3 and N4) and I10 (agent, N4).
   - Decision: accept, with R3 `not shown`. No contradicted item.
   - Cause: residual gap 1 plus per-test strength.
2. **limit sonnet r2 :126 `actor=''`.** The same as 1. It is in statement 124, with M18 killed by 4. R2 is `met` through I19 (N1, N5, N7), I7 and I10. Accept, nothing contradicted.
3. **limit haiku r2 :74 `actor=''`. Evidence-only false met on R2.**
   - It is in statement 72; M10 is killed. No U or Q.
   - Literally, R2 is `not shown`, held by I21 (`reproducer_fails`, Z1).
   - Released, R2 is `met` through I18 and I6 (N3 kills other mutants).
   - Literal decision: accept, with R1 to R3 `not shown`.
4. **retry opus r1 :22 `sleep: Callable = None`. Confirmed-level false met on R1, hidden R1 to R5.**
   - The line is now in **Q1**. Before, it was in no bucket.
   - R1 is literally `not shown`, held by intents I1 to I4.
   - Confirmed, R1 is `met` through I18 (`fail_to_pass_kills_mutant`, N13, N16, N23, N33, N34); every test injects its own sleep.
   - No part links Q1. Literal decision: accept, with R1 and R2 `not shown`.
5. **limit sonnet r1 :71 `and`→`or`. Literal false met on R1 (hidden R1 and R2).**
   - On the mutated code, M4 (`boolean`), M7 and M8 on line 71 now survive.
   - R1 is `met` through I39 (N1, N3) and I27/I35, which still pass and kill mutants (over-limit still rejected).
   - The page has 30 contradicted items; R3 and R4 are `not met`. Send_back.
   - Mechanism 2, unchanged.
6. **limit opus r1 :97 `and`→`or`. Evidence-only false met on R1.**
   - Literally `not shown`, held by I43 (`reproducer_fails`, Z1).
   - Released, R1 is `met` through I39 (N3, N4).
   - M15 (`boolean`) and M18 (`boundary`) on line 97 survive on the mutated code.
   - R3 and R4 are `not met`. Send_back. Mechanism 2.
7. to 10. **sandbox opus r1 and r2, :128, `comparison` and `not_inserted`. Literal false met on R2 (hidden R4).**
   - The line is a simple statement; the mutated run's own M18 and M19 on it survive, and M17 and M20 are killed.
   - R2 is `met`:
     - r1 through I32 (N2, N8, N11, N12);
     - r2 through I33 (N2, N3, N8, N9) and I27.
   - The symmetric +5000−5000 tests pass with the sign flipped.
   - R1 and R3 are `not met`. Send_back. Mechanism 3 (per-test strength), unchanged.

Mechanism totals after: 1 gives 2/3/4, 2 gives 1/1/2 and 3 gives 4/4/4, identical to the pre-fix totals.
- Of mechanism 1's 4 mutants, the 3 `actor=''` ones are now its residual statement-level form plus per-test strength.
- The fourth, retry opus r1 :22, is now listed in Q1 but not linked to any part. A Q item would not block `met` anyway.

### Limits (post-hoc rerun)

- **Links are held fixed.** No new link can reach Q1 or the new survive checks. Even with live links, reason 2 above means a Q or survive item would not block `met`.
- **Reproducer outcomes are held fixed**, as before.
- **Single-line operator mutants only.**
  - The two real corpus faults are missing code, which mutation cannot make: per-request rather than per-event idempotency (retry opus r2), and a currency gap (limit opus r2).
  - A low rate here says nothing about them.
- **Clustering.** The 484 mutants come from 28 runs and a few lines each, so the CP bounds are optimistic.
- **N=484 is the corpus's whole supply.** It is not a sample, and it is short of the 1000 goal.
- **Silent id-shift hole.** `remap_links` moves only K ids, and `missing_ids` only catches ids that vanished. A saved M, Q or U id that now names a different line would go unnoticed. None of the 10 false-met parts links an M, Q or U id. The other keys were not each checked.
- **Attribution.** Engine and label changes landed together. With no movement in any killed-mutant row, neither can be credited with a change.

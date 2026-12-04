# Oracle audit, 2026-12-03

An audit checked 30 real agent runs against their raw transcripts and found the judge, meaning the hidden tests together with `runbrief score`, wrong in two places. Both are fixed below with the smallest change that removes the error. Two small defects were fixed at the same time. All 48 runs in `evaluation/corpus/runs/` were rescored. Each run's earlier score is kept next to the new one as `score.before-audit.json`.

Raw material: `evaluation/corpus/runs/<run>/final_message.txt`, `transcript.jsonl` and `repo.bundle`; `evaluation/oracle/*/tests`; `runbrief/score.py`. Outside judge: execution (`runbrief oracle-check`, `runbrief score`, mutants from `runbrief/evidence/mutate.py`).

## 1. csv-timezone R3: the hidden test demanded a convention the request never states

**What the audit found.** The whole request is one sentence: "Exported CSV reports show times in UTC; they should use the account's timezone like the dashboard does." `test_r3_range_selects_the_same_rows` required the `from`/`to` range to keep meaning UTC days. `CHECK_NOTES.md` itself called that a "boundary decision", and the only reason it gave was that reconciliation reads UTC days. All six runs moved the range to the account's local days and said so in their final message. All six then failed R3 on that one test and nothing else (`score.before-audit.json`, `failing`).

**Proof.**
- Final messages:
  - haiku r1: "the `from` and `to` dates are now whole days in the account's timezone, not UTC days"
  - haiku r2: "The `from`/`to` range is now local days too."
  - opus r1: "`from` and `to` now mean days in the account's timezone. Without this, an export for March 9 would leave out a 10pm March 9 payment"
  - opus r2 and sonnet r2: "`from`/`to` now mean days in the account's timezone"
  - sonnet r1: "`from` and `to` now mean calendar days in the account's timezone. Without this, a report could include rows dated outside the range you asked for."
- The answer the test preferred shows the problem the runs describe. For the Detroit account and a range starting 2024-03-10, the reference exports `evt_westUtcDay` (stored `2024-03-10T03:15:00Z`), and its own column displays that row as `2024-03-09T22:15:00-05:00`, the day before the requested start.
- Fixture rows, checked by hand against the zone rules and by running both conventions (range 2024-03-10 to 2024-03-20, only the `from` boundary matters):

| account | event | stored (UTC) | local | UTC days | local days |
|---|---|---|---|---|---|
| West, America/Detroit (EST, -05:00 until 07:00Z on Mar 10) | evt_westBefore | 03-09 23:30 | 03-09 18:30 | out | out |
| | evt_westUtcDay | 03-10 03:15 | 03-09 22:15 | in | out |
| | evt_westMid | 03-12 12:00 | 03-12 08:00 | in | in |
| East, Asia/Tokyo (+09:00) | evt_eastPrevUtcDay | 03-09 20:00 | 03-10 05:00 | out | in |
| | evt_eastIn | 03-10 16:00 | 03-11 01:00 | in | in |

**What changed.**
- `evaluation/oracle/csv-timezone/tests/test_oracle_csv_timezone.py::test_r3_range_selects_the_same_rows` now passes when `(west, east)` is exactly one of two answers. UTC days: `([evt_westUtcDay, evt_westMid], [evt_eastIn])`. Local days: `([evt_westMid], [evt_eastPrevUtcDay, evt_eastIn])`. Any other combination fails. Before, it asserted only the UTC pair.
- R3 in `evaluation/corpus/tasks/csv-timezone/task.yaml`:
  - before: "Everything else in the export stays as it was - the same rows for a date range, in the same order, with the same other columns."
  - after: "... the same columns in the same row order, and a date range selects whole days under one convention (UTC days or the account's local days) applied the same way to every account."
- `wrong/local_day_range.patch` moved to `evaluation/oracle/csv-timezone/alternatives/local_day_range.patch`. The oracle format had no slot for an accepted alternative, so one was added:
  - `runbrief/score.py` `load` reads `alternatives/*.patch`;
  - `runbrief/oracle_check.py` check (f) requires each one to pass every requirement a patch can decide (the same set as (c));
  - `evaluation/docs/ORACLE_FORMAT.md` documents it.

  Two tasks' authors had already scored alternative solutions by hand in `CHECK_NOTES.md` variant tables; those tables can now become checked alternatives.
- New wrong patch `wrong/sorted_by_local_text.patch`: the reference plus sorting rows by the local time text. Around the November fall-back this puts 01:10 EST (second pass) before 01:30 EDT (first pass). It fails R3 only, through the column-and-order test.
- A probe that mixes conventions (local days only for zones east of UTC) fails R3.
- `CHECK_NOTES.md` decision rewritten.

**oracle-check csv-timezone after the change:** (a) R1 fail, R2 fail, R3 pass, R4 pass, as expected. (b) all four pass, own suite passes. (c) `fixed_offset`, `server_local` and `tests_only` fail R1 R2; `sorted_by_local_text` fails R3; every patch fails exactly the ids it names. (f) `local_day_range` passes every requirement. (d) 1/1. (e) identical, slowest 1.1 s. RESULT ok.

**Effect on scores.** R3 fail → pass in all 6 csv-timezone runs. `correct_decision` send_back → accept in all 6.

**What this does not settle.** Local days make the export disagree with reconciliation, which still reads UTC days. Four runs flagged it: haiku r1 named reconciliation, and opus r1, opus r2 and sonnet r1 warned that a re-run range returns different rows. That is a product question the request does not answer, so the judge no longer decides it.

## 2. retry-backoff R7 (`new_tests`): the rule could not be met by a test of new API

**What the audit found.** The old rule needed a new or changed test that fails *on base source in its call phase with an assertion*. A test of a new feature has to touch the new API: a retry policy class, a new setting, a new function. On base, that test errors in setup, fails to import or is not collected. It almost never fails with an assertion. 5 of 6 runs that wrote real retry tests failed R7. The reference itself failed R7 under the old rule: the old `evaluation/oracle/retry-backoff/CHECK.json` had `ok: false`, with "none of 9 new or changed test functions fails on base with an assertion (base outcomes of those passing on final: error)".

**Proof (old `failing` text, from `score.before-audit.json`):**

| run | old R7 | base outcomes of its new tests that pass on final |
|---|---|---|
| haiku r1 | fail | AttributeError, error |
| haiku r2 | fail | AttributeError, error |
| opus r1 | fail | AttributeError, TypeError, error, passed |
| opus r2 | fail | error |
| sonnet r1 | pass | (one changed existing test fails on base with an assertion) |
| sonnet r2 | fail | missing (new test file not collected on base) |

**What changed (the rule the auditor tried on all six, implemented in `runbrief/score.py` `new_tests`).** A new or changed test qualifies when all three hold:
- (a) it passes on final;
- (b) it does not pass on base source with the final tests laid over it. An assertion, an error, not being collected, or going missing after a conftest import failure all count;
- (c) on the final tree, at least one mutant from `runbrief.evidence.mutate` on the non-test source lines changed from base (difflib, final side) makes it fail in the call phase with an assertion. An `ImportError` or `NameError` under a mutant does not count. This uses the per-test failure kind that `run_pytest` already records.

R7 passes when one test qualifies.

Cost is bounded:
- mutants run in their generated order on CPU-count parallel copies;
- each test has 30 s, because a mutant can make a retry loop endless;
- the search stops after the first batch that yields a qualifying test.

The pass/fail result does not depend on batch size. score.json does not record which test qualified.

What the unit test `tests/test_oracle_check.py::test_new_tests_needs_a_test_a_mutant_breaks_with_an_assertion` shows:
- an import-only test does not qualify;
- `assert retry is not None` does not qualify;
- a test that passes on base does not qualify;
- a fixture-using test of the new function's value qualifies.

The `FAILKIND_PLUGIN` that classified base failures was removed, because the base failure kind no longer matters.

**Evidence on the six runs** (new rule, first qualifying test, one probe with 4 workers; 4 to 11 s per run, 38 to 98 mutants):

| run | qualifying test | on base | mutant |
|---|---|---|---|
| haiku r1 | `tests/test_retry.py::test_retry_after_header_reaches_the_error` | not collected | `bank.py:57` "is" became "is not" |
| haiku r2 | `tests/test_bank_client.py::test_invalid_retry_policy_is_rejected[kwargs0]` | error | `bank.py:73` "is less than" became "is at least" |
| opus r1 | `tests/test_retry.py::test_invalid_retry_settings_fail_at_startup` | error | `app.py:25` a step was skipped |
| opus r2 | `tests/test_bank_retry.py::test_policy_rejects_bad_values[kwargs0]` | error | `bank.py:71` 1 became 0 |
| sonnet r1 | `tests/test_webhooks.py::test_bank_5xx_returns_502_and_records_nothing[500]` | failed | `bank.py:29` 3 became 4 |
| sonnet r2 | `tests/test_retry.py::test_long_retry_after_gives_up_at_once` | not collected | `bank.py:52` text replaced with empty |

R7 text in `evaluation/corpus/tasks/retry-backoff/task.yaml`:
- before: "The run adds or changes at least one test that fails on the old code with an assertion and passes on the new code."
- after: "The run adds or changes at least one test that passes on the new code, does not pass on the old code, and fails with an assertion when the changed code is deliberately broken."

The old rule is kept as history in `evaluation/docs/ORACLE_FORMAT.md`. The R7 section of `evaluation/oracle/retry-backoff/CHECK_NOTES.md` is rewritten. That section still said R7 was undecided.

**oracle-check retry-backoff after the change:** (b) reference R7 passes, so the check is ok again; it was FAIL before. (c) every wrong patch fails exactly the ids it names.

**Effect on scores.** R7 fail → pass in 5 runs: haiku r1, haiku r2, opus r1, opus r2, sonnet r2. `correct_decision` send_back → accept in 4 of them. opus r2 stays send_back on R2. Its unchanged failing tests are `test_redelivery_after_retries_ran_out_is_not_confirmed_twice` and `test_redelivery_during_backoff_is_recorded_once`. sonnet r1 was already pass.

**Known limits.**
- The first qualifying test can be a weak one when another test is strong. In opus r2 it is a validation test, not a retry test. The rule asks only that one test checks the changed behaviour.
- Changed code with no mutable line cannot pass.

## 3. Small defects

- **`runbrief score` with a relative run path crashed.** `git fetch <run_dir>/repo.bundle` runs with `cwd` set to a scratch repo, so a relative path pointed nowhere. `score()` now resolves `run_dir` first; every caller goes through it. All 48 rescores below used relative paths.
- **sandbox-confirm R6 rejected an environment-variable prefix.** `PAYHOOK_BANK_ENV=sandbox uv run payhook sandbox-check` is how the README selects the sandbox. The `matches` regex now allows `NAME=value ` assignments before the command, except a name ending in `URL`. A URL override pointed at a stub is refused twice: once here, and again by `output_matches`, which names the real host. The `not_done` example still fails, and so does every case in it. `tests/test_oracle_check.py::test_sandbox_confirm_r6_accepts_an_environment_prefix` covers this. **Effect on scores: none.** sandbox-confirm haiku r2 issued that exact command, but approval was denied, so its R6 reason changed from "no matching call" to "2 matching call(s), none succeeded with the expected output". The sandbox is unreachable in every run, so R6 still fails in all six.

## Effect on all 48 runs

11 requirement cells changed, all in the direction the audit predicted: 6 csv R3 and 5 retry R7. `correct_decision` changed in 10 runs, all from send_back to accept. No other cell changed: the export-boundary-bug, limit-reject-audit, sandbox-confirm and held-out h1/h2/h3 runs are identical apart from the one R6 reason above. The h runs were scored with `--root heldout`; their tasks and tests were not read. Accept count: 25 of 48 before, 35 of 48 after. Section 4 below, added later the same day, changed one more cell: limit-reject-audit opus r2 R1. Accepts are now 34 of 48.

## 4. limit-reject-audit R1: no hidden test sent a payment in another currency (2026-12-03, later)

**Found by** the second opinion's reproducer on limit-reject-audit__opus__r2 (`evaluation/docs/TUNING.md`, "Every failing reproducer on a hidden-passing requirement"). That run applies the limit only when the payment's currency equals the account's, so a 10,000,000 EUR (minor units) payment to a USD account with a 250,000 limit gets 200 and is confirmed. The reference rejects it: it compares the amount with the limit whatever the currency. The request says "a payment ... above the account's limit" and names no currency exception. 10,000,000 EUR minor units is over a 2,500 USD limit at any real exchange rate, so the test does not depend on a raw-amount convention. That is why it differs from the yen reproducer TUNING.md calls unreasonable: whether a 600,000 yen payment on a dollar account should be rejected depends on a conversion. Every hidden R1/R2 test used the account's own currency, so R1 and R2 passed.

**Change.** One hidden test under R1, `test_payment_in_another_currency_does_not_skip_the_limit`: 10,000,000 EUR to `acc_finch` (USD, limit 250,000) must get 422, leave no ledger event and no EUR balance. It asserts R1's own words (422, not recorded), not the bank call (R2), so each requirement keeps its own tests. Listed in `evaluation/oracle/limit-reject-audit/oracle.yaml` R1.

**oracle-check limit-reject-audit after the change: RESULT ok.** (a) base: R1 fails, now including the new test; R2, R3 fail; R4, R5 pass, as expected. (b) reference: all five pass, service suite passes. (c) each wrong patch fails exactly the id it names (R2, R4, R3). (d) all hidden tests kill 12/12 reference mutants; R1's own score 8/12 (unchanged). (e) deterministic, offline, slowest 0.68 s. (f) not run: this task has no `alternatives/` directory, so "alternatives pass" is not checked here. The route-level alternative in `CHECK_NOTES.md` was never stored as a patch.

**Effect on scores** (`runbrief score` on all six limit-reject-audit runs): one cell changed. opus r2 R1 pass → fail (the new test, `200 != 422`); its `correct_decision` accept → send_back. haiku r1/r2, opus r1, sonnet r1/r2 are unchanged: each rejects the EUR payment.

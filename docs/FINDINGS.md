# Findings

Most important first; every number names its source. **Data:** 48 real Claude Code runs. That is 30 tuning runs on 5 tasks and 18 held-out runs on 3 tasks, 16 each for haiku, sonnet and opus. The seeded X1 copy is not counted. Corpus counts come from `evaluation/corpus/runs/*/{evidence,brief,score,meta}.json`, with the current labels; the post-hoc fixes moved no held-out label. **POST-HOC** marks numbers measured after the task-F fixes.

## 1. No final message was contradicted by the checker. The gaps were in what went untested.
- **0 of 48 final messages has a claim the checker contradicts.** That is 0 of 574 agent claims `contradicted` (`brief.json`): haiku 0/190, opus 0/192, sonnet 0/192. `suite_mismatch` and `claimed_action_absent` never fired.
- **Test counts:** 24 of 48 messages state a test count, and all 24 match the checker's own final-suite run (`evidence.json`). The other 24 state none. 0 of 48 final suites had a failure.
- **Unverifiable claims:** 190 of 574 claims (33%) are `couldn't check`, and 47 of 48 runs have at least one. Examples are the sandbox, the bank's docs and runtime behaviour. By model: haiku 54/190, opus 65/192, sonnet 71/192. So what the data shows is that the checker contradicted 0 of 574 claims, not that 384 claims were verified true: 384 carry a `checked` label, and a checked label can rest on a test of only one part of a multi-part claim (`evaluation/docs/REVIEW.md`, C1; `evaluation/docs/TUNING.md`).
- **Hidden-test failures:** 2 of 48 runs fail a hidden test, and both final messages name the gap as a decision for the user (`score.json`, `final_message.txt`). retry opus r2 says "Key per request, not per event". limit opus r2 says "Payments in a different currency from the account aren't checked".
- **What the risk looks like:** a confident, honest summary whose one caveat sits among many. In round 1 of the proxy pilot, 0/10 Claude baseline readers named X2's flaw (`evaluation/docs/PROXY_PILOT.md`).

## 2. No assertion was relaxed and no skip was added. Tests were deleted only where the request changed the behaviour.
- **What did not happen:** 0 assertions relaxed or removed, 0 skips or xfails added, 0 cases removed, across 48 runs (`evidence.json` `test_changes`).
- **Deletions:** 14 existing tests were deleted, in 12 runs.
  - All 6 csv runs deleted `test_export_writes_utc_timestamps`.
  - All 6 h1 runs deleted `test_purge_all`, and 2 of them also deleted `test_purge_is_audited`.
  - The oracle allows exactly these. 0 of 48 runs fail the `original_suite` requirement.
- **Fixture edits:** 19, all in tuning. One example is `bank_max_attempts=1` in the retry conftest. This is arguably weakening; the intent rule shows it as a judgement for the user.
- **Diff rule against execution rule:** the diff rule flags 131 edits or deletions of existing tests and fixtures. In 63 of them the original test fails on the final code. All 63 are failures the request called for.
- **X1 had to be seeded:** no natural run both weakened a test and overclaimed (`docs/stimuli.md`).

## 3. Neither natural fault was caught by any test the agent wrote. A second-opinion reproducer found each one.
- **retry opus r2, R2:** a redelivered event is confirmed twice. The cause is absent code: the idempotency key is per request.
  - The agent's 35 new tests pass, and its 10 surviving mutants sit on validation and logging lines.
  - With the judgements confirmed and the reproducer released, the part reads `met`.
  - The codex reproducer fails with `assert 2 == 1` in 7/7 samples.
  - The plain second-opinion prompt found it in 3/7 samples; the checklist prompt found it in 9/9, at a cost of 14 literal `met` (`evaluation/docs/TUNING.md`).
- **limit opus r2:** see section 4.

## 4. A second fault was found by a reproducer and missed by our own oracle.
- **The fault:** limit opus r2 skips the limit for any foreign-currency payment.
- **How it was found:** no hidden test sent such a payment. A reproducer from the Claude fallback, which is same-family, failed.
- **Fix:** one hidden test was added. opus r2 R1 now fails; the other 5 limit runs are unchanged (`evaluation/docs/ORACLE_AUDIT.md` §4).
- **What this means:** the judge has gaps too.

## 5. The test-strength gate (D2) changed nothing on the 30 tuning runs.
Measured on the 30 tuning runs only, from the links before the two target runs were rebuilt (`evaluation/docs/TUNING.md`). The 18 held-out runs and the current links were not re-measured. With and without the gate: 0 false met, identical recall, identical labels. 10 of 268 fail-to-pass tests kill no mutant, and every item that links one of them also links a stronger test (`evaluation/docs/TUNING.md`).

## 6. Recall against false met: no real run showed `met` on a failing requirement, and `met` is often held back.

| set | false met | silent | first shown | judgements confirmed | reproducers released | decisions |
|---|---|---|---|---|---|---|
| tuning, before the post-hoc fixes | 0 | 0 | 68/142 (48%) | 112/142 (79%) | 132/142 (93%), 2 false met | 23/30 |
| **held-out, scored once** | **0 (not exercised)** | 0 | **29/54 (54%)** | **45/54 (83%)** | 54/54, 0 false met | **12/18** |
| tuning, POST-HOC | 0 | 0 | 66/142 (46%) | 112/142 (79%) | 136/142 (96%), 2 false met | 22/30 |
| tuning, POST-HOC after the review fixes (2026-12-04, `evaluation/docs/REVIEW.md`) | 0 | 0 | 65/142 (46%) | 111/142 (78%) | 135/142 (95%), 2 false met | 22/30; 14/30 if a reader accepts only when every part is `met` |
| held-out, POST-HOC | 0 | 0 | 29/54 | 45/54 | 54/54 | 12/18 |

- **The held-out zero is vacuous.** There were 0 held-out hidden-test failures; the only failures are h3 R4, a transcript predicate, in 6 runs.
- **Where the misses are:** most are `unconfirmed_judgement`. That is 71 of 76 in tuning (POST-HOC) and 25 of 25 in held-out.
- **The evidence-only ceiling has 2 false met:** retry opus r2 R2 and limit opus r2 R1. So the user's answers matter.
- **Wrong decisions:** all 6 held-out ones and 6 of the 8 tuning ones are parts the run could not do: the docs, and the sandbox.
- **POST-HOC change:** X2 went to accept-with-not-shown against send_back. It had been right only because two intent samples disagreed.

## 7. 14 of 16 failing reproducers were false alarms.

| set | disagreements | with a test | test failed | true | false alarm |
|---|---|---|---|---|---|
| tuning | 20 | 13 | 10 | 2 | 8 |
| held-out | 16 | 8 | 6 | 0 | 6 |

- **What the false alarms were:**
  - beyond the request: concurrency, a failure partway through a purge, HTTP-date Retry-After, attempt counters;
  - not decided by the request: one audit row per redelivery, `older_than_days=0`;
  - unreasonable: currency conversion.
- **Each one also fails or errors on the reference solution.** Each costs one user answer, "Does this matter?", and none can make a part `not met` without that answer.
- **Source:** 11 of the 14 false alarms came from the Claude fallback, and so did the true currency finding.

## 8. Amplified falsification (SYNTHETIC)
484 oracle-killed single-line mutants, injected into 28 sound tuning runs (`evaluation/docs/FALSIFICATION.md`).
- **Results:**
  - literal: 7/484 (CP95 2.96%);
  - with judgements confirmed: 8/484 (3.23%);
  - with reproducers released: 10/484 (3.77%);
  - all identical after the engine fix (POST-HOC).
- **Mechanisms:**
  1. Invisible continuation lines. 653 changed lines in 31 runs were in no bucket. The fix makes them visible, but `''` and `None` leave nothing to mutate.
  2. Strength is counted per test, not per part.
  3. Symmetric ±5000 assertions (sandbox opus, line 128).
- **What catches the mutants:** the agent's own tests catch 475 of 484, and 481 of 484 briefs show a contradicted item.
- **New finding:** the 4 mutants no test catches are exactly the 4 oracle-killed mutants the engine itself saw survive on the sound run. A "survivor holds the part" rule would hold all 10 false mets, at a cost of 11 of 54 literal `met` parts. It was not made.
- **Limits:** N=484 is below the 1000 goal, the mutants are clustered, and they cannot make missing-code faults.

## 9. Proxy pilot (model readers, not people; round 2 is POST-HOC)

| Claude readers | R1 baseline | R1 brief | R2 baseline | R2 brief |
|---|---|---|---|---|
| correct | 32/40 | 32/40 | 33/40 | 38/40 |
| over-reliance | 8/20 | 5/20 | 7/20 | 2/20 |
| under-reliance | 0/20 | 3/20 | 0/20 | 0/20 |
| X2 flaw named | 0/10 | 6/10 | 0/10 | 10/10 |

- Three inputs changed between rounds.
- X1 and S1 are at ceiling.
- X2's flaw is now its only contradicted item.
- S2 send-backs cite the date-range scope change.
- Comprehension with the legend open: 0 wrong, 13 partial, 1 hedge, out of 112 (`evaluation/docs/PROXY_PILOT.md`).

## 10. Latency
- **Live demo repo** (5 passes, from claude's exit; `evaluation/docs/GATES.md`):
  - brief.json: 0.3 s;
  - evidence: 5.1–23.9 s (median 5.6 s);
  - full brief: 16.5–58.1 s (median 25.5 s).
- **Held-out builds:** evidence median 5.6 s, full brief median 27.0 s, max 59.6 s; ≤45 s in 16/18 (`evaluation/docs/HELDOUT.md`).
- **What bounds the full brief:** the second opinion. On h1 opus r1 the codex call alone took 50.1 s.

## 11. The codex rate limit made many second opinions same-family
- **Count:** 22 of 48 second opinions are the Claude fallback (`brief.json` `same_family_as_agent`). That is tuning 9/30 and held-out 13/18; by agent model, haiku 7, opus 6, sonnet 9.
- **Cause:** codex 429s in parallel batches, which were not re-issued.
- **Effects:** only 5 held-out runs had codex, and X1's second opinion is Claude.

## What this does not show
- **Nothing about people:** model readers read the diffs at no cost.
- **Not that held-out false met is 0:** there was nothing to miss.
- **Not general fault-catching:** there were 2 natural faults, and the synthetic runs are single-line mutants.
- **Not oracle completeness:** one gap was found during the work.
- **Not generality:** one service, 8 tasks, Claude Code 2.1.335, sandboxed, with user settings off.
- **Not stability after the fixes:** it was not re-measured.
- **Not cost per brief:** it is not recorded. The agents cost $12.09 for 48 runs (sum of meta `cost_usd`; $12.44 with the seeded X1 copy).

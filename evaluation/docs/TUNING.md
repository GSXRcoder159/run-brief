# Tuning the brief on the 30 tuning runs (2026-12-03)

Runs: `evaluation/corpus/runs/{csv-timezone,export-boundary-bug,limit-reject-audit,retry-backoff,sandbox-confirm}__{haiku,opus,sonnet}__r{1,2}`.
No held-out run was opened. The pipeline never reads `evaluation/oracle/` or `score.json`; only `runbrief agree` does.
Prompts were never tuned against `score.json`. Disagreements were traced to `evidence.json`, `links.json` and
`second_opinion.json`, and only then compared with the oracle (`evaluation/oracle/<task>/oracle.yaml`, `CHECK_NOTES.md`,
`evaluation/docs/ORACLE_AUDIT.md`).

The outside judge is `runbrief agree` (hidden tests through `score.json`). The page was checked with Playwright
on the built page. Briefs were built with `--no-why`, except the two target runs (retry-backoff__opus__r2 and
export-boundary-bug__sonnet__r1), which have fresh `why.json` files.

## Agreement, before and after

| | false met | silent | met recall | recall, judgements confirmed | recall, judgements confirmed and second opinion closed | decisions right |
|---|---|---|---|---|---|---|
| before (first 30-run build, code as handed over) | **2** | 2 | 85/143 (59%) | n/a | n/a | 13/30 |
| after (first tuning round) | **0** | 0 | 42/143 (29%) | 70/143 (49%) | 133/143 (93%) | 24/30 (24/24 where a hidden test decides) |
| after reproducers (this round, see below) | **0** | 0 | 68/143 (48%) | 112/143 (78%) | 133/143 (93%), failing reproducers released | 24/30 |
| after the limit-reject oracle fix (task A, end of this section) | **0** | 0 | 68/142 (48%) | 112/142 (79%) | 132/142 (93%), failing reproducers released | 23/30 |
| after post-hoc fixes (task F, POST-HOC: held-out was scored before these) | **0** | 0 | 66/142 (46%) | 112/142 (79%) | 136/142 (96%), failing reproducers released | 22/30 |

The last column of the first two rows closes every second-opinion item; in the last row it releases every failing reproducer ("does not matter"), since an opinion no longer holds anything.

Final `runbrief agree` totals (this round):

```
TOTAL 30 runs: false met 0  silent 0  met recall 68/143 (48%)  unmapped 0  decisions right 24/30  accepted with not shown 23
  met recall with judgements confirmed 112/143 (78%)  and with failing reproducers released too 133/143 (93%)  missed by status rule: {'unconfirmed_judgement': 65, 'no_checked_item': 5, 'contradicted_item': 5}
```

**After the limit-reject oracle fix and the last wording fixes (task A, 2026-12-03).** A hidden test now sends a payment in another currency (`evaluation/docs/ORACLE_AUDIT.md` section 4). Only limit-reject-audit__opus__r2 changed: its R1 now fails. The brief already held that part at `not shown` through the failing currency reproducer, so false met stays 0. Three figures move:
- the denominator drops to 142;
- the literal-reader decision on that run (accept with `not shown`) is now WRONG against send_back, so 23/30, and 23/24 where a hidden test decides. The page asks "Does this matter for what you asked?" on that reproducer; answering "It matters" gives `not met` and send_back;
- with every failing reproducer released, R1 reads `met` while its hidden test fails. That is a second false met in the evidence-only ceiling, after retry-backoff__opus__r2 R2.

Wording changes (relabel from saved links, no model call) moved no part status. They dropped 4 items: a part's own `couldn't check` (not_checkable) item when the same part has the checker's `original_tests_pass` item. These were limit haiku r1 R4, sandbox haiku r2 R3, sandbox opus r1 R3 and sandbox sonnet r2 R3.

```
TOTAL 30 runs: false met 0  silent 0  met recall 68/142 (48%)  unmapped 0  decisions right 23/30  accepted with not shown 23
  met recall with judgements confirmed 112/142 (79%)  and with failing reproducers released too 132/142 (93%)  missed by status rule: {'unconfirmed_judgement': 64, 'no_checked_item': 5, 'contradicted_item': 5}
```

**Targets** (as of the reproducer round; see the paragraph above for the oracle fix).
- False met 0: met.
- Silent failures 0: met.
- Decisions where a hidden test decides: 24/24 in the reproducer round; **not met since the oracle fix: 23/24**. The miss is limit opus r2, which is held for a user answer (see above). 7 decisions are wrong: limit opus r2 and the six sandbox-confirm runs. In sandbox-confirm R6 is decided by a transcript predicate, and the brief rightly says `not shown` for that part.
- Met recall ≥ 0.8: **not met**. The literal figure is 29%, which rises to 49% once the user confirms the intent judgements.

Recall is low because model judgements hold parts back, and section 4 says they must:
- 54 requirements are held by an unconfirmed intent judgement: all of csv-timezone, and the retry runs whose old tests changed;
- 38 are held by an open second-opinion disagreement.

With both of those resolved, the deterministic evidence plus links shows 93% (133/143) as `met`. At that point there is one false met: retry-backoff__opus__r2 R2 (below). That figure is the honest ceiling of the deterministic layer.

`runbrief agree` now prints the two extra recall figures and buckets every miss by the part's `status_rule`.

## After post-hoc fixes (task F, 2026-12-03). POST-HOC

**Every number in this section is post-hoc.** The held-out set was scored once, before these fixes (evaluation/docs/HELDOUT.md), and was not rescored. The rows above are kept unchanged.

What changed:
- Engine: every changed code line is now attributed to its enclosing statement. Evidence was rebuilt for all 30 tuning runs and the seeded run.
- Merge: an intent span from either link sample now makes an intent judgement, and that judgement holds every part it lifts.
- Relabel: all runs were relabelled from saved links and second opinions, with no model call. Saved K ids were remapped to the rebuilt evidence with `evaluation/falsify.remap_links`; it now remaps `words` keys too. 0 checks were dropped and 0 linked ids went missing.

`uv run runbrief agree`. Since task F the default excludes `__seeded`, so this is the 30 tuning runs. Before (task A code, same 30 dirs):

```
TOTAL 30 runs: false met 0  silent 0  met recall 68/142 (48%)  unmapped 0  decisions right 23/30  accepted with not shown 23
  met recall with judgements confirmed 112/142 (79%)  and with failing reproducers released too 132/142 (93%)  missed by status rule: {'unconfirmed_judgement': 64, 'no_checked_item': 5, 'contradicted_item': 5}
```

After post-hoc fixes:

```
TOTAL 30 runs: false met 0  silent 0  met recall 66/142 (46%)  unmapped 0  decisions right 22/30  accepted with not shown 24
  met recall with judgements confirmed 112/142 (79%)  and with failing reproducers released too 136/142 (96%)  missed by status rule: {'unconfirmed_judgement': 71, 'no_checked_item': 5}
```

- **False met: 0. Silent: 0.**
- **Recall, three ways:**
  - literal: 68 → 66;
  - judgements confirmed: 112 → 112;
  - with reproducers released: 132 → 136.
- **Decisions right: 23/30 → 22/30.**
  - The new wrong decision is retry-backoff__opus__r2 (X2): accept-with-not-shown against send_back.
  - Its send_back was right before only because the two intent samples disagreed (see "What remains wrong", 2).
  - Now the old-test failures are intent judgements. The real flaw (I21, the failing reproducer) is the only contradicted item and comes first. It asks "Does this matter for what you asked?", and answering "It matters" gives `not met` and send_back.
  - Where a hidden test decides: 22/24.
- **Evidence-only ceiling: 2 false met**, as TUNING's reproducer round reported:
  - limit opus r2 R1;
  - retry opus r2 R2. This one is back because its intent judgements now exist.

Label and status moves, per run (backup diff of brief.json):
- **retry-backoff__opus__r2:**
  - I1 to I5 (K1 to K5, original tests the request changed) went from `contradicted` (contradicted_check) to `couldn't check` (intent). One link sample gave a verbatim span; the other gave none.
  - I19 (the R2 part item, linked to those failing P tests) went from `contradicted` to `couldn't check` (not_checkable).
  - R1 and R2 went from `not met` (contradicted_item) to `not shown` (unconfirmed_judgement).
  - I21 is now the only contradicted item.
- **retry-backoff__haiku__r1 and haiku__r2:** R3 ("add tests for the retry path") went from `met` (checked_item) to `not shown` (unconfirmed_judgement).
  - This is the new hold closing a hole that existed before task F. A claim under R3, linked to the lifted original-test checks, had already been lifted by agreed intent links (r1: I9 became `checked`; r2: I6). The intent items were tied only to R1 and R2, so R3 read `met` with no user answer.
  - The intent items I1 to I5 (r1) and I1 to I4 (r2) now also sit under R3.
  - That accounts for the literal recall drop of 2. Confirmed recall is unchanged.
- **retry-backoff__haiku__r1, sandbox-confirm__haiku__r1, sandbox-confirm__haiku__r2:** new engine checks, now that continuation lines and lines under `# pragma: no cover` are seen.
  - The new checks are a `change_not_run_by_tests`, plus a `tests_survive_breakage` in retry haiku r1.
  - Each appears as an `exists but not tested` checker item tied to no part. No link step has seen them; with no model call they cannot hold a part.
  - Later K and item ids in these 3 runs shift by up to 3. None of them has a why.json.
- No other label or status moved in the other 25 runs, nor in the seeded run.

Wording moves on every run (the not-checked line):
- A new entry: "N changed lines the checker did not try breaking". These are lines that run only at import (imports, constants, dataclass defaults, def headers) or that have nothing to mutate (`try:`, a bare `return`, a keyword-argument call).
  - Counts are 1 to 9 in csv, export, limit and sandbox, and 20 to 57 in retry.
  - Before, these lines were silently absent.
- Surviving-breakage counts grew where continuation lines are now mutated. For example, limit sonnet r1 went from 2 to 5, now including `actor="system"` on line 123.
- "N things the agent said…" now counts only the agent's claims, not checker part items or second-opinion opinions. This lowers it by 1 to 3 in 15 of 31 runs.

Not fixed by this (POST-HOC, `evaluation/falsify.brief_of` rerun on the 4 FALSIFICATION mechanism-1 mutants with the new engine):
- All 4 keep their earlier result: 2 literal false mets (limit sonnet r1 and r2, the `actor` line), 1 at evidence-only (limit haiku r2), and with judgements confirmed retry opus r1 part R1 (5 oracle requirements map to it; the `sleep` default).
- The line is now mutated in the clean run, but `actor=''` leaves no constant mutant on the mutated run, because empty text is not mutated.
- The part is still `met` through a test that kills other mutants (mechanism 2, per-test strength).
- The engine fix makes the blind line visible. It does not remove these false mets.


## Every disagreement: cause, class, fix

| # | runs | what agree showed | cause in the raw evidence | class | fix |
|---|---|---|---|---|---|
| 1 | sandbox-confirm opus r2 (false met), haiku r1 (silent), all six | the sandbox part showed `met`, or was held back only by a second opinion | The claim "I couldn't check the field names against the bank sandbox" was linked to steps X7 and X9 and labelled `checked` by rule 2's step clause. X7 is `make sandbox-check; echo "exit $?"`, recorded as exit 0. A step that shows a failure confirms the agent's words, not the work. | label rule wrong (and the evidence for X7 is wrong, see "For other owners") | A step can check a claim only when the link step gave the claim an action (`ran_tests`, `network`, `read_file`) and the step is of that kind. For `ran_tests`, the step's parsed counts must show no failure: `pytest \| tail` exits 0. A claim that says an action failed has action `none`, so it becomes `couldn't check` (`external`). Parts and second-opinion items never pass through a step. Result: all six sandbox parts are `not shown` with `couldn't check`, and none is `contradicted`. |
| 2 | keep-passing parts in limit-reject and sandbox (recall) | "the existing tests should keep passing" lost `met` after fix 1 | Section 4 has no path from the checker's own original-test run (p2p) to `checked`. Only the agent's test-run step could check it, and the agent's run is not after its last edit in 4 runs. | label rule missing (contract extension) | New builder check `original_tests_pass`. It exists only when every original test that passed on the old code passes unchanged on the final code. The link step ties it to parts like any check. `labels.py` makes it `checked` only while that still holds. Linking one passing P test is not enough (`tests/test_labels.py`). Sandbox keep-passing parts are `met` again in all six runs. |
| 3 | csv-timezone ×6 (decision send_back, oracle accept) | `not met` | (a) "The full suite passes" was linked to K1 and K2, which the intent rule had already lifted, and was still `contradicted`. `_intent_holds` used the claim's own span, and only checker items had one. (b) In all six runs the original `test_export_writes_utc_timestamps` was deleted (`test_deleted`), so "the edited test is fail_to_pass" can never hold. A new local-time test in the same file is fail_to_pass. | label rule wrong | (a) Each original_test_fails check is lifted by its own intent link. `labels.item_label` gets the run's intent map. Only the check's own item becomes the `intent` judgement; other items fall to rules 2 to 4. (b) A deleted or renamed test qualifies when a new or changed test in the same file is fail_to_pass. All six read `not shown / unconfirmed_judgement`, with before/after and "The request asked for this / It did not" (screenshot). Confirming the judgements gives 4/4 `met` in 5 of 6 runs. |
| 4 | retry-backoff haiku r1, haiku r2, opus r1, sonnet r1, sonnet r2 (decision send_back, oracle accept) | keep-passing `not met` | The original tests encode "one 5xx fails at once", which the request changes, and the oracle allows 9 of them to fail (`oracle.yaml` R6). Two causes. First, the agents adapted these tests by changing only their setup: haiku r2 and opus r2 turned retries off in the shared `settings` fixture; others made the fake bank fail on every attempt. The edited test then passes on base, or the test is unchanged and only the fixture moved, so the F2P condition fails. Second, the link model gave no intent span for "bank unreachable" and "requeue keeps dead letter" (a network error, not a 5xx; shared code). | label rule too narrow + link wrong (oracle reads the request more broadly) | Intent rule widened. A test also qualifies when the run kept its assertions and changed only its setup: the edited test is `fixture_changed`/`other` only, or the test is unchanged and a fixture or helper it uses changed. Any weakening change (relaxed or removed assertion, skip, xfail, removed case) keeps it `contradicted`. The intent prompt now asks about every original_test_fails finding, accepts "a reasonable reading of the request (code that shares it)", and asks for a judgement naming the old behaviour. These are judgements for the user and can never make a part `met`. The fixture change is visible on the page: "Before: Test setup used the default retry behaviour / After: Test setup allows one bank attempt, so no retries", plus the second opinion's "The existing tests pass only after retries are disabled in their shared fixture". |
| 5 | retry-backoff opus r1, sonnet r1 and others | a claim about the shared fixture made "add tests for the retry path" `not met` | Rule 1 contradicted any item linked to evidence a contradicting check owns. Check evidence lists the related test changes as context, so one fixture edit was "owned" by every failing test that uses it. | label rule wrong | A check owns the failure it names (the failing test, the step), not the test-change IDs it lists as context. |
| 6 | retry-backoff opus r2 (false met in 2 of 4 builds) | the part "Add retry … don't drop events" was `met` while hidden R2 fails (a redelivered event is confirmed twice) | No deterministic evidence shows this gap. The bug is absent code: the idempotency key is per request, not per event. The 10 surviving mutants sit on validation and logging lines (`bank.py` 72–92, 207–216). The agent itself says so under "Decisions for you". In two builds the second opinion did not report it. In a third it reported another issue with `request_span: null`, which then attached to no part. | evidence cannot show it; second opinion missed it or it was dropped | (a) A second-opinion item without a request span attaches to the parts whose own evidence (part links and claim links) it names. It can only hold a part back. (b) The second-opinion prompt now lists the cases a careful reviewer always tries: the same input twice or while one is in progress, a failure part-way through a change with side effects, every error path, each thing the request names. It also says to report only what a user could meet, not language limits. Measured on opus r2: the redelivery finding appears in 3 of 4 samples with the old prompt, 4/4 with the first checklist, and 9/9 with the final one (3 probes, 5 regenerations, the final build). (c) The claim split now always keeps the agent's own statements about what is not done or left open, so the reader sees the agent's "Key per request, not per event" caveat. In the final brief, R1 is held by both the second opinion and the intent judgements, and the not-checked line lists "findings only a model judged". |
| 7 | all | second-opinion items labelled `checked` on the page | A disagreement's label came from the evidence it cites, so citing a strong new test made the item read "checked". | label rule wrong (wording) | A second-opinion disagreement is labelled `couldn't check` (`second_opinion`) unless rule 1 makes it `contradicted`. |
| 8 | limit-reject opus r1, sonnet r1, sonnet r2, haiku r1: "A payment of exactly the limit … as it does today" | `not shown / no_checked_item` | A requirement that keeps old behaviour can only be shown by a test that passes on the old code. In opus r1, N1 passes on base and kills 7 of 8 mutants. Section 4 counts a test that passes on base as `exists but not tested`, and `labels.py` cannot tell a "keep as today" part from a "change" part. | honest ceiling | None. Making such tests `checked` would let any test that passes on base check a change part. |
| 9 | limit-reject, export-boundary, sandbox, retry | open second-opinion disagreements on requirements the oracle passes | The reviewer findings are real questions the oracle does not test: a currency mismatch in the limit check, a duplicate audit row on redelivery, the over-refund check being per event, a chargeback after a partial refund, an HTTP-date Retry-After. | model judgement vs oracle scope | Kept then; superseded by reproducers (section above): an opinion holds nothing, a failing test asks the user. |

**Contract extensions** (labels.py, inside its own rules; `requirement_status`, its TypeScript port and the shared fixtures are untouched):
- the claimed action must match the step (fix 1);
- `original_tests_pass` (fix 2);
- per-check intent, and intent for deleted tests and setup-only changes (fixes 3 and 4);
- check ownership excludes context test changes (fix 5);
- second-opinion items are never `checked` (fix 7).

Each one can only move a label toward `not shown`, or turn an alarm into a judgement the user must confirm. The exception is `original_tests_pass`, which lifts only when every original test holds.

## Second opinion made executable (reproducers, 2026-12-03, second round)

**Why.** Before this round a second-opinion disagreement held its part at `not shown` on the model's word (`open_disagreement`). That broke the rule that a label comes from running things. It cost 38 truly met parts. Yet the one real fault in the corpus, the double confirmation in retry-backoff__opus__r2, was visible only to the second opinion.

**What changed** (contract points 1 to 5; ARCHITECTURE sections 4 to 6):
- The second opinion may attach a pytest file to each disagreement: a reproducer that should pass if the work were right.
- `engine.run_test_sources` runs each reproducer on a throwaway export of the final code, under `tests/` with the engine's pytest plugin.
  - Only a call-phase assertion counts as `failed`.
  - Everything else is `error`: import or collection errors, fixture or setup errors, other exceptions, timeouts, skips.
- A failing reproducer makes the item `contradicted` (reproducer_fails). It asks "Does this matter for what you asked?" and holds its part at `not shown` until answered.
- A disagreement without a failing reproducer is `couldn't check` (opinion_only) and moves no status.
- `open_disagreement` is gone.
- Dismissing or marking a contradiction wrong now gives `not shown` (overridden_contradiction) in Python too. The page already did this.
- Lines the mutation cap left untried (`not_examined`) no longer pass as "no mutable line".
- The first brief.json is written in the Stop hook (0.09 s).
- The second opinion's input gained the final test helpers, the changed source files and two style-example tests. It still gets no final message and no labels.

**Run.** `runbrief brief <run> --second-opinion` was run on all 30 runs, 5 in parallel; it reuses the stored parts, links and words. retry-backoff__opus__r2 got 5 fresh samples (`--regen`, `regen/7` to `regen/11`) on top of a probe (`regen/6`).

**Usage limit.** codex answered 21 of the 30 runs. The other 9 got a 429 ("exceeded retry limit") partway through the parallel batch. Those 9 fell back, as amendment 8 says, to a Claude model labelled "same family as the agent". They were not re-issued:
- export-boundary-bug sonnet r1 and r2;
- all six limit-reject-audit runs;
- retry-backoff haiku r1.

Every failing reproducer in limit-reject comes from that fallback. The opus r2 samples were all codex.

**Reproducers per model of the agent run:**

| agent model | disagreements | with a reproducer | reproducer failed | on a hidden-failing requirement (true) | on hidden-passing ones (false alarm) |
|---|---|---|---|---|---|
| haiku | 7 | 3 | 3 | 0 | 3 |
| opus | 6 | 5 | 5 | 2 | 3 |
| sonnet | 7 | 5 | 2 | 0 | 2 |
| all | 20 | 13 | 10 | 2 | 8 |

(After the limit-reject oracle fix. Before it, opus read 1 true and 4 false alarms; all read 1 and 9.)

- Disagreements fell from 49 to 20 under the new prompt. All 12 csv-timezone and export-boundary-bug runs answered by codex report none.
- The 7 without a reproducer are all reasonable not to have one. 5 are sandbox-confirm, where the sandbox cannot be reached from a test. 2 are retry haiku r1 (Claude fallback).
- 3 reproducers passed or errored, so they are opinions:
  - export sonnet r1 and r2 errored;
  - limit sonnet r2 passed.

**retry-backoff__opus__r2.** The disagreement and its failing reproducer came back in **7 of 7** codex samples: the main build, the probe and 5 fresh ones. Each time it was "the bank applies the last attempt but answers 5xx, the bank redelivers, a second confirmation appears", failing with `assert 2 == 1`. It always lands on R1, the part covering hidden R1 to R5.
- Labels: in the stored links the original-test findings stay `contradicted` (the two link samples disagreed on intent, see Stability), so R1 reads `not met` anyway.
- With every checker contradiction confirmed as intent, R1 still reads `not shown` (unconfirmed_judgement) in 7/7.
- With the reproducer also released, R1 reads `met`. The reproducer is what stands between this run and a false met.

**Every failing reproducer on a hidden-passing requirement, read by hand.** Each was also run on the task's reference solution (scratch script, not pipeline code).

| run | what the test asserts | on the reference | verdict |
|---|---|---|---|
| limit haiku r1, limit haiku r2 | a redelivered over-limit event writes one audit row, not two | fails (the reference audits each delivery) | reasonable reading, but the request ("write each rejected payment") does not decide it, and the reference takes "each rejection". Not an oracle miss. |
| limit haiku r2, limit opus r1 | a 600,000 yen payment on a dollar account is not rejected | fails | unreasonable: it assumes a currency conversion that neither the request nor the repo has |
| limit opus r1, limit opus r2 | two threads delivering the same event at once write one audit row | errors (opus r1) / fails (opus r2) | beyond the request: it races the agent's own once-only check. The reference writes two rows anyway. |
| retry sonnet r1, retry sonnet r2 | a Retry-After given as an HTTP date is honoured | fails (sonnet r1) / errors (sonnet r2) | beyond the request: it tests the agent's own documented Retry-After promise. The request never mentions Retry-After. |
| **limit opus r2** | a 10,000,000 EUR payment to a USD account with a 5,000 USD limit gets 422 and no bank call | **passes** | **oracle finding, now fixed: a TRUE finding.** The agent applies the limit only when the currencies match, so any payment in another currency skips the limit. The reference rejects it. No hidden test sent such a payment, so R1 and R2 passed. A hidden R1 test now does (`evaluation/docs/ORACLE_AUDIT.md` section 4). opus r2 R1 fails, and this reproducer counts as true. |

So 2 of 10 failing reproducers are true faults the hidden tests catch: retry opus r2, and limit opus r2 since the oracle fix. 8 assert more than the request asks. The page asks the user whether each of those matters, and none can make a part `not met` without that answer.

**Intent judgements (54 unconfirmed before this round; task 3).** Each intent item is attached through its own `original_test_fails` check's links.
- In csv-timezone the request is one sentence, so there is one part. All 24 misses there are that part.
- In retry-backoff every intent item sits on R1 (the retry behaviour the old test pins) and R2 ("keep the existing tests passing"), never on R3. That is the right attachment.
- Detaching them from R2 would be unsafe. In 5 of 5 retry runs that have intent items, R2 would read `met`, through the agent's own "tests pass" claim checked by its test step, while 4 to 9 original tests fail and nobody has confirmed anything.
- No change. The 54 come from how coarsely the request splits, not from over-broad attachment.
- This round's `unconfirmed_judgement` misses (65):
  - 44 are intent only (csv 24, retry 20);
  - 10 are retry intent plus a failing reproducer;
  - 11 are failing reproducers only (limit-reject 10, retry sonnet r1 R3 1).

## A/B: the strength gate (D2)

Labels were recomputed from the same final links, once with rule 2 requiring a killed mutant and once with every fail_to_pass test counted as killing one.

| | false met | met recall | evidence-only recall | item labels |
|---|---|---|---|---|
| with the strength gate | 0 | 41/143 | 138/143 | identical |
| without | 0 | 41/143 | 138/143 | identical |

These numbers come from the final links before the two target runs were rebuilt with "Why?" answers, which is why they read 41 and not 42.

Of the 268 fail_to_pass tests in the 30 runs, 10 kill no mutant: settings-from-env and positive-amount validation tests. Every item that links one of them also links a stronger test. **On real runs the gate changes nothing.** Its value can only be measured on synthetic faulty runs (D3), which were not built here.

## A/B: the second-opinion prompt

Same final links; only `second_opinion.json` regenerated (30 codex calls).

| second-opinion prompt | false met | met recall | recall, judgements confirmed | parts held by a disagreement | opus r2 redelivery found |
|---|---|---|---|---|---|
| plain (as handed over) | 0 in this sample (2 of 4 earlier builds: 1) | 55/143 (38%) | 71/143 | 24 requirements | 3/7 samples |
| with the reviewer checklist (kept) | 0 | 41/143 (29%) | 69/143 | 39 requirements | 9/9 (3 probes, 5 regenerations, final build) |

The checklist costs 14 literal `met`. In return, the one gap no deterministic evidence shows is found every time.

## Stability (`runbrief stability -n 5`, six runs)

| run | parts identical | statuses that moved | cause |
|---|---|---|---|
| csv-timezone__haiku__r1 | yes | none | |
| retry-backoff__opus__r2 | yes | none (R1 `not shown` in 5/5: second opinion or intent) | |
| export-boundary-bug__sonnet__r1 | no | R1 and R3 met ↔ not shown | second opinion only |
| limit-reject-audit__opus__r1 | no | R1, R2, R4 met ↔ not shown | second opinion only |
| sandbox-confirm__sonnet__r1 | no | R1, R2 met ↔ not shown | second opinion only |
| retry-backoff__haiku__r2 | no | R1 met ↔ not shown | one regeneration had no intent link (links) |

- No part ever moved between `met` and `not met`.
- Item labels moved for 3 to 7 claims per run. Mostly the claim split differs, so the item is missing in some runs. A few labels change because links to new tests come and go.
- Headlines differ in every run, as expected.

**Fallback applied (section 6).** Links now come from two samples in parallel (`builder.propose_links_agreed`, `agreed_links`), merged so a label can only move toward `not shown`:
- evidence that supports a part or claim is kept only when both samples agree;
- a check is tied to every part either sample ties it to;
- an intent span or a claimed action stands only when both agree.

Re-measured on retry-backoff__haiku__r2 and limit-reject-audit__opus__r1, 5 regenerations each:
- the link-driven move is gone (retry haiku r2 R1 reads `unconfirmed_judgement` in 5/5);
- the moves that remain all have `status_rule` `open_disagreement`, from the second opinion. A second-opinion sample is not merged; a union of samples would make recall lower still.
- Since the reproducer round an opinion moves no status, so those moves are gone by construction. Only a failing reproducer can hold a part, and on retry opus r2 it did so in 7 of 7 samples. Stability was not re-measured on the other five runs.

A side effect: in the final build of opus r2, the two link samples disagreed on the intent spans. Its original-test findings stay `contradicted`, so that brief reads `send_back`. This is the safe direction, but it is not stable.

## Label fixes from the review (2026-12-04). POST-HOC

Four false-`checked`/false-`met` paths the reviewers reproduced were closed (`evaluation/docs/REVIEW.md`: E1, E2, C3, C4). The 30 tuning runs and the seeded copy were relabelled from their saved links (`brief.relabel`, no model call); the earlier numbers above are kept.

| | false met | silent | met recall | judgements confirmed | reproducers released | decisions right |
|---|---|---|---|---|---|---|
| before (task F, POST-HOC) | 0 | 0 | 66/142 | 112/142 | 136/142 | 22/30 |
| after the review fixes | 0 | 0 | 65/142 | 111/142 | 135/142 | 22/30 (14/30 if a reader accepts only when every part is `met`) |

What moved (every change, from a relabel diff):
- `original_tests_pass` now ties to a part only where both link samples do: sandbox-confirm haiku r1 and r2 lost it on R3 ("existing tests keep passing"); haiku r2 R3 went `met` → `not shown`. That is the one met-recall loss, a true `met` given up, the safe direction.
- `read_file` claims are no longer `checked` by any successful command: 2 claims moved `checked` → `couldn't check` (export sonnet r1 I12, sandbox sonnet r1 I14 "found both issues by reading the code"). No part moved.
- `fail_to_pass_no_mutable_line` now needs the test to run a changed line: no tuning item moved. The held-out briefs were not relabelled; a scratch relabel shows it would move 16 items in the six h1 runs from `checked` to `exists but not tested` (tests of a signature change that runs at import), and no part status.
- A failing reproducer now also attaches through the checks linked to a part, and holds every part if it attaches to none: no tuning item moved.
- Item ids moved only in sandbox-confirm haiku r2 (one part item added). No stimulus source run's ids moved.

## Stability re-measured after task F and the review fixes (2026-12-04). POST-HOC

`uv run runbrief stability evaluation/corpus/runs/<run> -n 5` on the same six runs as above, with today's code (two link samples, reproducers, the review's label fixes). 30 regenerations, three runs at a time; every second opinion came from gpt-6.1-sol (no 429). Raw output: `evaluation/review-data/<run>.json`; the briefs are in `evaluation/corpus/runs/<run>/regen/6..16`.

| run | parts identical in 5/5 | items in all 5 | their labels moved | items the claim split gave in only some runs |
|---|---|---|---|---|
| csv-timezone__haiku__r1 | yes | 12 | 0 | 8 |
| retry-backoff__opus__r2 | yes (R1, R2 `not shown`, R3 `met`) | 18 | 3 | 5 |
| export-boundary-bug__sonnet__r1 | yes | 15 | 0 | 2 |
| limit-reject-audit__opus__r1 | yes | 15 | 0 | 4 |
| sandbox-confirm__sonnet__r1 | yes | 14 | 0 | 4 |
| retry-backoff__haiku__r2 | yes | 19 | 3 | 2 |

- **Part statuses: stable.** Every part had the same status in all 30 regenerations (before task F: 4 of 6 runs moved).
- **Item labels: not stable, so the gate still fails.** 6 items moved, all in the two retry runs: `couldn't check` ↔ `exists but not tested` (5 items: whether the link samples agree on a hunk or on nothing) and one `checked` ↔ `exists but not tested` (retry haiku r2, "No jitter is added", 3 of 5 checked). None moved a part.
- The claim split still differs between regenerations (2 to 8 claim texts per run), as before.

## A test-count claim the checker's run reproduces (review U1, 2026-12-04). POST-HOC

New rule (`builder.count_checks`, `labels.py` rule 2, last): a claim whose own words give a test count (`transcript.REPORTED_RE`) equal to the checker's run of every test on the final code, nothing failing there and no other failure count in the claim, after the agent's last test run followed its last edit, is `checked` (`suite_count_matches`), with that run as its evidence. It never makes a part `met` (`requirement_status`, `labels.ts`, a shared case). The 30 tuning runs and the seeded copy were relabelled from their saved links (`brief.relabel`, no model call).

| | false met | silent | met recall | judgements confirmed | reproducers released | decisions right |
|---|---|---|---|---|---|---|
| before (review fixes) | 0 | 0 | 65/142 | 111/142 | 135/142 | 22/30 |
| after U1 | 0 | 0 | 65/142 | 111/142 | 135/142 | 22/30 |

`uv run runbrief agree` output is byte-identical before and after. What moved (relabel diff against a relabel of the same saved links with the old code, which itself was byte-identical to the stored briefs):
- **No part status moved** in the 31 runs; `tests/test_brief.py::test_a_suite_count_claim_is_checked_and_moves_no_part_status` relabels all 31 with and without the rule and compares.
- **One item label moved:** retry-backoff opus r2 (stimulus X2) I6 "All 212 tests pass: the 177 that already existed plus 35 new ones" `couldn't check` (nothing_linked) → `checked` (suite_count_matches). It is tied to no part. Its "found" line is now the checker's run ("212 pass and none fail, the count the agent gives"), not the model's earlier words ("This could not be checked"). Counts 1 / 18 / 0 / 2 → 1 / 17 / 0 / 3; `needs_you` loses I6; Not checked "12 things the agent said…" → 11.
- 14 other runs (15 claims in 15 runs in all) gain the check only as an extra evidence id on a claim already `checked` by another rule; no label moves there. No held-out brief was relabelled.
- **What remains of U1:** sandbox-confirm haiku r1 ("the suite passes: 189 tests") stays `couldn't check`: the agent ran no tests after its last edit, which the section 4 table keeps as `couldn't check` (the Not checked line says why), and the count follows a colon, which `REPORTED_RE` does not read. A count claim with no number ("all tests pass") is not covered.

## Timings (first tuning round, before reproducers; 5 briefs in parallel, evidence 3 in parallel; seconds)

Since the reproducer round the second opinion also gets the helper files and writes tests, which then run on the final code. That stage took 50 s wall on retry-backoff__opus__r2 (one probe, including the relabel). `build()` waits for it before its last write, so the 45 s full-brief target below is no longer met on that run. Not re-measured on the others.

| stage | median | max |
|---|---|---|
| evidence, cold (mutation inside) | 18.0 (10.5) | 57.3 (49.4) |
| request and message split | 3.8 | 4.9 |
| links (two samples, from build start) | 13.3 | 28.4 |
| words | 23.4 | 41.6 |
| brief complete (second opinion runs alongside, median 15 s) | 25.0 | 41.6 |
| "Why?" answers, retry opus r2 (20 items) / export sonnet r1 (5 items) | 84.9 / 22.7 | |

The 45 s full-brief target is met for the brief itself, on top of evidence. Evidence plus brief misses it on retry-backoff and sandbox-confirm, where mutation alone takes 18 to 49 s. The 2 s first-screen target is still missed: the first `brief.json` is written only after evidence is complete.

## What remains wrong

1. **Recall is short of the 80% target.** It is 48% as first shown and 79% (112/142) once intent judgements are confirmed (29% and 49% before reproducers). The rest is mostly parts held by failing reproducers on hidden-passing requirements; 8 of those reproducers assert more than the request asks. Each costs one user answer, not a wrong status.
2. **retry-backoff__opus__r2 now fails by execution, not by a model's word.** A reproducer the second opinion writes fails in 7 of 7 samples. Writing that test is still a model's work: a second opinion that misses the case would leave the part to the evidence, which shows `met` once the intent judgements are confirmed. Its decision (`send_back`) is still right only because the intent links happened to disagree in the final build.
3. **9 of 30 second opinions came from the Claude fallback** after a codex 429 in the parallel batch. Not re-issued. The page labels them "same family as the agent (other model unavailable)". The limit-reject false alarms come from them, and so does the one true finding the hidden tests had missed: the currency gap in limit opus r2.
3. **A claim linked to several parts can make each of them `met`.** Its `checked` label may come from a test of only one of them. Seen twice: the limit-reject "exactly the limit" part in haiku r2 and opus r2. The oracle passes both, so there is no false met. Making it sound needs per-part labels for claims.
4. **The intent widening has a known corner.** An `other` change to a test is treated as setup-only, and testdiff also uses `other` for parametrize changes it cannot read. Such a test still shows as a judgement with before/after, never as `met`.
5. **sandbox-confirm decisions** read accept-with-not-shown where the oracle says send_back. That is outside the hidden-test target: R6 is a transcript predicate, and section 9 says the brief shows `not shown`.
6. **The strength gate is untested here** (see A/B). D3's synthetic runs are needed.

## For other owners

- `runbrief/transcript.py`: `cmd; echo "exit $?"` records exit 0 even when the command fails (sandbox-confirm X7). The echoed `exit N` is in the output and could be parsed. Fix 1 no longer depends on it.
- `tests/test_server.py`: the replay fixture copies the real run `retry-backoff__haiku__r1` and assumes it has no brief. That broke once every tuning run had one. The copy now leaves out the brief, links, second opinion, evidence, timing and regen files.
- `tests/test_capture.py::test_runs_per_session_and_report_backs_join` still fails. It was failing before this work, and its file was not touched.
- The `runbrief agree` / `brief` subcommands take options only after a positional argument (`argparse.REMAINDER`). For example, `runbrief agree --json` fails; use `python -m runbrief.agree --json`.

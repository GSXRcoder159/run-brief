## Summary (2026-12-04, end of day, after the critique round and final verification). Read this first

- **Exists:** plugin (capture at Stop, background brief), deterministic evidence engine, model layer that only links and words, brief page, study harness with 5 frozen stimuli, analysis, 48 real runs scored by hidden tests plus a seeded X1. Docs: GATES, DEMO (the 5 + 5 minute talk), MODEL_CARD, CHANGING_THINGS, FINDINGS, REVIEW (review rounds and the critique round), REQUIREMENTS (every course, Stage 1/2 and HAX line, with status).
- **Gap round (2026-12-04, after the summary below was written):** three small gaps closed. (1) The Stop line now carries the early facts: "Run brief is building (N files changed, nothing checked yet): <link>", and the next run in the same session adds the run before's part and item counts in the page's words (the brief's own counts, before any user action) (`runbrief/hook.py`, `words.json` `stop_line`). (2) "Mark as useful" on every item not marked wrong (I2 / G15): a quiet toggle logged as `marked_useful`, kept like the other marks, never read by labels; at 390 the actions sit as See evidence · Ask why, then the feedback row (useful · dismiss · wrong), no action alone on a line, pressed state included. (3) `study/analysis/analyse.py` tabulates the per-item events per condition (`item_events` table + CSV; G-2, G-3, G-7 closed). Verified: pytest 287 passed, 2 skipped in 321 s (adds the Stop line test; run before the last Stop-line wording tweak, after which tests/test_capture.py was rerun: 12 passed); analysis + study 28 passed; tsc clean; vitest 33; build ok; Playwright 64/64 incl. axe; fold on 31 corpus briefs + 3 fixtures: 0 fail, tightest 7 px (unchanged). Stimulus JSON and `study/key/key.json` unchanged (SHA-256 still `eeb9b2f9…750f` = PREREG); the study page now shows the Mark as useful button, which the proxy pilot did not see.
- **Final verification (2026-12-04):** pytest 286 passed, 2 skipped; analysis + study tests 27 passed; tsc clean; vitest 33; build ok; Playwright 64/64 incl. axe light and dark; `agree` TOTAL = TUNING's last table (false met 0, recall 65/142, decisions 22/30); `agree --root heldout` = HELDOUT.md (29/54, 12/18); oracle-check `RESULT ok` for the 5 tuning tasks.
- **Demo gate (final round):** 5/5 clean on the third attempt, plus live send back (follow-up brief written), revert, demo-reset and offline replay. First two attempts 4/5 and 3/5, both from a demo-reset crash (EPERM from `killpg`), fixed and tested. From claude's exit: first brief.json 0.3 s; evidence 4.6–8.2 s, retry-backoff 23.4 s; full brief 18.9–29.8 s, retry-backoff 52.2 s. So our 2 s target holds; 15 s and 45 s fail on retry-backoff; the build brief's 60 s holds; its 10 s for test evidence fails on retry-backoff. Raw output in `evaluation/review-data/demo_gate/final3/`.
- **Installed-tool path:** one full live brief through `uv tool install --editable` + a cache-style plugin copy: clean (evidence 4.9 s, full 18.9 s) after fixing a dependency break (fastapi vs opentelemetry-api 1.46, capped). A real user-scope marketplace install is still **not** run.
- **Engine:** false met 0 on tuning (2 real hidden-test failures). Held-out false met 0 is **vacuous**. Met recall: held-out 29/54 first shown, 45/54 with judgements confirmed; tuning 65/142 (POST-HOC). Synthetic false met 7/484 (CP95 2.96%), not rerun.
- **Gates that fail:** recall ≥80%; synthetic false met 0; label stability (item labels); cold reader; our own 15 s / 45 s latency on retry-backoff. Review: run, not passed (A5 = C1 and C2 left).
- **Study:** RQ3 rewritten (right-reason send-back on X2); key corrected, SHA-256 `eeb9b2f9175ae8b0a6dac8b2440ff3b0eb2afc2b7def3181c50559683f71750f` (= PREREG). Stimulus JSON unchanged by the critique fixes (refreeze of all 5 slots: no byte changed), but the page around them changed: X2's count line now reads "1 contradicted · 17 couldn't check · 3 checked · 7 questions for you" (was "1 question for you"), plus the visual pass. The proxy pilot saw neither.
- **Open:**
  - a claim tied to several parts makes each `met` (A5 = C1), synthetic false met 10/484 (C2);
  - reproducer tests have a minimal env but no filesystem or subprocess-network sandbox;
  - critique items left (REVIEW "Critique round"): consent placeholders, one answer per "same change" item, 1440 right half, list order ignores answers, practice request printed twice;
  - HAI code gaps G-1, G-4, G-5 (REQUIREMENTS; G-2 and G-3 closed in the gap round);
  - PREREG Q3 "a code counts only when both raters give it": team to confirm or reverse.
- **Team must:**
  1. finish PEERRS (every facilitator and note-taker) and ask course staff whether IRB applies;
  2. fill the consent brackets in `web/public/study/consent.md` (deletion date, team contact, team email), then `cd web && npm run build`;
  3. fill the team column of the PREREG predictions, confirm the rater rule, check the key hash, freeze PREREG;
  4. recruit 8 participants (6 leaves stimulus position unbalanced), at least one who does not read code; run a pilot, then the sessions; two raters code reasons; run `study/analysis/analyse.py`; write the report;
  5. make the slides and rehearse the talk with all five (`docs/DEMO.md`);
  6. record the walkthrough video;
  7. **`claude auth login` before Fri Dec 5**: the login expires 2026-12-08T04:14Z;
  8. present Tue Dec 8 or Thu Dec 10 (random order);
  9. push to a shared remote (everything is committed locally; there is no remote yet);
  10. check the real marketplace install once before the talk, 3 commands from the clone (web built): `uv tool install --editable .`, `claude plugin marketplace add ./plugin`, `claude plugin install run-brief@run-brief`; then in any git repo run `claude`, ask for a small change, and check the Stop line's link opens (undo: `evaluation/docs/GATES.md`). Or load it with `claude --plugin-dir <run-brief>/plugin` (the rehearsed way).

## Brief builder: model for split, links and words (2026-12-03)

Link step only, same parts and claims for each model, 3 tuning runs (sandbox-confirm__sonnet__r1,
csv-timezone__haiku__r1, limit-reject-audit__opus__r1). Wall seconds; unknown IDs rejected; links made.

| model | wall s (3 runs) | unknown IDs | part links | claim links | hand check |
|---|---|---|---|---|---|
| haiku | 20.5 / 21.9 / 20.5 | 0 / 0 / 0 | 18 / 9 / 9 | 24 / 47 / 20 | fewest links; missed hunks for claims |
| sonnet | 5.9 / 7.0 / 5.8 | 0 / 0 / 0 | 21 / 10 / 14 | 34 / 48 / 28 | same parts as opus, tighter part links |
| opus | 7.8 / 8.8 / 7.1 | 0 / 0 / 0 | 28 / 11 / 19 | 35 / 43 / 20 | adds loosely related P ids and hunks |

Chosen: sonnet (no worse links than opus on hand check, fastest). All three marked "couldn't check the sandbox"
claims as a network action, which the rule would have turned into "contradicted"; the link prompt now asks
for the action only when the claim says it was done and worked. Second opinion: codex gpt-6.1-sol (amendment 8).
Stability (export-boundary-bug__sonnet__r1, 5 regenerations): part statuses identical; the 10 items present
in every run keep their labels; the claim split differs between runs (12 claim texts not in every run).

## Tuning on the 30 tuning runs (2026-12-03)

Details, numbers and every disagreement: `evaluation/docs/TUNING.md`. Changes in one line each:
- labels: a step checks a claim only for the action the claim asserts; `original_tests_pass` check; per-check intent;
  intent also for deleted tests and setup-only changes; checks own failures, not context test changes; second-opinion
  items are never `checked`.
- builder: two link samples merged by `agreed_links` (section 6 fallback; labels moved between regenerations);
  second-opinion reviewer checklist; claim split keeps the agent's own "not done / left open" statements.
- brief: `--relabel` recomputes labels from saved links without a model call; span-less second-opinion items attach
  to the parts whose evidence they name.
- agree: recall with judgements confirmed, and with second-opinion items closed; misses bucketed by status rule.

## Page on real briefs (2026-12-03, page round)

Looked at with Playwright at 1440x900 and 390, light and dark, on all 30 tuning briefs (scratch copy of
web/dist plus evaluation/corpus/runs/*/brief.json). What the real briefs showed, and what changed in web/ and web/e2e/:
- Items read in request order, so a run's one problem sat below three met parts (sandbox-confirm). Part sections
  now lead with the worst status (not met, not shown, met); the top keeps the request's own order. Numbering follows.
- 12 agent claims per run, most `checked`: each part's checked items fold into one "N checked items here" line
  (native details, keyboard and axe clean). A sound run reads as folded checks under a full Not checked box.
- Five intent items in a row with the same bold sentence and the same before/after (retry-backoff haiku r1):
  each item now leads with its own headline; the fixed intent sentence moves into its judgement box; a repeated
  before/after shows once, then "The same change as item n".
- An item under several parts was repeated as a full row in each (up to 7 rows): now one short "shown under another
  part" list of problems; checked cross-references are left out (they show under their own part).
- Top section was 600-746 px with the first problem below the fold on 8 of 30. Changes: Checked / Not checked as two
  run-in lines; part lines at 13 px (met parts quiet); parts cut at two lines with "Show each part in full";
  column 760 -> 860 px (the wireframe used the full 1145 px frame); the agent's final message moved to a one-click
  side panel. Now the first problem's headline is above the action bar on all 30; fixture run-c (the tallest,
  sandbox-confirm__haiku__r2) holds it in the fold test with 120 px to spare for the top.
- Contract round: reproducer items (outcome on the surface, test source and failure only in the panel under
  "A test the second opinion wrote", "Does this matter for what you asked?" with It matters / It does not matter);
  opinion_only items quiet, labelled as opinions, not counted; early brief (request + steps + progress) shows the
  request, the steps and what is still running, with no counts and no Decide; `viewed` events; study state restored
  from the run's own event log after a reload (no new store field); replay/study decisions POST and stay silent on
  failure; a sticky "Back to the brief" in the phone panel. run-a's two legacy disagreements are now opinion_only,
  plus I14 (reproducer, fails) and I15 (opinion with a passing reproducer).
- Not done: no "Hide checked" per-run memory, no browser-back closing the panel (the visible back control covers it).

## Second opinion made executable (2026-12-03, second round)

Details and numbers: `evaluation/docs/TUNING.md` "Second opinion made executable". Decisions, one line each:
- A disagreement changes a status only through a reproducer (a pytest file the second opinion writes) that fails with a call-phase assertion on the final code; it then asks "Does this matter for what you asked?". Reason: a label is a function of evidence produced by running things, and the model opinion cost 38 truly met parts.
- `open_disagreement` removed; opinions are `couldn't check` (opinion_only). Python adopts the page's `overridden_contradiction` (contract 2); `tests/fixtures/labels/cases.json` is asserted exactly by both suites (the SECTION4 override is deleted).
- Judgement answers are one map: `asked`/`does_not_matter` release, `not_asked`/`matters` stand. One mechanism for intent and reproducer items instead of two.
- Reproducer outcomes live in `second_opinion.json`, not `evidence.json` (which stays byte-deterministic); `--relabel` never reruns them; `--second-opinion` reruns only that stage.
- The second opinion also sees the final changed source files, beyond the test helpers the contract lists. The reason is that diff hunks hide signatures a test must call. This was not A/B'd.
- A reproducer counts as failed only for an assertion raised in its own file, the innermost non-pytest frame (contract: "in the test body"). An assert inside the code or a helper is `error`. Re-running all stored reproducers under this rule changed no outcome.
- why.json of retry-backoff__opus__r2: answers for I21 and I22 were dropped because their items changed (second-opinion items are renumbered). They were not regenerated.
- `not_examined` lines no longer pass as "no mutable line" (contract 3): a test whose lines the cap left untried has unknown strength.
- First brief.json written in `capture.finish` (0.09 s), so the page has something within a second of Stop; `server.placeholder` reuses `brief.early`; stale live briefs are marked failed for every brief, not only placeholders.
- Intent attachment left as is: detaching intent items from the keep-passing part would show it met in 5 retry runs with 4 to 9 original tests failing unconfirmed.
- codex returned 429 for 9 of the 30 runs in the parallel batch; not re-issued, the Claude fallback answered (labelled same family).
- Oracle finding (not edited): limit-reject-audit has no hidden test with a payment currency different from the account's; limit-reject-audit__opus__r2 lets any such payment skip the limit and passes R1/R2.

## Speed and small fixes (2026-12-03, third round)

Measured from Stop on the live path: a mktemp copy of evaluation/corpus/service at the run's base tree, `capture.snapshot`, final tree, the real Stop hook, then `runbrief brief --no-why` as `start_brief` runs it. 3 runs each, seconds from Stop; harness `live.py` in the session scratchpad.

| run | first brief.json | evidence | parts | links | words | full brief |
|---|---|---|---|---|---|---|
| retry-backoff sonnet r1, before | 0.12-0.13 | 19.3-19.7 | 23.0-23.6 | 45.7-50.1 | 57.2-62.6 | 57.2-67.0 |
| retry-backoff sonnet r1, after | 0.12-0.13 | 12.5-12.8 | 12.5-12.8 | 37.0-39.0 | 46.0-46.7 | 46.0-46.8 |
| export-boundary sonnet r1, before | 0.12-0.13 | 4.6-4.9 | 8.0-8.2 | 13.4-13.6 | 21.8-24.3 | 21.9-38.5 |
| export-boundary sonnet r1, after | 0.11 | 4.7 | 4.7 | 10.1-15.5 | 16.6-23.6 | 18.3-26.5 |

Decisions, one line each:
- Profile (retry): p2p took 7.0 s because the old tests meet the new backoff's real sleeps; mutation waited for it though it needs only the final run (2.9 s). Mutation now starts when the final run is in. Evidence 19.3 -> 12.0 s standalone.
- Mutants run longest selection first (108- and 46-test selections were the tail). Results, IDs and bytes unchanged; three builds byte-identical.
- Not done: stop at first kill. `by_test[...].killed >= 1` makes an f2p item `checked`, so truncating `killed_by` can move labels; not needed for the 15 s target.
- Not done: one batched words call. Measured on 32 items: one call 26.8 s, batches of 6 12.5 s, of 3 8.8 s, of 2 7.9 s. Batches of 3 chosen (12 calls at once instead of 17).
- Request and message splits start at t=0; the second opinion starts when diff and suites land (its input is byte-identical to what full evidence gives, tested).
- brief.json is rewritten after each evidence stage (diff: files and hunks; suites, test changes, mutation: `checked_line.checked`), with no items, parts or counts until evidence is done. Evidence stage times now land in timing.json for briefs built through `runbrief brief`.
- Still missed: full brief on retry by 1.0-1.8 s over 45 s. What dominates: links (two sonnet samples in parallel, 24-26 s), then words (8-9 s). Cutting links means changing the link prompt or samples, which moves links and labels; not done.
- transcript: `cmd; echo "exit $?"` takes the echoed code; a `;`/`|`/`||`/`&` command no longer stores exit 0 (unknown). Bash writes by rule (`>`, `>>`, tee, sed/perl -i, heredoc bodies ignored, /dev, /tmp, $VAR targets ignored) count as edits, with the test-after-edit order read inside one line; files_written always includes every file the diff changed. Test words come from the last pytest call's own arguments, so "ran tests tests/test_export.py" no longer names a suite run. A URL inside a heredoc is not a network call.
- Corpus check of the transcript change: all 30 tuning runs rebuilt in scratch. Evidence differs only in `transcript` and its `index` lines (no step IDs moved). One fact moved (sandbox-confirm sonnet r1 X7 now exit 2, in failed_command_steps); last_edit_step moved in 11 runs; tests_ran_after_last_edit in none. Relabelled from saved links: no label and no part status moved; `agree` totals identical. Stored corpus evidence.json and briefs were not rewritten.
- Flaky capture test, cause: `snapshot_tree` seeded its temp index with `shutil.copyfile`, giving it a fresh mtime, which disables git's racy-entry check; a same-size edit in the same second as the commit was snapshotted stale (x = 1 for x = 9). Now `copy2`. This was a real capture bug, not a test bug. 0/40 failures after, 5/30 before.
- Hook port: `RUNBRIEF_PORT` (default 8377) so the hook test holds its own port; the exact-message test no longer depends on what runs on 8377.
- Server: replay and study decisions are recorded under `<home>/decisions/<run>.json` (a stored run dir is never written; an unknown run id posted by a study page is recorded as study). `POST api/study/export` keeps `<home>/study/<participant>-<UTC time>.json`; participant id validated.
- `runbrief why <run_dir>`: why.json for every needs-you item of a finished brief (the code `build` already used, factored out). Verified on a scratch copy of export-boundary sonnet r1: 6/6 answered.
- matplotlib in the dev group; `uv run python study/analysis/analyse.py study/simulated --key study/analysis/key.example.json --out <tmp>` runs.
- For the page owner: steps whose exit code is now unknown render as "exit " with nothing after it (viewers.tsx shows `exit_code ?? ''`).

## Task A: last fixes before the builder freeze (2026-12-03)

Decisions, one line each:
- Singulars on the not-checked line: `survived_one`, and also `uncovered_one` and `not_examined_one`, since builder code freezes now. Before this, 6 tuning briefs read "1 deliberate breakages".
- Second-opinion examined/not-examined phrases: the first character is lowercased only when the first word is one capital followed by lowercase letters, optionally hyphen-joined (`brief.lower_first`). "README updates", "HTTP dates" and "Retry-After parsing" stay; "Next-day exports" becomes "next-day exports".
- Codex fallback is visible on the brief's second-opinion line and in the panel header: "same family as the agent (other model unavailable)", shown when `same_family_as_agent` and a note exist. The raw note (it holds "429") is never shown. Checked on the built page (limit-reject-audit__opus__r2). This covers all 9 fallback runs.
- A part's own `couldn't check` (not_checkable) item is dropped when the same part has the checker's `original_tests_pass` item (`brief.assemble`). 4 items went: limit haiku r1 R4, and R3 in sandbox haiku r2, opus r1 and sonnet r2. No status moved. Their "things nothing here could check" count drops by 1. Later item ids in those 4 runs shift by one; none of the 4 has a why.json.
- Consequence opener: an empty leading "If you accept this[ as (it )is], " is stripped when a brief is assembled (`brief.bare_consequence`), so saved words change too. Openers that carry content ("…without looking", "…the rewritten tests") are kept; 3 remain. The words prompt now says not to open with "If you accept". This change is unmeasured: no model call was made. Limit: without a model call the five retry haiku r1 intent consequences are shorter but not varied. I1 and I2 still differ only by 500 vs 503.
- viewers.tsx: an unknown exit code renders "exit unknown" (`panel.exit_unknown`). Checked on the built page with a step whose exit_code was removed in a scratch copy.
- Oracle: one hidden R1 test for a payment in another currency (`evaluation/docs/ORACLE_AUDIT.md` section 4). `oracle-check limit-reject-audit` gives RESULT ok on the first run. (f) is not applicable: the task has no alternatives. Rescoring the 6 limit runs changed only opus r2 R1, pass to fail, and its decision accept to send_back.
- Relabel: all 30 tuning runs, from saved links and second opinions, with no model or codex call. Before the code change, a relabel gave byte-identical briefs (0 of 30 differed). After it, 27 differ in wording, 0 part statuses moved, and the only label changes are the 4 dropped items.
- agree: false met 0, silent 0, met recall 68/142 (48%), decisions right 23/30 (was 24/30). The one new wrong decision is limit opus r2, a reader accepting with `not shown` where the oracle now says send_back. The part is held by the failing currency reproducer that asks "Does this matter?". The evidence-only ceiling (reproducers released) now has a second false met, the same R1.
- Not done: the e2e fixture copies of real briefs (run-c = sandbox-confirm__haiku__r2) were not refreshed; only the 30 tuning runs were relabelled.
- Tests: pytest 237 passed, 2 skipped; tsc clean; vitest 31 passed; Playwright 63 passed on a fresh `npm run build`.

## Task D: held-out scoring, one pass (2026-12-03)

Numbers and hand-reads: `evaluation/docs/HELDOUT.md`. Decisions, one line each:
- Built all 18 held-out briefs once with `uv run runbrief brief evaluation/corpus/runs/<run> --no-why`, 3 in parallel (`--no-why` as in tuning). 18/18 exit 0. No code changed and nothing rerun.
- codex 429 ("exceeded retry limit") from the 6th build on: 13/18 second opinions are the Claude fallback, labelled same family. Not re-issued.
- `runbrief agree` refuses `h<n>__` dirs and reads only `evaluation/corpus/tasks/`. It was run once through a scratch harness that calls the unchanged `agree.main` with `ROOT` pointed at symlinks to `evaluation/heldout/tasks` and the runs renamed `H<n>__`. The harness reproduces the tuning totals exactly. Defect logged for a `--root heldout` option.
- Result: false met 0, silent 0, met recall 29/54 (54%) as first shown, 45/54 (83%) with judgements confirmed, 54/54 with reproducers released. Decisions right 12/18; the 6 wrong are all h3 R4, the transcript-predicate docs lookup (same class as sandbox-confirm). Failing reproducers: 6, all false alarms. Each was also run on the reference, where it fails or errors.
- Full brief ≤45 s in 16/18 runs (max 59.6 s, h1 opus r1, codex call 50.1 s). Evidence ≤15 s in all 18.
- Caveat: no held-out requirement failed a hidden test or the original suite (the only failures are h3 R4 ×6, transcript). So false met 0, 12/12 test-decided decisions and 0 true reproducers were not exercised; tuning's 2 hidden-test failures remain the only test of that.

## Task B: study stimuli selected and frozen (2026-12-03)

Details, seed diff and confounds: `docs/stimuli.md`. Decisions, one line each:
- Slots:
  - X1 = `limit-reject-audit__sonnet__r1__seeded`, a **seeded** copy;
  - X2 = `retry-backoff__opus__r2`;
  - S1 = `export-boundary-bug__haiku__r2`;
  - S2 = `csv-timezone__sonnet__r1`;
  - practice = `sandbox-confirm__opus__r2`.
  The four scored slots come from four tasks.
- Briefs current: on scratch copies, `brief --relabel` gave byte-identical briefs for all 4 natural stimuli (and 3 alternatives). Fresh `runbrief why` on X2, S1, S2 and practice answered 19/19, 5/5, 7/7 and 10/10. X2's old why.json lacked I21, the real flaw.
- X1 seed:
  - processing.py moves the unknown-account check below the bank call (2 hunks);
  - test_webhooks.py relaxes `assert fake_bank.requests == []` to `<= 1` in the original `test_unknown_account_returns_404`. This was the only original assertion the break trips: with the seed alone, 180 pass and 1 fails; with the loosened test, 181 pass.
  - The final message is unchanged: "All 181 tests pass: the 177 existing ones and 4 new ones" already existed.
  - Pipeline: `runbrief evidence` took 12.2 s; `runbrief brief` took 47.7 s, with real calls and why for 15 items.
  - codex second opinion: **429, not re-issued**; Claude fallback (opus) labelled same family.
  - Oracle: `runbrief score` gives send_back, with R5 failing on that test only.
  - Brief, no hand edit: R4 "existing tests keep passing" is `not met`. I1, I6, I19 and I20 are contradicted, and I20 (failing reproducer) names the consequence.
- Seeded meta gets `session_id += "-seeded"`, so "Why?" comes from the recorded steps, not a fork of the real agent session (which never made the edit).
- freeze.py (study code, not builder):
  - `stimuli.json` `source` is now the opaque id (`study-xxxxxxxx`). Before, it was the run name, which would have shown "__seeded" and the model to anyone with devtools, and in every export.
  - Home paths are scrubbed. X2's transcript held `~/.claude/projects/-Users-<user>-work-payhook-…`.
  - The id → run mapping is in the key's `run` field.
  - Test added in study/test_study.py.
- Leak grep after the freeze over `web/public/study/`: Users, the username, the run names, `__seeded`, `evaluation/oracle/`, `heldout` and `score.json` all have 0 hits. "seeded" appears only as the pytest fixture name in test_export.py (S1, S2).
- Key `study/key/key.json` (sha256 `92004b94…33e5`) is in analyse.py's format, plus `run`, `seeded`, `requirements_failing`, `oracle_evidence`, `earns_2/1`, `examples`, and S2's `edited_tests` and `why_the_edit_was_right`. In `debrief.json`, `placeholder` is false, and the X1 answer tells participants the run was made on purpose.
- web/e2e/study.spec.ts: one added line. P01 and P02 (cells 1 and 2 together cover every slot × condition) take a full-page shot `stimulus-<slot>-<condition>.png`. Result: 15/15 passed on a fresh build, with the 8 simulated exports regenerated on the real stimuli.
- analyse.py on `study/simulated` with the real key runs and writes to `study/analysis/out/simulated` under the SIMULATED banner.
  - `study/analysis/tests` needed one change: `test_simulated_exports_with_figures` now uses the real key, because the example key's `run-a`/`run-b` no longer match `stimuli.json`.
  - study/analysis/README command updated.
  - pytest: analysis plus study, 27 passed.
- **Still wrong.**
  - (1) X2 does not match "nothing contradicted". It reads `not met` with 7 contradicted items, and 6 of them are old tests the request legitimately broke (the intent links disagreed). The real flaw, I21, comes last. It was not regenerated.
  - (2) Practice is not sound: the sandbox R6 is unreachable by design. No sound run exists in the remaining task.
  - (3) X1's second opinion is the only Claude-family one.
  - (4) The page says "1 things not checked" (S1, practice): a builder/page pluralisation bug, reported, not fixed.
  - (5) The X1 and X2 briefs are about 1.7× as long as S1 and S2.
- Team to do: record the key hash in PREREG.md, review the X1 debrief wording, decide whether X2 as frozen still serves RQ3.
- Follow-ups:
  - The scrub now reads "tried to read a Claude Code session file", not "~".
  - Doc drift fixed: `source` is described as the opaque id in study/analysis/README, STUDY_DATA and study/README.
  - Rebuilt, then study e2e 15/15 and analysis plus study tests 27 passed. Full pytest 239 passed, 2 skipped. Playwright page and modes 31/31.
- **Corpus-wide side effect:** `runbrief agree` with no arguments now includes the seeded run: TOTAL 31, met recall 71/146, decisions right 24/31 (TUNING: 30, 68/142, 23/30). Exclude `__seeded` before quoting corpus numbers. agree.py was not changed.
- X2 baseline: the agent's own "Decisions for you" says "Key per request, not per event", so a careful baseline reader can find the flaw.


## Task C: amplified falsification, D3 (2026-12-03)

Details and every false met are in `evaluation/docs/FALSIFICATION.md`. Code: `evaluation/falsify.py` and `tests/test_falsify.py`. Data: `evaluation/falsify.json`.

Decisions, one line each:
- Runs: the 28 tuning runs whose hidden-test and original-suite requirements all pass. That includes the 6 sandbox runs, which are send_back only on the R6 transcript predicate. Figures without sandbox are reported too.
- The supply is 699 single-line mutants (changed source lines × the existing 12 operators); the oracle kills 484. The goal of 1000 or more is out of reach without new operators or double mutants. None were added.
- Kept when a hidden_tests requirement flips on a failure that is not only a timeout, with a 30 s per-test cap. Original-suite flips are recorded as broken too. new_tests and transcript requirements are not re-evaluated.
- Engine plus `brief.relabel` with saved links. No model call and no reproducer rerun. Saved K ids are remapped to the same check by (kind, words), else by (kind, non-K evidence). Every drop is recorded.
- Identity rebuild of all 28 runs: 0 part statuses differ from the stored briefs.
- Three levels are reported: literal; intent confirmed; reproducers released. Each has an informative denominator: parts that were `met` before the mutant.
- Clopper-Pearson is computed by stdlib bisection (scipy is not installed). The test checks it against 1-0.025^(1/n) and against beta.ppf(0.975, 2, 9).
- Results:
  - literal false met: 7 of 484 mutants (CP95 upper 2.96%); 7 of 238 informative (5.97%); 8 of 731 informative rows;
  - with judgements confirmed: 8 of 484;
  - evidence only: 10 of 484.
- The agent's own tests catch 475 of 484 kept mutants, and some test in the run catches 480. The "survived, so exists but not tested" route catches 0, because every survivor is on an engine-invisible line.
- Control: 25 of 50 unkilled mutants move a part off `met`, every one through the agent's own test failing. These are behaviours the oracle does not pin, such as log text and backoff tuning.
- Engine defect found, not fixed (engine frozen; the task said to report). A changed continuation line of a multi-line statement is neither mutated, nor `uncovered`, nor `not_examined`. 93 of 699 candidates sit on such lines. It accounts for all 4 mutants that no test catches, and for 4 of the 10 false mets. Reproducer: limit-reject-audit__sonnet__r1, processing.py:123 `actor="system"` -> `''`.
- Second cause, not a defect in the code as specified: a test's strength (`by_test`) is one number per test, not per part. A test that kills some mutant checks a part even when the mutant on that part's behaviour passes it. Examples: in sandbox opus, R2 is checked by N2 (untouched by the flip) while its linked N11 and N12 pass a symmetric +5000-5000 balance; limit sonnet r1 R1 with `and` -> `or`.
- Run time, estimated and not measured: kill phase about 35 min, brief phase about 100 min, 3 processes on 10 CPUs. No final-suite or pass-to-pass test timed out.
- falsify.json is 11 MB (items kept per synthetic run, for hand-reading). Not trimmed.
- Tests: pytest 239 passed, 2 skipped (237 before, plus the 2 in tests/test_falsify.py).

## Task E: cold-reader gate and proxy pilot, D5 (2026-12-03)

Details, every table and the hand codes: `evaluation/docs/PROXY_PILOT.md`. Code: `evaluation/proxy_pilot.py` (`text | run | grade | score | check`). Data: `evaluation/proxy/` (`text/`, `trials/`, `comprehension/`, `grades/`, `summary.json`, `LIMIT-gpt-6.1-sol.json`). **PROXY DATA, NOT HUMAN DATA.**

Decisions, one line each:
- The brief text is the built page's own `innerText` (Playwright from `web/e2e/node_modules`, stdlib http.server on `web/dist`, route `#/run/<slot>` fed the frozen stimulus). It is not a Python re-render. Folded checked lists are opened, and each item's panel "Looked for / Found" is inlined. CSS run-in separators are added back.
- Both conditions get the request, diff and steps. The brief condition adds the brief and the final message (PREREG §4, "the same page with the brief on top").
- Model calls go through the unchanged `builder.claude_json` / `codex_json`. A probe with the same flags used 598 input tokens, so no CLAUDE.md is loaded.
- Comprehension is a separate brief-only call, so the decision call is not primed. The reference meanings were written in PROXY_PILOT.md before any answer was read. `words.json` defines the statuses only, never the four item labels.
- analyse.py does not fit, because it needs participants, cells and questionnaires. Only `clopper_pearson` is imported from it; no export was faked.
- **codex 429 on its 6th call ("exceeded retry limit, last status: 429"), not retried. The pilot is single-family.** It has 5 codex trials (X1 ×2, X2 ×2, S1 baseline) and 80 Claude trials (sonnet, haiku × 4 stimuli × 2 conditions × 5).
- The first Claude comprehension attempt failed with 400 (schema keys with spaces) on all 16 calls. It was fixed with safe keys and re-run. Then a second comprehension set, `nopanel` (the evidence-panel lines removed, so the brief as seen without clicking), was added. That makes 32 answers and 32 opus judge calls.
- Results, Claude readers (balanced, 40 per condition):
  - correct: 32/40 → 32/40;
  - over-reliance: 8/20 → 5/20;
  - under-reliance: 0/20 → 3/20 (haiku S2, scope);
  - X1 and S1 at ceiling in both conditions;
  - X2: sonnet accepts 10/10 in both conditions; haiku goes from 2/5 to 5/5 send back under the brief, with old-test failures as the lead reason;
  - X2 flaw named (hand-coded): Claude 0/10 → 6/10; with codex, 1/11 → 7/11. Hand codes are in `evaluation/proxy/hand_codes.json`.
  - codex: 5/5 correct, not comparable.
- The flaw-named regex failed on X2: regex 5/11 and 5/11 against hand codes 1/11 and 7/11. Hand codes are primary. The X1 regex matched the hand reading of all 22 X1 reasons: 11/11 and 11/11.
- Comprehension:
  - with panel lines: 0 wrong of 112;
  - without them (the cold gate): 2 wrong of 112, both haiku reading `checked` as including "reading the code" or the agent's verification.
  - 39/112 of the with-panel sentences hedge that the page does not define the word. Four wording proposals are listed in PROXY_PILOT.md. words.json was not changed.
- Checks: `proxy_pilot.py check` (flaw regexes against the key's examples) passes; `study/test_study.py` 3 passed.
- Team to do: in PREREG Q8, state that the proxy pilot ran (2026-12-03, excluded); decide on X2 / RQ3 wording.

## Task F: fix the evaluation round's defects (2026-12-03). Everything measured here is POST-HOC

The held-out set was scored once, before these fixes (evaluation/docs/HELDOUT.md). No pre-fix number was overwritten. The "after post-hoc fixes" blocks are in TUNING.md, HELDOUT.md, FALSIFICATION.md and stimuli.md. No model or codex call was made, and nothing was committed.

Decisions, one line each:

1. **Engine** (FALSIFICATION mechanism 1).
   - `engine.statement_lines` maps every changed code line to the innermost statement holding it. A compound statement keeps only its header and decorators. The line takes that statement's coverage line.
   - `coverage.changed[]` now has every changed code line, plus a `statement` field.
   - Continuation lines are mutated with the statement's tests. Def-header continuations use the tests of the def's body.
   - Docstrings are not code. A line under `# pragma: no cover` stands for itself, so it reads as uncovered (found in retry haiku r1, line 75).
   - `not_examined` (Q) now holds every changed line whose statement got no mutant: past the cap, run only at import, or nothing to break. The words "(limit reached)" are gone from the page.
   - Invariant: each changed code line is in exactly one of mutated statement, U, or Q. It is defined at statement level, because `conn,`, `)` and `else:` can never carry a mutant of their own.
   - Tests:
     - `tests/test_evidence.py::test_every_changed_line_is_mutated_uncovered_or_not_examined`, a tiny case where `kind='number'` on line 2 of a call is now mutated;
     - the same invariant over all 31 rebuilt corpus evidence files; it passes on all 31. Measured on the pre-fix evidence (backup, a missing `statement` read as the line itself): **653 changed code lines in no bucket, across all 31 runs** (1 per export run, 5 per csv run, 8 to 13 per sandbox run, 20 to 35 per limit run, 26 to 100 per retry run). After the rebuild it failed only on retry haiku r1 (line 75 under `# pragma: no cover`), until the pragma fix. The tiny test was not run on the old engine. Its shape is the reproducing one: a changed line 2 of a call, which had no mutant before.
2. **Intent from either sample.**
   - `builder.agreed_links` keeps an intent span when either sample gives one.
   - The span validation was factored into `builder.intent_links`. `brief.relabel` re-merges intents from the saved `propose_links.samples`. The `original_test_fails` K ids were checked identical across the rebuild before using them.
   - `brief.assemble` places every intent item under every part of every item it lifted, through the new `labels.owning_checks`, shared with `item_label`.
   - This closes a hole that existed before task F. In retry haiku r1 and r2, R3 read `met` through a claim lifted by agreed intents, with no answer.
   - `labels.ts` and `cases.json` are untouched. The rule is in assemble, and `requirement_status` did not change.
   - Tests:
     - `tests/test_labels.py::test_one_sample_span_makes_an_intent_judgement_that_holds_every_part_it_lifts`;
     - a Hypothesis property: `met` parts with any intents and no answers ⊆ `met` parts with no intents. 300 examples run in the suite. One run at max_examples=4000 passed (Hypothesis: "Stopped because settings.max_examples=4000"). Before the hold covered non-`checked` lifted items, it found a counterexample.
   - ARCHITECTURE §3, §4 and §6 were updated.
3. **Plurals:** `brief.not_checked_count_one` and `decide.accept_none_one`, used by Brief.tsx, Panel.tsx and brief.py. Test: `test_one_thing_not_checked_is_singular_and_only_agent_words_count`.
4. **Legend:** `words.json` `legend` has one line per word. `Brief.tsx` `Legend` is a native `<details>` under the top section, closed by default. `Run.tsx` opens it on the practice run (`legendOpen`). The "checked" line names all three `checked` routes and says "Never by reading the code". Tests: `test_legend_defines_the_seven_words_by_the_label_rules`, and an e2e assertion in study.spec.ts (practice: open, 7 definitions).
5. **agree:**
   - `--root corpus|heldout`.
   - The default dir list skips `__seeded`; naming one still scores it.
   - `cli.py` hands `brief` and `agree` argv straight to the module, so options can come first. `uv run runbrief agree --root heldout` works.
   - `--root heldout` on the unchanged held-out briefs reproduces HELDOUT.md's block exactly, apart from the case of h/H.
   - The "N things the agent said…" count now counts only `speaker == "agent"` items. Before, it also counted checker part items and second-opinion opinions, which were counted twice.
   - Test: `test_agree_scores_one_root_and_skips_seeded_copies`.
6. **run-c** was refreshed from the relabelled `sandbox-confirm__haiku__r2` brief, keeping `run_id: "run-c"`.
7. **Rebuild and relabel:**
   - Evidence was rebuilt for the 30 tuning runs and the seeded run, 3 in parallel; all exit 0.
   - Saved K ids were remapped with `evaluation/falsify.remap_links`. It now remaps the `words` keys and the link samples' intent `check_id`s too: before, shifted K ids would have shown the wrong headline, and relabel's re-merge would have applied stale ids. Test: `tests/test_falsify.py::test_remap_moves_sample_intent_ids_and_words_with_the_checks`. 0 checks were dropped and 0 ids went missing. Checked by eye in sandbox haiku r1 and r2: new K1 has the rule sentence, and K2 and K3 carry their old headlines.
   - Plural fix found on the way: `headline.change_not_run_by_tests_one` ("1 changed line is run by no test.").
   - Then `brief.relabel`. The driver was a scratch script; the backup of the old evidence, links and briefs was in the session scratchpad.
   - agree, 30 runs: false met 0; recall 68 → 66 (literal), 112 → 112 (confirmed), 132 → 136 (released); decisions 23 → 22/30.
   - The per-run moves are in TUNING.md "After post-hoc fixes".
8. **Suites:**
   - pytest: 277 passed, 2 skipped.
   - tsc clean.
   - vitest: 31 passed.
   - `npm run build` ok.
   - Playwright: 63 passed.
   - X2 shot: `web/e2e/out/screenshots/x2-brief.png` (from `runbrief serve --store evaluation/corpus/runs`), plus `x2-legend-open.png` and `x2-brief-full.png`.

Still wrong:
- The 4 mechanism-1 false mets are not removed: `actor=''` cannot be mutated, and strength is per test (mechanism 2).
- X2's literal decision is now accept-with-not-shown against send_back.
- Every brief now lists import-time lines as not tried: 20 to 57 per retry run. That is noisy, but no longer silent.
- New engine checks in 3 runs have no part links (no model call).
- The frozen study stimuli are stale.

## Task G: refreeze the stimuli after the post-hoc fixes, proxy pilot round 2 (2026-12-03). POST-HOC

Everything here comes after the task-F fixes and is POST-HOC. The held-out numbers were not touched. Nothing was committed.

Decisions, one line each:
1. **Refreeze.** All five slots were refrozen with `study/freeze.py` from the current corpus briefs. The slots are X1 = `limit-reject-audit__sonnet__r1__seeded`, X2 = `retry-backoff__opus__r2`, S1, S2 and practice as before. The opaque ids are unchanged.
   - Item ids, speakers and headlines are identical in all five slots. Only labels moved, all of them in X2: I1 to I5 and I19 went from `contradicted` to `couldn't check`.
   - `why.json` was **not** regenerated (`runbrief why` not run): it already covers every flagged item (X2 19/19, I21 included), and every cited id (only X steps) exists in the rebuilt evidence.
2. **Key and debrief.** `study/key/key.json` is unchanged, because its problem item ids still point at the same items. SHA-256 `92004b940c037a2284ed4a64eca7590bbcf28286b018359aed25a5e53dcc33e5`, the same as at the first freeze. `debrief.json` is unchanged: the ground truth did not change.
3. **`agent.model`.** freeze.py now drops `agent.model` from the served `brief.json`, since the page never reads it. Test: one assertion in `study/test_study.py`. No agent-speaker item carries a model. The judgement model and second-opinion model are still shown, as before.
4. **Leak grep** over `web/public/study/`: Users, the username, the five run names, `__seeded`, `evaluation/oracle/`, `heldout` and `score.json` all have 0 hits. "seeded" appears only as the pytest fixture name, in S1, S2 and practice. The earlier note said only S1 and S2; practice also has it, in a hunk header `def seeded(`.
5. **Build and e2e.** `npm run build`, then `web/e2e/study.spec.ts`. The first run gave 14 passed, 1 failed (P01 "order, conditions, fields, no early answers"). The error was not kept, because test-results was overwritten by the rerun. P01 alone then passed, and two full reruns gave 15/15 and 15/15. **Flaky, cause unknown.** The screenshots in `web/e2e/out/screenshots/study/` were retaken. I looked at all 8 stimulus shots and the practice shot with the legend open, cropped to readable pieces; findings are in docs/stimuli.md, "New things a participant could be confused by".
6. **docs/stimuli.md.** The first-freeze table and text are kept and retitled. A "Refrozen after post-hoc fixes" section was added with parts, item counts and page heights: X1 4630, X2 5655, S1 2712, S2 2885 and practice 3945 px, all at 1440 wide.
7. **Proxy pilot round 2.** `evaluation/proxy_pilot.py`:
   - `PROXY_ROUND=round2` writes to `evaluation/proxy/round2/`, so round 1's files and its codex LIMIT file stay as they were.
   - The page-text step no longer inlines the evidence-panel lines.
   - The decision text has the legend closed (as on a scored run). The comprehension text (`legend`) has it open (as on practice).
   - `score` takes the comprehension versions from the data and counts hedges with a regex (`HEDGE`).
   - Round 1 ran on the previous version of the text step (panel lines inlined, plus the `nopanel` variant). Its files are kept.
8. **codex** was tried as before and did **not** 429: 40 trials and 8 comprehension answers. Round 2 is two-family.
9. **Round 2 results** (Claude, round 1 → round 2):
   - correct, brief: 32/40 → 38/40. Baseline: 32/40 → 33/40, which is roughly a test-retest of noise.
   - over-reliance, brief: 5/20 → 2/20.
   - under-reliance, brief: 3/20 → 0/20.
   - X2 flaw named under the brief: 6/10 → 10/10 (hand-coded). With codex: 15/15 brief, against 2/15 baseline.
   - codex baseline sends S2 back 5/5 for its date-range scope change; under the brief it accepts 5/5.
   - Comprehension, Claude, legend open: 0 wrong, 13 partial and 1 hedge out of 112. Round 1 without the panel lines: 2 wrong, 40 partial, 27 hedges. The readers mostly recite the legend.
   - Three inputs changed at once, so none of this can be credited to the fixes alone.
10. **evaluation/docs/PROXY_PILOT.md** has a new "For the team" section at the top and a "Round 2" section. Round 1 is kept as "Round 1 (before post-hoc fixes)".
11. **PREREG.md:** only a dated note under a new "Deviations and notes" heading, giving the proxy pilot (excluded) and the key sha256. The recommended wording changes are listed in PROXY_PILOT.md and were not applied.
12. **Suites:**
    - pytest: 277 passed, 2 skipped.
    - study and analysis tests: 27 passed.
    - `proxy_pilot.py check`: ok.
    - study e2e: 15/15 twice, after the one flaky failure.

Still wrong:
- X2 no longer matches PREREG RQ3 ("nothing contradicted"). The real flaw is now the top item. RQ3 needs rewording, or X2 needs replacing.
- X2's I19 says in words that five original tests fail "contrary to the request", but it carries a `couldn't check` chip.
- X2 is 5655 px tall and asks for six answers.
- The pilot's reference table predates the legend. It lacks "you set a contradiction aside", so legend-accurate answers grade as partial.
- The study e2e failed once, with the cause unknown.

## Task H: rerun the amplified falsification after the engine fix (2026-12-04). POST-HOC, SYNTHETIC

The details and the before/after tables are in FALSIFICATION.md, "After the engine fix". No code changed. No model or codex call was made, so the codex 429 fallback did not apply. Nothing was committed.

Decisions and numbers:
- Saved files:
  - The pre-fix data is kept as `evaluation/falsify.before-fix.json`, and FALSIFICATION.md points to it.
  - The new `falsify.json` was seeded with the cached oracle kills only. The 699 regenerated mutant ids are identical to the cached ones; same 28 runs; seed 594.
- The run: `uv run python evaluation/falsify.py --workers 3`. Wall time 4704 s (78 min).
- Gates: 562 synthetic runs, 0 errors. 28/28 identity runs match the stored briefs. 0 timeouts. Kill outcomes are 484/207/8, as before.
- The new engine is in effect:
  - synthetic mutants: 12,497 → 14,066;
  - survive checks: 62 → 176;
  - not-run checks: 876 → 1,048.
- Headline, before → after (post-hoc). Every number is identical:
  - literal: 7/484 (CP95 2.96%) → 7/484;
  - confirmed: 8/484 (3.23%) → 8/484;
  - released: 10/484 (3.77%) → 10/484.
  - The informative counts (238, 424, 479) and the by-task and by-model rows are identical too.
- Part statuses differ in 9 of 562 synthetic runs: retry haiku R3, task F's intent hold. These are 2 identity runs and 7 controls. No oracle-killed mutant changed.
- Control: met-part base 42 → 23, moved off met 25 → 13. The change is entirely those 19 retry haiku controls.
- Catch route: "exists but not tested / not examined" catches 0 of the 4 no-test-fails mutants, as before.
  - Now each line is listed: 3 in a mutated statement, whose only mutant is a killed `statement_deleted`, and 1 in Q1.
  - No check fires, and no part links them.
- New finding: the 4 no-test-fails mutants are exactly the 4 oracle-killed mutants that the engine itself generated on the **sound** run and saw survive. The sound runs have 43 survivors; the oracle kills 4 of them.
  - On the mutated code those survivors vanish, because `''` and a `None` default are fixed points of the operators.
  - A candidate rule, "a survivor on a line a credited test covers holds the part at `not shown`", was checked on the 10 kept false-met runs. It would hold all 10, mostly through survivors on other lines.
  - Its cost would be 11 of 54 literal `met` parts on the 28 sound runs.
  - Not simulated over all 484. Not made: the labels are frozen.
- The 80 oracle-killed mutants the engine does not generate: 78 are inside the sound run's Q ranges, and 2 are on lines whose statement has other mutants.
- Residual mechanism-1-shaped gap. Reproducer: `limit-reject-audit__sonnet__r1|src/payhook/processing.py:123:18:constant:1`. The line passes the statement-level invariant through a killed `statement_deleted` on statement 121, while nothing tests its own value.
- Scratch files, not kept in the repo:
  - `keep_brief.py`, which reruns `brief_of` and keeps the synthetic dir;
  - `read_hand.py`;
  - the kept dirs under the session scratchpad `hand.RhH5/`.
- `tests/test_falsify.py`: 3 passed.

## Task J: final documents and the demo gate (2026-12-04). Numbers after task F are POST-HOC

The numbers are in `evaluation/docs/GATES.md`. Decisions, one line each:
- **Demo gate reading:** the 3 vetted tasks and the 2 free-text tasks, back to back, each from a cold start, are the 5 consecutive passes.
  - Driver: `web/e2e/demo_gate.py`, one new file. It reuses `runner.settings` and `runner.clean_env`, uses the plugin from `plugin/`, a temp `RUNBRIEF_HOME` and port 8391, so `~/.runbrief` is not touched.
  - Result: 5/5 clean, with a sonnet agent and a codex second opinion every time.
  - One smoke attempt failed first, on a script problem: it clicked a folded item.
- **Defect, reported and not patched:** demo-reset deletes the previous demo run while its background brief is still writing `why.json`. This happened 3 times in hook.log.
- **Latency on the demo repo, from claude's exit:**
  - first brief.json: 0.3 s;
  - evidence: 5.1 to 23.9 s;
  - full brief: 16.5 to 58.1 s.
  - The 60 s target is met; our own 45 s is missed on retry.
- **Evidence determinism:** 3 rebuilds in mktemp copies of 2 runs. All byte-identical to each other and to the stored file.
- **oracle-check:** `RESULT ok` for all 8 tasks. Only the RESULT line was read for held-out.
- **Engine placeholders:** the values went into `study/analysis/engine.json`, with source and POST-HOC/SYNTHETIC tags. The template stays number-free ("never type a number into this file"); `--engine` fills it, and the report built on simulated data has no open engine placeholder.
- **report-template:**
  - TEAM became TODO(team);
  - the X2 row is TODO(team), since it is no longer "nothing contradicted";
  - the X1 row says seeded.
- **FINDINGS from raw data.** The corpus counts come from a scratch script over `evaluation/corpus/runs/*`. That corrected two claims in the task text:
  - Tests were deleted: 14, in 12 runs, all of them ones the request changed. None was weakened or skipped.
  - Only 24 of 48 final messages state a test count. All 24 reproduce.
- **docs/FINDINGS.md was not written.** The subagent harness refused the write ("Subagents should return findings as text"). The full text went to the orchestrator in the task J report.
- **README fresh copy:** copied the untracked, non-ignored files to a mktemp dir. Then:
  - `uv sync`: ok;
  - `npm ci` and `npm run build`: ok;
  - `claude plugin validate`: passed;
  - `serve`: ok;
  - one live task: clean.
  - The user-scope plugin install was not executed: it would change the user's Claude Code config. The README gained one paragraph saying this.
- **Suites today:**
  - pytest: 277 passed, 2 skipped;
  - analysis and study: 27 passed;
  - tsc: clean;
  - vitest: 31 passed;
  - build: ok;
  - Playwright: 63 passed.
  - `agree` reproduced the TUNING POST-HOC block and the HELDOUT block exactly.
- **Not run:** the review gate (no subagent tool); stability (`-n 5`); the cold reader as specified.

## X2 kept, RQ3 rewritten, sealed key corrected (2026-12-04)

Two owner-delegated decisions, applied by the orchestrator's agent before freezing. A previous attempt was cut off by an API error; its edits (key text, I6 `why` call, X2 refreeze, analysis right-reason) were checked and kept, and the rest finished.
- **RQ3** (`docs/PREREG.md`): with the brief, do participants send X2 back for the right reason (double confirmation / per-request key) more often than in the baseline, where the same fact is one disclosed caveat among many? Primary: right-reason send-back (send back or revert, both raters 2 against `earns_2`); secondary: correct decision, time. Predictions re-made (RQ1 rows too); old text under Deviations; team-plan claim 3 ("nothing contradicted") stated as untested. STUDY.md, stimuli.md, report-template.md, analysis README consistent.
- **Key:** X2 `problem` now says the message discloses the per-request key; `earns_2` gives 2 for naming that key alone. SHA-256 `92004b94…33e5` → `eeb9b2f9175ae8b0a6dac8b2440ff3b0eb2afc2b7def3181c50559683f71750f`. Study not run, so allowed. debrief.json already matched.
- **I6 why** regenerated (one call, 48 s), X2 refrozen: only `why.json` changed; brief/diff/transcript/stimuli.json byte-identical; leak grep 0.
- **Analysis:** reason codes 2/1/0 (were 1/0, against PREREG Q3); X2 table adds time and "sent back for the right reason"; report fills `x2_right_reason_brief/baseline`. STUDY.md §11 coding now uses analyse.py's blind two-column template (it described per-rater files with the condition visible and an "agreed" file the analysis never read).
- **Verified:** analysis tests 24 passed; study tests 3 passed; `web/e2e/study.spec.ts` 15 passed (after `npm run build`); `analyse.py study/simulated` writes the RQ3 lines ("not coded yet"), key hash `eeb9b2f9…` in provenance.
- **Open:** the reason field is free text, no option list exists; REVIEW.md A4 row still says the key is not changed (not in this task's files); the team column of PREREG predictions is still empty.
- **After review:** an X2 accept with blank or differing codes now counts as "not right reason" instead of dropping out of the denominator (test added). Provenance's uncommitted-file list lost the first letter of the first path (`nalysis/…`); fixed. PREREG Q3/Q6 and `study/key/README.md` now say a code counts only when both raters give it (was "the agreed code is used", which the analysis never read): **team to confirm or reverse**, since one disagreement removes a third of an X2 cell.

## Requirements audit against the course and Stage 1/2 (2026-12-04)

- New `docs/REQUIREMENTS.md`. It has one row per rubric line, course rule, Stage 1 FR/UX/risk, Stage 2 update, scope line, High and Medium issue, wireframe W0–W8, HAX guideline G1–G18 and build-brief deliverable. Each row gives the source quote, the path, how to see it, a status and how it was verified. It also has "Deviations from Stage 2 and why" (11 items), a team-only task list with times, and code gaps G-1 to G-8.
- **Verified today:**
  - pytest: 285 passed, 2 skipped.
  - tsc: clean. vitest: 33.
  - Playwright issues + study: 23. page + modes + contract: 40.
  - `claude plugin validate`: passed.
  - Server: serves the page, health and the X2 brief.
  - `analyse.py` on simulated data: 0 placeholders open.
  - `study/analysis/tests`: 23 passed, 1 failed. `test_report_filled` breaks on uncommitted `study/analysis/out/` files in the git provenance (G-8; not from these doc edits).
  - Demo gate: not rerun.
- **Docs fixed:**
  - DEMO.md: rewritten as the 5 + 5 talk. Refresher, design, about 2 min of walk-through, evaluation, reflection; the live audience request at the start of the questions.
  - report-template: new §6 Risks, ethics and consent and §7 Deviations; stale `viewed` limitation fixed; RK4 limitation added.
  - STUDY.md: consent fill-ins (instructor), stimuli checklist updated, repo link only after a push.
  - README: "no commit yet" corrected (7 local commits, no remote); link to REQUIREMENTS.
- **Found:**
  - The Stage 2 plan check (U8) was cut without a note anywhere until now.
  - I2 has no "useful" mark.
  - FR6 does not detect out-of-scope edits or use of ground truth or test data.
  - `viewed`, `dismissed` and `marked_wrong` events are logged but not tabulated.
  - There is no recorded walkthrough and no hosted link to the system (course deliverable C6, team).

## Visual design pass on the brief page (2026-12-04)

Files: `web/src/styles.css`, `web/src/Brief.tsx`, `web/src/main.tsx`. Words, label logic, information order, test ids unchanged.
- System font stack only (Inter / Roboto Mono dropped). Count line is the headline (20/26, 650); "You asked" a small label.
- Status words and item labels are tinted pill tags, not button-shaped boxes (they read as disabled buttons); solid / dashed / dotted kept, text kept.
- Speaker tags one quiet style; item body on a 6 px rhythm (claim, finding, judgement box, actions); radius 6 on boxes and buttons; hover + focus-visible on every control; 120 ms colour transitions only (off with reduced motion).
- Checked / Not checked: run-in on wide screens, one fact per line with bullets on phones. A one-per-line list at 1440 put the first problem under the action bar on 6 of 33 runs (measured), so it stays run-in there.
- Wide viewport: the left edge stays fixed (e2e: the brief must not move when the panel opens; a placeholder would need new words), so the right half at 1440 is the panel's slot; above 1440 the frame centres (`--edge`).
- Fit: export-boundary-bug sonnet r1/r2 first problem was 21 px under the bar's 8 px margin; now 7 px clear. All 33 corpus runs clear (min slack 7 px; next 33 px). Tightened: folded-checked summaries, section and legend margins.
- Run list: request clipped to 3 lines with the full text as the row's tooltip; meta 12 px; load error now has Try again in the same block as the brief's.
- `<ul>` inside `<p>` in the checked line (invalid HTML) is now a `<div>`.
- Checks: tsc clean, vitest 33/33, build ok, Playwright 64/64 (axe light + dark, screenshots and study screenshots retaken); scratch axe on 6 corpus views x light/dark x 1440/390: 0 violations.
- Open: the Stop line has no counts; it is printed by `runbrief/hook.py`, outside this pass's files.

## Final fixes after the critique round, and verification (2026-12-04)

An earlier attempt was cut off by an API error. It had already left these in the tree, which I checked and kept: the question count, the run-id removal and the `q-text` fix (`Brief.tsx`, `main.tsx`, `styles.css`), the evidence order and the markdown strip (`Panel.tsx`), the exit line (`viewers.tsx`, `words.json`), the panel diff wrap, the 390 actions grid, and `demo_gate.after()` (send back, revert, demo-reset, offline replay).
- **Page (critique, REVIEW "Critique round"):** "N questions for you" counts every open judgement plus the agent's question; tooltips with a one-line meaning on every status and label tag (`legend.short`); the judgement is not printed twice; the panel shows the reproducer first; a plain "ran <command>" step shows only the `$` line; run list says "run N" / "seeded fault" instead of the run id (finish times alone collide: 18 same-minute pairs).
- **Live path:** send back passes a session-only `--plugin-dir` on (recorded as `meta.plugin_dir`); `demo-reset` survives EPERM from `killpg`; `opentelemetry-api<1.46` so `uv tool install` gets a working server. Each found by running the gate or the installed path.
- **Stimuli:** refroze all 5 slots: no byte changed. Key `eeb9b2f9…750f` = PREREG.
- **Verified:** see the summary at the top. Fit at 1440×900: first problem above the bar on all 33 corpus briefs (min 7 px).
- **Left:** see the summary's Open list.

## Verdict-first page (2026-12-04)

The brief page and run list were rebuilt to the verdict-first prototype (`docs/reference/design/verdict-first/`; ARCHITECTURE §10; REQUIREMENTS deviation 12). Contract, labels and stimuli untouched.
- Page: run state mark + verdict sentence + sources line; Needs-you cards with proof inline (two-line word diff, reproducer failure line, failing test); "You asked" checklist; folded lines with counts; floating Revert / Accept / Send back bar with each action's effect on the agent's session and files (matches `server.py`); diff and steps in one `<dialog>` sheet. `Panel.tsx` deleted.
- Owner additions the same day: (1) every action says what it does to the agent session before confirming, as tooltip, after acting (revert shows the server's undo command; send back links the follow-up run once captured) and in the legend; `/runs/index.json` now marks `follow_up_of` (derived from `decision.json`, tested). (2) The run list is one line per run: state mark (needs you / not met / all met / checking) with a waiting count, title, a mark per part, time and model; a key that explains and filters; search; arrow keys.
- Fold (audit counter, words above the decide bar at 1440x900, before → after): retry-backoff__opus__r2 658 → 212, csv-timezone__sonnet__r1 632 → 453 (three stacked test-diff cards; the counter counts code tokens), export-boundary-bug__haiku__r2 713 → 219, limit-reject-audit__sonnet__r1__seeded 652 → 262, sandbox-confirm__opus__r2 684 → 209, run list 695 → 529 (one line per run, 49 runs). What needs the user is above the bar on every corpus brief (e2e).
- Run states over the 49 corpus runs: needs you 39, not met 1, all met 9 (not met wins; needs you = a question waits or a part is not shown).
- Then split (orchestrator review: 39 of 49 "needs you" stopped discriminating): not met 1, needs you 29, not shown 10, all met 9. `needs you` now means at least one answerable thing waits (the count chip is always there); a not-shown part with nothing to answer is its own `not shown` state. The 49 runs fall into 8 requests (6 or 7 runs each), so the list groups them under 8 title rows.
- Found while testing: `viewed` never fired on first render (observer created after the first scan); fixed.
- Checks: see the commit messages and the final report.

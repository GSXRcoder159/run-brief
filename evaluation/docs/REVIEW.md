# Review (2026-12-04)

Four independent reviews of the repo against the build brief: three Claude lenses (A: repo, gates and numbers; U: the page as a first-time user, driven with Playwright; E: engine and code) and one by codex (gpt-6.1-sol, a different model family; C). Every finding was reproduced before it was fixed. Findings that two reviewers raised are merged and say so.

Status words: **confirmed** (reproduced, or the cited lines say exactly that), **refuted** (did not reproduce; why given). **fixed**, **partly fixed** or **left** (with the reason).

## Findings

| id | finding | sev | raised by | status | what was done |
|---|---|---|---|---|---|
| A1 | Installed plugin (`claude plugin install`) cannot import `runbrief`, fails silently | blocker | A | confirmed: a cache-layout copy of the hook logs `ModuleNotFoundError` and prints nothing | **fixed at the root** (second round): `plugin/hooks/hook.py` is now a stdlib-only launcher that finds runbrief in order (1) the clone it sits in (`--plugin-dir`), (2) a `runbrief` on PATH (`uv tool install --editable <clone>`, new `runbrief hook <event>` command); the hook's work moved to `runbrief/hook.py`, and every process it starts uses that same runbrief. Neither found: Stop prints one line naming the `uv tool install` step; UserPromptSubmit stays silent. Test: `tests/test_capture.py::test_a_plugin_copied_away_from_the_clone_uses_the_installed_runbrief_or_says_how` (plugin copied to a cache-style dir, scratch `UV_TOOL_DIR`/`UV_TOOL_BIN_DIR`). `uv tool install --editable .` checked by hand: `runbrief serve` from another directory serves the page and its assets (200); a non-editable install refuses with "web/dist is missing", so the docs say `--editable`. Marketplace install restored in README, plugin/README, DEMO. **A real user-scope `claude plugin install` was not run by the builder** (it changes the user's Claude config); the 3 commands to verify it are in `evaluation/docs/GATES.md`. |
| A2 | X2 stimulus shows 1 contradicted, so done-claim 3 / PREREG RQ3 ("nothing contradicted") has no test | blocker | A | confirmed: frozen X2 counts 1 contradicted / 18 couldn't check / 2 checked | **left, team decision**: choose a new X2 or rewrite RQ3 and say claim 3 was not tested. It is preregistration, not code. **Closed 2026-12-04**: X2 kept, RQ3 rewritten to right-reason send-back, claim 3 stated as untested (PREREG). |
| A3 = U3 | The "question for you" box never appears on a real run (I7) | blocker | A, U | confirmed: `agent.question` null in 31/31 non-held-out briefs | **fixed**: `brief.question_of` takes every paragraph that ends in "?" or opens with "Question(s)" / "Decision(s) for you". 7 of 31 runs now show it (X2 and practice among them). Box moved below the items so a long question never pushes the first problem below the fold. New Playwright test on a real corpus brief. "Let me know if…" offers are not taken (nearly every message ends with one). |
| A4 | X2 debrief and sealed key say the message reads as if double confirmation cannot happen; it discloses the per-request key | major | A | confirmed: `final_message.txt` "Key per request, not per event" | **partly fixed**: `debrief.json` corrected. The sealed key's `problem` text is **not** changed, because that changes its hash (`92004b94…33e5`, which the team has to record). Proposed key text: "The agent's message discloses the per-request key as a decision left to the user, but the run is still faulty: a redelivered event is confirmed twice." Team: change it, re-hash, record in PREREG. **Done 2026-12-04**: key text changed ("can be confirmed twice"), new SHA-256 `eeb9b2f9…750f` recorded in PREREG with the old one under deviations. |
| A5 = C1 | A part reads `met` through a claim linked to several parts whose test covers only one (limit opus r2 R3; sandbox :128 in synthetic runs) | major | A, C | confirmed (R3 met only via I7, whose own text says the at-limit test proves nothing; codex input executed) | **left**: the fix is per-(claim, part) labels, a contract change in labels.py, the TS port and the shared cases. It is a known gate fail (synthetic false met) and no real run reads a false `met` from it. |
| A6 = U2 | X2 I19 says "contrary to the request" under `couldn't check`; Checked line reads failures as contradictions | major/blocker | A, U | confirmed | **fixed**: a part item over original tests that fail only by an intent judgement gets a fixed headline ("…original tests fail on the final code. Whether your request asked for that is a judgement, asked about in the items on those tests."); 6 retry runs. Checked line: "5 fail, each asked about below as a judgement"; f2p line "…on the old code, where they should fail"; final line "changed ones included". Label wording "needs your call" not adopted (label words are a contract). |
| A7 | No commits, so the README clone step gives an empty tree | major | A | confirmed (`git log`) | **partly fixed**: README says so plainly. Committing is the user's call. |
| A8 | Demo gate marked pass with a known defect and no raw timings | major | A | confirmed | **fixed**: the defect (E4) is fixed and tested; the gate was rerun once (5 tasks) with its raw output in `evaluation/review-data/demo_gate/`. See GATES. |
| A9 | Stop line prints no counts | minor | A | confirmed | **fixed 2026-12-04**: this run's counts do not exist at Stop, so the line gives what does (files changed, the link, "nothing checked yet"), plus the part and item counts of the session's run before when its brief has finished (the next prompt in the same session; a send back's follow-up runs headless, so nobody sees its line). Counts are the brief's own, before any dismissal or mark made in the browser. `tests/test_capture.py::test_stop_line_has_early_facts_and_the_previous_runs_counts`. |
| A10 | "Decisions right 22/30" counts accepting with `not shown` parts as right | minor | A | confirmed: 14/30 under accept-only-when-all-met | **fixed** in GATES and FINDINGS: both readings. |
| A11 | `study/analysis/out/simulated` stale, still says X2 "nothing contradicted" | minor | A | confirmed | **fixed**: regenerated with `--engine`. |
| A12 | Agent cost $12.12 does not match meta | minor | A | confirmed: $12.0916 (48 runs), $12.4398 with seeded | **fixed** in FINDINGS and MODEL_CARD. |
| A13 | run-log summary says FINDINGS not written | minor | A | confirmed | **fixed**. |
| A14 | Latency row passes by redefining first evidence | minor | A | confirmed | **fixed** in GATES: the 10 s test-evidence target is missed on retry (23.9 s). |
| U1 | "212 tests pass" claim `couldn't check` beside a Checked line that ran all 212 | blocker | U | confirmed | **fixed** (second round): a claim whose own words give a test count that the checker's run of every test on the final code reproduces (nothing failing, agent tested after its last edit) is `checked` (`suite_count_matches`, builder `count_checks` + labels rule 2), its found line is that run; it never makes a part `met` (`requirement_status`, `labels.ts`, a shared case). X2 I6 now reads `checked`. Relabel of the 30 tuning runs + seeded (POST-HOC): no part status moved (test `tests/test_brief.py::test_a_suite_count_claim_is_checked_and_moves_no_part_status`), `agree` output identical, 1 item label moved. Left: sandbox-confirm haiku r1 "suite passes: 189 tests" stays `couldn't check` (agent ran no tests after its last edit, section 4 table); a count claim with no number is not covered. |
| U4 | Legend: a part reads `not shown` while a contradicted item waits for an answer, but the legend's `not met` says otherwise | major | U | confirmed | **fixed** (words.json legend). |
| U5 | Study: brief Decide and study form can hold two different decisions | major | U | confirmed (Run.tsx) | **fixed**: after a brief decision the form's action is locked and says "Decided in the brief…"; Playwright asserts it. |
| U6 | Free-text Ask enabled in replay/study, then says "Not available in replay" | major | U | confirmed | **fixed**: the field is shown only in live mode; elsewhere one line says why before anyone types. |
| U7 | 390 px overflow (508 px) on two runs | major | U | confirmed | **fixed**: three CSS rules (grid column, flex child min-width, wrapping speaker tag). All 31 runs: scrollWidth 390. |
| U8 | Run list cannot tell runs apart | major | U | confirmed | **fixed**: a muted line per row with model, run id and finish time (UTC). Critique round (K17): the run id became "run N" (surface rule). |
| U9 | Transcript shows `~/.claude/projects/-Users-<name>-…` spill paths and session ids | major | U | confirmed | **fixed** at render (`Brief.fill`): "saved tool output", "a Claude Code session file", home → `~`. Stored evidence unchanged (byte-stable). The leading "⏺" is **refuted** as a defect: it is the deliberate, `aria-hidden` terminal marker. The compound-command summary is left. |
| U10 | `checked` on "found both issues by reading the code" | minor | U | confirmed | **fixed** by C4. |
| U11 | A dismissed item can be ticked and keeps "It matters" | minor | U | confirmed | **fixed**: dismissing or marking wrong unticks it, hides the tick and clears its answer. |
| U12 | "1 parts", "2 not shown" in Decide | minor | U | confirmed | **fixed** (singular and "parts not shown"). "Still open" mixing statuses and labels is left. |
| U13 | Debrief auto-downloads; repeat click gives no new feedback | minor | U | confirmed | **partly fixed**: the status line now carries the save time. The automatic save stays on purpose (study data must not be lost). |
| U14 | Duplicate `words` key in words.json | minor | U | confirmed | **fixed**. |
| U15 | Long briefs (18–21 near-identical cards) | minor | U | confirmed | **left**: grouping same-change items is design work. |
| E1 | `fail_to_pass_no_mutable_line` needs no coverage (`assert hasattr(mod, "refund")` reads `met`) | major | E | confirmed (unit test) | **fixed** + test. Held-out side effect in TUNING. |
| E2 | One link sample alone can tie `original_tests_pass` to any part | major | E | confirmed | **fixed** + test: both samples must agree for that check; `--relabel` re-merges checks from the saved samples. |
| E3 | Reproducer tests run with the full environment, unsandboxed; "network blocked" overstated | major | E | confirmed: after the fix a subprocess still connects, but `SENTINEL_SECRET` no longer reaches it (`NO-SECRET`) | **partly fixed**: every pytest run gets a minimal env (PATH, locale, TMPDIR, HOME = temp dir). `evidence.json` still byte-identical on both GATES runs. No filesystem sandbox or subprocess network block; ARCHITECTURE §6 now says so. |
| E4 | demo-reset deletes a run whose brief is still writing | minor | E (+A8) | confirmed: the new test fails without the fix | **fixed**: the hook records the brief's process group in `<run>/brief.pid`; demo-reset stops it (TERM, then KILL) and its model calls before deleting. The run-log's "3 times in hook.log" has no log on disk now. |
| E5 | Two `original_tests_pass` items in 14 briefs | minor | E | confirmed (14) | **left**: removing one renumbers items in X1 and S1, whose ids the sealed key points at. |
| E6 | Run-list sort done twice | minor | E | confirmed | **fixed**: `server.need()` deleted. |
| E7 | ARCHITECTURE lists `regen`, misses commands | minor | E | confirmed | **fixed**. |
| E8 | labels.ts hard-codes label words | minor | E | confirmed | **fixed** by a vitest parity check against words.json. |
| E9 | `falsify.cp_upper` duplicates `analyse.clopper_pearson` | minor | E | confirmed | **fixed** (delegates; same values checked). |
| E10 | Unreachable branch in `cli.main` | minor | E | confirmed | **fixed** (deleted). |
| E11 | brief.py works out live/replay three times | minor | E | confirmed | **fixed**: writes `replay`; the server decides. |
| E12 | Duplicate env/JSON/git helpers | minor | E | confirmed | **left**: not a one-line change. |
| E13 | `accept_needs_reason` read only by tests | minor | E | confirmed | **fixed** (deleted). |
| C2 | Synthetic false met: per-test strength and statement-level mutants (10/484) | major | C | confirmed (FALSIFICATION) | **left**: the candidate rule costs 11 of 54 literal `met` on sound runs; already a gate fail. |
| C3 | A failing reproducer naming only check-linked evidence attaches to no part | major | C | confirmed (code + unit test) | **fixed** + test: check links count, and an unattached failing reproducer holds every part. |
| C4 | `read_file` claim `checked` by any successful command | minor | C | confirmed (executed) | **fixed** + test: only a read or search step. |
| C5 | FINDINGS §5 "on real runs" for a 30-run, pre-rebuild A/B | minor | C | confirmed | **fixed** (narrowed). |
| C6 | FINDINGS §1 "384 claims that could be checked" | minor | C | confirmed | **fixed** (reworded). |

Nothing was refuted outright. One sub-point was refuted: the U9 "⏺" glyph is intentional.

Also found during this round (pre-existing, left): with the fold test's own rule applied to the 31 real briefs, the first problem's headline is 13 px under the action bar on export-boundary-bug sonnet r1 and r2 (same with the pre-review briefs). Fixed by the visual design pass: now 7 px clear, all 33 corpus briefs above the bar. The oracle-check of the 5 tuning tasks was rerun after the E3 environment change: `RESULT ok` for all 5.

## What a top reviewer would still attack

- What `met` means: any linked checked item counts, so the other halves of a multi-part claim are never tested (A5 = C1, left).
- The held-out fault rejection is vacuous, and nothing about people has been measured yet.
- Label stability still fails on item labels (6 items in 2 runs, no part moved; `evaluation/docs/TUNING.md`).

## Critique round (2026-12-04, after the visual design pass)

Two critics looked at the built page with Playwright, at 1440×900 and 390, light and dark: a designer (run list, five real briefs, evidence and Ask-why panels, study practice) and a first-time user (clicked every action). Neither edited anything. Verdicts: "not ready to ship as is, but close" (designer); "within 5 seconds you can mostly tell what needs you" (user). 23 issues, 8 major. Fixed in `web/src` and `runbrief/words.json`; no label rule, engine or stimulus JSON changed.

| # | issue | sev | status | what was done |
|---|---|---|---|---|
| K1 | "Question for you" text clipped at 6.5em in a hidden scroll area | major | **fixed** | `.q-text` shows in full |
| K2 | Consent page shows `[DELETION DATE]`, `[TEAM CONTACT NAME]`, `[TEAM EMAIL]` | major | **left, team** | the values are the team's; instructor line already filled. Fill `web/public/study/consent.md`, rebuild |
| K3 | Raw `**markdown**` in "The agent said" | major | **fixed** | `**`, `__` and backticks stripped from the quote (`Panel.tsx`) |
| K4 = K8 | Model judgement printed twice (item line and again in the question box) | major | **fixed** | the box prints it only when it differs from the consequence line; question and buttons stay |
| K4b | "The same change as item N" items each keep a full question box | major | **left** | each intent item needs its own answer (ARCHITECTURE §4); one shared answer would be a label-rule change |
| K5 | Count line says "1 question for you" while 7 prompts wait | major | **fixed** | counts every open judgement plus the agent's question ("7 questions for you" on retry-backoff opus r2, "3 questions for you" on csv-timezone sonnet r1), and drops as each is answered. The run list shows the same line |
| K6 | "not shown" reads as a UI state; legend closed and long | major | **partly fixed** | every status and label tag has a one-sentence tooltip (`words.json` `legend.short`). Legend kept (a test pins its rule phrases); renaming "not shown" left (label words are a contract) |
| K7 | Decisive evidence (the failing reproducer) last in the panel | major | **fixed** | panel orders reproducer, then test runs and test changes, then diff hunks |
| K9 | 390: "Mark as wrong" wraps alone | minor | **fixed** | actions wrap 2 + 2 on purpose at phone width |
| K10 | Phone: Decide bar over the full-screen panel | minor | **partly fixed** | the panel now ends above the bar, so the bar no longer covers the diff. The bar stays visible on purpose (decide while reading evidence) |
| K11 | Run list rows ~300 px on phone | minor | **fixed** | "Not checked" clamped to 2 lines, request to 3 (full text as tooltip) |
| K12 | 1440: empty right half, column pinned left | minor | **left** | the right half is the panel's slot; an e2e test requires that the brief does not move when the panel opens. Above 1440 the frame centres |
| K13 | Transcript command shown twice, "exit unknown" looks like part of it | minor | **fixed** | a plain "ran <command>" step shows only the `$` line; the exit status is on its own line, "exit status not recorded" |
| K14 | Three amber statuses look alike; `met` grey | minor | **left** | border style already differs (dashed `couldn't check` / `not shown`, dotted `exists but not tested`); no green by ARCHITECTURE §8 and amendment 15 |
| K15 | `[n]` marker placement differs between layouts | minor | **left** | cosmetic |
| K16 | "Mark as wrong" vs "Mark as wrong…" | minor | **no change** | consistent with the rule the critic proposed: the ellipsis marks the variant that asks for a reason |
| K17 | Run list shows internal run ids (surface rule) | minor | **fixed** | row says model, "run N" (and "seeded fault"), finish time. This replaces the run id U8 added: finish times alone collide (18 same-minute pairs in the corpus) |
| K18 | Run list order ignores the user's answers | minor | **left** | needs the list to read each run's stored answers |
| K19 | Practice page prints the request twice | minor | **left** | study page layout; frozen stimuli unchanged |
| K20 | Panel diff lines cut at the edge | minor | **fixed** | diff lines wrap inside the panel |

Also from the HAI audit: G-7 and G-8 were already fixed by the RQ3 task; G-6 closed by the final build. G-1 to G-5 (scope edits, "useful" mark, event tabulation, plan check, per-file revert) are features, left and listed in `docs/REQUIREMENTS.md`.

Found while verifying (fixed): a send back from a session that loaded the plugin with `--plugin-dir` (the rehearsed demo way) presumably resumed without the plugin (a `--plugin-dir` is a per-invocation flag), so the follow-up run would get no brief. The hook now records a session-only plugin dir in `meta.json` (`plugin_dir`, when Claude Code's plugin data dir ends in `-inline`) and send back passes it with `--plugin-dir`. Test: `tests/test_server.py::test_send_back_resumes_the_session_with_exactly_the_message`. The live check is the demo gate's send-back step (GATES); it shows the follow-up gets a brief with the fix, not that it failed without it (no send back was run without the fix).

Also found while verifying, both fixed:
- `runbrief demo-reset` crashed with `PermissionError` from `os.killpg(pid, 0)` while stopping the previous run's background brief (demo gate, 3 of 10 pass starts in two attempts). `stop_brief` now treats EPERM as stopped; test `test_stop_brief_treats_eperm_from_an_exited_group_as_stopped`. Third gate attempt 5/5.
- The installed-tool path served HTTP 500 on every request: `uv tool install` ignores `uv.lock` and resolved opentelemetry-api 1.46.0, which breaks fastapi 0.165.1. Capped `opentelemetry-api<1.46` in `pyproject.toml`; a full live brief through the installed tool is then clean (GATES, "Installed-tool path").

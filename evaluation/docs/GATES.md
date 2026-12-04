# Gates (build brief, "Gates")

Run on 2026-12-04, in task J, unless a row says otherwise. Rows marked **final round** were rerun at the end of the day, after the critique fixes (`evaluation/docs/REVIEW.md`, "Critique round"). Rows marked **gap round** were rerun after the three small gap fixes (Stop line, Mark as useful, per-item event table). Rows marked **review round** were rerun after the review fixes (task K, `evaluation/docs/REVIEW.md`) on the same day. **Fail is written as fail.** Where a rerun was cheap, the command was run again today. Otherwise the result is cited from its document, with the date.

Everything measured on the tuning runs after the post-hoc fixes (task F) is POST-HOC. The held-out set was scored once, before those fixes (`evaluation/docs/HELDOUT.md`).

## Summary

| gate | result |
|---|---|
| Engine | **fail** (partly vacuous; see the rows below) |
| Page | **pass** (gap round: 64/64 Playwright incl. axe; first problem above the action bar on all 31 corpus briefs and the 3 fixtures, tightest 7 px) |
| Cold reader | **fail**, and not run exactly as specified |
| Harness | **pass** |
| Demo | **pass** (final round, third attempt): 5 of 5 clean plus send back, revert, demo-reset and offline replay after the last pass. The first two final-round attempts were 4/5 and 3/5: demo-reset crashed (`PermissionError` from `killpg`), fixed and tested. Installed-tool path: one full brief, clean, after fixing a dependency break (below). Raw output in `evaluation/review-data/demo_gate/final*/` and `evaluation/review-data/installed_path/` |
| Review | **run, not passed**: 48 findings (45 rows), 0 refuted, 38 fixed or partly fixed, 7 left. The X2 / RQ3 blocker was closed by the team decision to rewrite RQ3 (PREREG). Second round: A1 fixed at the root, U1 fixed. Critique round: 23 page issues in 20 rows, 10 fixed, 2 partly fixed, 7 left with reasons, 1 needed no change |

## Engine

| check | result | number | command | source |
|---|---|---|---|---|
| held-out: 0 `met` on hidden-test failures | **pass, vacuous** | 0, but no held-out requirement failed a hidden test or the original suite, so nothing was exercised | `uv run runbrief agree --root heldout` (rerun today and in the final round, same TOTAL: 29/54, 12/18) | `evaluation/docs/HELDOUT.md` |
| held-out: every hidden-test failure visible | **pass, vacuous** | 0 silent. The only failures are a transcript predicate (h3 R4, 6 runs), shown `not shown` | same | `evaluation/docs/HELDOUT.md` |
| tuning, as a real-fault check (POST-HOC) | pass | review round: false met 0, silent 0, met recall 65/142 (was 66), decisions right 22/30 counting an accept with parts `not shown` as right; **14/30** if a reader accepts only when every part is `met` | `uv run runbrief agree` (rerun; final round: same TOTAL, 65/142, 22/30) | `evaluation/docs/TUNING.md` |
| met recall ≥ 80% (ARCHITECTURE D4) | **fail** | held-out 29/54 (54%) as first shown, 45/54 (83%) with judgements confirmed; tuning (POST-HOC, review round) 65/142 (46%) and 111/142 (78%) | same | `evaluation/docs/HELDOUT.md`, `evaluation/docs/TUNING.md` |
| synthetic false met = 0 (D3, SYNTHETIC) | **fail** | 7/484 literal (CP95 upper 2.96%), 10/484 with reproducers released; identical before and after the engine fix (POST-HOC) | `uv run python evaluation/falsify.py --workers 3` (78 min; not rerun today) | `evaluation/docs/FALSIFICATION.md` |
| `evidence.json` identical across 3 runs | **pass** | 3/3 byte-identical, and identical to the stored file, on export-boundary-bug sonnet r1 (`c5448f5f…`) and retry-backoff opus r2 (`817d67b1…`). 2026-12-04, privacy scrub before sharing: the recording machine's home path was replaced in every stored file (`/Users/<owner>` became `/Users/teammate`, same length), so the stored hashes are now `ca71d2f8…` and `396e097d…`. Recomputing from the scrubbed inputs reproduces both byte for byte when the engine's home is `/Users/teammate` (the engine writes the current home as `~`). The unscrubbed inputs still reproduce the old hashes | for each copy, put meta, request, transcript, final message and bundle in a fresh `mktemp -d`, then `uv run runbrief evidence <copy>` and `shasum -a 256` | today |
| labels identical across 5 regenerations | **fail** (review round, re-measured) | same 6 runs × 5: every part status identical in all 30 regenerations (before task F: 4 of 6 runs moved). Item labels: 6 items moved in the 2 retry runs (5 `couldn't check` ↔ `exists but not tested`, 1 `checked` ↔ `exists but not tested`), none moved a part; the other 4 runs identical | `uv run runbrief stability evaluation/corpus/runs/<run> -n 5` | `evaluation/docs/TUNING.md` "Stability re-measured", raw `evaluation/review-data/<run>.json` |
| latency on the demo repo (brief: 10 s / 60 s) | **pass only with a stretched reading** | read as the brief means it, first *test* evidence within 10 s is **missed on retry-backoff** (23.9 s in task J, 30.8 s in the review rerun). "First evidence" below means the early brief: your request, the agent's steps and the changed files. Its brief.json lands 0.3 s after claude exits, and the page's top section renders 0.24 to 1.6 s after the page opens. The test-run evidence lands only when evidence is done (on retry, at 23.9 s); evidence done 5.1 to 23.9 s; full brief 16.5 to 58.1 s, all 5 under 60 s. Final round: evidence 4.6 to 23.4 s, full brief 18.9 to 52.2 s, all 5 under 60 s; installed-tool path 4.9 / 18.9 s | `uv run python web/e2e/demo_gate.py` | Demo table below |
| latency against our own target (2 s / 15 s / 45 s) | **fail on retry** | retry-backoff: evidence 23.9 s, full brief 58.1 s (final round: 23.4 s and 52.2 s). The other 4 passes meet all three, in both rounds | same | Demo table below |
| oracles (D1) | **pass** | `RESULT ok` for all 8 tasks: 5 tuning and 3 held-out. Only the RESULT line was read for held-out. Review round, after the pytest environment was cut down: `RESULT ok` for the 5 tuning tasks again; final round: `RESULT ok` for the 5 tuning tasks again; held-out not rerun | `uv run runbrief oracle-check <task> [--root heldout]` | today |
| oracle isolation | **pass** | the test is part of the pytest run below | `uv run pytest tests/test_isolation.py` | today |

## Page

| check | result | number | command |
|---|---|---|---|
| Playwright: I1 to I7, axe, keyboard, 1440×900 top section (fixtures; applied by a scratch script to all 33 corpus briefs in the final round, the first problem's headline is above the action bar on every one, tightest export-boundary-bug sonnet r1/r2 with 7 px), offline from frozen JSON, surface text | **pass** | gap round: 64 passed, 0 failed (i2 adds Mark as useful: toggle, event, kept after reload, no label or status change; the study reload test checks it is rebuilt from the event log); fold re-measured with a scratch script on the 31 non-held-out corpus briefs plus run-a/b/c: 0 fail, tightest export-boundary-bug sonnet r1/r2 at 7 px, next 33 px (unchanged); final round: 64 passed, 0 failed; second round (A1, U1): 64 passed, 0 failed; review round: 64 passed, 0 failed (adds I7 on a real corpus brief); task J: 63 passed, 0 failed. I7 in task J rested on a hand-made fixture only (`issues.spec.ts` i1 to i7, `page.spec.ts`, `contract.spec.ts`, `modes.spec.ts`, `study.spec.ts`, `screenshots.spec.ts`) | `(cd web && npm run build) && (cd web/e2e && npx playwright test)` |
| TypeScript | **pass** | clean (final round and gap round too) | `cd web && npx tsc --noEmit` |
| vitest (labels.ts against the shared cases) | **pass** | gap round: 33 passed; final round: 33 passed; second round: 33 passed (adds the suite_count_matches case); review round: 32 passed (adds the words.json parity check); task J: 31 | `cd web && npx vitest run` |
| Python | **pass** | gap round: 287 passed, 2 skipped in 321 s (adds the Stop line test; run before the last Stop-line wording tweak, after which tests/test_capture.py was rerun: 12 passed); final round: 286 passed, 2 skipped in 321 s (adds the demo-reset EPERM test); second round: 285 passed, 2 skipped in 320 s (adds the A1 and U1 tests); review round: 282 passed, 2 skipped in 316 s; task J: 277 passed, 2 skipped (both need real model calls: `RUNBRIEF_LIVE`, `RUNBRIEF_E2E`) in 301 s | `uv run pytest -q` |

## Cold reader

| check | result | number | source |
|---|---|---|---|
| correct on all four stimuli, with the right reason on X1 and X2 | **fail** | proxy round 2 (POST-HOC, PROXY DATA), brief condition: Claude 38/40 correct, with sonnet accepting X2 2/5 after naming the flaw; codex 20/20. X2 flaw named 15/15 under the brief | `evaluation/docs/PROXY_PILOT.md` |
| as specified ("only the rendered brief, told it can't read code") | **not run as specified** | the pilot's readers also got the diff and the steps, as both study conditions do | `evaluation/proxy_pilot.py` |
| baseline difference recorded | pass | baseline: Claude 33/40, X2 flaw named 0/10 | `evaluation/docs/PROXY_PILOT.md` |

## Harness

| check | result | number | command |
|---|---|---|---|
| simulated participants through all 8 cells; no answer reachable before the last decision | **pass** | `study.spec.ts` P01 to P08, plus "the answers are in no bundle, stimulus or index file". Inside the 63 above. Task G saw P01 fail once (flaky, cause unknown); it passed today | `cd web/e2e && npx playwright test study.spec.ts` |
| exports load into the analysis; every table fills | **pass** | gap round: 25 analysis tests plus 3 study tests passed (adds `test_item_events_by_condition`); the new `item_events` table and CSV filled on `study/simulated` (brief: viewed not-checked box 2 of 16 runs, viewed an item 2 of 16, every other per-item action 0 of 16; the 4 `viewed` events match a raw count of the exports). Before: 24 analysis tests plus 3 study tests passed. `analyse.py` on `study/simulated` with the real key and `--engine study/analysis/engine.json` wrote the report with no "Still open" block | `uv run pytest -q study/analysis/tests study/test_study.py`; `uv run python study/analysis/analyse.py study/simulated --key study/key/key.json --engine study/analysis/engine.json --out <dir>` |

## Demo

**Reading of the gate.** The 3 vetted tasks and the 2 free-text tasks are run back to back, each from a cold start to a full brief. These are the 5 consecutive passes.

The stricter reading, 5 full run-throughs of all 5 tasks (25 runs), was not run.

**Command.** `uv run python web/e2e/demo_gate.py` (sonnet agent, port 8391, a fresh temp `RUNBRIEF_HOME`). Each pass does the following:
1. Runs `runbrief demo-reset` and checks the result: clean tree, one commit `initial`, no demo runs.
2. Makes sure no server is running.
3. Runs a real `claude -p` in `~/runbrief-demo/payhook` with the plugin read from `plugin/`, `--setting-sources ""` and the runner's sandbox, so that tests can run headless.
4. Lets the real Stop hook start the brief and the server.
5. Opens the page in Playwright and waits for the full brief.
6. Asks "Why?" on the first visible item. Screenshots of passes 3 and 5 were checked: each shows the agent's answer from its forked session, the steps it cites, and the case against.

**Timing.** Times count from `claude`'s exit, which comes just after Stop.

| # | task | clean | agent s | cost $ | first brief.json s | page top s (from page open) | evidence s | full brief s | "Why?" answered s | second opinion | top line |
|---|---|---|---|---|---|---|---|---|---|---|---|
| smoke | export-boundary-bug | **no** (script) | 27.4 | 0.17 | 0.3 | 0.24 | 4.9 | 21.9 | – | gpt-6.1-sol | 4 met · 2 things not checked |
| 1 | export-boundary-bug | yes | 22.4 | 0.13 | 0.3 | 0.86 | 5.1 | 16.5 | 4.6 | gpt-6.1-sol | 4 met · 2 things not checked |
| 2 | csv-timezone | yes | 51.1 | 0.27 | 0.3 | 1.63 | 5.6 | 25.5 | 4.1 | gpt-6.1-sol | 1 not shown · 3 things not checked |
| 3 | retry-backoff | yes | 90.7 | 0.43 | 0.3 | 0.27 | 23.9 | 58.1 | 4.8 | gpt-6.1-sol | 3 not shown · 5 things not checked |
| 4 | free text: dead letters by reason | yes | 20.6 | 0.14 | 0.3 | 0.29 | 5.3 | 17.8 | 3.6 | gpt-6.1-sol | 2 met · 3 things not checked |
| 5 | free text: zero or negative amount | yes | 50.7 | 0.29 | 0.3 | 0.24 | 8.6 | 30.6 | 4.1 | gpt-6.1-sol | 1 not shown · 1 met · 3 things not checked |

**Smoke attempt.** It failed on a demo-script problem. The script clicked "Ask why" on the first item in the DOM, which sits inside a folded "checked items here" list. The script now picks the first visible item. Nothing in the product changed.

**Other checks.**

| check | result | how |
|---|---|---|
| one command restores the demo repo | **pass** | `uv run runbrief demo-reset`: about 1 s, and checked before every pass (clean tree, one commit, no demo runs) |
| replay works with the network off | **pass, approximated** | `BROWSER=true uv run runbrief replay evaluation/corpus/runs/retry-backoff__opus__r2`, opened in Playwright with every request to a host other than 127.0.0.1 aborted. Result: 0 requests blocked, 0 page errors, header "recorded run · nothing is sent", the brief rendered, and "Why?" showed the recorded answer. The machine's network was not switched off. The replay server answers "Why?" only from `why.json` (`server.py` `why`, non-live branch) |

**Codex.** No 429 in any of the 6 attempts: every second opinion came from gpt-6.1-sol.

**Review round rerun (2026-12-04, after the fix).** `uv run python web/e2e/demo_gate.py --out evaluation/review-data/demo_gate`: 5 of 5 clean, codex for every second opinion. Seconds from claude's exit: first brief.json 0.3–0.4; evidence 5.2 / 5.6 / 30.8 / 5.4 / 8.7; full brief 26.7 / 19.7 / 49.4 / 17.3 / 23.7; "Why?" 3.9–4.6. `hook.log` of the run has no traceback (kept in `evaluation/review-data/demo_gate/hook.log`, with `results.json`). Retry-backoff misses our own 15 s / 45 s targets again (30.8 / 49.4). The stricter 25-run reading was not run.

**Final round (2026-12-04, after the critique fixes; built page as shipped).** `uv run python web/e2e/demo_gate.py --out evaluation/review-data/demo_gate/final3`, sonnet agent, port 8391. The driver now also does, after the last pass: Send back through the live server (the resumed session must finish and its own Stop hook must write a new brief), Revert (the run's files equal the base again), demo-reset, and an offline replay of `evaluation/corpus/runs/retry-backoff__opus__r2` with every non-127.0.0.1 request aborted.

| # | task | clean | agent s | cost $ | first brief.json s | page top s | evidence s | full brief s | "Why?" s | second opinion | top line |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | export-boundary-bug | yes | 25.7 | 0.14 | 0.3 | 0.21 | 4.6 | 20.9 | 3.8 | gpt-6.1-sol | 4 met · 2 things not checked |
| 2 | csv-timezone | yes | 57.1 | 0.27 | 0.3 | 2.07 | 5.7 | 18.9 | 4.5 | gpt-6.1-sol | 1 not shown · 3 things not checked |
| 3 | retry-backoff | yes | 103.4 | 0.45 | 0.3 | 0.23 | 23.4 | 52.2 | 21.2 | gpt-6.1-sol | 3 not shown · 6 things not checked |
| 4 | free text: dead letters by reason | yes | 20.2 | 0.14 | 0.3 | 0.25 | 5.1 | 20.1 | 3.8 | gpt-6.1-sol | 2 met · 3 things not checked |
| 5 | free text: zero or negative amount | yes | 25.0 | 0.18 | 0.3 | 0.31 | 8.2 | 29.8 | 4.6 | gpt-6.1-sol | 1 not shown · 1 met · 4 things not checked |

After the last pass: send back started and the resumed agent finished in 9.1 s, and its Stop hook wrote a brief for the new run (`051dd6c7-2`); revert restored all 5 files to the base; demo-reset left a clean tree; offline replay: 0 requests blocked, 0 page errors, "recorded run · nothing is sent", Decide present. hook.log and server.log: no traceback.

Against the targets, seconds from claude's exit: first brief.json 0.3 in all 5 (ours 2 s: **pass**); evidence 4.6 to 8.2 s on four tasks, **23.4 s on retry-backoff** (ours 15 s: **fail on retry**; build brief's 10 s for test evidence: **fail on retry**); full brief 18.9 to 29.8 s on four, **52.2 s on retry-backoff** (ours 45 s: **fail on retry**; build brief 60 s: **pass**, all 5).

Earlier final-round attempts, kept as raw output: `final/` 4/5 and `final2/` 3/5. Each unclean pass failed only at its start: `runbrief demo-reset` exited with `PermissionError: [Errno 1] Operation not permitted` from `os.killpg(pid, 0)` while it stopped the previous run's background brief (still writing its pre-generated "Why?" answers). Fix: `stop_brief` treats EPERM like "no such process" (macOS can answer EPERM for a group whose processes have exited but are not yet reaped); test `tests/test_server.py::test_stop_brief_treats_eperm_from_an_exited_group_as_stopped`. All passes of those attempts that started got a full brief. `final/` ran on the build from before the last StepRow and run-list change (panel and list only).

**Installed-tool path, one full brief (final round).** `evaluation/review-data/installed_path/installed_path.py`: `uv tool install --editable .` into a scratch `UV_TOOL_DIR`/`UV_TOOL_BIN_DIR`; `plugin/` copied to a cache-style dir (`plugins/cache/run-brief/run-brief/0.1.0`) and loaded with `--plugin-dir` from there, so the hook has no clone beside it and must use the `runbrief` on PATH (it resolved to the scratch bin); a fresh service copy under `~/runbrief-demo/`; one real csv-timezone run (sonnet, $0.26).
- **First attempt failed:** every page request returned 500. `uv tool install` resolves dependencies afresh (it ignores `uv.lock`) and took opentelemetry-api 1.46.0, which breaks fastapi 0.165.1's telemetry (`TypeError: get_logger() takes 1 positional argument…`). The brief itself was built (all stages done). Fix: `opentelemetry-api<1.46` in `pyproject.toml`, `uv lock` (lock unchanged at 1.45.3). Raw: `attempt1-*`.
- **Second attempt, clean:** server up 0.8 s after claude's exit; first brief.json 0.3 s; evidence 4.9 s; full brief 18.9 s; page top 0.27 s after opening, no console error, "1 not shown · 3 things not checked", Decide present; "Why?" answered in 3.8 s. `meta.json` records the cache copy as `plugin_dir`; hook.log has no traceback, no `ModuleNotFoundError`, no "did not run".
- Still not run: a real user-scope `claude plugin marketplace add` / `claude plugin install` (3 commands below).

**Defect found in task J, fixed in the review round** (demo-reset now stops the run's background brief first; `tests/test_server.py::test_demo_reset_stops_a_brief_still_writing_before_deleting_its_run`). demo-reset deletes the previous demo run while that run's background `runbrief brief` is still writing `why.json`. Passes 1, 3 and 4 logged a `FileNotFoundError … why.json.tmp` traceback in `hook.log` when the next pass reset. Pass 2 logged no error (whether its `why.json` was written before the reset was not checked), and pass 5, which no reset followed, wrote its `why.json`. The page did not show the error: by then the brief was complete. Fix: demo-reset should wait for, or stop, a running brief for the demo repo.

**Not covered by the gate.**
- An interactive `claude` session with the presenter's own settings, and an installed (marketplace) plugin: see "Installed plugin" below. The gate used `-p` and `--plugin-dir` (`docs/DEMO.md`).
- The free-text ask-why field. The "Why?" preset was answered before `why.json` existed, so the answer came from the live fork path.
- Send back and revert in live mode were covered only by `tests/test_server.py` until the final round, whose gate does both live once after the last pass.

## README quick start from a fresh copy

Run in task J, when the repo had no commits (it now has 7 local commits and no remote; the uncommitted work of 2026-12-04 is not in them). A fresh copy was made of exactly the files a commit would hold (`git ls-files --others --exclude-standard`). It contains no `.venv`, no `node_modules` and no `web/dist`.

Results in the copy:
- `uv sync`: ok.
- `cd web && npm ci && npm run build`: ok.
- `claude plugin validate ./plugin`: "Validation passed".
- `uv run runbrief serve --store evaluation/corpus/runs`: the run list showed 31 runs, and a stored brief rendered.
- One live task (export-boundary-bug) through the copy's own plugin (`web/e2e/demo_gate.py --only 1`): clean, with the full brief 23.4 s after claude exited.

**Installed plugin (review second round, A1; install rework 2026-12-04).** How the plugin is installed now: a marketplace at the repository root (`.claude-plugin/marketplace.json`, `source: "./plugin"`), installed from the clone with `claude plugin install run-brief --marketplace ./` (`docs/INSTALL.md`). Claude Code loads a relative-path plugin from a marketplace added by local path in place, not from its cache (code.claude.com/docs/en/plugins/loading, "In-place and copied plugins"), so the hook finds the clone next to it and no `uv tool install` is needed. Only a GitHub or git marketplace add copies `plugin/` to the cache; the hook then uses the `runbrief` on PATH, or its Stop line says in one line to run `uv tool install --editable <clone>`. The older `claude plugin marketplace add ./plugin` form also loads in place and still works. What was run:
- **Real add and install, in a scratch config.** `CLAUDE_CONFIG_DIR=<scratch>`, so the owner's config was not touched. The checksums of `~/.claude/settings.json` and `~/.claude/plugins/installed_plugins.json` were the same before and after. `~/.claude/plugins/known_marketplaces.json` changed during the second fresh-agent run (below): only `claude-plugins-official`'s `lastUpdated` moved, from a session start's background refresh, and no `run-brief` entry was added. The commands, in a scratch copy of the repo:
  - `claude plugin marketplace add <copy>` and `claude plugin install run-brief@run-brief`: `✔ Successfully installed plugin: run-brief@run-brief (scope: user)`.
  - `claude plugin install run-brief --marketplace ./` from the copy: the same.
  - `claude plugin list --json`: `"readFromFolder": "<copy>/plugin"`.
  - `claude plugin marketplace add .` is refused ("Invalid marketplace source format"), so the docs say `./`.
  - Adding the root marketplace after the `./plugin` one fails with `already added from a different source` (in `docs/INSTALL.md` troubleshooting).
  - Uninstall and `marketplace remove`: both succeed.
- **The installed hook fires from the clone.** `claude -p "say hi"` in a scratch git repo, with that scratch config and no `runbrief` on PATH, fired UserPromptSubmit through the installed plugin. It wrote `refs/runbrief/<session>/base`, and `hook.log` says "UserPromptSubmit hook took 57 ms". The scratch config was not logged in, so the run stopped at "Not logged in" and Stop did not fire there. Stop through the same launcher is covered by the tests and by the smoke test below.
- **Hook smoke test (`docs/INSTALL.md`, "For an agent", step 4).** UserPromptSubmit and Stop payloads piped into `plugin/hooks/hook.py`, with a scratch `RUNBRIEF_HOME` and `RUNBRIEF_NO_BRIEF=1`. The run folder held `brief.json final_message.txt meta.json repo.bundle request.txt`.
- **`tests/test_capture.py` and `tests/test_doctor.py`:** 13 passed. The first includes the cache-copy test with `uv tool install --editable` into a scratch `UV_TOOL_DIR`; it asserts the missing-command line is one line that names `uv tool install --editable`.
- **`runbrief doctor`**, after `uv tool install --editable` into a scratch `UV_TOOL_DIR` / `UV_TOOL_BIN_DIR`, run from another directory with the committed code: exit 0. Every line was `ok` (`runbrief on PATH: <scratch bin>/runbrief`, `port 8377: runbrief serve is running for ~/.runbrief/runs`), apart from a `plugin: not installed` note. With `PATH=/usr/bin:/bin`: exit 1, and each `FAIL` line has a `fix:`. With the scratch config: `ok plugin: run-brief@run-brief (user), loads from <copy>/plugin`.
- **`claude plugin validate .` and `claude plugin validate ./plugin`:** "Validation passed".
- **Bootstrap through `uvx` was measured and not used.** `uvx --from <clone> runbrief --help` took 0.95 s cold and 0.10 s warm; `uv run --project <clone>` took 0.73 s cold and 0.04 to 0.07 s warm. In-place loading makes a bootstrap unnecessary.
- **A fresh agent followed "For an agent".** `claude -p --model sonnet --allowedTools Bash,Read,Grep,Glob`, in a scratch copy without `.venv`, `node_modules` or `web/dist`, with `claude plugin install` and `marketplace` commands disallowed as a safety net. It was told that the person cannot answer. Both runs completed steps 1 to 4 and 6. Each stopped at step 5 without installing and gave the `--plugin-dir` line. It reported eight unclear points the first time and four the second; `docs/INSTALL.md` was fixed for both rounds. The doctor's port check now compares the store as the hook does, and it ignores `uv run`'s own `.venv/bin/runbrief`.

**Not run by the builder: the owner's own user-scope install, and a Stop through an installed plugin in a logged-in session.** Both change the user's Claude Code config. To verify, from the clone:

```sh
uv sync && (cd web && npm ci && npm run build)
claude plugin install run-brief --marketplace ./
claude plugin list --json | grep -E '"id": "run-brief@run-brief"|readFromFolder'
uv run runbrief doctor
```

Then, in any git repository, run `claude` and ask for a small change. Check that the Stop line reads "Run brief is building (N files changed, nothing checked yet): http://127.0.0.1:8377/#/run/…", that the page opens, and that the run is in the list. Undo: `claude plugin uninstall run-brief@run-brief && claude plugin marketplace remove run-brief`.

## Review

**Run, not passed** (2026-12-04). Three Claude reviewers with different lenses and one codex reviewer (gpt-6.1-sol), none of which built the code. Every finding, who raised it, whether it reproduced and what was done: `evaluation/docs/REVIEW.md`. 48 findings in 45 rows; 0 refuted; 38 fixed or partly fixed; 7 left with a reason. The X2 / RQ3 blocker was closed on 2026-12-04 by the team decision to keep X2 and rewrite RQ3 (PREREG). Second round (same day): A1 fixed at the root (the hook finds an installed `runbrief`; the marketplace install is documented again, but a real user-scope install was not run by the builder, see "Installed plugin" above); U1 fixed (a test-count claim the checker's run reproduces is `checked` and never makes a part `met`; no part status moved in the 31 relabelled briefs, `agree` identical).

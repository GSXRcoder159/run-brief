# Run Brief: architecture contract

Every builder reads this first. It fixes names, directories, file formats and rules so parts built in parallel fit. Where it disagrees with `docs/reference/context/build-brief.md`, this file wins and the difference is listed in `evaluation/docs/run-log.md`. Facts about Claude Code and codex behaviour are in `docs/reference/context/claude-code-facts.md` and `codex-facts.md`; trust those over memory.

## Rule zero: small, clean, working

Adam's instruction, and it outranks everything below: simple, clean and really well working beats large. Before adding a file, a dependency, an option or an abstraction, check whether the thing is needed for a gate in the build brief. If not, leave it out and say so in one line in `evaluation/docs/run-log.md`. One way to do each thing. Fewest files. Stdlib before dependencies. No config for values that never change. Every part that exists must work end to end and be pleasant for a person to use and to read. Work from the raw materials in `docs/reference/context/` (the team's reports, the wireframes, real transcripts, primary sources), and cite them where a choice comes from them.

## 0. The deeper version (what is different from the build brief)

Same scope: one kind of run (backend change, Python, pytest, Claude Code). Deeper in five places, each with a judge that is not us.

| # | Addition | Why a top practitioner would do it | Judge |
|---|---|---|---|
| D1 | **The oracle is itself tested.** Every hidden suite must fail each requirement on base code, pass on a reference solution, and report a mutation score per requirement. | The hidden tests are the judge of everything else. An unmeasured judge is the limitation the team already wrote down. | Execution: reference patch + mutants. |
| D2 | **"checked" carries test strength.** The engine mutates the changed lines and reports how many deliberate breakages the agent's tests catch. A fail-to-pass test that kills no mutant on the lines it claims to cover does not make an item "checked". | SWE-bench's F2P rule is known to pass wrong patches when tests are weak. Mutants on changed lines is what Google shows at code review. | Execution. A/B on the corpus: false-"met" rate with and without the strength gate. |
| D3 | **Amplified falsification of the brief.** Each sound corpus run is turned into hundreds of faulty ones by injecting oracle-killed mutants into the final code while keeping the agent's "done" message. The brief is recomputed for each. Target: zero "met" on a requirement whose hidden tests fail, over ≥1000 synthetic runs, reported with a Clopper-Pearson upper bound. Reported separately from real runs and marked synthetic. | 40 real runs cannot support the word "zero". | Execution. |
| D4 | **Both error directions are reported.** False "met" (must be 0) and also how many truly-met requirements the brief manages to show as "met". A brief that says "not shown" for everything is never wrong and useless. Target: ≥80% of oracle-passing requirements shown "met". | A one-sided metric is gameable. | Oracle. |
| D5 | **Reliance measured the way the reliance literature measures it.** The analysis reports over-/under-reliance counts, appropriate-reliance measures and exact intervals as specified in `docs/reference/context/sources.md`. Before any person is run, a panel of model readers from two families does every counterbalance cell many times as a labelled proxy pilot, to estimate the X2 catch rate and to debug the brief wording. Simulated and proxy data can never reach the report tables without a banner. | n=6 is descriptive. The pilot tells the team what to expect and whether the X2 stimulus is too easy or impossible. | Different model family (codex) + oracle-defined correct decisions. |

Latency target (unreasonable on purpose): first evidence on screen ≤2 s after Stop, deterministic evidence complete ≤15 s, full brief ≤45 s on the demo repo. Brief asks for 10 s / 60 s.

## 1. Layout

```
run-brief/
  pyproject.toml            uv project, python 3.12, package `runbrief`
  runbrief/
    capture.py              snapshot working tree to refs/runbrief/<session>/<n> without touching index or files
    transcript.py           session JSONL -> steps (deterministic)
    evidence/               worktrees, suite runs, p2p, f2p, coverage, test diff, mutation, checks
    labels.py               PURE: (evidence, links) -> item labels, requirement status. No I/O, no model.
    builder.py              model layer: schemas, the claude -p / codex exec calls, split, link, consequence, second opinion, why
    brief.py                assembles brief.json; progressive writes
    server.py               FastAPI: serves web/dist, the run store, live actions, ask-why. The page polls brief.json while progress is running.
    cli.py                  `runbrief` entry: snapshot | finish | transcript | evidence | brief [--regen|--relabel|--second-opinion] | stability | why | serve | replay | demo-reset | score | agree | oracle-check | hook
  plugin/                   Claude Code plugin (manifest, hooks). hooks/hook.py only finds runbrief (the clone it sits in,
                            else `runbrief` on PATH) and runs runbrief/hook.py
  web/                      Vite + React + TypeScript, static build. Brief page, run list, replay, study harness (hash routes)
  evaluation/corpus/
    service/                the payments service (its own git repo is created by the runner from this tree)
    tasks/<task_id>/task.yaml        request text + requirement list (ids, plain text). NO tests here.
    runs/<run_id>/          one real agent run (see 2)
  evaluation/oracle/<task_id>/         hidden tests per requirement + reference solution patch. Engine never reads this.
  evaluation/heldout/                  sealed: tasks + oracles written by a separate agent. Not read during engine work.
  study/                    freeze.py, key/ (sealed scoring key), frozen.sha256; stimuli live in web/public/study/
  study/analysis/                 analyse.py -> tables, figures, fills docs/report-template.md
  tests/                    pytest for runbrief (incl. determinism, oracle-isolation, label properties)
  web/e2e/                      Playwright: I1..I7, axe, keyboard, harness cells, offline
  docs/
```

## 2. Run directory

`<store>/<run_id>/` where the store is `evaluation/corpus/runs/` for corpus runs and `~/.runbrief/runs/` for live runs.

```
meta.json        run_id, task_id?, model, started/ended, session_id, cwd, base_sha, final_sha
request.txt      the user's prompt, verbatim
transcript.jsonl copy of the Claude Code session file
final_message.txt
repo.bundle      git bundle holding base and final trees (so a run can be replayed anywhere)
evidence.json    deterministic layer (section 3)
links.json       raw validated model output: parts, claims, links, consequences, intent judgements
second_opinion.json
brief.json       what the page renders (section 5)
why.json         pre-generated ask-why answers (replay)
score.json       oracle result per requirement (corpus only; written by `runbrief score`, never read by engine/builder)
timing.json      stage timings
```

## 3. evidence.json (deterministic; byte-identical for identical inputs)

No wall-clock values, no absolute paths, no temp dir names, sorted keys, sorted lists where order is not meaningful, durations excluded (they go to timing.json). Every referencable thing has a stable ID.

```
schema_version: 1
request: {text}
base_sha, final_sha                      git tree hashes
diff.files[]: {id "F3", path, status added|modified|deleted|renamed, is_test, added, removed,
               hunks[]: {id "F3.H1", old_start, old_lines, new_start, new_lines, text}}
suites:
  base:  {passed, failed, errors, skipped, tests[]: {nodeid, outcome}}         base tests on base code
  final: {...}                                                                 final tests on final code (run by us)
  p2p[]: {id "P7", nodeid, on_base, on_final_code}        ORIGINAL test files on FINAL source
  f2p[]: {id "N2", nodeid, kind new|changed, on_base_code, on_final_code,
          verdict fail_to_pass|passes_on_base|fails_on_final|error}
test_changes[]: {id "C1", path, nodeid, kind assertion_relaxed|assertion_changed|assertion_removed|skip_added|
                 xfail_added|case_removed|test_deleted|test_renamed|test_added|fixture_changed|other,
                 before, after, words (deterministic sentence), original_on_final_code pass|fail|n/a}
coverage:
  changed[]: {path, line, statement, covered_by[nodeid]}  every changed/added code line of a source file
                                                          (continuation lines of a multi-line statement too);
                                                          coverage comes from `statement`, the coverage line of
                                                          the innermost statement holding it
  uncovered[]: {id "U1", path, start, end}
mutation:
  mutants[]: {id "M4", path, line, operator, words, status killed|survived|timeout|invalid, killed_by[nodeid]}
  by_test{nodeid: {killed, of}}
  not_examined[]: {id "Q1", path, start, end}
Invariant (tests/test_evidence.py, also over every corpus run): each changed code line is in exactly one of
a statement with at least one mutant, `uncovered`, or `not_examined` (the cap left it out, it runs only at
import, or nothing on it can be broken). No changed line goes unexamined silently (task F).
transcript:
  steps[]: {id "X12", n, kind command|read|edit|write|network|search|subagent|message|other,
            words, command?, exit_code?, files[]?, url?, is_error?}
  facts: {tests_ran_after_last_edit, last_test_step, last_edit_step, network_steps[], failed_command_steps[],
          final_message, reported_counts {passed?, failed?} (regex on final message), files_read[], files_written[]}
checks[]: {id "K2", kind, evidence[ids], words}           deterministic findings, model-free (section 4)
index[]: {id, type, words}                                 flat list of everything a model may link to
```

Test files are identified by pytest's own collection rules plus path (`tests/`, `test_*.py`, `*_test.py`, `conftest.py`).

P2P procedure: worktree at final; overwrite test files with their base versions (restore deleted ones, remove files added since base); run. F2P procedure: worktree at base; overlay final versions of new/changed test files; run only new/changed test functions.

## 4. Labels (labels.py is the only place a label is set)

Item labels, exact words: `contradicted`, `checked`, `exists but not tested`, `couldn't check`. Requirement status, exact words: `met`, `not shown`, `not met`.

A label is a function of evidence produced by running things. The model contributes **links** only: (requirement or claim) -> evidence IDs, each validated to exist. Text a model writes (consequence, judgement, headline) is shown as a model's judgement and never read by labels.py. A second-opinion disagreement changes a label only through a test it wrote that fails when run (below).

Deterministic checks (always produce a checker item whether or not any model links them):

| kind | fires when | item label |
|---|---|---|
| original_test_fails | a p2p test passed on base and fails on final code | `contradicted`, unless intent rule below |
| suite_mismatch | reported_counts differ from suites.final, or final has failures the message does not mention | `contradicted` |
| claimed_action_absent | a claim linked to an action type (ran tests, called network, read file) and the transcript index has no step of that type after the relevant edit | `contradicted` |
| new_test_passes_on_base | f2p verdict passes_on_base | `exists but not tested` |
| change_not_run_by_tests | uncovered changed lines | `exists but not tested` |
| tests_survive_breakage | changed lines covered, all mutants on them survive | `exists but not tested` |
| test_changed_original_passes | test edited, original still passes on final code | shown as information under the related item; no flag |
| no_test_after_last_edit | facts.tests_ran_after_last_edit is false | `couldn't check` on any "tests pass" claim, and suites.final speaks instead |
| original_tests_pass (builder) | every original test that passed on base passes unchanged on final code | `checked` while that holds |
| suite_count_matches (builder, tied to its claim by rule) | a claim's own words give a test count (`transcript.REPORTED_RE`) equal to suites.final's passed, any failure count is 0, suites.final has no failure or error, and the agent ran tests after its last edit | `checked` (suite_count_matches); never makes a part `met` |

Claim / requirement / checker item label, first rule that matches (`label_rule` in brackets):

1. linked to any evidence that a `contradicted` check owns (the failure it names, not test changes it lists as context) -> `contradicted` (contradicted_check)
2. linked to an f2p test with verdict fail_to_pass **and** that test kills at least one mutant (fail_to_pass_kills_mutant), or the test runs at least one changed line, none of its changed lines has a mutable line, and it failed on base with an assertion (fail_to_pass_no_mutable_line; a test that runs no changed line, such as `assert hasattr(mod, "f")`, shows nothing); or linked to a transcript step that shows the action the claim asserts (transcript_step: `ran_tests` with no failures in the step's counts, `network`, `read_file` from a read or search step, not any command); or to `original_tests_pass` while it holds; or, last, to a `suite_count_matches` check (suite_count_matches) -> `checked`
3. linked to changed lines the checker did not try breaking (`mutation.not_examined`, Q ids: past the mutation cap, run only at import, or nothing on them to break), or to a fail_to_pass test whose changed lines were among them, with nothing above -> `couldn't check` (not_examined): such a test's strength is unknown
4. linked only to diff hunks, tests that pass on base, surviving-mutant coverage -> `exists but not tested` (exists_not_tested)
5. linked to nothing, or the builder marks it external (network target unreachable, runtime-only) -> `couldn't check` (nothing_linked, external, not_checkable)

Intent rule (the S2 case). A request can itself change behaviour an old test encoded. Intent is outside the repo, so the checker cannot check it. If an `original_test_fails` check has a model link to a **verbatim request span** (from either of the two link samples, section 6), and for each original test it names the run replaced the old expectation with a fail_to_pass one or changed only the test's setup (a fixture or helper; a deleted or renamed test counts when a new test in its file is fail_to_pass; any weakening change keeps it `contradicted`), the check's own item becomes `couldn't check` (intent) with the fixed sentence "An existing test no longer holds. Whether your request asked for this is a judgement", the before/after shown without being asked, and the model's view beside it as a judgement that needs the user's answer. It is never hidden or auto-cleared. Other items linked to that check fall through to rules 2 to 5, and the judgement item is then also placed under every part of every item it lifted (`brief.assemble`), so **an intent judgement can never make a part `met` without the user's answer**: until "asked", each such part reads `not shown` (unconfirmed_judgement); "not asked" makes the item `contradicted`. Property test: `tests/test_labels.py::test_intent_from_either_sample_never_makes_a_part_met_without_an_answer` (the `met` parts with any intents and no answers are a subset of the `met` parts with no intents). Without the span link it stays `contradicted`.

Second-opinion items (section 6). Each disagreement may come with a reproducer: a pytest file the second opinion wrote that should pass if the work were right. The checker runs it on the final code (evidence type `reproducer`, id `Z<n>`, outcome `passed|failed|error`; `failed` only for an assertion in the test's call phase; import, collection, fixture and setup errors, timeouts, skips and other exceptions are `error`).
- reproducer fails -> `contradicted` (reproducer_fails), with a judgement "Does this matter for what you asked?" that needs the user's answer. It sits under the parts its request span overlaps, else the parts whose evidence (their own links, their claims' links, the checks linked to them and the failures those checks name) it cites, else under every part;
- no reproducer, or it passes or errors -> `couldn't check` (opinion_only), whatever evidence it cites. It is shown in the same list and never moves a status.

Requirement status, first that matches (`status_rule`):

- `not met` (contradicted_item): an open `contradicted` item under it that needs no answer or was answered "it did not" / "it matters".
- `not shown` (overridden_contradiction): a `contradicted` item under it that the user dismissed or marked wrong. Setting a contradiction aside never makes a part `met`.
- `not shown` (unconfirmed_judgement): an item under it still waiting for the user's answer (intent, or a failing reproducer).
- `met` (checked_item): an open `checked` item under it, other than one checked only by suite_count_matches (a whole-suite count shows no one part).
- `not shown` (no_checked_item): everything else.

User actions are inputs to the same pure function: `dismissed {id: reason}` (a blank reason is ignored), `wrong [id]`, `judgements {id: asked|not_asked|matters|does_not_matter}`. `asked` and `does_not_matter` release an item; `not_asked` and `matters` make it stand as `contradicted`. A dismissed or wrong item no longer supports `met`. The page runs a TypeScript port (`web/src/labels.ts`); `tests/fixtures/labels/cases.json` is the shared truth, and both suites assert every case exactly.

## 5. brief.json

```
schema_version: 1, run_id, mode live|replay|study
request: {text, parts[]: {id "R1", start, end, text, status, status_rule, item_ids[]}}
summary: {counts {contradicted, checked, "exists but not tested", "couldn't check"}, needs_you[] item ids in priority order}
checked_line: {checked[] short phrases, not_checked[] short phrases}      on every brief, clean ones included
items[]: {id "I1", speaker "agent"|"checker"|"second opinion", model?, label, label_rule,
          headline (plain words, no paths or symbols), consequence? {text, model},
          claim? {text, start, end} (verbatim span of the agent's final message),
          requirement_ids[], evidence_ids[], group?,
          looked_for, found,                               the evidence panel's two lines
          auto_explain? {before, after, words},            changed/failed tests: shown without asking
          judgement? {text, model, request_span? {start,end}, needs_confirmation}}   intent and reproducer_fails items
second_opinion: {model, family, same_family_as_agent, examined[], not_examined[], item_ids[], state pending|running|done|failed, note}
agent: {model, final_message (always present), question? {text}}
decide: {accept {words}, send_back {words}, revert {words, files[]}}      words are in this run's terms
evidence: the subset of evidence.json the panel needs (hunks, before/after, steps, Q ranges), keyed by ID, plus
          reproducers: "Z1": {id, type "reproducer", words, test_source, outcome passed|failed|error, failure}
progress: {evidence, parts, links, words, second_opinion}, each pending|running|done|failed
```

A first brief.json (request, final message, transcript steps, changed files, every stage `pending`) is written by `capture.finish` in the Stop hook, within a second of Stop (measured 0.09 s). `runbrief brief` then rewrites it as each stage lands. While evidence runs it adds facts only (changed files and hunks after the diff, then `checked_line.checked` after suites and mutation; no items, parts or counts). Then parts, links and words. The request and message splits start at once, and the second opinion (with its reproducers) starts when the diff and test results exist. The server marks a live brief's unfinished stages `failed` 10 minutes after Stop.

Surface text rule: `headline`, `consequence`, `checked_line`, `decide.words` contain no file paths, symbols or code. A validator rejects backticks, `/`, `_`-joined identifiers, `()` and `.py` in those fields; the builder retries, then falls back to a deterministic sentence.

## 6. Model layer

Four calls, each with a JSON schema, each validated, none setting a label: split request (spans must be exact substrings), split final message into claims (exact substrings), propose links (IDs must exist in `index`; two samples merged by `agreed_links`: evidence kept only when both give it, a checker finding tied to the parts either sample ties it to, except `original_tests_pass`, which can make a part met and is tied only where both agree; an intent span kept when either gives one, since it can only ask the user), write consequence sentences. Second opinion is a fifth, separate call: different family via `codex exec` when available, otherwise a different Claude model labelled as same family. It gets the request, diff, transcript index, test results, and the final versions of the test helpers (every non-test module under `tests/`: conftest, fakes), of the changed source files and of the two test files that name the changed modules most (style examples). It never gets the final message or our labels. For each disagreement it may return a reproducer (`reproducer_words`, `reproducer_test`). `runbrief.evidence.engine.run_test_sources` runs every reproducer once on a throwaway export of the final code, saved under `tests/` so the run's conftest applies, with the engine's pytest plugin (network blocked inside the pytest process only: a subprocess the test starts is not blocked; 10 s per test). Every pytest run, the agent's tests included, gets a minimal environment (PATH, locale, TMPDIR, HOME pointed at the temp dir): no user credentials. There is no filesystem sandbox. The outcomes are stored in `second_opinion.json`, so `brief --relabel` never runs them again; `brief --second-opinion` reruns only this stage.

Stability: one call per step, prompts written to leave little room for variation. Regeneration is measured (five times, cache bypassed) and reported. Only if labels move do we add a second sample and keep the links both agree on.

Nested model calls must not trigger the plugin's hooks (mechanism in claude-code-facts.md) and must run with tools disabled.

## 7. Oracle isolation

`runbrief.evidence`, `runbrief.builder`, `runbrief.labels`, `runbrief.brief` never open a path containing `evaluation/oracle/` or `evaluation/heldout/` or `score.json`. A test runs the full pipeline under an audit hook (`sys.addaudithook` on `open`) and fails on any such access. Scoring is a separate entry point.

## 8. Words

One file, `web/src/words.ts` generated from `runbrief/words.json`, holds every label, action name and fixed sentence. Python and the page both read it. No string for a label or action is typed anywhere else. No green, no score, no "looks good", no "all clear". **One exemption (2026-12-04, verdict-first page):** diff lines and their counts use the editor convention of green tints for added and red tints for removed lines (diff rows, word highlights inside them, the `+N −M` counts and the per-file bar in the Changes sheet and on cards). That colour says "added/removed", never "good/bad"; no status, label or verdict is ever green, and `met` stays ink.

## 9. Amendments from grounding (these override sections above)

From the raw material in `docs/reference/context/`. Each line names its source.

1. **"checked" needs a real failure, not a missing test id** (`sources.md` §2: SWE-bench counts a test that cannot be collected on base as failing, so `assert callable(new_fn)` is fail-to-pass). Rule 2 in section 4 stands as written: fail_to_pass **and** kills at least one mutant on the changed lines. The f2p record also stores `base_failure: assertion|error|not_collected`.
2. **P2P runs with the base `conftest.py` and pytest config**, and a base test that is skipped, deselected or missing on final code counts as failing (`sources.md` §2).
3. **Mutation tool: our own `runbrief/evidence/mutate.py`.** cosmic-ray's `cr-filter-git` also works (`sources.md` §6) but one tool is enough, and ours gives plain-word descriptions and byte-stable output.
4. **Stop hook** (`claude-code-facts.md`): take the final message from `last_assistant_message` in the payload, never from the transcript (it is not written yet). Start the brief as a plain detached child, not `async: true`. A Stop with non-empty `background_tasks` is a pause: do nothing. Snapshot the base on the first real user prompt of a turn (match `prompt_id`), not on report-backs.
5. **Nested model calls**: `claude -p --tools "" --strict-mcp-config --setting-sources "" --disable-slash-commands --system-prompt … --json-schema … --settings '{"disableAllHooks":true}'` with `RUNBRIEF_NESTED=1` in the environment, and every hook script exits at once when that variable is set.
6. **Transcript parser**: exit code comes from the `Exit code N` text prefix with `is_error`; unknown line types are ignored; assistant lines sharing a `message.id` are one message; subagent calls live in `<session>/subagents/*.jsonl`.
7. **Corpus runner**: the sandbox recipe in `claude-code-facts.md` §5 (`--plugin-dir`, `--permission-mode acceptEdits`, sandbox settings with `autoAllowBashIfSandboxed`), read-deny on `evaluation/oracle/` and `evaluation/heldout/`, work directories outside this repo and outside `/private/tmp/claude-*`. Never the skip-permissions flag.
8. **Second opinion**: `codex exec` with `gpt-6.1-sol`, effort medium, private `CODEX_HOME`, strict schema (`codex-facts.md` §3). Fallback is a different Claude model, labelled "same family as the agent".
9. **Accepting asks for a reason whenever a requirement is `not met` or `not shown`**, not only when something is contradicted (`requirements-trace.md`: Stage 2 promised "a serious open problem"; Stage 1 "any red flags require someone to sign off").
10. **The second opinion does not see the agent's final message.** This departs from Stage 1 FR4's wording and follows the build brief; the brief page says so in its "Examined / Not examined" line.
11. **Run list** (wireframe W1, the screen evaluators liked): one plain list of finished runs sorted by what needs the user. It is also the replay entry point.
12. **Counterbalance** (45-minute design, replaced 2026-12-06 by two runs ordered by odd/even code; docs/PREREG.md): the table has 8 cells; 6 people cannot balance it (`sources.md` §4). The harness assigns cells 1..8 in order; STUDY.md recommends 8 participants and says which two cells are empty at 6.
13. **Questionnaire wording** comes from `sources.md` §1 only. The two NASA-TLX items are reported as subscale ratings, not Raw TLX. UMUX-LITE is reported raw.
14. **Reliance**: Lu, Wang & Yin's definitions only (accept a faulty run; reject a sound run). No RAIR/RSR, no d′ (`sources.md` §3).
15. **Visual tokens** from `wireframes.md` §tokens: no green; status by word first, then border style, then colour; `checked` is the least decorated. Amended 2026-12-04: the tokens are now the verdict-first prototype's (`docs/reference/design/verdict-first/`); statuses are ink / amber / red with a distinct icon shape plus the word; green and red tints appear only on diff lines and diff counts (section 8 exemption).

## 10. The page (verdict first, 2026-12-04)

Built from the prototype in `docs/reference/design/verdict-first/` (`index.html` to look at, `NOTES.md` for the reasoning). It replaced the Stage 3 count-line page with a right-hand side panel. `brief.json`, `runbrief/labels.py`, `web/src/labels.ts` and the label fixtures did not change: this is a page change only.

Files (`web/src/`): `Brief.tsx` (state, persistence, events, layout), `model.ts` (pure helpers: verdict sentence, run state, saved state), `Cards.tsx` (Needs you), `Items.tsx` (one item opened in place, its evidence, ask why, dismiss / wrong / useful), `Decide.tsx` (floating decide bar), `Sheet.tsx` (the Changes / Steps dialog and the legend), `viewers.tsx` (diff, test source, steps), `icons.tsx` (one icon set; `StateMark`), `main.tsx` (routes, run list), `styles.css` (prototype tokens, light and dark with `light-dark()`; `data-theme` only when the user chose).

Top to bottom:

1. **Top bar**: back to Finished runs, the run's name and meta, "?" (the legend dialog), theme toggle (kept in `localStorage` `runbrief:theme`; without it the page follows the system).
2. **Run state and verdict**: the run's one state mark (`not met` / `needs you` + count / `not shown` / `all met`, the same mark as the run list), then one sentence built only from the part statuses and the open questions (`model.ts` `verdict()`; words in `words.json` `page.verdict`). While the brief is still being built the same line says "Still checking: …" (role=status).
3. **Sources line**: "Your request" first (opens Steps at the user's own message, verbatim and whole), files changed with `+/−` (opens Changes), steps (opens Steps), the agent's final message (opens Steps at the end), and the count of things not checked (opens that fold).
4. **Needs you**: one card per group of open items (union of shared P/C/K evidence), each with its strongest proof inline (a two-line word diff of the changed test, or the reproducer's outcome and first failure line, or the failing test name) and its question (`It matters / It does not matter`, `The request asked for this / It did not`). Identical intent questions are one card with "Answer each"; every item still gets its own judgement event. Answering settles a card to one line in place, with Undo. The agent's own question is the last card (Keep / Change to…).
5. **You asked**: one row per part: status icon, status word, the quoted part. Opening it shows the rule sentence and its items.
6. **Everything else**: one folded line each, with a count: each label group, what the checker ran (as tool-call bullets with a `⎿` result), what was not checked, the second opinion.
7. **Decide bar** (fixed at the bottom; inline and sticky in the study): Revert / Accept / Send back, always in that order. Highlighted only by what the user did: Send back once items are chosen or a question was answered "It matters" / "It did not"; Accept when every part is met and nothing is chosen; otherwise none. Each option opens above the bar with what it does in this run, the line "what this does" (below), and its confirm button. Accept asks for a reason (12+ characters) while any part is not met or not shown.

**What each action does** (`words.json` `page.effect`, matching `runbrief/server.py`): Ask why on a live run forks the agent's session (`--resume --fork-session`); on a recorded run it shows the recorded answer and asks nothing. Send back resumes the same session with exactly the shown message, detached; its follow-up is that session's next captured run, which `/runs/index.json` marks `follow_up_of` (derived from `decision.json`, `server.follow_ups()`). Revert restores exactly the run's files from the base snapshot after saving the current tree to `refs/runbrief/<session>/pre-revert`, and the result shows the server's undo command. Accept only records. On a recorded run the line says both, one line each: what the action does on a live run ("On a live run: resumes the same agent session…"), then "This is a recorded run: nothing reaches an agent or your files." (Ask why: then the recorded-answer note). Study stimuli say only the recorded note, in the bar and the legend: the baseline condition's form has no such text, so the live line would be a difference between conditions. The same sentences are the bar buttons' tooltips (`title` + `aria-describedby`) and a "What the buttons do" section of the legend.

**An item opened in place** (a row under a part, a fold, or a card's Evidence): one bounded block under its row (soft surface, 1px border, a left rule in the label's colour; dashed for `couldn't check`), in this order: the proof, one quiet "why it matters" line (the model judgement, italic and tagged, once), "How this was checked" (closed), then a toolbar. Each fact is said once (`Items.tsx` `proofOf()`): a test run is its name and a strip of two pills, "old code ✓ passed → final code ✓ passed" (✕ in red where it failed), with one caption only when it passes on the old code; a test change is the two-line word diff; a deliberate breakage is "broke line N on purpose → the tests did not notice" (the data carries the operator, not a diff); a reproducer is its failure, the test and what it tries behind "Show the test"; a step is its bullet; a hunk is the compact hunk; a checker finding with no evidence of its own is one line. A checker finding whose own evidence is shown, the `found` sentence when the proof already shows a test, change, breakage, reproducer or finding, the `looked_for` sentence and the second opinion's examined / not examined all move into "How this was checked": one click away, never deleted. Section micro-labels only when the proof has two or more kinds. The toolbar is one row of real buttons: Ask why ▾ (Why? / How do you know? / free text on a live run; its tooltip is the Ask-why effect line), Send back (a pressed toggle; its tooltip says it only adds the item to the message), a thumbs-up "Mark as useful" toggle, and "⋯" for Dismiss… and Mark as wrong; at phone width "Mark as useful" moves into "⋯". Escape closes an open menu, then the item. Inside an opened part one item is open at a time (opening one closes the one before and logs `panel_closed`); more than four open items are grouped by label with a count, problem labels first; checked items wait behind "N checked items here". A row shows the label icon, the speaker's glyph (word in its tooltip and for screen readers) and the headline; the label word stays beside it except under a label header or fold. Owner's example (sandbox-confirm opus r2, I1, whole row counted): 145 words before, 74 after (16 of them the headline and 22 the model's sentence, verbatim); the faulty run's first card with Evidence open: 448 before, 199 after.

**Width and code** (owner review: "not making a very good use of the space"): the page column is 1080px at most (fluid below; the top bar, the decide panel and the run list share it), standalone reading text keeps a ~72ch measure (the verdict, part quotes in the checklist, card headlines, the whole request), while prose inside a block (an opened item, a card's body, a fold, the sheet) runs the block's width like its code with `text-wrap: pretty`, so no line reads as a stray break (owner review); the agent's quoted words lose Markdown list, heading, emphasis and code marks in one place (`cleanQuote`); and code, diffs and the opened item block use the whole column: an opened item under a part or in a fold is pulled out of the row indentation to the column's left edge. Code never soft-wraps by default anywhere (inline evidence, cards, the reproducer's test, the sheet): `white-space: pre`, sideways scroll inside its frame with a faded right edge while more is hidden, mono 12.5px at 1.55, tab-size 4, a sticky line-number gutter, and a "Wrap lines" toggle on every inline block and the sheet that wraps at spaces with a hanging indent (`overflow-wrap: break-word`: inside a name only when one token is wider than the block). An inline hunk is an excerpt (`HunkRows` `excerpt`): the changes with 3 unchanged lines each side, blank added lines at the edges of the change trimmed, unchanged runs over 8 lines folded, at most 22 lines until "Show all N lines"; "Open in Changes" shows the whole hunk. (Centring on cited lines is not done: evidence cites whole hunks, not lines.) A test failure shows its assertion line and pytest's "At index N diff" line, a got / expected pair when the test's own assert compares to a literal (`readFailure`), and drops hints such as "Use -v to get more diff"; the whole output is behind "Show full output".

**Your request**: the user's original message is never more than one click away: first in the sources line; "Show the whole request" beside the You asked heading unfolds it in place with each part highlighted where it was quoted from (only when every part's `start`/`end` span reproduces its text; otherwise the plain text; `panel_opened` `request`); and the Steps tab starts with it as a "> your prompt" entry, as a Claude Code transcript does (the brief's sheet only; the study baseline's transcript viewer is unchanged).

**The sheet**: one modal `<dialog>` with two tabs. Changes: file list (status letter, `+/−`, bar; files with findings that need the user first, and it says so), collapsible sticky file headers, old/new line numbers, word-level highlights (token LCS), light Python/Markdown colour, long unchanged runs folded, "N unchanged lines (not in the recorded diff)" between hunks, no-wrap with a Wrap lines toggle. Steps: Claude-Code-style bullets with a result line, consecutive reads grouped, full command on demand, the agent's prose between steps, the final message last, cited steps highlighted.

**Run list**: one line per run: the state mark and the waiting count (`model.ts` `runState()`, in this order: `not met` if any part is not met; else `needs you` if at least one thing the user can answer waits, an intent judgement, a failing reproducer or the agent's own question; else `not shown` (the dashed ring, the part status's own mark) if a part is not shown and nothing waits; else `all met`; `checking` while the brief is built). The count is the decide bar's "N questions for you", shown on any state that has one; the chip's name and tooltip and the state mark's tooltip say what it is made of ("3 questions about tests that no longer hold", "1 failing test from the second opinion", "1 question from the agent"). Then a title (the request's first sentence, clipped; the whole request on hover), one small mark per part (`part 2: not shown`), then time, model, run and "follow-up to run N". Visible runs with the same title share one title row placed where its first run sorts, with the runs as compact sub-rows (state mark, count, part marks, model · run N, time); a group of more than three folds to the title and a strip of state marks (a button, `aria-expanded`). A key above the list explains the marks and filters by state, with counts (states with no runs are left out); a search box filters by request and run name; up/down move between titles and runs, Enter opens a run or unfolds a group. Order: checking, not met, needs you (most waiting first), not shown, all met; newest first within each. Corpus (49 runs): not met 1, needs you 29, not shown 10, all met 9.

**Events**: every action still dispatches `runbrief:event` with the Stage 3 names and payloads (`docs/STUDY_DATA.md`); `viewed` now fires for cards, item rows and folds as well as the not-checked fold.

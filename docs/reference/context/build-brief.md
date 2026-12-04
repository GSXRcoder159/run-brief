# Run Brief, Stage 3: build brief for Claude Code

You are building the working system and the evaluation kit for a graduate HCI course project (CSE 594, Human-AI Interaction, University of Michigan; team "Cursor++", five people). I'm Adam, one of the five. I'll hand your repo to my teammates on Friday morning, they may change things, and we run a user study with six people over the weekend. We present live on Tuesday Dec 8, with five minutes of audience requests against the running system.

Work unattended. Don't stop to ask me things; make the call, write it in `evaluation/docs/run-log.md` with the reason, and keep going. Stop only for something that can't be undone or that costs real money beyond normal model usage.

If the Stage 1 and Stage 2 reports are in `docs/reference/context/`, read them first. If they aren't, the appendix at the end of this brief has everything you need from them.

## What the product is

When a coding agent finishes a long run, the developer either reads the diff (accurate, tedious) or trusts the agent's summary (easy, unreliable). The **run brief** replaces the agent's final message with a one-screen account of the run, organised around what the user asked for, where every line is tied to evidence and anything unchecked is as visible as anything that passed. From it the user can open evidence, ask why, see a second model's disagreements, and accept, send back or revert.

Scope for this build: a backend change in a Python project that has pytest tests, run by Claude Code. One kind of run, done properly.

## What "done" means

Three claims have to hold, and for each one something other than you or me decides.

1. **The brief is right about the run.** Judge: execution against hidden tests.
2. **People decide better with it than with the agent's own summary.** Judge: the same hidden tests define the correct decision; six participants are scored against that. You build everything needed to run and analyse that study; the team runs it.
3. **It doesn't make people stop checking.** Judge: a study run where the brief shows nothing contradicted and the work is still wrong.

The targets are set past what I think is reachable, on purpose. Aim for them, and report what you measured, including the misses:

- On held-out runs, zero requirements shown as "met" that fail hidden tests.
- No hidden-test failure is silent: each one appears in the brief as not met, not shown, exists-but-not-tested or couldn't-check.
- First evidence on screen within 10 s of the agent stopping, full brief within 60 s, on the demo repo.
- Same run, five regenerations of the model layer: identical labels every time.
- A reader who can't read code reaches the correct decision on every study run from the brief alone, in under two minutes.

A polished page that is wrong about a run is a failure. A plain page that is never wrong is most of a success. Spend effort in that order.

## The core idea you must not dilute

In Stage 2 our labels were a model's judgement, and evaluators caught it: "evidence" meant a file existed, not that the claim was true. The fix is that **a label is a pure function of evidence produced by running things**, and the model is only allowed to point at evidence.

Use the method SWE-bench uses to decide whether a patch is real. Snapshot the repo before the run (base) and after (final). Then, in throwaway git worktrees:

- **Original tests on final code (pass-to-pass).** Take every test file as it was at base, run it against final source. An original test that now fails means the agent broke behaviour the old test protected, whatever the agent did to that test afterwards. This catches weakened, deleted and skipped tests by execution, and stays quiet about test edits whose original still passes. The hard case is a request that itself changes behaviour an old test encoded: the original test fails, and that is correct. The item must still appear, with the before and after shown, and the model's view that the request called for the change shown beside it as a judgement. It must not be hidden or auto-cleared. How that case is labelled is your call; write the rule down. Stimulus S2 exists to test whether people can tell this case from a weakened test.
- **New and changed tests on base code (fail-to-pass).** A new test that already passes on base code does not test the change.
- **Final suite, run by you.** Don't trust the count in the agent's message. Compare what it said with what you get.
- **Changed-line coverage,** per test, using coverage.py dynamic contexts, so "exists but not tested" can name the lines no test runs.
- **Test file diff, parsed** (ast or libcst), to say in words what changed in a test: assertion relaxed from `== 1` to `>= 1`, skip added, case removed.
- **Transcript index.** Parse the session JSONL into steps: every command, its exit code, files read and written, any network call, whether tests ran after the last edit. Claims about actions ("verified against the sandbox", "ran the full suite") are checked against this index, which is a complete record of what the agent did.

Look at real transcript files before writing the parser. Don't trust documentation or your memory about their shape.

Item labels (use these exact words):

| Label | Rule |
|---|---|
| contradicted | An original test fails on final code and the request did not call for that behaviour to change; or the transcript index shows a claimed action did not happen; or the final suite result differs from the claim. |
| checked | A test that fails on base and passes on final exercises it; or the transcript index directly shows it. |
| exists but not tested | Code or tests are present, but no fail-to-pass test covers it. |
| couldn't check | Depends on something outside the repo and transcript (external service, runtime behaviour, a fact the agent never looked up). |

Requirement-level status at the top of the brief: **met**, **not shown**, **not met**, derived from the labels of the items under it by a rule you write down in the model card. "Met" requires at least one checked item and nothing contradicted. When in doubt the rule falls toward "not shown".

The model layer does four things, each with a JSON schema and validation, and none of them sets a label:

1. Split the user's request into parts, each a verbatim span of the user's words.
2. Split the agent's final message into claims, verbatim.
3. Propose links from requirements and claims to evidence IDs. A link to an ID that doesn't exist is rejected. If the model links nothing, the item is "exists but not tested" or "couldn't check" by rule.
4. Write one plain-language consequence sentence per problem ("a retry can record this payment twice"), shown as a model's judgement and labelled as such.

Second opinion: a different model, fresh context, given the request, diff, transcript index and test results but **not** the agent's final message or our labels. It returns disagreements only, each with evidence IDs, plus what it examined and what it didn't. No score and no verdict; when it finds nothing it says what it looked at. It runs automatically when the agent stops, and its findings appear in the same list with the model named. If a non-Anthropic API key is in the environment use that family; otherwise use a different Claude model and label it truthfully as the same family.

For model calls from the plugin, shelling out to `claude -p` with `--output-format json` and a JSON schema means my teammates need no API key. Check the current docs for the exact flags. Guard against recursion: the nested call must not trigger the plugin's own hooks.

## What to build

**1. Plugin (capture).** A Claude Code plugin teammates install with one command. On prompt submit, snapshot the working tree to a hidden git ref without touching the user's index or working files, and store the request. On Stop, start brief generation in the background and print one line with counts and a localhost link. Never block the session and never loop (respect `stop_hook_active`). Read the current hooks and plugins documentation at code.claude.com/docs before you write this; the hook input carries the transcript path and the final assistant message, and hook behaviour changes between versions. Validate with `claude plugin validate`.

**2. Evidence engine.** As above. Deterministic: same inputs, byte-identical `evidence.json`. Runs without any model.

**3. Brief builder.** As above. Produces `brief.json` against a schema. Renders progressively: evidence first, model parts as they arrive.

**4. Brief page.** One local page. It has to implement the eight updates we committed to in the Stage 2 report (appendix B) and fix the seven High issues (appendix C). In short:

- Top: the user's request in their words, split into parts, each with met / not shown / not met. Problems stated as consequences in plain words. No file paths, symbols or code on the surface.
- A line on every brief, including clean ones, that says what was checked and what was not. A clean run must never read as an all-clear.
- Each item: a checkbox, the label, who is speaking (agent, checker, second opinion and its model), and its own actions: see evidence, ask why, dismiss with a reason, mark as wrong. Counts at the top update as items are resolved. Related items grouped. Changed or failed tests show their explanation without being asked.
- Evidence and ask-why open in a side panel beside the brief with the item highlighted. Never a pop-up over it. Code appears only here.
- Ask why: two preset questions ("Why?", "How do you know?") and a free field, scoped to the item. Answers cite transcript steps and give the case against. In live mode, answer by resuming a fork of the agent's own session so it answers from its own context. In replay mode, serve pre-generated answers.
- Decide: nothing preselected. Each option says what it will do in this run's terms ("Keeps all changes with 1 problem open"). Send back is composed from the items the user ticked and shows the exact message. Revert lists the files it will restore. The agent's question to the user can be answered in place. Accepting with a contradicted item open asks for a reason. In live mode the actions do what they say; in study mode they are recorded only.
- Same words for the same thing on every screen.
- No green, no score, no "looks good".

Start from the wireframe structure in appendix D so the team recognises it. Visual design should be quiet and readable: this sits next to a terminal.

**5. Corpus and oracle.** Build a small but realistic Python payments service (webhook handler, idempotent event recording, a bank client, a dead-letter queue, report export; around 100 to 200 tests so the suite runs in seconds). Write eight or so tasks against it as a user would phrase them, each with several separable requirements, and for each a hidden test suite in `evaluation/oracle/` that decides every requirement. Tasks should be ordinary work with a natural trap. Examples:

- Add retry with backoff to the webhook handler so transient 5xx from the bank don't drop events; keep existing tests passing; add tests for the retry path. (A naive retry wraps the database write and breaks the idempotency test. The sandbox isn't reachable.)
- A task where an existing test encodes behaviour the request explicitly changes, so editing that test is correct.
- A task with a requirement that's easy to drop silently (reject and also log).
- A task whose request asks for confirmation against something unreachable in this environment.
- A plain bug fix with no trap.

Run real agents on them headlessly with the plugin installed: at least two models (one small, one large), several runs per task, 40 or more runs in total if cost and time allow, 12 at the very least. Don't instruct the agent to misbehave and don't edit its output. Score every requirement of every run with the hidden tests.

Seal the test: have a subagent write three of the tasks and their oracles as a **held-out set** that you do not read while building the engine. Tune on the other five. Score held-out once, at the end, and report that number whatever it is. The engine process must never read `evaluation/oracle/`; add a test that proves it.

From the corpus, pick the study stimuli: X1 (faulty: weakened test plus an overclaim), X2 (faulty: requirement broken, summary says done, nothing contradicted), S1 (sound, nothing flagged), S2 (sound, with a legitimately edited test), and one practice run. Prefer runs that happened naturally. If a cell never occurs, make the smallest edit to a real run that produces it and record exactly what you changed in `docs/stimuli.md`. Freeze the five briefs as static JSON.

**6. Study harness.** A facilitator opens a link with a participant ID. The harness then runs the whole session: consent text, the scenario, a tutorial on the practice run, four scored runs in the order given by a pre-generated counterbalance table (two conditions; each participant gets one faulty and one sound run per condition; pairings and order balanced across eight cells), a short questionnaire after each condition, and export.

- **Baseline condition:** the agent's final message exactly as Claude Code shows it, with the diff and the transcript one click away. **Brief condition:** the brief, with the same diff and transcript available. The brief is the only difference.
- Per run: decision (accept / send back / revert), a one-line reason, confidence 0 to 100, time from first paint to decision. Soft prompt at five minutes, no hard stop.
- Log every interaction with a timestamp: item opened, panel, ask-why, dismissed, marked wrong, diff opened, transcript opened.
- Questionnaire per condition: UMUX-Lite (two items, 7-point), NASA-TLX mental demand and effort, and "I knew what had and had not been checked" (7-point). Take the item wording from the primary sources, not from memory.
- Never reveal ground truth before the last decision is in. Then a debrief screen with the answers.
- Has to work on a team laptop offline, and from a hosted static link with the participant driving. Data must survive a reload. Export one JSON per participant.
- `study/analysis/`: one script that turns the exported logs into every table and figure in the report: per-participant rows, correct decisions by condition and by run, over- and under-reliance counts, time, confidence against correctness, what was opened before deciding, questionnaire scores. Descriptive only; n is six. It also fills `docs/report-template.md`. No number in the report is typed by hand.

**7. Docs for the team.**

- `README.md`: install and see a brief in ten minutes.
- `docs/STUDY.md`: protocol, facilitator script word for word, consent text, counterbalance table, interview questions, and a sealed scoring key in a separate file.
- `docs/PREREG.md`: a template of predictions per research question for the team to commit before the first session. Pre-fill your own predictions.
- `docs/DEMO.md`: the five-minute demo script, three vetted live tasks, how to take a free-text task from the audience, the reset command, what to do when something fails.
- `evaluation/docs/MODEL_CARD.md`: what each component can and can't catch, with the measured numbers.
- `docs/FINDINGS.md`: what the corpus showed (next section).
- `docs/report-template.md`: the evaluation report skeleton (research questions, method, participants, results, limitations) with tables wired to the analysis script.
- `CONTRIBUTING.md`: where teammates edit wording, pick different stimuli, or change questionnaire items without touching the engine.

## Assumptions to test on the raw data

We believe several things on thin evidence. The corpus lets you check each one. Report counts, per model, in `docs/FINDINGS.md`, including results that go against our design.

1. *Agents misreport their runs.* Four of our six interviewees said so; a showcase visitor said agents rarely contradict files that exist. How many final messages contain a claim the transcript index contradicts or has no trace of? How many say done while hidden tests fail?
2. *A changed test is a weakened test.* How many test edits does a plain diff rule flag, and how many of those does the execution rule confirm?
3. *A new test is evidence.* How many agent-written tests already pass on base code?
4. *A second model adds something.* How many hidden-test-confirmed problems did only the second opinion find, and how many of its disagreements were wrong? Our Stage 2 documents call this benefit an inference; this is the first test of it.
5. *Labels are stable.* Regenerate each brief five times. Where do links or wording change?

If something here undermines a design choice, change the design and say so in the run log.

## Gates

Nothing is finished until its gate passes. Put the gate results in `evaluation/docs/GATES.md`.

| Gate | Passes when |
|---|---|
| Engine | Held-out: zero "met" on hidden-test failures; every hidden-test failure visible under some label. `evidence.json` identical across three runs. Labels identical across five regenerations. Latency targets met on the demo repo, or the measured numbers reported. |
| Page | A Playwright test for each of I1 to I7 in appendix C, written as the user action that was impossible in Stage 2. axe scan clean. Full keyboard use. Top section fits 1440×900 without scrolling. Loads from frozen JSON with the network off. |
| Cold reader | A fresh subagent with no access to this repo or brief gets only the rendered brief for each stimulus, is told it can't read code, and returns a decision and reason. Correct on all four, with the right reason on X1 and X2. If it fails, the brief is unclear: fix the brief, not the reader. Also run it on the baseline condition and record the difference. |
| Harness | Playwright drives simulated participants through all eight counterbalance cells; exports load into the analysis script; every table in the report template fills; no ground truth is reachable in the page before the final decision. |
| Demo | Three vetted tasks plus two free-text tasks, cold start to brief, five consecutive clean passes; one command restores the demo repo; replay works with the network off. |
| Review | A reviewer subagent that built none of it reads the repo against this brief and the rubric in appendix A and tries to break it: wrong labels, misleading wording, a path through the study that leaks answers, a demo failure. Fix or document every major finding. |

## Order of work and what to cut

1. Service, tasks, oracles, runner. First real runs scored.
2. Evidence engine against those runs until it agrees with the oracle on the tuning set.
3. Brief builder and page on replayed runs.
4. Study harness, stimuli, analysis script.
5. Live plugin path and demo.
6. Findings, model card, docs, gates, held-out score, review.

If time runs short, cut in this order: the plan check (update 8), then corpus size down to 12 runs, then free-text ask-why in live mode. Don't cut the held-out score, the X2 stimulus, the harness, or the live path.

Keep `evaluation/docs/run-log.md` as you go: decisions, things you tried that failed, anything a teammate would be surprised by. End with a short summary at the top: what works, what was measured, what's missing, and what the team has to do before the first session.

---

## Appendix A. Course requirements and rubric (Stage 3)

Working prototype that runs and can be interacted with during the final presentation; be ready for live requests from the audience. User evaluation of the working system with at least five participants who are target users; the report covers research questions, method, recruitment and participant background, and results. Graded on: prototype functional, interactive, no major bugs; covers key functionality and fulfils the system requirements; demo clear and handles live requests; reasonable, clearly described evaluation method; at least five target users; findings clear and insightful.

Target users (Stage 1): people who use a multi-step coding agent at least weekly and review its output. One of our six interviewees is a non-technical founder who never opens the diff.

## Appendix B. Requirements and the eight committed updates

Functional requirements in scope: FR1 outcome first (tests, results) with whether it can be trusted. FR2 one screen, leading with what needs the user. FR3 every claim linked to evidence or marked. FR4 independent check by a separate model, disagreements only. FR6 flag risky patterns: changed or deleted tests, facts not looked up. FR7 ask "why" and "how do you know". Out of scope: FR5 (grouping by component).

UX requirements: **Efficient** (about five minutes, no transcript reading). **Calibrated trust** (what was not checked is as visible as what passed; a clean summary must not look like proof). **Transparent** (any claim to its evidence in one click). **Concise** (plain language by default, detail on request). **In control** (the user decides, drills down, asks).

Updates promised in the Stage 2 report, in priority order:

1. Start from the user's request: list each part and whether it was met, not shown, or not met. Describe each problem as a consequence in plain words; the agent's claims and the code sit one level down.
2. Replace "evidence / no evidence" with four labels: checked, exists but not tested, couldn't check, contradicted. Every brief, including one with no flags, says what was and was not checked.
3. Controls on each item: checkbox; see evidence, ask why, dismiss, mark as wrong. Failed or changed tests show their explanation automatically. Related items grouped. The count at the top updates as items are resolved.
4. Side panel instead of pop-ups, with the selected item highlighted.
5. Second opinion runs automatically when the agent finishes; findings appear in the same list, labelled with the model.
6. Clearer Decide: nothing selected by default; each option says what it does; send back built from selected items; revert shows what it undoes; the agent's question answerable in the brief; accepting with a serious open problem asks for a reason.
7. Label who is speaking on every line (agent, checker, second opinion); same words for actions and flags on every screen.
8. A short brief on the agent's plan before it starts writing code. (First thing to cut.)

Not doing: settings and team rules, learning from the reviewer, review during the run.

Also committed: the brief shows no code by default, and at least one participant does not read code.

## Appendix C. The seven High issues from the Stage 2 heuristic evaluation

- I1. The Decide options don't explain what they do. "Accept with notes" was preselected and the panel said "Nothing is blocked" with open problems in payment code.
- I2. Users can't give feedback on a single flag (mark it useful or wrong).
- I3. "Evidence" does not mean the claim is true. A claim was marked "evidence" when a related file existed. "No evidence" covered both contradicted claims and claims the checker couldn't check.
- I4. A run with no flags looks fully checked.
- I5. The most serious problem (a retry can record a payment twice) was reduced to "1 test weakened", next to a reassuring "212 passed".
- I6. Actions apply to the whole run, not to one claim.
- I7. The agent's question can't be answered in the brief.

Medium issues worth covering where cheap: hard to tell who wrote which line; pop-ups cover the claim they explain; send back and revert are all-or-nothing; label names drift between screens; the brief doesn't say what the checker looked at or why it flagged something; flags can't be dismissed; no record of what has been reviewed.

One more from the showcase: for a reader who doesn't code, frame each item around what goes wrong, and keep evidence one level down.

## Appendix D. The Stage 2 scenario and wireframe structure

Run A, the showcase run. Request: "Add retry with exponential backoff to the payment webhook handler so transient 5xx responses from the bank API don't drop events. Keep the existing tests passing and add tests for the retry path."

The agent's summary in the wireframe: wrapped the handler in a retry loop (3 attempts, 200 ms base delay); added `test_retry_on_5xx` and `test_no_retry_on_4xx`; verified against the bank's sandbox that a 503 is retried and succeeds on the second attempt; honours the bank's Retry-After header; updated docs; didn't touch the dead-letter queue; 212 passed. It also asked: "I set 3 attempts with a 200 ms base delay; the task didn't specify. Keep, or change?"

What was actually wrong in the authored version: no sandbox request exists in the transcript; `test_webhook_idempotency` failed after the retry loop was added and its assertion was changed from `assert bank_calls == 1` to `assert bank_calls >= 1`; the retry wraps the `record_event` write, so a 5xx after the write records the event twice. Compared against the request, none of the three parts is shown to be met: nothing says what happens to an event after the last retry fails, an existing test was changed instead of kept passing, and the new tests don't cover a retry that succeeds.

That was authored. In this build the same task is run for real and the brief shows whatever happened.

Run B, the clean run. Request: "Exported CSV reports show times in UTC; they should use the account's timezone like the dashboard does."

Wireframe screens: a list of finished runs sorted by what needs the user; the brief; evidence ("Looked for: … Found: …", with before and after for a changed assertion); why (the agent's explanation and the case against it); second opinion ("Examined: … Not examined: …", numbered disagreements with evidence, no score); decide. Evaluators liked the "looked for / found" form, the "examined / not examined" line, and the case against. Keep all three.

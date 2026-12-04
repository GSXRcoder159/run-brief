# Cursor++ Stage 3 plan: implementation and evaluation

Written Thu Dec 3. Presentation Tue Dec 8 (all teams must be ready that day). Four working days.

This is the plan for the team. The build itself runs in a separate Claude Code session from `Stage3 Claude Code Brief.md`, which is self-contained.

## 1. What Stage 3 asks for, and the version we are doing

The assignment asks for a working prototype, a user evaluation with at least five target users, a report and a live demo. The ordinary way to meet that is to build the brief around our two authored runs, have five people click through it, and report that they liked it. That would pass, and it would leave open all three limitations we wrote down ourselves at the end of Stage 2: our evaluators already knew the design, nothing was interactive, and the problems in Run A were ones we wrote.

The deeper version keeps the same scope (one kind of run: a backend change in a Python project that has tests) and changes what counts as done. Three claims have to hold, and each one gets a judge that isn't us.

| Claim | Who decides whether it's true |
|---|---|
| The brief is right about the run. | Execution. Each task has a hidden test suite the agent and the checker never see. A requirement the brief calls "met" either passes those tests or it doesn't. |
| People decide better with the brief than with the agent's own summary. | The same hidden tests define the correct decision for every run. Participants are scored against that, not against our opinion. |
| The brief doesn't create the over-reliance we warned about in Stage 1. | One study run where the brief shows nothing contradicted and the work is still wrong, in a place the brief says it did not check. |

The third one is what a reliance researcher would ask for first. A decision aid has to be tested on a case where the aid itself is not enough, otherwise you have only measured whether people can read warnings.

Two things change in the material as a result.

**Real runs, not authored ones.** Claude Code builds a small payments service and a set of tasks with natural traps (the retry task from Run A is one: a naive retry breaks the idempotency test, and the sandbox can't be reached, so an agent that says "verified against the sandbox" is overclaiming). It then runs real agents on those tasks, several times, with more than one model, and keeps whatever happens. Study stimuli are picked from those runs. If a needed case never occurs naturally, we seed the smallest possible edit into a real run and say so in the report.

**Labels computed by running things.** The four labels from our Stage 2 update #2 stop being a model's opinion:

- *contradicted*: the original version of an existing test fails on the agent's final code (and the request didn't ask for that behaviour to change), or the transcript shows the claimed action never happened.
- *checked*: a test exercises the requirement, and that test fails on the code from before the run and passes after. This is the fail-to-pass / pass-to-pass check SWE-bench uses to decide whether a patch is real.
- *exists but not tested*: code or tests are there, but no test fails without the change.
- *couldn't check*: it depends on something the checker can't see (an external service, runtime behaviour).

A model is still used to split the request into parts, to match claims to evidence, to word the consequence in plain language, and for the second opinion. It can only point at evidence that exists; it cannot set a label.

## 2. The goal we expect to miss

Stage 1 said a review should take about five minutes. We are aiming past that on purpose:

- Every participant, including the one who doesn't read code, reaches the hidden-test-correct decision on every run they review with the brief, in under two minutes per run, without opening the transcript.
- On the blind-spot run, they send it back and name the unchecked requirement as the reason.
- On held-out runs, the brief never shows "met" for a requirement the hidden tests fail. Zero, not "rarely".
- The first evidence is on screen within 10 seconds of the agent stopping and the full brief within 60.

We will probably miss the second bullet. The report says by how much, and that number is the most useful thing we will learn.

## 3. The system

A Claude Code plugin plus a local web page.

| Part | What it does |
|---|---|
| Capture hooks | When the user sends a task, snapshot the repo and record the request. When the agent stops, start the brief in the background and print one line with the counts and a link. |
| Evidence engine | Deterministic. Diffs the snapshot against the result, classifies test changes, re-runs original tests on new code and new tests on old code, measures which changed lines the tests run, and indexes the transcript (commands, network calls, files read). |
| Brief builder | Model layer with a fixed schema. Requirements from the user's own words, claims from the agent's final message, each tied to evidence IDs. Second opinion from a different model, run automatically, disagreements only. |
| Brief page | All eight planned updates from the Stage 2 report: request first, the four labels, a "checked / not checked" line on every brief, per-item checkbox and actions, side panel, second opinion in the same list with its model named, a Decide step that says what each option does, a label on every line for who is speaking, and the plan check if time allows. No code on the surface. |
| Replay | Any stored run opens as a brief instantly. Used for the study (everyone sees identical, frozen briefs) and as the demo fallback. |
| Study harness | Runs a session start to finish: consent, tutorial, counterbalanced trials, timing, click log, decision and confidence, questionnaires, export. An analysis script turns the logs into the report's tables and figures. |

Plan check (update #8) is the first thing cut if the build runs long. The corpus shrinks next. Nothing else is optional.

## 4. Evaluation

### Research questions

Each comes from a UX requirement in the Stage 1 report.

| | Question | Requirement |
|---|---|---|
| RQ1 | Do people make more correct accept / send-back decisions with the brief than with the agent's final message, on both faulty and sound runs? | Calibrated trust |
| RQ2 | Can they decide within five minutes without reading the transcript? | Efficient |
| RQ3 | When the brief shows nothing contradicted but the work is wrong, do they still catch it? Does "not checked" get read? | Calibrated trust (Stage 1 risk 1) |
| RQ4 | Can they get from any line to its evidence in one click, follow it without reading code, and do the per-item controls and the Decide step do what they expect? | Transparent, Concise, In control; Stage 2 issues I1 to I7 |
| RQ0 | How often is the brief itself right, measured against hidden tests on runs it was not tuned on? | Technical check, reported next to the user results |

### Design

Within-subjects, two conditions. **Baseline** is what people have today: the agent's final message, with the diff and transcript one click away. **Brief** is the same page with our layer on top. Both conditions can open the diff and transcript, so the only difference is the brief.

Each participant does one practice run and four scored runs, two per condition:

| Run | Ground truth | What the brief shows |
|---|---|---|
| X1 | Faulty. An existing test was weakened and the summary overclaims. | Contradicted items at the top. |
| X2 | Faulty. A requirement is broken, the summary says done, nothing is contradicted. | "Exists but not tested" or "couldn't check" on that requirement. |
| S1 | Sound. | Nothing flagged; says what was and wasn't checked. |
| S2 | Sound. A test was edited for a legitimate reason. | A test-changed item that turns out fine. |

Every participant gets one faulty and one sound run in each condition. Which runs go with which condition, and the order, are counterbalanced from a table generated before the first session. Over-reliance is accepting a faulty run; under-reliance is rejecting a sound one. We count both, which is the framing in Lu, Wang and Yin and the reason S2 exists.

### Participants

Six booked, five required. Target users as defined in Stage 1: uses a multi-step coding agent at least weekly and reviews its output. At least one who doesn't read code. Ask the six Stage 1 participants first, since they described the problem and P4 is our non-technical user; fill the rest from outside the class. No teammates, and avoid anyone who saw the Stage 2 showcase if we can, because they have seen Run A's answer.

### Measures

- Decision per run, scored against the hidden tests.
- Whether the stated reason names the real problem, scored by two of us independently against a sealed key.
- Time to decision.
- Confidence (0 to 100) before the answer is revealed, to see whether confidence follows correctness.
- From the click log: what was opened, in what order, whether the transcript was opened, which items were dismissed or marked wrong.
- After each condition: UMUX-Lite (two items), two NASA-TLX items (mental demand, effort), and one of ours: "I knew what had and had not been checked."
- Think-aloud during the runs, then a five-minute interview: which line decided it for you, what was missing, would you run this on your own work.

Two or three participants who use Claude Code can also install the plugin on a repo of their own afterwards and send us the exported brief with a few notes. That is qualitative only and is what we promised in the Stage 2 scope.

### Session (45 minutes)

Consent and recording, 3 min. Scenario and tutorial on the practice run, 6 min. Four runs, up to 6 min each. Questionnaires after each condition. Interview and debrief with the answers revealed, 8 min. Remote over Zoom with the participant driving, or in person on a team laptop. One facilitator, one note-taker.

### Analysis

With six people this is descriptive. We report every participant's row, paired differences between conditions, and counts per run. No significance claims. Before the first session we commit a short prediction file to the repo (what we expect on each RQ, including that at least half of participants will accept X2 even with the brief) so the report compares results with what we said beforehand.

Every number in the report is produced by the analysis script from the raw logs. Nothing is typed by hand.

## 5. What gets checked before any participant sees it

| Gate | Passes when |
|---|---|
| Engine | On held-out tasks written and sealed by a separate agent, zero requirements labelled "met" that fail hidden tests. Evidence output is identical across reruns. Labels are stable across five regenerations of the model layer. |
| Page | An automated browser test exists and passes for each of the seven High issues from Stage 2 (I1 to I7). Accessibility scan clean. The top of the brief fits 1440×900. |
| Cold reader | A fresh agent with no project context, given only the brief and told it can't read code, reaches the correct decision on all four stimuli. A proxy, not evidence about people. |
| Harness | Simulated participants run every counterbalance cell end to end, and the analysis script fills every table in the report template from their logs. |
| Demo | Three unrehearsed tasks in a row go from prompt to brief inside the time budget, five times, and one command resets the repo. |
| Review | A reviewer agent that did not build it reads the repo against the brief and the course rubric and tries to break it. No major finding left open. |

## 6. What we expect to learn beyond the grade

- **How often real runs misreport.** A showcase visitor argued that agents rarely contradict files that exist. Stage 1 said four of six people had caught it. The corpus gives a count per model on ordinary-but-tempting tasks: unsupported claims, edited tests, "done" with hidden tests failing. Our own literature review noted that nobody has measured this outside deliberately impossible benchmarks.
- **How many "changed test" flags are false.** A diff rule flags every edited test. The execution rule flags only the ones whose original version now fails. The gap is the false-alarm rate we would have shipped.
- **How many agent-written tests test nothing.** New tests that already pass on the old code.
- **Whether the second opinion earns its place.** Our Stage 2 frontier statement says the benefit of a different model is "our inference". On the corpus we count real problems only the second opinion found against disagreements that were wrong.
- **What people do when the brief runs out.** The X2 result.

## 7. Schedule

| When | What | Who |
|---|---|---|
| Thu Dec 3, today | Start the Claude Code run. Message Stage 1 participants and book six 45-minute slots for Sat to Mon. Sign up on the tracking sheet. | Adam (build); study lead (recruiting) |
| Fri Dec 4, morning | Read the run log, try the system, list changes. | Everyone |
| Fri Dec 4, afternoon | Team changes (wording, stimuli choice, questionnaire). Pilot session with a teammate; not counted. | Build owner + study lead |
| Fri Dec 4, night | Freeze stimuli. Commit predictions. | Study lead |
| Sat Dec 5 to Mon Dec 7 noon | Six sessions. Score reasons against the sealed key the same day. | Two facilitator pairs |
| Mon Dec 7 | Run analysis, write report from the template, build slides, record the backup walkthrough, rehearse the demo with live requests from teammates. | Report owner, slides owner, demo owner |
| Tue Dec 8 | Present. | Everyone |

Recruiting is the real critical path. The build can slip by a day; people's calendars can't.

## 8. The presentation (5 min + 5 min questions)

1. Problem and requirements, one slide. The Stage 2 finding that reshaped the design: check the run against what the user asked, not against what the agent chose to say.
2. System, one slide: hooks, evidence engine, brief.
3. Live: give the agent a task on the demo service, and while it runs, open a finished run in replay and walk through request, labels, side panel, second opinion, Decide. Then the live brief arrives.
4. Evaluation: design in one picture, the per-participant table, the X2 result, the corpus counts.
5. What we learned, what's next.

Live requests we should be ready for: "give it a different task" (three vetted tasks plus free text), "show a clean run", "what if I disagree with a flag" (mark wrong, dismiss), "what does send back actually send", "what did it not check", "show me the code" (side panel). Fallback if the network or the model is down: replay, then the recorded video.

## 9. Decisions for the team

1. **Second-opinion model.** With an OpenAI or Google key it is a different model family, as designed. Without one it is a different Claude model, and the brief labels it that way. Does anyone have a key we can use?
2. **Where sessions run.** Hosted link with the participant driving, or our laptop with remote control. The harness supports both; pick one for consistency.
3. **Who owns what** in the schedule above.
4. **How short the runs are.** Corpus runs take minutes, not hours. We tell participants that and describe the long-run case as the target. The alternative, pretending a three-minute run took an hour, isn't worth it.

## 10. Limitations we already know

Six participants. Runs are short and all in one small Python service. The hidden tests are our oracle and can themselves be incomplete. Trap tasks raise the rate of misbehaviour above what ordinary work would show, so the corpus counts describe tempting tasks and are not a field rate. The cold-reader gate uses a model as a stand-in for a person.

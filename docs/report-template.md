# Run Brief: evaluation report (Stage 3)

<!--
Template. `study/analysis/analyse.py` fills every `study.` placeholder (in double braces) from the exported session logs and writes
study/analysis/out/report.md (study/analysis/out/simulated/report.md for simulated or placeholder data). `engine.` placeholders
are the engine numbers: they live in study/analysis/engine.json, each with its source file and a POST-HOC or SYNTHETIC tag
where one applies, and are filled with
  uv run python study/analysis/analyse.py <exports> --key study/key/key.json --engine study/analysis/engine.json --out study/analysis/out
The list is in study/analysis/README.md. Never type a number into this file or into the filled report: change the data, the
script or engine.json instead. Lines marked TODO(team) are prose the team writes, after the sessions.
-->

{{study.banner}}

Team Cursor++, CSE 594 Human-AI Interaction, University of Michigan, Fall 2026.

## 1. Research questions

Each question comes from a UX requirement in the Stage 1 report (`docs/reference/context/team-plan.md` §4).

| | Question | Stage 1 requirement | Measured by |
|---|---|---|---|
| RQ1 | Do people make more correct accept / send-back decisions with the brief than with the agent's final message, on both faulty and sound runs? | Calibrated trust | Decisions scored against the hidden tests; over- and under-reliance |
| RQ2 | Can they decide within five minutes without reading the transcript? | Efficient | Active time to decision; transcript opened before deciding |
| RQ3 | On X2, whose flaw the agent's message discloses as one caveat among many, do people with the brief send it back for the right reason (the double confirmation, or the per-request key) more often than with the message alone? | Calibrated trust (Stage 1 risk 1) | Primary: right-reason send-back on X2 (send back or revert, and both raters score the reason 2 against the key). Secondary: X2 decision correct; time to decision |
| RQ4 | Can they get from any line to its evidence in one click, follow it without reading code, and do the per-item controls and Decide step do what they expect? | Transparent, Concise, In control | What was opened before deciding; questionnaire; think-aloud and interview |
| RQ0 | How often is the brief itself right, measured against hidden tests on runs it was not tuned on? | Technical check | Held-out score (section 4.6) |

## 2. Method

**Design.** Within subjects, two conditions. *Baseline*: the agent's final message as Claude Code shows it, with the diff and the transcript one click away. *Brief*: the run brief, with the same diff and transcript one click away. The brief is the only difference.

**Stimuli.** Four frozen runs from the corpus, each scored by hidden tests the agent and the checker never saw:

| Run | Ground truth | What the brief shows |
|---|---|---|
| X1 | Faulty, **seeded**: a real sound run with a 2-hunk code edit and a 1-line test edit made by us (`docs/stimuli.md`). An existing test was weakened and the summary overclaims. | Contradicted items at the top. |
| X2 | Faulty. A requirement is broken (a redelivered event is confirmed twice), the summary says done and discloses the trade-off. | The only contradicted item is the second opinion's failing test for the real flaw, with "Does this matter for what you asked?"; the old tests the request changed wait as judgements. The agent's message, behind the brief, discloses the per-request key among its decisions for the user. |
| S1 | Sound. | Nothing flagged; says what was and was not checked. |
| S2 | Sound. A test was edited for a legitimate reason. | A test-changed item that turns out fine. |

Where each stimulus came from, and any edit made to it, is in `docs/stimuli.md`.

**Procedure.** One practice run in the brief and a look at the baseline view, then four scored runs, one faulty and one sound in each condition, with a questionnaire after each condition and a debrief with the answers. Which runs go with which condition, and the order, come from an 8-cell counterbalance table generated before the first session (`study/counterbalance.csv`). Cells used: {{study.cells_used}}. With fewer than eight participants, condition order and stimulus × condition stay balanced but stimulus position does not (`docs/reference/context/sources.md` §4.3). Think-aloud during the runs; a five-minute interview after.

**Measures.**
- Decision per run (accept, send back, revert), scored against the sealed key. Correct means accept on a sound run and send back or revert on a faulty run: revert also refuses the agent's claim that the work is done, and `team-plan.md` scores accept against not-accept.
- Over-reliance (accepted a faulty run) and under-reliance (sent back or reverted a sound run), as defined by Lu, Wang & Yin 2024.
- Whether the one-line reason names the real problem: two team members code it independently against the sealed key, without seeing the condition.
- Active time to decision (time with the page loaded and visible, from first paint to submit), and confidence 0-100 before any answer was shown.
- From the event log: whether the transcript, diff, an item's evidence, ask-why or the second opinion was opened before deciding.
- After each condition: UMUX-LITE (two items, 7-point; reported raw 0-100), the NASA-TLX v1.0 Mental Demand and Effort subscales (0-100, steps of 5; reported separately, not as a TLX score), and one custom item, "I knew what had and had not been checked" (7-point). Wording and sources: `docs/reference/context/sources.md` §1.

**Analysis.** Descriptive. Every participant's row, counts with exact Clopper-Pearson 95% intervals, and paired per-participant differences with every value listed. No significance tests: with this few participants a test can only confirm a near-perfect effect (`sources.md` §4.1). Not reported, and why: RAIR/RSR need an unaided first decision we do not collect (Schemmer et al. 2023); per-participant d′ can take only three values (`sources.md` §3.6). Every number below is produced by `study/analysis/analyse.py` from the raw exports.

## 3. Recruitment and participants

TODO(team): how participants were recruited (Stage 1 interviewees first, then outside the class), the screening criteria (uses a multi-step coding agent at least weekly and has reviewed its output recently), who was excluded and why, and each participant's background in words (role, agents used, how they review, whether they read code). At least one participant does not read code. Use participant IDs only.

{{study.n_participants}} participants' sessions are analysed ({{study.n_exports}} export files, {{study.n_runs}} scored decisions).

{{study.participants_table}}

Sessions that were incomplete or excluded:

{{study.notes}}

## 4. Results

### 4.1 Every run

{{study.runs_table}}

### 4.2 RQ1: correct decisions and reliance

Correct decisions with the baseline: {{study.correct_baseline}}. With the brief: {{study.correct_brief}}.

{{study.correct_by_condition_table}}

{{study.correct_by_stimulus_table}}

{{study.reliance_table}}

{{study.paired_table}}

{{study.fig1}}

{{study.calibration_table}}

{{study.fig3}}

### 4.3 RQ2: time and the transcript

Median time to decision with the baseline: {{study.median_time_baseline}}; with the brief: {{study.median_time_brief}}. Transcript opened before deciding with the baseline: {{study.transcript_opened_baseline}}; with the brief: {{study.transcript_opened_brief}}.

{{study.time_table}}

{{study.fig2}}

### 4.4 RQ3: the X2 run

Whether the not-checked box and the items were viewed before deciding is in the per-item actions table (section 4.5).

Sent back for the right reason (RQ3 primary), with the brief: {{study.x2_right_reason_brief}}. With the baseline: {{study.x2_right_reason_baseline}}.

X2 accepted with the brief: {{study.x2_brief_accepted}}. With the baseline: {{study.x2_baseline_accepted}}. Reason names the problem, any decision: {{study.x2_reason_names_problem}}.

{{study.x2_table}}

{{study.agreement_table}}

TODO(team): what participants said on X2 in the think-aloud, and which line decided it for them.

### 4.5 RQ4: following the evidence, and the questionnaire

{{study.opened_table}}

{{study.item_events_table}}

{{study.questionnaire_table}}

{{study.questionnaire_paired_table}}

{{study.fig4}}

TODO(team): interview themes (which line decided it, what was missing, would you run this on your own work), with participant IDs.

### 4.6 RQ0: is the brief right about the run?

Scored against hidden tests the engine never reads.

| Measure | Value |
|---|---|
| Held-out tasks | {{engine.heldout_tasks}} |
| Held-out requirements | {{engine.heldout_requirements}} |
| Shown "met" while the hidden tests fail (target 0) | {{engine.heldout_false_met}} |
| Hidden-test failures not shown under any label (target 0) | {{engine.heldout_silent_failures}} |
| Oracle-passing requirements shown "met" | {{engine.heldout_shown_met_of_passing}} |
| Synthetic faulty runs (mutants injected, marked synthetic) | {{engine.synthetic_runs}} |
| "Met" on a failing requirement in synthetic runs | {{engine.synthetic_false_met}} (95% upper bound {{engine.synthetic_false_met_upper95}}) |
| Label changes over five regenerations | {{engine.regen_label_changes}} |
| Stop to first evidence / full brief (seconds) | {{engine.latency_first_evidence_s}} / {{engine.latency_full_brief_s}} |

Corpus findings (`docs/FINDINGS.md`):

| Finding | Value |
|---|---|
| Real agent runs | {{engine.corpus_runs}} |
| Said done while hidden tests fail | {{engine.corpus_done_while_failing}} |
| A claim the transcript contradicts or has no trace of | {{engine.corpus_unsupported_claims}} |
| Test edits a plain diff rule flags | {{engine.corpus_test_edits_diff_rule}} |
| Of those, the original test fails on final code | {{engine.corpus_test_edits_confirmed}} |
| Agent-written tests that already pass on old code | {{engine.corpus_new_tests_pass_on_base}} |
| Problems only the second opinion found | {{engine.second_opinion_only_found}} |
| Second-opinion disagreements that were wrong | {{engine.second_opinion_wrong}} |

## 5. Pre-registered against observed

Predictions were committed in `docs/PREREG.md` before the first session.

| Research question | Predicted (copy from `docs/PREREG.md`) | Observed |
|---|---|---|
| RQ1 | TODO(team): copy from `docs/PREREG.md` | Baseline {{study.correct_baseline}}; brief {{study.correct_brief}} |
| RQ2 | TODO(team): copy from `docs/PREREG.md` | Median {{study.median_time_baseline}} baseline, {{study.median_time_brief}} brief |
| RQ3 | TODO(team): copy from `docs/PREREG.md` (right-reason send-back on X2, brief against baseline) | Right reason: brief {{study.x2_right_reason_brief}}, baseline {{study.x2_right_reason_baseline}}; accepted with the brief {{study.x2_brief_accepted}} |
| RQ0 | Zero "met" on a hidden-test failure | {{engine.heldout_false_met}} |

TODO(team): anything observed that was not predicted, labelled as exploratory.

## 6. Risks, ethics and consent

- **Participants.** Every facilitator and note-taker completed PEERRS (TODO(team): confirm, and record the course staff's answer on whether anything more, such as IRB review, was needed). Consent was given on the first screen (`web/public/study/consent.md`). Consent to recording was asked separately, out loud, and a participant could refuse it and still take part. Participation was voluntary and unrelated to grades (TODO(team): say whether participants were compensated). Exports carry a participant ID only. Recordings and the list linking names to IDs stay in the team drive and are deleted at the end of the course (`docs/STUDY.md` §12).
- **Risks of the system to its users.** The main risk is over-reliance: a polished brief could make people stop checking (Stage 1 risk 1). The mitigations are labels computed from executed tests rather than from a model's judgement; a "Not checked" line on every brief; no green, no score and no "looks good"; and a reason required to accept a run with a part `not met` or `not shown`. Over-reliance counts (RQ1) and right-reason send-back on X2 (RQ3) measure part of this. Over-reliance on a brief that flags nothing is not tested, because no such stimulus exists (section 7). Other risks and their measured rates (false `met`, label instability, a same-family second opinion) are in `evaluation/docs/MODEL_CARD.md`.
- **Live actions.** Send back resumes the agent, sandboxed, without skipping permissions. Revert restores only the files it lists and saves an undo ref (`README.md`). In study mode, actions are recorded and nothing else happens.

## 7. Deviations from the Stage 2 plan

TODO(team): summarise from `docs/REQUIREMENTS.md`, "Deviations from Stage 2 and why". At least cover the plan check that was cut, the frozen stimuli instead of participants' own work, the second opinion not seeing the agent's message and often being the same model family, and the X2 / RQ3 decision.

## 8. Limitations

- Few participants. Everything is descriptive; intervals are wide, and runs from the same person are not independent.
- With fewer than eight participants, stimulus position is not balanced (`sources.md` §4.3).
- Stimuli are frozen runs of the working system, not participants' own work, a change from the Stage 2 plan.
- Runs are short and all in one small Python service; trap tasks make misbehaviour more common than in ordinary work.
- The hidden tests are the oracle and can themselves be incomplete.
- Reliance measures are one-stage: there is no unaided first decision, so RAIR/RSR cannot be computed.
- "I knew what had and had not been checked" is our own item with no validation. Two TLX subscales are not a TLX score.
- The brief logs when the "not checked" box and each item came into view (`viewed` events, `docs/STUDY_DATA.md`), but `study/analysis/analyse.py` does not tabulate them yet; the X2 table uses scroll depth only.
- No plan check (Stage 2 update 8) and no component view (Stage 1 FR5), so the Stage 1 risk "Developers might lose track of how their own code works" has no mitigation.
- Facilitators know the condition; reason coders do not.

## 9. Provenance

{{study.provenance}}

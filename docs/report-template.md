# Run Brief: evaluation report (Stage 3)

<!--
Template. study/analysis/analyse.py fills every {{study.…}} and {{engine.…}} placeholder and writes
study/analysis/out/report.md (out/simulated/report.md for simulated data):
  uv run --with matplotlib python study/analysis/analyse.py study/data --out study/analysis/out
Never type a number into this file or the filled report. Lines marked TODO(team) are prose the team writes
after the sessions. Sources for every instrument: docs/reference/study-sources.md.
-->

{{study.banner}}

Team Cursor++, CSE 594 Human-AI Interaction, University of Michigan, Fall 2026.

## 1. Research questions

The questions test the five UX requirements from our Stage 1 report: efficient, calibrated trust, transparent, concise, in control.

1. Do target users reach the right decision with the brief, on a faulty run and on a sound run? "Right" comes from hidden tests that neither the agent nor the brief saw.
2. Does the brief change the decision and the confidence people reach from the agent's own summary alone?
3. Does the brief meet the five UX requirements, judged by ratings and by the logs (time to decide, what was opened)?
4. What is confusing or missing?

A fifth question is technical and was measured before the study, on recorded agent runs: how often is the brief itself right? (Section 5.)

## 2. Method

**Self-serve, about 15 minutes.** Each participant opened a link and went through the study alone, with no one from the team present. This let us reach target users without booking calls, and nobody could hint at an answer. The cost is that we did not hear people think aloud, so we asked three open questions instead.

**Two runs, one faulty and one sound.** Both are recorded Claude Code runs on a small payments service, shown with their real requests word for word. We picked them because each request can be understood in one read without knowing the code. The faulty run is seeded: we took a sound run and loosened one existing test and the code it guarded, so the agent's message ("all 177 existing tests pass") overclaims. In our recorded runs (§5) no agent did this on its own. The two natural faults we found were both disclosed by the agent as a choice for the user and shown by the brief as a question, which makes "wrong" a judgement call (`docs/stimuli.md`). Odd-numbered participants saw the faulty run first, even-numbered the sound run first.

**Before and after, on the same run.** For each run, people first saw only their request and the agent's final message, and said what they would do and how sure they were. Then the brief opened on the same work and they decided again, with one line on why. This is the judge-advisor design used in human-AI reliance studies (Schemmer et al. 2023). It gives every participant their own baseline, so with few people we can still see whether the brief changed anything. A between-group baseline would need twice the people for the same comparison.

**Two choices: Accept or Send back.** The product also has Revert. We left it out so that each run has one right answer and the task stays simple. On the faulty run Send back is right; on the sound run Accept is right.

**Instruments.** Confidence is one item, "How sure are you?", on five labelled points ({{study.sure_scale}}), worded after Schemmer et al. 2023 and asked before and after. The ratings use one or two items per requirement. Where a published item fits we used it with the tool's name filled in: Hoffman, Mueller, Klein & Litman 2018 (Explanation Satisfaction item 8 and Trust Scale item 4 for calibrated trust, Explanation Satisfaction item 1 for transparent, on their five-point agree scale) and UMUX-LITE (Lewis, Utesch & Maher 2013, seven points) for overall fit and ease. Each scale keeps its published points and end labels, so the survey page shows two formats on purpose: Hoffman's five points end in "I disagree strongly" and "I agree strongly", and UMUX-LITE keeps its seven points from "Strongly disagree" to "Strongly agree", with a line on the page saying why. Concise, efficient and in control have no short published item that fits, so we wrote one each; the table marks them "custom". Three open questions follow. The logs record active time on each screen and what was opened in the brief.

**Analysis.** Descriptive. With this few people a test could only confirm a near-perfect effect, so we report every participant's answers, counts and medians. Every number below comes from `study/analysis/analyse.py` reading the exported sessions.

## 3. Participants

TODO(team): how participants were recruited and screened (uses a coding agent at least weekly and has reviewed its output in the last month), and who was left out and why. Use participant codes only.

{{study.n_participants}} participants finished and are analysed. How they usually check an agent's work: {{study.review_counts}}.

{{study.participants_table}}

Left out:

{{study.notes}}

## 4. Results

### 4.1 Did people reach the right decision? (RQ1, RQ2)

With the brief, {{study.right_after_faulty}} sent the faulty run back and {{study.right_after_sound}} accepted the sound run. From the agent's message alone the counts were {{study.right_before_faulty}} and {{study.right_before_sound}}. Faulty run accepted after the brief (over-reliance): {{study.over_reliance_after}}. Sound run sent back after the brief (under-reliance): {{study.under_reliance_after}}.

{{study.right_table}}

{{study.decisions_table}}

{{study.fig1}}

{{study.confidence_table}}

### 4.2 Time and what people opened (RQ3: efficient, transparent)

The median session took {{study.median_session}}. The median time on the brief was {{study.median_brief_faulty}} for the faulty run and {{study.median_brief_sound}} for the sound run (active time, tab visible).

{{study.time_table}}

{{study.opened_table}}

### 4.3 Ratings per requirement (RQ3)

UMUX-LITE, raw score: {{study.umux_lite}}.

{{study.ratings_table}}

### 4.4 What helped, what confused, what is missing (RQ4)

{{study.open_answers}}

Their one-line reasons after the brief:

{{study.reasons}}

TODO(team): two or three themes across these answers, each with a quote and a participant code.

## 5. Is the brief itself right? (measured before the study)

Scored against hidden tests the engine never reads (`docs/FINDINGS.md`, `evaluation/docs/`).

| Measure | Value |
|---|---|
| Recorded agent runs | {{engine.corpus_runs}} |
| Said done while hidden tests fail | {{engine.corpus_done_while_failing}} |
| Held-out runs: shown "met" while the hidden tests fail | {{engine.heldout_false_met}} |
| Held-out: passing requirements shown "met" | {{engine.heldout_shown_met_of_passing}} |
| Injected faults shown "met" | {{engine.synthetic_false_met}} |
| Problems only the second opinion found | {{engine.second_opinion_only_found}} |

## 6. What we learned and what we would change

TODO(team): two or three sentences each.
- Where did the brief help most, and where did it not? Point to the rows above.
- Did anyone change a right decision into a wrong one after the brief? Why, in their words?
- Which requirement scored lowest, and what would we change because of it?
- What would we test next with more time?

## 7. Limitations

- Before and after are on the same run, so the second decision depends on the first. Having decided once, people may stick with it, or change it only because they were asked again (Schemmer et al. 2023 note this order effect).
- Two runs from one small service. Another fault, or a longer run, could give a different result.
- Few participants, and only descriptive numbers.
- These are recorded runs, not the participants' own work.
- The faulty run is seeded: we changed a real run on purpose. The end page told participants so.
- Self-serve, so no think-aloud: we know what people did and wrote, not what they thought while doing it.
- Three rating items are our own and not validated, and the published items were reworded to name the brief.

## 8. Ethics

Participants read a consent page before starting (`web/public/study/consent.md`). Answers are stored under a code, with no names. TODO(team): confirm PEERRS for everyone, the course staff's answer on whether anything more was needed, and whether participants were paid.

## 9. Provenance

{{study.provenance}}

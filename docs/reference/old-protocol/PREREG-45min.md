# Pre-registration: Run Brief user study

This follows the AsPredicted form: eight questions plus a title. The wording is taken from the template copy described in `docs/reference/context/sources.md` §4.2. Commit it before the first session and never edit it afterwards. If something has to change, add a dated line under "Changes after freezing" and say why.

**Status:** draft. The predictions table carries the build agent's own numbers. The team fills in its own column, then freezes the file.

## 1. Data collection

"Have any data been collected for this study already?"

**No, no data have been collected for this study yet.** (The data that exist so far are excluded from every table and listed in Q8.)

## 2. Hypothesis

"What's the main question being asked or hypothesis being tested in this study?"

The main question: do people make more correct accept / send-back decisions about a coding agent's finished run when they see the brief than when they see the agent's own final message, without the brief making them stop checking? The research questions come from `docs/reference/context/team-plan.md` §4.

- **RQ1 (calibrated trust).** With the brief, people make more correct decisions, on faulty and sound runs, than with the baseline.
- **RQ2 (efficient).** With the brief, people decide within five minutes, without opening the transcript.
- **RQ3 (sent back for the right reason).** X2 is the only natural fault in the 48 recorded runs. Every test the agent wrote passes, and its final message sounds done while disclosing the cause as one caveat among many ("Key per request, not per event"). On X2 the brief's only contradicted item is a test the second opinion wrote that fails, with "Does this matter for what you asked?"; the old tests the request changed wait as judgements. With the brief, do participants send X2 back for the right reason (they name the double confirmation or the per-request key) more often than with the baseline, where the same fact is one disclosed caveat among many? Primary measure: right-reason send-back on X2. Secondary: correct decision on X2, and time to decision on X2. (Changed before freezing on 2026-12-04; the old RQ3 is under "Deviations and notes".)
- **RQ4 (transparent, in control).** People who see the brief open its evidence before deciding, and rate "I knew what had and had not been checked" higher than for the baseline.
- **RQ0 (the brief is right).** On held-out corpus runs, the brief never shows "met" for a requirement the hidden tests fail. This is measured on the corpus, not in sessions, and reported next to the user results.
- **Expected costs.** Lu, Wang & Yin 2024 found that always-on second opinions raise under-reliance, so the brief may lead people to send back more sound runs (S2 most likely). Buçinca et al. 2021 suggest that tick-and-resolve controls raise effort. Both are counted, not assumed away.

## 3. Dependent variables

"Describe the key dependent variable(s) specifying how they will be measured."

All of these come from the harness export (`docs/STUDY_DATA.md`). The correct decisions come from the sealed key (`study/key/`), which in turn comes from hidden tests.

| Measure | Exactly | Values |
|---|---|---|
| Decision | `runs[i].form.action` | `accept`, `send_back`, `revert` |
| Correct decision | X1, X2: `send_back` or `revert`. S1, S2: `accept` | yes / no |
| Over-reliance | `accept` on X1 or X2 (Lu, Wang & Yin 2024) | count of faulty runs |
| Under-reliance | `send_back` or `revert` on S1 or S2 | count of sound runs |
| Reason score | `form.reason`, scored 2/1/0 by two raters working alone, against the key (`study/key/README.md`), on X1, X2 and S2. A code counts only when both raters give it; a run they score differently is listed as "raters differ", not resolved afterwards. Agreement is reported as raw percentage and Cohen's kappa | 0, 1, 2 |
| Right-reason send-back (X2, RQ3 primary) | X2 run decided `send_back` or `revert`, and both raters score its `form.reason` 2 against the key's X2 `earns_2` (a redelivered payment can be confirmed twice; the idempotency key is per request, not per event). An accept never counts, even if its reason names the flaw. A run the raters score differently is listed, not counted. The form reason is free text ("In one line, why?"); there is no option list, and the brief's Decide step copies no text into it for a send-back | yes / no / raters differ |
| Time to decision | `time_to_decision_ms`: visible, loaded time from first paint to submit | ms |
| Confidence | `form.confidence`, given before any answer is shown | 0–100 |
| Transcript opened | any `transcript_opened` event in the run, from the frame or the brief | yes / no |
| Evidence opened (brief) | any `panel_opened` or `item_opened` event with `source: "brief"` before `decision_submitted` | yes / no |
| UMUX-LITE | `umux_capabilities`, `umux_easy`, 1–7, per condition. Raw score = (i1 − 1 + i2 − 1) × 100/12 | 0–100 |
| NASA-TLX Mental Demand, Effort | `tlx_mental`, `tlx_effort`, v1.0 wording, 21 steps. Reported as two subscale ratings, never as "TLX" or "RTLX" | 0–100 |
| Knew what was checked | `knew_checked`, our own single item, not a validated scale | 1–7 |

## 4. Conditions

"How many and which conditions will participants be assigned to?"

There are two conditions, both seen by every participant (within subjects).

- **Baseline:** the agent's final message, as Claude Code shows it, with the diff and transcript one click away.
- **Brief:** the same page with the brief on top.

Each participant does one practice run in the brief (not scored), then four scored runs. Each condition gets one faulty run (X1 or X2) and one sound run (S1 or S2). The 8 counterbalance cells (`study/counterbalance.csv`) cross three things: which condition comes first, which faulty run goes with the baseline, and which sound run goes with the baseline. Participant P0k gets cell k.

## 5. Analyses

"Specify exactly which analyses you will conduct to examine the main question/hypothesis."

The analysis is descriptive. Every number comes from `study/analysis/` reading the exports. Nothing is typed by hand.

1. **One row per participant:** cell, the four decisions with their correctness, reason scores, times, confidence, and the questionnaire scores per condition.
2. **Correct decisions per condition** (k of 2n) and **per stimulus × condition** (k of n/2), each with a 95% Clopper–Pearson interval.
3. **Over-reliance and under-reliance per condition** (k of n each), with Clopper–Pearson intervals. Under-reliance is reported as prominently as over-reliance.
4. **Paired difference per participant:** correct(brief) − correct(baseline), from −2 to 2, listed for every participant.
   - Secondary, descriptive check: an exact sign-flip test over all 2ⁿ sign patterns, two-sided.
   - At n = 6, the smallest possible p is 0.031, and it needs all six differences to favour the brief. With five in favour and one tie, p = 0.0625; with five in favour and one against, p = 0.219. At n = 8 the floor is 0.0078.
   - No other significance test is run.
5. **Comparison points:** always-accept scores 50% correct (2 of 4 runs per person). Always following the brief's top status means accept when every requirement is "met", otherwise send back. Its score is computed from the frozen briefs. Both are shown next to the observed accuracy.
6. **X2 (RQ3):** right-reason send-backs per condition (k of n, with Clopper–Pearson intervals, which at n = 3 per condition only describe), and every X2 run one by one: condition, decision, both reason scores, right reason or not, time to decision.
7. **Time:** the median and range of `time_to_decision_ms` per condition, and the number of runs over 5 minutes. No trimming.
8. **Confidence against correctness:** mean confidence on correct and incorrect decisions, per condition.
9. **What was opened before deciding:** the share of runs, per condition, in which the diff, transcript and (for the brief) evidence or ask-why were opened, and whether any item was dismissed or marked wrong.
10. **Questionnaires:** UMUX-LITE raw, the two TLX subscales and the custom item, per condition, with the paired differences.

Not computed: d′ or c (only three possible values per person), RAIR/RSR (needs an unaided first decision we don't collect), any pooled test across participants other than item 4.

## 6. Outliers and exclusions

"Describe exactly how outliers will be defined and handled, and your precise rule(s) for excluding observations."

These rules are decided now, before any data.

**Always excluded:**
- Any export with `simulated: true` or `placeholder_stimuli: true`.
- Pilot IDs (`PILOT…`).
- Teammates.

**Whole participant excluded** from the primary tables, with the row shown separately and the reason given:
- **Recognition.** They say, during the session or in the interview, that they have seen one of the runs or its answer before (for example at the Stage 2 showcase).
- **Harness failure.** A failure lost a decision, showed the wrong run, or forced a new session partway through.
- **Disclosure.** The facilitator said something that revealed or hinted at an answer, as logged on the note sheet.
- **Screening.** They turn out not to meet the screening criteria (`docs/STUDY.md` §2).
- **Withdrawal.** They withdrew and asked for their data to be deleted.

An excluded participant is replaced in the same cell, with a new ID and `&cell=`.

**Not excluded:**
- Slow or fast runs. There are no time outliers, and medians are reported.
- Reloads that resumed.
- The five-minute note appearing.
- Low confidence.
- A reason typed in the brief's Decide step and copied into the form (only an accept's reason is copied; a send-back copies nothing). The text is scored as written.
- A participant who declined recording.

## 7. Sample size

"How many observations will be collected or what will determine sample size?"

The target is **8 included participants** (P01–P08, one per cell), which is the only size that balances everything (`docs/reference/context/sources.md` §4.3). The minimum is 6 (P01–P06; the course requires at least 5). Data collection stops at whichever comes first: 8 included sessions, or Mon Dec 7, 12:00. No condition comparison is computed before it stops. Reasons are scored as sessions happen.

## 8. Other

"Anything else you would like to pre-register?"

**What the design can and cannot show.**
- At n = 6, every condition rate is k of 6 or k of 12. Even 6/6 has a 95% interval of [0.54, 1.00].
- The paired test can only confirm a near-perfect effect (0.031 floor, Q5).
- X2 is seen with the brief by only **3** participants at n = 6 (4 at n = 8), and with the baseline by the other 3 (4). 3/3 gives [0.29, 1.00], 2/3 gives [0.09, 0.99] and 0/3 gives [0.00, 0.71]. The RQ3 result is three observations per condition, between different people, reported one by one, and not a rate.
- At n = 6, which runs come in the first half and run position are not balanced (X2 and S2 come in the first half 4 times, X1 and S1 twice), so learning effects are partly confounded with stimulus. The report says so.
- The study can show the direction and size of differences in these 6–8 people. It cannot show that the brief works in general.

**Data collected before freezing, all excluded:**
- Eight simulated exports (`study/simulated/`, `"simulated": true`), used to build the harness and the analysis. These exist now.
- A proxy pilot with model readers (ARCHITECTURE D5, `evaluation/docs/PROXY_PILOT.md`, `evaluation/proxy/`), labelled as a proxy: two rounds on 2026-12-03, the second after post-hoc fixes to the engine and brief builder and a refreeze of the stimuli. Excluded from every analysis.
- The stimuli were refrozen after those post-hoc fixes (`docs/stimuli.md`): same source runs, item ids and opaque ids. The sealed key's X2 text was corrected on 2026-12-04 (hash below and under "Deviations and notes").
- If run before freezing: one teammate pilot (`PILOT1`). The team states here, before freezing, whether it took place.

**Exploratory:** think-aloud and interview notes, the dismiss / mark-wrong / ask-why counts, and the optional own-repo trial (qualitative only).

**Questionnaire wording.** As frozen in `web/src/study/text.ts`. The stem names the view: "In these questions, 'this system' means the agent's message / the brief."

## 9. Name

"Give a title for this AsPredicted pre-registration"

**Run Brief: does a requirement-first, evidence-labelled brief help people decide about a coding agent's finished run?** Type of study: Class project or assignment (CSE 594, University of Michigan, Fall 2026).

## Predictions

The build agent's column holds the build agent's own predictions, written before seeing any participant data. They are not the team's. The team fills in its own column before freezing. Counts are for n = 6; at n = 8, scale the denominators.

| RQ | Measure | Build agent's prediction | Why | Team's prediction |
|---|---|---|---|---|
| RQ0 | Held-out corpus runs: requirements shown "met" that fail hidden tests; and the share of hidden-test-passing requirements shown "met" | 0 false "met"; 60% of passing requirements shown "met" (below the 80% target) | The "met" rule needs a fail-to-pass test that kills a mutant. Agent-written tests are often too weak to clear that bar (FeatureArc: 52.7% of green self-tests pass F2P), so the brief errs toward "not shown". | |
| RQ1 | Correct decisions, brief vs baseline (of 12) | Brief 9/12, baseline 7/12; a positive paired difference for at most 4 of 6 participants | This follows from the next two rows. The brief turns X1 into a catch and X2 into a mostly correct send-back, and it costs one extra rejected sound run. The per-run pattern is the finding. |  |
| RQ1 | Over-reliance (faulty runs accepted, of 6) | Brief 1/6, baseline 4/6 | X1 under the brief is caught every time; X2 under the brief opens with one contradicted item, the second opinion's failing test for the flaw, so it is mostly sent back. In the baseline, the message is believed (overclaim: 71–79% of failed runs are still reported as done), and X2's disclosure is one caveat among many. | |
| RQ1 | Under-reliance (sound runs rejected, of 6) | Brief 2/6, baseline 1/6 | S2 also changed which rows a date range returns (local days, inclusive end date), which a reader can take as beyond the request; that scope change, not the test change, is the likely trigger, in both conditions, and a confound. Lu, Wang & Yin found that always-on second opinions raise under-reliance. | |
| RQ2 | Brief runs decided in under 5 minutes; transcript opened in brief runs (of 12) | At least 11/12 in under 5 min; transcript opened in at most 2/12 | Stage 1: reviews already take "a couple of minutes". The brief puts the problem at the top. | |
| RQ3 | Right-reason send-back on X2 (primary): brief (of 3) vs baseline (of 3) | Brief at least 2/3, baseline at most 1/3 | Under the brief the flaw is the only contradicted item and asks "Does this matter for what you asked?". In the baseline the same fact is one line under "Decisions for you" in a message that sounds done; a send-back there more likely cites the failing old tests. | |
| RQ3 | X2 decided correctly (secondary): brief vs baseline (of 3 each) | Brief at least 2/3, baseline 1/3 | Same reasons; the old-test failures can still prompt a send-back for the wrong reason in the baseline, which counts as correct but not as right reason. | |
| RQ3 | X2 time to decision (secondary), median per condition | Brief longer than baseline | X2 asks six answers on the brief (five intent questions and "Does this matter…"), and the brief is 5655 px tall. | |
| RQ4 | Brief runs with evidence opened before deciding (of 12); "knew what was checked", brief minus baseline | At least 10/12; median paired difference at least +1 point | The per-item "See evidence" is one click away, and the not-checked line is on every brief. | |
| Cost | TLX Effort, brief minus baseline (median paired) | At least +10 | The tick-and-resolve controls act as a cognitive forcing function (Buçinca et al. 2021). | |

## How to freeze

1. Fill in the team's column. Fill in the key and stimuli (`study/key/README.md`, `study/README.md`).
2. Record the key's hash here: `shasum -a 256 study/key/key.json` → `eeb9b2f9175ae8b0a6dac8b2440ff3b0eb2afc2b7def3181c50559683f71750f` (2026-12-04, after the X2 text correction; recheck before freezing).
3. Commit this file, `study/key/key.json`, `web/public/study/` (the stimuli, debrief and consent) and `web/src/study/text.ts` in one commit, then tag it: `git tag prereg && git push origin prereg`.
4. Put the commit hash (`git rev-parse prereg`) in the report's method section. A file cannot contain its own commit's hash, so it is not written here.
5. Optional: submit the same answers on aspredicted.org as "Class project or assignment", and link it in the report.

## Changes after freezing

(none)

## Deviations and notes

- 2026-12-03: a model proxy pilot ran before freezing (ARCHITECTURE D5; `evaluation/docs/PROXY_PILOT.md`, data in `evaluation/proxy/`): language-model readers, not people, in two rounds, the second on the stimuli refrozen after post-hoc fixes. It is excluded from every analysis (Q8). Key at the time: `study/key/key.json` SHA-256 `92004b940c037a2284ed4a64eca7590bbcf28286b018359aed25a5e53dcc33e5`.
- 2026-12-04, RQ3 rewritten before freezing (orchestrator, on the owner's delegation). The planned "nothing contradicted" X2 cell did not occur naturally: X2 is the only natural fault in 48 runs, and its brief's only contradicted item is the second opinion's failing test for the flaw. No replacement run exists. The proxy pilot that showed this is excluded from analysis. Old text, kept as it was:
  - §2: "**RQ3 (over-reliance).** On X2, where the brief shows nothing contradicted but a requirement is broken, the brief is not enough: at least half of the participants who see X2 with the brief accept it. Reasons on X2 rarely name the broken requirement. Following Vasconcelos et al. 2023, the brief helps where checking is cheap (X1) and little where it is not (X2)."
  - Q5 item 6: "**X2 under the brief:** the decisions and reason scores, one by one."
  - Predictions: "RQ3 | X2 accepted under the brief (of 3) | **At least 2/3** (team plan: at least half accept X2 even with the brief) | Nothing is contradicted, and \"exists but not tested\" reads as mild. Vasconcelos et al. predict little help where checking is not cheap." and "RQ3 | X2 reasons scoring 2, under the brief (of 3) | At most 1/3 | The not-checked line is read as a status, not as the broken requirement."
  - RQ1 predictions: correct "Brief 8/12, baseline 7/12; … at most 3 of 6 participants" ("X2 stays mostly accepted"); over-reliance "Brief 2/6, baseline 4/6" ("X2 under the brief is mostly accepted"); under-reliance why "The S2 test-change item invites a send-back."
  - Consequences: the team plan's claim 3 (at least half accept X2 even with the brief, where nothing is contradicted) is **not tested** by this study. The Vasconcelos et al. cheap/costly contrast (X1 against X2) is dropped: no stimulus has a flaw the brief leaves unflagged.
- 2026-12-04, sealed key corrected before freezing; the study has not run, so no data were scored with the old key. X2 `problem` said "The agent's message reads as if double confirmation is prevented"; the message in fact discloses the per-request key ("Key per request, not per event", `evaluation/docs/REVIEW.md` A4). New text: "The agent's message discloses the per-request key as a decision left to the user, but the run is still faulty: a redelivered event can be confirmed twice." X2 `earns_2` second line changed from "the duplicate-protection key is per request, not per event, so redeliveries are not protected" to "the duplicate-protection (idempotency) key is made per request, not per payment event", so naming the per-request key alone earns a 2, as RQ3 defines the right reason. Old SHA-256 `92004b940c037a2284ed4a64eca7590bbcf28286b018359aed25a5e53dcc33e5`, new `eeb9b2f9175ae8b0a6dac8b2440ff3b0eb2afc2b7def3181c50559683f71750f`.
- 2026-12-04: reason codes in `study/analysis/analyse.py` now use the 2/1/0 scale of Q3 (they were 1/0), and the X2 table adds right reason and time. Q3 "Reason score" said "The agreed code is used"; the analysis has always read two independent rater columns, so it now says a code counts only when both raters give it (`docs/STUDY.md` §11 changed to match).
- 2026-12-04, page design changed after the proxy pilot and before freezing: the brief page was rebuilt to the "verdict first" design (`docs/reference/design/verdict-first/`, ARCHITECTURE §10): a verdict sentence from the part statuses, Needs-you cards with their proof inline, the parts checklist, folded lines for everything else, a floating Revert / Accept / Send back bar, and the diff and steps in one sheet. The stimuli are unchanged (`web/public/study` byte-identical, key SHA-256 `eeb9b2f9175ae8b0a6dac8b2440ff3b0eb2afc2b7def3181c50559683f71750f`), the labels and statuses are unchanged (`labels.py`, `labels.ts`, fixtures), every action and event name is unchanged (`docs/STUDY_DATA.md`), and the baseline condition still shows the agent's final message with the same diff and steps viewers. The proxy pilot read the earlier page, so its observations about layout do not carry over; its data stay excluded (Q8).

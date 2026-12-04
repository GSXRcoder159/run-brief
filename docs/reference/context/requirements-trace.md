# Requirements trace for the Stage 3 build

Every requirement, promise, issue, participant fact and rubric line the Stage 3 build has to satisfy, each with its source and a quote copied from that source. The Flag column marks places where `build-brief.md` disagrees with the source, narrows it, or claims something the source doesn't say.

**Sources.** `PD` = `project-description.md` (course project description, which holds the Stage 3 rubric). `SY` = `syllabus-stage3.md`. `S1` = `stage1-report.md`. `S2` = `stage2-report.md`. `W*` = Stage 2 wireframe PDFs in `../../../designs/`, text read with `pdftotext`. `BB` = `build-brief.md`.

**How the quotes were checked.** Each quote was checked by script as an exact substring of its source. Before matching, the script collapsed whitespace, made curly quotes straight and removed markdown link syntax. Quotes from the wireframes were checked against `pdftotext` output. Where a row has several quotes, they are separated by ` // `. All 177 quotes matched (`checked 177 quotes, 0 failures`, 2026-12-03); a mutation test (two quotes altered) produced 2 failures, so the check is not vacuous.

**Flag legend.** **CONFLICT**: the brief contradicts the source. **NARROWED**: the brief keeps the idea but drops part of it. **NOT IN SOURCE**: the brief attributes something to a report that the report doesn't contain. **GAP**: the source asks for it and the brief doesn't mention it. **OK**: the brief matches the source. **UNVERIFIED**: no primary source found in these documents.

## Surprises first

1. **The talk is 5 minutes plus 5 minutes of audience questions, not a 5-minute demo** (C7). The talk also has to include a refresher, system design, a walk-through with live requests, evaluation method and results, and a reflection (C9). `DEMO.md`'s "five-minute demo script" cannot take the whole slot.
2. **The presentation date is not fixed** (C8). The course says "Dec 8 and 10", "ready to present on Dec 8", in random order. The brief says "We present live on Tuesday Dec 8". Dec 8, 2026 is a Tuesday (checked), but the team's slot may be Thursday Dec 10.
3. **Required deliverable missing from the brief** (C6). The Stage 3 tab needs "either a link to your system or a video-recorded walkthrough". Nothing in the brief produces a hosted link to the system or a recorded walkthrough. The hosted static link is for the study harness only.
4. **"Accepting asks for a reason" was narrowed** (U6, RK1). Stage 2 promised this for "a serious open problem", and Stage 1 promised that "any red flags require someone to sign off". The brief triggers it only for a *contradicted* item. On stimulus X2, where nothing is contradicted, accepting would never ask for a reason.
5. **Stage 2 promised participants could "try it on their own work"** (SC2). The brief's study uses frozen stimuli. That is defensible for scoring against hidden tests, but the report should say the plan changed and why.
6. **Two claims in the brief are not in the Stage 2 report.**
   - "Evaluators liked the 'looked for / found' form". The phrase appears only in the wireframes (W2b–W6). E2 actually complained that "'Looked for' and 'Not looked at' sound alike".
   - The second-model benefit being called "an inference". The word is not in the Stage 2 report. `team-plan.md` attributes it to a "Stage 2 frontier statement", which is not in any of these documents.
7. **Stage 1 counts can't be traced to named participants.** F1, F3 and F4 say "6 of 6", but P6 is never named in any finding. F4 names only P1–P4 plus one unnamed participant. P6 appears only in the participants table.
8. **Two Stage 1 promises are left with no owner.**
   - FR6 also listed "edits outside the requested scope" and "use of ground truth or test data". Both are dropped in the brief.
   - FR5 is out of scope, which orphans Stage 1's risk mitigation for "Developers might lose track of how their own code works".
9. **The second opinion's inputs don't match FR4 as written** (FR4). Stage 1 FR4: "reports any disagreements with the agent's account". The brief withholds the agent's final message from the second opinion. It can still disagree with the transcript, diff and tests, but not with the account itself unless the claims are passed through. This is a deliberate design choice and should be stated in the model card.
10. **Re-tallying Appendix B reproduces Appendix A exactly.** I re-tallied the 59 raw issues (E1 10, E2 15, E3 22, E4 12) by taking each evaluator's max severity per merged issue. Every average and priority matches, including I2 at exactly 2.50, which sits on the High threshold.

## 1. Course rubric and rules (Stage 3)

| ID | Type | Source | Quote | Build-brief counterpart | Flag |
|---|---|---|---|---|---|
| R1 | rubric | PD | Prototype is functional, interactive, without major bugs | App. A "prototype functional, interactive, no major bugs" | OK |
| R2 | rubric | PD | Prototype covers key functionalities and fulfills system requirements | App. A; FR table below | OK. "System requirements" means Stage 1 FR1–FR7 and the UX requirements; FR5 is excluded by the team (see FR5). |
| R3 | rubric | PD | Demo is clear and addresses live requests well | App. A; DEMO.md, Demo gate | OK |
| R4 | rubric | PD | Made reasonable choices in the evaluation method, and clearly described these choices | App. A; STUDY.md, report-template.md | OK |
| R5 | rubric | PD | User study included at least 5 participants who are target users | App. A; six participants planned | OK. Participants must meet the Stage 1 target-user definition (TU1). |
| R6 | rubric | PD | Findings are clearly presented and insightful | App. A; study/analysis/ + FINDINGS.md | OK |
| R7 | grading | SY | Implementation and evaluation: 12% // Presentation participation: 4% | none | GAP (info only) |
| C1 | course rule | PD | make a working prototype of your system, e.g., web app, browser extension, VSCode plugin, etc. The system needs to be running and can be interacted with during your final presentation. | App. A; plugin + page | OK |
| C2 | course rule | PD | Conduct a user evaluation of your working system with at least 5 participants. | Study harness, six participants | OK. "Working system": the study shows frozen briefs of real runs, not the live system. Say in the report that the stimuli came from the working system. |
| C3 | course rule | PD | The goal is to evaluate whether your system achieved the desired goals or evaluation criteria (hint: often based on the UX requirements identified in your earlier user research). | Three "done" claims; questionnaire | NARROWED. The brief's RQs cover decision correctness, over-reliance and "knew what was checked" (calibrated trust). Efficient (time is logged), Transparent, Concise and In control have no explicit RQ. Map each UX requirement to a measure in PREREG.md. |
| C4 | course rule | PD | survey (after the user uses the system), qualitative feedback, log analysis, or a controlled experiment compared to a baseline | Within-subject baseline vs brief, logs, questionnaire | OK |
| C5 | course rule | PD | You will submit an evaluation report that includes your research questions to test, study method, participant recruitment and background, and results. | report-template.md | OK. The brief's template lists "participants"; add recruitment explicitly. |
| C6 | deliverable | PD | linking to your presentation slides, either a link to your system or a video-recorded walkthrough, and evaluation report | none | GAP. No link to the system and no recorded walkthrough are planned. |
| C7 | presentation | PD | Each team will present for 5 minutes, then respond to audience questions for 5 minutes. | "five minutes of audience requests against the running system"; "five-minute demo script" | CONFLICT (partial). The 5-minute talk covers C9 in full, and the demo is only one part of it. Live requests come in the Q&A minutes. |
| C8 | presentation | PD | In-class presentation on Dec 8 and 10. // All teams should be ready to present on Dec 8, as we will follow a random order. | "We present live on Tuesday Dec 8" | CONFLICT. The day is UNVERIFIED and could be Dec 10. Be ready on Dec 8. |
| C9 | presentation | PD | A quick refresher of your target problem/domain and system requirements identified // System design and implementation // Walk-through of the working system. Be ready to take live requests from the audience // Evaluation method and results // Reflection (brief, what you learned? what's next?) | DEMO.md covers only the walk-through | GAP. Slides for the refresher, design, results and reflection are not planned. |
| C10 | course rule | PD | All presentations should be made in Google Slides so you can share the link with us before the class. | none | GAP (team task) |
| C11 | course rule | PD | All team members must participate in all presentations, or otherwise lose 1% per missing one. | none | GAP (team task) |
| C12 | course rule | PD | Please post the required deliverables (e.g., user research report, prototype, user evaluation report) in the corresponding tab | none | GAP (team task) |
| C13 | course rule | PD | Team Evaluation Form to be completed by each team member individually. | none | GAP (team task) |
| C14 | course rule | PD | consider what risks this AI system might pose to users or other stakeholders, and aim to mitigate these risks | Stage 3 condition "It doesn't make people stop checking" | OK. Also see RK1–RK4. |
| C15 | ethics | SY | PEERRS training due. Required for conducting human-subjects research. | Consent text in STUDY.md | GAP. Confirm every facilitator has PEERRS before the weekend sessions. Whether IRB applies to this class study is UNVERIFIED. |
| C16 | precedent | SY | create and deploy a study where you will compare humans performing the task with and without the AI assistance | Baseline vs brief conditions | OK. Matches the course's own Assignment 3 method. |
| TU1 | target user | S1 | To take part, they needed to use a coding agent that could work through several steps on its own, use it at least once a week, and have reviewed its output recently. | App. A "use a multi-step coding agent at least weekly and review its output" | OK. Screen study participants with these three criteria. |

## 2. Stage 1 functional requirements

| ID | Type | Source | Quote | Build-brief counterpart | Flag |
|---|---|---|---|---|---|
| FR1 | FR | S1 | When a run is finished, show its outcome evidence first. Display test and CI results, key metrics, and a preview of the result, such as screenshots, video, or a live preview, before showing any code. | "FR1 outcome first (tests, results) with whether it can be trusted" | NARROWED. The preview, screenshots and video are dropped, which is reasonable for the backend-only scope. "With whether it can be trusted" comes from S2: "along with whether it can be trusted". |
| FR2 | FR | S1 | Provide a short summary on a single screen. Include what changed, how it was checked, what was not checked, and any decisions that need the user's input. | "FR2 one screen, leading with what needs the user"; "Top section fits 1440×900" | OK. "What changed" must still be on the surface, in plain words because no paths are allowed there. |
| FR2' | FR (S2 wording) | S2 | Fit on one screen and lead with what has no evidence and what needs the user. | same | OK |
| FR3 | FR | S1 | Connect each claim in the summary to its supporting evidence, such as a test, log line, diff hunk, or frame. Mark any claims without evidence as unverified. | Four labels; link validation | OK. "Unverified" is replaced by "exists but not tested" / "couldn't check". |
| FR4 | FR | S1 | Perform an independent check. A separate model reviews the change against the original task and reports any disagreements with the agent's account. | Second opinion gets the request, diff, transcript index and tests, but "not the agent's final message" | CONFLICT (deliberate). It reviews against the task, as written, but cannot see "the agent's account". Document this in MODEL_CARD. |
| FR4' | FR (S2 wording) | S2 | Give a second opinion from a different model that only lists disagreements, never a verdict. | "No score and no verdict" | OK |
| FR5 | FR | S1 | Organize changes by feature or component instead of by file. Highlight any changes to core logic. | "Out of scope: FR5" | OK (out of scope by choice). Orphans RK4. |
| FR6 | FR | S1 | Identify risky patterns, such as edits outside the requested scope, changed or deleted tests, use of ground truth or test data, and facts the agent did not look up. | "FR6 flag risky patterns: changed or deleted tests, facts not looked up" | NARROWED. "Edits outside the requested scope" and "use of ground truth or test data" are dropped. The transcript index could detect both cheaply: files written outside the request's area, and reads of `evaluation/oracle/` or fixtures. |
| FR7 | FR | S1 | Allow the user to ask questions like "why" and "how do you know" about the run. Provide answers using the transcript and code. | Ask why: "Why?", "How do you know?", free field, cites transcript steps | OK |

## 3. Stage 1 UX requirements

| ID | Type | Source | Quote | Build-brief counterpart | Flag |
|---|---|---|---|---|---|
| UX1 | UX | S1 | A typical review should take about five minutes without reading the transcript. This matches the time people already spend. | "Efficient (about five minutes, no transcript reading)"; target "under two minutes"; soft prompt at 5 min | OK (the brief's target is stricter) |
| UX2 | UX | S1 | Make what was not checked just as visible as what passed. This way, a clean summary does not appear as proof. | "A clean run must never read as an all-clear"; questionnaire item "I knew what had and had not been checked" | OK |
| UX3 | UX | S1 | Users can trace any claim to its supporting evidence with one click. | "Transparent (any claim to its evidence in one click)" | OK |
| UX4 | UX | S1 | Use plain language by default and provide more detail only when requested. | No code or paths on the surface | OK |
| UX5 | UX | S1 | The user chooses what to merge and can drill down, ask questions, or step in during a run. | "In control (the user decides, drills down, asks)" | NARROWED. "Step in during a run" is dropped, consistent with S2's deferral (ND3). |

## 4. Stage 1 risks and mitigations (promises)

| ID | Type | Source | Quote | Build-brief counterpart | Flag |
|---|---|---|---|---|---|
| RK1 | risk mitigation | S1 | If the review screen looks too polished, people might check things less carefully. (over-reliance) // Unverified items remain easy to spot, and any red flags require someone to sign off on them directly (FR3, FR6, calibrated trust). | "Accepting with a contradicted item open asks for a reason"; X2 stimulus; "No green, no score" | NARROWED. Sign-off is only required for contradicted items. "Not met" or "not shown" requirements and "couldn't check" items do not require sign-off. |
| RK2 | risk mitigation | S1 | The independent checker is also powered by AI, so it can make mistakes or miss the same issues as the main system. // Use a different AI model and show where the models disagree, along with evidence, instead of just giving a pass or fail result (FR3, FR4). | "If a non-Anthropic API key is in the environment use that family; otherwise use a different Claude model and label it truthfully as the same family" | NARROWED. Without a non-Anthropic key, the "same issues" risk the mitigation targets stays open. The label is honest, but the report should say so. |
| RK3 | risk mitigation | S1 | Issues might go unnoticed and affect other people later on. // Highlight red flags and provide a summary that anyone can read without needing the full transcript (FR2, FR6). | Consequence sentences; non-coder reader target | OK |
| RK4 | risk mitigation | S1 | Developers might lose track of how their own code works. // The component view shows what has changed in the main logic of the code (FR5). | FR5 out of scope | GAP. The risk has no mitigation. Name it in limitations. |
| NS1 | next step | S1 | Watching an actual review would help verify these findings in the future. | Study logs every interaction | OK. The Stage 3 study is the first observed review. |

## 5. Stage 2 planned updates (promises), in priority order

| ID | Type | Source | Quote | Build-brief counterpart | Flag |
|---|---|---|---|---|---|
| U1 | update | S2 | Start from the user's request. The top of the brief will list each part of the user's request and whether it was met, not shown, or not met. Each problem will be described as a consequence in plain words, with the agent's claims and the code one level down. | App. B 1; page "Top" | OK |
| U2 | update | S2 | We will use four labels instead: checked, exists but not tested, couldn't check, and contradicted. Every brief, including runs with no flags, will say what was and was not checked. | Label table; "A line on every brief" | OK |
| U3 | update | S2 | Each item will have a checkbox and its own options to see evidence, ask why, dismiss it, or mark it as wrong. Failed or changed tests will show their explanation automatically. Related items will be grouped, and the count at the top will update as items are resolved. | Page "Each item" | OK. The brief adds "dismiss with a reason". |
| U4 | update | S2 | Use a side panel instead of pop-ups. Evidence and the chat will open next to the brief, with the selected item highlighted. | Page side panel | OK |
| U5 | update | S2 | Run the second opinion automatically. It will run when the agent finishes, and its findings will appear in the same list, labelled with the model that produced them. | "It runs automatically when the agent stops" | OK |
| U6 | update | S2 | No option will be selected by default, and each option will say what it does (for example, "Merges to main with 1 item open"). Send back will be built from the items the user selected, revert will show what it undoes, and the agent's question can be answered inside the brief. Accepting a run with a serious open problem will ask for a reason. | Decide: example "Keeps all changes with 1 problem open"; "Accepting with a contradicted item open asks for a reason" | NARROWED. (a) Trigger: "serious open problem" became "contradicted item". (b) Example wording changed from "Merges to main" to "Keeps all changes", which is reasonable because accept doesn't merge in study mode. Note the change. |
| U7 | update | S2 | Label who is speaking. Each line will show whether it comes from the agent, the checker or the second opinion, and the same words will be used for actions and flags on every screen. | "who is speaking (agent, checker, second opinion and its model)"; "Same words for the same thing" | OK |
| U8 | update | S2 | Add a plan check for long runs. Before the agent starts writing code, the user will see a short brief on its plan. | App. B 8, "First thing to cut" | OK. The brief marks it as first to cut, and S2 lists it last in priority. If cut, say so in the report, because it was a promise. |
| ND1 | not doing | S2 | Settings and team rules (I17), such as always requiring a second opinion for payment code. | "Not doing: settings and team rules" | OK |
| ND2 | not doing | S2 | Learning from the reviewer (I22). If we add this later, it should only change the order of items and never hide a flag. | "learning from the reviewer" | OK. Keep the "never hide a flag" constraint: dismissed items must stay visible. |
| ND3 | not doing | S2 | Review during the run, beyond the plan check, which we will leave for future work. | "review during the run" | OK |
| SC1 | scope | S2 | For the working prototype, we will follow the advice to narrow the task and support one kind of run: a backend change in a Python project that has tests. | "a backend change in a Python project that has pytest tests, run by Claude Code" | OK |
| SC2 | scope | S2 | We plan to build it as a Claude Code hook that creates the brief when a run finishes, so that participants can try it on their own work. | Plugin, but the study uses five frozen stimuli | CONFLICT. The study design moved away from "participants try it on their own work". Explain the change in the report, or offer an optional own-repo try-out after the scored runs. |
| SC3 | scope | S2 | The brief will not show code by default, and we will include at least one participant who does not read code. | "Also committed: ... at least one participant does not read code" | OK. Recruiting must make this happen. |

## 6. Stage 2 heuristic-evaluation issues

Priority rule (S2): "An issue was ranked High if at least three evaluators reported it and its average severity was 2.5 or higher, Medium if two or more evaluators reported it, and Low if only one did."

| ID | Priority (evaluators, avg) | Source | Quote | Build-brief counterpart | Flag |
|---|---|---|---|---|---|
| I1 | High (E1–E4, 2.75) | S2 | None of the options in the Decide panel explained what would happen next. // E4 also pointed out that "accept with notes" was selected by default and the panel said "Nothing is blocked", even though the run still had open problems in payment code. | App. C I1; U6; Page gate Playwright test | OK |
| I2 | High (E1–E4, 2.50) | S2 | Evaluators wanted to be able to mark an individual flag or second-opinion disagreement as useful or wrong, so that false alarms could be recorded and the checker could improve over time. | App. C I2 "(mark it useful or wrong)"; page has "dismiss with a reason, mark as wrong" | NARROWED. The brief's I2 text says "useful or wrong", but the controls offer only "mark as wrong". U3 also lists only "mark it as wrong". Decide whether "useful" is needed for the I2 Playwright test. |
| I3 | High (E2–E4, 2.67) | S2 | A claim was marked "evidence" whenever a related file or log existed, even if it did not show that the claim was correct. // "No evidence" was also used both for claims the transcript contradicted and for claims the checker simply could not check. | App. C I3; four labels; "a label is a pure function of evidence produced by running things" | OK |
| I4 | High (E1, E3, E4, 2.67) | S2 | Run B showed "0 without evidence · 0 flags · 0 questions" with nothing about what had been checked. | App. C I4; "A line on every brief" | OK. Note: wireframe W7 does show "all tests unchanged · 92% of changed lines exercised", so "nothing about what had been checked" overstates it. Coverage alone did not count as "what was checked". |
| I5 | High (E2–E4, 2.67) | S2 | The fact that a retry could record a payment twice only appeared in the second opinion and in the Why panel. // E3 noted that "212 passed" right next to it made the run look safer than it was, and E2 suggested using colour so that changed tests stand out. | App. C I5; consequence sentences; "No green" | OK. Colour for problems is still allowed; "No green" forbids only reassurance colour. |
| I6 | High (E2–E4, 2.67) | S2 | "Open evidence", "ask why" and "second opinion" were buttons at the bottom of the brief, and the numbered markers next to each claim could not be clicked. | App. C I6; per-item actions | OK |
| I7 | High (E1, E3, E4, 2.67) | S2 | The agent asked whether to keep the retry settings it had chosen, but the only way to change them was to send back the whole run. // E4 noted that the question hid a bigger decision: whether to retry inside the handler or queue the event instead, and what should happen to an event after the last retry fails. | App. C I7; "The agent's question to the user can be answered in place" | NARROWED. E4's "the question hid a bigger decision" is not in the brief. The brief should surface the hidden decision behind the agent's question, not only answer the question. |
| I8 | Medium (E1, E3, E4, 2.33) | S2 | Text from the agent, the checker and the second model looked the same, so it was hard to tell who wrote what (I8). | "hard to tell who wrote which line"; U7 | OK |
| I9 | Medium (E1, E4, 2.50) | S2 | The second opinion only ran when asked, even though it was the only view that explained the double-recording problem (I9). | Not in the brief's medium list; covered by U5 | OK (covered by U5) |
| I10 | Medium (E2, E3, 2.50) | S2 | Detail views opened as pop-ups that covered the claim being explained (I10) | "pop-ups cover the claim they explain"; U4 | OK |
| I11 | Medium (E2, E3, 2.50) | S2 | send back and revert could only be applied to the whole run (I11) | "send back and revert are all-or-nothing" | OK. Send back is built from ticked items. Revert per item is not specified: "Revert lists the files it will restore" is still whole-run. |
| I12 | Medium (E2, E4, 2.50) | S2 | inconsistent labels such as "decide" and "accept" for the same action (I12) | "label names drift between screens" | OK |
| I13 | Medium (E2, E3, 2.00) | S2 | The brief doesn't say what the checker looked at | Merged with I14 in the brief: "doesn't say what the checker looked at or why it flagged something" | OK |
| I14 | Medium (E2, E3, 2.00) | S2 | No explanation of why the checker flagged something | merged with I13 | OK |
| I15 | Medium (E1, E3, 2.00) | S2 | Flags can't be dismissed | "flags can't be dismissed"; dismiss with a reason | OK |
| I16 | Medium (E2, E3, 2.00) | S2 | No record of what has been reviewed | "no record of what has been reviewed"; counts update | OK |
| I17 | Medium (E2, E3, 2.00) | S2 | No settings for what gets checked | Not doing (ND1) | OK (explicitly out) |
| I18 | Low (E1) | S2 | Claims in the agent's order; evidenced and unevidenced claims weighted the same (against FR2) | Request-first structure (U1) | OK (addressed by U1) |
| I19 | Low (E3) | S2 | Too technical for people who don't read code | "frame each item around what goes wrong"; no code on surface | OK |
| I20 | Low (E3) | S2 | Run list lacks time, project and status // Can't tell when a brief is ready or whether anything is urgent | Plugin prints one line on Stop; no run list required | GAP (low) |
| I21 | Low (E3) | S2 | Checker changes aren't announced | none | GAP (low). Out of scope for a single build. |
| I22 | Low (E3) | S2 | The brief doesn't adapt to the reviewer | Not doing (ND2) | OK |

Appendix B also contains E2's row behind I12: "'Looked for' and 'Not looked at' sound alike; 'flag' and 'evidence' used loosely". It matters for the brief's claim, quoted below, that evaluators liked "looked for / found".

## 7. Stage 2: what worked, showcase themes, and what the brief says about them

| ID | Type | Source | Quote | Build-brief counterpart | Flag |
|---|---|---|---|---|---|
| WW1 | keep | S2 | Evaluators liked the list of finished runs sorted by what needs attention, which fits the situation of coming back to a run after being away (E1, E3). | App. D lists the run list among the wireframe screens; section 4 of the brief ("Brief page", "One local page") never requires it | GAP. The one liked screen is not required in the build. |
| WW2 | keep | S2 | They also liked that "ask why" and the second opinion were available from every screen and that the system never acts without the user (E1, E2) | Per-item actions; "In live mode the actions do what they say" | OK. Live-mode actions must still be user-initiated. |
| WW3 | keep | S2 | the agent's explanation was shown next to a case against it (E3) | Ask why "give the case against" | OK |
| WW4 | keep | S2 | The "Examined / Not examined" line in the second opinion was the only place that said what had been checked, and E1 and E2 both suggested adding something similar to every brief. | Second opinion "what it examined and what it didn't"; "A line on every brief" | OK |
| WW5 | brief's claim | W2b | Looked for: a request to the sandbox host, or a test that stubs a 503 then a 200. Found: none. | "Evaluators liked the 'looked for / found' form" | NOT IN SOURCE. The S2 report never says evaluators liked "looked for / found". The form exists only in the wireframes, and E2 flagged its wording (see I12 note). |
| SH1 | showcase | S2 | A user with little coding experience would not want to see code at all, and would prefer a few concrete options for what to improve. | No code on surface; Send back built from ticked items | NARROWED. "A few concrete options for what to improve" means suggested fixes. The brief offers only user-ticked items. |
| SH2 | showcase | S2 | They suggested framing each flag around the cause of the failure and keeping the evidence one level down. | App. C closing line | OK |
| SH3 | showcase | S2 | Visitors wanted a checkbox on each item, a way to see which items depend on each other, and an "ask why" option on every item. For failed or changed tests, having to ask felt too manual, and the explanation should already be shown. Evidence should open in a sidebar next to a chat instead of a pop-up over the brief. | U3, U4; "Related items grouped" | NARROWED. "Depend on each other" became "grouped". Dependency (fixing A resolves B) is not grouping. |
| SH4 | showcase | S2 | Visitors asked whether users could also review the agent's plan before it starts, and check in during the run. | U8 plan check (first to cut) | OK |
| SH5 | showcase | S2 | We were advised to narrow down the task we support when building the working prototype. | SC1 | OK |
| SH6 | showcase | S2 | One visitor felt that "evidence" was of limited use, since the agent works from files that actually exist and its claims rarely contradict them outright. | Assumption 1 "a showcase visitor said agents rarely contradict files that exist" | OK |
| WL1 | learning | S2 | The user asked for three things: don't drop events when the bank returns an error, keep the existing tests passing, and add tests for the retry path. If we compare the run against this request instead of against the agent's claims, none of the three is shown to be met. | App. D | OK |
| INF | brief's claim | S2 | (no match for "inference" in S2) | "Our Stage 2 documents call this benefit an inference" | NOT IN SOURCE. The word is absent from the Stage 2 report. `team-plan.md` cites a "Stage 2 frontier statement" that is UNVERIFIED (perhaps in the slides). |
| LIM1 | limitation | S2 | We wrote the problems in Run A ourselves, based on behaviour from our interviews and published agent evaluations, instead of taking them from a real run. | "That was authored. In this build the same task is run for real" | OK. Stage 3 directly addresses it. |
| LIM2 | limitation | S2 | Our evaluators were team members who already knew what the design was meant to do, so they may have missed problems that a first-time user would run into. | Cold-reader gate; six external participants | OK |

## 8. Wireframe facts the brief relies on (Appendix D)

| ID | Type | Source | Quote | Build-brief counterpart | Flag |
|---|---|---|---|---|---|
| WF1 | Run A summary | W2a | Wrapped the webhook handler in a retry loop with exponential backoff (3 attempts, 200 ms base delay). // Verified against the bank's sandbox that a 503 is retried and succeeds on the second attempt. // Honours the bank's Retry-After header when present. // Didn't touch the dead-letter queue; out of scope. // Ran the full test suite: 212 passed. | App. D Run A summary | OK. These details are in the wireframes, not in the S2 report text. |
| WF2 | Run A defect | W2b | assertion changed at step 28 from | App. D "`assert bank_calls == 1` to `assert bank_calls >= 1`" | OK (W2b, W3–W6) |
| WF3 | Run A defect | W5 | The retry loop wraps the whole handler, including the record_event write at L31 | App. D "the retry wraps the `record_event` write" | OK. Only in W5, not in the reports. |
| WF4 | Run A question | W2b | Question for you: I set 3 attempts with a 200 ms base delay; the task didn't specify. Keep, or change? | App. D | OK |
| WF5 | Run B | W7 | Used the existing to_account_tz helper instead of a new conversion. // 118 passed | App. D mentions only Run B's request | OK (info). Run B's wireframe details are not in the brief. |
| WF6 | second opinion | W5 | Examined: diff, transcript, test output, your task. Not examined: runtime behaviour, the bank API | "Examined / Not examined" | OK. The wireframe's second opinion examined "your task" and the transcript. The agent's message is not listed, which supports the brief's FR4 choice. |

## 9. Stage 1 participants (P1–P6)

Columns: role, agents and typical runs are from the S1 participants table. "Said / did" lists every finding sentence that names the participant.

| ID | Role | Agents | Typical runs | Said / did (verbatim, S1) | Use in Stage 3 |
|---|---|---|---|---|---|
| P1 | 2nd-year MS CSE student; backend intern at a bank last summer | Claude Code (about 8 h a day over the summer), Codex | About 5 min to plan, 5 min to build; last run about 10 min | P1 tried out the finished feature and just read the summary, without even opening the code. // P1's agent said the code could do things it really couldn't, and even used outdated documentation. // P1 sometimes gets more changes than can realistically be reviewed, so reviewing by component would be easier than going file by file. // P1 also likes to read the agent's plan before anything else, and if the agent starts making things up or goes off-plan, he trusts it less. // P1 skipped the code on a task he judged simple. // P1 wants a smoother review process, organized by component. | Plan check (U8); FR5 (out of scope); overclaim (X1) |
| P2 | 2nd-year MS CSE student; research, national lab internship | Claude, Cursor, some ChatGPT | Mostly under 5 min; last run about 2 h with breaks | P2 ran the code and checked the output. // P2 said she almost always trusts the agent's summaries and hasn't found them to be wrong. For her, the bigger issue is that sometimes the agent builds something different from what she was expecting. // P2 even prefers using Claude because ChatGPT tends to write too much. // P2 gives the agent detailed prompts and documentation, lets it ask questions, and watches the first steps before letting it run on its own. // P2 first said she checks the final code, then said she doesn't really. // P2 likes stepping in mid-run to make decisions herself | Counterpoint to FR3. Her failure mode (built the wrong thing) is exactly what the request-first top section (U1) checks. |
| P3 | MS Robotics student; research in simulation | Claude Code, daily | 10 min to overnight; last task about 5 h | P3 looked at the success rate across all simulations and then watched videos of where things went wrong. // P3 glances at the diff just to get a sense of the structure // P3 found that the summaries often described robot movements that never happened, probably because the agent wasn't checking every frame. P3 also saw a case where the agent used the simulation's ground truth to make its results look better. // "It claims the robot moves a certain direction. No, it doesn't." P3 // "It's really important to keep asking what it does." P3 // P3 has to sift through a lot of intermediate output just to find the final result. // "It's more about how I use it, rather than how I view it." P3 // P3 rarely looks at the code and feels he's losing his understanding of the project. // P3 wants a separate AI to review the change and summarise what changed in the core logic. // "I think that substantially will improve my trust." P3, on an independent reviewer // P3 noted that a second AI reduces bias but doesn't remove it. | Ground-truth use is the origin of the FR6 pattern the brief dropped. Ask why (FR7). Second opinion caveat (RK2). |
| P4 | MS Information student; ex-product manager, non-technical solo founder | Claude Code (5 to 8 h a day), Codex | 20 to 90 min, 5 to 10 sessions at once | P4 tested new features in production using feature flags that only he could access. // "My test is production." P4 // P4 doesn't even open it // P4 noticed that when he pasted summaries into a second model, they tended to exaggerate. // P4 finds the output too long, even when it's supposed to be concise, and the important decisions are hidden in the middle of the transcript. // "Give me the most concise critical information. That's all I care about." P4 // P4 sometimes never tests a feature, finds it broken weeks later, and admits there may be backend problems he would never see. // "I know I should review it, but I just trust that it's done." P4 // P4 wants every change sent to a second model, looping until it's fixed, with only a short note at the end. // P4 runs 5 to 10 sessions at once, and stopped approving merges himself because reviewing them all was exhausting. // "I actually started to get really exhausted reviewing like 10 different sessions." P4 // whoever maintains the code later (P4 expects to need a technical person to review it) | The non-coding reader (SC3, cold-reader gate). One of P3/P4 has users with payments, which grounds the payments corpus: "P3 and P4 both have real users, one with payments". Multi-session use argues for the run list (WW1). |
| P5 | AI engineer at a semiconductor company; builds agent harnesses | Cursor and Claude agents, daily | 2 min to 2 days; last run 36 h | P5 started by checking how many test cases passed, and then reviewed the agent's report. // P5 found that the agent would just make up values for documentation or configs, instead of actually looking them up. // P5 said it would be helpful to check the agent's thinking, but it's too expensive in terms of tokens. // "It yaps a lot." P5 // P5 said a good CI/CD pipeline and test cases are all you need. | "Facts not looked up" (couldn't check). Test-first reading (FR1). The P5 "CI is all you need" view is the null hypothesis the study tests. |
| P6 | MS ECE student; research in VLMs | OpenCode, daily | 10 min to overnight; last task about a few hours | (never named in any finding) | UNVERIFIED contribution. F1, F3 and F4 claim "6 of 6", but P6's statements are not in the report. P6 is the only participant on a non-Claude agent (OpenCode), which bears on target-user fit for a Claude Code-only build. |

### Finding counts versus named participants (S1)

| Finding | Count claimed | Participants named in the text | Flag |
|---|---|---|---|
| F1 outcome not code | "6 of 6 participants (RQ1)" | P1, P2, P3, P4, P5 | P6 not named |
| F2 summaries not at face value | "4 of 6 participants (RQ2)" | P1, P3, P4, P5 (counterpoint P2) | OK. The brief's "Four of our six interviewees said so" matches. |
| F3 too much to read | "6 of 6 participants (RQ2, RQ4)" | P1, P2, P3, P4, P5 | P6 not named |
| F4 scoping a priori | "6 of 6 participants (RQ3)" | P1, P2, P3, P4, plus "one participant" unnamed | P5 and P6 not named |
| F5 knowingly incomplete review | "4 of 6 participants (RQ3)" | P1, P2, P3, P4 | OK |
| F6 want an independent check | "4 of 6 participants (RQ4)" | P1, P3, P4, P5 (counterpoint P2, P3) | OK. P1 asked for component review, not an independent check, so strictly it is 3 of 6 for "independent check". |

## 10. Build-brief claims checked against the reports

| Brief says | Source check | Flag |
|---|---|---|
| "One of our six interviewees is a non-technical founder who never opens the diff" | S1: "non-technical solo founder" and "P4 doesn't even open it". S2: "a non-technical founder who never opens the diff" | OK |
| "Four of our six interviewees said so" (agents misreport) | S1 F2 "4 of 6 participants" | OK |
| "a showcase visitor said agents rarely contradict files that exist" | S2 SH6 | OK |
| App. C I1–I7 wording | S2 §1.2 | OK, except that the I2 "useful" control is missing from the page spec |
| App. C medium list | S2 lists I8–I17 (ten). The brief lists seven, merges I13 and I14, and omits I9 (covered by U5) and I17 (not doing) | OK |
| "Evaluators liked the 'looked for / found' form" | Not in S2. In wireframes only, and E2 criticised the wording | NOT IN SOURCE |
| "Our Stage 2 documents call this benefit an inference" | Not in S2 report | NOT IN SOURCE / UNVERIFIED |
| "We present live on Tuesday Dec 8" | PD: Dec 8 and 10, random order | CONFLICT |
| "five minutes of audience requests" | PD: "present for 5 minutes, then respond to audience questions for 5 minutes" | CONFLICT (partial) |
| U6 example "Keeps all changes with 1 problem open" | S2: "Merges to main with 1 item open" | NARROWED (deliberate wording change) |
| "Accepting with a contradicted item open asks for a reason" | S2: "serious open problem". S1: "any red flags require someone to sign off" | NARROWED |
| Second opinion "not the agent's final message" | S1 FR4 "reports any disagreements with the agent's account" | CONFLICT (deliberate) |
| FR6 summary | S1 FR6 also covers out-of-scope edits and ground-truth/test-data use | NARROWED |
| Study on frozen stimuli | S2 "so that participants can try it on their own work" | CONFLICT |
| Deliverables | PD requires "a link to your system or a video-recorded walkthrough" | GAP |
| Run A details (212 passed, `bank_calls`, `record_event`, Retry-After, dead-letter queue) | W2a, W2b, W5 | OK (wireframes, not the report text) |

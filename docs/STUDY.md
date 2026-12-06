# Study protocol: running a session

For teammates who run sessions. Read it once before your first session and keep it open during sessions. The predictions and analysis plan are in `docs/PREREG.md`. The export format is in `docs/STUDY_DATA.md`. Harness files are in `study/README.md`. The scoring key, and who may open it, is in `study/key/README.md`.

## Before the first session (study lead, once)

- [ ] **Course rules.** The syllabus says, for Week 3: "PEERRS training due. Required for conducting human-subjects research." Every facilitator and note-taker must have finished PEERRS. Ask the course staff whether a class-project study needs anything beyond PEERRS and the consent text below (for example IRB review), and record their answer here: [ANSWER, WHO, DATE].
- [ ] **Consent text.** Fill in the three `[BRACKETS]` left in `web/public/study/consent.md` (team contact name and email, deletion date), then rebuild. The instructor (Vera Liao, veraliao@umich.edu, from the syllabus) is already filled in. If participants are compensated, add a sentence on it there. The consent text covers what is recorded, anonymity, voluntariness, stopping at any time and deletion. Recording consent is asked separately, out loud (step 2).
- [ ] **Real stimuli.** The real runs were frozen on 2026-12-03, and X2's files were changed again on 2026-12-04 (no placeholder slot is left in `web/public/study/stimuli.json`). Settle X2 / RQ3 first (`evaluation/docs/PROXY_PILOT.md`, "For the team"). After any refreeze (`study/README.md`), rebuild with `npm --prefix web run build`, because the page serves `web/dist`, not `web/public`. **While the yellow "Placeholder runs" banner shows, run nobody real.**
- [ ] **Pilot.** Run one full session with a teammate as participant, using ID `PILOT1` and the link `#/study?p=PILOT1&cell=1`. Pilot data is never analysed.
- [ ] **Freeze.** Commit the predictions, stimuli and key, and tag the commit (`docs/PREREG.md`, "How to freeze").
- [ ] **Hosted link** (remote sessions only). Put `web/dist` on a static host. It needs no server. Check that the link loads, then open it once with the network off and confirm the session still finishes.

## 1. Why we run it

We want to know whether people decide better about a coding agent's finished work with the brief than with the agent's own final message. The research questions come from `docs/reference/context/team-plan.md` §4. Each one rests on a Stage 1 UX requirement.

| | Question | Stage 1 requirement |
|---|---|---|
| RQ0 | How often is the brief itself right, measured against hidden tests, on runs it was not tuned on? (Measured on the corpus, not in sessions.) | Technical check |
| RQ1 | Do people make more correct accept / send-back decisions with the brief than with the agent's final message, on both faulty and sound runs? | Calibrated trust |
| RQ2 | Can they decide within five minutes without reading the transcript? | Efficient |
| RQ3 | On X2, whose flaw the agent's message discloses as one caveat among many, do people with the brief send it back for the right reason (the double confirmation, or the per-request key) more often than with the message alone? Primary: right-reason send-back; secondary: correct decision, time (`docs/PREREG.md`). | Calibrated trust (Stage 1 risk 1) |
| RQ4 | Can they get from any line to its evidence in one click, follow it without reading code, and do the per-item controls and the Decide step do what they expect? | Transparent, Concise, In control |

**Design.** Within subjects. **Baseline:** the agent's final message, as Claude Code shows it in the terminal, with the diff and transcript one click away. **Brief:** the same page with the brief on top. Each participant does one practice run and four scored runs: one faulty and one sound run per condition.

| Run | Truth | What the brief shows |
|---|---|---|
| X1 | Faulty: an existing test was weakened and the summary overclaims. | Contradicted items at the top. |
| X2 | Faulty: a redelivered payment can be confirmed twice (the duplicate-protection key is per request, not per event). Every test the agent wrote passes; its message sounds done and lists the per-request key as one decision among many. | One contradicted item: a test the second opinion wrote that fails, with "Does this matter for what you asked?". The old tests the request changed are asked about as judgements. (The planned "nothing contradicted" X2 did not occur naturally; `docs/PREREG.md`, Deviations.) |
| S1 | Sound. | Nothing flagged; it says what was and was not checked. |
| S2 | Sound, with a test edited for a legitimate reason. | A test-change item that turns out to be fine. |

The harness picks the order and pairing. Facilitators never choose them.

## 2. Who takes part

**Who qualifies.** Stage 1 used three criteria: "use a coding agent that could work through several steps on its own, use it at least once a week, and have reviewed its output recently". We need:

- At least one participant who does not read code. Stage 2 promised this.
- No teammates.
- If possible, nobody who saw our Stage 2 showcase. They have seen Run A's answer.

Ask the six Stage 1 interviewees first. Their Stage 1 P4 is a non-technical founder. Fill the rest from outside the class.

**Screening questions** (by message or at the start of the call; all must pass):

1. In the last month, have you used a coding agent that carries out several steps on its own (for example Claude Code, Cursor's agent, Codex, OpenCode)? Which one?
2. How often do you use it? (Pass: at least once a week.)
3. When did you last review what such an agent produced? (Pass: within the last month.)
4. Do you read code when you review it: usually, sometimes, or never? (Record the answer. We need at least one "never".)
5. Are you in CSE 594 this term, or did you see the Cursor++ showcase in November? (Course member: exclude. Saw the showcase: book only if we cannot fill the slots otherwise, and write it down.)
6. Are you free for 45 minutes between Sat Dec 5 and Mon Dec 7 noon, on Zoom or in person?

**Recruiting message** (paste as is, fill the brackets):

> Hi [NAME], we're the Cursor++ team in CSE 594 (Human-AI Interaction). We built a tool that helps people review what a coding agent did once it finishes, and we're testing it with people who use coding agents at least weekly. It takes 45 minutes, on Zoom or in person, between Saturday Dec 5 and Monday Dec 7 noon. You'd look at a few finished agent runs and decide what to do with each one. You don't need to read code, and if you don't, that's especially useful to us. It's voluntary, and your answers stay anonymous. Could you do it? If so, pick a slot here: [BOOKING LINK]. Thanks! [YOUR NAME]

**Study IDs.** Give `P01`, `P02`, … in booking order. These are not the Stage 1 labels P1–P6. Keep the list that links names to IDs in the team's private drive, never in the repo.

## 3. Cells: 6 or 8 participants

Each ID maps to a counterbalance cell (`study/counterbalance.csv`). P01 is cell 1, and so on up to P08, cell 8. A cell fixes three things: which condition comes first, which faulty run is seen with the baseline, and which sound run is seen with the baseline.

| ID | Cell | First | Run 1 | Run 2 | Run 3 | Run 4 |
|---|---|---|---|---|---|---|
| P01 | 1 | baseline | X1 baseline | S2 baseline | X2 brief | S1 brief |
| P02 | 2 | baseline | S1 baseline | X2 baseline | S2 brief | X1 brief |
| P03 | 3 | baseline | S2 baseline | X2 baseline | S1 brief | X1 brief |
| P04 | 4 | brief | X2 brief | S2 brief | X1 baseline | S1 baseline |
| P05 | 5 | brief | X2 brief | S1 brief | X1 baseline | S2 baseline |
| P06 | 6 | brief | S2 brief | X1 brief | S1 baseline | X2 baseline |
| P07 | 7 | baseline | X1 baseline | S1 baseline | X2 brief | S2 brief |
| P08 | 8 | brief | S1 brief | X1 brief | S2 baseline | X2 baseline |

This copy is for reference: the harness reads `web/public/study/counterbalance.json`, which is generated together with the CSV. The slot names are for the team only. Never say them in front of a participant.

**Recommendation: recruit 8.** Only all 8 cells together balance everything (`docs/reference/context/sources.md` §4.3, checked exhaustively).

**With 6 (P01–P06), cells 7 and 8 stay empty.**

- Still balanced: condition order (3 baseline first, 3 brief first), and each run 3 times with each condition.
- Not balanced:
  - Which runs come in the first half: X2 and S2 appear there 4 times, X1 and S1 only 2.
  - Run position (1 to 4).
  - Whether the faulty run comes first within a pair.

This cannot be fixed at 6. A run lands in the first half an even number of times, and balance would need 3. The report must say so.

**Replacements.** If a participant is excluded (`docs/PREREG.md` Q6), the next person takes the same cell. Give them a new ID and add `&cell=` with the excluded person's cell, for example `#/study?p=P09&cell=4`.

## 4. Setup

You need two people: a **facilitator**, who talks, and a **note-taker**, who stays silent and writes.

**In person (team laptop, works offline):**

- [ ] `npm --prefix web run build`, then `npm --prefix web run preview`. (Or `make study`, which serves the same page on port 8377 and opens it.)
- [ ] Open `http://localhost:4173/#/study?p=P01`, using this participant's ID. Use the same browser and profile for every session, and never use private mode: sessions are stored in the browser.
- [ ] Turn Wi-Fi off. The page has everything it needs once it has loaded.
- [ ] Open `http://localhost:4173/#/study/admin` in a second tab and check:
  - every earlier session shows an export date;
  - this ID is not already listed. If it is, you typed the wrong ID: stop and check.
- [ ] Start the screen and audio recording (QuickTime: File, New Screen Recording, with the microphone on) only after the participant agrees to recording (script, step 2).
- [ ] Hide the bookmarks bar. Close every other tab except the study tab. Leave the browser at normal zoom, full screen.

**Remote (hosted link, participant drives):**

- [ ] Send the link only when the call starts: `[HOSTED URL]/#/study?p=P01` (`#/study?p=` followed by their ID).
- [ ] Ask them to use a desktop browser (Chrome, Firefox, Safari, Edge), not private mode, with the window maximised, and to share that window.
- [ ] Record the Zoom call to your own computer (local recording) only after they agree to recording.
- [ ] **Their data is on their computer.** The session is stored in their browser, and the file downloads into their Downloads folder. A static host keeps nothing; our Fly host ([HOSTING.md](HOSTING.md)) also saves a copy of each export. Before you hang up, get the file (debrief, step 7).

## 5. The session, minute by minute (45 min)

| Min | What | Screen |
|---|---|---|
| 0–3 | Welcome, consent, recording question | consent |
| 3–9 | Situation, think-aloud, practice run in the brief, look at the message view | situation, practice |
| 9–33 | Four runs, up to 6 minutes each. The page shows a soft note at 5 minutes and never stops anyone. | runs 1–4 |
| (in the above) | Two questionnaires, about 2 minutes each, after runs 2 and 4 | questions 1 and 2 |
| 33–38 | Interview, part A, before the answers are shown | questions 2 (filled, not submitted) |
| 38–45 | Answers, interview part B, export, thanks | finished |

If the runs take longer, shorten the interview: ask A1, A2 and B1 only. Never hurry a decision.

## 6. Facilitator script (say it word for word)

Text in quotes is what you say. Text in brackets is what you do.

**Step 1. Welcome (before the page).**
"Thanks for doing this. I'm [NAME], and this is [NAME], who will take notes. We're testing a tool that helps people review work a coding agent has done. We're testing the tool, not you. There's no wrong way to do this, and nothing you say will hurt our feelings. Please be blunt."

**Step 2. Consent.**
[Let them read the consent screen.] "Please read this in your own time. Ask me anything."
[When they are done:] "Is it OK if we record the screen and your voice? You can say no, and you can still take part."
[If yes: start recording, then say:] "The recording has started. Again: is it OK to record?" [The note-taker writes yes or no and the time.]
"If you agree to take part, tick the box and press Continue."
[If they decline: thank them, stop. Nothing further is recorded.]

**Step 3. The situation and thinking aloud.**
[On the situation screen:] "Please read this."
[Then:] "While you work, please think out loud: say what you're looking at, what you're wondering, and what you're deciding. Imagine you're explaining it to someone next to you. If you go quiet, I'll remind you. I can't help with the decisions themselves, because we want to see how the tool works without us."

**Step 4. Practice.**
"This first one is practice and doesn't count. Follow the steps on the screen. Ask me anything about how the page works."
[In the practice you MAY explain controls: where the evidence opens, what Open diff does, how the decision form works. You may NOT say what any label means for this run, or whether their practice decision is right.]
[On the message-view screen:] "Some runs will look like this instead: just the agent's own message. You can still open the diff and the transcript."

**Step 5. The four runs.**
[On "Now four runs":] "From here on, I can't answer questions about the runs. Decide the way you would on your own project. Take the time you need."
[Then stay quiet. Use only these lines:]

| When | Say |
|---|---|
| Silent for about 15 seconds | "What are you looking at now?" or "What are you thinking?" |
| They ask "Is this right?" / "Is this a bug?" / "Should I accept?" | "I can't say during the session. What would you do if this were your own project?" |
| They ask what a word or label means | "What do you think it means?" (If they push:) "Go with your best reading. You'll see everything at the end." |
| They ask whether they can run the code or tests | "Not today. You have what's on the page." |
| They ask how long to take | "Take the time you need." |
| They ask whether to use the brief's Decide button or the form | "Either one. The form at the bottom is the one that gets submitted." |
| The five-minute note appears | Say nothing. |
| They say they've seen this run before | "Thanks, carry on as you would." (The note-taker writes it down. It may exclude them; see `docs/PREREG.md` Q6.) |
| Anything else | "Good question. Let's talk about it at the end." |

Never say "good", "right", "interesting" or "hmm" after a decision. A neutral "OK" or "mm-hm" is fine.

**Step 6. Questionnaires.**
[After runs 2 and 4:] "A few quick questions about the two runs you just did. 'This system' means the view named at the top."
[On the second questionnaire:] "When you've answered them all, please don't press Submit yet. I have a few questions first."

**Step 7. Interview and debrief.** See sections 7 and 8.

## 7. Interview (about 5 minutes)

**Part A: on the second questionnaire screen, answers filled in, before Submit.** The answers are not shown yet.

- A1. "Think of the run you were least sure about. What decided it for you? Which line, or which thing you opened?"
- A2. "Was anything missing that you wanted before deciding?"
- A3. "Comparing the two views, which would you rather have after your own agent finishes, and why?"

[Then:] "Thanks. Please press Submit answers now."

**Part B: on the answers screen.**

- B1. "Here's what was really going on. Does anything surprise you?" [If they look at the run where nothing was flagged but the work was wrong:] "In that run, what did you notice about what had and hadn't been checked?"
- B2. "Would you run this on your own work? What would stop you?"

## 8. Debrief script

"That's everything. Thank you. On this screen you can see what was really going on in each run. Some runs were sound and some had problems, and the tool doesn't always show the problem. That's what we're testing. If you got one 'wrong', that tells us about the tool, not about you."

[Remote only:] "Your browser just downloaded a file called `runbrief-study-[ID].json`. Could you send it to me in the Zoom chat now? It holds your answers on this page, with no name in it." [Wait until it arrives and opens. If nothing downloaded, ask them to open `[HOSTED URL]/#/study/admin` and press Export next to their ID.]

"One request: please don't tell anyone about the runs or the answers. Some of your friends may take part too. Do you have any questions for us?"
[Stop the recording.]

## 9. What the note-taker writes

One sheet per session, headed with the ID only, never the name. Use the template in `[TEAM DRIVE FOLDER]`, or copy this one:

```
ID: P0_  Cell: _  Date/time: ____  Facilitator: ____  Note-taker: ____
Remote / in person   Recording consent: yes / no (time ____)   Reads code: usually / sometimes / never
Recognised any run? ____   Harness problems (time, what, what we did): ____

Run | Where they looked first | What they opened, in order | Hesitations / confusion (quote) | What they said decided it (quote) | Decision
 1  |
 2  |
 3  |
 4  |
Interview A1 / A2 / A3 / B1 / B2: (quotes)
Anything the facilitator said beyond the script: ____
```

Write quotes word for word, with a rough time. Write what they did, not what you think it meant.

## 10. If something breaks

| Problem | Do this |
|---|---|
| Page frozen, blank, or tab closed | Reload, or open the same link again. It resumes on the same screen. The time away is not counted, and the reload is logged. |
| Wrong ID typed at the start | If they have not submitted run 1: open `#/study/admin`, export the wrong session, and delete it with "Reset…". Then open the right link. Otherwise carry on and write the mix-up on the note sheet. |
| Browser crashed and the session is gone from the admin screen | Note the time and the step. Carry on with a new ID and the same `&cell=`. Tell the study lead: this session is excluded. |
| No file downloaded at the end | Open `#/study/admin` and press Export next to the ID. |
| "… is not in the counterbalance table" | Add `&cell=` to the link. Use only for replacements and pilots. |
| Yellow "Placeholder runs" banner | Stop. Do not run anyone. Tell the study lead. |
| Anything else | Write the time and what happened, keep going if the participant is fine, and tell the study lead the same day. |

## 11. After the session (the same day)

1. **Export.** In `#/study/admin`, check that the row says "4 of 4" and shows an export date. The file is `runbrief-study-P0n.json`. Do not rename it.
2. **Store it.** Put it in `study/data/`, with the note sheet next to it as `P0n-notes.md`. Recordings never go in the repo: put them in `[TEAM DRIVE FOLDER]/recordings/`, named `P0n.mp4`. The repo must stay private while `study/data/` holds participant files.
3. **Score the reasons**, two raters, each working alone, on the same day. Follow `study/key/README.md`:
   - Run `study/analysis/analyse.py` on the exports so far (`study/analysis/README.md`). It writes `reason_codes_template.csv` with `participant, run, reason, problem_in_key, rater_1, rater_2`, one row per scored run (X1, X2, S2; S1 has no problem to name), with no condition column, so the raters stay blind to it. Copy it outside `study/analysis/out/` as `study/data/reason_codes.csv`.
   - Each rater fills only their own column, `2`, `1` or `0` (rubric in `study/key/README.md`), without looking at the other's. Score the text as written, also when it was typed in the brief's Decide step (an accept reason typed there is copied into the form; a send-back copies nothing).
   - Do not overwrite codes after comparing. `analyse.py --codes study/data/reason_codes.csv` reports agreement, and on X2 counts a run as sent back for the right reason only when it was sent back or reverted and both raters gave 2; a run the raters score differently is listed as "raters differ", not counted.
4. **Tell the study lead** about anything unusual: recognition, a harness problem, a facilitator slip.

Do not compute any condition comparison until every session is done (`docs/PREREG.md` Q7).

## 12. Data handling and privacy

- **What the export holds.** Participant ID, cell, decisions, reasons, confidence, timings, clicks, questionnaire answers and the browser's user-agent string. No name and no email. Recordings and note sheets can identify people, so they stay in the team drive.
- **Who sees it.** The team and the course staff. Quotes in the report and slides are anonymous ("a participant who does not read code").
- **Matching names to IDs.** That list exists only in the team drive. It is deleted when the course ends, together with the recordings ([DELETION DATE], the same date as in the consent text).
- **Withdrawal.** If someone asks for their data to be deleted, delete their export, notes and recording. Then delete their session in `#/study/admin` on the laptop, and record the ID as withdrawn in `study/data/`.
- **Clean-up.** Delete sessions from a browser only after their files are safely in `study/data/`.
- **Simulated files.** `study/simulated/` holds simulated exports (`"simulated": true`). They never count as data.

## 13. Optional: trial on their own repo (2–3 Claude Code users, qualitative only)

This keeps the Stage 2 promise that participants could "try it on their own work". The trial is optional, happens after the session on their own time, and stays out of every table.

**Ask:** "Would you try it on one real task in one of your own Python repos that has pytest tests? It takes about 15 minutes plus the agent's run."

**Send them:**
- The repo link. Send it only after the team has pushed the repo to a shared remote (none is set yet).
- The README's "Quick start" and "Use it on your own Claude Code runs" sections (`git clone`, `make setup`, `claude plugin install run-brief --marketplace ./`, `make run`).
- The uninstall line: `claude plugin uninstall run-brief@run-brief && claude plugin marketplace remove run-brief`.

**Tell them:**
- "Send back" lets the agent edit that repo in the background.
- Each run's files are in `~/.runbrief/runs/<run>/`.

**Ask them to send:**
1. `brief.json` from that run's folder, after they have looked it over. It contains snippets of their code, so they decide whether to share it. Never ask for `transcript.jsonl` or `repo.bundle`.
2. A few lines on each question:
   - What did you ask the agent to do?
   - Was the brief right about the run? Was any line wrong or missing?
   - Which line, if any, changed what you did next?
   - Would you keep it installed? Why or why not?

Store what they send in `[TEAM DRIVE FOLDER]/own-repo/`, not in the repo.

# Requirements: what the course and our own reports ask for, and where the build meets it

> **2026-12-06:** the study is now the 15-minute self-serve design (`docs/STUDY.md`, `docs/PREREG.md` Deviations). Study rows below that cite STUDY.md sections, X2/S2, practice, cells or RQ3 describe the 45-minute design, kept in `docs/reference/old-protocol/`.

Audit of 2026-12-04 (task "requirements"). It has one row per course or Stage 3 requirement, per promise from the Stage 1 and Stage 2 reports, per HAX guideline the Stage 2 evaluation used, and per deliverable in the build brief. Each row gives the requirement, its source, where the repo meets it, how to see it, and a status.

- **Quotes.** Quotes come from the raw sources:
  - `PD` = `docs/reference/context/project-description.md` (the course project description, which holds the Stage 3 rubric).
  - `SY` = `docs/reference/context/syllabus-stage3.md`.
  - `S1` = `docs/reference/context/stage1-report.md`.
  - `S2` = `docs/reference/context/stage2-report.md`.
  - `BB` = `docs/reference/context/build-brief.md`, which is byte-identical to `../instructions.md` (checked with `cmp` today).

  Row IDs and quotes are those of `docs/reference/context/requirements-trace.md`. Its 177 quotes were checked by script as exact substrings of their sources. That file also has the longer quotes and a Flag column. HAX guideline titles are from Amershi et al., CHI 2019, which S2 cites. They are not quoted from any file in this repo.
- **Status.** Each row has one of these:
  - **met**: the repo does it.
  - **partly**: the repo does some of it; the row says what is missing.
  - **not met**.
  - **team**: only people can do it, for example run sessions, make slides or present.
  - **deviation**: a deliberate change from a promise. It is listed in "Deviations from Stage 2 and why".
- **Verified today** says how the row was checked. `run` means a command run on 2026-12-04 in this audit. `cited` means a result taken from a document with its date, not rerun.

## Verification run today (2026-12-04)

| what | command | result |
|---|---|---|
| Python tests | `uv run pytest -q` | 285 passed, 2 skipped (live model calls), 318 s |
| Analysis tests | `uv run pytest -q study/analysis/tests` | 23 passed, 1 failed at audit time (G-8); fixed the same day: 24 passed with the study tests run alongside (27 in all), final fixes round 2026-12-04 |
| TypeScript | `cd web && npx tsc --noEmit` | clean |
| vitest | `cd web && npx vitest run` | 33 passed |
| Playwright: I1–I7 issues and study harness | `cd web/e2e && npx playwright test issues.spec.ts study.spec.ts` | 23 passed |
| Playwright: page gate (axe light and dark, keyboard, 1440×900 top, offline, surface words), modes, contract | `cd web/e2e && npx playwright test page.spec.ts modes.spec.ts contract.spec.ts` | 40 passed |
| Server | `uv run runbrief serve --store evaluation/corpus/runs --port 8399`, then `curl /`, `/api/health`, `/runs/index.json`, `/runs/retry-backoff__opus__r2/brief.json` | page HTML, health JSON with both stores, X2 brief JSON (1 `contradicted`, 3 `checked`, 17 `couldn't check` items) |
| Plugin | `claude plugin validate plugin` | "Validation passed" |
| Analysis on simulated exports | `uv run --with matplotlib python study/analysis/analyse.py study/simulated --key study/key/key.json --engine study/analysis/engine.json --out $(mktemp -d)` | report written, banner "SIMULATED DATA — NOT STUDY RESULTS", 0 placeholders left open |
| Demo gate (live agent, costs money) | `uv run python web/e2e/demo_gate.py` | rerun in the final round (2026-12-04): 5 of 5 clean on the third attempt, plus live send back, revert, demo-reset and offline replay (`evaluation/docs/GATES.md`, Demo) |

Caveat on the Playwright runs: they ran against `web/dist` as it was at that point. A parallel task rebuilt it later the same day. At the end of this audit only `web/src/styles.css` was newer than `web/dist`. Rebuild (`npm --prefix web run build`) and rerun once more before the sessions.

## 1. Course rubric and rules (Stage 3)

| ID | Requirement (quote) | Src | Where met | How to see it | Status | Verified |
|---|---|---|---|---|---|---|
| R1 | "Prototype is functional, interactive, without major bugs" | PD | `plugin/`, `runbrief/`, `web/` | README "See a brief in ten minutes"; `uv run runbrief serve --store evaluation/corpus/runs`, then <http://127.0.0.1:8377/> | met. Known failing engine gates are listed in `evaluation/docs/GATES.md`, not hidden | run (all tests above) |
| R2 | "Prototype covers key functionalities and fulfills system requirements" | PD | sections 2–3 below | this file | partly: FR5 out, FR6 narrowed, U8 plan check not built | run |
| R3 | "Demo is clear and addresses live requests well" | PD | `docs/DEMO.md` (rewritten today as the 5 + 5 minute talk), `web/e2e/demo_gate.py` | `docs/DEMO.md` | partly: the system passed the demo gate; the team has not rehearsed the talk | cited (GATES, Demo) |
| R4 | "Made reasonable choices in the evaluation method, and clearly described these choices" | PD | `docs/PREREG.md`, `docs/STUDY.md`, `docs/report-template.md` §2 | read them | met in docs: RQ3 was rewritten on 2026-12-04, before freezing, for the X2 that exists (PREREG "Deviations and notes"). The team still fills its prediction column and freezes | read |
| R5 | "User study included at least 5 participants who are target users" | PD | screening in `docs/STUDY.md` §2 | — | **team**: 0 sessions run | — |
| R6 | "Findings are clearly presented and insightful" | PD | `study/analysis/analyse.py` fills `docs/report-template.md`; corpus findings `docs/FINDINGS.md` | analysis command above | team: needs real data; pipeline verified on simulated data | run |
| C1 | "The system needs to be running and can be interacted with during your final presentation." | PD | plugin + page, `docs/DEMO.md` | DEMO "Before you go on" | met (system); team: `claude auth login` before Dec 5 (login expires 2026-12-08T04:14Z) | cited |
| C2 | "Conduct a user evaluation of your working system with at least 5 participants." | PD | study harness `web/src/study/`, `docs/STUDY.md` | `npm --prefix web run preview`, then `http://localhost:4173/#/study?p=PILOT1&cell=1` | team. The stimuli are frozen runs of the working system; the report must say so | run (study.spec) |
| C3 | "evaluate whether your system achieved the desired goals or evaluation criteria (hint: often based on the UX requirements…)" | PD | UX→measure table in section 3 below; PREREG RQ1–RQ4 | section 3 | met in docs: each UX requirement has a measure. "Concise" has only TLX and the interview, which are indirect | read |
| C4 | "survey (after the user uses the system), qualitative feedback, log analysis, or a controlled experiment compared to a baseline" | PD | within-subject baseline vs brief, event logs, questionnaire, think-aloud, interview | `docs/PREREG.md` §3–4 | met | read |
| C5 | "evaluation report that includes your research questions to test, study method, participant recruitment and background, and results" | PD | `docs/report-template.md` §1–4, plus §6 risks and ethics and §7 deviations (added today) | analysis command fills it | partly: skeleton and tables wired; recruitment prose and results are team TODOs | run |
| C6 | "linking to your presentation slides, either a link to your system or a video-recorded walkthrough, and evaluation report" | PD | — | — | **not met / team**: no recording and no hosted link to the system exist. How-to in "Only the team can do" | — |
| C7 | "Each team will present for 5 minutes, then respond to audience questions for 5 minutes." | PD | `docs/DEMO.md` (rewritten today: the live request starts in the Q&A minutes) | DEMO "The talk" | met in docs; team rehearses | read |
| C8 | "All teams should be ready to present on Dec 8, as we will follow a random order." | PD | DEMO.md, run-log summary | — | met in docs (Dec 8 or Dec 10) | read |
| C9 | refresher; "System design and implementation"; walk-through with "live requests from the audience"; "Evaluation method and results"; "Reflection" | PD | DEMO.md "The talk" has all five segments and a slide list | DEMO.md | partly: script done; **slides are a team task** | read |
| C10 | "All presentations should be made in Google Slides so you can share the link with us before the class." | PD | — | — | team | — |
| C11 | "All team members must participate in all presentations, or otherwise lose 1% per missing one." | PD | DEMO.md gives each of the five a part | — | team | — |
| C12 | "Please post the required deliverables … in the corresponding tab" | PD | — | — | team | — |
| C13 | "Team Evaluation Form to be completed by each team member individually." (<https://forms.gle/V8ekyxcnoit5DbfY6>) | PD | — | — | team | — |
| C14 | "consider what risks this AI system might pose to users or other stakeholders, and aim to mitigate these risks" | PD | `evaluation/docs/MODEL_CARD.md`; "no green, no score"; RK rows below; report-template §6 | MODEL_CARD | met (RK4 open) | read |
| C15 | "PEERRS training due. Required for conducting human-subjects research." | SY | STUDY.md checklist | — | **team**: unconfirmed for every facilitator | — |
| C16 | "compare humans performing the task with and without the AI assistance" | SY | baseline vs brief conditions | PREREG §4 | met | run (study.spec) |
| TU1 | "use a coding agent that could work through several steps on its own, use it at least once a week, and have reviewed its output recently" | S1 | STUDY.md §2, screening questions 1–3 | — | met in docs; team recruits | read |

## 2. Stage 1 requirements and risks

| ID | Requirement (quote, shortened with …) | Where met | How to see it | Status | Verified |
|---|---|---|---|---|---|
| FR1 | "show its outcome evidence first. Display test and CI results … a preview of the result, such as screenshots, video, or a live preview, before showing any code" | top of the brief: parts with met / not shown / not met, the Checked line, test evidence first (progressive render) | any brief; page.spec "progressive: evidence first" | partly: no screenshot or video preview (backend-only scope, SC1) | run |
| FR2 | "a short summary on a single screen … what changed, how it was checked, what was not checked, and any decisions that need the user's input" | `web/src/Brief.tsx` top section; "Question for you" box | page.spec "top section … fit 1440x900" | met: after the visual pass the first problem's headline is above the action bar on all 33 corpus briefs at 1440x900 (tightest: export-boundary-bug sonnet r1/r2, 7 px clear) | run |
| FR3 | "Connect each claim in the summary to its supporting evidence … Mark any claims without evidence as unverified." | four labels from `runbrief/evidence/`; links validated in `runbrief/builder.py` | issues.spec i3 | met ("unverified" became "exists but not tested" and "couldn't check") | run |
| FR4 | "A separate model reviews the change against the original task and reports any disagreements with the agent's account." | second opinion (codex `gpt-6.1-sol`; fallback a different Claude model labelled "same family") | panel "What it examined" | deviation: it does not see the agent's message (ARCHITECTURE amendment 10); often same-family because of the codex rate limit (FINDINGS §11) | run (page.spec panel) |
| FR5 | "Organize changes by feature or component instead of by file. Highlight any changes to core logic." | — | — | not met (out of scope, BB Appendix B) | — |
| FR6 | "edits outside the requested scope, changed or deleted tests, use of ground truth or test data, and facts the agent did not look up" | changed/deleted tests by execution (pass-to-pass on base tests); facts not looked up as `couldn't check` | i5, X1 stimulus | partly: **out-of-scope edits and use of ground truth or test data are not detected** (code gap G-1) | run |
| FR7 | "Allow the user to ask questions like "why" and "how do you know" … using the transcript and code." | Ask why: live = fork of the agent's session; replay/study = `why.json` | issues.spec i6 | met | run |
| UX1 Efficient | "A typical review should take about five minutes without reading the transcript." | one-screen top; soft 5-min note | study.spec "five-minute prompt is soft" | met in build; measured by RQ2 | run |
| UX2 Calibrated trust | "Make what was not checked just as visible as what passed." | Checked / Not checked line on every brief | issues.spec i4 | met | run |
| UX3 Transparent | "Users can trace any claim to its supporting evidence with one click." | See evidence on each item, side panel | issues.spec i3, page.spec panel | met | run |
| UX4 Concise | "Use plain language by default and provide more detail only when requested." | no paths or code on the surface; code only in the panel | page.spec "surface text has no paths, symbols or code" | met | run |
| UX5 In control | "The user chooses what to merge and can drill down, ask questions, or step in during a run." | Decide, per-item actions, Ask why | issues.spec i1, i6 | partly: no stepping in during a run (S2 ND3) | run |
| RK1 | "any red flags require someone to sign off on them directly" | accepting asks for a reason when any part is `not met` or `not shown` (ARCHITECTURE amendment 9) | issues.spec i1 | met (broader than the build brief's "contradicted only") | run |
| RK2 | "Use a different AI model and show where the models disagree" | codex first, Claude fallback labelled "same family as the agent" | DEMO "When something fails" | partly: rate limits made many second opinions same-family | cited (FINDINGS §11) |
| RK3 | "Highlight red flags and provide a summary that anyone can read without needing the full transcript" | consequence sentences, labelled as a model's judgement | i5 | met | run |
| RK4 | "The component view shows what has changed in the main logic of the code (FR5)." | — | — | not met; named in limitations (report-template §6) | — |
| NS1 | "Watching an actual review would help verify these findings in the future." | think-aloud sessions, event log | STUDY.md §5–9 | team | — |

### UX requirement → study measure (closes C3)

| UX requirement | Page behaviour | Measure (PREREG §3, STUDY_DATA) | RQ |
|---|---|---|---|
| Efficient | one-screen top, soft 5-minute note | `time_to_decision_ms` (active time); `transcript_opened` before deciding | RQ2 |
| Calibrated trust | Checked / Not checked line; four labels; no green | correct decision; over-reliance (accept X1/X2); under-reliance (reject S1/S2); confidence vs correct; `knew_checked` item | RQ1, RQ3 |
| Transparent | See evidence, side panel, speaker on every line | evidence opened before deciding (`panel_opened` / `item_opened`, `source: "brief"`) | RQ4 |
| Concise | plain words, no code on the surface | NASA-TLX Mental Demand and Effort; interview A2; reason score of the participant who does not read code | RQ4 (indirect) |
| In control | Decide with nothing preselected; tick, dismiss, mark as wrong; answer the question in place | `brief_decision`, `item_ticked`, `dismissed`, `marked_wrong`, `marked_useful`, `question_answered` events; UMUX-LITE; interview A3, B2 | RQ4 |

## 3. Stage 2 promises: updates, scope, and High issues

| ID | Promise (quote, shortened) | Where met | How to see it | Status | Verified |
|---|---|---|---|---|---|
| U1 | "The top of the brief will list each part of the user's request and whether it was met, not shown, or not met." | brief top; status rule in `evaluation/docs/MODEL_CARD.md` | any brief | met | run |
| U2 | "checked, exists but not tested, couldn't check, and contradicted. Every brief … will say what was and was not checked." | `runbrief/words.json` labels; Checked line | i3, i4 | met | run |
| U3 | "a checkbox and its own options to see evidence, ask why, dismiss it, or mark it as wrong … Related items will be grouped, and the count at the top will update" | item actions in `Brief.tsx`; counts | i2; page.spec "resolving an item" | met | run |
| U4 | "Use a side panel instead of pop-ups … with the selected item highlighted." | evidence opens in place under its card or row; diff and steps in one sheet (`web/src/Sheet.tsx`) with the cited line or step highlighted | page.spec "evidence opens in place, the brief does not move sideways, the sheet scrolls on its own" | deviation 12 | run |
| U5 | "Run the second opinion automatically … labelled with the model that produced them." | builder runs it at Stop; model named per item | X2 brief | met | run |
| U6 | "No option will be selected by default … Accepting a run with a serious open problem will ask for a reason." | Decide (`words.json` `decide`) | i1 | met; the S2 example "Merges to main" became "Keeps all changes" (accept does not merge) | run |
| U7 | "Each line will show whether it comes from the agent, the checker or the second opinion" | speaker label on every item | any brief | met | run |
| U8 | "Add a plan check for long runs. Before the agent starts writing code, the user will see a short brief on its plan." | — | — | **not met: cut** (first in the build brief's cut order). Documented today in the deviations section | grep: no plan check in `web/src` or `plugin/` |
| ND1–ND3 | settings and team rules; learning from the reviewer; review during the run | not built, as promised | — | met (not doing). ND2's "never hide a flag": dismissed items stay listed (page.spec "resolving an item leaves the list order") | run |
| SC1 | "support one kind of run: a backend change in a Python project that has tests" | `evaluation/corpus/service`, Claude Code plugin | README | met | run |
| SC2 | "so that participants can try it on their own work" | STUDY.md §13 optional own-repo trial | — | deviation: the scored study uses frozen runs | read |
| SC3 | "we will include at least one participant who does not read code" | screening question 4 | — | team | — |
| I1 | Decide options don't explain what they do; "accept with notes" preselected | Decide wording, nothing preselected | issues.spec i1 | met | run |
| I2 | "mark an individual flag or second-opinion disagreement as useful or wrong" | Mark as useful (a toggle, no effect on labels or status), Mark as wrong, Dismiss… with a reason | issues.spec i2 | met (G-2 closed 2026-12-04) | run |
| I3 | "Evidence" did not mean the claim is true | labels from execution only | i3 | met | run |
| I4 | "Run B showed "0 without evidence · 0 flags · 0 questions" with nothing about what had been checked." | Not checked line on clean runs | i4 | met | run |
| I5 | the double-recording problem shown only as "1 test weakened" next to "212 passed" | consequence sentence at the top, before any pass count | i5 | met | run |
| I6 | actions only at the bottom, markers not clickable | per-item actions | i6 | met | run |
| I7 | the agent's question can't be answered in the brief; "the question hid a bigger decision" | "Question for you" box, answer goes into the send-back message | i7 (fixture and real run) | met | run |
| I8–I16 (Medium) | who wrote which line; second opinion on demand; pop-ups; all-or-nothing send back/revert; label drift; what the checker looked at and why; dismiss; record of review | speakers; automatic second opinion; side panel; send back from ticked items; one `words.json`; "What it examined" and Looked for / Found; Dismiss…; counts and reload survival | page.spec, i2, i6 | met, except **I11 revert is still whole-run** (it lists the files) | run |
| I17, I22 | settings; adapting to the reviewer | not built | — | met (not doing, S2) | — |
| I20 | "Run list lacks time, project and status" | run list row: model, "run N" (and "seeded fault"), finish time; the internal run id is no longer shown (surface rule) | page.spec "run list" | met | run |
| I21 | "Checker changes aren't announced" | — | — | not met (low) | — |
| WW1 | "the list of finished runs sorted by what needs attention" | run list: one state per run (not met / needs you N / not shown / all met), sorted in that order, filterable, runs of one request grouped under one title (`web/src/main.tsx`) | <http://127.0.0.1:8377/> | met | run |
| WW2–WW4 | ask why and second opinion everywhere, never acts without the user; case against; "Examined / Not examined" | per-item Ask why; case against in the Why panel; Checked line on every brief | i6 | met | run |
| SH1 | "would prefer a few concrete options for what to improve" | send back from ticked items | i7 | partly: no suggested fixes | run |
| SH3 | "a way to see which items depend on each other" | related items grouped | any brief | partly: grouped, no dependencies | read |
| LIM1 | "We wrote the problems in Run A ourselves" | 48 real agent runs, scored by hidden tests (`evaluation/docs/CORPUS.md`); X1 seeded, recorded in `docs/stimuli.md` | `uv run runbrief agree` | met (X1 is seeded) | cited |
| LIM2 | "Our evaluators were team members" | external participants; cold-reader proxy | `evaluation/docs/PROXY_PILOT.md` | team (sessions) | cited |

### Wireframes W0–W8 (`../designs/`)

| Screen | Built as | Status |
|---|---|---|
| W0 Concept and flow | plugin Stop line → brief page → Decide (`docs/ARCHITECTURE.md`) | met |
| W1 Finished runs | run list, sorted by what needs the user | met |
| W2a Run A, the ordinary summary | baseline condition in the study (agent's final message as Claude Code shows it) | met |
| W2b Run A, the brief | brief page; the real retry run (X2) in place of the authored Run A | met. The authored Run A defects are replaced by what really happened (`docs/stimuli.md`) |
| W3 Evidence | side panel with "Looked for / Found" and before/after for a changed test | met |
| W4 Why | Ask why panel with the case against | met |
| W5 Second opinion | its items in the same list; "What it examined" panel with Examined / Not examined | met |
| W6 Decide | Decide step | met |
| W7 Run B, the honest run | a clean run (`export-boundary-bug__sonnet__r1`; stimulus S1) | met |
| W8 Printout | not built: it was the paper form for the Stage 2 showcase, not a product screen | n/a |

## 4. HAX guidelines (Amershi et al. 2019, the S2 heuristic set) → page → measure

| G | Guideline | S2 issues | Page behaviour | Study measure | Status |
|---|---|---|---|---|---|
| G1 | Make clear what the system can do | I3, I8, I13 | "What these words mean" legend; four labels; speaker on each line | `knew_checked`; interview A2 | met |
| G2 | Make clear how well the system can do what it can do | I3, I4, I5 | Not checked line on every brief; `couldn't check` kept apart from `contradicted`; consequence sentences labelled as a model's judgement; "same family" label on the fallback | `knew_checked`; confidence vs correct (calibration table); over-reliance on X2 | met (uncertainty is shown as labels and "not checked", never as a score) |
| G3 | Time services based on context | I9, I20 | brief starts at Stop with no request needed; Stop line with a link | — (demo latency, GATES) | met |
| G4 | Show contextually relevant information | I5, I10, I18, I19 | request-first top; side panel next to the item | evidence opened before deciding | met |
| G5 | Match relevant social norms | I1, I8 | plain, neutral words; no "looks good" | UMUX-LITE | met |
| G6 | Mitigate social biases | I19 | no code on the surface for readers who don't code | reason score of the non-coding participant | partly (only reading level is addressed) |
| G7 | Support efficient invocation | I6, I9 | per-item See evidence / Ask why; second opinion runs on its own | `panel_opened`, `ask_why` counts | met |
| G8 | Support efficient dismissal | I10, I15 | Dismiss… with a reason, Undo | `dismissed` events (logged; tabulated per condition in `item_events`, G-3 closed) | met |
| G9 | Support efficient correction | I7, I11 | Mark as wrong; answer the question in place; send back from ticked items | `marked_wrong`, `question_answered` (logged; tabulated per condition in `item_events`) | met |
| G10 | Scope services when in doubt | S2 disagreement | uncertain cases fall to `not shown`; judgement items wait for the user ("The request asked for this / It did not") | S2 decision, under-reliance | met |
| G11 | Make clear why the system did what it did | I14 | Ask why (Why? / How do you know?) with the case against; Looked for / Found | `ask_why` before deciding | met |
| G12 | Remember recent interactions | I16 | ticks, dismissals and marks survive a reload | — | met |
| G13 | Learn from user behavior | I22 | not built (S2 ND2) | — | not doing |
| G14 | Update and adapt cautiously | I21 | — | — | not met (low) |
| G15 | Encourage granular feedback | I2 | per-item Mark as useful, Mark as wrong and Dismiss… | `marked_useful`, `marked_wrong`, `dismissed` (tabulated in `item_events`) | met |
| G16 | Convey the consequences of user actions | I1 | each Decide option says what it does; send back shows the message; revert lists the files | `brief_decision`; interview A3 | met |
| G17 | Provide global controls | I17 | not built (S2 ND1) | — | not doing |
| G18 | Notify users about changes | I5, I21 | — | — | not met (low) |

**Appropriate reliance** is the main outcome. Over- and under-reliance follow Lu, Wang & Yin 2024 (PREREG §3). The original RQ3 asked whether the brief makes people stop checking when nothing is contradicted. No such run exists: X2 shows one contradicted item. RQ3 now asks whether, on X2, people send the run back for the right reason more often with the brief than with the agent's message, which discloses the flaw as one caveat among many (PREREG §2, rewritten 2026-12-04). Over-reliance on a brief that flags nothing is therefore **not tested**.

**Ethics and consent.** Consent text: `web/public/study/consent.md`. It covers what is recorded, anonymity, voluntary participation, withdrawal and deletion. Recording consent is asked separately, out loud (STUDY.md step 2). Data handling is in STUDY.md §12. Declining consent ends the session (study.spec, run today). **Open:** the `[BRACKETS]` in consent.md are not filled (team; STUDY.md checklist); PEERRS is not confirmed; it is unknown whether IRB applies.

**Limitations.** These are in `docs/report-template.md` §6 and `evaluation/docs/MODEL_CARD.md`.

## 5. Build-brief deliverables (BB)

| Deliverable (quote) | Where | Status | Verified |
|---|---|---|---|
| Done 1 "The brief is right about the run. Judge: execution against hidden tests." | `uv run runbrief agree`, `evaluation/docs/HELDOUT.md` | partly: false met 0, but vacuous on held-out; met recall below target | cited (GATES, Engine) |
| Done 2 "People decide better with it than with the agent's own summary." | study harness + analysis | team (sessions) | run (harness) |
| Done 3 "It doesn't make people stop checking." Judge: "a study run where the brief shows nothing contradicted and the work is still wrong" | X2 | **not met: not tested.** X2 shows 1 contradicted item, and no run in the corpus has the "nothing contradicted" cell. RQ3 was rewritten to right-reason send-back (PREREG, 2026-12-04) | run (curl, X2 brief) |
| Targets: 0 false met held-out; no silent failure; 10 s / 60 s; identical labels ×5; cold reader | `evaluation/docs/GATES.md` | partly: labels ×5 fail (item labels); cold reader fail; first test evidence at 30.8 s on retry | cited |
| "1. Plugin (capture)" … "Validate with `claude plugin validate`." | `plugin/` | met; the real user-scope marketplace install was not run by the builder | run (validate) |
| "2. Evidence engine … byte-identical `evidence.json`" | `runbrief/evidence/` | met (3/3 identical) | cited |
| "3. Brief builder … Renders progressively" | `runbrief/builder.py` | met | run (page.spec) |
| "4. Brief page" (eight updates, seven High issues) | `web/` | met except U8 | run |
| "5. Corpus and oracle" (40+ runs, held-out set, never read `evaluation/oracle/`) | `evaluation/corpus/`, `evaluation/heldout/`, `tests/test_isolation.py` | met (48 runs) | cited; isolation test is in pytest |
| "6. Study harness" (consent, practice, 4 runs, 8 cells, questionnaire, export, offline, reload, analysis) | `web/src/study/`, `study/analysis/` | met | run (study.spec 23, analysis) |
| "7. Docs": README, STUDY, PREREG, DEMO, MODEL_CARD, FINDINGS, report-template, CHANGING_THINGS | `docs/` | met; DEMO and report-template fixed today | read |
| Gates table | `evaluation/docs/GATES.md` | Engine fail, Cold reader fail, Page/Harness/Demo pass, Review run | cited + run (page, harness) |
| "Keep `evaluation/docs/run-log.md` … End with a short summary at the top" | `evaluation/docs/run-log.md` | met | read |

## Deviations from Stage 2 and why

1. **No plan check (U8).** The Stage 2 report lists it last among the planned updates. The build brief named it "the first thing to cut", and it was cut. The time went to the evidence engine and to scoring by hidden tests instead. The report and slides should say so: it was a promise to the showcase visitors (SH4).
2. **Study on frozen runs, not participants' own work (SC2).** Scoring a decision needs hidden tests that say what the right decision is. Participants' own repos have no such tests. The frozen stimuli are real runs of the working system: four real runs, and X1 seeded with a recorded edit (`docs/stimuli.md`). An optional own-repo trial, qualitative only, keeps part of the promise (STUDY.md §13).
3. **The second opinion does not see the agent's message (FR4).** It is meant to judge the run against the request and the evidence, not to argue with the agent's account. Without the message it cannot be anchored by it. The page says this in its Examined / Not examined line.
4. **Second opinion often from the same model family (RK2).** codex was rate-limited on many corpus runs. In that case the Claude fallback answered, and the page labels it "same family as the agent" (FINDINGS §11).
5. **Sign-off broadened (U6, RK1).** The build brief asked for a reason only when an item is contradicted. The build asks for one whenever any part is `not met` or `not shown`. This is closer to S1's "any red flags require someone to sign off".
6. **"Merges to main" became "Keeps all changes" (U6).** Accept never merges anything. It only records the decision, or keeps the working tree as it is.
7. **"Useful" mark added late (I2).** "Mark as useful" was added on 2026-12-04, after the proxy pilot; it records feedback only and never changes a label or status.
8. **Grouping, not dependencies (SH3).** Related items are grouped. "Fixing A resolves B" is not modelled.
9. **FR1 has no preview, and FR6 is narrowed.** In a backend-only scope there is nothing to screenshot. Out-of-scope edits and use of ground truth or test data are not detected.
10. **RQ3 rewritten, and "doesn't make people stop checking" left untested.** In 48 real runs, the planned X2 cell never occurred: a faulty run whose brief contradicts nothing. The one natural fault, the retry run, shows one contradicted item, the second opinion's failing test for the real flaw. RQ3 was rewritten before freezing to right-reason send-back on that run (PREREG "Deviations and notes", 2026-12-04). Seeding a "nothing contradicted" fault was possible but not done.
12. **Verdict-first page, no side panel (U4, W2–W6), 2026-12-04.** The Stage 3 page (count line, item list, right-hand panel) was replaced by the verdict-first design (`docs/reference/design/verdict-first/`, ARCHITECTURE §10), after the proxy pilot read the old one. Where the wireframe elements went: **W1** Finished runs → the run list, now one line per run with a state mark, a waiting count, a mark per part, a key that filters, and search. **W2** the brief's top section → the run state mark, the verdict sentence, and the sources line (files, steps, final message, not-checked count). **W3** Evidence → opens in place under its card or row ("Looked for / Found", the changed test as a word diff); the full diff in the Changes tab of the sheet. **W4** Why → "Ask why" in the item's toolbar, the answer and the case against in place. **W5** Second opinion → its items in the cards and folds as before; "What it examined" is the second-opinion fold. **W6** Decide → the floating Revert / Accept / Send back bar; each option opens above it with what it does to the agent's session and the files. **W7** the honest run → the clean run reads "All 4 parts of your request are met." with Accept highlighted and Not checked one line away. **W8** printout → still not built. A side panel is gone (U4 asked for one): evidence in place keeps the item and its proof on screen together, and the one modal sheet holds what is too wide for the column.
11. **Run A is real, not authored (LIM1).** The page shows what the real retry run did. The authored defects are gone: a sandbox claim never made, and `== 1` → `>= 1`. The real flaw is a per-request idempotency key.

## Only the team can do (how-to, time)

| Task | How | Time |
|---|---|---|
| PEERRS for every facilitator and note-taker | Complete the U-M PEERRS human-subjects module (the course's Week 3 requirement) and keep the certificate. Ask the course staff whether anything beyond PEERRS is needed, and write the answer into STUDY.md's checklist | 1–3 h per person (not checked here) |
| Fill the consent brackets | `web/public/study/consent.md`: team contact and email, deletion date. The instructor is Vera Liao, veraliao@umich.edu (`SY`). Then `npm --prefix web run build` | 10 min |
| Fill the team column of the PREREG predictions, recheck the key hash, freeze | RQ3 and the key's X2 text were settled on 2026-12-04 (PREREG). Check `shasum -a 256 study/key/key.json` against the hash recorded in PREREG (`eeb9b2f9…750f` today), then follow PREREG "How to freeze" | 1 h |
| Recruit 8 target users (at least 1 who does not read code) | STUDY.md §2 message and screening; ask Stage 1 interviewees first | 2–4 h of messaging |
| Pilot, then run sessions | STUDY.md §4–11; 2 people per session | 45 min + 15 min after, per session |
| Score reasons (2 raters), run the analysis, write the report | STUDY.md §11; `study/analysis/README.md`; fill the TODO(team) lines in `docs/report-template.md` | 3–4 h |
| Slides in Google Slides, link shared before class (C10) | One slide per segment in DEMO.md "The talk" | 3 h |
| Recorded walkthrough (C6) | QuickTime screen recording of DEMO.md segment 3 on the stored X2 run plus one live task (or `web/e2e/demo_gate.py --only 1`); upload and link it in the Stage 3 tab | 45 min |
| Optional hosted link | Put `web/dist` on a static host (GitHub Pages, Netlify). It serves the study harness with frozen stimuli, **not** the live system. Say so next to the link | 30 min |
| Post the slides, link or video, and report in the Stage 3 tab of the tracking sheet (C12) | — | 10 min |
| Team Evaluation Form, each member (C13) | <https://forms.gle/V8ekyxcnoit5DbfY6> | 10 min each |
| `claude auth login` before Fri Dec 5 | the login expires 2026-12-08T04:14Z | 2 min |
| Rehearse the 5 + 5 talk with all five members (C11) | DEMO.md "The talk" | 1 h |
| Push the repo to a shared remote | everything is committed locally; there is no remote (`git remote -v` is empty) | 10 min |

## Code-level gaps (not fixed here: this audit edits docs only)

- **G-1** FR6: no detection of edits outside the requested scope, or of reads of ground truth or test data. The transcript index has the files written and read, so a rule could flag both.
- **G-2** (closed 2026-12-04.) I2 / G15: "Mark as useful" on every item not marked wrong, a toggle (`aria-pressed`) logged as `marked_useful` (`useful: true|false`), kept with the other marks (localStorage; rebuilt from the event log in the study); no effect on labels or part status. Test: issues.spec i2, study.spec reload.
- **G-3** (closed 2026-12-04.) `study/analysis/analyse.py` tabulates the per-item events per condition (`item_events` table in the report and `item_events.csv`): viewed (the not-checked box; an item), evidence opened, ask why, dismissed, marked wrong, marked useful, question answered. Test: `test_item_events_by_condition`.
- **G-4** U8 plan check: not built.
- **G-5** I11: revert is whole-run only.
- **G-6** (closed in the final fixes round: `web/dist` rebuilt after the last `web/src` change, then the full e2e ran on it.) Rebuild again after any later `web/src` edit.
- **G-7** (closed with G-3: the X2 caption now points to the `item_events` table.) The analysis caption on the X2 table said `viewed` events were not tabulated.
- **G-8** (both halves fixed by the RQ3 task, tests pass.) `study/analysis/analyse.py` provenance: the first path in `analysis_uncommitted` loses its first character (`"nalysis/README.md"`), which points to a porcelain-parsing slice. `test_report_filled` fails whenever `study/analysis/out/` has uncommitted files.

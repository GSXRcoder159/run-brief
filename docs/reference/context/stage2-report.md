<!-- Source: ../../../Cursor++ Stage 2 Report_ Prototype Evaluation.docx (copy in /Users/teammate/dev/UM-CSE/CSE-594/project). Full text extracted 2026-12-03 with python-docx (body paragraphs, tables, hyperlinks with URLs, page header). The .docx has no comments, footnotes, text boxes or tracked changes. Word-level coverage of word/document.xml checked: no words missing. Headings: Word heading styles map to ##/###; short all-bold paragraphs are rendered as ###. Not a summary; do not edit, re-extract instead. -->

## Cursor++ Stage 2 Report: Prototype Evaluation

Vansh Nagpal, Pranav Gupta, Anshul Batish, Adam Kuca, George Koussa

Prototype: [Run brief wireframes (Figma)](https://www.figma.com/design/zc93Cj1x4O7l6s75gNuUzP/Untitled?node-id=0-1&t=AjEzTImnheZ0xhZE-1)

We evaluated our prototype in two rounds: a heuristic evaluation within our team, followed by the in-class showcase. Both rounds showed that people understood what the brief was for, and evaluators liked being able to ask why and get a second opinion from every screen. However, the brief did not make clear how much had actually been checked, and it was hard to act on one problem at a time. These two points shape most of the updates we plan for Stage 3.

### Prototype

Our prototype is a low-fidelity Figma wireframe of a "run brief", a screen that replaces a coding agent's final message after a long run. Instead of a plain summary, the brief lists the claims the agent made about its work and marks whether each one has evidence behind it. It also flags changes the user should know about, such as a test that was weakened, and shows any question the agent has for the user. From the brief, the user can open the evidence for a claim, ask the agent why it did something, get a second opinion from a different model, and then decide whether to accept the work, send it back, or revert it.

The wireframes walk through two example runs. In Run A, the agent added retry logic to a payment webhook handler. We planted two problems in this run. The agent says it tested the change against the bank's sandbox, but it never did, and it loosened an existing test after that test failed. As a result, a retry can now record the same payment twice without any test catching it. Run B is a simple run with nothing wrong, so it should be quick to accept.

The prototype focuses on the following requirements from our Stage 1 report:

| ID | Requirement | Where it appears |
|---|---|---|
| FR1 | Show the outcome first (tests and results), along with whether it can be trusted. | Test line in the brief (W2b), list of finished runs (W1) |
| FR2 | Fit on one screen and lead with what has no evidence and what needs the user. | Count line at the top of the brief (W2b) |
| FR3 | Link every claim the agent makes to evidence, or mark it as having none. | "evidence [n]" and "no evidence [n]" marks (W2b), evidence panel (W3) |
| FR4 | Give a second opinion from a different model that only lists disagreements, never a verdict. | Second opinion panel (W5) |
| FR6 | Flag tests that were weakened and facts the agent didn't look up. | "1 test weakened [7]" (W2b) |
| FR7 | Let the user ask why the agent did something. | Ask why panel (W4) |

We gave evaluators and showcase visitors two tasks: decide whether to keep the agent's work in Run A, and pick one thing the brief marks and find out why it was marked.

### 1. Evaluation Methods and Findings

#### 1.1 Method

Four team members acted as evaluators (E1 to E4) and evaluated the prototype independently. Each evaluator used the course workbook, which covers the 18 HAX guidelines (Amershi et al., 2019) and has a final section for usability problems outside the guidelines, labelled with the closest of Nielsen's heuristics. Following the Nielsen Norman Group procedure, each evaluator first went through both tasks to get familiar with the design, and then went through the screens a second time to look for problems. For each problem, they gave a severity rating from 0 (not a problem) to 4 (catastrophic) and suggested a fix.

The four workbooks contained 59 issues in total (Appendix B). We grouped issues that described the same underlying problem, regardless of which guideline they were listed under, which gave us 22 unique issues (Appendix A). An issue was ranked High if at least three evaluators reported it and its average severity was 2.5 or higher, Medium if two or more evaluators reported it, and Low if only one did. This gave seven High, ten Medium and five Low issues.

#### 1.2 Findings

Overall, evaluators understood what the brief was for and how to move through it. Most of the high-priority issues came back to two problems: the brief did not make clear how much had actually been checked, and its actions applied to the whole run rather than to individual claims.

I1: The Decide options don't explain what they do (all four evaluators, avg. 2.75)

None of the options in the Decide panel explained what would happen next. Evaluators could not tell whether "accept" merges the code, what "send back" sends to the agent, or which changes "revert to a step" would undo. E4 also pointed out that "accept with notes" was selected by default and the panel said "Nothing is blocked", even though the run still had open problems in payment code.

I2: Users can't give feedback on a single flag (all four evaluators, avg. 2.5)

The only feedback users could give was the final decision on the whole run. Evaluators wanted to be able to mark an individual flag or second-opinion disagreement as useful or wrong, so that false alarms could be recorded and the checker could improve over time.

I3: "Evidence" does not mean the claim is true (E2, E3, E4, avg. 2.67)

A claim was marked "evidence" whenever a related file or log existed, even if it did not show that the claim was correct. For example, the agent's claim that it added retry tests was marked "evidence", but none of the tests checked a retry that succeeds. "No evidence" was also used both for claims the transcript contradicted and for claims the checker simply could not check. E2 and E3 were concerned that users would read a "no evidence" mark as proof that a claim is false.

I4: A run with no flags looks fully checked (E1, E3, E4, avg. 2.67)

Run B showed "0 without evidence · 0 flags · 0 questions" with nothing about what had been checked. Evaluators felt this would read as an all-clear, even though the checker only looks at what the agent chose to claim.

I5: The most serious problem is reduced to "1 test weakened" (E2, E3, E4, avg. 2.67)

The fact that a retry could record a payment twice only appeared in the second opinion and in the Why panel. Everywhere else, including the header, the run list and the Decide notes, it was shown as "1 test weakened". E3 noted that "212 passed" right next to it made the run look safer than it was, and E2 suggested using colour so that changed tests stand out.

I6: Actions apply to the whole run, not to one claim (E2, E3, E4, avg. 2.67)

"Open evidence", "ask why" and "second opinion" were buttons at the bottom of the brief, and the numbered markers next to each claim could not be clicked. Evaluators could not tell which claim "ask why" would explain, and wanted to be able to ask about a specific claim directly.

I7: The agent's question can't be answered in the brief (E1, E3, E4, avg. 2.67)

The agent asked whether to keep the retry settings it had chosen, but the only way to change them was to send back the whole run. E3 and E4 also felt that the agent's assumptions should be pointed out more clearly. E4 noted that the question hid a bigger decision: whether to retry inside the handler or queue the event instead, and what should happen to an event after the last retry fails.

The ten Medium issues (Appendix A) were mostly about clarity and memory. Text from the agent, the checker and the second model looked the same, so it was hard to tell who wrote what (I8). The second opinion only ran when asked, even though it was the only view that explained the double-recording problem (I9). Detail views opened as pop-ups that covered the claim being explained (I10), and send back and revert could only be applied to the whole run (I11). Evaluators also noticed inconsistent labels such as "decide" and "accept" for the same action (I12), no explanation of what the checker looked at or why it flagged something (I13, I14), no way to dismiss a flag (I15), no record of what had already been reviewed (I16), and no settings for what gets checked (I17).

What worked well. Evaluators liked the list of finished runs sorted by what needs attention, which fits the situation of coming back to a run after being away (E1, E3). They also liked that "ask why" and the second opinion were available from every screen and that the system never acts without the user (E1, E2), and that the agent's explanation was shown next to a case against it (E3). The "Examined / Not examined" line in the second opinion was the only place that said what had been checked, and E1 and E2 both suggested adding something similar to every brief.

Where evaluators disagreed. E2 rated G10 (scope services when in doubt) as not a problem, since nothing happens without the user's approval. E3 and E4 rated it as major, because the agent chose its own retry settings and changed a test without asking. We think both views are reasonable. The brief cannot change what the agent did during the run, but it can show each of these choices as a decision for the user, which is what our planned update for I7 does.

### 2. Feedback from the Showcase

During the in-class showcase, classmates and the professor tried the prototype using the printout, and we took notes on their comments. The feedback fell into five themes.

| Theme | What we heard |
|---|---|
| Who the user is | The professor pointed out that the design is built around a developer who reads and iterates on code diffs. A user with little coding experience would not want to see code at all, and would prefer a few concrete options for what to improve. This matches P4 from our Stage 1 interviews, a non-technical founder who never opens the diff. |
| What a flag should be about | One visitor felt that "evidence" was of limited use, since the agent works from files that actually exist and its claims rarely contradict them outright. They suggested framing each flag around the cause of the failure and keeping the evidence one level down. |
| Working through items | Visitors wanted a checkbox on each item, a way to see which items depend on each other, and an "ask why" option on every item. For failed or changed tests, having to ask felt too manual, and the explanation should already be shown. Evidence should open in a sidebar next to a chat instead of a pop-up over the brief. |
| When review happens | Visitors asked whether users could also review the agent's plan before it starts, and check in during the run. This seemed most useful for long runs, which are our focus. |
| Scope | We were advised to narrow down the task we support when building the working prototype. |

Several of these themes matched the heuristic evaluation, in particular per-item actions (I6), the sidebar (I10) and the meaning of "evidence" (I3). The professor's point about less technical users was only raised by one evaluator (I19), which is not surprising since all four of us are comfortable reading code.

### 3. What We Learned

Looking at the evaluation and the showcase together changed how we think about the brief. At the moment, the brief checks the claims the agent makes about its own work, so anything the agent does not mention cannot be flagged. Run A is a good example. The user asked for three things: don't drop events when the bank returns an error, keep the existing tests passing, and add tests for the retry path. If we compare the run against this request instead of against the agent's claims, none of the three is shown to be met. The agent never says what happens to an event after the last retry fails, it changed an existing test instead of keeping it passing, and its new tests do not cover a retry that succeeds.

We only partly agree with the visitor who suggested moving away from evidence. In Stage 1, four of our six participants had caught agents claiming things that were not true, such as robot movements that never happened (P3) and configuration values the agent made up (P5). The sandbox claim in Run A is the same kind of problem, so evidence is still needed. However, it should sit underneath each problem rather than be the main structure of the brief. Describing each problem in plain words, such as "a retry can record this payment twice", would also make the brief easier to follow for users who don't read code.

### 4. Planned Updates

Based on the evaluation and the showcase feedback, we plan to make the following changes, listed in order of priority.

| # | Update | Based on | Requirement |
|---|---|---|---|
| 1 | Start from the user's request. The top of the brief will list each part of the user's request and whether it was met, not shown, or not met. Each problem will be described as a consequence in plain words, with the agent's claims and the code one level down. | I3, I5, I19; showcase (who the user is, what a flag should be about) | FR1, FR2 |
| 2 | Replace "evidence / no evidence". We will use four labels instead: checked, exists but not tested, couldn't check, and contradicted. Every brief, including runs with no flags, will say what was and was not checked. | I3, I4, I13 | FR3; UX: calibrated trust |
| 3 | Add controls to each item. Each item will have a checkbox and its own options to see evidence, ask why, dismiss it, or mark it as wrong. Failed or changed tests will show their explanation automatically. Related items will be grouped, and the count at the top will update as items are resolved. | I2, I6, I15, I16; showcase (working through items) | FR3, FR7 |
| 4 | Use a side panel instead of pop-ups. Evidence and the chat will open next to the brief, with the selected item highlighted. | I10, I14; showcase (working through items) | FR3, FR7 |
| 5 | Run the second opinion automatically. It will run when the agent finishes, and its findings will appear in the same list, labelled with the model that produced them. | I8, I9 | FR4 |
| 6 | Make the Decide step clearer. No option will be selected by default, and each option will say what it does (for example, "Merges to main with 1 item open"). Send back will be built from the items the user selected, revert will show what it undoes, and the agent's question can be answered inside the brief. Accepting a run with a serious open problem will ask for a reason. | I1, I7, I11 | UX: in control |
| 7 | Label who is speaking. Each line will show whether it comes from the agent, the checker or the second opinion, and the same words will be used for actions and flags on every screen. | I8, I12 | UX: transparent |
| 8 | Add a plan check for long runs. Before the agent starts writing code, the user will see a short brief on its plan. | Showcase (when review happens) | UX: in control |

We are not planning to address the following in Stage 3:

- Settings and team rules (I17), such as always requiring a second opinion for payment code. These would be useful for teams, but are not needed to review a single run.

- Learning from the reviewer (I22). If we add this later, it should only change the order of items and never hide a flag.

- Review during the run, beyond the plan check, which we will leave for future work.

Stage 3 scope. For the working prototype, we will follow the advice to narrow the task and support one kind of run: a backend change in a Python project that has tests. We plan to build it as a Claude Code hook that creates the brief when a run finishes, so that participants can try it on their own work. The brief will not show code by default, and we will include at least one participant who does not read code.

### 5. Limitations

- Our evaluators were team members who already knew what the design was meant to do, so they may have missed problems that a first-time user would run into.

- The wireframes were not clickable, so issues about invoking, dismissing and correcting were judged from the screens alone.

- We wrote the problems in Run A ourselves, based on behaviour from our interviews and published agent evaluations, instead of taking them from a real run.

### References

Amershi, S., et al. (2019). Guidelines for Human-AI Interaction. CHI '19.

Nielsen, J. (1994). Severity ratings for usability problems. Nielsen Norman Group.

Nielsen Norman Group. How to conduct a heuristic evaluation. https://www.nngroup.com/articles/how-to-conduct-a-heuristic-evaluation/

### Appendix A: Merged Issues

For each issue, the table shows the highest severity each evaluator gave it. A blank cell means the evaluator did not report it.

| # | Issue | Guidelines | E1 | E2 | E3 | E4 | Avg. | Priority |
|---|---|---|---|---|---|---|---|---|
| I1 | The Decide options don't explain what they do | G5, G16, N3 | 3 | 3 | 2 | 3 | 2.75 | High |
| I2 | Users can't give feedback on a single flag | G15 | 2 | 3 | 2 | 3 | 2.50 | High |
| I3 | "Evidence" does not mean the claim is true | G1, G2 |  | 2 | 2 | 4 | 2.67 | High |
| I4 | A run with no flags looks fully checked | G2, N1 | 3 |  | 2 | 3 | 2.67 | High |
| I5 | The most serious problem is reduced to "1 test weakened" | G2, G4, G18 |  | 2 | 2 | 4 | 2.67 | High |
| I6 | Actions apply to the whole run, not to one claim | G7 |  | 3 | 2 | 3 | 2.67 | High |
| I7 | The agent's question can't be answered in the brief | G9, G10 | 2 |  | 3 | 3 | 2.67 | High |
| I8 | Hard to tell who wrote which line | G1, G5 | 2 |  | 2 | 3 | 2.33 | Medium |
| I9 | The second opinion only runs when asked | G3, G7 | 2 |  |  | 3 | 2.50 | Medium |
| I10 | Pop-ups cover the claim they explain | G4, G8, N6 |  | 3 | 2 |  | 2.50 | Medium |
| I11 | Send back and revert are all-or-nothing | G9 |  | 3 | 2 |  | 2.50 | Medium |
| I12 | Button and label names change between screens | N2, N4 |  | 2 |  | 3 | 2.50 | Medium |
| I13 | The brief doesn't say what the checker looked at | G1 |  | 2 | 2 |  | 2.00 | Medium |
| I14 | No explanation of why the checker flagged something | G11 |  | 2 | 2 |  | 2.00 | Medium |
| I15 | Flags can't be dismissed | G8 | 2 |  | 2 |  | 2.00 | Medium |
| I16 | No record of what has been reviewed | G12 |  | 2 | 2 |  | 2.00 | Medium |
| I17 | No settings for what gets checked | G17 |  | 2 | 2 |  | 2.00 | Medium |
| I18 | Claims stay in the agent's order | G4 | 2 |  |  |  | 2.00 | Low |
| I19 | Too technical for people who don't read code | G4, G6 |  |  | 2 |  | 2.00 | Low |
| I20 | Run list lacks time, project and status | G3 |  |  | 2 |  | 2.00 | Low |
| I21 | Checker changes aren't announced | G14, G18 |  |  | 2 |  | 2.00 | Low |
| I22 | The brief doesn't adapt to the reviewer | G13 |  |  | 2 |  | 2.00 | Low |

### Appendix B: All Reported Issues

Each issue as reported by the evaluator, with the merged issue it belongs to. Frames refer to the wireframe IDs (W0 to W9), and "-" means the issue applies to the system as a whole.

| By | Guideline | Sev. | Frames | Reported issue | Merged into |
|---|---|---|---|---|---|
| E1 | G1 | 2 | W2b | Agent lines and checker markers not told apart; can't tell agent / checker / second model | I8 |
| E1 | G2 | 3 | W1,W7 | Run B shows zeros and no Examined/Not examined line; looks already validated | I4 |
| E1 | G3 | 1 | W5 | Second opinion runs only when asked; user waits at the moment of deciding | I9 |
| E1 | G4 | 2 | W2b | Claims in the agent's order; evidenced and unevidenced claims weighted the same (against FR2) | I18 |
| E1 | G7 | 2 | W2b,W5 | Second opinion is the one view that catches the critical defect, but user must know to invoke it | I9 |
| E1 | G8 | 2 | W2b | No way to dismiss a flag the reviewer has checked and disagrees with | I15 |
| E1 | G9 | 2 | W2b | Retry-settings question can't be answered in place | I7 |
| E1 | G15 | 2 | W2b,W5 | No feedback on individual flags or disagreements; accept-with-notes is run-level | I2 |
| E1 | G16 | 3 | W6 | Accept doesn't say what it does (merge, deploy, mark reviewed) | I1 |
| E1 | G16 | 2 | W6 | Revert to a step doesn't say what will be lost | I1 |
| E2 | G1 | 2 | W2b | Doesn't say what it checks or how it decides a claim has evidence | I13 |
| E2 | G2 | 2 | W2b,W3 | Reliability of claim-evidence matching not conveyed; a false 'no evidence' looks as certain as a true one | I3 |
| E2 | G4 | 3 | W3-W6 | Detail views are modals covering the claim they explain | I10 |
| E2 | G5 | 1 | W6 | 'Send back', 'Accepting records what wasn't looked at' unclear in what they do | I1 |
| E2 | G7 | 3 | W2b | Bottom buttons act on the whole brief; can't tell which claim 'ask why' explains | I6 |
| E2 | G8 | 3 | W3-W6 | Modals close only via small text link; switching Evidence/Why/Second opinion needs close and reopen | I10 |
| E2 | G9 | 3 | W6 | Revert and send back are all-or-nothing | I11 |
| E2 | G11 | 2 | W3,W4 | Diff and transcript links can't be opened, so explanations can't be checked | I14 |
| E2 | G12 | 2 | W1,W2b | Nothing shows which claims were opened or resolved; no run status in inbox | I16 |
| E2 | G15 | 3 | W2b,W5 | Can't respond to a specific flag or to the three disagreements | I2 |
| E2 | G16 | 3 | W6 | Decide doesn't say what send back or revert does | I1 |
| E2 | G17 | 2 | - | No settings for what counts as weakened, auto second opinion, inbox sort; can't turn AI off | I17 |
| E2 | G18 | 2 | W2b | No colour; changed tests not visually marked (filed under G18, really salience) | I5 |
| E2 | N4 | 2 | W2b-W6 | Button bar inconsistent: decide / accept / four options | I12 |
| E2 | N2 | 2 | W3,W6 | 'Looked for' and 'Not looked at' sound alike; 'flag' and 'evidence' used loosely | I12 |
| E3 | G1 | 2 | W2b | Unclear what the evidence checker can actually verify | I13 |
| E3 | G1 | 2 | W2b | 'No evidence' may read as 'definitely false' | I3 |
| E3 | G2 | 2 | W2b | '212 passed' reassures although a test was weakened | I5 |
| E3 | G3 | 2 | W1 | Can't tell when a brief is ready or whether anything is urgent | I20 |
| E3 | G4 | 2 | W2b | Too many technical details up front (test names, steps, assertions) | I19 |
| E3 | G5 | 2 | W4 | 'Why?' sounds as if the agent knows exactly why; reads as authoritative | I8 |
| E3 | G6 | 1 | W2b | '212 passed' favours users who already read tests; less experienced users may miss the risk | I19 |
| E3 | G7 | 2 | W2b | Can't ask the system to check one specific claim | I6 |
| E3 | G8 | 2 | W2b | No easy way to dismiss a warning the user disagrees with | I15 |
| E3 | G9 | 2 | W6 | 'Send back' vague; can't say which mistake to fix | I11 |
| E3 | G10 | 3 | W2b | Unspecified retry settings and a changed test aren't called out for review | I7 |
| E3 | G11 | 2 | W4 | 'Why?' explains the agent's choice, not why the checker flagged it | I14 |
| E3 | G12 | 2 | W6 | Can't tell whether earlier feedback or decisions are remembered | I16 |
| E3 | G13 | 2 | - | Brief is the same for everyone; doesn't learn which flags a user inspects | I22 |
| E3 | G14 | 2 | - | Checker might start flagging different things without explanation | I21 |
| E3 | G15 | 2 | W2b | Can't say a particular warning is wrong or needs more checking | I2 |
| E3 | G16 | 2 | W6 | Decision choices don't say what they change; revert doesn't say which edits are undone | I1 |
| E3 | G17 | 2 | - | No settings for amount of checking or use of a second model | I17 |
| E3 | G18 | 2 | - | New kinds of checks could appear without notice | I21 |
| E3 | N1 | 2 | W1 | Run list shows counts but not how much was checked; looks more complete than it is | I4 |
| E3 | N3 | 2 | W6 | No preview or undo for revert | I1 |
| E3 | N6 | 2 | W2b | '[3]' labels make you look back and forth | I10 |
| E4 | G1 | 3 | W2b-W7 | Agent text and checker marks share one style; voices unlabelled | I8 |
| E4 | G2 | 4 | W2b | 'Evidence' means an artifact exists, not that the claim holds; [2] marked evidence though [3] shows retry-then-succeed untested | I3 |
| E4 | G2 | 3 | W2b,W3 | Binary scale: [3] is contradicted, not just unsupported | I3 |
| E4 | G2 | 3 | W1,W7 | Zero state reads as all-clear but covers only what the agent chose to claim | I4 |
| E4 | G3 | 3 | W5 | Second opinion only on request though run finished hours earlier; its #3 is the worst defect | I9 |
| E4 | G4 | 4 | W1,W2b,W6 | Double-recording of payment events appears only in W5 #3 and W4; header reduces it to '1 test weakened' | I5 |
| E4 | G7 | 3 | W2b | Evidence / why / second opinion are run-level; markers aren't entry points | I6 |
| E4 | G9 | 3 | W2b | Question has no controls; changing retry settings means sending back the whole run | I7 |
| E4 | G10 | 3 | W2b | Question narrows the real decision (inline retry vs queue; what happens after 3rd failure) | I7 |
| E4 | G15 | 3 | W2b,W5 | No way to mark a flag right or wrong; false alarms can't be captured | I2 |
| E4 | G16 | 3 | W6 | 'Accept with notes' preselected and 'Nothing is blocked' on payments code | I1 |
| E4 | N4 | 3 | W2a-W7 | Action names drift: keep this work / decide / accept | I12 |

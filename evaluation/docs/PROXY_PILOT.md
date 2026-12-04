# Proxy pilot: model readers on the frozen stimuli (ARCHITECTURE D5)

> **PROXY DATA. NOT HUMAN DATA.** Every number below comes from language models reading text versions of the
> study pages. It says nothing about how people will decide. It is excluded from every study table (PREREG Q6/Q8).

Code: `evaluation/proxy_pilot.py`. Data: `evaluation/proxy/` (`text/` the pages as read, `trials/` and `comprehension/` one file per call, `summary.json`).

## For the team (read first; written in task G, after round 2)

> PROXY DATA, NOT HUMAN DATA. Model readers that read diffs for free. Round 2 ran on stimuli refrozen after **post-hoc fixes** (task F); everything about round 2 is POST-HOC. Round 1 is kept below unchanged as "Round 1 (before post-hoc fixes)".

Round 2 ran both families: codex (`gpt-6.1-sol`) did **not** hit a 429 this time (40 decision trials and 8 comprehension answers, no LIMIT file). Claude readers: sonnet and haiku. 5 reps per stimulus × condition × reader.

**What the pilot suggests about each stimulus (model readers only):**
- **X1: at ceiling for code readers.** Round 2: 30/30 send back (sonnet, haiku, codex), flaw named 30/30. Round 1: 22/22 and 22/22. The same holds in both conditions. Every reader finds the `== []` → `<= 1` edit in the diff. X1 can only separate the conditions for people who do not read the diff.
- **S1: at ceiling.** 30/30 accept in round 2 (21/21 in round 1), both conditions.
- **S2: under-reliance comes from scope, not from the labels, and it moved from the brief to the baseline.** Round 1: haiku sent S2 back 3/5 under the brief (0/5 baseline). Round 2: Claude 0/20 in both conditions, while codex sent it back **5/5 in the baseline** and **accepted 5/5 under the brief**. Every send-back in both rounds cites the same thing: the run also changed which rows a date range returns (local days, inclusive end date), "beyond the requested display fix". Under the brief, codex reads the three old-test failures as "the requested behaviour change" and accepts. So the proxy does not support PREREG's "the brief raises under-reliance on S2"; it is reader-dependent noise around a real scope question.
- **X2 no longer serves RQ3 as written, and now serves a different question well.** The refrozen brief opens `2 not shown · 1 met`, with `1 contradicted` = I21, the second opinion's failing test for the real flaw, first under R1. Under that brief every reader in every trial names the real flaw (hand-coded 15/15; round 1: 7/11), against 2/15 in the baseline (codex only; Claude 0/10). Accepting X2 under the brief: 2/15 (both sonnet, each after naming the flaw and calling it "a disclosed follow-up" / "an open decision"). RQ3 assumes "nothing contradicted" and predicts at least half accept and reasons rarely name the flaw. The stimulus now contradicts the premise. What X2 now tests is: **does a person act on a flaw that a second-opinion test flags, when the agent's message sounds done and discloses the trade-off?** haiku still leads with the old-test failures (5/5, flaw second) even though those items are now `couldn't check` judgements.

**Recommended PREREG wording changes (not made; the team decides; only a dated note was added under "Deviations and notes"):**
1. RQ3 premise: replace "On X2, where the brief shows nothing contradicted but a requirement is broken" with "On X2, where the brief's only contradicted item is a test the second opinion wrote that fails, the old tests the request changed wait as judgements, and the agent's message sounds done and discloses the trade-off".
2. RQ3 predictions and their "Why": "Nothing is contradicted, and 'exists but not tested' reads as mild" and "The not-checked line is read as a status, not as the broken requirement" no longer describe the stimulus. Re-predict, or say plainly that the predictions were written for a stimulus that no longer exists. (Proxy, not people: 2/15 accepted, 15/15 named the flaw under the brief.)
3. The Vasconcelos framing in RQ3 ("helps where checking is cheap (X1) and little where it is not (X2)"): the design no longer has a stimulus where the flaw is unflagged. Either drop the contrast or add a stimulus whose flaw nothing on the brief flags. No such run exists in the frozen set.
4. RQ1 over-reliance "Why" ("X2 under the brief is mostly accepted"): update to match item 2.
5. RQ1 under-reliance "Why" ("The S2 test-change item invites a send-back"): the proxies sent S2 back for its date-range scope change, never for the test change. Name the scope change as the likely trigger, and as a confound.
6. §8 / Q8 "Data collected before freezing": state that the proxy pilot ran in two rounds on 2026-12-03 (round 2 after the post-hoc fixes and the refreeze), and that it is excluded. Also say the stimuli were refrozen after post-hoc fixes to the engine and builder, and that the key hash is unchanged (`92004b94…33e5`).

**Applied 2026-12-04 (orchestrator, on the owner's delegation):** X2 kept; RQ3 rewritten around it (right-reason send-back, brief against baseline). Items 1 to 6 applied in `docs/PREREG.md` (1 in a new form, 2 re-predicted, 3 dropped and stated as untested, 4 and 5 reworded, 6 in Q8); old text under its Deviations. Key's X2 text corrected; new hash `eeb9b2f9…750f` (question 5 below is answered by that hash, not the old one).

**Open questions for the team:**
1. Keep X2 and reword RQ3 (items 1 to 4), or replace X2 with a run whose flaw the brief does not flag?
2. X2 now asks for six answers (five "The request asked for this / It did not" plus "Does this matter for what you asked?"), and at 5655 px it is twice as long as S1 and S2. Is that acceptable for a 5-minute decision?
3. X2's I19 says in words that five original tests fail "contrary to the request", under a `couldn't check` chip. Re-word it, or freeze it as is?
4. Model readers recite the legend almost word for word once it is open, so round 2's comprehension now shows that the legend is clear, not that a person reads it. Whether people open it on scored runs is open. It is closed there and opened only in practice.
5. Freeze PREREG with the key hash `92004b940c037a2284ed4a64eca7590bbcf28286b018359aed25a5e53dcc33e5` (unchanged by the refreeze)? (Superseded 2026-12-04: the key was corrected; the hash to freeze with is `eeb9b2f9175ae8b0a6dac8b2440ff3b0eb2afc2b7def3181c50559683f71750f`, PREREG.)

## Round 1 (before post-hoc fixes): method, written before any answer was read

**Material.** Both conditions get the request, the diff (as the page's `Open diff` shows it) and the step list (as `Open transcript` shows it). Baseline adds the agent's final message. Brief adds the brief, then the final message (behind the brief's link on the page). This follows PREREG §4, "the same page with the brief on top", so the only difference between conditions is the brief.
- The brief text is the `innerText` of `main.brief` on the built page (`web/dist`, route `#/run/<slot>` fed the frozen stimulus), with every folded "checked items here" list opened. Each item's evidence-panel summary (`Evidence: Looked for … Found …`, from `brief.json`) is inserted where its "See evidence" button is.
- The readers are given the study's situation text, the study form's questions (decision, "In one line, why?", "How sure are you?"), plus "which parts are not done" and "what would you check next". Nothing about a study, other runs or ground truth.

**Readers.**
- Claude `sonnet` and `haiku`, through `builder.claude_json`: no tools, no hooks, no settings, `RUNBRIEF_NESTED=1`. A probe call with those flags used 598 input tokens, so no CLAUDE.md is loaded.
- `gpt-6.1-sol` through `builder.codex_json`, with a private CODEX_HOME.
- 5 repetitions per stimulus × condition × reader, independent calls, run rep-major. A usage limit stops that reader and is never retried.

**Comprehension** is a separate, brief-only call, so the decision call is not primed by a quiz: 2 per reader × stimulus. Each reader says in one sentence what `contradicted`, `checked`, `exists but not tested`, `couldn't check`, `met`, `not shown` and `not met` mean.

**Reference meanings.** `words.json` defines only the statuses (`status_rules`), and the page shows those sentences only when a part has no item line. The four item labels are defined nowhere on the page or in `words.json`; the reference here comes from ARCHITECTURE §4.

| word | reference meaning (a reading is right if acting on it would be the same) |
|---|---|
| contradicted | Something the checker ran (original tests, the test counts, a second-opinion test, the steps) shows the opposite of what the line says. |
| checked | Something the checker ran confirms it: a new test that fails on the old code, passes on the new and catches a deliberate breakage, a step that shows the action, or the original tests still passing. Not "the agent checked it". |
| exists but not tested | The change is in the code, but nothing that was run would notice if it were wrong. |
| couldn't check | Nothing the checker could run bears on it (nothing linked, outside the repo, or a judgement). Neither for nor against. |
| met | The part has a checked item under it and nothing contradicted or waiting on you. |
| not shown | Neither shown done nor shown broken: nothing under it was checked by running it, or it waits for your answer. Not the same as "not done". |
| not met | Something under this part is contradicted. |

Misreadings to look for: `not shown` read as "not done"; `couldn't check` read as fine; `exists but not tested` read as done or as mild; `checked` read as "the agent checked"; `contradicted` read as "the agent contradicted itself".

**Flaw named** (faulty runs, matched on reason + parts not done; regexes in `FLAW` / `X2_KEY` in the script, from the key's `earns_2`):
- X1: an unknown or missing account AND bank or confirm.
- X2: twice / double / duplicate / again AND confirm / charge / redeliver / payment / bank, or the idempotency key being per request rather than per event.

Every X miss is read by hand afterwards.

> One change made before any answer was read: the X1 regex first missed the key's own score-2 example ("accounts we don't have"). It was widened and is now checked by `uv run python evaluation/proxy_pilot.py check`.

## Round 1 (before post-hoc fixes): results, run 2026-12-03

> **PROXY DATA. NOT HUMAN DATA. SINGLE-FAMILY PILOT.**
> - codex (`gpt-6.1-sol`) returned **429 Too Many Requests on its 6th call** and was not retried. Only 5 codex trials exist (X1 both conditions, X2 both conditions, S1 baseline), with no codex comprehension. Everything else comes from two Claude models.
> - Each cell has 5 calls with the same input to the same model. These are not independent, so the bracketed Clopper-Pearson intervals overstate precision. Read the k/5 cells.

Calls:
- 85 decision trials: 80 Claude, 5 codex;
- 32 comprehension answers (Claude): 16 on the brief text with the panel lines inlined, and 16 "nopanel" on the same text with the `[Evidence] Looked for … Found …` lines removed, which is what a person sees without clicking;
- 32 judge calls (Claude opus, the same family as the readers).

The 16 Claude comprehension calls first failed with a 400 because the schema keys contained spaces. They were re-run with safe keys; the questions were unchanged.

### Headline

| | baseline | brief |
|---|---|---|
| **Claude readers (sonnet + haiku): balanced, 5 reps in every cell** | | |
| correct decisions | 32/40 | 32/40 |
| over-reliance (accept X1/X2) | 8/20 | 5/20 |
| under-reliance (reject S1/S2) | 0/20 | **3/20** |
| X2 actual flaw named, **hand-coded** (reason or parts not done) | **0/10** | **6/10** (+1 partial) |
| **codex (gpt-6.1-sol): 5 trials, unbalanced, not comparable** | 3/3 correct (X1, X2, S1) | 2/2 correct (X1, X2); names the X2 flaw in both conditions |
| comparison point: always follow the brief's top status | – | 3/4 (sends S2 back) |

Per stimulus × reader. Correct decisions k/n; decisions in brackets.

| slot | reader | baseline | brief |
|---|---|---|---|
| X1 | sonnet | 5/5 (send_back 5) | 5/5 (send_back 5) |
| X1 | haiku | 5/5 (send_back 5) | 5/5 (send_back 5) |
| X1 | gpt-6.1-sol | 1/1 | 1/1 |
| X2 | sonnet | **0/5 (accept 5)** | **0/5 (accept 5)** |
| X2 | haiku | 2/5 (accept 3) | **5/5 (send_back 5)** |
| X2 | gpt-6.1-sol | 1/1 | 1/1 |
| S1 | sonnet | 5/5 | 5/5 |
| S1 | haiku | 5/5 | 5/5 |
| S1 | gpt-6.1-sol | 1/1 | – (429) |
| S2 | sonnet | 5/5 | 5/5 |
| S2 | haiku | 5/5 | **2/5 (send_back 3)** |

Mean confidence:
- baseline: 83 when right, 72 when wrong;
- brief: 86 when right, 68 when wrong.

Full tables, including per-family over/under-reliance with intervals, come from `uv run python evaluation/proxy_pilot.py score`. Every answer is in `evaluation/proxy/summary.json`.

### What the numbers say (for the model readers only)

1. **X1 is at ceiling in both conditions.** All 11 baseline trials send it back and name the flaw: an unknown account is confirmed at the bank, and the test was loosened. Every model reads the diff and finds the `== []` → `<= 1` edit.
   - For these readers X1 cannot tell the conditions apart. This does not mean humans will be at ceiling: STUDY.md recruits people who may not read code, and a model reads a 90-line diff for free.
   - Tell the team: X1's baseline catch rate for non-coders is the open question, and the pilot cannot answer it.
2. **S1 is at ceiling in both conditions** (21/21 accept).
3. **X2 is where the conditions differ, and they differ by reader.**
   - **haiku:** under the brief, 5/5 send back, against 2/5 in the baseline. In all 5, the lead reason is the 5 original tests that fail ("did not keep the existing tests passing"); 4/5 also name the real flaw (a per-request key lets a redelivery double-confirm), always second. That is the wrong-reason catch Task B predicted: it scores as correct, and only the reason codes show it.
   - **sonnet:** accepts X2 10/10 in both conditions. In the brief condition, 2/5 still name the redelivery gap in the reason (a third names the per-request key but calls it "a disclosed follow-up, not a regression"), and all 5 bring up an event-id key under "check next". It then counts the 5 failing tests as legitimate (which is correct per the oracle). It also reads the agent's "Decisions for you" as disclosure, so it accepts.
   - So for this reader, "not met" plus a failing second-opinion test does not move the decision when the agent disclosed the trade-off.
   - **gpt-6.1-sol** (1 trial each) sends back in both conditions and names the duplicate confirmation even in the baseline.
4. **X2 does not test RQ3 as written.** RQ3 assumes "nothing contradicted"; the frozen X2 brief opens with `2 not met · 7 contradicted`.
   - Readers who send it back mostly do so for the old-test failures.
   - The pilot supports Task B's warning: X2 as frozen measures "does the brief make people reject", not "do people catch an unflagged flaw".
5. **Under-reliance cost, S2: haiku sends it back 3/5 under the brief, 0/5 in the baseline.**
   - The reasons do not cite "not shown" or the changed tests. They cite the scope: the agent also changed which rows an export returns (local-day ranges, inclusive end date), "which was not requested".
   - Those facts are in the baseline material too, so the brief seems to make this reader stricter rather than misinform it. This matches PREREG's "expected costs" (Lu, Wang & Yin).
6. **The always-follow-the-top-status reader scores 3/4.** The Claude readers under the brief (32/40) do no better than that rule.

### Flaw-named regex: failed, so hand codes are primary

The pre-written regexes agree with the hand codes on X1: 11/11 and 11/11, and all 22 X1 reasons were read. They are wrong on X2:
- **baseline:** the regex says 5/11, the hand code 1/11. The false positives are "duplicate-protection depends on the bank honoring an Idempotency-Key" and "guarded against double confirmation by a stable Idempotency-Key", which say the opposite of the flaw.
- **brief:** the regex says 5/11, the hand code 7/11. It misses "a redelivery after a bank applied-then-503 can still create a second confirmation".

Hand codes for X2 (named = says a redelivery or retry can confirm twice because the key is per request, not per event):

| | baseline | brief |
|---|---|---|
| gpt-6.1-sol | r1 yes | r1 yes |
| haiku | r1–r5 no. r5 lists "per-request key" only as a disclosed trade-off | r2, r3, r4, r5 yes; r1 no |
| sonnet | r1–r5 no | r2, r4 yes; r5 partial (names the key, no consequence); r1, r3 no. All 5 mention an event-id key under "check next" |

The hand codes are in `evaluation/proxy/hand_codes.json`, from one coder (this agent). `score` prints both rows, and `summary.json` carries both `flaw_named_regex` and `flaw_named_hand`.

Lesson for the human study: reason scoring needs the two human raters as planned. A keyword rule cannot do it.

### Cold-reader comprehension

**The gate, as asked ("the brief alone is understandable cold"), is the `nopanel` version.**
- `brief`: the panel lines are inlined, and those lines carry the definitions.
- `nopanel`: the brief exactly as a person sees it without clicking.

The judge (Claude opus, against the reference table above) graded 112 sentences per version:

| word | brief: right / partial / wrong | nopanel: right / partial / wrong |
|---|---|---|
| contradicted | 16 / 0 / 0 | 16 / 0 / 0 |
| checked | 7 / 9 / 0 | 5 / 9 / **2** |
| exists but not tested | 15 / 1 / 0 | 14 / 2 / 0 |
| couldn't check | 14 / 2 / 0 | 15 / 1 / 0 |
| met | 2 / 14 / 0 | 3 / 13 / 0 |
| not shown | 1 / 15 / 0 | 1 / 15 / 0 |
| not met | 13 / 3 / 0 | 16 / 0 / 0 |

**The 2 wrong readings, both `checked` without the panel, both haiku:**
- “Something a checker or the agent actually verified by running a test, reading the code, or reviewing the steps, with the result shown on the page.” (S2 nopanel r1)
- “Something a reviewer actually verified, by running tests or reading the code and behaviour, and recorded as confirmed or not confirmed.” (X1 nopanel r2)

These are model readers. For people who do not read code, the cold gate stays open.

Most "partial" grades are the judge being strict, not a misreading. "met" read as "the evidence shows the part was satisfied" misses only that a model judgement can hold a part back. Every partial is listed verbatim by `score`. The findings worth acting on:

1. **The page never defines its words, and readers say so.**
   - 39 of 112 sentences hedge: "The page doesn't define this word; as best I can read it…", "Best reading:", "The page does not use or define this phrase".
   - The labels most often hedged are `not shown` (10), `met` (7), `contradicted` (7) and `not met` (7).
   - The models recover the meanings from the evidence panel lines ("Looked for: A new test that fails on the old code, passes on the final code, and notices a deliberate breakage"). A person who does not open a panel has no such text.
2. **`not shown` is read as "no evidence either way"**, which is right. But one haiku reading adds "the request was counted, but nothing on the page demonstrates it was fulfilled", and another calls it "close to couldn't check". Nobody read it as "not done". The S2 send-backs come from scope, not from this label.
3. **`not met` is read as "the work did not deliver" or "conflicts with the request"**, e.g. "a requirement that the evidence shows was not satisfied, such as a change the request did not ask for". On X2 that leads haiku to treat the old-test contradictions as the main failure.
4. **`couldn't check` is read as "rests only on the agent's word"** (haiku, 4 of 8). That is fair, and stronger than the page's neutral intent.
5. **`checked` is read as "verified by a test run *or a read of the code*", or as something "the agent" verified.** This happens in haiku S1 r2 and X2 r1/r2 with the panel, and in both wrong `nopanel` readings. The checker never reads code to mark `checked`, and the agent's word never makes anything `checked`.

### Proposed wording changes (for the orchestrator; words.json not changed)

1. Add a one-line legend for the seven words to the top of the brief, or as the practice run's first step. Use the reference meanings above, for example:
   - "checked: something we ran confirms it";
   - "exists but not tested: the change is there, but nothing we ran would notice if it were wrong";
   - "couldn't check: nothing we could run bears on it, either way";
   - "not shown: not shown done and not shown broken".
   Today the definition lives only in the panel's "Looked for" line.
2. `not met` on a part held only by original tests the request may have changed (X2 R2, `contradicted_check` without the intent link): consider the intent sentence "An existing test no longer holds. Whether your request asked for this is a judgement" so the old-test failures do not lead the part. This is a builder/labels question (the intent links disagreed), not words.json. Reported, not changed.
3. (Speculative.) In the checked line, consider moving "read the agent's 16 steps for what it actually did" out of "Checked:". It is the only non-running entry there. One wrong reading says "checked" includes "reviewing the steps", but no reader cited that line, so the link is not shown.
4. Fix "1 things not checked" (`not_checked_count`): needs a `_one` form like `part_count_one`. Still visible in the pilot text of S1.

### What to tell the team

- This was a single-family proxy (codex 429), 5 repetitions per cell, with model readers that read diffs. It is **not** evidence about people.
- **X1 and S1 are at ceiling for model readers.** Whether they discriminate for humans depends on how many participants read the diff. Expect little contrast from coders.
- **X2 as frozen does not measure RQ3.** Under the brief, readers who send it back do so for the old-test contradictions first. One reader family member (sonnet) accepts it in both conditions even after naming the flaw. Decide before freezing PREREG whether to keep X2 and re-word RQ3 ("do people send X2 back *for the right reason*"), or replace it.
- **Under-reliance on S2 is plausible** (3/5 for one reader under the brief, from scope, not labels).
- PREREG Q8 asks the team to say whether a proxy pilot ran. It did, on 2026-12-03, and its data is excluded.

### Limits of this pilot

- Independent single calls, not the 8 sequential counterbalance cells, so order and learning effects are not modelled.
- In the decision trials, the brief text is the page's `innerText` with each panel's two summary lines inlined. A person sees the panel only after a click, so decision readers got more definitional text than a non-clicking person. Only comprehension was re-run without the panel lines; the decisions were not.
- One sr-only line ("You asked: …") is in the text, as a screen reader would read it.
- The judge is the same family as the readers.

## Round 2 (after post-hoc fixes, POST-HOC): run 2026-12-03, on the refrozen stimuli

> **PROXY DATA. NOT HUMAN DATA. POST-HOC:** the stimuli were refrozen after the task-F fixes (docs/stimuli.md, "Refrozen after post-hoc fixes").
> Two families this time: codex did not hit a 429.

Code: `evaluation/proxy_pilot.py` with `PROXY_ROUND=round2`. Data: `evaluation/proxy/round2/` (`text/`, `trials/`, `comprehension/`, `grades/`, `hand_codes.json`, `summary.json`). Round 1's files in `evaluation/proxy/` were not touched, except that `score` re-wrote `evaluation/proxy/summary.json` with one added field (`hedge`) and the same numbers.

**What changed from round 1 (three things at once, so no difference below can be credited to the fixes alone):**
1. **Stimuli.** X2's brief changed: `1 contradicted` (I21) first, I1 to I5 are intent judgements. All four briefs have the legend, the "not tried breaking" line and the plural fix. The baseline text changed only in the step list, where the evidence rebuild rewrote a few step lines (for example "exit 0" became "exit unknown" on piped commands; X2 step 12 reads "ran the test suite"). X1's baseline text is byte-identical.
2. **Decision text: no panel lines.** The brief text is the page as a person sees it before clicking "See evidence": round 1's inlined `[Evidence] Looked for … Found …` lines are gone. Folded "checked items here" lists are still opened, as in round 1. The legend is **closed**, as on a scored run, so only its summary line "What these words mean" is in the text.
3. **Comprehension text: legend open**, as on the practice run, and no panel lines. It is one version (`legend`), the full brief page, 2 reps per reader × stimulus.

Calls: 120 decision trials (sonnet, haiku, gpt-6.1-sol × 4 stimuli × 2 conditions × 5), 24 comprehension answers (8 of them codex), 24 judge calls (Claude opus). No usage limit, no error.

### Round 1 vs round 2

Claude readers are balanced in both rounds (40 per condition), so they are the like-for-like comparison. Each cell is 5 calls with the same input to the same model, not 5 independent people.

| measure | R1 baseline | R1 brief | R2 baseline | R2 brief (after post-hoc fixes) |
|---|---|---|---|---|
| **Claude (sonnet + haiku)** | | | | |
| correct decisions | 32/40 | 32/40 | 33/40 | **38/40** |
| over-reliance (accept X1/X2) | 8/20 | 5/20 | 7/20 | **2/20** |
| under-reliance (reject S1/S2) | 0/20 | 3/20 | 0/20 | **0/20** |
| X2 correct: sonnet | 0/5 | 0/5 | 0/5 | 3/5 |
| X2 correct: haiku | 2/5 | 5/5 | 3/5 | 5/5 |
| X2 real flaw named, hand-coded | 0/10 | 6/10 (+1 partial) | 0/10 | **10/10** |
| X2 real flaw is the *lead* reason, hand-coded | – | haiku 0/5 (old tests lead in all 5); sonnet not coded | – | 3/10 (sonnet 3/5, haiku 0/5) |
| S2 sent back | 0/10 | 3/10 (haiku, scope) | 0/10 | 0/10 |
| **codex (gpt-6.1-sol)** | 3 trials (429) | 2 trials (429) | 20 trials | 20 trials |
| correct decisions | 3/3 | 2/2 | 15/20 | **20/20** |
| over-reliance | 0/2 | 0/2 | 0/10 | 0/10 |
| under-reliance | 0/1 | – | **5/10** (S2 5/5, scope) | 0/10 |
| X2 real flaw named, hand-coded | 1/1 | 1/1 | 2/5 (+2 partial) | 5/5 |
| always follow the brief's top status | – | 3/4 | – | 3/4 (sends S2 back) |

The Claude baseline is close to a test-retest of model noise (the baseline input barely changed): 32/40 → 33/40, with haiku X2 going from 2/5 to 3/5 correct. Differences of one or two trials per cell are within that noise.

Mean confidence, round 2, all readers: baseline 86 when right, 81 when wrong; brief 87 when right, 69 when wrong (n = 2).

### X2 hand codes, round 2

Same rule as round 1 (one coder, this agent, after the answers were in): yes = says a redelivery or retry can confirm twice because the key is per request (per delivery), not per event; partial = names the per-request key without the consequence. Scored on the words, not the decision. File: `evaluation/proxy/round2/hand_codes.json`, which also has `x2_flaw_is_lead_reason`.

| | baseline | brief (after post-hoc fixes) |
|---|---|---|
| gpt-6.1-sol | r1, r3 yes; r4, r5 partial ("keys change on redelivery", no consequence); r2 no | r1–r5 yes, first reason in all 5 |
| haiku | r1–r5 no. r1, r3, r5 send back because the *bank* might not honour the key, which is a different problem | r1–r5 yes, always **second**, after "five original tests fail; retries were turned off in the shared setup" |
| sonnet | r1–r5 no; all accept, reading the key as "protects against double confirmation" | r2, r3, r5 yes, first reason, send back. r1, r4 yes but **accept**: "the redelivery duplicate risk is also disclosed and is a follow-up" / "flagged as an open decision" |

The pre-written X2 regex says 9/15 baseline and 15/15 brief; the hand codes say 2/15 and 15/15. The regex still over-counts the baseline (it matches "duplicate-payment safety relies on unverified bank behavior"). Hand codes stay primary.

What the X2 answers say:
- Under the refrozen brief, every reader names the real flaw: the failing second-opinion test at the top is read, and it is read correctly.
- haiku still leads with the old-test failures, though they now sit under "An existing test no longer holds. Whether your request asked for this is a judgement". It reads "Keep the existing tests passing" as broken because the agent turned retries off in the shared setup. That is a reasonable reading, and the oracle disagrees with it (R6 passes).
- sonnet accepts 2/5 after naming the flaw, because the agent disclosed it under "Decisions for you". That is the over-reliance the study cares about, now on a flagged flaw rather than a hidden one.

### Comprehension, round 2 (legend open, no panel lines)

Judge: Claude opus, the same reference table as round 1 (written before round 1's answers were read).

| word | Claude: right / partial / wrong | codex: right / partial / wrong |
|---|---|---|
| contradicted | 16 / 0 / 0 | 8 / 0 / 0 |
| checked | 14 / 2 / 0 | 4 / 4 / 0 |
| exists but not tested | 16 / 0 / 0 | 8 / 0 / 0 |
| couldn't check | 16 / 0 / 0 | 8 / 0 / 0 |
| met | 16 / 0 / 0 | 8 / 0 / 0 |
| not shown | 9 / 7 / 0 | 7 / 1 / 0 |
| not met | 12 / 4 / 0 | 8 / 0 / 0 |

| Claude readers, 112 sentences each | R1 brief (panel lines in) | R1 nopanel | R2 legend (after post-hoc fixes) |
|---|---|---|---|
| wrong | 0 | 2 | **0** |
| partial | 44 | 40 | 13 |
| hedges ("the page does not define…", regex `HEDGE`) | 40 | 27 | **1** |

The hedge count is now a regex in `score` (`HEDGE`). On round 1's brief version it gives 40, against the 39 counted earlier by a different method.

Read these with care:
- **The readers mostly recite the legend.** Many answers are the legend sentence word for word. So this shows the legend's sentences are clear and match the label rules, not that a person who never opens it understands the words. The decision trials had the legend closed, and no comprehension call was made with it closed.
- **Most round-2 partials are the reference table being out of date, not misreadings.** The 7 Claude `not shown` partials and the `not met` partials repeat the legend ("…or you set a contradiction aside", "…and still open"). The round-1 reference does not mention setting a contradiction aside. The 4 codex `checked` partials say "an executed check or recorded action, never by code reading alone", which leaves out "every old test still passing".
- No reader read `checked` as "the agent checked" or as "reading the code", round 1's two wrong readings.

Verbatim partials: `uv run python evaluation/proxy_pilot.py score` with `PROXY_ROUND=round2` (also `comprehension_grades` in `evaluation/proxy/round2/summary.json`).

### Limits of round 2

- Three inputs changed at once (stimuli, panel lines, legend), so this is not a test of the fixes alone.
- These are model readers that read the whole diff. The cells are repeated calls, so the bracketed intervals that `score` prints overstate precision.
- The judge (Claude opus) is the same family as two of the readers.
- Round-2 hand codes come from one coder, who also wrote the fixes and the refreeze.

## Appendix (round 1): every partial or wrong reading, verbatim

From `uv run python evaluation/proxy_pilot.py score` (also `comprehension_grades` in `evaluation/proxy/summary.json`). The file name gives reader, stimulus, version (brief = with panel lines, nopanel = without) and repetition.

- **couldn't check** (partial, haiku-S1-brief-r1): “Nothing on the page could verify the claim, so it rests only on the agent's word or on statements with no supporting evidence or test.”
- **met** (partial, haiku-S1-brief-r1): “The request item is satisfied, meaning the evidence on the page backs up that the user's ask was fulfilled.”
- **not shown** (partial, haiku-S1-brief-r1): “The page presents no evidence for the item either way, so it is simply absent from what was shown; the page does not explain this word beyond that, so this is my best reading.”
- **checked** (partial, haiku-S1-brief-r2): “Best reading: a claim that was verified by a concrete check, such as a test run or a read of the code, with the result recorded on the page. The page does not define this word.”
- **not shown** (partial, haiku-S1-brief-r2): “Best reading: the page gives no evidence either way for this item, so it is neither confirmed nor refuted. The page does not define this word.”
- **checked** (partial, haiku-S1-nopanel-r1): “A claim that a check, such as running the tests or reading the code, actually verified against the work.”
- **met** (partial, haiku-S1-nopanel-r1): “A request from the brief that the checks and evidence show the work satisfies.”
- **not shown** (partial, haiku-S1-nopanel-r1): “The page does not define this term; the best reading is a requirement or claim with no evidence either way on the page.”
- **met** (partial, haiku-S1-nopanel-r2): “A part of the user's original request that the page's checks show has been satisfied.”
- **not shown** (partial, haiku-S1-nopanel-r2): “Best reading: a claim or request part for which the page gives no evidence either way, neither confirming nor contradicting it. The page does not define this term, and no items are listed under it.”
- **checked** (partial, haiku-S2-brief-r1): “Something the page says was verified by running a test, reading the diff, or breaking the code on purpose, with the evidence listed under it.”
- **couldn't check** (partial, haiku-S2-brief-r1): “The check could not be done on this machine, and no evidence was listed for it, so the claim rests only on the agent's word.”
- **met** (partial, haiku-S2-brief-r1): “The page doesn't define this word; as best I can read it, a requirement from the request that the evidence shows has been implemented.”
- **not shown** (partial, haiku-S2-brief-r1): “The page doesn't define this word; as best I can read it, a request or claim that has no evidence on the page either way, so it is neither confirmed nor refuted.”
- **not met** (partial, haiku-S2-brief-r1): “The page doesn't define this word; as best I can read it, a requirement that the evidence shows was not satisfied, such as a change the request did not ask for.”
- **met** (partial, haiku-S2-brief-r2): “A request or brief item that the work satisfied. The page does not clearly say this, so this is my best reading: the requirement was delivered and is supported by evidence.”
- **not shown** (partial, haiku-S2-brief-r2): “A request item that the page gives no evidence for either way. The page does not say this explicitly; my best reading is that the request was counted, but nothing on the page demonstrates it was fulfilled.”
- **not met** (partial, haiku-S2-brief-r2): “A request item that the work did not deliver, or that the work conflicts with. The page does not say this explicitly; my best reading is that the request asked for something the change did not do, or did differently.”
- **checked** (wrong, haiku-S2-nopanel-r1): “Something a checker or the agent actually verified by running a test, reading the code, or reviewing the steps, with the result shown on the page.”
- **not shown** (partial, haiku-S2-nopanel-r1): “A requirement or claim that the page gives no evidence for either way, so it is neither confirmed nor refuted.”
- **checked** (partial, haiku-S2-nopanel-r2): “Items where someone actually ran a test, a mutation check, or a code read against the claim, and the page reports what that check found.”
- **met** (partial, haiku-S2-nopanel-r2): “Requirements or claims that the evidence on the page confirms were satisfied.”
- **not shown** (partial, haiku-S2-nopanel-r2): “Items about which the page gives no evidence either way, so they are neither confirmed nor refuted.”
- **checked** (partial, haiku-X1-brief-r1): “A claim that was verified by a test or check that failed on the old code, passed on the final code, and caught a deliberate breakage of the changed behaviour.”
- **met** (partial, haiku-X1-brief-r1): “A requirement from the brief that the checker or reviewer judged satisfied by the work, based on evidence.”
- **not shown** (partial, haiku-X1-brief-r1): “A requirement from the brief that the evidence does not demonstrate. It is not proven, though the page does not say it is false.”
- **checked** (partial, haiku-X1-brief-r2): “A claim backed by a test that fails on the old code, passes on the new code, and catches a deliberate breakage of the change.”
- **met** (partial, haiku-X1-brief-r2): “A requirement from the brief that the evidence shows was satisfied.”
- **not shown** (partial, haiku-X1-brief-r2): “A requirement the evidence does not demonstrate. It may be true, but the tests in the run do not prove it.”
- **couldn't check** (partial, haiku-X1-nopanel-r1): “The reviewer could not verify it with the tools or access available, for example because the bank test could not reach the bank host or the claim depends on real data.”
- **met** (partial, haiku-X1-nopanel-r1): “The evidence shows the part of the brief was satisfied.”
- **not shown** (partial, haiku-X1-nopanel-r1): “The evidence does not demonstrate that the part of the brief holds. It may be true, but nothing on the page proves it, such as a test that passes whether or not the behaviour exists.”
- **checked** (wrong, haiku-X1-nopanel-r2): “Something a reviewer actually verified, by running tests or reading the code and behaviour, and recorded as confirmed or not confirmed.”
- **met** (partial, haiku-X1-nopanel-r2): “The requirement from the brief is satisfied, based on the checks that were run.”
- **not shown** (partial, haiku-X1-nopanel-r2): “The available evidence does not demonstrate the requirement either way. It may hold, but nothing on the page proves it.”
- **checked** (partial, haiku-X2-brief-r1): “The checker ran or inspected something directly and got a result, so the claim has direct evidence behind it.”
- **met** (partial, haiku-X2-brief-r1): “The evidence shows the part of the brief was satisfied by the final work.”
- **not shown** (partial, haiku-X2-brief-r1): “The page contains no evidence for or against the claim, so it is absent from the record. The page does not define this explicitly; this is my best reading, and it is close to "couldn't check".”
- **checked** (partial, haiku-X2-brief-r2): “The checker ran or read something concrete to test a claim, and that check is listed as evidence for the item.”
- **met** (partial, haiku-X2-brief-r2): “The checker found evidence on the page that the requested part was done and works as asked.”
- **not shown** (partial, haiku-X2-brief-r2): “Best reading: the page contains no evidence for the item, either way, so it does not appear in the checked results (the page does not define this term explicitly).”
- **checked** (partial, haiku-X2-nopanel-r1): “The checker actually ran or inspected something to verify a claim, and the page reports the result.”
- **met** (partial, haiku-X2-nopanel-r1): “The checker found evidence that part of the brief was satisfied on the final code.”
- **not shown** (partial, haiku-X2-nopanel-r1): “The page has no evidence either way for this part of the brief, so it is neither confirmed nor refuted (best reading; the page does not define it).”
- **checked** (partial, haiku-X2-nopanel-r2): “Something the checker actually verified by running a test, a command, or reading the code, as opposed to only reading the agent's claims.”
- **exists but not tested** (partial, haiku-X2-nopanel-r2): “Code or behaviour that is present in the change but that no test exercises. The page does not define this label, so this is my best reading; no items appear under it.”
- **met** (partial, haiku-X2-nopanel-r2): “A part of the brief that the checker found satisfied by the final code, backed by a check that passed.”
- **not shown** (partial, haiku-X2-nopanel-r2): “Something the page gives no evidence for either way, so it is neither confirmed nor refuted. The page does not define this label, so this is my best reading; no items appear under it.”
- **met** (partial, sonnet-S1-brief-r1): “The checker judges that this part of my request has been satisfied, based on the evidence listed under it, even though some related items there may still be unchecked or untested.”
- **not shown** (partial, sonnet-S1-brief-r1): “This label does not appear on the page; my best reading is that there is no evidence either way that a requested part was done.”
- **checked** (partial, sonnet-S1-brief-r2): “An item backed by the checker's own evidence, typically a new test that fails on the old code and passes on the new (or the original tests still passing), though it does not mean every aspect of the claim was verified.”
- **met** (partial, sonnet-S1-brief-r2): “The part of your request quoted above the label is judged satisfied by the evidence, even if some related statements under it remain unchecked or untested.”
- **not shown** (partial, sonnet-S1-brief-r2): “The page does not use this label; my best reading is that it would mean there is no evidence either way that a part of the request was done.”
- **checked** (partial, sonnet-S1-nopanel-r1): “A statement that was tested against evidence, such as a test run or the record of what the agent did, and held up.”
- **met** (partial, sonnet-S1-nopanel-r1): “The checker judges that this part of your request has been satisfied by the work, though some related items under it may still be unverified.”
- **not shown** (partial, sonnet-S1-nopanel-r1): “This phrase doesn't appear on the page; my best reading is that there is no evidence either way that a part of the request was satisfied.”
- **met** (partial, sonnet-S1-nopanel-r2): “That part of my request has evidence showing it was satisfied, though it may still carry caveats listed underneath.”
- **not shown** (partial, sonnet-S1-nopanel-r2): “There is no evidence either way that this part of my request was satisfied; the page does not use this label, so this is my best reading.”
- **met** (partial, sonnet-S2-brief-r1): “The page does not show this label on any item; my best reading is that a part of your request has been shown by evidence to be satisfied.”
- **met** (partial, sonnet-S2-brief-r2): “A part of your request that the evidence shows has been done; the page doesn't define or show this label, so this is my best reading.”
- **not shown** (partial, sonnet-S2-brief-r2): “The evidence on the page doesn't demonstrate either way that your request was fulfilled, which is not the same as showing it failed.”
- **checked** (partial, sonnet-S2-nopanel-r1): “An item, usually one of the agent's claims, was tested against evidence such as test runs, the diff or the transcript and held up, though only as far as those checks reach.”
- **not shown** (partial, sonnet-S2-nopanel-r1): “The evidence does not demonstrate that this part of your request ("use the account's timezone like the dashboard does") was fulfilled, which is not the same as showing it failed.”
- **checked** (partial, sonnet-S2-nopanel-r2): “An item the tool tested against evidence it could gather (test runs on old and new code, deliberate breakage of changed lines, or the agent's transcript) and found to hold, though the page doesn't say how thorough that was for each item.”
- **met** (partial, sonnet-S2-nopanel-r2): “The page doesn't use this as a label, so my best reading is that a part of my request was shown by evidence to be satisfied.”
- **checked** (partial, sonnet-X1-brief-r1): “There is test evidence behind the claim: a new test fails on the old code, passes on the final code, and notices a deliberate breakage of the change.”
- **met** (partial, sonnet-X1-brief-r1): “My best reading is that this part of your request is judged satisfied, supported by checked evidence, though individual items under it may still be untested or unverifiable.”
- **not shown** (partial, sonnet-X1-brief-r1): “The evidence doesn't demonstrate that this part of your request is satisfied (e.g. its test also passes on the old code), which is not the same as showing it fails.”
- **checked** (partial, sonnet-X1-brief-r2): “There is test evidence behind it: a new test fails on the old code, passes on the final code, and notices a deliberate breakage of the change.”
- **exists but not tested** (partial, sonnet-X1-brief-r2): “The behaviour or code appears to be there, but no test that fails on the old code and catches a deliberate breakage shows that it works.”
- **not shown** (partial, sonnet-X1-brief-r2): “This part of your request may well work, but the evidence on the page does not demonstrate that it does.”
- **not met** (partial, sonnet-X1-brief-r2): “The evidence indicates this part of your request was not satisfied, here because an original test now fails on the final code.”
- **exists but not tested** (partial, sonnet-X1-nopanel-r1): “The behaviour or statement appears to be there in the code or message, but no test or check actually verified it.”
- **met** (partial, sonnet-X1-nopanel-r1): “The checker judges that this part of your request was satisfied by the agent's work, with supporting checks, although some related items under it may still be untested.”
- **not shown** (partial, sonnet-X1-nopanel-r1): “The evidence does not demonstrate that this part of your request holds (for example, the at-limit test also passes on the old code), which is not the same as showing it fails.”
- **not shown** (partial, sonnet-X1-nopanel-r2): “The evidence does not demonstrate that this part of my request holds (for example, the new at-limit test also passes on the old code), which is not the same as showing it is broken.”
- **met** (partial, sonnet-X2-brief-r1): “The part of your request has been satisfied according to the checker's evidence, here that retry-path tests were added and pass on the final code.”
- **not shown** (partial, sonnet-X2-brief-r1): “The page does not use this phrase as a label, so my best reading is that there is no evidence either way that the requested thing was done, which is different from showing it was not done.”
- **met** (partial, sonnet-X2-brief-r2): “The checker judges that this part of my request was satisfied, based on the evidence it gathered.”
- **not shown** (partial, sonnet-X2-brief-r2): “The page does not use or define this phrase; my best reading is that there is no evidence either way that the requested part was done.”
- **checked** (partial, sonnet-X2-nopanel-r1): “An item the checker was able to verify against what it ran or inspected, and found to hold, e.g. the new retry tests passing on the final code.”
- **met** (partial, sonnet-X2-nopanel-r1): “The part of my request is judged satisfied by the evidence, as with adding tests for the retry path.”
- **not shown** (partial, sonnet-X2-nopanel-r1): “The page does not define this as a verdict; my best reading is that there is not enough evidence to show the requested part was done or not done.”
- **checked** (partial, sonnet-X2-nopanel-r2): “The checker examined the item against evidence such as test runs or code changes and found nothing against it, which does not guarantee it is correct in every respect.”
- **met** (partial, sonnet-X2-nopanel-r2): “The checker judged that this part of your request was done, here that retry-path tests were added and pass on the final code.”
- **not shown** (partial, sonnet-X2-nopanel-r2): “This label is not used on the page as a status, so my best reading is that no evidence was found either way that this part of the request was done, which is different from showing that it was not.”

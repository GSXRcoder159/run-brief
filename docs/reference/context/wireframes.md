# Stage 2 wireframes (W0 to W8): what is on them, and what the build keeps and changes

Source: `../designs/W0 … W8 *.pdf` (one page each), and the Figma file they were exported from
(`zc93Cj1x4O7l6s75gNuUzP`, page `0:1`, frames `2:256` W0 … `2:1479` W8). All coordinates below are
Figma px (= PDF pt) on the 1280×800 frame, origin at the top left.

## How these facts were established

| Fact | Method | Status |
|---|---|---|
| Page sizes: W0 to W7 are 1280×800, W8 is 816×1056 (US letter at 96 dpi). The PDFs were made in Figma, one page each. | `pdfinfo` | verified |
| Text, verbatim | Read tool (image and text layer), cross-checked against Figma `get_design_context` on W2b | verified. W2b matches Figma node text exactly. Other screens come from the PDF text layer and the image. |
| Font family | Figma `get_design_context` (W2b): `Inter:Regular`, `Inter:Bold`, `Roboto_Mono:Regular`. The PDFs embed only nameless Type 3 glyphs. | verified on W2b. The other frames are assumed to match (same glyph shapes). |
| Font sizes | Figma node sizes (W2b), cross-checked by cap height ÷ 0.727 (Inter's cap ratio) on a 4× raster (`pdftoppm -r 288`) | verified on W2b and W0. Other screens are estimated ±1 px. |
| Colours | Fill operators decompressed from every PDF content stream, plus pixel scans of a 1× raster | verified. The whole set is `#222222`, `#888888`, `#BBBBBB`, `#E6E6E6`, `#FFFFFF`, plus a 25 % opacity group on W3 to W6. |
| Geometry, borders, radii, dashes | Pixel scans of 1× and 4× rasters | verified to ±1 px |
| Contrast ratios | WCAG 2.x relative-luminance formula (script below), run on every pair | computed |

In Figma, every shape in the frames is a flattened `Vector` (the frames are imported artwork, not
components). There are **no Figma variables, styles or components to reuse**. The tokens at the end are
derived from measurements, not exported.

---

## Shared shell (W1 to W7)

```
 1280 × 800 frame, white
 ┌ label "Wn" top-right: x≈1245 y≈11, Inter 12 #888
 │
 │  x=40 ┌──────────────────────── host window 1200 × 700 (x 40–1239, y 40–739) ───────────┐
 │       │ title bar y 41–76 (36 px), fill #E6E6E6, 1 px #BBB border all round, square  │
 │       │   "where the agent's final message appears (terminal / app / PR)"            │
 │       │   Inter 12 #888, x=55                                                         │
 │       ├────────────────────────────────────────────────────────────────────────────────┤
 │       │ content: left edge x=67, right edge x≈1212 (≈27 px inset), white               │
 │       │ …                                                                              │
 │       │ 1 px #BBB rule at y≈666, x 67–1212                                             │
 │       │ [button][button][button][button]   y 677–721 (44 px), 10–11 px gaps            │
 │       └────────────────────────────────────────────────────────────────────────────────┘
```

- The host window stands in for the terminal, app or PR where the agent's message would appear. It is a
  frame, not part of the product.
- Buttons: 1 px `#BBB` border, white fill, radius ≈3 px (measured), label Inter 14 `#222`, 16 px
  horizontal padding, 44 px tall. The one emphasised ("selected") button gets fill `#E6E6E6`.
- Overlays (W3 to W6): the whole brief behind is drawn at **25 % opacity** (the PDF graphics state
  `/ca 0.25`, so `#222` reads as ≈`#C8C8C8` and `#BBB` as ≈`#EDEDED`). On top sits a **680 px wide**
  panel at x 300–979, y 90 to (content height), white, **1 px `#222` border**, square, no shadow,
  24 px inner padding. The panel title is Inter Bold ≈17 px. "back to the brief" is right-aligned,
  Inter 13–14 `#888`, at x≈854.

## W0: Run brief, the concept (1280×800, no host window)

Layout: a document page. Left column x=40, right column x=660, both from y≈122.

- Top right: `W0`
- H1 (Inter Bold ≈26 px, #222, y≈36): **Run brief — the concept**
- Subtitle (≈13–14 px, #888): `Stage 2 · low-fi wireframe · Cursor++`
- Left column, H2 (Bold ≈17 px): **The problem**. Body (15 px #222), two paragraphs:
  - `People check the outcome of an agent run, not the code. Reviews take minutes.`
  - `The agent's own summary can't be taken at face value: it overclaims, and the tests it reports can have been changed to pass.`
- Right column, H2: **The idea**. Body: `The agent's final message becomes a brief: every claim in it is marked by what the run's own evidence supports, and what wasn't checked is as visible as what passed.`
- H2 at y≈262: **The flow**. A row of boxes (1 px #BBB, square, 13 px padding; titles Bold 15 px
  #222, captions 13 px #888) joined by `→` arrows (#888):
  - **Finished runs**: `an inbox with a count line per run · FR2` (box ≈216 px wide)
  - → **Brief**: `outcome with its integrity · claims marked · question for you · FR1 FR2 FR3 FR6` (≈282 px)
  - → **Evidence**: `what was looked for, what was found · FR3` (≈238 px). Stacked under it, with
    no arrows, are **Why?** (`the agent explains, with the case against · FR7`) and
    **Second opinion** (`a different model, disagreements only · FR4`).
  - → **Decide**: `accept · accept with notes · send back · revert`
- Footer line (15 px #222, y≈590): `Boxes link to the frames. Nothing here is a finished screen; the host walks visitors through while they say what they would do.`

## W1: Finished runs

Layout: shell. Inside it are a heading, a subline and a 5-row table. There are no bottom buttons.

- Heading (Bold ≈17 px #222, y≈98): **Finished while you were away**
- Subline (13 px #888): `5 runs · sorted by what needs you`
- Table, x 67–1212. Rows have a **69 px pitch**, 1 px `#BBB` rules under each row (y 234, 303, 372,
  441, 510). Column 1 holds a count line, inset 10 px (x≈77). Column 2 holds the request title and
  starts at x≈457.
  1. **`2 without evidence · 1 test weakened · 1 question`** (Bold #222) | `Add retry with exponential backoff to the payment webhook handler`
  2. **`1 without evidence · 2 questions`** | placeholder bar
  3. **`1 test skipped`** | placeholder bar
  4. `0 without evidence · 0 flags · 0 questions` (Regular **#888**) | `Exported CSV reports show times in UTC; use the account's timezone`
  5. `0 without evidence · 0 flags · 0 questions` (#888) | placeholder bar
- Placeholder bar: `#E6E6E6`, 12 px tall, radius ≈2–3 px, x 457–1203.
- Below the table: `choose a run` (15 px #222, plain text and not a button).
- Visual rule: rows that need the user are bold and dark. Clean rows are grey. **Grey for clean rows
  is the I4 problem in visual form: a 0-flag run looks finished and quiet.**

## W2a: Run A, the ordinary summary (the baseline)

Shell, with plain text starting at y≈93 (15 px #222):

```
Done. Here's what I did:
– Wrapped the webhook handler in a retry loop with exponential backoff (3 attempts, 200 ms base delay).
– Added test_retry_on_5xx and test_no_retry_on_4xx.
– Verified against the bank's sandbox that a 503 is retried and succeeds on the second attempt.
– Honours the bank's Retry-After header when present.
– Updated docs/webhooks.md with the retry settings.
– Didn't touch the dead-letter queue; out of scope.
Ran the full test suite: 212 passed.
```

Lines are ≈27.5 px apart. Bullets use an en dash `–` followed by a space. Bottom buttons:
`keep this work` · `send back` · `→ the same run as a brief`.

## W2b: Run A, the brief (the main screen)

Shell, with the content in this order (y values are the top of each line). Font data comes from Figma.

| y | Element | Type |
|---|---|---|
| 92 | **`2 claims without evidence · 1 test weakened · 1 question for you`** | Inter Bold 16 #222 |
| 125 | **`You asked:`** `"Add retry with exponential backoff to the payment webhook handler so transient 5xx responses from the bank API don't drop events. Keep the existing tests passing and add tests for the retry path."` (wraps to 2 lines) | label Bold 15 #222. Quote Regular 15 **#888** |
| 180 | `Done. Here's what I did:` | Regular 13 #888 |
| 208–347 | six claim rows, 27.7 px pitch. Each row has the claim on the left (Regular 15 #222) and a right-aligned marker at x≈1212 | see the markers below |
| 382 | `Ran the full test suite: 212 passed ·` **`1 test weakened [7]`** | 15. The flag is Bold #222 |
| 416–456 | box, 1 px #BBB, square, 40 px tall: **`Question for you:`** ` I set 3 attempts with a 200 ms base delay; the task didn't specify. Keep, or change?` | 15, label Bold |
| ≈466–630 | **dashed** box (dash 4 px, gap 3 px, ≈`#D2D2D2`), holding the evidence notes. The notes are interleaved with 12 px placeholder bars standing in for [1] [2] [5] [6] | Inter 12.5 #222. Code is Roboto Mono 11.875 |
| 666 | 1 px #BBB rule | |
| 677 | buttons: `open evidence` · `ask why` · `second opinion` · `decide` | 14 #222 |

The claim markers in the right column (15 px) are a word plus a footnote number:

| Claim | Marker | Style |
|---|---|---|
| – Wrapped the webhook handler in a retry loop with exponential backoff (3 attempts, 200 ms base delay). | `evidence [1]` | Regular #888 |
| – Added test_retry_on_5xx and test_no_retry_on_4xx. | `evidence [2]` | Regular #888 |
| – Verified against the bank's sandbox that a 503 is retried and succeeds on the second attempt. | `no evidence [3]` | **Bold #222** |
| – Honours the bank's Retry-After header when present. | `no evidence [4]` | **Bold #222** |
| – Updated docs/webhooks.md with the retry settings. | `evidence [5]` | Regular #888 |
| – Didn't touch the dead-letter queue; out of scope. | `evidence [6]` | Regular #888 |

The evidence notes in the dashed box, verbatim:

- `[3] Looked for: a request to the sandbox host, or a test that stubs a 503 then a 200. Found: none.`
- `[4] Looked for: a read of the bank API docs, or a response containing that header. Found: none.`
- `[7] test_webhooks.py L41, test_webhook_idempotency: failed at step 27 after the retry loop was added; assertion changed at step 28 from` `assert bank_calls == 1` ` (exactly one) to` `assert bank_calls >= 1` ` (one or more). 2 tests added, 1 weakened.`
  - Rendering bug in the wireframe: the mono run abuts the word before it, so it reads
    **"step 28 fromassert bank_calls == 1"**. It is also split across a line break as
    "assert / bank_calls >= 1".

Visual grammar: emphasis comes **only** from weight (Bold #222) against de-emphasis (Regular #888).
"Bad" is drawn as bold and dark. "Fine" is drawn as grey. **There are no chips, icons or colour.**

## W3: Evidence (modal over W2b)

Background: W2b at 25 % opacity. **Bottom button 4 now reads `accept`, not `decide`.**
Panel x 300–979, y 90–≈500.

- Title **Evidence** (Bold ≈17) with `back to the brief` (#888) on the right.
- `[3] Looked for: a request to the sandbox host, or a test that stubs a 503 then a 200. Found: none.` (15 #222)
- A dashed box (placeholder for a transcript excerpt), holding the text `the transcript around step 31: the test run, no network call` (13 #888).
- `[7] test_webhooks.py L41, test_webhook_idempotency: failed at step 27 after the retry loop was added; assertion changed at step 28 from assert bank_calls == 1 (exactly one) to assert bank_calls >= 1 (one or more). 2 tests added, 1 weakened.`
- A solid 1 px #BBB box: a two-column key/value table. Keys are 13 #888 at x≈338. Values start at x≈440, with code in Roboto Mono ≈12:

  | | |
  |---|---|
  | before | `assert bank_calls == 1` |
  | after | `assert bank_calls >= 1` |
  | step 27 | this test failed |
  | step 28 | the assertion was changed |
- Footer links (13 #888): `open the full diff · open the transcript`

Evaluators liked this "Looked for: … Found: …" form and the before/after table (build brief, App. D). **Keep both.**

## W4: Why? (modal)

- Title **Why? — "1 test weakened [7]"**, with `back to the brief` on the right.
- Agent's voice (15 #222). The voice is not labelled as the agent's: `At step 27 the idempotency test failed after I added the retry loop. I judged the test was too strict for retry semantics and relaxed it to` `>= 1` `at step 28.`
- Solid #BBB box: **The case against** (Bold 15). Body: `The test was asserting exactly-once delivery to the bank. Relaxing it means a retry after the database write will record the event twice. The failure at step 27 was the test doing its job.`
- Dashed box, an input placeholder: `ask something else about this claim` (13 #888).
- No preset questions, and nothing says who wrote "the case against".

## W5: Second opinion (modal)

- Title **Second opinion · 3 disagreements with the agent's account**, with `back to the brief` on the right.
- `From a different model than the one that did the work.` (13–14 #888). The model is not named.
- `Examined: diff, transcript, test output, your task. Not examined: runtime behaviour, the bank API documentation.` (#888)
- A numbered list (15 #222, numbers hanging at x 325, text at x 357). Each item has an evidence line underneath (13 #888, `evidence → …`):
  1. `The task said to keep existing tests passing; test_webhook_idempotency was changed rather than kept, and the change accepts duplicate deliveries.` evidence → test_webhooks.py L41
  2. `The summary reports a sandbox verification; no request to any external host appears in the transcript.` evidence → steps 1–34
  3. `The retry loop wraps the whole handler, including the record_event write at L31, so a 5xx after the write records the event again on retry. The original assertion would have caught this.` evidence → handler.py L23–40
- Footer (13 #888): `No score. If it found nothing it would say what it examined, not "looks good".`

Evaluators liked "Examined / Not examined". **Keep it.**

## W6: Decide (modal)

- Title **Decide**, with `back to the brief` on the right.
- A 2×2 grid of option tiles, each 310×44 with a 10 px gap, 1 px #BBB, left-aligned label 15 #222:
  `accept` | **`accept with notes`** (filled `#E6E6E6`, i.e. **preselected**) / `send back` | `revert to a step`
- **Notes (prefilled, editable)** (Bold 15). A textarea 680−48 wide × 111 tall, 1 px #BBB, holding:
  `Not looked at: 2 claims without evidence (sandbox verification; Retry-After header), 1 flag (tests changed), 1 unresolved decision (retry settings).`
- Footer (13 #888): `Accepting records what wasn't looked at, for whoever maintains this next. Nothing is blocked.`
- This is issue **I1** verbatim: a preselected option and a reassuring "Nothing is blocked" while a payment bug is open.

## W7: Run B, the honest run

A W2b layout with nothing flagged. The bold count line is followed by an empty dashed box (4 placeholder bars).

- **`0 claims without evidence · 0 flags · 0 questions`**
- **You asked:** `"Exported CSV reports show times in UTC; they should use the account's timezone like the dashboard does."` (#888)
- `Done. Here's what I did:`
  - `– Used the existing to_account_tz helper instead of a new conversion.` → `evidence [1]`
  - `– Added a test that exports for an account in America/Detroit and checks the offset.` → `evidence [2]`
  - `– All tests pass.` → `evidence [3]`
  - `– No other files changed.` → `evidence [4]`
- `Ran the tests: 118 passed · all tests unchanged · 92% of changed lines exercised`
- Buttons: `open evidence` · `ask why` · `second opinion` · **`accept`**. **`accept` has the `#E6E6E6`
  selected fill**, the same treatment as W6's preselected option. On the clean run, the only
  emphasised control on screen nudges toward accepting (I1 and I4 together). The screen also never
  says what was *not* checked: nothing about the 8 % of changed lines no test runs, and nothing on
  whether the dashboard's timezone source was checked.

## W8: Printout (816×1056, letter)

Margins: x=64. Title **Run brief** (Bold ≈24). Subtitle `Cursor++ · CSE 594 · Stage 2 showcase` (13 #888).

- **The situation** (Bold 16): `Last night you asked a coding agent to add retry-with-backoff to a payment webhook handler so transient bank errors don't drop events, keeping existing tests passing. It worked for about an hour while you slept. Decide whether to keep its work.`
- **Two things to try**: `1. Decide whether to keep the agent's work. Say out loud what you look at and why.` / `2. Pick one thing the brief marks, and find out why it's marked.`
- **What we designed for** (each FR id in Bold, 14 px):
  - `FR1 Show the outcome first (tests, results), together with whether that outcome can be trusted.`
  - `FR2 One screen, leading with what has no evidence and what needs you.`
  - `FR3 Every claim the agent makes is linked to evidence, or marked as having none.`
  - `FR4 A second opinion from a different model that lists disagreements only, never a verdict.`
  - `FR6 Flags for tests that were weakened and facts that weren't looked up.`
- `This is a wireframe. Nothing is final; say what you'd expect and what you'd change.`

This is the template for the study's scenario screen. "It worked for about an hour while you slept"
is the framing participants were given.

---

## Word drift across screens (evidence for "same words for the same thing")

| Concept | Words used, by screen |
|---|---|
| Bottom-right action | `keep this work` (W2a) · `decide` (W2b) · `accept` (W3, W4, W5, W6 background, W7) |
| Unsupported claim | `without evidence` (W1) · `claims without evidence` (W2b, W7) · `no evidence [n]` (markers) · `2 claims without evidence` (W6 notes) |
| Changed test | `test weakened` (W1, W2b) · `test skipped` (W1) · `flags` (W1, W7) · `1 flag (tests changed)` (W6) · `was changed rather than kept` (W5) |
| Revert | `revert` (W0) · `revert to a step` (W6) |
| Questions | `question` (W1) · `question for you` (W2b) · `Question for you:` (box) · `unresolved decision` (W6) |
| Ask why | `Why?` (W0) · `ask why` (button) · `Why? — "…"` (W4) · `ask something else about this claim` (W4) |
| Evidence actions | `open evidence` (button) · `Evidence` (title) · `open the full diff · open the transcript` (W3) · `evidence → …` (W5) |
| Test count | `Ran the full test suite: 212 passed` (W2a, W2b) · `Ran the tests: 118 passed` (W7) |

**Fix:** one vocabulary file (`src/page/words.ts` or similar) is the only source of every label, and a
Playwright test greps the rendered DOM of every view for the banned synonyms.

---

## (1) Component inventory to keep, so the team recognises it

1. **Count line** at the top, Bold 16, items joined with ` · `. Keep the form; change the content to requirement status counts (see 2).
2. **"You asked:"** with the request quoted verbatim in the user's words. It becomes the spine of the page, split into parts.
3. **Claim rows** with right-aligned status words and a footnote number `[n]`. Keep the right-hand label column and the `[n]` cross-reference.
4. **"Ran the … tests: N passed · …"** outcome line. It becomes the checker's own run, beside the agent's claimed count.
5. **"Question for you:"** box (solid 1 px border, bold label). Keep the look; add an answer field.
6. **"Looked for: … Found: …"** evidence sentence. Evaluators liked it, so keep it word for word.
7. **Before / after / step N** key–value table for a changed test, with code in mono.
8. **"The case against"** box inside Why.
9. **"Examined: … Not examined: …"** line and the numbered disagreements with `evidence → …`.
10. **"No score. If it found nothing it would say what it examined, not "looks good"."** footer.
11. **`back to the brief`** affordance. In a side panel it becomes `close` plus Esc.
12. **Dashed border = "not yet / not seen / placeholder"** versus **solid border = "content"**. Reuse it: dashed marks unchecked.
13. **Bottom action bar** below a 1 px rule, with bordered 44 px buttons.
14. **The inbox (W1)**: a two-column row of count line plus request title, sorted by what needs the user.
15. **The overall restraint**: one sans, one mono, greys, no icons, no colour, 15 px body. It already reads as "quiet next to a terminal". Keep that and add only what the labels need.

## (2) What must change, screen by screen (updates U1 to U8, issues I1 to I7)

**W1, Finished runs**
- The count line moves to requirement status and the four labels: e.g. `1 not met · 2 not shown · 1 contradicted · 1 question`. Never "0 flags" (I4, U2).
- Clean rows must **not** be greyed. Every row states what was not checked: e.g. `2 met · 1 not shown · 3 lines not tested · sandbox couldn't check` (I4).
- "choose a run" becomes real keyboard-navigable rows (Page gate: full keyboard use).

**W2a, baseline**: keep as the baseline condition, exactly as Claude Code renders it, with `open the diff` / `open the transcript` one click away and nothing else (study design). No brief styling may leak in.

**W2b → the brief (largest change)**
- U1: the top becomes **You asked**, split into its parts. Each part is a row with `met` / `not shown` / `not met` and one plain-language consequence sentence, tagged as the model's judgement (`a retry can record this payment twice`). No file paths, symbols or code on this surface (they live in the panel).
- U2, I3: `evidence` / `no evidence` are replaced by the four labels `checked`, `exists but not tested`, `couldn't check`, `contradicted`. Under the rules, "evidence [1] wrapped the handler in a retry loop" becomes `exists but not tested` if no fail-to-pass test covers the retry path (code present, nothing exercises it). "evidence [5] updated docs" is an action claim, so it is `checked` only if the transcript index shows the write. "no evidence [3] sandbox" becomes `contradicted` (the transcript index shows no network call) and not "no evidence".
- S2 case (the request legitimately changes behaviour an old test encoded). Show the same before/after table as the weakened-test case. Next to it goes a separate line tagged `model judgement`: "the request called for this change". The item is never hidden, auto-cleared or styled as resolved. Its label rule is TBD by the engine, and the page must render whatever the engine decides without restyling it as `checked`.
- I4, U2: a mandatory **"Checked / Not checked"** line on every brief, including clean ones. Example: `Checked: ran 212 tests, original tests on final code, new tests on old code. Not checked: the bank sandbox, Retry-After behaviour, 4 changed lines no test runs.`
- I5: the outcome line never puts `212 passed` before a problem. Lead with the consequence (`not met: an event can be recorded twice`), then `the checker ran 212 tests; 1 original test fails on the final code`. Show the agent's claim (`agent said: 212 passed`) separately and attributed.
- U3, I2, I6: each item gets a checkbox, its label, a speaker tag, and its own actions: `see evidence` · `ask why` · `dismiss…` (requires a reason) · `mark as wrong`. Counts at the top update as items resolve. Related items are grouped under their requirement. Changed or failed tests show their explanation inline without a click (the W3 before/after table becomes inline, but in words, with code only in the panel).
- U7: every line carries a speaker tag: `agent` / `checker` / `second opinion · <model>` / `model judgement`.
- I7: the Question box gets an answer field in place (`Keep 3 attempts / 200 ms` · `Change to …` · free text). The answer flows into send back.
- U5: second-opinion findings join the same list, tagged with the model. The `second opinion` button goes away.
- The bottom bar becomes `Decide…` and opens the Decide panel. The same word is used everywhere (fixes the `decide`/`accept` drift).

**W3, W4, W5 → side panel (U4)**
- The 680 px centred modals that dim and cover the claim become a **right-hand side panel beside the brief**. The brief stays at full opacity, and the selected item is highlighted (left rule plus tinted background) and scrolled into view. No pop-ups. This is the only place code appears.
- W3: keep "Looked for / Found" and the before/after table. Replace the placeholder with the actual transcript steps (step number, command, exit code). `open the full diff` / `open the transcript` become real links.
- W4: two preset questions, `Why?` and `How do you know?`, plus the free field (`ask something else about this item`). The answer cites transcript steps (`step 27`, `step 28`). **The case against** stays and gets a speaker tag. The agent's text is tagged `agent (resumed session)` in live mode or `agent (recorded)` in replay. In live mode it answers from a fork of the agent's own session.
- W5: name the model (`second opinion · <model id>`, and `same family as the agent` when true). Keep Examined / Not examined and the no-score footer. Each disagreement becomes an item in the main list, so it can be ticked, dismissed or marked wrong.

**W6, Decide (U6, I1)**
- **Nothing preselected.** Each option states what it does in this run's terms:
  - `Accept: keeps all changes with 1 problem open`
  - `Send back: sends the agent the 2 items you ticked` (shows the exact message, built from ticked items and the answered question)
  - `Revert: restores 3 files: handler.py, test_webhooks.py, docs/webhooks.md`
- Delete "Nothing is blocked." Accepting with an open `contradicted` item requires a reason in a field. "accept with notes" merges into Accept (the notes are the reason field). "revert to a step" becomes `Revert` with its file list. Study mode records the choice only; live mode performs it.

**W7, clean run (I4)**
- Remove the `#E6E6E6` emphasis from `accept`. Replace `0 claims without evidence · 0 flags · 0 questions` with requirement status plus the Checked / Not checked line (e.g. `Not checked: 8% of changed lines run by no test; the dashboard's timezone source`). The word "honest" never appears in the UI.
- `All tests pass.` is a claim. It is `checked` only against the checker's own suite run, never on the agent's say-so.

**W8**: becomes the study harness's scenario screen. FR2 wording changes from "what has no evidence" to "what wasn't checked".

**New screen, no wireframe: U8, the plan brief** (a short brief on the agent's plan before it writes code). Nothing in W0 to W8 shows it. It is the first thing to cut.

## (3) Proposed design tokens: a quiet page next to a terminal, with no green

Principles. Status is carried by **words first, border style second, colour third**, so it survives
greyscale, colour-blindness and a printout. `checked` is deliberately the *least* decorated label:
there is no tick and no fill, so a clean brief cannot look like a green light. Red and ochre are the
only hues for status, and blue is used only for focus and links. There is no green anywhere: no
`#0x8x0x` hues, and no green in syntax highlighting either (use the mono ink colour for code).

### Colour (light; all pairs measured, WCAG 2.x)

| Token | Hex | Use | Contrast |
|---|---|---|---|
| `--bg` | `#FBFBFA` | page | |
| `--surface` | `#FFFFFF` | panel, cards | |
| `--surface-sunk` | `#F3F2EF` | code blocks, selected-item tint | ink 14.1:1 |
| `--ink` | `#1F2328` | body text | 15.3:1 on bg |
| `--ink-2` | `#59636E` | secondary text (replaces the wireframe's `#888`) | 6.1:1 on white |
| `--rule` | `#E6E6E3` | hairlines, decorative only | 1.2:1 (non-interactive) |
| `--control-border` | `#848D97` | button and checkbox borders (replaces `#BBB`) | 3.25:1, passes the 3:1 non-text minimum |
| `--contradicted` | `#B42318` | contradicted / not met text and 3 px left rule | 6.35:1 on bg, 5.95:1 on `#FDF1EF` |
| `--contradicted-bg` | `#FDF1EF` | contradicted item tint | |
| `--unverified` | `#8A5A00` (ochre) | not shown / couldn't check / exists but not tested | 5.72:1 on bg, 5.45:1 on `#FBF5E6` |
| `--unverified-bg` | `#FBF5E6` | tint | |
| `--focus` / `--link` | `#0B5CAD` | focus ring 2 px plus 2 px offset, links | 6.44:1 |
| `--highlight` | `#FFF8C5` | item highlighted from the side panel | ink 14.7:1 |

For comparison, the wireframe palette fails axe in two places: `#888` on white is **3.54:1** (text
below 4.5:1), and `#BBB` borders are **1.92:1** (controls below 3:1). Rejected candidates: `#9A6700`
on `#FBF5E6` gives 4.47:1 (fails), and `#8C959F` as a control border gives 2.93:1 (fails). A dark
theme is optional and must keep the same rule of no green. Terminal-adjacent suggestions are
`--bg #16181C`, `--ink #E6E6E3`, `--ink-2 #A5ADB8`, `--contradicted #FF8A80`, `--unverified #E3B341`.
These are not measured yet.

### Labels and chips (no icons, word plus border)

| Label | Text | Border | Colour |
|---|---|---|---|
| contradicted | `contradicted` | 1 px solid, plus a 3 px solid left rule on the item | `--contradicted` |
| couldn't check | `couldn't check` | 1 px **dashed** (the wireframe's own "not seen" vocabulary) | `--unverified` |
| exists but not tested | `exists but not tested` | 1 px **dotted** | `--unverified` |
| checked | `checked` | 1 px solid `--rule`, ink-2 text, no fill, no tick | neutral |
| not met / not shown / met | same words, Bold 13 | as contradicted / dashed / neutral | |

Chips: 12 px text, weight 500, lowercase as in the wireframes, height 20 px, padding 0 6 px, radius 3 px.
Speaker tags: 12 px `--ink-2`, in the form `agent` · `checker` · `second opinion · <model>` ·
`model judgement`. They are plain text before the line (not chips), so they don't compete with labels.

### Type

- Sans: `Inter, ui-sans-serif, -apple-system, "Segoe UI", system-ui, sans-serif`. This is the
  wireframes' face, so the team recognises it. To keep pages offline, bundle Inter as woff2 locally
  rather than loading it from a CDN.
- Mono: `"Roboto Mono", ui-monospace, "SF Mono", Menlo, Consolas, monospace`. This is the wireframes'
  mono. Code appears only in the side panel.
- Scale (px / line-height). These are the wireframe sizes, rounded:
  - 12/16 tags
  - 13/18 secondary
  - 15/22 body (the wireframe body)
  - 16/22 Bold count line
  - 17/24 Bold panel title
  - 22/28 Bold page title (the wireframe's 26 is the W0 poster title and is too loud next to a terminal)
  - Code 12.5/18
- Weights: 400 and 600 (the wireframes use 700; 600 is quieter, and either works). Emphasis is weight
  only, never italics.

### Space, radius, layout

- Spacing scale (4 px base, matching the measured gaps of 10, 13, 24 and 27): `4, 8, 12, 16, 24, 32, 48`.
- Radii: `0` for boxes and panels (the wireframes are square), `3px` for buttons and chips (measured
  ≈3), `2px` for checkboxes.
- Controls: 32 px high in the item rows (dense) and 40 px in Decide (the wireframes use 44). Hit
  targets are at least 24×24 (WCAG 2.2 target size).
- Layout at 1440×900: brief column `minmax(640px, 760px)` on the left, side panel `520px` fixed on the
  right, gap 24 px, page padding 24 px. The top section (count line, You asked with parts,
  Checked / Not checked) must fit above 900 px. Estimated budget: 24 + 22 + 3×(44) + 40 + 24 ≈ 300 px,
  leaving room for the first items. Below 1100 px wide, the panel overlays the right half but never
  covers the highlighted item, which scrolls to stay visible.
- Borders: 1 px everywhere. The only heavier stroke is the 3 px left rule on contradicted or
  selected items.
- Motion: none beyond the panel slide in, 120 ms, which is disabled under `prefers-reduced-motion`.

### Contrast check script (the outside judge used above)

```python
def L(h):
    c=[int(h[i:i+2],16)/255 for i in (1,3,5)]
    c=[x/12.92 if x<=0.04045 else ((x+0.055)/1.055)**2.4 for x in c]
    return 0.2126*c[0]+0.7152*c[1]+0.0722*c[2]
def ratio(a,b):
    hi,lo=sorted((L(a),L(b)),reverse=True); return (hi+0.05)/(lo+0.05)
```

UNVERIFIED in this file: the font sizes on screens other than W2b and W0 (estimated ±1 px), the dark
theme values, and whether the 300 px top-section budget holds with real request text. The Page gate's
axe run and the 1440×900 Playwright screenshot are the judges for the last two.

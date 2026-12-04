# Verdict first: prototype notes

## The idea, in 3 sentences
The page opens with one plain sentence built only from the part statuses ("1 of your 3 parts is met. The other 2 can't count as met until you answer the questions below."). Under it are the one to three things that need you. Each is a card you can settle in place, and each shows its strongest proof inline: the failing assertion, or the loosened test as a two-line word diff. Everything that is fine or merely informational folds into quiet one-line rows with counts. Evidence opens inline under the item, the diff and steps open in one sheet, and one floating bar holds Accept / Send back / Revert.

Files: `index.html` (self-contained, built by `build.py` from `src.html` plus the real `brief.json`, `why.json` and `words.json`; it reads the repo and never writes to it). Use `?run=faulty|clean|seeded` (or the full run id) and `&theme=dark`.

## Measured above the fold (1440x900)
Counted with the audit's `fold()` code from `../shoot.mjs`, with the visibility and exclusion line exactly as in the original. The script is `shoot.mjs` → `shots/stats.json`. "Words before the first problem card" uses the audit's own definition (words in main up to the first problem card's headline; `measure2.mjs`). "Words before the first answer button" is the stricter count (`measure.mjs`).

| Run | Words | Text blocks | Controls | Words before the first problem card (audit's definition) | Words before the first answer button | Needs-you prompts above the fold |
|---|---|---|---|---|---|---|
| faulty (retry-backoff opus r2) | **206** (was 658, 31%) | **52** (was 68) | 23 (was 17) | **35** (was 344) | 80 | **3 rows covering all 7 questions** (was 0) |
| clean (export-boundary haiku r2) | **229** (was 713) | **26** (was 69) | 21 (was 16) | n/a | n/a | none to answer |
| seeded (limit-reject sonnet r1) | 273 (was 652) | 50 (was 68) | 22 | 31 | 89 | 2/2 |
| faulty at 390x844 | 167 | 39 | 16 | | | the verdict and the first card with its answer buttons are visible |

What was missed, stated plainly:
- The audit's clean-run target was at most 15 blocks and 8 controls. This prototype reaches 26 and 21. The four part rows, six fold rows and the header's prototype run switcher account for most of that.
- Counted to the first answer button, the faulty run reads 80 words before the first action, against the audit target of at most 60. Under the audit's own definition (up to the first problem card) it is 35.
- Controls went up on the faulty run (17 → 23), because every row is now a real button instead of plain text.
- The whole clean page fits in one 900 px screen (page height 900).

Other checks:
- axe-core (wcag2a/aa) reports 0 violations on all three runs, in light and dark, with a card and a fold opened.
- At 390 wide, `checks.mjs` opens every card, part, fold and item, and both sheet tabs, on all three runs. Page `scrollWidth` stays 390, and every item row shows its label word.
- `checks.mjs` also verifies these flows by keyboard and DOM:
  - Focus stays put after Enter inside the sheet.
  - The "Part n is now met" note is dropped once it stops being true.
  - Undo removes an automatic send-back tick.
- The page logs no console errors during the scripted flows.
- `index.html` contains no `http` src/href and no `fetch`.
- Home paths and session-file paths are scrubbed: `grep` finds 0 matches for the user name and 0 for `-Users-`.

## What was removed, merged or demoted
- **Both count lines, merged** into the verdict sentence. The sentence is generated live from `compute()`. Label counts now appear once each, as fold headers ("12 couldn't check", "3 checked"), with that label's short definition beside them.
- **Part sections and the per-part "why" line, removed.** The request is one checklist (status icon + status word + quoted part), shown once. Opening a part shows its `status_rules` sentence and the items under it.
- **"Also bears on" and the "shown under another part" cross-references, removed.** Cards carry a small "part 1, 2" tag instead.
- **Items [2]–[6], merged into one card:** "5 original tests now fail on the final code, after one change to the shared test setup".
  - The card shows the conftest change as a two-line word diff. The highlight lands on `, bank_max_attempts=1`, and the line is trimmed with "…" so the change is in view.
  - One answer ("Did your request ask for this? (all 5)") sets all 5 judgements. "Answer each" gives a separate answer per test.
  - Grouping is a union-find over shared failing-test, test-change and check ids (P/C/K). On seeded, this gathers I1, I6, I19 and I20 under the loosened assertion `requests == []` → `len(requests) <= 1`.
- **Repeated sentences, gone.**
  - The intent sentence is now inside each item's evidence, not 5 times on the page.
  - "The same change as item 2" is gone.
  - The reproducer sentence is shown once per place.
  - The second model-judgement line appears only when it differs from the consequence.
- **The 5 links on every card, demoted.** They moved into the toolbar of the expanded item: Ask why (recorded why/how), Send back, Mark as useful, Dismiss…, Mark as wrong. A closed row shows only the label icon, the speaker badge, the headline and the label word.
- **`[n]` reference numbers, removed.** The legend disclosure moved to a "?" button in the header (the `?` key also opens it).
- **Side panel, removed.**
  - Evidence opens inline under the item.
  - The diff and steps open in one `<dialog>` sheet with two tabs. The agent's final message is the last entry of the steps timeline.
  - The decide flow lives in the floating bar.
- **"recorded run · nothing is sent"** moved from the top bar to the side of the confirm button.
- **Agent's question, moved up.** It was at y≈4900 and is now the third card: the three decisions as one line each, "Read the whole question" for the full text, then Keep / Change to….

## Where each constraint item lives now
| Constraint | Where |
|---|---|
| 4 labels, 3 statuses keep their words | Statuses: checklist rows (icon + word) and legend. Labels: card tag ("contradicted · part 1"), the word at the right end of each row, fold headers, legend. Icons differ in shape, never only colour: ◆✕ contradicted, ✓ checked, ◐ exists but not tested, dashed ring couldn't check; ✓ ring met, dashed ring not shown, filled ✕ not met. |
| Nothing unchecked removed | "4 things not checked" sits in the sources line above the fold and opens the "Not checked" fold, which also shows a one-line summary in place. Items that couldn't be checked: the "12 couldn't check" fold, each item with its full evidence and actions. |
| Who is speaking | A badge with glyph + word: checker / agent / second opinion / model judgement. Model names appear in the badge tooltip. The second opinion's row gives model, family and the fallback note (seeded: "same family as the agent (other model unavailable)" plus the codex 429 note). |
| See evidence | Click any row or "Evidence" on a card; it opens inline. Hunks include "Open in Changes ↗"; steps include "Open in Steps ↗". |
| Ask why | Item toolbar "Ask why: Why? / How do you know?", with the recorded answer inline. Cited steps are chips that open Steps at that step. "The case against · model judgement" is shown too. |
| Dismiss with reason / mark wrong / mark useful | Item toolbar. Dismissing needs a reason. Marking wrong needs a reason when the item is contradicted. Both give a resolved line with Undo, and the label becomes "dismissed · was: contradicted". |
| Answer a judgement | Segmented buttons on the cards. Status is recomputed by a straight port of `labels.ts compute()`. The verdict and checklist update. The answered card collapses to one line that says what changed ("Part 1 is now met."; dropped if a later action makes it untrue), and the part row flashes once. Undo also removes the automatic send-back tick. |
| Choose items for send back | "Send back" toggles on cards and rows. "It matters" / "It did not" add the item automatically. The composer shows chips you can remove. |
| Accept / send back / revert | Floating bar. The primary button is Send back while anything is open and Accept when everything is met. Each option opens inline above the bar. Accept needs a reason of at least 12 characters while any part is not met or not shown. Revert lists its files. The result shows what would be sent, plus a Change button. The result is stubbed (recorded run). |
| Open diff | Sources line "6 files changed +419 −5", one click. |
| Open transcript | Sources line "25 steps". |
| Agent's final message | Sources line; the last entry of the steps timeline. |
| Legend | "?" in the header or the `?` key; label definitions also sit beside the fold headers. |
| Needs you visible at 1440x900 | All 3 rows (7 questions) on faulty, all 2 on seeded. |
| 390 / dark / keyboard | See the shots. At 390 the label word moves to a second line under each row's headline. Everything is a native button or dialog. Focus moves to Undo when an answered card collapses, and stays on the same control inside the sheet. Esc closes the sheet, the decide panel and the reason forms. |

## Diff and steps
- **Diff:**
  - A file list with status letter, muted directory, bold file name, +/−, and a 5-block bar.
  - Collapsible per-file headers. The 271-line new test file starts collapsed.
  - Old and new line numbers in two gutters, plus a separate +/− gutter with a 2px bar.
  - A slim hunk row ("Lines 119–130 · class BankClient:").
  - Word-level highlights on paired −/+ lines (token LCS). Example: README "on every attempt".
  - Light Python syntax colour from one regex tokenizer that also feeds the word diff.
  - Unchanged runs of more than 8 lines fold. Gaps between hunks read "⋯ 21 unchanged lines (not in the recorded diff)", because the brief has no source to expand.
  - In the sheet: no wrap, with horizontal scroll and a "Wrap lines" toggle. Inline evidence wraps with a hanging indent that keeps the Python indentation.
- **Steps:** Claude Code bullets.
  - Each step reads `Bash cmd` / `Read`, `Update`, `Write`, `Fetch`, with a ⎿ result line: "177 passed", "5 failed, 172 passed" in red, "exit 1" in red, "timed out".
  - "Read 8 files" groups consecutive reads.
  - Long commands open with "full command".
  - The agent's prose sits between steps.
  - The final message comes last.

## Stubbed or not built (flagged)
- **Decide is stubbed:** it shows the recorded-run result and posts nothing, as the brief asked.
- **Ask why** offers only the recorded why/how answers. Free-text asking (live mode only today) is not built.
- **Not built:**
  - The "Finished runs" back link (it goes nowhere).
  - The run list.
  - The "Still checking…" partial-brief state (all three runs are complete).
  - localStorage persistence and study-mode event logging.
  - j/k keyboard navigation.
- **Lines between hunks cannot be expanded,** because the data has no file contents.

## Open questions
1. **Green in the diff.** ARCHITECTURE §8/§9.15 says "no green". I kept status marks ink, amber and red (met is an ink ✓, never green). Added diff lines use a green tint, like every editor. Is the diff exempt?
2. **New and changed words.** These need to go into `runbrief/words.json`:
   - verdict sentences
   - Needs you / Everything else
   - the intent card title
   - "Did your request ask for this?", which replaces the heading "Whether your request asked for this" (the buttons keep their words)
   - Answer each / Evidence / N related / part n
   - "Part n is now met."
   - What the checker ran
   - file and step counts
   - Changes / Steps
   - Wrap lines
   - Open in Changes / Steps
   - Send back / In send back
   - legend speaker lines
3. **Answering all 5 at once.** One click answers 5 judgements. It is honest (each item still gets its own judgement, and "Answer each" stays one click away), but is that acceptable for the study?
4. **The intent group's tag.** It reads "couldn't check" (the frozen label) even though the card says the tests now fail. That is the label rule, but readers may stumble on it. The legend covers it, so the open question is whether the tooltip is enough.

## What changes in web/src to build it
- **`Brief.tsx`:**
  - Replace `CountLines`, the top section and the per-part `Section`s with `Verdict`, `NeedsYou` (cards; grouping by shared P/C/K ids), `Checklist` and `Folds`.
  - `ItemRow` becomes a collapsible row whose body is the old evidence view plus the toolbar.
  - `labels.ts` and `types.ts` stay as they are.
- **`Panel.tsx`:**
  - Delete the side panel.
  - Move `EvidenceBlock` to `Evidence.tsx` and render it inline.
  - Turn `DecideView` into `DecideBar` (same state and words).
  - Diff and transcript move into a `<dialog>` `Sources` sheet.
- **`viewers.tsx`:** rewrite `DiffView`, `Hunk` and `TranscriptView`. The new parts are line numbers, word diff, folding, the file list, tool bullets and grouped reads. Also add a `MiniDiff` for test changes. These are about 250 lines with no new dependency.
- **`styles.css`:** rewrite around the tokens in `src.html`.
- **`words.json`:** add the strings listed above.
- **e2e:** update the selectors, and adopt `shoot.mjs`, `measure.mjs` and `axe.mjs` as regression checks.

## Unprompted (per standing instruction)
- **What a top practitioner would add:**
  - A 5-second test with 5 developers on the faulty and clean runs: "can you ship this? what do you need to do?". Time it and count errors.
  - The study's reliance metric run on this design as a proxy pilot.
- **Rawest material:** the brief.json files and the audit's fold counts, not the screenshots. All numbers above come from the same counting code.
- **Outside judges used:**
  - axe-core (0 violations).
  - The audit's own `fold()` counter.
  - Scripted Playwright flows asserting that the statuses change exactly as `labels.ts` rules say:
    - Retry: the 5 intent items answered "asked" plus I21 "does not matter" → R1 met. R2 stays "not shown" through `no_checked_item`, and the verdict says so.
    - I21 "matters" → R1 not met.
- **Not yet done:** a judge from a different model family (codex) reading the three screenshots cold.

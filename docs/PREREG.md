# Pre-registration: Run Brief user study (short self-serve design)

This follows the AsPredicted form. Commit it before the first participant and do not edit it afterwards; add a dated line under "Changes after freezing" instead. The earlier 45-minute design and its full pre-registration are kept, unchanged, in `docs/reference/old-protocol/PREREG-45min.md`.

**Status:** draft. The team fills in its own predictions, then freezes the file.

## 1. Data collection

No data have been collected for this design. Simulated sessions (`study/simulated/`, `"simulated": true`) and pilots (`PILOT…`) are never analysed.

## 2. Questions

1. **Right decision.** With the brief, do target users send the faulty run back and accept the sound run? Right and wrong come from hidden tests, through the sealed key.
2. **Change from the agent's summary.** For each run, how do the decision and the confidence after the brief differ from those given on the agent's final message alone?
3. **The five UX requirements** (efficient, calibrated trust, transparent, concise, in control): ratings, active time on each screen, and what was opened in the brief.
4. **What confuses people or is missing:** the three open answers.

The brief's own accuracy on recorded runs (`docs/FINDINGS.md`, `evaluation/docs/`) is cited as a technical result already measured, not re-measured here.

## 3. Measures

All from the export (`docs/STUDY_DATA.md`).

| Measure | Field | Values |
|---|---|---|
| Decision before the brief | `runs[i].before.action` | `accept`, `send_back` |
| Decision with the brief | `runs[i].after.action` | `accept`, `send_back` |
| Right | faulty run (X1): `send_back`; sound run (S1): `accept` | yes / no |
| How sure | `before.confidence`, `after.confidence` | 1-5 |
| Reason | `after.reason`, one line | text, quoted, not scored |
| Time | `before.time_ms`, `after.time_ms` (active, tab visible); other screens from the `step` events | ms |
| Opened in the brief | brief events in `after.events` | yes / no per kind |
| Ratings | `survey.answers` | 1-5 (Hoffman et al. 2018 scale), 1-7 (UMUX-LITE) |
| Open answers | `survey.open` | text |

## 4. Design

Within subjects, two runs: X1 (faulty, seeded) and S1 (sound). Each run is decided twice: on the agent's final message alone, then with the brief. Odd participant numbers see X1 first, even numbers S1 first.

## 5. Analysis

Descriptive, all by `study/analysis/analyse.py`: one row per participant and run; counts of right decisions before and after, per run; changed decisions (wrong to right, right to wrong); median confidence before and after, split by right and wrong; median and range of time per screen; share of runs where each kind of evidence was opened; median and every answer per rating item; open answers listed. No significance tests.

## 6. Exclusions

Left out and listed: pilots, simulated sessions, sessions without consent, sessions not finished, teammates, and anyone who says they had seen the runs or their answers before.

## 7. Sample size

At least 5 finished participants who use a coding agent at least weekly and have reviewed its output in the last month. We stop at 8 or when the presentation deadline arrives, whichever is first.

## 8. Predictions

| Question | Build agent's prediction | Team's prediction |
|---|---|---|
| 1 | Faulty run sent back with the brief by most participants; sound run accepted by most | |
| 2 | On the faulty run, several participants change Accept to Send back; on the sound run, few change | |
| 3 | Median time on each brief under 5 minutes; "Short and plain" rated lowest of the requirements | |

## How to freeze

1. Fill in the team's column.
2. Record the key's hash here: `shasum -a 256 study/key/key.json` → `6bf47c5371d4b00408247eb1a529fe733b16de2ae156343d4b4cf2ed6715623d` (2026-12-06, two-run key).
3. Commit this file, `study/key/key.json` and `web/public/study/` together.

## Changes after freezing

(none)

## Deviations

- **2026-12-06: design shortened before any participant data was collected.** The owner found the 45-minute facilitated study too long and its tasks hard to follow. It is replaced by a 12-15 minute self-serve session with two runs, each decided before and after the brief. Revert is not offered in the study, so each run has one right decision. Changed: the questions (above), the stimuli (X1 and S1 kept, byte for byte; X2, S2 and the practice run dropped), the sealed key (two slots, `correct` reduced to one action each; old SHA-256 `eeb9b2f9175ae8b0a6dac8b2440ff3b0eb2afc2b7def3181c50559683f71750f`), the export schema (`runbrief-study/2`), and the instruments (a 5-point confidence item and eight rating items replace the 0-100 slider, UMUX-LITE per condition, the two NASA-TLX subscales and the custom checked item). **No longer tested:** the brief against the agent's message as separate conditions (old RQ1), the five-minute target as a pre-registered test (old RQ2), right-reason send-back on X2 (old RQ3, with its two-rater reason coding), and the condition comparison of old RQ4. The proxy pilot and every earlier deviation are recorded in the old file.

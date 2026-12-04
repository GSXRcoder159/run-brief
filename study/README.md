# Study harness: files and how to run a session

You need this folder when you run the study or fill in the report. `make study` serves the harness. The facilitator guide is `docs/STUDY.md`. `analysis/` turns the session exports into the report's tables and figures (`analysis/README.md`). `frozen.sha256` pins the frozen stimuli and the key, and `test_study.py` checks it.

## Running a session

1. Build the page with `npm --prefix web run build`. Serve `web/dist` (`npm --prefix web run preview`, or `runbrief serve`). It works with no internet; nothing is loaded from outside.
2. Open `…/#/study?p=P01`. The ID picks the participant's cell from `counterbalance.csv`. `&cell=3` overrides it, and an ID that is not in the table needs `&cell=`.
3. The participant then goes through: consent (`web/public/study/consent.md`, edit freely), the situation, a practice run in the brief, a look at the agent's-message view, four scored runs with a short questionnaire after each pair, and the debrief with the answers. The export downloads automatically at the end.
4. A reload or a closed tab resumes at the same screen. The run clock does not count the time away, and the reload is logged.
5. `#/study/admin` (facilitator only) lists the sessions stored in this browser, re-exports them, and deletes one after you type its ID. Export every session before clearing the browser.

The export format is in `docs/STUDY_DATA.md`.

**Before a real participant:** while a yellow "Placeholder runs" banner shows, the stimuli are the two fixture runs. Do not run anyone on them. Freeze the real runs first, then write the answers into `web/public/study/debrief.json`, then rebuild. (Done 2026-12-03: real stimuli frozen, see `docs/stimuli.md`.)

## Files

| file | what |
|---|---|
| `make_counterbalance.py` | writes `counterbalance.csv` and `web/public/study/counterbalance.json`. It is deterministic and asserts the balance properties every time it runs. |
| `counterbalance.csv` | participant → cell → the four runs (slot and condition) in order |
| `freeze.py` | `uv run python study/freeze.py evaluation/corpus/runs/<run_id> X1` copies a built run into a slot: `brief.json`, `why.json`, and `diff.json` plus `transcript.json` taken from `evidence.json`. It never reads `score.json`, `evaluation/oracle/` or `evaluation/heldout/`. `stimuli.json` gets an opaque id (`study-xxxxxxxx`), never the run name, and paths under the user's home are scrubbed; the id → run mapping is in `study/key/key.json` (`run`) and `docs/stimuli.md`. `--placeholder` is for fixture runs without `evidence.json`. |
| `test_study.py` | `uv run pytest study/test_study.py`: the balance properties, the files matching the generator, and an audit hook showing freeze opens no answers |
| `simulated/` | eight exports from Playwright's simulated participants (`"simulated": true`), for building the analysis and its tests. Never real data. `web/e2e/study.spec.ts` writes fresh ones to `web/e2e/out/simulated/`; copy them here to refresh the fixture. |
| `../web/e2e/study.spec.ts` | the harness gate (`cd web/e2e && npx playwright test study.spec.ts`, after a build) |

## Counterbalance: what is balanced

A cell is condition order × which faulty run goes with the baseline × which sound run goes with the baseline (8 cells, `sources.md` §4.3). Within-block order (faulty run first or sound run first) is fixed by a rule, not randomised: it is the first pattern in a fixed search that balances run position and faulty-first.

| property | n = 8 (P01–P08) | n = 6 (P01–P06) |
|---|---|---|
| condition order, half baseline first | balanced | balanced |
| each stimulus half the time in each condition | balanced | balanced |
| each stimulus half the time in the first block | balanced | **not balanced** (impossible at 6: `sources.md` §4.3) |
| each stimulus a quarter of the time at run 1, 2, 3, 4 | balanced | **not balanced** |
| faulty run first in half the blocks, per condition and block | balanced | **not balanced** |

Cells 7 and 8 differ on all three factors, so stopping at six still keeps order and stimulus × condition balanced (the schedule `sources.md` recommends). Recruit eight to balance everything; at six, report the position imbalance.

## Known limits

- The slot names X1/X2/S1/S2 appear in the stimulus URLs the page fetches. They never appear in the page text, title or address bar, but a participant who opened the browser's developer tools could see them.
- The page POSTs the export to `api/study/export`, but `runbrief/server.py` has no such endpoint yet. The download is the record of the session.
- Inside the brief, ticks and dismissals are not restored after a reload (in study mode the brief keeps no state of its own). They are in the event log. The decision form is restored.
- `consent.md` is a draft: the team must check it (recording, data retention) against PEERRS and course rules.
- The "This system" substitution in the UMUX-LITE stem should also be recorded in `CONTRIBUTING.md` (sources.md §1.1).

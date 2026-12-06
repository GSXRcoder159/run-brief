# study/

You need this folder when you run the study or fill in the report. How to run it: `docs/STUDY.md`. Export format: `docs/STUDY_DATA.md`.

| Path | What |
|---|---|
| `freeze.py` | copies a corpus run into a study slot (`X1` or `S1`) under `web/public/study/stimuli/`, with an opaque id |
| `key/` | the sealed scoring key: which run is faulty, and the right decision for each. Never shown to participants or read by the engine. |
| `frozen.sha256` | hashes of the frozen stimuli, the debrief and the key; `test_study.py` fails if any changes |
| `simulated/` | six Playwright sessions (`"simulated": true`) so the analysis can be run before real data exists |
| `analysis/` | `analyse.py` turns the exports into the report |
| `old-protocol/` | the 45-minute design's counterbalance table, kept for the record |

Locally: `make study` opens `http://127.0.0.1:8377/#/study?p=PILOT1` in hosted mode; the export lands in `study/data/`. Saved sessions in this browser: `#/study/admin`.

The slot names X1 and S1 appear in the stimulus URLs the page fetches, never in the page text. A participant who opens the browser's developer tools could see them; that is out of scope (`docs/STUDY.md`).

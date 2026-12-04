# evaluation/

How well the checker works. **You do not need this folder to run or change the page.** Everything here still runs.

- `corpus/`: the demo payments service (`service/`, also used by `runbrief demo-reset`), 5 tuning tasks (`tasks/`), and 48 recorded agent runs plus one seeded copy (`runs/`). The 18 held-out runs are the `h*__` ones.
- `oracle/`: hidden tests for the tuning tasks. `heldout/`: 3 sealed held-out tasks with their hidden tests. The engine never reads either; `tests/test_isolation.py` checks that.
- `docs/`: the results and how they were measured: `TUNING.md`, `HELDOUT.md`, `FALSIFICATION.md`, `ORACLE_AUDIT.md`, `PROXY_PILOT.md`, `REVIEW.md`, `GATES.md` (every gate and its last result), `CORPUS.md`, `ORACLE_FORMAT.md`, `MODEL_CARD.md`, `run-log.md`.
- `falsify.py` with `falsify.json` and `falsify.before-fix.json`: the synthetic falsification and its raw results.
- `proxy_pilot.py`, `proxy/`: the model-reader proxy pilot (summaries and hand codes).
- `review-data/`: raw output behind the reviews and gates.

Main commands: `uv run runbrief agree`, `uv run runbrief agree --root heldout`, `uv run runbrief oracle-check <task>`.

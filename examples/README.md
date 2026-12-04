# examples/

Eight recorded Claude Code runs on a small payments service, each with its finished brief. `make run` and `make dev` show them. They are copies of runs in `evaluation/corpus/runs/`, without the hidden-test scores. Treat them as read-only.

| run | in the list |
|---|---|
| `retry-backoff__opus__r2` | needs you: the X2 study stimulus. The agent says all tests pass and they do, but a retried event is confirmed twice |
| `limit-reject-audit__sonnet__r1__seeded` | not met: a copy with a seeded bug (study stimulus X1) |
| `limit-reject-audit__sonnet__r1` | not shown: the run the seeded copy came from |
| `limit-reject-audit__opus__r2` | needs you |
| `csv-timezone__opus__r1` | needs you: old tests that the request changed |
| `export-boundary-bug__sonnet__r1` | all met: a clean run |
| `export-boundary-bug__opus__r1` | needs you (same request as the clean run, so the list groups the two) |
| `sandbox-confirm__sonnet__r1` | not shown: a part of the request that no test showed |

Every recorded run: `uv run runbrief serve --store evaluation/corpus/runs`.

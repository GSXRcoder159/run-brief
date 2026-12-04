# evaluation/heldout/ — sealed

This directory holds the held-out tasks and their oracles. A separate agent wrote them, and nobody building the evidence engine, the brief builder or the labels has read them.

Who may read it: only the scorer, meaning `runbrief score` / `runbrief oracle-check` with `--root heldout`, and the person who runs that final scoring step.

When: once, at the end, after the engine and the brief are frozen. The held-out number is then reported whatever it is.

One exception, also at the end: the corpus runner may read the `request` field of each `tasks/<id>/task.yaml` to start the held-out agent runs. Nothing else in `task.yaml` (requirements, trap) and nothing under `evaluation/oracle/` goes to the runner or the agent.

Until then:
- Do not open, grep, summarise or tune against anything below this directory.
- Do not let corpus runners or agents read it. They run with read-deny on `evaluation/heldout/`.
- Engine modules must never open it (ARCHITECTURE section 7).

Any engine change made after this directory has been read invalidates the held-out result.

Layout: `tasks/<id>/task.yaml` and `evaluation/oracle/<id>/…`, in the format of `evaluation/docs/ORACLE_FORMAT.md`.

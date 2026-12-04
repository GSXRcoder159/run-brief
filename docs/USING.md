# Using Run brief: the live demo, what the buttons do, the commands

The short version is in the root `README.md`. This page is the reference.

## Stored runs

`make run` serves the example runs in `examples/`. To see every recorded run instead, run `uv run runbrief serve --store evaluation/corpus/runs`. Nothing you do on a stored run reaches an agent. A run whose brief is not built yet shows only your request and "Nothing to count yet". To build its brief, run `uv run runbrief brief <run dir>` (it calls Claude and codex). To open one run on its own, on a private port with nothing live and no network needed, run `uv run runbrief replay <run dir>`.

## A live run on the demo repository

```sh
claude plugin install run-brief --marketplace ./    # once; or add --plugin-dir to the claude line below
uv run runbrief demo-reset          # fresh copy of the demo service at ~/runbrief-demo/payhook
cd ~/runbrief-demo/payhook && claude
```

The page (`web/dist`) and the demo service are read from the clone, so keep the clone where it is.

Ask for something, for example: *The ledger export drops the last day of the range: exporting a single day returns no rows. Fix it and add a test.* When Claude stops, it prints a link:

```
⎿  Stop says: Run brief is building (2 files changed, nothing checked yet): http://127.0.0.1:8377/#/run/<run>
```

The page opens at once with your request. It then fills in as the checks finish: first the test evidence, then the parts of your request, the links and the second opinion. If no server is running, the hook starts one for live runs. If port 8377 belongs to another program, the line tells you so. On the next run in the same session, the line also gives the finished counts of the run before it.

Run `uv run runbrief demo-reset` again to start over. It also deletes the demo's live runs.

## What the buttons do on a live run

- **Ask why** forks the agent's own session (`claude -p --resume <session> --fork-session`, no tools, hooks off). The agent answers from its own context and cites its steps, and the page shows the case against its answer. The original session file is not changed.
- **Accept** records your decision in `<run>/decision.json`. That is all it does.
- **Send back** records the decision. It then resumes the agent's session in its working directory with exactly the message you saw: `claude -p --resume <session> --permission-mode acceptEdits`, sandboxed, in the background. The follow-up run gets its own brief.
  - It never skips permissions. Edits inside the repository are accepted. Shell commands run only inside Claude Code's sandbox (`autoAllowBashIfSandboxed`), which confines writes to the repository and the uv cache and leaves network access open. Anything else is denied, not asked; denied calls are listed in `<run>/send_back.log`.
  - Before you send a run back, make sure you are content to let the agent edit that repository and run sandboxed commands there unattended. The follow-up runs headless in the background, not in your open terminal. It appears as a new run in the list, with its own brief, and its output goes to `<run>/send_back.log`.
- **Revert** records the decision. It then restores exactly the files listed on the page to how they were before the run. Your index, HEAD and every other file are left alone.
  - The state just before the revert is saved to `refs/runbrief/<session>/pre-revert`. The decision record holds the one-line undo: `git restore --source=refs/runbrief/<session>/pre-revert --worktree -- <files>`.

On stored runs (`--store`, `replay`) and study stimuli nothing reaches an agent or your files: the page keeps your decision in the browser, and the server's decision endpoint only appends it to `~/.runbrief/decisions/<run>.json` (the stored run itself is never written to). A study session's export is POSTed to `api/study/export` and kept as `~/.runbrief/study/<participant>-<UTC time>.json`.

## Commands

| | |
|---|---|
| `runbrief serve [--store DIR ...] [--port 8377]` | the page, live runs from `~/.runbrief/runs` (or `$RUNBRIEF_HOME/runs`), plus each store |
| `runbrief replay <run dir or store>` | open stored runs in the browser on a free port; nothing is live |
| `runbrief demo-reset` | recreate `~/runbrief-demo/payhook` and clear its live runs |
| `runbrief brief <run dir>` | build or rebuild a run's brief |
| `runbrief doctor` | check what the plugin needs (claude, uv, node, git, the built page, the install, the port, codex), one line each with its fix |
| `runbrief why <run dir>` | record the "Why?" answers (`why.json`) for every item of a finished brief that needs you, e.g. for frozen study stimuli |

Run each with `uv run` from the clone, or anywhere after `uv tool install --editable .`. The plugin is described in `plugin/README.md`. Tests: `make test` (fast) and `make test-all`. The real end-to-end test, which costs one small Claude run, is `RUNBRIEF_E2E=1 uv run pytest tests/test_server.py -k end_to_end -s`.

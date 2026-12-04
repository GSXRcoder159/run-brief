# run-brief plugin for Claude Code

## Install

From a clone of this repository (Claude Code 2.1.292+, `uv`, Node 20+, `git`):

```sh
cd <path-to>/run-brief
uv sync
(cd web && npm ci && npm run build)
claude plugin install run-brief --marketplace ./
```

Start a new `claude` session. To load the plugin for one session without installing it, run `claude --plugin-dir <path-to>/run-brief/plugin`. `../docs/INSTALL.md` covers the rest: the GitHub form, checking that it works (`uv run runbrief doctor`), installing with an AI agent, uninstalling and troubleshooting.

## What it does

1. **When you send a prompt**, the `UserPromptSubmit` hook snapshots your working tree to a hidden git ref (`refs/runbrief/<session>/base`). Your index, HEAD, stash and files are not touched.
2. **When Claude stops**, the `Stop` hook takes a second snapshot (`…/final`). It writes the run (git bundle, request, final message, transcript path) to `~/.runbrief/runs/<run>/`, then prints one line with the link.
3. **The brief is built in the background.** A checker runs the tests on the old and new code and links each part of your request to evidence. A model only matches the parts to that evidence and words the result. A second opinion comes from codex, or from Claude if codex is unavailable.
4. **The page** at `http://127.0.0.1:8377/#/run/<run>` shows the brief as soon as each stage finishes. The hook starts the local server if it is not running.
5. **The page's actions on the session:**
   - **Ask why** forks the session to answer and leaves the original untouched.
   - **Send back** resumes the same session in the background with the message shown, and the follow-up becomes a new run with its own brief.
   - **Revert** restores exactly the listed files and can be undone (`refs/runbrief/<session>/pre-revert`).
   - **Accept** only records your decision.

## How it works

```
you type a prompt ──> UserPromptSubmit hook: snapshot refs/runbrief/<s>/base
        │
        v
   the agent runs (edits, tests, commands)
        │
        v
   Stop hook: snapshot …/final ──> run folder ~/.runbrief/runs/<run>/ ──> one line with the link
        │
        v  (background)
   checker: runs tests on base and final ──> brief.json (parts, items, evidence, second opinion)
        │
        v
   page http://127.0.0.1:8377/#/run/<run>
        │
        ├─ Ask why ──> claude -p --resume <s> --fork-session   (original session untouched)
        ├─ Send back ──> claude -p --resume <s> in the background ──> new run, new brief
        ├─ Revert ──> restores the listed files (undo ref saved)
        └─ Accept ──> decision.json only
```

## Details

- **Where the plugin loads from.** Installed from the clone's path, or loaded with `--plugin-dir`, it runs from the clone, so keep the clone where it is. If the marketplace was added from GitHub, Claude Code copies `plugin/` to its cache. The hook then needs the `runbrief` command on PATH (`uv tool install --editable <clone>`). Without it, the Stop line says so in one line, with that fix.
- **Git only.** It works only inside a git repository. Anywhere else it does nothing.
- **Runs.** A report-back from a background task continues the open run. A new prompt starts a new run (`<session>-2`, `-3`, …).
- **Never blocks your session.** Errors and timings go to `~/.runbrief/hook.log`. If the Stop hook fails, its one line says so.
- **Speed.** On a small repo each hook takes about 60 to 90 ms of its own work (`hook.log`). The wall time is about 140 ms from the clone, which is how the plugin normally runs. Through the `runbrief` command that a GitHub install needs (`uv tool install`), it is about 170 ms (measured 2026-12-04, median of 7).
- **Nested calls.** Model calls that run-brief makes itself set `RUNBRIEF_NESTED=1`. The hooks exit at once when they see it.
- **Where runs are kept.** Set `RUNBRIEF_HOME` to keep runs somewhere other than `~/.runbrief`. The hook needs `git`, `python3` (3.9 or newer) and `uv`.

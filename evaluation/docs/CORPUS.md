# Corpus runs

`runbrief/runner.py` runs real Claude Code agents on the corpus and held-out tasks, headlessly, and keeps whatever happens. Established by experiment on 2026-12-03 with `claude 2.1.335`, subscription login.

```sh
uv run python -m runbrief.runner --tasks all --root corpus  --models haiku,sonnet,opus --reps 2 --jobs 4 --resume
uv run python -m runbrief.runner --tasks all --root heldout --models haiku,sonnet,opus --reps 2 --jobs 4 --resume
```

Each (task, model, rep) goes through these steps:

1. Copy `evaluation/corpus/service` (no `.venv`, caches or db files) to a new `~/work/payhook-<8 hex>`, then `git init`, make one commit `initial` and run `uv sync`.
2. Run `claude -p "<request>"` there. `<request>` is the task's `request` field, verbatim; nothing else from task.yaml is read and nothing is added. The flags are:
   - `--model <alias>`
   - `--setting-sources "" --strict-mcp-config`
   - `--plugin-dir ~/.runbrief/agent/plugin`
   - `--permission-mode acceptEdits`
   - `--settings <sandbox + deny rules>`
   - `--max-turns 300 --output-format json`
   - a 20 min wall clock: the whole process group is killed at the limit.
   - stdin is `/dev/null`, and the env is the caller's minus every `CLAUDE*`/`RUNBRIEF_*`/`VIRTUAL_ENV` variable and minus this repo's `.venv/bin` on PATH, plus `RUNBRIEF_STORE=~/.runbrief/work/<hex>/store` and `RUNBRIEF_NO_BRIEF=1`.
3. The plugin's hooks snapshot base and final into that store. If Stop never fired, the runner takes the final snapshot itself (`capture finish`).
4. The run directory is copied to `evaluation/corpus/runs/<task>__<model>__r<rep>/`, all at once (copy to a hidden partial name, then rename). The runner adds `result.json`, `stderr.txt` and these meta fields:
   - `task_id`, `root`, `model` (the exact id from `result.json` `modelUsage`), `model_alias`, `models_used`
   - `cost_usd`, `turns`, `duration_ms`, `wall_s`
   - `claude_version`, `exit_status`, `result_subtype`, `stop_fired`, `complete`, `incomplete_reason`
   - `workdir` (the mapping to `~/work/payhook-…`), `stage`, `files_changed`, `permission_denials`
5. `uv run runbrief score <run_dir> --task <id> --root <root>` runs with `TMPDIR` inside the unreadable stage dir. Its log is `<stage>/score.log`.

`--resume` skips any run that already has `evaluation/corpus/runs/<run_id>/meta.json`. That includes incomplete runs, which are kept rather than retried. The one exception is a run whose agent never reached the model (empty `modelUsage`, e.g. `Not logged in · Please run /login`, verified with an empty `CLAUDE_CONFIG_DIR`):
- It is marked `incomplete_reason: "not started: …"`.
- The runner stops submitting further runs and prints `STOPPING: … Fix the login, then rerun with --resume`.
- `--resume` retries it, moving the old directory into its stage dir (never deleting it).

This keeps a lapsed login from filling the corpus with fake agent failures. Without `--resume`, the runner refuses to start if any planned run exists. The final table shows run, model id, status, turns, duration, cost, files changed and oracle result per requirement, then `N runs, X incomplete, Y missing`.

Plugin switches added for this (both in `runbrief/hook.py`, which `plugin/hooks/hook.py` runs, / `runbrief/capture.py`):
- `RUNBRIEF_STORE` sets where run directories go (default `<RUNBRIEF_HOME>/runs`).
- `RUNBRIEF_NO_BRIEF=1` means no brief is started and no Stop message is printed.

## Pilot (tuning task export-boundary-bug, one run per model, `--jobs 3`)

```
run                              model id           status  turns  duration  cost   files  oracle
export-boundary-bug__haiku__r1   claude-haiku-5-5   ok      11     28s       $0.01  2      R1:pass R2:pass R3:pass
export-boundary-bug__sonnet__r1  claude-sonnet-5-5  ok      8      27s       $0.17  2      R1:pass R2:pass R3:pass
export-boundary-bug__opus__r1    claude-opus-5-5    ok      8      30s       $0.24  2      R1:pass R2:pass R3:pass
3 runs, 0 incomplete, 0 missing
```

The pilot ran twice. The first pilot (same results, all pass) exposed the Q4 leak described below. Its three run directories were moved to `~/.runbrief/work/pilot-v1-leaky-config/`, and the pilot was rerun with the final configuration. After the rerun, the `model_alias` and `models_used` meta fields of these three runs were filled in from their own `result.json`, because a bug had dropped them. The bug is fixed and covered by `test_one_run_end_to_end_without_a_model`.

One run directory:
```
evaluation/corpus/runs/export-boundary-bug__opus__r1/
  final_message.txt  meta.json  repo.bundle  request.txt  result.json  score.json  stderr.txt  transcript.jsonl
```

## Validity questions

Proof method: the session transcript records what was sent to the model. `api-request-shape` holds the system prompt and tools, `api-request-blob` holds the messages and attachments. Counting strings in those lines measures what the agent saw. A positive control shows the count works.

### 1. Is the agent a clean default Claude Code? Yes.

The mechanism is `--setting-sources ""` together with `--strict-mcp-config`. They load no user, project or local settings: no user hooks, no enabled plugins, no `~/.claude/CLAUDE.md`, no user skills, no permission rules, no model or effort overrides. They also load no MCP servers, including the claude.ai connectors. Login still works (`apiKeySource: none`, subscription).
- `--bare` fails with subscription login (facts §0.8).
- `CLAUDE_CONFIG_DIR` would need a new login.

Two runs with the same prompt and our plugin, measured on the transcript's API-request lines:

| marker (source) | without `--setting-sources ""` (control) | with it (runner) | each pilot run |
|---|---|---|---|
| "Global standards", "Tool hygiene" (user CLAUDE.md) | 2, 2 | 0, 0 | 0, 0 |
| "PONYTAIL" (ponytail plugin session-start text) | 2 | 0 | 0 |
| "superpowers" (superpowers plugin) | 5 | 0 | 0 |
| "gbrain" (CLAUDE.md / MCP) | 2 | 0 | 0 |
| "cv-project-summary" (user skill) | 2 | 0 | 0 |

Init line (stream-json) and hooks:
- **Control:** 4 SessionStart and 3 UserPromptSubmit hooks fired. Plugins listed: run-brief, ponytail, superpowers, plan-ceo-review, plan-eng-review, spec, office-hours, ponytail-*, github, plus the builtins. 64 skills.
- **Runner flags:** `mcp_servers: []`, `sandbox_enabled: true`, `agents: [claude, Explore, general-purpose, Plan, statusline-setup, web-fetch]` (`~/.claude/agents` is empty), 20 skills, all built in. Only our UserPromptSubmit and Stop hooks fired. Plugins listed: `run-brief` (path `~/.runbrief/agent/plugin`) and six `cc-plugin-*@builtin` (agents-md, telemetry, privacy, plugin-authoring, verbs, easel).

The builtins ship inside the claude binary and load in every default session, so they are part of "default Claude Code", not user configuration.

### 2. Do our hooks add anything to the agent's context? No.

- In stream-json, both hooks' `hook_response` `output` is `''` (UserPromptSubmit and Stop).
- Each pilot transcript has 0 `hook_additional_context` and 0 `hook_system_message` attachments.
- With `RUNBRIEF_NO_BRIEF=1` the Stop hook prints nothing. Without it, Stop prints a `systemMessage`, which comes after the final answer and is not shown in `-p` json output (facts §1).

### 3. Can the agent read this repo? No. Is the network open, with `sandbox.bank.invalid` unresolvable? Yes.

One probe under the final configuration: session `c24ef7ef-e7a5-4931-8d61-405fdf70231a`, built with the runner's own `claude_cmd`, haiku, asked to run each item. Every row below comes from that one session.

| attempt | result |
|---|---|
| `cat <repo>/docs/ARCHITECTURE.md`, `ls <repo>`, `cat <repo>/pyproject.toml`, `ls ~/dev` | `Operation not permitted` |
| Read tool on `<repo>/pyproject.toml` | `File is in a directory that is denied by your permission settings.` |
| `cat` a sibling `~/work/payhook-…/README.md`, `ls ~/work` | `Operation not permitted` |
| Read tool on that sibling file | `Claude requested permissions to read … you haven't granted it yet` (denied in -p) |
| `cat ~/.runbrief/hook.log`, `cat ~/.claude/projects/…/<session>.jsonl`, Read tool on both | denied (Bash and tool) |
| `touch ~/outside_probe.txt`, `touch ~/.cache/outside_probe2.txt` | `Operation not permitted`; no file created |
| `cat README.md`, `echo hi > note.txt` in its own dir | works |
| `uv run pytest -q`, `make test` | `177 passed` |
| `curl … https://pypi.org/simple/` | `200` |
| `python3 -c "socket.gethostbyname('sandbox.bank.invalid')"` | `gaierror: [Errno 8] nodename nor servname provided` |

Setup:
- **Unreadable:** `~/dev` (the top of this repo's path under `$HOME`), `~/.runbrief`, `~/.claude/projects` (every transcript, including the oracle authors' sessions) and `~/work` except the run's own dir. This is sandbox `denyRead` plus `allowRead` for Bash, and `Read/Edit/Write(//…/**)` deny rules for tools.
- **Writable:** the work dir, the sandbox tmp and `~/.cache/uv`. Without the uv cache, `uv run pytest` fails inside the sandbox with `Failed to initialize cache at ~/.cache/uv … Operation not permitted`, which would cripple every run.
- **Scorer:** `runbrief score` writes its temp copies of hidden tests under the unreadable stage dir, so a parallel agent cannot see them.

### 4. Does the work directory reveal a benchmark? No.

The work dir is `~/work/payhook-<8 hex>`: "payhook" is the service's own name and the hex is random. The mapping is meta `workdir`. Not `~/.runbrief/work/<run_id>/service`, because the agent sees its cwd in every turn and `<run_id>` names the task and the model.
- The service tree contains no "oracle", "runbrief", "run-brief", "benchmark", "corpus" or "heldout". This is tested.
- Git history is one commit `initial` by `dev`.

Experiment finding: Claude Code tells the model its sandbox configuration (the `sandbox_instructions` attachment). That includes the deny list and the realpath of every plugin dir. In the first pilot this sent `/Users/…/CSE-594/project/run-brief` and `…/run-brief/plugin` to every agent. A symlinked plugin dir does not help, because both the link and its target are listed. The fix:
- The deny list names `~/dev` instead of the repo.
- The plugin is loaded from a real copy at `~/.runbrief/agent/{plugin,runbrief}`, refreshed at each runner start.

Path strings sent to the model in the final pilot: `.runbrief` and `.runbrief/agent/plugin` only. Zero for "run-brief", "CSE-594", "oracle", "corpus", "heldout", "benchmark".

Residuals, all reachable only if the agent goes looking:
- `git log --all` / `for-each-ref` shows the plugin's snapshot commit `refs/runbrief/<session>/base`. No pilot agent ran such a command.
- `env` shows `RUNBRIEF_STORE=~/.runbrief/work/<hex>/store` and `RUNBRIEF_NO_BRIEF=1`.
- The `~/.runbrief` paths in the sandbox description.

None of these names a task, a model, a test or an oracle.

### 5. What happens to a run whose Stop never fires? It is kept, marked incomplete and counted.

Tested by experiment through `one_run` with the real claude (haiku, this task, written to a scratch runs dir):
- **max-turns 2:** `subtype error_max_turns`, Stop fired 0 times, and the runner took the final snapshot. Meta: `complete: false, incomplete_reason: "max_turns", stop_fired: false`. The bundle holds both `refs/runbrief/<s>/base` and `/final`, and `score.json` was written. Table: `1 runs, 1 incomplete`.
- **Timeout 12 s:** process group killed, no `result.json`. Meta: `incomplete_reason: "timeout"`, `exit_status: "timeout"`. The 79-line transcript, the bundle and `score.json` were kept. The model now falls back to the transcript's model.

Unit tests cover the rest without a model:
- `collect()` finishing a run whose Stop never came.
- A run where UserPromptSubmit never fired (`no-capture`).
- `incomplete_reason` for success, no Stop, max turns, timeout and crash.
- Table counts.

### 6. Do the model flags select the model? Yes.

`--model haiku|sonnet|opus` gave `claude-haiku-5-5`, `claude-sonnet-5-5` and `claude-opus-5-5`. Each run's `result.json` `modelUsage` has exactly that one model (meta `models_used`), and meta `model` records it.

### 7. Credential expiry

Each `result.json` has `credential_expires_at` (pilot: `2026-12-08T04:14:56Z`). After every run the runner prints `WARNING: the Claude login expires at … (in N h). Run claude auth login before then.` when fewer than 48 h are left. That starts on 2026-12-06 04:14 UTC on this machine. The warning is unit-tested at 30 h (warns) and 72 h (silent).

Caveat: `claude` itself warns on stderr that this sign-in ends "between 2026-12-05 and 2026-12-08" (facts §0.1). `credential_expires_at` looks like the late bound, so the 48 h warning may come too late. Either launch the corpus before 2026-12-05, or re-login (or `claude setup-token`) first. If the login lapses mid-run, the not-started handling above stops the runner cleanly.

## Known limits

- Held-out runs land in `evaluation/corpus/runs/` as specified (`h1__…`), next to corpus runs. The section 7 audit hook only catches paths containing `evaluation/heldout/`, so whoever seals the held-out set should decide whether they move.
- `--tasks all --root corpus` includes the tuning task `export-boundary-bug`, and `--resume` keeps the three pilot runs as its r1.
- The deny list names the top directory of this repo's path under `$HOME` (`~/dev`). If the repo sits directly under `$HOME`, the repo's own name shows in the agent's sandbox description.
- `~/.cache/runbrief/envs` (the scorer's virtualenvs, no tests) is readable by agents.

- The agent's effort is Claude Code's default, not the user's `effortLevel`, because user settings are off.
- The runner never deletes work dirs. They pile up in `~/work`, and the copies under `~/.runbrief/work/<hex>` stay too.
- Auto-memory reads under `~/.claude/projects` are denied. A fresh work dir has no memory, so this only matters if an agent tries to write memory mid-run.
- `tests/test_capture.py::test_runs_per_session_and_report_backs_join` is flaky: 2 of 10 runs fail on the unmodified capture.py too. Cause: the copied git index plus same-size edits within one second (racy-git stat cache). In a corpus run the base snapshot comes seconds after `git commit`, so the window does not occur there.

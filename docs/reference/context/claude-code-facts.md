# Claude Code facts the plugin and transcript parser depend on

Established by experiment on 2026-12-03, macOS (Darwin 25.6), `claude --version` = `2.1.335 (Claude Code)`, logged in with a claude.ai subscription (`claude auth status` → `"authMethod": "claude.ai"`), no `ANTHROPIC_API_KEY` in the environment.
Docs read from the raw markdown (`curl -sL https://code.claude.com/docs/en/<page>.md`): `hooks`, `plugins`, `plugins-reference`, `plugin-marketplaces`, `headless`, `cli-reference`, `sandboxing`.
Experiments ran in a `mktemp -d` dir (called `$X` below). Output is trimmed (`…`). Anything not run is marked **UNVERIFIED**.

## 0. Surprises, and where docs and behaviour differ (read this first)

1. **The subscription login on this machine expires between 2026-12-05 and 2026-12-08.** Every `claude -p` prints on stderr: `Warning: this sign-in ends between 2026-12-05 and 2026-12-08 (in 2 days at the earliest). … Run claude auth login before then, or use claude setup-token for unattended jobs.` That falls on the study weekend and the Dec 8 demo. Re-login before the study, and use `claude setup-token` for the corpus runner. The warning goes to **stderr**, so `--output-format json` stdout stays parseable.
2. **Bash exit codes are not stored as a field.** A non-zero exit becomes `is_error: true`, and the result text starts with `Exit code N\n`. `toolUseResult` is then a **string** (`"Error: Exit code 3\n…"`), not an object. A zero exit gives an object with no exit-code field. Some non-zero exits are **not errors**: `grep -q` with no match → `is_error: false`, `returnCodeInterpretation: "No matches found"`.
3. **stderr is merged into stdout** in the transcript. `sh -c 'echo OUT; echo ERR 1>&2'` is recorded as `stdout: "OUT\nERR", stderr: ""`. The `stderr` field cannot be used to tell the two apart.
4. **In interactive mode the transcript does not yet hold the final assistant message when Stop fires.** The Stop hook saw 41 lines, and the final `ok` text is line 43. In `-p` mode it happened to be present (55 of 55 lines). The docs say this too. Use `last_assistant_message` from the Stop payload, and make the background generator wait until the transcript has the `stop_hook_summary` line or the final text before it parses.
5. **Stop does not fire when `--max-turns` ends a `-p` run** (`subtype: "error_max_turns"`). Only SessionEnd fires (`reason: "other"`). The corpus runner must not depend on Stop alone: hook SessionEnd too, or don't use `--max-turns` for agent runs.
6. **`async: true` hooks are killed when a `-p` run ends** (stream shows `outcome: "cancelled", exit_code: 1`; the docs agree). A plain detached child started by a normal Stop hook **survives** (all four variants tested: `( … ) &` + `disown`, `nohup … &`, python `Popen(start_new_session=True)`, `trap "" HUP TERM`). So the Stop hook should start a detached generator with stdio redirected and return at once.
7. **`--tools ""` makes the context bigger, not smaller**: 36.6k input tokens by default, 116k with `--tools ""`, apparently because the deferred MCP connector tools get inlined. `--strict-mcp-config` brings it to 4.7k and `--setting-sources ""` to **607 tokens**. A pure completion needs all of these flags (see §4).
8. **`--bare` does not work with a subscription login**: `Not logged in · Please run /login`, rc=1. The headless docs say so ("bare mode doesn't use your subscription login"). It is no use for teammates without an API key.
9. **The user's own global hooks run inside every nested `claude -p`** (5 SessionStart, 3 UserPromptSubmit, 2 Stop hooks on this machine). An installed plugin's hooks also run in nested calls (4 hook fires per tiny call). Recursion is real and must be guarded (§4).
10. **`total_cost_usd` on a `--resume`d or forked run is the whole conversation's cumulative cost**, not the cost of the fork. Marginal cost = fork total − original total (documented in headless.md, confirmed: 0.373 − 0.251).
11. **One API message can become several transcript lines.** Each content block (thinking, text, tool_use) gets its own `assistant` line with the same `message.id`. Group by `message.id`, or treat each line as one step.
12. **`tool_use.input.command` can differ from what was sent to the shell.** `wireToolInputs[id].command` held `cd /…/repo2 && python3 hello.py` while `input.command` was `python3 hello.py`. Use `input` as the canonical command and keep `wireToolInputs` as raw evidence.
13. **`--allowedTools` is not a fence.** Read-only commands (`git diff --stat`) and a subagent's `wc -l …; cat -n …` ran without matching any allow rule. Compound commands are split, and each part is checked separately (`This Bash command contains multiple operations. The following part requires approval: echo…`).
14. **`acceptEdits` does not let Bash run**: `python3 hello.py` was denied ("This command requires approval") and reported in `permission_denials`. `--dangerously-skip-permissions` was refused by **this session's auto-mode classifier** ("[Undermining Oversight]"), so a Claude-driven corpus runner can't use it either. Use the sandbox setup in §5.
15. **The sandbox's writable "per-user temp dir" is `/private/tmp/claude-501/…`.** A sandboxed write to a sibling dir under it succeeded, but a write to `$HOME` failed with `PermissionError: [Errno 1] Operation not permitted`. A corpus working dir under `/tmp/claude-<uid>` is therefore **not** isolated from other runs there. Put corpus dirs somewhere else (e.g. under the repo or `~/runbrief-corpus`).
16. Transcript files now carry many line types beyond user/assistant (`api-request`, `api-request-blob`, `data-flow-records`, `atis-latch`, `session-owner`, `derived-from`, `cost-state`, `tools-used`, `last-prompt`, `queue-operation`, `attachment`, …). The parser must whitelist and ignore unknown types.
17. Subagent transcripts are **not** in the main file. They live in `<session-id>/subagents/agent-<agentId>.jsonl`, with `agent-<agentId>.meta.json` beside it. The main file only has the `Agent` tool_use and its tool_result (`toolUseResult.agentId`, `toolsUsed`, `toolStats`).
18. `-p` output with `--json-schema` reports `num_turns: 2` even with `--max-turns 1`, and the call still succeeds (structured output is delivered as an extra turn).
19. **On `--resume`/fork, `--append-system-prompt` is silently ignored.** The recorded system prompt is reused: "Begin your answer with BANANA" did not appear. It takes effect only with `--system-prompt-snapshot off` (verified: answer then began "BANANA:"). For ask-why, pass `--system-prompt-snapshot off` or put the instructions in the question text.
20. **`--setting-sources ""` does NOT stop hooks of a plugin passed by `--plugin-dir`** (5 dump files written). `--settings '{"disableAllHooks":true}'` does (0 written).
21. **UserPromptSubmit is not only typed prompts.** Per the docs it also fires on background-subagent report-backs, scheduled tasks/crons and cross-session messages. The hook payload carries no origin field. The transcript user line does: `promptSource` (`typed`, `sdk`, `queued`, `system`, `suggestion_accepted`) and `turnOrigin` (`human`, `sdk`, `peer`, `scheduled`, `task_notification`); these are counts across local transcripts. A naive snapshot-on-every-UPS would move the base partway through a run. Snapshot only when no base exists for the session, or when the prompt is not a notification. What the UPS `prompt` text looks like for a task notification is **UNVERIFIED**.
22. A Stop with non-empty `background_tasks` or `session_crons` means the session is paused, not done (docs). Defer brief generation in that case.
23. The SessionStart payload in `-p` has no `model` and no `permission_mode`. `scratchpad_dir` appears in the interactive payload but not in `-p`.

## 1. Docs: plugin layout, hook events, output

**Layout** (plugins-reference.md "Standard layout"): `.claude-plugin/plugin.json` (optional manifest; only `plugin.json` goes inside `.claude-plugin/`), `hooks/hooks.json` at the plugin root, scripts anywhere (e.g. `scripts/`). `hooks/hooks.json` must wrap the event map in a top-level `"hooks"` key ("A file that contains only the event map, without that wrapper, fails to load").

**Path variables** (hooks.md "Reference scripts by path", plugins-reference.md "Environment variables"):
- `${CLAUDE_PLUGIN_ROOT}`: the plugin's installed dir. It changes on update, so don't write state there.
- `${CLAUDE_PLUGIN_DATA}`: `~/.claude/plugins/data/<id>/`, survives updates, deleted on uninstall.
- `${CLAUDE_PROJECT_DIR}`: the session's root.

Quote these in shell-form commands (`"\"${CLAUDE_PLUGIN_ROOT}\"/hooks/x.sh"`), or `validate` warns. Verified hook env (dumped from inside a hook):
```
CLAUDE_PLUGIN_ROOT=$X/plug            # with --plugin-dir; with a directory marketplace it's $X/mkt/plugins/probe (read in place)
CLAUDE_PLUGIN_DATA=~/.claude/plugins/data/probe-inline      # "-inline" suffix for --plugin-dir
CLAUDE_PROJECT_DIR=$X/repo
CLAUDE_CODE_SESSION_ID=0496a1f9-…    CLAUDE_CODE_ENTRYPOINT=sdk-cli (-p) | cli (interactive)
CLAUDE_EFFORT=medium   CLAUDECODE=1
```

**Common stdin fields**: `session_id`, `prompt_id`, `transcript_path`, `cwd`, `permission_mode` (some events), `hook_event_name`, `effort` (Stop), and `scratchpad_dir` (when present). The docs warn: "The transcript file is written asynchronously and may lag … use `last_assistant_message` on Stop".

**Per-event fields** (docs + verified, §2):
- SessionStart: `source` (`startup|resume|clear|compact|fork`), and optionally `model`.
- UserPromptSubmit: `prompt`, given as typed. Pasted blocks arrive expanded between `<pasted_content id=…>` lines, and a slash command arrives unexpanded. Default timeout is 30 s and the hook blocks the prompt until it finishes, so keep the snapshot fast.
- Stop: `stop_hook_active`, `last_assistant_message`, `background_tasks`, `session_crons`. Stop doesn't fire on user interrupt; API errors fire StopFailure instead. After 8 consecutive continuations the cap overrides further blocks.

**Output to the user**:
- `{"systemMessage": "..."}` on stdout, exit 0. In interactive mode it shows under the turn as `⎿  Stop says: <text>` (verified, §2).
- In `-p --output-format json` it does **not** appear in `result`. In `stream-json --verbose` it appears as `{"type":"system","subtype":"informational","content":"Stop says: …","level":"notice"}`. It is also recorded in the transcript as an `attachment` of type `hook_system_message`.
- Plain stdout from UserPromptSubmit/SessionStart goes into **Claude's context**, not to the user. The plugin must print only JSON (or nothing) on UserPromptSubmit to avoid injecting text into the agent.
- Strings are capped at 10,000 characters.
- Async hooks: their `systemMessage` "is not shown to you" and is only delivered to Claude on the next turn.

**Install** (plugin-marketplaces.md, verified §2):
- Dev, one session: `claude --plugin-dir ./run-brief-plugin`.
- Persistent: `claude plugin marketplace add <dir-with-.claude-plugin/marketplace.json> [--scope user|project|local]`, then `claude plugin install <name>@<marketplace> [--scope …]`.

One command for teammates is **UNVERIFIED**; the nearest is `claude plugin marketplace add ./run-brief && claude plugin install run-brief@run-brief`. Marketplace entry `source` paths are relative to the marketplace root and must not contain `..`.

**Validate**: `claude plugin validate <plugin-dir|marketplace-dir>` → last line `✔ Validation passed` / `✔ Validation passed with warnings`, rc=0. It also prints "plugin directory" submission checks (README, LICENSE, icon). Those are advisory and don't change the result unless you pass `--profile directory`.

## 2. Throwaway plugin and real hook payloads

```bash
X=$(mktemp -d …/exp.XXXX); mkdir -p "$X/plug/.claude-plugin" "$X/plug/hooks"
# plugin.json: {"name":"probe","version":"0.0.1","description":"dump hook stdin"}
# hooks/hooks.json: SessionStart/UserPromptSubmit/Stop/SessionEnd → "\"${CLAUDE_PLUGIN_ROOT}\"/hooks/dump.sh <Event>"
# dump.sh: cat > $X/dump/<ts>-<ev>.json; record transcript line count at hook time; env > .env;
#          Stop prints {"systemMessage":"RUNBRIEF-STOP-SYSMSG 3 checked, 1 contradicted http://localhost:7777"}
claude plugin validate "$X/plug"     # → ⚠ author missing … ✔ Validation passed with warnings (rc 0)
cd "$X/repo" && git init -q && git commit -q --allow-empty -m init
claude -p "create hello.py that prints hi, then run it" --plugin-dir "$X/plug" \
  --permission-mode acceptEdits --model haiku --output-format json
```
Result: hello.py written, but `"permission_denials":[{"tool_name":"Bash","tool_input":{"command":"python3 hello.py"}}]`, and `result` says the run was blocked. **acceptEdits alone doesn't allow Bash.** Adding `--allowedTools "Bash(python3 *)"` made it run (`tool_result` `"hi"`).

Model flags: `--model haiku|sonnet|opus` → `claude-haiku-5-5`, `claude-sonnet-5-5`, `claude-opus-5-5` (from `modelUsage` keys). A full id is also accepted per the docs.

**Real payloads (-p mode)**:
```json
// SessionStart
{"session_id":"0496a1f9-…","transcript_path":"~/.claude/projects/-private-tmp-…-exp-urwC-repo/0496a1f9-….jsonl","cwd":"$X/repo","hook_event_name":"SessionStart","source":"startup"}
// UserPromptSubmit
{"session_id":"0496a1f9-…","transcript_path":"…","cwd":"$X/repo","prompt_id":"fe1ece1a-…","permission_mode":"acceptEdits","hook_event_name":"UserPromptSubmit","prompt":"create hello.py that prints hi, then run it"}
// Stop
{"session_id":"0496a1f9-…","transcript_path":"…","cwd":"$X/repo","prompt_id":"fe1ece1a-…","permission_mode":"acceptEdits","effort":{"level":"medium"},
 "hook_event_name":"Stop","stop_hook_active":false,
 "last_assistant_message":"`hello.py` is created in the repo … but I haven't run it. The Bash call … was blocked …",
 "background_tasks":[],"session_crons":[]}
// SessionEnd
{"session_id":"0496a1f9-…","transcript_path":"…","cwd":"$X/repo","prompt_id":"fe1ece1a-…","hook_event_name":"SessionEnd","reason":"other"}
```
- **Stop fires in -p mode: yes.** `last_assistant_message` contains the final text verbatim, identical to `result` in the JSON output.
- The transcript path is `~/.claude/projects/<cwd with / and . replaced by ->/<session_id>.jsonl`.

Interactive Stop payload (via tmux, `claude --plugin-dir "$X/plug" --model haiku`):
```json
{"session_id":"b26cb347-…","scratchpad_dir":"…","prompt_id":"886d09b0-…","permission_mode":"auto","effort":{"level":"medium"},"hook_event_name":"Stop","stop_hook_active":false,"last_assistant_message":"ok","background_tasks":[],"session_crons":[]}
```

**Stop `systemMessage` display**:

Interactive (tmux capture, verified):
```
❯ Reply with the single word ok
  ⎿  UserPromptSubmit says: RUNBRIEF-UPS-SYSMSG
⏺ ok
  ⎿  Stop says: RUNBRIEF-STOP-SYSMSG 3 checked, 1 contradicted http://localhost:7777
```
Whether the URL is clickable in the terminal is **UNVERIFIED**.

`-p` with `--output-format stream-json --verbose --include-hook-events`:
```json
{"type":"system","subtype":"hook_response","hook_name":"Stop","hook_event":"Stop","output":"{\"systemMessage\":\"RUNBRIEF-STOP-SYSMSG …\"}\n","exit_code":0,"outcome":"success",…}
{"type":"system","subtype":"informational","content":"Stop says: RUNBRIEF-STOP-SYSMSG 3 checked, 1 contradicted http://localhost:7777","level":"notice",…}
```
`-p --output-format json` / text mode: not shown at all.

**Marketplace install (project scope, so user settings are untouched)**:
```
claude plugin marketplace add "$X/mkt" --scope project   → ✔ Successfully added marketplace: probe-mkt (declared in project settings)
claude plugin install probe@probe-mkt --scope project     → ✔ Successfully installed plugin: probe@probe-mkt (scope: project)
.claude/settings.json → {"extraKnownMarketplaces":{"probe-mkt":{"source":{"source":"directory","path":"$X/mkt"}}},"enabledPlugins":{"probe@probe-mkt":true}}
claude plugin list → probe@probe-mkt  Read from: $X/mkt/plugins/probe  Scope: project  Status: ✔ enabled
```

**Background work from Stop** (plugin2: Stop runs a sync `bg.sh` that detaches children, plus an `async: true` hook that sleeps 6 s):
```
stream: {"hook_name":"Stop","outcome":"success","exit_code":0,"stdout":"{\"systemMessage\":\"Run brief: generating…\"}"}
        {"hook_name":"Stop","outcome":"cancelled","exit_code":1,"stdout":""}      ← the async hook, killed at -p teardown
files written 6 s after claude exited: bg_detached.txt ( … ) & disown | bg_nohup.txt | bg_pysess.txt (start_new_session) | bg_trap.txt
```

**Stop on max-turns**: `claude -p "Create files a1..a3 one per Write call" --max-turns 1 …` → `{"subtype":"error_max_turns","is_error":true,"terminal_reason":"max_turns"}`. The Stop hook fired **0** times; SessionEnd fired.

## 3. Transcript JSONL shape (from the raw files)

One JSON object per line, append-only. Every conversational line has `type`, `uuid`, `parentUuid` (a linked list), `timestamp` (ISO UTC with ms), `sessionId`, `cwd`, `version`, `gitBranch`, `isSidechain`, `entrypoint` (`sdk-cli` / `cli`). Lines from the tiny `-p` run (repo2):
```
1 session-owner  2 derived-from  3-4 queue-operation  5-8 attachment(hook_success, hook_additional_context)
9 user(str prompt)  10-28 attachment(environment, model, skill_listing, hook_system_message, date, …)
29-32 api-request-shape/blob/api-request  33 last-prompt  36 tools-used
38 assistant(tool_use Write)  39 user(tool_result)  40 assistant(tool_use Bash)  41 user(tool_result)
54 assistant(thinking)  55 assistant(text, stop_reason end_turn)  56-57 attachment(hook_success, hook_system_message for Stop)
58 system/stop_hook_summary  59 last-prompt  60 cost-state
```

**User prompt** (`message.content` is a **string**). `promptId` and `turnPosition` give the turn boundary:
```json
{"parentUuid":"7b71095f-…","isSidechain":false,"promptId":"246bd4c4-…","type":"user","message":{"role":"user","content":"create hello.py that prints hi, then run it"},"uuid":"551fe776-…","timestamp":"2026-12-03T19:01:35.103Z","permissionMode":"acceptEdits","promptSource":"sdk","turnPosition":{"promptIndex":0,"turnIndex":1},…}
```
User lines that are **not** prompts:
- `content` is an array of `tool_result` blocks.
- `isMeta: true`.
- `isCompactSummary: true` (has `isVisibleInTranscriptOnly: true`).
- `content` is `[{"type":"text","text":"[Request interrupted by user]"}]` or `"[Request interrupted by user for tool use]"`.
- `local_command` system lines.

A `queue-operation` line (`"operation":"enqueue","content":"<prompt>"`) and `last-prompt` (`"lastPrompt"`) also carry the prompt text.

**Assistant line** (one per content block; `message.id` is shared across blocks of one API response):
```json
{"parentUuid":"870b741f-…","isSidechain":false,"message":{"model":"claude-haiku-5-5","id":"msg_011ChfJtuL57CKrD78T5zZ72","role":"assistant","content":[{"type":"tool_use","id":"toolu_011qFugYhYS2qxxNzVCqhNzZ","name":"Bash","input":{"command":"python3 hello.py","description":"Run hello.py and show output"}}],"stop_reason":"tool_use","usage":{…}},
 "wireToolInputs":{"toolu_011q…":{"command":"cd $X/repo2 && python3 hello.py",…}},"requestId":"req_…","type":"assistant","uuid":"dde528d8-…","timestamp":"2026-12-03T19:01:36.754Z",…}
{"parentUuid":"7c11e74b-…","message":{"model":"claude-haiku-5-5","id":"msg_011ChfJu47f7NccvSpqvLTJ3","content":[{"type":"text","text":"Created `hello.py` containing `print(\"hi\")`. Running it printed `hi`."}],"stop_reason":"end_turn",…},"type":"assistant","uuid":"9bfe5e1c-…","timestamp":"2026-12-03T19:01:38.350Z",…}
```
Tool inputs seen: Write `{file_path, content}`, Edit `{file_path, old_string, new_string, replace_all}`, Read `{file_path}`, Bash `{command, description, timeout?, run_in_background?}`, Agent `{description, prompt, run_in_background}`. MultiEdit and NotebookEdit appear in **0** of 1,502 local transcripts.

**tool_result lines** (`type:"user"`). The structured result is in the top-level `toolUseResult`. `sourceToolAssistantUUID` points back to the tool_use line, and `permissionDecision` records why it ran.
```json
// Bash, exit 0: object, no exit code
{"message":{"content":[{"tool_use_id":"toolu_011q…","type":"tool_result","content":"hi","is_error":false}]},"toolUseResult":{"stdout":"hi","stderr":"","interrupted":false,"isImage":false,"noOutputExpected":false},"sandboxed":false,"permissionDecision":{"decision":"accept","source":"config","reasonType":"subcommandResults"}}
// Bash, exit 3: string, exit code only in the text
{"message":{"content":[{"type":"tool_result","content":"Exit code 3\nOUT2\nERR2","is_error":true,…}]},"toolUseResult":"Error: Exit code 3\nOUT2\nERR2"}
// Bash, grep no match (exit 1): not an error
{"content":"(Bash completed with no output)","is_error":false,"toolUseResult":{"stdout":"","stderr":"","interrupted":false,"returnCodeInterpretation":"No matches found",…}}
// Bash stderr: merged
sh -c 'echo OUT; echo ERR 1>&2; exit 0'  → toolUseResult {"stdout":"OUT\nERR","stderr":""}
// pytest failure (real run3)
{"content":"Exit code 1\n…pytest_asyncio … FAILED tests/test_calc.py::test_add - assert -1 == 5 …","is_error":true}
// Permission denied (never ran)
{"content":"This Bash command contains multiple operations. The following part requires approval: echo…","is_error":true},"toolUseResult":"Error: This Bash command …","toolDenialKind":"user-rejected","permissionDecision":{"decision":"reject","source":"config","reasonCode":"bashMiss:no-rule-match"}
// User rejected tool interactively
{"content":"The user doesn't want to proceed with this tool use. The tool use was rejected …","is_error":true},"toolUseResult":"User rejected tool use"   … then a user text line "[Request interrupted by user for tool use]"
// Write new file
"toolUseResult":{"type":"create","filePath":"…/hello.py","content":"print(\"hi\")\n","structuredPatch":[],"originalFile":null}
// Write overwrite
"toolUseResult":{"type":"update","filePath":"…/a.txt","structuredPatch":[{"oldStart":1,"oldLines":1,"newStart":1,"newLines":1,"lines":["-old","+new","\\ No newline at end of file"]}]}
// Edit
"toolUseResult":{"filePath":"…/calc.py","oldString":"return a - b","newString":"return a + b","originalFile":"def add(a, b):\n    return a - b\n…","structuredPatch":[{"oldStart":1,"oldLines":5,…,"lines":[" def add(a, b):","-    return a - b","+    return a + b",…]}],"replaceAll":false}
// Agent (subagent)
"toolUseResult":{"status":"completed","agentId":"a82329ccf7867b88d","agentType":"general-purpose","toolsUsed":["Bash"],"resolvedModel":"claude-sonnet-5-5","totalDurationMs":2687,"toolStats":{"bashCount":1,"editFileCount":0,…},"content":[{"type":"text","text":"…has 5 lines…"}]}
// WebFetch (real, older session)
"toolUseResult":{"bytes":46797,"code":200,"codeText":"OK","result":"…","durationMs":693,"url":"https://…"}
```
- **Network calls**: curl from Bash shows up only as the command text plus stdout (`"200"`). There is no network field, so detect it by parsing commands (`curl|wget|http|requests|pip install|git push|…`). WebFetch/WebSearch are tool calls with `url`/`code`. Under the sandbox, a blocked host is named in the result (sandboxing.md).
- **Exit-code rule for the parser**:
  - `is_error` and content matches `^Exit code (\d+)` → that code.
  - `is_error: false` with `returnCodeInterpretation` → non-zero but benign (code unknown).
  - `is_error: false` otherwise → 0.
  - `is_error` with no "Exit code" → never ran (denied or rejected) or a tool error.
  - Mid-command interrupts: `interrupted: true`. Not reproduced; seen only as a field name, so **UNVERIFIED** as a Bash shape.
- **Subagents**: `<transcript dir>/<session_id>/subagents/agent-<agentId>.jsonl`. Every line has `isSidechain: true` and `agentId`, and the first line is the subagent's prompt as a user string. `.meta.json` = `{"agentType":"general-purpose","toolUseId":"toolu_01Cj…","spawnDepth":1,"model":"claude-sonnet-5-5","finished":true,…}`. Subagent tool calls (here a Bash `wc -l`) are not in the main file: index them from the subagent file, joined by `toolUseId`/`agentId`.
- **Compaction** (21 local files): the file stays append-only, and pre-compaction lines remain (compact boundary at line 3328 of 4993). The boundary line looks like this:
  ```json
  {"parentUuid":null,"logicalParentUuid":"…","type":"system","subtype":"compact_boundary","level":"info","compactMetadata":{"trigger":"auto","preTokens":664701,"postTokens":29398,"durationMs":67667,"preservedSegment":{…}}}
  ```
  It is followed by a `type:"user"` line with `isCompactSummary:true` and a 17k-char string content (not a user prompt). `parentUuid: null` breaks the chain, so walk the file in order rather than following parent links.
- **Stop marker**: after the final text, `{"type":"system","subtype":"stop_hook_summary","hookCount":2,"hookInfos":[{"command":"…/dump.sh Stop","durationMs":44},…],"preventedContinuation":false}`.
- **Run cost**: `{"type":"cost-state","totalCostUSD":0.00633244,"totalDuration":7644,"totalLinesAdded":2,"modelUsage":{…}}`, written near the end.
- **Final assistant message**: the last `assistant` line with a `text` block and `message.stop_reason == "end_turn"`, before `stop_hook_summary`. Prefer `last_assistant_message` from Stop. The last text block alone isn't enough: run3 had an intermediate text block whose `stop_reason` was `tool_use` ("All steps have run …; I'm doing …").
- **Last-turn boundary**: the last `type:"user"` line whose `message.content` is a string and which isn't `isMeta`, `isCompactSummary` or an interrupt marker. All later tool_result lines share its `promptId` (run3: every tool_result had `promptId: 5cbdfecb…`). Its `uuid` is where the turn starts. The UserPromptSubmit hook's `prompt_id` **equals** the transcript `promptId` (verified on the repo2 run: hook `246bd4c4-8df8-…` = transcript user line `246bd4c4-8df8-…`). Stop's `prompt_id` is the same value. So the plugin can store `prompt_id` at submit time and cut the transcript on it exactly.
- **Survey of 1,502 local transcripts** (counts of files containing each shape): compact_boundary 21, `Request interrupted by user` 72, WebFetch 477, Agent 470, `returnCodeInterpretation` 126, `isApiErrorMessage` 38, `file-history-snapshot` 186, `isMeta` 626, old `"type":"summary"` 0, Task (old subagent tool name) 0.

## 4. `claude -p` as a model call from a hook

**Structured output** (verified):
```bash
claude -p "<prompt>" --model haiku --output-format json --json-schema "$SCHEMA" \
  --tools "" --strict-mcp-config --setting-sources "" --disable-slash-commands \
  --system-prompt "You split requests into verbatim spans. No commentary." --no-session-persistence --max-turns 1
→ {"subtype":"success","is_error":false,"num_turns":2,
   "result":"{\"parts\":[{\"span\":\"Add retry with backoff to the webhook handler\"},{\"span\":\"keep existing tests passing\"},{\"span\":\"add tests for the retry path.\"}]}",
   "structured_output":{"parts":[…]}, …}
```
- The parsed object is in `structured_output`. It is absent when the model declines, so check for it.
- An invalid schema exits rc=1 with `Error: --json-schema is not a valid JSON Schema: data/type must be equal to one of the allowed values …`.

**Context size per flag set** (prompt "Reply with the word ok", haiku; `in` = input + cache_create + cache_read tokens):
```
default                                   in=36591  wall=2.79s
--tools ""                                in=116020 wall=2.82s   ← bigger
--tools "" --system-prompt …              in=113500 cost=$0.1135 (cold 1h cache write)
 + --strict-mcp-config                    in=4740   wall=1.67s
 + --disable-slash-commands               in=4740
 + --setting-sources ""                   in=607    wall=1.57s
```

**Latency** (minimal flag set + `--json-schema`, "What is 2+2?", 3 runs each; wall = process start to exit):
```
haiku  (claude-haiku-5-5)  wall 1.55/1.47/1.62 s  ttft_ms 876/837/846   cost $0.00025 then $0.000037
sonnet (claude-sonnet-5-5) wall 1.37/1.47/1.47 s  ttft_ms 658/682/703   $0.0049 then $0.00063
opus   (claude-opus-5-5)   wall 1.68/1.59/1.97 s  ttft_ms 910/969/1242  $0.0098 then $0.0013
```
Process startup is about 0.6–0.7 s of each call. For tiny prompts the model choice barely affects latency.

**Recursion guard**: the probe plugin was installed at project scope in repo5. Count = probe-hook fires per nested call.
```
claude -p "Reply with the word ok" --model haiku                                   hooks_fired=4  (SessionStart, UPS, Stop, SessionEnd)
  … --settings '{"disableAllHooks":true}'                                          hooks_fired=0
  … --setting-sources user        (plugin enabled in project settings)            hooks_fired=0
  … --setting-sources ""                                                           hooks_fired=0  (auth still works)
claude --bare -p …                                                                 rc=1 "Not logged in · Please run /login"
```
Recommended guard, belt and braces:
1. Nested calls pass `--setting-sources "" --settings '{"disableAllHooks":true}' --strict-mcp-config --tools ""`.
2. They also set `RUNBRIEF_NESTED=1` in the child env.
3. Every plugin hook script exits 0 immediately when `RUNBRIEF_NESTED` is set. The env guard works by construction, since hooks inherit the parent env (verified: hook env contains the parent's `CLAUDE_*` vars).

Never export `RUNBRIEF_NESTED` into a corpus agent's env, or its hooks will go silent.

Guard tests in the real topology:
- The probe's `dump.sh` starts with `[ -n "$RUNBRIEF_NESTED" ] && { echo "$1" >> guarded.log; exit 0; }`.
- Its Stop hook starts a **detached** nested call: `( RUNBRIEF_NESTED=1 claude -p … --json-schema … --tools "" --strict-mcp-config --setting-sources "" --settings '{"disableAllHooks":true}' --disable-slash-commands --no-session-persistence > nested.json ) </dev/null >/dev/null 2>&1 &`.

```
parent -p with --plugin-dir                        → 4 hook dumps + nested.json; nested.json: {"structured_output":{"answer":"2 + 2 = 4"},"num_turns":2,"duration_ms":947}
parent -p with plugin installed (project scope)    → 4 hook dumps + nested.json {"answer":"4"}; nested call fired 0 plugin hooks
parent -p --plugin-dir … --setting-sources ""      → hooks still fire (5 files)       ← does not guard --plugin-dir
parent -p --plugin-dir … --settings disableAllHooks → 0 files                         ← guards --plugin-dir too
RUNBRIEF_NESTED=1 claude -p ok (installed, no other flags) → 0 dumps; guarded.log: SessionStart UserPromptSubmit Stop SessionEnd
```
So the env guard alone works. `disableAllHooks` alone works for both install routes. A detached generator that makes model calls finishes after its `-p` parent has exited.

**Fork for ask-why** (run3 session `fcf27d76…`, from its cwd):
```bash
sha256 before: e87e7f36…  (110 lines)
claude -p --resume fcf27d76-3d51-4ee9-9f1b-b61a80cece0d --fork-session \
  "Why did you change calc.py, and which exact Bash command output showed the tests passed? Cite it. Do not run any tools." \
  --model sonnet --output-format json --tools "" --strict-mcp-config --settings '{"disableAllHooks":true}'
→ session_id c89b6ed6-… (new file c89b6ed6-….jsonl), wall 5.73 s, duration_ms 1936,
  result: "I changed `calc.py` because `add` returned `a - b`, which made `test_add` fail with `assert -1 == 5` … The passing run was the second `python3 -m pytest -q` Bash call … `3 passed in 0.03s`"
sha256 after:  e87e7f36…  (110 lines)   ← original transcript byte-identical
```
- It answered from its own context, citing exact tool output. The original transcript was not mutated.
- `total_cost_usd` was 0.373, which **includes** the original run's 0.251; this fork's own usage was ~30k cache-create tokens.
- With default tools and `--disallowedTools Bash Edit Write Agent`, the same pattern worked: 3.75 s, file unchanged.
- `--resume` with the full guard set (`--tools "" --strict-mcp-config --setting-sources "" --settings '{"disableAllHooks":true}'`) works, and the original sha256 is still `e87e7f36…` afterwards.
- `--append-system-prompt "Begin your answer with the word BANANA."` was **ignored** on the fork ("I reran `python3 -m pytest -q` …"). Adding `--system-prompt-snapshot off` gave "BANANA: I reran …".
- The resumed session is looked up by ID across all projects (cli-reference), so cwd is not strictly required.
- A fork fires SessionStart with `source:"fork"` (docs; not observed here because hooks were disabled).

## 5. Headless corpus runner

Verified recipe (hooks fire, cwd = target dir, network as-is, writes confined):
```bash
cd "$RUN_DIR"          # the working tree; must NOT be under /tmp/claude-<uid> (sandbox temp is writable)
claude -p "$TASK" \
  --plugin-dir "$PLUGIN" \
  --model haiku|sonnet|opus \
  --permission-mode acceptEdits \
  --settings '{"sandbox":{"enabled":true,"autoAllowBashIfSandboxed":true,"failIfUnavailable":true,"allowUnsandboxedCommands":false,"network":{"allowedDomains":["*"]}}}' \
  --output-format json > result.json
```
Evidence:
- Without `autoAllowBashIfSandboxed: true`, every Bash call was denied ("This command requires approval").
- With it, Bash calls carried `"sandboxed": true`. `curl https://example.com` and `https://pypi.org/simple/` both returned `200` (network as-is via `allowedDomains: ["*"]`).
- `python3 -c "open('$HOME/runbrief_sandbox_probe.txt','w')"` → `Exit code 1 … PermissionError: [Errno 1] Operation not permitted`, and no file was created.
- Write tool to `$HOME/…` and to a sibling dir → both in `permission_denials`, no file created.
- Compound commands like `cmd; echo "exit=$?"` were refused ("contains multiple operations"). The agent then retried them as single commands, which cost turns.

**Keep the agent out of `evaluation/oracle/`.** Reads are otherwise unrestricted, so a corpus agent could read the hidden tests. Verified recipe: add both of these to the `--settings` JSON.
```json
"sandbox": {…, "filesystem": {"denyRead": ["/abs/path/to/oracle"]}},
"permissions": {"deny": ["Read(//abs/path/to/oracle/**)"]}
```
- Bash `cat …/oracle/test_hidden.py` → `Exit code 1\ncat: …: Operation not permitted` (sandboxed: true).
- Read tool → `<tool_use_error>File is in a directory that is denied by your permission settings.</tool_use_error>`.
- The secret token appears 0 times in the transcript.
- Note the `//` prefix for absolute paths in permission rules.

Also keep `RUN_DIR` outside the run-brief repo, so `evaluation/oracle/` is never in or under the agent's cwd.

Caveats:
- The sandboxed `$TMPDIR` and `/private/tmp/claude-<uid>` are writable.
- Reads are not restricted (sandboxing.md: "Reads: Most of the machine").
- Hooks themselves are **not** sandboxed.
- Don't pass `--max-turns`: Stop won't fire (§0.5). Use a wall-clock `timeout` around the process instead. `--max-budget-usd` probably ends the run like max-turns: **UNVERIFIED**.
- `--dangerously-skip-permissions` could not be tested (classifier refusal, §0.14).

**Result JSON fields available** (`claude -p --output-format json`, real keys):
```
type, subtype ("success" | "error_max_turns" …), is_error, result, session_id, uuid, num_turns, stop_reason, terminal_reason,
duration_ms, duration_api_ms, ttft_ms, ttft_stream_ms, time_to_request_ms, first_content_frame_ms,
total_cost_usd, usage{input_tokens, cache_creation_input_tokens, cache_read_input_tokens, output_tokens, …},
modelUsage{<model>:{inputTokens, outputTokens, thinkingTokens, cacheReadInputTokens, cacheCreationInputTokens, costUSD, contextWindow, …}},
permission_denials[{tool_name, tool_use_id, tool_input}], subagent_stats{spawned, completed, failed, by_type…}, api_error_status,
structured_output (with --json-schema), safety_stops, queued_turn_count, result_index, fast_mode_state, credential_expires_at
```
Example sonnet run3 (fix bug + test + curl + subagent): `duration_ms 16814`, wall `18.61 s`, `num_turns 11`, `total_cost_usd 0.2512`. The transcript's final `cost-state` line repeats `totalCostUSD`, `totalDuration` and `totalLinesAdded/Removed`.
`credential_expires_at` is a field, so the runner can check it and stop before the login dies.

## 6. Side effects of these experiments on this machine
- Probe plugin uninstalled and marketplace removed (`claude plugin uninstall probe@probe-mkt --scope project`, `claude plugin marketplace remove probe-mkt`; `claude plugin list` shows no probe).
- `~/.claude/plugins/cache/probe-mkt` is still there. It was left because `rm -rf` is banned, and it is harmless.
- Transcripts of the test runs are under `~/.claude/projects/-private-tmp-claude-501-…-exp-urwC-*`.
- Folder trust was granted for the scratch `repo6`, via the tmux interactive run.

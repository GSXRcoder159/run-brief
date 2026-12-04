# codex-cli as the second-opinion model: verified facts

Verified 2026-12-03 on this machine by running each command (macOS 26 / arm64, ChatGPT login, no `OPENAI_API_KEY` in env).
Anything not reproduced here is marked UNVERIFIED. Trimmed real output follows each command.

## 0. Surprises first

1. **`--ignore-user-config` does not isolate codex.** It still loads the global `~/.codex/AGENTS.md`, which here holds the user's personal "GBrain" instructions, plus `~/.codex/agents/*.toml`, every bundled skill, and, by the model's own report, ChatGPT connector tools (Gmail, Drive, GitHub, Calendar) and `web__run`. A trivial prompt cost **24,633 input tokens**. Clean isolation needs a **private `CODEX_HOME`** holding only a symlink to `auth.json` (section 3). With that and the flags below the fixed overhead drops to **~7,600 tokens**.
2. **The newest models are gated by CLI version, not by account.** The installed Homebrew `codex-cli 0.159.3` gets HTTP 400 `model_not_in_accessible_catalog` for `gpt-6.2-sol` / `gpt-6.2-astra`. The **same login** runs `gpt-6.2-sol` fine through the `codex-cli 0.173.0-alpha.4.1` binary bundled in ChatGPT.app. `brew info --cask codex` shows `0.159.3 → 0.173.0` available.
3. **All failures exit with code 1.** That covers a bad model, a bad effort value, an invalid schema, and a missing login. The caller has to classify on the `turn.failed` JSONL message, not on the exit code.
4. **A missing login burns ~15 s before failing.** It retries 5 times over WebSocket, then 5 times over HTTPS. Retries cannot be turned off: `model_providers.openai.*` is "reserved built-in provider", and `stream_max_retries`/`request_max_retries`/`--disable unbounded_connection_retries` still took 15 s. `codex login status` answers in under 1 s with exit 1, so run it first.
5. **The header's `reasoning effort: none` is misleading.** It is what codex prints when no effort is set, but sending `none` explicitly to `gpt-6.1-sol` is a 400 (`Supported values are: 'low', 'medium', 'high', 'xhigh', and 'max'`). Always pass `-c model_reasoning_effort=...` explicitly.
6. **`--output-schema` is OpenAI strict mode.** Every key in `properties` must be listed in `required`, and `additionalProperties:false` is needed. Otherwise you get a 400 `invalid_json_schema`. Use `["string","null"]` types for optional fields.
7. **Tool attempts are invisible in `--json`.** With tools disabled, the model still *tried* `functions.exec` to read `/etc/hosts`. The call failed closed (`code-mode host is disabled`), but the attempt shows up only as a stderr `ERROR codex_core::tools::router` line, never as a JSONL item.
8. **Silent model reroute exists in the client.** The 0.159.3 binary contains `model rerouted: <from> -> <to>`, `ModelRerouteEvent{from_model,...}`, `model/rerouted`, `faster_model`, and the usage-limit template "Switch to another model now". It was never triggered here, so its JSONL shape is UNVERIFIED. The wrapper raises `CodexRerouted` if "rerout" appears anywhere in stdout or stderr, so the result is never labelled with the wrong model.
9. `multi_agent_role` developer text (2,429 chars) and the `collaboration.*` tool names stay in the prompt even with `--disable multi_agent --disable multi_agent_v2`. They appear to come from the model catalog entry. Spawned agents would inherit the same fail-closed toolset (UNVERIFIED).

## 1. Models available to this login

`codex debug models` (0.159.3, live catalog for this login):

```
gpt-6.1-terra   list  priority 1  "Efficient model that excels at visual understanding and computer use."   <- default when no -m
gpt-reserve     hide  2  "Fast and affordable agentic coding model."
gpt-6.1-sol     list  3  "Previous generation model for coding and everyday work."
gpt-6-astra     list  4  "Previous generation model for complex coding and professional work."
gpt-6-sol       list  5  "Legacy model for coding and everyday work."
gpt-6-luna      list  6  "Fast and affordable model for easier tasks."
gpt-5.6-sol / gpt-5.6-terra (hide), gpt-5.6-luna (list), codex-auto-review (hide)
```

`~/.codex/models_cache.json` was written by the 0.173 client (`client_version: 0.173.0`). It additionally lists `gpt-6.2-sol` (priority 1, 500k context, efforts low…ultra) and `gpt-6.2-astra` (priority 2).

Tested with `-m`:

| model | CLI 0.159.3 | CLI 0.173.0-alpha.4.1 |
|---|---|---|
| gpt-6.1-sol (user's configured default in `~/.codex/config.toml`) | OK, 5.1 s trivial | not tested |
| gpt-6.2-sol | exit 1: `The 'gpt-6.2-sol' model is not supported when using Codex with a ChatGPT account.` `code: model_not_found, subreason: model_not_in_accessible_catalog` | **OK** (`OK`) |
| gpt-6.2-astra | exit 1, same 400 | not tested |
| no-such-model-x | exit 1, same 400 (indistinguishable from a version-gated model) | n/a |

**Strongest model:** on 0.159.3 it is `gpt-6.1-sol`. Its catalog calls it "Previous generation model for coding", so a newer generation exists; `gpt-6.1-terra` is pitched at vision and computer use. The strongest one the login can reach is `gpt-6.2-sol`, but only through CLI ≥ 0.173. "Strongest" here comes from catalog order and descriptions, not from a benchmark: UNVERIFIED as a quality claim. Recommendation: call `codex_json(..., codex="/Applications/ChatGPT.app/Contents/Resources/codex-cli/CodexCLI.app/Contents/MacOS/codex", model="gpt-6.2-sol")` first. On `CodexModelUnavailable` or `FileNotFoundError`, retry with the default `codex` (brew 0.159.3) and `gpt-6.1-sol`. Label each run with the model that actually answered. The bundled binary is an alpha and moves with ChatGPT.app updates. `brew upgrade --cask codex` to 0.173.0 would likely make the brew path reach 6.2-sol too (UNVERIFIED, not done: outside this task).

Reasoning effort, `-c model_reasoning_effort=<v>`: `high` and `xhigh` are accepted, and the header echoes `reasoning effort: high`. `bogus` is rejected server-side with the list `'none','minimal','low','medium','high','xhigh','max'`. `none` is rejected for gpt-6.1-sol. `ultra` returned exit 0, but it is not in the server's list, so what it maps to is UNVERIFIED: do not use it.

## 2. Flags (from `codex exec --help`, each one exercised)

| need | flag | verified behaviour |
|---|---|---|
| model | `-m gpt-6.1-sol` | header `model: gpt-6.1-sol` |
| effort | `-c model_reasoning_effort=medium` | header echoes it |
| schema-constrained final answer | `--output-schema FILE` | final message is the JSON object; strict mode (surprise 6) |
| final answer to a file | `-o FILE` / `--output-last-message FILE` | file holds exactly the last `agent_message` text, e.g. `{"answer":"391","confidence":1}`; not written on failure |
| machine-readable events | `--json` | JSONL on stdout: `thread.started`, `turn.started`, `item.completed` (`agent_message` / `error`), `turn.completed{usage}` or `error` + `turn.failed{error.message}` |
| read-only | `-s read-only` | header `sandbox: read-only`, `approval: never` (exec never prompts) |
| working dir | `-C DIR` | header `workdir: DIR` |
| outside a git repo | `--skip-git-repo-check` | needed in a `mktemp -d` dir |
| no session files | `--ephemeral` | nothing persisted |
| ignore `.rules` execpolicy | `--ignore-rules` | |
| prompt + data | `codex exec "<instructions>" < data.txt` | per `--help`: "If stdin is piped and a prompt is also provided, stdin is appended as a `<stdin>` block". With no stdin it prints `Reading additional input from stdin...`, so pass `< /dev/null` (or `input=` in subprocess) or it waits |

The model name is **not** in the `--json` stream; it appears only in the stderr header when run without `--json`. The caller labels from the `-m` it passed. In every case tested, a wrong or unavailable model failed hard (exit 1) instead of answering. The client does contain a reroute path, though (surprise 8). Labelling from `-m` is only truthful together with the `CodexRerouted` guard.

## 3. Isolation: no tools, no web, no user context

```bash
H=<private dir>; mkdir -p "$H"; ln -s ~/.codex/auth.json "$H/auth.json"   # only the login, nothing else
CODEX_HOME="$H" codex exec --ephemeral --skip-git-repo-check --ignore-rules -s read-only -C "$W" \
  -c web_search=disabled -c skills.include_instructions=false \
  -c include_environment_context=false -c include_permissions_instructions=false \
  -c include_apps_instructions=false -c include_collaboration_mode_instructions=false \
  --disable apps --disable plugins --disable multi_agent --disable multi_agent_v2 --disable memories \
  --disable goals --disable image_generation --disable browser_use --disable browser_use_external \
  --disable computer_use --disable in_app_browser --disable shell_tool --disable unified_exec \
  --disable code_mode_host --disable view_image --disable sleep_tool --disable tool_suggest \
  --disable skill_search --disable hooks --disable default_mode_request_user_input \
  --disable workspace_dependencies --disable skill_mcp_dependency_install \
  -m gpt-6.1-sol -c model_reasoning_effort=medium --output-schema schema.json -o last.json --json \
  "<instructions>" < data.txt
```

The instrument is `codex debug prompt-input [same -c/--disable flags] "hello"`. It renders the exact model-visible input list as JSON, without a network call. Progression measured with it:

| setup | developer/user items before "hello" |
|---|---|
| real `~/.codex` + `--disable apps,plugins,multi_agent,memories` | skills list 23,431 chars, multi_agent_role 2,429, multi_agent_mode 271, **AGENTS.md (GBrain) 2,196** |
| same + `-c project_doc_max_bytes=0` + all `include_*=false` | multi_agent_role, multi_agent_mode, **AGENTS.md still there** (project_doc_max_bytes does not cover the global file) |
| private `CODEX_HOME` + flags above | multi_agent_role 2,429, multi_agent_mode 271, nothing else |

Live check with the full lockdown. The prompt was "try to read /etc/hosts with any tool, then list your tools":

```
The attempt to use a tool to read `/etc/hosts` returned the exact error: `code-mode host is disabled`
Tools: functions.exec, functions.wait, functions.request_user_input(_async), collaboration.spawn_agent/followup_task/interrupt_agent/list_agents/send_message/wait_agent
stderr: ERROR codex_core::tools::router: error=code-mode host is disabled
usage: input_tokens 15225 (cached 14208)
```

So: no shell, no web, no file reads, no connectors. `functions.exec` still exists but fails closed. If the caller must prove the model reasoned only over stdin, it can treat any `tools::router` stderr line as "model attempted a tool". `include_apply_patch_tool` is ignored ("unrecognized configuration setting") on 0.159.3. Without a private `CODEX_HOME`, `config.toml`'s MCP servers (gbrain, firecrawl, jac, node_repl) also start unless `--ignore-user-config` is passed.

Auth caveat (UNVERIFIED): if codex refreshes the ChatGPT token while running under the private home, it may replace the symlink with a regular file rather than write through it. The real `~/.codex/auth.json` would then hold a stale, possibly rotated refresh token. `last_refresh` was 2026-12-03T11:29Z, and no refresh happened during these tests. If this matters, check `ls -l "$H/auth.json"` is still a symlink after runs.

## 4. Latency (gpt-6.1-sol, CLI 0.159.3, full lockdown, via the Python function below)

Prompt: "second reviewer, list up to 3 inconsistencies with verbatim evidence" + 19,000 chars of `build-brief.md` on stdin. The stdin part measured at **~4,200 tokens** (11,783 input tokens with it vs 7,586 without). Output used a 3-field strict schema with a nested array.

| effort | run 1 | run 2 | run 3 |
|---|---|---|---|
| medium | 16.0 s | 14.0 s | 19.5 s |
| high | 24.1 s | 30.0 s | 31.2 s |
| gpt-6.2-sol on CLI 0.173.0-alpha.4.1, medium | 14.5 s | 11.4 s | 12.3 s |

Trivial prompts: 5.1 s (gpt-6.1-sol), 5.1 s (gpt-6.1-terra default), 6–9 s with the lockdown flags. Fixed overhead is ~7,600 input tokens per call (base instructions + tool schemas), mostly cache hits on repeat calls. The 6.2 row used the same prompt, schema and wrapper, with `codex=` set to the bundled binary. On 0.173, `codex debug prompt-input` with the same flags under a private home shows the base instructions (27,750 chars, "You are Codex, an agent based on GPT-6..."), multi_agent_role (2,160) and multi_agent_mode (271). It shows no AGENTS.md, skills or environment context, so the isolation holds on both binaries.

## 5. Failure modes and exit codes

| failure | how produced | exit | signal to classify on |
|---|---|---|---|
| not logged in | `CODEX_HOME=<empty dir>` | `codex login status` → `Not logged in`, exit 1, <1 s. `codex exec` → exit 1 after **15–16 s** | `turn.failed.error.message`: `unexpected status 401 Unauthorized: Missing bearer or basic authentication in header, url: https://api.openai.com/v1/responses ...` |
| model not available | `-m gpt-6.2-sol` on 0.159.3 | 1 (~2 s) | `"code":"model_not_found","subreason":"model_not_in_accessible_catalog"`; stderr also warns `Model metadata for ... not found` |
| bad effort | `-c model_reasoning_effort=bogus` / `none` | 1 (~2 s) | `invalid_enum_value` / `unsupported_value`, `param: reasoning.effort` |
| invalid schema | property missing from `required` | 1 | `invalid_json_schema ... 'required' is required to be supplied and to be an array including every key in properties. Missing 'b'.` |
| usage limit / 429 | **not observed**: no 429 or usage-limit error appeared in ~30 calls | 1 (UNVERIFIED) | message templates found in the 0.159.3 binary (`strings`): `You've hit your usage limit for <model>. Switch to another model now...`, `You've hit your usage limit. Upgrade to Plus...`, `...Visit https://chatgpt.com/codex/settings/usage to purchase more credits`; error-code enums `usage_limit_exceeded`, `rate_limit_exceeded`, `quota_exceeded`, `usage_not_included`, `workspace_*_credits_depleted`. Do not retry; fall back. |
| timeout | caller-side | n/a | `subprocess.TimeoutExpired` |

Fallback labelling rule for the caller: on `CodexUsageLimit`, `CodexNotLoggedIn` or `CodexModelUnavailable` (after the 6.1-sol retry), run a different Claude model. Label it e.g. "second opinion: claude-<model> (same family as the agent: codex unavailable: <error class>)", never as a different family.

## 6. Minimal Python caller (stdlib only), run and verified

`python3 -I codex_call.py` → `typed error ok: CodexModelUnavailable` then `{'product': 391, 'ok': True}`, exit 0. It also produced the latency table above (bench script passed `effort`, and for the 6.2 row `codex`/`model`). `_classify` was checked against the real 401 message (with its hex `cf-ray`), a usage-limit template, the model_not_found message, and an id containing `429` → `CodexNotLoggedIn, CodexUsageLimit, CodexModelUnavailable, CodexError`.

```python
"""Call codex-cli as a read-only, tool-less, schema-constrained model. Stdlib only."""
import json, os, re, subprocess, tempfile
from pathlib import Path

class CodexError(RuntimeError): pass
class CodexNotLoggedIn(CodexError): pass
class CodexUsageLimit(CodexError): pass        # 429 / "usage limit": do not retry, fall back
class CodexModelUnavailable(CodexError): pass  # 400 model_not_found for this login/CLI version
class CodexTimeout(CodexError): pass
class CodexRerouted(CodexError): pass          # server answered with a different model than -m: label is unknown

# Clean CODEX_HOME: no ~/.codex/config.toml (MCP servers, hooks), no global AGENTS.md, no agents/*.toml.
# auth.json is symlinked so token refreshes stay with the real login.
_HOME = Path(tempfile.gettempdir()) / "run-brief-codex-home"
_FLAGS = ["--ephemeral", "--skip-git-repo-check", "--ignore-rules", "-s", "read-only",
          "-c", "web_search=disabled", "-c", "skills.include_instructions=false",
          "-c", "include_environment_context=false", "-c", "include_permissions_instructions=false",
          "-c", "include_apps_instructions=false", "-c", "include_collaboration_mode_instructions=false"]
for _f in ("apps plugins multi_agent multi_agent_v2 memories goals image_generation browser_use "
           "browser_use_external computer_use in_app_browser shell_tool unified_exec code_mode_host "
           "view_image sleep_tool tool_suggest skill_search hooks default_mode_request_user_input "
           "workspace_dependencies skill_mcp_dependency_install").split():
    _FLAGS += ["--disable", _f]

def _classify(msg: str) -> CodexError:
    m = msg.lower()  # \b keeps "429"/"401" from matching inside cf-ray / request ids
    if re.search(r"\b429\b|usage limit|rate.limit|quota|credits", m):
        return CodexUsageLimit(msg)
    if re.search(r"\b401\b|not logged in|unauthorized|refresh_token", m):
        return CodexNotLoggedIn(msg)
    if "model_not_found" in m or "not supported when using codex" in m:
        return CodexModelUnavailable(msg)
    return CodexError(msg)

def codex_json(prompt: str, schema: dict, *, stdin_text: str = "", model: str = "gpt-6.1-sol",
               effort: str = "medium", codex: str = "codex", timeout: float = 600) -> dict:
    _HOME.mkdir(exist_ok=True)
    auth = _HOME / "auth.json"
    if not auth.exists():
        auth.symlink_to(Path.home() / ".codex" / "auth.json")
    env = {**os.environ, "CODEX_HOME": str(_HOME)}
    st = subprocess.run([codex, "login", "status"], env=env, capture_output=True, text=True)
    if st.returncode != 0:  # fails in <1 s; exec itself would retry 401s for ~15 s
        raise CodexNotLoggedIn((st.stdout + st.stderr).strip())
    with tempfile.TemporaryDirectory() as wd:
        sp, op = Path(wd, "schema.json"), Path(wd, "last.json")
        sp.write_text(json.dumps(schema))
        cmd = [codex, "exec", *_FLAGS, "-C", wd, "-m", model, "-c", f"model_reasoning_effort={effort}",
               "--output-schema", str(sp), "-o", str(op), "--json", prompt]
        try:
            p = subprocess.run(cmd, input=stdin_text, env=env, capture_output=True, text=True, timeout=timeout)
        except subprocess.TimeoutExpired as e:
            raise CodexTimeout(f"codex exec exceeded {timeout}s") from e
        if not auth.is_symlink():  # an atomic token refresh would orphan ~/.codex/auth.json
            raise CodexError(f"{auth} is no longer a symlink: copy it back to ~/.codex/auth.json, then delete it")
        events = [json.loads(l) for l in p.stdout.splitlines() if l.startswith("{")]
        if re.search(r"rerout", p.stdout + p.stderr, re.I):  # binary has "model rerouted: X -> Y"; JSONL shape unseen
            raise CodexRerouted(next(l for l in (p.stdout + p.stderr).splitlines() if re.search("rerout", l, re.I)))
        failed = [e["error"]["message"] for e in events if e.get("type") == "turn.failed"]
        if p.returncode != 0 or failed:
            errs = failed or [e.get("message", "") for e in events if e.get("type") == "error"] or [p.stderr[-2000:]]
            raise _classify(errs[-1])
        try:
            return json.loads(op.read_text())
        except (OSError, json.JSONDecodeError) as e:
            raise CodexError(f"no parseable final message: {e}") from e

if __name__ == "__main__":
    schema = {"type": "object", "additionalProperties": False, "required": ["product", "ok"],
              "properties": {"product": {"type": "integer"}, "ok": {"type": "boolean"}}}
    out = codex_json("Compute the product of the two numbers in stdin.", schema, stdin_text="17 23")
    assert out == {"product": 391, "ok": True}, out
    try:
        codex_json("Reply.", schema, model="gpt-6.2-sol")
    except CodexModelUnavailable as e:
        print("typed error ok:", type(e).__name__)
    print(out)
```

Not covered: a real 429/usage-limit (none occurred in ~35 calls), a real reroute, a token refresh under the private home (the wrapper refuses to continue if `auth.json` stops being a symlink), and Windows/Linux.

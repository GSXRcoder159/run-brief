# Install the Run Brief plugin

The plugin works from a clone of this repository. Claude Code loads it in place from the clone, so keep the clone where it is. `git pull` and a new session pick up changes.

## Install (2 minutes)

Check the four prerequisites:

- [ ] Claude Code 2.1.292 or newer, logged in: `claude --version`, then `claude auth status` shows `"loggedIn": true`
- [ ] uv: `uv --version` (it installs Python 3.12 for you)
- [ ] Node 20 or newer, with npm: `node --version`
- [ ] git: `git --version`

Then, from a clone of this repository:

```sh
cd <path-to>/run-brief
uv sync
(cd web && npm ci && npm run build)
claude plugin install run-brief --marketplace ./
```

The last line adds this folder as a marketplace named `run-brief` and installs the plugin for your user, so it is on in every project. It prints `✔ Successfully installed plugin: run-brief@run-brief (scope: user)`. Start a new `claude` session to load it. Inside a session, `/plugin marketplace add <path-to>/run-brief` and then `/plugin install run-brief@run-brief` do the same thing.

**Once the team's GitHub repo exists**, replace `<team-org>` with the organisation's name:

```sh
git clone https://github.com/<team-org>/run-brief ~/run-brief
cd ~/run-brief
uv sync
(cd web && npm ci && npm run build)
claude plugin install run-brief --marketplace ./
```

`/plugin marketplace add <team-org>/run-brief` followed by `/plugin install run-brief@run-brief` also works, but it is not recommended. With that form Claude Code copies the plugin into its cache, away from any clone, so you still need the clone above for the page. You also have to run `uv tool install --editable ~/run-brief` so the hook can find the `runbrief` command, then restart your terminal and Claude Code. After an update, `plugin.json`'s `version` must change before that cached copy updates.

## Try it without installing

This loads the plugin for one session only and changes no settings:

```sh
cd <any git repository>
claude --plugin-dir <path-to>/run-brief/plugin
```

You still need the `uv sync` and web build steps above.

## Check it works

1. In any git repository, start `claude` and ask for a small change, for example *create hello.py that prints hi*. When Claude stops, the terminal shows one line that starts `Run brief is building` and ends with a link such as `http://127.0.0.1:8377/#/run/<run>`.
2. Open the link. The page shows your request at once, then fills in as the checks finish, within about a minute.
3. Open <http://127.0.0.1:8377/>. The run appears in the list.

Then, from the clone, run `uv run runbrief doctor`. It prints one line per check: `ok`, `note` or `FAIL`. Each `FAIL` line ends with `fix: <what to run>`. It exits 0 when nothing failed.

## For an agent

These steps are for an AI coding agent installing this plugin for a person. Run them in order. Step 5 has the only question you ask the person; if you cannot ask, or get no answer, treat it as no. Set `RB` to the absolute path of the clone. It should be a permanent location, because the plugin loads from there. If it is in a temporary directory, still do every step, but install nothing in step 5: tell the person to move the clone first. When a step says "expect", the output must include that text; other lines may appear too. In your report, quote one key output line for each step: the expected text where the step gives one, otherwise the version or result line.

You must not:

- pass `--dangerously-skip-permissions`, `--permission-mode bypassPermissions` or any other flag that skips permissions;
- edit any settings file (`~/.claude/settings.json`, `.claude/settings*.json`) by hand;
- install at user scope (step 5) before the person has said yes in this conversation.

1. **Prerequisites.** Run `claude --version`, `claude auth status`, `uv --version`, `node --version` and `git --version`. Expected results:
   - Claude Code is 2.1.292 or newer.
   - The output contains `"loggedIn": true`.
   - Node is v20 or newer.
   - `uv` and `git` print a version and exit 0.

   If any check fails, stop. Report which one failed, and that the person must install it or run `claude auth login`.
2. **Build.** Run `cd "$RB" && uv sync && (cd web && npm ci && npm run build)`. Then check that `test -f "$RB/web/dist/index.html"` exits 0. If either step fails, stop and report the last 20 lines of the output.
3. **Validate.** Run `claude plugin validate "$RB"`. This checks the marketplace file and, although the output names only `marketplace.json`, the `plugin.json` of the plugin it lists. Expect exit 0 and the line `✔ Validation passed`. If validation fails, stop and report the output. Do not edit the manifests.
4. **Smoke-test the hook.** This test needs no install and no model call, and writes only inside a temporary directory:
   ```sh
   T=$(mktemp -d) && git init -q "$T/repo" && git -C "$T/repo" -c user.name=t -c user.email=t@t commit -q --allow-empty -m init
   printf '{"session_id":"smoke","cwd":"%s","prompt":"x"}' "$T/repo" | RUNBRIEF_HOME="$T/home" python3 "$RB/plugin/hooks/hook.py" UserPromptSubmit
   echo hi > "$T/repo/hello.txt"
   printf '{"session_id":"smoke","cwd":"%s","last_assistant_message":"Done."}' "$T/repo" | RUNBRIEF_HOME="$T/home" RUNBRIEF_NO_BRIEF=1 python3 "$RB/plugin/hooks/hook.py" Stop
   ls "$T"/home/runs/smoke-1
   ```
   Expect the `ls` output to include `meta.json` and `repo.bundle`. If it does not, stop and report `cat "$T/home/hook.log"`. Leave `$T` in place; it is a temporary directory.
5. **Install, only after a yes.** Ask the person: *"May I install the run-brief plugin for your user? It will run on every Claude Code session in a git repository."*
   - **If yes:** run `cd "$RB" && claude plugin install run-brief --marketplace ./`. Expect `Successfully installed plugin: run-brief@run-brief`.
     - If your Claude Code is older and rejects `--marketplace`, run `claude plugin marketplace add ./` and then `claude plugin install run-brief@run-brief` instead.
     - If it fails with `already`, an earlier install exists. For example, `already added from a different source (dir:<RB>/plugin)` comes from the older `./plugin` form, which this repository no longer supports. Run `claude plugin marketplace remove run-brief`, then install again, and go on to the check below.

     Then run `claude plugin list --json`. The output must contain `"id": "run-brief@run-brief"` and `"readFromFolder": "<RB>/plugin"`, with your absolute path in place of `<RB>`. If `readFromFolder` is missing, the plugin came from GitHub and was copied. Report that, and report the `uv tool install --editable` fix from the troubleshooting table.
   - **If no, or no answer:** install nothing. Tell the person to load the plugin for one session with `claude --plugin-dir "$RB/plugin"`.
6. **Doctor.** Run `cd "$RB" && uv run runbrief doctor`.
   - A `note` line is fine. Do not run its `fix:`.
   - For a `FAIL` line, you may run its `fix:` only if it is the web build from step 2. Report every other `FAIL` line with its fix, and do not act on it.
7. **Report.** Give the person:
   - each command you ran, with its key output line;
   - whether you installed the plugin, and at which scope;
   - that a real session has not been checked. The person checks it themselves, as in "Check it works": start a new `claude` session in a git repository, ask for a small change, and look for the `Run brief is building … http://127.0.0.1:8377/#/run/…` line.

**A prompt you can give your agent:**

> Install the Run Brief plugin from `<path-to>/run-brief`, following `docs/INSTALL.md`, section "For an agent", step by step. Do not skip permissions. Do not edit my settings files. Ask me before installing at user scope. When you are done, tell me each command you ran, what it printed, and what you verified.

## Uninstall

```sh
claude plugin uninstall run-brief@run-brief
claude plugin marketplace remove run-brief
uv tool uninstall runbrief                  # only if you ran `uv tool install`
```

Runs stay in `~/.runbrief` (or `$RUNBRIEF_HOME`), so delete that folder if you no longer want them. Each repository you used keeps hidden snapshot refs under `refs/runbrief/`. To list them, run `git for-each-ref refs/runbrief`. To remove one, run `git update-ref -d <ref>`.

## Troubleshooting

`uv run runbrief doctor` checks most of these.

| What you see | Why | Fix |
|---|---|---|
| The Stop line says port 8377 is used by another program | Another program, or a run-brief server for another store, holds the port | Stop that program (`lsof -i :8377`). Or start Claude Code with another port, `RUNBRIEF_PORT=8390 claude`, and open that port |
| `Run brief did not run: this copy of the plugin has no clone next to it and no runbrief on PATH` | The marketplace was added from GitHub or a git URL, so Claude Code copied the plugin away from the clone | `uv tool install --editable <your clone>`, then restart your terminal and Claude Code. Or reinstall from the clone: `claude plugin marketplace remove run-brief`, then `cd <clone> && claude plugin install run-brief --marketplace ./` |
| The link opens a blank page or "Not Found"; doctor says `page not built` | `web/dist` was never built in the clone | `cd <clone>/web && npm ci && npm run build`, then reload the page |
| The brief says the second opinion is from "the same family as the agent" | `codex` is missing or hit its rate limit | Nothing to do: Claude answered instead, and the page says so. For a different model family, install and log in to `codex` |
| No line at all when Claude stops | The session is not in a git repository (the plugin then does nothing), the plugin is not loaded, or `python3` is missing | `git init` and commit once. Run `claude plugin list`, or pass `--plugin-dir`. Run `python3 --version` |
| No run after `claude -p --max-turns N` | Claude Code does not fire Stop when `--max-turns` ends a `-p` run (`docs/reference/context/claude-code-facts.md`, item 5) | Do not use `--max-turns` with the plugin. The next prompt starts a new run |
| `Marketplace "run-brief" is already added from a different source` | An earlier install added `<clone>/plugin`, an older form. `plugin/` no longer has a marketplace file, so that form will stop updating | `claude plugin marketplace remove run-brief`, then install again from the clone root |
| The page is from an older or a different clone | A `runbrief serve` started from another clone already holds the port, and the hook reuses any server for the same store | Stop it (`lsof -i :8377`, then `kill <pid>`). The next Stop starts one from this clone |
| Anything else | | Look in `~/.runbrief/hook.log`: every hook error and timing is written there |

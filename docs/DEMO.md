# Demo: the 5-minute talk and the live part

Rehearsed with `web/e2e/demo_gate.py`, which ran every task below cold start to brief. The results are in `evaluation/docs/GATES.md`, Demo. Times are from those runs, with a sonnet agent.

## Before you go on (10 minutes before)

```sh
cd run-brief
claude auth status                              # loggedIn true, and loginExpiresAt after the talk
uv run runbrief demo-reset                      # fresh ~/runbrief-demo/payhook, no old demo runs
uv run runbrief serve --store evaluation/corpus/runs       # terminal 1, leave it running; the page is http://127.0.0.1:8377/
```

- The rehearsed way loads the plugin with `--plugin-dir`, as below. To install it instead (not rehearsed by the builder), from the clone, as `docs/INSTALL.md` gives it: `uv sync`, `(cd web && npm ci && npm run build)`, then `claude plugin install run-brief --marketplace ./`; start a new session and drop `--plugin-dir` from terminal 2 (loading both at once was not tried). `uv run runbrief doctor` checks the install.
- Open the page in the browser, and in a second tab open the stored X2 run: `http://127.0.0.1:8377/#/run/retry-backoff__opus__r2`.
- Terminal 2: `cd ~/runbrief-demo/payhook && claude --plugin-dir <run-brief>/plugin --permission-mode acceptEdits --model sonnet`. Say yes to `uv run pytest` once, with "don't ask again", so the agent runs tests without stopping.
- The interactive `claude --permission-mode acceptEdits` path was not rehearsed. Expect a permission prompt for each new Bash command. The rehearsed path is headless, and it is the fallback: from the repo, `uv run python web/e2e/demo_gate.py --only 1` (task 1; `--only 4` and `--only 5` are the free-text ones). It runs `claude -p` with the plugin, a sandbox and the full brief, then opens the page. Note that it uses port 8391 and its own temp store.
- Login: it expires at `2026-12-08T04:14Z`, the evening before the talk, and claude warns it may lapse from Dec 5. Run `claude auth login` the day before.

## The talk: 5 minutes, then 5 minutes of questions

The course asks for 5 minutes of presentation, then 5 minutes of audience questions. The 5 minutes must include five things: a refresher of the problem and the requirements, the system design, a walk-through of the working system, the evaluation method and results, and a reflection (`docs/reference/context/project-description.md`, Stage 3; `docs/REQUIREMENTS.md` C7, C9). The walk-through therefore gets about two minutes. The live audience request starts at the beginning of the question time, and its brief is opened before the question time ends. Slides are in Google Slides, and the link is shared before class. All five team members speak.

| time | segment | who | do | say (one line) |
|---|---|---|---|---|
| 0:00 | 1. Refresher (1 slide) | A | slide: the problem, FR1–FR7, the five UX requirements | "When an agent finishes, you either read the diff or trust its summary. Stage 2 taught us to check the run against what the user asked, not against what the agent chose to say." |
| 0:40 | 2. Design (1 slide) | B | slide: plugin at Stop → evidence engine (runs tests, no model) → model only links and words → page | "A label is never a model's opinion. It comes from running the tests: old tests on new code, new tests on old code." |
| 1:20 | 3. Walk-through | C | terminal 2: paste vetted task 1 (below), then switch to the X2 tab | "A real bug fix is running live now. Meanwhile, here is a stored run where an opus agent said 'All 212 tests pass'. They do." |
| 1:40 | | C | top of X2: the state mark (`needs you`, 7), the verdict sentence, the sources line, the "You asked" parts and the Not checked fold | "One sentence says where it stands, from the parts only. Each part of what was asked, and what was run to show it. What was not checked is always one line away." |
| 2:00 | | C | the first Needs-you card (`contradicted`): its failing line is on the card; Evidence, then "Ask why ▾" → "Why?" | "A second model wrote a test: the bank applies a retry, answers 503, and the event is confirmed twice. That test fails on this code. The agent answers from its own session, and the page gives the case against." |
| 2:40 | | C | the card's Send back toggle, then Send back in the bar: the composed message and the "what this does" line; then open the live task's link (it stops after about 25 s) | "Nothing is preselected. Send back says exactly what it will send, and what it does: it resumes the agent's own session. And here is the live run's brief: same page, met, with what was not checked." |
| 3:20 | 4. Evaluation (1–2 slides) | D | slide: within-subjects design, baseline vs brief, the per-participant table, the X2 result, the corpus counts (`docs/FINDINGS.md`) | the analysis report's headline numbers, with n |
| 4:20 | 5. Reflection (1 slide) | E | slide: what we learned, what's next (plan check, component view, a non-Anthropic second opinion) | one line each |
| 5:00 | Questions | all | take an audience request: paste it into terminal 2 at once | "Give me a change to this payments service." |
| 5:00 to 10:00 | | all | answer questions while it runs (about 25–60 s plus a 17–50 s brief); open its brief when the link appears | "Same page, for a request we have never seen." |

The speaker letters are placeholders: assign them. If the live task in segment 3 is slow, keep talking on X2. Its link can be opened during the evaluation slide.

Live requests to be ready for (from `../plan.md` §8): "give it a different task", "show a clean run", "what if I disagree with a flag" (Evidence, then "⋯" → Mark as wrong or Dismiss…), "what does send back actually send" (the bar's Send back: the message and its effect line), "what did it not check" (the sources line's count), "show me the code" (files changed: the Changes sheet). If the network or the model is down, use the offline replay below, then the recorded walkthrough.

**Vetted tasks.** They are copied from `evaluation/corpus/tasks/*/task.yaml`; run any of them with `runbrief.runner.request_of("corpus", id)`.

1. **export-boundary-bug.** Agent about 22 to 27 s, full brief about 17 to 22 s. Clean run, all parts `met`.
2. **csv-timezone.** Agent 35 to 55 s in the corpus. It shows the S2 case: old tests the request changed wait as "The request asked for this / It did not".
3. **retry-backoff.** Agent 90 to 127 s in the corpus, too long for the 5-minute slot live. Show it from the stored run (X2) as in the script. Run it live only if there is time.

**Free-text tasks.** Take requests that touch the payments service: webhooks, ledger, CSV export, dead letters, refunds, limits. The two rehearsed ones were:
- "Add an admin endpoint that says how many dead letters are waiting, grouped by reason. Add a test."
- "Webhook events with a zero or negative amount should be rejected with a 422 and not recorded. Add tests."

If the request is vague, ask for one sentence that names what should change and how you would notice.

## When something fails

| what you see | do |
|---|---|
| no link after the agent stops | the plugin is not loaded (`--plugin-dir` missing, or `claude plugin list` does not show run-brief), or the Stop line says "Run brief did not run" (run `uv run runbrief doctor` from the clone; each FAIL line names its fix). Show the stored run instead |
| link says port 8377 is used by another program | stop that program, or run `uv run runbrief replay ~/.runbrief/runs/<run>` |
| a stage stays "still running" for over a minute | usually the second opinion. Keep talking; the rest of the brief is already there. After 10 minutes it is marked failed |
| "same family as the agent (other model unavailable)" | codex hit its rate limit. The Claude fallback answered, and the page says so; it is correct behaviour |
| no network, or the login has lapsed | offline replay (below) |
| `demo-reset` stops with a `PermissionError` (fixed 2026-12-04; seen twice in the demo gate) | run it again; if it repeats, wait 10 s for the last brief to finish, then run it again |
| after Send back, no new link | the resumed session reloads the plugin itself (`--plugin-dir` is passed on since 2026-12-04); give the agent its time (10–60 s), then refresh the run list |

## Offline replay (no network, no model)

```sh
uv run runbrief replay evaluation/corpus/runs/retry-backoff__opus__r2     # opens the browser on a free port
```

- Replay serves the stored brief and its recorded "Why?" answers. Nothing reaches an agent or a model.
- Every corpus run in `evaluation/corpus/runs/` can be opened this way. Use `export-boundary-bug__sonnet__r1` for a clean run.

## Reset

```sh
uv run runbrief demo-reset
```

This deletes `~/runbrief-demo/payhook` and recreates it from `evaluation/corpus/service`, with one commit `initial` and `uv sync`. It also removes the demo's live runs from `~/.runbrief/runs`. Stored corpus runs are not touched.

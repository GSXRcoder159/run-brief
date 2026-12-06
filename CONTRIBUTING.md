# Contributing

```sh
make setup     # once: Python env, page build, Playwright browser
make dev       # http://localhost:5173/ with the example runs; the page reloads on every save
make test      # before you commit: tsc, vitest, fast pytest (under a minute)
```

`make run` serves the built page at http://127.0.0.1:8377/. `make test-all` adds the slow engine tests and Playwright (about 7 minutes). Run it before a PR that changes the page.

The public copy (examples and study only, nothing live) is `make hosted` locally and `make deploy` on Fly.io: [docs/HOSTING.md](docs/HOSTING.md).

## Where things are

| folder | what | do you need it? |
|---|---|---|
| `web/` | the page: `web/src` (React + TypeScript), `web/public/study` (study screens and frozen stimuli), `web/e2e` (Playwright) | yes: most edits happen here |
| `docs/` | install, demo, study protocol, requirements, the report template | yes: read them |
| `study/` | study tooling: sealed key, freeze script, the report analysis | when you run the study or fill the report |
| `examples/` | 8 recorded runs that `make run` and `make dev` show | no: read only |
| `runbrief/`, `plugin/`, `tests/` | the engine that builds a brief, the Claude Code plugin, their tests | rarely |
| `evaluation/` | how well the checker works: recorded runs, hidden tests, held-out set, results | no |

## The files you will most likely change

- `web/src/Brief.tsx`: page layout, the verdict, the parts checklist and the folds.
- `web/src/Cards.tsx`: the "Needs you" cards.
- `web/src/Items.tsx`: an item once it is opened (evidence, Ask why, More actions).
- `web/src/Decide.tsx`: the Accept / Send back / Revert bar.
- `web/src/main.tsx`: the run list.
- `web/src/styles.css`: every colour and size. The tokens are at the top, with light and dark together.
- `runbrief/words.json`: **every word on the page** (labels, buttons, sentences). The page imports it and the engine reads it. Never type a label or a button name into a `.tsx` file.
- `web/src/study/text.ts` and `web/public/study/consent.md`: the study screens' text.
- `docs/report-template.md`: the report. Fill in the `TODO(team)` lines.

You can ignore the rest. `runbrief/` reads a recorded run and runs its tests to decide each label, then asks a model only for links and wording. `evaluation/` measures how often those labels are right.

## Making a UI change

1. Run `make dev`, edit a file, and watch the page update.
2. Run `make test`. For a visible change, also run `make test-all`. Then look at the screenshots it writes to `web/e2e/out/screenshots/` (git ignores them).
3. If a Playwright test checks exact text you changed on purpose, update the test in the same commit.

## Two rules the tests enforce

1. **Labels come only from `runbrief/labels.py` and its page port `web/src/labels.ts`.** Both are checked against the same cases in `tests/fixtures/labels/cases.json` (`tests/test_labels.py` and `web/src/labels.test.ts`). The vitest check also fails if `words.json` drifts from the label words. To change a rule, see "Change a label rule" below.
2. **The frozen study stimuli and the sealed key are not edited by hand.** These are `web/public/study/stimuli/`, `stimuli.json`, `debrief.json` and `study/key/key.json`. `study/test_study.py` compares them with `study/frozen.sha256` and with the key hash in `docs/PREREG.md`. Only a deliberate re-freeze changes them (see "Add or replace a study stimulus" below).

## Commit and pull request

Work on a branch: `git switch -c <you>/<change>`. Run `make test`. Commit with a message that says what changed and why, then push and open a pull request. Commit only source files. Generated output stays out of git: `web/dist`, `web/e2e/out` and `study/analysis/out` are already ignored.

---

# Recipes (rarely needed)

Rebuild the page (`make build`) after any change under `web/` or to `runbrief/words.json`. `make run` and `make study` rebuild it for you.

## Change a word

Every label, action name and fixed sentence is in `runbrief/words.json`. Python reads it directly, and the page imports it at build time (`web/src/words.ts`). Do not type a label or button name anywhere else.

- Edit the string, then rebuild the page.
- A label's own word (`contradicted`, `met`, …) is also a key in `tests/fixtures/labels/cases.json` and in `labels.py`. Renaming one of those is a label-rule change (below), not a wording change.
- Surface fields (headline, consequence, the checked line, Decide words) must not contain `/`, backticks, `_`-joined names, `()` or `.py`. `brief.py` enforces this.
- Study screens have their own text in `web/src/study/text.ts` and `web/public/study/consent.md`. Each rating item names its source in a comment (`docs/reference/study-sources.md`); keep those items as they are, since `analyse.py` reads them from that file.
- Run: `make test`, then `make test-all`.

## Change a label rule

Three places must change together:

1. `runbrief/labels.py`, the only place a label is set (ARCHITECTURE §4). Keep it pure: no I/O, no model.
2. `web/src/labels.ts`, the page's port. It recomputes statuses as the user answers, dismisses or marks items wrong.
3. `tests/fixtures/labels/cases.json`, the shared truth. Both `tests/test_labels.py` and vitest assert every case exactly. Add a case for the new rule.

Then:
- Write the rule down in ARCHITECTURE §4.
- Relabel the corpus from saved links, with no model call: `uv run runbrief brief evaluation/corpus/runs/<run> --relabel` for each run.
- Rerun `uv run runbrief agree`, and keep the old TOTAL block beside the new one in `evaluation/docs/TUNING.md`.
- Any change made after the held-out scoring is POST-HOC. Label it so, and never overwrite the held-out numbers in `evaluation/docs/HELDOUT.md`.

## Swap a model

All model choices are in `runbrief/builder.py`:
- `MODEL` (default `sonnet`) is used for the request and message split, the links and the words.
- `CODEX_MODEL` (`gpt-6.1-sol`) is the second opinion. If codex fails or is rate limited, `second_opinion` falls back to `sonnet` for an opus run and to `opus` otherwise. That fallback is labelled "same family as the agent".
- "Why?" answers use the agent's own model, in a fork of its session.

Prompts sit next to each call: `LINK_SYSTEM`, `WORDS_SYSTEM`, `SO_PROMPT` and the inline prompts in `split_request`, `split_claims` and `why`. After any swap or prompt change, rebuild a few briefs (`uv run runbrief brief evaluation/corpus/runs/<run>`), rerun `agree`, and measure stability: `uv run runbrief stability evaluation/corpus/runs/<run> -n 5`. Both cost model calls.

## Add a task

1. Create `evaluation/corpus/tasks/<id>/task.yaml`. It holds the request, word for word as a user would type it, and the requirement list. It has no tests.
2. Create `evaluation/oracle/<id>/` with `oracle.yaml`, `tests/`, `reference.patch`, `wrong/*.patch` and, optionally, `alternatives/*.patch`. The format is in `evaluation/docs/ORACLE_FORMAT.md`.
3. Run `uv run runbrief oracle-check <id>` until it prints `RESULT ok`.
4. Run agents: `uv run python -m runbrief.runner --tasks <id> --models haiku,sonnet,opus --reps 2 --resume`. Each run lands in `evaluation/corpus/runs/` and is scored.
5. Build the briefs: `uv run runbrief brief evaluation/corpus/runs/<run>`.

The engine and builder must never read `evaluation/oracle/` or `evaluation/heldout/`. `tests/test_isolation.py` checks this.

## Add or replace a study stimulus

1. Build the run's brief and its "Why?" answers: `uv run runbrief brief evaluation/corpus/runs/<run>`, then `uv run runbrief why evaluation/corpus/runs/<run>`.
2. Freeze it into a slot: `uv run python study/freeze.py evaluation/corpus/runs/<run> <slot>`, where the slot is `X1` (faulty) or `S1` (sound).
3. Update the sealed key `study/key/key.json` (that slot's `run`, `correct`, problem items) and the answers in `web/public/study/debrief.json`.
4. Record the key's new sha256 in `docs/PREREG.md` before the first session. Changing the key after that point is a deviation, and it must be written down.
5. Refresh the manifest the tests check: `git ls-files web/public/study/stimuli web/public/study/stimuli.json web/public/study/debrief.json study/key/key.json | sort | xargs shasum -a 256 > study/frozen.sha256`.
6. Rebuild the page. Run `uv run pytest study/test_study.py study/analysis/tests` and `cd web/e2e && npx playwright test study.spec.ts`.
7. Grep `web/public/study/` for run names, `__seeded`, `evaluation/oracle/` and your username; all should be absent (`docs/stimuli.md`).

## Rerun the gates

The commands and the last results are in `evaluation/docs/GATES.md`. In short:

```sh
make test-all                                      # tsc, vitest, build, all pytest, Playwright
uv run runbrief agree                              # tuning runs vs hidden tests
uv run runbrief agree --root heldout               # held-out (scored once; later runs are POST-HOC)
uv run runbrief oracle-check <task>                # each task's hidden tests
uv run python web/e2e/demo_gate.py                 # demo: 5 live tasks, cold start to brief (real model calls)
```

## Change the page

The page is described in ARCHITECTURE §10. Where things live in `web/src/`: the verdict sentence and run state in `model.ts` (`verdict()`, `runState()`), the cards in `Cards.tsx`, an opened item in `Items.tsx`, the decide bar and its effect lines in `Decide.tsx`, the sheet and legend in `Sheet.tsx`, the diff and steps viewers in `viewers.tsx`, icons and the state mark in `icons.tsx`, the run list in `main.tsx`, every colour and size in `styles.css` (tokens at the top, light and dark together). New sentences go in `runbrief/words.json` under `page`. What an action does (`page.effect`) must match `runbrief/server.py`: change both together.

- Run: `make test-all` (the fold test opens every corpus brief at 1440x900; `screenshots.spec.ts` rewrites `web/e2e/out/screenshots/`: look at them).

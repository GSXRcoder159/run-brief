# web/

The page: the part of Run brief you will most likely change. React + TypeScript, built with Vite.

- `src/`: the page itself. The main files are listed in `../CONTRIBUTING.md`, and `src/study/` is the study harness.
- `public/runs/`: three small fixture runs, which the tests and `npm run dev` without a server use.
- `public/study/`: the study's consent text, counterbalance table and **frozen stimuli** (do not edit them by hand).
- `e2e/`: Playwright tests: page, issues I1–I7, accessibility, the study flow. Their screenshots go to `e2e/out/`, which git ignores. `e2e/demo_gate.py` rehearses the live demo with real model calls.

Use `make dev`, `make test` and `make test-all` from the repository root. The page's words live in `../runbrief/words.json`.

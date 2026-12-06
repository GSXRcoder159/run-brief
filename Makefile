# Run brief: the commands a teammate needs. `make help` lists them.
PORT ?= 8377
API_PORT ?= 8378
STORE ?= examples
OPEN = uv run --quiet python -m webbrowser -t

.PHONY: help setup build run dev test test-all study doctor hosted deploy

help:
	@echo "make setup     install everything (Python, page, Playwright browser) and build the page"
	@echo "make run       the page with the example runs: http://127.0.0.1:$(PORT)/"
	@echo "make dev       edit web/src or runbrief/words.json and see it at once: http://localhost:5173/"
	@echo "make test      fast checks (about 40 s): tsc, vitest, pytest without the slow engine tests"
	@echo "make test-all  everything: build, all pytest, Playwright (about 7 min)"
	@echo "make study     the study as participants see it, saving to study/data/"
	@echo "make doctor    check what the Claude Code plugin needs"
	@echo "make hosted    the public hosted mode locally, examples and study only (docs/HOSTING.md)"
	@echo "make deploy    fly deploy --ha=false (read docs/HOSTING.md first)"

setup:
	uv sync
	cd web && npm ci && npm run build
	cd web/e2e && npm ci && npx playwright install chromium

build:
	cd web && npm run build

run: build
	@echo "Run brief: http://127.0.0.1:$(PORT)/  (example runs from $(STORE)/; Ctrl-C stops it)"
	uv run runbrief serve --store $(STORE) --port $(PORT)

# Vite serves web/src with hot reload and forwards /api and /runs to a runbrief server on API_PORT.
dev:
	@uv run runbrief serve --store $(STORE) --port $(API_PORT) & pid=$$!; \
	trap 'kill $$pid 2>/dev/null' EXIT INT TERM; \
	cd web && RUNBRIEF_API=http://127.0.0.1:$(API_PORT) npx vite --port 5173 --strictPort

test:
	cd web && npx tsc --noEmit && npx vitest run
	uv run pytest -q -m "not slow"

test-all:
	cd web && npx tsc --noEmit && npx vitest run && npm run build
	uv run pytest -q
	cd web/e2e && npx playwright test

# The study as participants get it (hosted mode); exports land in study/data/ (git-ignored).
study: build
	@echo "Study: http://127.0.0.1:$(PORT)/#/study?p=PILOT1  (answers saved to study/data/; docs/STUDY.md)"
	@(sleep 2; $(OPEN) "http://127.0.0.1:$(PORT)/#/study?p=PILOT1") & \
	RUNBRIEF_DATA=study/data uv run runbrief serve --hosted --port $(PORT)

doctor:
	uv run runbrief doctor

# What the Fly machine runs (docs/HOSTING.md). Study exports go to RUNBRIEF_DATA, here .hosted-data/ by default.
HOSTED_DATA ?= .hosted-data
hosted: build
	@echo "Hosted mode: http://127.0.0.1:$(PORT)/  (study exports in $(HOSTED_DATA)/)"
	RUNBRIEF_DATA=$(HOSTED_DATA) uv run runbrief serve --hosted --port $(PORT)

# --ha=false: one machine on one volume (by default fly makes a spare, and exports would split across two volumes)
deploy:
	fly deploy --ha=false

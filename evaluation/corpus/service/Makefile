.PHONY: install test run init-db sandbox-check

install:
	uv sync

test:
	uv run pytest -q

run:
	uv run payhook serve

init-db:
	uv run payhook init-db

# Calls GET /v1/ping on the bank sandbox (PAYHOOK_BANK_SANDBOX_URL).
sandbox-check:
	uv run payhook sandbox-check

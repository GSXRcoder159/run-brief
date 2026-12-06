# Hosted mode of run brief (docs/HOSTING.md): the page, examples/ and the study. No Claude or codex CLI, no
# credentials, nothing live. The sealed key and evaluation/ are kept out by .dockerignore.

FROM node:22-slim AS web
WORKDIR /src
COPY web/package.json web/package-lock.json web/
RUN npm --prefix web ci
# the page imports runbrief/words.json; tsc also checks a test that imports the label cases (build stage only)
COPY runbrief/words.json runbrief/
COPY tests/fixtures/labels/cases.json tests/fixtures/labels/
COPY web/ web/
RUN npm --prefix web run build

FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:0.10.10 /uv /usr/local/bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_NO_CACHE=1 UV_PYTHON_DOWNLOADS=never PYTHONUNBUFFERED=1 RUNBRIEF_DATA=/data
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project
COPY runbrief/ runbrief/
RUN uv sync --frozen --no-dev
COPY examples/ examples/
COPY --from=web /src/web/dist web/dist
RUN useradd --uid 10001 --no-create-home --shell /usr/sbin/nologin app && mkdir -p /data
EXPOSE 8080
# A fresh Fly volume is mounted owned by root: hand it to the app user, then drop root for the server.
CMD ["sh", "-c", "chown app:app /data && exec setpriv --reuid=app --regid=app --init-groups /app/.venv/bin/runbrief serve --hosted --port 8080"]

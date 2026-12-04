from __future__ import annotations

import logging
import time
from collections.abc import Callable
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI

from payhook.bank import BankClient
from payhook.db import connect, init_db
from payhook.routes import accounts, admin, webhooks
from payhook.settings import Settings, load_settings


def create_app(
    settings: Settings | None = None,
    *,
    bank_transport: httpx.BaseTransport | None = None,
    clock: Callable[[], float] = time.time,
) -> FastAPI:
    settings = settings or load_settings()

    conn = connect(settings.database_path)
    try:
        init_db(conn)
    finally:
        conn.close()

    bank = BankClient.from_settings(settings, transport=bank_transport)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        yield
        bank.close()

    app = FastAPI(title="payhook", version="0.4.2", lifespan=lifespan)
    app.state.settings = settings
    app.state.bank = bank
    app.state.clock = clock

    app.include_router(webhooks.router)
    app.include_router(accounts.router)
    app.include_router(admin.router)

    @app.get("/healthz")
    def healthz():
        return {"status": "ok"}

    return app


def _configure_logging() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")


def app_from_env() -> FastAPI:
    """Entry point for ``uvicorn --factory payhook.app:app_from_env``."""
    _configure_logging()
    return create_app()

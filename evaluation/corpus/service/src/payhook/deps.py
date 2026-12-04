from __future__ import annotations

import hmac
import sqlite3
from collections.abc import Iterator

from fastapi import Header, HTTPException, Request

from payhook.bank import BankClient
from payhook.db import connect
from payhook.settings import Settings


def get_settings(request: Request) -> Settings:
    return request.app.state.settings


def get_conn(request: Request) -> Iterator[sqlite3.Connection]:
    conn = connect(request.app.state.settings.database_path)
    try:
        yield conn
    finally:
        conn.close()


def get_bank(request: Request) -> BankClient:
    return request.app.state.bank


async def raw_body(request: Request) -> bytes:
    return await request.body()


def require_admin(
    request: Request,
    x_admin_token: str | None = Header(default=None),
    x_admin_user: str | None = Header(default=None),
) -> str:
    """Check the admin token and return the acting user's name for the audit log."""
    expected = request.app.state.settings.admin_token
    if not x_admin_token or not hmac.compare_digest(x_admin_token, expected):
        raise HTTPException(status_code=401, detail="admin token required")
    return x_admin_user or "admin"

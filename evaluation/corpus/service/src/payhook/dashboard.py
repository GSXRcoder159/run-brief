"""Account overview shown in the operator dashboard."""

from __future__ import annotations

import sqlite3
from typing import Any

from payhook import accounts, ledger
from payhook.money import format_amount
from payhook.timeutil import parse_utc, to_local, utc_now


def local_timestamp(stored: str, tz_name: str) -> str:
    """``"2024-03-05T14:30:00Z", "America/New_York" -> "2024-03-05T09:30:00-05:00"``."""
    return to_local(parse_utc(stored), tz_name).isoformat()


def display_timestamp(stored: str, tz_name: str) -> str:
    """Human-readable form, e.g. ``"05 Mar 2024 09:30 EST"``."""
    return to_local(parse_utc(stored), tz_name).strftime("%d %b %Y %H:%M %Z")


def build_dashboard(conn: sqlite3.Connection, account_id: str, *, limit: int = 20) -> dict[str, Any]:
    account = accounts.get_account(conn, account_id)
    tz = account.timezone
    activity = [
        {
            "event_id": event.event_id,
            "type": event.type,
            "amount": format_amount(event.amount, event.currency),
            "currency": event.currency,
            "occurred_at": local_timestamp(event.occurred_at, tz),
            "occurred_at_display": display_timestamp(event.occurred_at, tz),
        }
        for event in ledger.recent_events(conn, account.id, limit=limit)
    ]
    return {
        "account": {
            "id": account.id,
            "name": account.name,
            "currency": account.currency,
            "timezone": tz,
            "per_transaction_limit": format_amount(account.per_transaction_limit, account.currency),
        },
        "balances": [
            {"currency": currency, "balance": format_amount(amount, currency)}
            for currency, amount in ledger.balances(conn, account.id).items()
        ],
        "recent_activity": activity,
        "generated_at": to_local(utc_now(), tz).isoformat(timespec="seconds"),
    }

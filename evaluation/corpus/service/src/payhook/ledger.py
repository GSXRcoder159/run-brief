"""Recorded bank events and the per-account ledger they produce."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import datetime

from payhook.db import transaction
from payhook.events import BankEvent
from payhook.timeutil import format_utc


@dataclass(frozen=True)
class LedgerEntry:
    id: int
    account_id: str
    event_id: str
    entry_type: str
    amount: int
    currency: str
    balance_after: int
    description: str
    occurred_at: str


@dataclass(frozen=True)
class RecordedEvent:
    event_id: str
    type: str
    account_id: str
    payment_id: str
    refund_id: str | None
    amount: int
    currency: str
    occurred_at: str
    received_at: str
    bank_confirmation_id: str | None


def _entry(row: sqlite3.Row) -> LedgerEntry:
    return LedgerEntry(
        id=row["id"],
        account_id=row["account_id"],
        event_id=row["event_id"],
        entry_type=row["entry_type"],
        amount=row["amount"],
        currency=row["currency"],
        balance_after=row["balance_after"],
        description=row["description"],
        occurred_at=row["occurred_at"],
    )


def _event(row: sqlite3.Row) -> RecordedEvent:
    return RecordedEvent(
        event_id=row["event_id"],
        type=row["type"],
        account_id=row["account_id"],
        payment_id=row["payment_id"],
        refund_id=row["refund_id"],
        amount=row["amount"],
        currency=row["currency"],
        occurred_at=row["occurred_at"],
        received_at=row["received_at"],
        bank_confirmation_id=row["bank_confirmation_id"],
    )


def get_event(conn: sqlite3.Connection, event_id: str) -> RecordedEvent | None:
    row = conn.execute("SELECT * FROM events WHERE event_id = ?", (event_id,)).fetchone()
    return _event(row) if row else None


def count_events(conn: sqlite3.Connection, event_id: str | None = None) -> int:
    if event_id is None:
        return conn.execute("SELECT COUNT(*) FROM events").fetchone()[0]
    return conn.execute("SELECT COUNT(*) FROM events WHERE event_id = ?", (event_id,)).fetchone()[0]


def record_event(
    conn: sqlite3.Connection,
    event: BankEvent,
    *,
    payload: str,
    received_at: datetime,
    bank_confirmation_id: str | None = None,
) -> bool:
    """Store ``event`` and apply it to the account's balance.

    Returns False, changing nothing, if an event with the same id is already stored.
    """
    data = event.data
    occurred_at = format_utc(event.created)
    with transaction(conn):
        try:
            conn.execute(
                "INSERT INTO events (event_id, type, account_id, payment_id, refund_id, amount,"
                " currency, occurred_at, received_at, bank_confirmation_id, payload)"
                " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    event.id,
                    event.type,
                    data.account_id,
                    data.payment_id,
                    data.refund_id,
                    data.amount,
                    data.currency,
                    occurred_at,
                    format_utc(received_at),
                    bank_confirmation_id,
                    payload,
                ),
            )
        except sqlite3.IntegrityError:
            existing = conn.execute(
                "SELECT 1 FROM events WHERE event_id = ?", (event.id,)
            ).fetchone()
            if existing:
                return False
            raise

        effect = event.ledger_effect
        if effect is None:
            return True

        delta = data.amount if effect == "credit" else -data.amount
        balance = _apply_to_balance(conn, data.account_id, data.currency, delta, occurred_at)
        conn.execute(
            "INSERT INTO ledger_entries (account_id, event_id, entry_type, amount, currency,"
            " balance_after, description, occurred_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (
                data.account_id,
                event.id,
                effect,
                data.amount,
                data.currency,
                balance,
                data.description,
                occurred_at,
            ),
        )
    return True


def _apply_to_balance(
    conn: sqlite3.Connection, account_id: str, currency: str, delta: int, at: str
) -> int:
    conn.execute(
        "INSERT INTO balances (account_id, currency, balance, updated_at) VALUES (?, ?, 0, ?)"
        " ON CONFLICT (account_id, currency) DO NOTHING",
        (account_id, currency, at),
    )
    conn.execute(
        "UPDATE balances SET balance = balance + ?, updated_at = ?"
        " WHERE account_id = ? AND currency = ?",
        (delta, at, account_id, currency),
    )
    return conn.execute(
        "SELECT balance FROM balances WHERE account_id = ? AND currency = ?",
        (account_id, currency),
    ).fetchone()[0]


def get_balance(conn: sqlite3.Connection, account_id: str, currency: str) -> int:
    row = conn.execute(
        "SELECT balance FROM balances WHERE account_id = ? AND currency = ?",
        (account_id, currency),
    ).fetchone()
    return row[0] if row else 0


def balances(conn: sqlite3.Connection, account_id: str) -> dict[str, int]:
    rows = conn.execute(
        "SELECT currency, balance FROM balances WHERE account_id = ? ORDER BY currency",
        (account_id,),
    ).fetchall()
    return {row["currency"]: row["balance"] for row in rows}


def entries_for_account(conn: sqlite3.Connection, account_id: str) -> list[LedgerEntry]:
    rows = conn.execute(
        "SELECT * FROM ledger_entries WHERE account_id = ? ORDER BY occurred_at, id",
        (account_id,),
    ).fetchall()
    return [_entry(row) for row in rows]


def entries_between(
    conn: sqlite3.Connection, account_id: str, start: datetime, end: datetime
) -> list[LedgerEntry]:
    """Entries with ``start <= occurred_at < end``, oldest first."""
    rows = conn.execute(
        "SELECT * FROM ledger_entries WHERE account_id = ? AND occurred_at >= ? AND occurred_at < ?"
        " ORDER BY occurred_at, id",
        (account_id, format_utc(start), format_utc(end)),
    ).fetchall()
    return [_entry(row) for row in rows]


def recent_events(conn: sqlite3.Connection, account_id: str, limit: int = 20) -> list[RecordedEvent]:
    rows = conn.execute(
        "SELECT * FROM events WHERE account_id = ? ORDER BY occurred_at DESC, id DESC LIMIT ?",
        (account_id, limit),
    ).fetchall()
    return [_event(row) for row in rows]

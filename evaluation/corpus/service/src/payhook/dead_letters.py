"""Events we accepted (valid signature) but could not process.

An operator can inspect them, requeue one after the cause is fixed, or purge old ones.
"""

from __future__ import annotations

import sqlite3
from dataclasses import asdict, dataclass
from datetime import datetime

from payhook import audit
from payhook.bank import BankClient
from payhook.events import EventValidationError, parse_event
from payhook.processing import ProcessingError, ProcessResult, process_event
from payhook.timeutil import format_utc, utc_now


@dataclass(frozen=True)
class DeadLetter:
    id: int
    event_id: str | None
    event_type: str | None
    payload: str
    reason: str
    received_at: str
    attempts: int
    last_attempt_at: str | None

    def to_dict(self) -> dict:
        return asdict(self)


class DeadLetterNotFound(LookupError):
    pass


class RequeueFailed(Exception):
    def __init__(self, reason: str, status_code: int):
        super().__init__(reason)
        self.reason = reason
        self.status_code = status_code


def _from_row(row: sqlite3.Row) -> DeadLetter:
    return DeadLetter(**{key: row[key] for key in row.keys()})


def add(
    conn: sqlite3.Connection,
    *,
    payload: str,
    reason: str,
    event_id: str | None = None,
    event_type: str | None = None,
    received_at: datetime | None = None,
) -> int:
    cur = conn.execute(
        "INSERT INTO dead_letters (event_id, event_type, payload, reason, received_at)"
        " VALUES (?, ?, ?, ?, ?)",
        (event_id, event_type, payload, reason, format_utc(received_at or utc_now())),
    )
    return cur.lastrowid


def get(conn: sqlite3.Connection, dead_letter_id: int) -> DeadLetter:
    row = conn.execute("SELECT * FROM dead_letters WHERE id = ?", (dead_letter_id,)).fetchone()
    if row is None:
        raise DeadLetterNotFound(dead_letter_id)
    return _from_row(row)


def list_dead_letters(
    conn: sqlite3.Connection, *, limit: int = 100, offset: int = 0
) -> list[DeadLetter]:
    rows = conn.execute(
        "SELECT * FROM dead_letters ORDER BY id LIMIT ? OFFSET ?", (limit, offset)
    ).fetchall()
    return [_from_row(row) for row in rows]


def count(conn: sqlite3.Connection) -> int:
    return conn.execute("SELECT COUNT(*) FROM dead_letters").fetchone()[0]


def _record_attempt(conn: sqlite3.Connection, dead_letter_id: int, reason: str) -> None:
    conn.execute(
        "UPDATE dead_letters SET attempts = attempts + 1, last_attempt_at = ?, reason = ?"
        " WHERE id = ?",
        (format_utc(utc_now()), reason, dead_letter_id),
    )


def requeue(
    conn: sqlite3.Connection, bank: BankClient, dead_letter_id: int, *, actor: str
) -> ProcessResult:
    """Run a dead-lettered payload through processing again.

    On success the dead letter is removed. On failure it stays, with the attempt counted.
    """
    letter = get(conn, dead_letter_id)
    try:
        event = parse_event(letter.payload)
    except EventValidationError as exc:
        _record_attempt(conn, dead_letter_id, exc.reason)
        raise RequeueFailed(exc.reason, 422) from None

    try:
        result = process_event(conn, bank, event, payload=letter.payload)
    except ProcessingError as exc:
        _record_attempt(conn, dead_letter_id, exc.detail)
        raise RequeueFailed(exc.detail, exc.status_code) from None

    conn.execute("DELETE FROM dead_letters WHERE id = ?", (dead_letter_id,))
    audit.record(
        conn,
        actor=actor,
        action="dead_letter.requeued",
        subject=event.id,
        details={"dead_letter_id": dead_letter_id, "result": result.status},
    )
    return result


def purge(conn: sqlite3.Connection, *, actor: str, older_than: datetime | None = None) -> int:
    """Delete dead letters received before ``older_than`` (all of them if None)."""
    if older_than is None:
        cur = conn.execute("DELETE FROM dead_letters")
    else:
        cur = conn.execute(
            "DELETE FROM dead_letters WHERE received_at < ?", (format_utc(older_than),)
        )
    audit.record(
        conn,
        actor=actor,
        action="dead_letter.purged",
        subject="dead_letters",
        details={
            "deleted": cur.rowcount,
            "older_than": format_utc(older_than) if older_than else None,
        },
    )
    return cur.rowcount

"""CSV export of an account's ledger for a date range."""

from __future__ import annotations

import csv
import io
import sqlite3
from datetime import date, datetime, time, timezone
from typing import TextIO

from payhook import accounts, ledger
from payhook.money import format_amount

COLUMNS = [
    "entry_id",
    "event_id",
    "occurred_at",
    "type",
    "amount",
    "currency",
    "balance_after",
    "description",
]


class ExportError(ValueError):
    pass


def _day_bounds(start: date, end: date) -> tuple[datetime, datetime]:
    lower = datetime.combine(start, time.min, tzinfo=timezone.utc)
    upper = datetime.combine(end, time.min, tzinfo=timezone.utc)
    return lower, upper


def write_ledger_csv(
    conn: sqlite3.Connection, account_id: str, start: date, end: date, out: TextIO
) -> int:
    """Write ledger entries for ``account_id`` from ``start`` to ``end`` (inclusive) as CSV.

    Returns the number of rows written, not counting the header.
    """
    if end < start:
        raise ExportError("end date is before start date")
    accounts.get_account(conn, account_id)

    lower, upper = _day_bounds(start, end)
    entries = ledger.entries_between(conn, account_id, lower, upper)

    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(COLUMNS)
    for entry in entries:
        writer.writerow(
            [
                entry.id,
                entry.event_id,
                entry.occurred_at,
                entry.entry_type,
                format_amount(entry.amount, entry.currency),
                entry.currency,
                format_amount(entry.balance_after, entry.currency),
                entry.description,
            ]
        )
    return len(entries)


def export_ledger_csv(conn: sqlite3.Connection, account_id: str, start: date, end: date) -> str:
    buffer = io.StringIO()
    write_ledger_csv(conn, account_id, start, end, buffer)
    return buffer.getvalue()


def export_filename(account_id: str, start: date, end: date) -> str:
    return f"{account_id}_{start.isoformat()}_{end.isoformat()}.csv"

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager

SCHEMA = """
CREATE TABLE IF NOT EXISTS accounts (
    id                    TEXT PRIMARY KEY,
    name                  TEXT NOT NULL,
    currency              TEXT NOT NULL,
    timezone              TEXT NOT NULL DEFAULT 'UTC',
    per_transaction_limit INTEGER NOT NULL,
    created_at            TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS balances (
    account_id TEXT NOT NULL REFERENCES accounts(id),
    currency   TEXT NOT NULL,
    balance    INTEGER NOT NULL DEFAULT 0,
    updated_at TEXT NOT NULL,
    PRIMARY KEY (account_id, currency)
);

CREATE TABLE IF NOT EXISTS events (
    id                   INTEGER PRIMARY KEY AUTOINCREMENT,
    event_id             TEXT NOT NULL UNIQUE,
    type                 TEXT NOT NULL,
    account_id           TEXT NOT NULL REFERENCES accounts(id),
    payment_id           TEXT NOT NULL,
    refund_id            TEXT,
    amount               INTEGER NOT NULL,
    currency             TEXT NOT NULL,
    occurred_at          TEXT NOT NULL,
    received_at          TEXT NOT NULL,
    bank_confirmation_id TEXT,
    payload              TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS ledger_entries (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    account_id    TEXT NOT NULL REFERENCES accounts(id),
    event_id      TEXT NOT NULL REFERENCES events(event_id),
    entry_type    TEXT NOT NULL CHECK (entry_type IN ('credit', 'debit')),
    amount        INTEGER NOT NULL,
    currency      TEXT NOT NULL,
    balance_after INTEGER NOT NULL,
    description   TEXT NOT NULL DEFAULT '',
    occurred_at   TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS ledger_entries_account_time
    ON ledger_entries (account_id, occurred_at);

CREATE TABLE IF NOT EXISTS dead_letters (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    event_id        TEXT,
    event_type      TEXT,
    payload         TEXT NOT NULL,
    reason          TEXT NOT NULL,
    received_at     TEXT NOT NULL,
    attempts        INTEGER NOT NULL DEFAULT 0,
    last_attempt_at TEXT
);

CREATE TABLE IF NOT EXISTS audit_log (
    id      INTEGER PRIMARY KEY AUTOINCREMENT,
    at      TEXT NOT NULL,
    actor   TEXT NOT NULL,
    action  TEXT NOT NULL,
    subject TEXT NOT NULL,
    details TEXT NOT NULL DEFAULT '{}'
);
"""


def connect(path: str) -> sqlite3.Connection:
    conn = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA busy_timeout = 5000")
    return conn


def init_db(conn: sqlite3.Connection) -> None:
    conn.executescript(SCHEMA)


@contextmanager
def transaction(conn: sqlite3.Connection) -> Iterator[sqlite3.Connection]:
    """BEGIN IMMEDIATE ... COMMIT, rolling back if the block raises."""
    conn.execute("BEGIN IMMEDIATE")
    try:
        yield conn
    except BaseException:
        conn.execute("ROLLBACK")
        raise
    else:
        conn.execute("COMMIT")

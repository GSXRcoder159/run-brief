from __future__ import annotations

import re
import sqlite3
from dataclasses import asdict, dataclass

from payhook import audit
from payhook.db import transaction
from payhook.money import SUPPORTED_CURRENCIES
from payhook.timeutil import format_utc, is_valid_timezone, utc_now

ACCOUNT_ID_RE = re.compile(r"^acc_[a-z0-9_]{1,60}$")


class AccountError(ValueError):
    pass


class AccountNotFound(LookupError):
    pass


@dataclass(frozen=True)
class Account:
    id: str
    name: str
    currency: str
    timezone: str
    per_transaction_limit: int
    created_at: str

    def to_dict(self) -> dict:
        return asdict(self)


def _from_row(row: sqlite3.Row) -> Account:
    return Account(
        id=row["id"],
        name=row["name"],
        currency=row["currency"],
        timezone=row["timezone"],
        per_transaction_limit=row["per_transaction_limit"],
        created_at=row["created_at"],
    )


def _validate(currency: str | None, timezone: str | None, limit: int | None) -> None:
    if currency is not None and currency not in SUPPORTED_CURRENCIES:
        raise AccountError(f"unsupported currency {currency!r}")
    if timezone is not None and not is_valid_timezone(timezone):
        raise AccountError(f"unknown timezone {timezone!r}")
    if limit is not None and limit <= 0:
        raise AccountError("per_transaction_limit must be positive")


def create_account(
    conn: sqlite3.Connection,
    *,
    account_id: str,
    name: str,
    currency: str,
    per_transaction_limit: int,
    timezone: str = "UTC",
    actor: str = "system",
) -> Account:
    if not ACCOUNT_ID_RE.match(account_id):
        raise AccountError(f"invalid account id {account_id!r}")
    if not name.strip():
        raise AccountError("name must not be empty")
    _validate(currency, timezone, per_transaction_limit)

    created_at = format_utc(utc_now())
    with transaction(conn):
        try:
            conn.execute(
                "INSERT INTO accounts (id, name, currency, timezone, per_transaction_limit, created_at)"
                " VALUES (?, ?, ?, ?, ?, ?)",
                (account_id, name, currency, timezone, per_transaction_limit, created_at),
            )
        except sqlite3.IntegrityError:
            raise AccountError(f"account {account_id} already exists") from None
        conn.execute(
            "INSERT INTO balances (account_id, currency, balance, updated_at) VALUES (?, ?, 0, ?)",
            (account_id, currency, created_at),
        )
        audit.record(
            conn,
            actor=actor,
            action="account.created",
            subject=account_id,
            details={
                "currency": currency,
                "timezone": timezone,
                "per_transaction_limit": per_transaction_limit,
            },
        )
    return get_account(conn, account_id)


def find_account(conn: sqlite3.Connection, account_id: str) -> Account | None:
    row = conn.execute("SELECT * FROM accounts WHERE id = ?", (account_id,)).fetchone()
    return _from_row(row) if row else None


def get_account(conn: sqlite3.Connection, account_id: str) -> Account:
    account = find_account(conn, account_id)
    if account is None:
        raise AccountNotFound(account_id)
    return account


def list_accounts(conn: sqlite3.Connection) -> list[Account]:
    rows = conn.execute("SELECT * FROM accounts ORDER BY id").fetchall()
    return [_from_row(row) for row in rows]


def update_account(
    conn: sqlite3.Connection,
    account_id: str,
    *,
    name: str | None = None,
    timezone: str | None = None,
    per_transaction_limit: int | None = None,
    actor: str = "system",
) -> Account:
    current = get_account(conn, account_id)
    if name is not None and not name.strip():
        raise AccountError("name must not be empty")
    _validate(None, timezone, per_transaction_limit)

    changes = {
        key: value
        for key, value in (
            ("name", name),
            ("timezone", timezone),
            ("per_transaction_limit", per_transaction_limit),
        )
        if value is not None and value != getattr(current, key)
    }
    if not changes:
        return current

    with transaction(conn):
        assignments = ", ".join(f"{column} = ?" for column in changes)
        conn.execute(
            f"UPDATE accounts SET {assignments} WHERE id = ?",
            (*changes.values(), account_id),
        )
        audit.record(
            conn,
            actor=actor,
            action="account.updated",
            subject=account_id,
            details={
                key: {"from": getattr(current, key), "to": value} for key, value in changes.items()
            },
        )
    return get_account(conn, account_id)

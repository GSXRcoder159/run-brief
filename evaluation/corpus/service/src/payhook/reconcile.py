"""Compare a day of our ledger with the bank's settlement totals."""

from __future__ import annotations

import sqlite3
from dataclasses import asdict, dataclass
from datetime import date, datetime, time, timedelta, timezone

from payhook import accounts
from payhook.bank import BankClient
from payhook.timeutil import format_utc


@dataclass(frozen=True)
class AccountReconciliation:
    account_id: str
    day: date
    currency: str
    ledger_credits: int
    ledger_debits: int
    bank_credits: int
    bank_debits: int

    @property
    def credit_difference(self) -> int:
        return self.ledger_credits - self.bank_credits

    @property
    def debit_difference(self) -> int:
        return self.ledger_debits - self.bank_debits

    @property
    def matched(self) -> bool:
        return self.credit_difference == 0 and self.debit_difference == 0

    def to_dict(self) -> dict:
        data = asdict(self)
        data["day"] = self.day.isoformat()
        data["matched"] = self.matched
        data["credit_difference"] = self.credit_difference
        data["debit_difference"] = self.debit_difference
        return data


def _ledger_totals(
    conn: sqlite3.Connection, account_id: str, currency: str, day: date
) -> tuple[int, int]:
    start = datetime.combine(day, time.min, tzinfo=timezone.utc)
    end = start + timedelta(days=1)
    row = conn.execute(
        "SELECT"
        " COALESCE(SUM(CASE WHEN entry_type = 'credit' THEN amount END), 0) AS credits,"
        " COALESCE(SUM(CASE WHEN entry_type = 'debit' THEN amount END), 0) AS debits"
        " FROM ledger_entries"
        " WHERE account_id = ? AND currency = ? AND occurred_at >= ? AND occurred_at < ?",
        (account_id, currency, format_utc(start), format_utc(end)),
    ).fetchone()
    return row["credits"], row["debits"]


def reconcile_account(
    conn: sqlite3.Connection, bank: BankClient, account_id: str, day: date
) -> AccountReconciliation:
    account = accounts.get_account(conn, account_id)
    credits, debits = _ledger_totals(conn, account.id, account.currency, day)
    summary = bank.get_settlement_summary(account.id, day)
    return AccountReconciliation(
        account_id=account.id,
        day=day,
        currency=account.currency,
        ledger_credits=credits,
        ledger_debits=debits,
        bank_credits=int(summary.settled_total * 100),
        bank_debits=int(summary.refunded_total * 100),
    )


def reconcile_day(
    conn: sqlite3.Connection,
    bank: BankClient,
    day: date,
    account_ids: list[str] | None = None,
) -> list[AccountReconciliation]:
    ids = account_ids or [account.id for account in accounts.list_accounts(conn)]
    return [reconcile_account(conn, bank, account_id, day) for account_id in ids]

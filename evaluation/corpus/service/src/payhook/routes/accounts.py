from __future__ import annotations

import sqlite3
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from pydantic import BaseModel, Field

from payhook import accounts, dashboard, export, ledger
from payhook.deps import get_conn, require_admin
from payhook.money import format_amount

router = APIRouter(prefix="/accounts")


class AccountCreate(BaseModel):
    id: str
    name: str
    currency: str
    timezone: str = "UTC"
    per_transaction_limit: int = Field(description="In the currency's minor unit.")


class AccountUpdate(BaseModel):
    name: str | None = None
    timezone: str | None = None
    per_transaction_limit: int | None = None


def _load(conn: sqlite3.Connection, account_id: str) -> accounts.Account:
    account = accounts.find_account(conn, account_id)
    if account is None:
        raise HTTPException(status_code=404, detail="account not found")
    return account


@router.post("", status_code=201)
def create_account(
    body: AccountCreate,
    conn: sqlite3.Connection = Depends(get_conn),
    actor: str = Depends(require_admin),
):
    try:
        account = accounts.create_account(
            conn,
            account_id=body.id,
            name=body.name,
            currency=body.currency,
            timezone=body.timezone,
            per_transaction_limit=body.per_transaction_limit,
            actor=actor,
        )
    except accounts.AccountError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None
    return account.to_dict()


@router.get("")
def list_accounts(
    conn: sqlite3.Connection = Depends(get_conn),
    actor: str = Depends(require_admin),
):
    return {"accounts": [account.to_dict() for account in accounts.list_accounts(conn)]}


@router.get("/{account_id}")
def get_account(account_id: str, conn: sqlite3.Connection = Depends(get_conn)):
    return _load(conn, account_id).to_dict()


@router.patch("/{account_id}")
def update_account(
    account_id: str,
    body: AccountUpdate,
    conn: sqlite3.Connection = Depends(get_conn),
    actor: str = Depends(require_admin),
):
    _load(conn, account_id)
    try:
        account = accounts.update_account(
            conn,
            account_id,
            name=body.name,
            timezone=body.timezone,
            per_transaction_limit=body.per_transaction_limit,
            actor=actor,
        )
    except accounts.AccountError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None
    return account.to_dict()


@router.get("/{account_id}/balance")
def get_balance(account_id: str, conn: sqlite3.Connection = Depends(get_conn)):
    account = _load(conn, account_id)
    return {
        "account_id": account.id,
        "balances": [
            {"currency": currency, "balance": amount, "formatted": format_amount(amount, currency)}
            for currency, amount in ledger.balances(conn, account.id).items()
        ],
    }


@router.get("/{account_id}/dashboard")
def get_dashboard(
    account_id: str,
    limit: int = Query(default=20, ge=1, le=200),
    conn: sqlite3.Connection = Depends(get_conn),
):
    _load(conn, account_id)
    return dashboard.build_dashboard(conn, account_id, limit=limit)


@router.get("/{account_id}/ledger.csv")
def export_ledger(
    account_id: str,
    start: date = Query(alias="from"),
    end: date = Query(alias="to"),
    conn: sqlite3.Connection = Depends(get_conn),
    actor: str = Depends(require_admin),
):
    _load(conn, account_id)
    try:
        content = export.export_ledger_csv(conn, account_id, start, end)
    except export.ExportError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from None
    filename = export.export_filename(account_id, start, end)
    return Response(
        content=content,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )

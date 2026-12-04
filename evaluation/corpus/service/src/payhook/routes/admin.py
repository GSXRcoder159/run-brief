from __future__ import annotations

import sqlite3
from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from payhook import accounts, audit, dead_letters, reconcile
from payhook.bank import BankClient, BankError
from payhook.deps import get_bank, get_conn, require_admin
from payhook.timeutil import utc_now

router = APIRouter(prefix="/admin")


class ReconcileRequest(BaseModel):
    date: date
    account_ids: list[str] | None = None


@router.get("/dead-letters")
def list_dead_letters(
    limit: int = Query(default=100, ge=1, le=1000),
    offset: int = Query(default=0, ge=0),
    conn: sqlite3.Connection = Depends(get_conn),
    actor: str = Depends(require_admin),
):
    items = dead_letters.list_dead_letters(conn, limit=limit, offset=offset)
    return {
        "total": dead_letters.count(conn),
        "items": [item.to_dict() for item in items],
    }


@router.get("/dead-letters/{dead_letter_id}")
def get_dead_letter(
    dead_letter_id: int,
    conn: sqlite3.Connection = Depends(get_conn),
    actor: str = Depends(require_admin),
):
    try:
        return dead_letters.get(conn, dead_letter_id).to_dict()
    except dead_letters.DeadLetterNotFound:
        raise HTTPException(status_code=404, detail="dead letter not found") from None


@router.post("/dead-letters/{dead_letter_id}/requeue")
def requeue_dead_letter(
    dead_letter_id: int,
    conn: sqlite3.Connection = Depends(get_conn),
    bank: BankClient = Depends(get_bank),
    actor: str = Depends(require_admin),
):
    try:
        result = dead_letters.requeue(conn, bank, dead_letter_id, actor=actor)
    except dead_letters.DeadLetterNotFound:
        raise HTTPException(status_code=404, detail="dead letter not found") from None
    except dead_letters.RequeueFailed as exc:
        return JSONResponse(
            status_code=exc.status_code,
            content={"status": "failed", "reason": exc.reason, "dead_letter_id": dead_letter_id},
        )
    return {"status": result.status, "event_id": result.event_id}


@router.delete("/dead-letters")
def purge_dead_letters(
    older_than_days: int | None = Query(default=None, ge=0),
    conn: sqlite3.Connection = Depends(get_conn),
    actor: str = Depends(require_admin),
):
    cutoff = utc_now() - timedelta(days=older_than_days) if older_than_days is not None else None
    deleted = dead_letters.purge(conn, actor=actor, older_than=cutoff)
    return {"deleted": deleted}


@router.post("/reconcile")
def run_reconciliation(
    body: ReconcileRequest,
    conn: sqlite3.Connection = Depends(get_conn),
    bank: BankClient = Depends(get_bank),
    actor: str = Depends(require_admin),
):
    try:
        results = reconcile.reconcile_day(conn, bank, body.date, body.account_ids)
    except accounts.AccountNotFound as exc:
        raise HTTPException(status_code=404, detail=f"unknown account {exc}") from None
    except BankError as exc:
        raise HTTPException(status_code=502, detail=f"bank error: {exc}") from None
    return {
        "date": body.date.isoformat(),
        "matched": all(result.matched for result in results),
        "accounts": [result.to_dict() for result in results],
    }


@router.get("/audit")
def list_audit(
    subject: str | None = None,
    action: str | None = None,
    limit: int = Query(default=100, ge=1, le=1000),
    conn: sqlite3.Connection = Depends(get_conn),
    actor: str = Depends(require_admin),
):
    entries = audit.list_entries(conn, subject=subject, action=action, limit=limit)
    return {"entries": [entry.__dict__ for entry in entries]}

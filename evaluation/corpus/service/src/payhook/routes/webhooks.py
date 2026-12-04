from __future__ import annotations

import logging
import sqlite3

from fastapi import APIRouter, Depends, Header, Request
from fastapi.responses import JSONResponse

from payhook import dead_letters, signing
from payhook.bank import BankClient
from payhook.deps import get_bank, get_conn, get_settings, raw_body
from payhook.events import EventValidationError, parse_event
from payhook.processing import ProcessingError, process_event
from payhook.settings import Settings

log = logging.getLogger(__name__)

router = APIRouter()


@router.post("/webhooks/bank")
def receive_bank_event(
    request: Request,
    body: bytes = Depends(raw_body),
    bank_signature: str | None = Header(default=None, alias=signing.SIGNATURE_HEADER),
    settings: Settings = Depends(get_settings),
    conn: sqlite3.Connection = Depends(get_conn),
    bank: BankClient = Depends(get_bank),
):
    try:
        signing.verify(
            settings.webhook_secret,
            body,
            bank_signature,
            tolerance_seconds=settings.signature_tolerance_seconds,
            now=request.app.state.clock,
        )
    except signing.SignatureError as exc:
        log.warning("rejected webhook: %s", exc)
        return JSONResponse(status_code=401, content={"detail": "invalid signature"})

    payload = body.decode("utf-8", errors="replace")
    try:
        event = parse_event(body)
    except EventValidationError as exc:
        dead_letter_id = dead_letters.add(
            conn,
            payload=payload,
            reason=exc.reason,
            event_id=exc.event_id,
            event_type=exc.event_type,
        )
        log.warning("dead-lettered webhook %s: %s", exc.event_id, exc.reason)
        return JSONResponse(
            status_code=202,
            content={"status": "dead_lettered", "dead_letter_id": dead_letter_id, "reason": exc.reason},
        )

    try:
        result = process_event(conn, bank, event, payload=payload)
    except ProcessingError as exc:
        return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})

    return {"status": result.status, "event_id": result.event_id}

"""Turning a validated bank event into a recorded, confirmed ledger change.

Shared by the webhook endpoint and dead-letter requeue.
"""

from __future__ import annotations

import logging
import sqlite3
from dataclasses import dataclass
from datetime import datetime

from payhook import accounts, ledger
from payhook.bank import BankClient, BankError, BankRequestRejected, BankUnavailable
from payhook.events import BankEvent
from payhook.timeutil import utc_now

log = logging.getLogger(__name__)


class ProcessingError(Exception):
    status_code = 500

    def __init__(self, detail: str):
        super().__init__(detail)
        self.detail = detail


class UnknownAccount(ProcessingError):
    status_code = 404


class BankConfirmationFailed(ProcessingError):
    status_code = 502


class BankConfirmationRejected(ProcessingError):
    status_code = 409


@dataclass(frozen=True)
class ProcessResult:
    status: str  # "recorded" or "duplicate"
    event_id: str
    confirmation_id: str | None = None


def process_event(
    conn: sqlite3.Connection,
    bank: BankClient,
    event: BankEvent,
    *,
    payload: str,
    received_at: datetime | None = None,
) -> ProcessResult:
    if ledger.get_event(conn, event.id) is not None:
        log.info("event %s already recorded", event.id)
        return ProcessResult(status="duplicate", event_id=event.id)

    if accounts.find_account(conn, event.data.account_id) is None:
        raise UnknownAccount(f"unknown account {event.data.account_id}")

    try:
        confirmation = bank.confirm_payment(
            payment_id=event.data.payment_id,
            event_id=event.id,
            event_type=event.type,
            amount=event.data.amount,
            currency=event.data.currency,
        )
    except BankUnavailable as exc:
        log.warning("bank unavailable confirming %s: %s", event.id, exc)
        raise BankConfirmationFailed("bank confirmation failed") from exc
    except BankRequestRejected as exc:
        log.warning("bank rejected confirmation of %s: %s", event.id, exc)
        raise BankConfirmationRejected(f"bank rejected confirmation ({exc.status_code})") from exc
    except BankError as exc:
        log.warning("bad bank response confirming %s: %s", event.id, exc)
        raise BankConfirmationFailed("bank confirmation failed") from exc

    if (
        confirmation.status != "confirmed"
        or confirmation.amount != event.data.amount
        or confirmation.currency != event.data.currency
    ):
        raise BankConfirmationRejected(
            f"bank confirmation does not match event (status={confirmation.status})"
        )

    inserted = ledger.record_event(
        conn,
        event,
        payload=payload,
        received_at=received_at or utc_now(),
        bank_confirmation_id=confirmation.confirmation_id,
    )
    if not inserted:
        return ProcessResult(status="duplicate", event_id=event.id)
    return ProcessResult(status="recorded", event_id=event.id, confirmation_id=confirmation.confirmation_id)

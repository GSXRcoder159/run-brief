"""Schema for events the bank posts to ``/webhooks/bank``.

Example::

    {
      "id": "evt_01HQ3V6M2K",
      "type": "payment.settled",
      "created": "2024-03-05T14:30:00Z",
      "data": {
        "account_id": "acc_harbor",
        "payment_id": "pay_8812",
        "amount": 1250,
        "currency": "USD"
      }
    }

``amount`` is in the currency's minor unit.
"""

from __future__ import annotations

import json
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator

from payhook.money import SUPPORTED_CURRENCIES

EventType = Literal[
    "payment.settled",
    "payment.failed",
    "refund.created",
    "refund.succeeded",
    "refund.failed",
]

# Event types that move money on the ledger, and in which direction.
LEDGER_EFFECT: dict[str, str] = {
    "payment.settled": "credit",
    "refund.succeeded": "debit",
}


class EventData(BaseModel):
    model_config = ConfigDict(extra="ignore")

    account_id: str = Field(min_length=1, max_length=64)
    payment_id: str = Field(min_length=1, max_length=64)
    refund_id: str | None = Field(default=None, max_length=64)
    amount: int = Field(gt=0)
    currency: str
    description: str = Field(default="", max_length=200)
    failure_code: str | None = None

    @field_validator("currency")
    @classmethod
    def _known_currency(cls, value: str) -> str:
        if value not in SUPPORTED_CURRENCIES:
            raise ValueError(f"unsupported currency {value!r}")
        return value


class BankEvent(BaseModel):
    model_config = ConfigDict(extra="ignore")

    id: str = Field(pattern=r"^evt_[A-Za-z0-9]+$", max_length=64)
    type: EventType
    created: datetime
    data: EventData

    @field_validator("created")
    @classmethod
    def _aware(cls, value: datetime) -> datetime:
        if value.tzinfo is None:
            raise ValueError("timestamp must include a UTC offset")
        return value

    @model_validator(mode="after")
    def _refunds_have_refund_id(self) -> "BankEvent":
        if self.type.startswith("refund.") and not self.data.refund_id:
            raise ValueError("refund events require data.refund_id")
        return self

    @property
    def ledger_effect(self) -> str | None:
        return LEDGER_EFFECT.get(self.type)


class EventValidationError(Exception):
    """The body was signed correctly but is not an event we can process."""

    def __init__(self, reason: str, event_id: str | None = None, event_type: str | None = None):
        super().__init__(reason)
        self.reason = reason
        self.event_id = event_id
        self.event_type = event_type


def _describe(exc: ValidationError) -> str:
    parts = []
    for error in exc.errors():
        location = ".".join(str(p) for p in error["loc"]) or "body"
        parts.append(f"{location}: {error['msg']}")
    return "; ".join(parts)


def parse_event(body: bytes | str) -> BankEvent:
    try:
        raw = json.loads(body)
    except (json.JSONDecodeError, UnicodeDecodeError):
        raise EventValidationError("body is not valid JSON") from None
    if not isinstance(raw, dict):
        raise EventValidationError("body must be a JSON object")

    event_id = raw.get("id") if isinstance(raw.get("id"), str) else None
    event_type = raw.get("type") if isinstance(raw.get("type"), str) else None
    try:
        return BankEvent.model_validate(raw)
    except ValidationError as exc:
        raise EventValidationError(_describe(exc), event_id, event_type) from None

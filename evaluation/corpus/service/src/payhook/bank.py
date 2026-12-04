"""HTTP client for the bank's partner API.

Endpoints used (see README, "Bank API"):

* ``POST /v1/payments/{payment_id}/confirmations`` confirms that we received an event.
* ``GET  /v1/accounts/{account_id}/settlements/{date}`` daily settlement totals.
* ``GET  /v1/ping`` health check.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Any

import httpx

from payhook.money import to_major, to_minor
from payhook.settings import Settings


class BankError(Exception):
    def __init__(self, message: str, status_code: int | None = None, body: Any = None):
        super().__init__(message)
        self.status_code = status_code
        self.body = body


class BankUnavailable(BankError):
    """Network failure or a 5xx response."""


class BankRequestRejected(BankError):
    """The bank answered with a 4xx."""


class BankProtocolError(BankError):
    """The bank answered 2xx with a body we could not understand."""


@dataclass(frozen=True)
class Confirmation:
    confirmation_id: str
    event_id: str
    payment_id: str
    status: str
    amount: int
    currency: str


@dataclass(frozen=True)
class SettlementSummary:
    account_id: str
    day: date
    currency: str
    settled_total: Decimal
    refunded_total: Decimal
    count: int


class BankClient:
    def __init__(
        self,
        base_url: str,
        api_key: str = "",
        timeout: float = 10.0,
        transport: httpx.BaseTransport | None = None,
    ):
        self.base_url = base_url.rstrip("/")
        self._http = httpx.Client(
            base_url=self.base_url,
            timeout=timeout,
            transport=transport,
            headers={
                "Authorization": f"Bearer {api_key}",
                "User-Agent": "payhook/0.4",
                "Accept": "application/json",
            },
        )

    @classmethod
    def from_settings(
        cls, settings: Settings, transport: httpx.BaseTransport | None = None
    ) -> "BankClient":
        return cls(
            settings.bank_base_url,
            api_key=settings.bank_api_key,
            timeout=settings.bank_timeout_seconds,
            transport=transport,
        )

    def close(self) -> None:
        self._http.close()

    def __enter__(self) -> "BankClient":
        return self

    def __exit__(self, *exc_info) -> None:
        self.close()

    def _request(self, method: str, path: str, **kwargs) -> dict[str, Any]:
        try:
            response = self._http.request(method, path, **kwargs)
        except httpx.TransportError as exc:
            raise BankUnavailable(f"{method} {path}: {exc.__class__.__name__}: {exc}") from exc

        if response.status_code >= 400:
            try:
                body = response.json()
            except ValueError:
                body = response.text
            message = f"{method} {path} returned {response.status_code}"
            if response.status_code >= 500:
                raise BankUnavailable(message, response.status_code, body)
            raise BankRequestRejected(message, response.status_code, body)

        try:
            data = response.json()
        except ValueError:
            raise BankProtocolError(f"{method} {path}: response is not JSON", response.status_code) from None
        if not isinstance(data, dict):
            raise BankProtocolError(f"{method} {path}: unexpected body", response.status_code, data)
        return data

    def confirm_payment(
        self, *, payment_id: str, event_id: str, event_type: str, amount: int, currency: str
    ) -> Confirmation:
        data = self._request(
            "POST",
            f"/v1/payments/{payment_id}/confirmations",
            json={
                "event_id": event_id,
                "event_type": event_type,
                "amount": str(to_major(amount, currency)),
                "currency": currency,
            },
        )
        try:
            return Confirmation(
                confirmation_id=data["id"],
                event_id=data["event_id"],
                payment_id=data["payment_id"],
                status=data["status"],
                amount=to_minor(data["amount"], data["currency"]),
                currency=data["currency"],
            )
        except (KeyError, ValueError) as exc:
            raise BankProtocolError(f"confirmation response missing or bad field: {exc}", body=data) from None

    def get_settlement_summary(self, account_id: str, day: date) -> SettlementSummary:
        data = self._request("GET", f"/v1/accounts/{account_id}/settlements/{day.isoformat()}")
        try:
            return SettlementSummary(
                account_id=data["account_id"],
                day=date.fromisoformat(data["date"]),
                currency=data["currency"],
                settled_total=Decimal(data["settled_total"]),
                refunded_total=Decimal(data["refunded_total"]),
                count=int(data.get("count", 0)),
            )
        except (KeyError, ValueError, ArithmeticError) as exc:
            raise BankProtocolError(f"settlement response missing or bad field: {exc}", body=data) from None

    def ping(self) -> dict[str, Any]:
        return self._request("GET", "/v1/ping")

"""In-memory stand-in for the bank's partner API, served through httpx.MockTransport."""

from __future__ import annotations

import json
import re
from collections import deque
from dataclasses import dataclass, field
from typing import Any

import httpx

CONFIRM_PATH = re.compile(r"^/v1/payments/(?P<payment_id>[^/]+)/confirmations$")
SETTLEMENT_PATH = re.compile(r"^/v1/accounts/(?P<account_id>[^/]+)/settlements/(?P<day>[0-9-]+)$")


@dataclass
class RecordedRequest:
    method: str
    path: str
    headers: dict[str, str]
    json: Any


@dataclass
class Scripted:
    status: int = 200
    json: Any = None
    headers: dict[str, str] = field(default_factory=dict)
    error: Exception | None = None


class FakeBank:
    def __init__(self) -> None:
        self.requests: list[RecordedRequest] = []
        self.confirmations: list[dict[str, Any]] = []
        self.settlements: dict[tuple[str, str], dict[str, Any]] = {}
        self._confirm_script: deque[Scripted] = deque()
        self._settlement_script: deque[Scripted] = deque()
        self._ping_script: deque[Scripted] = deque()

    # -- configuration -------------------------------------------------

    def transport(self) -> httpx.MockTransport:
        return httpx.MockTransport(self.handle)

    def queue_confirm(self, status: int = 200, json: Any = None, *, headers=None) -> None:
        self._confirm_script.append(Scripted(status, json, dict(headers or {})))

    def fail_confirm(self, status: int = 503, *, times: int = 1, headers=None) -> None:
        body = {"error": {"code": "unavailable" if status >= 500 else "invalid_request"}}
        for _ in range(times):
            self.queue_confirm(status, body, headers=headers)

    def confirm_raises(self, error: Exception, *, times: int = 1) -> None:
        for _ in range(times):
            self._confirm_script.append(Scripted(error=error))

    def set_settlement(
        self,
        account_id: str,
        day: str,
        *,
        currency: str,
        settled_total: str,
        refunded_total: str = "0.00",
        count: int = 0,
    ) -> None:
        self.settlements[(account_id, day)] = {
            "account_id": account_id,
            "date": day,
            "currency": currency,
            "settled_total": settled_total,
            "refunded_total": refunded_total,
            "count": count,
        }

    def queue_settlement(self, status: int, json: Any = None, *, headers=None) -> None:
        self._settlement_script.append(Scripted(status, json, dict(headers or {})))

    def queue_ping(self, status: int, json: Any = None) -> None:
        self._ping_script.append(Scripted(status, json))

    # -- inspection ----------------------------------------------------

    @property
    def confirm_requests(self) -> list[RecordedRequest]:
        return [r for r in self.requests if r.method == "POST" and CONFIRM_PATH.match(r.path)]

    @property
    def confirm_calls(self) -> int:
        return len(self.confirm_requests)

    def confirmations_for(self, event_id: str) -> list[dict[str, Any]]:
        return [c for c in self.confirmations if c["event_id"] == event_id]

    # -- request handling ----------------------------------------------

    def handle(self, request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content) if request.content else None
        self.requests.append(
            RecordedRequest(
                method=request.method,
                path=request.url.path,
                headers={k.lower(): v for k, v in request.headers.items()},
                json=body,
            )
        )
        path = request.url.path

        if request.method == "POST" and (match := CONFIRM_PATH.match(path)):
            return self._confirm(request, match["payment_id"], body or {})
        if request.method == "GET" and (match := SETTLEMENT_PATH.match(path)):
            return self._settlement(match["account_id"], match["day"])
        if request.method == "GET" and path == "/v1/ping":
            if self._ping_script:
                s = self._ping_script.popleft()
                return httpx.Response(s.status, json=s.json)
            return httpx.Response(200, json={"status": "ok", "environment": "test"})
        return httpx.Response(404, json={"error": {"code": "not_found"}})

    def _apply(self, payment_id: str, body: dict[str, Any]) -> dict[str, Any]:
        confirmation = {
            "id": f"conf_{len(self.confirmations) + 1:04d}",
            "event_id": body.get("event_id"),
            "payment_id": payment_id,
            "status": "confirmed",
            "amount": body.get("amount"),
            "currency": body.get("currency"),
        }
        self.confirmations.append(confirmation)
        return confirmation

    def _confirm(self, request: httpx.Request, payment_id: str, body: dict[str, Any]) -> httpx.Response:
        if self._confirm_script:
            scripted = self._confirm_script.popleft()
            if scripted.error is not None:
                raise scripted.error
            return httpx.Response(scripted.status, json=scripted.json, headers=scripted.headers)
        return httpx.Response(200, json=self._apply(payment_id, body))

    def _settlement(self, account_id: str, day: str) -> httpx.Response:
        if self._settlement_script:
            s = self._settlement_script.popleft()
            return httpx.Response(s.status, json=s.json, headers=s.headers)
        summary = self.settlements.get((account_id, day))
        if summary is None:
            return httpx.Response(404, json={"error": {"code": "no_settlement"}})
        return httpx.Response(200, json=summary)

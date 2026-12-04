from __future__ import annotations

import json
import time
from collections.abc import Callable
from typing import Any

import pytest
from fastapi.testclient import TestClient

from fakes import FakeBank
from payhook import accounts, ledger, signing
from payhook.app import create_app
from payhook.db import connect, init_db
from payhook.events import parse_event
from payhook.settings import Settings
from payhook.timeutil import parse_utc

WEBHOOK_SECRET = "whsec_test_4f1c9a"
ADMIN_TOKEN = "admin_test_token"
BANK_URL = "https://bank.test"


@pytest.fixture
def settings(tmp_path) -> Settings:
    return Settings(
        database_path=str(tmp_path / "payhook.db"),
        webhook_secret=WEBHOOK_SECRET,
        admin_token=ADMIN_TOKEN,
        bank_base_url_override=BANK_URL,
        bank_api_key="sk_test_bank",
    )


@pytest.fixture
def fake_bank() -> FakeBank:
    return FakeBank()


@pytest.fixture
def clock() -> Callable[[], float]:
    return time.time


@pytest.fixture
def app(settings, fake_bank, clock):
    return create_app(settings, bank_transport=fake_bank.transport(), clock=clock)


@pytest.fixture
def client(app):
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def conn(settings):
    connection = connect(settings.database_path)
    init_db(connection)
    yield connection
    connection.close()


@pytest.fixture
def bank(app):
    return app.state.bank


@pytest.fixture
def admin_headers() -> dict[str, str]:
    return {"X-Admin-Token": ADMIN_TOKEN, "X-Admin-User": "ops@example.com"}


@pytest.fixture
def make_account(conn) -> Callable[..., accounts.Account]:
    def _make(
        account_id: str = "acc_harbor",
        *,
        name: str = "Harbor Coffee Roasters",
        currency: str = "USD",
        timezone: str = "America/Detroit",
        per_transaction_limit: int = 500_000,
    ) -> accounts.Account:
        return accounts.create_account(
            conn,
            account_id=account_id,
            name=name,
            currency=currency,
            timezone=timezone,
            per_transaction_limit=per_transaction_limit,
        )

    return _make


@pytest.fixture
def account(make_account) -> accounts.Account:
    return make_account()


def build_event(
    event_id: str = "evt_1001",
    event_type: str = "payment.settled",
    *,
    account_id: str = "acc_harbor",
    payment_id: str = "pay_5001",
    refund_id: str | None = None,
    amount: int = 1250,
    currency: str = "USD",
    created: str = "2024-03-05T14:30:00Z",
    **data: Any,
) -> dict[str, Any]:
    payload = {
        "account_id": account_id,
        "payment_id": payment_id,
        "amount": amount,
        "currency": currency,
        **data,
    }
    if refund_id is not None:
        payload["refund_id"] = refund_id
    return {"id": event_id, "type": event_type, "created": created, "data": payload}


@pytest.fixture
def make_event() -> Callable[..., dict[str, Any]]:
    return build_event


def signed_headers(body: bytes, *, secret: str = WEBHOOK_SECRET, timestamp: int | None = None) -> dict[str, str]:
    return {
        signing.SIGNATURE_HEADER: signing.sign(secret, body, timestamp),
        "Content-Type": "application/json",
    }


@pytest.fixture
def deliver(client) -> Callable[..., Any]:
    """POST an event to the webhook endpoint with a valid signature."""

    def _deliver(
        event: dict[str, Any] | bytes,
        *,
        secret: str = WEBHOOK_SECRET,
        timestamp: int | None = None,
        headers: dict[str, str] | None = None,
    ):
        body = event if isinstance(event, bytes) else json.dumps(event).encode()
        all_headers = signed_headers(body, secret=secret, timestamp=timestamp)
        all_headers.update(headers or {})
        return client.post("/webhooks/bank", content=body, headers=all_headers)

    return _deliver


@pytest.fixture
def record(conn) -> Callable[..., bool]:
    """Write an event straight to the ledger, skipping HTTP and the bank."""

    def _record(event: dict[str, Any]) -> bool:
        raw = json.dumps(event)
        parsed = parse_event(raw)
        return ledger.record_event(
            conn, parsed, payload=raw, received_at=parse_utc(event["created"])
        )

    return _record

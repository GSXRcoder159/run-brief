from datetime import date
from decimal import Decimal

import httpx
import pytest

from fakes import FakeBank
from payhook.bank import (
    BankClient,
    BankProtocolError,
    BankRequestRejected,
    BankUnavailable,
)


@pytest.fixture
def fake():
    return FakeBank()


@pytest.fixture
def client(fake):
    with BankClient("https://bank.test/", api_key="sk_live_x", transport=fake.transport()) as bank:
        yield bank


def confirm(client, **overrides):
    kwargs = dict(payment_id="pay_1", event_id="evt_1", event_type="payment.settled", amount=1250, currency="USD")
    kwargs.update(overrides)
    return client.confirm_payment(**kwargs)


def test_confirm_payment_request_shape(client, fake):
    confirm(client)
    [request] = fake.requests
    assert request.method == "POST"
    assert request.path == "/v1/payments/pay_1/confirmations"
    assert request.json == {"event_id": "evt_1", "event_type": "payment.settled", "amount": "12.50", "currency": "USD"}
    assert request.headers["authorization"] == "Bearer sk_live_x"


def test_confirm_payment_sends_major_units_for_jpy(client, fake):
    confirm(client, amount=1500, currency="JPY")
    assert fake.requests[0].json["amount"] == "1500"


def test_confirm_payment_parses_response(client):
    result = confirm(client)
    assert result.status == "confirmed"
    assert result.amount == 1250
    assert result.currency == "USD"
    assert result.confirmation_id.startswith("conf_")
    assert result.event_id == "evt_1"


@pytest.mark.parametrize("status", [500, 503])
def test_5xx_raises_unavailable(client, fake, status):
    fake.fail_confirm(status)
    with pytest.raises(BankUnavailable) as excinfo:
        confirm(client)
    assert excinfo.value.status_code == status


@pytest.mark.parametrize("status", [400, 422])
def test_4xx_raises_rejected(client, fake, status):
    fake.fail_confirm(status)
    with pytest.raises(BankRequestRejected) as excinfo:
        confirm(client)
    assert excinfo.value.status_code == status


def test_error_body_is_kept(client, fake):
    fake.queue_confirm(503, {"error": {"code": "maintenance"}}, headers={"Retry-After": "2"})
    with pytest.raises(BankUnavailable) as excinfo:
        confirm(client)
    assert excinfo.value.body == {"error": {"code": "maintenance"}}


def test_transport_error_raises_unavailable(client, fake):
    fake.confirm_raises(httpx.ConnectError("connection refused"))
    with pytest.raises(BankUnavailable, match="ConnectError"):
        confirm(client)


def test_malformed_confirmation_raises_protocol_error(client, fake):
    fake.queue_confirm(200, {"id": "conf_1"})
    with pytest.raises(BankProtocolError):
        confirm(client)


def test_non_json_success_raises_protocol_error():
    transport = httpx.MockTransport(lambda request: httpx.Response(200, text="<html>ok</html>"))
    with BankClient("https://bank.test", transport=transport) as bank:
        with pytest.raises(BankProtocolError):
            bank.ping()


def test_settlement_summary(client, fake):
    fake.set_settlement("acc_1", "2024-03-05", currency="USD", settled_total="125.40", refunded_total="10.00", count=4)
    summary = client.get_settlement_summary("acc_1", date(2024, 3, 5))
    assert summary.settled_total == Decimal("125.40")
    assert summary.refunded_total == Decimal("10.00")
    assert summary.day == date(2024, 3, 5)
    assert summary.count == 4
    assert fake.requests[0].path == "/v1/accounts/acc_1/settlements/2024-03-05"


def test_settlement_summary_missing(client):
    with pytest.raises(BankRequestRejected) as excinfo:
        client.get_settlement_summary("acc_1", date(2024, 3, 5))
    assert excinfo.value.status_code == 404


def test_ping(client):
    assert client.ping() == {"status": "ok", "environment": "test"}

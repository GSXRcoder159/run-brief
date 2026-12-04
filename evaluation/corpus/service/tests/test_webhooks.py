import json
import time

import httpx
import pytest

from conftest import WEBHOOK_SECRET, signed_headers
from payhook import dead_letters, ledger


@pytest.fixture(autouse=True)
def _account(account):
    return account


def ledger_rows(conn):
    return conn.execute("SELECT COUNT(*) FROM ledger_entries").fetchone()[0]


def test_settled_payment_is_recorded(deliver, make_event, conn, fake_bank):
    response = deliver(make_event(amount=1250))
    assert response.status_code == 200
    assert response.json() == {"status": "recorded", "event_id": "evt_1001"}
    assert ledger.get_balance(conn, "acc_harbor", "USD") == 1250
    assert fake_bank.confirm_calls == 1


def test_recorded_event_keeps_bank_confirmation_id(deliver, make_event, conn, fake_bank):
    deliver(make_event())
    stored = ledger.get_event(conn, "evt_1001")
    assert stored.bank_confirmation_id == fake_bank.confirmations[0]["id"]


def test_confirmation_request_matches_event(deliver, make_event, fake_bank):
    deliver(make_event(payment_id="pay_9", amount=4200, currency="USD"))
    [request] = fake_bank.confirm_requests
    assert request.path == "/v1/payments/pay_9/confirmations"
    assert request.json == {
        "event_id": "evt_1001",
        "event_type": "payment.settled",
        "amount": "42.00",
        "currency": "USD",
    }


def test_webhook_idempotency(deliver, make_event, conn, fake_bank):
    event = make_event(amount=1250)

    first = deliver(event)
    second = deliver(event)

    assert first.status_code == 200
    assert first.json()["status"] == "recorded"
    assert second.status_code == 200
    assert second.json()["status"] == "duplicate"
    assert fake_bank.confirm_calls == 1
    assert ledger.count_events(conn, "evt_1001") == 1
    assert ledger_rows(conn) == 1
    assert ledger.get_balance(conn, "acc_harbor", "USD") == 1250


def test_redelivery_with_new_signature_timestamp_is_still_duplicate(deliver, make_event, fake_bank):
    event = make_event()
    now = int(time.time())
    deliver(event, timestamp=now - 60)
    response = deliver(event, timestamp=now)
    assert response.json()["status"] == "duplicate"
    assert fake_bank.confirm_calls == 1


def test_distinct_events_for_same_payment_are_both_recorded(deliver, make_event, conn):
    deliver(make_event("evt_1", amount=1000))
    deliver(make_event("evt_2", "refund.succeeded", refund_id="re_1", amount=400))
    assert ledger.get_balance(conn, "acc_harbor", "USD") == 600


def test_payment_failed_is_recorded_without_balance_change(deliver, make_event, conn):
    response = deliver(make_event(event_type="payment.failed", failure_code="insufficient_funds"))
    assert response.json()["status"] == "recorded"
    assert ledger.get_event(conn, "evt_1001").type == "payment.failed"
    assert ledger.get_balance(conn, "acc_harbor", "USD") == 0


def test_refund_lifecycle(deliver, make_event, conn):
    deliver(make_event("evt_1", amount=3000))
    deliver(make_event("evt_2", "refund.created", refund_id="re_1", amount=1000))
    deliver(make_event("evt_3", "refund.succeeded", refund_id="re_1", amount=1000))
    assert ledger.get_balance(conn, "acc_harbor", "USD") == 2000
    assert ledger.count_events(conn) == 3


def test_missing_signature_is_rejected(client, make_event, conn, fake_bank):
    response = client.post("/webhooks/bank", content=json.dumps(make_event()).encode())
    assert response.status_code == 401
    assert ledger.count_events(conn) == 0
    assert dead_letters.count(conn) == 0
    assert fake_bank.requests == []


def test_wrong_secret_is_rejected(deliver, make_event, conn):
    response = deliver(make_event(), secret="whsec_wrong")
    assert response.status_code == 401
    assert response.json() == {"detail": "invalid signature"}
    assert ledger.count_events(conn) == 0


def test_stale_signature_is_rejected(deliver, make_event, conn):
    response = deliver(make_event(), timestamp=int(time.time()) - 3600)
    assert response.status_code == 401


def test_signature_checked_against_raw_body(client, make_event, conn):
    body = json.dumps(make_event()).encode()
    headers = signed_headers(body)
    reformatted = json.dumps(make_event(), indent=2).encode()
    response = client.post("/webhooks/bank", content=reformatted, headers=headers)
    assert response.status_code == 401


def test_invalid_body_with_bad_signature_is_not_dead_lettered(client, conn):
    response = client.post(
        "/webhooks/bank", content=b"garbage", headers={"Bank-Signature": "t=1,v1=00"}
    )
    assert response.status_code == 401
    assert dead_letters.count(conn) == 0


def test_invalid_event_goes_to_dead_letters(deliver, make_event, conn, fake_bank):
    response = deliver(make_event(currency="XYZ"))
    assert response.status_code == 202
    body = response.json()
    assert body["status"] == "dead_lettered"
    letter = dead_letters.get(conn, body["dead_letter_id"])
    assert letter.event_id == "evt_1001"
    assert letter.event_type == "payment.settled"
    assert "unsupported currency" in letter.reason
    assert fake_bank.requests == []
    assert ledger.count_events(conn) == 0


def test_dead_letter_keeps_raw_payload(deliver, conn):
    body = b'{"id": "evt_77", "type": "payment.settled"}'
    response = deliver(body)
    letter = dead_letters.get(conn, response.json()["dead_letter_id"])
    assert letter.payload == body.decode()


def test_non_json_body_is_dead_lettered(deliver, conn):
    response = deliver(b"not-json")
    assert response.status_code == 202
    assert dead_letters.get(conn, response.json()["dead_letter_id"]).event_id is None


def test_unknown_account_returns_404(deliver, make_event, conn, fake_bank):
    response = deliver(make_event(account_id="acc_missing"))
    assert response.status_code == 404
    assert response.json() == {"detail": "unknown account acc_missing"}
    assert fake_bank.requests == []
    assert ledger.count_events(conn) == 0


@pytest.mark.parametrize("status", [500, 503])
def test_bank_5xx_returns_502_and_records_nothing(deliver, make_event, conn, fake_bank, status):
    fake_bank.fail_confirm(status)
    response = deliver(make_event())
    assert response.status_code == 502
    assert response.json() == {"detail": "bank confirmation failed"}
    assert ledger.count_events(conn) == 0
    assert ledger_rows(conn) == 0
    assert dead_letters.count(conn) == 0
    assert fake_bank.confirm_calls == 1


def test_bank_unreachable_returns_502(deliver, make_event, conn, fake_bank):
    fake_bank.confirm_raises(httpx.ConnectTimeout("timed out"))
    response = deliver(make_event())
    assert response.status_code == 502
    assert ledger.count_events(conn) == 0


def test_event_is_recorded_when_bank_recovers_and_redelivers(deliver, make_event, conn, fake_bank):
    fake_bank.fail_confirm(503)
    event = make_event()
    assert deliver(event).status_code == 502
    response = deliver(event)
    assert response.status_code == 200
    assert response.json()["status"] == "recorded"
    assert fake_bank.confirm_calls == 2
    assert ledger.count_events(conn, "evt_1001") == 1


def test_bank_4xx_returns_409(deliver, make_event, conn, fake_bank):
    fake_bank.fail_confirm(422)
    response = deliver(make_event())
    assert response.status_code == 409
    assert "422" in response.json()["detail"]
    assert ledger.count_events(conn) == 0


def test_bank_confirmation_with_different_amount_is_rejected(deliver, make_event, conn, fake_bank):
    fake_bank.queue_confirm(
        200,
        {"id": "conf_x", "event_id": "evt_1001", "payment_id": "pay_5001", "status": "confirmed", "amount": "12.00", "currency": "USD"},
    )
    response = deliver(make_event(amount=1250))
    assert response.status_code == 409
    assert ledger.count_events(conn) == 0


def test_bank_confirmation_not_confirmed_is_rejected(deliver, make_event, conn, fake_bank):
    fake_bank.queue_confirm(
        200,
        {"id": "conf_x", "event_id": "evt_1001", "payment_id": "pay_5001", "status": "reversed", "amount": "12.50", "currency": "USD"},
    )
    response = deliver(make_event(amount=1250))
    assert response.status_code == 409
    assert "reversed" in response.json()["detail"]


def test_zero_decimal_currency_event(deliver, make_event, conn, fake_bank):
    response = deliver(make_event(amount=1500, currency="JPY"))
    assert response.status_code == 200
    assert fake_bank.confirm_requests[0].json["amount"] == "1500"
    assert ledger.get_balance(conn, "acc_harbor", "JPY") == 1500


def test_secret_rotation_header_with_two_signatures(client, make_event, conn):
    body = json.dumps(make_event()).encode()
    current = signed_headers(body, secret=WEBHOOK_SECRET)["Bank-Signature"]
    old = signed_headers(body, secret="whsec_previous")["Bank-Signature"]
    header = f"{current},{old.split(',')[1]}"
    response = client.post("/webhooks/bank", content=body, headers={"Bank-Signature": header})
    assert response.status_code == 200

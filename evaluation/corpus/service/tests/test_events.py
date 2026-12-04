import json

import pytest

from conftest import build_event
from payhook.events import EventValidationError, parse_event


def parse(event):
    return parse_event(json.dumps(event).encode())


def test_parses_settled_payment():
    event = parse(build_event())
    assert event.id == "evt_1001"
    assert event.type == "payment.settled"
    assert event.data.amount == 1250
    assert event.data.currency == "USD"
    assert event.created.utcoffset().total_seconds() == 0


def test_ledger_effects():
    assert parse(build_event(event_type="payment.settled")).ledger_effect == "credit"
    assert parse(build_event(event_type="refund.succeeded", refund_id="re_1")).ledger_effect == "debit"
    assert parse(build_event(event_type="payment.failed")).ledger_effect is None
    assert parse(build_event(event_type="refund.created", refund_id="re_1")).ledger_effect is None
    assert parse(build_event(event_type="refund.failed", refund_id="re_1")).ledger_effect is None


def test_accepts_offset_timestamps():
    event = parse(build_event(created="2024-03-05T09:30:00-05:00"))
    assert event.created.utcoffset().total_seconds() == -5 * 3600


def test_ignores_unknown_fields():
    raw = build_event(note="ignored")
    raw["livemode"] = True
    assert parse(raw).id == "evt_1001"


def test_rejects_invalid_json():
    with pytest.raises(EventValidationError, match="not valid JSON"):
        parse_event(b"{not json")


def test_rejects_non_object():
    with pytest.raises(EventValidationError, match="JSON object"):
        parse_event(b"[1, 2]")


def test_rejects_unknown_type_and_keeps_id():
    with pytest.raises(EventValidationError) as excinfo:
        parse(build_event(event_type="payment.exploded"))
    assert excinfo.value.event_id == "evt_1001"
    assert excinfo.value.event_type == "payment.exploded"
    assert "type" in excinfo.value.reason


def test_rejects_missing_data():
    raw = build_event()
    del raw["data"]
    with pytest.raises(EventValidationError, match="data"):
        parse(raw)


@pytest.mark.parametrize("amount", [0, -100])
def test_rejects_non_positive_amount(amount):
    with pytest.raises(EventValidationError, match="amount"):
        parse(build_event(amount=amount))


def test_rejects_unsupported_currency():
    with pytest.raises(EventValidationError, match="unsupported currency"):
        parse(build_event(currency="XYZ"))


def test_rejects_naive_timestamp():
    with pytest.raises(EventValidationError, match="UTC offset"):
        parse(build_event(created="2024-03-05T14:30:00"))


def test_rejects_bad_event_id():
    with pytest.raises(EventValidationError, match="id"):
        parse(build_event(event_id="1001"))


def test_refund_requires_refund_id():
    with pytest.raises(EventValidationError, match="refund_id"):
        parse(build_event(event_type="refund.succeeded"))

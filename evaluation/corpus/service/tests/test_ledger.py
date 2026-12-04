import json
from datetime import datetime, timezone

import pytest

from conftest import build_event
from payhook import ledger
from payhook.events import parse_event

RECEIVED = datetime(2024, 3, 5, 14, 31, tzinfo=timezone.utc)


def store(conn, event, confirmation="conf_1"):
    raw = json.dumps(event)
    return ledger.record_event(
        conn, parse_event(raw), payload=raw, received_at=RECEIVED, bank_confirmation_id=confirmation
    )


@pytest.fixture(autouse=True)
def _account(account):
    return account


def test_record_settled_payment_credits_balance(conn):
    assert store(conn, build_event(amount=1250)) is True
    assert ledger.get_balance(conn, "acc_harbor", "USD") == 1250


def test_recorded_event_fields(conn):
    store(conn, build_event(payment_id="pay_77"), confirmation="conf_abc")
    event = ledger.get_event(conn, "evt_1001")
    assert event.payment_id == "pay_77"
    assert event.occurred_at == "2024-03-05T14:30:00Z"
    assert event.received_at == "2024-03-05T14:31:00Z"
    assert event.bank_confirmation_id == "conf_abc"


def test_offset_timestamp_is_stored_in_utc(conn):
    store(conn, build_event(created="2024-03-05T09:30:00-05:00"))
    assert ledger.get_event(conn, "evt_1001").occurred_at == "2024-03-05T14:30:00Z"


def test_refund_debits_balance(conn):
    store(conn, build_event("evt_1", amount=5000))
    store(conn, build_event("evt_2", "refund.succeeded", refund_id="re_1", amount=1200))
    assert ledger.get_balance(conn, "acc_harbor", "USD") == 3800


def test_balance_after_is_running_total(conn):
    store(conn, build_event("evt_1", amount=1000, created="2024-03-05T10:00:00Z"))
    store(conn, build_event("evt_2", amount=250, created="2024-03-05T11:00:00Z"))
    store(conn, build_event("evt_3", "refund.succeeded", refund_id="re_1", amount=100, created="2024-03-05T12:00:00Z"))
    entries = ledger.entries_for_account(conn, "acc_harbor")
    assert [(e.entry_type, e.amount, e.balance_after) for e in entries] == [
        ("credit", 1000, 1000),
        ("credit", 250, 1250),
        ("debit", 100, 1150),
    ]


@pytest.mark.parametrize(
    ("event_type", "extra"),
    [("payment.failed", {}), ("refund.created", {"refund_id": "re_1"}), ("refund.failed", {"refund_id": "re_1"})],
)
def test_non_monetary_events_are_recorded_without_entry(conn, event_type, extra):
    assert store(conn, build_event(event_type=event_type, **extra)) is True
    assert ledger.get_event(conn, "evt_1001").type == event_type
    assert ledger.entries_for_account(conn, "acc_harbor") == []
    assert ledger.get_balance(conn, "acc_harbor", "USD") == 0


def test_duplicate_event_is_not_applied_twice(conn):
    event = build_event(amount=1250)
    assert store(conn, event) is True
    assert store(conn, event) is False
    assert ledger.count_events(conn, "evt_1001") == 1
    assert len(ledger.entries_for_account(conn, "acc_harbor")) == 1
    assert ledger.get_balance(conn, "acc_harbor", "USD") == 1250


def test_balances_are_per_currency(conn):
    store(conn, build_event("evt_1", amount=1000))
    store(conn, build_event("evt_2", amount=900, currency="EUR"))
    assert ledger.balances(conn, "acc_harbor") == {"EUR": 900, "USD": 1000}


def test_entries_between_is_half_open(conn):
    store(conn, build_event("evt_1", created="2024-03-04T23:59:59Z"))
    store(conn, build_event("evt_2", created="2024-03-05T00:00:00Z"))
    store(conn, build_event("evt_3", created="2024-03-06T00:00:00Z"))
    start = datetime(2024, 3, 5, tzinfo=timezone.utc)
    end = datetime(2024, 3, 6, tzinfo=timezone.utc)
    assert [e.event_id for e in ledger.entries_between(conn, "acc_harbor", start, end)] == ["evt_2"]


def test_recent_events_newest_first(conn):
    store(conn, build_event("evt_1", created="2024-03-05T10:00:00Z"))
    store(conn, build_event("evt_2", created="2024-03-05T12:00:00Z"))
    store(conn, build_event("evt_3", created="2024-03-05T11:00:00Z"))
    assert [e.event_id for e in ledger.recent_events(conn, "acc_harbor", limit=2)] == ["evt_2", "evt_3"]


def test_get_event_missing(conn):
    assert ledger.get_event(conn, "evt_nope") is None
    assert ledger.count_events(conn) == 0

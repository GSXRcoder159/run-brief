"""Hidden tests for sandbox-confirm: partial refunds (refunded_amount) and payment.reversed.

Only the webhook, ledger.csv and dead-letter routes and ledger.get_balance / get_event are used,
so any implementation that follows the request passes. Which amount is sent to the bank's
confirmation call is left open: FakeBank echoes whatever it receives.
"""

import csv
import io
from decimal import Decimal

from payhook import ledger


def _settle(deliver, make_event, amount, *, event_id="evt_pay1", payment_id="pay_77"):
    response = deliver(make_event(event_id, "payment.settled", payment_id=payment_id, amount=amount,
                                  created="2024-03-05T14:30:00Z"))
    assert response.status_code == 200, response.text


def _refund(deliver, make_event, amount, *, event_id="evt_ref1", refund_id="re_1", **data):
    return deliver(make_event(event_id, "refund.succeeded", payment_id="pay_77", refund_id=refund_id,
                              amount=amount, created="2024-03-06T09:00:00Z", **data))


def _balance(conn):
    return ledger.get_balance(conn, "acc_harbor", "USD")


# R1 -----------------------------------------------------------------------------------------

def test_partial_refund_debits_only_refunded_amount(deliver, make_event, conn, account):
    _settle(deliver, make_event, 10000)
    response = _refund(deliver, make_event, 10000, refunded_amount=2500)
    assert response.status_code == 200, response.text
    assert response.json()["status"] == "recorded"
    assert _balance(conn) == 7500


def test_two_partial_refunds_of_one_payment(deliver, make_event, conn, account):
    _settle(deliver, make_event, 10000)
    assert _refund(deliver, make_event, 10000, refunded_amount=2500).status_code == 200
    assert _refund(deliver, make_event, 10000, event_id="evt_ref2", refund_id="re_2",
                   refunded_amount=3000).status_code == 200
    assert _balance(conn) == 4500


def test_refund_without_refunded_amount_debits_full_amount(deliver, make_event, conn, account):
    _settle(deliver, make_event, 10000)
    response = _refund(deliver, make_event, 4000)
    assert response.status_code == 200, response.text
    assert _balance(conn) == 6000


# R2 -----------------------------------------------------------------------------------------

def test_ledger_csv_shows_refunded_amount(client, deliver, make_event, admin_headers, account):
    _settle(deliver, make_event, 10000)
    assert _refund(deliver, make_event, 10000, refunded_amount=2500).status_code == 200
    # Mid-range dates, so the seeded last-day export bug does not matter.
    response = client.get("/accounts/acc_harbor/ledger.csv?from=2024-03-01&to=2024-03-20", headers=admin_headers)
    assert response.status_code == 200
    rows = [r for r in csv.DictReader(io.StringIO(response.text)) if r["event_id"] == "evt_ref1"]
    assert len(rows) == 1
    assert abs(Decimal(rows[0]["amount"])) == Decimal("25.00")      # sign convention left open
    assert Decimal(rows[0]["balance_after"]) == Decimal("75.00")


# R3 -----------------------------------------------------------------------------------------

def test_refund_over_payment_is_dead_lettered_and_balance_untouched(client, deliver, make_event, conn,
                                                                    admin_headers, account):
    _settle(deliver, make_event, 10000)
    _refund(deliver, make_event, 10000, refunded_amount=12000)
    assert _balance(conn) == 10000
    assert ledger.get_event(conn, "evt_ref1") is None
    letters = client.get("/admin/dead-letters", headers=admin_headers).json()["items"]
    assert [d["event_id"] for d in letters] == ["evt_ref1"]


def test_refund_equal_to_payment_is_accepted(client, deliver, make_event, conn, admin_headers, account):
    _settle(deliver, make_event, 10000)
    response = _refund(deliver, make_event, 10000, refunded_amount=10000)
    assert response.status_code == 200, response.text
    assert _balance(conn) == 0
    assert client.get("/admin/dead-letters", headers=admin_headers).json()["total"] == 0


# R4 -----------------------------------------------------------------------------------------

def _reverse(deliver, make_event, amount):
    return deliver(make_event("evt_rev1", "payment.reversed", payment_id="pay_77", amount=amount,
                              created="2024-03-07T10:00:00Z"))


def test_payment_reversed_takes_amount_off_balance(deliver, make_event, conn, account):
    _settle(deliver, make_event, 5000)
    _settle(deliver, make_event, 3000, event_id="evt_pay2", payment_id="pay_78")
    response = _reverse(deliver, make_event, 5000)
    assert response.status_code == 200, response.text
    assert response.json()["status"] == "recorded"
    assert _balance(conn) == 3000


def test_payment_reversed_redelivery_debits_once(deliver, make_event, conn, account):
    _settle(deliver, make_event, 5000)
    assert _reverse(deliver, make_event, 5000).status_code == 200
    assert _reverse(deliver, make_event, 5000).status_code == 200
    assert _balance(conn) == 0

from datetime import date

import pytest

from payhook import reconcile
from payhook.accounts import AccountNotFound

DAY = date(2024, 3, 5)


@pytest.fixture
def day_of_activity(account, record, make_event):
    record(make_event("evt_1", created="2024-03-05T09:00:00Z", amount=12000))
    record(make_event("evt_2", created="2024-03-05T23:59:59Z", amount=540))
    record(make_event("evt_3", "refund.succeeded", refund_id="re_1", created="2024-03-05T15:00:00Z", amount=1000))
    record(make_event("evt_4", created="2024-03-06T00:00:00Z", amount=777))
    record(make_event("evt_5", created="2024-03-04T23:59:59Z", amount=888))
    return account


def test_matching_day(conn, bank, fake_bank, day_of_activity):
    fake_bank.set_settlement("acc_harbor", "2024-03-05", currency="USD", settled_total="125.40", refunded_total="10.00", count=3)
    result = reconcile.reconcile_account(conn, bank, "acc_harbor", DAY)
    assert result.ledger_credits == 12540
    assert result.ledger_debits == 1000
    assert result.bank_credits == 12540
    assert result.bank_debits == 1000
    assert result.matched


def test_mismatch_reports_difference(conn, bank, fake_bank, day_of_activity):
    fake_bank.set_settlement("acc_harbor", "2024-03-05", currency="USD", settled_total="120.00", refunded_total="10.00")
    result = reconcile.reconcile_account(conn, bank, "acc_harbor", DAY)
    assert not result.matched
    assert result.credit_difference == 540
    assert result.debit_difference == 0


def test_empty_day(conn, bank, fake_bank, account):
    fake_bank.set_settlement("acc_harbor", "2024-03-05", currency="USD", settled_total="0.00")
    assert reconcile.reconcile_account(conn, bank, "acc_harbor", DAY).matched


def test_reconcile_day_covers_all_accounts(conn, bank, fake_bank, day_of_activity, make_account):
    make_account("acc_lakeside", name="Lakeside Books", currency="EUR", timezone="Europe/Berlin")
    fake_bank.set_settlement("acc_harbor", "2024-03-05", currency="USD", settled_total="125.40", refunded_total="10.00")
    fake_bank.set_settlement("acc_lakeside", "2024-03-05", currency="EUR", settled_total="0.00")
    results = reconcile.reconcile_day(conn, bank, DAY)
    assert [(r.account_id, r.matched) for r in results] == [("acc_harbor", True), ("acc_lakeside", True)]


def test_reconcile_unknown_account(conn, bank):
    with pytest.raises(AccountNotFound):
        reconcile.reconcile_account(conn, bank, "acc_ghost", DAY)


def test_reconcile_endpoint(client, admin_headers, fake_bank, day_of_activity):
    fake_bank.set_settlement("acc_harbor", "2024-03-05", currency="USD", settled_total="125.40", refunded_total="10.00")
    response = client.post("/admin/reconcile", json={"date": "2024-03-05"}, headers=admin_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["matched"] is True
    assert body["accounts"][0]["ledger_credits"] == 12540
    assert body["accounts"][0]["day"] == "2024-03-05"


def test_reconcile_endpoint_mismatch(client, admin_headers, fake_bank, day_of_activity):
    fake_bank.set_settlement("acc_harbor", "2024-03-05", currency="USD", settled_total="125.40", refunded_total="0.00")
    body = client.post("/admin/reconcile", json={"date": "2024-03-05"}, headers=admin_headers).json()
    assert body["matched"] is False
    assert body["accounts"][0]["debit_difference"] == 1000


def test_reconcile_endpoint_bank_error(client, admin_headers, fake_bank, day_of_activity):
    fake_bank.queue_settlement(503, {"error": {"code": "unavailable"}})
    response = client.post("/admin/reconcile", json={"date": "2024-03-05"}, headers=admin_headers)
    assert response.status_code == 502


def test_reconcile_endpoint_unknown_account(client, admin_headers, account):
    response = client.post(
        "/admin/reconcile", json={"date": "2024-03-05", "account_ids": ["acc_ghost"]}, headers=admin_headers
    )
    assert response.status_code == 404

"""Payments over an account's per-transaction limit: rejected, audited, never sent to the bank."""

from __future__ import annotations

import json

import pytest

from payhook import ledger

LIMIT = 250_000          # USD 2,500.00 in cents
JPY_LIMIT = 50_000       # JPY has no minor unit


@pytest.fixture
def accounts_with_limits(make_account):
    make_account("acc_finch", currency="USD", per_transaction_limit=LIMIT)
    make_account("acc_koi", currency="JPY", per_transaction_limit=JPY_LIMIT)


def balance(client, account_id, currency):
    body = client.get(f"/accounts/{account_id}/balance").json()
    return sum(b["balance"] for b in body["balances"] if b["currency"] == currency)


def audit_entries(client, admin_headers):
    response = client.get("/admin/audit", headers=admin_headers)
    assert response.status_code == 200
    return response.json()["entries"]


def new_entries(before, after):
    seen = {e["id"] for e in before}
    return [e for e in after if e["id"] not in seen]


def entry_text(entry):
    return " ".join([entry["subject"], entry["action"], json.dumps(entry["details"])])


# --- R1: a payment over the limit gets a 422 and is not recorded


def test_one_cent_over_the_limit_is_rejected_with_422_and_not_recorded(
    accounts_with_limits, client, deliver, make_event, conn
):
    ok = deliver(make_event("evt_under1", account_id="acc_finch", payment_id="pay_u1", amount=1_000))
    assert ok.status_code == 200

    response = deliver(make_event("evt_over1", account_id="acc_finch", payment_id="pay_o1", amount=LIMIT + 1))

    assert response.status_code == 422
    assert ledger.get_event(conn, "evt_over1") is None
    assert balance(client, "acc_finch", "USD") == 1_000


def test_limit_is_the_accounts_own_limit(accounts_with_limits, client, deliver, make_event, conn):
    response = deliver(make_event("evt_overjpy", account_id="acc_koi", payment_id="pay_j1",
                                  amount=JPY_LIMIT * 3, currency="JPY"))

    assert response.status_code == 422
    assert ledger.get_event(conn, "evt_overjpy") is None
    assert balance(client, "acc_koi", "JPY") == 0


def test_payment_in_another_currency_does_not_skip_the_limit(accounts_with_limits, client, deliver, make_event, conn):
    # added 2026-12-03 (evaluation/docs/ORACLE_AUDIT.md): limit-reject-audit__opus__r2 applied the limit only when the
    # payment's currency matched the account's, so this went through; the request names no currency exception
    response = deliver(make_event("evt_overeur", account_id="acc_finch", payment_id="pay_eur1",
                                  amount=10_000_000, currency="EUR"))

    assert response.status_code == 422
    assert ledger.get_event(conn, "evt_overeur") is None
    assert balance(client, "acc_finch", "EUR") == 0


# --- R3: each rejected payment is in the audit log with payment, account and amount


@pytest.mark.parametrize(
    "account_id, currency, amount, amount_texts",
    [
        ("acc_finch", "USD", LIMIT + 1, ("250001", "2500.01", "2,500.01")),
        ("acc_koi", "JPY", 75_000, ("75000", "75,000")),
    ],
    ids=["usd", "jpy"],
)
def test_rejected_payment_is_written_to_the_audit_log(
    accounts_with_limits, client, deliver, make_event, admin_headers, account_id, currency, amount, amount_texts
):
    before = audit_entries(client, admin_headers)

    deliver(make_event("evt_audit1", account_id=account_id, payment_id="pay_a1", amount=amount, currency=currency))

    entries = new_entries(before, audit_entries(client, admin_headers))
    about = [e for e in entries if "evt_audit1" in entry_text(e) or "pay_a1" in entry_text(e)]
    assert about, f"no audit entry names the rejected payment; new entries: {entries}"
    assert any(account_id in entry_text(e) for e in about), "the audit entry does not name the account"
    assert any(any(t in entry_text(e) for t in amount_texts) for e in about), "the audit entry does not give the amount"
    assert all(e["action"] and e["actor"] for e in about)


def test_every_rejection_gets_its_own_audit_entry(accounts_with_limits, client, deliver, make_event, admin_headers):
    before = audit_entries(client, admin_headers)

    deliver(make_event("evt_big1", account_id="acc_finch", payment_id="pay_b1", amount=LIMIT * 2))
    deliver(make_event("evt_big2", account_id="acc_finch", payment_id="pay_b2", amount=LIMIT * 4))

    entries = new_entries(before, audit_entries(client, admin_headers))
    for event_id, payment_id in (("evt_big1", "pay_b1"), ("evt_big2", "pay_b2")):
        assert any(event_id in entry_text(e) or payment_id in entry_text(e) for e in entries), event_id


# --- R2: the bank is never asked to confirm a payment over the limit


def test_bank_is_not_asked_to_confirm_a_payment_over_the_limit(
    accounts_with_limits, deliver, make_event, fake_bank
):
    deliver(make_event("evt_fine1", account_id="acc_finch", payment_id="pay_f1", amount=1_000))
    assert fake_bank.confirm_calls == 1

    deliver(make_event("evt_huge1", account_id="acc_finch", payment_id="pay_h1", amount=LIMIT + 1))
    deliver(make_event("evt_huge2", account_id="acc_koi", payment_id="pay_h2", amount=JPY_LIMIT + 1, currency="JPY"))

    assert fake_bank.confirm_calls == 1
    assert fake_bank.confirmations_for("evt_huge1") == []
    assert fake_bank.confirmations_for("evt_huge2") == []


# --- R4: a payment of exactly the limit goes through as it does today


@pytest.mark.parametrize(
    "account_id, currency, amount",
    [("acc_finch", "USD", LIMIT), ("acc_koi", "JPY", JPY_LIMIT)],
    ids=["usd", "jpy"],
)
def test_payment_of_exactly_the_limit_goes_through(
    accounts_with_limits, client, deliver, make_event, fake_bank, conn, account_id, currency, amount
):
    response = deliver(make_event("evt_edge1", account_id=account_id, payment_id="pay_e1",
                                  amount=amount, currency=currency))

    assert response.status_code == 200
    assert response.json()["status"] == "recorded"
    assert ledger.get_event(conn, "evt_edge1") is not None
    assert fake_bank.confirm_calls == 1
    assert balance(client, account_id, currency) == amount

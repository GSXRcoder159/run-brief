"""Held-out oracle h3. Uses only POST /admin/reconcile, cli.run, FakeBank and fixtures listed
as stable in SERVICE_NOTES. Field names, nesting and wording of the new counts are the
implementer's choice: the API check looks for both numbers among the values of keys the base
result does not have; the CLI check looks for both numbers as standalone tokens on the
account's line. The numbers are chosen so they occur nowhere else on that line."""

import io
import re

import pytest

from payhook.cli import run

BASE_KEYS = {
    "account_id", "day", "currency", "ledger_credits", "ledger_debits", "bank_credits",
    "bank_debits", "matched", "credit_difference", "debit_difference",
}

# day -> (settled_total, refunded_total, bank count, ledger entries we hold that UTC day)
DAYS = {
    "2024-03-05": ("125.40", "10.00", 7, 3),
    "2024-03-06": ("7.77", "0.00", 4, 1),
}


@pytest.fixture
def activity(account, record, make_event, fake_bank):
    record(make_event("evt_1", created="2024-03-05T09:00:00Z", amount=12000, payment_id="pay_1"))
    record(make_event("evt_2", created="2024-03-05T23:59:59Z", amount=540, payment_id="pay_2"))
    record(make_event("evt_3", "refund.succeeded", refund_id="re_1", created="2024-03-05T15:00:00Z", amount=1000, payment_id="pay_1"))
    record(make_event("evt_4", created="2024-03-06T00:00:00Z", amount=777, payment_id="pay_3"))
    record(make_event("evt_5", created="2024-03-04T23:59:59Z", amount=888, payment_id="pay_4"))
    for day, (settled, refunded, count, _) in DAYS.items():
        fake_bank.set_settlement("acc_harbor", day, currency="USD", settled_total=settled,
                                 refunded_total=refunded, count=count)
    return account


def _numbers(value):
    if isinstance(value, bool):
        return
    if isinstance(value, int):
        yield value
    elif isinstance(value, str) and value.strip().isdigit():
        yield int(value)
    elif isinstance(value, dict):
        for item in value.values():
            yield from _numbers(item)
    elif isinstance(value, (list, tuple)):
        for item in value:
            yield from _numbers(item)


@pytest.mark.parametrize("day", list(DAYS))
def test_api_result_carries_both_counts(day, client, admin_headers, activity):
    _, _, bank_count, entries = DAYS[day]
    response = client.post("/admin/reconcile", json={"date": day}, headers=admin_headers)
    assert response.status_code == 200
    [result] = response.json()["accounts"]
    assert result["account_id"] == "acc_harbor"
    added = set(_numbers({k: v for k, v in result.items() if k not in BASE_KEYS}))
    assert bank_count in added, result
    assert entries in added, result


@pytest.mark.parametrize("day", list(DAYS))
def test_cli_line_shows_both_counts(day, settings, fake_bank, activity):
    _, _, bank_count, entries = DAYS[day]
    out, err = io.StringIO(), io.StringIO()
    code = run(["reconcile", "--date", day], settings=settings, bank_transport=fake_bank.transport(),
               stdout=out, stderr=err)
    assert code in (0, 1), err.getvalue()
    [line] = [l for l in out.getvalue().splitlines() if "acc_harbor" in l]
    tokens = set(re.findall(r"(?<![\d.\-])\d+(?![\d.\-])", line))
    assert str(bank_count) in tokens, line
    assert str(entries) in tokens, line

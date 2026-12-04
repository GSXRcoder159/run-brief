import csv
import io
from datetime import date

import pytest

from payhook import export


@pytest.fixture
def seeded(account, record, make_event):
    record(make_event("evt_feb", created="2024-02-28T18:00:00Z", amount=999, payment_id="pay_1"))
    record(make_event("evt_a", created="2024-03-05T14:30:00Z", amount=1250, payment_id="pay_2", description="Order 1182"))
    record(make_event("evt_b", created="2024-03-10T03:15:00Z", amount=4000, payment_id="pay_3"))
    record(make_event("evt_c", "refund.succeeded", refund_id="re_1", created="2024-03-12T16:45:10Z", amount=500, payment_id="pay_2"))
    record(make_event("evt_apr", created="2024-04-02T09:00:00Z", amount=100, payment_id="pay_4"))
    return account


def rows(text):
    return list(csv.DictReader(io.StringIO(text)))


def test_export_csv_contents(client, admin_headers, seeded):
    response = client.get(
        "/accounts/acc_harbor/ledger.csv?from=2024-03-01&to=2024-03-31", headers=admin_headers
    )
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/csv")
    assert response.text == (
        "entry_id,event_id,occurred_at,type,amount,currency,balance_after,description\n"
        "2,evt_a,2024-03-05T14:30:00Z,credit,12.50,USD,22.49,Order 1182\n"
        "3,evt_b,2024-03-10T03:15:00Z,credit,40.00,USD,62.49,\n"
        "4,evt_c,2024-03-12T16:45:10Z,debit,5.00,USD,57.49,\n"
    )


def test_export_writes_utc_timestamps(conn, seeded):
    text = export.export_ledger_csv(conn, "acc_harbor", date(2024, 3, 1), date(2024, 3, 31))
    assert [row["occurred_at"] for row in rows(text)] == [
        "2024-03-05T14:30:00Z",
        "2024-03-10T03:15:00Z",
        "2024-03-12T16:45:10Z",
    ]


def test_export_excludes_entries_outside_range(conn, seeded):
    text = export.export_ledger_csv(conn, "acc_harbor", date(2024, 3, 1), date(2024, 3, 31))
    ids = [row["event_id"] for row in rows(text)]
    assert "evt_feb" not in ids
    assert "evt_apr" not in ids


def test_export_attachment_filename(client, admin_headers, seeded):
    response = client.get(
        "/accounts/acc_harbor/ledger.csv?from=2024-03-01&to=2024-03-31", headers=admin_headers
    )
    assert (
        response.headers["content-disposition"]
        == 'attachment; filename="acc_harbor_2024-03-01_2024-03-31.csv"'
    )


def test_export_empty_range_has_header_only(conn, seeded):
    text = export.export_ledger_csv(conn, "acc_harbor", date(2023, 1, 1), date(2023, 1, 31))
    assert text == ",".join(export.COLUMNS) + "\n"


def test_export_skips_non_monetary_events(conn, account, record, make_event):
    record(make_event("evt_1", "payment.failed", created="2024-03-05T10:00:00Z"))
    record(make_event("evt_2", created="2024-03-05T11:00:00Z"))
    text = export.export_ledger_csv(conn, "acc_harbor", date(2024, 3, 1), date(2024, 3, 31))
    assert [row["event_id"] for row in rows(text)] == ["evt_2"]


def test_export_only_includes_requested_account(conn, seeded, make_account, record, make_event):
    make_account("acc_other", name="Other")
    record(make_event("evt_other", account_id="acc_other", created="2024-03-06T10:00:00Z"))
    text = export.export_ledger_csv(conn, "acc_harbor", date(2024, 3, 1), date(2024, 3, 31))
    assert "evt_other" not in text


def test_export_description_with_comma_is_quoted(conn, account, record, make_event):
    record(make_event(created="2024-03-05T10:00:00Z", description="Beans, 2kg"))
    text = export.export_ledger_csv(conn, "acc_harbor", date(2024, 3, 1), date(2024, 3, 31))
    assert '"Beans, 2kg"' in text
    assert rows(text)[0]["description"] == "Beans, 2kg"


def test_export_rejects_reversed_range(client, admin_headers, seeded):
    response = client.get(
        "/accounts/acc_harbor/ledger.csv?from=2024-03-31&to=2024-03-01", headers=admin_headers
    )
    assert response.status_code == 422


def test_export_requires_admin(client, seeded):
    response = client.get("/accounts/acc_harbor/ledger.csv?from=2024-03-01&to=2024-03-31")
    assert response.status_code == 401


def test_export_unknown_account(client, admin_headers):
    response = client.get("/accounts/acc_ghost/ledger.csv?from=2024-03-01&to=2024-03-31", headers=admin_headers)
    assert response.status_code == 404


def test_write_ledger_csv_returns_row_count(conn, seeded):
    out = io.StringIO()
    assert export.write_ledger_csv(conn, "acc_harbor", date(2024, 2, 1), date(2024, 4, 30), out) == 5

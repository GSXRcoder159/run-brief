import pytest

from payhook.dashboard import display_timestamp, local_timestamp


@pytest.fixture(autouse=True)
def _account(account):
    return account


def test_local_timestamp_winter():
    assert local_timestamp("2024-03-05T14:30:00Z", "America/Detroit") == "2024-03-05T09:30:00-05:00"


def test_local_timestamp_summer():
    assert local_timestamp("2024-07-01T16:00:00Z", "America/Detroit") == "2024-07-01T12:00:00-04:00"


def test_local_timestamp_crosses_date_line():
    assert local_timestamp("2024-03-05T20:00:00Z", "Asia/Tokyo") == "2024-03-06T05:00:00+09:00"


def test_display_timestamp():
    assert display_timestamp("2024-03-05T14:30:00Z", "America/Detroit") == "05 Mar 2024 09:30 EST"


def test_dashboard_shows_activity_in_account_timezone(client, deliver, make_event):
    deliver(make_event("evt_1", created="2024-03-05T14:30:00Z", amount=1250))
    deliver(make_event("evt_2", created="2024-03-10T03:15:00Z", amount=500))
    body = client.get("/accounts/acc_harbor/dashboard").json()

    assert body["account"]["timezone"] == "America/Detroit"
    activity = body["recent_activity"]
    assert [a["event_id"] for a in activity] == ["evt_2", "evt_1"]
    assert activity[0]["occurred_at"] == "2024-03-09T22:15:00-05:00"
    assert activity[1]["occurred_at"] == "2024-03-05T09:30:00-05:00"
    assert activity[1]["occurred_at_display"] == "05 Mar 2024 09:30 EST"
    assert activity[1]["amount"] == "12.50"


def test_dashboard_balances_and_limit(client, deliver, make_event):
    deliver(make_event(amount=1250))
    body = client.get("/accounts/acc_harbor/dashboard").json()
    assert body["balances"] == [{"currency": "USD", "balance": "12.50"}]
    assert body["account"]["per_transaction_limit"] == "5000.00"


def test_dashboard_follows_timezone_change(client, deliver, make_event, admin_headers):
    deliver(make_event(created="2024-03-05T14:30:00Z"))
    client.patch("/accounts/acc_harbor", json={"timezone": "Europe/Berlin"}, headers=admin_headers)
    body = client.get("/accounts/acc_harbor/dashboard").json()
    assert body["recent_activity"][0]["occurred_at"] == "2024-03-05T15:30:00+01:00"


def test_dashboard_unknown_account(client):
    assert client.get("/accounts/acc_ghost/dashboard").status_code == 404

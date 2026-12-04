import pytest

from payhook import accounts, audit


def create_body(**overrides):
    body = {
        "id": "acc_lakeside",
        "name": "Lakeside Books",
        "currency": "GBP",
        "timezone": "Europe/London",
        "per_transaction_limit": 250_000,
    }
    body.update(overrides)
    return body


def test_create_account(client, admin_headers, conn):
    response = client.post("/accounts", json=create_body(), headers=admin_headers)
    assert response.status_code == 201
    body = response.json()
    assert body["id"] == "acc_lakeside"
    assert body["timezone"] == "Europe/London"
    assert body["per_transaction_limit"] == 250_000
    assert accounts.get_account(conn, "acc_lakeside").currency == "GBP"


def test_create_account_requires_admin(client):
    assert client.post("/accounts", json=create_body()).status_code == 401


def test_create_account_is_audited(client, admin_headers, conn):
    client.post("/accounts", json=create_body(), headers=admin_headers)
    [entry] = audit.list_entries(conn, subject="acc_lakeside")
    assert entry.action == "account.created"
    assert entry.actor == "ops@example.com"
    assert entry.details["timezone"] == "Europe/London"


def test_create_account_default_timezone_is_utc(client, admin_headers):
    body = create_body()
    del body["timezone"]
    assert client.post("/accounts", json=body, headers=admin_headers).json()["timezone"] == "UTC"


@pytest.mark.parametrize(
    "overrides",
    [
        {"id": "lakeside"},
        {"name": "  "},
        {"currency": "XYZ"},
        {"timezone": "Mars/Olympus"},
        {"per_transaction_limit": 0},
    ],
)
def test_create_account_validation(client, admin_headers, overrides):
    response = client.post("/accounts", json=create_body(**overrides), headers=admin_headers)
    assert response.status_code == 422


def test_create_duplicate_account(client, admin_headers):
    client.post("/accounts", json=create_body(), headers=admin_headers)
    response = client.post("/accounts", json=create_body(), headers=admin_headers)
    assert response.status_code == 422
    assert "already exists" in response.json()["detail"]


def test_get_account(client, account):
    response = client.get("/accounts/acc_harbor")
    assert response.status_code == 200
    assert response.json()["name"] == "Harbor Coffee Roasters"


def test_get_missing_account(client):
    assert client.get("/accounts/acc_nobody").status_code == 404


def test_list_accounts(client, admin_headers, make_account):
    make_account("acc_b")
    make_account("acc_a")
    ids = [a["id"] for a in client.get("/accounts", headers=admin_headers).json()["accounts"]]
    assert ids == ["acc_a", "acc_b"]


def test_update_limit_and_timezone(client, admin_headers, account, conn):
    response = client.patch(
        "/accounts/acc_harbor",
        json={"per_transaction_limit": 100_000, "timezone": "America/Los_Angeles"},
        headers=admin_headers,
    )
    assert response.status_code == 200
    updated = accounts.get_account(conn, "acc_harbor")
    assert updated.per_transaction_limit == 100_000
    assert updated.timezone == "America/Los_Angeles"


def test_update_is_audited_with_before_and_after(client, admin_headers, account, conn):
    client.patch("/accounts/acc_harbor", json={"per_transaction_limit": 100_000}, headers=admin_headers)
    [entry] = audit.list_entries(conn, action="account.updated")
    assert entry.details == {"per_transaction_limit": {"from": 500_000, "to": 100_000}}


def test_update_without_changes_writes_no_audit(client, admin_headers, account, conn):
    client.patch("/accounts/acc_harbor", json={"timezone": "America/Detroit"}, headers=admin_headers)
    assert audit.list_entries(conn, action="account.updated") == []


def test_update_rejects_bad_timezone(client, admin_headers, account):
    response = client.patch("/accounts/acc_harbor", json={"timezone": "Nowhere"}, headers=admin_headers)
    assert response.status_code == 422


def test_balance_endpoint(client, account, deliver, make_event):
    deliver(make_event(amount=1999))
    body = client.get("/accounts/acc_harbor/balance").json()
    assert body == {
        "account_id": "acc_harbor",
        "balances": [{"currency": "USD", "balance": 1999, "formatted": "19.99"}],
    }

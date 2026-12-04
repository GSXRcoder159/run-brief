import json
from datetime import datetime, timedelta, timezone

import pytest

from payhook import audit, dead_letters, ledger


@pytest.fixture(autouse=True)
def _account(account):
    return account


def add_letter(conn, event=None, *, reason="data.currency: unsupported currency 'XYZ'", received_at=None):
    payload = json.dumps(event) if event is not None else "{}"
    return dead_letters.add(
        conn,
        payload=payload,
        reason=reason,
        event_id=(event or {}).get("id"),
        event_type=(event or {}).get("type"),
        received_at=received_at,
    )


def test_admin_routes_require_token(client):
    assert client.get("/admin/dead-letters").status_code == 401
    assert client.get("/admin/dead-letters", headers={"X-Admin-Token": "nope"}).status_code == 401


def test_list_dead_letters(client, conn, admin_headers, make_event):
    add_letter(conn, make_event("evt_1"))
    add_letter(conn, make_event("evt_2"))
    response = client.get("/admin/dead-letters", headers=admin_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 2
    assert [item["event_id"] for item in body["items"]] == ["evt_1", "evt_2"]
    assert body["items"][0]["attempts"] == 0


def test_list_dead_letters_pagination(client, conn, admin_headers, make_event):
    for n in range(5):
        add_letter(conn, make_event(f"evt_{n}"))
    body = client.get("/admin/dead-letters?limit=2&offset=2", headers=admin_headers).json()
    assert body["total"] == 5
    assert [item["event_id"] for item in body["items"]] == ["evt_2", "evt_3"]


def test_get_dead_letter(client, conn, admin_headers, make_event):
    letter_id = add_letter(conn, make_event())
    response = client.get(f"/admin/dead-letters/{letter_id}", headers=admin_headers)
    assert response.status_code == 200
    assert response.json()["id"] == letter_id


def test_requeue_fixed_payload_records_event(client, conn, admin_headers, make_event, fake_bank):
    letter_id = add_letter(conn, make_event(amount=800))
    response = client.post(f"/admin/dead-letters/{letter_id}/requeue", headers=admin_headers)
    assert response.status_code == 200
    assert response.json() == {"status": "recorded", "event_id": "evt_1001"}
    assert ledger.get_balance(conn, "acc_harbor", "USD") == 800
    assert dead_letters.count(conn) == 0
    assert fake_bank.confirm_calls == 1


def test_requeue_is_audited(client, conn, admin_headers, make_event):
    letter_id = add_letter(conn, make_event())
    client.post(f"/admin/dead-letters/{letter_id}/requeue", headers=admin_headers)
    [entry] = audit.list_entries(conn, action="dead_letter.requeued")
    assert entry.actor == "ops@example.com"
    assert entry.subject == "evt_1001"
    assert entry.details == {"dead_letter_id": letter_id, "result": "recorded"}


def test_requeue_still_invalid_counts_attempt(client, conn, admin_headers, make_event):
    letter_id = add_letter(conn, make_event(currency="XYZ"))
    response = client.post(f"/admin/dead-letters/{letter_id}/requeue", headers=admin_headers)
    assert response.status_code == 422
    assert response.json()["status"] == "failed"
    letter = dead_letters.get(conn, letter_id)
    assert letter.attempts == 1
    assert letter.last_attempt_at is not None
    assert audit.list_entries(conn, action="dead_letter.requeued") == []


def test_requeue_bank_failure_keeps_dead_letter(client, conn, admin_headers, make_event, fake_bank):
    letter_id = add_letter(conn, make_event())
    fake_bank.fail_confirm(503)
    response = client.post(f"/admin/dead-letters/{letter_id}/requeue", headers=admin_headers)
    assert response.status_code == 502
    letter = dead_letters.get(conn, letter_id)
    assert letter.attempts == 1
    assert letter.reason == "bank confirmation failed"
    assert ledger.count_events(conn) == 0


def test_requeue_unknown_account(client, conn, admin_headers, make_event):
    letter_id = add_letter(conn, make_event(account_id="acc_gone"))
    response = client.post(f"/admin/dead-letters/{letter_id}/requeue", headers=admin_headers)
    assert response.status_code == 404
    assert dead_letters.get(conn, letter_id).attempts == 1


def test_requeue_already_recorded_event_is_duplicate(client, conn, admin_headers, make_event, deliver, fake_bank):
    event = make_event()
    deliver(event)
    letter_id = add_letter(conn, event)
    response = client.post(f"/admin/dead-letters/{letter_id}/requeue", headers=admin_headers)
    assert response.json() == {"status": "duplicate", "event_id": "evt_1001"}
    assert fake_bank.confirm_calls == 1
    assert dead_letters.count(conn) == 0


def test_requeue_missing(client, admin_headers):
    assert client.post("/admin/dead-letters/42/requeue", headers=admin_headers).status_code == 404


def test_purge_all(client, conn, admin_headers, make_event):
    add_letter(conn, make_event("evt_1"))
    add_letter(conn, make_event("evt_2"))
    response = client.delete("/admin/dead-letters", headers=admin_headers)
    assert response.json() == {"deleted": 2}
    assert dead_letters.count(conn) == 0


def test_purge_older_than(client, conn, admin_headers, make_event):
    now = datetime.now(timezone.utc)
    add_letter(conn, make_event("evt_old"), received_at=now - timedelta(days=40))
    add_letter(conn, make_event("evt_new"), received_at=now - timedelta(days=2))
    response = client.delete("/admin/dead-letters?older_than_days=30", headers=admin_headers)
    assert response.json() == {"deleted": 1}
    assert [d.event_id for d in dead_letters.list_dead_letters(conn)] == ["evt_new"]


def test_purge_is_audited(client, conn, admin_headers, make_event):
    add_letter(conn, make_event())
    client.delete("/admin/dead-letters", headers=admin_headers)
    [entry] = audit.list_entries(conn, action="dead_letter.purged")
    assert entry.details == {"deleted": 1, "older_than": None}
    assert entry.actor == "ops@example.com"


def test_webhook_then_fix_then_requeue(deliver, client, conn, admin_headers, make_event):
    bad = make_event(account_id="acc_harbor", currency="usd")
    response = deliver(bad)
    letter_id = response.json()["dead_letter_id"]

    fixed = dict(bad, data=dict(bad["data"], currency="USD"))
    conn.execute("UPDATE dead_letters SET payload = ? WHERE id = ?", (json.dumps(fixed), letter_id))

    requeued = client.post(f"/admin/dead-letters/{letter_id}/requeue", headers=admin_headers)
    assert requeued.status_code == 200
    assert ledger.get_balance(conn, "acc_harbor", "USD") == 1250

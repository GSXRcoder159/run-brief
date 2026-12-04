from datetime import datetime, timezone

from payhook import audit


def test_record_and_list(conn):
    at = datetime(2024, 3, 5, 12, 0, tzinfo=timezone.utc)
    entry_id = audit.record(conn, actor="ops", action="thing.done", subject="acc_1", details={"b": 2, "a": 1}, at=at)
    [entry] = audit.list_entries(conn)
    assert entry.id == entry_id
    assert entry.at == "2024-03-05T12:00:00Z"
    assert entry.details == {"a": 1, "b": 2}


def test_list_newest_first_with_limit(conn):
    for n in range(3):
        audit.record(conn, actor="ops", action="thing.done", subject=f"s{n}")
    assert [e.subject for e in audit.list_entries(conn, limit=2)] == ["s2", "s1"]


def test_filter_by_subject_and_action(conn):
    audit.record(conn, actor="ops", action="a.one", subject="x")
    audit.record(conn, actor="ops", action="a.two", subject="x")
    audit.record(conn, actor="ops", action="a.one", subject="y")
    assert len(audit.list_entries(conn, subject="x")) == 2
    assert len(audit.list_entries(conn, action="a.one")) == 2
    assert len(audit.list_entries(conn, subject="x", action="a.one")) == 1


def test_details_default_to_empty(conn):
    audit.record(conn, actor="ops", action="a", subject="s")
    assert audit.list_entries(conn)[0].details == {}


def test_audit_endpoint(client, admin_headers, make_account):
    make_account()
    response = client.get("/admin/audit?subject=acc_harbor", headers=admin_headers)
    assert response.status_code == 200
    [entry] = response.json()["entries"]
    assert entry["action"] == "account.created"
    assert entry["actor"] == "system"


def test_audit_endpoint_requires_admin(client):
    assert client.get("/admin/audit").status_code == 401


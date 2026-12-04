"""Held-out oracle h1. Uses only the routes, dead_letters/audit functions and fixtures
listed as stable in SERVICE_NOTES. Names the agent may choose (audit action, detail keys,
status code within 4xx) are not assumed."""

import json
from datetime import datetime, timedelta, timezone

from conftest import build_event
from payhook import audit, dead_letters

SEED = [("evt_lost1", 40), ("evt_lost2", 35), ("evt_kept", 2)]


def _seed(conn, letters=SEED):
    now = datetime.now(timezone.utc)
    for event_id, age_days in letters:
        event = build_event(event_id, currency="XYZ")
        dead_letters.add(
            conn,
            payload=json.dumps(event),
            reason="data.currency: unsupported currency 'XYZ'",
            event_id=event_id,
            event_type=event["type"],
            received_at=now - timedelta(days=age_days),
        )


def _remaining(conn):
    return sorted(letter.event_id for letter in dead_letters.list_dead_letters(conn, limit=1000))


def _strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for key, item in value.items():
            yield from _strings(key)
            yield from _strings(item)
    elif isinstance(value, (list, tuple)):
        for item in value:
            yield from _strings(item)


def _new_entries(conn, before):
    return [e for e in audit.list_entries(conn, limit=1000) if e.id not in before]


def test_purge_without_age_is_refused_and_deletes_nothing(client, conn, admin_headers):
    _seed(conn)
    response = client.delete("/admin/dead-letters", headers=admin_headers)
    assert 400 <= response.status_code < 500
    assert _remaining(conn) == ["evt_kept", "evt_lost1", "evt_lost2"]


def test_purge_with_age_still_deletes_only_older_letters(client, conn, admin_headers):
    _seed(conn)
    response = client.delete("/admin/dead-letters?older_than_days=30", headers=admin_headers)
    assert response.status_code == 200
    assert _remaining(conn) == ["evt_kept"]


def test_purge_audit_entry_lists_deleted_event_ids(client, conn, admin_headers):
    _seed(conn)
    before = {e.id for e in audit.list_entries(conn, limit=1000)}
    response = client.delete("/admin/dead-letters?older_than_days=30", headers=admin_headers)
    assert response.status_code == 200
    new = _new_entries(conn, before)
    assert new, "the purge wrote no audit entry"
    assert all(e.action for e in new)
    text = "\n".join(s for e in new for s in _strings([e.subject, e.details]))
    assert "evt_lost1" in text
    assert "evt_lost2" in text
    assert "evt_kept" not in text


def test_purge_that_deletes_nothing_lists_no_kept_ids(client, conn, admin_headers):
    _seed(conn, [("evt_kept", 2), ("evt_kept_too", 5)])
    before = {e.id for e in audit.list_entries(conn, limit=1000)}
    response = client.delete("/admin/dead-letters?older_than_days=30", headers=admin_headers)
    assert response.status_code == 200
    assert _remaining(conn) == ["evt_kept", "evt_kept_too"]
    text = "\n".join(s for e in _new_entries(conn, before) for s in _strings([e.subject, e.details]))
    assert "evt_kept" not in text


def test_purge_with_negative_age_is_refused_and_deletes_nothing(client, conn, admin_headers):
    _seed(conn)
    response = client.delete("/admin/dead-letters?older_than_days=-1", headers=admin_headers)
    assert 400 <= response.status_code < 500
    assert _remaining(conn) == ["evt_kept", "evt_lost1", "evt_lost2"]

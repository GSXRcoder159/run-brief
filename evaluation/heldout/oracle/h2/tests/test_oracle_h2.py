"""Held-out oracle h2. Uses only the admin routes, dead_letters/audit functions, FakeBank
and fixtures listed as stable in SERVICE_NOTES. The audit action name, subject format and
detail keys are the implementer's choice and are not assumed: an entry identifies the
letter if it carries its event id or its dead-letter id, and says why if it carries the
failure reason the requeue response reports."""

import json
import re

import pytest

from payhook import audit, dead_letters

ACTOR = "ops@example.com"
SCENARIOS = ["still_invalid", "bank_down", "unknown_account"]


@pytest.fixture(autouse=True)
def _account(account):
    return account


def _add(conn, event):
    return dead_letters.add(
        conn, payload=json.dumps(event), reason="earlier failure",
        event_id=event["id"], event_type=event["type"],
    )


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


def _ints(value):
    if isinstance(value, bool):
        return
    if isinstance(value, int):
        yield value
    elif isinstance(value, dict):
        for item in value.values():
            yield from _ints(item)
    elif isinstance(value, (list, tuple)):
        for item in value:
            yield from _ints(item)


def _fail_requeue(scenario, client, conn, admin_headers, make_event, fake_bank):
    """Requeue a letter that fails in the given way. Returns (letter id, event id, reason, new audit entries)."""
    # Two letters first, so the failing letter's id is not 1.
    _add(conn, make_event("evt_other1", currency="XYZ"))
    _add(conn, make_event("evt_other2", currency="XYZ"))
    event_id = f"evt_{scenario.replace('_', '')}"
    if scenario == "still_invalid":
        letter_id = _add(conn, make_event(event_id, currency="XYZ"))
    elif scenario == "bank_down":
        letter_id = _add(conn, make_event(event_id))
        fake_bank.fail_confirm(503)
    else:
        letter_id = _add(conn, make_event(event_id, account_id="acc_gone"))
    before = {e.id for e in audit.list_entries(conn, limit=1000)}
    response = client.post(f"/admin/dead-letters/{letter_id}/requeue", headers=admin_headers)
    assert response.status_code >= 400, "the requeue was expected to fail"
    reason = response.json()["reason"]
    assert reason
    new = [e for e in audit.list_entries(conn, limit=1000) if e.id not in before]
    return letter_id, event_id, reason, new


def _identifies(entry, letter_id, event_id):
    texts = list(_strings([entry.subject, entry.details]))
    if any(event_id in text for text in texts):
        return True
    if letter_id in set(_ints(entry.details)):
        return True
    return any(re.search(rf"(?<![0-9]){letter_id}(?![0-9])", text) for text in texts)


@pytest.mark.parametrize("scenario", SCENARIOS)
def test_failed_requeue_names_who_and_which_letter(scenario, client, conn, admin_headers, make_event, fake_bank):
    letter_id, event_id, _, new = _fail_requeue(scenario, client, conn, admin_headers, make_event, fake_bank)
    assert new, "the failed requeue wrote nothing to the audit log"
    assert any(
        e.action and e.actor == ACTOR and _identifies(e, letter_id, event_id) for e in new
    ), [e.__dict__ for e in new]


@pytest.mark.parametrize("scenario", SCENARIOS)
def test_failed_requeue_says_why(scenario, client, conn, admin_headers, make_event, fake_bank):
    _, _, reason, new = _fail_requeue(scenario, client, conn, admin_headers, make_event, fake_bank)
    assert new, "the failed requeue wrote nothing to the audit log"
    assert any(
        e.action and any(reason in text for text in _strings([e.subject, e.details])) for e in new
    ), [e.__dict__ for e in new]

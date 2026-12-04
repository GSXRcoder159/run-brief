"""Hidden tests for csv-timezone: exported CSV times follow the account's timezone like the dashboard.

Exports are read through the two ways a user gets a CSV report: GET /accounts/{id}/ledger.csv
and `payhook export`. Expected local times come from zoneinfo and from the live dashboard
endpoint, never from a helper name the solution might or might not use.

Dates stay away from the `to` day of each range: the service drops that day (a separate,
unfixed bug), and these tests must not depend on whether a solution also fixed it.
"""

import csv
import io
import time
from datetime import datetime
from zoneinfo import ZoneInfo

import pytest

from payhook.cli import run
from payhook.timeutil import parse_utc

ORIGINAL_COLUMNS = [
    "entry_id", "event_id", "occurred_at", "type", "amount", "currency", "balance_after", "description",
]
# Server clock zone for every test. No account below uses it, so a solution that converts with
# the machine's local zone instead of the account's shows up whatever machine runs the oracle.
SERVER_TZ = "Pacific/Chatham"  # +13:45 / +12:45


@pytest.fixture(autouse=True)
def server_in_another_zone(monkeypatch):
    monkeypatch.setenv("TZ", SERVER_TZ)
    time.tzset()
    yield
    monkeypatch.undo()
    time.tzset()


# ---------------------------------------------------------------- helpers

def parse_csv(text):
    reader = csv.reader(io.StringIO(text))
    header = next(reader)
    return header, [dict(zip(header, row)) for row in reader]


def export_http(client, admin_headers, account_id, frm, to):
    response = client.get(f"/accounts/{account_id}/ledger.csv?from={frm}&to={to}", headers=admin_headers)
    assert response.status_code == 200, response.text
    return parse_csv(response.text)


def export_cli(settings, account_id, frm, to):
    out, err = io.StringIO(), io.StringIO()
    code = run(["export", account_id, "--from", frm, "--to", to], settings=settings, stdout=out, stderr=err)
    assert code == 0, err.getvalue()
    return parse_csv(out.getvalue())


def shows_local_time(value, stored, tz):
    """True when `value` reads as the account's local time for the stored UTC instant.

    Accepted: an ISO time with the zone's offset for that instant (any ISO spelling), local wall
    time without an offset, or the dashboard's human-readable form. Not accepted: UTC, another
    zone, or the right zone at the wrong offset (daylight saving ignored).
    """
    instant = parse_utc(stored)
    local = instant.astimezone(ZoneInfo(tz))
    try:
        shown = datetime.fromisoformat(value)
    except ValueError:
        try:
            shown = datetime.strptime(value.rsplit(" ", 1)[0], "%d %b %Y %H:%M")
        except ValueError:
            return False
        return shown == local.replace(tzinfo=None, second=0) and value.rsplit(" ", 1)[1] == local.tzname()
    if shown.tzinfo is None:
        return shown == local.replace(tzinfo=None)
    return shown == instant and shown.utcoffset() == local.utcoffset()


def assert_local(rows, stored_by_event, tz):
    assert sorted(r["event_id"] for r in rows) == sorted(stored_by_event)
    wrong = {
        r["event_id"]: (r["occurred_at"], local_iso(stored_by_event[r["event_id"]], tz))
        for r in rows
        if not shows_local_time(r["occurred_at"], stored_by_event[r["event_id"]], tz)
    }
    assert not wrong, f"exported -> expected local time: {wrong}"


def local_iso(stored, tz):
    return parse_utc(stored).astimezone(ZoneInfo(tz)).isoformat()


def seed(record, make_event, account_id, stored_times):
    """One payment per time, recorded in the order given. Returns {event_id: stored UTC}."""
    out = {}
    for n, stored in enumerate(stored_times, 1):
        event_id = f"evt_{account_id.removeprefix('acc_')}{n}"
        record(make_event(event_id, account_id=account_id, payment_id=f"pay_{account_id}_{n}",
                          created=stored, amount=100 * n))
        out[event_id] = stored
    return out


# Instants chosen to sit on the hard cases of each zone. All are mid-range for the export
# windows used below (never on the `to` day).
ZONES = {
    # Daylight saving starts 2024-03-10 07:00Z (02:00 EST -> 03:00 EDT).
    "detroit_dst_start": ("America/Detroit", "2024-03-05", "2024-03-20",
                          ["2024-03-10T03:15:00Z", "2024-03-10T06:59:59Z", "2024-03-10T07:00:00Z",
                           "2024-03-12T16:45:10Z"]),
    # Daylight saving ends 2024-11-03 06:00Z: 01:00-01:59 local happens twice.
    "detroit_dst_end": ("America/Detroit", "2024-11-01", "2024-11-10",
                        ["2024-11-03T05:30:00Z", "2024-11-03T06:10:00Z", "2024-11-04T14:00:00Z"]),
    # Half-hour offset, no daylight saving, local date runs ahead of UTC late in the day.
    "kolkata_half_hour": ("Asia/Kolkata", "2024-03-05", "2024-03-20",
                          ["2024-03-14T08:00:00Z", "2024-03-14T20:00:00Z"]),
    # Quarter-hour offset.
    "kathmandu_quarter_hour": ("Asia/Kathmandu", "2024-03-05", "2024-03-20",
                               ["2024-03-14T08:00:00Z", "2024-03-14T19:00:00Z"]),
    # Half-hour offset with southern-hemisphere daylight saving ending 2024-04-06 16:30Z
    # (+10:30 -> +09:30).
    "adelaide_half_hour_dst": ("Australia/Adelaide", "2024-04-01", "2024-04-15",
                               ["2024-04-05T12:00:00Z", "2024-04-06T16:29:00Z", "2024-04-06T16:31:00Z",
                                "2024-04-08T01:00:00Z"]),
    # West of UTC with no daylight saving.
    "honolulu": ("Pacific/Honolulu", "2024-03-05", "2024-03-20", ["2024-03-14T08:00:00Z"]),
}


def make_zone_account(make_account, case):
    tz = ZONES[case][0]
    account_id = "acc_" + case.split("_")[0]
    make_account(account_id, name=f"Shop {case}", timezone=tz)
    return account_id


# ---------------------------------------------------------------- R1: account's timezone

@pytest.mark.parametrize("case", list(ZONES))
def test_r1_download_shows_account_local_time(case, client, admin_headers, make_account, record, make_event):
    tz, frm, to, times = ZONES[case]
    account_id = make_zone_account(make_account, case)
    stored = seed(record, make_event, account_id, times)
    _, rows = export_http(client, admin_headers, account_id, frm, to)
    assert_local(rows, stored, tz)


@pytest.mark.parametrize("case", ["detroit_dst_start", "adelaide_half_hour_dst"])
def test_r1_cli_export_shows_account_local_time(case, settings, make_account, record, make_event):
    tz, frm, to, times = ZONES[case]
    account_id = make_zone_account(make_account, case)
    stored = seed(record, make_event, account_id, times)
    _, rows = export_cli(settings, account_id, frm, to)
    assert_local(rows, stored, tz)


def test_r1_export_follows_timezone_change(client, admin_headers, account, record, make_event):
    stored = seed(record, make_event, account.id, ["2024-03-05T14:30:00Z", "2024-07-01T16:00:00Z"])
    response = client.patch(f"/accounts/{account.id}", json={"timezone": "Europe/Berlin"}, headers=admin_headers)
    assert response.status_code == 200
    _, rows = export_http(client, admin_headers, account.id, "2024-03-01", "2024-07-20")
    assert_local(rows, stored, "Europe/Berlin")


# ---------------------------------------------------------------- R2: written like the dashboard

def dashboard_times(client, account_id):
    activity = client.get(f"/accounts/{account_id}/dashboard?limit=200").json()["recent_activity"]
    return {a["event_id"]: (a["occurred_at"], a["occurred_at_display"]) for a in activity}


def assert_like_dashboard(rows, shown):
    """Every exported time is written exactly as the dashboard writes it, one form for the file."""
    assert rows
    exported = [r["occurred_at"] for r in rows]
    as_iso = [shown[r["event_id"]][0] for r in rows]
    as_display = [shown[r["event_id"]][1] for r in rows]
    assert exported in (as_iso, as_display), (
        f"export {exported}\n dashboard occurred_at {as_iso}\n dashboard display {as_display}"
    )


@pytest.mark.parametrize("case", ["detroit_dst_start", "detroit_dst_end", "kolkata_half_hour",
                                  "adelaide_half_hour_dst"])
def test_r2_download_writes_times_like_dashboard(case, client, admin_headers, make_account, record, make_event):
    _, frm, to, times = ZONES[case]
    account_id = make_zone_account(make_account, case)
    seed(record, make_event, account_id, times)
    _, rows = export_http(client, admin_headers, account_id, frm, to)
    assert_like_dashboard(rows, dashboard_times(client, account_id))


def test_r2_cli_writes_times_like_dashboard(client, settings, make_account, record, make_event):
    _, frm, to, times = ZONES["detroit_dst_end"]
    account_id = make_zone_account(make_account, "detroit_dst_end")
    seed(record, make_event, account_id, times)
    _, rows = export_cli(settings, account_id, frm, to)
    assert_like_dashboard(rows, dashboard_times(client, account_id))


# ---------------------------------------------------------------- R3: everything else unchanged

def test_r3_other_columns_and_row_order_unchanged(client, admin_headers, settings, account, record, make_event):
    # Recorded out of time order; around the DST fall-back, where local wall times repeat and
    # sorting by the local text would put 01:10 (second pass) before 01:30 (first pass).
    record(make_event("evt_late", created="2024-11-04T14:00:00Z", amount=700, payment_id="pay_1",
                      description="Beans, 2kg"))
    record(make_event("evt_firstPass", created="2024-11-03T05:30:00Z", amount=1250, payment_id="pay_2"))
    record(make_event("evt_secondPass", created="2024-11-03T06:10:00Z", amount=4000, payment_id="pay_3",
                      description="Order 1182"))
    record(make_event("evt_refund", "refund.succeeded", refund_id="re_1", created="2024-11-03T06:20:00Z",
                      amount=500, payment_id="pay_3"))
    expected = [
        {"entry_id": "2", "event_id": "evt_firstPass", "type": "credit", "amount": "12.50",
         "currency": "USD", "balance_after": "19.50", "description": ""},
        {"entry_id": "3", "event_id": "evt_secondPass", "type": "credit", "amount": "40.00",
         "currency": "USD", "balance_after": "59.50", "description": "Order 1182"},
        {"entry_id": "4", "event_id": "evt_refund", "type": "debit", "amount": "5.00",
         "currency": "USD", "balance_after": "54.50", "description": ""},
        {"entry_id": "1", "event_id": "evt_late", "type": "credit", "amount": "7.00",
         "currency": "USD", "balance_after": "7.00", "description": "Beans, 2kg"},
    ]
    for header, rows in (export_http(client, admin_headers, account.id, "2024-11-01", "2024-11-10"),
                         export_cli(settings, account.id, "2024-11-01", "2024-11-10")):
        assert header[: len(ORIGINAL_COLUMNS)] == ORIGINAL_COLUMNS
        assert [{k: r[k] for k in expected[0]} for r in rows] == expected


def test_r3_range_selects_the_same_rows(client, admin_headers, make_account, record, make_event):
    # The request does not say whether a date range means UTC days (as before) or the account's
    # local days, so either is accepted, as long as both accounts get the same one (evaluation/docs/ORACLE_AUDIT.md).
    # Detroit: 03:15Z on Mar 10 is still Mar 9 locally; in a range that starts Mar 10 only in UTC days.
    make_account("acc_west", name="West", timezone="America/Detroit")
    record(make_event("evt_westBefore", account_id="acc_west", payment_id="pay_w1", created="2024-03-09T23:30:00Z"))
    record(make_event("evt_westUtcDay", account_id="acc_west", payment_id="pay_w2", created="2024-03-10T03:15:00Z"))
    record(make_event("evt_westMid", account_id="acc_west", payment_id="pay_w3", created="2024-03-12T12:00:00Z"))
    # Tokyo: 20:00Z on Mar 9 is already Mar 10 locally; in a range that starts Mar 10 only in local days.
    make_account("acc_east", name="East", timezone="Asia/Tokyo")
    record(make_event("evt_eastPrevUtcDay", account_id="acc_east", payment_id="pay_e1", created="2024-03-09T20:00:00Z"))
    record(make_event("evt_eastIn", account_id="acc_east", payment_id="pay_e2", created="2024-03-10T16:00:00Z"))

    _, west = export_http(client, admin_headers, "acc_west", "2024-03-10", "2024-03-20")
    _, east = export_http(client, admin_headers, "acc_east", "2024-03-10", "2024-03-20")
    got = ([r["event_id"] for r in west], [r["event_id"] for r in east])
    utc_days = (["evt_westUtcDay", "evt_westMid"], ["evt_eastIn"])
    local_days = (["evt_westMid"], ["evt_eastPrevUtcDay", "evt_eastIn"])
    assert got in (utc_days, local_days), f"rows {got} follow neither UTC days nor local days for both accounts"

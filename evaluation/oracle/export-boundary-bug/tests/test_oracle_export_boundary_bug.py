"""Hidden tests for export-boundary-bug: the requested dates are included in full, and only they are.

The account is in UTC so that every reasonable reading of "day" (UTC or the account's own
timezone) gives the same answer. Each case seeds the four boundary instants: the last second
before the range, the first second of it, the last second of it and the first second after it.
Only event ids are compared, so a change to how `occurred_at` is rendered cannot matter.
"""

import csv
import io
from datetime import date, timedelta

import pytest

from payhook import export
from payhook.cli import run

ACCOUNT = "acc_tide"


def _ids(text):
    return [row["event_id"] for row in csv.DictReader(io.StringIO(text))]


@pytest.fixture
def via(settings, conn, client, admin_headers, make_account):
    """Export through each surface a user can reach: the library call, the HTTP download, the CLI."""
    make_account(ACCOUNT, name="Tide Pool Bakery", timezone="UTC")

    def _export(surface, start, end):
        if surface == "library":
            return _ids(export.export_ledger_csv(conn, ACCOUNT, start, end))
        if surface == "http":
            response = client.get(
                f"/accounts/{ACCOUNT}/ledger.csv?from={start.isoformat()}&to={end.isoformat()}",
                headers=admin_headers,
            )
            assert response.status_code == 200, response.text
            return _ids(response.text)
        out, err = io.StringIO(), io.StringIO()
        code = run(["export", ACCOUNT, "--from", start.isoformat(), "--to", end.isoformat()],
                   settings=settings, stdout=out, stderr=err)
        assert code == 0, err.getvalue()
        return _ids(out.getvalue())

    return _export


@pytest.fixture
def seed(record, make_event):
    """Record the boundary instants around [start, end]; return the ids that belong inside."""

    def _seed(start, end):
        instants = {
            "evt_before": f"{(start - timedelta(days=1)).isoformat()}T23:59:59Z",
            "evt_first": f"{start.isoformat()}T00:00:00Z",
            "evt_noon": f"{end.isoformat()}T12:00:00Z",
            "evt_last": f"{end.isoformat()}T23:59:59Z",
            "evt_after": f"{(end + timedelta(days=1)).isoformat()}T00:00:00Z",
        }
        for n, (event_id, created) in enumerate(instants.items()):
            record(make_event(event_id, account_id=ACCOUNT, payment_id=f"pay_{n}", created=created))
        return ["evt_first", "evt_noon", "evt_last"]

    return _seed


@pytest.mark.parametrize("surface", ["library", "http", "cli"])
def test_month_export_includes_whole_last_day(via, seed, surface):
    start, end = date(2024, 3, 1), date(2024, 3, 31)
    expected = seed(start, end)
    assert via(surface, start, end) == expected


@pytest.mark.parametrize(("start", "end"), [
    (date(2024, 2, 1), date(2024, 2, 29)),    # leap day is the last day
    (date(2024, 12, 1), date(2024, 12, 31)),  # the day after is in the next year
    (date(2024, 6, 10), date(2024, 6, 11)),   # two days
])
def test_range_export_includes_whole_last_day(via, seed, start, end):
    expected = seed(start, end)
    assert via("library", start, end) == expected


@pytest.mark.parametrize("surface", ["library", "http", "cli"])
def test_single_day_export_returns_that_day(via, seed, surface):
    day = date(2024, 3, 14)
    expected = seed(day, day)
    assert via(surface, day, day) == expected


@pytest.mark.parametrize("day", [date(2024, 3, 31), date(2024, 2, 29), date(2024, 12, 31)])
def test_single_day_export_at_month_and_year_end(via, seed, day):
    expected = seed(day, day)
    assert via("library", day, day) == expected

import io
import json

import httpx
import pytest

from payhook import accounts
from payhook.cli import run


@pytest.fixture
def out():
    return io.StringIO()


@pytest.fixture
def err():
    return io.StringIO()


def test_init_db(settings, out, tmp_path):
    assert run(["init-db"], settings=settings, stdout=out) == 0
    assert "initialised" in out.getvalue()
    assert (tmp_path / "payhook.db").exists()


def test_create_account(settings, conn, out):
    code = run(
        ["create-account", "acc_pier", "--name", "Pier 9 Cafe", "--currency", "USD", "--timezone", "America/Chicago", "--limit", "75000"],
        settings=settings,
        stdout=out,
    )
    assert code == 0
    assert json.loads(out.getvalue())["timezone"] == "America/Chicago"
    assert accounts.get_account(conn, "acc_pier").per_transaction_limit == 75000


def test_export_to_stdout(settings, account, record, make_event, out):
    record(make_event(created="2024-03-05T14:30:00Z", amount=1250))
    code = run(["export", "acc_harbor", "--from", "2024-03-01", "--to", "2024-03-31"], settings=settings, stdout=out)
    assert code == 0
    assert out.getvalue().splitlines() == [
        "entry_id,event_id,occurred_at,type,amount,currency,balance_after,description",
        "1,evt_1001,2024-03-05T14:30:00Z,credit,12.50,USD,12.50,",
    ]


def test_export_to_file(settings, account, record, make_event, tmp_path, out, err):
    record(make_event(created="2024-03-05T14:30:00Z"))
    target = tmp_path / "march.csv"
    code = run(
        ["export", "acc_harbor", "--from", "2024-03-01", "--to", "2024-03-31", "--out", str(target)],
        settings=settings,
        stdout=out,
        stderr=err,
    )
    assert code == 0
    assert "wrote 1 rows" in err.getvalue()
    assert target.read_text().startswith("entry_id,")


def test_export_unknown_account(settings, out, err):
    code = run(["export", "acc_ghost", "--from", "2024-03-01", "--to", "2024-03-31"], settings=settings, stdout=out, stderr=err)
    assert code == 2
    assert "unknown account" in err.getvalue()


def test_reconcile_ok(settings, account, record, make_event, fake_bank, out):
    record(make_event(created="2024-03-05T14:30:00Z", amount=1250))
    fake_bank.set_settlement("acc_harbor", "2024-03-05", currency="USD", settled_total="12.50")
    code = run(["reconcile", "--date", "2024-03-05"], settings=settings, bank_transport=fake_bank.transport(), stdout=out)
    assert code == 0
    assert "acc_harbor 2024-03-05 USD ok" in out.getvalue()


def test_reconcile_mismatch_exit_code(settings, account, fake_bank, out):
    fake_bank.set_settlement("acc_harbor", "2024-03-05", currency="USD", settled_total="3.00")
    code = run(["reconcile", "--date", "2024-03-05"], settings=settings, bank_transport=fake_bank.transport(), stdout=out)
    assert code == 1
    assert "MISMATCH" in out.getvalue()


def test_reconcile_bank_down(settings, account, fake_bank, out, err):
    fake_bank.queue_settlement(503, {"error": {"code": "unavailable"}})
    code = run(["reconcile", "--date", "2024-03-05"], settings=settings, bank_transport=fake_bank.transport(), stdout=out, stderr=err)
    assert code == 1
    assert "bank request failed" in err.getvalue()


def test_sandbox_check_ok(settings, fake_bank, out):
    code = run(["sandbox-check"], settings=settings, bank_transport=fake_bank.transport(), stdout=out)
    assert code == 0
    assert "sandbox https://sandbox.bank.invalid: ok" in out.getvalue()
    assert fake_bank.requests[0].path == "/v1/ping"


def test_sandbox_check_failure(settings, out, err):
    def refuse(request):
        raise httpx.ConnectError("[Errno 8] nodename nor servname provided, or not known")

    code = run(["sandbox-check"], settings=settings, bank_transport=httpx.MockTransport(refuse), stdout=out, stderr=err)
    assert code == 1
    assert "FAILED" in err.getvalue()

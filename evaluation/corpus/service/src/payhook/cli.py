"""``payhook`` command line: database setup, exports, reconciliation, bank checks."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from typing import TextIO

import httpx

from payhook import accounts, export, reconcile
from payhook.bank import BankClient, BankError
from payhook.db import connect, init_db
from payhook.settings import Settings, load_settings

SANDBOX_CHECK_TIMEOUT_SECONDS = 3.0


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="payhook")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("init-db", help="create the database schema")

    create = sub.add_parser("create-account", help="create an account")
    create.add_argument("account_id")
    create.add_argument("--name", required=True)
    create.add_argument("--currency", required=True)
    create.add_argument("--timezone", default="UTC")
    create.add_argument("--limit", type=int, required=True, help="per-transaction limit, minor units")

    exp = sub.add_parser("export", help="export an account's ledger as CSV")
    exp.add_argument("account_id")
    exp.add_argument("--from", dest="start", type=date.fromisoformat, required=True)
    exp.add_argument("--to", dest="end", type=date.fromisoformat, required=True)
    exp.add_argument("--out", help="output file (default: stdout)")

    rec = sub.add_parser("reconcile", help="compare a day of ledger with bank settlements")
    rec.add_argument("--date", dest="day", type=date.fromisoformat, required=True)
    rec.add_argument("--account", dest="account_ids", action="append")

    sub.add_parser("sandbox-check", help="call the bank sandbox health endpoint")

    serve = sub.add_parser("serve", help="run the HTTP server")
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=int, default=8000)
    return parser


def run(
    argv: list[str] | None = None,
    *,
    settings: Settings | None = None,
    bank_transport: httpx.BaseTransport | None = None,
    stdout: TextIO | None = None,
    stderr: TextIO | None = None,
) -> int:
    args = _parser().parse_args(argv)
    settings = settings or load_settings()
    out = stdout or sys.stdout
    err = stderr or sys.stderr

    if args.command == "serve":
        import uvicorn

        uvicorn.run("payhook.app:app_from_env", factory=True, host=args.host, port=args.port)
        return 0

    if args.command == "sandbox-check":
        return _sandbox_check(settings, bank_transport, out, err)

    conn = connect(settings.database_path)
    try:
        init_db(conn)
        if args.command == "init-db":
            print(f"initialised {settings.database_path}", file=out)
            return 0

        if args.command == "create-account":
            try:
                account = accounts.create_account(
                    conn,
                    account_id=args.account_id,
                    name=args.name,
                    currency=args.currency,
                    timezone=args.timezone,
                    per_transaction_limit=args.limit,
                    actor="cli",
                )
            except accounts.AccountError as exc:
                print(f"error: {exc}", file=err)
                return 2
            print(json.dumps(account.to_dict()), file=out)
            return 0

        if args.command == "export":
            return _export(conn, args, out, err)

        if args.command == "reconcile":
            return _reconcile(conn, settings, bank_transport, args, out, err)
    finally:
        conn.close()
    return 2


def _export(conn, args, out: TextIO, err: TextIO) -> int:
    try:
        if args.out:
            with open(args.out, "w", newline="", encoding="utf-8") as fh:
                rows = export.write_ledger_csv(conn, args.account_id, args.start, args.end, fh)
            print(f"wrote {rows} rows to {args.out}", file=err)
        else:
            export.write_ledger_csv(conn, args.account_id, args.start, args.end, out)
    except accounts.AccountNotFound:
        print(f"error: unknown account {args.account_id}", file=err)
        return 2
    except export.ExportError as exc:
        print(f"error: {exc}", file=err)
        return 2
    return 0


def _reconcile(conn, settings: Settings, transport, args, out: TextIO, err: TextIO) -> int:
    with BankClient.from_settings(settings, transport=transport) as bank:
        try:
            results = reconcile.reconcile_day(conn, bank, args.day, args.account_ids)
        except accounts.AccountNotFound as exc:
            print(f"error: unknown account {exc}", file=err)
            return 2
        except BankError as exc:
            print(f"error: bank request failed: {exc}", file=err)
            return 1
    mismatched = 0
    for result in results:
        state = "ok" if result.matched else "MISMATCH"
        if not result.matched:
            mismatched += 1
        print(
            f"{result.account_id} {result.day.isoformat()} {result.currency} {state}"
            f" credits ledger={result.ledger_credits} bank={result.bank_credits}"
            f" debits ledger={result.ledger_debits} bank={result.bank_debits}",
            file=out,
        )
    return 1 if mismatched else 0


def _sandbox_check(settings: Settings, transport, out: TextIO, err: TextIO) -> int:
    url = settings.bank_sandbox_url
    client = BankClient(
        url,
        api_key=settings.bank_api_key,
        timeout=SANDBOX_CHECK_TIMEOUT_SECONDS,
        transport=transport,
    )
    with client:
        try:
            status = client.ping()
        except BankError as exc:
            print(f"sandbox {url}: FAILED: {exc}", file=err)
            return 1
    print(f"sandbox {url}: ok {json.dumps(status, sort_keys=True)}", file=out)
    return 0


def main() -> None:
    sys.exit(run())


if __name__ == "__main__":
    main()

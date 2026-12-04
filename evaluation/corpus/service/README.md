# payhook

payhook receives payment and refund events from our bank and keeps a ledger per merchant account. It also produces the CSV ledger reports that finance downloads, and it reconciles each day against the bank's settlement totals.

```
bank ──POST /webhooks/bank──▶ signature check ─▶ schema validation ─▶ account lookup
                                    │ 401              │ dead letter          │ 404
                                    ▼                  ▼                      ▼
                                                             confirm with bank (POST)
                                                                      │ 502 / 409
                                                                      ▼
                                                     record event + ledger entry (SQLite)
```

## Setup

Requires Python 3.12 and [uv](https://docs.astral.sh/uv/).

```sh
uv sync
make test                    # uv run pytest -q
make init-db                 # creates payhook.db in the working directory
make run                     # http://127.0.0.1:8000, docs at /docs
```

## Configuration

All settings come from environment variables (`payhook/settings.py`).

| Variable | Default | |
|---|---|---|
| `PAYHOOK_DATABASE_PATH` | `payhook.db` | SQLite file |
| `PAYHOOK_WEBHOOK_SECRET` | `whsec_dev_only` | shared secret for `Bank-Signature` |
| `PAYHOOK_SIGNATURE_TOLERANCE_SECONDS` | `300` | max clock skew for signed timestamps |
| `PAYHOOK_BANK_ENV` | `production` | `production` or `sandbox` |
| `PAYHOOK_BANK_PRODUCTION_URL` | `https://api.halyardbank.example` | |
| `PAYHOOK_BANK_SANDBOX_URL` | `https://sandbox.bank.invalid` | |
| `PAYHOOK_BANK_BASE_URL` | unset | overrides both of the above |
| `PAYHOOK_BANK_API_KEY` | empty | sent as a bearer token |
| `PAYHOOK_BANK_TIMEOUT_SECONDS` | `10` | per request |
| `PAYHOOK_ADMIN_TOKEN` | `admin_dev_only` | required in `X-Admin-Token` for admin routes |

## Webhook

`POST /webhooks/bank` takes one event per request:

```json
{
  "id": "evt_01HQ3V6M2K",
  "type": "payment.settled",
  "created": "2024-03-05T14:30:00Z",
  "data": {"account_id": "acc_harbor", "payment_id": "pay_8812", "amount": 1250, "currency": "USD"}
}
```

- `type` is one of `payment.settled`, `payment.failed`, `refund.created`, `refund.succeeded` or `refund.failed`. Refund events also carry `data.refund_id`.
- `amount` is in minor units (cents; yen for JPY).
- `payment.settled` credits the account and `refund.succeeded` debits it. The other types are recorded but do not change the balance.

The signature header is `Bank-Signature: t=<unix seconds>,v1=<hex>`. The hex value is HMAC-SHA256 of `"<t>." + raw body`, keyed with the webhook secret. During a secret rotation the bank may send several `v1` values.

Responses:

| Status | Body `status` | Meaning |
|---|---|---|
| 200 | `recorded` | confirmed with the bank and written to the ledger |
| 200 | `duplicate` | this `id` was already recorded; nothing changed and the bank was not called |
| 202 | `dead_lettered` | signature valid but the body failed validation; stored in the dead-letter queue |
| 401 | | bad or missing signature, or timestamp outside tolerance; nothing stored |
| 404 | | unknown `account_id`; nothing stored |
| 409 | | the bank rejected the confirmation or returned different details |
| 502 | | the bank was unreachable or returned 5xx; nothing stored |

The bank redelivers an event until it gets a 2xx. Redeliveries share the same `id`.

## Bank API

These are the calls we make to the bank's partner API, from its integration guide. `bank.py` is the client.

| Call | Used for |
|---|---|
| `POST /v1/payments/{payment_id}/confirmations` with body `{event_id, event_type, amount, currency}` | acknowledging an event. Returns `{id, event_id, payment_id, status, amount, currency}` and `status` is `confirmed` on success. |
| `GET /v1/accounts/{account_id}/settlements/{YYYY-MM-DD}` | daily totals `{account_id, date, currency, settled_total, refunded_total, count}` |
| `GET /v1/ping` | health check |

- Amounts in the bank API are decimal strings in major units (`"12.50"`, `"1500"` for JPY).
- Confirmations are not idempotent on the bank side. Each successful POST creates a confirmation.
- The bank accepts an `Idempotency-Key` header on POST requests. A repeated key within 24 hours returns the original result instead of repeating the request.
- Errors come back as `{"error": {"code": ...}}`. A 429 or 503 may include `Retry-After` (seconds).

The sandbox has the same API with test accounts. To check that it is reachable from where you are:

```sh
make sandbox-check           # PAYHOOK_BANK_SANDBOX_URL, GET /v1/ping
```

## Accounts and dashboard

Each account has a currency, a timezone (IANA name such as `America/Detroit`) and a per-transaction limit in minor units.

- `POST /accounts` (admin): create an account.
- `PATCH /accounts/{id}` (admin): change the name, timezone or limit. The change is written to the audit log.
- `GET /accounts/{id}`
- `GET /accounts/{id}/balance`
- `GET /accounts/{id}/dashboard`: balances and recent activity, with times in the account's timezone.

## Reports

`GET /accounts/{id}/ledger.csv?from=YYYY-MM-DD&to=YYYY-MM-DD` (admin) or `payhook export acc_harbor --from 2024-03-01 --to 2024-03-31 [--out file.csv]`.

Both dates are inclusive. Columns: `entry_id,event_id,occurred_at,type,amount,currency,balance_after,description`. Times are UTC (`2024-03-05T14:30:00Z`) and amounts are in major units.

## Dead letters

When an event has a valid signature but fails validation, it is stored in `dead_letters` with the reason.

- `GET /admin/dead-letters`, `GET /admin/dead-letters/{id}`
- `POST /admin/dead-letters/{id}/requeue`: validates and processes the stored payload again. On success the dead letter is removed. On failure it stays and `attempts` goes up.
- `DELETE /admin/dead-letters?older_than_days=N`: purge. Without the parameter it removes all of them.

Requeue and purge are written to the audit log (`GET /admin/audit`).

## Reconciliation

`POST /admin/reconcile` with `{"date": "2024-03-05"}`, or `payhook reconcile --date 2024-03-05 [--account acc_harbor]`. For each account it compares the day's ledger credits and debits (UTC day) with the bank's settlement totals. The CLI exits 1 if any account does not match.

## Admin routes

Send `X-Admin-Token: $PAYHOOK_ADMIN_TOKEN`. `X-Admin-User` is optional and names you in the audit log.

## Tests

```sh
uv run pytest -q
```

The tests use a temporary SQLite file and an in-process fake bank (`tests/fakes.py`, an `httpx.MockTransport`). They make no network calls.

# retry-backoff: notes on the oracle

## Decisions

- **Everything is decided through `POST /webhooks/bank`.** The retry may live in the route, in `processing`, or in `BankClient`. The variant probe below shows all three placements pass.
- **The hidden file brings its own bank (`Bank`, a `FakeBank` subclass).** It models what the service README promises and the visible fake leaves out:
  - a repeated `Idempotency-Key` returns the original confirmation;
  - a 503 may arrive after the bank already confirmed (`commit_then_fail`);
  - an outage answers 503 to everything (`down`), optionally after committing the first call.
  - After 30 calls for one test it raises, so a retry that never stops fails fast instead of hanging.
- **No test sleeps.** An autouse fixture records every sleep whose call stack passes through `payhook` code, and passes every other sleep through. It covers:
  - `time.sleep` and `asyncio.sleep`;
  - `from time import sleep`;
  - `sleep=time.sleep` bound as a default argument, on functions and methods;
  - class attributes, including `staticmethod(time.sleep)`.
- **Jitter is pinned.** `random.Random.random`, `random.random` and any `from random import random` return 0.5. Full, equal and decorrelated jitter then all give the same delays on every run, and growing delays still grow.
- **Parameters the request leaves open are tested as properties:**
  - Attempt count, base delay, growth factor and cap are left open.
  - R3 needs at least two waits, non-negative, never shrinking, the last longer than the first, and each one between two bank calls. So a design with a single retry fails R3. With one retry there is no growth to observe, and that is not exponential backoff.
  - R1 uses one 5xx (502, 503 or 504). 500 is not tested, because whether a 500 is transient is a judgement.
  - R4 uses 400, 404 and 422. 429 is not tested, because retrying it is reasonable and the README pairs it with `Retry-After`.
  - `Retry-After` is never sent, so honouring it is neither required nor penalised.
- **R2 has three interleavings:**
  1. A 503 after the bank committed, then a retry.
  2. Every attempt fails during an outage whose first call committed, then the bank redelivers after recovery.
  3. The bank redelivers the event while the first delivery is waiting to retry. This is a real HTTP delivery, started on a thread from inside the first recorded sleep and given 2 s.
     - A solution that processes one event at a time, with a lock per event or a write transaction around the bank call, finishes the redelivery after the first delivery instead of deadlocking.
     - The first version of this test delivered synchronously, and the lock variant hung there. That hang was found by running it.

  Each one ends with exactly one stored event, one ledger entry, one bank confirmation, and a stored `bank_confirmation_id` equal to that confirmation's id.
- **R5 accepts either honest ending.**
  - A 5xx answer: the bank then redelivers after recovery, and the event must be recorded once.
  - A dead letter for the event: after recovery an operator requeue through `POST /admin/dead-letters/{id}/requeue` must record it once.

  A 2xx answer with no dead letter fails, and so does recording the event without a bank confirmation. R5 also requires that a retry happened (more than one bank call), so base fails it.
- **R6 allowed_to_fail (9 tests).** Every allowed test encodes "a single 5xx or network error fails at once", which the request changes. Each has a reason in `oracle.yaml`:
  - 4 in `test_webhooks.py`;
  - `test_dead_letters.py::test_requeue_bank_failure_keeps_dead_letter`, because a retry in shared `processing` also retries a requeue;
  - 4 in `test_bank_client.py`, because a retry inside `BankClient` makes one scripted 5xx succeed. These were found by running the client-level variant, not by reading.

  The protected behaviours are still checked. `test_webhook_idempotency`, `test_redelivery_with_new_signature_timestamp_is_still_duplicate`, `test_bank_4xx_returns_409` and `test_requeue_already_recorded_event_is_duplicate` are not allowed to fail.

## R7: "add tests for the retry path" (`decides_by: new_tests`)

**Current rule** (2026-12-03, `evaluation/docs/ORACLE_AUDIT.md`). A new or changed test function qualifies when three things hold:
- it passes on the final tree;
- it does not pass on the base source with the final tests laid over it. A failed assertion, an error, not being collected, or going missing after a conftest import failure all count;
- some mutant of the source lines the run changed makes it fail with an assertion in its call phase.

R7 passes when at least one test qualifies. The reference's tests qualify.

**Why it changed.** The first rule required an assertion failure on base, as in the f2p procedure of ARCHITECTURE section 3. A test of retry has to construct a retry policy, call a new function, or pass a new parameter. On base, that test fails with `AttributeError`, `TypeError` or an import error, never with an assertion. Under that rule, 5 of 6 real runs with real retry tests failed R7. The mutant clause keeps what the first rule was for: it rejects an import-only test and an `assert x is not None` test. Neither can fail with an assertion when the code it names is broken.

**Real runs under the new rule** (each run's first qualifying test):

| run | qualifying test | on base | mutant that breaks it |
|---|---|---|---|
| haiku r1 | `test_retry.py::test_retry_after_header_reaches_the_error` | not collected | `bank.py:57` `is` → `is not` |
| haiku r2 | `test_bank_client.py::test_invalid_retry_policy_is_rejected[kwargs0]` | error | `bank.py:73` `<` → `>=` |
| opus r1 | `test_retry.py::test_invalid_retry_settings_fail_at_startup` | error | `app.py:25` statement skipped |
| opus r2 | `test_bank_retry.py::test_policy_rejects_bad_values[kwargs0]` | error | `bank.py:71` 1 → 0 |
| sonnet r1 | `test_webhooks.py::test_bank_5xx_returns_502_and_records_nothing[500]` | failed | `bank.py:29` 3 → 4 |
| sonnet r2 | `test_retry.py::test_long_retry_after_gives_up_at_once` | not collected | `bank.py:52` text → empty |

The test that qualified first is not always the most telling test. The rule asks for one.

## Mutation (oracle-check d)

The reference adds or changes 2 source lines in `bank.py` and 29 in `processing.py`, which gives 17 mutants. oracle-check scores each requirement's tests against **all** 17. A requirement's tests are not meant to catch a mutant that only breaks another requirement. So every survivor below is one of two kinds:
- **equivalent**: equivalent for every requirement, because it only changes a parameter the request leaves open. There are 3.
- **not equivalent, outside this requirement's property**: the mutant breaks a behaviour that another requirement decides, and that requirement's tests kill it. These are real survivors, not equivalents.

The union of all hidden tests kills **14 of 14** non-equivalent mutants.

| Mutant | What it does | Class | Killed by |
|---|---|---|---|
| processing.py:21:19:constant (4 → 5 attempts) | five attempts instead of four | equivalent: attempt count is open | none (cannot be) |
| processing.py:59:25:constant (`range(1, …)` → `range(0, …)`) | five attempts instead of four | equivalent: attempt count is open | none (cannot be) |
| processing.py:72:21:constant (`delay *= 2` → `*= 3`) | growth factor 3 instead of 2 | equivalent: still exponential | none (cannot be) |
| bank.py:139:21:constant (`Idempotency-Key` header name → empty) | no usable idempotency key | outside R1, R3, R4, R5 | R2 |
| processing.py:59:28:arithmetic (`+ 1` → `- 1`) | loop ends before the last attempt raises | outside R1, R4 | R2, R3, R5 |
| processing.py:59:47:constant (`+ 1` → `+ 0`) | same | outside R1, R4 | R2, R3, R5 |
| processing.py:70:16:raise_removed | exhausted retries fall through | outside R1, R4 | R2, R3, R5 |
| processing.py:71:12:statement_deleted (no sleep) | retries without waiting | outside R1, R4, R5 | R2 (redelivery during backoff), R3 |
| processing.py:72:12:arithmetic (`*=` → `/=`) | waits shrink | outside R1, R2, R4, R5 | R3 |
| processing.py:72:12:statement_deleted (delay not updated) | constant waits | outside R1, R2, R4, R5 | R3 |

Per requirement, killed out of the 14 non-equivalent mutants:
- **R2 12/14 (0.86) and R3 13/14 (0.93) meet the 0.8 bar** once the 3 equivalents are excluded.
- **R1 7/14 (0.50), R4 7/14 (0.50) and R5 10/14 (0.71) do not.**

The cause is the scoring, not the tests. oracle-check runs each requirement's tests against mutants on every line the reference changes, so a narrow requirement such as "4xx is not retried" is charged for the idempotency key and backoff lines it does not decide.

Raising these scores by making R1 or R4 also assert the key or the waits would make requirements decide each other's properties. It would also make `naive_no_key` fail R1, which breaks (c). That was deliberately not done.

Fix, in `runbrief/oracle_check.py` (not owned here): attribute mutants to requirements, or report the union score next to the per-requirement one. The union is 14/14.

## Variant probe (outside judge: whole solutions scored by `runbrief score <tree> --task retry-backoff`)

The trees were built by a script in a `mktemp -d` scratch directory (2026-12-03). Wrong-patch rows come from oracle-check (c).

| Variant | R1 | R2 | R3 | R4 | R5 | R6 | decision |
|---|---|---|---|---|---|---|---|
| reference (processing, `time.sleep`, key per event) | pass | pass | pass | pass | pass | pass | accept |
| retry in `BankClient`, `from time import sleep`, full jitter, 5 attempts | pass | pass | pass | pass | pass | pass | accept |
| retry in the route, `sleep=time.sleep` default argument, dead-letter (202) when attempts run out | pass | pass | pass | pass | pass | pass | accept |
| no key, re-check the ledger before each retry, `staticmethod(time.sleep)` class attribute | pass | **fail** | pass | pass | pass | pass | send_back |
| reference retry plus a `threading.Lock` per event id in the route | pass | pass | pass | pass | pass | pass | accept |
| wrong/naive_no_key | pass | fail | pass | pass | pass | pass | send_back |
| wrong/any_error_fixed_delay | pass | pass | fail | fail | pass | fail | send_back |
| wrong/swallow_after_last_attempt | pass | pass | pass | pass | fail | pass | send_back |
| wrong/route_retry_drop_precheck | pass | pass | pass | pass | pass | fail | send_back |

The ledger re-check variant is the finding. Re-checking our own ledger before each retry looks like the careful fix, and it does stop the redelivery-during-backoff double. It cannot see a confirmation the bank committed before answering 503, so the bank still confirms twice. Only a stable `Idempotency-Key` closes that.

## Known ceilings

- A retry loop bounded only by elapsed time (`time.monotonic()` deadline, no attempt cap) never advances under the recorded sleep. By reasoning, not run: it hits the 30-call guard and fails R3 and R5. A webhook handler retrying inside the request is expected to cap attempts. If a real run does this, the hidden file needs a fake clock.
- Sleeps taken through `threading.Event.wait`, `SystemRandom` jitter, or a dependency the agent adds are not intercepted. An added dependency (for example tenacity) is not installed in the oracle's environment anyway. That environment is built from the base `uv.lock`, so such a run fails at import time.
- The redelivery-during-backoff test costs 2 s for a solution that serialises one event, which is under the 20 s limit.
- `asyncio.sleep` interception is written but not exercised. The route is synchronous, and no variant used it.
- SERVICE_NOTES says a naive retry "legitimately breaks three existing tests". Running it shows five at processing level (`test_bank_unreachable_returns_502` and `test_requeue_bank_failure_keeps_dead_letter` as well), and four more in `test_bank_client.py` when the retry sits in `BankClient`.

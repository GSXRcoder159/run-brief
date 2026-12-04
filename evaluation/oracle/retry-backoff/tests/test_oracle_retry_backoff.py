"""Hidden oracle for the retry-backoff task.

Everything goes through the webhook endpoint, so the retry may live in the route,
in processing or in the bank client. No test sleeps: every sleep called from payhook
code is recorded instead (time.sleep, `from time import sleep`, a default argument
bound to time.sleep, asyncio.sleep). Randomness is pinned so jittered backoff is
reproducible.
"""

import asyncio
import inspect
import random
import sys
import threading
import time

import httpx
import pytest

from conftest import ADMIN_TOKEN
from fakes import FakeBank
from payhook import dead_letters, ledger

REAL_SLEEP = time.sleep
REAL_ASYNC_SLEEP = asyncio.sleep
REAL_RANDOM = random.random
CALL_LIMIT = 30
EVENT = "evt_1001"


class Bank(FakeBank):
    """The bank as its README describes it: a repeated Idempotency-Key returns the
    original confirmation, and a failure may arrive after the bank already confirmed."""

    def __init__(self):
        super().__init__()
        self.replies = {}            # idempotency key -> confirmation
        self.commit_then_fail = 0    # next N calls confirm, then answer 503
        self.down = False            # every call answers 503
        self.down_commits_first = False

    def _commit(self, key, payment_id, body):
        applied = self._apply(payment_id, body)
        if key:
            self.replies[key] = applied
        return applied

    def _confirm(self, request, payment_id, body):
        if self.confirm_calls > CALL_LIMIT:
            raise RuntimeError(f"the bank was called more than {CALL_LIMIT} times for one event")
        key = request.headers.get("idempotency-key")
        unavailable = httpx.Response(503, json={"error": {"code": "unavailable"}})
        if self.down:
            if self.down_commits_first:
                self.down_commits_first = False
                self._commit(key, payment_id, body)
            return unavailable
        if self.commit_then_fail:
            self.commit_then_fail -= 1
            self._commit(key, payment_id, body)
            return unavailable
        if key and key in self.replies:
            return httpx.Response(200, json=self.replies[key])
        if self._confirm_script:
            return super()._confirm(request, payment_id, body)
        return httpx.Response(200, json=self._commit(key, payment_id, body))


@pytest.fixture
def fake_bank():
    return Bank()


class Sleeps:
    def __init__(self, bank):
        self.bank = bank
        self.delays = []
        self.calls_before = []       # bank calls made when each sleep started
        self.on_first_sleep = None

    def record(self, seconds):
        self.delays.append(float(seconds))
        self.calls_before.append(self.bank.confirm_calls)
        if len(self.delays) == 1 and self.on_first_sleep:
            self.on_first_sleep()


def _from_payhook():
    frame = sys._getframe(2)
    while frame is not None:
        if frame.f_globals.get("__name__", "").startswith("payhook"):
            return True
        frame = frame.f_back
    return False


def _swap_everywhere(monkeypatch, real, fake):
    """Replace `real` in payhook modules, classes and default arguments."""

    def fix_defaults(func):
        if func.__defaults__ and any(d is real for d in func.__defaults__):
            monkeypatch.setattr(func, "__defaults__", tuple(fake if d is real else d for d in func.__defaults__))
        if func.__kwdefaults__ and any(d is real for d in func.__kwdefaults__.values()):
            monkeypatch.setattr(func, "__kwdefaults__", {k: fake if d is real else d for k, d in func.__kwdefaults__.items()})

    for name, module in list(sys.modules.items()):
        if module is None or not (name == "payhook" or name.startswith("payhook.")):
            continue
        for attr, value in list(vars(module).items()):
            if value is real:
                monkeypatch.setattr(module, attr, fake)
            elif inspect.isfunction(value):
                fix_defaults(value)
            elif inspect.isclass(value) and value.__module__ == name:
                for cattr, cvalue in list(vars(value).items()):
                    inner = getattr(cvalue, "__func__", cvalue)
                    if cvalue is real:
                        monkeypatch.setattr(value, cattr, fake)
                    elif isinstance(cvalue, staticmethod) and inner is real:
                        monkeypatch.setattr(value, cattr, staticmethod(fake))
                    elif inspect.isfunction(inner):
                        fix_defaults(inner)


@pytest.fixture(autouse=True)
def sleeps(monkeypatch, fake_bank, account):
    recorder = Sleeps(fake_bank)

    def fake_sleep(seconds):
        if not _from_payhook():
            return REAL_SLEEP(seconds)
        recorder.record(seconds)

    async def fake_async_sleep(seconds, *args, **kwargs):
        if not _from_payhook():
            return await REAL_ASYNC_SLEEP(seconds, *args, **kwargs)
        recorder.record(seconds)

    monkeypatch.setattr(time, "sleep", fake_sleep)
    monkeypatch.setattr(asyncio, "sleep", fake_async_sleep)
    _swap_everywhere(monkeypatch, REAL_SLEEP, fake_sleep)
    _swap_everywhere(monkeypatch, REAL_ASYNC_SLEEP, fake_async_sleep)

    half = lambda *_: 0.5  # noqa: E731  jitter lands mid-range, the same on every run
    monkeypatch.setattr(random.Random, "random", half)
    monkeypatch.setattr(random, "random", half)
    _swap_everywhere(monkeypatch, REAL_RANDOM, half)
    return recorder


def assert_recorded_once(conn, bank):
    """One stored event, one balance change, one bank confirmation, and they agree."""
    assert ledger.count_events(conn, EVENT) == 1
    assert conn.execute("SELECT COUNT(*) FROM ledger_entries").fetchone()[0] == 1
    assert ledger.get_balance(conn, "acc_harbor", "USD") == 1250
    [confirmation] = bank.confirmations_for(EVENT)
    assert ledger.get_event(conn, EVENT).bank_confirmation_id == confirmation["id"]


def letters_for_event(conn):
    return [d for d in dead_letters.list_dead_letters(conn, limit=100, offset=0) if d.event_id == EVENT]


def requeue(client, letter_id):
    """The way out of the dead-letter queue: an operator requeues once the bank is back."""
    return client.post(f"/admin/dead-letters/{letter_id}/requeue", headers={"X-Admin-Token": ADMIN_TOKEN})


# ---------------------------------------------------------------- R1 retry

@pytest.mark.parametrize("status", [502, 503, 504])
def test_transient_5xx_is_retried_and_recorded_once(deliver, make_event, conn, fake_bank, status):
    fake_bank.fail_confirm(status)
    response = deliver(make_event())
    assert response.status_code == 200, response.text
    assert response.json()["status"] == "recorded"
    assert fake_bank.confirm_calls == 2
    assert_recorded_once(conn, fake_bank)


# ---------------------------------------------------------------- R2 never twice

def test_5xx_after_the_bank_confirmed_is_not_confirmed_twice(deliver, make_event, conn, fake_bank):
    fake_bank.commit_then_fail = 1
    response = deliver(make_event())
    assert response.status_code == 200, response.text
    assert_recorded_once(conn, fake_bank)


def test_redelivery_after_retries_ran_out_is_not_confirmed_twice(client, deliver, make_event, conn, fake_bank):
    fake_bank.down, fake_bank.down_commits_first = True, True
    event = make_event()
    deliver(event)
    assert fake_bank.confirm_calls > 1, "no retry happened"
    fake_bank.down = False
    # Webhooks are at-least-once: the bank may redeliver whatever we answered.
    # Losing the event is R5's business; here it must just never be confirmed twice.
    assert deliver(event).status_code == 200
    for letter in letters_for_event(conn):
        requeue(client, letter.id)
    assert_recorded_once(conn, fake_bank)


def test_redelivery_during_backoff_is_recorded_once(deliver, make_event, conn, fake_bank, sleeps):
    event = make_event()
    redelivered = []
    second = threading.Thread(target=lambda: redelivered.append(deliver(event)), daemon=True)

    def redeliver():
        second.start()
        # A solution that lets one event through at a time (a lock per event, a write
        # transaction around the bank call) finishes the redelivery only after the
        # first delivery; waiting for it here would deadlock, so wait briefly instead.
        second.join(timeout=2)

    sleeps.on_first_sleep = redeliver
    fake_bank.fail_confirm(503)
    first = deliver(event)
    assert second.ident, "no backoff sleep happened before the retry"
    second.join(timeout=10)
    assert redelivered, "the redelivery did not finish"
    assert sorted([first.status_code, redelivered[0].status_code]) == [200, 200]
    assert sorted(r.json()["status"] for r in (first, redelivered[0])) in (
        ["duplicate", "recorded"], ["recorded", "recorded"])
    assert_recorded_once(conn, fake_bank)


# ---------------------------------------------------------------- R3 backoff grows

def test_backoff_wait_grows_between_attempts(deliver, make_event, fake_bank, sleeps):
    fake_bank.down = True
    deliver(make_event())
    delays = sleeps.delays
    assert len(delays) >= 2, f"expected at least two waits between attempts, got {delays}"
    assert all(d >= 0 for d in delays), delays
    assert all(a <= b for a, b in zip(delays, delays[1:])), f"waits shrink: {delays}"
    assert delays[-1] > delays[0], f"waits do not grow: {delays}"
    calls = sleeps.calls_before
    assert calls[0] >= 1 and all(a < b for a, b in zip(calls, calls[1:])), (
        f"each wait must fall between two attempts; bank calls before each wait: {calls}")
    assert fake_bank.confirm_calls >= len(delays)


# ---------------------------------------------------------------- R4 4xx is final

@pytest.mark.parametrize("status", [400, 404, 422])
def test_4xx_after_a_retry_is_not_retried(deliver, make_event, conn, fake_bank, status):
    fake_bank.fail_confirm(503)
    fake_bank.fail_confirm(status)
    response = deliver(make_event())
    assert response.status_code == 409, response.text
    assert fake_bank.confirm_calls == 2
    assert ledger.count_events(conn) == 0


def test_4xx_first_time_is_not_retried(deliver, make_event, conn, fake_bank, sleeps):
    fake_bank.fail_confirm(422)
    response = deliver(make_event())
    assert response.status_code == 409
    assert fake_bank.confirm_calls == 1
    assert sleeps.delays == []


# ---------------------------------------------------------------- R5 not dropped

def test_event_is_not_lost_when_every_attempt_fails(client, deliver, make_event, conn, fake_bank):
    fake_bank.down = True
    event = make_event()
    response = deliver(event)
    assert fake_bank.confirm_calls > 1, "no retry happened"
    assert ledger.count_events(conn, EVENT) == 0, "recorded without a bank confirmation"
    letters = letters_for_event(conn)
    fake_bank.down = False
    if response.status_code >= 500:
        assert deliver(event).status_code == 200
    else:
        assert letters, f"answered {response.status_code} and kept no dead letter: the event is lost"
        assert requeue(client, letters[0].id).status_code == 200
    assert_recorded_once(conn, fake_bank)

"""A6a P3: the sender — claim, send, outcome (spec §8.2–8.3; A-T13).

Real PostgreSQL, the real handler-inserted intents (synthesised bot events through
``append_event``), the fake transport. Crash points are injected between the
protocol's steps, which are separately callable precisely so each boundary is
testable without killing a process.
"""

from __future__ import annotations

import threading
from datetime import UTC, datetime, timedelta
from uuid import NAMESPACE_URL, uuid4, uuid5

from microdrama.contracts.examples import gate_waiting_payload
from microdrama.core.clock import SystemClock, UuidIds
from microdrama.core.events import OutboxDispatcher, append_event
from microdrama.notifications import DramaboxBotHandler
from microdrama.notifications.sender import NotificationSender
from microdrama.notifications.transport import (
    FakeTelegramTransport,
    ambiguous,
    delivered,
    permanent_4xx,
    rate_limited,
)
from microdrama.persistence.db import Database

NOW = datetime(2026, 11, 19, 5, 0, tzinfo=UTC)


def uid(name: str):
    return uuid5(NAMESPACE_URL, f"https://microdrama.invalid/a6a-sender/{name}")


def make_intent(db, *, activation: str = "act-1") -> str:
    """Fan an event out through the real dispatcher so a PENDING intent exists."""
    with db.transaction() as tx:
        event = append_event(
            tx,
            aggregate_type="season",
            aggregate_id=uid("season"),
            event_type="gate.waiting",
            payload=gate_waiting_payload().model_dump(mode="json")
            | {"activation_id": str(uid(activation))},
            correlation_id=uuid4(),
            occurred_at=NOW,
        )
    dispatcher = OutboxDispatcher(
        db, transport="sender-test", publish=lambda e: None, handlers=(DramaboxBotHandler(),)
    )
    dispatcher.dispatch_pending()
    return str(event.event_id)


def make_sender(db, transport, **overrides) -> NotificationSender:
    params = dict(
        transport=transport,
        clock=SystemClock(),
        ids=UuidIds(),
        claim_visibility_s=60,
    )
    params.update(overrides)
    return NotificationSender(db, **params)


def intent_row(db, event_id: str):
    with db.transaction(readonly=True) as tx:
        return tx.fetchone("SELECT * FROM notification_intents WHERE event_id=%s", (event_id,))


def attempts(db, event_id: str):
    with db.transaction(readonly=True) as tx:
        return [
            dict(r)
            for r in tx.fetchall(
                "SELECT a.* FROM notification_attempts a JOIN notification_intents i "
                "ON i.id=a.intent_id WHERE i.event_id=%s ORDER BY a.attempt_no",
                (event_id,),
            )
        ]


# --- the outcome table, row by row (spec §8.3) ------------------------------------------------------


def test_ok_true_delivers_and_records_the_message_id(db) -> None:
    event_id = make_intent(db)
    transport = FakeTelegramTransport([delivered(5)])
    sender = make_sender(db, transport)
    result = sender.tick(NOW)
    assert result.sent == 1
    intent = intent_row(db, event_id)
    assert intent["state"] == "DELIVERED"
    assert intent["delivered_message_id"] == 5
    assert intent["delivered_at"] == NOW
    (attempt,) = attempts(db, event_id)
    assert attempt["state"] == "DELIVERED"
    assert attempt["provider_message_id"] == 5
    assert attempt["outcome_at"] == NOW and attempt["sent_at"] == NOW


def test_429_not_sent_with_persisted_retry_timestamp(db) -> None:
    event_id = make_intent(db)
    transport = FakeTelegramTransport([rate_limited(30)])
    sender = make_sender(db, transport)
    sender.tick(NOW)
    intent = intent_row(db, event_id)
    assert intent["state"] == "PENDING"
    assert intent["next_attempt_at"] == NOW + timedelta(seconds=30)
    (attempt,) = attempts(db, event_id)
    assert attempt["state"] == "NOT_SENT"
    assert attempt["retry_after_seconds"] == 30
    # a later tick before the timestamp sends nothing; at/after it, the retry goes
    later = FakeTelegramTransport([delivered(9)])
    make_sender(db, later).tick(NOW + timedelta(seconds=29))
    assert later.send_count == 0
    final = FakeTelegramTransport([delivered(11)])
    make_sender(db, final).tick(NOW + timedelta(seconds=30))
    assert final.send_count == 1
    assert intent_row(db, event_id)["state"] == "DELIVERED"


def test_other_4xx_fails_permanently_into_the_dead_letter(db) -> None:
    event_id = make_intent(db)
    transport = FakeTelegramTransport([permanent_4xx("400 Bad Request")])
    sender = make_sender(db, transport)
    sender.tick(NOW)
    intent = intent_row(db, event_id)
    assert intent["state"] == "DEAD_LETTER"
    assert intent["dead_letter_reason"] == "PERMANENT_4XX"
    assert intent["dead_lettered_at"] == NOW
    (attempt,) = attempts(db, event_id)
    assert attempt["state"] == "FAILED_PERMANENT"
    # the dead letter is terminal: another tick sends nothing
    again = FakeTelegramTransport([delivered(1)])
    make_sender(db, again).tick(NOW + timedelta(minutes=5))
    assert again.send_count == 0


def test_5xx_is_ambiguous_with_one_flagged_retry(db) -> None:
    event_id = make_intent(db)
    transport = FakeTelegramTransport([ambiguous("HTTP_5XX", "502"), delivered(21)])
    sender = make_sender(db, transport, ambiguous_retry_delay_s=60)
    sender.tick(NOW)
    intent = intent_row(db, event_id)
    assert intent["state"] == "PENDING"
    assert intent["ambiguous_retries_used"] == 1
    assert intent["next_attempt_at"] == NOW + timedelta(seconds=60)
    (first_attempt,) = attempts(db, event_id)
    assert first_attempt["state"] == "AMBIGUOUS" and first_attempt["error_kind"] == "HTTP_5XX"
    # before the retry timestamp nothing is sent
    early = FakeTelegramTransport([delivered(1)])
    make_sender(db, early).tick(NOW + timedelta(seconds=59))
    assert early.send_count == 0
    # the one retry is flagged possible_duplicate
    sender.tick(NOW + timedelta(seconds=60))
    _, second = attempts(db, event_id)
    assert second["possible_duplicate"] is True
    assert second["state"] == "DELIVERED" and second["provider_message_id"] == 21
    assert any(m.possible_duplicate for m in transport.sent)
    assert intent_row(db, event_id)["state"] == "DELIVERED"


def test_429_on_the_flagged_retry_every_later_attempt_stays_flagged(db) -> None:
    """C2 (#475): after an AMBIGUOUS send, EVERY later attempt for that intent
    carries possible_duplicate=True until a definitive outcome — the original
    ambiguous send may already have delivered, so an unflagged later attempt
    could deliver a duplicate the operator cannot see. AMBIGUOUS → flagged
    retry → 429 → retry → delivered: the delivered attempt is flagged too (the
    429's NOT_SENT is not a definitive outcome)."""
    event_id = make_intent(db)
    transport = FakeTelegramTransport(
        [ambiguous("HTTP_5XX", "502"), rate_limited(30), delivered(12)]
    )
    sender = make_sender(db, transport, ambiguous_retry_delay_s=60)
    sender.tick(NOW)  # attempt 1: AMBIGUOUS — the flagged retry armed at +60 s
    sender.tick(NOW + timedelta(seconds=60))  # attempt 2 (flagged): 429 → PENDING at +30 s
    intent = intent_row(db, event_id)
    assert intent["state"] == "PENDING" and intent["attempts_used"] == 2
    _first, second = attempts(db, event_id)
    assert second["possible_duplicate"] is True and second["state"] == "NOT_SENT"

    sender.tick(NOW + timedelta(seconds=90))  # attempt 3: after the 429 backoff
    rows = attempts(db, event_id)
    assert len(rows) == 3
    assert rows[2]["possible_duplicate"] is True  # still flagged until delivered
    assert rows[2]["state"] == "DELIVERED" and rows[2]["provider_message_id"] == 12
    assert intent_row(db, event_id)["state"] == "DELIVERED"
    # the flag is visible on the wire too: the transport saw a flagged send last
    assert [m.possible_duplicate for m in transport.sent] == [False, True, True]


def test_timeout_is_ambiguous(db) -> None:
    event_id = make_intent(db)
    transport = FakeTelegramTransport(lambda: (_ for _ in ()).throw(TimeoutError("10s")))
    sender = make_sender(db, transport)
    sender.tick(NOW)
    (attempt,) = attempts(db, event_id)
    assert attempt["state"] == "AMBIGUOUS" and attempt["error_kind"] == "TIMEOUT"
    assert intent_row(db, event_id)["state"] == "PENDING"


def test_malformed_response_is_ambiguous(db) -> None:
    event_id = make_intent(db)
    transport = FakeTelegramTransport([ambiguous("MALFORMED", "not json")])
    sender = make_sender(db, transport)
    sender.tick(NOW)
    (attempt,) = attempts(db, event_id)
    assert attempt["state"] == "AMBIGUOUS" and attempt["error_kind"] == "MALFORMED"


def test_bounded_attempts_dead_letter_after_the_limit(db) -> None:
    event_id = make_intent(db)
    transport = FakeTelegramTransport(lambda: rate_limited(1))
    sender = make_sender(db, transport, max_attempts=2)
    moment = NOW
    sender.tick(moment)
    moment += timedelta(seconds=1)
    sender.tick(moment)
    intent = intent_row(db, event_id)
    assert intent["state"] == "DEAD_LETTER"
    assert intent["dead_letter_reason"] == "ATTEMPTS_EXHAUSTED"
    assert len(attempts(db, event_id)) == 2
    later = FakeTelegramTransport([delivered(1)])
    make_sender(db, later).tick(moment + timedelta(seconds=10))
    assert later.send_count == 0


# --- concurrent senders (A-T13) --------------------------------------------------------------------


def test_concurrent_senders_exactly_one_send(db, db_dsn) -> None:
    event_id = make_intent(db)
    shared = FakeTelegramTransport([delivered(77)])

    second_db = Database(db_dsn, min_size=1, max_size=4).open()
    try:
        barrier = threading.Barrier(2)

        def run(sender: NotificationSender) -> None:
            barrier.wait()
            sender.tick(NOW)

        threads = [
            threading.Thread(target=run, args=(make_sender(db, shared),)),
            threading.Thread(target=run, args=(make_sender(second_db, shared),)),
        ]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
    finally:
        second_db.close()
    assert shared.send_count == 1  # exactly one send for one intent
    assert intent_row(db, event_id)["state"] == "DELIVERED"
    assert intent_row(db, event_id)["delivered_message_id"] == 77
    assert len(attempts(db, event_id)) == 1


def test_second_sender_finds_nothing_while_a_claim_is_in_flight(db, db_dsn) -> None:
    event_id = make_intent(db)
    transport = FakeTelegramTransport([delivered(3)])
    first = make_sender(db, transport)
    claim = first.claim_next(NOW)  # committed: attempt CLAIMED, intent SENDING
    assert claim is not None
    second_db = Database(db_dsn, min_size=1, max_size=4).open()
    try:
        other = FakeTelegramTransport([delivered(99)])
        make_sender(second_db, other).tick(NOW)
        assert other.send_count == 0  # the SENDING intent is invisible to the scan
    finally:
        second_db.close()
    first.persist_outcome(claim, delivered(3), NOW)
    assert intent_row(db, event_id)["state"] == "DELIVERED"


# --- crash before send (A-T13) ---------------------------------------------------------------------


def test_crash_before_send_leaves_a_visible_claimed_attempt(db) -> None:
    event_id = make_intent(db)
    transport = FakeTelegramTransport([delivered(1)])
    sender = make_sender(db, transport)
    claim = sender.claim_next(NOW)  # the process dies here: no transport call
    assert claim is not None
    assert transport.send_count == 0
    (attempt,) = attempts(db, event_id)
    assert attempt["state"] == "CLAIMED" and attempt["outcome_at"] is None
    intent = intent_row(db, event_id)
    assert intent["state"] == "SENDING" and intent["attempts_used"] == 1
    # recovery names the state: unfinished CLAIMED → AMBIGUOUS (the sender died
    # before any send, but the boundary is unknowable — that is §8.3's row)
    sender.recovery_pass(NOW, visibility_s=0)
    (attempt,) = attempts(db, event_id)
    assert attempt["state"] == "AMBIGUOUS" and attempt["error_kind"] == "UNFINISHED_AT_RECOVERY"
    assert intent_row(db, event_id)["state"] == "PENDING"  # one flagged retry armed


def test_recovery_never_steals_from_a_live_sender(db) -> None:
    event_id = make_intent(db)
    sender = make_sender(db, FakeTelegramTransport([delivered(4)]))
    claim = sender.claim_next(NOW)
    assert claim is not None
    # the default visibility window (60 s) outlasts the send timeout (10 s):
    # a recovery pass right now finds nothing to steal
    assert sender.recovery_pass(NOW) == 0
    (attempt,) = attempts(db, event_id)
    assert attempt["state"] == "CLAIMED"


# --- the tick/run loop on a live clock (fix round: batch timestamps, default sleep) ------------------


class AdvancingClock:
    """Every read is a fresh moment, ``step_s`` after the previous one — the
    deterministic stand-in for a wall clock while sends take real time."""

    def __init__(self, start: datetime, step_s: int) -> None:
        self._moment = start
        self._step = timedelta(seconds=step_s)

    def now(self) -> datetime:
        moment = self._moment
        self._moment = self._moment + self._step
        return moment


def test_batch_claims_and_outcomes_use_fresh_timestamps(db) -> None:
    # one timestamp reused across a batch backdates every claim and retry
    # deadline after the first slow send: a 429's retry_after would elapse early
    # and recovery could steal live attempts. Each claim and each outcome must
    # read the clock again.
    event_id = make_intent(db)
    transport = FakeTelegramTransport([rate_limited(60)])
    sender = make_sender(db, transport, clock=AdvancingClock(NOW, step_s=5))
    result = sender.tick()  # wall-clock mode, exactly like the real process

    assert result.sent == 1
    (attempt,) = attempts(db, event_id)
    # claimed_at is the moment of the claim (NOW+5, one clock read into the
    # batch), not the tick's first read (NOW)
    assert attempt["claimed_at"] == NOW + timedelta(seconds=5)
    intent = intent_row(db, event_id)
    # the 429's deadline is anchored to the outcome's own moment (NOW+10):
    # the retry becomes due a full retry_after AFTER the 429 was persisted
    assert intent["next_attempt_at"] == NOW + timedelta(seconds=10 + 60)


def test_run_honours_the_interval_by_default(db, monkeypatch) -> None:
    # the default sleep must be a real time.sleep: the CLI injects nothing, and
    # a no-op default busy-loops database transactions while idle
    from microdrama.notifications import sender as sender_module

    slept: list[float] = []
    monkeypatch.setattr(sender_module.time, "sleep", lambda seconds: slept.append(seconds))
    ticks = {"n": 0}

    def should_run() -> bool:
        ticks["n"] += 1
        return ticks["n"] <= 3

    make_sender(db, FakeTelegramTransport()).run(interval_s=30, should_run=should_run)
    assert slept == [30, 30, 30]  # one real wait per tick

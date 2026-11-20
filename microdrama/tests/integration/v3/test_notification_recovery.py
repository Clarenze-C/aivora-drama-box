"""A6a P4: recovery, the ambiguous retry, backoff, the dead letter (spec §8.3; A-T13).

Crash injection at the send/outcome boundary through the fake transport's
``on_send`` hook (a ``BaseException`` escapes the sender — process-death
semantics, no outcome row). Restart = a fresh sender instance; its tick runs
recovery first. The dead-letter read is the surface A5's Home will list.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from uuid import NAMESPACE_URL, uuid4, uuid5

import psycopg
import pytest

from microdrama.contracts.examples import gate_waiting_payload
from microdrama.core.clock import SystemClock, UuidIds
from microdrama.core.events import OutboxDispatcher, append_event
from microdrama.notifications import DramaboxBotHandler
from microdrama.notifications.sender import NotificationSender
from microdrama.notifications.service import list_dead_letters
from microdrama.notifications.transport import (
    FakeTelegramTransport,
    delivered,
    permanent_4xx,
    rate_limited,
)

NOW = datetime(2026, 11, 19, 6, 0, tzinfo=UTC)


class SimulatedCrash(BaseException):
    """Process death: escapes the sender's Exception handling (no outcome row)."""


def uid(name: str):
    return uuid5(NAMESPACE_URL, f"https://microdrama.invalid/a6a-recovery/{name}")


def make_intent(db, *, activation: str = "act-1") -> str:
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
        db, transport="recovery-test", publish=lambda e: None, handlers=(DramaboxBotHandler(),)
    )
    dispatcher.dispatch_pending()
    return str(event.event_id)


def make_sender(db, transport, **overrides) -> NotificationSender:
    params = dict(transport=transport, clock=SystemClock(), ids=UuidIds(), claim_visibility_s=60)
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


# --- crash after send and before outcome persistence (A-T13) ---------------------------------------


def test_crash_after_send_before_outcome_retry_flagged_first_delivery_visible(db) -> None:
    event_id = make_intent(db)
    crash_once = {"armed": True}
    transport: FakeTelegramTransport

    def on_send(message) -> None:
        if crash_once["armed"]:
            crash_once["armed"] = False  # the transport delivered; the process dies now
            raise SimulatedCrash()

    transport = FakeTelegramTransport(on_send=on_send)
    transport_sent = transport  # the audit record survives the crash
    sender = make_sender(db, transport)
    with pytest.raises(SimulatedCrash):
        sender.tick(NOW)

    # no outcome row: the attempt is unfinished, the intent stuck SENDING
    (attempt,) = attempts(db, event_id)
    assert attempt["state"] == "CLAIMED" and attempt["outcome_at"] is None
    assert intent_row(db, event_id)["state"] == "SENDING"
    # the send DID happen and is visible in the transport's record (never silent)
    assert transport_sent.send_count == 1

    # a fresh process (restart) recovers: CLAIMED -> AMBIGUOUS, one flagged retry armed
    restart_transport = FakeTelegramTransport([delivered(31)])
    restart = make_sender(db, restart_transport)
    assert restart.recovery_pass(NOW + timedelta(seconds=1), visibility_s=0) == 1
    (first,) = attempts(db, event_id)  # recovery resolves the row; it adds none
    assert first["state"] == "AMBIGUOUS" and first["error_kind"] == "UNFINISHED_AT_RECOVERY"
    intent = intent_row(db, event_id)
    assert intent["state"] == "PENDING" and intent["ambiguous_retries_used"] == 1

    # the retry goes out flagged possible_duplicate and delivers
    restart.tick(NOW + timedelta(seconds=61))
    _first, second = attempts(db, event_id)
    assert second["possible_duplicate"] is True
    assert second["state"] == "DELIVERED" and second["provider_message_id"] == 31
    final = intent_row(db, event_id)
    assert final["state"] == "DELIVERED" and final["delivered_message_id"] == 31
    # both deliveries stay visible in the transports' records: the possible
    # duplicate is named, never hidden (A-T13: every crash point resolves to a
    # visible state). The crashed send's id was never persisted — it is unknowable
    # by design; its record lives here, flagged not-duplicate, next to the flagged
    # retry that delivered (A6a note §11 open question 3).
    assert [(m.possible_duplicate, m.deep_link) for m in transport.sent] == [
        (False, restart_transport.sent[0].deep_link)
    ]
    assert [(m.possible_duplicate,) for m in restart_transport.sent] == [(True,)]


def test_restart_during_an_ambiguous_retry_no_second_retry(db) -> None:
    event_id = make_intent(db)
    # attempt 1 crashes after send; recovery arms the single flagged retry;
    # attempt 2 (the retry) crashes too — the global count says: no more retries
    armed = {"first": True, "second": True}

    def on_send(message) -> None:
        if armed["first"]:
            armed["first"] = False
            raise SimulatedCrash()
        if armed["second"] and message.possible_duplicate:
            armed["second"] = False
            raise SimulatedCrash()

    transport = FakeTelegramTransport(on_send=on_send)
    sender = make_sender(db, transport)
    with pytest.raises(SimulatedCrash):
        sender.tick(NOW)
    sender.recovery_pass(NOW + timedelta(seconds=1), visibility_s=0)

    # restart mid-retry: nothing before the retry timestamp…
    early = FakeTelegramTransport([delivered(1)])
    make_sender(db, early).tick(NOW + timedelta(seconds=60))
    assert early.send_count == 0
    # …then the flagged retry, which also crashes after sending
    with pytest.raises(SimulatedCrash):
        sender.tick(NOW + timedelta(seconds=61))

    # the second recovery finds the retry unfinished: AMBIGUOUS, and the intent
    # stops visibly — the global per-intent count held across the restart
    sender.recovery_pass(NOW + timedelta(seconds=122), visibility_s=0)
    rows = attempts(db, event_id)
    assert len(rows) == 2
    assert sum(1 for r in rows if r["possible_duplicate"]) == 1  # exactly one flagged retry
    assert rows[1]["state"] == "AMBIGUOUS" and rows[1]["possible_duplicate"] is True
    intent = intent_row(db, event_id)
    assert intent["state"] == "DEAD_LETTER"
    assert intent["dead_letter_reason"] == "AMBIGUOUS_RETRY_EXHAUSTED"


# --- restart during backoff (A-T13) ----------------------------------------------------------------


def test_restart_during_backoff_nothing_sent_before_retry_at_and_no_tx_across_the_wait(
    db, db_dsn
) -> None:
    event_id = make_intent(db)
    transport = FakeTelegramTransport([rate_limited(3600)])
    make_sender(db, transport).tick(NOW)  # 429: PENDING with next_attempt_at = +1 h
    assert intent_row(db, event_id)["next_attempt_at"] == NOW + timedelta(hours=1)
    # move the persisted timestamp past the real clock so the run() loop below
    # (which ticks on wall time) genuinely has nothing due while it waits
    real_now = datetime.now(tz=UTC)
    far_future = real_now + timedelta(hours=1)
    with db.transaction() as tx:
        tx.execute(
            "UPDATE notification_intents SET next_attempt_at=%s WHERE event_id=%s",
            (far_future, event_id),
        )

    # restart: a fresh sender before the timestamp sends nothing
    restarted = FakeTelegramTransport([delivered(2)])
    second = make_sender(db, restarted)
    second.tick(real_now - timedelta(seconds=1))
    assert restarted.send_count == 0
    assert intent_row(db, event_id)["next_attempt_at"] == far_future

    # the process-side wait never holds a transaction: probe pg_stat_activity from
    # an independent connection while the loop sleeps between ticks
    probes = []

    def sleep_fn(seconds: float) -> None:
        with psycopg.connect(db_dsn) as conn:
            idle_tx = conn.execute(
                "SELECT count(*) FROM pg_stat_activity "
                "WHERE datname = current_database() AND state = 'idle in transaction'"
            ).fetchone()[0]
        probes.append(int(idle_tx))

    running = {"ticks": 0}

    def should_run() -> bool:
        running["ticks"] += 1
        return running["ticks"] <= 2  # tick, sleep (probe), tick, stop before the next sleep

    make_sender(db, FakeTelegramTransport()).run(
        interval_s=0.05, sleep_fn=sleep_fn, should_run=should_run
    )
    assert probes and all(count == 0 for count in probes)  # no transaction across the wait
    # and at the persisted timestamp the retry does go out
    final = FakeTelegramTransport([delivered(4)])
    make_sender(db, final).tick(far_future + timedelta(seconds=1))
    assert final.send_count == 1
    assert intent_row(db, event_id)["state"] == "DELIVERED"


def test_backoff_timestamp_survives_the_restart_cycle(db) -> None:
    event_id = make_intent(db)
    make_sender(db, FakeTelegramTransport([rate_limited(600)])).tick(NOW)
    first = intent_row(db, event_id)
    # three restarts later the persisted timestamp is still the 429's word
    for offset in (1, 2, 3):
        make_sender(db, FakeTelegramTransport([rate_limited(600)])).tick(
            NOW + timedelta(seconds=offset)
        )
    again = intent_row(db, event_id)
    assert again["next_attempt_at"] == first["next_attempt_at"] == NOW + timedelta(minutes=10)
    assert again["attempts_used"] == 1  # nothing re-claimed before the timestamp


# --- the dead letter and its read (A5's surface) ----------------------------------------------------


def test_dead_letter_after_the_limit_listed_by_the_read(db) -> None:
    dead_id = make_intent(db, activation="doomed")
    make_intent(db, activation="fine")  # a healthy sibling: delivered, never listed
    sender = make_sender(db, FakeTelegramTransport([permanent_4xx("403 Forbidden")]))
    sender.tick(NOW, batch=1)  # only the doomed intent meets the 4xx
    make_sender(db, FakeTelegramTransport([delivered(8)])).tick(NOW)

    with db.transaction(readonly=True) as tx:
        dead = tx.fetchone("SELECT * FROM notification_intents WHERE event_id=%s", (dead_id,))
        assert dead["state"] == "DEAD_LETTER"

    listed = list_dead_letters(db)
    assert [str(row.event_id) for row in listed] == [dead_id]  # the delivered one is not listed
    row = listed[0]
    assert row.event_type == "gate.waiting"
    assert row.channel == "telegram"
    assert row.dead_letter_reason == "PERMANENT_4XX"
    assert row.attempts_used == 1
    assert row.dead_lettered_at == NOW
    assert row.possible_duplicate_used is False


def test_dead_letter_read_flags_the_ambiguous_chain(db) -> None:
    event_id = make_intent(db)
    armed = {"first": True, "second": True}

    def on_send(message) -> None:
        if armed["first"]:
            armed["first"] = False
            raise SimulatedCrash()
        if armed["second"] and message.possible_duplicate:
            armed["second"] = False
            raise SimulatedCrash()

    sender = make_sender(db, FakeTelegramTransport(on_send=on_send))
    with pytest.raises(SimulatedCrash):
        sender.tick(NOW)
    sender.recovery_pass(NOW + timedelta(seconds=1), visibility_s=0)
    with pytest.raises(SimulatedCrash):
        sender.tick(NOW + timedelta(seconds=61))
    sender.recovery_pass(NOW + timedelta(seconds=122), visibility_s=0)

    (row,) = list_dead_letters(db)
    assert str(row.event_id) == event_id
    assert row.dead_letter_reason == "AMBIGUOUS_RETRY_EXHAUSTED"
    assert row.possible_duplicate_used is True  # the flagged retry is visible on the stop


# --- a late outcome after recovery (the stalled sender wakes) ----------------------------------------


def test_late_delivered_outcome_rescues_the_intent_after_recovery(db) -> None:
    event_id = make_intent(db)
    transport = FakeTelegramTransport([delivered(55)])
    sender = make_sender(db, transport)
    claim = sender.claim_next(NOW)
    assert claim is not None
    # the sender stalls (SIGSTOP); recovery resolves its attempt as AMBIGUOUS
    sender.recovery_pass(NOW + timedelta(seconds=120), visibility_s=0)
    (attempt,) = attempts(db, event_id)
    assert attempt["state"] == "AMBIGUOUS"
    # …then the stalled sender wakes with its delivered outcome
    sender.persist_outcome(claim, delivered(55), NOW + timedelta(seconds=130))
    intent = intent_row(db, event_id)
    assert intent["state"] == "DELIVERED" and intent["delivered_message_id"] == 55
    (attempt,) = attempts(db, event_id)
    assert attempt["state"] == "AMBIGUOUS"  # the final attempt row never rewrites


def test_late_non_delivered_outcome_is_recorded_and_dropped(db) -> None:
    event_id = make_intent(db)
    sender = make_sender(db, FakeTelegramTransport([rate_limited(120)]))
    claim = sender.claim_next(NOW)
    assert claim is not None
    sender.recovery_pass(NOW + timedelta(seconds=120), visibility_s=0)
    sender.persist_outcome(claim, rate_limited(120), NOW + timedelta(seconds=130))
    intent = intent_row(db, event_id)
    assert intent["state"] == "PENDING"  # the ambiguous classification stands
    assert intent["last_error_kind"] == "LATE_OUTCOME_DROPPED"


def test_late_delivered_never_wedges_the_in_flight_flagged_retry(db) -> None:
    # the cascade the fix round closed: a late success marks the intent
    # DELIVERED while the flagged retry is still CLAIMED; the retry's own
    # outcome must then persist as a guarded no-op on the intent — never be
    # rejected by the terminal-row trigger, which would leave the attempt
    # CLAIMED forever and fail every subsequent recovery pass
    event_id = make_intent(db)
    stalled = make_sender(db, FakeTelegramTransport([delivered(55)]))
    claim1 = stalled.claim_next(NOW)
    assert claim1 is not None
    # the stalled sender's attempt is recovered as AMBIGUOUS; the retry is armed
    stalled.recovery_pass(NOW + timedelta(seconds=1), visibility_s=0)

    # a second sender claims the flagged retry and delivers…
    retry_sender = make_sender(db, FakeTelegramTransport([delivered(66)]))
    claim2 = retry_sender.claim_next(NOW + timedelta(seconds=61))
    assert claim2 is not None and claim2.possible_duplicate is True
    # …and while it is in flight the stalled sender wakes with a late success
    stalled.persist_outcome(claim1, delivered(55), NOW + timedelta(seconds=62))
    assert intent_row(db, event_id)["state"] == "DELIVERED"

    # the retry's outcome still persists (the terminal intent is simply not
    # rewritten — a state-guarded no-op, not a trigger rejection)
    retry_sender.persist_outcome(claim2, delivered(66), NOW + timedelta(seconds=63))
    rows = attempts(db, event_id)
    assert [r["state"] for r in rows] == ["AMBIGUOUS", "DELIVERED"]
    assert rows[1]["provider_message_id"] == 66
    final = intent_row(db, event_id)
    assert final["state"] == "DELIVERED" and final["delivered_message_id"] == 55
    # and recovery keeps working — no wedged pass, ever
    assert retry_sender.recovery_pass(NOW + timedelta(seconds=64), visibility_s=0) == 0

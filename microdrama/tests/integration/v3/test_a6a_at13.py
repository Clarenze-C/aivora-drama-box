"""A6a P6: A-T13 (V3-AT-16; R-11.6) in full, through the real composed app.

One named test per clause. The composed app is the real chain: the dispatcher
built by ``build_v3_dispatcher`` (A0's ``route_llm_cancel`` as the publish
consumer, the bot handler registered), the real sender loop, the fake transport
(a live send needs the public-effect switch and stays a validation task), crash
injection at each boundary. Send-only: no ingress exists — a reply to the bot
reaches nothing, and the no-approval-path proof includes that absence.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import NAMESPACE_URL, uuid4, uuid5

import pytest

from microdrama.config import Settings
from microdrama.contracts.examples import gate_waiting_payload
from microdrama.core.clock import SystemClock, UuidIds
from microdrama.core.events import append_event
from microdrama.llm.cancel_outbox import route_llm_cancel
from microdrama.notifications import DramaboxBotHandler
from microdrama.notifications.__main__ import build_sender
from microdrama.notifications.composition import build_v3_dispatcher
from microdrama.notifications.sender import NotificationSender
from microdrama.notifications.service import list_dead_letters
from microdrama.notifications.transport import FakeTelegramTransport, delivered, rate_limited

NOW = datetime(2026, 11, 19, 8, 0, tzinfo=UTC)


class SimulatedCrash(BaseException):
    """Process death: escapes the sender (no outcome row)."""


class StubGatewayClient:
    """The composed app's llm_gateway_cancel consumer target (no LLM traffic)."""

    def __init__(self) -> None:
        self.cancels: list[str] = []

    def cancel(self, invocation_id: str) -> None:
        self.cancels.append(invocation_id)


def uid(name: str):
    return uuid5(NAMESPACE_URL, f"https://microdrama.invalid/a6a-at13/{name}")


def compose_dispatcher(db):
    """The real composed dispatcher: both required consumers, frozen."""
    gateway = StubGatewayClient()
    return build_v3_dispatcher(
        db,
        transport="dramabox-composed",
        publish=route_llm_cancel(gateway, lambda event: None),
        publish_consumers=("llm_gateway_cancel",),
        handlers=(DramaboxBotHandler(),),
    )


def emit(db, *, activation: str = "act-1", event_type: str = "gate.waiting") -> str:
    with db.transaction() as tx:
        event = append_event(
            tx,
            aggregate_type="season",
            aggregate_id=uid("season"),
            event_type=event_type,
            payload=gate_waiting_payload().model_dump(mode="json")
            | {"activation_id": str(uid(activation))},
            correlation_id=uuid4(),
            occurred_at=NOW,
        )
    return str(event.event_id)


def deliver_intent(db, event_id: str) -> None:
    compose_dispatcher(db).dispatch_pending()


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


# --- clause 1: crash before send -------------------------------------------------------------------


def test_at13_crash_before_send(db) -> None:
    event_id = emit(db, activation="c1")
    deliver_intent(db, event_id)
    transport = FakeTelegramTransport([delivered(1)])
    sender = make_sender(db, transport)
    claim = sender.claim_next(NOW)  # the process dies here: CLAIMED, no send
    assert claim is not None and transport.send_count == 0
    (attempt,) = attempts(db, event_id)
    assert attempt["state"] == "CLAIMED"
    # the restart resolves it to the named state and arms the single retry
    restarted = make_sender(db, FakeTelegramTransport([delivered(2)]))
    assert restarted.tick(NOW + timedelta(seconds=61)).recovered == 1
    rows = attempts(db, event_id)
    assert rows[0]["state"] == "AMBIGUOUS" and rows[0]["error_kind"] == "UNFINISHED_AT_RECOVERY"
    # the flagged retry is due 60 s after recovery armed it
    restarted.tick(NOW + timedelta(seconds=121))
    rows = attempts(db, event_id)
    assert rows[1]["possible_duplicate"] is True and rows[1]["state"] == "DELIVERED"
    assert intent_row(db, event_id)["state"] == "DELIVERED"


# --- clause 2: crash after send, before outcome persistence -----------------------------------------


def test_at13_crash_after_send_before_outcome_persistence(db) -> None:
    event_id = emit(db, activation="c2")
    deliver_intent(db, event_id)
    armed = {"yes": True}

    def on_send(message) -> None:
        if armed["yes"]:
            armed["yes"] = False
            raise SimulatedCrash()

    crashed = FakeTelegramTransport(on_send=on_send)
    with pytest.raises(SimulatedCrash):
        make_sender(db, crashed).tick(NOW)
    assert crashed.send_count == 1  # the send happened; no outcome row exists
    retry = FakeTelegramTransport([delivered(6)])
    make_sender(db, retry).tick(NOW + timedelta(seconds=61))  # recovery happens here
    make_sender(db, retry).tick(NOW + timedelta(seconds=121))  # the flagged retry
    first, second = attempts(db, event_id)
    assert first["state"] == "AMBIGUOUS" and first["provider_message_id"] is None
    assert second["possible_duplicate"] is True and second["provider_message_id"] == 6
    assert intent_row(db, event_id)["delivered_message_id"] == 6
    # both deliveries visible across the transport records — never a silent duplicate
    assert crashed.sent[0].possible_duplicate is False and retry.sent[0].possible_duplicate is True


# --- clause 3: concurrent senders ------------------------------------------------------------------


def test_at13_concurrent_senders(db, db_dsn, tmp_path) -> None:
    """C11 (#476e): the A6a brief's concurrent-sender proof runs TWO REAL
    PROCESSES — two ``python -m microdrama.notifications`` senders looping
    against the shared database (claim/send), not threads over one in-memory
    transport. The durable rows are the proof: exactly one CLAIMED attempt, one
    DELIVERED, and both processes were alive together when the intent resolved
    (each loops until SIGTERM, so the claim race is real whenever it fires)."""
    import os
    import subprocess
    import sys
    import time
    from pathlib import Path

    event_id = emit(db, activation="c3")
    deliver_intent(db, event_id)
    src_root = str(Path(__file__).resolve().parents[3] / "src")
    env = {
        "PATH": os.environ.get("PATH", ""),
        "PYTHONPATH": src_root,
        "MICRODRAMA_DATABASE_URL": db_dsn,
        "MICRODRAMA_SKIP_MIGRATE": "1",
        "MICRODRAMA_OBJECT_STORE_ROOT": str(tmp_path / "store"),
        "MICRODRAMA_EXECUTION_MODE": "OFFLINE_MOCK",
        "MICRODRAMA_PAID_REQUESTS_ENABLED": "false",
        "MICRODRAMA_CLOUD_RESOURCES_ENABLED": "false",
        "MICRODRAMA_PUBLIC_ACTIONS_ENABLED": "false",
    }
    argv = [sys.executable, "-m", "microdrama.notifications", "--interval", "0.2"]
    senders = [subprocess.Popen(argv, env=env) for _ in range(2)]  # noqa: S603 - fixed argv
    try:
        deadline = time.monotonic() + 30.0
        while time.monotonic() < deadline:
            if intent_row(db, event_id)["state"] == "DELIVERED":
                break
            time.sleep(0.2)
        assert intent_row(db, event_id)["state"] == "DELIVERED"
        # both processes were still alive together after the send resolved —
        # the concurrency was process-level, not incidental thread overlap
        assert all(proc.poll() is None for proc in senders), [proc.poll() for proc in senders]
    finally:
        for proc in senders:
            proc.terminate()
        for proc in senders:
            proc.wait(timeout=15)
    rows = attempts(db, event_id)
    assert len(rows) == 1  # exactly one claimed attempt: no double-send, no double-claim
    assert rows[0]["state"] == "DELIVERED" and rows[0]["provider_message_id"] is not None
    assert intent_row(db, event_id)["state"] == "DELIVERED"


# --- clause 4: restart during an ambiguous retry ----------------------------------------------------


def test_at13_restart_during_ambiguous_retry(db) -> None:
    event_id = emit(db, activation="c4")
    deliver_intent(db, event_id)
    sender = make_sender(db, FakeTelegramTransport([rate_limited(120)]))
    sender.tick(NOW)  # a plain 429 first, so the retry chain starts unflagged
    assert intent_row(db, event_id)["next_attempt_at"] == NOW + timedelta(seconds=120)
    # restart #1: nothing due; the intent waits on its persisted timestamp
    early = FakeTelegramTransport([delivered(1)])
    make_sender(db, early).tick(NOW + timedelta(seconds=119))
    assert early.send_count == 0
    # the retry itself hits a 5xx: AMBIGUOUS arms the ONE flagged retry
    from microdrama.notifications.transport import ambiguous

    make_sender(db, FakeTelegramTransport([ambiguous("HTTP_5XX", "503")])).tick(
        NOW + timedelta(seconds=120)
    )
    intent = intent_row(db, event_id)
    assert intent["ambiguous_retries_used"] == 1
    # restart #2 mid-backoff of the flagged retry: still nothing early
    early2 = FakeTelegramTransport([delivered(1)])
    make_sender(db, early2).tick(NOW + timedelta(seconds=179))
    assert early2.send_count == 0
    # the flagged retry crashes after send; restart #3 recovers: NO second retry —
    # the global per-intent count held across every restart
    armed = {"yes": True}

    def on_send(message) -> None:
        if armed["yes"] and message.possible_duplicate:
            armed["yes"] = False
            raise SimulatedCrash()

    crashed = make_sender(db, FakeTelegramTransport(on_send=on_send))
    with pytest.raises(SimulatedCrash):
        crashed.tick(NOW + timedelta(seconds=240))
    final = make_sender(db, FakeTelegramTransport([delivered(1)]))
    final.tick(NOW + timedelta(seconds=301))
    rows = attempts(db, event_id)
    assert sum(1 for r in rows if r["possible_duplicate"]) == 1
    intent = intent_row(db, event_id)
    assert intent["state"] == "DEAD_LETTER"
    assert intent["dead_letter_reason"] == "AMBIGUOUS_RETRY_EXHAUSTED"


# --- clause 5: restart during backoff ----------------------------------------------------------------


def test_at13_restart_during_backoff(db) -> None:
    event_id = emit(db, activation="c5")
    deliver_intent(db, event_id)
    make_sender(db, FakeTelegramTransport([rate_limited(3600)])).tick(NOW)
    due = NOW + timedelta(hours=1)
    assert intent_row(db, event_id)["next_attempt_at"] == due
    # three restarts during the backoff window: nothing sent before the timestamp
    for offset in (1, 1800, 3599):
        transport = FakeTelegramTransport([delivered(1)])
        make_sender(db, transport).tick(NOW + timedelta(seconds=offset))
        assert transport.send_count == 0
    # at the persisted timestamp the retry goes out
    final = FakeTelegramTransport([delivered(12)])
    make_sender(db, final).tick(due)
    assert final.send_count == 1
    assert intent_row(db, event_id)["state"] == "DELIVERED"


# --- clause 6: dead letter ----------------------------------------------------------------------------


def test_at13_dead_letter(db) -> None:
    event_id = emit(db, activation="c6")
    deliver_intent(db, event_id)
    from microdrama.notifications.transport import permanent_4xx

    make_sender(db, FakeTelegramTransport([permanent_4xx("400 chat not found")])).tick(NOW)
    intent = intent_row(db, event_id)
    assert intent["state"] == "DEAD_LETTER" and intent["dead_letter_reason"] == "PERMANENT_4XX"
    (row,) = list_dead_letters(db)
    assert str(row.event_id) == event_id and row.event_type == "gate.waiting"
    # terminal: no later tick sends anything
    again = FakeTelegramTransport([delivered(1)])
    make_sender(db, again).tick(NOW + timedelta(hours=2))
    assert again.send_count == 0


# --- clause 7: pre-registration events are not sent ----------------------------------------------------


def test_at13_pre_registration_events_not_sent(db) -> None:
    early = emit(db, activation="pre-registration")
    # the pre-registration world: a dispatcher without the bot handler ships the
    # event (V1's exact single-publish shape)
    from microdrama.core.events import OutboxDispatcher

    OutboxDispatcher(db, transport="no-bot", publish=lambda event: None).dispatch_pending()
    # the composed app (bot handler registered) runs afterwards…
    composed = compose_dispatcher(db)
    composed.dispatch_pending()
    # …and the already-dispatched event never gains an intent: no backfill
    with db.transaction(readonly=True) as tx:
        assert tx.fetchone("SELECT 1 FROM notification_intents WHERE event_id=%s", (early,)) is None
    # while an event appended after registration is delivered normally
    fresh = emit(db, activation="post-registration")
    composed.dispatch_pending()
    with db.transaction(readonly=True) as tx:
        assert (
            tx.fetchone("SELECT 1 FROM notification_intents WHERE event_id=%s", (fresh,))
            is not None
        )


# --- clause 8: no approval path (including: no ingress exists) -----------------------------------------


def test_at13_no_approval_path_and_no_ingress(db) -> None:
    event_id = emit(db, activation="c8")
    deliver_intent(db, event_id)
    transport = FakeTelegramTransport([delivered(3)])
    make_sender(db, transport).tick(NOW)
    (sent,) = transport.sent
    # the message is a title line plus exactly one deep link: no buttons, no
    # approve/reject wording, no callback data — there is nothing to click but
    # the link into the app where authority lives
    assert sent.text.count("https://") == 1
    assert "approve" not in sent.text.lower() and "reject" not in sent.text.lower()

    # no ingress exists: the package never polls updates and registers no route
    package = Path(__file__).resolve().parents[2] / "src" / "microdrama" / "notifications"
    sources = "".join(p.read_text() for p in sorted(package.glob("*.py")))
    for absent in (
        "getUpdates",
        "get_updates",
        "webhook",
        "setWebhook",
        "reply_markup",
        "InlineKeyboard",
    ):
        assert absent not in sources
    # the composed routers expose no telegram/bot surface
    from microdrama.api.compose import build_routers, build_services

    services = build_services(Settings(), db)
    for router in build_routers(services):
        for route in router.routes:
            path = getattr(route, "path", "")
            assert "telegram" not in path and "bot" not in path

    # the production composition (the only route to a live transport) is A6c's
    # wiring now: the arm composes the sender with the fake transport under
    # offline settings — the live transport needs a current qualification row
    # (proven in test_production_composition.py)
    sender = build_sender(db, Settings(), composition="production")
    assert sender is not None


# --- the V1-unchanged sweep (outbox + queues) ------------------------------------------------------------


def test_at13_v1_outbox_semantics_unchanged(db) -> None:
    """The single-publish dispatcher behaves exactly as V1 (spec §1: preserved by
    enforcement): a publish failure keeps earlier progress committed and the
    failing event pending, retried on the next call; consumer dedupe is
    consume_once's. The dedicated V1 suites stay green unedited (see the report)."""
    seen: list[str] = []
    for index in range(2):
        emit(db, activation=f"v1-{index}")

    failing = str(uid("v1-0"))
    failed_once = {"yes": False}

    def flaky_publish(event) -> None:
        seen.append(event.payload["activation_id"])
        if event.payload["activation_id"] == failing and not failed_once["yes"]:
            failed_once["yes"] = True
            raise RuntimeError("v1 publish failed")

    from microdrama.core.events import OutboxDispatcher

    dispatcher = OutboxDispatcher(db, transport="v1-shape", publish=flaky_publish)
    with pytest.raises(RuntimeError, match="v1 publish failed"):
        dispatcher.dispatch_pending()  # first event fails; nothing dispatched yet
    assert dispatcher.dispatch_pending() == 2  # both go through on the retry
    assert seen == [failing, failing, str(uid("v1-1"))]  # at-least-once + dedupe

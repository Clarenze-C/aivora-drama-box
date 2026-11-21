"""A6a P2: the outbox fan-out, the bot handler, the freeze, no backfill (spec §8.1).

Every test runs the real `OutboxDispatcher` against a migrated database; events are
synthesised through `append_event` (no §8.4 emitter exists in phase A). The A4-head
emitters (`llm.cancel_requested`, `amendment.applied`, `track.cancelled`,
`track.rewound`) are not bot events — the handler ignores them.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any
from uuid import NAMESPACE_URL, uuid4, uuid5

import pytest

from microdrama.contracts.errors import Conflict, PolicyDenied
from microdrama.contracts.examples import (
    amendment_applied_payload,
    gate_waiting_payload,
    track_cancelled_payload,
)
from microdrama.core.events import OutboxDispatcher, append_event
from microdrama.notifications import DramaboxBotHandler
from microdrama.notifications.composition import REQUIRED_CONSUMERS, build_v3_dispatcher

NOW = datetime(2026, 11, 19, 4, 0, tzinfo=UTC)


def uid(name: str):
    return uuid5(NAMESPACE_URL, f"https://microdrama.invalid/a6a-fanout/{name}")


def append_gate_waiting(db, *, activation: str = "act-1") -> Any:
    """Synthesise one bot event through append_event (phase A has no emitters)."""
    with db.transaction() as tx:
        return append_event(
            tx,
            aggregate_type="season",
            aggregate_id=uid("season"),
            event_type="gate.waiting",
            payload=gate_waiting_payload().model_dump(mode="json")
            | {"activation_id": str(uid(activation))},
            correlation_id=uuid4(),
            occurred_at=NOW,
        )


def append_event_of(db, event_type: str, payload: dict) -> Any:
    with db.transaction() as tx:
        return append_event(
            tx,
            aggregate_type="season",
            aggregate_id=uid("season"),
            event_type=event_type,
            payload=payload,
            correlation_id=uuid4(),
            occurred_at=NOW,
        )


class RecordingHandler:
    """A second registered handler: records the events it saw inside the dispatch tx."""

    consumer_name = "recorder"

    def __init__(self) -> None:
        self.seen: list[str] = []

    def handle(self, tx, event) -> None:
        # prove the handler runs on the caller's transaction: read back through it
        row = tx.fetchone("SELECT count(*) AS n FROM event_dispatches", ())
        assert row is not None
        self.seen.append(event.event_id.__str__())


class RaisingHandler:
    consumer_name = "raiser"

    def handle(self, tx, event) -> None:
        raise RuntimeError("handler 2 failed")


def _noop_publish(event) -> None:
    return None


# --- fan-out mechanics ---------------------------------------------------------------------------


def test_fanout_calls_every_handler_inside_the_dispatch_transaction(db) -> None:
    event = append_gate_waiting(db)
    bot = DramaboxBotHandler()
    recorder = RecordingHandler()
    dispatcher = OutboxDispatcher(
        db, transport="fanout-test", publish=_noop_publish, handlers=(bot, recorder)
    )
    assert dispatcher.dispatch_pending() == 1
    assert recorder.seen == [str(event.event_id)]
    with db.transaction(readonly=True) as tx:
        intent = tx.fetchone(
            "SELECT * FROM notification_intents WHERE event_id = %s", (event.event_id,)
        )
        assert (
            intent is not None and intent["state"] == "PENDING" and intent["channel"] == "telegram"
        )
        consumed = tx.fetchone(
            "SELECT 1 FROM event_consumptions WHERE consumer='dramabox_bot' AND event_id=%s",
            (event.event_id,),
        )
        assert consumed is not None
        dispatched = tx.fetchone(
            "SELECT 1 FROM event_dispatches WHERE event_id=%s AND transport='fanout-test'",
            (event.event_id,),
        )
        assert dispatched is not None


def test_handler_raise_leaves_event_pending_and_handler1_idempotent(db) -> None:
    event = append_gate_waiting(db)
    bot = DramaboxBotHandler()
    dispatcher = OutboxDispatcher(
        db, transport="fanout-test", publish=_noop_publish, handlers=(bot, RaisingHandler())
    )
    with pytest.raises(RuntimeError, match="handler 2 failed"):
        dispatcher.dispatch_pending()
    with db.transaction(readonly=True) as tx:
        # handler 1's intent committed with the earlier progress …
        assert (
            tx.fetchval(
                "SELECT count(*) FROM notification_intents WHERE event_id=%s", (event.event_id,)
            )
            == 1
        )
        # … but the failing event stays pending (no dispatch row)
        assert (
            tx.fetchone("SELECT 1 FROM event_dispatches WHERE event_id=%s", (event.event_id,))
            is None
        )

    # re-dispatch with handler 2 healthy: exactly one intent, one consumption (idempotent)
    dispatcher2 = OutboxDispatcher(
        db, transport="fanout-test", publish=_noop_publish, handlers=(bot, RecordingHandler())
    )
    assert dispatcher2.dispatch_pending() == 1
    with db.transaction(readonly=True) as tx:
        assert (
            tx.fetchval(
                "SELECT count(*) FROM notification_intents WHERE event_id=%s", (event.event_id,)
            )
            == 1
        )
        assert (
            tx.fetchval(
                "SELECT count(*) FROM event_consumptions WHERE consumer='dramabox_bot' AND event_id=%s",
                (event.event_id,),
            )
            == 1
        )


def test_publish_raise_keeps_v1_semantics_with_handlers_registered(db) -> None:
    event = append_gate_waiting(db)

    def publish_that_raises(event) -> None:
        raise RuntimeError("publish failed")

    bot = DramaboxBotHandler()
    dispatcher = OutboxDispatcher(
        db, transport="fanout-test", publish=publish_that_raises, handlers=(bot,)
    )
    with pytest.raises(RuntimeError, match="publish failed"):
        dispatcher.dispatch_pending()
    with db.transaction(readonly=True) as tx:
        # nothing for the failing event: no dispatch row, no handler effect
        assert (
            tx.fetchone("SELECT 1 FROM event_dispatches WHERE event_id=%s", (event.event_id,))
            is None
        )
        assert (
            tx.fetchone("SELECT 1 FROM notification_intents WHERE event_id=%s", (event.event_id,))
            is None
        )


# --- no backfill (spec §8.1: pre-registration events are not notified) ----------------------------


def test_events_dispatched_before_registration_are_never_notified(db) -> None:
    early = append_gate_waiting(db, activation="early")
    plain = OutboxDispatcher(db, transport="pre-registration", publish=_noop_publish)
    assert plain.dispatch_pending() == 1

    bot = DramaboxBotHandler()
    late = OutboxDispatcher(db, transport="with-bot", publish=_noop_publish, handlers=(bot,))
    assert late.dispatch_pending() == 0  # nothing pending — and never a backfill

    fresh = append_gate_waiting(db, activation="fresh")
    assert late.dispatch_pending() == 1

    with db.transaction(readonly=True) as tx:
        assert (
            tx.fetchone("SELECT 1 FROM notification_intents WHERE event_id=%s", (early.event_id,))
            is None
        )
        assert (
            tx.fetchone("SELECT 1 FROM notification_intents WHERE event_id=%s", (fresh.event_id,))
            is not None
        )


# --- the freeze (spec §8.1: the handler list is fixed at composition) ------------------------------


def test_handler_list_freezes_at_composition(db) -> None:
    bot = DramaboxBotHandler()
    frozen_by_constructor = OutboxDispatcher(
        db, transport="t", publish=_noop_publish, handlers=(bot,)
    )
    with pytest.raises(Conflict, match="frozen"):
        frozen_by_constructor.register_handler(DramaboxBotHandler())

    incremental = OutboxDispatcher(db, transport="t", publish=_noop_publish)
    incremental.register_handler(bot)
    incremental.freeze()
    with pytest.raises(Conflict, match="frozen"):
        incremental.register_handler(RecordingHandler())

    # dispatch_pending freezes too: no handler may join after the first dispatch
    from_string = OutboxDispatcher(db, transport="t", publish=_noop_publish)
    from_string.dispatch_pending()
    with pytest.raises(Conflict, match="frozen"):
        from_string.register_handler(bot)


def test_duplicate_consumer_name_refused(db) -> None:
    dispatcher = OutboxDispatcher(db, transport="t", publish=_noop_publish)
    dispatcher.register_handler(DramaboxBotHandler())
    with pytest.raises(Conflict, match="dramabox_bot"):
        dispatcher.register_handler(DramaboxBotHandler())


def test_registered_consumers_lists_the_handlers(db) -> None:
    bot = DramaboxBotHandler()
    dispatcher = OutboxDispatcher(db, transport="t", publish=_noop_publish, handlers=(bot,))
    assert dispatcher.registered_consumers() == ("dramabox_bot",)


# --- irrelevant event types are ignored ------------------------------------------------------------


def test_bot_handler_ignores_non_bot_events(db) -> None:
    ignored = [
        append_event_of(
            db,
            "llm.cancel_requested",
            {"invocation_id": str(uid("invocation")), "job_id": str(uid("job"))},
        ),
        append_event_of(
            db, "amendment.applied", amendment_applied_payload().model_dump(mode="json")
        ),
        append_event_of(db, "track.cancelled", track_cancelled_payload().model_dump(mode="json")),
        append_event_of(
            db,
            "ops.llm_route_paused",
            {
                "route": "dramabox-llm",
                "cause": "PACE_WEEK",
                "probe": {"readable": False, "read_at": NOW.isoformat()},
            },
        ),
        append_event_of(
            db,
            "ops.llm_route_resumed",
            {"route": "dramabox-llm", "probe": {"readable": True, "read_at": NOW.isoformat()}},
        ),
    ]
    dispatcher = OutboxDispatcher(
        db, transport="ignore-test", publish=_noop_publish, handlers=(DramaboxBotHandler(),)
    )
    assert dispatcher.dispatch_pending() == len(ignored)
    with db.transaction(readonly=True) as tx:
        assert tx.fetchval("SELECT count(*) FROM notification_intents") == 0
        assert (
            tx.fetchval("SELECT count(*) FROM event_consumptions WHERE consumer='dramabox_bot'")
            == 0
        )
        assert tx.fetchval("SELECT count(*) FROM event_dispatches") == len(ignored)


# --- the required-consumers rule (spec §8.1) --------------------------------------------------------


def test_composition_requires_llm_gateway_cancel_and_dramabox_bot(db) -> None:
    assert REQUIRED_CONSUMERS == ("llm_gateway_cancel", "dramabox_bot")
    with pytest.raises(PolicyDenied, match="llm_gateway_cancel"):
        build_v3_dispatcher(
            db, transport="composed", publish=_noop_publish, handlers=(DramaboxBotHandler(),)
        )
    with pytest.raises(PolicyDenied, match="dramabox_bot"):
        build_v3_dispatcher(
            db,
            transport="composed",
            publish=_noop_publish,
            publish_consumers=("llm_gateway_cancel",),
            handlers=(),
        )
    composed = build_v3_dispatcher(
        db,
        transport="composed",
        publish=_noop_publish,
        publish_consumers=("llm_gateway_cancel",),
        handlers=(DramaboxBotHandler(),),
    )
    assert composed.registered_consumers() == ("dramabox_bot",)
    with pytest.raises(Conflict, match="frozen"):
        composed.register_handler(RecordingHandler())  # frozen by the composition helper

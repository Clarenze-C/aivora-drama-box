"""The bot fan-out handler (A6a §2; spec §8.1): intents only, no backfill.

Runs inside the dispatch transaction (the dispatcher passes the caller's ``tx``).
For a registered bot event it records the consumption and inserts exactly one
``notification_intents`` row per ``(event_id, channel)``; every other event type —
the ops edge records, A0's ``llm.cancel_requested``, A4's ``amendment.applied``,
A3's ``track.cancelled``/``track.rewound`` — is ignored, and an event dispatched
before this handler was registered is never sent (the dispatcher's no-backfill
rule: dispatched events are never re-fetched).

No payload validation happens here: a malformed payload must not poison the outbox
head (the event would stay pending forever). The sender classifies a render
failure as ``FAILED_PERMANENT('RENDER_INVALID')`` — nothing was sent, the defect
is deterministic, the intent stops visibly.
"""

from __future__ import annotations

from microdrama.contracts.events import DomainEvent
from microdrama.contracts.v3 import BOT_EVENT_TYPES
from microdrama.core.events import consume_once
from microdrama.persistence.db import Tx

#: The single delivery channel of phase A (spec §8.2–8.3: Telegram).
TELEGRAM_CHANNEL = "telegram"

BOT_CONSUMER = "dramabox_bot"


class DramaboxBotHandler:
    """``consumer_name='dramabox_bot'``: one PENDING intent per bot event per channel."""

    def __init__(self, *, channel: str = TELEGRAM_CHANNEL) -> None:
        self._channel = channel

    @property
    def consumer_name(self) -> str:
        return BOT_CONSUMER

    @property
    def channel(self) -> str:
        return self._channel

    def handles(self, event_type: str) -> bool:
        return event_type in BOT_EVENT_TYPES

    def handle(self, tx: Tx, event: DomainEvent) -> None:
        if not self.handles(event.event_type):
            return  # irrelevant types are ignored (ops edges included)
        first = consume_once(tx, BOT_CONSUMER, event.event_id)
        if not first:
            return  # a replay: the intent (and its effect) already happened
        tx.execute(
            "INSERT INTO notification_intents (id, event_id, channel, state) "
            "VALUES (gen_random_uuid(), %s, %s, 'PENDING') "
            "ON CONFLICT (event_id, channel) DO NOTHING",
            (event.event_id, self._channel),
        )

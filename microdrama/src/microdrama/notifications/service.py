"""The notification read surface (A6a §6): the dead-letter list A5's Home shows.

Read-only. The Home and recovery screens (A5) render these rows; A6a only
exposes the query — the dead letter is a visible stop, never a hidden one.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from microdrama.persistence.db import Database


@dataclass(frozen=True)
class DeadLetterView:
    """One stopped intent, everything the operator needs to see it and decide."""

    intent_id: UUID
    event_id: UUID
    event_type: str
    channel: str
    dead_letter_reason: str
    attempts_used: int
    ambiguous_retries_used: int
    possible_duplicate_used: bool
    last_error_kind: str | None
    created_at: datetime
    dead_lettered_at: datetime


def list_dead_letters(
    db: Database, *, channel: str = "telegram", limit: int = 100
) -> list[DeadLetterView]:
    """Every dead-lettered intent of the channel, newest stop first."""
    with db.transaction(readonly=True) as tx:
        rows = tx.fetchall(
            "SELECT i.id AS intent_id, i.event_id, e.event_type, i.channel, "
            "i.dead_letter_reason, i.attempts_used, i.ambiguous_retries_used, "
            "i.last_error_kind, i.created_at, i.dead_lettered_at, "
            "EXISTS (SELECT 1 FROM notification_attempts a WHERE a.intent_id = i.id "
            "        AND a.possible_duplicate) AS possible_duplicate_used "
            "FROM notification_intents i JOIN domain_events e ON e.event_id = i.event_id "
            "WHERE i.channel = %s AND i.state = 'DEAD_LETTER' "
            "ORDER BY i.dead_lettered_at DESC, i.created_at DESC LIMIT %s",
            (channel, limit),
        )
    return [
        DeadLetterView(
            intent_id=row["intent_id"],
            event_id=row["event_id"],
            event_type=row["event_type"],
            channel=row["channel"],
            dead_letter_reason=row["dead_letter_reason"],
            attempts_used=row["attempts_used"],
            ambiguous_retries_used=row["ambiguous_retries_used"],
            possible_duplicate_used=row["possible_duplicate_used"],
            last_error_kind=row["last_error_kind"],
            created_at=row["created_at"],
            dead_lettered_at=row["dead_lettered_at"],
        )
        for row in rows
    ]

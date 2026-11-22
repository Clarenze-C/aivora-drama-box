"""The notification sender (A6a §5–§6; spec §8.2–8.3): claim, send, outcome.

Per attempt, exactly three steps (spec §8.2): insert a uniquely numbered CLAIMED
attempt row and **commit**; call the transport **outside any transaction** (10 s
timeout); persist the outcome in one transaction. Concurrent senders never
double-send: the claim scan is ``FOR UPDATE SKIP LOCKED`` over ``state='PENDING'``
rows and flips the row to ``SENDING`` under a compare-and-set, so the second
sender's scan finds nothing to claim.

The outcome table is spec §8.3 verbatim: ok+message_id → DELIVERED; 429+retry_after
→ NOT_SENT with a persisted retry timestamp; other 4xx → FAILED_PERMANENT + dead
letter; 5xx/timeout/malformed (and an unfinished CLAIMED at recovery) → AMBIGUOUS,
which allows **one** ambiguous retry, counted globally per intent, then the intent
stops visibly (DEAD_LETTER). C2 (#475): after that ambiguity every later attempt
for the intent carries ``possible_duplicate=True`` until a definitive outcome —
the duplicate risk stays visible on each wire send. A refusal that never
reached the provider (``SendOutcome(consumes_attempt=False)``) records its
NOT_SENT attempt but consumes no delivery budget — the intent stays
deliverable indefinitely. The sender never sleeps
inside a transaction: every wait is process-side, reading persisted timestamps.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Any
from uuid import UUID

from microdrama.contracts.infra import Clock, IdGenerator
from microdrama.notifications.messages import (
    DEFAULT_DEEP_LINK_BASE,
    MessageRenderError,
    render_message,
)
from microdrama.notifications.transport import SendOutcome
from microdrama.persistence.db import Database

#: The send timeout (spec §8.2: 10 s, outside any transaction).
SEND_TIMEOUT_SECONDS = 10


@dataclass(frozen=True)
class ClaimedAttempt:
    """A durable claim: the attempt row exists and is CLAIMED before any send."""

    intent_id: UUID
    attempt_id: UUID
    attempt_no: int
    event_id: UUID
    event_type: str
    payload: dict[str, Any]
    possible_duplicate: bool


@dataclass(frozen=True)
class TickResult:
    recovered: int = 0
    dead_lettered: int = 0
    sent: int = 0


class NotificationSender:
    """The sender process's engine (a process, never a queue lane; spec §4)."""

    def __init__(
        self,
        db: Database,
        *,
        transport: Any,
        clock: Clock,
        ids: IdGenerator,
        channel: str = "telegram",
        send_timeout_s: int = SEND_TIMEOUT_SECONDS,
        max_attempts: int = 8,
        ambiguous_retry_delay_s: int = 60,
        claim_visibility_s: int = 60,
        deep_link_base: str | None = None,
    ) -> None:
        if claim_visibility_s <= send_timeout_s:
            # recovery must never steal an attempt from a live sender: the visibility
            # window has to outlast the send timeout plus its persistence margin
            raise ValueError("claim_visibility_s must exceed send_timeout_s")
        self._db = db
        self._transport = transport
        self._clock = clock
        self._ids = ids
        self._channel = channel
        self._max_attempts = max_attempts
        self._ambiguous_retry_delay_s = ambiguous_retry_delay_s
        self._claim_visibility_s = claim_visibility_s
        self._deep_link_base = deep_link_base

    # --- step 0: budgets and recovery ---------------------------------------------------------

    def sweep_exhausted(self, now: datetime) -> int:
        """Dead-letter PENDING intents whose bounded attempts are already used up."""
        with self._db.transaction() as tx:
            rows = tx.fetchall(
                "UPDATE notification_intents SET state='DEAD_LETTER', "
                "dead_letter_reason='ATTEMPTS_EXHAUSTED', dead_lettered_at=%s, updated_at=%s "
                "WHERE channel=%s AND state='PENDING' AND attempts_used >= %s "
                "RETURNING id",
                (now, now, self._channel, self._max_attempts),
            )
            return len(rows)

    def recovery_pass(self, now: datetime, *, visibility_s: int | None = None) -> int:
        """Unfinished CLAIMED attempts → AMBIGUOUS, then the intent per §8.3.

        A CLAIMED attempt older than the visibility window (default: longer than the
        send timeout, so a live sender is never stolen from) means the process died
        between claim and outcome — spec §8.3's last AMBIGUOUS row.
        """
        visibility = self._claim_visibility_s if visibility_s is None else visibility_s
        cutoff = datetime.fromtimestamp(now.timestamp() - visibility, tz=now.tzinfo)
        with self._db.transaction() as tx:
            rows = tx.fetchall(
                "SELECT a.id AS attempt_id, a.intent_id FROM notification_attempts a "
                "JOIN notification_intents i ON i.id = a.intent_id "
                "WHERE a.state='CLAIMED' AND a.outcome_at IS NULL AND a.claimed_at <= %s "
                "FOR UPDATE OF a",
                (cutoff,),
            )
            for row in rows:
                tx.execute(
                    "UPDATE notification_attempts SET state='AMBIGUOUS', "
                    "error_kind='UNFINISHED_AT_RECOVERY', outcome_at=%s "
                    "WHERE id=%s AND state='CLAIMED'",
                    (now, row["attempt_id"]),
                )
                self._apply_ambiguous(tx, row["intent_id"], now)
            return len(rows)

    # --- step 1: the claim ----------------------------------------------------------------------

    def claim_next(self, now: datetime) -> ClaimedAttempt | None:
        """Atomically claim the next due intent (concurrent senders never overlap)."""
        with self._db.transaction() as tx:
            row = tx.fetchone(
                "SELECT i.id AS intent_id, i.event_id, i.ambiguous_retries_used, e.event_type, "
                "e.payload FROM notification_intents i "
                "JOIN domain_events e ON e.event_id = i.event_id "
                "WHERE i.channel=%s AND i.state='PENDING' "
                "AND (i.next_attempt_at IS NULL OR i.next_attempt_at <= %s) "
                "ORDER BY i.next_attempt_at NULLS FIRST, i.created_at LIMIT 1 "
                "FOR UPDATE OF i SKIP LOCKED",
                (self._channel, now),
            )
            if row is None:
                return None
            # C2 (#475): after an ambiguity every later attempt stays flagged
            # until a definitive outcome — the original ambiguous send may
            # already have delivered, so an unflagged later attempt could
            # deliver a duplicate the operator cannot see. A 429's NOT_SENT is
            # not definitive (the intent returns to PENDING and is claimed
            # again); the retry COUNT stays capped per intent
            # (ambiguous_retries_used — a second ambiguity dead-letters).
            possible_duplicate = bool(row["ambiguous_retries_used"] >= 1)
            attempt_no = int(
                tx.fetchval(
                    "SELECT COALESCE(MAX(attempt_no), 0) + 1 FROM notification_attempts "
                    "WHERE intent_id=%s",
                    (row["intent_id"],),
                )
            )
            attempt_id = self._ids.new_id()
            tx.execute(
                "INSERT INTO notification_attempts (id, intent_id, attempt_no, state, "
                "possible_duplicate, claimed_at) VALUES (%s, %s, %s, 'CLAIMED', %s, %s)",
                (attempt_id, row["intent_id"], attempt_no, possible_duplicate, now),
            )
            updated = tx.fetchone(
                "UPDATE notification_intents SET state='SENDING', "
                "attempts_used = attempts_used + 1, updated_at=%s "
                "WHERE id=%s AND state='PENDING' RETURNING id",
                (now, row["intent_id"]),
            )
            if updated is None:  # the compare-and-set belt under SKIP LOCKED
                raise RuntimeError("intent left PENDING during claim; aborting")
            return ClaimedAttempt(
                intent_id=row["intent_id"],
                attempt_id=attempt_id,
                attempt_no=attempt_no,
                event_id=row["event_id"],
                event_type=row["event_type"],
                payload=row["payload"],
                possible_duplicate=possible_duplicate,
            )

    # --- step 2: the send (outside any transaction) ----------------------------------------------

    def send(self, claim: ClaimedAttempt) -> SendOutcome:
        """Render and send one claimed attempt. NEVER called inside a transaction.

        Normal exceptions become outcomes (timeout/connection → AMBIGUOUS); a
        ``BaseException`` escapes — no outcome row, which is exactly the boundary
        the recovery pass owns. A payload that cannot render is FAILED_PERMANENT
        (nothing was sent; the defect is deterministic).
        """
        try:
            message = render_message(
                claim.event_type,
                claim.payload,
                base_url=self._deep_link_base or DEFAULT_DEEP_LINK_BASE,
            )
        except MessageRenderError:
            return SendOutcome(
                kind="FAILED_PERMANENT", error_kind="RENDER_INVALID", error_detail=claim.event_type
            )
        try:
            return self._transport.send(
                message.text, message.deep_link, possible_duplicate=claim.possible_duplicate
            )
        except TimeoutError:
            return SendOutcome(kind="AMBIGUOUS", error_kind="TIMEOUT")
        except Exception as exc:  # connection errors, transport bugs: ambiguous, never lost
            return SendOutcome(
                kind="AMBIGUOUS", error_kind="TRANSPORT_ERROR", error_detail=str(exc)[:200]
            )

    # --- step 3: the outcome ----------------------------------------------------------------------

    def persist_outcome(self, claim: ClaimedAttempt, outcome: SendOutcome, now: datetime) -> None:
        with self._db.transaction() as tx:
            resolved = tx.fetchone(
                "UPDATE notification_attempts SET state=%s, provider_message_id=%s, "
                "error_kind=%s, error_detail=%s, retry_after_seconds=%s, sent_at=%s, outcome_at=%s "
                "WHERE id=%s AND state='CLAIMED' RETURNING id",
                (
                    outcome.kind,
                    outcome.message_id,
                    outcome.error_kind,
                    outcome.error_detail,
                    outcome.retry_after_seconds,
                    now,
                    now,
                    claim.attempt_id,
                ),
            )
            if resolved is None:
                self._apply_late_outcome(tx, claim, outcome, now)
                return
            if outcome.kind == "DELIVERED":
                # state-guarded: a late DELIVERED may already have made the intent
                # terminal while this attempt was CLAIMED — rewriting it would fire
                # the terminal trigger and wedge every later recovery pass
                tx.execute(
                    "UPDATE notification_intents SET state='DELIVERED', "
                    "delivered_message_id=%s, delivered_at=%s, next_attempt_at=NULL, "
                    "last_error_kind=NULL, updated_at=%s "
                    "WHERE id=%s AND state IN ('PENDING','SENDING')",
                    (outcome.message_id, now, now, claim.intent_id),
                )
            elif outcome.kind == "NOT_SENT":
                if outcome.consumes_attempt:
                    self._schedule_retry_or_dead_letter(
                        tx,
                        claim.intent_id,
                        now,
                        delay_s=outcome.retry_after_seconds or 0,
                        reason="ATTEMPTS_EXHAUSTED",
                        error_kind="RATE_LIMITED",
                    )
                else:
                    self._defer_refusal(tx, claim.intent_id, now, outcome)
            elif outcome.kind == "FAILED_PERMANENT":
                self._dead_letter(tx, claim.intent_id, now, "PERMANENT_4XX", outcome.error_kind)
            else:  # AMBIGUOUS
                self._apply_ambiguous(tx, claim.intent_id, now, error_kind=outcome.error_kind)

    # --- the tick and the loop ----------------------------------------------------------------------

    def tick(self, now: datetime | None = None, *, batch: int = 50) -> TickResult:
        """sweep exhausted budgets → recovery pass → claim → send → persist.

        Unless the caller pinned ``now`` (tests do), each claim and each outcome
        persistence reads the clock again: a batch must not reuse one timestamp,
        or a slow send backdates every later claim and every retry deadline (a
        429's ``retry_after`` would elapse early and recovery could steal live
        attempts).
        """
        moment = now if now is not None else self._clock.now()
        dead_lettered = self.sweep_exhausted(moment)
        recovered = self.recovery_pass(moment)
        sent = 0
        while sent < batch:
            claim_moment = now if now is not None else self._clock.now()
            claim = self.claim_next(claim_moment)
            if claim is None:
                break
            outcome = self.send(claim)
            outcome_moment = now if now is not None else self._clock.now()
            self.persist_outcome(claim, outcome, outcome_moment)
            sent += 1
        return TickResult(recovered=recovered, dead_lettered=dead_lettered, sent=sent)

    def run(
        self,
        *,
        interval_s: float,
        sleep_fn: Callable[[float], None] | None = None,
        should_run=lambda: True,
    ) -> None:
        """The process loop: the wait is process-side, never inside a transaction.

        The default sleep is a real :func:`time.sleep`, resolved at call time: a
        caller that injects no sleep function (the CLI never does) still honours
        the interval instead of busy-looping database transactions.
        """
        wait = sleep_fn if sleep_fn is not None else time.sleep
        while should_run():
            self.tick()
            wait(interval_s)

    # --- intent transitions ----------------------------------------------------------------------

    def _apply_ambiguous(
        self, tx, intent_id: UUID, now: datetime, *, error_kind: str | None = None
    ):
        """The AMBIGUOUS row of §8.3: one flagged retry, then the visible stop."""
        row = tx.fetchone(
            "SELECT ambiguous_retries_used FROM notification_intents WHERE id=%s FOR UPDATE",
            (intent_id,),
        )
        if row is None:
            return
        if row["ambiguous_retries_used"] >= 1:
            self._dead_letter(tx, intent_id, now, "AMBIGUOUS_RETRY_EXHAUSTED", error_kind)
            return
        retry_at = datetime.fromtimestamp(
            now.timestamp() + self._ambiguous_retry_delay_s, tz=now.tzinfo
        )
        tx.execute(
            "UPDATE notification_intents SET state='PENDING', ambiguous_retries_used=1, "
            "next_attempt_at=%s, last_error_kind=%s, updated_at=%s WHERE id=%s "
            "AND state IN ('SENDING','PENDING')",
            (retry_at, error_kind or "AMBIGUOUS", now, intent_id),
        )

    def _schedule_retry_or_dead_letter(
        self, tx, intent_id: UUID, now: datetime, *, delay_s: int, reason: str, error_kind: str
    ):
        row = tx.fetchone(
            "SELECT attempts_used FROM notification_intents WHERE id=%s FOR UPDATE", (intent_id,)
        )
        if row is None:
            return
        if row["attempts_used"] >= self._max_attempts:
            self._dead_letter(tx, intent_id, now, reason, error_kind)
            return
        retry_at = datetime.fromtimestamp(now.timestamp() + delay_s, tz=now.tzinfo)
        # state-guarded: a terminal intent (a late DELIVERED) is never rescheduled
        tx.execute(
            "UPDATE notification_intents SET state='PENDING', next_attempt_at=%s, "
            "last_error_kind=%s, updated_at=%s WHERE id=%s AND state IN ('PENDING','SENDING')",
            (retry_at, error_kind, now, intent_id),
        )

    def _defer_refusal(self, tx, intent_id: UUID, now: datetime, outcome: SendOutcome) -> None:
        """A refusal that never reached the provider (``consumes_attempt=False``).

        The attempt row above is the truthful record (NOT_SENT, nothing was
        sent), but the claim's budget increment is undone: the intent returns
        to PENDING, deferred to the outcome's retry time, so a refusal held for
        hours never reaches ATTEMPTS_EXHAUSTED — the intent delivers once the
        refusal clears. Only the claiming sender is here (the claim flipped the
        intent to SENDING), so the decrement removes exactly that increment
        and ``attempts_used`` never drops below its pre-claim value.
        """
        retry_at = datetime.fromtimestamp(
            now.timestamp() + (outcome.retry_after_seconds or 0), tz=now.tzinfo
        )
        # state-guarded: a terminal intent (a late DELIVERED) is never rescheduled
        tx.execute(
            "UPDATE notification_intents SET state='PENDING', "
            "attempts_used = attempts_used - 1, next_attempt_at=%s, last_error_kind=%s, "
            "updated_at=%s WHERE id=%s AND state IN ('PENDING','SENDING')",
            (retry_at, outcome.error_kind, now, intent_id),
        )

    def _dead_letter(self, tx, intent_id: UUID, now: datetime, reason: str, error_kind: str | None):
        # state-guarded: a terminal intent is never rewritten by any writer — an
        # intent already DELIVERED by a late outcome is not dead-lettered because
        # a stale attempt was later found unfinished at recovery
        tx.execute(
            "UPDATE notification_intents SET state='DEAD_LETTER', dead_letter_reason=%s, "
            "dead_lettered_at=%s, next_attempt_at=NULL, last_error_kind=%s, updated_at=%s "
            "WHERE id=%s AND state IN ('PENDING','SENDING')",
            (reason, now, error_kind, now, intent_id),
        )

    def _apply_late_outcome(self, tx, claim: ClaimedAttempt, outcome: SendOutcome, now: datetime):
        """A stalled sender woke after recovery resolved its attempt.

        The attempt row is final, so the late result reaches the intent only: a
        late DELIVERED rescues it (the flagged retry, if it fired, stays flagged —
        the duplicate stays visible); anything else is recorded and dropped.
        """
        if outcome.kind == "DELIVERED":
            tx.execute(
                "UPDATE notification_intents SET state='DELIVERED', delivered_message_id=%s, "
                "delivered_at=%s, next_attempt_at=NULL, updated_at=%s "
                "WHERE id=%s AND state IN ('PENDING','SENDING')",
                (outcome.message_id, now, now, claim.intent_id),
            )
        else:
            tx.execute(
                "UPDATE notification_intents SET last_error_kind='LATE_OUTCOME_DROPPED', "
                "updated_at=%s WHERE id=%s AND state IN ('PENDING','SENDING')",
                (now, claim.intent_id),
            )

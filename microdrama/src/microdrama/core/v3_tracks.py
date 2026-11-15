"""The V3 track commands (A1 §6): activations, advancement, availability.

``TrackService`` owns the §6 command table's A1 rows — ``open_gate`` /
``supersede_gate`` / ``advance_planning`` mechanisms and the availability boundary
(AR-6): every command whose dependencies have not shipped (A2's account-backed
creation, A3's cancellation/fencing, B's extensions, F's production/release edges)
returns ``NotAvailable`` BEFORE any write. Gate-edge advancement outside a decision
transaction proves the gate's ``DECIDED`` event (``v3_require_gate_approval``).

``open_gate`` admission (§8, N1R-9): a wait opens only after zero live exposure plus
full resolution of every prior lease in scope — a verified shutdown of its own, a
transfer whose final holder's stop is verified, or a durably proven no-create. Only
an unverified shutdown of a potentially created pod blocks; transferred history and
proven no-create never do.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any
from uuid import UUID

from microdrama.contracts.enums import GateType
from microdrama.contracts.errors import (
    GateNotReady,
    InvalidTransition,
    NotAvailable,
    NotFound,
    StaleRevision,
)
from microdrama.core.events import append_event
from microdrama.core.v3_gates import (
    v3_require_gate_approval,
)
from microdrama.persistence.db import Database, Tx, insert_row

PLANNING_STATES = (
    "IDEA",
    "PROPOSED",
    "LOCKED",
    "BIBLE",
    "PLANNED",
    "STORY_LOCKED",
    "CASTING",
    "CAST_LOCKED",
)
PRODUCTION_STATES = (
    "PLANNED",
    "DIRECTED",
    "RENDERING",
    "EDITING",
    "DRAFTING",
    "AWAITING_REVIEW",
    "APPROVED",
)
SEASON_RELEASE_STATES = (
    "NOT_SCHEDULED",
    "CALENDAR_PROPOSED",
    "LAUNCH_APPROVED",
    "RELEASING",
    "COMPLETE",
)
EPISODE_RELEASE_STATES = ("UNSCHEDULED", "SCHEDULED", "PUBLISHING", "PUBLISHED_VERIFIED")

# Master planning edges (master §2.2). The three gate edges are authorised inside
# the deciding transaction (§5 step 8) or, for a standalone advance, through the
# DECIDED-event proof; every other edge listed here is the vocabulary ONLY —
# §6 makes each NOT_AVAILABLE until its phase ships (A1V-10).
PLANNING_EDGES: dict[str, str] = {
    "IDEA": "PROPOSED",
    "LOCKED": "BIBLE",
    "BIBLE": "PLANNED",
    "STORY_LOCKED": "CASTING",
}
# Plain master edges available NOW: each activates with its phase (A2's
# season/episode creation, B+'s planning handlers); A1 ships none — the
# advancement mechanism is A1's, the edges are not.
AVAILABLE_PLANNING_EDGES: dict[str, str] = {}
# Gate edges: target state -> the gate whose DECIDED event authorises the hop.
PLANNING_GATE_EDGES: dict[str, GateType] = {
    "LOCKED": GateType.SEASON_CONCEPT,
    "STORY_LOCKED": GateType.STORY_LOCK,
    "CAST_LOCKED": GateType.CAST_LOCK,
}
# Gate-edge sources: target state -> the only state the gate edge leaves.
_GATE_EDGE_SOURCES: dict[str, str] = {
    "LOCKED": "PROPOSED",
    "STORY_LOCKED": "PLANNED",
    "CAST_LOCKED": "CASTING",
}
# A1 ships no production/release edges: each activates with its phase (B/C/D/E/F).
AVAILABLE_PRODUCTION_EDGES: dict[str, str] = {}
AVAILABLE_SEASON_RELEASE_EDGES: dict[str, str] = {}
AVAILABLE_EPISODE_RELEASE_EDGES: dict[str, str] = {}

# AR-6: commands whose dependencies have not shipped.
_UNAVAILABLE = {
    "create_v3_season": "account-backed season creation ships with A2",
    "create_v3_episodes": "account-backed episode creation ships with A2",
    "cancel_season": "cancellation and fencing ship with A3",
    "cancel_episode": "cancellation and fencing ship with A3",
    "rewind_for_amendment": "the amendment coordinator ships with A3/A4",
    "create_extension": "extension planning ships with phase B",
}


# --- lease resolution (§8, N1R-9) --------------------------------------------------------------


def season_live_lease_count(tx: Tx, season_id: UUID) -> int:
    """Live leases across every episode of the season (the §8 season-scope arm)."""
    row = tx.fetchone(
        "SELECT count(*) AS n FROM pod_leases l "
        "JOIN episodes e ON e.id = l.owner_episode_id "
        "WHERE e.season_id = %s AND l.lease_state IN ('CLAIMED', 'ACTIVE', 'TRANSFERRING')",
        (season_id,),
    )
    return int(row["n"]) if row else 0


def _final_holder_stop_verified(tx: Tx, lease_id: UUID) -> bool:
    """Follow the transfer chain to its final holder; True iff its stop is verified.

    A transferred-away lease deliberately has no verified stop of its own — its
    compute window closed at the transfer instant; ownership of termination follows
    the chain to the final holder (T045 R8/G16).
    """
    current = lease_id
    seen: set[UUID] = set()
    while True:
        row = tx.fetchone("SELECT id, stop_verified_at FROM pod_leases WHERE id = %s", (current,))
        if row is None:
            return False
        if row["stop_verified_at"] is not None:
            return True
        successor = tx.fetchval("SELECT id FROM pod_leases WHERE transferred_from = %s", (current,))
        if successor is None or successor in seen:
            return False
        seen.add(successor)
        current = successor


def scope_leases_resolved(
    tx: Tx,
    *,
    season_id: UUID,
    episode_id: UUID | None = None,
    extension_id: UUID | None = None,
) -> None:
    """Refuse unless the scope has zero live leases and every prior lease is resolved.

    Resolved means exactly one of: a verified shutdown of its own; transferred away
    with the final holder's stop verified; durably proven no-create (no pod was ever
    requested or recorded). Only an unverified shutdown of a potentially created pod
    blocks.

    A1V-5: an EXTENSION scope resolves through its COMPLETE episode range — every
    episode between the extension's start and end, never just the first one.
    """
    if episode_id is not None:
        scope_filter, params = "e.id = %s", (episode_id,)
    elif extension_id is not None:
        scope_filter, params = (
            "e.season_id = %s AND e.episode_number BETWEEN "
            "(SELECT episode_start FROM season_extensions WHERE id = %s) "
            "AND (SELECT episode_end FROM season_extensions WHERE id = %s)",
            (season_id, extension_id, extension_id),
        )
    else:
        scope_filter, params = "e.season_id = %s", (season_id,)
    live_row = tx.fetchone(
        "SELECT count(*) AS n FROM pod_leases l "
        "JOIN episodes e ON e.id = l.owner_episode_id "
        f"WHERE {scope_filter} AND l.lease_state IN ('CLAIMED', 'ACTIVE', 'TRANSFERRING')",
        params,
    )
    if live_row and int(live_row["n"]) > 0:
        raise GateNotReady(
            "a gate opens only with zero live GPU exposure in scope",
            live_leases=int(live_row["n"]),
        )

    rows = tx.fetchall(
        "SELECT l.* FROM pod_leases l JOIN episodes e ON e.id = l.owner_episode_id "
        f"WHERE {scope_filter}",
        params,
    )
    for lease in rows:
        if lease["stop_verified_at"] is not None:
            continue  # (i) a verified shutdown of its own
        if lease["create_requested_at"] is None and lease["pod_id"] is None:
            continue  # (iii) durably proven no-create
        if _final_holder_stop_verified(tx, lease["id"]):
            continue  # (ii) transferred away; the final holder's stop is verified
        raise GateNotReady(
            "a prior lease in scope has an unverified shutdown of a potentially "
            "created pod; resolve it before opening a gate",
            lease_id=str(lease["id"]),
        )


def _lock_season_track(tx: Tx, season_id: UUID) -> dict[str, Any]:
    row = tx.fetchone("SELECT * FROM season_tracks WHERE season_id = %s FOR UPDATE", (season_id,))
    if row is None:
        raise GateNotReady("the season has no workflow track yet")
    return dict(row)


def _lock_extension(tx: Tx, season_id: UUID, extension_id: UUID) -> dict[str, Any]:
    _lock_season_track(tx, season_id)
    row = tx.fetchone("SELECT * FROM season_extensions WHERE id = %s FOR UPDATE", (extension_id,))
    if row is None:
        raise NotFound(f"extension {extension_id} not found")
    if str(row["season_id"]) != str(season_id):
        raise NotFound(f"extension {extension_id} not found")
    return dict(row)


class TrackService:
    """The §6 command table's A1 rows. Every method joins the caller's transaction."""

    def __init__(self, db: Database, *, clock: Any, ids: Any) -> None:
        self._db = db
        self._clock = clock
        self._ids = ids

    # --- gate activations (§6 rows 3-4) ------------------------------------------------------

    def open_gate(
        self,
        tx: Tx,
        *,
        gate: GateType,
        season_id: UUID,
        episode_id: UUID | None = None,
        extension_id: UUID | None = None,
        binding_sha256: str,
        principal: Any = None,
        opened_by_job: UUID | None = None,
        now: datetime | None = None,
        correlation_id: UUID | None = None,
    ) -> UUID:
        """Open (or idempotently return) the scope's open activation for this gate.

        Locks the scope's track rows FOR UPDATE first (§6 #2/#3), re-checks the §8
        admission predicate (zero live exposure + full resolution, N1R-9) and that no
        activation is open for the (gate, scope) — an already-open activation is
        returned, never duplicated.
        """
        instant = now or self._clock.now()
        correlation = correlation_id or self._ids.new_id()
        track = (
            _lock_extension(tx, season_id, extension_id)
            if extension_id is not None
            else _lock_season_track(tx, season_id)
        )
        if episode_id is not None:
            episode_track = tx.fetchone(
                "SELECT * FROM episode_tracks WHERE episode_id = %s FOR UPDATE",
                (episode_id,),
            )
            if episode_track is None:
                raise GateNotReady("the episode has no workflow track yet")
            track = dict(episode_track)

        # §8 admission (N1R-9): the scope's episode leases must be fully resolved.
        # An extension scope resolves through its COMPLETE episode range (A1V-5).
        scope_leases_resolved(
            tx, season_id=season_id, episode_id=episode_id, extension_id=extension_id
        )

        existing = tx.fetchone(
            "SELECT a.id FROM gate_activations a "
            "WHERE a.gate_type = %s AND a.season_id = %s "
            "AND a.episode_id IS NOT DISTINCT FROM %s "
            "AND a.extension_id IS NOT DISTINCT FROM %s "
            "AND NOT EXISTS (SELECT 1 FROM gate_activation_events e WHERE e.activation_id = a.id)",
            (gate.value, season_id, episode_id, extension_id),
        )
        if existing is not None:
            return existing["id"]  # idempotent under the track lock

        # Season-scope waits stop new leases anywhere in the season (N1R-8): a
        # season gate opens only when the whole season's exposure is resolved. An
        # extension gate resolves through its range only (A1V-5).
        if episode_id is None and extension_id is None:
            season_live = season_live_lease_count(tx, season_id)
            if season_live:
                raise GateNotReady(
                    "a season gate opens only with zero live GPU exposure in the season",
                    live_leases=season_live,
                )

        activation_id = self._ids.new_id()
        insert_row(
            tx,
            "gate_activations",
            {
                "id": activation_id,
                "gate_type": gate.value,
                "season_id": season_id,
                "episode_id": episode_id,
                "extension_id": extension_id,
                "binding_sha256": binding_sha256,
                "content_revision": int(track["content_revision"]),
                "decision_revision": int(track["revision"]),
                "opened_by_job": opened_by_job,
            },
            returning="id",
        )
        append_event(
            tx,
            aggregate_type="season",
            aggregate_id=season_id,
            event_type="gate.opened",
            payload={
                "activation_id": str(activation_id),
                "gate": gate.value,
                "episode_id": str(episode_id) if episode_id else None,
                "extension_id": str(extension_id) if extension_id else None,
                "binding_sha256": binding_sha256,
                "content_revision": int(track["content_revision"]),
                "decision_revision": int(track["revision"]),
            },
            correlation_id=correlation,
            occurred_at=instant,
        )
        return activation_id

    def supersede_gate(
        self,
        tx: Tx,
        *,
        activation_id: UUID,
        successor_activation_id: UUID | None = None,
        now: datetime | None = None,
        correlation_id: UUID | None = None,
    ) -> None:
        """Append the SUPERSEDED event closing the activation — no approval fabricated
        (N1-5). Idempotent through gate_activation_events' UNIQUE(activation_id)."""
        instant = now or self._clock.now()
        correlation = correlation_id or self._ids.new_id()
        # A1V-2 (§9 lock order): the activation's scope identifiers are immutable
        # (N1-5) — read them WITHOUT locking, acquire the ordered track locks
        # (§6 #2: season, then #3: episode/extension), and only then lock the leaf
        # activation row and revalidate it. Decision transactions insert
        # gate_activation_events (FK locks on this row) while holding the track
        # locks — locking the activation first inverts that order.
        scope = tx.fetchone(
            "SELECT season_id, episode_id, extension_id FROM gate_activations WHERE id = %s",
            (activation_id,),
        )
        if scope is None:
            raise NotFound(f"activation {activation_id} not found")
        _lock_season_track(tx, scope["season_id"])
        if scope["extension_id"] is not None:
            locked_extension = tx.fetchone(
                "SELECT id FROM season_extensions WHERE id = %s FOR UPDATE",
                (scope["extension_id"],),
            )
            if locked_extension is None:
                raise NotFound(f"extension {scope['extension_id']} not found")
        if scope["episode_id"] is not None:
            episode_track = tx.fetchone(
                "SELECT * FROM episode_tracks WHERE episode_id = %s FOR UPDATE",
                (scope["episode_id"],),
            )
            if episode_track is None:
                raise GateNotReady("the episode has no workflow track yet")
        activation = tx.fetchone(
            "SELECT * FROM gate_activations WHERE id = %s FOR UPDATE", (activation_id,)
        )
        if activation is None:
            raise NotFound(f"activation {activation_id} not found")
        already = tx.fetchval(
            "SELECT id FROM gate_activation_events WHERE activation_id = %s", (activation_id,)
        )
        if already is not None:
            return  # idempotent: the activation is already closed
        insert_row(
            tx,
            "gate_activation_events",
            {
                "id": self._ids.new_id(),
                "activation_id": activation_id,
                "kind": "SUPERSEDED",
                "approval_event_id": None,
                "successor_activation_id": successor_activation_id,
            },
            returning="id",
        )
        append_event(
            tx,
            aggregate_type="season",
            aggregate_id=activation["season_id"],
            event_type="gate.superseded",
            payload={
                "activation_id": str(activation_id),
                "gate": activation["gate_type"],
                "successor_activation_id": (
                    str(successor_activation_id) if successor_activation_id else None
                ),
            },
            correlation_id=correlation,
            occurred_at=instant,
        )

    # --- advancement (§6 rows 5-7) ------------------------------------------------------------

    def advance_planning(
        self,
        tx: Tx,
        *,
        season_id: UUID,
        to: str,
        extension_id: UUID | None = None,
        expected_revision: int,
        principal: Any = None,
        now: datetime | None = None,
        correlation_id: UUID | None = None,
    ) -> int:
        """Advance the planning track one master edge; gate edges prove their DECIDED
        event (§6). Returns the new revision."""
        instant = now or self._clock.now()
        correlation = correlation_id or self._ids.new_id()
        track = (
            _lock_extension(tx, season_id, extension_id)
            if extension_id is not None
            else _lock_season_track(tx, season_id)
        )
        current = track["planning_state"]
        if current == to:
            raise InvalidTransition(f"planning is already {to}", state=current)
        if to in PLANNING_GATE_EDGES:
            if _GATE_EDGE_SOURCES[to] != current:
                raise InvalidTransition(
                    f"planning is {current}; the {to} gate edge leaves {_GATE_EDGE_SOURCES[to]}",
                    state=current,
                )
            # A standalone gate-edge advance proves the gate's DECIDED event is the
            # scope's latest terminal activation fact.
            v3_require_gate_approval(
                tx, gate=PLANNING_GATE_EDGES[to], season_id=season_id, extension_id=extension_id
            )
        elif AVAILABLE_PLANNING_EDGES.get(current) != to:
            if PLANNING_EDGES.get(current) == to:
                # A real master edge whose phase has not shipped (A1V-10, AR-6):
                # NOT_AVAILABLE before any write — never a silent advance.
                raise NotAvailable(
                    f"the {current} -> {to} planning edge ships with its phase; "
                    "no phase handler is available yet",
                    command="advance_planning",
                )
            raise InvalidTransition(
                f"planning is {current}; {to} is not an available edge from it",
                state=current,
            )
        if int(track["revision"]) != expected_revision:
            raise StaleRevision(
                f"planning track is at revision {track['revision']}, command expected "
                f"{expected_revision}",
                current_revision=int(track["revision"]),
            )
        return self._write_planning(
            tx, track, to, extension_id=extension_id, now=instant, correlation_id=correlation
        )

    def _write_planning(
        self,
        tx: Tx,
        track: dict[str, Any],
        to: str,
        *,
        extension_id: UUID | None,
        now: datetime,
        correlation_id: UUID,
    ) -> int:
        revision = int(track["revision"]) + 1
        if extension_id is not None:
            tx.execute(
                "UPDATE season_extensions SET planning_state = %s, revision = %s, "
                "updated_at = %s WHERE id = %s",
                (to, revision, now, track["id"]),
            )
        else:
            tx.execute(
                "UPDATE season_tracks SET planning_state = %s, revision = %s, "
                "updated_at = %s WHERE id = %s",
                (to, revision, now, track["id"]),
            )
        append_event(
            tx,
            aggregate_type="season",
            aggregate_id=track["season_id"],
            event_type="track.advanced",
            payload={
                "track": "planning",
                "from": track["planning_state"],
                "to": to,
                "extension_id": str(extension_id) if extension_id else None,
                "revision": revision,
            },
            correlation_id=correlation_id,
            occurred_at=now,
        )
        return revision

    def advance_planning_for_decision(
        self,
        tx: Tx,
        *,
        season_id: UUID,
        to: str,
        extension_id: UUID | None = None,
        now: datetime,
        correlation_id: UUID,
    ) -> str:
        """The §5 step-8 arm: an authorised gate-edge transition INSIDE the deciding
        transaction (the DECIDED event is being appended by this very transaction, so
        no separate proof is taken).

        A1V-3 (fix round 1): this writes the planning STATE only — the decision
        transaction's single revision writer (``finalize_scope_revision``, §5 step
        9) advances the revision and the content fence and appends the decision's
        ``track.advanced`` event. Neither the recorder nor the handler bumps the
        revision (N1-7, ruling 3). Returns the target state.
        """
        del correlation_id  # the decision's correlation reaches the step-9 event
        track = (
            _lock_extension(tx, season_id, extension_id)
            if extension_id is not None
            else _lock_season_track(tx, season_id)
        )
        current = track["planning_state"]
        if to not in PLANNING_GATE_EDGES or _GATE_EDGE_SOURCES[to] != current:
            raise InvalidTransition(
                f"the {current} → {to} hop is not an authorised gate edge", state=current
            )
        if extension_id is not None:
            tx.execute(
                "UPDATE season_extensions SET planning_state = %s, updated_at = %s WHERE id = %s",
                (to, now, track["id"]),
            )
        else:
            tx.execute(
                "UPDATE season_tracks SET planning_state = %s, updated_at = %s WHERE id = %s",
                (to, now, track["id"]),
            )
        return to

    def advance_production(
        self,
        tx: Tx,
        *,
        episode_id: UUID,
        to: str,
        expected_revision: int,
        now: datetime | None = None,
        correlation_id: UUID | None = None,
    ) -> int:
        """Mechanism (A1); every edge activates with its phase (B/C/D/E) — unavailable
        edges refuse ``NotAvailable`` before any write."""
        instant = now or self._clock.now()
        correlation = correlation_id or self._ids.new_id()
        episode = tx.fetchone("SELECT season_id FROM episodes WHERE id = %s", (episode_id,))
        if episode is None:
            raise NotFound(f"episode {episode_id} not found")
        season_track = _lock_season_track(tx, episode["season_id"])
        track = tx.fetchone(
            "SELECT * FROM episode_tracks WHERE episode_id = %s FOR UPDATE", (episode_id,)
        )
        if track is None:
            raise GateNotReady("the episode has no workflow track yet")
        current = track["production_state"]
        if AVAILABLE_PRODUCTION_EDGES.get(current) != to:
            raise NotAvailable(
                f"the {current} → {to} production edge activates with its phase",
                state=current,
            )
        if int(track["revision"]) != expected_revision:
            raise StaleRevision(
                f"production track is at revision {track['revision']}, command expected "
                f"{expected_revision}",
                current_revision=int(track["revision"]),
            )
        del season_track
        revision = int(track["revision"]) + 1
        tx.execute(
            "UPDATE episode_tracks SET production_state = %s, revision = %s, "
            "updated_at = %s WHERE id = %s",
            (to, revision, instant, track["id"]),
        )
        append_event(
            tx,
            aggregate_type="episode",
            aggregate_id=episode_id,
            event_type="track.advanced",
            payload={"track": "production", "from": current, "to": to, "revision": revision},
            correlation_id=correlation,
            occurred_at=instant,
        )
        return revision

    def advance_release(
        self,
        tx: Tx,
        *,
        season_id: UUID,
        to: str,
        episode_id: UUID | None = None,
        expected_revision: int,
        now: datetime | None = None,
        correlation_id: UUID | None = None,
    ) -> int:
        """Mechanism (A1); every edge activates with phase F — unavailable edges refuse
        ``NotAvailable`` before any write."""
        instant = now or self._clock.now()
        correlation = correlation_id or self._ids.new_id()
        if episode_id is not None:
            episode = tx.fetchone("SELECT season_id FROM episodes WHERE id = %s", (episode_id,))
            if episode is None:
                raise NotFound(f"episode {episode_id} not found")
            _lock_season_track(tx, episode["season_id"])
            track = tx.fetchone(
                "SELECT * FROM episode_tracks WHERE episode_id = %s FOR UPDATE",
                (episode_id,),
            )
            if track is None:
                raise GateNotReady("the episode has no workflow track yet")
            current = track["release_state"]
            if AVAILABLE_EPISODE_RELEASE_EDGES.get(current) != to:
                raise NotAvailable(
                    f"the {current} → {to} episode release edge activates with phase F",
                    state=current,
                )
            table, row_id = "episode_tracks", track["id"]
            aggregate = episode_id
            aggregate_type = "episode"
        else:
            track = _lock_season_track(tx, season_id)
            current = track["release_state"]
            if AVAILABLE_SEASON_RELEASE_EDGES.get(current) != to:
                raise NotAvailable(
                    f"the {current} → {to} season release edge activates with phase F",
                    state=current,
                )
            table, row_id = "season_tracks", track["id"]
            aggregate = season_id
            aggregate_type = "season"
        if int(track["revision"]) != expected_revision:
            raise StaleRevision(
                f"release track is at revision {track['revision']}, command expected "
                f"{expected_revision}",
                current_revision=int(track["revision"]),
            )
        revision = int(track["revision"]) + 1
        tx.execute(
            f"UPDATE {table} SET release_state = %s, revision = %s, updated_at = %s WHERE id = %s",
            (to, revision, instant, row_id),
        )
        append_event(
            tx,
            aggregate_type=aggregate_type,
            aggregate_id=aggregate,
            event_type="track.advanced",
            payload={
                "track": "release",
                "from": current,
                "to": to,
                "episode_id": str(episode_id) if episode_id else None,
                "revision": revision,
            },
            correlation_id=correlation,
            occurred_at=instant,
        )
        return revision

    # --- AR-6: commands whose dependencies have not shipped -----------------------------------

    def create_v3_season(self, *_args: Any, **_kwargs: Any) -> None:
        raise NotAvailable(_UNAVAILABLE["create_v3_season"])

    def create_v3_episodes(self, *_args: Any, **_kwargs: Any) -> None:
        raise NotAvailable(_UNAVAILABLE["create_v3_episodes"])

    def cancel_season(self, *_args: Any, **_kwargs: Any) -> None:
        raise NotAvailable(_UNAVAILABLE["cancel_season"])

    def cancel_episode(self, *_args: Any, **_kwargs: Any) -> None:
        raise NotAvailable(_UNAVAILABLE["cancel_episode"])

    def rewind_for_amendment(self, *_args: Any, **_kwargs: Any) -> None:
        raise NotAvailable(_UNAVAILABLE["rewind_for_amendment"])

    def create_extension(self, *_args: Any, **_kwargs: Any) -> None:
        raise NotAvailable(_UNAVAILABLE["create_extension"])


def track_waits(
    tx: Tx,
    *,
    season_id: UUID,
    track: str,
    episode_id: UUID | None = None,
    extension_id: UUID | None = None,
) -> list[dict[str, Any]]:
    """The scope's current waits, read from the 0031 view (spec §3, AR-4).

    Operation rows carry ``operation_id`` only; the operation's job is joined here for
    display (N1-11). A dismissal only marks ``dismissed`` — nothing is completed.
    """
    rows = tx.fetchall(
        "SELECT * FROM track_waits WHERE season_id = %s AND track = %s "
        "AND (%s::uuid IS NULL OR episode_id = %s) "
        "AND (%s::uuid IS NULL OR extension_id = %s) "
        "ORDER BY effective_at NULLS LAST, job_id, operation_id",
        (season_id, track, episode_id, episode_id, extension_id, extension_id),
    )
    out: list[dict[str, Any]] = []
    for row in rows:
        item = dict(row)
        if row["operation_id"] is not None and row["job_id"] is None:
            item["display_job_id"] = tx.fetchval(
                "SELECT job_id FROM provider_operations WHERE id = %s", (row["operation_id"],)
            )
        out.append(item)
    return out


def dismiss_alert(
    tx: Tx,
    *,
    season_id: UUID,
    track: str,
    alert_kind: str,
    actor_owner_id: UUID,
    actor_session_id: UUID,
    episode_id: UUID | None = None,
    extension_id: UUID | None = None,
    subject_job_id: UUID | None = None,
    subject_operation_id: UUID | None = None,
    reason: str | None = None,
    ids: Any = None,
) -> UUID:
    """Record one alert dismissal — visibility only, never completion (AR-4).

    The canonical subject representation (N1-11/N1R-6): an operation dismissal stores
    NULL ``subject_job_id`` (a supplied context is dropped, never persisted); job
    dismissals key on the job; scope dismissals on neither. Extension scope is part
    of every key.
    """
    if subject_operation_id is not None:
        subject_job_id = None  # canonical: display context is derived, never stored
    existing = tx.fetchval(
        "SELECT id FROM alert_dismissals WHERE season_id = %s AND track = %s "
        "AND alert_kind = %s AND episode_id IS NOT DISTINCT FROM %s "
        "AND extension_id IS NOT DISTINCT FROM %s "
        "AND subject_job_id IS NOT DISTINCT FROM %s "
        "AND subject_operation_id IS NOT DISTINCT FROM %s",
        (
            season_id,
            track,
            alert_kind,
            episode_id,
            extension_id,
            subject_job_id,
            subject_operation_id,
        ),
    )
    if existing is not None:
        return existing  # idempotent per subject; the unique index is the race backstop
    dismissal_id = ids.new_id() if ids is not None else uuid.uuid4()
    insert_row(
        tx,
        "alert_dismissals",
        {
            "id": dismissal_id,
            "season_id": season_id,
            "episode_id": episode_id,
            "extension_id": extension_id,
            "track": track,
            "alert_kind": alert_kind,
            "subject_job_id": subject_job_id,
            "subject_operation_id": subject_operation_id,
            "actor_owner_id": actor_owner_id,
            "actor_session_id": actor_session_id,
            "reason": reason,
        },
        returning="id",
    )
    return dismissal_id


__all__ = [
    "AVAILABLE_EPISODE_RELEASE_EDGES",
    "AVAILABLE_PRODUCTION_EDGES",
    "AVAILABLE_SEASON_RELEASE_EDGES",
    "EPISODE_RELEASE_STATES",
    "PLANNING_EDGES",
    "PLANNING_GATE_EDGES",
    "PLANNING_STATES",
    "PRODUCTION_STATES",
    "SEASON_RELEASE_STATES",
    "TrackService",
    "dismiss_alert",
    "season_live_lease_count",
    "scope_leases_resolved",
    "track_waits",
]

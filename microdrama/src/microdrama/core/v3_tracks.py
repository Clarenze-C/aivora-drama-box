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
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import Any
from uuid import UUID

from microdrama.contracts.enums import GateType
from microdrama.contracts.errors import (
    Conflict,
    GateNotReady,
    InvalidTransition,
    NotAvailable,
    NotFound,
    SchemaInvalid,
    StaleRevision,
)
from microdrama.contracts.season import CostPolicy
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

# AR-6: commands whose dependencies have not shipped. A3 ACTIVATED
# cancel_season / cancel_episode / rewind_for_amendment (the primitive, internal
# only — OQ-4); create_extension stays gated until phase B.
_UNAVAILABLE = {
    "create_v3_season": "account-backed season creation ships with A2",
    "create_v3_episodes": "account-backed episode creation ships with A2",
    "create_extension": "extension planning ships with phase B",
}

#: §6.1's cancellation sweep: exactly the statuses whose JOB_TRANSITIONS set
#: admits CANCELLED. NEEDS_RECONCILIATION is excluded — its recovery intent is
#: durable, its operations keep blocking track_waits, and §4.1 settles them
#: observation-only. No A3 path cancels a broader "every non-terminal" set.
CANCELLABLE_STATUSES = ("QUEUED", "RUNNING", "WAITING_EXTERNAL", "RETRY_WAIT")

#: §6.1's legal backward edges per (scope kind, state column): source -> target.
#: Every other target is rejected NOT_AVAILABLE before any write (forward
#: targets, cross-chain targets, episode-scoped planning — no such column — and
#: everything at or past published/complete media, which is immutable).
REWIND_EDGES: dict[tuple[str, str], dict[str, str]] = {
    ("season", "planning_state"): {
        "CAST_LOCKED": "CASTING",
        "CASTING": "STORY_LOCKED",
        "STORY_LOCKED": "PLANNED",
        "PLANNED": "BIBLE",
        "BIBLE": "LOCKED",
        "LOCKED": "PROPOSED",
        "PROPOSED": "IDEA",
    },
    ("season", "release_state"): {
        "LAUNCH_APPROVED": "CALENDAR_PROPOSED",
        "CALENDAR_PROPOSED": "NOT_SCHEDULED",
    },
    ("episode", "production_state"): {
        "AWAITING_REVIEW": "DRAFTING",
        "DRAFTING": "EDITING",
        "EDITING": "RENDERING",
        "RENDERING": "DIRECTED",
        "DIRECTED": "PLANNED",
    },
    ("episode", "release_state"): {
        "PUBLISHING": "SCHEDULED",
        "SCHEDULED": "UNSCHEDULED",
    },
}
#: extension scope rewinds the SEASON planning chain on season_extensions.
REWIND_EXTENSION_KEY = ("season", "planning_state")


class AmendmentCoordinator:
    """The A4 amendment coordinator's system context (OQ-4): A3's
    ``rewind_for_amendment`` is the coordinator's internal primitive — no route,
    no command surface, no test-world actor. Every other caller is refused
    NOT_AVAILABLE before any write."""

    def __init__(self, *, impact_sha256: str) -> None:
        if not isinstance(impact_sha256, str) or len(impact_sha256) != 64:
            from microdrama.contracts.errors import SchemaInvalid

            raise SchemaInvalid("the coordinator context carries A4 Confirm's impact hash")
        self.impact_sha256 = impact_sha256


# --- the revision fence (A3 §3.1; module functions — JobService calls these) --------------------


class StaleContentRevision(Conflict):
    """The fence row moved past the job's expected revision (A3 §3.1, N3-8: 409)."""

    code = "STALE_CONTENT_REVISION"


class ScopeCancelled(Conflict):
    """The scope (or an ancestor) is cancelled (A3 §3.1, N3-4: 409 — cancellation,
    not staleness; a cancelled scope refuses admission at ANY revision)."""

    code = "SCOPE_CANCELLED"


@dataclass(frozen=True)
class FenceScope:
    """The resolved work scope of one V3 job (extension > episode > season)."""

    season_id: UUID
    episode_id: UUID | None = None
    extension_id: UUID | None = None
    track: str = ""


def _scope_field(row: Any, name: str) -> Any:
    if isinstance(row, Mapping):
        return row.get(name)
    return getattr(row, name, None)


def _as_uuid(value: Any) -> UUID | None:
    if value is None or value == "":
        return None
    return value if isinstance(value, UUID) else UUID(str(value))


def resolve_fence_scope(job_row: Any) -> FenceScope | None:
    """None for V1 rows (track IS NULL). Extension > episode > season resolution,
    exactly the COALESCE order of A1's track_waits fence column (§3.3)."""
    track = _scope_field(job_row, "track")
    if track is None:
        return None
    season_id = _as_uuid(_scope_field(job_row, "season_id"))
    if season_id is None:
        raise SchemaInvalid("a tracked job names its season")
    return FenceScope(
        season_id=season_id,
        episode_id=_as_uuid(_scope_field(job_row, "episode_id")),
        extension_id=_as_uuid(_scope_field(job_row, "extension_id")),
        track=str(track),
    )


def expected_revision_of(job_row: Any) -> int:
    """The job input's ``expected_content_revision`` — a well-formed non-negative
    int (the 0035 CHECK is the write-boundary backstop; this is the read-side
    validation every fence entry point shares)."""
    payload = _scope_field(job_row, "input")
    raw = payload.get("expected_content_revision") if isinstance(payload, Mapping) else None
    if not isinstance(raw, int) or isinstance(raw, bool) or raw < 0:
        raise SchemaInvalid(
            "a tracked job's payload carries its expected_content_revision fence "
            "(a non-negative integer)"
        )
    return raw


def _lock_fence_rows(tx: Tx, scope: FenceScope) -> tuple[dict[str, Any], dict[str, Any]]:
    """Lock the ancestor chain in the §6 order — #2 ``season_tracks`` SHARE first,
    then the resolved fence row (#3 ``episode_tracks``, or #2 ``season_extensions``)
    SHARE — ancestry-constrained (LOCK-ORDER §2/§3: a scope that mismatches its
    season locks nothing and is refused). Returns (season_track, fence_row)."""
    season = tx.fetchone(
        "SELECT * FROM season_tracks WHERE season_id = %s FOR SHARE", (scope.season_id,)
    )
    if season is None:
        raise GateNotReady("the season has no workflow track yet")
    if scope.extension_id is not None:
        row = tx.fetchone(
            "SELECT se.* FROM season_extensions se "
            "WHERE se.id = %s AND se.season_id = %s FOR SHARE OF se",
            (scope.extension_id, scope.season_id),
        )
        if row is None:
            raise NotFound(f"extension {scope.extension_id} not found in this season")
    elif scope.episode_id is not None:
        row = tx.fetchone(
            "SELECT et.* FROM episode_tracks et JOIN episodes e ON e.id = et.episode_id "
            "WHERE et.episode_id = %s AND e.season_id = %s FOR SHARE OF et",
            (scope.episode_id, scope.season_id),
        )
        if row is None:
            raise NotFound(f"episode {scope.episode_id} has no track in this season")
    else:
        row = season
    return dict(season), dict(row)


def _classify_locked(
    season: Mapping[str, Any], fence_row: Mapping[str, Any], expected: int
) -> tuple[str, int]:
    """'cancelled' (cancelled_at on the scope or any ancestor — INDEPENDENTLY of
    revision equality, N3-4), 'stale' (actual > expected) or 'current' (equal)."""
    actual = int(fence_row["content_revision"])
    # an extension's terminal marker is closed_at (§6.1: a closed extension is
    # never re-opened); the tracks carry cancelled_at.
    row_terminal = fence_row.get("cancelled_at", fence_row.get("closed_at"))
    if season["cancelled_at"] is not None or row_terminal is not None:
        return "cancelled", actual
    if actual > expected:
        return "stale", actual
    if actual == expected:
        return "current", actual
    raise Conflict(
        "the fence value is from the future: the job expects a content revision the "
        "scope has never reached (corruption); refuse",
        expected=expected,
        actual=actual,
    )


def fence(tx: Tx, scope: FenceScope, *, expected: int) -> int:
    """The A3 §3.1 admission fence: lock the ancestor chain (#2/#3 SHARE, held
    through the caller's canonical mutation — the SHARE blocks an amendment's FOR
    UPDATE bump until the mutation's transaction commits) and reject a cancelled
    scope or ancestor with ``ScopeCancelled`` INDEPENDENTLY of revision equality
    (N3-4). Returns the current revision when current == expected; raises
    ``StaleContentRevision`` when actual > expected (the caller takes the quarantine
    path) and ``Conflict`` when actual < expected (a fence value from the future:
    corruption, refuse)."""
    season, row = _lock_fence_rows(tx, scope)
    classification, actual = _classify_locked(season, row, expected)
    if classification == "cancelled":
        raise ScopeCancelled(
            "the work scope (or an ancestor) is cancelled; admission refused",
            season_id=str(scope.season_id),
        )
    if classification == "stale":
        raise StaleContentRevision(
            f"the scope is at content revision {actual}; the job expected {expected}",
            expected=expected,
            actual=actual,
        )
    return actual


def fence_classify(tx: Tx, scope: FenceScope, *, expected: int) -> str:
    """N3R2-2: the recovery arm of the same ordered lock take. Locks the identical
    ancestor chain in the identical §6 order and CLASSIFIES instead of raising —
    'current', 'stale' or 'cancelled' — because recovery must settle exactly the
    stale/cancelled conditions ``fence()`` rejects. Authority inspection only,
    separated from admission rejection: the classification commits evidence and
    accounting; only current execution may install content."""
    season, row = _lock_fence_rows(tx, scope)
    classification, _actual = _classify_locked(season, row, expected)
    return classification


def scope_cancelled(tx: Tx, scope: FenceScope) -> bool:
    """Plain unlocked read of the same cancelled_at chain — admission checks only,
    never a guarantee (§7)."""
    season = tx.fetchone(
        "SELECT cancelled_at FROM season_tracks WHERE season_id = %s", (scope.season_id,)
    )
    if season is not None and season["cancelled_at"] is not None:
        return True
    if scope.extension_id is not None:
        row = tx.fetchone(
            "SELECT closed_at AS cancelled_at FROM season_extensions WHERE id = %s",
            (scope.extension_id,),
        )
    elif scope.episode_id is not None:
        row = tx.fetchone(
            "SELECT cancelled_at FROM episode_tracks WHERE episode_id = %s", (scope.episode_id,)
        )
    else:
        row = None
    return row is not None and row["cancelled_at"] is not None


def current_revision(tx: Tx, scope: FenceScope) -> int:
    """Plain unlocked read of the resolved fence row's content_revision — admission
    checks only, never a guarantee (§7)."""
    if scope.extension_id is not None:
        value = tx.fetchval(
            "SELECT content_revision FROM season_extensions WHERE id = %s",
            (scope.extension_id,),
        )
    elif scope.episode_id is not None:
        value = tx.fetchval(
            "SELECT content_revision FROM episode_tracks WHERE episode_id = %s",
            (scope.episode_id,),
        )
    else:
        value = tx.fetchval(
            "SELECT content_revision FROM season_tracks WHERE season_id = %s",
            (scope.season_id,),
        )
    if value is None:
        raise GateNotReady("the scope has no workflow track yet")
    return int(value)


def record_stale(
    tx: Tx,
    *,
    job_row: Any,
    operation_id: UUID | None,
    artifact_refs: list[dict[str, Any]],
    receipt_refs: list[dict[str, Any]],
    expected: int,
    actual: int,
    reason: str,
    now: datetime,
) -> UUID:
    """Append the ``stale_artifacts`` row; idempotent on (job_id, operation_id).
    ``reason`` is 'stale_content_revision' (actual > expected) or
    'cancelled_operation_result' (the cancellation path, actual >= expected — §4.1)."""
    if reason not in ("stale_content_revision", "cancelled_operation_result"):
        raise SchemaInvalid("reason must be stale_content_revision or cancelled_operation_result")
    job_id = _as_uuid(_scope_field(job_row, "id"))
    if job_id is None:
        raise SchemaInvalid("record_stale needs the job row")
    existing = tx.fetchone(
        "SELECT id FROM stale_artifacts WHERE job_id = %s AND operation_id IS NOT DISTINCT FROM %s",
        (job_id, operation_id),
    )
    if existing is not None:
        return existing["id"]
    # Two concurrent recovery callers both holding the fence SHARE locks can race
    # here; the (job_id, operation_id) unique index is the backstop — the loser's
    # INSERT aborts its whole transaction (no partial evidence, and settlement
    # runs after commit only), and its next pass replays idempotently onto the
    # surviving row.
    return insert_row(
        tx,
        "stale_artifacts",
        {
            "id": uuid.uuid4(),
            "job_id": job_id,
            "operation_id": operation_id,
            "season_id": _as_uuid(_scope_field(job_row, "season_id")),
            "episode_id": _as_uuid(_scope_field(job_row, "episode_id")),
            "extension_id": _as_uuid(_scope_field(job_row, "extension_id")),
            "track": str(_scope_field(job_row, "track") or ""),
            "artifact_refs": artifact_refs,
            "receipt_refs": receipt_refs,
            "expected_content_revision": expected,
            "actual_content_revision": actual,
            "reason": reason,
            "created_at": now,
        },
        returning="id",
    )["id"]


def job_admission(tx: Tx, job_row: Any) -> None:
    """The standard V3 admission callable (§3.2): resolve the scope, take the
    ordered fence locks, reject stale/cancelled. V1 rows (no track) pass through."""
    scope = resolve_fence_scope(job_row)
    if scope is None:
        return
    fence(tx, scope, expected=expected_revision_of(job_row))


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
    # LO-C2 (LOCK-ORDER §3): ancestry-constrained — an extension of another
    # season locks nothing and answers like a missing one.
    row = tx.fetchone(
        "SELECT se.* FROM season_extensions se "
        "WHERE se.id = %s AND se.season_id = %s FOR UPDATE OF se",
        (extension_id, season_id),
    )
    if row is None:
        raise NotFound(f"extension {extension_id} not found")
    return dict(row)


class TrackService:
    """The §6 command table's A1 rows. Every method joins the caller's transaction."""

    def __init__(
        self,
        db: Database,
        *,
        clock: Any,
        ids: Any,
        idempotency: Any | None = None,
        budget: Any | None = None,
        jobs: Any | None = None,
    ) -> None:
        self._db = db
        self._clock = clock
        self._ids = ids
        self._idempotency = idempotency  # A2 §7: the human commands' idempotency
        self._budget = budget  # A2 §4: the BudgetService (account factories)
        self._jobs = jobs  # A3 §4: JobService.cancel_in for the sweeps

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
            # LO-C2 (LOCK-ORDER §3): ancestry-constrained — an episode outside
            # the command's season locks nothing and is refused.
            episode_track = tx.fetchone(
                "SELECT et.* FROM episode_tracks et JOIN episodes e ON e.id = et.episode_id "
                "WHERE et.episode_id = %s AND e.season_id = %s FOR UPDATE OF et",
                (episode_id, season_id),
            )
            if episode_track is None:
                raise GateNotReady("the episode has no workflow track in this season")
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

    # --- A2 activation (AR-6): account-backed creation -----------------------------------------

    def create_v3_season(
        self, principal: Any, *, intake_ref: str, idempotency_key: str
    ) -> dict[str, Any]:
        """Open a v3 season with its budget scaffold (A2 §4/§7, AR-6).

        One command transaction: the season row (v3, PROPOSED), season_tracks(IDEA),
        the season_budget_mutex row, the SEASON_SETUP account (base 0, categories
        0 — no paid setup work before approval, AC-13) and the creator ownership
        link — so a v3 season never exists unowned (N2-9). Response
        ``{season_id, replayed}`` — nothing else; exactly one ``season.created``
        event on first success, none on replay (N2R2-8).
        """
        from microdrama.contracts.errors import SchemaInvalid
        from microdrama.contracts.hashing import canonical_hash
        from microdrama.core.auth import require_human_owner
        from microdrama.review.scope import link_season_creator

        require_human_owner(principal)
        if self._idempotency is None:
            raise NotAvailable(_UNAVAILABLE["create_v3_season"])
        ref = str(intake_ref or "").strip()
        if not 1 <= len(ref) <= 500:
            raise SchemaInvalid("create_v3_season requires an intake reference (1..500 chars)")

        def action(tx: Tx) -> tuple[int, dict[str, Any]]:
            now = self._clock.now()
            season_id = self._ids.new_id()
            insert_row(
                tx,
                "seasons",
                {
                    "id": season_id,
                    "state": "PROPOSED",
                    "title_th": f"v3: {ref[:60]}",
                    "title_en": f"v3: {ref[:60]}",
                    "workflow_version": "v3",
                },
            )
            link_season_creator(tx, season_id, principal)
            insert_row(
                tx,
                "season_tracks",
                {
                    "id": self._ids.new_id(),
                    "season_id": season_id,
                    "planning_state": "IDEA",
                    "release_state": "NOT_SCHEDULED",
                },
            )
            insert_row(tx, "season_budget_mutex", {"season_id": season_id})
            self._budget.open_setup_account(tx, season_id=season_id)
            append_event(
                tx,
                aggregate_type="season",
                aggregate_id=season_id,
                event_type="season.created",
                payload={"season_id": str(season_id), "workflow_version": "v3"},
                correlation_id=self._ids.new_id(),
                occurred_at=now,
            )
            return 201, {"season_id": str(season_id)}

        result = self._idempotency.execute(
            scope="POST /v3/seasons",
            key=idempotency_key,
            principal_id=principal.principal_id,
            request_hash=canonical_hash({"intake_ref": ref}),
            action=action,
        )
        return dict(result.body, replayed=result.replayed)

    def create_v3_episodes(
        self,
        tx: Tx,
        *,
        season_id: UUID,
        count: int,
        binding_count: int,
        binding_hash: str,
        now: datetime | None = None,
        correlation_id: UUID | None = None,
        per_episode_base_cap_micro_usd: int = 10_000_000,
        production_step_cap_micro_usd: int = 2_000_000,
        cost_policy: CostPolicy | None = None,
    ) -> list[UUID]:
        """The STORY LOCK episode creation + budget attach (A2 §4, AR-6).

        Internal helper, never an external command: it runs INSIDE the LOCK
        decision's caller-owned transaction (A1 §5 step 8) and inherits its replay
        identity — it never opens its own transaction and never enters
        ``IdempotencyService.execute``. The approved decision's binding inputs
        (``binding_count`` recomputed from the binding behind ``binding_hash``)
        are REQUIRED at this boundary (A2R-10) — direct test conveniences live in
        the test helpers, not in optional parameters of the production helper.
        """
        return self.create_v3_episodes_in(
            tx,
            season_id=season_id,
            count=count,
            binding_count=binding_count,
            binding_hash=binding_hash,
            now=now,
            correlation_id=correlation_id,
            per_episode_base_cap_micro_usd=per_episode_base_cap_micro_usd,
            production_step_cap_micro_usd=production_step_cap_micro_usd,
            cost_policy=cost_policy,
        )

    def create_v3_episodes_in(
        self,
        tx: Tx,
        *,
        season_id: UUID,
        count: int,
        binding_count: int,
        binding_hash: str,
        now: datetime | None = None,
        correlation_id: UUID | None = None,
        per_episode_base_cap_micro_usd: int = 10_000_000,
        production_step_cap_micro_usd: int = 2_000_000,
        cost_policy: CostPolicy | None = None,
    ) -> list[UUID]:
        """§4: episodes + episode_tracks, then the budget attach in §6-#7 order.

        A2R-10: the approved decision's binding inputs are required — the
        N2-10 count comparison always runs (``binding_count`` is the episode
        count recomputed from the binding inputs behind ``binding_sha256`` by
        the LOCK handler; a mismatch refuses and rolls the whole decision
        back), and the plan's per-episode base cap must AGREE with the
        ``CostPolicy`` the episode accounts are opened with (the aggregate
        uses one number while the episodes use the other — a disagreement
        would silently build an inconsistent plan). ``binding_hash`` is the
        approved activation's ``binding_sha256`` (the handler passes it);
        episodes carry it as their ``approved_scope_hash`` — a V3 episode is
        bound to the LOCK binding, never to an unapproved scope.
        """
        from microdrama.contracts.errors import Conflict, SchemaInvalid
        from microdrama.core.workflow import require_workflow

        if count < 1:
            raise SchemaInvalid("episode creation needs a positive count")
        if count != binding_count:
            raise Conflict(
                "the approved binding names a different episode count",
                approved_episode_count=binding_count,
                requested_episode_count=count,
            )
        if cost_policy is not None and (
            cost_policy.episode_cap_micro_usd != per_episode_base_cap_micro_usd
        ):
            raise Conflict(
                "the plan's per-episode base cap and its CostPolicy disagree",
                per_episode_base_cap_micro_usd=per_episode_base_cap_micro_usd,
                policy_episode_cap_micro_usd=cost_policy.episode_cap_micro_usd,
            )
        require_workflow(tx, season_id=season_id, expected="v3")
        instant = now or self._clock.now()
        correlation = correlation_id or self._ids.new_id()
        scope_hash = binding_hash or tx.fetchval(
            "SELECT approved_scope_hash FROM seasons WHERE id = %s", (season_id,)
        )
        if not scope_hash:
            raise Conflict(
                "episode creation requires the approved STORY LOCK binding hash",
                season_id=str(season_id),
            )
        episode_ids: list[UUID] = []
        for number in range(1, count + 1):
            episode_id = self._ids.new_id()
            insert_row(
                tx,
                "episodes",
                {
                    "id": episode_id,
                    "season_id": season_id,
                    "episode_number": number,
                    "state": "PLANNED",
                    "approved_scope_hash": scope_hash,
                },
            )
            insert_row(
                tx,
                "episode_tracks",
                {
                    "id": self._ids.new_id(),
                    "episode_id": episode_id,
                    "production_state": "PLANNED",
                    "release_state": "UNSCHEDULED",
                },
            )
            episode_ids.append(episode_id)
        self._attach_budget_at_story_lock(
            tx,
            season_id=season_id,
            count=count,
            episode_ids=episode_ids,
            now=instant,
            correlation_id=correlation,
            per_episode_base_cap_micro_usd=per_episode_base_cap_micro_usd,
            production_step_cap_micro_usd=production_step_cap_micro_usd,
            cost_policy=cost_policy,
        )
        return episode_ids

    def _attach_budget_at_story_lock(
        self,
        tx: Tx,
        *,
        season_id: UUID,
        count: int,
        episode_ids: list[UUID],
        now: datetime,
        correlation_id: UUID,
        per_episode_base_cap_micro_usd: int,
        production_step_cap_micro_usd: int,
        cost_policy: CostPolicy | None = None,
    ) -> None:
        """The §4 budget attach, in §6-#7 order after the A1 decision sequence."""
        from microdrama.budget.ledger import (
            PRODUCTION_STEP_KEYS,
            lock_account,
            lock_budget_hierarchy,
            setup_account_id,
        )
        from microdrama.contracts.errors import Conflict
        from microdrama.contracts.season import CostPolicy

        # 1. mutex → the SEASON_SETUP account (the only existing budget row).
        lock_budget_hierarchy(tx, setup_account_id(tx, season_id))
        setup = lock_account(tx, setup_account_id(tx, season_id))
        # 2. the setup ledger (worst-case exposure, open holds included).
        committed_setup = setup.committed
        season_cap = count * per_episode_base_cap_micro_usd
        # 7/OQ-1: validated BEFORE the SEASON account is created, so the refusal
        # names both numbers (the trigger would otherwise fire first, generic).
        if committed_setup > season_cap:
            raise Conflict(
                "story lock refused: setup commitment exceeds the season envelope",
                committed_setup_micro_usd=committed_setup,
                season_cap_micro_usd=season_cap,
                remedy="re-issue the episode creation with a higher count",
            )
        # 3. the SEASON account: cap = count × per-episode base; counters = the
        #    setup counters (AR-1: setup consumes the envelope, never adds to it).
        season_account = self._budget.open_season_account(
            tx,
            season_id=season_id,
            cap_micro_usd=season_cap,
            reserved=setup.reserved,
            accrued=setup.accrued,
            settled=setup.settled,
        )
        # 4. attach the setup exposure (set-once, §2.1).
        tx.execute(
            "UPDATE budget_accounts SET parent_account_id = %s WHERE id = %s",
            (season_account, setup.id),
        )
        # 5. the V3 episode accounts (episode id order), parent set at creation;
        #    categories per the plan's policy (§4 step 5).
        policy = cost_policy or CostPolicy()
        for episode_id in sorted(episode_ids):
            self._budget.open_episode_account(
                tx,
                season_id=season_id,
                episode_id=episode_id,
                policy=policy,
                parent_account_id=season_account,
            )
        # 6. the production steps (each cap = per-episode default × count) and the
        #    episode_production envelope (cap = count × per-episode base), with the
        #    §2.2 bound validated on the completed set.
        for step_key in sorted(PRODUCTION_STEP_KEYS):
            tx.execute(
                "INSERT INTO budget_steps (season_id, step_key, cap_micro_usd) "
                "VALUES (%s, %s, %s) ON CONFLICT (season_id, step_key) DO NOTHING",
                (season_id, step_key, production_step_cap_micro_usd * count),
            )
        tx.execute(
            "INSERT INTO budget_steps (season_id, step_key, cap_micro_usd) "
            "VALUES (%s, 'episode_production', %s) "
            "ON CONFLICT (season_id, step_key) DO NOTHING",
            (season_id, season_cap),
        )
        step_sum = tx.fetchval(
            "SELECT COALESCE(SUM(cap_micro_usd), 0) FROM budget_steps "
            "WHERE season_id = %s AND step_key IN "
            "('step_05','step_06','step_07','step_08','step_09')",
            (season_id,),
        )
        envelope_cap = tx.fetchval(
            "SELECT cap_micro_usd FROM budget_steps WHERE season_id = %s "
            "AND step_key = 'episode_production'",
            (season_id,),
        )
        if step_sum > envelope_cap:
            raise Conflict(
                "production step caps exceed the episode_production envelope",
                step_caps_micro_usd=step_sum,
                envelope_cap_micro_usd=envelope_cap,
            )

    # --- A3 activation (AR-6): cancellation and the rewind primitive -------------------------

    def cancel_season(
        self,
        principal: Any,
        *,
        season_id: UUID,
        expected_revision: int,
        reason: str,
        idempotency_key: str,
    ) -> dict[str, Any]:
        """§6: cancel the season scope — terminal (OQ-2). One command
        transaction: the season track's cancelled_at, EVERY episode track under
        the season (id order, OQ-5), and cancel_in on every V3 job in the season
        scope in a cancellable status (§6.1, id order, all tracks). Nothing is
        released: exposure and receipts stay until reconciliation (§4.1)."""
        from microdrama.contracts.hashing import canonical_hash
        from microdrama.core.auth import require_human_owner
        from microdrama.core.workflow import require_workflow
        from microdrama.review.scope import require_season_access

        require_human_owner(principal)
        if self._idempotency is None or self._jobs is None:
            raise NotAvailable("cancellation requires the composed idempotency and job services")
        why = _bounded_reason(reason)
        result = self._idempotency.execute(
            scope=f"POST /v3/seasons/{season_id}/cancel",
            key=idempotency_key,
            principal_id=principal.principal_id,
            request_hash=canonical_hash(
                {"season_id": str(season_id), "expected_revision": expected_revision, "reason": why}
            ),
            preflight=lambda tx: (
                require_workflow(tx, season_id=season_id, expected="v3"),
                require_season_access(tx, principal, season_id),
            ),
            action=lambda tx: self._cancel_season_in(
                tx,
                principal,
                season_id=season_id,
                expected_revision=expected_revision,
                reason=why,
            ),
        )
        return dict(result.body, replayed=result.replayed)

    def _cancel_season_in(
        self, tx: Tx, principal: Any, *, season_id: UUID, expected_revision: int, reason: str
    ) -> tuple[int, dict[str, Any]]:
        instant = self._clock.now()
        owner_id = _owner_id_of(tx, principal)
        track = _lock_season_track(tx, season_id)
        if track["cancelled_at"] is not None:
            raise InvalidTransition("the season track is already cancelled")
        if int(track["revision"]) != expected_revision:
            raise StaleRevision(
                f"season track is at revision {track['revision']}, command expected "
                f"{expected_revision}",
                current_revision=int(track["revision"]),
            )
        revision = int(track["revision"]) + 1
        tx.execute(
            "UPDATE season_tracks SET cancelled_at = %s, revision = %s, updated_at = %s "
            "WHERE season_id = %s",
            (instant, revision, instant, season_id),
        )
        episodes = tx.fetchall(
            "SELECT et.id, et.episode_id FROM episode_tracks et "
            "JOIN episodes e ON e.id = et.episode_id "
            "WHERE e.season_id = %s AND et.cancelled_at IS NULL ORDER BY et.id",
            (season_id,),
        )
        for row in episodes:
            tx.execute(
                "UPDATE episode_tracks SET cancelled_at = %s, updated_at = %s WHERE id = %s",
                (instant, instant, row["id"]),
            )
        cancelled_jobs = self._sweep_cancellable(
            tx,
            season_id=season_id,
            episode_id=None,
            extension_id=None,
            reason=reason,
            now=instant,
        )
        append_event(
            tx,
            aggregate_type="season",
            aggregate_id=season_id,
            event_type="track.cancelled",
            payload={
                "season_id": str(season_id),
                "episode_id": None,
                "extension_id": None,
                "track": "planning",
                "actor_owner_id": str(owner_id),
                "reason": reason,
                "revision": revision,
            },
            correlation_id=self._ids.new_id(),
            occurred_at=instant,
        )
        for row in episodes:
            append_event(
                tx,
                aggregate_type="season",
                aggregate_id=season_id,
                event_type="track.cancelled",
                payload={
                    "season_id": str(season_id),
                    "episode_id": str(row["episode_id"]),
                    "extension_id": None,
                    "track": "production",
                    "actor_owner_id": str(owner_id),
                    "reason": reason,
                    "revision": revision,
                },
                correlation_id=self._ids.new_id(),
                occurred_at=instant,
            )
        return 200, {
            "season_id": str(season_id),
            "cancelled_jobs": [str(job) for job in cancelled_jobs],
        }

    def cancel_episode(
        self,
        principal: Any,
        *,
        episode_id: UUID,
        expected_revision: int,
        reason: str,
        idempotency_key: str,
    ) -> dict[str, Any]:
        """§6: cancel the episode scope — the episode track's cancelled_at plus
        cancel_in on the episode's V3 jobs in a cancellable status (production +
        release); season-track jobs untouched."""
        from microdrama.contracts.hashing import canonical_hash
        from microdrama.core.auth import require_human_owner
        from microdrama.core.workflow import require_workflow
        from microdrama.review.scope import require_episode_access

        require_human_owner(principal)
        if self._idempotency is None or self._jobs is None:
            raise NotAvailable("cancellation requires the composed idempotency and job services")
        why = _bounded_reason(reason)
        result = self._idempotency.execute(
            scope=f"POST /v3/episodes/{episode_id}/cancel",
            key=idempotency_key,
            principal_id=principal.principal_id,
            request_hash=canonical_hash(
                {
                    "episode_id": str(episode_id),
                    "expected_revision": expected_revision,
                    "reason": why,
                }
            ),
            preflight=lambda tx: (
                require_episode_access(tx, principal, episode_id),
                require_workflow(tx, episode_id=episode_id, expected="v3"),
            ),
            action=lambda tx: self._cancel_episode_in(
                tx,
                principal,
                episode_id=episode_id,
                expected_revision=expected_revision,
                reason=why,
            ),
        )
        return dict(result.body, replayed=result.replayed)

    def _cancel_episode_in(
        self, tx: Tx, principal: Any, *, episode_id: UUID, expected_revision: int, reason: str
    ) -> tuple[int, dict[str, Any]]:
        instant = self._clock.now()
        owner_id = _owner_id_of(tx, principal)
        episode = tx.fetchone("SELECT season_id FROM episodes WHERE id = %s", (episode_id,))
        if episode is None:
            raise NotFound(f"episode {episode_id} not found")
        _lock_season_track(tx, episode["season_id"])  # #2 ancestor (the cancellation chain)
        track = tx.fetchone(
            "SELECT et.* FROM episode_tracks et JOIN episodes e ON e.id = et.episode_id "
            "WHERE et.episode_id = %s AND e.season_id = %s FOR UPDATE OF et",
            (episode_id, episode["season_id"]),
        )
        if track is None:
            raise GateNotReady("the episode has no workflow track in this season")
        if track["cancelled_at"] is not None:
            raise InvalidTransition("the episode track is already cancelled")
        if int(track["revision"]) != expected_revision:
            raise StaleRevision(
                f"episode track is at revision {track['revision']}, command expected "
                f"{expected_revision}",
                current_revision=int(track["revision"]),
            )
        revision = int(track["revision"]) + 1
        tx.execute(
            "UPDATE episode_tracks SET cancelled_at = %s, revision = %s, updated_at = %s "
            "WHERE id = %s",
            (instant, revision, instant, track["id"]),
        )
        cancelled_jobs = self._sweep_cancellable(
            tx,
            season_id=episode["season_id"],
            episode_id=episode_id,
            extension_id=None,
            reason=reason,
            now=instant,
        )
        append_event(
            tx,
            aggregate_type="episode",
            aggregate_id=episode_id,
            event_type="track.cancelled",
            payload={
                "season_id": str(episode["season_id"]),
                "episode_id": str(episode_id),
                "extension_id": None,
                "track": "production",
                "actor_owner_id": str(owner_id),
                "reason": reason,
                "revision": revision,
            },
            correlation_id=self._ids.new_id(),
            occurred_at=instant,
        )
        return 200, {
            "episode_id": str(episode_id),
            "cancelled_jobs": [str(job) for job in cancelled_jobs],
        }

    def _sweep_cancellable(
        self,
        tx: Tx,
        *,
        season_id: UUID,
        episode_id: UUID | None,
        extension_id: UUID | None,
        reason: str,
        now: datetime,
    ) -> list[UUID]:
        """§6.1: cancel_in over exactly the cancellable statuses, id order (§6
        #5). NEEDS_RECONCILIATION is never selected."""
        rows = tx.fetchall(
            "SELECT id FROM jobs WHERE track IS NOT NULL AND season_id = %s "
            "AND (%s::uuid IS NULL OR episode_id = %s) "
            "AND (%s::uuid IS NULL OR extension_id = %s) "
            "AND status = ANY(%s) ORDER BY id",
            (
                season_id,
                episode_id,
                episode_id,
                extension_id,
                extension_id,
                list(CANCELLABLE_STATUSES),
            ),
        )
        cancelled: list[UUID] = []
        for row in rows:
            self._jobs.cancel_in(tx, row["id"], reason=reason, now=now)
            cancelled.append(row["id"])
        return cancelled

    def rewind_for_amendment(
        self,
        tx: Tx,
        *,
        season_id: UUID,
        to: str,
        amendment_ref: str,
        coordinator: Any,
        episode_id: UUID | None = None,
        extension_id: UUID | None = None,
        expected_revision: int,
        content_bumps: list[dict[str, Any]] | None = None,
        now: datetime | None = None,
        correlation_id: UUID | None = None,
    ) -> dict[str, Any]:
        """§6.1: the A4 coordinator's backward-edge primitive — INTERNAL ONLY
        (OQ-4): every non-coordinator caller is refused NOT_AVAILABLE before any
        write. One legal backward edge on exactly one state column; the display
        revision advances once on the changed scope; content_revision bumps only
        on the scopes the amendment's closure marks (A4 passes them); the
        affected work is fenced through the §6.1 cancellation sweep."""
        if not isinstance(coordinator, AmendmentCoordinator):
            raise NotAvailable(
                "rewind_for_amendment is the amendment coordinator's primitive; "
                "no coordinator context, no write"
            )
        from microdrama.core.workflow import require_workflow

        require_workflow(tx, season_id=season_id, expected="v3")
        instant = now or self._clock.now()
        correlation = correlation_id or self._ids.new_id()
        if not isinstance(amendment_ref, str) or not 1 <= len(amendment_ref) <= 200:
            from microdrama.contracts.errors import SchemaInvalid

            raise SchemaInvalid("amendment_ref is a 1..200 character reference")
        if episode_id is not None and extension_id is not None:
            from microdrama.contracts.errors import SchemaInvalid

            raise SchemaInvalid("a rewind names one scope: episode or extension, not both")
        scope_kind = (
            "extension"
            if extension_id is not None
            else ("episode" if episode_id is not None else "season")
        )
        edges_key = REWIND_EXTENSION_KEY if scope_kind == "extension" else None
        track = _lock_season_track(tx, season_id)  # #2 (ancestor of every child scope)
        if track["cancelled_at"] is not None:
            raise InvalidTransition("a cancelled season cannot be rewound")
        row: dict[str, Any]
        column: str
        if scope_kind == "extension":
            ext = tx.fetchone(
                "SELECT se.* FROM season_extensions se "
                "WHERE se.id = %s AND se.season_id = %s FOR UPDATE OF se",
                (extension_id, season_id),
            )
            if ext is None:
                raise NotFound(f"extension {extension_id} not found in this season")
            if ext["closed_at"] is not None:
                raise NotAvailable("a closed extension is never re-opened by a rewind")
            row, column, edges_key = dict(ext), "planning_state", REWIND_EXTENSION_KEY
            aggregate, aggregate_type = extension_id, "season"
        elif scope_kind == "episode":
            episode = tx.fetchone("SELECT season_id FROM episodes WHERE id = %s", (episode_id,))
            if episode is None:
                raise NotFound(f"episode {episode_id} not found")
            et = tx.fetchone(
                "SELECT et.* FROM episode_tracks et JOIN episodes e ON e.id = et.episode_id "
                "WHERE et.episode_id = %s AND e.season_id = %s FOR UPDATE OF et",
                (episode_id, season_id),
            )
            if et is None:
                raise GateNotReady("the episode has no workflow track in this season")
            row, aggregate, aggregate_type = dict(et), episode_id, "episode"
            edges_key = (
                ("episode", "production_state")
                if to in PRODUCTION_STATES
                else ("episode", "release_state")
            )
            column = edges_key[1]
        else:
            row, aggregate, aggregate_type = dict(track), season_id, "season"
            edges_key = (
                ("season", "planning_state")
                if to in PLANNING_STATES
                else ("season", "release_state")
            )
            column = edges_key[1]
        # §6.1: every target outside the legal backward edges — forward targets,
        # cross-chain targets, an episode-scoped planning rewind (no such
        # column), anything at or past published media — is NOT_AVAILABLE before
        # any write.
        edges = REWIND_EDGES.get(edges_key) if edges_key else None
        if not edges or to not in edges.values():
            raise NotAvailable(f"{to} is not a legal backward edge for this {scope_kind} scope")
        current = row[column]
        # §6.1's explicitly-rejected sources: a release scope at or past the
        # publish line is immutable (master §12.6.5) — NOT_AVAILABLE before any
        # write, whatever the target.
        immutable_from = {
            ("season", "release_state"): ("RELEASING", "COMPLETE"),
            ("episode", "release_state"): ("PUBLISHED_VERIFIED",),
        }.get(edges_key, ())
        if current in immutable_from:
            raise NotAvailable(f"{scope_kind} release is {current}: published media is immutable")
        # semantic replay: the same amendment edge on an already-rewound scope
        replay = tx.fetchone(
            "SELECT event_id FROM domain_events WHERE event_type = 'track.rewound' "
            "AND aggregate_id = %s AND payload->>'amendment_ref' = %s "
            "AND payload->>'to' = %s",
            (aggregate, amendment_ref, to),
        )
        if current == to:
            if replay is not None:
                return {"scope": scope_kind, "to": to, "replayed": True}
            raise InvalidTransition(
                f"the {scope_kind} scope is already at {to} without this amendment's edge",
                state=current,
            )
        if edges.get(current) != to:
            raise InvalidTransition(
                f"the {scope_kind} scope is {current}; {to} is not its backward edge",
                state=current,
            )
        if int(row["revision"]) != expected_revision:
            raise StaleRevision(
                f"{scope_kind} track is at revision {row['revision']}, command expected "
                f"{expected_revision}",
                current_revision=int(row["revision"]),
            )
        revision = int(row["revision"]) + 1
        table = (
            "season_extensions"
            if scope_kind == "extension"
            else "episode_tracks"
            if scope_kind == "episode"
            else "season_tracks"
        )
        tx.execute(
            f"UPDATE {table} SET {column} = %s, revision = %s, updated_at = %s WHERE id = %s",  # noqa: S608
            (to, revision, instant, row["id"]),
        )
        before_fence = int(row["content_revision"])
        # The closure's content bumps (§6.1): exactly the scopes A4 marked. A
        # mark is {"kind": "season"|"episode"|"extension", "id": <scope id>} —
        # marks carry the NATURAL scope identity (season_id / episode_id /
        # extension_id), never the track-row UUID, so the own-mark comparison
        # uses that identity too (A3R-1). The rewound scope's own mark bumps its
        # row here; every other mark bumps that scope's track row, display
        # revision with it (every changed scope's display revision advances
        # exactly once, §6.1). The season row is the #2 ancestor already held
        # FOR UPDATE; extensions lock #2b, episodes #3, id order.
        marks: list[tuple[str, UUID]] = []
        for bump in content_bumps or []:
            kind = str(
                bump.get("kind")
                or (
                    "extension"
                    if bump.get("extension_id")
                    else "episode"
                    if bump.get("episode_id")
                    else "season"
                )
            )
            target = bump.get("id") or bump.get("extension_id") or bump.get("episode_id")
            if target is None:
                from microdrama.contracts.errors import SchemaInvalid

                raise SchemaInvalid("a content bump marks one scope kind and id")
            marks.append((kind, UUID(str(target))))
        own_scope_id: UUID = (
            extension_id
            if scope_kind == "extension"
            else episode_id
            if scope_kind == "episode"
            else season_id
        )
        own_bump = any(
            kind == scope_kind and str(target) == str(own_scope_id) for kind, target in marks
        )
        after_fence = before_fence + (1 if own_bump else 0)
        if own_bump:
            tx.execute(
                f"UPDATE {table} SET content_revision = content_revision + 1, "  # noqa: S608
                f"updated_at = %s WHERE id = %s",
                (instant, row["id"]),
            )
        # sweep arguments (episode_id, extension_id) per content-bumped scope:
        # the rewound scope first, then the other marks — season before
        # extension before episode (§6.1's mark order). An already-cancelled
        # job is outside CANCELLABLE_STATUSES, so overlapping sweeps are no-ops.
        sweeps: list[tuple[UUID | None, UUID | None]] = (
            [
                (
                    episode_id if scope_kind == "episode" else None,
                    extension_id if scope_kind == "extension" else None,
                )
            ]
            if own_bump
            else []
        )
        seen: set[tuple[str, str]] = set()
        for kind, target in sorted(
            (
                (kind, target)
                for kind, target in marks
                if not (kind == scope_kind and str(target) == str(own_scope_id))
            ),
            key=lambda mark: (
                0 if mark[0] == "season" else 1 if mark[0] == "extension" else 2,
                str(mark[1]),
            ),
        ):
            if (kind, str(target)) in seen:
                continue  # one bump per marked scope; a duplicate changes nothing
            seen.add((kind, str(target)))
            if kind == "season":
                if str(target) != str(season_id):
                    raise InvalidTransition("a season bump marks the rewound season")
                tx.execute(
                    "UPDATE season_tracks SET content_revision = content_revision + 1, "
                    "revision = revision + 1, updated_at = %s WHERE season_id = %s",
                    (instant, season_id),
                )
                sweeps.append((None, None))
                continue
            if kind == "extension":
                tx.execute(
                    "UPDATE season_extensions SET content_revision = content_revision + 1, "
                    "revision = revision + 1, updated_at = %s "
                    "WHERE id = %s AND season_id = %s",
                    (instant, target, season_id),
                )
                sweeps.append((None, target))
            else:
                tx.execute(
                    "UPDATE episode_tracks et SET content_revision = et.content_revision + 1, "
                    "revision = et.revision + 1, updated_at = %s FROM episodes e "
                    "WHERE e.id = et.episode_id AND et.episode_id = %s AND e.season_id = %s",
                    (instant, target, season_id),
                )
                sweeps.append((target, None))
        # the §6.1 sweep: exactly the scopes whose content_revision this rewind
        # bumped — the rewound scope only when the closure marked it (an
        # administrative edge that changes no content authority fences nothing,
        # §6.1), plus every other marked scope; id order inside each sweep
        cancelled: list[UUID] = []
        for sweep_episode, sweep_extension in sweeps:
            cancelled.extend(
                self._sweep_cancellable(
                    tx,
                    season_id=season_id,
                    episode_id=sweep_episode,
                    extension_id=sweep_extension,
                    reason=f"amendment {amendment_ref}",
                    now=instant,
                )
            )
        append_event(
            tx,
            aggregate_type=aggregate_type,
            aggregate_id=aggregate,
            event_type="track.rewound",
            payload={
                "scope": scope_kind,
                "from": current,
                "to": to,
                "content_revision_before": before_fence,
                "content_revision_after": after_fence,
                "amendment_ref": amendment_ref,
            },
            correlation_id=correlation,
            occurred_at=instant,
        )
        return {
            "scope": scope_kind,
            "from": current,
            "to": to,
            "revision": revision,
            "content_revision_bumped": own_bump,
            "cancelled_jobs": [str(job) for job in cancelled],
        }

    def create_extension(self, *_args: Any, **_kwargs: Any) -> None:
        raise NotAvailable(_UNAVAILABLE["create_extension"])


def _bounded_reason(reason: Any) -> str:
    from microdrama.contracts.errors import SchemaInvalid

    if not isinstance(reason, str) or not 1 <= len(reason) <= 2000:
        raise SchemaInvalid("reason is a 1..2000 character explanation")
    return reason


def _owner_id_of(tx: Tx, principal: Any) -> UUID:
    owner = tx.fetchone(
        "SELECT owner_id FROM human_sessions WHERE id = %s", (principal.session_id,)
    )
    if owner is None:
        from microdrama.contracts.errors import Unauthenticated

        raise Unauthenticated("human session required")
    return owner["owner_id"]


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
    "AmendmentCoordinator",
    "AVAILABLE_EPISODE_RELEASE_EDGES",
    "CANCELLABLE_STATUSES",
    "AVAILABLE_PRODUCTION_EDGES",
    "AVAILABLE_SEASON_RELEASE_EDGES",
    "EPISODE_RELEASE_STATES",
    "FenceScope",
    "PLANNING_EDGES",
    "PLANNING_GATE_EDGES",
    "PLANNING_STATES",
    "PRODUCTION_STATES",
    "REWIND_EDGES",
    "SEASON_RELEASE_STATES",
    "ScopeCancelled",
    "StaleContentRevision",
    "TrackService",
    "current_revision",
    "dismiss_alert",
    "expected_revision_of",
    "fence",
    "fence_classify",
    "job_admission",
    "record_stale",
    "resolve_fence_scope",
    "scope_cancelled",
    "season_live_lease_count",
    "scope_leases_resolved",
    "track_waits",
]

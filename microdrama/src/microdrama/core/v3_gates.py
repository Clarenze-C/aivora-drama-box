"""The V3 decision transaction: resolver, handler registry, orchestration (A1 §5).

One caller-owned transaction per decision, in the §6/#9 lock order: idempotency row →
scope track rows (``season_tracks`` first, then ``episode_tracks`` or
``season_extensions``) → the seasons row (ownership + version) → the approval/notes/
DECIDED-event inserts → handler-callback job enqueues → the single revision advance.
The revision plan (N1-7, ruling 3): validate at revision *r*, record the approval at
*r*, run authorised handler transitions in that decision context, then advance the
decision revision exactly once — neither the recorder nor the handler bumps it.

V1 stays untouched: ``core/approvals.py`` remains the V1 recorder and
``review/service.py`` the V1 decision path, both refusing V3 entities through
``require_workflow`` (§7).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Protocol
from uuid import UUID

from microdrama.contracts.enums import GateType
from microdrama.contracts.errors import (
    GateNotReady,
    NotAvailable,
    NotFound,
    StaleRevision,
)
from microdrama.contracts.hashing import canonical_hash
from microdrama.contracts.principals import Principal
from microdrama.contracts.v3 import RevisionNoteTarget, V3DecisionCommand
from microdrama.core.auth import require_human_owner
from microdrama.core.idempotency import CommandResult, IdempotencyService
from microdrama.core.v3_approvals import record_v3_decision
from microdrama.core.workflow import require_workflow
from microdrama.persistence.db import Database, Tx
from microdrama.review.scope import scoped_owner_id, season_is_owned_by

# --- the binding resolver (§5) ---------------------------------------------------------------


@dataclass(frozen=True)
class GateBinding:
    """What the decision is bound to, recomputed from current content."""

    gate: GateType
    season_id: UUID
    episode_id: UUID | None
    extension_id: UUID | None
    activation_id: UUID
    binding_sha256: str  # recomputed from current content
    binding_units: tuple[RevisionNoteTarget, ...]
    content_revision: int  # authoritative scope fence
    decision_revision: int  # authoritative scope command revision


def _activation_row(tx: Tx, activation_id: UUID) -> dict[str, Any] | None:
    return tx.fetchone("SELECT * FROM gate_activations WHERE id = %s", (activation_id,))


def _activation_is_open(tx: Tx, activation_id: UUID) -> bool:
    return (
        tx.fetchval(
            "SELECT 1 FROM gate_activation_events WHERE activation_id = %s", (activation_id,)
        )
        is None
    )


def _scope_of(
    gate: GateType, season_id: UUID, episode_id: UUID | None, extension_id: UUID | None
) -> tuple[str, ...]:
    """The complete scope key of a gate activation (gate, season, episode, extension)."""
    return (gate.value, str(season_id), str(episode_id), str(extension_id))


def resolve_binding(
    tx: Tx,
    *,
    gate: GateType,
    season_id: UUID,
    episode_id: UUID | None,
    extension_id: UUID | None,
    activation_id: UUID,
    handler: GateHandler,
    track: Mapping[str, Any],
) -> GateBinding:
    """The real binding resolver: ancestry, exact activation, recomputed binding."""
    # 1. Ancestry proof (N1-6).
    if episode_id is not None:
        parent = tx.fetchval("SELECT season_id FROM episodes WHERE id = %s", (episode_id,))
        if parent is None or str(parent) != str(season_id):
            raise GateNotReady("the episode does not belong to this season")
    if extension_id is not None:
        parent = tx.fetchval(
            "SELECT season_id FROM season_extensions WHERE id = %s", (extension_id,)
        )
        if parent is None or str(parent) != str(season_id):
            raise GateNotReady("the extension does not belong to this season")
        if episode_id is not None:
            row = tx.fetchone(
                "SELECT episode_start, episode_end FROM season_extensions WHERE id = %s",
                (extension_id,),
            )
            number = tx.fetchval("SELECT episode_number FROM episodes WHERE id = %s", (episode_id,))
            if not (
                row and number is not None and row["episode_start"] <= number <= row["episode_end"]
            ):
                raise GateNotReady("the episode falls outside the extension's range")

    # 2. The command's exact activation (N1R-4).
    activation = _activation_row(tx, activation_id)
    if activation is None:
        raise GateNotReady("the named activation does not exist")
    if not _activation_is_open(tx, activation_id):
        # A superseded or already-decided activation is refused even over unchanged
        # content with no revision bump (N1R3-6).
        raise GateNotReady("the named activation is already closed")
    actual = _scope_of(
        GateType(activation["gate_type"]),
        activation["season_id"],
        activation["episode_id"],
        activation["extension_id"],
    )
    if actual != _scope_of(gate, season_id, episode_id, extension_id):
        raise GateNotReady("the named activation does not match the decision's scope")

    # 3. The handler recomputes the binding from current content.
    binding = handler.binding(
        tx, season_id=season_id, episode_id=episode_id, extension_id=extension_id
    )

    # 4. Authoritative revisions come from the caller-locked track row.
    return GateBinding(
        gate=gate,
        season_id=season_id,
        episode_id=episode_id,
        extension_id=extension_id,
        activation_id=activation_id,
        binding_sha256=binding.binding_sha256,
        binding_units=binding.binding_units,
        content_revision=int(track["content_revision"]),
        decision_revision=int(track["revision"]),
    )


# --- the handler registry (§5, AC-4) ---------------------------------------------------------


class GateHandler(Protocol):
    """One V3 gate's binding, conditions and authorised transitions."""

    gate: GateType
    is_test_handler: bool = False  # intrinsic provenance (N1-13), not a register flag

    def binding(
        self,
        tx: Tx,
        *,
        season_id: UUID,
        episode_id: UUID | None,
        extension_id: UUID | None,
    ) -> GateBinding: ...  # pragma: no cover - protocol

    def conditions(self, tx: Tx, binding: GateBinding) -> list[str]: ...  # pragma: no cover

    def on_decision(
        self,
        tx: Tx,
        *,
        principal: Principal,
        command: V3DecisionCommand,
        binding: GateBinding,
        approval_event_id: UUID,
        now: datetime,
        correlation_id: UUID,
    ) -> None: ...  # pragma: no cover


class GateHandlerRegistry:
    """Gate handlers with intrinsic test provenance (N1-13, N1R-12).

    ``register`` refuses an intrinsically-test handler unless the registry itself was
    constructed ``for_testing=True``; ``validate_for_production`` is the normal-
    composition boundary A1 wires (and A6 must reuse): it raises unless the registry
    is a production registry AND no registered handler carries test provenance.
    """

    def __init__(self, *, for_testing: bool = False) -> None:
        self._for_testing = for_testing
        self._handlers: dict[GateType, GateHandler] = {}

    @property
    def for_testing(self) -> bool:
        return self._for_testing

    def register(self, handler: GateHandler) -> None:
        if getattr(handler, "is_test_handler", False) and not self._for_testing:
            raise NotAvailable("a test-provenance gate handler may only join a test registry")
        existing = self._handlers.get(handler.gate)
        if existing is not None and existing is not handler:
            raise NotAvailable(f"a handler for {handler.gate.value} is already registered")
        self._handlers[handler.gate] = handler

    def get(self, gate: GateType) -> GateHandler | None:
        return self._handlers.get(gate)

    def validate_for_production(self) -> None:
        """The composition boundary: production rejects test handlers and test registries."""
        if self._for_testing:
            raise NotAvailable("a test-enabled registry may not serve production")
        offenders = [
            handler.gate.value
            for handler in self._handlers.values()
            if getattr(handler, "is_test_handler", False)
        ]
        if offenders:
            raise NotAvailable(
                "intrinsically-test handlers may not serve production",
                gates=sorted(offenders),
            )


# --- scope track locks (§6 #2/#3) -------------------------------------------------------------


def lock_scope_track(tx: Tx, command: V3DecisionCommand) -> dict[str, Any]:
    """Lock the scope's track rows FOR UPDATE in the §6 order and return the leaf row.

    Episode gates: ``season_tracks`` then ``episode_tracks``; extension scopes:
    ``season_tracks`` then ``season_extensions``; a plain season gate: ``season_tracks``.
    A missing track means the scope is not yet at a decidable point.
    """
    season_track = tx.fetchone(
        "SELECT * FROM season_tracks WHERE season_id = %s FOR UPDATE", (command.season_id,)
    )
    if season_track is None:
        raise GateNotReady("the season has no workflow track yet")
    if command.gate is GateType.EPISODE_FINAL:
        assert command.episode_id is not None  # the command contract guarantees it
        episode_track = tx.fetchone(
            "SELECT * FROM episode_tracks WHERE episode_id = %s FOR UPDATE",
            (command.episode_id,),
        )
        if episode_track is None:
            raise GateNotReady("the episode has no workflow track yet")
        return dict(episode_track)
    if command.extension_id is not None:
        extension = tx.fetchone(
            "SELECT * FROM season_extensions WHERE id = %s FOR UPDATE",
            (command.extension_id,),
        )
        if extension is None:
            raise GateNotReady("the named extension does not exist")
        return dict(extension)
    return dict(season_track)


def bump_scope_revision(
    tx: Tx, command: V3DecisionCommand, track: Mapping[str, Any], *, now: datetime
) -> int:
    """§5 step 9: advance the scope's decision revision exactly once (r → r+1)."""
    revision = int(track["revision"]) + 1
    if command.gate is GateType.EPISODE_FINAL:
        tx.execute(
            "UPDATE episode_tracks SET revision = %s, updated_at = %s WHERE id = %s",
            (revision, now, track["id"]),
        )
    elif command.extension_id is not None:
        tx.execute(
            "UPDATE season_extensions SET revision = %s, updated_at = %s WHERE id = %s",
            (revision, now, track["id"]),
        )
    else:
        tx.execute(
            "UPDATE season_tracks SET revision = %s, updated_at = %s WHERE id = %s",
            (revision, now, track["id"]),
        )
    return revision


# --- the decision service (§5 step order) ----------------------------------------------------


class V3DecisionService:
    """``decide`` — one V3 gate decision per open activation (§5)."""

    def __init__(
        self,
        db: Database,
        *,
        clock: Any,
        ids: Any,
        idempotency: IdempotencyService,
        registry: GateHandlerRegistry,
    ) -> None:
        self._db = db
        self._clock = clock
        self._ids = ids
        self._idempotency = idempotency
        self._registry = registry

    def decide(
        self, principal: Principal, season_id: UUID, command: V3DecisionCommand
    ) -> CommandResult:
        require_human_owner(principal)
        if command.season_id != season_id:
            raise NotFound(f"season {season_id} not found")
        return self._idempotency.execute(
            scope=f"POST /v3/seasons/{season_id}/gates/{command.gate.value}/decision",
            key=command.idempotency_key,
            principal_id=principal.principal_id,
            request_hash=canonical_hash(command),
            preflight=lambda tx: self._preflight(tx, command),
            action=lambda tx: self._decide_action(tx, principal, season_id, command),
        )

    def _preflight(self, tx: Tx, command: V3DecisionCommand) -> GateHandler:
        """§5 step 1 (N1-12): registry lookup after the replay lookup, before any write."""
        handler = self._registry.get(command.gate)
        if handler is None:
            # A missing V3 handler returns NOT_AVAILABLE before any recording or
            # callback and never falls back to V1 (AC-4).
            raise NotAvailable(f"no handler is composed for the {command.gate.value} gate")
        return handler

    def _decide_action(
        self,
        tx: Tx,
        principal: Principal,
        season_id: UUID,
        command: V3DecisionCommand,
    ) -> tuple[int, dict[str, Any]]:
        handler = self._preflight(tx, command)
        now = self._clock.now()
        correlation_id = self._ids.new_id()

        # Step 2: the scope track lock (§6 #2/#3).
        track = lock_scope_track(tx, command)

        # Step 3: owner scope FIRST (N1-6) — a foreign scope answers like a missing
        # one before any workflow or state error is exposed.
        season = tx.fetchone("SELECT * FROM seasons WHERE id = %s FOR UPDATE", (season_id,))
        if season is None or not season_is_owned_by(tx, season_id, scoped_owner_id(tx, principal)):
            raise NotFound(f"season {season_id} not found")

        # Step 4: workflow version, then the resolver's ancestry proof.
        require_workflow(tx, season_id=season_id, expected="v3")

        # Step 5: the exact activation + recomputed binding + three-way comparison.
        binding = resolve_binding(
            tx,
            gate=command.gate,
            season_id=season_id,
            episode_id=command.episode_id,
            extension_id=command.extension_id,
            activation_id=command.activation_id,
            handler=handler,
            track=track,
        )
        activation = _activation_row(tx, command.activation_id)
        assert activation is not None  # resolve_binding re-checked existence
        # Command vs authority → StaleRevision; activation vs authority → GateNotReady
        # (changed authority requires a fresh activation: supersede, reopen).
        if command.binding_sha256 != binding.binding_sha256:
            raise StaleRevision(
                "the decision was prepared against older content",
                current_binding_sha256=binding.binding_sha256,
            )
        if command.expected_revision != binding.decision_revision:
            raise StaleRevision(
                f"the scope is at revision {binding.decision_revision}, the decision "
                f"was prepared at {command.expected_revision}",
                current_revision=binding.decision_revision,
            )
        if command.expected_content_revision != binding.content_revision:
            raise StaleRevision(
                "the scope's content revision moved since this decision was prepared",
                current_content_revision=binding.content_revision,
            )
        if activation["binding_sha256"] != binding.binding_sha256:
            raise GateNotReady(
                "the content changed after this activation opened; it must be superseded"
            )
        if int(activation["decision_revision"]) != binding.decision_revision:
            raise GateNotReady("the activation is not current for this scope's revision")
        if int(activation["content_revision"]) != binding.content_revision:
            raise GateNotReady("the activation is not current for this scope's content revision")

        # Step 6: conditions → blockers refuse the decision.
        blockers = handler.conditions(tx, binding)
        if blockers:
            raise GateNotReady("the gate's conditions are not satisfied", blockers=blockers)

        # Step 7: record at revision r (the approval row, notes or feedback, the
        # DECIDED activation event, and the approval.recorded event).
        approval_event_id = record_v3_decision(
            tx,
            principal=principal,
            command=command,
            binding=binding,
            now=now,
            correlation_id=correlation_id,
            ids=self._ids,
        )

        # Step 8: the handler callback joins this transaction.
        handler.on_decision(
            tx,
            principal=principal,
            command=command,
            binding=binding,
            approval_event_id=approval_event_id,
            now=now,
            correlation_id=correlation_id,
        )

        # Step 9: advance the decision revision exactly once.
        revision = bump_scope_revision(tx, command, track, now=now)

        # Step 10: the response; the idempotency layer stores it before commit.
        body = {
            "status": "RECORDED",
            "gate": command.gate.value,
            "action": command.action.value,
            "entity_id": str(command.episode_id or command.season_id),
            "season_id": str(command.season_id),
            "episode_id": str(command.episode_id) if command.episode_id else None,
            "extension_id": str(command.extension_id) if command.extension_id else None,
            "activation_id": str(command.activation_id),
            "approval_event_id": str(approval_event_id),
            "revision": revision,
        }
        return 202, body


# --- §6/§8 helpers ----------------------------------------------------------------------------


def open_activation_exists(
    tx: Tx, *, season_id: UUID, episode_id: UUID | None = None, extension_id: UUID | None = None
) -> bool:
    """True while any gate activation is open for the scope (episode gate: that
    episode; season gate: the season; extension: the extension scope)."""
    return (
        tx.fetchval(
            "SELECT 1 FROM gate_activations a WHERE a.season_id = %s "
            "AND a.episode_id IS NOT DISTINCT FROM %s "
            "AND a.extension_id IS NOT DISTINCT FROM %s "
            "AND NOT EXISTS (SELECT 1 FROM gate_activation_events e WHERE e.activation_id = a.id)",
            (season_id, episode_id, extension_id),
        )
        is not None
    )


def v3_human_wait(
    tx: Tx, *, season_id: UUID, episode_id: UUID | None = None, extension_id: UUID | None = None
) -> bool:
    """'Waiting for you' (spec §2.5): an open activation exists for the scope."""
    return open_activation_exists(
        tx, season_id=season_id, episode_id=episode_id, extension_id=extension_id
    )


def v3_lease_admission_guard(tx: Tx, *, episode_id: UUID, lock_scope: bool = True) -> None:
    """§8 (N1R-8): refuse lease/reservation admission while the episode's V3 scope
    has an open gate activation.

    In a read-write transaction the scope's track rows are locked FOR UPDATE first
    (§6 #2/#3) and the predicate re-checked under the lock; a read-only early probe
    (``lock_scope=False``) checks without locks — the authoritative re-checks inside
    the committed mutations close the race. A V1 scope (workflow 'v1' or no tracks)
    passes untouched — V1 lease paths keep their exact behaviour.
    """
    row = tx.fetchone(
        "SELECT s.id AS season_id, s.workflow_version FROM episodes e "
        "JOIN seasons s ON s.id = e.season_id WHERE e.id = %s",
        (episode_id,),
    )
    if row is None or row["workflow_version"] != "v3":
        return
    season_id = row["season_id"]
    # The scope's track rows, in §6 order (season first, then the episode's).
    if lock_scope:
        tx.fetchone("SELECT id FROM season_tracks WHERE season_id = %s FOR UPDATE", (season_id,))
        tx.fetchone("SELECT id FROM episode_tracks WHERE episode_id = %s FOR UPDATE", (episode_id,))
    if open_activation_exists(tx, season_id=season_id, episode_id=episode_id):
        raise GateNotReady(
            "an open gate activation holds this episode's scope; no lease may be "
            "admitted until it is decided",
            episode_id=str(episode_id),
        )
    if season_open_activation_exists(tx, season_id):
        raise GateNotReady(
            "a season-scope gate activation is open; no lease anywhere in the season "
            "may be admitted until it is decided",
            season_id=str(season_id),
        )
    extension_open = tx.fetchval(
        "SELECT 1 FROM gate_activations a "
        "JOIN season_extensions x ON x.id = a.extension_id "
        "WHERE a.season_id = %s AND a.extension_id IS NOT NULL "
        "AND a.episode_id IS NULL "
        "AND NOT EXISTS (SELECT 1 FROM gate_activation_events e WHERE e.activation_id = a.id) "
        "AND EXISTS (SELECT 1 FROM episodes e2 WHERE e2.id = %s "
        "  AND e2.episode_number BETWEEN x.episode_start AND x.episode_end)",
        (season_id, episode_id),
    )
    if extension_open is not None:
        raise GateNotReady(
            "an open extension-scope activation covers this episode; no lease may be "
            "admitted until it is decided",
            episode_id=str(episode_id),
        )


def season_open_activation_exists(tx: Tx, season_id: UUID) -> bool:
    """A season-scope gate (SEASON_CONCEPT..LAUNCH) is open anywhere in the season.

    Season-scope waits are season-wide for GPU admission (N1R-8): TEASER_FINAL/LAUNCH
    must stop new leases anywhere in the season, episode admission included.
    """
    return (
        tx.fetchval(
            "SELECT 1 FROM gate_activations a WHERE a.season_id = %s "
            "AND a.episode_id IS NULL "
            "AND NOT EXISTS (SELECT 1 FROM gate_activation_events e WHERE e.activation_id = a.id)",
            (season_id,),
        )
        is not None
    )


def v3_require_gate_approval(
    tx: Tx,
    *,
    gate: GateType,
    season_id: UUID,
    episode_id: UUID | None = None,
    extension_id: UUID | None = None,
) -> UUID:
    """The §6 proof for gate-edge advancement outside a decision transaction: the
    gate's DECIDED event is the scope's latest terminal activation fact."""
    row = tx.fetchone(
        "SELECT a.id AS activation_id, e.approval_event_id FROM gate_activations a "
        "JOIN gate_activation_events e ON e.activation_id = a.id AND e.kind = 'DECIDED' "
        "WHERE a.gate_type = %s AND a.season_id = %s "
        "AND a.episode_id IS NOT DISTINCT FROM %s "
        "AND a.extension_id IS NOT DISTINCT FROM %s "
        "AND e.created_at = (SELECT max(e2.created_at) FROM gate_activation_events e2 "
        "  JOIN gate_activations a2 ON a2.id = e2.activation_id "
        "  WHERE a2.season_id = %s AND a2.episode_id IS NOT DISTINCT FROM %s "
        "    AND a2.extension_id IS NOT DISTINCT FROM %s)",
        (gate.value, season_id, episode_id, extension_id, season_id, episode_id, extension_id),
    )
    if row is None or row["approval_event_id"] is None:
        raise GateNotReady(f"the {gate.value} edge needs the gate's recorded decision first")
    return row["approval_event_id"]


def build_v3_decision_service(
    db: Database,
    *,
    clock: Any,
    ids: Any,
    idempotency: IdempotencyService,
) -> V3DecisionService:
    """A1's normal composition (OQ-5): ZERO production gate handlers.

    The production boundary runs at wiring time (N1R-12): ``validate_for_production``
    raises for a test-enabled registry or any intrinsically-test handler, so test
    injection through this factory is refused by construction. A6's production
    composition must reuse this factory rather than grow a parallel check.
    """
    registry = GateHandlerRegistry()  # for_testing=False
    registry.validate_for_production()
    return V3DecisionService(db, clock=clock, ids=ids, idempotency=idempotency, registry=registry)


__all__ = [
    "GateBinding",
    "GateHandler",
    "GateHandlerRegistry",
    "V3DecisionService",
    "build_v3_decision_service",
    "lock_scope_track",
    "bump_scope_revision",
    "open_activation_exists",
    "resolve_binding",
    "season_open_activation_exists",
    "v3_human_wait",
    "v3_lease_admission_guard",
    "v3_require_gate_approval",
]

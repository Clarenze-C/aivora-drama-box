"""The V3 decision recorder (A1 §5 step 7): one function, one transaction scope.

``record_v3_decision`` writes the approval row AT the validated revision *r*,
persisting the command's immutable ``activation_id``/``extension_id`` decision
identity (N1R-3 — the deferred §2.3 trigger validates its workflow-resolved
partition and scope linkage at commit), the Gate-2 timecoded feedback (exactly as V1
persists it) or the season-gate typed revision notes (validated against the binding
units), the **DECIDED** activation event that closes the activation, and the
``approval.recorded`` event. It never bumps the scope revision — the decision
transaction advances it exactly once after the handler callback (§5 step 9).
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING
from uuid import UUID

import psycopg

from microdrama.contracts.enums import GateType
from microdrama.contracts.errors import SchemaInvalid, StaleRevision
from microdrama.contracts.hashing import canonical_hash
from microdrama.contracts.principals import Principal
from microdrama.contracts.v3 import V3DecisionCommand
from microdrama.core.auth import owner_id_in_tx
from microdrama.core.events import append_event
from microdrama.persistence.db import Tx, insert_row, jsonb, translate_db_error

if TYPE_CHECKING:  # pragma: no cover - import cycle guard (v3_gates imports this module)
    from microdrama.core.v3_gates import GateBinding

_V3_ONE_PER_REVISION = "approval_events_v3_one_per_revision"
_V3_ONE_PER_ACTIVATION = "approval_events_one_decision_per_activation"
_V3_IDENTITY = "approval_events_v3_identity"


def record_v3_decision(
    tx: Tx,
    *,
    principal: Principal,
    command: V3DecisionCommand,
    binding: GateBinding,
    now: datetime,
    correlation_id: UUID,
    ids=None,
) -> UUID:
    """Record the decision and close its activation; returns the approval event id."""
    del ids  # ids come from the caller's clock/ids pair through deterministic uuid4 here
    entity_type = "episode" if command.gate is GateType.EPISODE_FINAL else "season"
    entity_id = command.episode_id if command.gate is GateType.EPISODE_FINAL else command.season_id

    # Notes are typed against the activation's binding units (§4): every target
    # {kind, id} must be one of its units — the recomputed binding is authoritative
    # and doubles as the stale-page check.
    units = {(unit.kind.value, str(unit.id)) for unit in binding.binding_units}
    for note in command.notes:
        for target in note.targets:
            if (target.kind.value, str(target.id)) not in units:
                raise SchemaInvalid(
                    "a revision note targets something outside the gate's binding",
                    note_key=note.note_key,
                )

    approval_id = uuid.uuid4()
    owner_id = owner_id_in_tx(tx, principal)
    try:
        insert_row(
            tx,
            "approval_events",
            {
                "id": approval_id,
                "gate_type": command.gate.value,
                "action": command.action.value,
                "entity_type": entity_type,
                "entity_id": entity_id,
                "expected_revision": command.expected_revision,
                "package_hash": command.binding_sha256,
                "release_manifest_hash": None,
                "media_hashes": jsonb([]),
                "management_policy_hash": None,
                "release_scope_hash": None,
                "actor_owner_id": owner_id,
                "actor_session_id": principal.session_id,
                "idempotency_key": command.idempotency_key,
                "command_hash": canonical_hash(command),
                "feedback": jsonb([item.model_dump(mode="json") for item in command.feedback]),
                "reason": command.reason,
                "activation_id": command.activation_id,
                "extension_id": command.extension_id,
            },
            returning="id",
        )
    except psycopg.Error as exc:
        translated = translate_db_error(exc)
        details = translated.details or {}
        if details.get("constraint") in (
            _V3_ONE_PER_REVISION,
            _V3_ONE_PER_ACTIVATION,
            _V3_IDENTITY,
        ):
            raise StaleRevision(
                "a decision was already recorded for this activation or scope revision",
                expected_revision=command.expected_revision,
                constraint=details.get("constraint"),
            ) from exc
        raise translated from exc

    # Gate-2 REVISE feedback persists exactly as V1 does; season-gate REVISE carries
    # typed notes (never feedback — the 0029 trigger enforces the polarity).
    for item in command.feedback:
        insert_row(
            tx,
            "feedback_events",
            {
                "id": uuid.uuid4(),
                "episode_id": entity_id,
                "approval_event_id": approval_id,
                "category": item.category.value,
                "start_ms": item.start_ms,
                "end_ms": item.end_ms,
                "asset_id": item.asset_id,
                "shot_key": item.shot_id,
                "comment": item.comment,
                "scope": item.scope.value,
                "explicit_recurring": item.explicit_recurring_instruction,
            },
            returning="id",
        )
    for note in command.notes:
        insert_row(
            tx,
            "season_revision_notes",
            {
                "id": uuid.uuid4(),
                "approval_event_id": approval_id,
                "season_id": command.season_id,
                "gate_type": command.gate.value,
                "note_key": note.note_key,
                "body": note.body,
                "targets": jsonb([t.model_dump(mode="json") for t in note.targets]),
            },
            returning="id",
        )

    # The DECIDED activation event closes the activation (N1-5: an appended fact).
    insert_row(
        tx,
        "gate_activation_events",
        {
            "id": uuid.uuid4(),
            "activation_id": command.activation_id,
            "kind": "DECIDED",
            "approval_event_id": approval_id,
        },
        returning="id",
    )

    append_event(
        tx,
        aggregate_type=entity_type,
        aggregate_id=entity_id,
        event_type="approval.recorded",
        payload={
            "approval_event_id": str(approval_id),
            "gate": command.gate.value,
            "action": command.action.value,
            "package_hash": command.binding_sha256,
            "expected_revision": command.expected_revision,
            "activation_id": str(command.activation_id),
            "workflow": "v3",
        },
        correlation_id=correlation_id,
        occurred_at=now,
    )
    # §6's decide event set (A1V-9): the gate's own decision fact, transactionally
    # beside the approval and the DECIDED activation event that closes the scope.
    append_event(
        tx,
        aggregate_type=entity_type,
        aggregate_id=entity_id,
        event_type="gate.decided",
        payload={
            "approval_event_id": str(approval_id),
            "gate": command.gate.value,
            "action": command.action.value,
            "activation_id": str(command.activation_id),
            "episode_id": str(command.episode_id) if command.episode_id else None,
            "extension_id": str(command.extension_id) if command.extension_id else None,
            "expected_revision": command.expected_revision,
            "expected_content_revision": command.expected_content_revision,
            "workflow": "v3",
        },
        correlation_id=correlation_id,
        occurred_at=now,
    )
    return approval_id


__all__ = ["record_v3_decision"]

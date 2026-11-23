"""A-T2 (V3-AT-2): the V3 decision transaction, positive and negative (A1 §5).

The LOCK handler here is a TEST handler — intrinsic provenance (``is_test_handler`` set
at class definition, N1-13), registrable only into a ``for_testing`` registry and
refused by ``validate_for_production()`` (N1R-12). B+ replaces it with real handlers.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any
from uuid import UUID

import pytest

from microdrama.contracts.enums import ApprovalAction, GateType
from microdrama.contracts.errors import (
    GateNotReady,
    NotAvailable,
    NotFound,
    PolicyDenied,
    SchemaInvalid,
    StaleRevision,
    Unauthorized,
)
from microdrama.contracts.hashing import canonical_hash
from microdrama.contracts.principals import Principal
from microdrama.contracts.v3 import RevisionNoteTarget, RevisionTargetKind, V3DecisionCommand
from microdrama.core.v3_gates import (
    GateBinding,
    GateHandlerRegistry,
    V3DecisionService,
)
from microdrama.persistence.db import Database, Tx, insert_row
from microdrama.testing.seed import season_scope

pytestmark = pytest.mark.db

_UNIT_ID = UUID("11111111-2222-3333-4444-555555555555")


class StoryLockTestHandler:
    """The one test-world LOCK handler A1 ships (test-module intrinsic provenance)."""

    gate = GateType.STORY_LOCK
    is_test_handler = True  # N1-13: set at definition, never a register flag
    fail_callback = False  # a test flips this to prove full rollback

    def __init__(self, tracks: Any) -> None:
        self._tracks = tracks
        self.callback_ran = 0

    def binding(
        self, tx: Tx, *, season_id: UUID, episode_id: UUID | None, extension_id: UUID | None
    ) -> GateBinding:
        scope_hash = tx.fetchval(
            "SELECT approved_scope_hash FROM seasons WHERE id = %s", (season_id,)
        )
        if scope_hash is None:
            raise GateNotReady("the season has no approved scope to bind")
        return GateBinding(
            gate=self.gate,
            season_id=season_id,
            episode_id=None,
            extension_id=None,
            activation_id=uuid.UUID(int=0),
            binding_sha256=scope_hash,
            binding_units=(RevisionNoteTarget(kind=RevisionTargetKind.STORY_UNIT, id=_UNIT_ID),),
            content_revision=-1,
            decision_revision=-1,
        )

    def conditions(self, tx: Tx, binding: GateBinding) -> list[str]:
        return []

    def on_decision(
        self,
        tx: Tx,
        *,
        principal: Any,
        command: V3DecisionCommand,
        binding: GateBinding,
        approval_event_id: UUID,
        now: datetime,
        correlation_id: UUID,
    ) -> None:
        self.callback_ran += 1
        if type(self).fail_callback:
            raise RuntimeError("injected callback failure")
        if command.action is ApprovalAction.APPROVE:
            self._tracks.advance_planning_for_decision(
                tx,
                season_id=command.season_id,
                to="STORY_LOCKED",
                now=now,
                correlation_id=correlation_id,
            )


class ForeignHandler(StoryLockTestHandler):
    """A second intrinsically-test handler (injection tests)."""


@pytest.fixture
def world(db: Database, offline_settings, tmp_path):
    from microdrama.pipeline.world import build_pipeline_world

    return build_pipeline_world(offline_settings, db)


_OWNER_SEQ = iter(range(10_000))


def _seed_v3_scope(db: Database, world, *, planning_state: str = "PLANNED") -> dict:
    """A V3 season + track + owner + one open STORY_LOCK activation."""
    principal = world.human_owner(f"v3-owner-{next(_OWNER_SEQ)}", "pw-decision-test-1")
    owner_row = None
    with world.db.transaction(readonly=True) as tx:
        owner_row = tx.fetchone(
            "SELECT owner_id FROM human_sessions WHERE id = %s", (principal.session_id,)
        )
    owner_id = owner_row["owner_id"]
    with db.transaction() as tx:
        season_id = uuid.uuid4()
        insert_row(
            tx,
            "seasons",
            {
                "id": season_id,
                "state": "PROPOSED",
                "title_th": "ฤดูกาล v3",
                "title_en": "V3 season",
                "approved_scope_hash": canonical_hash(season_scope()),
                "workflow_version": "v3",
            },
        )
        insert_row(
            tx,
            "season_owners",
            {"season_id": season_id, "owner_id": owner_id, "source": "CREATOR_AT_CREATION"},
        )
        insert_row(
            tx,
            "season_tracks",
            {
                "id": uuid.uuid4(),
                "season_id": season_id,
                "planning_state": planning_state,
                "release_state": "NOT_SCHEDULED",
            },
        )
        handler = StoryLockTestHandler(world.v3_tracks)
        activation_id = world.v3_tracks.open_gate(
            tx,
            gate=GateType.STORY_LOCK,
            season_id=season_id,
            binding_sha256=canonical_hash(season_scope()),
        )
    registry = GateHandlerRegistry(for_testing=True)
    registry.register(handler)
    service = V3DecisionService(
        db,
        clock=world.fakes.clock,
        ids=world.fakes.ids,
        idempotency=world.idempotency,
        registry=registry,
    )
    return {
        "season_id": season_id,
        "principal": principal,
        "activation_id": activation_id,
        "service": service,
        "handler": handler,
        "binding": canonical_hash(season_scope()),
        "owner_id": owner_id,
    }


def _command(scope: dict, *, action: ApprovalAction, **overrides: Any) -> V3DecisionCommand:
    payload: dict[str, Any] = {
        "gate": GateType.STORY_LOCK.value,
        "action": action.value,
        "season_id": str(scope["season_id"]),
        "activation_id": str(scope["activation_id"]),
        "expected_revision": 0,
        "expected_content_revision": 0,
        "binding_sha256": scope["binding"],
        "idempotency_key": f"a-t2-{uuid.uuid4().hex[:12]}",
    }
    if action is ApprovalAction.REVISE:
        payload["notes"] = [
            {
                "note_key": "reversal",
                "body": "Land the reversal on Fon's lie.",
                "targets": [{"kind": "story_unit", "id": str(_UNIT_ID)}],
            }
        ]
    elif action is ApprovalAction.APPROVE:
        # B1 §5 D2: a STORY LOCK Approve carries its proposal target (a stable
        # synthetic slot id — this file's gates have no proposal rounds).
        payload["target"] = {"kind": "proposal", "id": str(_UNIT_ID)}
    payload.update(overrides)
    return V3DecisionCommand.model_validate(payload)


# --- positives ---------------------------------------------------------------------------------


def test_approve_records_activates_and_advances(db: Database, world) -> None:
    scope = _seed_v3_scope(db, world)
    result = scope["service"].decide(
        scope["principal"], scope["season_id"], _command(scope, action=ApprovalAction.APPROVE)
    )
    assert result.status_code == 202 and not result.replayed
    assert result.body["action"] == "APPROVE"
    with db.transaction(readonly=True) as tx:
        approval = tx.fetchone(
            "SELECT * FROM approval_events WHERE entity_type = 'season' AND entity_id = %s",
            (scope["season_id"],),
        )
        assert approval is not None and approval["activation_id"] == scope["activation_id"]
        assert approval["action"] == "APPROVE" and approval["gate_type"] == "STORY_LOCK"
        decided = tx.fetchone(
            "SELECT kind, approval_event_id FROM gate_activation_events WHERE activation_id = %s",
            (scope["activation_id"],),
        )
        assert decided["kind"] == "DECIDED"
        assert str(decided["approval_event_id"]) == str(approval["id"])
        track = tx.fetchone(
            "SELECT planning_state, revision FROM season_tracks WHERE season_id = %s",
            (scope["season_id"],),
        )
        assert track["planning_state"] == "STORY_LOCKED"  # §5 step 8: handler transition
        assert track["revision"] == 1  # §5 step 9: advanced exactly once


def test_revise_records_notes_and_advances(db: Database, world) -> None:
    scope = _seed_v3_scope(db, world)
    result = scope["service"].decide(
        scope["principal"], scope["season_id"], _command(scope, action=ApprovalAction.REVISE)
    )
    assert result.status_code == 202
    with db.transaction(readonly=True) as tx:
        notes = tx.fetchall(
            "SELECT * FROM season_revision_notes WHERE season_id = %s",
            (scope["season_id"],),
        )
        assert len(notes) == 1 and notes[0]["note_key"] == "reversal"
        track = tx.fetchone(
            "SELECT planning_state, revision FROM season_tracks WHERE season_id = %s",
            (scope["season_id"],),
        )
        assert track["planning_state"] == "PLANNED"  # revise moves nothing
        assert track["revision"] == 1
        assert (
            tx.fetchval(
                "SELECT count(*) FROM feedback_events WHERE approval_event_id IN "
                "(SELECT id FROM approval_events WHERE entity_id = %s)",
                (scope["season_id"],),
            )
            == 0
        )


def test_reject_records_reason_empty_feedback_advances(db: Database, world) -> None:
    scope = _seed_v3_scope(db, world)
    result = scope["service"].decide(
        scope["principal"],
        scope["season_id"],
        _command(scope, action=ApprovalAction.REJECT, reason="arc needs a rewrite"),
    )
    assert result.status_code == 202
    with db.transaction(readonly=True) as tx:
        approval = tx.fetchone(
            "SELECT action, reason, feedback FROM approval_events WHERE entity_id = %s",
            (scope["season_id"],),
        )
        assert approval["action"] == "REJECT"
        assert approval["reason"] == "arc needs a rewrite"  # N1R-7
        assert approval["feedback"] == []
        track = tx.fetchone(
            "SELECT planning_state, revision FROM season_tracks WHERE season_id = %s",
            (scope["season_id"],),
        )
        assert track["planning_state"] == "PLANNED"  # no story authority
        assert track["revision"] == 1  # the activation still closes and advances


def test_idempotent_replay_returns_the_stored_response(db: Database, world) -> None:
    scope = _seed_v3_scope(db, world)
    command = _command(scope, action=ApprovalAction.APPROVE, idempotency_key="replay-me-0001")
    first = scope["service"].decide(scope["principal"], scope["season_id"], command)
    second = scope["service"].decide(scope["principal"], scope["season_id"], command)
    assert first.body == second.body
    assert second.replayed is True
    with db.transaction(readonly=True) as tx:
        assert (
            tx.fetchval(
                "SELECT count(*) FROM approval_events WHERE entity_id = %s",
                (scope["season_id"],),
            )
            == 1
        )


# --- A1V-3/A1V-9 (fix round 1): the fence advance and the §6 event set --------------------------


def _season_event_types(db: Database, season_id) -> list[str]:
    with db.transaction(readonly=True) as tx:
        return [
            row["event_type"]
            for row in tx.fetchall(
                "SELECT event_type FROM domain_events WHERE aggregate_id = %s "
                "AND event_type <> 'gate.opened'",
                (season_id,),
            )
        ]


def test_lock_approve_advances_the_content_fence(db: Database, world) -> None:
    """§6 AR-6 (A1V-3): a STORY_LOCK APPROVE advances the content fence with the
    decision revision — exactly once, written by the transaction's single writer."""
    scope = _seed_v3_scope(db, world)
    result = scope["service"].decide(
        scope["principal"], scope["season_id"], _command(scope, action=ApprovalAction.APPROVE)
    )
    assert result.status_code == 202
    with db.transaction(readonly=True) as tx:
        track = tx.fetchone(
            "SELECT planning_state, revision, content_revision FROM season_tracks "
            "WHERE season_id = %s",
            (scope["season_id"],),
        )
    assert track["planning_state"] == "STORY_LOCKED"
    assert track["revision"] == 1
    assert track["content_revision"] == 1  # the lock decision moved the fence (A1V-3)


def test_lock_reject_and_revise_advance_only_the_revision(db: Database, world) -> None:
    """§6 AR-6 (A1V-3): only APPROVE moves the fence on a lock gate; REVISE/REJECT
    advance the decision revision once and leave the fence untouched."""
    for action, extra in (
        (ApprovalAction.REJECT, {"reason": "not yet"}),
        (ApprovalAction.REVISE, {}),
    ):
        scope = _seed_v3_scope(db, world)
        scope["service"].decide(
            scope["principal"], scope["season_id"], _command(scope, action=action, **extra)
        )
        with db.transaction(readonly=True) as tx:
            track = tx.fetchone(
                "SELECT planning_state, revision, content_revision FROM season_tracks "
                "WHERE season_id = %s",
                (scope["season_id"],),
            )
        assert track["planning_state"] == "PLANNED"
        assert track["revision"] == 1  # the activation still closes and advances
        assert track["content_revision"] == 0  # the fence never moves without APPROVE


def test_every_decision_appends_the_gate_decided_event(db: Database, world) -> None:
    """§6 (A1V-9): the decision's event set is approval.recorded, gate.decided and
    track.advanced — appended transactionally, once per decision."""
    for action, extra in (
        (ApprovalAction.APPROVE, {}),
        (ApprovalAction.REVISE, {}),
        (ApprovalAction.REJECT, {"reason": "no"}),
    ):
        scope = _seed_v3_scope(db, world)
        scope["service"].decide(
            scope["principal"], scope["season_id"], _command(scope, action=action, **extra)
        )
        types = _season_event_types(db, scope["season_id"])
        assert types.count("approval.recorded") == 1, (action, types)
        assert types.count("gate.decided") == 1, (action, types)  # A1V-9 (red)
        assert types.count("track.advanced") == 1, (action, types)  # A1V-9 (red on REJECT/REVISE)


def test_decision_events_replay_never_duplicates(db: Database, world) -> None:
    scope = _seed_v3_scope(db, world)
    command = _command(scope, action=ApprovalAction.APPROVE, idempotency_key="events-0001")
    scope["service"].decide(scope["principal"], scope["season_id"], command)
    scope["service"].decide(scope["principal"], scope["season_id"], command)  # replay
    types = _season_event_types(db, scope["season_id"])
    assert types.count("gate.decided") == 1 and types.count("track.advanced") == 1


# --- negatives ---------------------------------------------------------------------------------


def test_foreign_owner_is_not_found_before_any_workflow_or_state_error(db, world) -> None:
    scope = _seed_v3_scope(db, world)
    stranger = world.human_owner("v3-stranger", "pw-stranger-test-1")
    with pytest.raises(NotFound):
        scope["service"].decide(
            stranger, scope["season_id"], _command(scope, action=ApprovalAction.APPROVE)
        )


def test_service_credential_is_refused(db, world) -> None:
    scope = _seed_v3_scope(db, world)
    machine = Principal(principal_id="svc:test-decider", kind="SCHEDULER")
    with pytest.raises((PolicyDenied, Unauthorized)):
        scope["service"].decide(
            machine, scope["season_id"], _command(scope, action=ApprovalAction.APPROVE)
        )


def test_wrong_hash_revision_and_content_revision_are_distinct(db, world) -> None:
    scope = _seed_v3_scope(db, world)
    with pytest.raises(StaleRevision):
        scope["service"].decide(
            scope["principal"],
            scope["season_id"],
            _command(scope, action=ApprovalAction.APPROVE, binding_sha256="ee" * 32),
        )
    with pytest.raises(StaleRevision):
        scope["service"].decide(
            scope["principal"],
            scope["season_id"],
            _command(scope, action=ApprovalAction.APPROVE, expected_revision=9),
        )
    with pytest.raises(StaleRevision):
        scope["service"].decide(
            scope["principal"],
            scope["season_id"],
            _command(scope, action=ApprovalAction.APPROVE, expected_content_revision=7),
        )


def test_wrong_or_closed_activation_id_is_gate_not_ready(db, world) -> None:
    scope = _seed_v3_scope(db, world)
    with pytest.raises(GateNotReady):
        scope["service"].decide(
            scope["principal"],
            scope["season_id"],
            _command(scope, action=ApprovalAction.APPROVE, activation_id=str(uuid.uuid4())),
        )
    # Decide once; the SAME activation is then closed — an old page naming it never
    # matches a replacement over unchanged content (N1R-4).
    scope["service"].decide(
        scope["principal"], scope["season_id"], _command(scope, action=ApprovalAction.APPROVE)
    )
    with pytest.raises(GateNotReady):
        scope["service"].decide(
            scope["principal"],
            scope["season_id"],
            _command(
                scope,
                action=ApprovalAction.APPROVE,
                expected_revision=1,
                idempotency_key="second-try-0001",
            ),
        )
    # A FRESH activation over unchanged content IS decidable (N1-15). The lock
    # APPROVE advanced the content fence with the revision (§6 AR-6, A1V-3), so the
    # replacement page is prepared against fence 1.
    with world.db.transaction() as tx:
        fresh = world.v3_tracks.open_gate(
            tx,
            gate=GateType.STORY_LOCK,
            season_id=scope["season_id"],
            binding_sha256=scope["binding"],
        )
    result = scope["service"].decide(
        scope["principal"],
        scope["season_id"],
        _command(
            scope,
            action=ApprovalAction.REVISE,
            activation_id=str(fresh),
            expected_revision=1,
            expected_content_revision=1,
        ),
    )
    assert result.status_code == 202


def test_superseded_activation_is_gate_not_ready(db, world) -> None:
    scope = _seed_v3_scope(db, world)
    with world.db.transaction() as tx:
        world.v3_tracks.supersede_gate(tx, activation_id=scope["activation_id"])
    with pytest.raises(GateNotReady):
        scope["service"].decide(
            scope["principal"], scope["season_id"], _command(scope, action=ApprovalAction.APPROVE)
        )


def test_not_available_preflight_leaves_no_idempotency_record(db, world) -> None:
    """A gate with NO handler (here: CAST_LOCK) refuses before any write (N1-12)."""
    scope = _seed_v3_scope(db, world)
    command = V3DecisionCommand.model_validate(
        {
            "gate": "CAST_LOCK",
            "action": "APPROVE",
            "season_id": str(scope["season_id"]),
            "activation_id": str(scope["activation_id"]),
            "expected_revision": 0,
            "expected_content_revision": 0,
            "binding_sha256": scope["binding"],
            "idempotency_key": "no-handler-0001",
        }
    )
    with pytest.raises(NotAvailable):
        scope["service"].decide(scope["principal"], scope["season_id"], command)
    with db.transaction(readonly=True) as tx:
        assert (
            tx.fetchval(
                "SELECT count(*) FROM idempotency_records WHERE idempotency_key = 'no-handler-0001'"
            )
            == 0
        )
        assert (
            tx.fetchval(
                "SELECT count(*) FROM approval_events WHERE entity_id = %s",
                (scope["season_id"],),
            )
            == 0
        )


def test_note_target_outside_the_binding_is_422(db, world) -> None:
    scope = _seed_v3_scope(db, world)
    outside = str(uuid.uuid4())
    with pytest.raises(SchemaInvalid):
        scope["service"].decide(
            scope["principal"],
            scope["season_id"],
            _command(
                scope,
                action=ApprovalAction.REVISE,
                notes=[
                    {
                        "note_key": "bad",
                        "body": "targets something outside the binding",
                        "targets": [{"kind": "story_unit", "id": outside}],
                    }
                ],
            ),
        )


def test_callback_failure_rolls_everything_back(db, world) -> None:
    scope = _seed_v3_scope(db, world)
    StoryLockTestHandler.fail_callback = True
    try:
        with pytest.raises(RuntimeError):
            scope["service"].decide(
                scope["principal"],
                scope["season_id"],
                _command(scope, action=ApprovalAction.APPROVE, idempotency_key="boom-0001"),
            )
        with db.transaction(readonly=True) as tx:
            assert (
                tx.fetchval(
                    "SELECT count(*) FROM approval_events WHERE entity_id = %s",
                    (scope["season_id"],),
                )
                == 0
            )
            assert (
                tx.fetchval(
                    "SELECT count(*) FROM gate_activation_events WHERE activation_id = %s",
                    (scope["activation_id"],),
                )
                == 0
            )
            track = tx.fetchone(
                "SELECT revision FROM season_tracks WHERE season_id = %s",
                (scope["season_id"],),
            )
            assert track["revision"] == 0
            assert (
                tx.fetchval(
                    "SELECT count(*) FROM idempotency_records WHERE idempotency_key = 'boom-0001'"
                )
                == 0
            )
            assert (
                tx.fetchval(
                    "SELECT count(*) FROM domain_events WHERE aggregate_id = %s "
                    "AND event_type IN ('approval.recorded', 'track.advanced', 'gate.decided')",
                    (scope["season_id"],),
                )
                == 0  # the seed's gate.opened stays; no decision-time event does
            )
    finally:
        StoryLockTestHandler.fail_callback = False


# --- the production injection boundary (N1-13/N1R-12) -----------------------------------------


def test_validate_for_production_rejects_test_handlers_and_test_registries(db, world) -> None:
    from microdrama.core.v3_gates import build_v3_decision_service

    # The normal composition boundary passes with zero handlers...
    build_v3_decision_service(
        db, clock=world.fakes.clock, ids=world.fakes.ids, idempotency=world.idempotency
    )
    # ...and refuses an intrinsically-test handler in a production registry...
    production = GateHandlerRegistry()
    with pytest.raises(NotAvailable):
        production.register(StoryLockTestHandler(world.v3_tracks))
    # ...and refuses a test-enabled registry handed to the boundary, and a test handler
    # joining it, composed EXACTLY as the A1 factory composes (A6 must reuse this).
    test_registry = GateHandlerRegistry(for_testing=True)
    test_registry.register(ForeignHandler(world.v3_tracks))
    with pytest.raises(NotAvailable):
        test_registry.validate_for_production()


def test_a_test_registry_never_reaches_production_through_the_factory(db, world) -> None:
    """The factory wires validate_for_production at composition time (N1R-12)."""
    from microdrama.core.v3_gates import build_v3_decision_service

    service = build_v3_decision_service(
        db, clock=world.fakes.clock, ids=world.fakes.ids, idempotency=world.idempotency
    )
    with pytest.raises(NotAvailable):
        service._registry.register(StoryLockTestHandler(world.v3_tracks))


# --- A1V-8 (fix round 1): track errors never precede owner-scoped NotFound -----------------------


def _seed_untracked_v3_season(db: Database, world) -> dict:
    """A V3 season with an owner but NO season_tracks row — the scope whose track
    errors used to leak its workflow state to a foreign owner (A1V-8)."""
    principal = world.human_owner(f"v3-owner-{next(_OWNER_SEQ)}", "pw-a1v8-test-1")
    with world.db.transaction(readonly=True) as tx:
        owner_id = tx.fetchone(
            "SELECT owner_id FROM human_sessions WHERE id = %s", (principal.session_id,)
        )["owner_id"]
    with db.transaction() as tx:
        season_id = uuid.uuid4()
        insert_row(
            tx,
            "seasons",
            {
                "id": season_id,
                "state": "PROPOSED",
                "title_th": "ฤดูกาล v3",
                "title_en": "V3 season",
                "approved_scope_hash": canonical_hash(season_scope()),
                "workflow_version": "v3",
            },
        )
        insert_row(
            tx,
            "season_owners",
            {"season_id": season_id, "owner_id": owner_id, "source": "CREATOR_AT_CREATION"},
        )
    registry = GateHandlerRegistry(for_testing=True)
    registry.register(StoryLockTestHandler(world.v3_tracks))
    service = V3DecisionService(
        db,
        clock=world.fakes.clock,
        ids=world.fakes.ids,
        idempotency=world.idempotency,
        registry=registry,
    )
    return {
        "season_id": season_id,
        "principal": principal,
        "activation_id": uuid.uuid4(),  # never reached: the track errors fire first
        "service": service,
        "binding": canonical_hash(season_scope()),
    }


def test_a1v8_a_foreign_scope_without_a_track_is_not_found(db, world) -> None:
    """The untracked-scope GateNotReady used to fire before the ownership check,
    exposing the scope's track existence to a stranger (A1V-8)."""
    scope = _seed_untracked_v3_season(db, world)
    stranger = world.human_owner("v3-stranger-a1v8", "pw-stranger-a1v8-1")
    with pytest.raises(NotFound):
        scope["service"].decide(
            stranger, scope["season_id"], _command(scope, action=ApprovalAction.APPROVE)
        )


def test_a1v8_an_owner_without_a_track_still_gets_gate_not_ready(db, world) -> None:
    """The rightful owner keeps the honest state error once no existence can leak."""
    scope = _seed_untracked_v3_season(db, world)
    with pytest.raises(GateNotReady):
        scope["service"].decide(
            scope["principal"], scope["season_id"], _command(scope, action=ApprovalAction.APPROVE)
        )


def test_a1v8_a_foreign_named_extension_is_not_found(db, world) -> None:
    """A tracked foreign scope plus a nonexistent extension used to answer
    GateNotReady("the named extension does not exist") — a track-shaped leak."""
    scope = _seed_v3_scope(db, world)
    stranger = world.human_owner("v3-stranger-a1v8-x", "pw-stranger-a1v8-x-1")
    with pytest.raises(NotFound):
        scope["service"].decide(
            stranger,
            scope["season_id"],
            _command(scope, action=ApprovalAction.APPROVE, extension_id=str(uuid.uuid4())),
        )


def test_a1v8_a_missing_season_is_not_found_before_any_track_error(db, world) -> None:
    """A nonexistent season answers NotFound, never a track error."""
    scope = _seed_untracked_v3_season(db, world)
    ghost = uuid.uuid4()
    with pytest.raises(NotFound):
        scope["service"].decide(
            scope["principal"],
            ghost,
            _command(
                scope,
                action=ApprovalAction.APPROVE,
                season_id=str(ghost),
                idempotency_key=f"a1v8-{uuid.uuid4().hex[:12]}",
            ),
        )

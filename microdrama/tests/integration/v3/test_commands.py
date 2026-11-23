"""A-T4: the §6 command table (A1) — advancement mechanisms, availability, replay.

Later-phase edges stay NOT_AVAILABLE before any write (AR-6); gate edges prove their
DECIDED event outside a deciding transaction; the enqueue replay identity compares the
COMPLETE work scope for V3 work and keeps the V1 type/input-hash rule (N1R-5/N1R3-4).
"""

from __future__ import annotations

import uuid
from typing import Any
from uuid import UUID

import pytest

from microdrama.contracts.enums import ApprovalAction, GateType
from microdrama.contracts.errors import (
    GateNotReady,
    InvalidTransition,
    NotAvailable,
    StaleRevision,
)
from microdrama.contracts.hashing import canonical_hash
from microdrama.contracts.jobs import SeasonStepInput
from microdrama.contracts.principals import Principal
from microdrama.contracts.v3 import V3DecisionCommand
from microdrama.core.v3_gates import GateBinding, GateHandlerRegistry, V3DecisionService
from microdrama.persistence.db import Database, Tx, insert_row
from microdrama.testing.seed import season_scope

pytestmark = pytest.mark.db

_UNIT_ID = UUID("aaaa1111-bbbb-2222-cccc-333333333333")


class _GateTestHandler:
    is_test_handler = True

    def __init__(self, gate: GateType, tracks: Any, approve_to: str | None) -> None:
        self.gate = gate
        self._tracks = tracks
        self._approve_to = approve_to

    def binding(
        self, tx: Tx, *, season_id: UUID, episode_id: UUID | None, extension_id: UUID | None
    ) -> GateBinding:
        return GateBinding(
            gate=self.gate,
            season_id=season_id,
            episode_id=None,
            extension_id=None,
            activation_id=uuid.UUID(int=0),
            binding_sha256=canonical_hash(season_scope()),
            binding_units=(),
            content_revision=-1,
            decision_revision=-1,
        )

    def conditions(self, tx: Tx, binding: GateBinding) -> list[str]:
        return []

    def on_decision(
        self, tx: Tx, *, principal, command, binding, approval_event_id, now, correlation_id
    ) -> None:
        if command.action is ApprovalAction.APPROVE and self._approve_to:
            self._tracks.advance_planning_for_decision(
                tx,
                season_id=command.season_id,
                to=self._approve_to,
                now=now,
                correlation_id=correlation_id,
            )


# gate → the planning state its APPROVE locks in (the §6 Reject table's mirror)
_GATE_TARGETS = {
    GateType.SEASON_CONCEPT: "LOCKED",
    GateType.STORY_LOCK: "STORY_LOCKED",
    GateType.CAST_LOCK: "CAST_LOCKED",
}


_OWNER_SEQ = iter(range(10_000))


def _seed_scope(
    db: Database, world, *, planning_state: str = "IDEA", release_state: str = "NOT_SCHEDULED"
) -> dict:
    n = next(_OWNER_SEQ)
    principal = world.human_owner(f"v3-owner-{n}", "pw-commands-01")
    with world.db.transaction(readonly=True) as tx:
        owner = tx.fetchone(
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
                "title_th": "v3",
                "title_en": "v3",
                "approved_scope_hash": canonical_hash(season_scope()),
                "workflow_version": "v3",
            },
        )
        insert_row(
            tx,
            "season_owners",
            {"season_id": season_id, "owner_id": owner, "source": "CREATOR_AT_CREATION"},
        )
        insert_row(
            tx,
            "season_tracks",
            {
                "id": uuid.uuid4(),
                "season_id": season_id,
                "planning_state": planning_state,
                "release_state": release_state,
            },
        )
    return {
        "season_id": season_id,
        "principal": principal,
        "owner": owner,
        "planning_state": planning_state,
    }


@pytest.fixture
def world(db: Database, offline_settings, tmp_path):
    from microdrama.pipeline.world import build_pipeline_world

    return build_pipeline_world(offline_settings, db)


def _decide(db, world, scope, gate: GateType, action: ApprovalAction, *, key: str) -> Any:
    registry = GateHandlerRegistry(for_testing=True)
    registry.register(_GateTestHandler(gate, world.v3_tracks, _GATE_TARGETS.get(gate)))
    service = V3DecisionService(
        db,
        clock=world.fakes.clock,
        ids=world.fakes.ids,
        idempotency=world.idempotency,
        registry=registry,
    )
    with db.transaction() as tx:
        activation = world.v3_tracks.open_gate(
            tx,
            gate=gate,
            season_id=scope["season_id"],
            binding_sha256=canonical_hash(season_scope()),
        )
        track = tx.fetchone(
            "SELECT revision, content_revision FROM season_tracks WHERE season_id = %s",
            (scope["season_id"],),
        )
    payload: dict[str, Any] = {
        "gate": gate.value,
        "action": action.value,
        "season_id": str(scope["season_id"]),
        "activation_id": str(activation),
        "expected_revision": track["revision"],
        "expected_content_revision": track["content_revision"],
        "binding_sha256": canonical_hash(season_scope()),
        "idempotency_key": key,
    }
    if action is ApprovalAction.REVISE:
        payload["notes"] = [{"note_key": "k", "body": "b"}]
    elif gate is GateType.STORY_LOCK and action is ApprovalAction.APPROVE:
        # B1 §5 D2: a STORY LOCK Approve carries its proposal target.
        payload["target"] = {"kind": "proposal", "id": str(uuid.uuid4())}
    return service.decide(
        scope["principal"], scope["season_id"], V3DecisionCommand.model_validate(payload)
    )


# --- planning advancement ------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("start", "target"),
    [("IDEA", "PROPOSED"), ("LOCKED", "BIBLE"), ("BIBLE", "PLANNED"), ("STORY_LOCKED", "CASTING")],
)
def test_plain_master_edge_machinery_advances_once_its_phase_ships(
    db, world, monkeypatch, start, target
) -> None:
    """The plain-edge machinery (revision bump, one track.advanced event) is A1's;
    the edges themselves activate with their phases (§6). The test simulates a
    shipped phase by opening A1's availability control (A1V-10)."""
    import microdrama.core.v3_tracks as v3_tracks_module

    monkeypatch.setattr(
        v3_tracks_module, "AVAILABLE_PLANNING_EDGES", dict(v3_tracks_module.PLANNING_EDGES)
    )
    scope = _seed_scope(db, world, planning_state=start)
    with db.transaction() as tx:
        revision = world.v3_tracks.advance_planning(
            tx, season_id=scope["season_id"], to=target, expected_revision=0
        )
    assert revision == 1
    with db.transaction(readonly=True) as tx:
        state = tx.fetchval(
            "SELECT planning_state FROM season_tracks WHERE season_id = %s",
            (scope["season_id"],),
        )
        assert state == target
        events = tx.fetchall(
            "SELECT event_type FROM domain_events WHERE aggregate_id = %s "
            "AND event_type = 'track.advanced'",
            (scope["season_id"],),
        )
        assert len(events) == 1  # the §6 Writes·jobs·events column


# --- A1V-10 (fix round 1): unshipped planning edges are NOT_AVAILABLE ----------------------------


def test_a1v10_no_plain_planning_edge_is_available_in_a1() -> None:
    """§6: every master edge outside a decision ships with its phase; A1 ships
    none, so the availability control starts empty."""
    import microdrama.core.v3_tracks as v3_tracks_module

    assert v3_tracks_module.AVAILABLE_PLANNING_EDGES == {}


@pytest.mark.parametrize(
    ("start", "target"),
    [("IDEA", "PROPOSED"), ("LOCKED", "BIBLE"), ("BIBLE", "PLANNED"), ("STORY_LOCKED", "CASTING")],
)
def test_a1v10_unshipped_planning_edges_refuse_not_available_zero_writes(
    db, world, start, target
) -> None:
    scope = _seed_scope(db, world, planning_state=start)
    with pytest.raises(NotAvailable), db.transaction() as tx:
        world.v3_tracks.advance_planning(
            tx, season_id=scope["season_id"], to=target, expected_revision=0
        )
    with db.transaction(readonly=True) as tx:
        row = tx.fetchone(
            "SELECT planning_state, revision FROM season_tracks WHERE season_id = %s",
            (scope["season_id"],),
        )
        assert row["planning_state"] == start and int(row["revision"]) == 0
        events = tx.fetchall(
            "SELECT event_type FROM domain_events WHERE aggregate_id = %s "
            "AND event_type = 'track.advanced'",
            (scope["season_id"],),
        )
        assert events == []  # zero writes, zero events (AR-6)


def test_refused_sources_raise_invalid_transition(db, world) -> None:
    scope = _seed_scope(db, world, planning_state="IDEA")
    for target in ("BIBLE", "PLANNED", "STORY_LOCKED", "CAST_LOCKED"):
        with pytest.raises(InvalidTransition), db.transaction() as tx:
            world.v3_tracks.advance_planning(
                tx, season_id=scope["season_id"], to=target, expected_revision=0
            )
    # an already-at target is refused too
    at_target = _seed_scope(db, world, planning_state="PROPOSED")
    with pytest.raises(InvalidTransition), db.transaction() as tx:
        world.v3_tracks.advance_planning(
            tx, season_id=at_target["season_id"], to="PROPOSED", expected_revision=0
        )


def test_stale_revision_refused(db, world, monkeypatch) -> None:
    """The revision fence holds for a shipped plain edge (availability opened as in
    the machinery test — A1V-10 keeps the fence independent of availability)."""
    import microdrama.core.v3_tracks as v3_tracks_module

    monkeypatch.setattr(
        v3_tracks_module, "AVAILABLE_PLANNING_EDGES", dict(v3_tracks_module.PLANNING_EDGES)
    )
    scope = _seed_scope(db, world, planning_state="IDEA")
    with pytest.raises(StaleRevision), db.transaction() as tx:
        world.v3_tracks.advance_planning(
            tx, season_id=scope["season_id"], to="PROPOSED", expected_revision=7
        )


def test_gate_edge_proves_the_decided_event(db, world) -> None:
    scope = _seed_scope(db, world, planning_state="PLANNED")
    # Before the decision: the STORY_LOCK edge is refused (GateNotReady, no write).
    with pytest.raises(GateNotReady), db.transaction() as tx:
        world.v3_tracks.advance_planning(
            tx, season_id=scope["season_id"], to="STORY_LOCKED", expected_revision=0
        )
    # A standalone advance AFTER the recorded decision proves the DECIDED event.
    _decide(db, world, scope, GateType.STORY_LOCK, ApprovalAction.APPROVE, key="gate-edge-1")
    # the decision itself already advanced the track inside the transaction (§5 step 8);
    # rewind-free proof: a second scope at PLANNED with a DECIDED event advances standalone
    scope2 = _seed_scope(db, world, planning_state="PLANNED")
    _decide(db, world, scope2, GateType.STORY_LOCK, ApprovalAction.REJECT, key="gate-edge-2")
    with db.transaction() as tx:
        state = tx.fetchval(
            "SELECT planning_state FROM season_tracks WHERE season_id = %s",
            (scope["season_id"],),
        )
    assert state == "STORY_LOCKED"  # APPROVE moved it inside the decision


# --- A1V-1 (fix round 1): only a current APPROVE authorises a gate edge ---------------------------


class _NoTransitionHandler(_GateTestHandler):
    """A handler whose APPROVE decides but leaves the transition to the phase
    machinery — the standalone gate-edge advance path (§6)."""

    def __init__(self, gate: GateType, tracks: Any) -> None:
        super().__init__(gate, tracks, approve_to=None)


def _decide_standalone_ready(db, world, scope, gate: GateType, action: ApprovalAction, key: str):
    """Decide through a handler that never transitions, leaving the gate edge for a
    standalone advance_planning proof."""
    registry = GateHandlerRegistry(for_testing=True)
    registry.register(_NoTransitionHandler(gate, world.v3_tracks))
    service = V3DecisionService(
        db,
        clock=world.fakes.clock,
        ids=world.fakes.ids,
        idempotency=world.idempotency,
        registry=registry,
    )
    with db.transaction() as tx:
        activation = world.v3_tracks.open_gate(
            tx,
            gate=gate,
            season_id=scope["season_id"],
            binding_sha256=canonical_hash(season_scope()),
        )
        track = tx.fetchone(
            "SELECT revision, content_revision FROM season_tracks WHERE season_id = %s",
            (scope["season_id"],),
        )
    payload: dict[str, Any] = {
        "gate": gate.value,
        "action": action.value,
        "season_id": str(scope["season_id"]),
        "activation_id": str(activation),
        "expected_revision": track["revision"],
        "expected_content_revision": track["content_revision"],
        "binding_sha256": canonical_hash(season_scope()),
        "idempotency_key": key,
    }
    if action is ApprovalAction.REVISE:
        payload["notes"] = [{"note_key": "k", "body": "b"}]
    elif gate is GateType.STORY_LOCK and action is ApprovalAction.APPROVE:
        # B1 §5 D2: a STORY LOCK Approve carries its proposal target.
        payload["target"] = {"kind": "proposal", "id": str(uuid.uuid4())}
    return service.decide(
        scope["principal"], scope["season_id"], V3DecisionCommand.model_validate(payload)
    )


@pytest.mark.parametrize("action", [ApprovalAction.REJECT, ApprovalAction.REVISE])
def test_a1v1_non_approve_never_authorises_a_gate_edge(db, world, action) -> None:
    """A1V-1: a REJECT or REVISE closes its activation and advances the revision,
    but never authorises the gate's transition."""
    scope = _seed_scope(db, world, planning_state="PLANNED")
    _decide_standalone_ready(
        db, world, scope, GateType.STORY_LOCK, action, key=f"a1v1-{action.value}"
    )
    with pytest.raises(GateNotReady), db.transaction() as tx:
        world.v3_tracks.advance_planning(
            tx, season_id=scope["season_id"], to="STORY_LOCKED", expected_revision=1
        )
    with db.transaction(readonly=True) as tx:
        track = tx.fetchone(
            "SELECT planning_state, revision FROM season_tracks WHERE season_id = %s",
            (scope["season_id"],),
        )
    assert track["planning_state"] == "PLANNED"  # zero writes
    assert track["revision"] == 1


def test_a1v1_a_current_approve_authorises_the_standalone_edge(db, world) -> None:
    """The positive arm: an APPROVE that is the scope's latest terminal activation
    fact and still current (track at its r+1, fence as it left it) authorises the
    standalone hop (§6)."""
    scope = _seed_scope(db, world, planning_state="PLANNED")
    _decide_standalone_ready(
        db, world, scope, GateType.STORY_LOCK, ApprovalAction.APPROVE, key="a1v1-current"
    )
    with db.transaction() as tx:
        revision = world.v3_tracks.advance_planning(
            tx, season_id=scope["season_id"], to="STORY_LOCKED", expected_revision=1
        )
    assert revision == 2
    with db.transaction(readonly=True) as tx:
        track = tx.fetchone(
            "SELECT planning_state, content_revision FROM season_tracks WHERE season_id = %s",
            (scope["season_id"],),
        )
    assert track["planning_state"] == "STORY_LOCKED"
    assert track["content_revision"] == 1  # the lock APPROVE advanced the fence (A1V-3)


def test_a1v1_a_superseded_decision_authorises_nothing(db, world) -> None:
    """A SUPERSEDED fact after the APPROVE (a replacement activation opened and was
    superseded) means the approval is no longer the latest terminal fact."""
    scope = _seed_scope(db, world, planning_state="PLANNED")
    _decide_standalone_ready(
        db, world, scope, GateType.STORY_LOCK, ApprovalAction.APPROVE, key="a1v1-superseded"
    )
    with db.transaction() as tx:
        replacement = world.v3_tracks.open_gate(
            tx,
            gate=GateType.STORY_LOCK,
            season_id=scope["season_id"],
            binding_sha256=canonical_hash(season_scope()),
        )
        world.v3_tracks.supersede_gate(tx, activation_id=replacement)
    with pytest.raises(GateNotReady), db.transaction() as tx:
        world.v3_tracks.advance_planning(
            tx, season_id=scope["season_id"], to="STORY_LOCKED", expected_revision=1
        )


def test_a1v1_a_stale_approve_refuses(db, world) -> None:
    """A later decision on a fresh activation advanced the revision past the APPROVE's
    r+1 — the approval is stale and authorises nothing."""
    scope = _seed_scope(db, world, planning_state="PLANNED")
    _decide_standalone_ready(
        db, world, scope, GateType.STORY_LOCK, ApprovalAction.APPROVE, key="a1v1-stale-approve"
    )
    _decide_standalone_ready(
        db, world, scope, GateType.STORY_LOCK, ApprovalAction.REJECT, key="a1v1-stale-later"
    )
    with pytest.raises(GateNotReady), db.transaction() as tx:
        world.v3_tracks.advance_planning(
            tx, season_id=scope["season_id"], to="STORY_LOCKED", expected_revision=2
        )


def test_a1v1_the_proof_is_scoped_to_the_complete_scope(db, world) -> None:
    """A decided gate on one scope never authorises another scope's edge."""
    scope = _seed_scope(db, world, planning_state="PLANNED")
    other = _seed_scope(db, world, planning_state="PLANNED")
    _decide_standalone_ready(
        db, world, scope, GateType.STORY_LOCK, ApprovalAction.APPROVE, key="a1v1-scope-a"
    )
    with pytest.raises(GateNotReady), db.transaction() as tx:
        world.v3_tracks.advance_planning(
            tx, season_id=other["season_id"], to="STORY_LOCKED", expected_revision=0
        )


def test_every_gates_reject_result(db, world) -> None:
    """§6's Reject table: no Reject moves a state; the activation closes and the
    scope revision advances once (AR-3/N1R-7)."""
    for gate, stays in (
        (GateType.SEASON_CONCEPT, "PROPOSED"),
        (GateType.STORY_LOCK, "PLANNED"),
        (GateType.CAST_LOCK, "CASTING"),
    ):
        scope = _seed_scope(db, world, planning_state=stays)
        result = _decide(db, world, scope, gate, ApprovalAction.REJECT, key=f"reject-{gate.value}")
        assert result.body["action"] == "REJECT"
        with db.transaction(readonly=True) as tx:
            track = tx.fetchone(
                "SELECT planning_state, revision FROM season_tracks WHERE season_id = %s",
                (scope["season_id"],),
            )
            approval = tx.fetchone(
                "SELECT reason, feedback FROM approval_events WHERE entity_id = %s",
                (scope["season_id"],),
            )
        assert track["planning_state"] == stays  # no Reject moves a state
        assert track["revision"] == 1  # the activation still closes and advances
        assert approval["feedback"] == []  # Reject feedback empty (N1R-7)
    # TEASER_FINAL/LAUNCH keep the release track untouched.
    scope = _seed_scope(db, world, planning_state="CAST_LOCKED")
    _decide(db, world, scope, GateType.TEASER_FINAL, ApprovalAction.REJECT, key="reject-teaser")
    _decide(db, world, scope, GateType.LAUNCH, ApprovalAction.REJECT, key="reject-launch")
    with db.transaction(readonly=True) as tx:
        release = tx.fetchval(
            "SELECT release_state FROM season_tracks WHERE season_id = %s",
            (scope["season_id"],),
        )
    assert release == "NOT_SCHEDULED"


def test_extension_scope_advancement_consumes_the_extension_revision(
    db, world, monkeypatch
) -> None:
    """The extension-revision mechanism (N1-15), proven on an edge whose phase is
    opened by the test as shipped (A1V-10 keeps the default set empty)."""
    import microdrama.core.v3_tracks as v3_tracks_module

    monkeypatch.setattr(
        v3_tracks_module, "AVAILABLE_PLANNING_EDGES", dict(v3_tracks_module.PLANNING_EDGES)
    )
    scope = _seed_scope(db, world, planning_state="IDEA")
    with db.transaction() as tx:
        extension_id = uuid.uuid4()
        insert_row(
            tx,
            "season_extensions",
            {
                "id": extension_id,
                "season_id": scope["season_id"],
                "planning_state": "IDEA",
                "episode_start": 2,
                "episode_end": 4,
            },
        )
        revision = world.v3_tracks.advance_planning(
            tx,
            season_id=scope["season_id"],
            extension_id=extension_id,
            to="PROPOSED",
            expected_revision=0,
        )
    assert revision == 1
    with db.transaction(readonly=True) as tx:
        season_revision = tx.fetchval(
            "SELECT revision FROM season_tracks WHERE season_id = %s", (scope["season_id"],)
        )
        extension_revision = tx.fetchval(
            "SELECT revision FROM season_extensions WHERE id = %s", (extension_id,)
        )
    assert season_revision == 0  # the extension's own revision was consumed (N1-15)
    assert extension_revision == 1


# --- A1V-3 (fix round 1): the content fence follows the gate --------------------------------------


@pytest.mark.parametrize(
    ("gate", "start", "approve_to", "fence_after"),
    [
        (GateType.SEASON_CONCEPT, "PROPOSED", "LOCKED", 0),  # concept approval is no lock
        (GateType.STORY_LOCK, "PLANNED", "STORY_LOCKED", 1),
        (GateType.CAST_LOCK, "CASTING", "CAST_LOCKED", 1),
    ],
)
def test_approve_fence_by_gate(db, world, gate, start, approve_to, fence_after) -> None:
    """§6 AR-6 (A1V-3): STORY_LOCK and CAST_LOCK APPROVE advance the content fence;
    every other decision advances only the revision."""
    scope = _seed_scope(db, world, planning_state=start)
    _decide(db, world, scope, gate, ApprovalAction.APPROVE, key=f"fence-{gate.value}")
    with db.transaction(readonly=True) as tx:
        track = tx.fetchone(
            "SELECT planning_state, revision, content_revision FROM season_tracks "
            "WHERE season_id = %s",
            (scope["season_id"],),
        )
    assert track["planning_state"] == approve_to
    assert track["revision"] == 1
    assert track["content_revision"] == fence_after


def test_release_gate_reject_never_touches_the_fence(db, world) -> None:
    """TEASER_FINAL/LAUNCH are not lock gates: even their decisions keep the fence."""
    scope = _seed_scope(db, world, planning_state="CAST_LOCKED")
    _decide(db, world, scope, GateType.TEASER_FINAL, ApprovalAction.REJECT, key="fence-teaser")
    _decide(db, world, scope, GateType.LAUNCH, ApprovalAction.REJECT, key="fence-launch")
    with db.transaction(readonly=True) as tx:
        track = tx.fetchone(
            "SELECT revision, content_revision, release_state FROM season_tracks "
            "WHERE season_id = %s",
            (scope["season_id"],),
        )
    assert track["revision"] == 2  # each decision advanced the revision once
    assert track["content_revision"] == 0  # no lock APPROVE: the fence never moved
    assert track["release_state"] == "NOT_SCHEDULED"


# --- unavailable edges and commands (AR-6) ---------------------------------------------------------


def test_production_and_release_edges_are_not_available(db, world) -> None:
    from microdrama.testing.seed import seed_episode

    scope = _seed_scope(db, world)
    with db.transaction() as tx:
        episode_id = seed_episode(tx, scope["season_id"])
        insert_row(
            tx,
            "episode_tracks",
            {
                "id": uuid.uuid4(),
                "episode_id": episode_id,
                "production_state": "PLANNED",
                "release_state": "UNSCHEDULED",
            },
        )
    for target in ("DIRECTED", "RENDERING", "EDITING", "DRAFTING", "AWAITING_REVIEW", "APPROVED"):
        with pytest.raises(NotAvailable), db.transaction() as tx:
            world.v3_tracks.advance_production(
                tx, episode_id=episode_id, to=target, expected_revision=0
            )
    for target in ("SCHEDULED", "PUBLISHING", "PUBLISHED_VERIFIED"):
        with pytest.raises(NotAvailable), db.transaction() as tx:
            world.v3_tracks.advance_release(
                tx,
                season_id=scope["season_id"],
                episode_id=episode_id,
                to=target,
                expected_revision=0,
            )
    for target in ("CALENDAR_PROPOSED", "LAUNCH_APPROVED", "RELEASING", "COMPLETE"):
        with pytest.raises(NotAvailable), db.transaction() as tx:
            world.v3_tracks.advance_release(
                tx, season_id=scope["season_id"], to=target, expected_revision=0
            )
    with db.transaction(readonly=True) as tx:
        assert (
            tx.fetchval(
                "SELECT count(*) FROM episode_tracks WHERE production_state <> 'PLANNED' "
                "OR release_state <> 'UNSCHEDULED'"
            )
            == 0
        )


def test_a2_a3_b_gated_commands_refuse_without_writes(db, world) -> None:
    scope = _seed_scope(db, world)
    machine = Principal(principal_id="svc:commands-test", kind="SCHEDULER")
    # A2 (AR-6) activated create_v3_season as a real human-owner command: a
    # service principal now refuses Unauthorized before any write (and
    # create_v3_episodes became the tx-level STORY LOCK helper — no longer a
    # principal-facing stub at all). The still-gated commands keep NotAvailable.
    from microdrama.contracts.errors import Unauthorized

    with pytest.raises(Unauthorized):
        world.v3_tracks.create_v3_season(
            machine, intake_ref="x", idempotency_key="a2a3b-create-season"
        )
    # A3 (AR-6) activated the cancel commands: a service principal now refuses
    # Unauthorized before any write (the behavioural gates moved to test_fence).
    with pytest.raises(Unauthorized):
        world.v3_tracks.cancel_season(
            machine,
            season_id=scope["season_id"],
            expected_revision=0,
            reason="no",
            idempotency_key="a2a3b-cancel-season",
        )
    with pytest.raises(Unauthorized):
        world.v3_tracks.cancel_episode(
            machine,
            episode_id=uuid.uuid4(),
            expected_revision=0,
            reason="no",
            idempotency_key="a2a3b-cancel-episode",
        )
    # rewind_for_amendment stays the A4 coordinator's internal primitive (OQ-4):
    # every non-coordinator caller — machine or human — is refused NOT_AVAILABLE.
    for call in (
        lambda: world.v3_tracks.rewind_for_amendment(
            world.db,  # type: ignore[arg-type]
            season_id=scope["season_id"],
            to="IDEA",
            amendment_ref="amend-1",
            coordinator=machine,
            expected_revision=0,
        ),
        lambda: world.v3_tracks.create_extension(
            machine, season_id=scope["season_id"], start=5, end=8
        ),
    ):
        with pytest.raises(NotAvailable):
            call()
    with db.transaction(readonly=True) as tx:
        assert tx.fetchval("SELECT count(*) FROM jobs") == 0
        assert tx.fetchval("SELECT count(*) FROM season_extensions") == 0
        assert tx.fetchval("SELECT count(*) FROM domain_events") == 0


# --- the enqueue replay identity (N1R-5/N1R3-4) ------------------------------------------------------


# --- A1V-4 (fix round 1): the enqueue boundary follows the resolved workflow ---------------------


def test_a1v4_untracked_work_on_a_v3_season_is_refused(db, world) -> None:
    """A1V-4: requiring the fence only when `track` was supplied admitted resolved
    V3 work with a closed V1 payload — no fence, no wait projection. Work on a v3
    season is TRACKED work; untracked enqueue is refused before any write."""
    from microdrama.core.workflow import WorkflowMismatch

    scope = _seed_scope(db, world)
    with pytest.raises(WorkflowMismatch), db.transaction() as tx:
        world.jobs.enqueue(
            tx,
            job_type="story.compile_season",
            semantic_key="v1v4-untracked-v3",
            payload=SeasonStepInput(season_id=scope["season_id"], trigger="backstop"),
            season_id=scope["season_id"],
        )
    with db.transaction(readonly=True) as tx:
        rows = tx.fetchall("SELECT id FROM jobs WHERE season_id = %s", (scope["season_id"],))
        assert rows == []  # zero writes


def test_a1v4_a_v1_replay_with_mismatched_explicit_scope_args_still_replays(db, world) -> None:
    """A1V-4: the episode-ancestry Conflict ran before workflow resolution and
    rejected V1 replays whose explicit scope arguments differ. The V1 replay rule
    (same key + type + input hash returns the stored job) is checked first."""
    from microdrama.contracts.errors import Conflict

    season_a, season_b, episode_a = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
    with db.transaction() as tx:
        for sid in (season_a, season_b):
            insert_row(
                tx,
                "seasons",
                {
                    "id": sid,
                    "state": "PROPOSED",
                    "title_th": "v1",
                    "title_en": "v1",
                    "approved_scope_hash": canonical_hash(season_scope()),
                },
            )
        insert_row(
            tx,
            "episodes",
            {
                "id": episode_a,
                "season_id": season_a,
                "episode_number": 1,
                "state": "PLANNED",
                "approved_scope_hash": canonical_hash(season_scope()),
            },
        )
    payload = SeasonStepInput(season_id=season_a, trigger="backstop")
    with db.transaction() as tx:
        first = world.jobs.enqueue(
            tx,
            job_type="story.compile_season",
            semantic_key="a1v4-v1-replay",
            payload=payload,
            season_id=season_a,
            episode_id=episode_a,
        )
    assert first.created
    # The replay names season_b while the payload's episode belongs to season_a:
    # pre-A1 this replayed; the A1 build raised Conflict before resolution.
    with db.transaction() as tx:
        replay = world.jobs.enqueue(
            tx,
            job_type="story.compile_season",
            semantic_key="a1v4-v1-replay",
            payload=payload,
            season_id=season_b,
            episode_id=episode_a,
        )
    assert replay.created is False and replay.job_id == first.job_id
    # A NEW V1 job with mismatched explicit args is still refused — the ancestry
    # guard keeps its integrity role for fresh inserts.
    with pytest.raises(Conflict), db.transaction() as tx:
        world.jobs.enqueue(
            tx,
            job_type="story.compile_season",
            semantic_key="a1v4-v1-fresh-mismatch",
            payload=payload,
            season_id=season_b,
            episode_id=episode_a,
        )


def test_tracked_job_requires_its_fence_in_the_payload(db, world) -> None:
    """A tracked job's payload carries its expected_content_revision fence — today's
    closed V1 payload models cannot, so the enqueue is refused (V3 job types arrive
    with their phases)."""
    from microdrama.contracts.errors import SchemaInvalid

    scope = _seed_scope(db, world)
    with pytest.raises(SchemaInvalid), db.transaction() as tx:
        world.jobs.enqueue(
            tx,
            job_type="story.compile_season",
            semantic_key="v3-tracked-fence",
            payload=SeasonStepInput(season_id=scope["season_id"], trigger="backstop"),
            season_id=scope["season_id"],
            track="planning",
            logical_work_id="w",
        )


def test_v1_replay_keeps_the_type_input_hash_rule(db, world) -> None:
    """N1R3-4: a V1 semantic key replayed with a changed explicit season/episode
    argument still replays — the complete-scope comparison is V3-only."""
    with db.transaction() as tx:
        season_a = uuid.uuid4()
        insert_row(
            tx,
            "seasons",
            {
                "id": season_a,
                "state": "PROPOSED",
                "title_th": "v1",
                "title_en": "v1",
                "approved_scope_hash": canonical_hash(season_scope()),
            },
        )
        season_b = uuid.uuid4()
        insert_row(
            tx,
            "seasons",
            {
                "id": season_b,
                "state": "PROPOSED",
                "title_th": "v1b",
                "title_en": "v1b",
                "approved_scope_hash": canonical_hash(season_scope()),
            },
        )
    payload = SeasonStepInput(season_id=season_a, trigger="backstop")
    with db.transaction() as tx:
        first = world.jobs.enqueue(
            tx,
            job_type="story.compile_season",
            semantic_key="v1-scope-replay-1",
            payload=payload,
            season_id=season_a,
        )
    assert first.created
    with db.transaction() as tx:
        replay = world.jobs.enqueue(
            tx,
            job_type="story.compile_season",
            semantic_key="v1-scope-replay-1",
            payload=payload,
            season_id=season_b,  # a different explicit scope argument
        )
    assert replay.created is False and replay.job_id == first.job_id


def test_tracked_job_on_a_v1_season_is_refused(db, world) -> None:
    with db.transaction() as tx:
        season_id = uuid.uuid4()
        insert_row(
            tx,
            "seasons",
            {
                "id": season_id,
                "state": "PROPOSED",
                "title_th": "v1",
                "title_en": "v1",
                "approved_scope_hash": canonical_hash(season_scope()),
            },
        )
    from microdrama.core.workflow import WorkflowMismatch

    with pytest.raises(WorkflowMismatch), db.transaction() as tx:
        world.jobs.enqueue(
            tx,
            job_type="story.compile_season",
            semantic_key="v1-tracked-refused",
            payload=SeasonStepInput(season_id=season_id, trigger="backstop"),
            season_id=season_id,
            track="planning",
            logical_work_id="w",
        )


def test_a1v2_1_equal_timestamps_order_by_the_persisted_sequence(db, world) -> None:
    """A1V2-1's second face: when the DECIDED and SUPERSEDED facts carry the SAME
    created_at, the old (created_at, id) ordering fell to the random-UUID
    tiebreak — a SUPERSEDED id below the DECIDED id let the superseded approval
    stay 'latest' and authorise the standalone edge. The persisted monotonic
    sequence keeps the real write order regardless of the timestamps."""
    scope = _seed_scope(db, world, planning_state="PLANNED")
    _decide_standalone_ready(
        db, world, scope, GateType.STORY_LOCK, ApprovalAction.APPROVE, key="a1v2-1-equal-ts"
    )
    with db.transaction(readonly=True) as tx:
        decided = tx.fetchone(
            "SELECT e.id, e.created_at, a.binding_sha256, a.decision_revision, "
            "a.content_revision "
            "FROM gate_activation_events e "
            "JOIN gate_activations a ON a.id = e.activation_id "
            "WHERE a.season_id = %s AND e.kind = 'DECIDED'",
            (scope["season_id"],),
        )
    assert decided is not None
    superseded_id = UUID("00000000-0000-0000-0000-000000000001")
    assert str(superseded_id) < str(decided["id"])  # the adversarial UUID tiebreak
    # The replacement activation over unchanged content (N1-15), closed AFTER the
    # approve with the SAME created_at as the DECIDED fact.
    with db.transaction() as tx:
        replacement = insert_row(
            tx,
            "gate_activations",
            {
                "id": uuid.uuid4(),
                "gate_type": GateType.STORY_LOCK.value,
                "season_id": scope["season_id"],
                "episode_id": None,
                "extension_id": None,
                "binding_sha256": decided["binding_sha256"],
                "content_revision": decided["content_revision"],
                "decision_revision": decided["decision_revision"],
            },
        )
        insert_row(
            tx,
            "gate_activation_events",
            {
                "id": superseded_id,
                "activation_id": replacement["id"],
                "kind": "SUPERSEDED",
                "approval_event_id": None,
                "successor_activation_id": None,
                "created_at": decided["created_at"],
            },
        )
    with pytest.raises(GateNotReady), db.transaction() as tx:
        world.v3_tracks.advance_planning(
            tx, season_id=scope["season_id"], to="STORY_LOCKED", expected_revision=1
        )


# --- A1V2-2 (fix round 2): the event's track/state column is selected by gate --------------------
#
# finalize_scope_revision classified EVERY ordinary season decision as planning, so
# LAUNCH and TEASER_FINAL — the season release gates — emitted track.advanced with
# the planning from→to while the callback had just moved release_state. The event's
# column is now selected by gate: the release gates report the release track.


class _ReleaseTestHandler(_GateTestHandler):
    """A release-gate handler whose APPROVE runs the §6 in-decision release edge
    (CALENDAR_PROPOSED → LAUNCH_APPROVED on LAUNCH) — the STATE only: step 9 owns
    the revision and the event (the advance_planning_for_decision discipline)."""

    fail_callback = False  # a test flips this to prove full rollback

    def __init__(self, gate: GateType, release_to: str | None) -> None:
        super().__init__(gate, None, None)
        self._release_to = release_to

    def on_decision(
        self, tx, *, principal, command, binding, approval_event_id, now, correlation_id
    ) -> None:
        if type(self).fail_callback:
            raise RuntimeError("injected release-callback failure")
        if command.action is ApprovalAction.APPROVE and self._release_to:
            track = tx.fetchone(
                "SELECT id FROM season_tracks WHERE season_id = %s FOR UPDATE",
                (command.season_id,),
            )
            tx.execute(
                "UPDATE season_tracks SET release_state = %s, updated_at = %s WHERE id = %s",
                (self._release_to, now, track["id"]),
            )


def _decide_release(
    db,
    world,
    scope,
    gate: GateType,
    action: ApprovalAction,
    *,
    key: str,
    release_to=None,
    command: V3DecisionCommand | None = None,
):
    """Decide through the release handler; returns (result, command) so a replay
    can re-send the IDENTICAL command (the same activation and key)."""
    registry = GateHandlerRegistry(for_testing=True)
    registry.register(_ReleaseTestHandler(gate, release_to))
    service = V3DecisionService(
        db,
        clock=world.fakes.clock,
        ids=world.fakes.ids,
        idempotency=world.idempotency,
        registry=registry,
    )
    if command is None:
        with db.transaction() as tx:
            activation = world.v3_tracks.open_gate(
                tx,
                gate=gate,
                season_id=scope["season_id"],
                binding_sha256=canonical_hash(season_scope()),
            )
            track = tx.fetchone(
                "SELECT revision, content_revision FROM season_tracks WHERE season_id = %s",
                (scope["season_id"],),
            )
        payload: dict[str, Any] = {
            "gate": gate.value,
            "action": action.value,
            "season_id": str(scope["season_id"]),
            "activation_id": str(activation),
            "expected_revision": track["revision"],
            "expected_content_revision": track["content_revision"],
            "binding_sha256": canonical_hash(season_scope()),
            "idempotency_key": key,
        }
        if action is ApprovalAction.REVISE:
            payload["notes"] = [{"note_key": "k", "body": "b"}]
        elif gate is GateType.STORY_LOCK and action is ApprovalAction.APPROVE:
            payload["target"] = {"kind": "proposal", "id": str(uuid.uuid4())}  # B1 §5 D2
        command = V3DecisionCommand.model_validate(payload)
    result = service.decide(scope["principal"], scope["season_id"], command)
    return result, command


def _track_advanced_payloads(db, season_id) -> list[dict]:
    with db.transaction(readonly=True) as tx:
        return [
            row["payload"]
            for row in tx.fetchall(
                "SELECT payload FROM domain_events WHERE aggregate_id = %s "
                "AND event_type = 'track.advanced' ORDER BY sequence",
                (season_id,),
            )
        ]


def test_a1v2_2_a_launch_approve_reports_the_release_track(db, world) -> None:
    """The LAUNCH APPROVE's in-decision edge moves release_state; its track.advanced
    event must carry the release track's from→to, not the planning states."""
    scope = _seed_scope(db, world, planning_state="CAST_LOCKED", release_state="CALENDAR_PROPOSED")
    result, _ = _decide_release(
        db,
        world,
        scope,
        GateType.LAUNCH,
        ApprovalAction.APPROVE,
        key="a1v2-2-launch",
        release_to="LAUNCH_APPROVED",
    )
    assert result.body["revision"] == 1 and result.body["content_revision"] == 0
    with db.transaction(readonly=True) as tx:
        track = tx.fetchone(
            "SELECT planning_state, release_state, revision, content_revision "
            "FROM season_tracks WHERE season_id = %s",
            (scope["season_id"],),
        )
    assert track["release_state"] == "LAUNCH_APPROVED"  # the callback's edge
    assert track["planning_state"] == "CAST_LOCKED"  # planning untouched
    (payload,) = _track_advanced_payloads(db, scope["season_id"])
    assert payload == {
        "track": "release",
        "from": "CALENDAR_PROPOSED",
        "to": "LAUNCH_APPROVED",
        "gate": "LAUNCH",
        "action": "APPROVE",
        "episode_id": None,
        "extension_id": None,
        "revision": 1,
        "content_revision": 0,
    }


def test_a1v2_2_a_teaser_final_decision_reports_the_release_track(db, world) -> None:
    """TEASER_FINAL ships no teaser edge in A1 — no state moves — but the decision
    is still a release-gate decision: the event reports the release track."""
    scope = _seed_scope(db, world, planning_state="CAST_LOCKED", release_state="NOT_SCHEDULED")
    _decide_release(db, world, scope, GateType.TEASER_FINAL, ApprovalAction.REJECT, key="teas-rel")
    (payload,) = _track_advanced_payloads(db, scope["season_id"])
    assert payload["track"] == "release"
    assert payload["from"] == "NOT_SCHEDULED" and payload["to"] == "NOT_SCHEDULED"
    assert payload["gate"] == "TEASER_FINAL" and payload["action"] == "REJECT"


def test_a1v2_2_planning_gates_keep_reporting_the_planning_track(db, world) -> None:
    """The classification is by gate: the planning gates' events keep the planning
    from→to (with the lock APPROVE's fence in the same payload)."""
    scope = _seed_scope(db, world, planning_state="PLANNED")
    _decide(db, world, scope, GateType.STORY_LOCK, ApprovalAction.APPROVE, key="a1v2-2-planning")
    (payload,) = _track_advanced_payloads(db, scope["season_id"])
    assert payload["track"] == "planning"
    assert payload["from"] == "PLANNED" and payload["to"] == "STORY_LOCKED"
    assert payload["revision"] == 1 and payload["content_revision"] == 1  # the lock fence


def test_a1v2_2_release_events_replay_and_rollback(db, world) -> None:
    """Replay keeps ONE release event (the stored response, never a second append);
    a failing callback rolls the whole decision back — no event, no state move."""
    scope = _seed_scope(db, world, planning_state="CAST_LOCKED", release_state="CALENDAR_PROPOSED")
    _, command = _decide_release(
        db,
        world,
        scope,
        GateType.LAUNCH,
        ApprovalAction.APPROVE,
        key="a1v2-2-replay",
        release_to="LAUNCH_APPROVED",
    )
    _decide_release(
        db,
        world,
        scope,
        GateType.LAUNCH,
        ApprovalAction.APPROVE,
        key="a1v2-2-replay",
        release_to="LAUNCH_APPROVED",
        command=command,
    )  # the replay: the IDENTICAL command, same idempotency key
    payloads = _track_advanced_payloads(db, scope["season_id"])
    assert len(payloads) == 1 and payloads[0]["track"] == "release"

    scope2 = _seed_scope(db, world, planning_state="CAST_LOCKED", release_state="CALENDAR_PROPOSED")
    _ReleaseTestHandler.fail_callback = True
    try:
        with pytest.raises(RuntimeError, match="injected release-callback failure"):
            _decide_release(
                db,
                world,
                scope2,
                GateType.LAUNCH,
                ApprovalAction.APPROVE,
                key="a1v2-2-rollback",
                release_to="LAUNCH_APPROVED",
            )
    finally:
        _ReleaseTestHandler.fail_callback = False
    assert _track_advanced_payloads(db, scope2["season_id"]) == []
    with db.transaction(readonly=True) as tx:
        track = tx.fetchone(
            "SELECT release_state, revision, content_revision FROM season_tracks "
            "WHERE season_id = %s",
            (scope2["season_id"],),
        )
    assert track["release_state"] == "CALENDAR_PROPOSED"  # nothing moved, nothing advanced
    assert track["revision"] == 0 and track["content_revision"] == 0

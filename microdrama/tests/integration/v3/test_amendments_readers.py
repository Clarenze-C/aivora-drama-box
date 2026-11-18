"""A4 §2: ``effective_approval`` / ``approval_is_effective`` and their wiring into
every authority reader of the critique's inventory (A-T12b's supersession-reader
clause).

Two proofs per reader:
- **V1 unchanged**: unpatched, an effective (or V1) approval passes exactly as before —
  a V1 approval can never be superseded (0036's guard), so the predicate is always True
  for it.
- **The wiring**: with ``approval_is_effective`` monkeypatched to False, the reader
  REFUSES the very approval it just accepted — the behavioral proof that the authority
  path consults the predicate (a V3 entity cannot reach a ``require_workflow('v1')``
  gate by design; the monkeypatch is what makes the branch observable in phase A).
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

import pytest

from microdrama.contracts.errors import Conflict, GateNotReady, PolicyDenied, Unauthorized
from microdrama.persistence import Database
from microdrama.persistence.db import insert_row, jsonb
from microdrama.testing.seed import seed_episode, seed_human_session, seed_owner, seed_season

pytestmark = pytest.mark.db

_OWNER_SEQ = iter(range(41_000))


@pytest.fixture
def world(db, offline_settings, tmp_path):
    from microdrama.pipeline.world import build_pipeline_world

    return build_pipeline_world(offline_settings, db)


def _owner_session(db: Database) -> tuple[uuid.UUID, uuid.UUID, uuid.UUID]:
    """A fresh owner with a live session (for approval rows the triggers accept)."""
    with db.transaction() as tx:
        owner = seed_owner(tx)
        session = seed_human_session(tx, owner)
    return owner, session, uuid.uuid4()


def _seed_v3_scope(db: Database, *, with_episode: bool = False) -> dict[str, Any]:
    """A V3 season + track (+ optional episode track), owner and live session."""
    owner, session, _ = _owner_session(db)
    with db.transaction() as tx:
        season_id = uuid.uuid4()
        insert_row(
            tx,
            "seasons",
            {
                "id": season_id,
                "state": "PROPOSED",
                "title_th": "a4",
                "title_en": "a4",
                "approved_scope_hash": "a" * 64,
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
                "planning_state": "PLANNED",
                "release_state": "NOT_SCHEDULED",
                "content_revision": 1,
                "revision": 1,
            },
        )
        episode_id = None
        if with_episode:
            episode_id = uuid.uuid4()
            insert_row(
                tx,
                "episodes",
                {
                    "id": episode_id,
                    "season_id": season_id,
                    "episode_number": 1,
                    "state": "PLANNED",
                    "approved_scope_hash": "a" * 64,
                },
            )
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
    return {
        "season_id": season_id,
        "episode_id": episode_id,
        "owner_id": owner,
        "session_id": session,
    }


def _decide_story_lock(db: Database, scope: dict, *, action: str = "APPROVE") -> uuid.UUID:
    """A decided STORY_LOCK activation whose approval satisfies the A1V-1 arithmetic
    against the seeded track (decision_revision 0, binding fence 0; the track sits at
    revision 1 / content_revision 1 — exactly r+1 / fence+1 for the lock gate)."""
    with db.transaction() as tx:
        activation_id, approval_id = uuid.uuid4(), uuid.uuid4()
        insert_row(
            tx,
            "gate_activations",
            {
                "id": activation_id,
                "gate_type": "STORY_LOCK",
                "season_id": scope["season_id"],
                "binding_sha256": "b" * 64,
                "content_revision": 0,
                "decision_revision": 0,
            },
        )
        insert_row(
            tx,
            "approval_events",
            {
                "id": approval_id,
                "gate_type": "STORY_LOCK",
                "action": action,
                "entity_type": "season",
                "entity_id": scope["season_id"],
                "expected_revision": 0,
                "package_hash": "b" * 64,
                "actor_owner_id": scope["owner_id"],
                "actor_session_id": scope["session_id"],
                "idempotency_key": f"a4-decide-{approval_id.hex}",
                "command_hash": "c" * 64,
                "feedback": jsonb([]),
                "activation_id": activation_id,
            },
        )
        insert_row(
            tx,
            "gate_activation_events",
            {
                "id": uuid.uuid4(),
                "activation_id": activation_id,
                "kind": "DECIDED",
                "approval_event_id": approval_id,
            },
        )
    return approval_id


def _supersede(db: Database, scope: dict, approval_id: uuid.UUID) -> uuid.UUID:
    """A real supersession row through a legal amendments row (0036's guards judge it)."""
    with db.transaction() as tx:
        amendment_id = uuid.uuid4()
        insert_row(
            tx,
            "amendments",
            {
                "id": amendment_id,
                "season_id": scope["season_id"],
                "trigger_kind": "OPERATOR",
                "reason": "a4 reader test",
                "changed_roots": jsonb([{"kind": "character", "id": str(uuid.uuid4())}]),
                "closure": jsonb({"invalidated": [], "affected_scopes": [], "superseded_approvals": []}),
                "cost_estimate": jsonb({"units": {}, "estimated_micro_usd": 0}),
                "impact_sha256": "d" * 64,
                "scope_revision": 1,
                "scope_content_revision": 1,
                "confirmed_by_owner_id": scope["owner_id"],
                "confirmed_session_id": scope["session_id"],
            },
        )
        insert_row(
            tx,
            "approval_supersessions",
            {"id": uuid.uuid4(), "approval_event_id": approval_id, "amendment_id": amendment_id},
        )
    return amendment_id


# --- the predicate and the one reader (A4 note §2) ------------------------------------------------


def test_approval_is_effective_predicate(db: Database) -> None:
    from microdrama.core import v3_amendments
    from microdrama.testing.seed import seed_gate1_approval

    with db.transaction() as tx:
        owner = seed_owner(tx)
        season_id = seed_season(tx, owner_id=owner)  # v1, PROPOSED, unapproved
    with db.transaction() as tx:
        v1_approval = seed_gate1_approval(tx, season_id, "e" * 64, owner_id=owner)

    with db.transaction(readonly=True) as tx:
        assert v3_amendments.approval_is_effective(tx, v1_approval) is True

    scope = _seed_v3_scope(db)
    approval = _decide_story_lock(db, scope)
    with db.transaction(readonly=True) as tx:
        assert v3_amendments.approval_is_effective(tx, approval) is True
    _supersede(db, scope, approval)
    with db.transaction(readonly=True) as tx:
        assert v3_amendments.approval_is_effective(tx, approval) is False
        # a V1 approval keeps its answer beside real supersession rows
        assert v3_amendments.approval_is_effective(tx, v1_approval) is True


def test_effective_approval_v3_latest_decision_and_supersession(db: Database) -> None:
    from microdrama.contracts.enums import GateType
    from microdrama.core import v3_amendments

    scope = _seed_v3_scope(db)
    approval = _decide_story_lock(db, scope)
    gate = dict(gate=GateType.STORY_LOCK, season_id=scope["season_id"])
    with db.transaction(readonly=True) as tx:
        row = v3_amendments.effective_approval(tx, **gate)
    assert row is not None and row["id"] == approval

    # a superseded APPROVE is no authority
    _supersede(db, scope, approval)
    with db.transaction(readonly=True) as tx:
        assert v3_amendments.effective_approval(tx, **gate) is None

    # a later non-APPROVE decision governs even without any supersession row: a
    # FRESH scope (a superseded approval still occupies its revision slot — the A1
    # model moves the revision before a new decision), APPROVE at r=0, REJECT at r=1
    scope = _seed_v3_scope(db)
    approval2 = _decide_story_lock(db, scope)
    with db.transaction() as tx:
        # a NEW activation at r=1 (the v3 one-per-revision index forbids reusing r=0)
        activation_id, reject_id = uuid.uuid4(), uuid.uuid4()
        insert_row(
            tx,
            "gate_activations",
            {
                "id": activation_id,
                "gate_type": "STORY_LOCK",
                "season_id": scope["season_id"],
                "binding_sha256": "f" * 64,
                "content_revision": 2,
                "decision_revision": 1,
            },
        )
        insert_row(
            tx,
            "approval_events",
            {
                "id": reject_id,
                "gate_type": "STORY_LOCK",
                "action": "REJECT",
                "entity_type": "season",
                "entity_id": scope["season_id"],
                "expected_revision": 1,
                "package_hash": "f" * 64,
                "actor_owner_id": scope["owner_id"],
                "actor_session_id": scope["session_id"],
                "idempotency_key": f"a4-reject-{reject_id.hex}",
                "command_hash": "c" * 64,
                "feedback": jsonb([]),
                "activation_id": activation_id,
            },
        )
        insert_row(
            tx,
            "gate_activation_events",
            {
                "id": uuid.uuid4(),
                "activation_id": activation_id,
                "kind": "DECIDED",
                "approval_event_id": reject_id,
            },
        )
    with db.transaction(readonly=True) as tx:
        assert v3_amendments.effective_approval(tx, **gate) is None
        # the earlier APPROVE is still individually effective — the chain, not a
        # supersession row, is what denies it
        assert v3_amendments.approval_is_effective(tx, approval2) is True


def test_effective_approval_v1_reads_today_answer(db: Database) -> None:
    """V1 behaviour byte-for-byte: the latest V1 APPROVE is the authority, in the
    same order today's readers use (created_at, id)."""
    from microdrama.contracts.enums import GateType
    from microdrama.core import v3_amendments

    with db.transaction() as tx:
        owner = seed_owner(tx)
        season_id = seed_season(tx, owner_id=owner)
        first = None
    from microdrama.testing.seed import seed_gate1_approval

    with db.transaction() as tx:
        first = seed_gate1_approval(tx, season_id, "e" * 64, owner_id=owner)
    with db.transaction(readonly=True) as tx:
        row = v3_amendments.effective_approval(
            tx, gate=GateType.SEASON_CONCEPT, season_id=season_id
        )
    assert row is not None and row["id"] == first
    with db.transaction(readonly=True) as tx:
        assert (
            v3_amendments.effective_approval(
                tx, gate=GateType.CAST_LOCK, season_id=season_id
            )
            is None  # a V1 scope has no such gate authority
        )


# --- the V3 gate-edge reader refuses a superseded approval ----------------------------------------


def test_v3_require_gate_approval_refuses_superseded(db: Database) -> None:
    from microdrama.contracts.enums import GateType
    from microdrama.core.v3_gates import v3_require_gate_approval

    scope = _seed_v3_scope(db)
    approval = _decide_story_lock(db, scope)
    with db.transaction() as tx:
        assert (
            v3_require_gate_approval(
                tx, gate=GateType.STORY_LOCK, season_id=scope["season_id"]
            )
            == approval
        )
    _supersede(db, scope, approval)
    with pytest.raises(GateNotReady):
        with db.transaction() as tx:
            v3_require_gate_approval(
                tx, gate=GateType.STORY_LOCK, season_id=scope["season_id"]
            )


# --- the monkeypatch wiring proof: every authority reader consults the predicate ------------------


def _v1_episode_gate2_fixture(db: Database) -> dict[str, Any]:
    """A V1 episode with a READY package and a real EPISODE_FINAL APPROVE bound to it
    (the 0008/0021 guards judge the insert), plus a live owner session."""
    owner, session, _ = _owner_session(db)
    with db.transaction() as tx:
        season_id = seed_season(tx, owner_id=owner)
        episode_id = seed_episode(tx, season_id, state="AWAITING_FINAL_REVIEW")
        caption_id = uuid.uuid4()
        insert_row(
            tx,
            "caption_tracks",
            {
                "id": caption_id,
                "episode_id": episode_id,
                "locale": "th-TH",
                "version": 1,
                "timing_source": "ACTUAL_AUDIO_ALIGNMENT",
                "body": jsonb({"track_id": str(caption_id), "cues": []}),
                "body_hash": "8" * 64,
                "state": "CURRENT",
            },
        )
        package_id = uuid.uuid4()
        package_hash = "1" * 64
        insert_row(
            tx,
            "release_packages",
            {
                "id": package_id,
                "episode_id": episode_id,
                "version": 1,
                "package_hash": package_hash,
                "media_hashes": jsonb(["5" * 64]),
                "management_policy_hash": "2" * 64,
                "release_scope_hash": "3" * 64,
                "status": "READY",
                "body": jsonb({"caption_track_ids": [str(caption_id)]}),
            },
        )
        manifest_hash = "4" * 64
        insert_row(
            tx,
            "release_approval_manifests",
            {
                "manifest_hash": manifest_hash,
                "manifest_id": uuid.uuid4(),
                "version": 1,
                "release_package_id": package_id,
                "release_package_hash": package_hash,
                "payload": jsonb(
                    {
                        "approval_manifest_sha256": manifest_hash,
                        "release_package_id": str(package_id),
                        "release_package_hash": package_hash,
                    }
                ),
                "created_at": datetime.now(UTC),
            },
        )
        approval_id = uuid.uuid4()
        insert_row(
            tx,
            "approval_events",
            {
                "id": approval_id,
                "gate_type": "EPISODE_FINAL",
                "action": "APPROVE",
                "entity_type": "episode",
                "entity_id": episode_id,
                "expected_revision": 0,
                "package_hash": package_hash,
                "release_manifest_hash": manifest_hash,
                "media_hashes": jsonb(["5" * 64]),
                "management_policy_hash": "2" * 64,
                "release_scope_hash": "3" * 64,
                "actor_owner_id": owner,
                "actor_session_id": session,
                "idempotency_key": f"a4-g2-{approval_id.hex}",
                "command_hash": "c" * 64,
                "feedback": jsonb([]),
            },
        )
    return {
        "season_id": season_id,
        "episode_id": episode_id,
        "approval_id": approval_id,
        "package_id": package_id,
        "package_hash": package_hash,
        "owner_id": owner,
        "session_id": session,
    }


def test_state_machine_reader_consults_the_predicate(db: Database, monkeypatch) -> None:
    from microdrama.contracts.enums import ApprovalAction, GateType
    from microdrama.core import state_machine, v3_amendments

    with db.transaction() as tx:
        owner = seed_owner(tx)
        season_id = seed_season(tx, owner_id=owner)
    from microdrama.testing.seed import seed_gate1_approval

    with db.transaction() as tx:
        approval = seed_gate1_approval(tx, season_id, "e" * 64, owner_id=owner)
    call = dict(
        gate=GateType.SEASON_CONCEPT,
        action=ApprovalAction.APPROVE,
        entity_type="season",
        entity_id=season_id,
        expected_revision=0,
    )
    with db.transaction(readonly=True) as tx:
        assert state_machine._require_gate_approval(tx, approval_event_id=approval, **call)
    monkeypatch.setattr(v3_amendments, "approval_is_effective", lambda tx, aid: False)
    with pytest.raises(Unauthorized):
        with db.transaction(readonly=True) as tx:
            state_machine._require_gate_approval(tx, approval_event_id=approval, **call)


def test_memberships_reader_consults_the_predicate(db: Database, monkeypatch) -> None:
    from microdrama.core import v3_amendments
    from microdrama.memberships.catalog import MembershipCatalogService

    fix = _v1_episode_gate2_fixture(db)
    with db.transaction(readonly=True) as tx:
        MembershipCatalogService._require_final_approval(tx, fix["episode_id"], fix["approval_id"])
    monkeypatch.setattr(v3_amendments, "approval_is_effective", lambda tx, aid: False)
    with pytest.raises(PolicyDenied):
        with db.transaction(readonly=True) as tx:
            MembershipCatalogService._require_final_approval(tx, fix["episode_id"], fix["approval_id"])


def test_publishing_manifest_reader_consults_the_predicate(db: Database, monkeypatch) -> None:
    """The shared publishing authority fetch (admission + live binding, A4 note row
    3/4) plus the live-binding refusal site itself."""
    from microdrama.core import v3_amendments
    from microdrama.publishing import metadata as pub_metadata

    fix = _v1_episode_gate2_fixture(db)
    with db.transaction(readonly=True) as tx:
        row = pub_metadata.approved_manifest_event(
            tx, approval_event_id=fix["approval_id"], episode_id=fix["episode_id"]
        )
    assert row is not None and row["release_manifest_hash"] == "4" * 64
    monkeypatch.setattr(v3_amendments, "approval_is_effective", lambda tx, aid: False)
    with db.transaction(readonly=True) as tx:
        assert (
            pub_metadata.approved_manifest_event(
                tx, approval_event_id=fix["approval_id"], episode_id=fix["episode_id"]
            )
            is None
        )
    # the live-binding site refuses on the same predicate before any package check
    post = {
        "episode_id": fix["episode_id"],
        "release_package_id": fix["package_id"],
        "dedupe_key": "6" * 64,
    }
    with pytest.raises(Conflict):
        with db.transaction(readonly=True) as tx:
            pub_metadata.approved_live_binding(
                tx, post=post, approval_event_id=fix["approval_id"]
            )


def test_qa_repairs_reader_consults_the_predicate(db, world, monkeypatch) -> None:
    from microdrama.core import v3_amendments

    fix = _v1_episode_gate2_fixture(db)
    # a REVISE decision with one timecoded feedback item for the planner
    with db.transaction() as tx:
        revise_id = uuid.uuid4()
        insert_row(
            tx,
            "approval_events",
            {
                "id": revise_id,
                "gate_type": "EPISODE_FINAL",
                "action": "REVISE",
                "entity_type": "episode",
                "entity_id": fix["episode_id"],
                "expected_revision": 1,
                "package_hash": fix["package_hash"],
                "actor_owner_id": fix["owner_id"],
                "actor_session_id": fix["session_id"],
                "idempotency_key": f"a4-revise-{revise_id.hex}",
                "command_hash": "c" * 64,
                "feedback": jsonb(
                    [
                        {
                            "category": "pacing",
                            "start_ms": 0,
                            "end_ms": 1000,
                            "comment": "too slow",
                        }
                    ]
                ),
            },
        )
        insert_row(
            tx,
            "feedback_events",
            {
                "id": uuid.uuid4(),
                "episode_id": fix["episode_id"],
                "approval_event_id": revise_id,
                "category": "pacing",
                "start_ms": 0,
                "end_ms": 1000,
                "comment": "too slow",
                "scope": "SHOT",
            },
        )
    # with the predicate refusing, the authority check itself must refuse (a
    # superseded REVISE never plans)
    monkeypatch.setattr(v3_amendments, "approval_is_effective", lambda tx, aid: False)
    with pytest.raises(Conflict) as excinfo:
        world.qa_repairs.plan_from_feedback(fix["episode_id"], revise_id)
    assert "superseded" in str(excinfo.value.message)


def test_qualification_reader_consults_the_predicate(db: Database, monkeypatch) -> None:
    from microdrama.analytics import qualification
    from microdrama.core import v3_amendments

    fix = _v1_episode_gate2_fixture(db)
    with db.transaction() as tx:
        # the APPROVED package first (0007's release guard), then the release state
        tx.execute(
            "UPDATE release_packages SET status = 'APPROVED', approval_event_id = %s "
            "WHERE id = %s",
            (fix["approval_id"], fix["package_id"]),
        )
        tx.execute(
            "UPDATE episodes SET state = 'PUBLISHED_VERIFIED' WHERE id = %s",
            (fix["episode_id"],),
        )
    with db.transaction(readonly=True) as tx:
        facts = qualification._episode_facts(tx, fix["season_id"])
    assert facts and facts[0].approval_bound is True
    monkeypatch.setattr(v3_amendments, "approval_is_effective", lambda tx, aid: False)
    with db.transaction(readonly=True) as tx:
        facts = qualification._episode_facts(tx, fix["season_id"])
    assert facts and facts[0].approval_bound is False


def test_identity_lock_reader_consults_the_predicate(db: Database, monkeypatch) -> None:
    from microdrama.core import v3_amendments
    from microdrama.references.identity_lock import IdentityLocks

    fix = _v1_episode_gate2_fixture(db)
    with db.transaction() as tx:
        lock_id = uuid.uuid4()
        insert_row(
            tx,
            "identity_locks",
            {
                "id": lock_id,
                "season_id": fix["season_id"],
                "source_episode_id": fix["episode_id"],
                "version": 1,
                "approval_event_id": fix["approval_id"],
                "release_package_hash": "1" * 64,
                "body": jsonb({"members": []}),
            },
        )
    with db.transaction(readonly=True) as tx:
        row = IdentityLocks.current_lock_row(tx, fix["season_id"])
    assert row is not None and row["id"] == lock_id
    monkeypatch.setattr(v3_amendments, "approval_is_effective", lambda tx, aid: False)
    with db.transaction(readonly=True) as tx:
        assert IdentityLocks.current_lock_row(tx, fix["season_id"]) is None

"""A-T1 (0029 scope): the version-aware approval gate rules (A1 §2.2).

The complete V1 acceptance/rejection matrix with the ORIGINAL diagnostics each dropped
0002 CHECK produced (N1R-11) under legacy failure precedence (N1R3-5), and the V3
branch's admission of the four new gates with its gate-specific feedback rules. The
0030-dependent A-T1 cases (the deferred notes trigger, the V3 decision identity
partitions) extend this file with migration 0030.
"""

from __future__ import annotations

import uuid

import pytest

from microdrama.contracts.errors import Conflict
from microdrama.persistence.db import Database, Tx, insert_row
from microdrama.testing.seed import seed_episode, seed_human_session, seed_owner, seed_season

pytestmark = pytest.mark.db

H = "a" * 64
FEEDBACK = [{"timecode_ms": 100, "note": "tighten the cut"}]
NEW_GATES = ("STORY_LOCK", "CAST_LOCK", "TEASER_FINAL", "LAUNCH")


def _seed_v3_season(tx: Tx) -> uuid.UUID:
    season_id = uuid.uuid4()
    insert_row(
        tx,
        "seasons",
        {
            "id": season_id,
            "state": "PROPOSED",
            "title_th": "ฤดูกาล v3",
            "title_en": "V3 season",
            "workflow_version": "v3",
        },
    )
    return season_id


@pytest.fixture
def actors(db: Database):
    with db.transaction() as tx:
        owner = seed_owner(tx)
        session = seed_human_session(tx, owner)
    return owner, session


@pytest.fixture
def v1(db: Database):
    with db.transaction() as tx:
        season = seed_season(tx, state="PROPOSED")
        episode = seed_episode(tx, season, state="AWAITING_FINAL_REVIEW")
    return {"season": season, "episode": episode}


@pytest.fixture
def v3(db: Database):
    with db.transaction() as tx:
        season = _seed_v3_season(tx)
        episode = seed_episode(tx, season, state="AWAITING_FINAL_REVIEW")
    return {"season": season, "episode": episode}


def _approval(
    tx: Tx,
    owner,
    session,
    *,
    gate: str,
    action: str,
    entity_type: str,
    entity_id: uuid.UUID,
    **extra,
) -> None:
    values = {
        "id": uuid.uuid4(),
        "gate_type": gate,
        "action": action,
        "entity_type": entity_type,
        "entity_id": entity_id,
        "expected_revision": 0,
        "package_hash": H,
        "actor_owner_id": owner,
        "actor_session_id": session,
        "idempotency_key": f"idem-{uuid.uuid4().hex}",
        "command_hash": H,
    }
    values.update(extra)
    insert_row(tx, "approval_events", values)


def _seed_package(tx: Tx, episode_id: uuid.UUID, *, status: str = "READY") -> str:
    """A stored package so the retained 0008 gate-2 package guard passes.

    BEFORE INSERT triggers fire alphabetically, so ``approval_events_gate2_package``
    (0008) runs BEFORE ``approval_events_v3_gate_rules`` (0029, renamed by A1V-7 to
    sort after every retained guard) exactly as it ran before
    the original 0002 CHECKs — an EPISODE_FINAL row names a real stored package in
    every version.
    """
    package_hash = uuid.uuid4().hex + uuid.uuid4().hex  # 64 hex chars, unique per seed
    version = int(
        tx.fetchval(
            "SELECT COALESCE(max(version), 0) + 1 FROM release_packages WHERE episode_id = %s",
            (episode_id,),
        )
    )
    caption_id = tx.fetchval(
        "SELECT id FROM caption_tracks WHERE episode_id = %s AND locale = 'th' "
        "AND state = 'CURRENT' LIMIT 1",
        (episode_id,),
    )
    if caption_id is None:
        caption_id = uuid.uuid4()
        insert_row(
            tx,
            "caption_tracks",
            {
                "id": caption_id,
                "episode_id": episode_id,
                "locale": "th",
                "version": 1,
                "timing_source": "ACTUAL_AUDIO_ALIGNMENT",
                "body": {"placeholder": True},
                "body_hash": uuid.uuid4().hex + uuid.uuid4().hex,
                "state": "CURRENT",
            },
        )
    insert_row(
        tx,
        "release_packages",
        {
            "id": uuid.uuid4(),
            "episode_id": episode_id,
            "version": version,
            "package_hash": package_hash,
            "body": {"caption_track_ids": [str(caption_id)]},
            "media_hashes": ["b" * 64],
            "management_policy_hash": H,
            "release_scope_hash": H,
            "status": status,
            "gate_blockers": ["blocked"] if status == "BLOCKED" else [],
        },
    )
    return package_hash


def _gate2_hashes():
    return {"media_hashes": ["b" * 64], "management_policy_hash": H, "release_scope_hash": H}


def _open_activation(
    tx: Tx,
    *,
    gate: str,
    season_id: uuid.UUID,
    episode_id: uuid.UUID | None = None,
    extension_id: uuid.UUID | None = None,
    decision_revision: int = 0,
) -> uuid.UUID:
    """A V3 gate activation row (0030): every V3 approval carries its identity and the
    deferred trigger validates gate/scope/ancestry/decision_revision linkage."""
    activation_id = uuid.uuid4()
    insert_row(
        tx,
        "gate_activations",
        {
            "id": activation_id,
            "gate_type": gate,
            "season_id": season_id,
            "episode_id": episode_id,
            "extension_id": extension_id,
            "binding_sha256": uuid.uuid4().hex + uuid.uuid4().hex,
            "content_revision": 0,
            "decision_revision": decision_revision,
        },
    )
    return activation_id


def _constraint_of(excinfo) -> tuple[str, str, str]:
    err: Conflict = excinfo.value
    return err.details.get("constraint"), err.details.get("sqlstate"), err.message


# --- V1 acceptance ---------------------------------------------------------------------------


def test_v1_admits_gate1_approve_and_reject(db: Database, actors, v1) -> None:
    owner, session = actors
    for revision, action in enumerate(("APPROVE", "REJECT")):
        with db.transaction() as tx:
            _approval(
                tx,
                owner,
                session,
                gate="SEASON_CONCEPT",
                action=action,
                entity_type="season",
                entity_id=v1["season"],
                expected_revision=revision,
            )


def test_v1_admits_gate2_approve_revise_reject(db: Database, actors, v1) -> None:
    owner, session = actors
    with db.transaction() as tx:
        pkg = _seed_package(tx, v1["episode"])
        _approval(
            tx,
            owner,
            session,
            gate="EPISODE_FINAL",
            action="APPROVE",
            entity_type="episode",
            entity_id=v1["episode"],
            expected_revision=0,
            package_hash=pkg,
            **_gate2_hashes(),
        )
    with db.transaction() as tx:
        pkg = _seed_package(tx, v1["episode"])
        _approval(
            tx,
            owner,
            session,
            gate="EPISODE_FINAL",
            action="REVISE",
            entity_type="episode",
            entity_id=v1["episode"],
            expected_revision=1,
            package_hash=pkg,
            feedback=FEEDBACK,
        )
    with db.transaction() as tx:
        pkg = _seed_package(tx, v1["episode"])
        _approval(
            tx,
            owner,
            session,
            gate="EPISODE_FINAL",
            action="REJECT",
            entity_type="episode",
            entity_id=v1["episode"],
            expected_revision=2,
            package_hash=pkg,
        )


# --- V1 rejection with the ORIGINAL diagnostics (N1R-11, N1R3-5) ------------------------------


def test_v1_refuses_new_gates_on_season_entity_with_scope_check(db: Database, actors, v1) -> None:
    # Legacy precedence (0002:200 evaluated first): a new gate value on a SEASON
    # entity fails the scope equivalence -- (false) = (true) is false.
    owner, session = actors
    for gate in NEW_GATES:
        with pytest.raises(Conflict) as excinfo, db.transaction() as tx:
            _approval(
                tx,
                owner,
                session,
                gate=gate,
                action="APPROVE",
                entity_type="season",
                entity_id=v1["season"],
            )
        constraint, sqlstate, message = _constraint_of(excinfo)
        assert (constraint, sqlstate) == ("approval_events_check", "23514"), gate
        assert message == (
            'new row for relation "approval_events" violates check constraint '
            '"approval_events_check"'
        )


def test_v1_refuses_new_gates_on_episode_entity_with_gate_type_check(
    db: Database, actors, v1
) -> None:
    # On an EPISODE entity the original scope rule passes ((false) = (false)) and the
    # gate-type membership raise (0002:184) reports instead -- the exact reversal
    # N1R3-5 pins.
    owner, session = actors
    for gate in NEW_GATES:
        with pytest.raises(Conflict) as excinfo, db.transaction() as tx:
            _approval(
                tx,
                owner,
                session,
                gate=gate,
                action="APPROVE",
                entity_type="episode",
                entity_id=v1["episode"],
            )
        constraint, sqlstate, message = _constraint_of(excinfo)
        assert (constraint, sqlstate) == ("approval_events_gate_type_check", "23514"), gate
        assert message == (
            'new row for relation "approval_events" violates check constraint '
            '"approval_events_gate_type_check"'
        )


def test_v1_gate1_revise_refused_with_original_diagnostic(db: Database, actors, v1) -> None:
    owner, session = actors
    with pytest.raises(Conflict) as excinfo, db.transaction() as tx:
        _approval(
            tx,
            owner,
            session,
            gate="SEASON_CONCEPT",
            action="REVISE",
            entity_type="season",
            entity_id=v1["season"],
        )
    constraint, sqlstate, message = _constraint_of(excinfo)
    assert (constraint, sqlstate) == ("approval_events_check1", "23514")
    assert "approval_events_check1" in message


def test_v1_gate2_approve_without_binding_refused_with_original_diagnostic(
    db: Database, actors, v1
) -> None:
    owner, session = actors
    with pytest.raises(Conflict) as excinfo, db.transaction() as tx:
        pkg = _seed_package(tx, v1["episode"])
        _approval(
            tx,
            owner,
            session,
            gate="EPISODE_FINAL",
            action="APPROVE",
            entity_type="episode",
            entity_id=v1["episode"],
            package_hash=pkg,
        )
    constraint, sqlstate, _ = _constraint_of(excinfo)
    assert (constraint, sqlstate) == ("approval_events_check2", "23514")


def test_v1_revise_without_feedback_refused_with_original_diagnostic(
    db: Database, actors, v1
) -> None:
    owner, session = actors
    with pytest.raises(Conflict) as excinfo, db.transaction() as tx:
        pkg = _seed_package(tx, v1["episode"])
        _approval(
            tx,
            owner,
            session,
            gate="EPISODE_FINAL",
            action="REVISE",
            entity_type="episode",
            entity_id=v1["episode"],
            package_hash=pkg,
        )
    constraint, sqlstate, _ = _constraint_of(excinfo)
    assert (constraint, sqlstate) == ("approval_events_check3", "23514")


def test_v1_scope_mismatch_keeps_the_legacy_package_guard_error(db: Database, actors, v1) -> None:
    """EPISODE_FINAL naming a season: the retained 0008 package trigger fires FIRST
    (BEFORE INSERT triggers run alphabetically, ahead of every CHECK exactly as they
    ran ahead of the original 0002 CHECKs) — the preserved diagnostic is ITS error."""
    owner, session = actors
    from microdrama.contracts.errors import Unauthorized

    with pytest.raises(Unauthorized) as excinfo, db.transaction() as tx:
        _approval(
            tx,
            owner,
            session,
            gate="EPISODE_FINAL",
            action="REJECT",
            entity_type="season",
            entity_id=v1["season"],
        )
    assert "no release package" in str(excinfo.value)


# --- A1V-7 (fix round 1): the 0029 replacement runs after every retained BEFORE guard -------------


def test_a1v7_an_expired_session_keeps_the_human_guard_precedence(db: Database, actors, v1) -> None:
    """A1V-7 (0027 comparison): a V1 SEASON_CONCEPT REVISE with an expired session
    fails the 0002 human-session guard (42501, 'approval events require a live
    human owner session') exactly as under 0027 — the 0029 gate-rules trigger must
    run AFTER every retained BEFORE guard, so its CHECK diagnostic (23514
    approval_events_check1) never preempts the human one on combined-invalid rows."""
    owner, _live = actors
    with db.transaction() as tx:
        expired = seed_human_session(tx, owner)
        # human_sessions CHECK (expires_at > created_at): age the WHOLE session,
        # so the expiry is honestly in the past for the approval's created_at.
        tx.execute(
            "UPDATE human_sessions SET created_at = now() - interval '1 hour', "
            "expires_at = now() - interval '59 minutes' WHERE id = %s",
            (expired,),
        )
    from microdrama.contracts.errors import Unauthorized

    with pytest.raises(Unauthorized) as excinfo, db.transaction() as tx:
        _approval(
            tx,
            owner,
            expired,
            gate="SEASON_CONCEPT",
            action="REVISE",
            entity_type="season",
            entity_id=v1["season"],
        )
    assert "approval events require a live human owner session" in str(excinfo.value)


# --- V3 admission -----------------------------------------------------------------------------


def test_v3_admits_every_season_gate_approve_and_reject(db: Database, actors, v3) -> None:
    owner, session = actors
    revision = 0
    for gate in ("SEASON_CONCEPT", *NEW_GATES):
        for action in ("APPROVE", "REJECT"):
            with db.transaction() as tx:
                activation = _open_activation(
                    tx, gate=gate, season_id=v3["season"], decision_revision=revision
                )
                _approval(
                    tx,
                    owner,
                    session,
                    gate=gate,
                    action=action,
                    entity_type="season",
                    entity_id=v3["season"],
                    expected_revision=revision,
                    activation_id=activation,
                )
            revision += 1


def test_v3_season_revise_without_notes_fails_the_deferred_trigger(
    db: Database, actors, v3
) -> None:
    """A-T1's 0030 case: a V3 season-gate REVISE commits only with a matching note."""
    owner, session = actors
    with pytest.raises(Conflict) as excinfo, db.transaction() as tx:
        activation = _open_activation(tx, gate="STORY_LOCK", season_id=v3["season"])
        _approval(
            tx,
            owner,
            session,
            gate="STORY_LOCK",
            action="REVISE",
            entity_type="season",
            entity_id=v3["season"],
            activation_id=activation,
        )
    assert "revision notes" in str(excinfo.value)


def test_v3_season_revise_with_a_matching_note_commits(db: Database, actors, v3) -> None:
    owner, session = actors
    with db.transaction() as tx:
        activation = _open_activation(tx, gate="STORY_LOCK", season_id=v3["season"])
        approval_id = uuid.uuid4()
        _approval(
            tx,
            owner,
            session,
            gate="STORY_LOCK",
            action="REVISE",
            entity_type="season",
            entity_id=v3["season"],
            activation_id=activation,
            id=approval_id,
        )
        insert_row(
            tx,
            "season_revision_notes",
            {
                "id": uuid.uuid4(),
                "approval_event_id": approval_id,
                "season_id": v3["season"],
                "gate_type": "STORY_LOCK",
                "note_key": "arc",
                "body": "Land the reversal on Fon's lie.",
            },
        )


def test_v3_gate2_rules_identical_to_v1(db: Database, actors, v3) -> None:
    owner, session = actors
    with db.transaction() as tx:
        pkg = _seed_package(tx, v3["episode"])
        activation = _open_activation(
            tx, gate="EPISODE_FINAL", season_id=v3["season"], episode_id=v3["episode"]
        )
        _approval(
            tx,
            owner,
            session,
            gate="EPISODE_FINAL",
            action="APPROVE",
            entity_type="episode",
            entity_id=v3["episode"],
            expected_revision=0,
            package_hash=pkg,
            activation_id=activation,
            **_gate2_hashes(),
        )
    with pytest.raises(Conflict) as excinfo, db.transaction() as tx:
        pkg = _seed_package(tx, v3["episode"])
        activation = _open_activation(
            tx,
            gate="EPISODE_FINAL",
            season_id=v3["season"],
            episode_id=v3["episode"],
            decision_revision=1,
        )
        _approval(
            tx,
            owner,
            session,
            gate="EPISODE_FINAL",
            action="REVISE",
            entity_type="episode",
            entity_id=v3["episode"],
            expected_revision=1,
            package_hash=pkg,
            activation_id=activation,
        )
    assert excinfo.value.details.get("constraint") == "approval_events_check3"
    with pytest.raises(Conflict) as excinfo, db.transaction() as tx:
        pkg = _seed_package(tx, v3["episode"])
        activation = _open_activation(
            tx,
            gate="EPISODE_FINAL",
            season_id=v3["season"],
            episode_id=v3["episode"],
            decision_revision=1,
        )
        _approval(
            tx,
            owner,
            session,
            gate="EPISODE_FINAL",
            action="APPROVE",
            entity_type="episode",
            entity_id=v3["episode"],
            expected_revision=1,
            package_hash=pkg,
            activation_id=activation,
        )
    assert excinfo.value.details.get("constraint") == "approval_events_check2"
    with db.transaction() as tx:
        pkg = _seed_package(tx, v3["episode"])
        activation = _open_activation(
            tx,
            gate="EPISODE_FINAL",
            season_id=v3["season"],
            episode_id=v3["episode"],
            decision_revision=1,
        )
        _approval(
            tx,
            owner,
            session,
            gate="EPISODE_FINAL",
            action="REVISE",
            entity_type="episode",
            entity_id=v3["episode"],
            expected_revision=1,
            package_hash=pkg,
            activation_id=activation,
            feedback=FEEDBACK,
        )


# --- V3 rejection under the new constraint names ----------------------------------------------


def test_v3_refuses_scope_mismatch(db: Database, actors, v3) -> None:
    owner, session = actors
    with pytest.raises(Conflict) as excinfo, db.transaction() as tx:
        _approval(
            tx,
            owner,
            session,
            gate="STORY_LOCK",
            action="APPROVE",
            entity_type="episode",
            entity_id=v3["episode"],
        )
    assert excinfo.value.details.get("constraint") == "approval_events_v3_scope"
    from microdrama.contracts.errors import Unauthorized

    # EPISODE_FINAL naming a season keeps the retained 0008 package-guard error in
    # V3 too (unchanged guard, unchanged precedence — see the V1 sibling above).
    with pytest.raises(Unauthorized), db.transaction() as tx:
        _approval(
            tx,
            owner,
            session,
            gate="EPISODE_FINAL",
            action="REJECT",
            entity_type="season",
            entity_id=v3["season"],
        )


def test_v3_refuses_feedback_on_non_revise(db: Database, actors, v3) -> None:
    owner, session = actors
    for gate in ("SEASON_CONCEPT", "STORY_LOCK"):
        with pytest.raises(Conflict) as excinfo, db.transaction() as tx:
            _approval(
                tx,
                owner,
                session,
                gate=gate,
                action="REJECT",
                entity_type="season",
                entity_id=v3["season"],
                feedback=FEEDBACK,
            )
        assert excinfo.value.details.get("constraint") == (
            "approval_events_v3_feedback_revise_only"
        )
    with pytest.raises(Conflict) as excinfo, db.transaction() as tx:
        pkg = _seed_package(tx, v3["episode"])
        _approval(
            tx,
            owner,
            session,
            gate="EPISODE_FINAL",
            action="REJECT",
            entity_type="episode",
            entity_id=v3["episode"],
            package_hash=pkg,
            feedback=FEEDBACK,
        )
    assert excinfo.value.details.get("constraint") == ("approval_events_v3_feedback_revise_only")


def test_v3_season_revise_with_feedback_refused(db: Database, actors, v3) -> None:
    owner, session = actors
    with pytest.raises(Conflict) as excinfo, db.transaction() as tx:
        _approval(
            tx,
            owner,
            session,
            gate="CAST_LOCK",
            action="REVISE",
            entity_type="season",
            entity_id=v3["season"],
            feedback=FEEDBACK,
        )
    assert excinfo.value.details.get("constraint") == "approval_events_v3_season_revise_notes"


def test_unknown_entity_still_gets_v1_rules(db: Database, actors) -> None:
    # A missing entity resolves to NULL -> the V1 branch: the original rules apply
    # exactly as the dropped CHECKs did (no existence requirement either).
    owner, session = actors
    with pytest.raises(Conflict) as excinfo, db.transaction() as tx:
        _approval(
            tx,
            owner,
            session,
            gate="STORY_LOCK",
            action="APPROVE",
            entity_type="season",
            entity_id=uuid.uuid4(),
        )
    assert excinfo.value.details.get("constraint") == "approval_events_check"


# --- the V3 approval-decision identity and its partitions (0030, N1R-3/N1R3-1) ----------------


def test_v1_row_carrying_activation_identity_is_refused(db: Database, actors, v1) -> None:
    owner, session = actors
    with db.transaction() as tx:
        foreign_activation = _open_activation(tx, gate="STORY_LOCK", season_id=v1["season"])
    with pytest.raises(Conflict) as excinfo, db.transaction() as tx:
        _approval(
            tx,
            owner,
            session,
            gate="SEASON_CONCEPT",
            action="APPROVE",
            entity_type="season",
            entity_id=v1["season"],
            activation_id=foreign_activation,
        )
    assert excinfo.value.details.get("constraint") == "approval_events_v3_identity"


def test_v3_row_without_activation_identity_is_refused(db: Database, actors, v3) -> None:
    owner, session = actors
    with pytest.raises(Conflict) as excinfo, db.transaction() as tx:
        _approval(
            tx,
            owner,
            session,
            gate="STORY_LOCK",
            action="APPROVE",
            entity_type="season",
            entity_id=v3["season"],
        )
    assert excinfo.value.details.get("constraint") == "approval_events_v3_identity"


def test_activation_ancestry_mismatch_is_refused(db: Database, actors, v3, v1) -> None:
    """The activation must match the approval's complete scope and workflow."""
    owner, session = actors
    # An activation opened on the V1 season never validates a V3 approval.
    with db.transaction() as tx:
        foreign = _open_activation(tx, gate="STORY_LOCK", season_id=v1["season"])
    with pytest.raises(Conflict) as excinfo, db.transaction() as tx:
        _approval(
            tx,
            owner,
            session,
            gate="STORY_LOCK",
            action="APPROVE",
            entity_type="season",
            entity_id=v3["season"],
            activation_id=foreign,
        )
    assert excinfo.value.details.get("constraint") == "approval_events_v3_identity"
    # A decision_revision mismatch is refused too.
    with pytest.raises(Conflict) as excinfo, db.transaction() as tx:
        activation = _open_activation(
            tx, gate="STORY_LOCK", season_id=v3["season"], decision_revision=4
        )
        _approval(
            tx,
            owner,
            session,
            gate="STORY_LOCK",
            action="APPROVE",
            entity_type="season",
            entity_id=v3["season"],
            expected_revision=0,
            activation_id=activation,
        )
    assert excinfo.value.details.get("constraint") == "approval_events_v3_identity"


def test_one_decision_per_activation_and_per_scope_revision(db: Database, actors, v3) -> None:
    owner, session = actors
    with db.transaction() as tx:
        activation = _open_activation(tx, gate="STORY_LOCK", season_id=v3["season"])
        _approval(
            tx,
            owner,
            session,
            gate="STORY_LOCK",
            action="APPROVE",
            entity_type="season",
            entity_id=v3["season"],
            activation_id=activation,
        )
    # A second decision on the SAME activation conflicts.
    with pytest.raises(Conflict), db.transaction() as tx:
        _approval(
            tx,
            owner,
            session,
            gate="STORY_LOCK",
            action="REJECT",
            entity_type="season",
            entity_id=v3["season"],
            activation_id=activation,
        )
    # A same-scope/revision double-decision under a second activation conflicts too.
    with pytest.raises(Conflict), db.transaction() as tx:
        second = _open_activation(tx, gate="STORY_LOCK", season_id=v3["season"])
        _approval(
            tx,
            owner,
            session,
            gate="STORY_LOCK",
            action="REJECT",
            entity_type="season",
            entity_id=v3["season"],
            activation_id=second,
        )


def test_extension_decision_reuses_a_season_used_revision(db: Database, actors, v3) -> None:
    """N1R-3: an extension's revision counter restarts at 0 — the V3 partition keys the
    full scope (extension included), so no collision with preserved season history."""
    owner, session = actors
    with db.transaction() as tx:
        extension_id = uuid.uuid4()
        insert_row(
            tx,
            "season_extensions",
            {
                "id": extension_id,
                "season_id": v3["season"],
                "planning_state": "PLANNED",
                "episode_start": 2,
                "episode_end": 4,
            },
        )
    # The season's own gate row at revision 0 (pre-existing season history)...
    with db.transaction() as tx:
        activation = _open_activation(tx, gate="STORY_LOCK", season_id=v3["season"])
        _approval(
            tx,
            owner,
            session,
            gate="STORY_LOCK",
            action="APPROVE",
            entity_type="season",
            entity_id=v3["season"],
            activation_id=activation,
        )
    # ...and the extension's gate row at its own revision 0 — both commit.
    with db.transaction() as tx:
        insert_row(
            tx,
            "season_tracks",
            {
                "id": uuid.uuid4(),
                "season_id": v3["season"],
                "planning_state": "PLANNED",
                "release_state": "RELEASING",
            },
        )
        ext_activation = _open_activation(
            tx, gate="STORY_LOCK", season_id=v3["season"], extension_id=extension_id
        )
        _approval(
            tx,
            owner,
            session,
            gate="STORY_LOCK",
            action="APPROVE",
            entity_type="season",
            entity_id=v3["season"],
            activation_id=ext_activation,
            extension_id=extension_id,
        )

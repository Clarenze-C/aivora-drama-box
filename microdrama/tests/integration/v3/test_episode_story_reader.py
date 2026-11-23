"""B1 §4 (B-T2's reader-selection clauses): ``read_episode_story``.

The version-tagged view — V1(plan, script), V2(pack) or V3(pack) — selected
through the season's workflow version. The `v3` arm resolves through the
current-``content_revision`` binding with exact pack ID/version/hash
verification and the expected scope derived through the STORY LOCK approval
(B1R2-2: season **and** extension bindings). The `v1` arm prefers a qualifying
V2 pack. A corrupt **selected** record fails — never a fallback.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

import pytest

from microdrama.contracts.errors import Conflict, NotFound
from microdrama.contracts.examples import (
    episode_plan,
    script,
    season_scope,
    v2_episode_pack,
    v3_episode_pack,
)
from microdrama.contracts.hashing import canonical_hash
from microdrama.contracts.season import EpisodePlan, Script
from microdrama.contracts.v2 import EpisodePack
from microdrama.contracts.v3_story import EpisodePackV3, v3_story_record_id
from microdrama.persistence.db import Database, Tx, insert_row, jsonb
from microdrama.story_v3.reader import read_episode_story
from microdrama.testing.seed import seed_episode, seed_owner, seed_season

pytestmark = pytest.mark.db


def _pack_for(scope: uuid.UUID, episode_number: int, *, version: int = 1) -> EpisodePackV3:
    template = v3_episode_pack()
    fields = template.model_dump(mode="python", exclude={"content_sha256"})
    fields.update(
        planning_scope_id=scope,
        record_id=v3_story_record_id("episode", scope, str(episode_number)),
        episode_number=episode_number,
        version=version,
    )
    return EpisodePackV3.seal(**fields)


def _store_pack(tx: Tx, pack: EpisodePackV3) -> None:
    insert_row(
        tx,
        "v3_story_documents",
        {
            "contract_type": "episode",
            "record_id": pack.record_id,
            "version": pack.version,
            "payload": jsonb(pack.model_dump(mode="json")),
            "content_sha256": canonical_hash(pack),
            "planning_scope_id": pack.planning_scope_id,
            "valid_from": pack.valid_from,
        },
    )


def _story_lock_approval(
    tx: Tx,
    season_id: uuid.UUID,
    owner_id: uuid.UUID,
    session_id: uuid.UUID,
    *,
    extension_id: uuid.UUID | None = None,
    decision_revision: int = 0,
    gate: str = "STORY_LOCK",
    action: str = "APPROVE",
) -> uuid.UUID:
    """A decided gate approval (STORY_LOCK APPROVE by default; the gate/action
    are parameterized for the approval-authority negatives)."""
    activation_id, approval_id = uuid.uuid4(), uuid.uuid4()
    tx.execute(
        "INSERT INTO gate_activations (id, gate_type, season_id, extension_id, "
        "binding_sha256, content_revision, decision_revision) "
        "VALUES (%s, %s, %s, %s, %s, 0, %s)",
        (activation_id, gate, season_id, extension_id, "b" * 64, decision_revision),
    )
    tx.execute(
        "INSERT INTO approval_events (id, gate_type, action, entity_type, entity_id, "
        "expected_revision, package_hash, actor_owner_id, actor_session_id, idempotency_key, "
        "command_hash, feedback, activation_id, extension_id, reason) "
        "VALUES (%s, %s, %s, 'season', %s, %s, %s, %s, %s, %s, %s, "
        "'[]'::jsonb, %s, %s, %s)",
        (
            approval_id,
            gate,
            action,
            season_id,
            decision_revision,
            "b" * 64,
            owner_id,
            session_id,
            f"b1r-{approval_id.hex[:8]}",
            "c" * 64,
            activation_id,
            extension_id,
            "reshaped after review" if action == "REJECT" else None,
        ),
    )
    tx.execute(
        "INSERT INTO gate_activation_events (id, activation_id, kind, approval_event_id) "
        "VALUES (%s, %s, 'DECIDED', %s)",
        (uuid.uuid4(), activation_id, approval_id),
    )
    return approval_id


def _seed_v3_episode(
    db: Database, *, extension: bool = False, extension_start: int = 1
) -> tuple[uuid.UUID, uuid.UUID, EpisodePackV3, uuid.UUID]:
    """A v3 season + track + episode + track + decided approval + binding + pack.

    Returns (season_id, episode_id, pack, scope_id) — scope is the extension id
    when ``extension`` (B1R2-2's extension arm), else the season id.
    """
    season_id, episode_id, owner_id, session_id = (
        uuid.uuid4(),
        uuid.uuid4(),
        uuid.uuid4(),
        uuid.uuid4(),
    )
    extension_id = uuid.uuid4() if extension else None
    scope = extension_id or season_id
    with db.transaction() as tx:
        insert_row(
            tx,
            "owners",
            {"id": owner_id, "username": f"b1r-{owner_id.hex[:6]}", "password_hash": "x" * 60},
        )
        insert_row(
            tx,
            "human_sessions",
            {
                "id": session_id,
                "owner_id": owner_id,
                "token_hash": f"tok-{session_id.hex}",
                "csrf_token_hash": f"csrf-{session_id.hex}",
                "expires_at": datetime.now(tz=UTC) + timedelta(hours=1),
            },
        )
        insert_row(
            tx,
            "seasons",
            {
                "id": season_id,
                "state": "PROPOSED",
                "title_th": "b1",
                "title_en": "b1",
                "approved_scope_hash": canonical_hash(season_scope()),
                "workflow_version": "v3",
            },
        )
        tx.execute(
            "INSERT INTO season_tracks (id, season_id, planning_state, release_state) "
            "VALUES (%s, %s, 'STORY_LOCKED', 'NOT_SCHEDULED')",
            (uuid.uuid4(), season_id),
        )
        tx.execute(
            "INSERT INTO episodes (id, season_id, episode_number, state, approved_scope_hash) "
            "VALUES (%s, %s, 1, 'PLANNED', %s)",
            (episode_id, season_id, "d" * 64),
        )
        tx.execute(
            "INSERT INTO episode_tracks (id, episode_id, production_state, release_state, "
            "content_revision) VALUES (%s, %s, 'PLANNED', 'UNSCHEDULED', 0)",
            (uuid.uuid4(), episode_id),
        )
        if extension:
            tx.execute(
                "INSERT INTO season_extensions (id, season_id, planning_state, episode_start, "
                "episode_end) VALUES (%s, %s, 'PLANNED', %s, 10)",
                (extension_id, season_id, extension_start),
            )
        approval_id = _story_lock_approval(
            tx, season_id, owner_id, session_id, extension_id=extension_id
        )
        pack = _pack_for(scope, 1)
        _store_pack(tx, pack)
        tx.execute(
            "INSERT INTO v3_episode_story_bindings (episode_id, season_id, episode_number, "
            "pack_record_id, pack_version, pack_sha256, story_lock_approval_event_id, "
            "content_revision, story_lock_scope_revision) "
            "VALUES (%s, %s, 1, %s, 1, %s, %s, 0, 0)",
            (episode_id, season_id, pack.record_id, pack.content_sha256, approval_id),
        )
    return season_id, episode_id, pack, scope


# --- the v3 arm -------------------------------------------------------------------------------------


def test_v3_resolves_through_the_current_revision_binding(db: Database) -> None:
    _, episode_id, pack, scope = _seed_v3_episode(db)
    with db.transaction(readonly=True) as tx:
        view = read_episode_story(tx, episode_id)
    assert view.version == "v3"
    assert view.pack_v3 == pack
    assert view.pack_v3.planning_scope_id == scope


def test_v3_extension_binding_resolves_the_scope_through_the_approval(db: Database) -> None:
    # B1R2-2: the pack's scope is the EXTENSION; comparing against the binding's
    # season_id alone would reject it
    season_id, episode_id, pack, extension_id = _seed_v3_episode(db, extension=True)
    assert pack.planning_scope_id == extension_id != season_id
    with db.transaction(readonly=True) as tx:
        view = read_episode_story(tx, episode_id)
    assert view.version == "v3" and view.pack_v3 == pack


def test_v3_extension_range_mismatch_refuses(db: Database) -> None:
    # episode_start is identity-immutable, so the out-of-range shape is seeded:
    # the extension starts at 2 while the binding sits at episode_number 1
    _, episode_id, _, _ = _seed_v3_episode(db, extension=True, extension_start=2)
    with pytest.raises(Conflict, match="range"):
        with db.transaction(readonly=True) as tx:
            read_episode_story(tx, episode_id)


def test_v3_scope_mismatch_and_hash_mismatch_refuse_without_fallback(db: Database) -> None:
    # scope mismatch: a pack scoped to the SEASON while the approval names an
    # extension (and the extension covers the number)
    season_id, episode_id, _, extension_id = _seed_v3_episode(db, extension=True)
    season_pack = _pack_for(season_id, 1)
    with db.transaction() as tx:
        actors = tx.fetchone(
            "SELECT actor_owner_id, actor_session_id FROM approval_events "
            "WHERE entity_id = %s AND gate_type = 'STORY_LOCK'",
            (season_id,),
        )
        approval_id = _story_lock_approval(
            tx,
            season_id,
            actors["actor_owner_id"],
            actors["actor_session_id"],
            extension_id=extension_id,
            decision_revision=1,
        )
        _store_pack(tx, season_pack)
        tx.execute(
            "INSERT INTO v3_episode_story_bindings (episode_id, season_id, episode_number, "
            "pack_record_id, pack_version, pack_sha256, story_lock_approval_event_id, "
            "content_revision, story_lock_scope_revision) "
            "VALUES (%s, %s, 1, %s, 1, %s, %s, 1, 0)",
            (episode_id, season_id, season_pack.record_id, season_pack.content_sha256, approval_id),
        )
        tx.execute(
            "UPDATE episode_tracks SET content_revision = 1 WHERE episode_id = %s",
            (episode_id,),
        )
    with pytest.raises(Conflict, match="different planning scope"):
        with db.transaction(readonly=True) as tx:
            read_episode_story(tx, episode_id)

    # hash mismatch: the binding names a different seal than the stored pack
    # (the table is append-only, so the mismatch rides a NEW binding at a bumped
    # content_revision — the amendment shape)
    other_season, other_episode, other_pack, _ = _seed_v3_episode(db)
    with db.transaction() as tx:
        actors = tx.fetchone(
            "SELECT actor_owner_id, actor_session_id FROM approval_events "
            "WHERE entity_id = %s AND gate_type = 'STORY_LOCK'",
            (other_season,),
        )
        approval_id = _story_lock_approval(
            tx,
            other_season,
            actors["actor_owner_id"],
            actors["actor_session_id"],
            decision_revision=1,
        )
        tx.execute(
            "INSERT INTO v3_episode_story_bindings (episode_id, season_id, episode_number, "
            "pack_record_id, pack_version, pack_sha256, story_lock_approval_event_id, "
            "content_revision, story_lock_scope_revision) "
            "VALUES (%s, %s, 1, %s, 1, %s, %s, 1, 0)",
            (other_episode, other_season, other_pack.record_id, "e" * 64, approval_id),
        )
        tx.execute(
            "UPDATE episode_tracks SET content_revision = 1 WHERE episode_id = %s",
            (other_episode,),
        )
    with pytest.raises(Conflict, match="seal"):
        with db.transaction(readonly=True) as tx:
            read_episode_story(tx, other_episode)


def test_v3_missing_binding_or_episode_refuses_not_found(db: Database) -> None:
    season_id, episode_id, _, _ = _seed_v3_episode(db)
    with db.transaction() as tx:  # the fence moved past the binding (an amendment)
        tx.execute(
            "UPDATE episode_tracks SET content_revision = 4 WHERE episode_id = %s",
            (episode_id,),
        )
    with pytest.raises(NotFound, match="binding"):
        with db.transaction(readonly=True) as tx:
            read_episode_story(tx, episode_id)
    with pytest.raises(NotFound):
        with db.transaction(readonly=True) as tx:
            read_episode_story(tx, uuid.uuid4())


def test_v3_binding_of_a_foreign_season_refuses(db: Database) -> None:
    """B1R2-2: the binding's season must be the EPISODE's season — a binding that
    is internally consistent for another season (its approval, its pack, the
    matching episode number) must not serve that season's story here."""
    season_id, episode_id, _, _ = _seed_v3_episode(db)
    other_season, _, other_pack, _ = _seed_v3_episode(db)
    with db.transaction() as tx:
        actors = tx.fetchone(
            "SELECT actor_owner_id, actor_session_id FROM approval_events "
            "WHERE entity_id = %s AND gate_type = 'STORY_LOCK'",
            (other_season,),
        )
        foreign_approval = _story_lock_approval(
            tx,
            other_season,
            actors["actor_owner_id"],
            actors["actor_session_id"],
            decision_revision=1,
        )
        # the episode's own binding is replaced by one that is fully consistent
        # with the OTHER season (approval, pack, seal, number) but the episode
        # lives in this season — the table is append-only, so the fence moves
        # to a fresh revision carrying the foreign binding
        tx.execute(
            "INSERT INTO v3_episode_story_bindings (episode_id, season_id, episode_number, "
            "pack_record_id, pack_version, pack_sha256, story_lock_approval_event_id, "
            "content_revision, story_lock_scope_revision) "
            "VALUES (%s, %s, 1, %s, 1, %s, %s, 1, 0)",
            (
                episode_id,
                other_season,
                other_pack.record_id,
                other_pack.content_sha256,
                foreign_approval,
            ),
        )
        tx.execute(
            "UPDATE episode_tracks SET content_revision = 1 WHERE episode_id = %s",
            (episode_id,),
        )
    with pytest.raises(Conflict, match="season"):
        with db.transaction(readonly=True) as tx:
            read_episode_story(tx, episode_id)


@pytest.mark.parametrize(
    ("gate", "action"),
    [("SEASON_CONCEPT", "APPROVE"), ("STORY_LOCK", "REJECT")],
)
def test_v3_approval_must_be_a_story_lock_approve(db: Database, gate: str, action: str) -> None:
    """The binding's approval event is STORY LOCK authority only — a decided
    SEASON_CONCEPT approval or a STORY_LOCK rejection is not approval authority
    for the episode's story, even with matching ancestry."""
    season_id, episode_id, pack, _ = _seed_v3_episode(db)
    with db.transaction() as tx:
        actors = tx.fetchone(
            "SELECT actor_owner_id, actor_session_id FROM approval_events "
            "WHERE entity_id = %s AND gate_type = 'STORY_LOCK'",
            (season_id,),
        )
        not_authority = _story_lock_approval(
            tx,
            season_id,
            actors["actor_owner_id"],
            actors["actor_session_id"],
            decision_revision=1,
            gate=gate,
            action=action,
        )
        tx.execute(
            "INSERT INTO v3_episode_story_bindings (episode_id, season_id, episode_number, "
            "pack_record_id, pack_version, pack_sha256, story_lock_approval_event_id, "
            "content_revision, story_lock_scope_revision) "
            "VALUES (%s, %s, 1, %s, 1, %s, %s, 1, 0)",
            (episode_id, season_id, pack.record_id, pack.content_sha256, not_authority),
        )
        tx.execute(
            "UPDATE episode_tracks SET content_revision = 1 WHERE episode_id = %s",
            (episode_id,),
        )
    with pytest.raises(Conflict, match="STORY LOCK"):
        with db.transaction(readonly=True) as tx:
            read_episode_story(tx, episode_id)


# --- the v1 arm --------------------------------------------------------------------------------------


def _v2_pack_for_episode(episode_id: uuid.UUID, season_id: uuid.UUID) -> EpisodePack:
    template = v2_episode_pack()
    fields = template.model_dump(mode="python", exclude={"content_sha256"})
    fields.update(episode_id=episode_id, season_id=season_id)
    return EpisodePack.seal(**fields)


def test_v1_prefers_a_qualifying_v2_pack(db: Database) -> None:
    with db.transaction() as tx:
        owner = seed_owner(tx)
        season_id = seed_season(tx, owner_id=owner, state="SEASON_APPROVED")
        episode_id = seed_episode(tx, season_id)
    pack = _v2_pack_for_episode(episode_id, season_id)
    with db.transaction() as tx:
        tx.execute(
            "INSERT INTO v2_contract_documents (contract_type, record_id, version, payload, "
            "payload_sha256, valid_from, current) VALUES ('EpisodePack', %s, 1, %s, %s, %s, true)",
            (
                pack.record_id,
                jsonb(pack.model_dump(mode="json")),
                canonical_hash(pack),
                pack.valid_from,
            ),
        )
    with db.transaction(readonly=True) as tx:
        view = read_episode_story(tx, episode_id)
    assert view.version == "v2" and view.pack == pack


def test_v1_corrupt_selected_v2_pack_refuses_never_falls_back(db: Database) -> None:
    with db.transaction() as tx:
        owner = seed_owner(tx)
        season_id = seed_season(tx, owner_id=owner, state="SEASON_APPROVED")
        episode_id = seed_episode(tx, season_id)
    pack = _v2_pack_for_episode(episode_id, season_id)
    with db.transaction() as tx:  # a plan exists — the fallback temptation
        plan = episode_plan().model_copy(
            update={
                "episode_id": episode_id,
                "season_id": season_id,
                "approved_scope_hash": canonical_hash(season_scope()),
            }
        )
        tx.execute(
            "UPDATE episodes SET plan = %s WHERE id = %s",
            (jsonb(plan.model_dump(mode="json")), episode_id),
        )
        tx.execute(
            "INSERT INTO v2_contract_documents (contract_type, record_id, version, payload, "
            "payload_sha256, valid_from, current) VALUES ('EpisodePack', %s, 1, %s, %s, %s, true)",
            (
                pack.record_id,
                jsonb(pack.model_dump(mode="json")),
                "0" * 64,  # corrupt: the stored hash does not match the payload
                pack.valid_from,
            ),
        )
    with pytest.raises(Conflict, match="no fallback"):
        with db.transaction(readonly=True) as tx:
            read_episode_story(tx, episode_id)


def test_v1_returns_the_plan_and_current_script_pair(db: Database) -> None:
    with db.transaction() as tx:
        owner = seed_owner(tx)
        season_id = seed_season(tx, owner_id=owner, state="SEASON_APPROVED")
        episode_id = seed_episode(tx, season_id)
        plan = episode_plan().model_copy(
            update={
                "episode_id": episode_id,
                "season_id": season_id,
                "approved_scope_hash": canonical_hash(season_scope()),
            }
        )
        tx.execute(
            "UPDATE episodes SET plan = %s WHERE id = %s",
            (jsonb(plan.model_dump(mode="json")), episode_id),
        )
        current = script().model_copy(
            update={
                "episode_id": episode_id,
                "approved_scope_hash": plan.approved_scope_hash,
            }
        )
        script_id = uuid.uuid4()
        tx.execute(
            "INSERT INTO scripts (id, episode_id, version, canon_version, body, body_hash, "
            "status) VALUES (%s, %s, 1, 1, %s, %s, 'CURRENT')",
            (
                script_id,
                episode_id,
                jsonb(current.model_dump(mode="json")),
                canonical_hash(current),
            ),
        )
        tx.execute(
            "UPDATE episodes SET current_script_id = %s WHERE id = %s", (script_id, episode_id)
        )
    with db.transaction(readonly=True) as tx:
        view = read_episode_story(tx, episode_id)
    assert view.version == "v1"
    assert view.plan == EpisodePlan.model_validate(plan.model_dump(mode="json"))
    assert view.script == Script.model_validate(current.model_dump(mode="json"))


def test_v1_with_no_story_at_all_is_not_found(db: Database) -> None:
    with db.transaction() as tx:
        owner = seed_owner(tx)
        season_id = seed_season(tx, owner_id=owner, state="SEASON_APPROVED")
        episode_id = seed_episode(tx, season_id)  # no plan, no pack
    with pytest.raises(NotFound):
        with db.transaction(readonly=True) as tx:
            read_episode_story(tx, episode_id)

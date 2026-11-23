"""B1 §2.2/§2.4 (prepares B-T3): ``StoryV3Store`` and the generation-round store.

The store keeps ``StoryV2Store``'s record rules — consecutive versions, one
current row, hash re-verified on read — without its locking (OB-2): no advisory
lock, no document-row FOR UPDATE; every mutation runs on the caller's
transaction. Duplicates are refused strictly. The round counter is monotonic
and never resets (PB-2).
"""

from __future__ import annotations

import uuid

import pytest

from microdrama.contracts.errors import Conflict
from microdrama.contracts.examples import v3_concept_intake, v3_episode_pack
from microdrama.contracts.v3_story import (
    ConceptIntakeV3,
    EpisodePackV3,
    v3_story_record_id,
)
from microdrama.persistence.db import Database, Tx, insert_row, jsonb
from microdrama.story_v3.store import GenerationRoundStore, StoryV3Store

pytestmark = pytest.mark.db


def _scope_track(tx: Tx, season_id: uuid.UUID) -> None:
    """The caller's held scope lock (LOCK-ORDER §3 (v1.4, B)): the store's
    contract is that its caller already holds the season's track row."""
    tx.fetchone(
        "SELECT revision FROM season_tracks WHERE season_id = %s FOR UPDATE", (season_id,)
    )


def _seed_v3_season(db: Database) -> uuid.UUID:
    from microdrama.contracts.examples import season_scope
    from microdrama.contracts.hashing import canonical_hash
    from microdrama.persistence.db import insert_row

    season_id = uuid.uuid4()
    with db.transaction() as tx:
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
            "VALUES (%s, %s, 'IDEA', 'NOT_SCHEDULED')",
            (uuid.uuid4(), season_id),
        )
    return season_id


def _intake_for(scope: uuid.UUID, *, version: int) -> ConceptIntakeV3:
    return ConceptIntakeV3.seal(
        record_id=v3_story_record_id("intake", scope),
        planning_scope_id=scope,
        version=version,
        created_at=v3_concept_intake().created_at,
        updated_at=v3_concept_intake().updated_at,
        valid_from=v3_concept_intake().valid_from,
        idea_line="หนี้ที่ไม่มีใครบอก — a hidden family debt surfaces.",
        requested_episode_count=24,
    )


def test_save_bundle_appends_consecutively_and_flips_current(db: Database) -> None:
    season = _seed_v3_season(db)
    store = StoryV3Store(db)
    v1 = _intake_for(season, version=1)
    v2 = _intake_for(season, version=2)

    with db.transaction() as tx:
        _scope_track(tx, season)
        store.save_bundle(tx, [v1])
    with db.transaction(readonly=True) as tx:
        current = tx.fetchone(
            "SELECT version, current FROM v3_story_documents WHERE record_id = %s",
            (v1.record_id,),
        )
        assert current == {"version": 1, "current": True}

    with db.transaction() as tx:
        _scope_track(tx, season)
        store.save_bundle(tx, [v2])
    with db.transaction(readonly=True) as tx:
        rows = tx.fetchall(
            "SELECT version, current FROM v3_story_documents "
            "WHERE record_id = %s ORDER BY version",
            (v1.record_id,),
        )
        assert [dict(r) for r in rows] == [
            {"version": 1, "current": False},
            {"version": 2, "current": True},
        ]


def test_save_bundle_refuses_gap_versions_and_duplicates(db: Database) -> None:
    season = _seed_v3_season(db)
    store = StoryV3Store(db)

    with pytest.raises(Conflict, match="consecutively"):
        with db.transaction() as tx:
            _scope_track(tx, season)
            store.save_bundle(tx, [_intake_for(season, version=2)])

    first = _intake_for(season, version=1)
    with db.transaction() as tx:
        _scope_track(tx, season)
        store.save_bundle(tx, [first])
    # a duplicate (type, id, version) is refused — strictly, even an identical
    # replay (Design-note edit #4)
    with pytest.raises(Conflict, match="already exists"):
        with db.transaction() as tx:
            _scope_track(tx, season)
            store.save_bundle(tx, [first])
    # and within one bundle
    with pytest.raises(Conflict, match="duplicate"):
        with db.transaction() as tx:
            _scope_track(tx, season)
            store.save_bundle(tx, [first, first])


def test_read_revalidates_the_model_and_reverifies_the_hash(db: Database) -> None:
    season = _seed_v3_season(db)
    store = StoryV3Store(db)
    intake = _intake_for(season, version=1)
    pack = v3_episode_pack()

    with db.transaction() as tx:
        _scope_track(tx, season)
        store.save_bundle(tx, [intake])

    with db.transaction(readonly=True) as tx:
        revived = store.read(tx, ConceptIntakeV3, intake.record_id)
        assert revived == intake
        exact = store.read(tx, ConceptIntakeV3, intake.record_id, version=1)
        assert exact == intake
        assert store.read(tx, ConceptIntakeV3, uuid.uuid4()) is None

    # a corrupt selected row refuses on read: B1-1's DDL makes an UPDATE
    # impossible, so the corruption vector is a direct INSERT whose stored
    # hash does not match its payload (a broken writer, not a broken store)
    corrupted = _intake_for(season, version=2)
    with db.transaction() as tx:
        tx.execute(  # the one legal UPDATE: the supersede flip (B1-1)
            "UPDATE v3_story_documents SET current = false "
            "WHERE record_id = %s AND current",
            (intake.record_id,),
        )
        insert_row(
            tx,
            "v3_story_documents",
            {
                "contract_type": "intake",
                "record_id": corrupted.record_id,
                "version": 2,
                "payload": jsonb(corrupted.model_dump(mode="json")),
                "content_sha256": "f" * 64,
                "planning_scope_id": season,
                "valid_from": corrupted.valid_from,
            },
        )
    with pytest.raises(Conflict, match="hash is invalid"):
        with db.transaction(readonly=True) as tx:
            store.read(tx, ConceptIntakeV3, intake.record_id)

    # an unknown model is refused at the registry door
    with pytest.raises(Conflict, match="not a registered"):
        with db.transaction(readonly=True) as tx:
            store.read(tx, EpisodePackV3, pack.record_id)  # type: ignore[arg-type]


def test_generation_round_is_lazy_monotonic_and_never_resets(db: Database) -> None:
    season = _seed_v3_season(db)
    rounds = GenerationRoundStore(db)

    with db.transaction(readonly=True) as tx:
        assert rounds.current(tx, season) is None

    with db.transaction() as tx:  # lazy create, first value 1
        _scope_track(tx, season)
        assert rounds.ensure(tx, season) == 1
        assert rounds.ensure(tx, season) == 1  # idempotent, no reset
        assert rounds.advance(tx, season) == 2
        assert rounds.current(tx, season) == 2
        assert rounds.advance(tx, season) == 3
        assert rounds.ensure(tx, season) == 3  # ensure never resets the counter

    other = _seed_v3_season(db)
    with db.transaction() as tx:  # a second scope has its own identity
        _scope_track(tx, other)
        assert rounds.ensure(tx, other) == 1
        assert rounds.current(tx, other) == 1

    with pytest.raises(Conflict, match="ensure it first"):
        with db.transaction() as tx:  # advance without a row refuses
            _scope_track(tx, uuid.uuid4())
            rounds.advance(tx, uuid.uuid4())

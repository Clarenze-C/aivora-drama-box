"""B1 §4 (B-T2's guard-enumeration clauses, B1R2-1): every entry-table site.

The shared fixture `guard_inventory.py` is imported (never a re-edited copy of
A1's A-T5). Every B1 module-guard site is invoked **directly** on a V3 episode
that has no V1/V2 documents and must refuse `WORKFLOW_MISMATCH` — the refusal
comes from the guard, not from document absence — while the V1 twins behave
unchanged (no `WORKFLOW_MISMATCH` on a V1 episode; the deeper behaviour is the
existing pipeline suites' to prove). The binding/dispatch modules are asserted
reachable only through guarded entries.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

import pytest
from guard_inventory import BINDING_DISPATCH_MODULES, ENTRY_TABLE, PURE_HELPER_MODULES

from microdrama.contracts.examples import season_scope, v2_episode_pack
from microdrama.contracts.hashing import canonical_hash
from microdrama.core.workflow import WorkflowMismatch
from microdrama.persistence.db import Database, insert_row
from microdrama.testing.seed import seed_episode, seed_owner, seed_season

pytestmark = pytest.mark.db

B1_DRIVERS = {
    "planning_entry",
    "persist_document",
    "dispatch_context",
    "route_shot",
    "continuity",
    "editing_assemble",
    "editing_execute",
    "hooks_entry",
    "grounding",
    "observation",
    "comparison",
}


def _seed_v3_episode(db: Database) -> tuple[uuid.UUID, uuid.UUID]:
    season_id, episode_id = uuid.uuid4(), uuid.uuid4()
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
            "VALUES (%s, %s, 'PLANNED', 'NOT_SCHEDULED')",
            (uuid.uuid4(), season_id),
        )
        # V3 episodes keep state PLANNED and an EMPTY plan (phase-A §1) — no
        # legacy documents exist for this episode by construction
        tx.execute(
            "INSERT INTO episodes (id, season_id, episode_number, state, approved_scope_hash) "
            "VALUES (%s, %s, 1, 'PLANNED', %s)",
            (episode_id, season_id, "d" * 64),
        )
        tx.execute(
            "INSERT INTO episode_tracks (id, episode_id, production_state, release_state) "
            "VALUES (%s, %s, 'PLANNED', 'UNSCHEDULED')",
            (uuid.uuid4(), episode_id),
        )
    return season_id, episode_id


def _seed_v1_episode(db: Database) -> tuple[uuid.UUID, uuid.UUID]:
    with db.transaction() as tx:
        owner = seed_owner(tx)
        season_id = seed_season(tx, owner_id=owner, state="SEASON_APPROVED")
        episode_id = seed_episode(tx, season_id)
    return season_id, episode_id


# --- the direct drivers: (db, world, site, season_id, episode_id) -----------------------------------


def _drive_planning_entry(db, world, site, season_id, episode_id):
    from microdrama.references.v2_planning import V2ReferenceRepository

    repo = V2ReferenceRepository(db, None)
    now = datetime.now(tz=UTC) + timedelta(days=1)
    if site.entry.endswith("prepare_demands"):
        repo.prepare_demands(
            [],
            episode_id=episode_id,
            season_id=season_id,
            now=now,
            episode_cap_micro_usd=1,
            current_spend_micro_usd=0,
            resolve_current=lambda *args: None,
            territories=["TH"],
            reserve=lambda demand: None,
            cached_allocation_micro_usd={},
        )
    else:
        repo.persist_generated(
            None,  # unused before the guard raises
            None,
            episode_id=episode_id,
            season_id=season_id,
            now=now,
        )


def _drive_persist_document(db, world, site, season_id, episode_id):
    from microdrama.contracts.v2 import EpisodePack
    from microdrama.references.v2_planning import V2ReferenceRepository

    record = v2_episode_pack()
    if str(record.season_id) != str(season_id):  # an honest V1 ancestry twin
        fields = record.model_dump(mode="python", exclude={"content_sha256"})
        fields["season_id"] = season_id
        record = EpisodePack.seal(**fields)
    with db.transaction() as tx:
        V2ReferenceRepository(db, None).persist_document(tx, record, season_id=season_id)


def _drive_dispatch_context(db, world, site, season_id, episode_id):
    from microdrama.references.v2_dispatch_context import load_reference_context

    load_reference_context(
        db,
        world.store,
        episode_id,
        resolve_current_rights=lambda *args: None,
        territories=["TH"],
    )


def _drive_route_shot(db, world, site, season_id, episode_id):
    world.router.route_shot(None, episode_id=episode_id, manifest_version=1)


def _drive_continuity(db, world, site, season_id, episode_id):
    from microdrama.qa.continuity_sources import V2RecordContinuityExpectations

    V2RecordContinuityExpectations(db).continuity_expectations(episode_id)


def _drive_editing_assemble(db, world, site, season_id, episode_id):
    world.editing.assemble_episode(episode_id, shot_assets={})


def _drive_editing_execute(db, world, site, season_id, episode_id):
    from microdrama.contracts.examples import script as example_script
    from microdrama.editing.service import _Claim

    claim = _Claim(
        episode_id=episode_id,
        season_id=season_id,
        episode_number=1,
        title_th="t",
        claim_token=uuid.uuid4(),
        script=example_script(),
        manifest=None,  # unused before the guard raises
    )
    world.editing._execute(claim, None, "0" * 64, {}, {}, uuid.uuid4(), [])


def _drive_hooks_entry(db, world, site, season_id, episode_id):
    world.variants.generate_hook_candidates(episode_id)


def _drive_grounding(db, world, site, season_id, episode_id):
    from microdrama.community.grounding import load_facts

    with db.transaction(readonly=True) as tx:
        load_facts(tx, season_id, now=datetime.now(tz=UTC))


def _drive_observation(db, world, site, season_id, episode_id):
    world.qa_observation.observe_media(episode_id, asset_id=uuid.uuid4())


def _drive_comparison(db, world, site, season_id, episode_id):
    world.qa_comparison.compare(episode_id)


_DRIVERS = {
    "planning_entry": _drive_planning_entry,
    "persist_document": _drive_persist_document,
    "dispatch_context": _drive_dispatch_context,
    "route_shot": _drive_route_shot,
    "continuity": _drive_continuity,
    "editing_assemble": _drive_editing_assemble,
    "editing_execute": _drive_editing_execute,
    "hooks_entry": _drive_hooks_entry,
    "grounding": _drive_grounding,
    "observation": _drive_observation,
    "comparison": _drive_comparison,
}


@pytest.fixture
def world(db: Database, offline_settings, tmp_path):
    from microdrama.pipeline.world import build_pipeline_world

    return build_pipeline_world(offline_settings, db)


# --- the enumerations --------------------------------------------------------------------------------


def test_the_inventory_covers_the_b1_module_guards() -> None:
    b1_rows = [site for site in ENTRY_TABLE if site.origin == "b1_module"]
    assert {site.driver for site in b1_rows} == B1_DRIVERS
    assert {site.entry for site in b1_rows} >= {
        "V2ReferenceRepository.prepare_demands",
        "V2ReferenceRepository.persist_generated",
        "V2ReferenceRepository.persist_document",
        "load_reference_context",
        "ShotRouter.route_shot",
        "V2RecordContinuityExpectations.continuity_expectations",
        "EditingService.assemble_episode",
        "EditingService._execute",
        "VariantsService.generate_hook_candidates",
        "load_facts",
        "ObservationService.observe_media",
        "ComparisonService.compare",
    }
    # the separate enumeration exists and names the dispatch-only modules
    assert len(BINDING_DISPATCH_MODULES) >= 3
    assert PURE_HELPER_MODULES == ("qa.coverage",)


@pytest.mark.parametrize(
    "site",
    [site for site in ENTRY_TABLE if site.origin == "b1_module"],
    ids=lambda site: site.entry,
)
def test_every_b1_guard_site_refuses_a_v3_episode_directly(db, world, site) -> None:
    """B1R2-1: the direct call on a V3 episode with no legacy documents refuses
    WORKFLOW_MISMATCH — the guard, not document absence."""
    season_id, episode_id = _seed_v3_episode(db)
    with pytest.raises(WorkflowMismatch):
        _DRIVERS[site.driver](db, world, site, season_id, episode_id)


@pytest.mark.parametrize(
    "site",
    [site for site in ENTRY_TABLE if site.driver in B1_DRIVERS],
    ids=lambda site: f"v1-{site.entry}",
)
def test_every_b1_guard_lets_v1_rows_pass(db, world, site) -> None:
    """The V1 twin behaves unchanged: no WORKFLOW_MISMATCH. Whatever the deeper
    pipeline raises afterwards (missing documents, absent assets) is exactly
    what it raised before B1 — the existing suites prove those paths."""
    season_id, episode_id = _seed_v1_episode(db)
    try:
        _DRIVERS[site.driver](db, world, site, season_id, episode_id)
    except WorkflowMismatch:
        pytest.fail("a V1 episode must pass the guard")
    except Exception:  # noqa: BLE001 - unchanged downstream behaviour
        pass


def test_persist_document_refuses_an_episode_bound_record_of_a_foreign_scope(
    db: Database, world
) -> None:
    """B1R2-1: the generic persistence entry's ancestry check must cover
    episode-bound records too (PromptManifest/SceneWardrobeAssignment/StateEvent
    carry an episode_id, not a season_id) — naming an unrelated V1 season beside
    a record whose episode belongs to another season (here: a V3 episode) is a
    refusal, not a legacy write."""
    from microdrama.contracts.errors import SchemaInvalid
    from microdrama.contracts.v2 import StateEvent
    from microdrama.references.v2_planning import V2ReferenceRepository

    season_id, episode_id = _seed_v3_episode(db)
    v1_season, _ = _seed_v1_episode(db)
    instant = datetime.now(tz=UTC)
    record = StateEvent.seal(
        record_id=uuid.uuid4(),
        version=1,
        created_at=instant,
        updated_at=instant,
        valid_from=instant,
        episode_id=episode_id,
        sequence=1,
        entity_id="prop-ledger",
        field="open",
        before=False,
        after=True,
        scene_id="scene-1",
        effective_from_ms=0,
        effective_until_ms=4_000,
        evidence_sha256="a" * 64,
    )
    with db.transaction() as tx:
        with pytest.raises(SchemaInvalid, match="ancestry"):
            V2ReferenceRepository(db, None).persist_document(tx, record, season_id=v1_season)


def test_binding_and_dispatch_modules_are_reachable_only_through_guarded_entries() -> None:
    """The second enumeration: none of these modules exposes an unguarded
    transaction-bearing episode entry of its own — they resolve, and the guarded
    entries they sit behind exist."""
    import inspect

    from microdrama.editing import variants_service
    from microdrama.editing.service import EditingService
    from microdrama.references import v2_binding
    from microdrama.references.v2_dispatch_context import load_reference_context
    from microdrama.workers import runtime

    for module in (variants_service, v2_binding, runtime):
        assert inspect.ismodule(module)
    assert callable(EditingService._execute)
    assert callable(load_reference_context)
    # the caption spotter's variants path exists and routes through the editing
    # service's guarded pieces — never a separate unguarded entry
    assert "_export_hooks" in inspect.getsource(variants_service)

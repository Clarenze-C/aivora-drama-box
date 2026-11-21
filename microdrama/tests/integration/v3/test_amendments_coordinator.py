"""A4 §3: the amendment coordinator — registry, closure (OQ-1), cost estimate,
``impact_sha256`` and plan (A-T12b's coordinator-side obligations).

The test composition injects the two phase-A adapters with seeded loaders (the
production composition registers none — the NOT_AVAILABLE proof lives here too).
"""

from __future__ import annotations

import uuid
from types import SimpleNamespace
from typing import Any

import pytest

from microdrama.contracts.errors import (
    InvalidTransition,
    NotAvailable,
    NotFound,
    Unauthorized,
)
from microdrama.contracts.v3 import AmendmentImpact, V3AmendmentPlanRequest
from microdrama.core.v3_amendments import (
    DependencyProviderRegistry,
    ReferencesDependencyProvider,
    ShotsDependencyProvider,
    V3AmendmentService,
    impact_hash_of,
)
from microdrama.core.workflow import WorkflowMismatch
from microdrama.persistence import Database
from microdrama.persistence.db import insert_row, jsonb
from microdrama.pipeline.world import T0
from microdrama.testing.fakes import FakeClock, SequentialIds
from microdrama.testing.seed import seed_human_session

pytestmark = pytest.mark.db

_OWNER_SEQ = iter(range(45_000))


@pytest.fixture
def world(db: Database, offline_settings, tmp_path):
    from microdrama.pipeline.world import build_pipeline_world

    return build_pipeline_world(offline_settings, db)


def _seed_v3_season(db: Database, world, *, episodes: int = 2) -> dict[str, Any]:
    """A V3 season at PLANNED with N episodes + a decided STORY_LOCK APPROVE whose
    r+1/fence arithmetic holds (decision at r=0/fence=0; track at 1/1), plus an
    EPISODE_FINAL APPROVE for episode 1 (track at revision 1/fence 0 — Gate 2 is not
    a lock gate)."""
    n = next(_OWNER_SEQ)
    principal = world.human_owner(f"a4-coord-{n}", "pw-a4-coord-1")
    with db.transaction(readonly=True) as tx:
        owner = tx.fetchone(
            "SELECT owner_id FROM human_sessions WHERE id = %s", (principal.session_id,)
        )["owner_id"]
    season_id = uuid.uuid4()
    episode_ids = [uuid.uuid4() for _ in range(episodes)]
    with db.transaction() as tx:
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
        for number, episode_id in enumerate(episode_ids, start=1):
            insert_row(
                tx,
                "episodes",
                {
                    "id": episode_id,
                    "season_id": season_id,
                    "episode_number": number,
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
                    "content_revision": 0,
                    "revision": 1,
                },
            )
    # a decided STORY_LOCK APPROVE for the season (satisfies v3_require_gate_approval)
    approval_season = _decide(
        db,
        season_id=season_id,
        owner=owner,
        gate="STORY_LOCK",
        entity=("season", season_id),
        decision_revision=0,
        content_revision=0,
        session=_live_session(db, owner),
    )
    # an EPISODE_FINAL APPROVE for episode 1 (its track stays at fence 0: Gate 2 is
    # not a lock gate) — the 0008/0009/0021 guards judge the insert, so a real
    # package + aligned caption + manifest ride along
    with db.transaction() as tx:
        caption_id = uuid.uuid4()
        insert_row(
            tx,
            "caption_tracks",
            {
                "id": caption_id,
                "episode_id": episode_ids[0],
                "locale": "th-TH",
                "version": 1,
                "timing_source": "ACTUAL_AUDIO_ALIGNMENT",
                "body": jsonb({"track_id": str(caption_id), "cues": []}),
                "body_hash": "8" * 64,
                "state": "CURRENT",
            },
        )
        package_id, package_hash = uuid.uuid4(), "1" * 64
        insert_row(
            tx,
            "release_packages",
            {
                "id": package_id,
                "episode_id": episode_ids[0],
                "version": 1,
                "package_hash": package_hash,
                "media_hashes": jsonb(["5" * 64]),
                "management_policy_hash": "2" * 64,
                "release_scope_hash": "3" * 64,
                "status": "READY",
                "body": jsonb({"caption_track_ids": [str(caption_id)]}),
            },
        )
    approval_ep1 = _decide(
        db,
        season_id=season_id,
        owner=owner,
        gate="EPISODE_FINAL",
        entity=("episode", episode_ids[0]),
        decision_revision=0,
        content_revision=0,
        session=_live_session(db, owner),
        episode_id=episode_ids[0],
        package_hash=package_hash,
        media_hashes=["5" * 64],
    )
    return {
        "season_id": season_id,
        "episode_ids": episode_ids,
        "owner_id": owner,
        "principal": principal,
        "approval_season": approval_season,
        "approval_ep1": approval_ep1,
    }


def _live_session(db: Database, owner: uuid.UUID) -> uuid.UUID:
    with db.transaction() as tx:
        return seed_human_session(tx, owner)


def _decide(
    db: Database,
    *,
    season_id: uuid.UUID,
    owner: uuid.UUID,
    gate: str,
    entity: tuple[str, uuid.UUID],
    decision_revision: int,
    content_revision: int,
    session: uuid.UUID,
    episode_id: uuid.UUID | None = None,
    action: str = "APPROVE",
    package_hash: str = "b" * 64,
    media_hashes: list[str] | None = None,
) -> uuid.UUID:
    with db.transaction() as tx:
        activation_id, approval_id = uuid.uuid4(), uuid.uuid4()
        insert_row(
            tx,
            "gate_activations",
            {
                "id": activation_id,
                "gate_type": gate,
                "season_id": season_id,
                "episode_id": episode_id,
                "binding_sha256": "b" * 64,
                "content_revision": content_revision,
                "decision_revision": decision_revision,
            },
        )
        insert_row(
            tx,
            "approval_events",
            {
                "id": approval_id,
                "gate_type": gate,
                "action": action,
                "entity_type": entity[0],
                "entity_id": entity[1],
                "expected_revision": decision_revision,
                "package_hash": package_hash,
                "media_hashes": jsonb(media_hashes or []),
                "management_policy_hash": "2" * 64 if media_hashes else None,
                "release_scope_hash": "3" * 64 if media_hashes else None,
                "actor_owner_id": owner,
                "actor_session_id": session,
                "idempotency_key": f"a4c-{approval_id.hex}",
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


def _references_provider(scope: dict, graph: dict, attribution: dict):
    return ReferencesDependencyProvider(lambda tx, season_id: (graph, attribution))


def _shots_provider(source_hashes_of: dict, shots_by_hash: dict):
    """A shots loader: each episode's "manifest" lists shots carrying source hashes."""

    def loader(tx, episode_id):
        manifest = SimpleNamespace(
            shots=[
                SimpleNamespace(shot_id=shot_id, source_hashes=set(hashes))
                for shot_id, hashes in shots_by_hash.get(episode_id, {}).items()
            ]
        )
        return manifest, source_hashes_of

    return ShotsDependencyProvider(loader)


def _service(world, providers, *, unit_prices=None) -> V3AmendmentService:
    return V3AmendmentService(
        world.db,
        clock=FakeClock(T0),
        ids=SequentialIds("a4"),
        idempotency=world.idempotency,
        tracks=world.v3_tracks,
        jobs=world.jobs,
        registry=DependencyProviderRegistry(list(providers)),
        unit_prices=unit_prices,
    )


def _plan_request(season_id, roots, **kwargs) -> V3AmendmentPlanRequest:
    payload = {
        "season_id": str(season_id),
        "changed_roots": [{"kind": "character", "id": str(r)} for r in roots],
        "reason": "coordination test",
    }
    payload.update(
        {
            k: str(v)
            for k, v in kwargs.items()
            if k in ("episode_id", "extension_id", "rewind_to", "trigger_ref")
        }
    )
    return V3AmendmentPlanRequest.model_validate(payload)


def test_plan_closure_marks_every_invalidated_episode_oq1(db, world) -> None:
    scope = _seed_v3_season(db, world)
    root = uuid.uuid5(uuid.NAMESPACE_DNS, "root-x")
    # root invalidates dep-d1 (episode 1), dep-d2 (episode 2) and dep-s1 (season)
    graph = {"dep-d1": [str(root)], "dep-d2": [str(root)], "dep-s1": ["dep-d1"]}
    attribution = {
        "dep-d1": scope["episode_ids"][0],
        "dep-d2": scope["episode_ids"][1],
        "dep-s1": None,
    }
    service = _service(world, [_references_provider(scope, graph, attribution)])
    impact = service.plan(
        scope["principal"], scope["season_id"], _plan_request(scope["season_id"], [root])
    )
    assert isinstance(impact, AmendmentImpact)
    affected = {(s.kind, str(s.id)) for s in impact.closure.affected_scopes}
    assert ("season", str(scope["season_id"])) in affected  # season-level unit
    assert ("episode", str(scope["episode_ids"][0])) in affected  # OQ-1
    assert ("episode", str(scope["episode_ids"][1])) in affected  # OQ-1
    invalidated = {u.unit_id for u in impact.closure.invalidated}
    assert invalidated == {"dep-d1", "dep-d2", "dep-s1"}
    # the currently-effective approvals of the marked scopes are in the supersede set
    assert {str(a) for a in impact.closure.superseded_approvals} == {
        str(scope["approval_season"]),
        str(scope["approval_ep1"]),
    }
    # the cost estimate is deterministic from the closure (3 reference units)
    assert impact.cost_estimate.units == {"references": 3}
    assert impact.cost_estimate.estimated_micro_usd == 3 * 10_000
    assert len(impact.impact_sha256) == 64
    assert impact.scope_revision == 1 and impact.scope_content_revision == 1
    assert impact.prior_amendments == 0


def test_plan_wraps_invalidated_shot_ids_per_episode(db, world) -> None:
    scope = _seed_v3_season(db, world, episodes=2)
    root = uuid.uuid5(uuid.NAMESPACE_DNS, "shot-root")
    shots_by_hash = {
        scope["episode_ids"][0]: {"shot-1": ["h1"], "shot-2": ["h2"]},
        scope["episode_ids"][1]: {"shot-3": ["h1"]},
    }
    service = _service(
        world,
        [_shots_provider({str(root): "h1"}, shots_by_hash)],
    )
    # an EPISODE-scoped amendment: only episodes are marked (a season-scope
    # amendment always marks its own season, §3.2)
    impact = service.plan(
        scope["principal"],
        scope["season_id"],
        _plan_request(scope["season_id"], [root], episode_id=scope["episode_ids"][0]),
    )
    units = {(u.unit_id, str(u.episode_id)) for u in impact.closure.invalidated}
    assert units == {
        ("shot-1", str(scope["episode_ids"][0])),
        ("shot-3", str(scope["episode_ids"][1])),
    }
    assert impact.cost_estimate.units == {"shots": 2}
    kinds = {s.kind for s in impact.closure.affected_scopes}
    assert kinds == {"episode"}


def test_plan_hash_is_deterministic_and_excludes_reason(db, world) -> None:
    scope = _seed_v3_season(db, world, episodes=1)
    root = uuid.uuid5(uuid.NAMESPACE_DNS, "root-x")
    graph = {"dep-d1": [str(root)]}
    attribution = {"dep-d1": scope["episode_ids"][0]}
    service = _service(world, [_references_provider(scope, graph, attribution)])
    first = service.plan(
        scope["principal"], scope["season_id"], _plan_request(scope["season_id"], [root])
    )
    again = service.plan(
        scope["principal"], scope["season_id"], _plan_request(scope["season_id"], [root])
    )
    assert first.impact_sha256 == again.impact_sha256 == impact_hash_of(first)
    # a different trigger reference is a different impact
    other = V3AmendmentPlanRequest.model_validate(
        {
            "season_id": str(scope["season_id"]),
            "changed_roots": [{"kind": "character", "id": str(root)}],
            "reason": "coordination test",
            "trigger_kind": "GATE_REVISION",
            "trigger_ref": str(scope["approval_season"]),
        }
    )
    revised = service.plan(scope["principal"], scope["season_id"], other)
    assert revised.impact_sha256 != first.impact_sha256


def test_plan_requires_providers_ownership_and_v3(db, world) -> None:
    scope = _seed_v3_season(db, world, episodes=1)
    # the composed production service has no providers: NOT_AVAILABLE before any write
    from microdrama.core.v3_amendments import build_v3_amendment_service

    bare = build_v3_amendment_service(
        world.db,
        clock=FakeClock(T0),
        ids=SequentialIds("a4"),
        idempotency=world.idempotency,
        tracks=world.v3_tracks,
        jobs=world.jobs,
    )
    with pytest.raises(NotAvailable):
        bare.plan(
            scope["principal"],
            scope["season_id"],
            _plan_request(scope["season_id"], [uuid.uuid4()]),
        )
    # a foreign owner is NotFound before workflow detail
    stranger = world.human_owner("a4-stranger", "pw-a4-coord-1")
    service = _service(world, [_references_provider(scope, {}, {})])
    with pytest.raises(NotFound):
        service.plan(
            stranger, scope["season_id"], _plan_request(scope["season_id"], [uuid.uuid4()])
        )
    # a service credential is refused
    from microdrama.contracts.principals import Principal, PrincipalKind

    with pytest.raises(Unauthorized):
        service.plan(
            Principal(principal_id="svc:a4-test", kind=PrincipalKind.SERVICE_WORKER),
            scope["season_id"],
            _plan_request(scope["season_id"], [uuid.uuid4()]),
        )
    # a v1 season owned by the same owner: access passes, workflow refuses
    with db.transaction() as tx:
        from microdrama.testing.seed import seed_season

        v1_season = seed_season(tx, owner_id=scope["owner_id"])
    with pytest.raises(WorkflowMismatch):
        service.plan(scope["principal"], v1_season, _plan_request(v1_season, [uuid.uuid4()]))


def test_plan_rewind_validation_mirrors_a3_rules(db, world) -> None:
    scope = _seed_v3_season(db, world, episodes=1)
    service = _service(world, [_references_provider(scope, {}, {})])
    # PLANNED's backward edge is BIBLE
    ok = service.plan(
        scope["principal"],
        scope["season_id"],
        _plan_request(scope["season_id"], [uuid.uuid4()], rewind_to="BIBLE"),
    )
    assert ok.rewind_to == "BIBLE"
    # a target outside the §6.1 set: NOT_AVAILABLE before any hash
    with pytest.raises(NotAvailable):
        service.plan(
            scope["principal"],
            scope["season_id"],
            _plan_request(scope["season_id"], [uuid.uuid4()], rewind_to="CAST_LOCKED"),
        )
    # a legal target that is not this state's backward edge: InvalidTransition
    with pytest.raises(InvalidTransition):
        service.plan(
            scope["principal"],
            scope["season_id"],
            _plan_request(scope["season_id"], [uuid.uuid4()], rewind_to="IDEA"),
        )
    # published media is immutable: a PUBLISHED_VERIFIED episode in the closure
    # refuses the whole amendment
    with db.transaction() as tx:
        tx.execute(
            "UPDATE episode_tracks SET release_state = 'PUBLISHED_VERIFIED' WHERE episode_id = %s",
            (scope["episode_ids"][0],),
        )
    with pytest.raises(NotAvailable):
        service.plan(
            scope["principal"],
            scope["season_id"],
            _plan_request(
                scope["season_id"],
                [uuid.uuid4()],
                episode_id=scope["episode_ids"][0],
            ),
        )


def test_plan_extension_rewind_refuses_a_season_release_target(db, world) -> None:
    """C3/#466: an extension rewinds the season PLANNING chain only
    (REWIND_EXTENSION_KEY): a season-only release target such as NOT_SCHEDULED
    is the module's typed refusal — never a KeyError from reading the extension
    row's nonexistent release_state column."""
    scope = _seed_v3_season(db, world, episodes=2)
    extension_id = uuid.uuid4()
    with db.transaction() as tx:
        insert_row(
            tx,
            "season_extensions",
            {
                "id": extension_id,
                "season_id": scope["season_id"],
                "planning_state": "PLANNED",
                "episode_start": 1,
                "episode_end": 2,
                "content_revision": 0,
                "revision": 0,
            },
        )
    service = _service(world, [_references_provider(scope, {}, {})])
    # the season release chain's values are not the extension's to rewind
    with pytest.raises(NotAvailable, match="not a legal backward edge"):
        service.plan(
            scope["principal"],
            scope["season_id"],
            _plan_request(
                scope["season_id"],
                [uuid.uuid4()],
                extension_id=extension_id,
                rewind_to="NOT_SCHEDULED",
            ),
        )
    # the extension's own planning chain still rewinds: PLANNED -> BIBLE
    ok = service.plan(
        scope["principal"],
        scope["season_id"],
        _plan_request(
            scope["season_id"], [uuid.uuid4()], extension_id=extension_id, rewind_to="BIBLE"
        ),
    )
    assert ok.rewind_to == "BIBLE"


def test_prior_amendments_moves_the_hash(db, world) -> None:
    """OQ-A3: a second identical Confirm is stale by construction — the impact
    counts prior amendments of the same scope."""
    scope = _seed_v3_season(db, world, episodes=1)
    root = uuid.uuid5(uuid.NAMESPACE_DNS, "root-x")
    graph = {"dep-d1": [str(root)]}
    attribution = {"dep-d1": scope["episode_ids"][0]}
    service = _service(world, [_references_provider(scope, graph, attribution)])
    before = service.plan(
        scope["principal"], scope["season_id"], _plan_request(scope["season_id"], [root])
    )
    assert before.prior_amendments == 0
    with db.transaction() as tx:
        insert_row(
            tx,
            "amendments",
            {
                "id": uuid.uuid4(),
                "season_id": scope["season_id"],
                "trigger_kind": "OPERATOR",
                "reason": "prior",
                "changed_roots": jsonb([{"kind": "character", "id": str(root)}]),
                "closure": jsonb(
                    {"invalidated": [], "affected_scopes": [], "superseded_approvals": []}
                ),
                "cost_estimate": jsonb({"units": {}, "estimated_micro_usd": 0}),
                "impact_sha256": "e" * 64,
                "scope_revision": 1,
                "scope_content_revision": 1,
                "confirmed_by_owner_id": scope["owner_id"],
                "confirmed_session_id": _live_session(db, scope["owner_id"]),
            },
        )
    after = service.plan(
        scope["principal"], scope["season_id"], _plan_request(scope["season_id"], [root])
    )
    assert after.prior_amendments == 1
    assert after.impact_sha256 != before.impact_sha256

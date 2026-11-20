"""A4 §4–§5: Confirm — revalidation inside the apply transaction, the §7.3 apply
order (bump → supersessions → fence → event), rollback on failure.

The races, published-immutability matrix and the full A-T12b sweep live in
`test_amendments_at12b.py` (P5); this file proves the apply transaction itself.
"""

from __future__ import annotations

import uuid
from typing import Any

import pytest

from microdrama.contracts.errors import StaleRevision
from microdrama.contracts.v3 import V3AmendmentConfirmCommand, V3AmendmentPlanRequest
from microdrama.core.v3_amendments import (
    DependencyProviderRegistry,
    ReferencesDependencyProvider,
    V3AmendmentService,
    effective_approval,
)
from microdrama.persistence import Database
from microdrama.persistence.db import insert_row, jsonb
from microdrama.pipeline.world import T0
from microdrama.testing.fakes import FakeClock, SequentialIds

pytestmark = pytest.mark.db

_OWNER_SEQ = iter(range(48_000))


@pytest.fixture
def world(db: Database, offline_settings, tmp_path):
    from microdrama.pipeline.world import build_pipeline_world

    return build_pipeline_world(offline_settings, db)


def _seed(db: Database, world, *, episodes: int = 2) -> dict[str, Any]:
    """A V3 season at PLANNED (revision 1 / fence 1) with a decided STORY_LOCK
    APPROVE, and per-episode EPISODE_FINAL APPROVEs (episode tracks at revision 1,
    fence 0 — Gate 2 is not a lock gate)."""
    n = next(_OWNER_SEQ)
    principal = world.human_owner(f"a4-apply-{n}", "pw-a4-apply-1")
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
    approvals: dict[str, uuid.UUID] = {}
    approvals["season"] = _decide(
        db, owner=owner, gate="STORY_LOCK", entity=("season", season_id), season_id=season_id
    )
    for episode_id in episode_ids:
        caption_id = uuid.uuid4()
        with db.transaction() as tx:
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
            package_hash = uuid.uuid4().hex + "0" * 32  # unique per package (globally keyed)
            package_hash = package_hash[:64]
            insert_row(
                tx,
                "release_packages",
                {
                    "id": uuid.uuid4(),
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
        approvals[str(episode_id)] = _decide(
            db,
            owner=owner,
            gate="EPISODE_FINAL",
            entity=("episode", episode_id),
            season_id=season_id,
            episode_id=episode_id,
            package_hash=package_hash,
            media_hashes=["5" * 64],
        )
    return {
        "season_id": season_id,
        "episode_ids": episode_ids,
        "owner_id": owner,
        "principal": principal,
        "approvals": approvals,
    }


def _decide(
    db: Database,
    *,
    owner: uuid.UUID,
    gate: str,
    entity: tuple[str, uuid.UUID],
    season_id: uuid.UUID,
    episode_id: uuid.UUID | None = None,
    extension_id: uuid.UUID | None = None,
    action: str = "APPROVE",
    package_hash: str = "b" * 64,
    media_hashes: list[str] | None = None,
) -> uuid.UUID:
    resolved = {"season_id": season_id}
    with db.transaction() as tx:
        session = tx.fetchone(
            "INSERT INTO human_sessions (id, owner_id, token_hash, csrf_token_hash, expires_at) "
            "VALUES (%s, %s, %s, %s, now() + interval '1 hour') RETURNING id",
            (uuid.uuid4(), owner, f"a4t{uuid.uuid4().hex}", f"a4c{uuid.uuid4().hex}"),
        )["id"]
        activation_id, approval_id = uuid.uuid4(), uuid.uuid4()
        insert_row(
            tx,
            "gate_activations",
            {
                "id": activation_id,
                "gate_type": gate,
                "season_id": resolved["season_id"],
                "episode_id": episode_id,
                "extension_id": extension_id,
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
                "gate_type": gate,
                "action": action,
                "entity_type": entity[0],
                "entity_id": entity[1],
                "expected_revision": 0,
                "package_hash": package_hash,
                "media_hashes": jsonb(media_hashes or []),
                "management_policy_hash": "2" * 64 if media_hashes else None,
                "release_scope_hash": "3" * 64 if media_hashes else None,
                "actor_owner_id": owner,
                "actor_session_id": session,
                "idempotency_key": f"a4a-{approval_id.hex}",
                "command_hash": "c" * 64,
                "feedback": jsonb([]),
                "activation_id": activation_id,
                "extension_id": extension_id,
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


def _service(world, graph: dict, attribution: dict) -> V3AmendmentService:
    return V3AmendmentService(
        world.db,
        clock=FakeClock(T0),
        ids=SequentialIds("a4"),
        idempotency=world.idempotency,
        tracks=world.v3_tracks,
        jobs=world.jobs,
        registry=DependencyProviderRegistry(
            [ReferencesDependencyProvider(lambda tx, season_id: (graph, attribution))]
        ),
    )


def _root() -> uuid.UUID:
    return uuid.uuid5(uuid.NAMESPACE_DNS, "a4-root")


def _confirm_command(
    scope: dict, impact, *, key: str = "a4-confirm-key-1", **extra: Any
) -> V3AmendmentConfirmCommand:
    """The Confirm command repeats the plan's content plus what the operator saw
    (rewind_to included — the confirm command is the plan, completed)."""
    payload: dict[str, Any] = {
        "season_id": str(scope["season_id"]),
        "changed_roots": [{"kind": "character", "id": str(_root())}],
        "reason": "apply test",
        "expected_revision": impact.scope_revision,
        "impact_sha256": impact.impact_sha256,
        "idempotency_key": key,
    }
    for field in ("rewind_to", "episode_id", "extension_id", "trigger_kind", "trigger_ref"):
        if getattr(impact, field) is not None:
            payload[field] = getattr(impact, field)
    payload.update(extra)
    return V3AmendmentConfirmCommand.model_validate(payload)


def _queued_job(
    db: Database,
    scope: dict,
    episode_id: uuid.UUID | None,
    key: str,
    *,
    extension_id: uuid.UUID | None = None,
    job_id: uuid.UUID | None = None,
) -> uuid.UUID:
    job_id = job_id or uuid.uuid4()
    with db.transaction() as tx:
        insert_row(
            tx,
            "jobs",
            {
                "id": job_id,
                "job_type": "v3.test.render",
                "job_version": 1,
                "queue": "production",
                "semantic_key": f"a4:{key}:{uuid.uuid4().hex[:8]}",
                "input_hash": "e" * 64,
                "input": jsonb(
                    {
                        "season_id": str(scope["season_id"]),
                        "expected_content_revision": 0,
                    }
                ),
                "status": "QUEUED",
                "season_id": scope["season_id"],
                "episode_id": episode_id,
                "extension_id": extension_id,
                "track": "production",
                "logical_work_id": f"a4-{key}",
            },
        )
    return job_id


def _queued_post(
    db: Database, scope: dict, episode_id: uuid.UUID, *, state: str, submitted: bool
) -> uuid.UUID:
    post_id = uuid.uuid4()
    with db.transaction() as tx:
        package = tx.fetchone(
            "SELECT id, package_hash FROM release_packages WHERE episode_id = %s",
            (episode_id,),
        )
        asset_id = uuid.uuid4()
        asset_key = f"a4/{uuid.uuid4().hex}"
        insert_row(
            tx,
            "assets",
            {
                "id": asset_id,
                "asset_kind": "IMAGE",
                "object_key": asset_key,
                "sha256": "f" * 64,
                "size_bytes": 1,
                "media_type": "image/png",
                "state": "ACCEPTED",
                "provenance": "FAKE_SYNTHETIC",
                "season_id": scope["season_id"],
                "descriptor": jsonb(
                    {
                        "asset_id": str(asset_id),
                        "object_key": asset_key,
                        "sha256": "f" * 64,
                    }
                ),
            },
        )
        insert_row(
            tx,
            "platform_posts",
            {
                "id": post_id,
                "series_id": uuid.uuid4(),
                "episode_id": episode_id,
                "part": 0,
                "locale": "th-TH",
                "platform": "TIKTOK",
                "account_ref": "acc",
                "release_slot": "full",
                "dedupe_key": (uuid.uuid4().hex * 2)[:64],
                "slot_kind": "FULL_EPISODE",
                "required": True,
                "release_package_id": package["id"],
                "approval_event_id": scope["approvals"][str(episode_id)],
                "asset_id": asset_id,
                "asset_sha256": "f" * 64,
                "state": state,
                "iana_zone": "Asia/Bangkok",
                "local_time": "18:00",
                "scheduled_utc": "2026-11-20T11:00:00Z",
                "client_token": f"a4-{uuid.uuid4().hex}",
                "submitted_at": "2026-11-19T10:00:00Z" if submitted else None,
            },
        )
    return post_id


def test_confirm_applies_the_amendment(db, world) -> None:
    scope = _seed(db, world)
    root = _root()
    graph = {"dep-d1": [str(root)]}
    attribution = {"dep-d1": scope["episode_ids"][0]}
    service = _service(world, graph, attribution)
    impact = service.plan(
        scope["principal"],
        scope["season_id"],
        V3AmendmentPlanRequest.model_validate(
            {
                "season_id": str(scope["season_id"]),
                "changed_roots": [{"kind": "character", "id": str(root)}],
                "reason": "apply test",
            }
        ),
    )
    job = _queued_job(db, scope, scope["episode_ids"][0], "ep1")
    result = service.confirm(
        scope["principal"], scope["season_id"], _confirm_command(scope, impact)
    )
    body = result.body
    amendment_id = uuid.UUID(body["amendment_id"])
    with db.transaction(readonly=True) as tx:
        row = tx.fetchone("SELECT * FROM amendments WHERE id = %s", (amendment_id,))
        assert row["impact_sha256"] == impact.impact_sha256
        assert row["trigger_kind"] == "OPERATOR"
        assert {
            str(r["approval_event_id"])
            for r in tx.fetchall(
                "SELECT approval_event_id FROM approval_supersessions WHERE amendment_id = %s",
                (amendment_id,),
            )
        } == {
            str(scope["approvals"]["season"]),
            str(scope["approvals"][str(scope["episode_ids"][0])]),
        }
        season = tx.fetchone(
            "SELECT * FROM season_tracks WHERE season_id = %s", (scope["season_id"],)
        )
        ep1 = tx.fetchone(
            "SELECT * FROM episode_tracks WHERE episode_id = %s", (scope["episode_ids"][0],)
        )
        ep2 = tx.fetchone(
            "SELECT * FROM episode_tracks WHERE episode_id = %s", (scope["episode_ids"][1],)
        )
        assert season["content_revision"] == 2 and season["revision"] == 2
        assert ep1["content_revision"] == 1 and ep1["revision"] == 2  # OQ-1 bump
        assert ep2["content_revision"] == 0  # untouched: no invalidated work
        assert tx.fetchval("SELECT status FROM jobs WHERE id = %s", (job,)) == "CANCELLED"
        event = tx.fetchone(
            "SELECT * FROM domain_events WHERE event_type = 'amendment.applied' "
            "AND aggregate_id = %s",
            (scope["season_id"],),
        )
        assert event["payload"]["amendment_id"] == str(amendment_id)
        assert str(job) in event["payload"]["cancelled_jobs"]
    assert body["superseded_approvals"] == sorted(
        (
            str(scope["approvals"]["season"]),
            str(scope["approvals"][str(scope["episode_ids"][0])]),
        )
    )
    # idempotent replay: the same key returns the stored response, nothing new
    replay = service.confirm(
        scope["principal"], scope["season_id"], _confirm_command(scope, impact)
    )
    assert replay.replayed is True
    with db.transaction(readonly=True) as tx:
        assert tx.fetchval("SELECT count(*) FROM amendments") == 1


def test_confirm_revalidation_refuses_stale_impact_and_revision(db, world) -> None:
    scope = _seed(db, world)
    root = _root()
    graph = {"dep-d1": [str(root)]}
    attribution = {"dep-d1": scope["episode_ids"][0]}
    service = _service(world, graph, attribution)
    plan_request = V3AmendmentPlanRequest.model_validate(
        {
            "season_id": str(scope["season_id"]),
            "changed_roots": [{"kind": "character", "id": str(root)}],
            "reason": "apply test",
        }
    )
    impact = service.plan(scope["principal"], scope["season_id"], plan_request)
    wrong_hash = _confirm_command(scope, impact)
    wrong_hash = wrong_hash.model_copy(update={"impact_sha256": "9" * 64})
    with pytest.raises(StaleRevision):
        service.confirm(scope["principal"], scope["season_id"], wrong_hash)
    wrong_revision = _confirm_command(scope, impact.model_copy(update={"scope_revision": 99}))
    with pytest.raises(StaleRevision):
        service.confirm(scope["principal"], scope["season_id"], wrong_revision)
    with db.transaction(readonly=True) as tx:
        assert tx.fetchval("SELECT count(*) FROM amendments") == 0
        assert tx.fetchval("SELECT count(*) FROM approval_supersessions") == 0
        assert tx.fetchval("SELECT count(*) FROM idempotency_records") == 0

    # a successful apply moves the scope: the SAME shown impact is now stale
    good = _confirm_command(scope, impact)
    service.confirm(scope["principal"], scope["season_id"], good)
    stale_again = _confirm_command(scope, impact, key="a4-confirm-key-2")
    with pytest.raises(StaleRevision):
        service.confirm(scope["principal"], scope["season_id"], stale_again)
    with db.transaction(readonly=True) as tx:
        assert tx.fetchval("SELECT count(*) FROM amendments") == 1


def test_confirm_invalidates_queued_publication_submissions(db, world) -> None:
    scope = _seed(db, world, episodes=1)
    episode_id = scope["episode_ids"][0]
    queued = _queued_post(db, scope, episode_id, state="RELEASE_APPROVED", submitted=False)
    scheduled = _queued_post(db, scope, episode_id, state="SCHEDULED", submitted=False)
    inflight = _queued_post(db, scope, episode_id, state="RETRY_WAIT", submitted=True)
    root = _root()
    service = _service(world, {"dep-d1": [str(root)]}, {"dep-d1": episode_id})
    impact = service.plan(
        scope["principal"],
        scope["season_id"],
        V3AmendmentPlanRequest.model_validate(
            {
                "season_id": str(scope["season_id"]),
                "changed_roots": [{"kind": "character", "id": str(root)}],
                "reason": "apply test",
            }
        ),
    )
    service.confirm(scope["principal"], scope["season_id"], _confirm_command(scope, impact))
    with db.transaction(readonly=True) as tx:
        states = {
            r["id"]: (r["state"], r["blocker"])
            for r in tx.fetchall(
                "SELECT id, state, blocker FROM platform_posts WHERE episode_id = %s",
                (episode_id,),
            )
        }
        assert states[queued][0] == "CANCELLED"
        assert states[scheduled][0] == "CANCELLED"
        assert states[queued][1].startswith("amendment ")
        assert states[inflight][0] == "RETRY_WAIT"  # in flight: never touched


def test_confirm_rolls_back_everything_on_failure(db, world, monkeypatch) -> None:
    scope = _seed(db, world)
    episode_id = scope["episode_ids"][0]
    job = _queued_job(db, scope, episode_id, "rb")
    root = _root()
    service = _service(world, {"dep-d1": [str(root)]}, {"dep-d1": episode_id})
    impact = service.plan(
        scope["principal"],
        scope["season_id"],
        V3AmendmentPlanRequest.model_validate(
            {
                "season_id": str(scope["season_id"]),
                "changed_roots": [{"kind": "character", "id": str(root)}],
                "reason": "apply test",
            }
        ),
    )

    # inject a failure AFTER step 2 (the supersessions are written): the fence sweep
    # raises, and everything — bumps, supersessions, the amendments row, the
    # idempotency record, the events — must roll back
    from microdrama.core import v3_amendments

    def boom(*args: Any, **kwargs: Any) -> None:
        raise RuntimeError("injected failure after the supersessions")

    monkeypatch.setattr(v3_amendments, "_cancel_closure_jobs", boom)
    with pytest.raises(RuntimeError, match="injected failure"):
        service.confirm(scope["principal"], scope["season_id"], _confirm_command(scope, impact))
    with db.transaction(readonly=True) as tx:
        assert tx.fetchval("SELECT count(*) FROM amendments") == 0
        assert tx.fetchval("SELECT count(*) FROM approval_supersessions") == 0
        assert tx.fetchval("SELECT count(*) FROM idempotency_records") == 0
        season = tx.fetchone(
            "SELECT * FROM season_tracks WHERE season_id = %s", (scope["season_id"],)
        )
        assert season["content_revision"] == 1 and season["revision"] == 1
        ep = tx.fetchone("SELECT * FROM episode_tracks WHERE episode_id = %s", (episode_id,))
        assert ep["content_revision"] == 0 and ep["revision"] == 1
        assert tx.fetchval("SELECT status FROM jobs WHERE id = %s", (job,)) == "QUEUED"
        assert (
            tx.fetchval("SELECT count(*) FROM domain_events WHERE event_type = 'amendment.applied'")
            == 0
        )
    # the operator retries cleanly after the failure
    monkeypatch.undo()
    result = service.confirm(
        scope["principal"], scope["season_id"], _confirm_command(scope, impact)
    )
    assert result.body["amendment_id"]


def test_confirm_with_rewind_uses_the_a3_primitive(db, world) -> None:
    scope = _seed(db, world)
    root = _root()
    service = _service(world, {"dep-d1": [str(root)]}, {"dep-d1": scope["episode_ids"][0]})
    impact = service.plan(
        scope["principal"],
        scope["season_id"],
        V3AmendmentPlanRequest.model_validate(
            {
                "season_id": str(scope["season_id"]),
                "changed_roots": [{"kind": "character", "id": str(root)}],
                "reason": "apply test",
                "rewind_to": "BIBLE",
            }
        ),
    )
    assert impact.rewind_to == "BIBLE"
    service.confirm(scope["principal"], scope["season_id"], _confirm_command(scope, impact))
    with db.transaction(readonly=True) as tx:
        season = tx.fetchone(
            "SELECT * FROM season_tracks WHERE season_id = %s", (scope["season_id"],)
        )
        # the state edge (PLANNED -> BIBLE), the display revision advanced once by the
        # rewind, and the closure's season mark bumped the fence once more
        assert season["planning_state"] == "BIBLE"
        assert season["content_revision"] == 2
        rewound = tx.fetchone(
            "SELECT * FROM domain_events WHERE event_type = 'track.rewound' AND aggregate_id = %s",
            (scope["season_id"],),
        )
        assert rewound is not None
        applied = tx.fetchone("SELECT * FROM domain_events WHERE event_type = 'amendment.applied'")
        assert applied is not None


# --- A4 fix round: the four BLOCKING findings ------------------------------------------------------


def _open_extension(db: Database, scope: dict) -> uuid.UUID:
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
    return extension_id


def _plan(service, scope: dict, *, episode_id=None, extension_id=None):
    payload: dict[str, Any] = {
        "season_id": str(scope["season_id"]),
        "changed_roots": [{"kind": "character", "id": str(_root())}],
        "reason": "apply test",
    }
    if episode_id is not None:
        payload["episode_id"] = str(episode_id)
    if extension_id is not None:
        payload["extension_id"] = str(extension_id)
    return service.plan(
        scope["principal"], scope["season_id"], V3AmendmentPlanRequest.model_validate(payload)
    )


def test_season_mark_fences_season_level_jobs_only_not_the_whole_season(db, world) -> None:
    """F1: the season mark's sweep is NOT cancel_season's cascade — the season
    scope fences its OWN level (episode_id/extension_id NULL) plus exactly the
    marked episodes; queued work of unmarked episodes and extensions survives."""
    scope = _seed(db, world, episodes=3)
    ep1, ep2, _ep3 = scope["episode_ids"]
    extension_id = _open_extension(db, scope)
    season_job = _queued_job(db, scope, None, "season-level")
    ep1_job = _queued_job(db, scope, ep1, "ep1-in-closure")
    ep2_job = _queued_job(db, scope, ep2, "ep2-outside")
    extension_job = _queued_job(db, scope, None, "ext-outside", extension_id=extension_id)
    root = _root()
    service = _service(world, {"dep-d1": [str(root)]}, {"dep-d1": ep1})
    impact = _plan(service, scope)
    result = service.confirm(
        scope["principal"], scope["season_id"], _confirm_command(scope, impact)
    )
    assert set(result.body["cancelled_jobs"]) == {str(season_job), str(ep1_job)}
    with db.transaction(readonly=True) as tx:
        statuses = {
            r["id"]: r["status"]
            for r in tx.fetchall(
                "SELECT id, status FROM jobs WHERE season_id = %s", (scope["season_id"],)
            )
        }
        assert statuses[season_job] == "CANCELLED"  # the season's own level
        assert statuses[ep1_job] == "CANCELLED"  # the closure's marked episode
        assert statuses[ep2_job] == "QUEUED"  # outside the closure: valid work survives
        assert statuses[extension_job] == "QUEUED"  # outside the closure: survives


def test_invalidation_takes_definitive_non_acceptance_retry_waits(db, world) -> None:
    """F2: a RETRY_WAIT post with no submitted_at and no external_id (a
    definitive non-acceptance, states.py §"RETRY_WAIT only after a definitive
    non-acceptance") is a queued submission — its superseded approval's
    invalidation takes it; the submitted in-flight retry stays untouched."""
    scope = _seed(db, world, episodes=1)
    episode_id = scope["episode_ids"][0]
    retry_unsubmitted = _queued_post(db, scope, episode_id, state="RETRY_WAIT", submitted=False)
    root = _root()
    service = _service(world, {"dep-d1": [str(root)]}, {"dep-d1": episode_id})
    impact = _plan(service, scope)
    result = service.confirm(
        scope["principal"], scope["season_id"], _confirm_command(scope, impact)
    )
    with db.transaction(readonly=True) as tx:
        row = tx.fetchone(
            "SELECT state, blocker FROM platform_posts WHERE id = %s", (retry_unsubmitted,)
        )
        assert row["state"] == "CANCELLED"
        assert row["blocker"].startswith("amendment ")
    assert str(retry_unsubmitted) in result.body["invalidated_posts"]


def test_extension_amendment_supersedes_the_seasons_approvals_too(db, world) -> None:
    """F3: an extension amendment marks and bumps BOTH the season and the
    extension — the supersession set must collect both scopes' approvals, or
    the season's gates stay effective (authority readers keep answering them)
    under a season scope the amendment just invalidated."""
    from microdrama.contracts.enums import GateType

    scope = _seed(db, world, episodes=1)
    extension_id = _open_extension(db, scope)
    extension_approval = _decide(
        db,
        owner=scope["owner_id"],
        gate="STORY_LOCK",
        entity=("season", scope["season_id"]),
        season_id=scope["season_id"],
        extension_id=extension_id,
    )
    root = _root()
    service = _service(world, {"dep-x": [str(root)]}, {"dep-x": None})
    impact = _plan(service, scope, extension_id=extension_id)
    assert {s.kind for s in impact.closure.affected_scopes} == {"season", "extension"}
    assert {str(a) for a in impact.closure.superseded_approvals} == {
        str(scope["approvals"]["season"]),
        str(extension_approval),
    }
    result = service.confirm(
        scope["principal"], scope["season_id"], _confirm_command(scope, impact)
    )
    amendment_id = uuid.UUID(result.body["amendment_id"])
    with db.transaction(readonly=True) as tx:
        assert {
            str(r["approval_event_id"])
            for r in tx.fetchall(
                "SELECT approval_event_id FROM approval_supersessions WHERE amendment_id = %s",
                (amendment_id,),
            )
        } == {str(scope["approvals"]["season"]), str(extension_approval)}
        assert (
            effective_approval(tx, gate=GateType.STORY_LOCK, season_id=scope["season_id"]) is None
        )  # the season's authority falls with its bumped scope
        assert (
            effective_approval(
                tx,
                gate=GateType.STORY_LOCK,
                season_id=scope["season_id"],
                extension_id=extension_id,
            )
            is None
        )


def test_closure_sweep_cancels_jobs_in_global_id_order(db, world) -> None:
    """F4 (LO-1): jobs is a key-ordered rank — a multi-episode closure must
    lock its jobs in GLOBAL id order, not per-scope. The lower-id episode is
    swept second here: ep_lo owns the HIGH job id, ep_hi the LOW one, so the
    old per-scope order takes job_high before job_low and the enforced tracer
    raises; the closure-ordered sweep takes them ascending."""
    scope = _seed(db, world, episodes=2)
    ep_lo, ep_hi = sorted(scope["episode_ids"], key=str)
    job_high = uuid.UUID("ffffff00-0000-0000-0000-0000000b0b0a")
    job_low = uuid.UUID("00000000-0000-0000-0000-0000000b0b0a")
    _queued_job(db, scope, ep_lo, "lo-owns-high", job_id=job_high)
    _queued_job(db, scope, ep_hi, "hi-owns-low", job_id=job_low)
    root = _root()
    service = _service(
        world,
        {"dep-a": [str(root)], "dep-b": [str(root)]},
        {"dep-a": ep_lo, "dep-b": ep_hi},
    )
    impact = _plan(service, scope, episode_id=ep_lo)
    result = service.confirm(
        scope["principal"], scope["season_id"], _confirm_command(scope, impact)
    )
    assert result.body["cancelled_jobs"] == [str(job_low), str(job_high)]  # ascending
    with db.transaction(readonly=True) as tx:
        assert tx.fetchval("SELECT status FROM jobs WHERE id = %s", (job_low,)) == "CANCELLED"
        assert tx.fetchval("SELECT status FROM jobs WHERE id = %s", (job_high,)) == "CANCELLED"

"""B1 §6 (C-M20, B1-11): the five ``story_v3.*`` registrations + the claim-boundary skip.

The registrations: ``JOB_SPECS`` gains the five types (PRODUCTION lane, owner
``story_v3``, ``paid=False``, input models extending ``V3ScopedStepInput`` with
``round``/``generation_round`` and the frozen intake ref). The claim contract:
``JobService.claim`` gains the immutable deployment handler-availability set —
unavailable B1-registry types are excluded from candidate selection BEFORE any
candidate row is locked; the skipped job stays QUEUED with attempts/events and
``run_after`` untouched; legacy unknown-handler behaviour is byte-identical
(without the set, nothing is filtered).
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta
from uuid import UUID

import pytest

from microdrama.contracts.enums import QueueName
from microdrama.contracts.examples import season_scope
from microdrama.contracts.hashing import canonical_hash
from microdrama.contracts.jobs import JOB_SPECS_BY_TYPE
from microdrama.contracts.v3 import V3ScopedStepInput
from microdrama.contracts.v3_story import (
    BibleStepInput,
    PlanEpisodeStepInput,
    PromoteProfileStepInput,
    ProposeStepInput,
    SeasonCriticStepInput,
    story_v3_logical_work_id,
    story_v3_semantic_key,
)
from microdrama.core.jobs import JobService
from microdrama.persistence.db import Database, insert_row
from microdrama.testing.seed import seed_job

pytestmark = pytest.mark.db

B1_JOB_TYPES = (
    "story_v3.propose",
    "story_v3.bible",
    "story_v3.promote_profile",
    "story_v3.plan_episode",
    "story_v3.season_critic",
)


@pytest.fixture
def world(db: Database, offline_settings, tmp_path):
    from microdrama.pipeline.world import build_pipeline_world

    return build_pipeline_world(offline_settings, db)


@pytest.fixture
def jobs(db: Database, world) -> JobService:
    return JobService(db, world.fakes.clock, world.fakes.ids)


@pytest.fixture
def v3_season(db: Database) -> UUID:
    season_id = uuid.uuid4()
    with db.transaction() as tx:
        insert_row(
            tx,
            "seasons",
            {
                "id": season_id,
                "state": "PROPOSED",
                "title_th": "b1 jobs",
                "title_en": "b1 jobs",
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


def _intake_ref() -> dict:
    return {"record_id": str(uuid.uuid4()), "version": 1, "content_sha256": "ab" * 32}


def _propose_payload(season_id: UUID) -> ProposeStepInput:
    return ProposeStepInput(
        season_id=season_id,
        track="planning",
        expected_content_revision=0,
        round=1,
        generation_round=1,
        intake_ref=_intake_ref(),
    )


def _enqueue_story_v3_propose(db: Database, jobs: JobService, season_id: UUID, *, key: str) -> UUID:
    with db.transaction() as tx:
        result = jobs.enqueue(
            tx,
            job_type="story_v3.propose",
            semantic_key=key,
            payload=_propose_payload(season_id),
            season_id=season_id,
            track="planning",
            logical_work_id=story_v3_logical_work_id("propose", season_id),
        )
    return result.job_id


# --- the registrations ---------------------------------------------------------------------------


def test_the_five_story_v3_types_are_registered_on_the_production_lane() -> None:
    for job_type in B1_JOB_TYPES:
        spec = JOB_SPECS_BY_TYPE[job_type]
        assert spec.queue is QueueName.PRODUCTION, job_type
        assert spec.owner_module == "story_v3", job_type
        assert spec.paid is False, job_type  # pilot calls are unmetered (D1)
        assert issubclass(spec.input_model, V3ScopedStepInput), job_type


@pytest.mark.parametrize(
    ("job_type", "model"),
    list(
        zip(
            B1_JOB_TYPES,
            (
                ProposeStepInput,
                BibleStepInput,
                PromoteProfileStepInput,
                PlanEpisodeStepInput,
                SeasonCriticStepInput,
            ),
            strict=True,
        )
    ),
)
def test_every_step_input_carries_the_pinned_fields(job_type: str, model: type) -> None:
    assert JOB_SPECS_BY_TYPE[job_type].input_model is model
    fields = model.model_fields
    assert "round" in fields and "generation_round" in fields and "intake_ref" in fields
    # the V3 fence base (A3 §2.2): track + expected_content_revision
    assert "track" in fields and "expected_content_revision" in fields


def test_plan_episode_bounds_and_critic_origin_vocabulary() -> None:
    base = dict(
        season_id=uuid.uuid4(),
        track="planning",
        expected_content_revision=0,
        round=1,
        generation_round=1,
        intake_ref=_intake_ref(),
        lock_authority={
            "proposal_content_sha256": "cd" * 32,
            "approval_event_id": str(uuid.uuid4()),
        },
        bible_version=1,
    )
    with pytest.raises(ValueError):
        PlanEpisodeStepInput(**{**base, "episode_number": 9_000})  # OF-3: >= 9000 refused
    with pytest.raises(ValueError):
        PlanEpisodeStepInput(**{**base, "episode_number": 0})
    assert PlanEpisodeStepInput(**{**base, "episode_number": 1}).episode_number == 1
    with pytest.raises(ValueError):
        SeasonCriticStepInput(
            season_id=uuid.uuid4(),
            track="planning",
            expected_content_revision=0,
            round=1,
            generation_round=1,
            intake_ref=_intake_ref(),
            repair_origin="nonsense",  # only automatic / human-revise (PB-4)
        )
    critic = SeasonCriticStepInput(
        season_id=uuid.uuid4(),
        track="planning",
        expected_content_revision=0,
        round=1,
        generation_round=1,
        intake_ref=_intake_ref(),
        repair_origin="human-revise",
        authorized_episode_numbers=(3, 4),
    )
    assert critic.authorized_episode_numbers == (3, 4)


# --- the work-identity formulas (§6 / phase-B §7.1) ------------------------------------------------


def test_the_logical_work_id_and_semantic_key_formulas() -> None:
    scope = uuid.uuid4()
    authority = {
        "proposal_content_sha256": "cd" * 32,
        "approval_event_id": uuid.uuid4(),
    }
    assert story_v3_logical_work_id("propose", scope) == f"propose:{scope}"
    assert story_v3_logical_work_id("bible", scope) == f"bible:{scope}"
    assert story_v3_logical_work_id("plan", scope, n=7) == f"plan:{scope}:7"
    assert story_v3_logical_work_id("profile", scope, character_key="fon") == f"profile:{scope}:fon"
    assert story_v3_logical_work_id("season-critic", scope) == f"season-critic:{scope}"

    base = story_v3_semantic_key("story_v3.propose", scope, round=1, generation_round=1)
    assert base == f"story_v3.propose:{scope}:r1:g1"
    # a Revise's round k+1 differs by round; a terminal retry differs by the
    # advanced generation round — neither dedupes to the other's key (C-M1)
    assert story_v3_semantic_key("story_v3.propose", scope, round=2, generation_round=1) != base
    assert story_v3_semantic_key("story_v3.propose", scope, round=1, generation_round=2) != base
    plan = story_v3_semantic_key(
        "story_v3.plan_episode",
        scope,
        round=1,
        generation_round=1,
        n=7,
        lock_authority=authority,
        bible_version=2,
    )
    assert plan == (
        f"story_v3.plan_episode:{scope}:7:{authority['proposal_content_sha256']}"
        f":{authority['approval_event_id']}:b2:r1:g1"
    )
    changed_authority = {**authority, "approval_event_id": uuid.uuid4()}
    assert (
        story_v3_semantic_key(
            "story_v3.plan_episode",
            scope,
            round=1,
            generation_round=1,
            n=7,
            lock_authority=changed_authority,
            bible_version=2,
        )
        != plan
    )


# --- the claim-boundary skip (B1-11) ----------------------------------------------------------------


def test_an_unavailable_head_candidate_is_skipped_to_runnable_work(
    db: Database, jobs: JobService, v3_season: UUID, world
) -> None:
    """(a) the unavailable story_v3 head is skipped BEFORE any candidate row is
    locked — the runnable V1 job behind it claims."""
    story_job = _enqueue_story_v3_propose(db, jobs, v3_season, key="b1-claim-skip-propose-0001")
    with db.transaction() as tx:
        v1_job = seed_job(tx, semantic_key="b1-claim-skip-v1-0001")
    # the raw-seeded V1 row's run_after is the database now(); move the fake
    # clock past it so both candidates are due
    world.fakes.clock.set(datetime.now(tz=UTC) + timedelta(seconds=5))
    # the story_v3 job sits at the head of the queue (earlier created_at)
    claimed = jobs.claim(
        QueueName.PRODUCTION,
        worker_id="b1-worker-1",
        lease_ms=60_000,
        handler_job_types=frozenset({"story_v3.bible"}),  # propose NOT available
    )
    assert claimed is not None
    assert claimed.job_type == "qa.technical"
    assert claimed.id == v1_job
    assert story_job != v1_job


def test_the_skipped_job_stays_queued_untouched(
    db: Database, jobs: JobService, v3_season: UUID
) -> None:
    """(b) attempts and events unchanged, run_after untouched, still QUEUED."""
    story_job = _enqueue_story_v3_propose(db, jobs, v3_season, key="b1-claim-skip-propose-0002")
    with db.transaction() as tx:
        before = tx.fetchone(
            "SELECT status, attempt, run_after FROM jobs WHERE id = %s", (story_job,)
        )
        events_before = tx.fetchval(
            "SELECT count(*) FROM domain_events WHERE aggregate_type = 'job' AND aggregate_id = %s",
            (story_job,),
        )
    jobs.claim(
        QueueName.PRODUCTION,
        worker_id="b1-worker-1",
        lease_ms=60_000,
        handler_job_types=frozenset(),
    )
    with db.transaction(readonly=True) as tx:
        after = tx.fetchone(
            "SELECT status, attempt, run_after FROM jobs WHERE id = %s", (story_job,)
        )
        events_after = tx.fetchval(
            "SELECT count(*) FROM domain_events WHERE aggregate_type = 'job' AND aggregate_id = %s",
            (story_job,),
        )
    assert dict(after) == dict(before)
    assert events_after == events_before


def test_after_the_handler_is_installed_the_job_claims(
    db: Database, jobs: JobService, v3_season: UUID
) -> None:
    """(c) with the type available, the head story_v3 job claims."""
    story_job = _enqueue_story_v3_propose(db, jobs, v3_season, key="b1-claim-skip-propose-0003")
    claimed = jobs.claim(
        QueueName.PRODUCTION,
        worker_id="b1-worker-2",
        lease_ms=60_000,
        handler_job_types=frozenset({"story_v3.propose"}),
    )
    assert claimed is not None
    assert claimed.job_type == "story_v3.propose"
    assert claimed.id == story_job


def test_without_the_availability_set_nothing_is_filtered(
    db: Database, jobs: JobService, v3_season: UUID
) -> None:
    """Legacy behaviour byte-identical: claim without the set leases whatever is
    due — the story_v3 head claims and the runtime's NO_HANDLER path (unchanged,
    ``S/workers/runtime.py``) is what answers a missing handler."""
    _enqueue_story_v3_propose(db, jobs, v3_season, key="b1-claim-skip-propose-0004")
    claimed = jobs.claim(
        QueueName.PRODUCTION,
        worker_id="b1-worker-3",
        lease_ms=60_000,
    )
    assert claimed is not None
    assert claimed.job_type == "story_v3.propose"

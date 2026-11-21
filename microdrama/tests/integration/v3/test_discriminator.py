"""A-T5: the workflow discriminator and every legacy V1 guard (A1 §1/§7).

A V3 row reaching a legacy path is refused with ``WORKFLOW_MISMATCH`` — never
silently processed, never a filtered-away NotFound on a *direct* read — while
enumeration listings exclude V3 rows and V1 rows keep passing every guarded
path. The discriminator itself (migration 0028) is immutable and episodes can
never be re-parented.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

import psycopg
import pytest

from microdrama.contracts.hashing import canonical_hash
from microdrama.persistence.db import Database, Tx, insert_row
from microdrama.testing.seed import season_scope, seed_episode, seed_season

pytestmark = pytest.mark.db


# --- fixtures and seed helpers -----------------------------------------------------------


@pytest.fixture
def world(db: Database, offline_settings, tmp_path):
    from microdrama.pipeline.world import build_pipeline_world

    return build_pipeline_world(offline_settings, db)


def _seed_v3_season(tx: Tx, *, owner_id=None, state: str = "PROPOSED") -> uuid.UUID:
    season_id = uuid.uuid4()
    insert_row(
        tx,
        "seasons",
        {
            "id": season_id,
            "state": state,
            "title_th": "ฤดูกาล v3",
            "title_en": "V3 season",
            "approved_scope_hash": canonical_hash(season_scope()),
            "workflow_version": "v3",
        },
    )
    if owner_id is not None:
        insert_row(
            tx,
            "season_owners",
            {"season_id": season_id, "owner_id": owner_id, "source": "CREATOR_AT_CREATION"},
        )
    return season_id


def _owner_of(world, principal) -> uuid.UUID:
    with world.db.transaction(readonly=True) as tx:
        return tx.fetchone(
            "SELECT owner_id FROM human_sessions WHERE id = %s", (principal.session_id,)
        )["owner_id"]


@pytest.fixture
def v3(db: Database, world):
    """A V3 season (+ one episode) owned by a real human owner, with the principal."""
    principal = world.human_owner("v3-owner", "pw-v3-owner-123")
    owner = _owner_of(world, principal)
    with db.transaction() as tx:
        season_id = _seed_v3_season(tx, owner_id=owner)
        episode_id = seed_episode(tx, season_id)
    return {
        "season_id": season_id,
        "episode_id": episode_id,
        "principal": principal,
        "owner_id": owner,
    }


# --- migration 0028 semantics -------------------------------------------------------------


def test_workflow_version_defaults_to_v1_and_refuses_unknown_values(db: Database) -> None:
    with db.transaction() as tx:
        season_id = seed_season(tx)
        assert (
            tx.fetchval("SELECT workflow_version FROM seasons WHERE id = %s", (season_id,)) == "v1"
        )
        with pytest.raises(psycopg.errors.CheckViolation):
            tx.execute("UPDATE seasons SET workflow_version = 'v2' WHERE id = %s", (season_id,))


def test_workflow_version_is_immutable(db: Database) -> None:
    with db.transaction() as tx:
        season_id = seed_season(tx)
        with pytest.raises(psycopg.errors.CheckViolation):
            tx.execute("UPDATE seasons SET workflow_version = 'v3' WHERE id = %s", (season_id,))


def test_episodes_cannot_be_re_parented(db: Database) -> None:
    with db.transaction() as tx:
        season_a = seed_season(tx)
        season_b = seed_season(tx)
        episode_id = seed_episode(tx, season_a)
        with pytest.raises(psycopg.errors.CheckViolation):
            tx.execute("UPDATE episodes SET season_id = %s WHERE id = %s", (season_b, episode_id))


# --- require_workflow helper ---------------------------------------------------------------


def test_require_workflow_passes_v1_and_refuses_v3(db: Database, v3) -> None:
    from microdrama.core.workflow import WorkflowMismatch, require_workflow

    with db.transaction() as tx:
        v1_season = seed_season(tx)
        require_workflow(tx, season_id=v1_season, expected="v1")
        require_workflow(tx, season_id=v3["season_id"], expected="v3")
        with pytest.raises(WorkflowMismatch):
            require_workflow(tx, season_id=v3["season_id"], expected="v1")
        with pytest.raises(WorkflowMismatch):
            require_workflow(tx, season_id=v1_season, expected="v3")


def test_require_workflow_resolves_the_season_through_the_episode_fk(db: Database, v3) -> None:
    from microdrama.core.workflow import WorkflowMismatch, require_workflow

    with db.transaction() as tx:
        with pytest.raises(WorkflowMismatch):
            require_workflow(tx, episode_id=v3["episode_id"], expected="v1")


def test_require_workflow_missing_season_is_not_found(db: Database) -> None:
    from microdrama.contracts.errors import NotFound
    from microdrama.core.workflow import require_workflow

    with db.transaction() as tx:
        with pytest.raises(NotFound):
            require_workflow(tx, season_id=uuid.uuid4(), expected="v1")


# --- direct reads refuse V3 (N1R-10: WORKFLOW_MISMATCH, never a filtered NotFound) ----------


def test_season_view_refuses_v3(world, v3) -> None:
    from microdrama.core.workflow import WorkflowMismatch

    with pytest.raises(WorkflowMismatch):
        world.review.season_view(v3["principal"], v3["season_id"])


def test_episode_review_refuses_v3(world, v3) -> None:
    from microdrama.core.workflow import WorkflowMismatch

    with pytest.raises(WorkflowMismatch):
        world.review.episode_review(v3["principal"], v3["episode_id"])


def test_episode_page_refuses_v3(world, v3) -> None:
    from microdrama.core.workflow import WorkflowMismatch

    with pytest.raises(WorkflowMismatch):
        world.review.episode_page(v3["principal"], v3["episode_id"])


def test_direct_progress_reads_refuse_v3(world, v3) -> None:
    from microdrama.core.workflow import WorkflowMismatch

    with pytest.raises(WorkflowMismatch):
        world.review.episode_progress(v3["principal"], v3["episode_id"])
    with pytest.raises(WorkflowMismatch):
        world.review.season_progress(v3["principal"], v3["season_id"])


def test_gate2_metadata_preparation_refuses_v3(world, v3) -> None:
    from microdrama.core.workflow import WorkflowMismatch

    with pytest.raises(WorkflowMismatch):
        world.review.gate2_metadata_form(v3["principal"], v3["episode_id"])


def test_release_view_refuses_v3(world, v3) -> None:
    from microdrama.core.workflow import WorkflowMismatch

    with pytest.raises(WorkflowMismatch):
        world.publishing.release_view(v3["episode_id"])


def test_qa_finding_rows_refuse_v3(world, v3) -> None:
    from microdrama.core.workflow import WorkflowMismatch

    with pytest.raises(WorkflowMismatch):
        world.review.qa_finding_rows(v3["principal"], v3["episode_id"])


# --- enumeration listings exclude V3 rows ----------------------------------------------------


def test_season_listing_excludes_v3_rows(world, v3) -> None:
    summaries = world.review.season_proposals(v3["principal"])
    assert all(str(s.season_id) != str(v3["season_id"]) for s in summaries)


def test_owner_season_rows_still_serve_both_versions(world, v3) -> None:
    from microdrama.review.scope import owner_season_rows

    with world.db.transaction(readonly=True) as tx:
        rows = owner_season_rows(tx, v3["principal"])
    assert any(str(r["id"]) == str(v3["season_id"]) for r in rows)  # shared helper untouched


# --- decidability / decision writers refuse V3 ------------------------------------------------


def test_v1_approval_recorder_refuses_v3_entities(world, v3) -> None:
    from microdrama.contracts.enums import ApprovalAction, GateType
    from microdrama.contracts.season import ApprovalCommand
    from microdrama.core.workflow import WorkflowMismatch

    command = ApprovalCommand(
        gate=GateType.SEASON_CONCEPT,
        action=ApprovalAction.REJECT,
        entity_id=v3["season_id"],
        expected_revision=0,
        package_hash=canonical_hash(season_scope()),
        idempotency_key="v3-on-v1-recorder",
        reason="none",
    )
    with pytest.raises(WorkflowMismatch):
        world.review.decide_season(v3["principal"], v3["season_id"], command)


def test_state_machine_refuses_v3_seasons(world, v3) -> None:
    from microdrama.contracts.enums import SeasonState
    from microdrama.core.state_machine import transition_season
    from microdrama.core.workflow import WorkflowMismatch

    with pytest.raises(WorkflowMismatch), world.db.transaction() as tx:
        transition_season(
            tx,
            season_id=v3["season_id"],
            to=SeasonState.REJECTED,
            expected_revision=0,
            actor=v3["principal"],
            now=datetime.now(UTC),
            correlation_id=uuid.uuid4(),
        )


def test_state_machine_episode_paths_refuse_v3(world, v3) -> None:
    from microdrama.contracts.enums import EpisodeOutcome
    from microdrama.core.state_machine import set_episode_outcome
    from microdrama.core.workflow import WorkflowMismatch

    with pytest.raises(WorkflowMismatch), world.db.transaction() as tx:
        set_episode_outcome(
            tx,
            episode_id=v3["episode_id"],
            outcome=EpisodeOutcome.REJECTED,
            expected_revision=0,
            detail="discriminator test",
            actor=v3["principal"],
            now=datetime.now(UTC),
            correlation_id=uuid.uuid4(),
        )


# --- service claim / persist / recovery boundaries refuse V3 ----------------------------------


def test_story_compile_season_refuses_v3(world, v3) -> None:
    from microdrama.core.workflow import WorkflowMismatch

    with pytest.raises(WorkflowMismatch):
        world.story.compile_season(v3["season_id"])


def test_story_claim_episode_refuses_v3(world, v3) -> None:
    from microdrama.core.workflow import WorkflowMismatch

    with pytest.raises(WorkflowMismatch):
        world.story._claim_episode(v3["episode_id"])


def test_story_clear_write_claim_refuses_v3(world, v3) -> None:
    from microdrama.core.workflow import WorkflowMismatch

    with pytest.raises(WorkflowMismatch):
        world.story.clear_write_claim(v3["episode_id"], reason="recovery-test")


def test_references_claim_refuses_v3(world, v3) -> None:
    from microdrama.core.workflow import WorkflowMismatch

    with pytest.raises(WorkflowMismatch):
        world.references._claim(v3["episode_id"])


def test_references_change_claim_refuses_v3(world, v3) -> None:
    from microdrama.core.workflow import WorkflowMismatch

    with pytest.raises(WorkflowMismatch):
        world.references._change_claim(v3["episode_id"])


def test_editing_claim_refuses_v3(world, v3) -> None:
    from microdrama.contracts.examples import script, shot_manifest
    from microdrama.core.workflow import WorkflowMismatch

    episode_row = {"id": v3["episode_id"], "season_id": v3["season_id"], "state": "RENDERING"}
    with pytest.raises(WorkflowMismatch):
        world.editing._claim(v3["episode_id"], script(), shot_manifest(), episode_row)


def test_editing_rebuild_caption_outputs_refuses_v3(world, v3) -> None:
    from microdrama.core.workflow import WorkflowMismatch

    with pytest.raises(WorkflowMismatch):
        world.editing.rebuild_caption_outputs(v3["episode_id"], [])


def test_packaging_refuses_v3(world, v3) -> None:
    from microdrama.core.workflow import WorkflowMismatch
    from microdrama.pipeline.packaging import prepare_and_store_package

    with pytest.raises(WorkflowMismatch):
        prepare_and_store_package(
            world, season_id=v3["season_id"], episode_id=v3["episode_id"], episode_number=1
        )


def test_release_package_store_refuses_v3(world, v3) -> None:
    from microdrama.contracts.examples import release_package
    from microdrama.core.workflow import WorkflowMismatch
    from microdrama.review.packages import store_release_package

    package = release_package().model_copy(update={"episode_id": v3["episode_id"]})
    with pytest.raises(WorkflowMismatch), world.db.transaction() as tx:
        store_release_package(tx, package, status="DRAFT")


def test_publishing_schedule_release_refuses_v3(world, v3) -> None:
    from microdrama.core.workflow import WorkflowMismatch

    with pytest.raises(WorkflowMismatch), world.db.transaction() as tx:
        from microdrama.publishing.slots import schedule_release

        schedule_release(
            tx,
            episode_id=v3["episode_id"],
            actor=v3["principal"],
            now=datetime.now(UTC),
            correlation_id=uuid.uuid4(),
        )


def test_analytics_episode_facts_refuse_v3(world, v3) -> None:
    from microdrama.analytics.qualification import _episode_facts
    from microdrama.core.workflow import WorkflowMismatch

    with pytest.raises(WorkflowMismatch), world.db.transaction(readonly=True) as tx:
        _episode_facts(tx, v3["season_id"])


def test_runner_create_episode_refuses_v3(world, v3) -> None:
    from microdrama.core.workflow import WorkflowMismatch
    from microdrama.pipeline.runner import MockPipelineRunner

    runner = MockPipelineRunner(world)
    with pytest.raises(WorkflowMismatch):
        runner.create_episode(v3["season_id"])


def test_identity_lock_creation_refuses_v3(world, v3) -> None:
    from microdrama.contracts.enums import ApprovalAction, GateType
    from microdrama.contracts.season import ApprovalCommand
    from microdrama.core.workflow import WorkflowMismatch
    from microdrama.references.identity_lock import IdentityLocks

    command = ApprovalCommand(
        gate=GateType.EPISODE_FINAL,
        action=ApprovalAction.APPROVE,
        entity_id=v3["episode_id"],
        expected_revision=0,
        package_hash="a" * 64,
        media_hashes=["b" * 64],
        management_policy_hash="c" * 64,
        release_scope_hash="d" * 64,
        idempotency_key="v3-identity-lock",
    )
    locks = IdentityLocks(world.fakes.clock)
    with pytest.raises(WorkflowMismatch), world.db.transaction() as tx:
        locks.create_lock(
            tx, approval_event_id=uuid.uuid4(), command=command, principal=v3["principal"]
        )


def test_intake_status_and_workbench_refuse_v3(world, v3) -> None:
    from microdrama.core.workflow import WorkflowMismatch

    with pytest.raises(WorkflowMismatch):
        world.intake.status(v3["principal"], v3["season_id"])
    with pytest.raises(WorkflowMismatch):
        world.intake.workbench(v3["principal"], v3["season_id"])


def test_intake_select_refuses_v3(world, v3, db: Database) -> None:
    from microdrama.core.workflow import WorkflowMismatch

    with pytest.raises(WorkflowMismatch):
        world.intake.select(
            v3["principal"],
            v3["season_id"],
            uuid.uuid4(),  # the guard fires before any candidate validation
            intake_sha256="0" * 64,
        )


# --- replayed jobs never run V1 handlers for V3 seasons ----------------------------------------


def test_replayed_job_refuses_v3_season(world, v3) -> None:
    """A1V-4 moved the first refusal to enqueue (untracked work on a v3 season
    never reaches the queue); the RUNTIME boundary still refuses a V1 handler job
    that reaches the queue by any other road — seeded directly here, as its
    reconciliation sibling is."""
    job_id = uuid.uuid4()
    with world.db.transaction() as tx:
        insert_row(
            tx,
            "jobs",
            {
                "id": job_id,
                "job_type": "story.compile_season",
                "queue": "production",
                "semantic_key": f"v3-refusal:{v3['season_id']}",
                "input_hash": canonical_hash({"season_id": str(v3["season_id"])}),
                "input": {"season_id": str(v3["season_id"])},
                "status": "QUEUED",
                "season_id": v3["season_id"],
                "run_after": world.fakes.clock.now(),
            },
        )
    runtime = world.runtime({})
    cycle = runtime.run_cycle(now=world.fakes.clock.now())
    refusal = [r for r in cycle.reports if r.job_id == job_id]
    assert refusal and refusal[0].action == "FAILED"
    assert "WORKFLOW_MISMATCH" in refusal[0].detail


def test_resolve_reconciliation_refuses_v3(world, v3) -> None:
    from microdrama.contracts.enums import JobStatus
    from microdrama.contracts.principals import Principal
    from microdrama.core.workflow import WorkflowMismatch

    with world.db.transaction() as tx:
        job_id = uuid.uuid4()
        insert_row(
            tx,
            "jobs",
            {
                "id": job_id,
                "job_type": "render.comfy_poll",
                "queue": "production",
                "semantic_key": f"v3-recon:{v3['season_id']}",
                "input_hash": canonical_hash({"a": 1}),
                "input": {"a": 1},
                "status": JobStatus.NEEDS_RECONCILIATION.value,
                "season_id": v3["season_id"],
            },
        )
    with pytest.raises(WorkflowMismatch):
        world.jobs.resolve_reconciliation(
            job_id,
            actor=Principal(principal_id="svc:test-scheduler", kind="SCHEDULER"),
            resolution="RESUME",
            evidence="test",
        )


# --- scheduler selectors never turn a V3 season into legacy work --------------------------------


def _scheduler(world):
    from microdrama.scheduling.registry import default_catalog
    from microdrama.scheduling.service import TriggerScheduler

    return TriggerScheduler(world, default_catalog())


def test_scheduler_selectors_exclude_v3_seasons(world, v3) -> None:
    scheduler = _scheduler(world)
    now = world.fakes.clock.now()
    from microdrama.scheduling.service import FireReport

    # A6b: handlers take (tick_id, raw period, instant, report) and claim their
    # period through the durable firing identity — one probe tick carries them.
    tick_id = scheduler._open_tick(now)
    for selector in (
        scheduler._w01_research,
        scheduler._w02_compile_backstop,
        scheduler._w03_episode_cadence,
        scheduler._w03_write,
        scheduler._w04_references,
        scheduler._w06_edit,
        scheduler._w07_qa,
        scheduler._w09_publish_submit,
        scheduler._w09_publish_poll,
        scheduler._w11_analytics,
        scheduler._w05_render_dispatch,
        scheduler._w05_render_poll,
    ):
        schedule_id = selector.__name__[1:].replace("_", "-")
        raw = scheduler.catalog.raw_period(scheduler._schedule_by_id(schedule_id), now)
        selector(tick_id, raw, now, FireReport())
    with world.db.transaction(readonly=True) as tx:
        rows = tx.fetchall("SELECT id FROM jobs WHERE season_id = %s", (v3["season_id"],))
        episodes = tx.fetchall(
            "SELECT id FROM episodes WHERE season_id = %s AND id <> %s",
            (v3["season_id"], v3["episode_id"]),
        )
    assert rows == [], "a V3 season must never become legacy scheduler work"
    assert episodes == [], "the cadence trigger must not create V3 episodes"


def test_scheduler_selectors_still_serve_v1(world, db: Database) -> None:
    with db.transaction() as tx:
        v1_season = seed_season(tx, state="PROPOSED")
    scheduler = _scheduler(world)
    from microdrama.scheduling.service import FireReport

    now = world.fakes.clock.now()
    tick_id = scheduler._open_tick(now)
    raw = scheduler.catalog.raw_period(scheduler._schedule_by_id("w01-research"), now)
    scheduler._w01_research(tick_id, raw, now, FireReport())
    with world.db.transaction(readonly=True) as tx:
        rows = tx.fetchall(
            "SELECT id FROM jobs WHERE season_id = %s AND job_type = 'research.collect_and_propose'",
            (v1_season,),
        )
    assert rows, "V1 seasons keep flowing through the selectors"


# --- V1 rows still pass every guarded path -------------------------------------------------------


def test_v1_rows_pass_the_guarded_direct_reads(world, db: Database) -> None:
    from microdrama.core.workflow import WorkflowMismatch, require_workflow

    principal = world.human_owner("v1-owner", "pw-v1-owner-123")
    owner = _owner_of(world, principal)
    with db.transaction() as tx:
        season_id = seed_season(tx, owner_id=owner, state="SEASON_APPROVED")
        episode_id = seed_episode(tx, season_id, state="AI_REVIEW")
    # No WorkflowMismatch anywhere: these calls fail (if at all) for their own
    # V1 reasons (no package yet), never for the workflow version.
    with world.db.transaction(readonly=True) as tx:
        require_workflow(tx, season_id=season_id, expected="v1")
        require_workflow(tx, episode_id=episode_id, expected="v1")
    try:
        world.review.episode_review(principal, episode_id)
    except WorkflowMismatch:
        pytest.fail("a V1 episode must pass the guarded read")
    except Exception:  # noqa: BLE001 - any V1-native failure is fine (no package yet)
        pass


# --- A1V-11 (fix round 1): direct legacy isolation survives the empty-row paths -----------------


def test_a1v11_current_lock_row_refuses_v3_before_the_empty_answer(world, v3) -> None:
    """A1V-11: current_lock_row answered None for a V3 season with no lock row —
    indistinguishable from a lockless V1 season. The refusal now precedes the
    empty-result handling."""
    from microdrama.core.workflow import WorkflowMismatch
    from microdrama.references.identity_lock import IdentityLocks

    with world.db.transaction(readonly=True) as tx:
        with pytest.raises(WorkflowMismatch):
            IdentityLocks.current_lock_row(tx, v3["season_id"])


def test_a1v11_a_v1_season_without_a_lock_still_answers_none(world, v3) -> None:
    """The V1 missing-row behaviour is preserved: a lockless V1 season answers
    None exactly as before (and the public surface with it)."""
    from microdrama.references.identity_lock import IdentityLocks

    season_id = uuid.uuid4()
    with world.db.transaction() as tx:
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
    with world.db.transaction(readonly=True) as tx:
        assert IdentityLocks.current_lock_row(tx, season_id) is None
    assert world.references.current_lock(season_id) is None


def test_a1v11_progress_projection_refuses_a_v3_season_before_projecting(world, v3) -> None:
    """A1V-11: ProgressProjection.season_view built a V1 SeasonProgressView for an
    empty V3 season. The projection itself refuses V3 rows now, whatever the
    caller did."""
    from microdrama.core.workflow import WorkflowMismatch

    with world.db.transaction(readonly=True) as tx:
        season = dict(tx.fetchone("SELECT * FROM seasons WHERE id = %s", (v3["season_id"],)))
    with pytest.raises(WorkflowMismatch):
        world.review._progress.season_view(season, [])  # noqa: SLF001 - the audited projection


def test_a1v2_3_an_absent_season_still_answers_none_while_v3_refuses(world, v3) -> None:
    """A1V2-3 (A1V-11 round 2): the V3 refusal must distinguish an ABSENT season.
    Routing the lookup through require_workflow turned the missing-season answer
    into NotFound (and the public current_lock with it); pre-A1 a missing season
    answered None. Absent stays None; an EXISTING V3 season still refuses."""
    from microdrama.core.workflow import WorkflowMismatch
    from microdrama.references.identity_lock import IdentityLocks

    absent = uuid.uuid4()
    with world.db.transaction(readonly=True) as tx:
        assert IdentityLocks.current_lock_row(tx, absent) is None
    assert world.references.current_lock(absent) is None
    with world.db.transaction(readonly=True) as tx:
        with pytest.raises(WorkflowMismatch):
            IdentityLocks.current_lock_row(tx, v3["season_id"])

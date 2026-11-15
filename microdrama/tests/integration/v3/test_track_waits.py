"""A-T6: the track_waits derivation (A1 §2.4, spec §3) — concurrent waits, every
quota reason, replacement chains, the extension fence, canonical dismissals and the
GPU admission seams (the §8 protocol races live in test_lock_order.py).
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

import pytest

from microdrama.contracts.errors import Conflict
from microdrama.contracts.hashing import canonical_hash
from microdrama.core.v3_tracks import dismiss_alert, track_waits
from microdrama.persistence.db import Database, insert_row
from microdrama.testing.seed import season_scope, seed_episode

pytestmark = pytest.mark.db


def _seed_scope(db: Database, *, cancelled: bool = False, episode_cancelled: bool = False):
    season_id = uuid.uuid4()
    with db.transaction() as tx:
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
            "season_tracks",
            {
                "id": uuid.uuid4(),
                "season_id": season_id,
                "planning_state": "PLANNED",
                "release_state": "NOT_SCHEDULED",
                "cancelled_at": datetime.now(UTC) if cancelled else None,
            },
        )
        episode_id = seed_episode(tx, season_id)
        insert_row(
            tx,
            "episode_tracks",
            {
                "id": uuid.uuid4(),
                "episode_id": episode_id,
                "production_state": "PLANNED",
                "release_state": "UNSCHEDULED",
                "cancelled_at": datetime.now(UTC) if episode_cancelled else None,
            },
        )
    return season_id, episode_id


def _job(
    db: Database,
    season_id: UUID,
    *,
    status: str = "RETRY_WAIT",
    defer_reason: str | None = "QUOTA_5H",
    track: str = "planning",
    episode_id: UUID | None = None,
    extension_id: UUID | None = None,
    logical_work_id: str | None = None,
    replaces_job_id: UUID | None = None,
    fence: int = 0,
) -> UUID:
    job_id = uuid.uuid4()
    if logical_work_id is None:
        logical_work_id = f"work-{uuid.uuid4().hex[:8]}"  # 0031: track set <=> logical work set
    payload: dict[str, Any] = {"expected_content_revision": fence}
    with db.transaction() as tx:
        insert_row(
            tx,
            "jobs",
            {
                "id": job_id,
                "job_type": "story.compile_season",
                "queue": "production",
                "semantic_key": f"wait:{uuid.uuid4().hex}",
                "input_hash": canonical_hash(payload),
                "input": payload,
                "status": status,
                "defer_reason": defer_reason,
                "season_id": season_id,
                "episode_id": episode_id,
                "track": track,
                "extension_id": extension_id,
                "logical_work_id": logical_work_id,
                "replaces_job_id": replaces_job_id,
            },
        )
    return job_id


def _operation(db: Database, job_id: UUID, *, state: str = "UNKNOWN") -> UUID:
    operation_id = uuid.uuid4()
    with db.transaction() as tx:
        insert_row(
            tx,
            "provider_operations",
            {
                "id": operation_id,
                "provider": "fake",
                "operation_kind": "publish.poll_status",  # unmetered: no reservation linkage required
                "client_token": f"tok-{uuid.uuid4().hex}",
                "request_hash": uuid.uuid4().hex + uuid.uuid4().hex,
                "job_id": job_id,
                "state": state,
                "deadline_at": datetime.now(UTC) + timedelta(hours=1),
            },
        )
    return operation_id


def _owner_session(db: Database):
    from microdrama.testing.seed import seed_human_session, seed_owner

    with db.transaction() as tx:
        owner = seed_owner(tx)
        session = seed_human_session(tx, owner)
    return owner, session


def _waits(db: Database, season_id: UUID, track: str = "planning") -> list[dict[str, Any]]:
    with db.transaction(readonly=True) as tx:
        return track_waits(tx, season_id=season_id, track=track)


def test_concurrent_waits_show_together(db: Database) -> None:
    season_id, _ = _seed_scope(db)
    quota = _job(db, season_id, defer_reason="QUOTA_5H")
    op_job = _job(db, season_id, status="SUCCEEDED", defer_reason=None)
    operation = _operation(db, op_job, state="UNKNOWN")
    rows = _waits(db, season_id)
    kinds = {(r["wait_kind"], r["job_id"], r["operation_id"]) for r in rows}
    assert ("WAITING_QUOTA", quota, None) in kinds
    assert (
        "BLOCKED_RECONCILE",
        None,
        operation,
    ) in kinds  # N1-11: operation rows carry the operation id only
    quota_row = next(r for r in rows if r["job_id"] == quota)
    assert quota_row["cause"] == "QUOTA_5H" and quota_row["dismissed"] is False
    op_row = next(r for r in rows if r["operation_id"] == operation)
    assert op_row["display_job_id"] == op_job  # job context derived, never stored


@pytest.mark.parametrize(
    ("reason", "kind"),
    [
        ("QUOTA_5H", "WAITING_QUOTA"),
        ("PACE_WEEK", "WAITING_QUOTA"),
        ("QUOTA_UNREADABLE", "WAITING_QUOTA"),
        ("CONCURRENCY", "WAITING_QUOTA"),
        ("BUDGET", "WAITING_BUDGET"),
        ("GATEWAY_UNAVAILABLE", "WAITING_PROVIDER"),
        ("PROVIDER_RATE_LIMITED", "WAITING_PROVIDER"),
        ("RATE_LIMITED", "WAITING_PROVIDER"),
    ],
)
def test_every_quota_reason_maps(db: Database, reason: str, kind: str) -> None:
    season_id, _ = _seed_scope(db)
    job = _job(db, season_id, defer_reason=reason)
    rows = _waits(db, season_id)
    assert [(r["wait_kind"], r["job_id"]) for r in rows] == [(kind, job)]


def test_null_defer_reason_projects_no_wait(db: Database) -> None:
    season_id, _ = _seed_scope(db)
    _job(db, season_id, defer_reason=None)  # an ordinary bounded transport retry
    assert _waits(db, season_id) == []


def test_one_job_resuming_clears_only_its_own_row(db: Database) -> None:
    season_id, _ = _seed_scope(db)
    first = _job(db, season_id, defer_reason="QUOTA_5H")
    second = _job(db, season_id, defer_reason="BUDGET")
    assert len(_waits(db, season_id)) == 2
    with db.transaction() as tx:
        tx.execute(
            "UPDATE jobs SET status = 'SUCCEEDED', defer_reason = NULL WHERE id = %s", (first,)
        )
    rows = _waits(db, season_id)
    assert [(r["job_id"], r["wait_kind"]) for r in rows] == [(second, "WAITING_BUDGET")]


def test_failed_blocks_until_a_validated_replacement_succeeds(db: Database) -> None:
    season_id, _ = _seed_scope(db)
    failed = _job(
        db, season_id, status="FAILED", defer_reason=None, logical_work_id="work-9", fence=2
    )
    assert [r["cause"] for r in _waits(db, season_id)] == ["failed_terminal"]
    # A STALE success (below the failed job's fence) does not clear it.
    stale = _job(
        db,
        season_id,
        status="SUCCEEDED",
        defer_reason=None,
        logical_work_id="work-9",
        replaces_job_id=failed,
        fence=1,
    )
    assert [r["cause"] for r in _waits(db, season_id)] == ["failed_terminal"]
    # A current-armed success clears it through the validated link.
    _job(
        db,
        season_id,
        status="SUCCEEDED",
        defer_reason=None,
        logical_work_id="work-9",
        replaces_job_id=stale,
        fence=2,
    )
    assert _waits(db, season_id) == []


def test_chained_replacements_resolve(db: Database) -> None:
    season_id, _ = _seed_scope(db)
    failed = _job(
        db, season_id, status="FAILED", defer_reason=None, logical_work_id="work-c", fence=3
    )
    link1 = _job(
        db,
        season_id,
        status="FAILED",
        defer_reason=None,
        logical_work_id="work-c",
        replaces_job_id=failed,
        fence=3,
    )
    link2 = _job(
        db,
        season_id,
        status="SUCCEEDED",
        defer_reason=None,
        logical_work_id="work-c",
        replaces_job_id=link1,
        fence=3,
    )
    del link2
    assert _waits(db, season_id) == []  # the recursive chain reaches the success


def test_extension_jobs_use_the_extension_fence(db: Database) -> None:
    season_id, _ = _seed_scope(db)
    with db.transaction() as tx:
        extension_id = uuid.uuid4()
        insert_row(
            tx,
            "season_extensions",
            {
                "id": extension_id,
                "season_id": season_id,
                "planning_state": "PLANNED",
                "episode_start": 2,
                "episode_end": 4,
                "content_revision": 5,
            },
        )
    current = _job(db, season_id, extension_id=extension_id, fence=5)
    _job(db, season_id, extension_id=extension_id, fence=2)  # below the fence
    rows = _waits(db, season_id)
    quota_jobs = [r["job_id"] for r in rows if r["wait_kind"] == "WAITING_QUOTA"]
    assert quota_jobs == [current]  # the stale job is not current authority — no wait


def test_operation_dismissals_are_canonical(db: Database) -> None:
    season_id, _ = _seed_scope(db)
    op_job = _job(db, season_id, status="SUCCEEDED", defer_reason=None)
    operation = _operation(db, op_job, state="UNKNOWN")
    owner, session = _owner_session(db)
    # A STORED job context on an operation dismissal is refused by the CHECK (N1R-6).
    with pytest.raises(Conflict), db.transaction() as tx:
        insert_row(
            tx,
            "alert_dismissals",
            {
                "id": uuid.uuid4(),
                "season_id": season_id,
                "track": "planning",
                "alert_kind": "BLOCKED_RECONCILE",
                "subject_job_id": op_job,
                "subject_operation_id": operation,
                "actor_owner_id": owner,
                "actor_session_id": session,
            },
        )
    # The writer drops any supplied context — the canonical dismissal works and marks
    # dismissed only (AR-4).
    with db.transaction() as tx:
        dismiss_alert(
            tx,
            season_id=season_id,
            track="planning",
            alert_kind="BLOCKED_RECONCILE",
            actor_owner_id=owner,
            actor_session_id=session,
            subject_job_id=op_job,
            subject_operation_id=operation,  # job context dropped
        )
    rows = _waits(db, season_id)
    assert [r["dismissed"] for r in rows if r["operation_id"] == operation] == [True]
    with db.transaction(readonly=True) as tx:
        assert (
            tx.fetchval(
                "SELECT count(*) FROM alert_dismissals WHERE subject_operation_id = %s "
                "AND subject_job_id IS NOT NULL",
                (operation,),
            )
            == 0
        )


def test_scope_level_dismissal_and_idempotency(db: Database) -> None:
    """OQ-4/N1-11: a SCOPE dismissal (both subjects NULL) hides the scope's own alerts
    (the CANCELLED wait), never a job's."""
    season_id, _ = _seed_scope(db, cancelled=True)
    _job(db, season_id, defer_reason="BUDGET")
    owner, session = _owner_session(db)
    with db.transaction() as tx:
        first = dismiss_alert(
            tx,
            season_id=season_id,
            track="planning",
            alert_kind="CANCELLED",
            actor_owner_id=owner,
            actor_session_id=session,
        )
        second = dismiss_alert(
            tx,
            season_id=season_id,
            track="planning",
            alert_kind="CANCELLED",
            actor_owner_id=owner,
            actor_session_id=session,
        )
    assert first == second  # idempotent per subject
    rows = _waits(db, season_id)
    by_kind = {(r["wait_kind"], r["job_id"] is None): r["dismissed"] for r in rows}
    assert by_kind[("CANCELLED", True)] is True  # the scope wait is dismissed
    assert by_kind[("WAITING_BUDGET", False)] is False  # the job wait is not


def test_needs_reconciliation_and_unknown_ops_block_cancelled_jobs(db: Database) -> None:
    season_id, _ = _seed_scope(db)
    reconcile = _job(db, season_id, status="NEEDS_RECONCILIATION", defer_reason=None)
    cancelled = _job(db, season_id, status="CANCELLED", defer_reason=None)
    operation = _operation(db, cancelled, state="PENDING_SUBMIT")
    rows = _waits(db, season_id)
    keys = {(r["job_id"], r["operation_id"], r["cause"]) for r in rows}
    assert (reconcile, None, "needs_reconciliation") in keys
    assert (None, operation, "operation_unresolved") in keys  # even for a CANCELLED job


def test_cancelled_tracks_surface_the_cancelled_wait(db: Database) -> None:
    season_id, _ = _seed_scope(db, cancelled=True)
    rows = _waits(db, season_id, track="planning")
    assert [(r["wait_kind"], r["cause"]) for r in rows] == [("CANCELLED", "season_cancelled")]

    season2, _ = _seed_scope(db, episode_cancelled=True)
    production = _waits(db, season2, track="production")
    release = _waits(db, season2, track="release")
    assert [(r["wait_kind"], r["cause"]) for r in production] == [
        ("CANCELLED", "episode_cancelled")
    ]
    assert [(r["wait_kind"], r["cause"]) for r in release] == [("CANCELLED", "episode_cancelled")]

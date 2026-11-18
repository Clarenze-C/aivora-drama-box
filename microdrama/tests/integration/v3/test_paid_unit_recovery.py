"""A-T18 / V3-AT-20 (A3 §9): paid-unit recovery through real process deaths.

A generic paid unit (reserve → fenced `begin_v3` → submit → poll → collect →
settle → finish) runs as a test-registered V3-era job type in REAL worker
children booted through the §5.1 bootstrap (the deployment DECLARES the type
in ``v3_job_types``; A1 §7 still refuses every undeclared v3-workflow job).
The fake generation provider's journal is the ``domain_events`` table
(append-only, in the shared test database), so submit counts and results
survive child death and decide recovery: the durable operation plus journal
evidence — never the stable client token alone — admits exactly one submit
(N3-10).
"""

from __future__ import annotations

import os
import subprocess
import sys
import time
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID, uuid5

import pytest

from microdrama.contracts.enums import JobStatus
from microdrama.persistence.db import Database, insert_row
from microdrama.testing import worker_children
from microdrama.testing.seed import canonical_hash, season_scope

pytestmark = pytest.mark.db

_SRC = str(Path(__file__).resolve().parents[3] / "src")
_WORKER = [sys.executable, "-m", "microdrama.api.worker"]
_FACTORY_REF = "microdrama.testing.worker_children:factory"
PAID_UNIT = "at18.paid.unit"
NS = uuid.UUID("a7180000-0000-4000-8000-000000000018")


@pytest.fixture
def world(db: Database, offline_settings, tmp_path):
    from microdrama.pipeline.world import build_pipeline_world

    worker_children.install_test_job_types()
    return build_pipeline_world(offline_settings, db)


def _seed_paid_scope(db: Database, world) -> dict:
    """A v1-workflow season WITH tracks + the A2 budget scaffold the paid unit
    reserves against (episode account parented, GPU category, step_06)."""
    from microdrama.contracts.enums import BudgetCategory

    principal = world.human_owner(f"at18-owner-{uuid.uuid4().hex[:6]}", "pw-at18-01-x")
    with world.db.transaction(readonly=True) as tx:
        owner = tx.fetchone(
            "SELECT owner_id FROM human_sessions WHERE id = %s", (principal.session_id,)
        )["owner_id"]
    with db.transaction() as tx:
        season_id = uuid.uuid4()
        episode_id = uuid.uuid4()
        insert_row(
            tx,
            "seasons",
            {
                "id": season_id,
                "state": "PROPOSED",
                "title_th": "at18",
                "title_en": "at18",
                "approved_scope_hash": canonical_hash(season_scope()),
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
            },
        )
        insert_row(
            tx,
            "episodes",
            {
                "id": episode_id,
                "season_id": season_id,
                "episode_number": 1,
                "state": "PLANNED",
                "approved_scope_hash": canonical_hash(season_scope()),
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
        tx.execute(
            "INSERT INTO season_budget_mutex (season_id) VALUES (%s) ON CONFLICT DO NOTHING",
            (season_id,),
        )
        season_account = uuid.uuid4()
        insert_row(
            tx,
            "budget_accounts",
            {
                "id": season_account,
                "scope_kind": "SEASON",
                "season_id": season_id,
                "cap_micro_usd": 100_000_000,
            },
        )
        for category in BudgetCategory:
            insert_row(
                tx,
                "budget_category_allocations",
                {
                    "account_id": season_account,
                    "category": category.value,
                    "allocated_micro_usd": 0,
                },
            )
        account_id = uuid.uuid4()
        insert_row(
            tx,
            "budget_accounts",
            {
                "id": account_id,
                "scope_kind": "EPISODE",
                "season_id": season_id,
                "episode_id": episode_id,
                "parent_account_id": season_account,
                "cap_micro_usd": 10_000_000,
            },
        )
        for category in BudgetCategory:
            insert_row(
                tx,
                "budget_category_allocations",
                {
                    "account_id": account_id,
                    "category": category.value,
                    "allocated_micro_usd": 2_000_000
                    if category is BudgetCategory.GPU_GENERATION
                    else 0,
                },
            )
        tx.execute(
            "INSERT INTO budget_steps (season_id, step_key, cap_micro_usd) VALUES "
            "(%s, 'step_06', 10000000), (%s, 'episode_production', 100000000) "
            "ON CONFLICT DO NOTHING",
            (season_id, season_id),
        )
    return {"season_id": season_id, "episode_id": episode_id, "account_id": account_id}


def _enqueue_unit(db: Database, world, scope: dict, *, key: str) -> UUID:
    from microdrama.contracts.v3 import V3ScopedStepInput

    with db.transaction() as tx:
        return world.jobs.enqueue(
            tx,
            job_type=PAID_UNIT,
            semantic_key=key,
            payload=V3ScopedStepInput(
                season_id=scope["season_id"],
                episode_id=scope["episode_id"],
                track="production",
                expected_content_revision=0,
            ),
            season_id=scope["season_id"],
            episode_id=scope["episode_id"],
            track="production",
            logical_work_id=key,
        ).job_id


def _child_env(dsn: str, store_root: str, **extra: str) -> dict:
    env = {
        "PATH": os.environ.get("PATH", ""),
        "PYTHONPATH": _SRC,
        "MICRODRAMA_DATABASE_URL": dsn,
        "MICRODRAMA_SKIP_MIGRATE": "1",
        "MICRODRAMA_OBJECT_STORE_ROOT": store_root,
        "MICRODRAMA_TEST_WORKER_WORLD": _FACTORY_REF,
    }
    env.update(extra)
    return env


def _boot(dsn, store_root, *argv, env_extra=None) -> subprocess.Popen:
    return subprocess.Popen(  # noqa: S603 - fixed argv, test-owned interpreter
        _WORKER + list(argv),
        env=_child_env(dsn, store_root, **(env_extra or {})),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )


def _job(db: Database, job_id: UUID) -> dict:
    with db.transaction(readonly=True) as tx:
        return tx.fetchone(
            "SELECT status, outcome, error_code, lease_owner, attempt FROM jobs WHERE id = %s",
            (job_id,),
        )


def _op(db: Database, job_id: UUID) -> dict:
    with db.transaction(readonly=True) as tx:
        return tx.fetchone(
            "SELECT id, state, attempt, external_id, reservation_id, client_token "
            "FROM provider_operations "
            "WHERE job_id = %s ORDER BY created_at LIMIT 1",
            (job_id,),
        )


def _journal(db: Database, job_id: UUID) -> list[dict]:
    """The durable provider journal for this unit's client token."""
    with db.transaction(readonly=True) as tx:
        rows = tx.fetchall(
            "SELECT event_type, payload FROM domain_events WHERE aggregate_type = 'fake_generation' "
            "AND aggregate_id = %s ORDER BY sequence",
            (uuid5(NS, f"gen:at18:{job_id}"),),
        )
    return [{"event": r["event_type"], **r["payload"]} for r in rows]


def _submits(db: Database, job_id: UUID) -> int:
    return sum(1 for e in _journal(db, job_id) if e["event"] == "gen.submitted")


def _wait_status(db, job_id, status: JobStatus, *, timeout: float = 45.0) -> None:
    start = time.monotonic()
    while time.monotonic() - start < timeout:
        if _job(db, job_id)["status"] == status.value:
            return
        time.sleep(0.25)
    raise AssertionError(f"job {job_id} never reached {status.value}: {_job(db, job_id)}")


def _force_requeue(db: Database, world, job_id: UUID, *, expect: JobStatus) -> None:
    """requeue_expired semantics under the parent's forced clock — no lease
    revival. An operation still in flight quarantines the job
    (NEEDS_RECONCILIATION, the frozen rule); a terminal operation returns it
    QUEUED for a fresh claim."""
    moved = world.jobs.requeue_expired(now=datetime.now(UTC) + timedelta(hours=1))
    assert moved >= 1
    row = _job(db, job_id)
    assert row["status"] == expect.value, row
    if expect is JobStatus.QUEUED:
        assert row["lease_owner"] is None  # never revived RUNNING


def _resume_inprocess(db: Database, world, job_id: UUID, *, worker="w-at18-resume") -> None:
    """The operator's RESUME (current scope) re-leases the quarantined unit to
    an explicit worker; the resumed handler completes it under that lease —
    journal evidence decides, never a blind resubmit."""
    world.jobs.resolve_reconciliation(
        job_id,
        actor=_operator(world),
        resolution="RESUME",
        evidence="operator resume after a real child death",
        worker_id=worker,
        lease_ms=600_000,
    )
    handler = worker_children.paid_unit_step(world)
    outcome = handler(world.jobs.context(world.jobs.get(job_id), worker))
    world.jobs.finish(job_id, worker_id=worker, outcome=outcome)  # the runtime's close
    _wait_status(db, job_id, JobStatus.SUCCEEDED)


def _kill(*procs: subprocess.Popen) -> None:
    for proc in procs:
        if proc.poll() is None:
            proc.kill()
    for proc in procs:
        proc.wait(timeout=15)


def _reservation(db: Database, op: dict) -> dict:
    with db.transaction(readonly=True) as tx:
        return tx.fetchone(
            "SELECT state, reserved_micro_usd, settled_micro_usd FROM reservations WHERE id = %s",
            (op["reservation_id"],),
        )


def _operator(world):  # noqa: ANN001
    from microdrama.contracts.principals import Principal, PrincipalKind

    return Principal(principal_id="svc:at18-operator", kind=PrincipalKind.SCHEDULER)


def _run_recovery_child(
    db_dsn, tmp_path, db, world, job_id: UUID, *, name="w-at18-recovery", env_extra=None
) -> None:
    """A replacement worker: claims the requeued unit and drives it to the end."""
    child = _boot(
        db_dsn,
        str(tmp_path / "store"),
        "--queues",
        "production",
        "--name",
        name,
        "--once",
        env_extra=env_extra,
    )
    try:
        out, err = child.communicate(timeout=90)
        assert child.returncode == 0, (out, err)
    finally:
        _kill(child)
    _wait_status(db, job_id, JobStatus.SUCCEEDED)


# --- the four crash boundaries (real child deaths) --------------------------------------------


def test_at18_boundary1_zero_submits_recovery_admits_exactly_one(
    db_dsn, db, world, tmp_path
) -> None:
    """Crash (os._exit) after the intent/begin commit, before submit: the journal
    proves ZERO submits; recovery reconciles the durable PENDING_SUBMIT against
    the provider's not-found evidence first, then admits exactly one submit."""
    scope = _seed_paid_scope(db, world)
    job_id = _enqueue_unit(db, world, scope, key="at18-b1")
    crashed = _boot(
        db_dsn,
        str(tmp_path / "store"),
        "--queues",
        "production",
        "--name",
        "w-at18-b1",
        env_extra={"MICRODRAMA_TEST_CRASH_AT": "begin"},
    )
    out, err = crashed.communicate(timeout=60)
    assert crashed.returncode != 0  # os._exit(1) inside the handler
    op = _op(db, job_id)
    assert op["state"] == "PENDING_SUBMIT"  # the durable intent committed
    assert _submits(db, job_id) == 0  # the journal proves zero submits
    # the in-flight PENDING_SUBMIT quarantines the expired job — never a blind requeue
    _force_requeue(db, world, job_id, expect=JobStatus.NEEDS_RECONCILIATION)
    _resume_inprocess(db, world, job_id)
    assert _submits(db, job_id) == 1  # exactly one admitted submit
    op = _op(db, job_id)
    assert op["state"] == "SUCCEEDED" and op["external_id"]
    reservation = _reservation(db, op)
    assert reservation["state"] == "SETTLED" and reservation["settled_micro_usd"] > 0


def test_at18_boundary2_sigkill_after_accept_never_resubmits(db_dsn, db, world, tmp_path) -> None:
    """SIGKILL from the parent after the provider accepted, before
    record_result(SUBMITTED): exactly one accepted submission existed and the
    durable operation + journal evidence decide recovery — no blind resubmit."""
    scope = _seed_paid_scope(db, world)
    job_id = _enqueue_unit(db, world, scope, key="at18-b2")
    parked = _boot(
        db_dsn,
        str(tmp_path / "store"),
        "--queues",
        "production",
        "--name",
        "w-at18-b2",
        env_extra={"MICRODRAMA_TEST_PARK_AT": "accept", "MICRODRAMA_TEST_PARK_SECONDS": "30"},
    )
    try:
        deadline = time.monotonic() + 30.0
        while time.monotonic() < deadline and _submits(db, job_id) == 0:
            time.sleep(0.25)
        assert _submits(db, job_id) == 1  # the provider accepted (durable journal)
        assert _op(db, job_id)["state"] == "PENDING_SUBMIT"  # not yet recorded
        parked.kill()  # SIGKILL from the parent, mid-park
        parked.wait(timeout=15)
    finally:
        _kill(parked)
    _force_requeue(db, world, job_id, expect=JobStatus.NEEDS_RECONCILIATION)
    _resume_inprocess(db, world, job_id)
    assert _submits(db, job_id) == 1  # adopted from evidence, never a second submit
    assert _op(db, job_id)["state"] == "SUCCEEDED"


def test_at18_boundary3_result_recorded_settlement_rederived_once(
    db_dsn, db, world, tmp_path
) -> None:
    """Crash after the result (SUCCEEDED) was recorded, before the receipt and
    settle: the replacement's collect re-derives the settlement exactly once."""
    scope = _seed_paid_scope(db, world)
    job_id = _enqueue_unit(db, world, scope, key="at18-b3")
    crashed = _boot(
        db_dsn,
        str(tmp_path / "store"),
        "--queues",
        "production",
        "--name",
        "w-at18-b3",
        env_extra={"MICRODRAMA_TEST_CRASH_AT": "result"},
    )
    out, _err = crashed.communicate(timeout=60)
    assert crashed.returncode != 0
    assert _op(db, job_id)["state"] == "SUCCEEDED"  # the result committed
    assert _reservation(db, _op(db, job_id))["state"] == "ACTIVE"  # settle never ran
    _force_requeue(db, world, job_id, expect=JobStatus.QUEUED)
    _run_recovery_child(db_dsn, tmp_path, db, world, job_id)
    with db.transaction(readonly=True) as tx:
        charges = tx.fetchval(
            "SELECT count(*) FROM charges c JOIN reservations r ON r.id = c.reservation_id "
            "WHERE r.id = %s",
            (_op(db, job_id)["reservation_id"],),
        )
    assert charges == 1  # exactly-once settlement on the canonical receipt
    assert _reservation(db, _op(db, job_id))["state"] == "SETTLED"


def test_at18_boundary4_collect_committed_replay_never_reinstalls(
    db_dsn, db, world, tmp_path
) -> None:
    """Crash after the receipt/collect commit, before job finish: the replay
    collect skips the terminal record, never re-installs, settle stays
    exactly-once, and the replacement finishes the unit."""
    scope = _seed_paid_scope(db, world)
    job_id = _enqueue_unit(db, world, scope, key="at18-b4")
    crashed = _boot(
        db_dsn,
        str(tmp_path / "store"),
        "--queues",
        "production",
        "--name",
        "w-at18-b4",
        env_extra={"MICRODRAMA_TEST_CRASH_AT": "collect"},
    )
    out, _err = crashed.communicate(timeout=60)
    assert crashed.returncode != 0
    op = _op(db, job_id)
    assert op["state"] == "SUCCEEDED"
    with db.transaction(readonly=True) as tx:
        accepted = tx.fetchval(
            "SELECT count(*) FROM assets WHERE episode_id = %s AND state = 'ACCEPTED'",
            (scope["episode_id"],),
        )
    assert accepted == 1  # the collect committed (installed exactly once)
    _force_requeue(db, world, job_id, expect=JobStatus.QUEUED)
    _run_recovery_child(db_dsn, tmp_path, db, world, job_id)
    with db.transaction(readonly=True) as tx:
        accepted = tx.fetchval(
            "SELECT count(*) FROM assets WHERE episode_id = %s AND state = 'ACCEPTED'",
            (scope["episode_id"],),
        )
        charges = tx.fetchval(
            "SELECT count(*) FROM charges c JOIN reservations r ON r.id = c.reservation_id "
            "WHERE r.id = %s",
            (_op(db, job_id)["reservation_id"],),
        )
    assert accepted == 1  # the replay never re-installs
    assert charges == 1  # the settlement stayed exactly-once


def test_at18_unknown_without_external_id_stays_unknown_exposure_held(
    db_dsn, db, world, tmp_path
) -> None:
    """An ambiguous submit the provider never journaled: the operation records
    UNKNOWN without an external id and stays UNKNOWN for the operator — no
    resubmit, exposure (the reservation) held."""
    scope = _seed_paid_scope(db, world)
    job_id = _enqueue_unit(db, world, scope, key="at18-unknown")
    child = _boot(
        db_dsn,
        str(tmp_path / "store"),
        "--queues",
        "production",
        "--name",
        "w-at18-unk",
        "--once",
        env_extra={"MICRODRAMA_TEST_SCENARIO": "unknown"},
    )
    out, err = child.communicate(timeout=90)
    assert child.returncode == 0, (out, err)  # the signal arm handled it cleanly
    _wait_status(db, job_id, JobStatus.NEEDS_RECONCILIATION)
    op = _op(db, job_id)
    assert op["state"] == "UNKNOWN" and not op["external_id"]
    assert _reservation(db, op)["state"] == "ACTIVE"  # exposure held
    assert _submits(db, job_id) == 0
    # the operator's re-run does NOT resubmit: UNKNOWN is not NOT_FOUND
    world.jobs.resolve_reconciliation(
        job_id,
        actor=_operator(world),
        resolution="RESUME",
        evidence="operator resumes for the journal check",
        worker_id="w-at18-unk-2",
        lease_ms=60_000,
    )
    child2 = _boot(
        db_dsn,
        str(tmp_path / "store"),
        "--queues",
        "production",
        "--name",
        "w-at18-unk-2",
        "--once",
        env_extra={"MICRODRAMA_TEST_SCENARIO": "unknown"},
    )
    try:
        out2, err2 = child2.communicate(timeout=90)
        assert child2.returncode == 0, (out2, err2)
    finally:
        _kill(child2)
    assert _submits(db, job_id) == 0  # never a blind resubmit
    assert _op(db, job_id)["state"] == "UNKNOWN"


def test_at18_cancel_plus_late_success_settles_through_41(db, world) -> None:
    """cancel_in mid-flight, the provider completes afterwards: §4.1 adopts —
    the job stays CANCELLED with settled_after_cancel, the operation settles to
    its true state, money is accounted, evidence recorded, and the exposure is
    never released before settlement."""

    scope = _seed_paid_scope(db, world)
    job_id = _enqueue_unit(db, world, scope, key="at18-cancel")
    # the paid unit driven in-process to its SUBMITTED operation (parked there)
    unit = worker_children.paid_unit_step(world, park_at="submitted", park_seconds=0)
    claimed = world.jobs.claim("production", worker_id="w-at18-cancel", lease_ms=300_000)
    assert claimed is not None and claimed.id == job_id
    context = world.jobs.context(claimed, "w-at18-cancel")
    with pytest.raises(worker_children.ParkPoint):
        unit(context)  # parked right after record_result(SUBMITTED)
    op = _op(db, job_id)
    assert op["state"] == "SUBMITTED"
    reservation_before = _reservation(db, op)
    assert reservation_before["state"] == "ACTIVE"
    # the cancellation wins mid-flight
    world.jobs.cancel(job_id, reason="at18 cancel mid-flight")
    assert _job(db, job_id)["status"] == JobStatus.CANCELLED.value
    # the exposure is never released before settlement
    assert _reservation(db, op)["state"] == "ACTIVE"
    # the provider completes afterwards; §4.1 adopts through the AUTHORISED
    # settlement arm (never the collector's installation): the operation
    # settles to its true state with evidence, the job STAYS CANCELLED
    provider = worker_children.JournalGenerationProvider(
        world.db, scenario="normal", clock=world.fakes.clock.now
    )
    succeeded = provider.status(op_row=op)
    with db.transaction() as tx:
        resolved = world.jobs.settle_cancelled_operations(
            tx,
            job_id=job_id,
            results=[succeeded],
            actor=_operator(world),
            evidence="the provider completed after the mid-flight cancellation",
            artifact_refs_by_operation={
                op["id"]: [
                    {
                        "kind": "provider_output",
                        "id": output.provider_ref,
                        "object_key": output.provider_ref,
                        "sha256": output.sha256,
                    }
                    for output in succeeded.outputs
                ]
            },
        )
    assert resolved.status is JobStatus.CANCELLED  # stays CANCELLED
    assert resolved.outcome["settled_after_cancel"]["states"] == ["SUCCEEDED"]
    with db.transaction(readonly=True) as tx:
        evidence = tx.fetchval(
            "SELECT count(*) FROM stale_artifacts WHERE job_id = %s "
            "AND reason = 'cancelled_operation_result'",
            (job_id,),
        )
        operation_state = tx.fetchval(
            "SELECT state FROM provider_operations WHERE id = %s", (op["id"],)
        )
    assert evidence == 1
    assert operation_state == "SUCCEEDED"  # its true state
    assert _reservation(db, op)["state"] == "ACTIVE"  # still held until the money
    # money accounted AFTER the settlement commit (LO-2) — exposure closed then
    worker_children.settle_usage(world, {"receipt": (succeeded.usage or [None])[0]})()
    assert _reservation(db, op)["state"] == "SETTLED"

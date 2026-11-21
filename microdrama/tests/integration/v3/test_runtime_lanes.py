"""A-T8 (A3 §5/§9): per-queue workers, the name lock (N3-9) and the incarnation
fence (N3R3-3), with real worker subprocesses.

Subprocess cases boot through the §5.1 test-only child bootstrap
(``MICRODRAMA_TEST_WORKER_WORLD`` → ``microdrama.testing.worker_children``):
children run the real CLI parsing, name lock, runtime loop, janitor and SIGTERM
handling against the shared test database. The A0 signal translations
(N3-10/N3R3-4) run in-process (the runtime arms themselves)."""

from __future__ import annotations

import json
import os
import signal
import subprocess
import sys
import time
import uuid
from pathlib import Path
from uuid import UUID

import pytest

from microdrama.contracts.enums import DeferReason, JobStatus, QueueName
from microdrama.persistence.db import Database
from microdrama.testing import worker_children

pytestmark = pytest.mark.db

_SRC = str(Path(__file__).resolve().parents[3] / "src")
_WORKER = [sys.executable, "-m", "microdrama.api.worker"]
_FACTORY_REF = "microdrama.testing.worker_children:factory"
_LOCK_APP_NAME = "md-worker-name-lock:"


@pytest.fixture
def world(db: Database, offline_settings, tmp_path):
    from microdrama.pipeline.world import build_pipeline_world

    worker_children.install_test_job_types()
    return build_pipeline_world(offline_settings, db)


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


def _boot(dsn: str, store_root: str, *argv: str, env_extra: dict | None = None) -> subprocess.Popen:
    return subprocess.Popen(  # noqa: S603 - fixed argv, test-owned interpreter
        _WORKER + list(argv),
        env=_child_env(dsn, store_root, **(env_extra or {})),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )


def _enqueue(db: Database, world, job_type: str, *, key: str, note: str = "x") -> UUID:
    with db.transaction() as tx:
        return world.jobs.enqueue(
            tx,
            job_type=job_type,
            semantic_key=key,
            payload=worker_children.TestStepInput(note=note),
        ).job_id


def _job(db: Database, job_id: UUID) -> dict:
    with db.transaction(readonly=True) as tx:
        return tx.fetchone(
            "SELECT status, outcome, error_code, lease_owner, external_id, defer_reason, "
            "attempt FROM jobs WHERE id = %s",
            (job_id,),
        )


def _wait_status(db: Database, job_id: UUID, status: JobStatus, *, timeout: float = 30.0) -> float:
    start = time.monotonic()
    while time.monotonic() - start < timeout:
        if _job(db, job_id)["status"] == status.value:
            return time.monotonic() - start
        time.sleep(0.2)
    raise AssertionError(f"job {job_id} never reached {status.value}: {_job(db, job_id)}")


def _kill(*procs: subprocess.Popen) -> None:
    for proc in procs:
        if proc.poll() is None:
            proc.kill()
    for proc in procs:
        proc.wait(timeout=15)


def _claimed_by(db: Database, job_id: UUID) -> str:
    """The lease identity that claimed the job (read from the durable event —
    ``lease_owner`` is cleared when the job finishes)."""
    with db.transaction(readonly=True) as tx:
        payload = tx.fetchval(
            "SELECT payload FROM domain_events WHERE aggregate_type = 'job' "
            "AND aggregate_id = %s AND event_type = 'job.claimed'",
            (job_id,),
        )
    assert payload is not None, f"job {job_id} was never claimed"
    return payload["worker_id"]


# --- per-queue isolation (§5.1, the A-T8 acceptance core) ------------------------------------


def test_at8_isolation_two_processes_serve_their_own_queues(db_dsn, db, world, tmp_path) -> None:
    """A production handler sleeping 60 s cannot delay a publication job that is
    due now: a separate ``--queues publication`` process completes it in
    seconds, while the production job is still RUNNING inside its sleeper."""
    sleep_job = _enqueue(db, world, "at8.sleep.production", key="at8-iso-sleep")
    pub_job = _enqueue(db, world, "at8.ok.publication", key="at8-iso-pub")
    prod = _boot(
        db_dsn,
        str(tmp_path / "store"),
        "--queues",
        "production",
        "--name",
        "w-prod",
        env_extra={"MICRODRAMA_TEST_WORKER_SLEEP_MS": "60000"},
    )
    pub = _boot(db_dsn, str(tmp_path / "store"), "--queues", "publication", "--name", "w-pub")
    try:
        # the startup barrier (C4/#467, card #423): the production worker must
        # have CLAIMED its sleeper before anything is asserted — normal process
        # scheduling can leave the job QUEUED while the publication job has
        # already succeeded, which made these assertions flake under CPU load.
        # The claim (a durable job.claimed event with the lease taken) is the
        # signal the test actually depends on, not the process boot.
        _wait_status(db, sleep_job, JobStatus.RUNNING)
        elapsed = _wait_status(db, pub_job, JobStatus.SUCCEEDED, timeout=30.0)
        assert elapsed < 30.0  # ≪ the 60 s production handler
        assert _job(db, sleep_job)["status"] == JobStatus.RUNNING.value
        assert _job(db, sleep_job)["lease_owner"].startswith("w-prod#")  # the incarnation
        assert _claimed_by(db, pub_job).startswith("w-pub#")
    finally:
        _kill(prod, pub)


def test_at8_without_flags_serves_all_three_queues_as_today(db_dsn, db, world, tmp_path) -> None:
    jobs = [
        _enqueue(db, world, t, key=f"at8-all-{q}")
        for t, q in (
            ("at8.ok.production", "production"),
            ("at8.ok.publication", "publication"),
            ("at8.ok.community", "community"),
        )
    ]
    child = _boot(db_dsn, str(tmp_path / "store"), "--once")
    try:
        out, err = child.communicate(timeout=60)
    except subprocess.TimeoutExpired:  # pragma: no cover
        _kill(child)
        raise
    assert child.returncode == 0, (out, err)
    report = json.loads([line for line in out.splitlines() if line.strip()][-1])
    assert report["worker"] == "staging-worker"  # the no-flag V1 identity
    for job_id in jobs:
        assert _job(db, job_id)["status"] == JobStatus.SUCCEEDED.value
        assert _job(db, job_id)["lease_owner"] is None  # finished clears the lease


def test_at8_unknown_queue_name_exits_2(db_dsn, tmp_path) -> None:
    child = _boot(db_dsn, str(tmp_path / "store"), "--queues", "production,bogus")
    out, err = child.communicate(timeout=30)
    assert child.returncode == 2
    assert "bogus" in err


# --- the name lock (N3-9) ---------------------------------------------------------------------


def test_at8_duplicate_name_refused_and_replacement_starts_after_death(
    db_dsn,
    db,
    world,
    tmp_path,
) -> None:
    sleep_job = _enqueue(db, world, "at8.sleep.production", key="at8-dup-sleep")
    ok_job = _enqueue(db, world, "at8.ok.production", key="at8-dup-ok")
    first = _boot(
        db_dsn,
        str(tmp_path / "store"),
        "--queues",
        "production",
        "--name",
        "w-dup",
        env_extra={"MICRODRAMA_TEST_WORKER_SLEEP_MS": "60000"},
    )
    try:
        _wait_status(db, sleep_job, JobStatus.RUNNING)  # the first holds the name
        second = _boot(db_dsn, str(tmp_path / "store"), "--queues", "production", "--name", "w-dup")
        try:
            out, err = second.communicate(timeout=30)
            assert second.returncode == 2  # refused, naming the holder
            assert "w-dup" in err
        finally:
            _kill(second)
    finally:
        _kill(first)  # SIGKILL: the lock dies with the connection
    replacement = _boot(
        db_dsn, str(tmp_path / "store"), "--queues", "production", "--name", "w-dup", "--once"
    )
    out, err = replacement.communicate(timeout=60)
    assert replacement.returncode == 0, err
    assert _job(db, ok_job)["status"] == JobStatus.SUCCEEDED.value


# --- the incarnation fence (N3R3-3) ------------------------------------------------------------


def test_at8_incarnation_fence_old_process_exits_and_never_finishes_under_the_replacement(
    db_dsn,
    db,
    world,
    tmp_path,
) -> None:
    """The name-lock connection is terminated while the old process's handler is
    blocked: a same-name replacement acquires the name and claims work; the old
    process's guarded write fails the fence, it exits non-zero, and its job is
    never finished by it."""
    sleep_job = _enqueue(db, world, "at8.sleep.production", key="at8-fence-sleep")
    ok_job = _enqueue(db, world, "at8.ok.production", key="at8-fence-ok")
    old = _boot(
        db_dsn,
        str(tmp_path / "store"),
        "--queues",
        "production",
        "--name",
        "w-fence",
        env_extra={"MICRODRAMA_TEST_WORKER_SLEEP_MS": "8000"},
    )
    try:
        _wait_status(db, sleep_job, JobStatus.RUNNING)
        old_identity = _job(db, sleep_job)["lease_owner"]
        assert old_identity.startswith("w-fence#")  # the incarnation is recorded
        # drop the dedicated name-lock connection (the DB side of the fence)
        with db.transaction(readonly=True) as tx:
            pid = tx.fetchval(
                "SELECT pid FROM pg_stat_activity WHERE application_name = %s LIMIT 1",
                (_LOCK_APP_NAME + "w-fence",),
            )
        assert pid is not None, "the name-lock connection was not found"
        with db.transaction() as tx:
            tx.execute("SELECT pg_terminate_backend(%s)", (pid,))
        # the replacement acquires the freed name and claims the queued work
        replacement = _boot(
            db_dsn, str(tmp_path / "store"), "--queues", "production", "--name", "w-fence"
        )
        try:
            _wait_status(db, ok_job, JobStatus.SUCCEEDED, timeout=30.0)
            new_identity = _claimed_by(db, ok_job)
            assert new_identity.startswith("w-fence#") and new_identity != old_identity
            # the old process wakes, its finish fails the fence, it exits non-zero
            out, err = old.communicate(timeout=45)
            assert old.returncode != 0, out
            assert "w-fence" in err
            # never finished: the sleep job carries no outcome from the old process
            row = _job(db, sleep_job)
            assert row["status"] == JobStatus.RUNNING.value  # left for requeue_expired
            assert row["outcome"] is None
        finally:
            _kill(replacement)
    finally:
        _kill(old)


# --- the janitor from both processes (§5.1) ----------------------------------------------------


def test_at8_concurrent_janitor_sweeps_are_idempotent(db_dsn, db, world, tmp_path) -> None:
    job_id = _enqueue(db, world, "at8.ok.production", key="at8-janitor")
    world.jobs.claim("production", worker_id="at8-parent", lease_ms=1)  # expires at once
    one = _boot(db_dsn, str(tmp_path / "store"), "--janitor-only")
    two = _boot(db_dsn, str(tmp_path / "store"), "--janitor-only")
    out_one, _ = one.communicate(timeout=60)
    out_two, _ = two.communicate(timeout=60)
    assert one.returncode == 0, out_one
    assert two.returncode == 0, out_two
    row = _job(db, job_id)
    assert row["status"] == JobStatus.QUEUED.value  # requeued exactly once (SKIP LOCKED)
    with db.transaction(readonly=True) as tx:
        moves = tx.fetchval(
            "SELECT count(*) FROM domain_events WHERE aggregate_type = 'job' "
            "AND aggregate_id = %s AND event_type = 'job.queued'",
            (job_id,),
        )
    assert moves == 1  # one sweep moved it, the other saw nothing


# --- SIGTERM coverage (N3R3-4: graceful, distinct from forced death) ---------------------------


def test_at8_sigterm_lets_the_in_flight_handler_finish_cleanly(db_dsn, db, world, tmp_path) -> None:
    job_id = _enqueue(db, world, "at8.sleep.production", key="at8-term")
    child = _boot(
        db_dsn,
        str(tmp_path / "store"),
        "--queues",
        "production",
        "--name",
        "w-term",
        env_extra={"MICRODRAMA_TEST_WORKER_SLEEP_MS": "4000"},
    )
    try:
        _wait_status(db, job_id, JobStatus.RUNNING)
        child.send_signal(signal.SIGTERM)
        out, err = child.communicate(timeout=45)
        assert child.returncode == 0, err  # clean exit AFTER the handler completed
        assert _job(db, job_id)["status"] == JobStatus.SUCCEEDED.value
        assert _job(db, job_id)["outcome"]["kind"] == "SUCCEEDED"
    finally:
        _kill(child)


# --- the A0 signal translations (N3-10/N3R3-4), in-process -------------------------------------


def _signal_runtime(world, handler):  # noqa: ANN001
    from microdrama.workers.runtime import QueueSlots, WorkerDeployment

    deployment = WorkerDeployment(
        name="at8-signals",
        slots=(QueueSlots(QueueName.PRODUCTION, 1),),
        handlers={"at8.signal": handler},
    )
    return world.runtime_for(deployment)


def _register_signal_type() -> None:
    from microdrama.contracts.jobs import JobSpec
    from microdrama.core.jobs import JOB_SPECS_BY_TYPE

    if "at8.signal" not in JOB_SPECS_BY_TYPE:
        JOB_SPECS_BY_TYPE["at8.signal"] = JobSpec(
            "at8.signal",
            QueueName.PRODUCTION,
            "at8",
            worker_children.TestStepInput,
            False,
            description="A-T8 signal translation step",
        )


def _signal_job(db: Database, world, *, note: str) -> UUID:
    _register_signal_type()
    with db.transaction() as tx:
        return world.jobs.enqueue(
            tx,
            job_type="at8.signal",
            semantic_key=f"at8-signal-{note}-{uuid.uuid4().hex[:6]}",
            payload=worker_children.TestStepInput(note=note),
        ).job_id


def _run_until_status(db: Database, runtime, job_id: UUID, status: JobStatus) -> None:
    """Run cycles until ``job_id`` reaches ``status`` (a WAITING_EXTERNAL job of
    an earlier case may absorb a cycle's claim — harmless, it re-polls)."""
    for _ in range(12):
        if _job(db, job_id)["status"] == status.value:
            return
        runtime.run_cycle()
    raise AssertionError(f"job {job_id} never reached {status.value}: {_job(db, job_id)}")


def test_at8_signal_translations_match_a0_exactly(db, world) -> None:
    from microdrama.core.jobs import (
        LlmBlocked,
        LlmCancelled,
        LlmDeferred,
        LlmNeedsReconciliation,
        LlmWait,
    )

    def handler(context):  # noqa: ANN001
        note = context.payload.note
        if note == "wait":
            raise LlmWait(external_id="ext-42", poll_after_ms=250)
        if note == "defer":
            raise LlmDeferred(DeferReason.RATE_LIMITED, retry_after_ms=500)
        if note == "blocked":
            raise LlmBlocked("gateway hard-blocked the prompt")
        if note == "cancelled":
            raise LlmCancelled("inv-7")
        if note == "reconcile":
            raise LlmNeedsReconciliation("inv-9", detail="ambiguous submit")
        return None  # pragma: no cover

    runtime = _signal_runtime(world, handler)
    cases = {
        "wait": JobStatus.WAITING_EXTERNAL,
        "defer": JobStatus.RETRY_WAIT,
        "blocked": JobStatus.FAILED,
        "cancelled": JobStatus.FAILED,
        "reconcile": JobStatus.NEEDS_RECONCILIATION,
    }
    for note, status in cases.items():
        job_id = _signal_job(db, world, note=note)
        _run_until_status(db, runtime, job_id, status)
        row = _job(db, job_id)
        assert row["status"] == status.value, (note, row)
        if note == "wait":
            assert row["external_id"] == "ext-42"
        if note == "defer":
            # attempt refunded (the claim consumed it) + the closed vocabulary persisted
            assert row["attempt"] == 0
            assert row["defer_reason"] == DeferReason.RATE_LIMITED.value
        if note == "blocked":
            assert row["error_code"] == "LLM_BLOCKED"
        if note == "cancelled":
            assert row["error_code"] == "CANCELLED"
        if note == "reconcile":
            assert row["external_id"] == "inv-9"


def test_at8_lease_lost_stops_without_finish_and_finish_is_refused_after(db, world) -> None:
    from microdrama.contracts.errors import Conflict
    from microdrama.core.jobs import LlmLeaseLost, Succeeded
    from microdrama.workers.runtime import QueueSlots, WorkerDeployment

    def handler(context):  # noqa: ANN001, ARG001
        raise LlmLeaseLost()

    runtime = world.runtime_for(
        WorkerDeployment(
            name="at8-leaselost",
            slots=(QueueSlots(QueueName.PRODUCTION, 1),),
            handlers={"at8.signal": handler},
        )
    )
    job_id = _signal_job(db, world, note="leaselost")
    for _ in range(12):
        report = runtime.run_cycle()
        if report.reports and report.reports[0].action == "LEASE_LOST":
            break
    assert report.reports[0].action == "LEASE_LOST"  # stop; no finish, left as-is
    row = _job(db, job_id)
    assert row["status"] == JobStatus.RUNNING.value and row["outcome"] is None
    # after ownership loss the finish is refused: the lease is gone
    world.jobs.cancel(job_id, reason="the lease was lost in the race")
    with pytest.raises(Conflict):
        world.jobs.finish(job_id, worker_id="at8-leaselost", outcome=Succeeded(result={}))


def test_at8_ownership_loss_inside_the_handler_fences_the_guarded_write(db, world) -> None:
    """A3R-2: after the name-lock connection dies mid-handler, the handler-facing
    guarded mutation (``lease_guard``) and ``heartbeat`` refuse BEFORE the write:
    the ownership validator is checked inside them, not only around runtime
    claims/finish/defer — an unexpired incarnation lease alone never authorises
    the zombie process to write, and the loss is never converted to a Failed."""
    from microdrama.core.jobs import Succeeded
    from microdrama.workers.name_lock import WorkerOwnershipLost
    from microdrama.workers.runtime import QueueSlots, WorkerDeployment

    class _LostNameLock:
        def __init__(self) -> None:
            self.lost = False

        def check(self) -> None:
            if self.lost:
                raise WorkerOwnershipLost("name lock connection lost (test)")

    lock = _LostNameLock()
    events: list[str] = []

    def handler(context):  # noqa: ANN001
        lock.lost = True  # the dedicated connection died while the handler ran
        events.append("handler")
        try:
            world.jobs.heartbeat(context.job.id, worker_id=context.worker_id, lease_ms=300_000)
            events.append("heartbeat-done")
        except WorkerOwnershipLost:
            events.append("heartbeat-refused")
            raise
        try:
            with db.transaction() as tx:
                world.jobs.lease_guard(tx, context.job.id, worker_id=context.worker_id)
            events.append("write-done")
        except WorkerOwnershipLost:
            events.append("write-refused")
            raise
        return Succeeded(result={})

    runtime = world.runtime_for(
        WorkerDeployment(
            name="at8-ownguard",
            slots=(QueueSlots(QueueName.PRODUCTION, 1),),
            handlers={"at8.signal": handler},
        ),
        incarnation="inc-a3r2",
        name_lock=lock,
    )
    job_id = _signal_job(db, world, note="ownguard")
    with pytest.raises(WorkerOwnershipLost):
        runtime.run_cycle()
    assert "heartbeat-done" not in events  # the heartbeat refused before extending
    assert "write-done" not in events  # the guarded write never ran
    row = _job(db, job_id)
    assert row["status"] == JobStatus.RUNNING.value  # no finish, never a Failed
    assert row["outcome"] is None


# --- D-7: the render dispatch gate (forecast_gate_blockers at first dispatch) ------------------


def _d7_scope(db: Database, world, *, season_cap: int) -> dict:
    """A v3 season with an unfinished episode whose plan (the LOCK base cap)
    sits above (season_cap low) or below (season_cap high) the envelope."""
    from microdrama.persistence.db import insert_row
    from microdrama.testing.seed import canonical_hash, season_scope

    season_id = uuid.uuid4()
    episode_id = uuid.uuid4()
    with db.transaction() as tx:
        insert_row(
            tx,
            "seasons",
            {
                "id": season_id,
                "state": "PROPOSED",
                "title_th": "d7",
                "title_en": "d7",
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
        insert_row(
            tx,
            "budget_accounts",
            {
                "id": uuid.uuid4(),
                "scope_kind": "SEASON_SETUP",
                "season_id": season_id,
                "cap_micro_usd": 10_000_000,
            },
        )
        aggregate = uuid.uuid4()
        insert_row(
            tx,
            "budget_accounts",
            {
                "id": aggregate,
                "scope_kind": "SEASON",
                "season_id": season_id,
                "cap_micro_usd": season_cap,
            },
        )
        insert_row(
            tx,
            "budget_accounts",
            {
                "id": uuid.uuid4(),
                "scope_kind": "EPISODE",
                "season_id": season_id,
                "episode_id": episode_id,
                "parent_account_id": aggregate,
                "cap_micro_usd": 10_000_000,
            },
        )
    return {"season_id": season_id, "episode_id": episode_id}


def _d7_register_type() -> None:
    from microdrama.contracts.jobs import JobSpec
    from microdrama.contracts.v3 import V3ScopedStepInput
    from microdrama.core.jobs import JOB_SPECS_BY_TYPE

    if "at8.render.gate" not in JOB_SPECS_BY_TYPE:
        JOB_SPECS_BY_TYPE["at8.render.gate"] = JobSpec(
            "at8.render.gate",
            QueueName.PRODUCTION,
            "at8",
            V3ScopedStepInput,
            True,
            description="A-T8/D-7 render dispatch gate step",
        )


def _d7_runtime(world, handler, gate):  # noqa: ANN001
    from microdrama.workers.runtime import QueueSlots, WorkerDeployment

    _d7_register_type()
    return world.runtime_for(
        WorkerDeployment(
            name="at8-d7",
            slots=(QueueSlots(QueueName.PRODUCTION, 1),),
            handlers={"at8.render.gate": handler},
            dispatch_admission=gate,
            v3_job_types=frozenset({"at8.render.gate"}),
        )
    )


def test_at8_d7_forecast_gate_blocks_dispatch_above_the_effective_cap(db, world) -> None:
    """D-7: the render lane's admission evaluates ``forecast_gate_blockers``
    live at every dispatch; above the effective cap the job defers
    WAITING_BUDGET (``defer_reason='BUDGET'``) with the A2 §6 blocker and the
    handler NEVER runs."""
    from microdrama.budget.reports import forecast_gate_blockers
    from microdrama.contracts.v3 import V3ScopedStepInput

    worker_children.install_test_job_types()
    scope = _d7_scope(db, world, season_cap=1_000_000)  # the 10M plan exceeds it
    ran = {"count": 0}

    def handler(context):  # noqa: ANN001, ARG001
        ran["count"] += 1
        from microdrama.core.jobs import Succeeded

        return Succeeded(result={})

    gate_calls = {"count": 0}

    def gate(tx, job):  # noqa: ANN001
        gate_calls["count"] += 1
        return [] if job.season_id is None else forecast_gate_blockers(tx, job.season_id)

    runtime = _d7_runtime(world, handler, gate)
    with db.transaction() as tx:
        job_id = world.jobs.enqueue(
            tx,
            job_type="at8.render.gate",
            semantic_key="at8-d7-blocked",
            payload=V3ScopedStepInput(
                season_id=scope["season_id"],
                episode_id=scope["episode_id"],
                track="production",
                expected_content_revision=0,
            ),
            season_id=scope["season_id"],
            episode_id=scope["episode_id"],
            track="production",
            logical_work_id="at8-d7",
        ).job_id
    report = runtime.run_cycle()
    assert report.reports[0].action == "BUDGET_DEFERRED"
    assert "raise the cap or cut scope" in report.reports[0].detail
    row = _job(db, job_id)
    assert row["status"] == JobStatus.RETRY_WAIT.value
    assert row["defer_reason"] == "BUDGET"  # the waiting view's WAITING_BUDGET
    assert ran["count"] == 0  # the handler never ran
    # live evaluation, never cached (N2-12): every new admission re-calls the
    # gate — force the deferral due (the frozen fake clock never advances) and
    # the next dispatch evaluated the blocker AGAIN
    with db.transaction() as tx:
        tx.execute(
            "UPDATE jobs SET run_after = %s WHERE id = %s", (world.fakes.clock.now(), job_id)
        )
    runtime.run_cycle()
    assert gate_calls["count"] >= 2
    assert ran["count"] == 0  # still never dispatched
    assert _job(db, job_id)["status"] == JobStatus.RETRY_WAIT.value


def test_at8_d7_forecast_gate_admits_below_the_cap_and_production_registers_none(db, world) -> None:
    """Below the effective cap the dispatch goes through, and the composed
    production composition registers NO gate handler (A6's job)."""
    from microdrama.contracts.v3 import V3ScopedStepInput

    scope = _d7_scope(db, world, season_cap=100_000_000)
    ran = {"count": 0}

    def handler(context):  # noqa: ANN001, ARG001
        ran["count"] += 1
        from microdrama.core.jobs import Succeeded

        return Succeeded(result={})

    def gate(tx, job):  # noqa: ANN001
        from microdrama.budget.reports import forecast_gate_blockers

        return [] if job.season_id is None else forecast_gate_blockers(tx, job.season_id)

    runtime = _d7_runtime(world, handler, gate)
    with db.transaction() as tx:
        job_id = world.jobs.enqueue(
            tx,
            job_type="at8.render.gate",
            semantic_key="at8-d7-admitted",
            payload=V3ScopedStepInput(
                season_id=scope["season_id"],
                episode_id=scope["episode_id"],
                track="production",
                expected_content_revision=0,
            ),
            season_id=scope["season_id"],
            episode_id=scope["episode_id"],
            track="production",
            logical_work_id="at8-d7",
        ).job_id
    report = runtime.run_cycle()
    assert report.reports[0].action == "EXECUTED"
    assert _job(db, job_id)["status"] == JobStatus.SUCCEEDED.value
    assert ran["count"] == 1
    # the composed production composition registers no gate (A6 wires the real one)
    composed = world.runtime({}, name="check")
    assert composed._deployment.dispatch_admission is None  # noqa: SLF001
    assert composed._deployment.v3_job_types == frozenset()  # noqa: SLF001


def test_at8_d7_gate_never_blocks_observation_of_existing_paid_work(db, world) -> None:
    """A3R-6: the forecast gate is an ADMISSION gate. A claimed WAITING_EXTERNAL
    poll of an existing SUBMITTED operation is observation under §3.2's split —
    above the cap the handler still runs; the dispatch is never BUDGET-deferred
    (which would push the job into NEEDS_RECONCILIATION and strand the paid unit
    from its polling/settlement handler)."""
    from microdrama.contracts.cost import Provenance, ProviderOperationResult
    from microdrama.contracts.enums import ProviderOperationState
    from microdrama.contracts.v3 import V3ScopedStepInput
    from microdrama.core import provider_ops
    from microdrama.core.jobs import WaitExternal

    worker_children.install_test_job_types()
    scope = _d7_scope(db, world, season_cap=1_000_000)  # the forecast exceeds the cap
    ran = {"count": 0}

    def handler(context):  # noqa: ANN001, ARG001
        ran["count"] += 1
        return WaitExternal(external_id="d7-ext", poll_after_ms=300_000)

    def gate(tx, job):  # noqa: ANN001
        from microdrama.budget.reports import forecast_gate_blockers

        return [] if job.season_id is None else forecast_gate_blockers(tx, job.season_id)

    runtime = _d7_runtime(world, handler, gate)
    with db.transaction() as tx:
        job_id = world.jobs.enqueue(
            tx,
            job_type="at8.render.gate",
            semantic_key="at8-d7-observe",
            payload=V3ScopedStepInput(
                season_id=scope["season_id"],
                episode_id=scope["episode_id"],
                track="production",
                expected_content_revision=0,
            ),
            season_id=scope["season_id"],
            episode_id=scope["episode_id"],
            track="production",
            logical_work_id="at8-d7-observe",
        ).job_id
    # the job already owns a SUBMITTED provider operation and waits on it: the
    # next dispatch observes that operation (poll/collect/settle)
    claimed = world.jobs.claim("production", worker_id="d7-seeder", lease_ms=300_000)
    assert claimed is not None and claimed.id == job_id
    now = world.fakes.clock.now()
    with db.transaction() as tx:
        op = provider_ops.begin(
            tx,
            provider="llm-gateway",
            operation_kind="llm.subscription",
            client_token=f"d7-obs:{job_id}",
            request_hash="5" * 64,
            job_id=job_id,
            deadline_at=now,
            now=now,
        )
        provider_ops.record_result(
            tx,
            op.operation_id,
            ProviderOperationResult(
                operation_id=op.operation_id,
                state=ProviderOperationState.SUBMITTED,
                external_id="d7-ext",
                provenance=Provenance.LIVE_PROVIDER,
            ),
            now=now,
        )
    world.jobs.finish(
        job_id, worker_id="d7-seeder", outcome=WaitExternal(external_id="d7-ext", poll_after_ms=0)
    )
    with db.transaction() as tx:
        tx.execute(
            "UPDATE jobs SET run_after = %s WHERE id = %s", (world.fakes.clock.now(), job_id)
        )
    report = runtime.run_cycle()
    assert report.reports[0].action == "EXECUTED"  # the polling handler ran
    assert ran["count"] == 1
    row = _job(db, job_id)
    assert row["status"] == JobStatus.WAITING_EXTERNAL.value  # still polling
    assert row["defer_reason"] is None  # never a budget deferral


# A3R-6 follow-up (ruling A, 18 Nov 2026, a3r6-fix-REPORT.md §3): there is
# deliberately no "gate blocks a PENDING_SUBMIT dispatch above the cap" test —
# that state is unreachable at dispatch. claim/requeue_expired quarantine every
# in-flight operation before dispatch, and finish records no outcome while one
# exists, so a job owning a PENDING_SUBMIT operation can never be claimed; its
# only route back to a submission runs through reconciliation (404 → NOT_FOUND)
# and then the gated rearm dispatch tested below. The reachable hole this
# family closes is the NOT_FOUND rearm dispatch.


def test_at8_d7_gate_blocks_a_not_found_rearm_dispatch_above_the_cap(db, world) -> None:
    """A3R-6 follow-up: a NOT_FOUND operation is settled, and its next dispatch
    RE-ARMS it (``resubmit_allowed_v3``: NOT_FOUND -> PENDING_SUBMIT, then the
    submit) — new paid work under §3.2's split, so the D-7 gate applies. Above
    the cap the dispatch must BUDGET-defer with zero rearm calls, the operation
    unchanged in NOT_FOUND, and the job never in NEEDS_RECONCILIATION (a
    settled operation defers freely — ``_apply_defer`` quarantines only
    in-flight ones).

    Staging is fully inside JobService's contract: begin, settle NOT_FOUND,
    finish RetryLater (the reconciler's settled op + the janitor's requeue) —
    the exact lane a rearmed job re-enters dispatch through."""
    from microdrama.contracts.cost import Provenance, ProviderOperationResult
    from microdrama.contracts.enums import ProviderOperationState
    from microdrama.contracts.v3 import V3ScopedStepInput
    from microdrama.core import provider_ops
    from microdrama.core.jobs import RetryLater

    worker_children.install_test_job_types()
    scope = _d7_scope(db, world, season_cap=1_000_000)  # the forecast exceeds the cap
    rearms = {"count": 0}

    def handler(context):  # noqa: ANN001, ARG001
        rearms["count"] += 1  # the rearm this dispatch would begin
        from microdrama.core.jobs import Succeeded

        return Succeeded(result={})

    def gate(tx, job):  # noqa: ANN001
        from microdrama.budget.reports import forecast_gate_blockers

        return [] if job.season_id is None else forecast_gate_blockers(tx, job.season_id)

    runtime = _d7_runtime(world, handler, gate)
    with db.transaction() as tx:
        job_id = world.jobs.enqueue(
            tx,
            job_type="at8.render.gate",
            semantic_key="at8-d7-rearm",
            payload=V3ScopedStepInput(
                season_id=scope["season_id"],
                episode_id=scope["episode_id"],
                track="production",
                expected_content_revision=0,
            ),
            season_id=scope["season_id"],
            episode_id=scope["episode_id"],
            track="production",
            logical_work_id="at8-d7-rearm",
        ).job_id
    claimed = world.jobs.claim("production", worker_id="d7-seeder", lease_ms=300_000)
    assert claimed is not None and claimed.id == job_id
    now = world.fakes.clock.now()
    with db.transaction() as tx:
        op = provider_ops.begin(
            tx,
            provider="llm-gateway",
            operation_kind="llm.subscription",
            client_token=f"d7-rn:{job_id}",
            request_hash="7" * 64,
            job_id=job_id,
            deadline_at=now,
            now=now,
        )
        provider_ops.record_result(
            tx,
            op.operation_id,
            ProviderOperationResult(
                operation_id=op.operation_id,
                state=ProviderOperationState.NOT_FOUND,
                provenance=Provenance.LIVE_PROVIDER,
            ),
            now=now,
        )
    # the reconciler settled NOT_FOUND; the janitor's requeue returns the job
    # to RETRY_WAIT (a settled operation is never in flight), due immediately
    world.jobs.finish(
        job_id, worker_id="d7-seeder", outcome=RetryLater(error_code="R", retry_after_ms=0)
    )
    with db.transaction() as tx:
        tx.execute(
            "UPDATE jobs SET run_after = %s WHERE id = %s", (world.fakes.clock.now(), job_id)
        )
    report = runtime.run_cycle()
    assert report.reports[0].action == "BUDGET_DEFERRED"  # the gate refused this dispatch
    assert rearms["count"] == 0  # nothing was rearmed
    row = _job(db, job_id)
    assert row["status"] == JobStatus.RETRY_WAIT.value  # BUDGET-deferred, retries later
    assert row["defer_reason"] == "BUDGET"  # the waiting view's WAITING_BUDGET
    assert row["status"] != JobStatus.NEEDS_RECONCILIATION.value  # never stranded
    with db.transaction() as tx:
        state = tx.fetchone("SELECT state FROM provider_operations WHERE job_id = %s", (job_id,))
    assert state["state"] == ProviderOperationState.NOT_FOUND.value  # unchanged


def test_at8_d7_gate_admits_a_pending_submit_dispatch_below_the_cap(db, world) -> None:
    """A3R-6 follow-up: with the gate clear, a PENDING_SUBMIT dispatch proceeds
    and submits exactly once (the admission contract's positive arm)."""
    from microdrama.contracts.cost import Provenance, ProviderOperationResult
    from microdrama.contracts.enums import ProviderOperationState
    from microdrama.contracts.v3 import V3ScopedStepInput
    from microdrama.core import provider_ops
    from microdrama.core.jobs import WaitExternal

    worker_children.install_test_job_types()
    scope = _d7_scope(db, world, season_cap=100_000_000)  # well under the cap
    submits = {"count": 0}
    op_id = {"id": None}

    def handler(context):  # noqa: ANN001, ARG001
        submits["count"] += 1
        with db.transaction() as tx:  # the submit settles the operation
            world.jobs.lease_guard(tx, context.job.id, worker_id=context.worker_id)
            provider_ops.record_result(
                tx,
                op_id["id"],
                ProviderOperationResult(
                    operation_id=op_id["id"],
                    state=ProviderOperationState.SUBMITTED,
                    external_id="d7-ps-ext",
                    provenance=Provenance.LIVE_PROVIDER,
                ),
                now=world.fakes.clock.now(),
            )
        return WaitExternal(external_id="d7-ps-ext", poll_after_ms=300_000)

    def gate(tx, job):  # noqa: ANN001
        from microdrama.budget.reports import forecast_gate_blockers

        return [] if job.season_id is None else forecast_gate_blockers(tx, job.season_id)

    runtime = _d7_runtime(world, handler, gate)
    with db.transaction() as tx:
        job_id = world.jobs.enqueue(
            tx,
            job_type="at8.render.gate",
            semantic_key="at8-d7-ps-admitted",
            payload=V3ScopedStepInput(
                season_id=scope["season_id"],
                episode_id=scope["episode_id"],
                track="production",
                expected_content_revision=0,
            ),
            season_id=scope["season_id"],
            episode_id=scope["episode_id"],
            track="production",
            logical_work_id="at8-d7-ps-admitted",
        ).job_id
    claimed = world.jobs.claim("production", worker_id="d7-seeder", lease_ms=300_000)
    assert claimed is not None and claimed.id == job_id
    now = world.fakes.clock.now()
    with db.transaction() as tx:
        op = provider_ops.begin(
            tx,
            provider="llm-gateway",
            operation_kind="llm.subscription",
            client_token=f"d7-pa:{job_id}",
            request_hash="8" * 64,
            job_id=job_id,
            deadline_at=now,
            now=now,
        )
    op_id["id"] = op.operation_id
    with db.transaction() as tx:
        tx.execute(
            "UPDATE jobs SET status = 'WAITING_EXTERNAL', run_after = %s, lease_owner = NULL, "
            "lease_expires_at = NULL WHERE id = %s",
            (world.fakes.clock.now(), job_id),
        )
    report = runtime.run_cycle()
    assert report.reports[0].action == "EXECUTED"  # the gate admitted; the handler ran
    assert submits["count"] == 1  # exactly one submit
    with db.transaction() as tx:
        state = tx.fetchone("SELECT state FROM provider_operations WHERE job_id = %s", (job_id,))
    assert state["state"] == ProviderOperationState.SUBMITTED.value
    assert _job(db, job_id)["status"] == JobStatus.WAITING_EXTERNAL.value

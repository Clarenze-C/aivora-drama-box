"""S1/S2: the scheduler singleton and the tick (A6b note §3; A-T14 (a),(b)).

Real PostgreSQL, real processes. The singleton is `pg_try_advisory_lock` in the
two-integer namespace on a dedicated connection: a second tick never blocks, it
skips writing nothing; a dead process releases the lock with its session; a dead
holder backend flips `still_held()` to False and the tick aborts starting new
actions; orphaned RUNNING rows are closed at the next tick's open; the tick's
success definition (N6-11) is explicit.
"""

from __future__ import annotations

import os
import signal
import subprocess
import sys
import textwrap
import threading
import time
import uuid
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest

from microdrama.config import Settings
from microdrama.contracts.enums import ExecutionMode
from microdrama.persistence import Database
from microdrama.pipeline.world import build_pipeline_world
from microdrama.scheduling import Schedule, ScheduleCatalog, TriggerScheduler
from microdrama.scheduling.service import SCHEDULER_LOCK_KEY
from microdrama.testing.fakes import FakeClock

pytestmark = [pytest.mark.db, pytest.mark.slow]

NOW = datetime(2026, 11, 18, 2, 0, tzinfo=UTC)  # 09:00 Bangkok
ALWAYS = timedelta(milliseconds=1)


def _catalog(*schedule_ids: str) -> ScheduleCatalog:
    return ScheduleCatalog(
        tuple(Schedule(i, "W", ALWAYS, f"singleton probe {i}") for i in schedule_ids)
    )


def _ns_world(db: Database) -> SimpleNamespace:
    """The minimal world the tick skeleton touches (db + injected clock)."""
    return SimpleNamespace(db=db, fakes=SimpleNamespace(clock=FakeClock(NOW)))


class _CaptureLock:
    """tick_lock factory that records the live TickOwnership for the test."""

    def __init__(self, db: Database) -> None:
        self._db = db
        self.captured: list[object] = []

    def __call__(self):
        cm = self._db.try_advisory_lock(*SCHEDULER_LOCK_KEY)

        import contextlib

        @contextlib.contextmanager
        def _wrapper():
            with cm as ownership:
                self.captured.append(ownership)
                yield ownership

        return _wrapper()


# --- S1: in-process concurrency --------------------------------------------------------------


def test_concurrent_ticks_exactly_one_runs_the_other_skips_without_writing(db_dsn) -> None:
    """A-T14 (a): two pools, two schedulers, one ~2 s trigger — one SUCCEEDED tick
    with the firing; the other returns well inside the hold, no writes at all."""
    db1 = Database(db_dsn, min_size=1, max_size=4).open()
    db2 = Database(db_dsn, min_size=1, max_size=4).open()
    hold = threading.Event()
    release = threading.Event()

    class Slow(TriggerScheduler):
        def _slow_probe(self, now, report) -> None:
            hold.set()
            release.wait(timeout=10)
            report.actions["slow-probe"] = {"held": True}

    winner = Slow(_ns_world(db1), _catalog("slow-probe"))
    loser = TriggerScheduler(_ns_world(db2), _catalog("slow-probe"))
    result: dict[str, object] = {}

    def run_winner() -> None:
        result["report"] = winner.fire(now=NOW)

    thread = threading.Thread(target=run_winner)
    thread.start()
    try:
        assert hold.wait(timeout=10), "the winner never started its trigger"
        started = time.monotonic()
        skipped = loser.fire(now=NOW)
        elapsed = time.monotonic() - started
        assert elapsed < 1.0, f"the losing tick blocked for {elapsed:.2f}s"
        assert skipped.fired == []
        assert skipped.enqueued_jobs == 0
        assert skipped.skipped, "a skipped tick must be marked on the report"
        release.set()
    finally:
        release.set()
        thread.join(timeout=15)

    report = result["report"]
    assert report.fired == ["slow-probe"]
    with db1.transaction(readonly=True) as tx:
        rows = tx.fetchall("SELECT status, fired FROM scheduler_ticks ORDER BY started_at")
    assert len(rows) == 1, f"a skip must write nothing; got {len(rows)} tick rows"
    assert rows[0]["status"] == "SUCCEEDED"
    assert rows[0]["fired"] == ["slow-probe"]


def test_skip_confers_no_tick_row_and_no_state(db, db_dsn) -> None:
    """OQ-3: the skip path writes no scheduler_ticks row and no firing marker."""
    blocker = Database(db_dsn, min_size=1, max_size=2).open()
    try:
        with blocker.try_advisory_lock(*SCHEDULER_LOCK_KEY) as own:
            assert own.acquired
            scheduler = TriggerScheduler(_ns_world(db), _catalog("slow-probe"))
            report = scheduler.fire(now=NOW)
            assert report.fired == [] and report.skipped
            with db.transaction(readonly=True) as tx:
                assert tx.fetchval("SELECT count(*) FROM scheduler_ticks") == 0
                assert tx.fetchval("SELECT count(*) FROM scheduler_firings") == 0
                assert tx.fetchval("SELECT count(*) FROM schedule_state") == 0
    finally:
        blocker.close()


class _Failing(TriggerScheduler):
    def _good_probe(self, now, report) -> None:
        report.actions["good"] = True

    def _bad_probe(self, now, report) -> None:
        raise RuntimeError("probe failure must not kill the tick")


def test_success_definition_all_green_is_succeeded(db) -> None:
    """N6-11: every trigger green -> SUCCEEDED."""
    scheduler = _Failing(_ns_world(db), _catalog("good-probe"))
    report = scheduler.fire(now=NOW)
    assert report.fired == ["good-probe"] and report.errors == []
    with db.transaction(readonly=True) as tx:
        row = tx.fetchone("SELECT status, errors FROM scheduler_ticks")
    assert row["status"] == "SUCCEEDED"
    assert row["errors"] == []


def test_success_definition_one_trigger_failure_fails_the_tick(db) -> None:
    """N6-11: one trigger failure -> tick FAILED with the error recorded, the good
    trigger still fired (one failure never kills the tick's other triggers)."""
    scheduler = _Failing(_ns_world(db), _catalog("bad-probe", "good-probe"))
    report = scheduler.fire(now=NOW)
    assert "good-probe" in report.fired
    assert "bad-probe" not in report.fired
    assert any("bad-probe" in e for e in report.errors)
    with db.transaction(readonly=True) as tx:
        row = tx.fetchone("SELECT status, errors, fired FROM scheduler_ticks")
    assert row["status"] == "FAILED"
    assert any("bad-probe" in e for e in row["errors"])
    assert "good-probe" in row["fired"]


def test_tick_level_exception_fails_the_tick(db) -> None:
    """A tick-level exception (outside trigger containment) -> FAILED."""

    class _ExplodingCatalog:
        schedules = ()

        def due(self, now, *, last_fired):  # pragma: no cover - fault injection
            raise RuntimeError("tick-level fault")

    scheduler = TriggerScheduler(_ns_world(db), _ExplodingCatalog())
    report = scheduler.fire(now=NOW)
    assert report.errors, "the tick-level fault must surface in the report"
    assert any("tick:" in e for e in report.errors)
    with db.transaction(readonly=True) as tx:
        status = tx.fetchval("SELECT status FROM scheduler_ticks")
    assert status == "FAILED"


def test_orphaned_running_tick_closed_at_next_open(db) -> None:
    """N6-11: a RUNNING row from a dead holder (no live holder exists under the
    singleton) is closed ABORTED_LOST_OWNERSHIP with an error entry naming it."""
    orphan = uuid.uuid4()
    with db.transaction() as tx:
        tx.execute(
            "INSERT INTO scheduler_ticks (id, started_at, host, pid, status) "
            "VALUES (%s, %s, 'dead-host', 999999, 'RUNNING')",
            (orphan, NOW - timedelta(minutes=5)),
        )
    scheduler = TriggerScheduler(_ns_world(db), _catalog("good-probe"))
    scheduler.fire(now=NOW)
    with db.transaction(readonly=True) as tx:
        closed = tx.fetchone(
            "SELECT status, finished_at, errors FROM scheduler_ticks WHERE id = %s", (orphan,)
        )
        live = tx.fetchone("SELECT status FROM scheduler_ticks WHERE id <> %s", (orphan,))
    assert closed["status"] == "ABORTED_LOST_OWNERSHIP"
    assert closed["finished_at"] is not None
    assert closed["errors"], "the orphan's close must record an error entry naming it"
    assert live["status"] == "SUCCEEDED"


def test_lost_ownership_stops_subsequent_triggers(db) -> None:
    """A-T14 (b): the dedicated lock backend dies mid-tick with the scheduler
    alive -> still_held() False -> no further trigger starts; the tick ends
    ABORTED_LOST_OWNERSHIP recording what already fired."""
    lock = _CaptureLock(db)
    world = _ns_world(db)
    started = threading.Event()

    class Killer(TriggerScheduler):
        def _killer_probe(self, now, report) -> None:
            started.set()
            report.actions["killer"] = True
            own = lock.captured[-1]
            with db.transaction() as tx:
                tx.execute("SELECT pg_terminate_backend(%s)", (own.backend_pid,))
            # the next still_held() must observe the dead backend

        def _never_probe(self, now, report) -> None:  # pragma: no cover - must not run
            report.actions["never"] = True

    scheduler = Killer(world, _catalog("killer-probe", "never-probe"), tick_lock=lock)
    report = scheduler.fire(now=NOW)
    assert started.is_set()
    assert "killer-probe" in report.fired
    assert "never-probe" not in report.fired
    assert "never" not in report.actions
    with db.transaction(readonly=True) as tx:
        row = tx.fetchone("SELECT status, fired, errors FROM scheduler_ticks")
    assert row["status"] == "ABORTED_LOST_OWNERSHIP"
    assert row["fired"] == ["killer-probe"]
    assert any("ownership" in e for e in row["errors"])


# --- S2: real process death -------------------------------------------------------------------

_CHILD_HOLDS_LOCK = textwrap.dedent(
    """\
    import sys, time
    from microdrama.persistence import Database
    db = Database(sys.argv[1], min_size=1, max_size=2).open()
    with db.try_advisory_lock(0x6D645F73, 0x63686564) as own:
        assert own.acquired
        print("HELD", flush=True)
        time.sleep(60)
    db.close()
    """
)


def _spawn_lock_holder(db_dsn: str) -> subprocess.Popen:
    env = dict(os.environ)
    env.update(
        {
            "MICRODRAMA_EXECUTION_MODE": "OFFLINE_MOCK",
            "MICRODRAMA_PAID_REQUESTS_ENABLED": "false",
            "MICRODRAMA_CLOUD_RESOURCES_ENABLED": "false",
            "MICRODRAMA_PUBLIC_ACTIONS_ENABLED": "false",
            "PYTHONPATH": os.path.join(os.getcwd(), "src"),
        }
    )
    return subprocess.Popen(
        [sys.executable, "-c", _CHILD_HOLDS_LOCK, db_dsn],
        cwd=os.getcwd(),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )


def test_real_process_death_releases_the_lock(db_dsn) -> None:
    """A-T14 (a): SIGKILL (no unlock ran) -> the session dies with the TCP
    connection and an in-process acquirer takes the lock within a bounded wait."""
    proc = _spawn_lock_holder(db_dsn)
    try:
        assert proc.stdout is not None and proc.stdout.readline().strip() == "HELD"
        db = Database(db_dsn, min_size=1, max_size=2).open()
        try:
            with db.try_advisory_lock(*SCHEDULER_LOCK_KEY) as own:
                assert not own.acquired, "the live holder must keep the lock"
            proc.send_signal(signal.SIGKILL)
            proc.wait(timeout=10)
            deadline = time.monotonic() + 15
            acquired = False
            while time.monotonic() < deadline:
                with db.try_advisory_lock(*SCHEDULER_LOCK_KEY) as own:
                    if own.acquired:
                        acquired = True
                        break
                time.sleep(0.1)
            assert acquired, "the lock never came free after SIGKILL"
        finally:
            db.close()
    finally:
        if proc.poll() is None:  # pragma: no cover - cleanup
            proc.kill()
            proc.wait(timeout=10)


def test_backend_death_flips_still_held_false(db) -> None:
    """N6-12: the holder backend dies while the handle lives -> still_held() is
    False (a connection error inside the check counts as ownership lost)."""
    db2 = Database(db.dsn, min_size=1, max_size=2).open()
    try:
        with db.try_advisory_lock(*SCHEDULER_LOCK_KEY) as own:
            assert own.acquired
            assert own.still_held()
            with db2.transaction() as tx:
                tx.execute("SELECT pg_terminate_backend(%s)", (own.backend_pid,))
            deadline = time.monotonic() + 10
            while time.monotonic() < deadline and own.still_held():
                time.sleep(0.05)
            assert not own.still_held()
    finally:
        db2.close()


# --- the real offline world end to end ---------------------------------------------------------


def test_first_fire_on_the_offline_world_writes_a_succeeded_tick(db, tmp_path) -> None:
    """The composed offline world: the tick opens, fires the due V1 schedules
    and claims their durable periods (P3: scheduler_firings, never
    schedule_state) and closes SUCCEEDED."""
    settings = Settings(
        execution_mode=ExecutionMode.OFFLINE_MOCK, object_store_root=tmp_path / "objects"
    )
    world = build_pipeline_world(settings, db)
    scheduler = TriggerScheduler(
        world,
        ScheduleCatalog(
            tuple(Schedule(i, "W", ALWAYS, f"offline {i}") for i in ("w12-workers-janitor",))
        ),
    )
    report = scheduler.fire(now=NOW)
    assert report.fired == ["w12-workers-janitor"]
    with db.transaction(readonly=True) as tx:
        row = tx.fetchone("SELECT status, fired FROM scheduler_ticks")
        firings = tx.fetchall("SELECT trigger_id FROM scheduler_firings")
        legacy = tx.fetchall("SELECT schedule_id FROM schedule_state")
    assert row["status"] == "SUCCEEDED"
    assert row["fired"] == ["w12-workers-janitor"]
    assert {r["trigger_id"] for r in firings} == {"w12-workers-janitor"}
    assert legacy == [], "the fire path never writes schedule_state (OQ-1)"

"""V1-LOCKFIX race tests (LOCK-ORDER v1.3 §5 K2/K3): episode before its post,
advisories before provider rows.

Real PostgreSQL, two pool connections plus a steering connection, bounded
``lock_timeout``; each racer's start barrier is its thread entry point (before
its first lock), and blocking is observed through ``pg_stat_activity`` — never a
rendezvous inside a serialized section.

- K2: the poll outcome transaction (post row held, then the episode row) races
  an episode-first writer (the documented rank-4 order: the episode row, then
  its ``platform_posts`` row) on the same episode. Red signature: 40P01.
- K3: rearm (``_rearm_absent``: a 6c ``provider_operations`` row, THEN the 6a
  ``md-job`` advisory) races an advisory-first 6a holder on the same job —
  ``provider_ops.resubmit_allowed``, the resubmission arm beside ``begin`` in
  W1's holder set (a literal ``begin`` cannot be the deterministic opponent:
  its same-token ``INSERT … ON CONFLICT DO NOTHING`` against a committed row
  never waits, so the inversion is not observable against it). Red: 40P01.

Green for both: every racer completes (typed domain refusals tolerated); a
deadlock or lock-wait timeout is never a pass condition.
"""

from __future__ import annotations

import threading
import time
from typing import Any

import pytest
from publishing_support import PublishingWorld

from microdrama.contracts.errors import MicrodramaError
from microdrama.persistence.db import Database

pytestmark = pytest.mark.db


def _is_deadlock_or_timeout(exc: BaseException) -> bool:
    """A deadlock or lock-wait timeout is a failure in ANY shape it surfaces —
    the RAW psycopg error, or the TRANSLATED retryable ServiceUnavailable the
    production transaction handling raises (sqlstate kept in the details)."""
    import psycopg.errors

    from microdrama.contracts.errors import ServiceUnavailable

    if isinstance(
        exc,
        (
            psycopg.errors.DeadlockDetected,
            getattr(psycopg.errors, "LockNotAvailable", ()),
            psycopg.errors.QueryCanceled,
        ),
    ):
        return True
    return isinstance(exc, ServiceUnavailable) and exc.details.get("sqlstate") in (
        "40P01",  # deadlock detected
        "55P03",  # lock not available
        "57014",  # query canceled (the lock_timeout firing)
    )


@pytest.fixture(autouse=True)
def _bounded_races(monkeypatch):
    """Every connection these races use carries a bounded PostgreSQL
    ``lock_timeout`` (a stuck wait fails in seconds, never hangs a thread join)."""
    import contextlib

    from microdrama.persistence.db import Database as _Db

    traced_transaction = _Db.transaction

    @contextlib.contextmanager
    def bounded_transaction(self, *, isolation=None, readonly=False):
        from microdrama.persistence.db import IsolationLevel

        isolation = isolation or IsolationLevel.READ_COMMITTED
        with traced_transaction(self, isolation=isolation, readonly=readonly) as tx:
            tx.execute("SET LOCAL lock_timeout = '15000ms'")
            yield tx

    monkeypatch.setattr(_Db, "transaction", bounded_transaction)


def _blocked_sessions(db: Database) -> int:
    with db.transaction(readonly=True) as tx:
        return int(
            tx.fetchval(
                "SELECT count(*) FROM pg_stat_activity WHERE datname = current_database() "
                "AND wait_event_type = 'Lock'"
            )
            or 0
        )


def _wait_for_blocked(db: Database, *, at_least: int, timeout: float = 20.0) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if _blocked_sessions(db) >= at_least:
            return True
        time.sleep(0.2)
    return False


class Racers:
    """Named callables on their own threads; each thread's entry point is the
    racer's start barrier and sits before its first lock acquisition."""

    def __init__(self, **jobs: Any) -> None:
        self.results: dict[str, Any] = {}
        self._threads: dict[str, threading.Thread] = {
            name: threading.Thread(target=self._wrap(name, job)) for name, job in jobs.items()
        }

    def _wrap(self, name: str, job: Any) -> Any:
        def run() -> None:
            try:
                self.results[name] = job()
            except BaseException as exc:  # noqa: BLE001 - recorded and asserted below
                self.results[name] = exc

        return run

    def start(self, name: str) -> None:
        self._threads[name].start()

    def join(self, timeout: float = 60.0) -> None:
        for thread in self._threads.values():
            thread.join(timeout=timeout)
            assert not thread.is_alive(), f"a racer never finished: {self.results}"

    def assert_no_deadlock(self) -> None:
        for name, value in self.results.items():
            if isinstance(value, BaseException):
                assert not _is_deadlock_or_timeout(value), (name, value)


def _ambiguous(world: PublishingWorld) -> tuple[Any, Any]:
    """An approved episode with one submitted-ambiguous slot (op UNKNOWN)."""
    from microdrama.contracts.enums import Platform
    from microdrama.testing.fakes.publishing import PublishScenario

    season_id, episode_id, package, approval = world.approved_episode()
    world.adapters[Platform.YOUTUBE].queue_scenarios(PublishScenario.TIMEOUT_NOT_CREATED)
    world.schedule(episode_id)
    command = world.command(package.release_scope[0], package=package, approval_event_id=approval)
    job_id = world.submit_job(command)
    updated = world.service.submit_slot(command, job_id=job_id)
    assert updated["state"] == "NEEDS_RECONCILIATION"
    post_id = world.row("SELECT id FROM platform_posts WHERE episode_id = %s", (episode_id,))["id"]
    op_id = world.row("SELECT provider_operation_id FROM platform_posts WHERE id = %s", (post_id,))[
        "provider_operation_id"
    ]
    return post_id, op_id


def _submitted_processing(world: PublishingWorld) -> tuple[Any, Any]:
    """An approved episode whose required slot sits in PROCESSING: the NEXT poll
    is the one whose outcome transaction completes the episode (K2's side A)."""
    season_id, episode_id, package, approval = world.approved_episode()
    world.schedule(episode_id)
    command = world.command(package.release_scope[0], package=package, approval_event_id=approval)
    job_id = world.submit_job(command)
    updated = world.service.submit_slot(command, job_id=job_id)
    assert updated["state"] == "SUBMITTED"
    post_id = world.row("SELECT id FROM platform_posts WHERE episode_id = %s", (episode_id,))["id"]
    processing = world.service.poll_status(post_id)
    assert processing["state"] == "PROCESSING"
    return episode_id, post_id


def _episode_first_writer(world: PublishingWorld, episode_id, post_id) -> None:
    """The documented rank-4 order on two rows: the episode row, then its post."""
    with world.db.transaction() as tx:
        tx.fetchone("SELECT id FROM episodes WHERE id = %s FOR UPDATE", (episode_id,))
        tx.fetchone("SELECT id FROM platform_posts WHERE id = %s FOR UPDATE", (post_id,))


def test_k2_poll_outcome_races_episode_first_writer_without_deadlock(
    world: PublishingWorld, db: Database
) -> None:
    episode_id, post_id = _submitted_processing(world)

    racers = Racers(
        writer=lambda: _episode_first_writer(world, episode_id, post_id),
        poll=lambda: world.service.poll_status(post_id),
    )
    with db.transaction() as tx:
        tx.fetchone("SELECT * FROM episodes WHERE id = %s FOR UPDATE", (episode_id,))
        racers.start("writer")
        assert _wait_for_blocked(db, at_least=1), "the writer never reached the episode row"
        racers.start("poll")
        assert _wait_for_blocked(db, at_least=2), "the poll never queued behind the writer"
    racers.join()
    racers.assert_no_deadlock()
    # Green: the verified poll completed the episode and the writer finished.
    assert not isinstance(racers.results["poll"], MicrodramaError), racers.results
    assert racers.results["poll"]["state"] == "PUBLISHED_VERIFIED"
    assert world.episode_state(episode_id) == "PUBLISHED_VERIFIED"


def test_k3_rearm_races_advisory_first_resubmit_without_deadlock(
    world: PublishingWorld, db: Database
) -> None:
    post_id, op_id = _ambiguous(world)

    def advisory_first_resubmit() -> None:
        from microdrama.core import provider_ops

        with world.db.transaction() as tx:
            provider_ops.resubmit_allowed(tx, op_id, now=world.clock.now())

    racers = Racers(
        rearm=lambda: world.service.reconcile_slot(post_id),
        resubmit=advisory_first_resubmit,
    )
    with db.transaction() as tx:
        tx.fetchone("SELECT * FROM provider_operations WHERE id = %s FOR UPDATE", (op_id,))
        racers.start("rearm")
        assert _wait_for_blocked(db, at_least=1), "the rearm never reached the operation row"
        racers.start("resubmit")
        assert _wait_for_blocked(db, at_least=2), "the resubmit never queued on the operation"
    racers.join()
    racers.assert_no_deadlock()

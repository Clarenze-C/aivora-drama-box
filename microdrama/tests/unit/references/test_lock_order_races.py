"""V1-LOCKFIX race tests (LOCK-ORDER v1.3 §5 K1/K1b): season before episode.

Real PostgreSQL races on one season: the episode-one Gate 2 approval (the real
``IdentityLocks.create_lock`` path inside ``ReviewService._gate2_action``) against a
claim that locks its episode row before the season row — a story claim (K1,
``_claim_episode``) and a references re-claim (K1b, ``ReferencesService._claim``). The
interleaving is steered by a main connection holding the season row; each racer's start
barrier is its thread entry point, BEFORE its first lock, and blocking is observed
through ``pg_stat_activity`` (never a rendezvous inside a serialized section).

Red signature: SQLSTATE 40P01 deadlock — the claim holds its episode row and waits for
the season while the approval holds the season and waits for the claim's episode (the
sibling stamp for K1, its own episode-one row for K1b). Green: both sides complete;
typed domain refusals (a later-episode story claim without the identity lock) are
tolerated outcomes, a deadlock or lock-wait timeout never is.

K1b's red is captured between the K1 and K1b fixes: once the approval takes the season
FIRST, an episode-first references claim inverts against it on episode one's own row
(against two episode-first sides the episode row serializes them, so the defect is only
reachable once one side follows the fixed order — the shape the A2 bootstrap tracer
flagged from the start).
"""

from __future__ import annotations

import threading
import time
from typing import Any
from uuid import UUID

import pytest
from references_support import World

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


def _approvable_episode_one(world: World, ep1: UUID, season_id: UUID, scope: Any) -> Any:
    """Take episode one to an approvable Gate 2 state: awaiting review, a READY
    package, reviewed cast. Returns the package the approval will bind."""
    world.to_awaiting_review(ep1)
    package = world.store_review_package(season_id=season_id, scope=scope, episode_id=ep1)
    world.service.mark_reviewed_in_package(ep1)
    return package


def _story_claim(world: World, ep2: UUID) -> Any:
    """The real StoryService episode claim (K1's second side)."""
    from microdrama.story import build_story_service

    story = build_story_service(
        world.db, world.clock, world.ids, world.settings, budget=world.budget
    )
    return story.write_episode(ep2)


def test_k1_approval_races_story_claim_without_deadlock(world: World, db: Database) -> None:
    season_id, scope, ep1, _outcome = world.prepared_episode()
    ep2 = world.episode(season_id, scope, number=2, state="PLANNED")
    package = _approvable_episode_one(world, ep1, season_id, scope)

    racers = Racers(
        approval=lambda: world.approve_episode(ep1, package),
        claim=lambda: _story_claim(world, ep2),
    )
    with db.transaction() as tx:
        tx.fetchone("SELECT * FROM seasons WHERE id = %s FOR UPDATE", (season_id,))
        racers.start("approval")
        assert _wait_for_blocked(db, at_least=1), "the approval never reached the season row"
        racers.start("claim")
        assert _wait_for_blocked(db, at_least=2), "the claim never queued on the season row"
    racers.join()
    racers.assert_no_deadlock()
    # Green: the approval minted the season's lock and stamped the later episode.
    lock = world.row("SELECT id FROM identity_locks WHERE season_id = %s", (season_id,))
    assert lock is not None
    stamped = world.row("SELECT identity_lock_id FROM episodes WHERE id = %s", (ep2,))
    assert stamped is not None and stamped["identity_lock_id"] == lock["id"]


def _supersede_one_line_audio(world: World, ep1: UUID) -> None:
    """Build-review F03: one line's audio asset is superseded, so the next
    prepare is a RE-CLAIM (not a replay) — ``_claim`` locks the episode row and
    goes on to the season row, the exact K1b shape, even while the episode sits
    in AWAITING_FINAL_REVIEW with its manifest already carrying bindings."""
    from microdrama.contracts.season import Script

    row = world.row("SELECT body FROM scripts WHERE episode_id = %s AND status = 'CURRENT'", (ep1,))
    assert row is not None
    script = Script.model_validate(row["body"])
    line = script.scenes[0].lines[0]
    asset_id = world.service._line_asset_id(ep1, line.line_id, line.text_th)
    with world.db.transaction() as tx:
        tx.execute("UPDATE assets SET state = 'SUPERSEDED' WHERE id = %s", (asset_id,))


def test_k1b_reference_claim_races_approval_without_deadlock(world: World, db: Database) -> None:
    season_id, scope, ep1, _outcome = world.prepared_episode()
    _supersede_one_line_audio(world, ep1)
    package = _approvable_episode_one(world, ep1, season_id, scope)

    racers = Racers(
        approval=lambda: world.approve_episode(ep1, package),
        claim=lambda: world.service.prepare_episode(ep1),
    )
    with db.transaction() as tx:
        tx.fetchone("SELECT * FROM seasons WHERE id = %s FOR UPDATE", (season_id,))
        racers.start("approval")
        assert _wait_for_blocked(db, at_least=1), "the approval never reached the season row"
        racers.start("claim")
        assert _wait_for_blocked(db, at_least=2), "the claim never queued on the season row"
    racers.join()
    racers.assert_no_deadlock()

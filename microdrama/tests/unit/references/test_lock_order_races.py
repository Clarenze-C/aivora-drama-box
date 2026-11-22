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


# --- K4 (LOCK-ORDER v1.4 §5): the reference_versions writers invert ------------------------------
#
# ``IdentityLocks.create_lock`` freezes members in ``(ref_kind, ref_key, version)``
# order — FACE:fon first, a WARDROBE derived from it last — while
# ``ReferencesService._execute_change`` supersedes dependents first, then the current
# row: the OPPOSITE order over the same rows, with no prelock on either side and no
# common guard (the change transaction holds nothing before its supersede loop; the
# season row its claim took belonged to an earlier, committed transaction). The race
# parks the change right after its FIRST dependent supersede — it holds the WARDROBE
# row — and runs the approval until it has locked the FACE member and waits for that
# WARDROBE: the exact cycle (approval holds FACE, wants WARDROBE; the change holds
# WARDROBE, wants FACE). Red signature: SQLSTATE 40P01 on either side. Green (the
# id-ordered FOR UPDATE prelocks, strongest mode first): the prelocks serialize the
# two writers on the shared rows; the loser fails the typed revision guard — never a
# deadlock.


class _SupersedeParkTx:
    """A Tx proxy parking the change transaction right after its first
    ``reference_versions`` SUPERSEDE update — the WARDROBE dependent supersede, K4's
    first take — with every lock taken so far still held (the same pooled
    transaction; the tracer still sees each forwarded statement)."""

    def __init__(self, tx: Any, entered: threading.Event, release: threading.Event) -> None:
        self._tx = tx
        self._entered = entered
        self._release = release
        self._parked = False

    def _after(self, sql: str, params: Any) -> None:
        if (
            not self._parked
            and sql.startswith("UPDATE reference_versions")
            and "SUPERSEDED" in list(params)
        ):
            self._parked = True
            self._entered.set()
            assert self._release.wait(timeout=15), "the K4 park was never released"

    def execute(self, sql: str, params: Any = ()) -> Any:  # noqa: ANN401
        out = self._tx.execute(sql, params)
        self._after(sql, params)
        return out

    def fetchone(self, sql: str, params: Any = ()) -> Any:  # noqa: ANN401
        out = self._tx.fetchone(sql, params)
        self._after(sql, params)
        return out

    def fetchall(self, sql: str, params: Any = ()) -> Any:  # noqa: ANN401
        out = self._tx.fetchall(sql, params)
        self._after(sql, params)
        return out

    def fetchval(self, sql: str, params: Any = ()) -> Any:  # noqa: ANN401
        out = self._tx.fetchval(sql, params)
        self._after(sql, params)
        return out

    def __getattr__(self, name: str) -> Any:  # noqa: ANN401
        return getattr(self._tx, name)


def test_k4_create_lock_races_explicit_change_without_deadlock(
    world: World, db: Database, monkeypatch: pytest.MonkeyPatch
) -> None:
    import contextlib

    from microdrama.contracts.errors import StaleRevision
    from microdrama.references.models import RefKind

    season_id, scope, ep1, _outcome = world.prepared_episode()
    # The change rides ep1 itself: AWAITING_FINAL_REVIEW is a changeable state,
    # its CURRENT script/manifest exist, and prepare cleared the claim column —
    # exactly the explicit-change flow the ordinary final gate reviews (a
    # later-episode manifest would need the lock IMP-01 has not minted yet).
    face = world.row(
        "SELECT id, asset_id FROM reference_versions WHERE season_id = %s "
        "AND ref_kind = 'FACE' AND ref_key = %s",
        (season_id, "face.fon"),
    )
    wardrobe = world.row(
        "SELECT id, asset_id FROM reference_versions WHERE season_id = %s "
        "AND ref_kind = 'WARDROBE' AND ref_key = %s",
        (season_id, "wardrobe.fon.1"),
    )
    assert face is not None and wardrobe is not None
    with world.db.transaction() as tx:  # the derived-from link K4 names
        tx.execute(
            "INSERT INTO asset_lineage (asset_id, source_asset_id) VALUES (%s, %s)",
            (wardrobe["asset_id"], face["asset_id"]),
        )
    package = _approvable_episode_one(world, ep1, season_id, scope)

    # Park the change's supersede transaction right after its first dependent
    # supersede; every other transaction (the approval's included — its member
    # updates carry LOCKED, never SUPERSEDED) passes through untouched.
    entered = threading.Event()
    release = threading.Event()
    bounded = Database.transaction  # the _bounded_races wrapper (the tracer inside)

    @contextlib.contextmanager
    def parking_transaction(self, *, isolation=None, readonly=False):  # noqa: ANN001
        kwargs = {"readonly": readonly}
        if isolation is not None:
            kwargs["isolation"] = isolation
        with bounded(self, **kwargs) as tx:
            yield tx if readonly else _SupersedeParkTx(tx, entered, release)

    monkeypatch.setattr(Database, "transaction", parking_transaction)

    racers = Racers(
        change=lambda: world.service.explicit_change(
            ep1,
            RefKind.FACE,
            "face.fon",
            new_prompt="face anchor: Fon, the daughter reopening the stall. changed",
            reason="k4 race",
        ),
        approval=lambda: world.approve_episode(ep1, package),
    )
    racers.start("change")
    assert entered.wait(timeout=15), (
        f"the change never reached its first supersede: {racers.results}"
    )
    racers.start("approval")
    try:
        assert _wait_for_blocked(db, at_least=1), "the approval never queued on the change's rows"
    finally:
        release.set()
    racers.join()
    racers.assert_no_deadlock()
    # The prelocks serialize the writers on the shared rows: exactly one loses, on
    # the typed revision guard, and only the winner's writes landed.
    losers = [value for value in racers.results.values() if isinstance(value, BaseException)]
    assert len(losers) == 1, racers.results
    assert isinstance(losers[0], StaleRevision), losers
    face_rows = world.rows(
        "SELECT version, state FROM reference_versions WHERE season_id = %s "
        "AND ref_kind = 'FACE' AND ref_key = %s ORDER BY version",
        (season_id, "face.fon"),
    )
    lock_row = world.row("SELECT id FROM identity_locks WHERE season_id = %s", (season_id,))
    if isinstance(racers.results["change"], BaseException):
        assert [row["state"] for row in face_rows] == ["LOCKED"]  # the approval won
        assert lock_row is not None
    else:
        assert face_rows[0]["state"] == "SUPERSEDED" and len(face_rows) == 2  # the change won
        assert lock_row is None  # the approval rolled back whole

"""A-T10 (A2 §10): budget concurrency on real PostgreSQL.

Every race here uses two or more real connections with the pool's bounded
``lock_timeout``, barriers placed exactly as §10 demands (the start barrier sits
BEFORE mutex acquisition; a paused transaction is observed blocked through
``pg_stat_activity``/``pg_blocking_pids`` — never a rendezvous inside the lock
holder, N2R2-10) and asserts the stronger invariant after every interleaving:
``committed ≤ effective + overrun`` at child and season, the §2.2 counter
identities, and no admission-created overrun for ordinary paid admission. Any
raw or translated deadlock or lock-wait timeout in any case is a FAILURE, never
a pass condition (N2R2-10).

Geometry note: per-step caps are ``2M × episode count`` (§2.2 bound), so
near-cap single holds need ``count=10`` seasons (20M steps, 100M envelope) —
the A-T9 arithmetic's shape. The §10 "15 units left, two ~10-unit requests"
boundary is realised as 15M of envelope headroom and two 9.75M requests (each
at its own child limit, the shutdown floor included).

The §8.3b LO-C6 function-body check (the tracer's declared ``7a → 7b`` sequence
vs ``pg_get_functiondef``) is committed in
``tests/integration/persistence/test_migrations.py`` (P3); the LO-C3 race
(``_verify_invoice`` plan-first vs a competing ingester) is covered by the
invoice-vs-ingestion cases below through the public verification path that owns
that helper.
"""

from __future__ import annotations

import threading
import time
import uuid
from datetime import timedelta
from typing import Any
from uuid import UUID

import pytest

from microdrama.contracts.cost import BudgetReservationRequest, ExposureCeilings, UsageReceipt
from microdrama.contracts.enums import (
    BudgetCategory,
    BudgetScopeKind,
    CostBasis,
    PriceUnit,
    Provenance,
    QueueName,
    ReceiptKind,
)
from microdrama.contracts.errors import BudgetExhausted, Conflict, StaleRevision
from microdrama.persistence.db import Database
from microdrama.testing.fakes import fake_price_quote
from microdrama.testing.fakes.common import receipt_id_for

pytestmark = pytest.mark.db

_TOLERATED = (
    Conflict,
    ValueError,  # the repository's model-level refusals (revision monotonicity
    # vs a verification that landed first) — pre-existing outcomes, never a
    # deadlock or timeout
)


def _is_deadlock_or_timeout(exc: BaseException) -> bool:
    """A2R-14: a deadlock or lock-wait timeout is a failure in ANY shape it
    surfaces — the RAW psycopg error, or the TRANSLATED retryable
    ServiceUnavailable production transaction handling raises (sqlstate kept
    in the details)."""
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
    """A2R-14: every connection this file's races use carries a bounded
    PostgreSQL ``lock_timeout`` (a stuck wait fails in seconds, never hangs on
    a thread join), and ``run_in_transaction``'s deadlock RETRIES are disabled
    for these assertions — a deadlock must SURFACE (translated), never be
    silently retried into a pass."""
    import contextlib

    from microdrama.persistence.db import Database as _Db

    original_run = _Db.run_in_transaction

    def no_retry_run(self, fn, *, isolation=None, retries=0):  # noqa: ARG001
        from microdrama.persistence.db import IsolationLevel

        isolation = isolation or IsolationLevel.READ_COMMITTED
        return original_run(self, fn, isolation=isolation, retries=0)

    monkeypatch.setattr(_Db, "run_in_transaction", no_retry_run)
    traced_transaction = _Db.transaction

    @contextlib.contextmanager
    def bounded_transaction(self, *, isolation=None, readonly=False):
        from microdrama.persistence.db import IsolationLevel

        isolation = isolation or IsolationLevel.READ_COMMITTED
        with traced_transaction(self, isolation=isolation, readonly=readonly) as tx:
            tx.execute("SET LOCAL lock_timeout = '15000ms'")
            yield tx

    monkeypatch.setattr(_Db, "transaction", bounded_transaction)


@pytest.fixture
def world(db: Database, offline_settings, tmp_path):
    from microdrama.pipeline.world import build_pipeline_world

    return build_pipeline_world(offline_settings, db)


def _principal(world) -> Any:
    return world.human_owner(f"t10-owner-{uuid.uuid4().hex[:6]}", "pw-t10-conc-01")


def _paid_billing(world) -> None:
    """Billing ingestion/verification posts PROVIDER_REPORTED (measured)
    receipts, which OFFLINE_MOCK refuses as real money — the T045 unit tests'
    ``_paid`` switch, applied before any billing call (never mid-race)."""
    from microdrama.config import Settings
    from microdrama.contracts.enums import ExecutionMode

    world.budget._settings = Settings(
        execution_mode=ExecutionMode.PAID_BENCHMARK,
        paid_requests_enabled=True,
        cloud_resources_enabled=True,
    )


def _gpu_heavy_policy():
    """A-T9's plan CostPolicy (test_budget_hierarchy._gpu_heavy_policy): nearly
    the whole US$10 episode cap on GPU, 250k recovery headroom — near-cap render
    holds are admissible at category level, so the boundary under test (child
    cap or season envelope) is what refuses."""
    from microdrama.contracts.primitives import DEFAULT_BUDGET_ALLOCATION_MICRO_USD
    from microdrama.contracts.season import CostPolicy

    allocation = {key: 0 for key in DEFAULT_BUDGET_ALLOCATION_MICRO_USD}
    allocation[BudgetCategory.GPU_GENERATION] = 9_750_000
    allocation[BudgetCategory.RECOVERY_HEADROOM] = 250_000
    return CostPolicy(allocation_micro_usd=allocation)


def _locked_season(
    world,
    principal,
    *,
    count: int = 2,
    setup_amount: int = 30_000_000,
):
    from microdrama.budget.ledger import SETUP_STEP_KEYS

    result = world.v3_tracks.create_v3_season(
        principal, intake_ref="t10", idempotency_key=f"t10-season-{uuid.uuid4().hex[:8]}"
    )
    season_id = UUID(result["season_id"])
    step_caps = {key: 0 for key in sorted(SETUP_STEP_KEYS)}
    step_caps["step_01"] = setup_amount
    world.budget.approve_setup_budget(
        principal,
        season_id=season_id,
        amount_micro_usd=setup_amount,
        category_deltas={"RESEARCH_SCRIPT_PROMPTS_METADATA": setup_amount},
        step_caps=step_caps,
        reason="T10 setup approval",
        idempotency_key=f"t10-approve-{uuid.uuid4().hex[:8]}",
    )
    with world.db.transaction() as tx:
        episodes = world.v3_tracks.create_v3_episodes_in(
            tx,
            season_id=season_id,
            count=count,
            binding_count=count,  # the binding count these direct tests bind to
            binding_hash="ab" * 32,
            cost_policy=_gpu_heavy_policy(),
        )
    return season_id, episodes


def _paid_price(unit: PriceUnit = PriceUnit.GPU_SECOND):
    """A CONFIG_PRICE_TABLE quote — admissible beside the paid-mode billing
    flows (the FAKE_SYNTHETIC table is offline-only)."""
    from microdrama.contracts.cost import PriceQuote
    from microdrama.contracts.enums import PriceSource

    base = fake_price_quote(unit)
    return PriceQuote(
        currency=base.currency,
        unit=base.unit,
        unit_price_micro_usd=base.unit_price_micro_usd,
        source=PriceSource.CONFIG_PRICE_TABLE,
        price_table_version="t10-paid-table",
        as_of=base.as_of,
    )


def _reserve(
    world,
    *,
    episode_id: UUID,
    worst: int,
    key: str,
    step: str | None = "step_05",
    cleanup: bool = False,
    operation_kind: str = "render.frame",
    category: BudgetCategory = BudgetCategory.GPU_GENERATION,
    expiry_days: int = 90,
    paid: bool = False,
):
    quote = _paid_price() if paid else fake_price_quote(PriceUnit.GPU_SECOND)
    return world.budget.reserve(
        BudgetReservationRequest(
            request_id=uuid.uuid4(),
            semantic_key=key,
            scope_kind=BudgetScopeKind.EPISODE,
            episode_id=episode_id,
            season_id=None,
            category=category,
            queue=QueueName.PRODUCTION,
            provider="fake-runpod",
            operation_kind=operation_kind,
            price=quote,
            ceilings=ExposureCeilings(timeout_ms=60_000, max_units=1),
            worst_case_micro_usd=worst,
            expires_at=quote.as_of + timedelta(days=expiry_days),
            step_key=step,
            is_shutdown_or_cleanup=cleanup,
        )
    )


def _setup_hold(world, season_id: UUID, worst: int, key: str):
    world.budget.reserve(
        BudgetReservationRequest(
            request_id=uuid.uuid4(),
            semantic_key=key,
            scope_kind=BudgetScopeKind.SEASON_SETUP,
            episode_id=None,
            season_id=season_id,
            category=BudgetCategory.RESEARCH_SCRIPT_PROMPTS_METADATA,
            queue=QueueName.PRODUCTION,
            provider="fake-runpod",
            operation_kind="storage.write",
            price=fake_price_quote(PriceUnit.GPU_SECOND),
            ceilings=ExposureCeilings(timeout_ms=60_000, max_units=1),
            worst_case_micro_usd=worst,
            expires_at=fake_price_quote(PriceUnit.GPU_SECOND).as_of + timedelta(days=90),
            step_key="step_01",
        )
    )


def _receipt(
    key: str,
    kind: ReceiptKind,
    amount: int,
    episode_id: UUID | None,
    *,
    reservation: UUID | None = None,
    step: str | None = "step_05",
    category: BudgetCategory = BudgetCategory.GPU_GENERATION,
) -> UsageReceipt:
    return UsageReceipt(
        receipt_id=receipt_id_for("fake-runpod", key),
        provider="fake-runpod",
        provider_receipt_id=key,
        kind=kind,
        cost_basis=CostBasis.SYNTHETIC_FAKE,
        reservation_id=reservation,
        episode_id=episode_id,
        season_id=None,
        category=category,
        amount_micro_usd=amount,
        units=0,
        unit=PriceUnit.GPU_SECOND,
        observed_at=fake_price_quote(PriceUnit.GPU_SECOND).as_of,
        provenance=Provenance.FAKE_SYNTHETIC,
        step_key=step,
    )


def _episode_account(db: Database, episode_id: UUID) -> UUID:
    with db.transaction(readonly=True) as tx:
        return tx.fetchval(
            "SELECT id FROM budget_accounts WHERE episode_id = %s AND scope_kind = 'EPISODE'",
            (episode_id,),
        )


def _accounts(db: Database, season_id: UUID) -> dict[str, list]:
    with db.transaction(readonly=True) as tx:
        rows = tx.fetchall(
            "SELECT id, scope_kind, episode_id, reserved_outstanding_micro_usd AS r, "
            "accrued_micro_usd AS a, settled_micro_usd AS s, overrun_micro_usd AS o, "
            "paid_dispatch_blocked AS b, md_effective_cap(id) AS e "
            "FROM budget_accounts WHERE season_id = %s ORDER BY id",
            (season_id,),
        )
    kinds: dict[str, list] = {}
    for row in rows:
        kinds.setdefault(row["scope_kind"], []).append(row)
    return kinds


def _assert_budget_invariants(db: Database, season_id: UUID) -> None:
    """The stronger post-interleaving invariant (N2-15/N2R2-5): committed ≤
    effective + overrun on every account, the §2.2 counter identities, and the
    parent mirror."""
    kinds = _accounts(db, season_id)
    setup = kinds["SEASON_SETUP"][0]
    season = kinds["SEASON"][0]
    episodes = kinds["EPISODE"]
    for row in [setup, season, *episodes]:
        assert row["r"] + row["a"] + row["s"] <= row["e"] + row["o"], dict(row)
    with db.transaction(readonly=True) as tx:
        steps = tx.fetchall(
            "SELECT step_key, reserved_outstanding_micro_usd AS r, accrued_micro_usd AS a, "
            "settled_micro_usd AS s FROM budget_steps WHERE season_id = %s",
            (season_id,),
        )
    setup_steps = [
        s
        for s in steps
        if s["step_key"] in ("step_01", "step_02", "step_03", "step_04", "step_10", "launch")
    ]
    prod_steps = [
        s for s in steps if s["step_key"] in ("step_05", "step_06", "step_07", "step_08", "step_09")
    ]
    envelope = next(s for s in steps if s["step_key"] == "episode_production")
    for column in ("r", "a", "s"):
        assert sum(s[column] for s in setup_steps) == setup[column], column
        prod_sum = sum(s[column] for s in prod_steps)
        assert prod_sum == envelope[column] == sum(e[column] for e in episodes), column
        assert season[column] == setup[column] + sum(e[column] for e in episodes), column


def _wait_for_blocked(db: Database, *, at_least: int = 1, timeout: float = 20.0) -> bool:
    """True once at least ``at_least`` sessions are blocked on locks."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        with db.transaction(readonly=True) as tx:
            waiting = tx.fetchval(
                "SELECT count(*) FROM pg_stat_activity "
                "WHERE datname = current_database() AND wait_event_type = 'Lock'"
            )
        if waiting >= at_least:
            return True
        time.sleep(0.2)
    return False


def _wait_for_blocked_chain(db: Database, *, timeout: float = 20.0) -> bool:
    """True once some session is blocked on a lock held by a session that is
    itself blocked (A paused mid-chain, B queued behind it) — the §10 barrier
    observation, never a rendezvous inside the lock holder."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        with db.transaction(readonly=True) as tx:
            chained = tx.fetchval(
                "SELECT count(*) FROM pg_stat_activity w "
                "WHERE w.datname = current_database() AND w.wait_event_type = 'Lock' "
                "AND EXISTS (SELECT 1 FROM unnest(pg_blocking_pids(w.pid)) bp "
                "            JOIN pg_stat_activity h ON h.pid = bp "
                "            WHERE h.wait_event_type = 'Lock')"
            )
        if chained:
            return True
        time.sleep(0.2)
    return False


class Racers:
    """N named callables behind ONE start barrier (before any lock acquisition),
    joined from OUTSIDE any lock-holding transaction."""

    def __init__(self, **jobs: Any) -> None:
        self.results: dict[str, Any] = {}
        self._barrier = threading.Barrier(len(jobs))
        self._threads = [
            threading.Thread(target=self._wrap(name, job)) for name, job in jobs.items()
        ]

    def _wrap(self, name: str, job: Any) -> Any:
        def run() -> None:
            self._barrier.wait(timeout=15)
            try:
                self.results[name] = job()
            except BaseException as exc:  # noqa: BLE001 - recorded and asserted below
                self.results[name] = exc

        return run

    def start(self) -> None:
        for thread in self._threads:
            thread.start()

    def join(self, timeout: float = 60.0) -> None:
        for thread in self._threads:
            thread.join(timeout=timeout)
            assert not thread.is_alive(), f"a racer never finished: {self.results}"

    def errors(self) -> dict[str, BaseException]:
        return {
            name: value for name, value in self.results.items() if isinstance(value, BaseException)
        }


def _assert_no_deadlock(errors: dict[str, BaseException]) -> None:
    for name, exc in errors.items():
        assert not _is_deadlock_or_timeout(exc), (name, exc)


def _paused_then_racing(world, db: Database, *, hold_row_sql, paused_job, racing_job):
    """The §10 interleaving harness: the main connection holds one row
    (``hold_row_sql`` → (sql, params)); ``paused_job`` starts FIRST, acquires
    the season mutex and pauses blocked on that row (observed); only then does
    ``racing_job`` start (its start precedes its own mutex attempt) and it is
    observed queued behind the paused holder's mutex. Releasing the row lets
    both finish; returns {name: result-or-error}."""
    results: dict[str, Any] = {}

    def wrap(name, job):
        def run():
            try:
                results[name] = job()
            except BaseException as exc:  # noqa: BLE001 - recorded and asserted below
                results[name] = exc

        return run

    sql, params = hold_row_sql
    paused = threading.Thread(target=wrap("paused", paused_job))
    with db.transaction() as tx:
        tx.fetchval(sql, params)
        paused.start()
        # the paused racer holds the season mutex and blocks on our row
        assert _wait_for_blocked(db, at_least=1), (
            f"the first racer never reached the row: {results}"
        )
        racing = threading.Thread(target=wrap("racing", racing_job))
        racing.start()
        time.sleep(0.5)  # let the racing request reach its mutex attempt
        assert _wait_for_blocked_chain(db), "the racing request never queued on the mutex"
    paused.join(timeout=60)
    assert not paused.is_alive(), results
    racing.join(timeout=60)
    assert not racing.is_alive(), results
    return results


# --- reserve vs reserve at the boundary (N2-15/N2R2-10) --------------------------------------------


def test_reserve_vs_reserve_envelope_binds_exactly_one_admits(world, db: Database) -> None:
    """15M of envelope capacity left, two ~10-unit sibling requests (each at
    its own child limit). A acquires the season mutex and pauses inside its
    chain (blocked on its child row, which the harness holds); B starts after
    A's pause is observed (B's barrier precedes B's own mutex attempt) and is
    observed blocked on THAT mutex; A commits, B re-reads the post-A state and
    refuses at level 4 — exactly one admits, with no admission-created
    overrun."""
    principal = _principal(world)
    season_id, episodes = _locked_season(world, principal, count=10, setup_amount=85_000_000)
    _setup_hold(world, season_id, 85_000_000, "t10-env-setup")  # 15M of 100M left
    kinds = _accounts(db, season_id)
    child0 = _episode_account(db, episodes[0])
    results = _paused_then_racing(
        world,
        db,
        hold_row_sql=(
            "SELECT 1 FROM budget_accounts WHERE id = %s FOR UPDATE",
            (child0,),
        ),
        paused_job=lambda: _reserve(
            world, episode_id=episodes[0], worst=9_750_000, key="t10-env-a"
        ),
        racing_job=lambda: _reserve(
            world, episode_id=episodes[1], worst=9_750_000, key="t10-env-b"
        ),
    )
    errors = {name: value for name, value in results.items() if isinstance(value, BaseException)}
    _assert_no_deadlock(errors)
    assert len(errors) == 1, results  # exactly one refusal
    refused = next(iter(errors.values()))
    assert isinstance(refused, BudgetExhausted)
    assert refused.message == "season envelope exhausted"  # level 4, post-A re-read
    admitted = results["racing"] if "paused" in errors else results["paused"]
    assert admitted.reserved_micro_usd == 9_750_000
    _assert_budget_invariants(db, season_id)
    with db.transaction(readonly=True) as tx:
        assert tx.fetchval("SELECT count(*) FROM cost_overruns") == 0
        assert (
            tx.fetchval(
                "SELECT overrun_micro_usd FROM budget_accounts WHERE id = %s",
                (kinds["SEASON"][0]["id"],),
            )
            == 0
        )


def test_reserve_vs_reserve_child_limit_binds(world, db: Database) -> None:
    """The same boundary with only the CHILD limit binding: the envelope is
    raised out of the way, one child is amended to 15M, and two same-child
    ~10-unit requests race through the paused-mutex interleaving — exactly one
    admits, the refusal names the child cap, no admission-created overrun."""
    principal = _principal(world)
    season_id, episodes = _locked_season(world, principal, count=10, setup_amount=1_000_000)
    kinds = _accounts(db, season_id)
    world.budget.amend_account_cap(
        principal,
        account_id=kinds["SEASON"][0]["id"],
        expected_old_effective=100_000_000,
        expected_revision=0,
        new_effective=200_000_000,
        category_deltas={},
        step_deltas=None,
        reason="T10 child-bound envelope raise",
        idempotency_key=f"t10-env-raise-{uuid.uuid4().hex[:8]}",
    )
    child = _episode_account(db, episodes[0])
    world.budget.amend_account_cap(
        principal,
        account_id=child,
        expected_old_effective=10_000_000,
        expected_revision=0,
        new_effective=15_000_000,
        category_deltas={"GPU_GENERATION": 5_000_000},
        step_deltas=None,
        reason="T10 child cap to 15M",
        idempotency_key=f"t10-child-15-{uuid.uuid4().hex[:8]}",
    )
    results = _paused_then_racing(
        world,
        db,
        hold_row_sql=(
            "SELECT 1 FROM budget_accounts WHERE id = %s FOR UPDATE",
            (child,),
        ),
        paused_job=lambda: _reserve(
            world, episode_id=episodes[0], worst=9_750_000, key="t10-child-a"
        ),
        racing_job=lambda: _reserve(
            world, episode_id=episodes[0], worst=9_750_000, key="t10-child-b"
        ),
    )
    errors = {name: value for name, value in results.items() if isinstance(value, BaseException)}
    _assert_no_deadlock(errors)
    assert len(errors) == 1, results
    refused = next(iter(errors.values()))
    assert isinstance(refused, BudgetExhausted)
    assert refused.message == "episode allowance exhausted"
    _assert_budget_invariants(db, season_id)
    with db.transaction(readonly=True) as tx:
        assert tx.fetchval("SELECT count(*) FROM cost_overruns") == 0


# --- reserve vs amendment --------------------------------------------------------------------------


def test_reserve_races_amendment_raise_between_two_reserves(world, db: Database) -> None:
    """A raise lands between two reserves: R1 fills the envelope exactly, then
    the amendment and R2 race for the season mutex. Whichever wins is legal
    (§10: the second admits against the new effective cap, or refuses against
    the old one — never a deadlock); a fresh R3 admits against the raised cap
    either way, and a stale-revision amendment refuses with StaleRevision."""
    principal = _principal(world)
    season_id, episodes = _locked_season(world, principal, count=10, setup_amount=5_000_000)
    kinds = _accounts(db, season_id)
    season_account = kinds["SEASON"][0]["id"]
    # R1 fills the 100M envelope exactly (5M setup + 10 episodes × 9.5M, each
    # spread over steps 5-9 exactly like the A-T9 arithmetic)
    _setup_hold(world, season_id, 5_000_000, "t10-amd-setup")
    for episode in episodes:
        _spread_hold(world, episode, 9_500_000, f"t10-amd-r1-{episode}")

    racers = Racers(
        amend=lambda: world.budget.amend_account_cap(
            principal,
            account_id=season_account,
            expected_old_effective=100_000_000,
            expected_revision=0,
            new_effective=110_000_000,
            category_deltas={},
            step_deltas=None,
            reason="T10 raise between reserves",
            idempotency_key=f"t10-raise-{uuid.uuid4().hex[:8]}",
        ),
        r2=lambda: _reserve(world, episode_id=episodes[0], worst=200_000, key="t10-amd-r2"),
    )
    racers.start()
    racers.join()
    errors = racers.errors()
    _assert_no_deadlock(errors)
    assert "amend" not in errors, errors  # the amendment always completes
    if "r2" in errors:  # R2 decided against the OLD cap: the typed level-4 refusal
        assert isinstance(errors["r2"], BudgetExhausted), errors
    # against the raised cap a fresh request admits
    r3 = _reserve(world, episode_id=episodes[0], worst=200_000, key="t10-amd-r3")
    assert r3.reserved_micro_usd == 200_000
    # the stale revision refuses (the amendment advanced account_revision to 1)
    with pytest.raises(StaleRevision):
        world.budget.amend_account_cap(
            principal,
            account_id=season_account,
            expected_old_effective=110_000_000,
            expected_revision=0,  # stale: the account is at revision 1
            new_effective=112_000_000,
            category_deltas={},
            step_deltas=None,
            reason="T10 stale amendment",
            idempotency_key=f"t10-stale-{uuid.uuid4().hex[:8]}",
        )
    _assert_budget_invariants(db, season_id)


def _spread_hold(world, episode_id: UUID, total: int, tag: str) -> None:
    """One episode's production holds spread across steps 5-9 (season-wide step
    caps make single near-cap holds inadmissible — the A-T9 arithmetic)."""
    steps = ("step_05", "step_06", "step_07", "step_08", "step_09")
    chunks = [total // 5] * 5
    chunks[0] += total - sum(chunks)
    for step, chunk in zip(steps, chunks, strict=True):
        _reserve(world, episode_id=episode_id, worst=chunk, key=f"{tag}-{step}", step=step)


# --- interleaved siblings: reserve vs settlement vs release vs late billing ------------------------


def test_interleaved_siblings_settlement_release_late_billing(world, db: Database) -> None:
    """Reserve, settlement, release and late billing interleaved on sibling
    accounts behind the start barrier; after every interleaving the invariant
    holds, and an expiry racing a later admission keeps the commitment (money
    never disappears with the hold)."""
    principal = _principal(world)
    season_id, episodes = _locked_season(world, principal, count=2)
    world.budget.amend_account_cap(
        principal,
        account_id=_accounts(db, season_id)["SEASON"][0]["id"],
        expected_old_effective=20_000_000,
        expected_revision=0,
        new_effective=40_000_000,
        category_deltas={},
        step_deltas=None,
        reason="T10 interleaving headroom",
        idempotency_key=f"t10-room-{uuid.uuid4().hex[:8]}",
    )
    steps = ("step_05", "step_06", "step_07")
    for round_index, step in enumerate(steps):
        hold_a = _reserve(
            world,
            episode_id=episodes[0],
            worst=2_000_000,
            key=f"t10-i-a-{round_index}",
            step=step,
        )
        hold_b = _reserve(
            world,
            episode_id=episodes[1],
            worst=1_000_000,
            key=f"t10-i-b-{round_index}",
            step=step,
        )
        racers = Racers(
            settle=lambda hold=hold_a, index=round_index, on=step: world.budget.record_usage(
                _receipt(
                    f"t10-i-s-{index}",
                    ReceiptKind.SETTLEMENT,
                    1_500_000,
                    episodes[0],
                    reservation=hold.id,
                    step=on,
                )
            ),
            late=lambda hold=hold_a, index=round_index, on=step: world.budget.record_usage(
                _receipt(
                    f"t10-i-l-{index}",
                    ReceiptKind.ADJUSTMENT,
                    100_000,
                    episodes[0],
                    reservation=hold.id,
                    step=on,
                )
            ),
            release=lambda hold=hold_b: world.budget.release(
                hold.id, reason="t10 interleaving release"
            ),
            reserve=lambda index=round_index, on=step: _reserve(
                world,
                episode_id=episodes[1],
                worst=500_000,
                key=f"t10-i-c-{index}",
                step=on,
            ),
        )
        racers.start()
        racers.join()
        _assert_no_deadlock(racers.errors())
        assert racers.errors() == {}, racers.results
        _assert_budget_invariants(db, season_id)
    # an expired hold keeps its commitment under race: the clock moves past the
    # 90-day expiry, expire_stale runs against a concurrent admission
    _reserve(world, episode_id=episodes[0], worst=700_000, key="t10-i-exp", step="step_08")
    expiring_account = _episode_account(db, episodes[0])
    kinds = _accounts(db, season_id)
    expiring = next(e for e in kinds["EPISODE"] if e["id"] == expiring_account)
    before = expiring["r"] + expiring["a"] + expiring["s"]
    world.fakes.clock.advance(seconds=60 * 60 * 24 * 91)
    racers = Racers(
        expire=lambda: world.budget.expire_stale(),
        admit=lambda: _reserve(
            world,
            episode_id=episodes[1],
            worst=300_000,
            key="t10-i-post-expiry",
            step="step_08",
            expiry_days=200,
        ),
    )
    racers.start()
    racers.join()
    _assert_no_deadlock(racers.errors())
    assert racers.errors() == {}, racers.results
    assert racers.results["expire"] >= 1  # the aged hold expired
    kinds = _accounts(db, season_id)
    expiring = next(e for e in kinds["EPISODE"] if e["id"] == expiring_account)
    after = expiring["r"] + expiring["a"] + expiring["s"]
    assert after == before, "expiry must keep the commitment (reserved → accrued, never gone)"
    _assert_budget_invariants(db, season_id)


# --- truthful overrun blocks: child-only vs aggregate separated (N2-15) -----------------------------


def test_truthful_overrun_separates_child_from_aggregate(world, db: Database) -> None:
    """A settlement beyond a CHILD cap (aggregate still within cap) records
    cost_overruns and paid_dispatch_blocked on that child only — the sibling
    keeps admitting paid work. A settlement pushing the SEASON aggregate over
    blocks every child. Cleanup stays admitted in both cases."""
    principal = _principal(world)
    season_id, episodes = _locked_season(world, principal, count=10, setup_amount=85_000_000)
    _setup_hold(world, season_id, 85_000_000, "t10-ov-setup")
    kinds = _accounts(db, season_id)
    child0 = _episode_account(db, episodes[0])
    child1 = _episode_account(db, episodes[1])
    # child 0 holds 9M of its 10M cap; an 11M settlement lands beyond it
    hold = _reserve(world, episode_id=episodes[0], worst=9_000_000, key="t10-ov-hold")
    world.budget.record_usage(
        _receipt("t10-ov-s", ReceiptKind.SETTLEMENT, 11_000_000, episodes[0], reservation=hold.id)
    )
    kinds = _accounts(db, season_id)
    over = next(e for e in kinds["EPISODE"] if e["id"] == child0)
    other = next(e for e in kinds["EPISODE"] if e["id"] == child1)
    assert over["b"] is True and over["o"] == 1_000_000
    assert other["b"] is False and other["o"] == 0
    assert kinds["SEASON"][0]["b"] is False  # aggregate within cap (96M ≤ 100M)
    with db.transaction(readonly=True) as tx:
        rows = tx.fetchall(
            "SELECT account_id, amount_micro_usd FROM cost_overruns ORDER BY account_id"
        )
        assert len(rows) == 1 and rows[0]["amount_micro_usd"] == 1_000_000
    # the sibling still admits PAID work; the blocked child refuses it
    assert _reserve(world, episode_id=episodes[1], worst=1_000_000, key="t10-ov-sib")
    with pytest.raises(BudgetExhausted):
        _reserve(world, episode_id=episodes[0], worst=100_000, key="t10-ov-blocked")
    # cleanup is still admitted on the blocked child
    assert _reserve(
        world,
        episode_id=episodes[0],
        worst=100_000,
        key="t10-ov-cleanup",
        cleanup=True,
        operation_kind="pod.stop",
    )
    # now push the SEASON aggregate over: unreserved truthful usage on child 1
    world.budget.record_usage(
        _receipt("t10-ov-s1", ReceiptKind.SETTLEMENT, 10_500_000, episodes[1], reservation=None)
    )
    kinds = _accounts(db, season_id)
    assert kinds["SEASON"][0]["b"] is True  # 107.5M committed > 100M effective
    with pytest.raises(BudgetExhausted):
        _reserve(world, episode_id=episodes[1], worst=100_000, key="t10-ov-agg-1")
    assert _reserve(
        world,
        episode_id=episodes[1],
        worst=100_000,
        key="t10-ov-agg-cleanup",
        cleanup=True,
        operation_kind="pod.stop",
    )
    _assert_budget_invariants(db, season_id)


# --- shutdown proceeds with exhausted caps (N2R2-5) ------------------------------------------------


def test_shutdown_cleanup_admits_on_exhausted_v3_and_refuses_on_v1(world, db: Database) -> None:
    """An authorized cleanup reservation on an over-cap V3 account with
    exhausted categories is admitted with NO budget_transfers row (no unfunded
    transfer attempted); its excess is recorded as overrun (child + parent,
    blocked flags set, charge_id NULL) before the flush. The same request on a
    V1 over-cap account is refused (today's behaviour, OQ-7)."""
    principal = _principal(world)
    season_id, episodes = _locked_season(world, principal, count=10, setup_amount=90_000_000)
    _setup_hold(world, season_id, 90_000_000, "t10-sh-setup")
    # exhaust the child: fill the cap, settle it (categories exhausted with it)
    hold = _reserve(world, episode_id=episodes[0], worst=9_750_000, key="t10-sh-hold")
    world.budget.record_usage(
        _receipt("t10-sh-s", ReceiptKind.SETTLEMENT, 9_750_000, episodes[0], reservation=hold.id)
    )
    cleanup = _reserve(
        world,
        episode_id=episodes[0],
        worst=400_000,
        key="t10-sh-cleanup",
        cleanup=True,
        operation_kind="storage.cleanup",
        category=BudgetCategory.CPU_STORAGE_TRANSFER,
    )
    assert cleanup.reserved_micro_usd == 400_000
    with db.transaction(readonly=True) as tx:
        assert tx.fetchval("SELECT count(*) FROM budget_transfers") == 0
        rows = tx.fetchall(
            "SELECT a.scope_kind, o.amount_micro_usd, o.charge_id "
            "FROM cost_overruns o JOIN budget_accounts a ON a.id = o.account_id "
            "WHERE o.quarantined_profile = 'cleanup' ORDER BY a.scope_kind"
        )
    by_kind = {row["scope_kind"]: row for row in rows}
    assert set(by_kind) == {"EPISODE", "SEASON"}, rows  # child + parent, pre-flush
    assert all(row["charge_id"] is None for row in rows)  # reservation-only exposure
    assert all(row["amount_micro_usd"] == 150_000 for row in rows)
    kinds = _accounts(db, season_id)
    assert (
        next(e for e in kinds["EPISODE"] if e["id"] == _episode_account(db, episodes[0]))["b"]
        is True
        and kinds["SEASON"][0]["b"] is True
    )
    _assert_budget_invariants(db, season_id)

    # the V1 twin: an over-cap V1 episode account refuses the same request
    with db.transaction() as tx:
        from microdrama.testing.seed import seed_episode, seed_season

        v1_season = seed_season(tx)
        v1_episode = seed_episode(tx, v1_season)
        world.budget.open_episode_account(
            tx,
            season_id=v1_season,
            episode_id=v1_episode,
            policy=__import__("microdrama.contracts.season", fromlist=["CostPolicy"]).CostPolicy(),
        )
    # a truthful settlement beyond the V1 cap (overrun recorded, account blocked)
    v1_account_cap = 10_000_000
    world.budget.record_usage(
        _receipt(
            "t10-sh-v1-s",
            ReceiptKind.SETTLEMENT,
            v1_account_cap + 1,
            v1_episode,
            step=None,  # V1 receipts carry no step
            category=BudgetCategory.GPU_GENERATION,
        )
    )
    with pytest.raises(BudgetExhausted):
        _reserve(
            world,
            episode_id=v1_episode,
            worst=400_000,
            key="t10-sh-v1",
            step=None,  # V1 reservations carry no step
            cleanup=True,
            operation_kind="storage.cleanup",
            category=BudgetCategory.CPU_STORAGE_TRANSFER,
        )


# --- settle_billed_lease vs reserve (the C3 fix under race) -----------------------------------------


def _seed_lease(tx, episode_id: UUID, *, pod_id: str, hold: int = 900_000) -> UUID:
    """A runpod pod_leases row + its V3 reservation (step-attributed)."""
    from datetime import UTC, datetime

    t0 = datetime(2026, 11, 2, tzinfo=UTC)
    account = tx.fetchval(
        "SELECT id FROM budget_accounts WHERE episode_id = %s AND scope_kind = 'EPISODE'",
        (episode_id,),
    )
    assert account is not None
    reservation = uuid.uuid4()
    tx.execute(
        "INSERT INTO reservations (id, account_id, request_id, semantic_key, request_hash, "
        "category, queue, provider, operation_kind, price, ceilings, reserved_micro_usd, "
        "state, expires_at, step_key) VALUES (%s, %s, %s, %s, %s, 'GPU_GENERATION', "
        "'production', 'runpod', 'pod.lease', '{}', '{}', %s, 'ACTIVE', %s, 'step_05')",
        (
            reservation,
            account,
            uuid.uuid4(),
            f"t10:{reservation}",
            "0" * 64,
            hold,
            t0 + timedelta(hours=48),
        ),
    )
    tx.execute(
        "UPDATE budget_accounts SET reserved_outstanding_micro_usd = "
        "reserved_outstanding_micro_usd + %s WHERE id = %s",
        (hold, account),
    )
    tx.execute(
        "UPDATE budget_category_allocations SET reserved_outstanding_micro_usd = "
        "reserved_outstanding_micro_usd + %s WHERE account_id = %s AND category = 'GPU_GENERATION'",
        (hold, account),
    )
    tx.execute(
        "UPDATE budget_steps SET reserved_outstanding_micro_usd = "
        "reserved_outstanding_micro_usd + %s WHERE season_id = "
        "(SELECT season_id FROM budget_accounts WHERE id = %s) AND step_key = 'step_05'",
        (hold, account),
    )
    # the envelope row and the parent SEASON account mirror the same hold (§2.2)
    tx.execute(
        "UPDATE budget_steps SET reserved_outstanding_micro_usd = "
        "reserved_outstanding_micro_usd + %s WHERE season_id = "
        "(SELECT season_id FROM budget_accounts WHERE id = %s) "
        "AND step_key = 'episode_production'",
        (hold, account),
    )
    tx.execute(
        "UPDATE budget_accounts SET reserved_outstanding_micro_usd = "
        "reserved_outstanding_micro_usd + %s WHERE id = "
        "(SELECT parent_account_id FROM budget_accounts WHERE id = %s)",
        (hold, account),
    )
    lease = uuid.uuid4()
    tx.execute(
        "INSERT INTO pod_leases (id, provider, pod_id, owned_tag, client_token, "
        "owner_episode_id, reservation_id, lease_state, pod_state, gpu_type, "
        "hourly_price_micro_usd, lease_expires_at, create_requested_at, "
        "compute_window_start_at, compute_window_end_at, stop_verified_at, "
        "terminate_verified_at) VALUES (%s, 'runpod', %s, 'microdrama-owned:t10', %s, %s, %s, "
        "'RELEASED', 'TERMINATED', 'A40', 900, %s, %s, %s, %s, %s, %s)",
        (
            lease,
            pod_id,
            f"tok-{lease}",
            episode_id,
            reservation,
            t0 + timedelta(hours=6),
            t0,
            t0,
            t0 + timedelta(hours=1),
            t0 + timedelta(hours=1),
            t0 + timedelta(hours=1),
        ),
    )
    return lease


def _bucket_observation(
    *,
    pod_id: str,
    start,
    end,
    gpu: int,
    revision: int = 1,
    prior_observation: UUID | None = None,
    prior_raw: str | None = None,
    observed_at=None,
    query_id: UUID | None = None,
    observation_id: UUID | None = None,
):
    from hashlib import sha256

    from microdrama.contracts.cost import (
        RunpodBillingBucketObservation,
        RunpodBillingQueryObservation,
        runpod_bucket_identity_sha256,
    )

    size = int((end - start).total_seconds())
    identity = runpod_bucket_identity_sha256("acct:runpod-t10", pod_id, start, end, size)
    raw_hash = sha256(f"t10:{identity}:{revision}".encode()).hexdigest()
    query_id = query_id or uuid.uuid4()
    observation_id = observation_id or uuid.uuid4()
    aged = observed_at or (end + timedelta(minutes=80))
    query = RunpodBillingQueryObservation(
        query_id=query_id,
        provider_account_ref="acct:runpod-t10",
        requested_window_start=start,
        requested_window_end=end,
        provider_resolved_window_start=start,
        provider_resolved_window_end=end,
        bucket_size_seconds=size,
        raw_response_sha256=raw_hash,
        observed_at=aged,
        result_state="BUCKETS",
        bucket_observation_ids=[observation_id],
    )
    bucket = RunpodBillingBucketObservation(
        observation_id=observation_id,
        query_id=query_id,
        provider_account_ref="acct:runpod-t10",
        pod_id=pod_id,
        bucket_start=start,
        bucket_end=end,
        bucket_size_seconds=size,
        bucket_identity_sha256=identity,
        revision=revision,
        prior_observation_id=prior_observation,
        prior_raw_response_sha256=prior_raw,
        provider_resolved_window_start=start,
        provider_resolved_window_end=end,
        raw_response_sha256=raw_hash,
        observed_at=aged,
        currency="USD",
        total_amount_micro_usd=gpu,
        gpu_amount_micro_usd=gpu,
        cpu_amount_micro_usd=0,
        disk_amount_micro_usd=0,
        finality_state="ALLOCATED_PROVIDER_REPORTED",
    )
    return query, bucket


def _billed_lease(world, db: Database, episode_id: UUID, *, pod_id: str, gpu: int) -> UUID:
    """Drive a lease to BILLED readiness through the REAL billing path: ingest
    its bucket, then verify the invoice period over it."""
    from datetime import UTC, datetime
    from hashlib import sha256

    from microdrama.budget.billing import BillingRepository

    t0 = datetime(2026, 11, 2, tzinfo=UTC)
    hour = timedelta(hours=1)
    with db.transaction() as tx:
        lease = _seed_lease(tx, episode_id, pod_id=pod_id, hold=gpu)
    query, bucket = _bucket_observation(pod_id=pod_id, start=t0, end=t0 + hour, gpu=gpu)
    repository = BillingRepository(world.db, budget_service=world.budget)
    repository.ingest(query, [bucket])
    result = repository.verify_invoice_period(
        provider_account_ref="acct:runpod-t10",
        pod_id=pod_id,
        period_start=t0,
        period_end=t0 + hour,
        amount_micro_usd=gpu,
        currency="USD",
        evidence_sha256=sha256(f"t10-evidence:{pod_id}".encode()).hexdigest(),
        source="INVOICE",
        observed_at=t0 + timedelta(minutes=120),
    )
    assert result.outcome == "MATCHED", result
    return lease


def test_settle_billed_lease_races_reserve_no_deadlock(world, db: Database) -> None:
    """The C3 fix under race (§8.2): conn A settles a BILLED lease on the
    episode while conn B reserves on the same episode's account — both V3, both
    start behind the barrier, serialized with no deadlock and no lock-wait
    timeout; the counters stay consistent."""
    from microdrama.budget.billing import settle_billed_lease

    principal = _principal(world)
    _paid_billing(world)
    season_id, episodes = _locked_season(world, principal, count=2)
    world.budget.amend_account_cap(
        principal,
        account_id=_accounts(db, season_id)["SEASON"][0]["id"],
        expected_old_effective=20_000_000,
        expected_revision=0,
        new_effective=40_000_000,
        category_deltas={},
        step_deltas=None,
        reason="T10 settle race headroom",
        idempotency_key=f"t10-sr-{uuid.uuid4().hex[:8]}",
    )
    lease = _billed_lease(world, db, episodes[0], pod_id="pod-t10-settle", gpu=900_000)
    racers = Racers(
        settle=lambda: settle_billed_lease(
            world.db, world.budget, lease_id=lease, context="t10 race"
        ),
        reserve=lambda: _reserve(
            world, episode_id=episodes[0], worst=1_000_000, key="t10-sr-reserve", paid=True
        ),
    )
    racers.start()
    racers.join()
    _assert_no_deadlock(racers.errors())
    assert racers.errors() == {}, racers.results
    assert racers.results["settle"] == 900_000
    _assert_budget_invariants(db, season_id)


# --- competing ingestion, invoice-vs-ingestion, multi-bucket verification (N2-5/N2R4-2/N2R4-4) ------


def test_competing_ingestion_overlapping_buckets(world, db: Database) -> None:
    """Two connections ingest batches whose bucket sets overlap (the same
    bucket delivered by two concurrent sweeps): both pre-acquire their bucket
    locks in bucket_identity_sha256 order before the budget chain — no
    ``#6 → #7 → #6`` cycle, no deadlock, both complete — and the shared bucket
    is stored once with its charge posted once, never doubled."""
    from datetime import UTC, datetime

    from microdrama.budget.billing import BillingRepository

    principal = _principal(world)
    _paid_billing(world)
    season_id, episodes = _locked_season(world, principal, count=2)
    t0 = datetime(2026, 11, 2, tzinfo=UTC)
    hour = timedelta(hours=1)
    with db.transaction() as tx:
        _seed_lease(tx, episodes[0], pod_id="pod-t10-ing-a", hold=900_000)
        _seed_lease(tx, episodes[1], pod_id="pod-t10-ing-b", hold=900_000)
    repository = BillingRepository(world.db, budget_service=world.budget)
    # the shared bucket: BOTH sweeps deliver it byte-identically under its ONE
    # canonical query (a concurrent double delivery of one provider response —
    # the FK on the bucket's query linkage makes re-linking it to each sweep's
    # own query a different, refused content). A2R-14: BOTH racers must SUCCEED
    # (one stores, one replays the identical content), never a tolerated error.
    query_s, shared = _bucket_observation(
        pod_id="pod-t10-ing-b", start=t0, end=t0 + hour, gpu=300_000
    )

    def sweep(pod: str, window: tuple, gpu: int) -> Any:
        query, bucket = _bucket_observation(pod_id=pod, start=window[0], end=window[1], gpu=gpu)
        repository.ingest(query, [bucket])  # this sweep's own window
        return repository.ingest(query_s, [shared])  # the shared delivery, identically

    racers = Racers(
        one=lambda: sweep("pod-t10-ing-a", (t0, t0 + hour), 400_000),
        two=lambda: sweep("pod-t10-ing-a", (t0 + hour, t0 + 2 * hour), 100_000),
    )
    racers.start()
    racers.join()
    errors = racers.errors()
    _assert_no_deadlock(errors)  # the #6→#7→#6 cycle is the failure mode under test
    assert errors == {}, errors  # A2R-14: competing ingestion — both racers succeed
    with db.transaction(readonly=True) as tx:
        stored = tx.fetchval(
            "SELECT count(*) FROM runpod_billing_buckets WHERE bucket_identity_sha256 = %s",
            (shared.bucket_identity_sha256,),
        )
        accrual = tx.fetchval(
            "SELECT COALESCE(SUM(amount_micro_usd), 0) FROM charges WHERE episode_id = %s",
            (episodes[1],),
        )
    assert stored == 1, "the shared bucket is stored exactly once"
    assert accrual == 300_000, accrual  # posted once, never doubled
    _assert_budget_invariants(db, season_id)


def test_invoice_verification_races_ingestion_no_deadlock(world, db: Database) -> None:
    """An invoice-verification transaction and an ingester with overlapping
    bucket sets: the verification plans its invoice-period + bucket advisories
    and season mutexes at the outermost boundary, so no outer ``#6 → #7 → #6``
    and no deadlock — whichever order they land in, the verification completes
    and the ingester completes with a typed outcome at worst (LO-C3's
    plan-first ruling holds under the same race)."""
    from datetime import UTC, datetime
    from hashlib import sha256

    from microdrama.budget.billing import BillingRepository

    principal = _principal(world)
    _paid_billing(world)
    season_id, episodes = _locked_season(world, principal, count=2)
    t0 = datetime(2026, 11, 2, tzinfo=UTC)
    hour = timedelta(hours=1)
    with db.transaction() as tx:
        _seed_lease(tx, episodes[0], pod_id="pod-t10-inv", hold=900_000)
    repository = BillingRepository(world.db, budget_service=world.budget)
    query_v, bucket_v = _bucket_observation(
        pod_id="pod-t10-inv", start=t0, end=t0 + hour, gpu=600_000
    )
    repository.ingest(query_v, [bucket_v])
    # the competing ingester revises the same bucket (same total)
    query_r, bucket_r = _bucket_observation(
        pod_id="pod-t10-inv",
        start=t0,
        end=t0 + hour,
        gpu=600_000,
        revision=2,
        prior_observation=bucket_v.observation_id,
        prior_raw=bucket_v.raw_response_sha256,
    )

    def verify():
        return repository.verify_invoice_period(
            provider_account_ref="acct:runpod-t10",
            pod_id="pod-t10-inv",
            period_start=t0,
            period_end=t0 + hour,
            amount_micro_usd=600_000,
            currency="USD",
            evidence_sha256=sha256(b"t10-inv-race").hexdigest(),
            source="INVOICE",
            observed_at=t0 + 2 * hour,
        )

    racers = Racers(verify=verify, ingest=lambda: repository.ingest(query_r, [bucket_r]))
    racers.start()
    racers.join()
    errors = racers.errors()
    _assert_no_deadlock(errors)
    assert "verify" not in errors, errors  # the verification always completes
    assert not errors or all(isinstance(exc, _TOLERATED) for exc in errors.values()), (
        errors
    )  # the ingester's outcome is typed at worst
    _assert_budget_invariants(db, season_id)


def test_multi_bucket_verification_with_reconciliation_vs_ingestion(world, db: Database) -> None:
    """N2R4-2: a multi-bucket verification whose inner reconciliation posts
    charges, racing an ingester competing for the same buckets — the sorted
    multi-key blocks (451045/451046/451047/451048/451050) keep it cycle-free;
    the verification completes, the ingester completes typed at worst."""
    from datetime import UTC, datetime
    from hashlib import sha256

    from microdrama.budget.billing import BillingRepository

    principal = _principal(world)
    _paid_billing(world)
    season_id, episodes = _locked_season(world, principal, count=2)
    t0 = datetime(2026, 11, 2, tzinfo=UTC)
    hour = timedelta(hours=1)
    with db.transaction() as tx:
        _seed_lease(tx, episodes[0], pod_id="pod-t10-mb", hold=900_000)
    repository = BillingRepository(world.db, budget_service=world.budget)
    shared_query = uuid.uuid4()
    first_id, second_id = uuid.uuid4(), uuid.uuid4()
    query_f, bucket_f = _bucket_observation(
        pod_id="pod-t10-mb",
        start=t0,
        end=t0 + hour,
        gpu=400_000,
        query_id=shared_query,
        observation_id=first_id,
    )
    _, bucket_s = _bucket_observation(
        pod_id="pod-t10-mb",
        start=t0 + hour,
        end=t0 + 2 * hour,
        gpu=200_000,
        query_id=shared_query,
        observation_id=second_id,
    )
    # one covering 2h query: every bucket's provider-resolved window is the
    # covering window (the provider resolved the whole query at once)
    covering = type(query_f).model_validate(
        query_f.model_dump(mode="python")
        | {
            "requested_window_start": t0,
            "requested_window_end": t0 + 2 * hour,
            "provider_resolved_window_start": t0,
            "provider_resolved_window_end": t0 + 2 * hour,
            "bucket_observation_ids": [first_id, second_id],
        }
    )

    def under_covering(bucket):
        return type(bucket).model_validate(
            bucket.model_dump(mode="python")
            | {
                "provider_resolved_window_start": t0,
                "provider_resolved_window_end": t0 + 2 * hour,
            }
        )

    repository.ingest(covering, [under_covering(bucket_f), under_covering(bucket_s)])
    # the competing ingester revises the second bucket under the same covering
    # window (the prior revision's linkage must stay stable)
    query_r, bucket_r = _bucket_observation(
        pod_id="pod-t10-mb",
        start=t0 + hour,
        end=t0 + 2 * hour,
        gpu=200_000,
        revision=2,
        prior_observation=bucket_s.observation_id,
        prior_raw=bucket_s.raw_response_sha256,
        query_id=uuid.uuid4(),
    )
    query_r = type(query_r).model_validate(
        query_r.model_dump(mode="python")
        | {
            "requested_window_start": t0,
            "requested_window_end": t0 + 2 * hour,
            "provider_resolved_window_start": t0,
            "provider_resolved_window_end": t0 + 2 * hour,
        }
    )
    bucket_r = under_covering(bucket_r)

    def verify():
        return repository.verify_invoice_period(
            provider_account_ref="acct:runpod-t10",
            pod_id="pod-t10-mb",
            period_start=t0,
            period_end=t0 + 2 * hour,
            amount_micro_usd=600_000,
            currency="USD",
            evidence_sha256=sha256(b"t10-mb-race").hexdigest(),
            source="INVOICE",
            observed_at=t0 + 3 * hour,
        )

    racers = Racers(verify=verify, ingest=lambda: repository.ingest(query_r, [bucket_r]))
    racers.start()
    racers.join()
    errors = racers.errors()
    _assert_no_deadlock(errors)
    assert "verify" not in errors, errors
    assert not errors or all(isinstance(exc, _TOLERATED) for exc in errors.values()), errors
    _assert_budget_invariants(db, season_id)


# --- multi-season expiry vs admissions (N2R4-4) ------------------------------------------------------


def test_multi_season_expiry_races_admissions_on_both(world, db: Database) -> None:
    """An expire_stale batch spanning two seasons races admissions on both: all
    required season mutexes are pre-acquired in season_id order, so the batch
    and both admitters complete — no deadlock, invariants intact on both
    seasons."""
    principal = _principal(world)
    season_a, episodes_a = _locked_season(world, principal, count=1)
    season_b, episodes_b = _locked_season(world, principal, count=1)
    _reserve(world, episode_id=episodes_a[0], worst=700_000, key="t10-exp-a")
    _reserve(world, episode_id=episodes_b[0], worst=800_000, key="t10-exp-b")
    world.fakes.clock.advance(seconds=60 * 60 * 24 * 91)
    racers = Racers(
        expire=lambda: world.budget.expire_stale(),
        admit_a=lambda: _reserve(
            world,
            episode_id=episodes_a[0],
            worst=300_000,
            key="t10-exp-admit-a",
            expiry_days=200,
        ),
        admit_b=lambda: _reserve(
            world,
            episode_id=episodes_b[0],
            worst=300_000,
            key="t10-exp-admit-b",
            expiry_days=200,
        ),
    )
    racers.start()
    racers.join()
    _assert_no_deadlock(racers.errors())
    assert racers.errors() == {}, racers.results
    assert racers.results["expire"] >= 2  # both seasons' holds expired in one batch
    _assert_budget_invariants(db, season_a)
    _assert_budget_invariants(db, season_b)


# --- resolve_billing_recovery racing a reserve -------------------------------------------------------


def test_resolve_billing_recovery_races_reserve(world, db: Database) -> None:
    """A human recovery reassignment (451049 → the 7b chain, explicit V3 step
    per A2R-2) racing a reserve on the target episode's account: serialized,
    no deadlock, both complete (A2R-2 restored this race to a V3 target — the
    stepless resolver receipt could not post on V3 accounts before)."""
    from datetime import UTC, datetime

    from microdrama.budget.billing import BillingRepository

    principal = _principal(world)
    _paid_billing(world)
    season_id, episodes = _locked_season(world, principal, count=2)
    t0 = datetime(2026, 11, 2, tzinfo=UTC)
    # a bucket for a pod with NO lease: the whole GPU amount is UNCOVERED and
    # leaves a recovery-pool allocation to reassign
    repository = BillingRepository(world.db, budget_service=world.budget)
    query, bucket = _bucket_observation(
        pod_id="pod-t10-rec", start=t0, end=t0 + timedelta(hours=1), gpu=500_000
    )
    repository.ingest(query, [bucket])
    with db.transaction(readonly=True) as tx:
        allocation = tx.fetchval(
            "SELECT a.allocation_id FROM runpod_billing_allocations a "
            "WHERE a.owner_kind = 'RECOVERY' LIMIT 1"
        )
    assert allocation is not None, "the uncovered portion must leave a recovery allocation"
    racers = Racers(
        resolve=lambda: world.budget.resolve_billing_recovery(
            allocation,
            assigned_episode_id=episodes[0],
            actor_ref="t10-operator",
            reason="T10 recovery race",
            step_key="step_05",
        ),
        reserve=lambda: _reserve(
            world,
            episode_id=episodes[0],
            worst=1_000_000,
            key="t10-rr-reserve",
            paid=True,
        ),
    )
    racers.start()
    racers.join()
    _assert_no_deadlock(racers.errors())
    assert racers.errors() == {}, racers.results
    _assert_budget_invariants(db, season_id)


# --- caller-held child vs md_apply_cap_amendment (LO-C6) ---------------------------------------------


def test_caller_held_child_races_competing_amendment(world, db: Database) -> None:
    """LO-C6 under race: amendment A holds the verified mutex and the child
    account row (the service's conforming 7a → 7b prefix around
    ``md_apply_cap_amendment``) and pauses inside its chain; a competing
    amendment B on the same account queues behind the mutex A holds — observed
    as a block chain — then A commits and B proceeds to a typed StaleRevision.
    Deadlock-free through the function's registered 7a → 7b sequence (§8.3b;
    its pg_get_functiondef body check is P3-committed in
    tests/integration/persistence/test_migrations.py)."""
    principal = _principal(world)
    season_id, episodes = _locked_season(world, principal, count=2)
    child = _accounts(db, season_id)["EPISODE"][0]["id"]

    def amendment(name: str):
        return world.budget.amend_account_cap(
            principal,
            account_id=child,
            expected_old_effective=10_000_000,
            expected_revision=0,
            new_effective=12_000_000,
            category_deltas={"GPU_GENERATION": 2_000_000},
            step_deltas=None,
            reason=f"T10 LO-C6 amendment {name}",
            idempotency_key=f"t10-lc6-{name}-{uuid.uuid4().hex[:8]}",
        )

    results = _paused_then_racing(
        world,
        db,
        hold_row_sql=(
            "SELECT 1 FROM budget_category_allocations WHERE account_id = %s "
            "AND category = 'GPU_GENERATION' FOR UPDATE",
            (child,),
        ),
        paused_job=lambda: amendment("a"),
        racing_job=lambda: amendment("b"),
    )
    errors = {name: value for name, value in results.items() if isinstance(value, BaseException)}
    _assert_no_deadlock(errors)
    assert set(errors) == {"racing"}, results  # exactly B refused, typed
    assert isinstance(errors["racing"], StaleRevision), errors
    with db.transaction(readonly=True) as tx:
        assert (
            tx.fetchval(
                "SELECT count(*) FROM account_cap_amendments WHERE account_id = %s", (child,)
            )
            == 1
        )
        assert (
            tx.fetchval("SELECT amendment_revision FROM budget_accounts WHERE id = %s", (child,))
            == 1
        )


# --- A2 fix round 1: the verification plan snapshot is revalidated under the plan (A2R-1) ------------


def test_invoice_verification_revalidates_its_plan_snapshot(world, db: Database) -> None:
    """A2R-1: ``period_rows`` is read BEFORE the advisory plan is acquired, so an
    ingester that commits a new bucket revision in that window must not be
    compared against the stale snapshot — the verification restarts on a fresh
    snapshot and MATCHES against the revision that is current UNDER the held
    plan (never a false MISMATCHED, never evidence persisted off a stale read)."""
    import hashlib
    from datetime import UTC, datetime

    from microdrama.budget import billing as billing_module
    from microdrama.budget.billing import BillingRepository

    principal = _principal(world)
    _paid_billing(world)
    season_id, episodes = _locked_season(world, principal, count=2)
    t0 = datetime(2026, 11, 2, tzinfo=UTC)
    hour = timedelta(hours=1)
    with db.transaction() as tx:
        _seed_lease(tx, episodes[0], pod_id="pod-a2r1", hold=900_000)
    repository = BillingRepository(world.db, budget_service=world.budget)
    query_1, bucket_1 = _bucket_observation(pod_id="pod-a2r1", start=t0, end=t0 + hour, gpu=500_000)
    repository.ingest(query_1, [bucket_1])
    # the revision the ingester lands between the verification's snapshot read
    # and its plan acquisition: the same bucket restated at 600_000
    query_2, bucket_2 = _bucket_observation(
        pod_id="pod-a2r1",
        start=t0,
        end=t0 + hour,
        gpu=600_000,
        revision=2,
        prior_observation=bucket_1.observation_id,
        prior_raw=bucket_1.raw_response_sha256,
    )
    real_plan = billing_module._plan_billing_advisories
    raced = threading.Event()

    def ingest_then_plan(tx, plan):
        # Codex's A2R-1 reproduction window: the verification has already read
        # its unlocked snapshot (period_rows) and is about to acquire the plan.
        # A separate connection ingests revision 2 NOW — it commits and releases
        # its own advisories before the verification's plan is taken, so the
        # verification proceeds holding a plan built from the revision-1
        # snapshot while the bucket's current revision is 2.
        if not raced.is_set():
            raced.set()
            repository.ingest(query_2, [bucket_2])
        return real_plan(tx, plan)

    original_plan = billing_module._plan_billing_advisories
    billing_module._plan_billing_advisories = ingest_then_plan  # type: ignore[assignment]
    try:
        result = repository.verify_invoice_period(
            provider_account_ref="acct:runpod-t10",
            pod_id="pod-a2r1",
            period_start=t0,
            period_end=t0 + hour,
            amount_micro_usd=600_000,
            currency="USD",
            evidence_sha256=hashlib.sha256(b"a2r1-evidence").hexdigest(),
            source="INVOICE",
            observed_at=t0 + 2 * hour,
        )
    finally:
        billing_module._plan_billing_advisories = original_plan  # type: ignore[assignment]
    assert result.outcome == "MATCHED", result
    assert result.bucket_sum_micro_usd == 600_000, result
    with db.transaction(readonly=True) as tx:
        stored = tx.fetchone(
            "SELECT outcome, bucket_sum_micro_usd FROM runpod_billing_period_evidence "
            "WHERE period_evidence_id = %s",
            (result.period_evidence_id,),
        )
    assert stored["outcome"] == "MATCHED" and stored["bucket_sum_micro_usd"] == 600_000
    _assert_budget_invariants(db, season_id)


def test_ingestion_waits_on_the_per_pod_guard_through_the_revalidation_window(
    world, db: Database
) -> None:
    """A2 fix1b (the A2R-1 residual): the revalidation closes the window BEFORE
    its re-read; the residual window is BETWEEN that final revalidation and the
    evidence insert. The verification parks exactly there — blocked on a table
    lock held across ``runpod_billing_period_evidence``, holding its full plan
    including the per-Pod guard — while an ingester adds the missing middle
    bucket of the SAME Pod. The ingester must queue on that guard (the §10
    blocked-chain observation): only then is the persisted decision serialized
    against the bucket set it was decided on. At the pre-fix base the ingester
    never takes the guard, commits inside the window, and the verification
    persists a false MISMATCHED (bucket sum 500k against the 600k invoice while
    the stored sum is already 600k)."""
    from datetime import UTC, datetime
    from hashlib import sha256

    from microdrama.budget.billing import BillingRepository

    principal = _principal(world)
    _paid_billing(world)
    season_id, _episodes = _locked_season(world, principal, count=2)
    t0 = datetime(2026, 11, 2, tzinfo=UTC)
    hour = timedelta(hours=1)
    pod = "pod-a2fix1b"
    aged = t0 + 3 * hour + timedelta(minutes=90)
    repository = BillingRepository(world.db, budget_service=world.budget)
    # first (200k) + last (300k) under one covering 3h query: stored sum 500k,
    # the middle bucket (100k) is missing — the invoice says 600k
    shared_query = uuid.uuid4()
    first_id, last_id = uuid.uuid4(), uuid.uuid4()
    query_f, bucket_f = _bucket_observation(
        pod_id=pod,
        start=t0,
        end=t0 + hour,
        gpu=200_000,
        query_id=shared_query,
        observation_id=first_id,
        observed_at=aged,
    )
    _, bucket_l = _bucket_observation(
        pod_id=pod,
        start=t0 + 2 * hour,
        end=t0 + 3 * hour,
        gpu=300_000,
        query_id=shared_query,
        observation_id=last_id,
        observed_at=aged,
    )
    covering = type(query_f).model_validate(
        query_f.model_dump(mode="python")
        | {
            "requested_window_start": t0,
            "requested_window_end": t0 + 3 * hour,
            "provider_resolved_window_start": t0,
            "provider_resolved_window_end": t0 + 3 * hour,
            "bucket_observation_ids": [first_id, last_id],
        }
    )

    def under_covering(bucket):
        return type(bucket).model_validate(
            bucket.model_dump(mode="python")
            | {
                "provider_resolved_window_start": t0,
                "provider_resolved_window_end": t0 + 3 * hour,
            }
        )

    repository.ingest(covering, [under_covering(bucket_f), under_covering(bucket_l)])
    # the ingester's delivery: the missing middle bucket under its own query
    query_m, bucket_m = _bucket_observation(
        pod_id=pod, start=t0 + hour, end=t0 + 2 * hour, gpu=100_000
    )

    def verify():
        return repository.verify_invoice_period(
            provider_account_ref="acct:runpod-t10",
            pod_id=pod,
            period_start=t0,
            period_end=t0 + 3 * hour,
            amount_micro_usd=600_000,
            currency="USD",
            evidence_sha256=sha256(b"a2fix1b-pod-guard").hexdigest(),
            source="INVOICE",
            observed_at=aged,
        )

    results: dict[str, Any] = {}

    def wrap(name, job):
        def run():
            try:
                results[name] = job()
            except BaseException as exc:  # noqa: BLE001 - recorded and asserted below
                results[name] = exc

        return run

    verify_thread = threading.Thread(target=wrap("verify", verify))
    ingest_thread = threading.Thread(
        target=wrap("ingest", lambda: repository.ingest(query_m, [bucket_m]))
    )
    with db.transaction() as tx:
        # park the verification BETWEEN its final revalidation and its evidence
        # insert: the exclusive-mode table lock blocks exactly that INSERT (the
        # only conflicting statement the MISMATCHED path issues after the plan)
        tx.execute("LOCK TABLE runpod_billing_period_evidence IN SHARE ROW EXCLUSIVE MODE")
        verify_thread.start()
        assert _wait_for_blocked(db, at_least=1), f"the verification never parked: {results}"
        # the verification now holds its whole plan — including (451050, pod) —
        # past the revalidation; land the middle bucket in that window
        ingest_thread.start()
        chain_seen = _wait_for_blocked_chain(db, timeout=3.0)
    verify_thread.join(timeout=60)
    ingest_thread.join(timeout=60)
    assert not verify_thread.is_alive() and not ingest_thread.is_alive(), results
    errors = {k: v for k, v in results.items() if isinstance(v, BaseException)}
    _assert_no_deadlock(errors)
    assert errors == {}, errors
    with db.transaction(readonly=True) as tx:
        stored_sum = tx.fetchval(
            "SELECT COALESCE(SUM(total_amount_micro_usd), 0) FROM runpod_billing_buckets "
            "WHERE provider_account_ref = %s AND pod_id = %s",
            ("acct:runpod-t10", pod),
        )
    evidence = results["verify"]
    assert chain_seen, (
        "the ingester never queued on the per-Pod guard and committed inside "
        "verification's revalidation→evidence window: the verification then "
        f"persisted {evidence.outcome} with bucket sum "
        f"{evidence.bucket_sum_micro_usd} against the 600000 invoice while the "
        f"stored sum had already become {stored_sum} — the false MISMATCHED of "
        "the A2R-1 residual"
    )
    # serialized on the OLD set (the middle bucket could not commit first); the
    # middle bucket lands strictly after the evidence commit
    assert (evidence.outcome, evidence.bucket_sum_micro_usd) == ("MISMATCHED", 500_000), evidence
    assert stored_sum == 600_000, stored_sum
    _assert_budget_invariants(db, season_id)


# --- A2 fix round 1: complete step attribution on every posting path (A2R-2) -------------------------


def test_recovery_reassignment_posts_on_v3_with_explicit_step(world, db: Database) -> None:
    """A2R-2: an audited recovery reassignment onto a V3 episode posts its
    charge under an explicit, budgeted step — locking and mirroring the step
    and the production envelope in the 7b order. Without a derivation (no
    lease covers the bucket) the stepless path refused on V3; now the resolver
    requires the operator's step and the counters mirror it."""
    from datetime import UTC, datetime

    from microdrama.budget.billing import BillingRepository
    from microdrama.contracts.errors import Conflict as BudgetConflict

    principal = _principal(world)
    _paid_billing(world)
    season_id, episodes = _locked_season(world, principal, count=2)
    t0 = datetime(2026, 11, 2, tzinfo=UTC)
    # a bucket for a pod with NO lease: the whole GPU amount is UNCOVERED and
    # leaves a recovery-pool allocation to reassign onto a V3 episode
    repository = BillingRepository(world.db, budget_service=world.budget)
    query, bucket = _bucket_observation(
        pod_id="pod-a2r2-rec", start=t0, end=t0 + timedelta(hours=1), gpu=500_000
    )
    repository.ingest(query, [bucket])
    with db.transaction(readonly=True) as tx:
        allocation = tx.fetchval(
            "SELECT a.allocation_id FROM runpod_billing_allocations a "
            "WHERE a.owner_kind = 'RECOVERY' LIMIT 1"
        )
    assert allocation is not None
    # the loud refusal: no derivation and no explicit step
    with pytest.raises(BudgetConflict, match="explicit budget step"):
        world.budget.resolve_billing_recovery(
            allocation,
            assigned_episode_id=episodes[0],
            actor_ref="a2r2-operator",
            reason="A2R-2 stepless refusal",
        )
    world.budget.resolve_billing_recovery(
        allocation,
        assigned_episode_id=episodes[0],
        actor_ref="a2r2-operator",
        reason="A2R-2 explicit step reassignment",
        step_key="step_06",
    )
    with db.transaction(readonly=True) as tx:
        charge = tx.fetchone(
            "SELECT step_key, amount_micro_usd FROM charges WHERE provider_receipt_id = %s",
            (f"billing-allocation:{allocation}",),
        )
        assert charge is not None and charge["step_key"] == "step_06"
        step = tx.fetchone(
            "SELECT settled_micro_usd FROM budget_steps WHERE season_id = %s "
            "AND step_key = 'step_06'",
            (season_id,),
        )
        envelope = tx.fetchone(
            "SELECT settled_micro_usd FROM budget_steps WHERE season_id = %s "
            "AND step_key = 'episode_production'",
            (season_id,),
        )
    assert step["settled_micro_usd"] == 500_000  # the step mirror
    assert envelope["settled_micro_usd"] == 500_000  # the envelope mirror
    _assert_budget_invariants(db, season_id)


def test_lease_settlement_carries_the_reservations_step_on_v3(world, db: Database) -> None:
    """A2R-2 (rendering/leases.py): the offline synthetic settlement of a V3
    lease hold derives its step from the reservation's immutable identity —
    the previously stepless linked receipt refused on V3 ("receipt step does
    not match its reservation")."""

    from microdrama.rendering.leases import settle_from_recorded_usage

    principal = _principal(world)
    season_id, episodes = _locked_season(world, principal, count=2)
    with db.transaction() as tx:
        lease = _seed_lease(tx, episodes[0], pod_id="pod-a2r2-lease", hold=900_000)
    # recorded usage on the hold (a step-carrying ACCRUAL through the service);
    # _seed_lease's reservation is a runpod hold, so the receipt names runpod
    with db.transaction(readonly=True) as tx:
        reservation_id = tx.fetchval(
            "SELECT reservation_id FROM pod_leases WHERE id = %s", (lease,)
        )
    accrual = UsageReceipt(
        receipt_id=receipt_id_for("runpod", "a2r2-accrual"),
        provider="runpod",
        provider_receipt_id="a2r2-accrual",
        kind=ReceiptKind.ACCRUAL,
        cost_basis=CostBasis.SYNTHETIC_FAKE,
        reservation_id=reservation_id,
        episode_id=episodes[0],
        season_id=None,
        category=BudgetCategory.GPU_GENERATION,
        amount_micro_usd=400_000,
        units=0,
        unit=PriceUnit.GPU_SECOND,
        observed_at=fake_price_quote(PriceUnit.GPU_SECOND).as_of,
        provenance=Provenance.FAKE_SYNTHETIC,
        step_key="step_05",
    )
    world.budget.record_usage(accrual)
    settled = settle_from_recorded_usage(
        db, world.budget, world.settings, lease_id=lease, context="a2r2"
    )
    assert settled.settled_micro_usd == 400_000
    with db.transaction(readonly=True) as tx:
        settlement = tx.fetchone(
            "SELECT step_key FROM charges WHERE reservation_id = %s AND kind = 'SETTLEMENT'",
            (reservation_id,),
        )
    assert settlement is not None and settlement["step_key"] == "step_05"
    _assert_budget_invariants(db, season_id)


def test_expiry_across_one_seasons_accounts_takes_family_blocks(world, db: Database) -> None:
    """A2R-6 (LOCK-ORDER v1.3 rank 7b): an expiry batch spanning SEVERAL
    accounts of ONE season takes the season's complete family block — SEASON →
    every due child account (id order) → the step block → envelope → categories
    → the due reservations — never per-account interleaved chains (the tracer
    raises on the interleaved order in enforce mode)."""
    principal = _principal(world)
    season_id, episodes = _locked_season(world, principal, count=3)
    _reserve(world, episode_id=episodes[0], worst=700_000, key="a2r6-exp-a", step="step_05")
    _reserve(world, episode_id=episodes[1], worst=800_000, key="a2r6-exp-b", step="step_06")
    _reserve(world, episode_id=episodes[2], worst=900_000, key="a2r6-exp-c", step="step_07")
    world.fakes.clock.advance(seconds=60 * 60 * 24 * 91)
    expired = world.budget.expire_stale()  # enforce mode: the interleaved order raises here
    assert expired == 3
    _assert_budget_invariants(db, season_id)
    with db.transaction(readonly=True) as tx:
        states = tx.fetchall(
            "SELECT r.state FROM reservations r JOIN budget_accounts a ON a.id = r.account_id "
            "WHERE a.season_id = %s ORDER BY r.id",
            (season_id,),
        )
    assert [row["state"] for row in states] == ["EXPIRED"] * 3


# --- A2 fix round 1: the direct _verify_invoice race (A2R-14) and real charge postings ----------


def test_verify_invoice_bucket_races_competing_ingestion_directly(world, db: Database) -> None:
    """A2R-14: the per-bucket ``_verify_invoice`` (LO-C3's plan-first fix)
    raced DIRECTLY against a competing ingester of the same bucket — the
    internal helper public period verification never calls. Both complete:
    the verification holds its 451046+451048 plan before the bucket row, the
    ingester holds its 451045→451046 block first — serialized, no deadlock."""
    from datetime import UTC, datetime

    from microdrama.budget.billing import BillingInvoiceVerification, BillingRepository
    from microdrama.contracts.cost import BillingVerificationResult

    principal = _principal(world)
    _paid_billing(world)
    season_id, episodes = _locked_season(world, principal, count=2)
    t0 = datetime(2026, 11, 2, tzinfo=UTC)
    hour = timedelta(hours=1)
    with db.transaction() as tx:
        _seed_lease(tx, episodes[0], pod_id="pod-a2r14-vi", hold=900_000)
    repository = BillingRepository(world.db, budget_service=world.budget)
    query_1, bucket_1 = _bucket_observation(
        pod_id="pod-a2r14-vi", start=t0, end=t0 + hour, gpu=500_000
    )
    repository.ingest(query_1, [bucket_1])
    query_2, bucket_2 = _bucket_observation(
        pod_id="pod-a2r14-vi",
        start=t0,
        end=t0 + hour,
        gpu=500_000,
        revision=2,
        prior_observation=bucket_1.observation_id,
        prior_raw=bucket_1.raw_response_sha256,
    )
    verification = BillingInvoiceVerification(
        verification_id=uuid.uuid4(),
        provider_account_ref=bucket_1.provider_account_ref,
        bucket_identity_sha256=bucket_1.bucket_identity_sha256,
        bucket_observation_id=bucket_1.observation_id,
        bucket_revision=bucket_1.revision,
        evidence_source="INVOICE",
        evidence_sha256="ab" * 32,
        evidence_observed_at=t0 + 2 * hour,
        verified_at=t0 + 2 * hour,
        currency="USD",
        amount_micro_usd=bucket_1.total_amount_micro_usd,
        result=BillingVerificationResult.MATCHED,
    )

    racers = Racers(
        verify=lambda: repository._verify_invoice(bucket_1, verification),
        ingest=lambda: repository.ingest(query_2, [bucket_2]),
    )
    racers.start()
    racers.join()
    errors = racers.errors()
    _assert_no_deadlock(errors)
    # the revision-2 ingester may win the race (the verification then refuses:
    # the bucket moved) — but the VERIFICATION itself never deadlocks or times
    # out, and whichever order holds, both complete typed
    assert "ingest" not in errors or isinstance(errors["ingest"], _TOLERATED), errors
    assert "verify" not in errors or isinstance(errors["verify"], _TOLERATED), errors
    _assert_budget_invariants(db, season_id)


def test_multi_bucket_verification_posts_real_charges_under_race(world, db: Database) -> None:
    """A2R-14: multi-bucket verification whose MATCHED loop posts REAL,
    non-zero charges — the first bucket was ingested BILLING-ONLY (no budget
    service: durable evidence, no posting), and matched evidence finalizes its
    accrual during verification — while an ingester competes for the second
    bucket. No outer ``#6 → #7 → #6``, no deadlock, the charge exists once."""
    from datetime import UTC, datetime
    from hashlib import sha256

    from microdrama.budget.billing import BillingRepository

    principal = _principal(world)
    _paid_billing(world)
    season_id, episodes = (
        _locked_season(world, count=2) if False else _locked_season(world, principal, count=2)
    )
    t0 = datetime(2026, 11, 2, tzinfo=UTC)
    hour = timedelta(hours=1)
    with db.transaction() as tx:
        _seed_lease(tx, episodes[0], pod_id="pod-a2r14-mb", hold=900_000)
    # bucket F (first hour): ingested BILLING-ONLY — real money, no posting —
    # under a query whose windows span the WHOLE 2h period (the covering-query
    # rule: one completed query must cover the verified period end to end)
    billing_only = BillingRepository(world.db)
    query_f, bucket_f = _bucket_observation(
        pod_id="pod-a2r14-mb", start=t0, end=t0 + hour, gpu=400_000
    )
    query_f = type(query_f).model_validate(
        query_f.model_dump(mode="python")
        | {
            "requested_window_start": t0,
            "requested_window_end": t0 + 2 * hour,
            "provider_resolved_window_start": t0,
            "provider_resolved_window_end": t0 + 2 * hour,
        }
    )
    bucket_f = type(bucket_f).model_validate(
        bucket_f.model_dump(mode="python")
        | {
            "provider_resolved_window_start": t0,
            "provider_resolved_window_end": t0 + 2 * hour,
        }
    )
    billing_only.ingest(query_f, [bucket_f])
    with db.transaction(readonly=True) as tx:
        unposted = tx.fetchval(
            "SELECT count(*) FROM runpod_billing_budget_postings p "
            "JOIN runpod_billing_allocations a ON a.allocation_id = p.allocation_id "
            "JOIN runpod_billing_buckets b ON b.observation_id = a.bucket_observation_id "
            "WHERE b.pod_id = 'pod-a2r14-mb'"
        )
    assert unposted == 0, "the billing-only ingest posted nothing (the premise)"
    # bucket S (second hour): ingested through the FULL repository (posted),
    # under the same 2h provider-resolved covering window (the verified
    # revision carries the prior's resolved windows and must match its
    # synthetic period query)
    repository = BillingRepository(world.db, budget_service=world.budget)
    query_s, bucket_s = _bucket_observation(
        pod_id="pod-a2r14-mb", start=t0 + hour, end=t0 + 2 * hour, gpu=200_000
    )
    query_s = type(query_s).model_validate(
        query_s.model_dump(mode="python")
        | {
            "requested_window_start": t0,
            "requested_window_end": t0 + 2 * hour,
            "provider_resolved_window_start": t0,
            "provider_resolved_window_end": t0 + 2 * hour,
        }
    )
    bucket_s = type(bucket_s).model_validate(
        bucket_s.model_dump(mode="python")
        | {
            "provider_resolved_window_start": t0,
            "provider_resolved_window_end": t0 + 2 * hour,
        }
    )
    repository.ingest(query_s, [bucket_s])
    # the competing ingester revises bucket S while the verification runs
    query_r, bucket_r = _bucket_observation(
        pod_id="pod-a2r14-mb",
        start=t0 + hour,
        end=t0 + 2 * hour,
        gpu=200_000,
        revision=2,
        prior_observation=bucket_s.observation_id,
        prior_raw=bucket_s.raw_response_sha256,
    )
    query_r = type(query_r).model_validate(
        query_r.model_dump(mode="python")
        | {
            "requested_window_start": t0,
            "requested_window_end": t0 + 2 * hour,
            "provider_resolved_window_start": t0,
            "provider_resolved_window_end": t0 + 2 * hour,
        }
    )
    bucket_r = type(bucket_r).model_validate(
        bucket_r.model_dump(mode="python")
        | {
            "provider_resolved_window_start": t0,
            "provider_resolved_window_end": t0 + 2 * hour,
        }
    )

    def verify():
        return repository.verify_invoice_period(
            provider_account_ref="acct:runpod-t10",
            pod_id="pod-a2r14-mb",
            period_start=t0,
            period_end=t0 + 2 * hour,
            amount_micro_usd=600_000,
            currency="USD",
            evidence_sha256=sha256(b"a2r14-mb").hexdigest(),
            source="INVOICE",
            observed_at=t0 + 3 * hour,
        )

    racers = Racers(verify=verify, ingest=lambda: repository.ingest(query_r, [bucket_r]))
    racers.start()
    racers.join()
    errors = racers.errors()
    _assert_no_deadlock(errors)
    assert "verify" not in errors, errors  # the verification always completes
    assert not errors or all(isinstance(exc, _TOLERATED) for exc in errors.values()), errors
    with db.transaction(readonly=True) as tx:
        posted_f = tx.fetchval(
            "SELECT COALESCE(SUM(p.delta_micro_usd), 0)::bigint FROM runpod_billing_budget_postings p "
            "JOIN runpod_billing_allocations a ON a.allocation_id = p.allocation_id "
            "JOIN runpod_billing_buckets b ON b.observation_id = a.bucket_observation_id "
            "WHERE b.pod_id = 'pod-a2r14-mb' AND b.bucket_start = %s",
            (t0,),
        )
        charge_total = tx.fetchval(
            "SELECT COALESCE(SUM(c.amount_micro_usd), 0)::bigint FROM charges c "
            "JOIN reservations r ON r.id = c.reservation_id "
            "JOIN pod_leases l ON l.reservation_id = r.id "
            "WHERE l.pod_id = 'pod-a2r14-mb'"
        )
    assert posted_f == 400_000, "verification posted the un-posted prior allocation"
    # the REAL, non-zero charge posted DURING verification: bucket F's 400k
    # accrues on the lease's reservation (its hour overlaps the compute
    # window). Bucket S's 200k posted at its own ingestion as RECOVERY
    # evidence — its window falls outside the lease, so no second charge.
    assert charge_total == 400_000, (posted_f, charge_total)
    _assert_budget_invariants(db, season_id)

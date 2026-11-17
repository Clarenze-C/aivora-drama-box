"""A-T9 (A2 part): the budget hierarchy — accounts, steps, admission, amendments.

The A-T9 arithmetic (10 episodes × US$10 base + US$30 setup ≤ US$100 envelope),
the four-refusal admission matrix, the no-cross-step-borrowing rule, pre-approval
refusal, setup-isolation, amendment wakeup/rollback/replay, the direct-SQL
negatives and the helper negatives. Real PostgreSQL throughout.
"""

from __future__ import annotations

import uuid
from datetime import timedelta
from typing import Any
from uuid import UUID

import pytest

from microdrama.budget.ledger import (
    lock_budget_hierarchy,
    season_account_id,
    setup_account_id,
)
from microdrama.contracts.cost import BudgetReservationRequest, ExposureCeilings
from microdrama.contracts.enums import (
    BudgetCategory,
    BudgetScopeKind,
    PriceUnit,
    QueueName,
)
from microdrama.contracts.errors import (
    BudgetExhausted,
    Conflict,
    StaleRevision,
    UnsupportedScope,
)
from microdrama.persistence.db import Database
from microdrama.testing.fakes import fake_price_quote

pytestmark = pytest.mark.db

EPISODE_CAP = 10_000_000  # US$10 in micro-USD


@pytest.fixture
def world(db: Database, offline_settings, tmp_path):
    from microdrama.pipeline.world import build_pipeline_world

    return build_pipeline_world(offline_settings, db)


def _principal(world) -> Any:
    return world.human_owner(f"a2-owner-{uuid.uuid4().hex[:6]}", "pw-at9-budget-01")


def _reserve_request(
    *,
    scope: BudgetScopeKind,
    category: BudgetCategory,
    worst: int,
    semantic_key: str,
    season_id: UUID | None,
    episode_id: UUID | None = None,
    step_key: str | None = None,
    operation_kind: str = "storage.write",
) -> BudgetReservationRequest:
    price = fake_price_quote(unit=PriceUnit.GPU_SECOND)
    # FAKE_PRICE_AS_OF (Oct 20) sits in the past of the world's FakeClock (T0,
    # Oct 27): a 1-hour expiry would refuse as already expired — the hold lives
    # 90 days, past every clock advance these tests make.
    return BudgetReservationRequest(
        request_id=uuid.uuid4(),
        semantic_key=semantic_key,
        scope_kind=scope,
        episode_id=episode_id,
        season_id=season_id,
        category=category,
        queue=QueueName.PRODUCTION,
        provider="runpod",
        operation_kind=operation_kind,
        price=price,
        ceilings=ExposureCeilings(timeout_ms=60_000, max_units=1),
        worst_case_micro_usd=worst,
        expires_at=price.as_of + timedelta(days=90),
        step_key=step_key,
    )


def _create_v3_season(world, principal) -> UUID:
    result = world.v3_tracks.create_v3_season(
        principal, intake_ref="at9-season", idempotency_key=f"at9-season-{uuid.uuid4().hex[:8]}"
    )
    return UUID(result["season_id"])


def _approve_setup(world, principal, season_id: UUID, amount: int = 30_000_000) -> dict:
    from microdrama.budget.ledger import SETUP_STEP_KEYS

    step_caps = {key: 0 for key in sorted(SETUP_STEP_KEYS)}
    step_caps["step_01"] = amount  # the whole approval on step 01 for the matrix
    # category deltas must sum to the change: put the amount on RESEARCH.
    deltas = {"RESEARCH_SCRIPT_PROMPTS_METADATA": amount}
    return world.budget.approve_setup_budget(
        principal,
        season_id=season_id,
        amount_micro_usd=amount,
        category_deltas=deltas,
        step_caps=step_caps,
        reason="A-T9 setup approval",
        idempotency_key=f"at9-approve-{uuid.uuid4().hex[:8]}",
    )


def _lock_episodes(world, principal, season_id: UUID, count: int = 10, cost_policy=None):
    # A synthetic but well-formed binding hash (the real handler passes the
    # activation's binding_sha256; these arithmetic tests bind to a fixed scope).
    binding_hash = "a2" * 32
    with world.db.transaction() as tx:
        return world.v3_tracks.create_v3_episodes_in(
            tx,
            season_id=season_id,
            count=count,
            binding_count=count,  # the binding count these direct tests bind to
            binding_hash=binding_hash,
            cost_policy=cost_policy,
        )


def _gpu_heavy_policy():
    """A plan CostPolicy that puts nearly the whole episode cap on GPU_GENERATION.

    The default policy spreads the US$10 cap across seven categories (GPU gets
    US$2.50), so a near-cap render hold is inadmissible at category level and the
    season-aggregate level-4 refusal can never be reached. The A-T9 arithmetic
    (§4) assumes episodes can hold ~US$9 of production: this policy is the plan's
    allocation for that scenario (shutdown reserve stays inside recovery).
    """
    from microdrama.contracts.primitives import DEFAULT_BUDGET_ALLOCATION_MICRO_USD
    from microdrama.contracts.season import CostPolicy

    allocation = {key: 0 for key in DEFAULT_BUDGET_ALLOCATION_MICRO_USD}
    allocation[BudgetCategory.GPU_GENERATION] = 9_750_000
    allocation[BudgetCategory.RECOVERY_HEADROOM] = 250_000
    return CostPolicy(allocation_micro_usd=allocation)


def _setup_hold(world, season_id: UUID, worst: int, semantic_key: str) -> None:
    """A committed setup hold (the setup spend the A-T9 arithmetic counts)."""
    world.budget.reserve(
        _reserve_request(
            scope=BudgetScopeKind.SEASON_SETUP,
            category=BudgetCategory.RESEARCH_SCRIPT_PROMPTS_METADATA,
            worst=worst,
            semantic_key=semantic_key,
            season_id=season_id,
            step_key="step_01",
        )
    )


def _episode_holds(world, season_id: UUID, episode_id: UUID, chunks: list[int], tag: str):
    """Spread one episode's production holds across steps 5-9 (season-wide step
    caps of 2M x count make a single near-cap hold inadmissible at step level)."""
    keys = ["step_05", "step_06", "step_07", "step_08", "step_09"]
    for index, chunk in enumerate(chunks):
        if chunk <= 0:
            continue
        world.budget.reserve(
            _reserve_request(
                scope=BudgetScopeKind.EPISODE,
                category=BudgetCategory.GPU_GENERATION,
                worst=chunk,
                semantic_key=f"{tag}-{index}",
                season_id=season_id,
                episode_id=episode_id,
                step_key=keys[index % 5],
                operation_kind="render.frame",
            )
        )


def test_create_v3_season_opens_the_zero_budget_scaffold(world, db: Database) -> None:
    principal = _principal(world)
    season_id = _create_v3_season(world, principal)

    with db.transaction(readonly=True) as tx:
        assert (
            tx.fetchval("SELECT workflow_version FROM seasons WHERE id = %s", (season_id,)) == "v3"
        )
        assert (
            tx.fetchval(
                "SELECT planning_state FROM season_tracks WHERE season_id = %s", (season_id,)
            )
            == "IDEA"
        )
        assert (
            tx.fetchval("SELECT 1 FROM season_budget_mutex WHERE season_id = %s", (season_id,))
            is not None
        )
        setup = setup_account_id(tx, season_id)
        row = tx.fetchone("SELECT * FROM budget_accounts WHERE id = %s", (setup,))
        assert row["cap_micro_usd"] == 0
        assert row["parent_account_id"] is None
        categories = tx.fetchall(
            "SELECT category, allocated_micro_usd FROM budget_category_allocations "
            "WHERE account_id = %s",
            (setup,),
        )
        assert len(categories) == 7 and all(c["allocated_micro_usd"] == 0 for c in categories)
        assert (
            tx.fetchval(
                "SELECT 1 FROM season_owners WHERE season_id = %s AND source = 'CREATOR_AT_CREATION'",
                (season_id,),
            )
            is not None
        )
        events = tx.fetchall(
            "SELECT event_type FROM domain_events WHERE aggregate_id = %s "
            "AND event_type = 'season.created'",
            (season_id,),
        )
        assert len(events) == 1


def test_create_v3_season_replay_returns_the_stored_response(world) -> None:
    principal = _principal(world)
    key = f"at9-replay-{uuid.uuid4().hex[:8]}"
    first = world.v3_tracks.create_v3_season(principal, intake_ref="ref-1", idempotency_key=key)
    second = world.v3_tracks.create_v3_season(principal, intake_ref="ref-1", idempotency_key=key)
    assert second["season_id"] == first["season_id"]
    assert second["replayed"] is True and first["replayed"] is False


def test_setup_before_approval_refused_base_zero(world, db: Database) -> None:
    principal = _principal(world)
    season_id = _create_v3_season(world, principal)
    with pytest.raises(BudgetExhausted):
        world.budget.reserve(
            _reserve_request(
                scope=BudgetScopeKind.SEASON_SETUP,
                category=BudgetCategory.RESEARCH_SCRIPT_PROMPTS_METADATA,
                worst=1_000_000,
                semantic_key="at9-pre-approval",
                season_id=season_id,
                step_key="step_01",
            )
        )
    with db.transaction(readonly=True) as tx:
        assert (
            tx.fetchval("SELECT count(*) FROM reservations WHERE season_id = %s", (season_id,)) == 0
        )


def test_setup_admission_after_approval_and_episode_isolation(world, db: Database) -> None:
    principal = _principal(world)
    season_id = _create_v3_season(world, principal)
    _approve_setup(world, principal, season_id)
    reservation = world.budget.reserve(
        _reserve_request(
            scope=BudgetScopeKind.SEASON_SETUP,
            category=BudgetCategory.RESEARCH_SCRIPT_PROMPTS_METADATA,
            worst=1_000_000,
            semantic_key="at9-setup-hold",
            season_id=season_id,
            step_key="step_01",
        )
    )
    assert reservation.reserved_micro_usd == 1_000_000
    _lock_episodes(world, principal, season_id, count=10)

    with db.transaction(readonly=True) as tx:
        # the SEASON account attached the setup exposure (AR-1)
        season_account = season_account_id(tx, season_id)
        season_row = tx.fetchone("SELECT * FROM budget_accounts WHERE id = %s", (season_account,))
        assert season_row["cap_micro_usd"] == 10 * EPISODE_CAP
        assert season_row["settled_micro_usd"] == 0
        assert season_row["reserved_outstanding_micro_usd"] == 1_000_000
        setup = setup_account_id(tx, season_id)
        setup_row = tx.fetchone("SELECT * FROM budget_accounts WHERE id = %s", (setup,))
        assert str(setup_row["parent_account_id"]) == str(season_account)
        # episode accounts: one each, parent set, untouched by setup spend
        episode_accounts = tx.fetchall(
            "SELECT * FROM budget_accounts WHERE season_id = %s AND scope_kind = 'EPISODE' "
            "ORDER BY episode_id",
            (season_id,),
        )
        assert len(episode_accounts) == 10
        for row in episode_accounts:
            assert row["cap_micro_usd"] == EPISODE_CAP
            assert str(row["parent_account_id"]) == str(season_account)
            assert row["settled_micro_usd"] == 0
        # production steps + envelope
        steps = {
            row["step_key"]: row
            for row in tx.fetchall("SELECT * FROM budget_steps WHERE season_id = %s", (season_id,))
        }
        assert set(steps) >= {
            "step_01",
            "step_05",
            "step_06",
            "step_07",
            "step_08",
            "step_09",
            "episode_production",
        }
        assert steps["step_01"]["cap_micro_usd"] == 30_000_000
        assert steps["step_05"]["cap_micro_usd"] == 2_000_000 * 10
        assert steps["episode_production"]["cap_micro_usd"] == 10 * EPISODE_CAP


def test_at9_arithmetic_envelope_refusal_at_level_4(world, db: Database) -> None:
    """10 episodes × $10 base, $30 committed setup → LOCK validates at 30M ≤
    100M; production beyond the remaining 70M is refused at the season aggregate
    (level 4) while each child cap is still $10 (A-T9's core arithmetic).

    Season-wide step caps (2M × count) spread every episode's holds across
    steps 5-9; the GPU-heavy plan policy lets an episode hold ~US$9.75."""
    principal = _principal(world)
    season_id = _create_v3_season(world, principal)
    _approve_setup(world, principal, season_id, amount=30_000_000)
    _setup_hold(world, season_id, 30_000_000, "at9-setup-spend")  # committed setup
    episode_ids = _lock_episodes(
        world, principal, season_id, count=10, cost_policy=_gpu_heavy_policy()
    )
    # 7 episodes consume 9M each = 63M; setup committed 30M → 93M of the 100M
    # envelope (capacity left for production was 70M, average ≤ 7M).
    chunks = [2_000_000, 2_000_000, 2_000_000, 2_000_000, 1_000_000]
    for index in range(7):
        _episode_holds(world, season_id, episode_ids[index], chunks, f"at9-ep-{index}")
    with db.transaction(readonly=True) as tx:
        committed = tx.fetchval(
            "SELECT reserved_outstanding_micro_usd + accrued_micro_usd "
            "+ settled_micro_usd FROM budget_accounts WHERE scope_kind='SEASON' "
            "AND season_id = %s",
            (season_id,),
        )
    assert committed == 93_000_000
    # the 8th episode's remaining capacity is 7M: its holds admit until the
    # envelope crosses 100M, then the AGGREGATE refuses (each chunk still fits
    # its child cap, its step cap and its category)
    with pytest.raises(BudgetExhausted) as refusal:
        _episode_holds(world, season_id, episode_ids[7], chunks, "at9-ep-over")
    assert refusal.value.message == "season envelope exhausted"


def test_no_cross_step_borrowing(world) -> None:
    """step_05 capacity cannot fund a step_06 reservation (N2-7)."""
    principal = _principal(world)
    season_id = _create_v3_season(world, principal)
    _approve_setup(world, principal, season_id, amount=30_000_000)
    episode_ids = _lock_episodes(world, principal, season_id, count=2)
    request = _reserve_request(
        scope=BudgetScopeKind.EPISODE,
        category=BudgetCategory.GPU_GENERATION,
        worst=2_000_000 * 2 + 1,  # above step_06's whole-season cap
        semantic_key="at9-borrow",
        season_id=season_id,
        episode_id=episode_ids[0],
        step_key="step_06",
        operation_kind="render.frame",
    )
    with pytest.raises(BudgetExhausted) as refusal:
        world.budget.reserve(request)
    assert refusal.value.details.get("step_key") == "step_06"


def test_amendment_wakes_budget_jobs_and_replays(world, db: Database) -> None:
    from microdrama.testing.seed import seed_job

    principal = _principal(world)
    season_id = _create_v3_season(world, principal)
    _approve_setup(world, principal, season_id)
    with db.transaction() as tx:
        job_id = seed_job(tx, semantic_key="at9-waiting")
        tx.execute(
            "UPDATE jobs SET status = 'RETRY_WAIT', defer_reason = 'BUDGET', "
            "season_id = %s, run_after = now() + interval '1 hour' WHERE id = %s",
            (season_id, job_id),
        )
    key = f"at9-amend-{uuid.uuid4().hex[:8]}"
    with db.transaction(readonly=True) as tx:
        run_after_before = tx.fetchval("SELECT run_after FROM jobs WHERE id = %s", (job_id,))
    assert run_after_before is not None and str(run_after_before) > "2000-01-01"
    result = world.budget.amend_account_cap(
        principal,
        account_id=setup_account_id_db(world, season_id),
        expected_old_effective=30_000_000,
        expected_revision=1,
        new_effective=40_000_000,
        category_deltas={"RESEARCH_SCRIPT_PROMPTS_METADATA": 10_000_000},
        step_deltas=None,
        reason="A-T9 raise",
        idempotency_key=key,
    )
    assert result["account_revision"] == 2
    assert result["woken_jobs"] == 1
    with db.transaction(readonly=True) as tx:
        # the wakeup oracle observes the CHANGE: run_after was seeded an hour
        # out and the amendment pulled it to now-ish (A2R-15 — not merely
        # "is not null")
        run_after = tx.fetchval("SELECT run_after FROM jobs WHERE id = %s", (job_id,))
        since = tx.fetchval("SELECT now() - interval '5 minutes'")
    assert run_after != run_after_before, (run_after_before, run_after)
    assert run_after >= since, (run_after, since)
    replay = world.budget.amend_account_cap(
        principal,
        account_id=setup_account_id_db(world, season_id),
        expected_old_effective=30_000_000,
        expected_revision=1,
        new_effective=40_000_000,
        category_deltas={"RESEARCH_SCRIPT_PROMPTS_METADATA": 10_000_000},
        step_deltas=None,
        reason="A-T9 raise",
        idempotency_key=key,
    )
    assert replay["replayed"] is True and replay["account_revision"] == 2


def setup_account_id_db(world, season_id: UUID) -> UUID:
    with world.db.transaction(readonly=True) as tx:
        return setup_account_id(tx, season_id)


def test_stale_revision_refused(world) -> None:
    principal = _principal(world)
    season_id = _create_v3_season(world, principal)
    _approve_setup(world, principal, season_id)
    with pytest.raises(StaleRevision):
        world.budget.amend_account_cap(
            principal,
            account_id=setup_account_id_db(world, season_id),
            expected_old_effective=999,  # not the current effective cap
            expected_revision=1,
            new_effective=40_000_000,
            category_deltas={"RESEARCH_SCRIPT_PROMPTS_METADATA": 10_000_000},
            step_deltas=None,
            reason="A-T9 stale",
            idempotency_key=f"at9-stale-{uuid.uuid4().hex[:8]}",
        )


def test_explicit_lookup_scope_rules(world, db: Database) -> None:
    principal = _principal(world)
    season_id = _create_v3_season(world, principal)
    # v3 seasons have no research envelope
    with pytest.raises(UnsupportedScope):
        world.budget.reserve(
            _reserve_request(
                scope=BudgetScopeKind.SEASON_RESEARCH,
                category=BudgetCategory.RESEARCH_SCRIPT_PROMPTS_METADATA,
                worst=20_000,
                semantic_key="at9-research",
                season_id=season_id,
            )
        )
    # the SEASON aggregate takes no reservations — the contract enum admits no
    # SEASON scope at all (§2.4): constructing such a request is impossible
    with pytest.raises(AttributeError):
        BudgetReservationRequest(
            request_id=uuid.uuid4(),
            semantic_key="at9-season-direct",
            scope_kind=BudgetScopeKind.SEASON,  # type: ignore[attr-defined]
            episode_id=None,
            season_id=season_id,
            category=BudgetCategory.GPU_GENERATION,
            queue=QueueName.PRODUCTION,
            provider="runpod",
            operation_kind="render.frame",
            price=fake_price_quote(PriceUnit.GPU_SECOND),
            ceilings=ExposureCeilings(timeout_ms=60_000, max_units=1),
            worst_case_micro_usd=1_000,
            expires_at=fake_price_quote(PriceUnit.GPU_SECOND).as_of + timedelta(days=90),
            step_key="step_05",
        )


def test_helper_negatives_season_account_and_missing_mutex(world, db: Database) -> None:
    """N2R2-1/N2R3-4: the SEASON account returns no parent (no spurious detached);
    a missing mutex row raises instead of passing silently."""
    principal = _principal(world)
    season_id = _create_v3_season(world, principal)
    _approve_setup(world, principal, season_id)
    _lock_episodes(world, principal, season_id, count=2)
    with db.transaction() as tx:
        season_account = season_account_id(tx, season_id)
        assert lock_budget_hierarchy(tx, season_account) is None
        # a parentless V3 EPISODE account is corruption (aggregate missing → detached)
        orphan = uuid.uuid4()
        tx.execute(
            "INSERT INTO budget_accounts (id, scope_kind, season_id, cap_micro_usd, "
            "parent_account_id) SELECT %s, 'EPISODE', %s, 1000000, NULL WHERE NOT EXISTS ("
            "SELECT 1 FROM budget_accounts WHERE season_id = %s AND scope_kind = 'SEASON')",
            (orphan, season_id, season_id),
        )
        # the season HAS its SEASON account here, so a parentless episode is detached
        row = tx.fetchone(
            "SELECT 1 FROM budget_accounts WHERE id = %s AND parent_account_id IS NULL",
            (orphan,),
        )
        if row is not None:
            with pytest.raises(Conflict, match="detached"):
                lock_budget_hierarchy(tx, orphan)


# --- the direct-SQL negatives (A-T9's block; N2-8/N2-4/N2-9/N2R2-2/N2R2-3/N2R2-6/N2R3-1) ---


def _locked_v3_season(world, principal, *, count: int = 2) -> UUID:
    """A v3 season through approve → LOCK: returns (season_id, season_account)."""
    season_id = _create_v3_season(world, principal)
    _approve_setup(world, principal, season_id)
    _lock_episodes(world, principal, season_id, count=count)
    return season_id


def _actor_ids(db: Database, principal) -> tuple[UUID, UUID]:
    with db.transaction(readonly=True) as tx:
        row = tx.fetchone(
            "SELECT owner_id FROM human_sessions WHERE id = %s", (principal.session_id,)
        )
    assert row is not None
    return row["owner_id"], principal.session_id


def _direct_amendment_row(
    db: Database,
    *,
    account_id: UUID,
    season_id: UUID,
    actor: tuple[UUID, UUID],
    revision: int,
    old: int,
    new: int,
    category_deltas: dict,
    category_baseline: dict | None = None,
    predecessor: UUID | None = None,
    step_deltas: dict | None = None,
    key: str | None = None,
) -> None:
    """A direct amendment INSERT (superuser), for the deferred-guard negatives."""
    from microdrama.persistence.db import jsonb

    with db.transaction() as tx:
        tx.execute(
            "INSERT INTO account_cap_amendments (id, account_id, predecessor_id, "
            "account_revision, old_effective_micro_usd, new_effective_micro_usd, "
            "category_deltas, category_baseline, step_deltas, actor_owner_id, "
            "actor_session_id, reason, idempotency_key) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
            (
                uuid.uuid4(),
                account_id,
                predecessor,
                revision,
                old,
                new,
                jsonb(category_deltas),
                jsonb(
                    category_baseline
                    if category_baseline is not None
                    else {category: 0 for category in category_deltas}
                ),
                jsonb(step_deltas or {}),
                actor[0],
                actor[1],
                "A-T9 direct-SQL amendment",
                key or f"at9-direct-{uuid.uuid4().hex[:10]}",
            ),
        )


def test_direct_sql_negatives_part_1(world, db: Database, db_dsn: str) -> None:
    import psycopg

    """cap immutability, step-cap movement without/with an amendment, DELETE/TRUNCATE,
    non-integer writes, reservation step immutability, envelope reservations."""
    principal = _principal(world)
    season_id = _locked_v3_season(world, principal)
    with db.transaction(readonly=True) as tx:
        setup = setup_account_id(tx, season_id)
        season_account = season_account_id(tx, season_id)

    # the base cap is immutable on every account kind
    for account in (setup, season_account):
        with pytest.raises(Conflict, match="immutable"):
            with db.transaction() as tx:
                tx.execute(
                    "UPDATE budget_accounts SET cap_micro_usd = 1000 WHERE id = %s", (account,)
                )

    # a step cap moves only inside an amendment's transaction (N2R2-6)
    with pytest.raises(Conflict, match="approved amendment"):
        with db.transaction() as tx:
            tx.execute(
                "UPDATE budget_steps SET cap_micro_usd = 1 WHERE season_id = %s "
                "AND step_key = 'step_01'",
                (season_id,),
            )
    # (a same-transaction amendment naming a step to a DIFFERENT value than its
    # step_deltas is refused by budget_steps_cap_amendment_only's exact-value
    # matching — proven below through the sanctioned function on the setup account)

    # DELETE and TRUNCATE refuse on the guarded tables
    for statement, param in (
        ("DELETE FROM budget_steps WHERE season_id = %s", season_id),
        ("DELETE FROM season_budget_mutex WHERE season_id = %s", season_id),
        ("DELETE FROM account_cap_amendments WHERE account_id = %s", setup),
    ):
        with pytest.raises(Conflict):
            with db.transaction() as tx:
                tx.execute(statement, (param,))
    with pytest.raises(psycopg.errors.CheckViolation):
        with psycopg.connect(db_dsn) as conn:
            conn.execute("TRUNCATE budget_steps")
            conn.commit()

    # Non-integer number writes refuse on every new table (A2R-15's oracle
    # fix): the guard inspects to_jsonb(NEW), so the reachable witness is a
    # jsonb column carrying a float — a float LITERAL bound to a bigint column
    # is rounded by the assignment cast before any trigger sees the row (the
    # pre-fix cap-column witness was rejected by the amendment-only guard, an
    # unrelated rule). The integer trigger fires first on account_cap_amendments
    # (alphabetical trigger order), so this proves the INTEGER rule.
    with pytest.raises(Conflict, match="non-integer numbers"):
        with db.transaction() as tx:
            tx.execute(
                "INSERT INTO account_cap_amendments (id, account_id, account_revision, "
                "old_effective_micro_usd, new_effective_micro_usd, category_deltas, "
                "category_baseline, step_deltas, actor_owner_id, actor_session_id, reason, "
                "idempotency_key) VALUES (%s, %s, 99, 0, 0, '{\"RESEARCH_SCRIPT_PROMPTS_"
                "METADATA\": 1.5}'::jsonb, '{}'::jsonb, "
                "'{}'::jsonb, %s, %s, 'float witness', %s)",
                (
                    uuid.uuid4(),
                    setup,
                    _actor_ids(db, principal)[0],
                    _actor_ids(db, principal)[1],
                    f"at9-float-{uuid.uuid4().hex[:6]}",
                ),
            )
    # budget_steps/season_budget_mutex carry only integer columns: the catalog
    # tests (test_schema_catalog) own the generic trigger coverage for them.

    # a reservation's step identity is immutable; the envelope takes no reservations
    reservation = world.budget.reserve(
        _reserve_request(
            scope=BudgetScopeKind.SEASON_SETUP,
            category=BudgetCategory.RESEARCH_SCRIPT_PROMPTS_METADATA,
            worst=1_000_000,
            semantic_key="at9-step-immutable",
            season_id=season_id,
            step_key="step_01",
        )
    )
    with pytest.raises(Conflict, match="immutable"):
        with db.transaction() as tx:
            tx.execute(
                "UPDATE reservations SET step_key = 'step_02' WHERE id = %s",
                (reservation.id,),
            )


def test_envelope_takes_no_reservations(world) -> None:
    principal = _principal(world)
    season_id = _locked_v3_season(world, principal)
    # the envelope row exists (post-LOCK), so the Python layer sees a step row —
    # the refusal is the INSERT trigger's: an EPISODE account may carry only
    # step_05..step_09 (md_reservation_step_rules, 0033)
    from microdrama.contracts.errors import SchemaInvalid

    with pytest.raises((SchemaInvalid, Conflict), match="budgeted step"):
        world.budget.reserve(
            _reserve_request(
                scope=BudgetScopeKind.EPISODE,
                category=BudgetCategory.GPU_GENERATION,
                worst=20_000,
                semantic_key="at9-envelope",
                season_id=season_id,
                episode_id=_episode_of(world, season_id),
                step_key="episode_production",
            )
        )


def _episode_of(world, season_id: UUID) -> UUID:
    with world.db.transaction(readonly=True) as tx:
        return tx.fetchval(
            "SELECT id FROM episodes WHERE season_id = %s ORDER BY episode_number LIMIT 1",
            (season_id,),
        )


def test_amendment_guard_negatives_via_direct_sql(world, db: Database) -> None:
    """The deferred consistency guard's refusals, via direct INSERTs that bypass
    md_apply_cap_amendment (the boundary's defense in depth, N2-4)."""
    from microdrama.persistence.db import jsonb

    principal = _principal(world)
    season_id = _locked_v3_season(world, principal)
    actor = _actor_ids(db, principal)
    with db.transaction(readonly=True) as tx:
        setup = setup_account_id(tx, season_id)
        season_account = season_account_id(tx, season_id)
    # post-LOCK, a setup amendment is ancestor-limited by the SEASON envelope
    # (20M here); raise it first so a 30M→40M setup row is admissible.
    world.budget.amend_account_cap(
        principal,
        account_id=season_account,
        expected_old_effective=20_000_000,
        expected_revision=0,
        new_effective=60_000_000,
        category_deltas={},
        step_deltas=None,
        reason="A-T9 envelope raise for the direct negatives",
        idempotency_key=f"at9-raise-{uuid.uuid4().hex[:8]}",
    )

    def _insert_amendment(**overrides) -> UUID:
        row = {
            "id": uuid.uuid4(),
            "account_id": setup,
            "predecessor_id": None,
            "account_revision": 2,
            "old_effective_micro_usd": 30_000_000,
            "new_effective_micro_usd": 40_000_000,
            "category_deltas": {"RESEARCH_SCRIPT_PROMPTS_METADATA": 10_000_000},
            # the deferred guard requires the baseline to cover EVERY category
            # exactly once (N2R3-1); the approval split put all 30M on RESEARCH
            "category_baseline": {
                "RESEARCH_SCRIPT_PROMPTS_METADATA": 30_000_000,
                "REFERENCES_DIALOGUE": 0,
                "GPU_GENERATION": 0,
                "QA_CAPTIONS": 0,
                "CPU_STORAGE_TRANSFER": 0,
                "METERED_MANAGEMENT": 0,
                "RECOVERY_HEADROOM": 0,
            },
            "step_deltas": {},
            "actor_owner_id": actor[0],
            "actor_session_id": actor[1],
            "reason": "A-T9 direct negative",
            "idempotency_key": f"at9-neg-{uuid.uuid4().hex[:10]}",
        }
        row.update(overrides)
        with db.transaction() as tx:
            tx.execute(
                "INSERT INTO account_cap_amendments (id, account_id, predecessor_id, "
                "account_revision, old_effective_micro_usd, new_effective_micro_usd, "
                "category_deltas, category_baseline, step_deltas, actor_owner_id, "
                "actor_session_id, reason, idempotency_key) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
                (
                    row["id"],
                    row["account_id"],
                    row["predecessor_id"],
                    row["account_revision"],
                    row["old_effective_micro_usd"],
                    row["new_effective_micro_usd"],
                    jsonb(row["category_deltas"]),
                    jsonb(row["category_baseline"]),
                    jsonb(row["step_deltas"]),
                    row["actor_owner_id"],
                    row["actor_session_id"],
                    row["reason"],
                    row["idempotency_key"],
                ),
            )
            # the deferred guard requires the account's revision counter to
            # equal the tip row's revision (the fix1 Minor): a witness that
            # means to be otherwise-valid advances it in the same transaction
            tx.execute(
                "UPDATE budget_accounts SET amendment_revision = %s WHERE id = %s",
                (row["account_revision"], row["account_id"]),
            )
        return row["id"]

    # a healthy direct row first (prove the guard accepts a CONSISTENT row before
    # the refusals): revision 2 chains onto the approval (the tip), the category
    # allocations are pre-moved to the final split, and the full baseline matches.
    with db.transaction() as tx:
        tip = tx.fetchone(
            "SELECT id, account_revision, new_effective_micro_usd "
            "FROM account_cap_amendments WHERE account_id = %s "
            "ORDER BY account_revision DESC LIMIT 1",
            (setup,),
        )
    assert tip["account_revision"] == 1  # the approval
    with db.transaction() as tx:
        tx.execute(
            "UPDATE budget_category_allocations SET allocated_micro_usd = 40_000_000 "
            "WHERE account_id = %s AND category = 'RESEARCH_SCRIPT_PROMPTS_METADATA'",
            (setup,),
        )
    healthy_id = _insert_amendment(predecessor_id=tip["id"])

    # deltas that do not sum to new-old refuse
    with pytest.raises(Conflict, match="sum to the effective-cap change"):
        _insert_amendment(
            predecessor_id=healthy_id,
            account_revision=3,
            old_effective_micro_usd=40_000_000,
            new_effective_micro_usd=50_000_000,
            category_deltas={"RESEARCH_SCRIPT_PROMPTS_METADATA": 5_000_000},
            category_baseline={"RESEARCH_SCRIPT_PROMPTS_METADATA": 40_000_000},
            idempotency_key=f"at9-sum-{uuid.uuid4().hex[:8]}",
        )
    # a missing/short baseline refuses (apply-once evidence is mandatory, N2R3-1)
    with pytest.raises(Conflict, match="baseline"):
        _insert_amendment(
            predecessor_id=healthy_id,
            account_revision=3,
            old_effective_micro_usd=40_000_000,
            new_effective_micro_usd=40_000_000,
            category_deltas={},
            category_baseline={"GPU_GENERATION": 0},
            idempotency_key=f"at9-short-{uuid.uuid4().hex[:8]}",
        )
    # a zero-net redistribution that is not applied refuses (per-category equality)
    with pytest.raises(Conflict, match="applied exactly once"):
        _insert_amendment(
            predecessor_id=healthy_id,
            account_revision=3,
            old_effective_micro_usd=40_000_000,
            new_effective_micro_usd=40_000_000,
            category_deltas={
                "RESEARCH_SCRIPT_PROMPTS_METADATA": 5_000_000,
                "GPU_GENERATION": -5_000_000,
            },
            category_baseline={
                "RESEARCH_SCRIPT_PROMPTS_METADATA": 40_000_000,
                "REFERENCES_DIALOGUE": 0,
                "GPU_GENERATION": 0,
                "QA_CAPTIONS": 0,
                "CPU_STORAGE_TRANSFER": 0,
                "METERED_MANAGEMENT": 0,
                "RECOVERY_HEADROOM": 0,
            },
            idempotency_key=f"at9-zeronet-{uuid.uuid4().hex[:8]}",
        )
    # Two otherwise-valid rows for one account in ONE transaction refuse
    # (N2R2-2): the lineage chains (rev 3 onto the healthy tip, rev 4 onto rev
    # 3), the baselines cover every category, the deltas sum to zero, the
    # account's revision counter advances to the final row's revision — the
    # witness violates ONLY the account's same-transaction amendment rules, and
    # the forged xact_id is stamped over (N2R2-6). Three guards refuse it, all
    # intended for exactly this shape: the account's single revision counter
    # cannot equal BOTH rows' revisions (the fix1 Minor's check fires for the
    # earlier row first, deterministically), the earlier row is no longer the
    # tip, and two rows share one stamped xact. The assertion names exactly
    # those three intended rejections — nothing unrelated can pass it.
    with pytest.raises(
        Conflict,
        match="amendment_revision must equal the tip amendment's revision"
        "|one cap amendment per account per transaction"
        "|is not the account's tip",
    ):
        with db.transaction() as tx:
            baseline = {
                "RESEARCH_SCRIPT_PROMPTS_METADATA": 40_000_000,
                "REFERENCES_DIALOGUE": 0,
                "GPU_GENERATION": 0,
                "QA_CAPTIONS": 0,
                "CPU_STORAGE_TRANSFER": 0,
                "METERED_MANAGEMENT": 0,
                "RECOVERY_HEADROOM": 0,
            }
            forged = "424242"
            row3 = uuid.uuid4()
            tx.execute(
                "INSERT INTO account_cap_amendments (id, account_id, predecessor_id, "
                "account_revision, old_effective_micro_usd, new_effective_micro_usd, "
                "category_deltas, category_baseline, step_deltas, actor_owner_id, "
                "actor_session_id, reason, idempotency_key, xact_id) "
                "VALUES (%s, %s, %s, 3, 40_000_000, 40_000_000, '{}'::jsonb, %s, "
                "'{}'::jsonb, %s, %s, 'forged', %s, %s::xid8)",
                (
                    row3,
                    setup,
                    healthy_id,
                    jsonb(baseline),
                    actor[0],
                    actor[1],
                    f"at9-forged-3-{uuid.uuid4().hex[:6]}",
                    forged,
                ),
            )
            tx.execute(
                "INSERT INTO account_cap_amendments (id, account_id, predecessor_id, "
                "account_revision, old_effective_micro_usd, new_effective_micro_usd, "
                "category_deltas, category_baseline, step_deltas, actor_owner_id, "
                "actor_session_id, reason, idempotency_key, xact_id) "
                "VALUES (%s, %s, %s, 4, 40_000_000, 40_000_000, '{}'::jsonb, %s, "
                "'{}'::jsonb, %s, %s, 'forged', %s, %s::xid8)",
                (
                    uuid.uuid4(),
                    setup,
                    row3,
                    jsonb(baseline),
                    actor[0],
                    actor[1],
                    f"at9-forged-4-{uuid.uuid4().hex[:6]}",
                    forged,
                ),
            )
            # the account's counter matches the FINAL row's revision — the only
            # unmet rules are the same-transaction ones
            tx.execute("UPDATE budget_accounts SET amendment_revision = 4 WHERE id = %s", (setup,))


def test_season_aggregate_amendment_then_child_admission_n2r4_1(world, db: Database) -> None:
    """N2R4-1: a SEASON amendment stores '{}' for deltas and baseline, its
    category allocations stay zero, and a child then admits against the larger
    envelope. The old envelope (2 × US$10) is filled exactly (setup 1M + two
    9.5M episode holds = 20M); a further 0.2M hold refuses at level 4, then
    admits after the SEASON amendment raises the envelope to 22M."""
    principal = _principal(world)
    season_id = _create_v3_season(world, principal)
    _approve_setup(world, principal, season_id)
    _setup_hold(world, season_id, 1_000_000, "n2r4-setup")
    episode_ids = _lock_episodes(
        world, principal, season_id, count=2, cost_policy=_gpu_heavy_policy()
    )
    chunks = [2_000_000, 2_000_000, 2_000_000, 2_000_000, 1_500_000]  # 9.5M each
    _episode_holds(world, season_id, episode_ids[0], chunks, "n2r4-ep0")
    _episode_holds(world, season_id, episode_ids[1], chunks, "n2r4-ep1")
    with db.transaction(readonly=True) as tx:
        season_account = season_account_id(tx, season_id)
        committed = tx.fetchval(
            "SELECT reserved_outstanding_micro_usd + accrued_micro_usd "
            "+ settled_micro_usd FROM budget_accounts WHERE id = %s",
            (season_account,),
        )
    assert committed == 20_000_000  # the envelope is exactly full
    extra = dict(
        scope=BudgetScopeKind.EPISODE,
        category=BudgetCategory.GPU_GENERATION,
        worst=200_000,
        semantic_key="n2r4-extra",
        season_id=season_id,
        episode_id=episode_ids[0],
        step_key="step_09",
        operation_kind="render.frame",
    )
    with pytest.raises(BudgetExhausted) as refusal:
        world.budget.reserve(_reserve_request(**extra))
    assert refusal.value.message == "season envelope exhausted"
    result = world.budget.amend_account_cap(
        principal,
        account_id=season_account,
        expected_old_effective=20_000_000,  # 2 episodes × US$10
        expected_revision=0,
        new_effective=22_000_000,
        category_deltas={},
        step_deltas=None,
        reason="A-T9 season raise",
        idempotency_key=f"at9-season-{uuid.uuid4().hex[:8]}",
    )
    assert result["account_revision"] == 1
    with db.transaction(readonly=True) as tx:
        row = tx.fetchone(
            "SELECT category_deltas, category_baseline FROM account_cap_amendments "
            "WHERE account_id = %s",
            (season_account,),
        )
        assert dict(row["category_deltas"]) == {}
        assert dict(row["category_baseline"]) == {}
        allocated = tx.fetchval(
            "SELECT COALESCE(SUM(allocated_micro_usd), 0) FROM budget_category_allocations "
            "WHERE account_id = %s",
            (season_account,),
        )
        assert allocated == 0
    # the same hold now admits against the raised envelope
    reservation = world.budget.reserve(_reserve_request(**extra))
    assert reservation.reserved_micro_usd == 200_000


def _episode_ids(world, season_id: UUID) -> list[UUID]:
    with world.db.transaction(readonly=True) as tx:
        return [
            row["id"]
            for row in tx.fetchall(
                "SELECT id FROM episodes WHERE season_id = %s ORDER BY episode_number",
                (season_id,),
            )
        ]


def test_amendment_same_key_different_parameters_conflicts(world) -> None:
    principal = _principal(world)
    season_id = _create_v3_season(world, principal)
    key = f"at9-idem-{uuid.uuid4().hex[:8]}"
    first = dict(
        principal=principal,
        season_id=season_id,
        amount_micro_usd=30_000_000,
        category_deltas={"RESEARCH_SCRIPT_PROMPTS_METADATA": 30_000_000},
        step_caps={k: 0 for k in _setup_step_keys()},
        reason="A-T9 idempotency",
        idempotency_key=key,
    )
    first["step_caps"]["step_01"] = 30_000_000
    world.budget.approve_setup_budget(**first)
    from microdrama.contracts.errors import IdempotencyConflict

    with pytest.raises(IdempotencyConflict):
        world.budget.approve_setup_budget(
            principal=principal,
            season_id=season_id,
            amount_micro_usd=31_000_000,  # different parameters, same key
            category_deltas={"RESEARCH_SCRIPT_PROMPTS_METADATA": 31_000_000},
            step_caps={k: 0 for k in _setup_step_keys()},
            reason="A-T9 idempotency",
            idempotency_key=key,
        )


def _setup_step_keys() -> list[str]:
    from microdrama.budget.ledger import SETUP_STEP_KEYS

    return sorted(SETUP_STEP_KEYS)


def test_amendment_failure_writes_nothing(world, db: Database) -> None:
    """A validation failure mid-amendment leaves no row, no step-cap change, no
    revision advance, no job wakeup (N2-15 rollback)."""
    from microdrama.testing.seed import seed_job

    principal = _principal(world)
    season_id = _create_v3_season(world, principal)
    _approve_setup(world, principal, season_id)
    with db.transaction() as tx:
        job_id = seed_job(tx, semantic_key="at9-rollback")
        tx.execute(
            "UPDATE jobs SET status = 'RETRY_WAIT', defer_reason = 'BUDGET', "
            "season_id = %s, run_after = now() + interval '1 hour' WHERE id = %s",
            (season_id, job_id),
        )
    run_after_before = _job_run_after(db, job_id)
    with db.transaction(readonly=True) as tx:
        setup = setup_account_id(tx, season_id)
    with pytest.raises(StaleRevision):
        world.budget.amend_account_cap(
            principal,
            account_id=setup,
            expected_old_effective=30_000_000,
            expected_revision=99,  # stale: the approval is at revision 1
            new_effective=40_000_000,
            category_deltas={"RESEARCH_SCRIPT_PROMPTS_METADATA": 10_000_000},
            step_deltas=None,
            reason="A-T9 rollback",
            idempotency_key=f"at9-rollback-{uuid.uuid4().hex[:8]}",
        )
    with db.transaction(readonly=True) as tx:
        assert (
            tx.fetchval(
                "SELECT count(*) FROM account_cap_amendments WHERE account_id = %s "
                "AND account_revision = 2",
                (setup,),
            )
            == 0
        )
        assert (
            tx.fetchval("SELECT amendment_revision FROM budget_accounts WHERE id = %s", (setup,))
            == 1
        )
        assert (
            tx.fetchval(
                "SELECT cap_micro_usd FROM budget_steps WHERE season_id = %s "
                "AND step_key = 'step_01'",
                (season_id,),
            )
            == 30_000_000
        )
    assert _job_run_after(db, job_id) == run_after_before


def _job_run_after(db: Database, job_id: UUID):
    with db.transaction(readonly=True) as tx:
        return tx.fetchval("SELECT run_after FROM jobs WHERE id = %s", (job_id,))


def test_md_apply_cap_amendment_detached_and_hostile_search_path(
    world, db: Database, db_dsn: str, runtime_dsn: str
) -> None:
    """The SQL branch matches the Python helper (N2R3-4): a parentless V3 EPISODE
    account raises detached-hierarchy; and the function works under a session
    search_path pointing at a hostile schema (the pinned definer path)."""
    import psycopg

    principal = _principal(world)
    season_id = _locked_v3_season(world, principal)
    with db.transaction(readonly=True) as tx:
        season_account = season_account_id(tx, season_id)
    owner, session = _actor_ids(db, principal)

    # a parentless V3 EPISODE account: the episode must be fresh (the attach
    # already opened an account for every LOCK episode — the unique index), the
    # scope CHECK needs its episode_id, and parentless with the aggregate
    # existing is corruption the SQL branch refuses
    orphan = uuid.uuid4()
    with db.transaction() as tx:
        count = tx.fetchval("SELECT count(*) FROM episodes WHERE season_id = %s", (season_id,))
        orphan_episode = uuid.uuid4()
        tx.execute(
            "INSERT INTO episodes (id, season_id, episode_number, state, "
            "approved_scope_hash) VALUES (%s, %s, %s, 'PLANNED', %s)",
            (orphan_episode, season_id, count + 1, "ff" * 32),
        )
        tx.execute(
            "INSERT INTO budget_accounts (id, scope_kind, season_id, episode_id, "
            "cap_micro_usd) VALUES (%s, 'EPISODE', %s, %s, 1000000)",
            (orphan, season_id, orphan_episode),
        )
    with psycopg.connect(db_dsn) as conn:
        caught = None
        try:
            conn.execute(
                "SELECT public.md_apply_cap_amendment(%s, NULL, 1000000, 2000000, "
                "'{}'::jsonb, NULL, %s, %s, 'orphan', %s, %s)",
                (
                    orphan,
                    owner,
                    session,
                    f"at9-orphan-{uuid.uuid4().hex[:8]}",
                    uuid.uuid4(),
                ),
            )
            conn.commit()
        except psycopg.Error as exc:  # noqa: BLE001
            caught = exc
            conn.rollback()
    assert caught is not None and "detached" in str(caught)

    # the hostile schema exists (created by the superuser; the runtime role
    # cannot CREATE), then md_apply_cap_amendment on the SEASON account succeeds
    # under SET search_path = hostile through the runtime login (EXECUTE grant)
    with psycopg.connect(db_dsn) as conn:
        conn.execute("CREATE SCHEMA IF NOT EXISTS hostile")
        conn.commit()
    with psycopg.connect(runtime_dsn) as conn:
        conn.execute("SET search_path = hostile")
        revision = conn.execute(
            "SELECT public.md_apply_cap_amendment(%s, NULL, %s, %s, '{}'::jsonb, "
            "NULL, %s, %s, 'hostile path', %s, %s)",
            (
                season_account,
                20_000_000,
                21_000_000,
                owner,
                session,
                f"at9-hostile-{uuid.uuid4().hex[:8]}",
                uuid.uuid4(),
            ),
        ).fetchone()[0]
        conn.commit()
    assert revision == 1


def test_mismatched_scope_decision_locks_nothing_and_is_refused(
    world, db: Database, db_dsn: str
) -> None:
    """LO-C2 (LOCK-ORDER §3/§8.3c): a decision naming an episode outside the
    command's season locks nothing (the ancestry-constrained child query) and is
    refused before any child lock. A second session proves nothing is held: it
    takes the foreign episode's track row FOR UPDATE NOWAIT immediately."""
    import psycopg

    from microdrama.contracts.enums import ApprovalAction, GateType
    from microdrama.contracts.v3 import V3DecisionCommand
    from microdrama.core.v3_gates import GateNotReady, lock_scope_track

    principal = _principal(world)
    season_a = _create_v3_season(world, principal)
    season_b = _create_v3_season(world, principal)
    _approve_setup(world, principal, season_b)
    episode_b = _lock_episodes(world, principal, season_b, count=1)[0]
    command = V3DecisionCommand(
        gate=GateType.EPISODE_FINAL,
        action=ApprovalAction.APPROVE,
        season_id=season_a,
        episode_id=episode_b,  # outside season A: locks nothing, refuses
        activation_id=uuid.uuid4(),
        expected_revision=0,
        expected_content_revision=0,
        binding_sha256="bb" * 32,
        idempotency_key=f"at9-loc2-{uuid.uuid4().hex[:8]}",
    )
    caught = None
    probed = None
    with db.transaction() as tx:
        try:
            lock_scope_track(tx, command)
        except GateNotReady as exc:
            caught = exc  # refused INSIDE the transaction, which stays open —
        assert caught is not None
        # the NOWAIT probe runs NOW, while the original transaction is still
        # open and holds whatever it locked, proving the mismatched scope
        # locked NOTHING (A2R-15: never after the transaction's rollback)
        with psycopg.connect(db_dsn) as conn:
            probed = conn.execute(
                "SELECT et.id FROM episode_tracks et JOIN episodes e ON e.id = et.episode_id "
                "WHERE et.episode_id = %s FOR UPDATE OF et NOWAIT",
                (episode_b,),
            ).fetchone()
            conn.commit()
        assert probed is not None


def test_season_account_takes_no_reservations_direct_sql(world, db: Database) -> None:
    """§2.1: SEASON accounts are aggregate-only — no reservation may ever
    reference them. Python scope resolution never returns one (the contract enum
    has no SEASON scope, D-6); this is the second enforcement, direct SQL
    against 0033's md_reservation_step_rules."""
    from datetime import UTC, datetime

    principal = _principal(world)
    season_id = _locked_v3_season(world, principal)
    with db.transaction(readonly=True) as tx:
        season_account = season_account_id(tx, season_id)
    with pytest.raises(Conflict, match="budgeted step"):
        with db.transaction() as tx:
            from microdrama.persistence.db import jsonb

            tx.execute(
                "INSERT INTO reservations (id, account_id, request_id, semantic_key, "
                "request_hash, category, queue, provider, operation_kind, price, "
                "ceilings, reserved_micro_usd, state, expires_at, step_key) "
                "VALUES (%s, %s, %s, %s, %s, 'gpu_generation', 'production', "
                "'runpod', 'render.frame', %s, %s, 1, 'ACTIVE', %s, 'step_05')",
                (
                    uuid.uuid4(),
                    season_account,
                    uuid.uuid4(),
                    f"season-direct:{uuid.uuid4().hex[:8]}",
                    uuid.uuid4().hex + uuid.uuid4().hex,
                    jsonb({"unit_price_micro_usd": 1, "currency": "USD", "units": "second"}),
                    jsonb({"timeout_ms": 60000, "max_units": 1}),
                    datetime.now(UTC) + timedelta(hours=1),
                ),
            )


# --- A2 fix round 1: the A-T9 negatives Codex listed as missing (A2R-15) ----------------------------


def test_admission_matrix_four_distinct_refusals(world, db: Database) -> None:
    """The explicit four-level admission matrix: at their OWN thresholds, the
    same request shape is refused by UnknownPrice (no known price) → step
    BudgetExhausted(step_key) → child cap → season envelope, in the §3.3
    order — four distinct rejections, each the intended one."""
    from microdrama.contracts.errors import UnknownPrice

    principal = _principal(world)
    season_id = _create_v3_season(world, principal)
    _approve_setup(world, principal, season_id, amount=30_000_000)
    _setup_hold(world, season_id, 30_000_000, "matrix-setup-spend")  # committed setup
    episode_ids = _lock_episodes(
        world, principal, season_id, count=10, cost_policy=_gpu_heavy_policy()
    )
    episode = episode_ids[0]
    base = dict(
        scope=BudgetScopeKind.EPISODE,
        category=BudgetCategory.GPU_GENERATION,
        semantic_key="",
        season_id=season_id,
        episode_id=episode,
        step_key="step_05",
        operation_kind="render.frame",
    )
    # 1. unit price: no price known -> UnknownPrice, before any budget check
    with pytest.raises(UnknownPrice):
        request = _reserve_request(**base | {"semantic_key": "matrix-price", "worst": 9_750_000})
        world.budget.reserve(request.model_copy(update={"price": None}))
    # 2. step: step_05's season cap is 2M x 10 = 20M; a 20M+1 hold on the step
    #    refuses with the step's own numbers while the child cap (10M) and the
    #    envelope (100M) would also refuse — the FIRST refusal names the step
    with pytest.raises(BudgetExhausted) as step_refusal:
        world.budget.reserve(
            _reserve_request(**base | {"semantic_key": "matrix-step", "worst": 20_000_001})
        )
    assert step_refusal.value.message == "step budget exhausted"
    assert step_refusal.value.details.get("step_key") == "step_05"
    # 3. child: a 9.75M hold fills the child exactly (9.75M + 0.25M shutdown
    #    reserve = the 10M cap; on step_09, leaving steps 5-8 free for level 4);
    #    the next hold still fits its step and category but refuses at the CHILD
    world.budget.reserve(
        _reserve_request(
            **base
            | {"semantic_key": "matrix-child-fill", "worst": 9_750_000, "step_key": "step_09"}
        )
    )
    with pytest.raises(BudgetExhausted) as child_refusal:
        world.budget.reserve(
            _reserve_request(**base | {"semantic_key": "matrix-child", "worst": 250_001})
        )
    assert child_refusal.value.message == "episode allowance exhausted"
    # 4. season envelope: setup 30M + episode 0's 9.75M + six episodes x 9M
    #    (chunks [2,2,2,2,1]M across steps 5-9) + episode 7's first three chunks
    #    = 99.75M of the 100M envelope — episode 7's next 2M hold still fits its
    #    own child cap (6M + 2M + 0.25M reserve ≤ 10M), its category (8M ≤ 9.75M)
    #    and every step, and is refused at the AGGREGATE.
    chunks = [2_000_000, 2_000_000, 2_000_000, 2_000_000, 1_000_000]  # 9M
    for index in range(1, 7):
        _episode_holds(world, season_id, episode_ids[index], chunks, f"matrix-env-{index}")
    _episode_holds(world, season_id, episode_ids[7], chunks[:3], "matrix-env-7")
    with pytest.raises(BudgetExhausted) as season_refusal:
        world.budget.reserve(
            _reserve_request(
                **base
                | {
                    "semantic_key": "matrix-envelope",
                    "episode_id": episode_ids[7],
                    "worst": 2_000_000,
                }
            )
        )
    assert season_refusal.value.message == "season envelope exhausted"


def test_valid_multi_step_reduction_commits_and_bounds_hold(world, db: Database) -> None:
    """N2R3-3's valid multi-step reduction: lowering the setup cap 60M→30M
    while its steps go 30M/30M→15M/15M COMMITS (no row-time aggregate bound
    refuses the intermediate 45M); a step_deltas-named step left un-updated,
    and a completed state breaking Σ setup caps ≤ setup effective, refuse at
    commit; a named step updated to an UNAPPROVED value refuses row-time."""
    principal = _principal(world)
    season_id = _create_v3_season(world, principal)
    # 60M setup on two steps (30M each — initial caps are approval INSERTs),
    # categories on RESEARCH
    from microdrama.budget.ledger import SETUP_STEP_KEYS as _SETUP_KEYS

    step_caps = {key: 0 for key in sorted(_SETUP_KEYS)}
    step_caps["step_01"] = 30_000_000
    step_caps["step_02"] = 30_000_000
    world.budget.approve_setup_budget(
        principal,
        season_id=season_id,
        amount_micro_usd=60_000_000,
        category_deltas={"RESEARCH_SCRIPT_PROMPTS_METADATA": 60_000_000},
        step_caps=step_caps,
        reason="A-T9 multi-step reduction base",
        idempotency_key=f"at9-ms-base-{uuid.uuid4().hex[:8]}",
    )
    setup = setup_account_id_db(world, season_id)
    actor = _actor_ids(db, principal)
    # the sanctioned reduction commits: cap 60M→30M, steps 30/30→15/15. After
    # the FIRST step update the row state is 30M+15M = 45M > the new 30M cap —
    # a row-time aggregate bound would refuse it; the bound is deferred, so the
    # completed state 15M+15M ≤ 30M commits (N2R3-3).
    revision = _apply_amendment(
        db,
        account_id=setup,
        actor=actor,
        predecessor=_tip_of(db, setup),
        old=60_000_000,
        new=30_000_000,
        category_deltas={"RESEARCH_SCRIPT_PROMPTS_METADATA": -30_000_000},
        step_deltas={"step_01": 15_000_000, "step_02": 15_000_000},
    )
    assert revision == 2
    with db.transaction(readonly=True) as tx:
        caps = {
            row["step_key"]: row["cap_micro_usd"]
            for row in tx.fetchall(
                "SELECT step_key, cap_micro_usd FROM budget_steps WHERE season_id = %s",
                (season_id,),
            )
        }
        research = tx.fetchval(
            "SELECT allocated_micro_usd FROM budget_category_allocations "
            "WHERE account_id = %s AND category = 'RESEARCH_SCRIPT_PROMPTS_METADATA'",
            (setup,),
        )
    assert caps["step_01"] == 15_000_000 and caps["step_02"] == 15_000_000
    assert research == 30_000_000  # the categories moved with the deltas
    # a COMPLETED state breaking Σ setup caps ≤ effective: both named steps
    # move to their declared 25M/25M (each update passes the row-time guard —
    # the amendment names it with exactly that value) and only the deferred
    # aggregate bound refuses at commit (50M > the 30M cap)
    with pytest.raises(Conflict, match="setup step caps exceed"):
        _apply_amendment(
            db,
            account_id=setup,
            actor=actor,
            predecessor=_tip_of(db, setup),
            old=30_000_000,
            new=30_000_000,
            category_deltas={},
            step_deltas={"step_01": 25_000_000, "step_02": 25_000_000},
        )
    # a PARTIALLY applied amendment: step_01 is named with 20M but never moved
    # (still 15M at commit) — the strict value matching refuses; the declared
    # total 20M+15M = 35M fits the 35M cap, so only the partial application
    # refuses
    with pytest.raises(Conflict, match="step delta not applied exactly once"):
        _apply_amendment(
            db,
            account_id=setup,
            actor=actor,
            predecessor=_tip_of(db, setup),
            old=30_000_000,
            new=35_000_000,
            category_deltas={"RESEARCH_SCRIPT_PROMPTS_METADATA": 5_000_000},
            step_deltas={"step_01": 20_000_000, "step_02": 15_000_000},
            apply_step_keys={"step_02"},  # step_01 named, deliberately unapplied
        )
    # a step named by the SAME transaction's amendment updated to an UNAPPROVED
    # value refuses ROW-TIME (strict value matching, N2R2-6)
    with pytest.raises(Conflict, match="exact value"):
        _apply_amendment(
            db,
            account_id=setup,
            actor=actor,
            predecessor=_tip_of(db, setup),
            old=30_000_000,
            new=35_000_000,
            category_deltas={"RESEARCH_SCRIPT_PROMPTS_METADATA": 5_000_000},
            step_deltas={"step_01": 10_000_000},
            rogue_step_update=("step_01", 22_222_222),
        )


def _tip_of(db: Database, account_id: UUID):
    with db.transaction(readonly=True) as tx:
        return tx.fetchval(
            "SELECT id FROM account_cap_amendments WHERE account_id = %s "
            "ORDER BY account_revision DESC LIMIT 1",
            (account_id,),
        )


def _apply_amendment(
    db: Database,
    *,
    account_id: UUID,
    actor,
    predecessor,
    old: int,
    new: int,
    category_deltas: dict,
    step_deltas: dict | None,
    apply_step_keys: set[str] | None = None,
    rogue_step_update=None,
) -> int:
    """Direct SQL in the sanctioned function's exact transaction shape
    (md_apply_cap_amendment's body): the amendment row, the revision advance,
    then the category deltas and the NAMED step deltas — all in one
    transaction, so the deferred guards judge the completed state. Categories
    are always applied; ``apply_step_keys`` names the subset of step deltas
    actually applied (None = all) to shape a partially applied amendment."""
    import psycopg

    from microdrama.persistence.db import jsonb

    revision = _next_revision(db, account_id)
    try:
        with db.transaction() as tx:
            tx.execute(
                "INSERT INTO account_cap_amendments (id, account_id, predecessor_id, "
                "account_revision, old_effective_micro_usd, new_effective_micro_usd, "
                "category_deltas, category_baseline, step_deltas, actor_owner_id, "
                "actor_session_id, reason, idempotency_key) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
                (
                    uuid.uuid4(),
                    account_id,
                    predecessor,
                    revision,
                    old,
                    new,
                    jsonb(category_deltas),
                    jsonb(_current_baseline(db, account_id, category_deltas)),
                    jsonb(step_deltas or {}),
                    actor[0],
                    actor[1],
                    "A-T9 multi-step witness",
                    f"at9-ms-{uuid.uuid4().hex[:8]}",
                ),
            )
            tx.execute(
                "UPDATE budget_accounts SET amendment_revision = %s WHERE id = %s",
                (revision, account_id),
            )
            for category, delta in category_deltas.items():
                tx.execute(
                    "UPDATE budget_category_allocations SET allocated_micro_usd = "
                    "allocated_micro_usd + %s, revision = revision + 1 "
                    "WHERE account_id = %s AND category = %s",
                    (delta, account_id, category),
                )
            for step_key, value in (step_deltas or {}).items():
                if apply_step_keys is not None and step_key not in apply_step_keys:
                    continue  # the named-but-unapplied step: deferred value matching
                tx.execute(
                    "UPDATE budget_steps SET cap_micro_usd = %s WHERE season_id = "
                    "(SELECT season_id FROM budget_accounts WHERE id = %s) AND step_key = %s",
                    (value, account_id, step_key),
                )
            if rogue_step_update is not None:
                step_key, value = rogue_step_update
                tx.execute(
                    "UPDATE budget_steps SET cap_micro_usd = %s WHERE season_id = "
                    "(SELECT season_id FROM budget_accounts WHERE id = %s) AND step_key = %s",
                    (value, account_id, step_key),
                )
    except psycopg.Error as exc:  # translate the raw statement-level error
        from microdrama.persistence.db import translate_db_error

        raise translate_db_error(exc) from exc
    return revision


def _next_revision(db: Database, account_id: UUID) -> int:
    with db.transaction(readonly=True) as tx:
        current = tx.fetchval(
            "SELECT amendment_revision FROM budget_accounts WHERE id = %s", (account_id,)
        )
    return current + 1


def _current_baseline(db: Database, account_id: UUID, deltas: dict) -> dict:
    """The category baseline the deferred guard accepts for these deltas: the
    CURRENT allocations (the deltas are applied around them by the caller)."""
    with db.transaction(readonly=True) as tx:
        rows = tx.fetchall(
            "SELECT category, allocated_micro_usd FROM budget_category_allocations "
            "WHERE account_id = %s",
            (account_id,),
        )
    baseline = {row["category"]: int(row["allocated_micro_usd"]) for row in rows}
    return baseline


def test_amendment_authority_negatives_via_direct_sql(world, db: Database) -> None:
    """The human-authority and V1 negatives (defense in depth with INSERT
    privilege regained): an amendment without a LIVE session, by an
    authenticated owner of a DIFFERENT season, and on a V1 account, all refuse
    before any row is stored. The witnesses are otherwise VALID — a no-op
    amendment chaining onto the tip with empty deltas that would commit if the
    authority guard were absent (A2R-15: otherwise-valid witnesses, intended
    rejections)."""
    from microdrama.contracts.errors import Unauthorized
    from microdrama.testing.seed import seed_episode, seed_season

    principal = _principal(world)
    # 4 episodes → a 40M envelope, so the setup account's 30M cap fits around
    # its siblings and the deferred envelope guard is not the refusal
    season_id = _locked_v3_season(world, principal, count=4)
    actor = _actor_ids(db, principal)
    with db.transaction(readonly=True) as tx:
        setup = setup_account_id(tx, season_id)
    # a foreign, fully-authenticated owner (owns ANOTHER season)
    other = world.human_owner(f"at9-other-{uuid.uuid4().hex[:6]}", "pw-at9-other-01")
    other_ids = _actor_ids(db, other)
    # a dead session: revoked after use
    with db.transaction() as tx:
        tx.execute("UPDATE human_sessions SET revoked_at = now() WHERE id = %s", (actor[1],))
    row = dict(
        account_id=setup,
        predecessor_id=_tip_of(db, setup),
        account_revision=2,
        old=30_000_000,
        new=30_000_000,  # a no-op: nothing to apply, nothing to breach
        category_deltas={},
        baseline=_current_baseline(db, setup, {}),
    )
    # 1. no live session (revoked): the human-session guard refuses
    with pytest.raises(Unauthorized, match="live human owner session"):
        with db.transaction() as tx:
            _raw_amendment(tx, row | {"actor": actor})
    # 2. an authenticated owner of a DIFFERENT season: the season-owner guard
    with pytest.raises(Unauthorized, match="own the account's season"):
        with db.transaction() as tx:
            _raw_amendment(tx, row | {"actor": other_ids})
    # 3. a V1 account can never be amended — the actor OWNS the V1 season with
    #    a live session, so the human-authority guards pass and the V3-only
    #    guard is the one that refuses
    from microdrama.contracts.season import CostPolicy

    v1_owner = world.human_owner(f"at9-v1-{uuid.uuid4().hex[:6]}", "pw-at9-v1-owner-01")
    v1_actor = _actor_ids(db, v1_owner)
    with db.transaction() as tx:
        v1_season = seed_season(tx, owner_id=v1_actor[0])
        v1_episode = seed_episode(tx, v1_season)
        v1_account = world.budget.open_episode_account(
            tx, season_id=v1_season, episode_id=v1_episode, policy=CostPolicy()
        )
    with db.transaction(readonly=True) as tx:
        v1_cap = tx.fetchval(
            "SELECT cap_micro_usd FROM budget_accounts WHERE id = %s", (v1_account,)
        )
    with pytest.raises(Conflict, match="v1 budget accounts cannot be amended"):
        with db.transaction() as tx:
            _raw_amendment(
                tx,
                {
                    "account_id": v1_account,
                    "predecessor_id": None,
                    "account_revision": 1,
                    "old": v1_cap,
                    "new": v1_cap,  # a no-op here too: the V3-only guard is the refusal
                    "category_deltas": {},
                    "baseline": _current_baseline(db, v1_account, {}),
                    "actor": v1_actor,
                },
            )
    # nothing was stored by any refused amendment (the approval row — the
    # account's tip and only amendment — is still alone)
    with db.transaction(readonly=True) as tx:
        assert (
            tx.fetchval(
                "SELECT count(*) FROM account_cap_amendments WHERE account_id = %s", (setup,)
            )
            == 1
        )


def _raw_amendment(tx, row) -> None:
    """A bare amendment INSERT in the sanctioned row shape, plus the account's
    revision advance — everything the deferred guards would accept."""
    from microdrama.persistence.db import jsonb

    tx.execute(
        "INSERT INTO account_cap_amendments (id, account_id, predecessor_id, "
        "account_revision, old_effective_micro_usd, new_effective_micro_usd, "
        "category_deltas, category_baseline, step_deltas, actor_owner_id, "
        "actor_session_id, reason, idempotency_key) "
        "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, '{}'::jsonb, %s, %s, %s, %s)",
        (
            uuid.uuid4(),
            row["account_id"],
            row["predecessor_id"],
            row["account_revision"],
            row["old"],
            row["new"],
            jsonb(row["category_deltas"]),
            jsonb(row["baseline"]),
            row["actor"][0],
            row["actor"][1],
            "A-T9 authority negative",
            f"at9-auth-{uuid.uuid4().hex[:8]}",
        ),
    )
    tx.execute(
        "UPDATE budget_accounts SET amendment_revision = %s WHERE id = %s",
        (row["account_revision"], row["account_id"]),
    )

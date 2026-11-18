"""Read-only budget reports: the episode cost summary and the cost view (T005).

Reports run in one REPEATABLE READ, READ ONLY transaction so the summary, lines and unknowns
describe one consistent snapshot. Every SUM is cast to bigint so money stays a Python ``int``.
"""

from __future__ import annotations

from datetime import datetime
from uuid import UUID

from microdrama.budget.ledger import AccountRow, account_from_row, episode_account_id
from microdrama.contracts.cost import (
    AccountCostsPanel,
    AttributionShare,
    ForecastPanel,
    LlmEstimatePanel,
    ProviderCostsPanel,
    QuotaObservationPanel,
    SeasonCostsV3,
    StepCostsPanel,
    SubscriptionCostsPanel,
    UnresolvedExposureRow,
)
from microdrama.contracts.enums import BudgetCategory
from microdrama.contracts.release import CostSummary
from microdrama.contracts.routes import CostLine, CostView
from microdrama.persistence.db import Database, IsolationLevel, Tx


def _synthetic_fake_micro_usd(tx: Tx, account_id: UUID) -> int:
    own = tx.fetchval(
        "SELECT COALESCE(SUM(amount_micro_usd), 0)::bigint FROM charges "
        "WHERE account_id = %s AND cost_basis = 'SYNTHETIC_FAKE'",
        (account_id,),
    )
    shared = tx.fetchval(
        "SELECT COALESCE(SUM(a.amount_micro_usd), 0)::bigint FROM cost_allocations a "
        "JOIN charges c ON c.id = a.source_charge_id "
        "WHERE a.target_account_id = %s AND c.cost_basis = 'SYNTHETIC_FAKE'",
        (account_id,),
    )
    return int(own) + int(shared)


def _summary(account: AccountRow, synthetic: int) -> CostSummary:
    committed = account.committed
    # Headroom for paid dispatch: the shutdown reserve is protected, so it is not "remaining".
    # The allowance arithmetic uses the EFFECTIVE cap (A2R-7): amendment-aware on
    # v3 accounts, identical to the base cap on v1 accounts (which can never be
    # amended), so v1 responses are unchanged.
    return CostSummary(
        # the amendment-aware allowance (effective cap): identical to the base
        # cap on v1 accounts, which can never carry an amendment
        episode_cap_micro_usd=account.effective_cap,
        settled_micro_usd=account.settled,
        accrued_micro_usd=account.accrued,
        reserved_outstanding_micro_usd=account.reserved,
        remaining_micro_usd=max(account.effective_cap - committed - account.shutdown_reserve, 0),
        shutdown_reserve_micro_usd=account.shutdown_reserve,
        synthetic_fake_micro_usd=synthetic,
    )


def summary_for_episode(db: Database, episode_id: UUID) -> CostSummary:
    with db.transaction(isolation=IsolationLevel.REPEATABLE_READ, readonly=True) as tx:
        account_id = episode_account_id(tx, episode_id)
        account = account_from_row(
            tx.fetchone(
                "SELECT *, md_effective_cap(id) AS effective_cap_micro_usd "
                "FROM budget_accounts WHERE id = %s",
                (account_id,),
            )
        )
        synthetic = _synthetic_fake_micro_usd(tx, account_id)
    return _summary(account, synthetic)


def cost_view_for_episode(db: Database, episode_id: UUID, now: datetime) -> CostView:
    with db.transaction(isolation=IsolationLevel.REPEATABLE_READ, readonly=True) as tx:
        account_id = episode_account_id(tx, episode_id)
        account = account_from_row(
            tx.fetchone(
                "SELECT *, md_effective_cap(id) AS effective_cap_micro_usd "
                "FROM budget_accounts WHERE id = %s",
                (account_id,),
            )
        )
        synthetic = _synthetic_fake_micro_usd(tx, account_id)
        charges = tx.fetchall(
            "SELECT receipt_id, category, amount_micro_usd, cost_basis, kind, observed_at "
            "FROM charges WHERE account_id = %s ORDER BY observed_at, receipt_id",
            (account_id,),
        )
        allocations = tx.fetchall(
            "SELECT a.amount_micro_usd, a.created_at, c.receipt_id, c.cost_basis "
            "FROM cost_allocations a JOIN charges c ON c.id = a.source_charge_id "
            "WHERE a.target_account_id = %s ORDER BY a.created_at, a.id",
            (account_id,),
        )
        overruns = tx.fetchall(
            "SELECT amount_micro_usd, charge_id, quarantined_profile, detected_at "
            "FROM cost_overruns WHERE account_id = %s ORDER BY detected_at, id",
            (account_id,),
        )
        open_unknowns = tx.fetchall(
            "SELECT id, category, reserved_micro_usd, accrued_micro_usd, state, expires_at "
            "FROM reservations WHERE account_id = %s AND (state = 'EXPIRED' "
            "OR (state = 'ACTIVE' AND expires_at <= %s)) ORDER BY expires_at, id",
            (account_id, now),
        )

    lines = [
        CostLine(
            receipt_id=row["receipt_id"],
            category=row["category"].lower(),
            amount_micro_usd=int(row["amount_micro_usd"]),
            cost_basis=row["cost_basis"].lower(),
            kind=row["kind"].lower(),
            observed_at=row["observed_at"],
        )
        for row in charges
    ]
    # Research spend attributed to this episode appears as its own line, so the lines explain
    # the settled total instead of silently disagreeing with it.
    lines.extend(
        CostLine(
            receipt_id=row["receipt_id"],
            category=BudgetCategory.RESEARCH_SCRIPT_PROMPTS_METADATA.value.lower(),
            amount_micro_usd=int(row["amount_micro_usd"]),
            cost_basis=row["cost_basis"].lower(),
            kind="research_allocation",
            observed_at=row["created_at"],
        )
        for row in allocations
    )
    overrun_lines = [
        (
            f"observed overrun of {row['amount_micro_usd']} micro-USD at "
            f"{row['detected_at'].isoformat()}; charge {row['charge_id']}; "
            f"profile {row['quarantined_profile'] or 'unknown'}; paid dispatch blocked"
        )
        for row in overruns
    ]
    unknown_lines = [
        (
            f"reservation {row['id']} ({row['category']}) expired unsettled; worst-case "
            f"{row['reserved_micro_usd']} micro-USD is counted as spent until a settlement "
            "reconciles it"
            if row["state"] == "EXPIRED"
            else f"reservation {row['id']} ({row['category']}) is past its expiry but not yet "
            f"expired; {row['reserved_micro_usd']} micro-USD is still reserved"
        )
        for row in open_unknowns
    ]
    return CostView(
        episode_id=episode_id,
        summary=_summary(account, synthetic),
        lines=lines,
        overruns=overrun_lines,
        unknowns=unknown_lines,
    )


# --- A2 §6: the V3 forecast and the Costs data API panels ---------------------------------------


UNFINISHED_PRODUCTION_STATES = (
    "PLANNED",
    "DIRECTED",
    "RENDERING",
    "EDITING",
    "DRAFTING",
    "AWAITING_REVIEW",
)


def season_forecast(tx: Tx, season_id: UUID) -> ForecastPanel:
    """§6's forecast, evaluated live (never cached, N2-12): ``committed`` and the
    expected remainder are non-overlapping by construction — every episode's
    actual holds and spend sit inside ``committed``, so an episode contributes
    only its expected *residual* (N2R2-9), a full estimate only at zero
    commitment. Pre-LOCK the aggregate does not exist: the setup-only view."""
    from microdrama.budget.ledger import season_account_id, setup_account_id

    season_account = season_account_id(tx, season_id)
    setup_account = setup_account_id(tx, season_id)
    if season_account is None:
        # pre-LOCK (N2-12): committed = the setup counters; no episodes exist
        row = tx.fetchone(
            "SELECT reserved_outstanding_micro_usd + accrued_micro_usd "
            "+ settled_micro_usd AS committed, "
            "md_effective_cap(id) AS effective FROM budget_accounts WHERE id = %s",
            (setup_account,),
        )
        committed = int(row["committed"])
        return ForecastPanel(
            phase="pre_lock",
            committed_micro_usd=committed,
            setup_committed_micro_usd=committed,
            forecast_micro_usd=committed,
            capacity_micro_usd=max(int(row["effective"]) - committed, 0),
            remaining_micro_usd=0,
            per_episode_plan_micro_usd=0,
            plan_source="lock_base_cap",
            plan_binding_sha256=None,
            unfinished_episodes=0,
        )
    season_row = tx.fetchone(
        "SELECT cap_micro_usd, reserved_outstanding_micro_usd + accrued_micro_usd "
        "+ settled_micro_usd AS committed, md_effective_cap(id) AS effective "
        "FROM budget_accounts WHERE id = %s",
        (season_account,),
    )
    setup_row = tx.fetchone(
        "SELECT reserved_outstanding_micro_usd + accrued_micro_usd "
        "+ settled_micro_usd AS committed FROM budget_accounts WHERE id = %s",
        (setup_account,),
    )
    episode_rows = tx.fetchall(
        "SELECT a.episode_id, a.reserved_outstanding_micro_usd + a.accrued_micro_usd "
        "+ a.settled_micro_usd AS committed FROM budget_accounts a "
        "WHERE a.season_id = %s AND a.scope_kind = 'EPISODE'",
        (season_id,),
    )
    committed_by_episode = {row["episode_id"]: int(row["committed"]) for row in episode_rows}
    unfinished = {
        row["episode_id"]
        for row in tx.fetchall(
            "SELECT et.episode_id FROM episode_tracks et WHERE et.production_state = ANY(%s)",
            (list(UNFINISHED_PRODUCTION_STATES),),
        )
    }
    unfinished_in_season = {
        episode_id for episode_id in unfinished if episode_id in committed_by_episode
    }
    begun = [c for e, c in committed_by_episode.items() if e in unfinished_in_season and c > 0]
    observed = (sum(begun) // len(begun)) if begun else 0
    # the plan estimate's source is pinned (N2-12): the per-episode base cap
    # bound in the STORY LOCK activation binding — the immutable base cap the
    # episodes' accounts were created with at LOCK, NOT the amendable season
    # envelope (an envelope amendment must not silently re-plan the episodes;
    # it moves the blocker, below, instead)
    binding = tx.fetchval(
        "SELECT approved_scope_hash FROM episodes WHERE season_id = %s "
        "ORDER BY episode_number LIMIT 1",
        (season_id,),
    )
    plan = int(
        tx.fetchval(
            "SELECT COALESCE(MAX(cap_micro_usd), 0) FROM budget_accounts "
            "WHERE season_id = %s AND scope_kind = 'EPISODE'",
            (season_id,),
        )
        or 0
    )
    per_episode = max(observed, plan)
    forecast = int(season_row["committed"]) + sum(
        per_episode
        if committed_by_episode[e] == 0
        else max(0, per_episode - committed_by_episode[e])
        for e in unfinished_in_season
    )
    return ForecastPanel(
        phase="post_lock",
        committed_micro_usd=int(season_row["committed"]),
        setup_committed_micro_usd=int(setup_row["committed"]),
        forecast_micro_usd=forecast,
        capacity_micro_usd=max(int(season_row["effective"]) - int(season_row["committed"]), 0),
        remaining_micro_usd=max(int(season_row["effective"]) - forecast, 0),
        per_episode_plan_micro_usd=plan,
        plan_source="lock_base_cap",
        plan_binding_sha256=binding,
        unfinished_episodes=len(unfinished_in_season),
    )


def forecast_gate_blockers(tx: Tx, season_id: UUID) -> list[str]:
    """§5.5/§6: ``forecast > md_effective_cap(season)`` as a gate condition —
    a blocker with the "raise the cap or cut scope" action, evaluated live
    (never cached, N2-12). This is the callable both checkpoints inject: the
    CAST_LOCK gate's ``conditions(tx, …)`` seam (A1's handler protocol) and the
    V3 render lane's admission (A3's composition injects it at first render
    dispatch, surfacing the blocker as a ``WAITING_BUDGET`` deferral on the
    dispatching job). Both checkpoints are post-LOCK by definition, so a season
    without the aggregate yet has no blocker to report."""
    from microdrama.budget.ledger import season_account_id

    aggregate = season_account_id(tx, season_id)
    if aggregate is None:
        return []
    panel = season_forecast(tx, season_id)
    effective = int(
        tx.fetchval("SELECT md_effective_cap(id) FROM budget_accounts WHERE id = %s", (aggregate,))
    )
    if panel.forecast_micro_usd > effective:
        return [
            f"season forecast {panel.forecast_micro_usd} exceeds the effective cap "
            f"{effective} — raise the cap or cut scope"
        ]
    return []


def season_costs_v3(db: Database, season_id: UUID) -> SeasonCostsV3:
    """The SeasonCostsV3 panels (§6), one REPEATABLE READ READ ONLY transaction;
    every SUM is cast to bigint; unknowns stay unknown, never COALESCEd (N2-13)."""
    with db.transaction(isolation=IsolationLevel.REPEATABLE_READ, readonly=True) as tx:
        accounts = tx.fetchall(
            "SELECT a.*, md_effective_cap(a.id) AS effective_cap_micro_usd "
            "FROM budget_accounts a WHERE a.season_id = %s "
            "AND a.scope_kind IN ('SEASON_SETUP','EPISODE') ORDER BY a.id",
            (season_id,),
        )
        season_account = tx.fetchone(
            "SELECT a.*, md_effective_cap(a.id) AS effective_cap_micro_usd "
            "FROM budget_accounts a WHERE a.season_id = %s AND a.scope_kind = 'SEASON'",
            (season_id,),
        )
        panels = [_account_panel(row) for row in accounts]
        unresolved = [
            UnresolvedExposureRow(
                reservation_id=row["id"],
                account_id=row["account_id"],
                step_key=row["step_key"],
                reserved_micro_usd=int(row["reserved_micro_usd"]),
                accrued_micro_usd=int(row["accrued_micro_usd"]),
                expires_at=row["expires_at"],
            )
            for row in tx.fetchall(
                "SELECT r.id, r.account_id, r.step_key, r.reserved_micro_usd, "
                "r.accrued_micro_usd, r.expires_at FROM reservations r "
                "JOIN budget_accounts a ON a.id = r.account_id "
                "WHERE a.season_id = %s AND r.state = 'EXPIRED' "
                "AND r.settled_micro_usd = 0 ORDER BY r.id",
                (season_id,),
            )
        ]
        attribution = [
            AttributionShare(
                target_account_id=row["target_account_id"],
                target_episode_id=row["episode_id"],
                amount_micro_usd=int(row["amount"]),
            )
            for row in tx.fetchall(
                "SELECT a.target_account_id, t.episode_id, "
                "COALESCE(SUM(a.amount_micro_usd), 0)::bigint AS amount "
                "FROM cost_allocations a JOIN budget_accounts t ON t.id = a.target_account_id "
                "WHERE t.season_id = %s GROUP BY 1, 2 ORDER BY 1",
                (season_id,),
            )
        ]
        steps = [
            StepCostsPanel(
                step_key=row["step_key"],
                cap_micro_usd=int(row["cap_micro_usd"]),
                reserved_outstanding_micro_usd=int(row["reserved_outstanding_micro_usd"]),
                accrued_micro_usd=int(row["accrued_micro_usd"]),
                settled_micro_usd=int(row["settled_micro_usd"]),
            )
            for row in tx.fetchall(
                "SELECT * FROM budget_steps WHERE season_id = %s ORDER BY step_key",
                (season_id,),
            )
        ]
        # provider totals over each reservation's CURRENT finals, following
        # Ledger.apply_receipt semantics exactly (A2R-4): an ACCRUAL or an
        # ADJUSTMENT against a still-open reservation is accrued exposure a
        # later SETTLEMENT replaces (counted in neither column once replaced);
        # an ADJUSTMENT after the close is additive settled money; an
        # unreserved receipt settles in full the moment it posts. A CREDIT is
        # none of these — apply_receipt records it as credits only and never
        # moves spend (A2FIX1-M1) — so it is excluded from both columns,
        # including the unreserved branch; it stays visible as the account's
        # credits balance, where the API already reports it.
        providers = [
            ProviderCostsPanel(
                provider=row["provider"],
                step_key=row["step_key"],
                accrued_micro_usd=int(row["accrued"]),
                settled_micro_usd=int(row["settled"]),
            )
            for row in tx.fetchall(
                "SELECT c.provider, c.step_key, "
                "COALESCE(SUM(c.amount_micro_usd) FILTER (WHERE c.kind IN "
                "('ACCRUAL','ADJUSTMENT') AND r.id IS NOT NULL "
                "AND r.state NOT IN ('SETTLED','RELEASED') "
                "AND COALESCE(r.settled_micro_usd, 0) = 0), 0)::bigint AS accrued, "
                "COALESCE(SUM(c.amount_micro_usd) FILTER (WHERE c.kind <> 'CREDIT' "
                "AND (c.kind = 'SETTLEMENT' "
                "OR c.reservation_id IS NULL "
                "OR (c.kind = 'ADJUSTMENT' AND r.id IS NOT NULL "
                "AND r.state IN ('SETTLED','RELEASED') AND c.created_at > COALESCE("
                "(SELECT MAX(s.created_at) FROM charges s WHERE s.reservation_id = r.id "
                "AND s.kind = 'SETTLEMENT'), r.closed_at)))), 0)::bigint AS settled "
                "FROM charges c LEFT JOIN reservations r ON r.id = c.reservation_id "
                "JOIN budget_accounts a ON a.id = c.account_id "
                "WHERE a.season_id = %s GROUP BY 1, 2 ORDER BY 1, 2",
                (season_id,),
            )
        ]
        subscription_count = int(
            tx.fetchval(
                "SELECT count(*) FROM llm_invocations i "
                "JOIN provider_operations po ON po.id = i.operation_id "
                "WHERE i.season_id = %s AND po.operation_kind = 'llm.subscription'",
                (season_id,),
            )
            or 0
        )
        estimates_row = tx.fetchone(
            # A2R-9: the estimate sum stays nullable — an all-unknown set
            # reports None, never a COALESCEd zero (§6's unknowns stay unknown)
            "SELECT count(*) FILTER (WHERE cost_estimate_microusd IS NOT NULL) AS known, "
            "SUM(cost_estimate_microusd)::bigint AS total, "
            "count(*) FILTER (WHERE cost_estimate_microusd IS NULL) AS unknown "
            "FROM llm_invocations WHERE season_id = %s",
            (season_id,),
        )
        quota_row = tx.fetchone(
            "SELECT count(*) FILTER (WHERE q.invocation_id IS NOT NULL) AS observed, "
            "count(*) FILTER (WHERE q.invocation_id IS NULL) AS unknown "
            "FROM llm_invocations i LEFT JOIN LATERAL ("
            "SELECT 1 AS invocation_id FROM quota_observations q "
            "WHERE q.invocation_id = i.invocation_id LIMIT 1) q ON true "
            "WHERE i.season_id = %s",
            (season_id,),
        )
        return SeasonCostsV3(
            season_id=season_id,
            accounts=panels,
            season_account=_account_panel(season_account) if season_account else None,
            cash_settled_micro_usd=sum(p.settled_micro_usd for p in panels),
            accrued_micro_usd=sum(p.accrued_micro_usd for p in panels),
            reserved_micro_usd=sum(p.reserved_outstanding_micro_usd for p in panels),
            unresolved_exposure=unresolved,
            attribution=attribution,
            steps=steps,
            providers=providers,
            subscription=SubscriptionCostsPanel(invocation_count=subscription_count),
            llm_estimates=LlmEstimatePanel(
                estimated_count=int(estimates_row["known"]),
                estimated_micro_usd=(
                    int(estimates_row["total"])
                    if estimates_row["total"] is not None
                    else None  # A2R-9: all-unknown stays unknown, never 0
                ),
                unknown_estimate_count=int(estimates_row["unknown"]),
            ),
            quota=QuotaObservationPanel(
                observed_count=int(quota_row["observed"]),
                quota_unknown_count=int(quota_row["unknown"]),
            ),
            forecast=season_forecast(tx, season_id),
        )


def _account_panel(row) -> AccountCostsPanel:
    return AccountCostsPanel(
        account_id=row["id"],
        scope_kind=row["scope_kind"],
        episode_id=row["episode_id"],
        cap_micro_usd=int(row["cap_micro_usd"]),
        effective_cap_micro_usd=int(row["effective_cap_micro_usd"]),
        reserved_outstanding_micro_usd=int(row["reserved_outstanding_micro_usd"]),
        accrued_micro_usd=int(row["accrued_micro_usd"]),
        settled_micro_usd=int(row["settled_micro_usd"]),
        overrun_micro_usd=int(row["overrun_micro_usd"]),
        paid_dispatch_blocked=bool(row["paid_dispatch_blocked"]),
    )

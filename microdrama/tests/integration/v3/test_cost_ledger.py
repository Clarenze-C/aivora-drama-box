"""A-T11 (A2 §6/§10): the cost ledger and the Costs data API.

Exactly-once per canonical receipt, the multi-receipt ACCRUAL→SETTLEMENT→
ADJUSTMENT chain, setup counted once through `attribute_setup_cost`, expired
exposure in its actual bucket, the SeasonCostsV3 split panels (unknowns never
zero-filled), replacement-aware provider totals, the forecast arithmetic
(N2-12/N2R2-9) and the Costs authorization order (N2R2-7/N2R3-5).
"""

from __future__ import annotations

import uuid
from datetime import timedelta
from typing import Any
from uuid import UUID

import pytest

from microdrama.budget.ledger import setup_account_id
from microdrama.contracts.cost import BudgetReservationRequest, ExposureCeilings, UsageReceipt
from microdrama.contracts.enums import (
    BudgetCategory,
    BudgetScopeKind,
    CostBasis,
    GateType,
    PriceUnit,
    PrincipalKind,
    Provenance,
    QueueName,
    ReceiptKind,
)
from microdrama.contracts.errors import Conflict, IdempotencyConflict, NotFound
from microdrama.contracts.principals import Principal
from microdrama.persistence.db import Database
from microdrama.testing.fakes import fake_price_quote
from microdrama.testing.fakes.common import receipt_id_for

pytestmark = pytest.mark.db


@pytest.fixture
def world(db: Database, offline_settings, tmp_path):
    from microdrama.pipeline.world import build_pipeline_world

    return build_pipeline_world(offline_settings, db)


def _principal(world) -> Any:
    return world.human_owner(f"t11-owner-{uuid.uuid4().hex[:6]}", "pw-t11-costs-01")


def _reserve(world, *, episode_id: UUID, worst: int, key: str, step: str = "step_05"):
    return world.budget.reserve(
        BudgetReservationRequest(
            request_id=uuid.uuid4(),
            semantic_key=key,
            scope_kind=BudgetScopeKind.EPISODE,
            episode_id=episode_id,
            season_id=None,
            category=BudgetCategory.GPU_GENERATION,
            queue=QueueName.PRODUCTION,
            provider="fake-runpod",
            operation_kind="render.frame",
            price=fake_price_quote(PriceUnit.GPU_SECOND),
            ceilings=ExposureCeilings(timeout_ms=60_000, max_units=1),
            worst_case_micro_usd=worst,
            expires_at=fake_price_quote(PriceUnit.GPU_SECOND).as_of + timedelta(days=90),
            step_key=step,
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


def _locked_season(
    world, principal, *, count: int = 2, setup_amount: int = 30_000_000, cost_policy=None
):
    from microdrama.budget.ledger import SETUP_STEP_KEYS

    result = world.v3_tracks.create_v3_season(
        principal, intake_ref="t11", idempotency_key=f"t11-season-{uuid.uuid4().hex[:8]}"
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
        reason="T11 setup approval",
        idempotency_key=f"t11-approve-{uuid.uuid4().hex[:8]}",
    )
    with world.db.transaction() as tx:
        episodes = world.v3_tracks.create_v3_episodes_in(
            tx,
            season_id=season_id,
            count=count,
            binding_count=count,  # the binding count these direct tests bind to
            binding_hash="cd" * 32,
            cost_policy=cost_policy,
        )
    return season_id, episodes


def _gpu_heavy_policy():
    """The A-T9 plan policy: nearly the whole cap on GPU so near-cap holds are
    admissible at category level."""
    from microdrama.contracts.primitives import DEFAULT_BUDGET_ALLOCATION_MICRO_USD
    from microdrama.contracts.season import CostPolicy

    allocation = {key: 0 for key in DEFAULT_BUDGET_ALLOCATION_MICRO_USD}
    allocation[BudgetCategory.GPU_GENERATION] = 9_750_000
    allocation[BudgetCategory.RECOVERY_HEADROOM] = 250_000
    return CostPolicy(allocation_micro_usd=allocation)


def _episode_accounts(world, season_id: UUID) -> list[UUID]:
    with world.db.transaction(readonly=True) as tx:
        return [
            row["id"]
            for row in tx.fetchall(
                "SELECT id FROM budget_accounts WHERE season_id = %s "
                "AND scope_kind = 'EPISODE' ORDER BY episode_id",
                (season_id,),
            )
        ]


# --- exactly-once per canonical receipt -----------------------------------------------------------


def test_replayed_receipt_returns_replayed_and_conflicting_content_refuses(world) -> None:
    principal = _principal(world)
    season_id, episodes = _locked_season(world, principal)
    hold = _reserve(world, episode_id=episodes[0], worst=900_000, key="t11-hold-1")
    first = world.budget.record_usage(
        _receipt("t11-r1", ReceiptKind.ACCRUAL, 400_000, episodes[0], reservation=hold.id)
    )
    assert first.replayed is False
    replay = world.budget.record_usage(
        _receipt("t11-r1", ReceiptKind.ACCRUAL, 400_000, episodes[0], reservation=hold.id)
    )
    assert replay.replayed is True and replay.charge_id == first.charge_id
    with pytest.raises(IdempotencyConflict):
        world.budget.record_usage(
            _receipt("t11-r1", ReceiptKind.ACCRUAL, 500_000, episodes[0], reservation=hold.id)
        )


def test_accrual_settlement_adjustment_chain_counts_each_post_once(world, db: Database) -> None:
    """ACCRUAL → SETTLEMENT → late ADJUSTMENT on one GPU reservation: the
    settlement REPLACES the accrued amount, the adjustment ADDS to settled, and
    a restated SETTLEMENT is refused (§6, ledger.py:316-349)."""
    principal = _principal(world)
    season_id, episodes = _locked_season(world, principal)
    hold = _reserve(world, episode_id=episodes[0], worst=900_000, key="t11-chain")
    world.budget.record_usage(
        _receipt("t11-c-accrual", ReceiptKind.ACCRUAL, 400_000, episodes[0], reservation=hold.id)
    )
    world.budget.record_usage(
        _receipt("t11-c-settle", ReceiptKind.SETTLEMENT, 600_000, episodes[0], reservation=hold.id)
    )
    world.budget.record_usage(
        _receipt("t11-c-adjust", ReceiptKind.ADJUSTMENT, 50_000, episodes[0], reservation=hold.id)
    )
    with pytest.raises(Conflict, match="restatements"):
        world.budget.record_usage(
            _receipt(
                "t11-c-restate", ReceiptKind.SETTLEMENT, 10_000, episodes[0], reservation=hold.id
            )
        )
    with db.transaction(readonly=True) as tx:
        row = tx.fetchone("SELECT * FROM reservations WHERE id = %s", (hold.id,))
        assert row["accrued_micro_usd"] == 0  # replaced, not accumulated
        assert row["settled_micro_usd"] == 650_000  # 600k + the late 50k adjustment
        account = tx.fetchone("SELECT * FROM budget_accounts WHERE id = %s", (row["account_id"],))
        assert account["settled_micro_usd"] == 650_000


# --- setup counted once: attribution moves no counters -------------------------------------------


def test_setup_counted_once_and_attribution_moves_no_counters(world, db: Database) -> None:
    principal = _principal(world)
    season_id, episodes = _locked_season(world, principal, count=3)
    # a committed setup hold with a settled charge behind it
    hold = world.budget.reserve(
        BudgetReservationRequest(
            request_id=uuid.uuid4(),
            semantic_key="t11-setup-hold",
            scope_kind=BudgetScopeKind.SEASON_SETUP,
            episode_id=None,
            season_id=season_id,
            category=BudgetCategory.RESEARCH_SCRIPT_PROMPTS_METADATA,
            queue=QueueName.PRODUCTION,
            provider="fake-runpod",
            operation_kind="storage.write",
            price=fake_price_quote(PriceUnit.GPU_SECOND),
            ceilings=ExposureCeilings(timeout_ms=60_000, max_units=1),
            worst_case_micro_usd=3_000_000,
            expires_at=fake_price_quote(PriceUnit.GPU_SECOND).as_of + timedelta(days=90),
            step_key="step_01",
        )
    )
    charge = world.budget.record_usage(
        _receipt(
            "t11-setup-settle",
            ReceiptKind.SETTLEMENT,
            3_000_000,
            None,  # the hold's account is the setup (season scope, no episode)
            reservation=hold.id,
            step="step_01",
            category=BudgetCategory.RESEARCH_SCRIPT_PROMPTS_METADATA,
        )
    )
    from microdrama.budget.reports import season_costs_v3

    before = season_costs_v3(db, season_id)
    targets = _episode_accounts(world, season_id)
    shares = {targets[index]: 1_000_000 for index in range(3)}
    world.budget.attribute_setup_cost(
        season_id=season_id,
        source_charge_id=charge.charge_id,
        shares=shares,
    )
    after = season_costs_v3(db, season_id)
    # cash/accrued/reserved panels unchanged by the attribution (N2-13)
    assert after.cash_settled_micro_usd == before.cash_settled_micro_usd == 3_000_000
    assert after.accrued_micro_usd == before.accrued_micro_usd
    assert after.reserved_micro_usd == before.reserved_micro_usd
    # the attribution panel shows the shares; no episode counter moved
    assert {(share.target_account_id, share.amount_micro_usd) for share in after.attribution} == {
        (target, 1_000_000) for target in targets
    }
    assert all(
        panel.settled_micro_usd == 0 for panel in after.accounts if panel.scope_kind == "EPISODE"
    )
    with db.transaction(readonly=True) as tx:
        setup = setup_account_id(tx, season_id)
        assert (
            tx.fetchval(
                "SELECT count(*) FROM cost_allocations WHERE source_account_id = %s",
                (setup,),
            )
            == 3
        )
    # a replay with the same amounts is a no-op; a different amount refuses
    world.budget.attribute_setup_cost(
        season_id=season_id, source_charge_id=charge.charge_id, shares=shares
    )
    with pytest.raises(IdempotencyConflict):
        world.budget.attribute_setup_cost(
            season_id=season_id,
            source_charge_id=charge.charge_id,
            shares={targets[0]: 2_000_000, targets[1]: 500_000, targets[2]: 500_000},
        )


# --- expired exposure in its actual bucket --------------------------------------------------------


def test_expired_hold_lands_in_accrued_and_the_unresolved_listing(world, db: Database) -> None:
    principal = _principal(world)
    season_id, episodes = _locked_season(world, principal)
    _reserve(world, episode_id=episodes[0], worst=700_000, key="t11-expired")
    world.fakes.clock.advance(seconds=60 * 60 * 24 * 91)  # past the 90-day expiry
    expired_total = world.budget.expire_stale()
    assert expired_total >= 1
    from microdrama.budget.reports import season_costs_v3

    view = season_costs_v3(db, season_id)
    assert view.reserved_micro_usd == 0  # expiry moved the hold out of reserved
    assert view.accrued_micro_usd >= 700_000  # its actual ledger bucket (N2-13)
    assert any(row.reserved_micro_usd == 700_000 for row in view.unresolved_exposure), (
        "the EXPIRED-without-settlement hold must be named explicitly"
    )


# --- the split panels, provider replacement-awareness and the forecast ----------------------------


def test_season_costs_panels_estimate_and_quota_unknowns(world, db: Database) -> None:
    principal = _principal(world)
    season_id, episodes = _locked_season(world, principal)
    # one settled + one expired-but-accrued + one open hold on different steps
    settled = _reserve(world, episode_id=episodes[0], worst=900_000, key="t11-p-settled")
    world.budget.record_usage(
        _receipt("t11-p-a", ReceiptKind.ACCRUAL, 400_000, episodes[0], reservation=settled.id)
    )
    world.budget.record_usage(
        _receipt("t11-p-s", ReceiptKind.SETTLEMENT, 500_000, episodes[0], reservation=settled.id)
    )
    open_hold = _reserve(
        world, episode_id=episodes[1], worst=300_000, key="t11-p-open", step="step_06"
    )
    world.budget.record_usage(
        _receipt(
            "t11-p-o",
            ReceiptKind.ACCRUAL,
            200_000,
            episodes[1],
            reservation=open_hold.id,
            step="step_06",
        )
    )
    # LLM evidence: one estimated, one unknown estimate, one without a quota row
    with db.transaction() as tx:
        from microdrama.testing.seed import seed_job

        job_ids = [seed_job(tx, semantic_key=f"t11-llm-{index}") for index in range(2)]
        for index, estimate in enumerate((1500, None)):
            tx.execute(
                "INSERT INTO llm_invocations (id, logical_call_id, invocation_id, job_id, "
                "season_id, profile, model, max_budget_microusd, frozen_call_text, "
                "frozen_call_sha256, cost_estimate_microusd) "
                "VALUES (%s, %s, %s, %s, %s, 'claude', 'x', 1000, 't', %s, %s)",
                (
                    uuid.uuid4(),
                    f"t11-logical-{index}",
                    uuid.uuid4(),
                    job_ids[index],
                    season_id,
                    uuid.uuid4().hex + uuid.uuid4().hex,
                    estimate,
                ),
            )
        tx.execute(
            "INSERT INTO quota_observations (invocation_id, attempt, "
            "five_hour_before_bp, five_hour_after_bp, week_before_bp, week_after_bp) "
            "SELECT invocation_id, 1, 5000, 4800, 9000, 8800 "
            "FROM llm_invocations WHERE season_id = %s LIMIT 1",
            (season_id,),
        )
    from microdrama.budget.reports import season_costs_v3

    view = season_costs_v3(db, season_id)
    assert view.cash_settled_micro_usd == 500_000
    assert view.accrued_micro_usd == 200_000  # the open hold's accrued part
    assert view.reserved_micro_usd == 100_000  # its unspent remainder (300k − 200k)
    # provider totals are replacement-aware: the accrued-then-settled
    # reservation counts once — settled 500k, and the OPEN accrual stays accrued
    provider = {(p.provider, p.step_key): p for p in view.providers}
    assert provider[("fake-runpod", "step_05")].settled_micro_usd == 500_000
    assert provider[("fake-runpod", "step_05")].accrued_micro_usd == 0
    assert provider[("fake-runpod", "step_06")].accrued_micro_usd == 200_000
    # the subscription panel is honest (OQ-8): no basis, no fabricated number
    assert view.subscription.subscription_allocation_micro_usd is None
    assert view.subscription.basis == "unavailable"
    # estimate unknowns stay visible, never zero (N2-13)
    assert view.llm_estimates.estimated_count == 1
    assert view.llm_estimates.estimated_micro_usd == 1500
    assert view.llm_estimates.unknown_estimate_count == 1
    assert view.quota.quota_unknown_count >= 1
    assert view.quota.observed_count == 1
    # the step panel reports real identities + the envelope
    steps = {step.step_key: step for step in view.steps}
    assert "step_05" in steps and "episode_production" in steps


def test_forecast_residual_not_stacked_and_pre_lock_view(world, db: Database) -> None:
    """N2R2-9: a DIRECTED episode with 2M committed and a 10M plan contributes
    8M (never 12M); a full estimate only at zero commitment; the pre-LOCK view
    reports the setup-only phase."""
    from microdrama.budget.reports import season_forecast

    principal = _principal(world)
    season_id, episodes = _locked_season(world, principal, count=2)
    with db.transaction() as tx:
        tx.execute(
            "UPDATE episode_tracks SET production_state = 'DIRECTED' WHERE episode_id = %s",
            (episodes[0],),
        )
    # episode 1: 2M committed; episode 2: nothing yet (a full estimate)
    _reserve(world, episode_id=episodes[0], worst=2_000_000, key="t11-f-ep0")
    with db.transaction(readonly=True) as tx:
        forecast = season_forecast(tx, season_id)
    assert forecast.phase == "post_lock"
    # committed = 2M (ep0) + 0 (ep1); plan = 20M/2 = 10M
    # ep0 contributes max(0, 10M − 2M) = 8M — NOT 2M + 10M
    # ep1 contributes its full 10M (zero commitment)
    assert forecast.committed_micro_usd == 2_000_000
    assert forecast.forecast_micro_usd == 2_000_000 + 8_000_000 + 10_000_000
    assert forecast.per_episode_plan_micro_usd == 10_000_000
    assert forecast.plan_source == "lock_base_cap"
    assert forecast.plan_binding_sha256 == "cd" * 32
    assert forecast.unfinished_episodes == 2
    # the pre-LOCK view: a fresh season without the aggregate
    result = world.v3_tracks.create_v3_season(
        principal, intake_ref="t11b", idempotency_key=f"t11-season-b-{uuid.uuid4().hex[:8]}"
    )
    fresh = UUID(result["season_id"])
    with db.transaction(readonly=True) as tx:
        pre = season_forecast(tx, fresh)
    assert pre.phase == "pre_lock"
    assert pre.forecast_micro_usd == pre.committed_micro_usd == 0
    assert pre.capacity_micro_usd == 0  # base cap 0 until approval


# --- the Costs authorization order (N2R2-7/N2R3-5) ------------------------------------------------


def _client(world, principal: Principal | None):
    from fastapi.testclient import TestClient

    from microdrama.api.app import AppComponents, create_app
    from microdrama.budget import build_router
    from microdrama.config import Settings

    def dependency():
        if principal is None:
            from microdrama.contracts.errors import Unauthenticated

            raise Unauthenticated("no valid credential")
        return principal

    router = build_router(world.budget, read_auth=dependency)
    return TestClient(create_app(AppComponents(settings=Settings(), routers=[router])))


def test_costs_authorization_order_exact_responses(world, db: Database) -> None:
    """Service credentials and foreign owners get 404 NOT_FOUND — never 401 —
    BEFORE any workflow-mismatch or financial detail; a V1 episode id keeps
    today's response."""
    principal = _principal(world)
    season_id, episodes = _locked_season(world, principal)
    # a second season owned by someone else
    stranger = world.human_owner("t11-stranger", "pw-t11-stranger-01")
    service_principal = Principal(principal_id="svc:t11", kind=PrincipalKind.SERVICE_WORKER)
    v1_season = None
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
    # the V3 route: foreign scope, then service credentials — exact responses
    response = _client(world, stranger).get(f"/v3/seasons/{season_id}/costs")
    assert response.status_code == 404, response.text
    assert response.json()["code"] == "NOT_FOUND"
    response = _client(world, service_principal).get(f"/v3/seasons/{season_id}/costs")
    assert response.status_code == 404, response.text
    assert response.json()["code"] == "NOT_FOUND"
    # the owner reads it fine
    response = _client(world, principal).get(f"/v3/seasons/{season_id}/costs")
    assert response.status_code == 200, response.text
    # the legacy route on a V3 episode id: same two-step rule
    response = _client(world, stranger).get(f"/episodes/{episodes[0]}/costs")
    assert response.status_code == 404, response.text
    assert response.json()["code"] == "NOT_FOUND"
    response = _client(world, service_principal).get(f"/episodes/{episodes[0]}/costs")
    assert response.status_code == 404, response.text
    assert response.json()["code"] == "NOT_FOUND"
    # a V1 episode id keeps today's behaviour: the reader service reads it
    response = _client(world, service_principal).get(f"/episodes/{v1_episode}/costs")
    assert response.status_code == 200, response.text


def test_season_costs_service_function_maps_service_principals_first(world) -> None:
    """The service-level rule (N2R3-5): a service principal maps to NotFound
    BEFORE require_season_access would raise Unauthorized for it."""
    principal = _principal(world)
    season_id, _ = _locked_season(world, principal)
    service_principal = Principal(principal_id="svc:t11b", kind=PrincipalKind.SCHEDULER)
    with pytest.raises(NotFound):
        world.budget.season_costs(service_principal, season_id)


# --- the forecast checkpoints (§5.5/§6): the blocker + the CAST_LOCK conditions seam -----------------


_CAST_UNIT_ID = UUID("99999999-8888-7777-6666-555555555556")


class CastLockForecastHandler:
    """A CAST_LOCK handler whose ``conditions`` are exactly §6's forecast
    blocker — the A1 ``conditions(tx, …)`` seam the forecast plugs into (the
    same callable the V3 render lane's admission injects)."""

    gate = GateType.CAST_LOCK
    is_test_handler = True

    def binding(
        self, tx: Any, *, season_id: UUID, episode_id: UUID | None, extension_id: UUID | None
    ) -> Any:
        from microdrama.contracts.v3 import RevisionNoteTarget, RevisionTargetKind
        from microdrama.core.v3_gates import GateBinding

        return GateBinding(
            gate=self.gate,
            season_id=season_id,
            episode_id=None,
            extension_id=None,
            activation_id=uuid.UUID(int=0),
            binding_sha256="cd" * 32,
            binding_units=(
                RevisionNoteTarget(kind=RevisionTargetKind.CHARACTER, id=_CAST_UNIT_ID),
            ),
            content_revision=-1,
            decision_revision=-1,
        )

    def conditions(self, tx: Any, binding: Any) -> list[str]:
        from microdrama.budget.reports import forecast_gate_blockers

        return forecast_gate_blockers(tx, binding.season_id)

    def on_decision(self, tx: Any, **_: Any) -> None:
        return None


def _decide_cast_lock(world, principal, season_id: UUID, activation_id: UUID, *, key: str):
    from microdrama.contracts.v3 import V3DecisionCommand
    from microdrama.core.v3_gates import GateHandlerRegistry, V3DecisionService

    registry = GateHandlerRegistry(for_testing=True)
    registry.register(CastLockForecastHandler())
    service = V3DecisionService(
        world.db,
        clock=world.fakes.clock,
        ids=world.fakes.ids,
        idempotency=world.idempotency,
        registry=registry,
    )
    command = V3DecisionCommand.model_validate(
        {
            "gate": "CAST_LOCK",
            "action": "APPROVE",
            "season_id": str(season_id),
            "activation_id": str(activation_id),
            "expected_revision": 0,
            "expected_content_revision": 0,
            "binding_sha256": "cd" * 32,
            "idempotency_key": key,
        }
    )
    return service.decide(principal, season_id, command)


def test_forecast_blocker_and_the_cast_lock_conditions_seam(world, db: Database) -> None:
    """§5.5: ``forecast > md_effective_cap`` is a gate CONDITION (blocker) with
    the "raise the cap or cut scope" action. The plan stays the LOCK-bound
    per-episode base cap (N2-12) — cutting the envelope below ``count × plan``
    makes the forecast exceed the effective cap, the CAST_LOCK decision refuses
    through A1's conditions seam writing NOTHING, and the same activation
    decides once the cap is raised. Pre-LOCK there is no blocker to report
    (both checkpoints are post-LOCK by definition)."""
    from microdrama.budget.ledger import season_account_id
    from microdrama.budget.reports import forecast_gate_blockers, season_forecast
    from microdrama.contracts.errors import GateNotReady

    principal = _principal(world)
    season_id, episodes = _locked_season(world, principal, count=2, setup_amount=2_000_000)
    with db.transaction(readonly=True) as tx:
        aggregate = season_account_id(tx, season_id)
    # pre-LOCK: a season without the aggregate has no blocker
    fresh = UUID(
        world.v3_tracks.create_v3_season(
            principal, intake_ref="t11-pre", idempotency_key=f"t11-pre-{uuid.uuid4().hex[:8]}"
        )["season_id"]
    )
    with db.transaction(readonly=True) as tx:
        assert forecast_gate_blockers(tx, fresh) == []
        # post-LOCK at the LOCK-bound plan: forecast 2 × 10M = 20M ≤ the 20M cap
        assert forecast_gate_blockers(tx, season_id) == []

    # cut the envelope below the LOCK-bound plan: forecast 20M > effective 12M
    world.budget.amend_account_cap(
        principal,
        account_id=aggregate,
        expected_old_effective=20_000_000,
        expected_revision=0,
        new_effective=12_000_000,
        category_deltas={},
        step_deltas=None,
        reason="T11 forecast blocker: envelope cut",
        idempotency_key=f"t11-cut-{uuid.uuid4().hex[:8]}",
    )
    with db.transaction(readonly=True) as tx:
        blockers = forecast_gate_blockers(tx, season_id)
        panel = season_forecast(tx, season_id)
    assert panel.forecast_micro_usd == 20_000_000, panel
    assert blockers == [
        "season forecast 20000000 exceeds the effective cap 12000000 — raise the cap or cut scope"
    ]

    # the CAST_LOCK seam: the gate refuses to open on the blocker, writing nothing
    with world.db.transaction() as tx:
        activation_id = world.v3_tracks.open_gate(
            tx, gate=GateType.CAST_LOCK, season_id=season_id, binding_sha256="cd" * 32
        )
    with pytest.raises(GateNotReady) as refusal:
        _decide_cast_lock(world, principal, season_id, activation_id, key="t11-blocker-0001")
    assert refusal.value.details.get("blockers") == blockers
    with db.transaction(readonly=True) as tx:
        assert (
            tx.fetchval(
                "SELECT count(*) FROM gate_activation_events WHERE activation_id = %s",
                (activation_id,),
            )
            == 0
        ), "a conditions refusal must write nothing — the activation stays decidable"

    # raise the cap past the forecast: the SAME activation now decides
    world.budget.amend_account_cap(
        principal,
        account_id=aggregate,
        expected_old_effective=12_000_000,
        expected_revision=1,
        new_effective=24_000_000,
        category_deltas={},
        step_deltas=None,
        reason="T11 forecast blocker: cap raised",
        idempotency_key=f"t11-raise-{uuid.uuid4().hex[:8]}",
    )
    decision = _decide_cast_lock(world, principal, season_id, activation_id, key="t11-blocker-0002")
    assert decision is not None
    with db.transaction(readonly=True) as tx:
        assert (
            tx.fetchval(
                "SELECT count(*) FROM gate_activation_events WHERE activation_id = %s",
                (activation_id,),
            )
            == 1
        )
        assert forecast_gate_blockers(tx, season_id) == []


# --- A2 fix round 1: provider totals follow apply_receipt semantics (A2R-4), nullable estimates
# (A2R-9), amendment-aware summaries (A2R-7) -------------------------------------------------------


def test_provider_totals_follow_apply_receipt_semantics(world, db: Database) -> None:
    """A2R-4, Codex's exact table: ACCRUAL 400 → +ADJUSTMENT 100 (against the
    still-open hold: accrued exposure) → SETTLEMENT 600 (replaces the accrued)
    — the panel reports accrued 0 / settled 600, never 400/100 then 0/700.
    An ADJUSTMENT after the settlement is additive settled money."""
    principal = _principal(world)
    season_id, episodes = _locked_season(world, principal)
    hold = _reserve(world, episode_id=episodes[0], worst=1_000_000, key="a2r4-hold")
    from microdrama.budget.reports import season_costs_v3

    def panel():
        view = season_costs_v3(db, season_id)
        return {(p.provider, p.step_key): p for p in view.providers}[("fake-runpod", "step_05")]

    world.budget.record_usage(
        _receipt("a2r4-accrual", ReceiptKind.ACCRUAL, 400_000, episodes[0], reservation=hold.id)
    )
    assert (panel().accrued_micro_usd, panel().settled_micro_usd) == (400_000, 0)
    world.budget.record_usage(
        _receipt("a2r4-adjust", ReceiptKind.ADJUSTMENT, 100_000, episodes[0], reservation=hold.id)
    )
    # the adjustment against the ACTIVE reservation is ACCRUED exposure — the
    # pre-fix panel misclassified it as settled money (400/100)
    assert (panel().accrued_micro_usd, panel().settled_micro_usd) == (500_000, 0)
    world.budget.record_usage(
        _receipt("a2r4-settle", ReceiptKind.SETTLEMENT, 600_000, episodes[0], reservation=hold.id)
    )
    # the settlement REPLACES the accrued exposure — the pre-fix panel
    # double-counted the replaced adjustment into settled (0/700)
    assert (panel().accrued_micro_usd, panel().settled_micro_usd) == (0, 600_000)
    # an adjustment AFTER the settlement is additive settled money
    world.budget.record_usage(
        _receipt("a2r4-late", ReceiptKind.ADJUSTMENT, 50_000, episodes[0], reservation=hold.id)
    )
    assert (panel().accrued_micro_usd, panel().settled_micro_usd) == (0, 650_000)


def test_unreserved_credit_is_recorded_but_never_provider_spend(world, db: Database) -> None:
    """A2FIX1-M1: one unreserved CREDIT 100k. ``Ledger.apply_receipt`` records a
    credit as credits only — it returns before any spend move — so the provider
    panel must report accrued 0 / settled 0 for it. The pre-fix provider query
    counted every unreserved charge (``OR c.reservation_id IS NULL``), so the
    credit showed as settled 100k."""
    principal = _principal(world)
    season_id, episodes = _locked_season(world, principal)
    from microdrama.budget.reports import season_costs_v3

    world.budget.record_usage(
        _receipt("a2m1-credit", ReceiptKind.CREDIT, 100_000, episodes[0], reservation=None)
    )

    view = season_costs_v3(db, season_id)
    entry = {(p.provider, p.step_key): p for p in view.providers}[("fake-runpod", "step_05")]
    assert (entry.accrued_micro_usd, entry.settled_micro_usd) == (0, 0)
    # the receipt itself is recorded — charge row and account credits stay
    # visible exactly where the API already reports them; only the provider
    # SPEND aggregation excludes it
    with db.transaction(readonly=True) as tx:
        charge = tx.fetchone(
            "SELECT kind, amount_micro_usd, reservation_id FROM charges "
            "WHERE provider_receipt_id = %s",
            ("a2m1-credit",),
        )
        credits = tx.fetchval(
            "SELECT credits_micro_usd FROM budget_accounts "
            "WHERE scope_kind = 'EPISODE' AND episode_id = %s",
            (episodes[0],),
        )
    assert charge is not None and charge["kind"] == "CREDIT"
    assert charge["reservation_id"] is None and charge["amount_micro_usd"] == 100_000
    assert credits == 100_000


def test_all_unknown_estimates_report_none_never_zero(world, db: Database) -> None:
    """A2R-9: an all-unknown estimate set reports ``estimated_micro_usd=None``
    — §6's unknowns stay unknown, never a COALESCEd 0."""
    principal = _principal(world)
    season_id, _episodes = _locked_season(world, principal)
    with db.transaction() as tx:
        from microdrama.testing.seed import seed_job

        job_id = seed_job(tx, semantic_key="a2r9-llm")
        tx.execute(
            "INSERT INTO llm_invocations (id, logical_call_id, invocation_id, job_id, "
            "season_id, profile, model, max_budget_microusd, frozen_call_text, "
            "frozen_call_sha256, cost_estimate_microusd) "
            "VALUES (%s, %s, %s, %s, %s, 'claude', 'x', 1000, 't', %s, NULL)",
            (
                uuid.uuid4(),
                "a2r9-logical",
                uuid.uuid4(),
                job_id,
                season_id,
                uuid.uuid4().hex + uuid.uuid4().hex,
            ),
        )
    from microdrama.budget.reports import season_costs_v3

    estimates = season_costs_v3(db, season_id).llm_estimates
    assert estimates.estimated_count == 0
    assert estimates.estimated_micro_usd is None  # unknown, never 0
    assert estimates.unknown_estimate_count == 1


def test_episode_summary_allowance_is_amendment_aware(world, db: Database) -> None:
    """A2R-7: the legacy episode summary's allowance arithmetic uses the
    EFFECTIVE cap — after a v3 amendment raises an episode's cap, the reported
    allowance and remaining headroom follow it (v1 responses are unchanged:
    v1 accounts can never carry an amendment)."""
    from microdrama.budget.reports import summary_for_episode

    principal = _principal(world)
    season_id, episodes = _locked_season(
        world, principal, count=10, cost_policy=_gpu_heavy_policy()
    )
    _reserve(world, episode_id=episodes[0], worst=6_000_000, key="a2r7-hold")
    with db.transaction(readonly=True) as tx:
        from microdrama.budget.ledger import episode_account_id

        account_id = episode_account_id(tx, episodes[0])
    before = summary_for_episode(db, episodes[0])
    assert before.remaining_micro_usd == 10_000_000 - 6_000_000 - 250_000
    # the season envelope still has room around the child's commitment, so the
    # child raise is admissible without an aggregate amendment
    world.budget.amend_account_cap(
        principal,
        account_id=account_id,
        expected_old_effective=10_000_000,
        expected_revision=0,
        new_effective=14_000_000,
        category_deltas={"GPU_GENERATION": 4_000_000},
        step_deltas=None,
        reason="A2R-7 summary amendment",
        idempotency_key=f"a2r7-{uuid.uuid4().hex[:8]}",
    )
    after = summary_for_episode(db, episodes[0])
    assert after.episode_cap_micro_usd == 14_000_000  # amendment-aware allowance
    assert after.remaining_micro_usd == 14_000_000 - 6_000_000 - 250_000


# --- A2 fix round 1: attribution ancestry-before-lock (A2R-5) + cross-call totals (A2R-8) ------------


def _setup_charge(world, principal, season_id: UUID, amount: int = 1_000_000) -> UUID:
    """One committed setup charge to attribute (setup hold + settlement)."""
    world.budget.reserve(
        BudgetReservationRequest(
            request_id=uuid.uuid4(),
            semantic_key=f"a2r8-hold-{uuid.uuid4().hex[:6]}",
            scope_kind=BudgetScopeKind.SEASON_SETUP,
            episode_id=None,
            season_id=season_id,
            category=BudgetCategory.RESEARCH_SCRIPT_PROMPTS_METADATA,
            queue=QueueName.PRODUCTION,
            provider="fake-runpod",
            operation_kind="storage.write",
            price=fake_price_quote(PriceUnit.GPU_SECOND),
            ceilings=ExposureCeilings(timeout_ms=60_000, max_units=1),
            worst_case_micro_usd=amount,
            expires_at=fake_price_quote(PriceUnit.GPU_SECOND).as_of + timedelta(days=90),
            step_key="step_01",
        )
    )
    result = world.budget.record_usage(
        UsageReceipt(
            receipt_id=receipt_id_for("fake-runpod", f"a2r8-settle-{uuid.uuid4().hex[:6]}"),
            provider="fake-runpod",
            provider_receipt_id=f"a2r8-settle-{uuid.uuid4().hex[:6]}",
            kind=ReceiptKind.SETTLEMENT,
            cost_basis=CostBasis.SYNTHETIC_FAKE,
            reservation_id=None,
            episode_id=None,
            season_id=season_id,
            category=BudgetCategory.RESEARCH_SCRIPT_PROMPTS_METADATA,
            amount_micro_usd=amount,
            units=0,
            unit=PriceUnit.GPU_SECOND,
            observed_at=fake_price_quote(PriceUnit.GPU_SECOND).as_of,
            provenance=Provenance.FAKE_SYNTHETIC,
            step_key="step_01",
        )
    )
    return result.charge_id


def test_attribution_total_enforced_across_calls(world, db: Database) -> None:
    """A2R-8: attributing a charge's full amount to target A, then its full
    amount to target B, must refuse — the existing allocations plus the new
    targets may not exceed the source charge; an identical replay of A is a
    no-op (excluded from the total)."""
    principal = _principal(world)
    season_id, episodes = _locked_season(world, principal)
    charge_id = _setup_charge(world, principal, season_id, amount=1_000_000)
    from microdrama.contracts.errors import SchemaInvalid

    accounts = _episode_accounts(world, season_id)
    created = world.budget.attribute_setup_cost(
        season_id=season_id, source_charge_id=charge_id, shares={accounts[0]: 600_000}
    )
    assert len(created) == 1
    # the identical replay adds nothing and stays a no-op
    replay = world.budget.attribute_setup_cost(
        season_id=season_id, source_charge_id=charge_id, shares={accounts[0]: 600_000}
    )
    assert replay == []
    # a second call whose share would take the CROSS-CALL total past the source
    # charge refuses: 600k existing + 500k new > the 1M source charge (the
    # pre-fix check compared only the current call's shares)
    with pytest.raises(SchemaInvalid, match="may not exceed the source charge"):
        world.budget.attribute_setup_cost(
            season_id=season_id, source_charge_id=charge_id, shares={accounts[1]: 500_000}
        )
    # within the remainder the second call still fits exactly
    partial = world.budget.attribute_setup_cost(
        season_id=season_id, source_charge_id=charge_id, shares={accounts[1]: 400_000}
    )
    assert len(partial) == 1
    with db.transaction(readonly=True) as tx:
        total = tx.fetchval(
            "SELECT COALESCE(SUM(amount_micro_usd), 0) FROM cost_allocations "
            "WHERE source_charge_id = %s",
            (charge_id,),
        )
    assert total == 1_000_000


def test_attribution_foreign_target_refused_without_being_locked(
    world, db: Database, db_dsn: str
) -> None:
    """A2R-5: a cross-season target is refused BEFORE its account row is
    locked — proven while the refusing transaction is still open: a second
    connection takes the foreign account row FOR UPDATE NOWAIT immediately."""
    import psycopg

    principal = _principal(world)
    season_id, episodes = _locked_season(world, principal)
    other_season, _other_episodes = _locked_season(world, principal)
    charge_id = _setup_charge(world, principal, season_id, amount=1_000_000)
    foreign_target = _episode_accounts(world, other_season)[0]
    from microdrama.contracts.errors import NotFound

    with db.transaction() as tx:
        with pytest.raises(NotFound, match="not an account of this season"):
            world.budget.attribute_setup_cost_in_transaction(
                tx,
                season_id=season_id,
                source_charge_id=charge_id,
                shares={foreign_target: 500_000},
            )
        # the refusing transaction is still open, holding its own season's
        # locks — the FOREIGN account row must be free to take (pre-A2R-5 the
        # target row was locked before its season was checked, so this NOWAIT
        # probe failed with LockNotAvailable)
        with psycopg.connect(db_dsn) as conn:
            row = conn.execute(
                "SELECT 1 FROM budget_accounts WHERE id = %s FOR UPDATE NOWAIT",
                (foreign_target,),
            ).fetchone()
            conn.commit()
        assert row is not None

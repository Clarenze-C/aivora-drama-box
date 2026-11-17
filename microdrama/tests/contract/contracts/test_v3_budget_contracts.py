"""A2 §2.4/§10 contracts: the V3 budget contract surface.

The exact BudgetScopeKind set (SEASON is deliberately absent — §2.4 adds only
SEASON_SETUP), the setup scope-and-bound rule, UsageReceipt.step_key, the
UNSUPPORTED_SCOPE error, SeasonCostsV3's split panels, and the §7 event payload
shapes (budget.cap_amended, season.created). The generated-contract drift check
stays green through `make contracts-check`.
"""

from __future__ import annotations

import pytest

from microdrama.contracts.cost import BudgetReservationRequest, ExposureCeilings, SeasonCostsV3
from microdrama.contracts.enums import (
    BudgetCategory,
    BudgetScopeKind,
    PriceUnit,
    QueueName,
)
from microdrama.contracts.errors import UnsupportedScope
from microdrama.testing.fakes import fake_price_quote


def _request(**overrides) -> BudgetReservationRequest:
    payload = dict(
        request_id="0b9beda1-1a1a-4a1a-9a1a-1a1a1a1a1a1a",
        semantic_key="contracts.setup",
        scope_kind=BudgetScopeKind.SEASON_SETUP,
        episode_id=None,
        season_id="2a2a2a2a-2a2a-4a2a-8a2a-2a2a2a2a2a2a",
        category=BudgetCategory.RESEARCH_SCRIPT_PROMPTS_METADATA,
        queue=QueueName.PRODUCTION,
        provider="runpod",
        operation_kind="storage.write",
        price=fake_price_quote(PriceUnit.GPU_SECOND),
        ceilings=ExposureCeilings(timeout_ms=60_000, max_units=1),
        worst_case_micro_usd=1_000_000,
        expires_at=fake_price_quote(PriceUnit.GPU_SECOND).as_of,
        step_key="step_01",
    )
    payload.update(overrides)
    return BudgetReservationRequest(**payload)


def test_budget_scope_kind_is_exactly_the_design_set() -> None:
    # §2.4: BudgetScopeKind += SEASON_SETUP — and nothing else. The SEASON
    # aggregate is NOT a reservation scope (D-6: AccountRow.scope_kind is a
    # plain string; the account kinds need no enum member).
    assert {kind.value for kind in BudgetScopeKind} == {
        "EPISODE",
        "SEASON_RESEARCH",
        "SEASON_SETUP",
    }
    with pytest.raises(AttributeError):
        _ = BudgetScopeKind.SEASON  # type: ignore[attr-defined]


def test_setup_scope_rule_names_season_and_forbids_episode() -> None:
    assert _request().scope_kind is BudgetScopeKind.SEASON_SETUP
    with pytest.raises(ValueError, match="never an episode"):
        _request(episode_id="3a3a3a3a-3a3a-4a3a-8a3a-3a3a3a3a3a3a")
    with pytest.raises(ValueError, match="must name season_id"):
        _request(season_id=None)
    # step_key is optional on the contract (V1 requests carry None) and V3
    # validation is the service layer's (§3.3)
    assert _request(step_key=None).step_key is None


def test_unsupported_scope_error_shape() -> None:
    error = UnsupportedScope("unsupported budget scope kind: FUTURE")
    assert error.code == "UNSUPPORTED_SCOPE"
    assert isinstance(error, Exception) and error.http_status == 422  # SchemaInvalid family


def test_usage_receipt_step_key_is_optional() -> None:
    from microdrama.contracts.cost import UsageReceipt

    base = dict(
        receipt_id="0b9beda1-1a1a-4a1a-9a1a-1a1a1a1a1a1b",
        provider="runpod",
        provider_receipt_id="contracts-step",
        observed_at=fake_price_quote(PriceUnit.GPU_SECOND).as_of,
        amount_micro_usd=1_000,
        units=0,
        unit=PriceUnit.GPU_SECOND,
        category=BudgetCategory.GPU_GENERATION,
        kind="ACCRUAL",
        cost_basis="SYNTHETIC_FAKE",
        provenance="FAKE_SYNTHETIC",
    )
    assert UsageReceipt(**base).step_key is None  # V1: no step
    assert UsageReceipt(**base, step_key="step_05").step_key == "step_05"  # V3


def test_season_costs_v3_split_panels_instantiate() -> None:
    from microdrama.contracts.cost import (
        AccountCostsPanel,
        ForecastPanel,
        LlmEstimatePanel,
        ProviderCostsPanel,
        QuotaObservationPanel,
        StepCostsPanel,
        SubscriptionCostsPanel,
    )

    panel = SeasonCostsV3(
        season_id="2a2a2a2a-2a2a-4a2a-8a2a-2a2a2a2a2a2a",
        accounts=[
            AccountCostsPanel(
                account_id="4a4a4a4a-4a4a-4a4a-8a4a-4a4a4a4a4a4a",
                scope_kind="EPISODE",
                cap_micro_usd=10_000_000,
                effective_cap_micro_usd=10_000_000,
                reserved_outstanding_micro_usd=0,
                accrued_micro_usd=0,
                settled_micro_usd=0,
                overrun_micro_usd=0,
                paid_dispatch_blocked=False,
            )
        ],
        cash_settled_micro_usd=0,
        accrued_micro_usd=0,
        reserved_micro_usd=0,
        unresolved_exposure=[],
        attribution=[],
        steps=[
            StepCostsPanel(
                step_key="step_05",
                cap_micro_usd=20_000_000,
                reserved_outstanding_micro_usd=0,
                accrued_micro_usd=0,
                settled_micro_usd=0,
            )
        ],
        providers=[
            ProviderCostsPanel(
                provider="runpod", step_key="step_05", accrued_micro_usd=0, settled_micro_usd=0
            )
        ],
        subscription=SubscriptionCostsPanel(invocation_count=0),
        llm_estimates=LlmEstimatePanel(
            estimated_count=0, estimated_micro_usd=None, unknown_estimate_count=1
        ),
        quota=QuotaObservationPanel(observed_count=0, quota_unknown_count=1),
        forecast=ForecastPanel(
            phase="post_lock",
            committed_micro_usd=0,
            setup_committed_micro_usd=0,
            forecast_micro_usd=0,
            capacity_micro_usd=0,
            remaining_micro_usd=0,
            per_episode_plan_micro_usd=10_000_000,
            unfinished_episodes=1,
        ),
    )
    # unknowns stay unknown, never zero-filled (N2-13)
    assert panel.llm_estimates.estimated_micro_usd is None
    assert panel.subscription.subscription_allocation_micro_usd is None
    assert panel.subscription.basis == "unavailable"
    assert panel.forecast.plan_source == "lock_base_cap"


def test_budget_cap_amended_and_season_created_event_payloads() -> None:
    """§7's exact event payload shapes validate as domain events (dotted names
    per the DomainEvent pattern; nothing beyond the specified keys)."""
    from microdrama.contracts.events import DomainEvent

    amended = DomainEvent.model_validate(
        {
            "event_id": "0b9beda1-1a1a-4a1a-9a1a-1a1a1a1a1a1c",
            "correlation_id": "6a6a6a6a-6a6a-4a6a-8a6a-6a6a6a6a6a6a",
            "occurred_at": "2026-11-17T00:00:00Z",
            "event_type": "budget.cap_amended",
            "aggregate_type": "season",
            "aggregate_id": "2a2a2a2a-2a2a-4a2a-8a2a-2a2a2a2a2a2a",
            "sequence": 1,
            "payload": {
                "account_id": "4a4a4a4a-4a4a-4a4a-8a4a-4a4a4a4a4a4a",
                "scope_kind": "SEASON_SETUP",
                "season_id": "2a2a2a2a-2a2a-4a2a-8a2a-2a2a2a2a2a2a",
                "old_effective_micro_usd": 0,
                "new_effective_micro_usd": 30_000_000,
                "reason": "contracts example",
                "actor_owner_id": "5a5a5a5a-5a5a-4a5a-8a5a-5a5a5a5a5a5a",
                "revision": 1,
            },
        }
    )
    assert amended.payload["revision"] == 1
    created = DomainEvent.model_validate(
        {
            "event_id": "0b9beda1-1a1a-4a1a-9a1a-1a1a1a1a1a1d",
            "correlation_id": "6a6a6a6a-6a6a-4a6a-8a6a-6a6a6a6a6a6a",
            "occurred_at": "2026-11-17T00:00:00Z",
            "event_type": "season.created",
            "aggregate_type": "season",
            "aggregate_id": "2a2a2a2a-2a2a-4a2a-8a2a-2a2a2a2a2a2a",
            "sequence": 1,
            "payload": {
                "season_id": "2a2a2a2a-2a2a-4a2a-8a2a-2a2a2a2a2a2a",
                "workflow_version": "v3",
            },
        }
    )
    assert created.payload["workflow_version"] == "v3"

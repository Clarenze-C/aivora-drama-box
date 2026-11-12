"""§5.7: the composition gate — the paid-external effect, the subscription route,
and gateway health with the expected policy identity, checked at every dispatch;
the staging world refuses the subscription route (§5.5(6))."""

from __future__ import annotations

import pytest

from microdrama.config import Settings
from microdrama.contracts.enums import ExecutionMode
from microdrama.contracts.errors import EffectDenied
from microdrama.llm.step import GatewayUnhealthy, LlmRouteDisabled, require_llm_route
from microdrama.testing.fakes.llm_gateway import StaticLlmGatewayHealth


def _settings(**overrides) -> Settings:
    values = {
        "execution_mode": ExecutionMode.PAID_BENCHMARK,
        "paid_requests_enabled": True,
        "llm_route": "subscription",
    }
    values.update(overrides)
    return Settings(**values)


def test_all_three_conditions_pass():
    require_llm_route(
        _settings(), StaticLlmGatewayHealth(), expected_policy_identity="fake-identity"
    )


def test_the_effect_gate_refuses_without_the_flag():
    with pytest.raises(EffectDenied):
        require_llm_route(
            _settings(paid_requests_enabled=False),
            StaticLlmGatewayHealth(),
            expected_policy_identity="fake-identity",
        )


def test_offline_mock_never_authorizes_the_route():
    from pydantic import ValidationError

    # Settings itself refuses paid flags in OFFLINE_MOCK (the staging guard)…
    with pytest.raises(ValidationError, match="paid_requests_enabled"):
        _settings(execution_mode=ExecutionMode.OFFLINE_MOCK)
    # …and a well-formed OFFLINE_MOCK composition still never passes the gate:
    # the subscription route needs the paid-external effect (§5.7 condition 1)
    with pytest.raises(EffectDenied):
        require_llm_route(
            _settings(execution_mode=ExecutionMode.OFFLINE_MOCK, paid_requests_enabled=False),
            StaticLlmGatewayHealth(),
            expected_policy_identity="fake-identity",
        )


def test_the_legacy_route_is_refused():
    with pytest.raises(LlmRouteDisabled):
        require_llm_route(
            _settings(llm_route="legacy"),
            StaticLlmGatewayHealth(),
            expected_policy_identity="fake-identity",
        )


def test_an_unhealthy_gateway_refuses_the_route():
    with pytest.raises(GatewayUnhealthy):
        require_llm_route(
            _settings(), StaticLlmGatewayHealth(ok=False), expected_policy_identity=None
        )


def test_an_unexpected_policy_identity_refuses_the_route():
    with pytest.raises(GatewayUnhealthy):
        require_llm_route(
            _settings(),
            StaticLlmGatewayHealth(policy_identity="other-identity"),
            expected_policy_identity="fake-identity",
        )


def test_the_staging_world_refuses_the_subscription_route(tmp_path, db):
    from microdrama.pipeline.world import build_pipeline_world

    settings = Settings(
        execution_mode=ExecutionMode.OFFLINE_MOCK,
        paid_requests_enabled=False,
        llm_route="subscription",
        object_store_root=tmp_path,
    )
    with pytest.raises(ValueError, match="subscription"):
        build_pipeline_world(settings, db)


def test_the_legacy_world_still_composes_in_offline_mock(tmp_path, db):
    from microdrama.pipeline.world import build_pipeline_world

    settings = Settings(
        execution_mode=ExecutionMode.OFFLINE_MOCK,
        object_store_root=tmp_path,
    )
    world = build_pipeline_world(settings, db)
    assert world is not None

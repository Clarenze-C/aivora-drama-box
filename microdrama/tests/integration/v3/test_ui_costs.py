"""A5 P5 (A-T7's real-routes-and-templates gate on the costs surface; R-11.5):
the Costs screen renders A2's data API — the separate quantities stay separate
on the page (cash / accrued-unsettled / reserved exposure / attribution, never
merged), setup counted once, the subscription / LLM-estimate / quota panels, and
the season total vs budget. The V1 costs views stay unchanged.
"""

from __future__ import annotations

import re
import uuid
from datetime import timedelta
from typing import Any
from uuid import UUID

import pytest
from fastapi.testclient import TestClient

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
from microdrama.testing.fakes import fake_price_quote
from microdrama.testing.fakes.common import receipt_id_for

pytestmark = pytest.mark.db


@pytest.fixture
def world(db, offline_settings, tmp_path):
    from microdrama.pipeline.world import build_pipeline_world

    return build_pipeline_world(offline_settings, db)


def _season(world) -> tuple[Any, UUID, list[UUID], str]:
    """A real A2 season: create → setup approval → episodes at STORY LOCK."""
    principal = world.human_owner(f"a5-cost-{uuid.uuid4().hex[:6]}", "pw-a5-costs-001")
    from microdrama.budget.ledger import SETUP_STEP_KEYS

    result = world.v3_tracks.create_v3_season(
        principal, intake_ref="a5", idempotency_key=f"a5-season-{uuid.uuid4().hex[:8]}"
    )
    season_id = UUID(result["season_id"])
    setup_amount = 30_000_000
    step_caps = {key: 0 for key in sorted(SETUP_STEP_KEYS)}
    step_caps["step_01"] = setup_amount
    world.budget.approve_setup_budget(
        principal,
        season_id=season_id,
        amount_micro_usd=setup_amount,
        category_deltas={"RESEARCH_SCRIPT_PROMPTS_METADATA": setup_amount},
        step_caps=step_caps,
        reason="A5 costs screen",
        idempotency_key=f"a5-approve-{uuid.uuid4().hex[:8]}",
    )
    with world.db.transaction() as tx:
        episodes = world.v3_tracks.create_v3_episodes_in(
            tx,
            season_id=season_id,
            count=2,
            binding_count=2,
            binding_hash="ab" * 32,
        )
    password = "pw-a5-costs-001"
    return principal, season_id, episodes, password


def _hold(world, season_id: UUID, *, worst: int = 3_000_000):
    return world.budget.reserve(
        BudgetReservationRequest(
            request_id=uuid.uuid4(),
            semantic_key=f"a5-hold-{uuid.uuid4().hex[:8]}",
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


def _settle(world, season_id: UUID, hold, amount: int = 3_000_000):
    return world.budget.record_usage(
        UsageReceipt(
            receipt_id=receipt_id_for("fake-runpod", f"a5-settle-{uuid.uuid4().hex[:8]}"),
            provider="fake-runpod",
            provider_receipt_id=f"a5-settle-{uuid.uuid4().hex[:8]}",
            kind=ReceiptKind.SETTLEMENT,
            cost_basis=CostBasis.SYNTHETIC_FAKE,
            reservation_id=hold.id,
            episode_id=None,
            season_id=None,
            category=BudgetCategory.RESEARCH_SCRIPT_PROMPTS_METADATA,
            amount_micro_usd=amount,
            units=0,
            unit=PriceUnit.GPU_SECOND,
            observed_at=fake_price_quote(PriceUnit.GPU_SECOND).as_of,
            provenance=Provenance.FAKE_SYNTHETIC,
            step_key="step_01",
        )
    )


def _client(world) -> TestClient:
    from microdrama.api.app import create_app
    from microdrama.api.compose import build_components, build_services

    services = build_services(world.settings, db=world.db, store=world.store)
    components = build_components(services, cookie_secure=False)
    return TestClient(create_app(components))


def _sign_in(client: TestClient, world, principal, password: str) -> None:
    page = client.get("/auth/login")
    with world.db.transaction(readonly=True) as tx:
        username = tx.fetchone(
            "SELECT o.username FROM owners o JOIN human_sessions s ON s.owner_id = o.id "
            "WHERE s.id = %s",
            (principal.session_id,),
        )["username"]
    token = re.search(r'name="login_csrf" value="([^"]+)"', page.text).group(1)
    client.post(
        "/auth/login",
        data={"username": username, "password": password, "login_csrf": token},
    )
    assert client.cookies.get("md_session")


# --- the panels render from a seeded ledger ---------------------------------------------------------


def test_costs_screen_renders_the_separate_quantities(db, world) -> None:
    principal, season_id, episodes, password = _season(world)
    hold = _hold(world, season_id, worst=4_000_000)
    _settle(world, season_id, hold, amount=3_000_000)  # cash: a settlement closes the hold
    _hold(world, season_id, worst=1_000_000)  # reserved exposure: a second, open hold
    client = _client(world)
    _sign_in(client, world, principal, password)
    page = client.get(f"/ui/v3/seasons/{season_id}/costs")
    assert page.status_code == 200, page.text
    text = page.text
    for marker in (
        "Cash (settled)",
        "Accrued / unsettled",
        "Reserved exposure",
        "Attribution",
        "Setup (counted once)",
        "Subscription allocation",
        "LLM estimates",
        "Quota",
        "Season total vs budget",
        "Per-step costs",
        "Per-episode costs",
    ):
        assert marker in text, marker
    # the quantities stay separate: each renders its own value, none is the sum
    assert "US$3.0000" in text  # the settled cash
    assert "US$1.0000" in text  # the remaining reserved exposure
    # the attribution panel states it is never cash
    assert "never cash" in text or "display only" in text


def test_costs_screen_season_total_vs_budget(db, world) -> None:
    principal, season_id, episodes, password = _season(world)
    _hold(world, season_id, worst=2_000_000)
    client = _client(world)
    _sign_in(client, world, principal, password)
    page = client.get(f"/ui/v3/seasons/{season_id}/costs")
    assert page.status_code == 200
    # 2 episodes x US$10 + the setup inside the envelope: the cap is shown against
    # the committed total (the A2 §5.5 forecast line, not a new sum)
    assert "committed" in page.text
    assert "cap" in page.text
    assert "forecast" in page.text


def test_costs_screen_empty_ledger(db, world) -> None:
    principal, season_id, episodes, password = _season(world)
    client = _client(world)
    _sign_in(client, world, principal, password)
    page = client.get(f"/ui/v3/seasons/{season_id}/costs")
    assert page.status_code == 200
    assert "Cash (settled)" in page.text
    assert "US$0.0000" in page.text


def test_costs_screen_refuses_a_service_credential(db, world) -> None:
    from microdrama.contracts.enums import PrincipalKind

    principal, season_id, episodes, password = _season(world)
    client = _client(world)
    _sign_in(client, world, principal, password)
    token = world.auth.issue_service_credential("worker:a5-costs", PrincipalKind.SERVICE_WORKER)
    response = client.get(
        f"/ui/v3/seasons/{season_id}/costs",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 403


def test_costs_screen_foreign_owner_is_not_found(db, world) -> None:
    principal, season_id, episodes, password = _season(world)
    stranger = world.human_owner("a5-costs-stranger", "pw-a5-costs-002")
    client = _client(world)
    _sign_in(client, world, stranger, "pw-a5-costs-002")
    response = client.get(f"/ui/v3/seasons/{season_id}/costs")
    assert response.status_code == 404


# --- V1 unchanged -------------------------------------------------------------------------------------


def test_the_v1_episode_costs_route_is_unchanged(db, world) -> None:
    """The legacy JSON costs route keeps its owner-or-operator reader and shape."""
    from microdrama.contracts.season import CostPolicy
    from microdrama.testing.seed import seed_episode, seed_season

    principal, season_id, episodes, password = _season(world)
    v1_season, v1_episode = None, None
    with db.transaction() as tx:
        v1_season = seed_season(tx)
        v1_episode = seed_episode(tx, v1_season)
        world.budget.open_episode_account(
            tx,
            season_id=v1_season,
            episode_id=v1_episode,
            policy=CostPolicy(),
        )
    client = _client(world)
    _sign_in(client, world, principal, password)
    response = client.get(f"/episodes/{v1_episode}/costs")
    assert response.status_code == 200, response.text
    body = response.json()
    assert set(body) >= {"episode_id", "summary"} or "episode_id" in body

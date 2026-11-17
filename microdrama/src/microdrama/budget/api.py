"""Budget HTTP surface: ``GET /episodes/{episode_id}/costs`` and A2's
``GET /v3/seasons/{season_id}/costs`` (integrator registers this router).

The read dependency is supplied by the composition root, so authentication stays in one place.
Contract errors (for example NotFound for an episode without a budget) map to HTTP statuses
through the app's exception handlers.
"""

from collections.abc import Callable
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends

from microdrama.budget.service import BudgetService
from microdrama.contracts.cost import SeasonCostsV3
from microdrama.contracts.routes import CostView


def build_router(service: BudgetService, *, read_auth: Callable[..., Any]) -> APIRouter:
    router = APIRouter(tags=["budget"])

    @router.get("/episodes/{episode_id}/costs", response_model=CostView)
    def episode_costs(
        episode_id: UUID,
        principal: Annotated[Any, Depends(read_auth)],
    ) -> CostView:
        # A2 (N2R2-7/N2R3-5): a V3 episode id gets the access rule BEFORE any
        # financial read; V1 episode ids keep today's behaviour unchanged.
        return service.cost_view_checked(principal, episode_id)

    @router.get("/v3/seasons/{season_id}/costs", response_model=SeasonCostsV3)
    def season_costs(
        season_id: UUID,
        principal: Annotated[Any, Depends(read_auth)],
    ) -> SeasonCostsV3:
        return service.season_costs(principal, season_id)

    return router

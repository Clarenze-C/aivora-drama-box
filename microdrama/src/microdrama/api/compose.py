"""Wiring of accepted module factories into one app (integrator-owned).

``build_services`` constructs the shared services once; ``build_components`` turns them into
``AppComponents`` with every accepted module router registered. Owner modules never include
their own routers. Later milestones add their routers here as their tasks are accepted.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from fastapi import APIRouter, Request

from microdrama.budget import BudgetService
from microdrama.budget import build_router as build_budget_router
from microdrama.config import Settings
from microdrama.contracts.errors import PolicyDenied
from microdrama.contracts.infra import Clock, IdGenerator, ObjectStore
from microdrama.contracts.principals import Principal
from microdrama.contracts.routes import ComponentState
from microdrama.core.api import build_router as build_core_router
from microdrama.core.auth import OWNER_OR_OPERATOR_KINDS, AuthService, require_principal_kind
from microdrama.core.clock import SystemClock, UuidIds
from microdrama.core.hooks import ApprovalHook
from microdrama.core.http import (
    Dependency,
    human_or_service_dependency,
    human_session_dependency,
    service_dependency,
)
from microdrama.core.idempotency import IdempotencyService
from microdrama.core.jobs import JobService
from microdrama.core.v3_amendments import build_v3_amendment_service
from microdrama.core.v3_gates import build_v3_decision_service
from microdrama.core.v3_tracks import TrackService
from microdrama.persistence.db import Database
from microdrama.persistence.object_store import FilesystemObjectStore
from microdrama.review import IntakeService, ReviewService, not_configured_release_conditions
from microdrama.review import build_router as build_review_router
from microdrama.review.gate_conditions import ReleaseConditionsFn
from microdrama.review.v3_api import build_v3_amendment_router, build_v3_router
from microdrama.review.v3_progress import V3ProgressProjection
from microdrama.review.v3_ui import build_v3_ui_router

from .app import AppComponents, ReadinessProbe


@dataclass(frozen=True)
class Services:
    settings: Settings
    db: Database
    clock: Clock
    ids: IdGenerator
    auth: AuthService
    jobs: JobService
    idempotency: IdempotencyService
    budget: BudgetService
    store: ObjectStore | None = None
    review: ReviewService | None = None
    # The three-step Script Maker intake (T044b2): optional — an integrator that
    # has not composed the research/script-maker services simply gets no intake
    # routes, exactly like the review service itself without an object store.
    intake: IntakeService | None = None
    # A1: the V3 decision surface (normal composition: zero production handlers,
    # OQ-5 — every V3 gate answers NOT_AVAILABLE until its phase ships).
    v3_decision: Any = None
    v3_tracks: TrackService | None = None
    v3_amendments: Any = None


def build_services(
    settings: Settings,
    db: Database,
    *,
    clock: Clock | None = None,
    ids: IdGenerator | None = None,
    store: ObjectStore | None = None,
    release_conditions_fn: ReleaseConditionsFn = not_configured_release_conditions,
    approval_hooks: Sequence[ApprovalHook] = (),
    identity_lock_hook: ApprovalHook | None = None,
    intake: IntakeService | None = None,
) -> Services:
    """Construct every accepted service once.

    The review service exists only with an object store (it streams private media). Until the
    rights/capability conditions are wired (T029), the fail-closed default blocks every Gate 2
    APPROVE, and without an identity-lock hook (T011) every episode-one approval is refused.
    """
    clock = clock or SystemClock()
    ids = ids or UuidIds()
    if store is None and settings.object_store_root is not None:
        store = FilesystemObjectStore(settings.object_store_root)
    jobs = JobService(db, clock, ids)
    idempotency = IdempotencyService(db)
    budget = BudgetService(db, clock, ids, settings)
    review = None
    if store is not None:
        review = ReviewService(
            db,
            clock,
            ids,
            jobs=jobs,
            idempotency=idempotency,
            budget=budget,
            store=store,
            release_conditions_fn=release_conditions_fn,
            approval_hooks=approval_hooks,
            identity_lock_hook=identity_lock_hook,
        )
    v3_tracks_service = TrackService(db, clock=clock, ids=ids)
    services = Services(
        settings=settings,
        db=db,
        clock=clock,
        ids=ids,
        auth=AuthService(db, clock, ids),
        jobs=jobs,
        idempotency=idempotency,
        budget=budget,
        store=store,
        review=review,
        intake=intake,
        # A1: the V3 decision surface — the normal composition (zero production
        # handlers, OQ-5) whose wiring-time boundary rejects test injection.
        v3_decision=build_v3_decision_service(db, clock=clock, ids=ids, idempotency=idempotency),
        v3_tracks=v3_tracks_service,
        # A4: the composed coordinator (zero providers — NOT_AVAILABLE until F)
        # rides the composed TrackService.
        v3_amendments=build_v3_amendment_service(
            db,
            clock=clock,
            ids=ids,
            idempotency=idempotency,
            tracks=v3_tracks_service,
            jobs=jobs,
        ),
    )
    return services


def owner_or_operator_dependency(auth: AuthService) -> Dependency:
    """A human owner session or an operator (worker/scheduler) credential; anything else is 403.

    Runtime models and provider webhooks never read episode data through the API (AT-13).
    """
    authenticate = human_or_service_dependency(auth)

    async def owner_or_operator(request: Request) -> Principal:
        principal = await authenticate(request)
        require_principal_kind(
            principal, OWNER_OR_OPERATOR_KINDS, action="read episode data", error=PolicyDenied
        )
        return principal

    return owner_or_operator


def database_probe(db: Database):
    def probe() -> ComponentState:
        with db.transaction(readonly=True) as tx:
            tx.fetchval("SELECT 1")
        return ComponentState.OK

    return probe


def object_store_probe(store: ObjectStore | None):
    if store is None:
        return None

    def probe() -> ComponentState:
        root = getattr(store, "root", None)
        if root is not None and not root.is_dir():
            return ComponentState.UNAVAILABLE
        return ComponentState.OK

    return probe


def build_routers(services: Services, *, cookie_secure: bool = True) -> list[APIRouter]:
    auth = services.auth
    routers = [
        build_core_router(
            db=services.db,
            jobs=services.jobs,
            idempotency=services.idempotency,
            human_or_service=human_or_service_dependency(auth),
            service=service_dependency(auth),
        ),
        build_budget_router(services.budget, read_auth=owner_or_operator_dependency(auth)),
    ]
    if services.review is not None:
        routers.append(
            build_review_router(
                services.review,
                human_session=human_session_dependency(auth),
                auth=auth,
                cookie_secure=cookie_secure,
                intake=services.intake,
            )
        )
    if services.v3_decision is not None:
        routers.append(
            build_v3_router(
                services.v3_decision,
                human_session=human_session_dependency(auth),
            )
        )
    if services.v3_amendments is not None:
        routers.append(
            build_v3_amendment_router(
                services.v3_amendments,
                human_session=human_session_dependency(auth),
            )
        )
    # A5: the V3 UI shell — the typed progress read model behind every screen.
    routers.append(
        build_v3_ui_router(
            V3ProgressProjection(services.db, services.budget),
            human_session=human_session_dependency(auth),
            auth=auth,
            csrf_token_for=None,
            jobs=services.jobs,
            clock=services.clock,
            amendments=services.v3_amendments,
        )
    )
    return routers


def build_components(
    services: Services,
    *,
    extra_routers: Sequence[APIRouter] = (),
    cookie_secure: bool = True,
    queue_probe: ReadinessProbe | None = None,
    scheduler_probe: ReadinessProbe | None = None,
) -> AppComponents:
    """``queue_probe`` and ``scheduler_probe`` stay None in the staging
    composition (today's shape); A6c's production composition wires them over
    the durable jobs table and A6b's scheduler-health query."""
    return AppComponents(
        settings=services.settings,
        routers=[*build_routers(services, cookie_secure=cookie_secure), *extra_routers],
        database_probe=database_probe(services.db),
        queue_probe=queue_probe,
        object_store_probe=object_store_probe(services.store),
        scheduler_probe=scheduler_probe,
    )


__all__ = [
    "Services",
    "build_components",
    "build_routers",
    "build_services",
    "database_probe",
    "object_store_probe",
    "owner_or_operator_dependency",
]

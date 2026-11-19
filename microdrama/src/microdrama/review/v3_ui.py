"""The A5 UI shell routes (design note §6): the extended V3 ``progress.json``,
the poll script, and the operator screens — all human-session, owner-scoped,
rendered from real Jinja templates (A-T7's real-routes-and-templates gate).

Every handler is either a ``readonly=True`` display read over the
``V3ProgressProjection`` (no locks — A4's ``plan`` precedent) or a thin form
wrapper over an existing service (the decision routes stay A1's, the amendment
plan/confirm calls A4's service, recovery calls A3's). No new commands, no new
authority reads, no tracer registry entries (note §11).
"""

# NOTE: no ``from __future__ import annotations`` here — FastAPI resolves route
# annotations with ``get_type_hints`` (module globals only), so a stringified
# ``Depends(human_session)`` referencing this factory's closure parameter would
# not resolve and the parameter would silently degrade to a query parameter
# (the ``review/v3_api.py`` precedent).

from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import HTMLResponse, JSONResponse, Response

from microdrama.contracts.principals import Principal
from microdrama.core.auth import AuthService, require_human_owner
from microdrama.core.http import Dependency
from microdrama.review.api import (
    CSRF_COOKIE,
    _page_principal,
    _refuse_non_human_route,
    _review_principal,
)
from microdrama.review.render import render
from microdrama.review.v3_progress import V3ProgressProjection

#: The poll contract in one static asset (CSP: scripts come from ``self``; the
#: base template's CSP has no ``script-src``, so ``default-src 'self'`` applies
#: and an inline script would be blocked). Single-flight, visibility-gated,
#: 5 s interval, visible failure/recovery banner (note §8).
_POLL_JS = """(function () {
  "use strict";
  var root = document.body;
  var endpoint = root.getAttribute("data-progress-endpoint");
  var banner = document.getElementById("v3-poll-status");
  if (!endpoint || !banner) { return; }
  var inFlight = false;
  var lastGoodAt = null;
  function showBanner(text) {
    banner.textContent = text;
    banner.hidden = false;
  }
  function applyTab(tab, el) {
    el.setAttribute("data-tab-status", tab.status);
    var bar = el.querySelector("progress");
    if (bar) {
      if (tab.progress && tab.progress.progress_bp !== null) {
        bar.value = tab.progress.progress_bp;
      } else {
        bar.removeAttribute("value");
      }
    }
    var badge = el.querySelector(".v3-badge");
    if (badge) { badge.hidden = !tab.waiting_for_you; }
  }
  function refresh(payload) {
    document.querySelectorAll("[data-tab-key]").forEach(function (el) {
      var key = el.getAttribute("data-tab-key");
      var tab = (payload.tabs || []).filter(function (t) { return t.tab === key; })[0];
      if (tab) { applyTab(tab, el); }
    });
  }
  function poll() {
    if (inFlight) { return; }              // single-flight: never overlap
    if (document.visibilityState !== "visible") { return; }
    inFlight = true;
    fetch(endpoint, { credentials: "same-origin" })
      .then(function (response) {
        if (!response.ok) { throw new Error("HTTP " + response.status); }
        return response.json();
      })
      .then(function (payload) {
        refresh(payload);
        lastGoodAt = new Date().toLocaleTimeString();
        banner.hidden = true;              // a success clears the failure banner
      })
      .catch(function () {
        var when = lastGoodAt === null ? "never" : lastGoodAt;
        showBanner("Live update failed - showing data from " + when + "; retrying every 5 s.");
      })
      .then(function () { inFlight = false; });
  }
  setInterval(poll, 5000);
  window.addEventListener("pageshow", poll);
}());
"""

_SECURITY_HEADERS = {
    "Cache-Control": "no-store, private",
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
}


def build_v3_ui_router(
    projection: V3ProgressProjection,
    *,
    human_session: Dependency,
    auth: AuthService,
    csrf_token_for=None,
    jobs: Any = None,
    clock: Any = None,
    amendments: Any = None,
) -> APIRouter:
    """The V3 operator shell. ``human_session`` is core's cookie dependency
    (CSRF checked on unsafe methods); pages redirect anonymous browsers to the
    login page; the JSON endpoint keeps the review module's bearer-first
    refusal (a service credential is 403 before any body is read). ``jobs``,
    ``clock`` and ``amendments`` (the existing services the form routes wrap)
    are optional: without them the corresponding action routes answer
    NOT_AVAILABLE instead of half-working."""
    router = APIRouter(route_class=_refuse_non_human_route(auth), tags=["v3-ui"])
    review_principal = _review_principal(human_session, auth)
    page_principal = _page_principal(human_session)

    def _csrf(request: Request) -> str | None:
        if csrf_token_for is not None:
            return csrf_token_for(request)
        return request.cookies.get(CSRF_COOKIE)

    def _page(
        request: Request,
        principal: Principal,
        season_id: UUID,
        template: str,
        *,
        title: str,
        view: Any,
        error: dict[str, str] | None = None,
        **extra: Any,
    ) -> HTMLResponse:
        body = render(
            template,
            title=title,
            heading=title,
            signed_in=True,
            csrf=_csrf(request),
            view=view,
            season_id=season_id,
            error=error,
            **extra,
        )
        return HTMLResponse(body, headers=dict(_SECURITY_HEADERS))

    # --- the poll ----------------------------------------------------------------------------

    @router.get("/ui/v3/progress.js")
    def progress_js() -> Response:
        return Response(
            content=_POLL_JS,
            media_type="text/javascript; charset=utf-8",
            headers={"Cache-Control": "no-store"},
        )

    @router.get("/ui/v3/seasons/{season_id}/progress.json", response_model=None)
    def season_progress(
        season_id: UUID,
        principal: Annotated[Principal, Depends(review_principal)],
    ) -> JSONResponse:
        require_human_owner(principal)
        view = projection.season_view(principal, season_id)
        return JSONResponse(content=view.model_dump(mode="json"), headers=dict(_SECURITY_HEADERS))

    # --- Home (the shell page every V3 screen extends) -----------------------------------------

    @router.get("/ui/v3/seasons/{season_id}", response_class=HTMLResponse)
    def home_page(
        season_id: UUID,
        request: Request,
        principal: Annotated[Principal, Depends(page_principal)],
        episode: UUID | None = None,
    ) -> HTMLResponse:
        require_human_owner(principal)
        view = projection.season_view(principal, season_id, selected_episode_id=episode)
        return _page(request, principal, season_id, "v3_home.html", view=view, title="V3 Home")

    # --- the Episodes board (R-11.3): one mini-stepper row per episode --------------------------

    @router.get("/ui/v3/seasons/{season_id}/episodes", response_class=HTMLResponse)
    def episodes_board(
        season_id: UUID,
        request: Request,
        principal: Annotated[Principal, Depends(page_principal)],
    ) -> HTMLResponse:
        require_human_owner(principal)
        view = projection.season_view(principal, season_id)
        return _page(request, principal, season_id, "v3_episodes.html", view=view, title="Episodes")

    # --- Recovery and waits (A-T7 visible recovery; note §6) --------------------------------------

    def _scope_check(season_id: UUID, principal: Principal) -> None:
        """Ownership + workflow check on one plain read (every A5 handler's gate)."""
        from microdrama.core.workflow import require_workflow
        from microdrama.review.scope import require_season_access

        with projection.db.transaction(readonly=True) as tx:
            require_season_access(tx, principal, season_id)
            require_workflow(tx, season_id=season_id, expected="v3")

    def _recovery_page(
        request: Request,
        principal: Principal,
        season_id: UUID,
        *,
        error: dict[str, str] | None = None,
        notice: str | None = None,
    ) -> HTMLResponse:
        from microdrama.core.v3_recovery import discover_recovery_candidates

        _scope_check(season_id, principal)
        with projection.db.transaction(readonly=True) as tx:
            season_jobs = {
                row["id"]
                for row in tx.fetchall("SELECT id FROM jobs WHERE season_id = %s", (season_id,))
            }
            rows = [
                {
                    "job_id": candidate.job_id,
                    "operation_id": candidate.operation_id,
                    "job_status": candidate.job_status,
                    "operation_kind": candidate.operation_kind,
                    "operation_state": candidate.operation_state,
                    "unresolved": candidate.unresolved,
                    "needs_evidence": candidate.needs_evidence,
                    "needs_settlement": candidate.needs_settlement,
                    "needs_job_aftermath": candidate.needs_job_aftermath,
                    "scope_classification": candidate.scope_classification or "—",
                }
                for candidate in discover_recovery_candidates(tx)
                if candidate.job_id in season_jobs
            ]
        view = projection.season_view(principal, season_id)
        return _page(
            request,
            principal,
            season_id,
            "v3_recovery.html",
            view=view,
            title="Recovery",
            rows=rows,
            notice=notice,
            error=error,
        )

    @router.get("/ui/v3/seasons/{season_id}/recovery", response_class=HTMLResponse)
    def recovery_page(
        season_id: UUID,
        request: Request,
        principal: Annotated[Principal, Depends(page_principal)],
    ) -> HTMLResponse:
        require_human_owner(principal)
        return _recovery_page(request, principal, season_id)

    @router.post("/ui/v3/seasons/{season_id}/recovery/reconcile", response_class=HTMLResponse)
    def recovery_reconcile(
        season_id: UUID,
        request: Request,
        principal: Annotated[Principal, Depends(page_principal)],
    ) -> HTMLResponse:
        from microdrama.contracts.errors import MicrodramaError, NotAvailable
        from microdrama.core.v3_recovery import run_recovery_pass

        require_human_owner(principal)
        _scope_check(season_id, principal)
        try:
            if jobs is None or clock is None:
                raise NotAvailable(
                    "the recovery arms are not wired in this composition; "
                    "run_recovery_pass needs the job service"
                )
            with projection.db.transaction(readonly=True) as tx:
                foreign = tx.fetchval(
                    "SELECT 1 FROM jobs j JOIN seasons s ON s.id = j.season_id "
                    "WHERE j.track IS NOT NULL AND j.season_id <> %s "
                    "AND j.status IN ('CANCELLED', 'NEEDS_RECONCILIATION') LIMIT 1",
                    (season_id,),
                )
                owned = tx.fetchval("SELECT 1 FROM jobs WHERE season_id = %s LIMIT 1", (season_id,))
            if foreign is not None:
                # the pass is global (an A3 fact): an owner's button must never
                # settle another season's candidates — refuse visibly instead
                raise NotAvailable(
                    "another season has pending recovery; the pass is season-global "
                    "here, so run it from that season or the scheduler"
                )
            if owned is None:
                dispositions: list[str] = []
            else:
                dispositions = list(
                    run_recovery_pass(projection.db, jobs=jobs, clock=clock, actor=principal)
                )
        except MicrodramaError as exc:
            return _recovery_page(
                request, principal, season_id, error={"code": exc.code, "message": exc.message}
            )
        notice = "; ".join(dispositions) if dispositions else "the pass found nothing to settle"
        return _recovery_page(request, principal, season_id, notice=notice)

    @router.post("/ui/v3/seasons/{season_id}/recovery/resolve", response_class=HTMLResponse)
    def recovery_resolve(
        season_id: UUID,
        request: Request,
        principal: Annotated[Principal, Depends(page_principal)],
        job_id: Annotated[UUID, Form()],
        resolution: Annotated[str, Form(max_length=16)],
        evidence: Annotated[str, Form(min_length=1, max_length=2000)],
    ) -> HTMLResponse:
        from microdrama.contracts.errors import MicrodramaError, NotFound

        require_human_owner(principal)
        with projection.db.transaction(readonly=True) as tx:
            from microdrama.review.scope import require_season_access

            require_season_access(tx, principal, season_id)
            job_season = tx.fetchval("SELECT season_id FROM jobs WHERE id = %s", (job_id,))
            if job_season is None or str(job_season) != str(season_id):
                raise NotFound(f"job {job_id} not found")  # a foreign scope learns nothing
        try:
            jobs.resolve_reconciliation(
                job_id,
                actor=principal,
                resolution=resolution,
                evidence=evidence,
                worker_id=f"ui-resume:{principal.principal_id}",
                lease_ms=600_000,
            )
        except MicrodramaError as exc:
            return _recovery_page(
                request, principal, season_id, error={"code": exc.code, "message": exc.message}
            )
        return _recovery_page(
            request, principal, season_id, notice=f"job {job_id} resolved: {resolution}"
        )

    @router.get("/ui/v3/seasons/{season_id}/waits", response_class=HTMLResponse)
    def waits_page(
        season_id: UUID,
        request: Request,
        principal: Annotated[Principal, Depends(page_principal)],
    ) -> HTMLResponse:
        require_human_owner(principal)
        view = projection.season_view(principal, season_id)
        return _page(request, principal, season_id, "v3_waits.html", view=view, title="Waits")

    # --- Costs (A-T7's real-routes gate; A2's data API is the only source) ------------------------

    @router.get("/ui/v3/seasons/{season_id}/costs", response_class=HTMLResponse)
    def costs_page(
        season_id: UUID,
        request: Request,
        principal: Annotated[Principal, Depends(page_principal)],
    ) -> HTMLResponse:
        require_human_owner(principal)
        # A2's access-checked read is the only source (service credentials and
        # foreign owners are NotFound before any financial detail, N2R2-7)
        costs = projection.budget.season_costs(principal, season_id)
        view = projection.season_view(principal, season_id)
        return _page(
            request, principal, season_id, "v3_costs.html", view=view, title="Costs", costs=costs
        )

    # --- Amendments (SPEC §12.6: the impact screen shows the cost first) --------------------------

    def _amendments_page(
        request: Request,
        principal: Principal,
        season_id: UUID,
        *,
        error: dict[str, str] | None = None,
        notice: str | None = None,
    ) -> HTMLResponse:
        _scope_check(season_id, principal)
        with projection.db.transaction(readonly=True) as tx:
            rows = [
                dict(row)
                for row in tx.fetchall(
                    "SELECT id, created_at, trigger_kind, reason, impact_sha256, "
                    "rewind_to, episode_id, extension_id FROM amendments "
                    "WHERE season_id = %s ORDER BY created_at DESC, id",
                    (season_id,),
                )
            ]
        view = projection.season_view(principal, season_id)
        return _page(
            request,
            principal,
            season_id,
            "v3_amendments.html",
            view=view,
            title="Amendments",
            applied=rows,
            notice=notice,
            error=error,
        )

    @router.get("/ui/v3/seasons/{season_id}/amendments", response_class=HTMLResponse)
    def amendments_page(
        season_id: UUID,
        request: Request,
        principal: Annotated[Principal, Depends(page_principal)],
    ) -> HTMLResponse:
        require_human_owner(principal)
        return _amendments_page(request, principal, season_id)

    def _plan_from_form(
        season_id: UUID, root_kind: str, root_id: UUID, reason: str, episode_id: UUID | None
    ):
        from microdrama.contracts.errors import NotAvailable, SchemaInvalid
        from microdrama.contracts.v3 import V3AmendmentPlanRequest

        if amendments is None:
            raise NotAvailable(
                "the amendment coordinator has no dependency providers in this "
                "composition (phase A): impacts arrive with phase F's integration"
            )
        try:
            return V3AmendmentPlanRequest.model_validate(
                {
                    "season_id": str(season_id),
                    "episode_id": str(episode_id) if episode_id else None,
                    "changed_roots": [{"kind": root_kind, "id": str(root_id)}],
                    "reason": reason,
                }
            )
        except ValueError as exc:
            raise SchemaInvalid(f"the impact form does not build a valid plan: {exc}") from exc

    @router.post("/ui/v3/seasons/{season_id}/amendments/impact", response_class=HTMLResponse)
    def amendment_impact(
        season_id: UUID,
        request: Request,
        principal: Annotated[Principal, Depends(page_principal)],
        root_kind: Annotated[str, Form(max_length=40)],
        root_id: Annotated[UUID, Form()],
        reason: Annotated[str, Form(min_length=1, max_length=2000)],
        episode_id: Annotated[UUID | None, Form()] = None,
    ) -> HTMLResponse:
        from microdrama.contracts.errors import MicrodramaError

        require_human_owner(principal)
        _scope_check(season_id, principal)
        try:
            plan_request = _plan_from_form(season_id, root_kind, root_id, reason, episode_id)
            impact = amendments.plan(principal, season_id, plan_request)
        except MicrodramaError as exc:
            return _amendments_page(
                request, principal, season_id, error={"code": exc.code, "message": exc.message}
            )
        view = projection.season_view(principal, season_id)
        from microdrama.review.forms import new_idempotency_key

        return _page(
            request,
            principal,
            season_id,
            "v3_amendment_impact.html",
            view=view,
            title="Amendment impact",
            impact=impact,
            form=dict(root_kind=root_kind, root_id=str(root_id), reason=reason),
            key=new_idempotency_key(),
        )

    @router.post("/ui/v3/seasons/{season_id}/amendments/confirm", response_class=HTMLResponse)
    def amendment_confirm(
        season_id: UUID,
        request: Request,
        principal: Annotated[Principal, Depends(page_principal)],
        root_kind: Annotated[str, Form(max_length=40)],
        root_id: Annotated[UUID, Form()],
        reason: Annotated[str, Form(min_length=1, max_length=2000)],
        impact_sha256: Annotated[str, Form(min_length=64, max_length=64)],
        expected_revision: Annotated[int, Form(ge=0)],
        idempotency_key: Annotated[str, Form(min_length=8, max_length=200)],
        episode_id: Annotated[UUID | None, Form()] = None,
    ) -> HTMLResponse:
        from microdrama.contracts.errors import MicrodramaError
        from microdrama.contracts.v3 import V3AmendmentConfirmCommand

        require_human_owner(principal)
        _scope_check(season_id, principal)
        try:
            if amendments is None:
                from microdrama.contracts.errors import NotAvailable

                raise NotAvailable(
                    "the amendment coordinator has no dependency providers in this "
                    "composition (phase A)"
                )
            command = V3AmendmentConfirmCommand.model_validate(
                {
                    "season_id": str(season_id),
                    "episode_id": str(episode_id) if episode_id else None,
                    "changed_roots": [{"kind": root_kind, "id": str(root_id)}],
                    "reason": reason,
                    "impact_sha256": impact_sha256,
                    "expected_revision": expected_revision,
                    "idempotency_key": idempotency_key,
                }
            )
            result = amendments.confirm(principal, season_id, command)
        except MicrodramaError as exc:
            # a stale impact or a moved revision: a visible refusal with the next
            # step, never a raw error page
            message = exc.message
            if exc.code in ("STALE_REVISION", "CONFLICT"):
                message = f"{message} — re-open the impact screen and confirm the fresh impact."
            return _amendments_page(
                request, principal, season_id, error={"code": exc.code, "message": message}
            )
        return _amendments_page(
            request,
            principal,
            season_id,
            notice=f"amendment applied ({result.body.get('amendment_id', '')})",
        )

    return router


__all__ = ["build_v3_ui_router"]

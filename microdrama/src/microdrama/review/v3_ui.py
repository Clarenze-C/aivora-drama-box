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

from fastapi import APIRouter, Depends, Request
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
) -> APIRouter:
    """The V3 operator shell. ``human_session`` is core's cookie dependency
    (CSRF checked on unsafe methods); pages redirect anonymous browsers to the
    login page; the JSON endpoint keeps the review module's bearer-first
    refusal (a service credential is 403 before any body is read)."""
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

    return router


__all__ = ["build_v3_ui_router"]

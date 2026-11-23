"""V3 gate decision routes (A1 §5): one JSON command route and a minimal HTML form.

The full V3 UI is A5; A1 ships the minimal form under ``/ui/v3`` so both surfaces go
through the same session/CSRF machinery as V1 (A-T3's JSON+HTML coverage). The
service-credential refusal, human-session rule and CSRF enforcement are the existing
ones: the router reuses core's ``human_session`` dependency (CSRF checked on unsafe
methods) and the route-level non-human bearer refusal.
"""

# NOTE: no ``from __future__ import annotations`` here — FastAPI resolves route
# annotations with ``get_type_hints`` (module globals only), so a stringified
# ``Depends(human_session)`` referencing this factory's closure parameter would not
# resolve and the parameter would silently degrade to a query parameter.

from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import ValidationError

from microdrama.contracts.enums import GateType
from microdrama.contracts.errors import SchemaInvalid
from microdrama.contracts.principals import Principal
from microdrama.contracts.v3 import (
    V3AmendmentConfirmCommand,
    V3AmendmentPlanRequest,
    V3DecisionCommand,
)
from microdrama.core.http import Dependency

_DECISION_FORM = """<!doctype html>
<html lang="en">
<head><meta charset="utf-8"><title>V3 gate decision — {gate}</title></head>
<body>
<h1>Season {season_id} — {gate}</h1>
<form method="post" action="/ui/v3/seasons/{season_id}/gates/{gate}/decision">
  <input type="hidden" name="csrf_token" value="{csrf}">
  <label>action
    <select name="action">
      <option>APPROVE</option><option>REVISE</option><option>REJECT</option>
    </select></label><br>
  <label>activation id <input name="activation_id" value="{activation_id}" required></label><br>
  <label>episode id (episode final) <input name="episode_id" value="{episode_id}" size="40"></label><br>
  <label>expected revision <input name="expected_revision" type="number" min="0" value="{revision}" required></label><br>
  <label>expected content revision <input name="expected_content_revision" type="number" min="0" value="{content_revision}" required></label><br>
  <label>binding sha256 <input name="binding_sha256" value="{binding}" size="70" required></label><br>
  <label>idempotency key <input name="idempotency_key" required></label><br>
  <label>note key (season revise) <input name="note_key"></label>
  <label>note body (season revise) <input name="note_body"></label><br>
  <label>feedback category (episode-final revise)
    <select name="feedback_category">
      <option>identity_voice</option><option>thai_dialogue</option><option>subtitles</option>
      <option>motivation</option><option>continuity_props</option><option>pacing</option>
      <option>sound</option><option selected>other</option>
    </select></label>
  <label>feedback start ms (episode-final revise) <input name="feedback_start_ms" type="number" min="0"></label>
  <label>feedback end ms (episode-final revise) <input name="feedback_end_ms" type="number" min="0"></label><br>
  <label>feedback comment (episode-final revise) <input name="feedback_comment" size="70"></label><br>
  <label>reason <input name="reason" size="70"></label><br>
  <button type="submit">Decide</button>
</form>
</body>
</html>
"""


def _command_response(result: Any) -> JSONResponse:
    return JSONResponse(status_code=result.status_code, content=result.body)


def build_v3_router(
    service: Any,
    *,
    human_session: Dependency,
    csrf_token_for: Any = None,
) -> APIRouter:
    """The V3 decision surface: JSON + a minimal HTML form (both human-session + CSRF)."""
    router = APIRouter(tags=["v3"])

    def _csrf(request: Request) -> str | None:
        if csrf_token_for is None:
            return request.cookies.get("md_csrf")
        return csrf_token_for(request)

    @router.post("/v3/seasons/{season_id}/gates/{gate}/decision", response_model=None)
    def decide(
        season_id: UUID,
        gate: GateType,
        command: V3DecisionCommand,
        principal: Annotated[Principal, Depends(human_session)],
    ) -> JSONResponse:
        if command.season_id != season_id or command.gate is not gate:
            raise SchemaInvalid("the command must name the route's season and gate")
        return _command_response(service.decide(principal, season_id, command))

    @router.get("/ui/v3/seasons/{season_id}/gates/{gate}", response_class=HTMLResponse)
    def decision_form(
        season_id: UUID,
        gate: GateType,
        request: Request,
        principal: Annotated[Principal, Depends(human_session)],
    ) -> HTMLResponse:
        csrf = _csrf(request)
        page = _DECISION_FORM.format(
            gate=gate.value,
            season_id=season_id,
            csrf=csrf or "",
            activation_id="",
            episode_id="",
            revision=0,
            content_revision=0,
            binding="",
        )
        return HTMLResponse(page)

    @router.post("/ui/v3/seasons/{season_id}/gates/{gate}/decision", response_model=None)
    def decide_form(
        season_id: UUID,
        gate: GateType,
        principal: Annotated[Principal, Depends(human_session)],
        action: Annotated[str, Form()],
        activation_id: Annotated[UUID, Form()],
        expected_revision: Annotated[int, Form(ge=0)],
        expected_content_revision: Annotated[int, Form(ge=0)],
        binding_sha256: Annotated[str, Form(min_length=64, max_length=64)],
        idempotency_key: Annotated[str, Form(min_length=8, max_length=200)],
        episode_id: Annotated[UUID | None, Form()] = None,
        note_key: Annotated[str | None, Form(max_length=80)] = None,
        note_body: Annotated[str | None, Form(max_length=2000)] = None,
        feedback_category: Annotated[str | None, Form(max_length=40)] = None,
        feedback_start_ms: Annotated[int | None, Form(ge=0)] = None,
        feedback_end_ms: Annotated[int | None, Form(ge=0)] = None,
        feedback_comment: Annotated[str | None, Form(max_length=2000)] = None,
        reason: Annotated[str | None, Form(max_length=2000)] = None,
        target_kind: Annotated[str | None, Form(max_length=40)] = None,
        target_id: Annotated[UUID | None, Form()] = None,
    ) -> JSONResponse:
        # A1V-6: the form carries the gate-specific command shapes — the episode id
        # (exactly when the gate is EPISODE_FINAL) and one timecoded feedback item
        # (EPISODE_FINAL REVISE requires nonempty feedback); the command model's
        # own polarity rules stay the single validator. B1 §5 D2 adds the decision
        # target (a LOCK Approve — the SEASON_CONCEPT gate — names the proposal
        # it approves).
        payload: dict[str, Any] = {
            "gate": gate.value,
            "action": action,
            "season_id": str(season_id),
            "activation_id": str(activation_id),
            "expected_revision": expected_revision,
            "expected_content_revision": expected_content_revision,
            "binding_sha256": binding_sha256,
            "idempotency_key": idempotency_key,
        }
        if episode_id is not None:
            payload["episode_id"] = str(episode_id)
        if note_key and note_body:
            payload["notes"] = [{"note_key": note_key, "body": note_body}]
        if feedback_comment:
            payload["feedback"] = [
                {
                    "category": feedback_category or "other",
                    "start_ms": feedback_start_ms or 0,
                    "end_ms": feedback_end_ms or 0,
                    "comment": feedback_comment,
                }
            ]
        if reason:
            payload["reason"] = reason
        if target_kind and target_id is not None:
            payload["target"] = {"kind": target_kind, "id": str(target_id)}
        try:
            command = V3DecisionCommand.model_validate(payload)
        except ValidationError as exc:
            raise SchemaInvalid(
                "the decision form does not build a valid command",
                errors=[
                    {"loc": list(e.get("loc", ())), "msg": e.get("msg", "")}
                    for e in exc.errors()[:5]
                ],
            ) from exc
        return _command_response(service.decide(principal, season_id, command))

    return router


def build_v3_amendment_router(
    service: Any,
    *,
    human_session: Dependency,
) -> APIRouter:
    """The A4 amendment command surface (JSON only — A5 owns the screens): the
    plan/impact computation and Confirm. Both are human-session routes on the same
    machinery as the decision routes; Confirm is an unsafe method, so CSRF applies
    through the session dependency exactly as the decision form's does."""
    router = APIRouter(tags=["v3-amendments"])

    @router.post("/v3/seasons/{season_id}/amendments/impact", response_model=None)
    def plan(
        season_id: UUID,
        request: V3AmendmentPlanRequest,
        principal: Annotated[Principal, Depends(human_session)],
    ) -> JSONResponse:
        if request.season_id != season_id:
            raise SchemaInvalid("the request must name the route's season")
        impact = service.plan(principal, season_id, request)
        return JSONResponse(status_code=200, content=impact.model_dump(mode="json"))

    @router.post("/v3/seasons/{season_id}/amendments/confirm", response_model=None)
    def confirm(
        season_id: UUID,
        command: V3AmendmentConfirmCommand,
        principal: Annotated[Principal, Depends(human_session)],
    ) -> JSONResponse:
        if command.season_id != season_id:
            raise SchemaInvalid("the command must name the route's season")
        result = service.confirm(principal, season_id, command)
        return JSONResponse(status_code=result.status_code, content=result.body)

    return router


__all__ = ["build_v3_amendment_router", "build_v3_router"]

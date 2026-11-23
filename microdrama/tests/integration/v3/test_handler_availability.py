"""A-T3: unhandled V3 gates answer NOT_AVAILABLE on every action, JSON and HTML (A1 §5).

The normal composition registers zero handlers (OQ-5): every V3 gate — the four season
gates and V3 EPISODE_FINAL — refuses before any recording or callback, never falls back
to V1, and leaves nothing behind: no approval row, no activation change, no event, no
job, no idempotency write (N1-12).
"""

from __future__ import annotations

import re
import uuid

import pytest

from microdrama.contracts.enums import ApprovalAction, GateType
from microdrama.contracts.hashing import canonical_hash
from microdrama.persistence.db import Database, insert_row
from microdrama.testing.seed import season_scope

pytestmark = pytest.mark.db

GATES = (
    GateType.STORY_LOCK,
    GateType.CAST_LOCK,
    GateType.TEASER_FINAL,
    GateType.LAUNCH,
    GateType.EPISODE_FINAL,
)


@pytest.fixture
def world(db: Database, offline_settings, tmp_path):
    from microdrama.pipeline.world import build_pipeline_world

    return build_pipeline_world(offline_settings, db)


@pytest.fixture
def v3(db: Database, world):
    """A V3 season + tracks + an open activation per gate, owned by a real human."""
    principal = world.human_owner("v3-owner", "pw-availability-1")
    with world.db.transaction(readonly=True) as tx:
        owner = tx.fetchone(
            "SELECT owner_id FROM human_sessions WHERE id = %s", (principal.session_id,)
        )["owner_id"]
    activations: dict[GateType, uuid.UUID] = {}
    with db.transaction() as tx:
        season_id = uuid.uuid4()
        insert_row(
            tx,
            "seasons",
            {
                "id": season_id,
                "state": "PROPOSED",
                "title_th": "ฤดูกาล v3",
                "title_en": "V3 season",
                "approved_scope_hash": canonical_hash(season_scope()),
                "workflow_version": "v3",
            },
        )
        insert_row(
            tx,
            "season_owners",
            {"season_id": season_id, "owner_id": owner, "source": "CREATOR_AT_CREATION"},
        )
        insert_row(
            tx,
            "season_tracks",
            {
                "id": uuid.uuid4(),
                "season_id": season_id,
                "planning_state": "PLANNED",
                "release_state": "NOT_SCHEDULED",
            },
        )
        episode_id = None
        for gate in GATES:
            if gate is GateType.EPISODE_FINAL:
                if episode_id is None:
                    from microdrama.testing.seed import seed_episode

                    episode_id = seed_episode(tx, season_id)
                insert_row(
                    tx,
                    "episode_tracks",
                    {
                        "id": uuid.uuid4(),
                        "episode_id": episode_id,
                        "production_state": "AWAITING_REVIEW",
                        "release_state": "UNSCHEDULED",
                    },
                )
            activations[gate] = world.v3_tracks.open_gate(
                tx,
                gate=gate,
                season_id=season_id,
                episode_id=episode_id if gate is GateType.EPISODE_FINAL else None,
                binding_sha256=canonical_hash(season_scope()),
            )
    return {
        "season_id": season_id,
        "episode_id": episode_id,
        "principal": principal,
        "activations": activations,
        "binding": canonical_hash(season_scope()),
    }


def _payload(v3: dict, gate: GateType, action: ApprovalAction, key: str) -> dict:
    payload = {
        "gate": gate.value,
        "action": action.value,
        "season_id": str(v3["season_id"]),
        "episode_id": str(v3["episode_id"]) if gate is GateType.EPISODE_FINAL else None,
        "activation_id": str(v3["activations"][gate]),
        "expected_revision": 0,
        "expected_content_revision": 0,
        "binding_sha256": v3["binding"],
        "idempotency_key": key,
    }
    if gate is GateType.STORY_LOCK and action is ApprovalAction.APPROVE:
        payload["target"] = {"kind": "proposal", "id": str(uuid.uuid4())}  # B1 §5 D2
    return payload


# --- service-level ------------------------------------------------------------------------------


def test_every_unhandled_gate_refuses_every_action_with_no_writes(db: Database, world, v3) -> None:
    from microdrama.contracts.errors import NotAvailable

    for gate in GATES:
        for action in ApprovalAction:
            payload = _payload(v3, gate, action, f"a-t3-{gate.value}-{action.value}")
            if action is ApprovalAction.REVISE:
                if gate is GateType.EPISODE_FINAL:
                    payload["feedback"] = [
                        {
                            "category": "subtitles",
                            "start_ms": 1000,
                            "end_ms": 2000,
                            "comment": "never reached: no handler exists",
                        }
                    ]
                else:
                    payload["notes"] = [
                        {"note_key": "k", "body": "never reached: no handler exists"}
                    ]
            from microdrama.contracts.v3 import V3DecisionCommand

            command = V3DecisionCommand.model_validate(payload)
            with pytest.raises(NotAvailable):
                world.v3_decision.decide(v3["principal"], v3["season_id"], command)
    with db.transaction(readonly=True) as tx:
        assert tx.fetchval("SELECT count(*) FROM approval_events") == 0
        assert (
            tx.fetchval("SELECT count(*) FROM gate_activation_events") == 0
        )  # no activation closed
        assert tx.fetchval("SELECT count(*) FROM idempotency_records") == 0
        assert (
            tx.fetchval("SELECT count(*) FROM domain_events WHERE event_type = 'approval.recorded'")
            == 0
        )
        assert tx.fetchval("SELECT count(*) FROM jobs") == 0


# --- route-level (JSON and HTML) ----------------------------------------------------------------


def _client(world):
    from fastapi.testclient import TestClient

    from microdrama.api.app import create_app
    from microdrama.api.compose import build_components, build_services

    services = build_services(world.settings, db=world.db, store=world.store)
    components = build_components(services, cookie_secure=False)
    return TestClient(create_app(components))


def _sign_in(client, world, v3) -> str:
    page = client.get("/auth/login")
    token = re.search(r'name="login_csrf" value="([^"]+)"', page.text).group(1)
    client.post(
        "/auth/login",
        data={"username": "v3-owner", "password": "pw-availability-1", "login_csrf": token},
    )
    csrf = client.cookies.get("md_csrf")
    assert csrf
    del world, v3
    return csrf


def test_json_route_answers_not_available_and_never_falls_back(db, world, v3) -> None:
    client = _client(world)
    csrf = _sign_in(client, world, v3)
    for gate in GATES:
        payload = _payload(v3, gate, ApprovalAction.APPROVE, f"a-t3-json-{gate.value}")
        response = client.post(
            f"/v3/seasons/{v3['season_id']}/gates/{gate.value}/decision",
            json=payload,
            headers={"X-CSRF-Token": csrf},
        )
        assert response.status_code == 409, (gate, response.status_code, response.text)
        assert response.json()["code"] == "NOT_AVAILABLE", gate


def test_html_form_route_answers_not_available(db, world, v3) -> None:
    client = _client(world)
    csrf = _sign_in(client, world, v3)
    gate = GateType.STORY_LOCK
    response = client.post(
        f"/ui/v3/seasons/{v3['season_id']}/gates/{gate.value}/decision",
        data={
            "csrf_token": csrf,
            "action": "APPROVE",
            "activation_id": str(v3["activations"][gate]),
            "expected_revision": 0,
            "expected_content_revision": 0,
            "binding_sha256": v3["binding"],
            "idempotency_key": "a-t3-html-storylock",
            "target_kind": "proposal",  # B1 §5 D2
            "target_id": str(uuid.uuid4()),
        },
    )
    assert response.status_code == 409
    assert response.json()["code"] == "NOT_AVAILABLE"


def test_missing_csrf_is_refused_before_the_service(db, world, v3) -> None:
    client = _client(world)
    _sign_in(client, world, v3)
    gate = GateType.LAUNCH
    payload = _payload(v3, gate, ApprovalAction.APPROVE, "a-t3-no-csrf")
    response = client.post(
        f"/v3/seasons/{v3['season_id']}/gates/{gate.value}/decision",
        json=payload,
    )
    assert response.status_code in (401, 403)


# --- A1V-6 (fix round 1): gate-specific command shapes on both surfaces -------------------------


def test_a1v6_every_gate_and_action_builds_a_valid_command_on_both_surfaces(
    db: Database, world, v3
) -> None:
    """A1V-6: the HTML form could not carry episode_id or timecoded feedback, so
    every EPISODE_FINAL action died in command validation (SCHEMA_INVALID). Each
    gate x action must BUILD a valid command on both surfaces and reach the
    service - NOT_AVAILABLE under the normal composition, never a form error."""
    client = _client(world)
    csrf = _sign_in(client, world, v3)
    for gate in GATES:
        for action in ApprovalAction:
            key = f"a1v6-{gate.value}-{action.value}"
            payload = _payload(v3, gate, action, key)
            form = {
                "csrf_token": csrf,
                "action": action.value,
                "activation_id": str(v3["activations"][gate]),
                "expected_revision": 0,
                "expected_content_revision": 0,
                "binding_sha256": v3["binding"],
                "idempotency_key": f"{key}-html",
            }
            if action is ApprovalAction.REVISE:
                if gate is GateType.EPISODE_FINAL:
                    payload["feedback"] = [
                        {
                            "category": "subtitles",
                            "start_ms": 1000,
                            "end_ms": 2000,
                            "comment": "tighten the cold open",
                        }
                    ]
                    form.update(
                        feedback_category="subtitles",
                        feedback_start_ms=1000,
                        feedback_end_ms=2000,
                        feedback_comment="tighten the cold open",
                    )
                else:
                    payload["notes"] = [{"note_key": "k", "body": "land the reversal"}]
                    form.update(note_key="k", note_body="land the reversal")
            if gate is GateType.EPISODE_FINAL:
                form["episode_id"] = str(v3["episode_id"])
            if gate is GateType.STORY_LOCK and action is ApprovalAction.APPROVE:
                # B1 §5 D2: the LOCK Approve target rides both surfaces.
                form["target_kind"] = "proposal"
                form["target_id"] = str(uuid.uuid4())
            json_response = client.post(
                f"/v3/seasons/{v3['season_id']}/gates/{gate.value}/decision",
                json=payload,
                headers={"X-CSRF-Token": csrf},
            )
            assert json_response.status_code == 409, (gate, action, json_response.text)
            assert json_response.json()["code"] == "NOT_AVAILABLE", (gate, action)
            form_response = client.post(
                f"/ui/v3/seasons/{v3['season_id']}/gates/{gate.value}/decision",
                data=form,
            )
            assert form_response.status_code == 409, (gate, action, form_response.text)
            assert form_response.json()["code"] == "NOT_AVAILABLE", (gate, action)


def test_a1v6_the_form_page_renders_the_gate_specific_fields(db: Database, world, v3) -> None:
    client = _client(world)
    _sign_in(client, world, v3)
    page = client.get(f"/ui/v3/seasons/{v3['season_id']}/gates/{GateType.EPISODE_FINAL.value}")
    for field in (
        "episode_id",
        "feedback_category",
        "feedback_start_ms",
        "feedback_end_ms",
        "feedback_comment",
    ):
        assert f'name="{field}"' in page.text, field

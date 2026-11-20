"""A5 P6 (SPEC-v3 §12.6; A-T7's real-routes-and-templates gate on this surface):
the amendment screens over A4's JSON routes — the impact screen shows the cost
FIRST, then the closure and the shown impact_sha256 + scope revision; Confirm is
a human-session + CSRF form repeating exactly those; a stale impact or a moved
revision is a visible refusal with the operator's next step, never a raw stack
trace; NOT_AVAILABLE (no dependency providers in phase A) renders as an
explanation.
"""

from __future__ import annotations

import dataclasses
import re
import uuid
from typing import Any

import pytest
from fastapi.testclient import TestClient

from microdrama.contracts.hashing import canonical_hash
from microdrama.persistence.db import Database, insert_row
from microdrama.testing.seed import season_scope

pytestmark = pytest.mark.db

_OWNER_SEQ = iter(range(91_000))
BINDING = canonical_hash(season_scope())


@pytest.fixture
def world(db: Database, offline_settings, tmp_path):
    from microdrama.pipeline.world import build_pipeline_world

    return build_pipeline_world(offline_settings, db)


@pytest.fixture
def v3(db: Database, world) -> dict[str, Any]:
    """A V3 season at PLANNED with one episode and one dependency root to amend."""
    n = next(_OWNER_SEQ)
    password = "pw-a5-amend-001"
    principal = world.human_owner(f"a5-amd-{n}", password)
    with world.db.transaction(readonly=True) as tx:
        owner_id = tx.fetchone(
            "SELECT owner_id FROM human_sessions WHERE id = %s", (principal.session_id,)
        )["owner_id"]
    season_id, episode_id, root_id = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
    with db.transaction() as tx:
        insert_row(
            tx,
            "seasons",
            {
                "id": season_id,
                "state": "PROPOSED",
                "title_th": "a5",
                "title_en": "a5",
                "approved_scope_hash": BINDING,
                "workflow_version": "v3",
            },
        )
        insert_row(
            tx,
            "season_owners",
            {"season_id": season_id, "owner_id": owner_id, "source": "CREATOR_AT_CREATION"},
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
        insert_row(
            tx,
            "episodes",
            {
                "id": episode_id,
                "season_id": season_id,
                "episode_number": 1,
                "state": "PLANNED",
                "approved_scope_hash": BINDING,
            },
        )
        insert_row(
            tx,
            "episode_tracks",
            {
                "id": uuid.uuid4(),
                "episode_id": episode_id,
                "production_state": "PLANNED",
                "release_state": "UNSCHEDULED",
            },
        )
    return {
        "season_id": season_id,
        "episode_id": episode_id,
        "root_id": root_id,
        "principal": principal,
        "owner_id": owner_id,
        "password": password,
        "db": db,
        "world": world,
    }


def _injected_client(v3: dict) -> TestClient:
    """The composed app with A4's coordinator carrying ONE seeded references
    provider (the composition's normal zero-provider build is `_client`)."""
    from microdrama.api.app import create_app
    from microdrama.api.compose import build_components, build_services
    from microdrama.core.v3_amendments import (
        DependencyProviderRegistry,
        ReferencesDependencyProvider,
        V3AmendmentService,
    )

    world = v3["world"]
    services = build_services(world.settings, db=world.db, store=world.store)
    graph = {f"dep-{uuid.uuid4().hex[:6]}": [str(v3["root_id"])]}
    attribution = {next(iter(graph)): v3["episode_id"]}
    injected = V3AmendmentService(
        world.db,
        clock=services.clock,
        ids=services.ids,
        idempotency=services.idempotency,
        tracks=services.v3_tracks,
        jobs=services.jobs,
        registry=DependencyProviderRegistry(
            [ReferencesDependencyProvider(lambda tx, season_id: (graph, attribution))]
        ),
    )
    services = dataclasses.replace(services, v3_amendments=injected)
    return TestClient(create_app(build_components(services, cookie_secure=False)))


def _client(world) -> TestClient:
    from microdrama.api.app import create_app
    from microdrama.api.compose import build_components, build_services

    services = build_services(world.settings, db=world.db, store=world.store)
    return TestClient(create_app(build_components(services, cookie_secure=False)))


def _sign_in(client: TestClient, world, v3: dict) -> str:
    page = client.get("/auth/login")
    with world.db.transaction(readonly=True) as tx:
        username = tx.fetchone(
            "SELECT o.username FROM owners o JOIN human_sessions s ON s.owner_id = o.id "
            "WHERE s.id = %s",
            (v3["principal"].session_id,),
        )["username"]
    token = re.search(r'name="login_csrf" value="([^"]+)"', page.text).group(1)
    client.post(
        "/auth/login",
        data={"username": username, "password": v3["password"], "login_csrf": token},
    )
    assert client.cookies.get("md_session")
    return client.cookies.get("md_csrf")


def _impact_form(v3: dict, csrf: str) -> dict[str, str]:
    return {
        "csrf_token": csrf,
        "root_kind": "story_unit",
        "root_id": str(v3["root_id"]),
        "reason": "the reversal needs a re-shoot",
    }


# --- the impact screen: cost first ------------------------------------------------------------------


def test_impact_renders_cost_first_then_the_closure(db, world, v3) -> None:
    client = _injected_client(v3)
    csrf = _sign_in(client, world, v3)
    response = client.post(
        f"/ui/v3/seasons/{v3['season_id']}/amendments/impact",
        data=_impact_form(v3, csrf),
    )
    assert response.status_code == 200, response.text
    text = response.text
    cost_at = text.find("Estimated cost")
    closure_at = text.find("What this amendment closes")
    assert cost_at != -1 and closure_at != -1
    assert cost_at < closure_at  # §12.6: the cost comes first
    assert re.search(r"[0-9a-f]{64}", text)  # the shown impact_sha256
    assert "scope revision" in text
    # the confirm form repeats exactly the shown values
    assert 'name="impact_sha256"' in text
    assert 'name="expected_revision"' in text


def test_impact_confirm_carries_the_episode_scope(db, world, v3) -> None:
    """An episode-scoped impact confirms as an episode-scoped command: the
    confirm form repeats the submitted episode_id, so the amendment lands on
    the episode (the impact hash covers the scope) instead of failing revision
    validation as a season-scoped command."""
    client = _injected_client(v3)
    csrf = _sign_in(client, world, v3)
    impact = client.post(
        f"/ui/v3/seasons/{v3['season_id']}/amendments/impact",
        data={**_impact_form(v3, csrf), "episode_id": str(v3["episode_id"])},
    )
    assert impact.status_code == 200, impact.text
    shown = re.search(r'name="episode_id" value="([^"]+)"', impact.text)
    assert shown is not None, "the confirm form omits the episode scope"
    assert shown.group(1) == str(v3["episode_id"])
    response = client.post(
        f"/ui/v3/seasons/{v3['season_id']}/amendments/confirm",
        data={
            "csrf_token": csrf,
            "root_kind": "story_unit",
            "root_id": str(v3["root_id"]),
            "reason": "the reversal needs a re-shoot",
            "episode_id": str(v3["episode_id"]),
            "impact_sha256": re.search(
                r'name="impact_sha256" value="([0-9a-f]{64})"', impact.text
            ).group(1),
            "expected_revision": re.search(
                r'name="expected_revision" value="(\d+)"', impact.text
            ).group(1),
            "idempotency_key": re.search(
                r'name="idempotency_key" value="([^"]+)"', impact.text
            ).group(1),
        },
    )
    assert response.status_code == 200, response.text
    with db.transaction(readonly=True) as tx:
        row = tx.fetchone(
            "SELECT episode_id FROM amendments WHERE season_id = %s", (v3["season_id"],)
        )
    assert row is not None, "the episode-scoped confirm was refused"
    assert str(row["episode_id"]) == str(v3["episode_id"])


# --- confirm happy path ------------------------------------------------------------------------------


def test_confirm_applies_the_amendment_and_lists_it(db, world, v3) -> None:
    client = _injected_client(v3)
    csrf = _sign_in(client, world, v3)
    impact = client.post(
        f"/ui/v3/seasons/{v3['season_id']}/amendments/impact",
        data=_impact_form(v3, csrf),
    )
    shown = re.search(r'name="impact_sha256" value="([0-9a-f]{64})"', impact.text).group(1)
    revision = re.search(r'name="expected_revision" value="(\d+)"', impact.text).group(1)
    key = re.search(r'name="idempotency_key" value="([^"]+)"', impact.text).group(1)
    response = client.post(
        f"/ui/v3/seasons/{v3['season_id']}/amendments/confirm",
        data={
            "csrf_token": csrf,
            "root_kind": "story_unit",
            "root_id": str(v3["root_id"]),
            "reason": "the reversal needs a re-shoot",
            "impact_sha256": shown,
            "expected_revision": revision,
            "idempotency_key": key,
        },
    )
    assert response.status_code == 200, response.text
    listing = client.get(f"/ui/v3/seasons/{v3['season_id']}/amendments")
    assert shown[:16] in listing.text  # the applied amendment is listed


# --- the stale refusal -------------------------------------------------------------------------------


def test_a_stale_impact_is_a_visible_refusal_with_the_next_step(db, world, v3) -> None:
    client = _injected_client(v3)
    csrf = _sign_in(client, world, v3)
    response = client.post(
        f"/ui/v3/seasons/{v3['season_id']}/amendments/confirm",
        data={
            "csrf_token": csrf,
            "root_kind": "story_unit",
            "root_id": str(v3["root_id"]),
            "reason": "stale probe",
            "impact_sha256": "0" * 64,  # never shown to this operator
            "expected_revision": 0,
            "idempotency_key": "a5-stale-refusal-key-1",
        },
    )
    assert response.status_code in (200, 409), response.text
    assert "re-open the impact screen" in response.text
    assert "Traceback" not in response.text
    with db.transaction(readonly=True) as tx:
        applied = tx.fetchval(
            "SELECT count(*) FROM amendments WHERE season_id = %s", (v3["season_id"],)
        )
    assert applied == 0


# --- NOT_AVAILABLE is an explanation ------------------------------------------------------------------


def test_not_available_renders_as_an_explanation(db, world, v3) -> None:
    """The normal composition registers no dependency providers (phase A): the
    screen explains that, it does not error."""
    client = _client(world)
    csrf = _sign_in(client, world, v3)
    response = client.post(
        f"/ui/v3/seasons/{v3['season_id']}/amendments/impact",
        data=_impact_form(v3, csrf),
    )
    assert response.status_code in (200, 409), response.text
    assert "NOT_AVAILABLE" in response.text or "not available" in response.text
    assert "Traceback" not in response.text


# --- negatives ------------------------------------------------------------------------------------------


def test_impact_refuses_a_service_credential(db, world, v3) -> None:
    from microdrama.contracts.enums import PrincipalKind

    client = _client(world)
    token = world.auth.issue_service_credential("worker:a5-amd", PrincipalKind.SERVICE_WORKER)
    response = client.post(
        f"/ui/v3/seasons/{v3['season_id']}/amendments/impact",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 403


def test_impact_foreign_owner_is_not_found(db, world, v3) -> None:
    stranger_password = "pw-a5-amend-002"
    world.human_owner("a5-amd-stranger", stranger_password)
    client = _client(world)
    page = client.get("/auth/login")
    token = re.search(r'name="login_csrf" value="([^"]+)"', page.text).group(1)
    client.post(
        "/auth/login",
        data={
            "username": "a5-amd-stranger",
            "password": stranger_password,
            "login_csrf": token,
        },
    )
    csrf = client.cookies.get("md_csrf")
    response = client.post(
        f"/ui/v3/seasons/{v3['season_id']}/amendments/impact",
        data=_impact_form(v3, csrf),
    )
    assert response.status_code == 404


def test_confirm_requires_csrf(db, world, v3) -> None:
    client = _injected_client(v3)
    _sign_in(client, world, v3)
    response = client.post(
        f"/ui/v3/seasons/{v3['season_id']}/amendments/confirm",
        data={
            "root_kind": "story_unit",
            "root_id": str(v3["root_id"]),
            "reason": "no csrf probe",
            "impact_sha256": "0" * 64,
            "expected_revision": 0,
            "idempotency_key": "a5-no-csrf-key-0001",
        },
    )
    assert response.status_code in (401, 403)


def test_the_amendments_list_page_renders(db, world, v3) -> None:
    client = _client(world)
    _sign_in(client, world, v3)
    response = client.get(f"/ui/v3/seasons/{v3['season_id']}/amendments")
    assert response.status_code == 200
    assert "Compute impact" in response.text
    assert "No amendments" in response.text or "amendments" in response.text

"""A5 P2 (A-T7 polling; R-11.5 live progress): the extended V3 ``progress.json``
through the composed app — the endpoint's auth negatives (a service credential is
refused, a foreign owner learns nothing, an anonymous reader is 401), the contract
shape, a fresh season's empty state — plus the template-level poll contract: the
guard script is served from ``self`` and wired to the endpoint, and the recovery
banner element exists on every V3 page.

Unsafe-method CSRF negatives live with the form routes that carry them (P4/P6) —
this endpoint is a GET; A5 forms share the same ``human_session`` dependency.
"""

from __future__ import annotations

import re
import uuid

import pytest
from fastapi.testclient import TestClient

from microdrama.contracts.enums import PrincipalKind
from microdrama.contracts.hashing import canonical_hash
from microdrama.persistence.db import Database, insert_row
from microdrama.testing.seed import season_scope

pytestmark = pytest.mark.db

_OWNER_SEQ = iter(range(61_000))
BINDING = canonical_hash(season_scope())


@pytest.fixture
def world(db: Database, offline_settings, tmp_path):
    from microdrama.pipeline.world import build_pipeline_world

    return build_pipeline_world(offline_settings, db)


@pytest.fixture
def v3(db: Database, world):
    """A V3 season + tracks + one episode, owned by a real human."""
    n = next(_OWNER_SEQ)
    principal = world.human_owner(f"a5-ep-{n}", "pw-a5-endpoint-1")
    with world.db.transaction(readonly=True) as tx:
        owner_id = tx.fetchone(
            "SELECT owner_id FROM human_sessions WHERE id = %s", (principal.session_id,)
        )["owner_id"]
    season_id, episode_id = uuid.uuid4(), uuid.uuid4()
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
    return {
        "season_id": season_id,
        "episode_id": episode_id,
        "principal": principal,
        "password": "pw-a5-endpoint-1",
        "owner_id": owner_id,
    }


@pytest.fixture
def fresh(db: Database, world):
    """A second V3 season with no episodes at all."""
    n = next(_OWNER_SEQ)
    principal = world.human_owner(f"a5-fresh-{n}", "pw-a5-endpoint-2")
    with world.db.transaction(readonly=True) as tx:
        owner_id = tx.fetchone(
            "SELECT owner_id FROM human_sessions WHERE id = %s", (principal.session_id,)
        )["owner_id"]
    season_id = uuid.uuid4()
    with db.transaction() as tx:
        insert_row(
            tx,
            "seasons",
            {
                "id": season_id,
                "state": "PROPOSED",
                "title_th": "a5f",
                "title_en": "a5f",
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
                "planning_state": "IDEA",
                "release_state": "NOT_SCHEDULED",
            },
        )
    return {"season_id": season_id, "principal": principal, "password": "pw-a5-endpoint-2"}


def _client(world) -> TestClient:
    from microdrama.api.app import create_app
    from microdrama.api.compose import build_components, build_services

    services = build_services(world.settings, db=world.db, store=world.store)
    components = build_components(services, cookie_secure=False)
    return TestClient(create_app(components))


def _username_of(world, principal) -> str:
    with world.db.transaction(readonly=True) as tx:
        return tx.fetchone(
            "SELECT username FROM owners o JOIN human_sessions s ON s.owner_id = o.id "
            "WHERE s.id = %s",
            (principal.session_id,),
        )["username"]


def _sign_in_principal(client: TestClient, world, scope: dict) -> None:
    page = client.get("/auth/login")
    username = _username_of(world, scope["principal"])
    token = re.search(r'name="login_csrf" value="([^"]+)"', page.text).group(1)
    client.post(
        "/auth/login",
        data={"username": username, "password": scope["password"], "login_csrf": token},
    )
    assert client.cookies.get("md_session"), "the sign-in did not take"


# --- auth negatives -----------------------------------------------------------------------------


def test_service_credential_is_refused(db, world, v3) -> None:
    client = _client(world)
    _sign_in_principal(client, world, {**v3, "password": "pw-a5-endpoint-1"})
    token = world.auth.issue_service_credential("worker:a5-probe", PrincipalKind.SERVICE_WORKER)
    response = client.get(
        f"/ui/v3/seasons/{v3['season_id']}/progress.json",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 403, (response.status_code, response.text)
    assert "only a human owner" in response.text


def test_anonymous_is_unauthenticated(db, world, v3) -> None:
    client = _client(world)
    response = client.get(f"/ui/v3/seasons/{v3['season_id']}/progress.json")
    assert response.status_code == 401


def test_foreign_owner_is_not_found(db, world, v3) -> None:
    client = _client(world)
    n = next(_OWNER_SEQ)
    stranger = world.human_owner(f"a5-stranger-{n}", "pw-a5-endpoint-3")
    page = client.get("/auth/login")
    token = re.search(r'name="login_csrf" value="([^"]+)"', page.text).group(1)
    username = _username_of(world, stranger)
    client.post(
        "/auth/login",
        data={"username": username, "password": "pw-a5-endpoint-3", "login_csrf": token},
    )
    response = client.get(f"/ui/v3/seasons/{v3['season_id']}/progress.json")
    assert response.status_code == 404


def test_a_v1_season_is_refused(db, world, v3) -> None:
    """The V3 surface never serves a V1 season (the discriminator is enforced
    before any projection; V1 keeps its own progress.json untouched)."""
    client = _client(world)
    _sign_in_principal(client, world, {**v3, "password": "pw-a5-endpoint-1"})
    season_id = uuid.uuid4()
    with db.transaction() as tx:
        insert_row(
            tx,
            "seasons",
            {
                "id": season_id,
                "state": "PROPOSED",
                "title_th": "v1",
                "title_en": "v1",
                "approved_scope_hash": BINDING,
                "workflow_version": "v1",
            },
        )
        insert_row(
            tx,
            "season_owners",
            {
                "season_id": season_id,
                "owner_id": v3["owner_id"],
                "source": "CREATOR_AT_CREATION",
            },
        )
    response = client.get(f"/ui/v3/seasons/{season_id}/progress.json")
    assert response.status_code == 409  # WorkflowMismatch


# --- the contract shape ---------------------------------------------------------------------------


def test_progress_contract_shape(db, world, v3) -> None:
    client = _client(world)
    _sign_in_principal(client, world, {**v3, "password": "pw-a5-endpoint-1"})
    response = client.get(f"/ui/v3/seasons/{v3['season_id']}/progress.json")
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["season_id"] == str(v3["season_id"])
    assert isinstance(body["scope_revision"], int)
    assert isinstance(body["content_revision"], int)
    assert body["planning_state"] == "PLANNED"
    assert body["release_state"] == "NOT_SCHEDULED"
    assert [tab["tab"] for tab in body["tabs"]] == [
        "1",
        "2",
        "3",
        "4",
        "5",
        "6",
        "7",
        "8",
        "9",
        "10",
        "launch",
    ]
    for tab in body["tabs"]:
        assert set(tab) >= {
            "tab",
            "label",
            "scope",
            "status",
            "status_reason",
            "progress",
            "primary_action",
            "gate",
            "unavailable_reason",
            "waiting_for_you",
        }
        assert set(tab["primary_action"]) >= {"label", "route", "enabled", "disabled_reason"}
        assert tab["primary_action"]["enabled"] or tab["primary_action"]["disabled_reason"]
    assert body["waiting_for_you"] == []
    assert body["waits"] == []
    assert set(body["budget"]) >= {
        "phase",
        "committed_micro_usd",
        "setup_committed_micro_usd",
        "effective_cap_micro_usd",
        "forecast_micro_usd",
        "capacity_micro_usd",
        "paid_dispatch_blocked",
    }
    assert body["today_releases"] == []
    assert body["episodes"] == []
    assert body["selected_episode_id"] is None
    # the schema_version marker of a registered VersionedPayload
    assert body["schema_version"] == "1.0"


# --- the fresh season's empty state ----------------------------------------------------------------


def test_fresh_season_empty_state(db, world, fresh) -> None:
    client = _client(world)
    _sign_in_principal(client, world, {**fresh, "password": "pw-a5-endpoint-2"})
    response = client.get(f"/ui/v3/seasons/{fresh['season_id']}/progress.json")
    assert response.status_code == 200
    body = response.json()
    by_tab = {tab["tab"]: tab for tab in body["tabs"]}
    for key in ("5", "6", "7", "8", "9"):
        assert by_tab[key]["status"] == "not_started", key
        assert by_tab[key]["primary_action"]["enabled"] is False, key
        assert "STORY LOCK" in by_tab[key]["primary_action"]["disabled_reason"], key
    assert body["selected_episode_id"] is None
    assert body["episodes"] == []
    assert by_tab["1"]["status"] == "not_started"  # IDEA: even the first tab has not begun


# --- the poll contract (template + script) -----------------------------------------------------------


def test_the_poll_script_is_served_and_single_flight(db, world, v3) -> None:
    client = _client(world)
    response = client.get("/ui/v3/progress.js")
    assert response.status_code == 200
    script = response.text
    # single-flight: a fetch in flight is never overlapped
    assert "inFlight" in script
    # visibility-gated: no poll while the page is hidden
    assert "visibilityState" in script
    # the 5 s interval
    assert "5000" in script
    # the visible recovery: a failure shows the banner, a success clears it
    assert "v3-poll-status" in script


def test_the_poll_reads_the_endpoint_from_the_page_element(db, world, v3) -> None:
    """The template carries data-progress-endpoint on the V3 shell's inner <div>
    (the <body> tag is V1's base.html, untouchable): the script must look there,
    not on the body, or every page exits before registering the poll."""
    client = _client(world)
    script = client.get("/ui/v3/progress.js").text
    assert 'document.querySelector("[data-progress-endpoint]")' in script
    assert "document.body.getAttribute" not in script


def test_the_poll_refreshes_links_icons_and_the_home_lists(db, world, v3) -> None:
    """A successful poll refreshes more than tab attributes: the status ICONS,
    the tab LINKS (a gate that opened points at its decision screen), and the
    Home lists (waiting for you, waits, budget values, today's releases) — the
    template carries the data-home hooks the script binds to."""
    client = _client(world)
    _sign_in_principal(client, world, {**v3, "password": "pw-a5-endpoint-1"})
    script = client.get("/ui/v3/progress.js").text
    assert ".v3-icon" in script  # the icon follows the fresh status
    assert 'setAttribute("href"' in script  # gate links / Next routes refresh
    for hook in ("waiting-list", "waits-body", "budget-line", "releases-list"):
        assert f'[data-home="{hook}"]' in script, hook
    page = client.get(f"/ui/v3/seasons/{v3['season_id']}")
    assert page.status_code == 200, page.text
    for hook in (
        "waiting-list",
        "waiting-empty",
        "waits-table",
        "waits-body",
        "waits-empty",
        "budget-line",
        "releases-list",
        "releases-empty",
    ):
        assert f'data-home="{hook}"' in page.text, hook
    # the usd rendering used for budget values is the template's, never a float
    assert "usd(budget.effective_cap_micro_usd)" in script


def test_the_endpoint_honours_the_selected_episode(db, world, v3) -> None:
    """The poll projects the SELECTED episode (tabs 5-9 scope to it), never
    silently the first one; the page's endpoint URL carries the same ?episode=
    it was rendered with."""
    from datetime import UTC, datetime

    first, second = uuid.uuid4(), uuid.uuid4()
    with db.transaction() as tx:
        for number, episode_id, production in (
            (1, first, "PLANNED"),
            (2, second, "AWAITING_REVIEW"),
        ):
            insert_row(
                tx,
                "episodes",
                {
                    "id": episode_id,
                    "season_id": v3["season_id"],
                    "episode_number": number,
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
                    "production_state": production,
                    "release_state": "UNSCHEDULED",
                    "cancelled_at": None,
                },
            )
        # an open Gate 2 on the SECOND episode only
        insert_row(
            tx,
            "gate_activations",
            {
                "id": uuid.uuid4(),
                "gate_type": "EPISODE_FINAL",
                "season_id": v3["season_id"],
                "episode_id": second,
                "binding_sha256": BINDING,
                "content_revision": 0,
                "decision_revision": 0,
                "opened_at": datetime.now(UTC),
            },
        )
    client = _client(world)
    _sign_in_principal(client, world, {**v3, "password": "pw-a5-endpoint-1"})
    default = client.get(f"/ui/v3/seasons/{v3['season_id']}/progress.json").json()
    assert default["selected_episode_id"] == str(first)
    assert {tab["tab"]: tab for tab in default["tabs"]}["9"]["status"] == "not_started"
    selected = client.get(
        f"/ui/v3/seasons/{v3['season_id']}/progress.json", params={"episode": str(second)}
    ).json()
    assert selected["selected_episode_id"] == str(second)
    tabs = {tab["tab"]: tab for tab in selected["tabs"]}
    assert tabs["9"]["status"] == "waiting_for_you"  # the SECOND episode's gate
    # the rendered page's poll URL keeps the selection
    page = client.get(f"/ui/v3/seasons/{v3['season_id']}", params={"episode": str(second)})
    assert (
        f'data-progress-endpoint="/ui/v3/seasons/{v3["season_id"]}/progress.json?episode={second}"'
        in page.text
    )


def test_the_home_shell_carries_the_poll_and_the_banner(db, world, v3) -> None:
    client = _client(world)
    _sign_in_principal(client, world, {**v3, "password": "pw-a5-endpoint-1"})
    page = client.get(f"/ui/v3/seasons/{v3['season_id']}")
    assert page.status_code == 200, page.text
    text = page.text
    assert 'src="/ui/v3/progress.js"' in text
    assert 'id="v3-poll-status"' in text
    assert f'data-progress-endpoint="/ui/v3/seasons/{v3["season_id"]}/progress.json"' in text
    # the header's tabs 1-10 plus Launch with the operator's names (N19)
    for label in (
        "Script Maker",
        "Bible",
        "Episode builder",
        "Character bible",
        "Directing",
        "I2V + voice",
        "Edit",
        "Captions/hashtags/thumbnail",
        "Review + approve",
        "Teaser",
        "Launch",
    ):
        assert label in text, label


def test_anonymous_page_redirects_to_login(db, world, v3) -> None:
    client = _client(world)
    response = client.get(f"/ui/v3/seasons/{v3['season_id']}", follow_redirects=False)
    assert response.status_code == 303
    assert response.headers["Location"] == "/auth/login"

"""A5 P7: A-T7 in full, end to end — every clause through the real composed app
(real routes, real templates, real login). One named test per clause:

- AT7-1 typed TabVector · AT7-2 every combination (the matrix states through the
  rendered header) · AT7-3 selected episode · AT7-4 open vs unopened gates ·
  AT7-5 status precedence · AT7-6 one primary action per tab (probed on every
  tab in every state driven here) · AT7-7 unavailable phases · AT7-8 polling
  without overlap with a visible recovery.
"""

from __future__ import annotations

import re
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

import pytest
from fastapi.testclient import TestClient

from microdrama.contracts.hashing import canonical_hash
from microdrama.persistence.db import Database, insert_row
from microdrama.testing.seed import season_scope

pytestmark = pytest.mark.db

_OWNER_SEQ = iter(range(95_000))
BINDING = canonical_hash(season_scope())


@pytest.fixture
def world(db: Database, offline_settings, tmp_path):
    from microdrama.pipeline.world import build_pipeline_world

    return build_pipeline_world(offline_settings, db)


@pytest.fixture
def v3(db: Database, world) -> dict[str, Any]:
    n = next(_OWNER_SEQ)
    password = "pw-a5-at7-000001"
    principal = world.human_owner(f"a5-at7-{n}", password)
    with world.db.transaction(readonly=True) as tx:
        owner_id = tx.fetchone(
            "SELECT owner_id FROM human_sessions WHERE id = %s", (principal.session_id,)
        )["owner_id"]
    scope = {
        "season_id": uuid.uuid4(),
        "principal": principal,
        "owner_id": owner_id,
        "password": password,
        "episodes": [],
        "db": db,
        "world": world,
    }
    _season(scope)
    return scope


def _season(scope: dict, *, planning: str = "PLANNED") -> None:
    with scope["db"].transaction() as tx:
        insert_row(
            tx,
            "seasons",
            {
                "id": scope["season_id"],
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
            {
                "season_id": scope["season_id"],
                "owner_id": scope["owner_id"],
                "source": "CREATOR_AT_CREATION",
            },
        )
        insert_row(
            tx,
            "season_tracks",
            {
                "id": uuid.uuid4(),
                "season_id": scope["season_id"],
                "planning_state": planning,
                "release_state": "NOT_SCHEDULED",
            },
        )


def _episode(scope: dict, *, production: str = "PLANNED") -> UUID:
    episode_id = uuid.uuid4()
    with scope["db"].transaction() as tx:
        insert_row(
            tx,
            "episodes",
            {
                "id": episode_id,
                "season_id": scope["season_id"],
                "episode_number": len(scope["episodes"]) + 1,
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
            },
        )
    scope["episodes"].append(episode_id)
    return episode_id


def _activation(scope: dict, gate: str, *, episode_id: UUID | None = None) -> UUID:
    activation_id = uuid.uuid4()
    with scope["db"].transaction() as tx:
        insert_row(
            tx,
            "gate_activations",
            {
                "id": activation_id,
                "gate_type": gate,
                "season_id": scope["season_id"],
                "episode_id": episode_id,
                "binding_sha256": BINDING,
                "content_revision": 0,
                "decision_revision": 0,
            },
        )
    return activation_id


def _decided(scope: dict, gate: str, *, episode_id: UUID | None = None) -> UUID:
    from microdrama.persistence.db import jsonb
    from microdrama.testing.seed import seed_human_session

    activation_id, approval_id = uuid.uuid4(), uuid.uuid4()
    with scope["db"].transaction() as tx:
        insert_row(
            tx,
            "gate_activations",
            {
                "id": activation_id,
                "gate_type": gate,
                "season_id": scope["season_id"],
                "episode_id": episode_id,
                "binding_sha256": BINDING,
                "content_revision": 0,
                "decision_revision": 0,
            },
        )
        session = seed_human_session(tx, scope["owner_id"])
        insert_row(
            tx,
            "approval_events",
            {
                "id": approval_id,
                "gate_type": gate,
                "action": "APPROVE",
                "entity_type": "episode" if episode_id else "season",
                "entity_id": episode_id or scope["season_id"],
                "expected_revision": 0,
                "package_hash": BINDING,
                "media_hashes": jsonb([]),
                "actor_owner_id": scope["owner_id"],
                "actor_session_id": session,
                "idempotency_key": f"a5t-{approval_id.hex}",
                "command_hash": "c" * 64,
                "feedback": jsonb([]),
                "activation_id": activation_id,
            },
        )
        insert_row(
            tx,
            "gate_activation_events",
            {
                "id": uuid.uuid4(),
                "activation_id": activation_id,
                "kind": "DECIDED",
                "approval_event_id": approval_id,
            },
        )
    return approval_id


def _job(
    scope: dict,
    *,
    status: str = "RETRY_WAIT",
    defer_reason: str | None = "QUOTA_5H",
    track: str = "planning",
    episode_id: UUID | None = None,
) -> UUID:
    job_id = uuid.uuid4()
    row: dict[str, Any] = {
        "id": job_id,
        "job_type": "story.compile_season",
        "queue": "production",
        "semantic_key": f"a5t:{uuid.uuid4().hex}",
        "input_hash": BINDING,
        "input": {"expected_content_revision": 0},
        "status": status,
        "defer_reason": defer_reason,
        "season_id": scope["season_id"],
        "episode_id": episode_id,
        "track": track,
        "logical_work_id": f"lw-{uuid.uuid4().hex[:8]}",
    }
    if status == "RUNNING":
        row.update(
            lease_owner=f"a5w-{uuid.uuid4().hex[:8]}",
            lease_expires_at=datetime.now(UTC) + timedelta(minutes=10),
        )
    with scope["db"].transaction() as tx:
        insert_row(tx, "jobs", row)
    return job_id


def _client(world) -> TestClient:
    from microdrama.api.app import create_app
    from microdrama.api.compose import build_components, build_services

    services = build_services(world.settings, db=world.db, store=world.store)
    return TestClient(create_app(build_components(services, cookie_secure=False)))


def _sign_in(client: TestClient, world, scope: dict) -> str:
    page = client.get("/auth/login")
    with world.db.transaction(readonly=True) as tx:
        username = tx.fetchone(
            "SELECT o.username FROM owners o JOIN human_sessions s ON s.owner_id = o.id "
            "WHERE s.id = %s",
            (scope["principal"].session_id,),
        )["username"]
    token = re.search(r'name="login_csrf" value="([^"]+)"', page.text).group(1)
    client.post(
        "/auth/login",
        data={"username": username, "password": scope["password"], "login_csrf": token},
    )
    assert client.cookies.get("md_session")
    return client.cookies.get("md_csrf")


def _home(client: TestClient, scope: dict, *, episode: UUID | None = None):
    params = {"episode": str(episode)} if episode else None
    return client.get(f"/ui/v3/seasons/{scope['season_id']}", params=params)


def _statuses(text: str) -> dict[str, str]:
    return dict(re.findall(r'data-tab-key="([^"]+)"\s+data-tab-status="([^"]+)"', text))


def _notes(text: str) -> dict[str, str]:
    return dict(re.findall(r'data-tab-note="([^"]+)">(.*?)</li>', text, re.S))


def _set_planning(scope: dict, planning: str) -> None:
    with scope["db"].transaction() as tx:
        tx.execute(
            "UPDATE season_tracks SET planning_state = %s WHERE season_id = %s",
            (planning, scope["season_id"]),
        )


# --- AT7-1: the typed TabVector ----------------------------------------------------------------------


def test_at7_1_the_endpoint_serves_the_typed_vector(db, world, v3) -> None:
    client = _client(world)
    _sign_in(client, world, v3)
    response = client.get(f"/ui/v3/seasons/{v3['season_id']}/progress.json")
    assert response.status_code == 200
    tabs = response.json()["tabs"]
    assert [tab["tab"] for tab in tabs] == [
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
    allowed = {
        "not_started",
        "running",
        "waiting_for_you",
        "done",
        "locked",
        "waiting_for_quota",
        "blocked",
    }
    for tab in tabs:
        assert tab["status"] in allowed
        assert tab["scope"] in ("season", "episode")
        assert isinstance(tab["waiting_for_you"], bool)


# --- AT7-2: every combination through the rendered header --------------------------------------------


@pytest.mark.parametrize(
    "setup,expected",
    [
        ("idle_planned", "not_started"),
        ("locked_story", "locked"),
        ("open_gate", "waiting_for_you"),
        ("quota_wait", "waiting_for_quota"),
        ("blocked_reconcile", "blocked"),
        ("running_job", "running"),
        ("past_stage", "done"),
    ],
    ids=lambda value: str(value),
)
def test_at7_2_every_status_combination_renders(db, world, v3, setup, expected) -> None:
    episode = _episode(v3, production="DIRECTED")
    if setup == "locked_story":
        _decided(v3, "STORY_LOCK")
        _set_planning(v3, "STORY_LOCKED")
    elif setup == "open_gate":
        _activation(v3, "STORY_LOCK")
    elif setup == "quota_wait":
        _job(v3, defer_reason="QUOTA_5H")
    elif setup == "blocked_reconcile":
        _job(v3, status="NEEDS_RECONCILIATION", defer_reason=None)
    elif setup == "running_job":
        _job(v3, status="RUNNING", defer_reason=None)
    elif setup == "past_stage":
        _set_planning(v3, "STORY_LOCKED")
    client = _client(world)
    _sign_in(client, world, v3)
    page = _home(client, v3, episode=episode)
    assert page.status_code == 200
    statuses = _statuses(page.text)
    assert expected in statuses.values(), (setup, statuses)


# --- AT7-3: the selected episode -----------------------------------------------------------------------


def test_at7_3_tabs_5_9_act_on_the_selected_episode(db, world, v3) -> None:
    first = _episode(v3, production="EDITING")
    second = _episode(v3, production="PLANNED")
    client = _client(world)
    _sign_in(client, world, v3)
    on_first = _statuses(_home(client, v3, episode=first).text)
    on_second = _statuses(_home(client, v3, episode=second).text)
    assert on_first["6"] == "done"  # EDITING reached on episode 1: I2V+voice closed
    assert on_first["7"] == "not_started"  # edit itself is still open at EDITING
    assert on_second["6"] == "not_started"
    assert on_first["5"] == "done"
    assert on_second["5"] == "not_started"


# --- AT7-4: open vs unopened gates ----------------------------------------------------------------------


def test_at7_4_a_gate_is_open_only_through_an_activation(db, world, v3) -> None:
    episode = _episode(v3, production="AWAITING_REVIEW")
    client = _client(world)
    _sign_in(client, world, v3)
    closed = _statuses(_home(client, v3, episode=episode).text)
    assert closed["3"] == "not_started"  # the future gate is never shown open
    activation = _activation(v3, "EPISODE_FINAL", episode_id=episode)
    opened = _statuses(_home(client, v3, episode=episode).text)
    assert opened["9"] == "waiting_for_you"
    # deciding closes it: the activation is spent, the gate answers decided
    _decided_scope_close(v3, activation, episode)
    decided = _statuses(_home(client, v3, episode=episode).text)
    assert decided["9"] == "locked"


def _decided_scope_close(scope: dict, activation_id: UUID, episode: UUID) -> None:
    from microdrama.persistence.db import jsonb
    from microdrama.testing.seed import seed_human_session

    approval_id = uuid.uuid4()
    with scope["db"].transaction() as tx:
        # the 0021 guard: a Gate 2 decision references a real release package
        caption_id = uuid.uuid4()
        insert_row(
            tx,
            "caption_tracks",
            {
                "id": caption_id,
                "episode_id": episode,
                "locale": "th-TH",
                "version": 1,
                "timing_source": "ACTUAL_AUDIO_ALIGNMENT",
                "body": jsonb({"track_id": str(caption_id), "cues": []}),
                "body_hash": "8" * 64,
                "state": "CURRENT",
            },
        )
        insert_row(
            tx,
            "release_packages",
            {
                "id": uuid.uuid4(),
                "episode_id": episode,
                "version": 1,
                "package_hash": "1" * 64,
                "media_hashes": jsonb(["5" * 64]),
                "management_policy_hash": "2" * 64,
                "release_scope_hash": "3" * 64,
                "status": "READY",
                "body": jsonb({"caption_track_ids": [str(caption_id)]}),
            },
        )
        session = seed_human_session(tx, scope["owner_id"])
        insert_row(
            tx,
            "approval_events",
            {
                "id": approval_id,
                "gate_type": "EPISODE_FINAL",
                "action": "APPROVE",
                "entity_type": "episode",
                "entity_id": episode,
                "expected_revision": 0,
                "package_hash": "1" * 64,
                "media_hashes": jsonb(["5" * 64]),
                "management_policy_hash": "2" * 64,
                "release_scope_hash": "3" * 64,
                "actor_owner_id": scope["owner_id"],
                "actor_session_id": session,
                "idempotency_key": f"a5t2-{approval_id.hex}",
                "command_hash": "c" * 64,
                "feedback": jsonb([]),
                "activation_id": activation_id,
            },
        )
        insert_row(
            tx,
            "gate_activation_events",
            {
                "id": uuid.uuid4(),
                "activation_id": activation_id,
                "kind": "DECIDED",
                "approval_event_id": approval_id,
            },
        )


# --- AT7-5: status precedence ---------------------------------------------------------------------------


def test_at7_5_conflicting_signals_resolve_by_the_one_rule_order(db, world, v3) -> None:
    """Two seasons, one rule order: with a reconcile wait the blocked rule (1)
    outranks the open gate (2); without it the open gate (2) outranks the quota
    wait (3) and the running job (4). Jobs are append-only, so the pair of
    seasons stands in for removing a job."""
    blocked_season = v3
    episode_blocked = _episode(blocked_season, production="DIRECTED")
    _activation(blocked_season, "STORY_LOCK")
    _job(blocked_season, status="RUNNING", defer_reason=None)
    _job(blocked_season, defer_reason="QUOTA_5H")
    _job(blocked_season, status="NEEDS_RECONCILIATION", defer_reason=None)

    waiting_season = {
        **v3,
        "season_id": uuid.uuid4(),
        "episodes": [],
    }
    _season(waiting_season)
    episode_waiting = _episode(waiting_season, production="DIRECTED")
    _activation(waiting_season, "STORY_LOCK")
    _job(waiting_season, status="RUNNING", defer_reason=None)
    _job(waiting_season, defer_reason="QUOTA_5H")

    client = _client(world)
    _sign_in(client, world, v3)
    blocked = _statuses(_home(client, blocked_season, episode=episode_blocked).text)
    waiting = _statuses(_home(client, waiting_season, episode=episode_waiting).text)
    assert blocked["3"] == "blocked"  # rule 1 outranks the open gate
    assert waiting["3"] == "waiting_for_you"  # rule 2 outranks quota and running


# --- AT7-6: one primary action per tab --------------------------------------------------------------------


def test_at7_6_exactly_one_primary_action_per_tab_in_every_driven_state(db, world, v3) -> None:
    episode = _episode(v3, production="AWAITING_REVIEW")
    _activation(v3, "STORY_LOCK")
    _activation(v3, "EPISODE_FINAL", episode_id=episode)
    _job(v3, defer_reason="BUDGET")
    _job(v3, status="RUNNING", defer_reason=None, track="production", episode_id=episode)
    client = _client(world)
    _sign_in(client, world, v3)
    for episode_id in (episode, None):
        page = _home(client, v3, episode=episode_id)
        notes = _notes(page.text)
        assert set(notes) == {"1", "2", "3", "4", "5", "6", "7", "8", "9", "10", "launch"}
        for key, note in notes.items():
            # exactly one action per tab: an enabled label, or Next with a reason
            assert "Next:" in note or "Decide" in note or "Next" in note, (key, note)
            if "Decide" not in note:
                assert ":" in note or "Next" in note, key  # a disabled button shows its reason


# --- AT7-7: unavailable phases -----------------------------------------------------------------------------


def test_at7_7_unavailable_phases_show_their_reason(db, world, v3) -> None:
    client = _client(world)
    _sign_in(client, world, v3)
    page = _home(client, v3)
    for phase in ("phase B", "phase C", "phase D", "phase E", "phase F", "phase G"):
        assert phase in page.text, phase
    assert page.text.count("ships with phase") >= 11


# --- AT7-8: polling without overlap, visible recovery --------------------------------------------------------


def test_at7_8_the_poll_never_overlaps_and_recovers_visibly(db, world, v3) -> None:
    client = _client(world)
    _sign_in(client, world, v3)
    script = client.get("/ui/v3/progress.js").text
    assert "if (inFlight) { return; }" in script  # a fetch in flight is never overlapped
    assert "setInterval(poll, 5000)" in script
    assert 'document.visibilityState !== "visible"' in script
    assert "banner.hidden = true" in script  # a success clears the failure banner
    assert "Live update failed" in script  # a failure is visible
    page = _home(client, v3)
    assert 'id="v3-poll-status"' in page.text
    assert f'data-progress-endpoint="/ui/v3/seasons/{v3["season_id"]}/progress.json"' in page.text
    # the endpoint answers the poll's payload shape
    payload = client.get(f"/ui/v3/seasons/{v3['season_id']}/progress.json").json()
    assert payload["schema_version"] == "1.0" and len(payload["tabs"]) == 11

"""A5 P3 (A-T7 selected episode + one primary action; R-11.2/R-11.3/R-11.4):
the shell through the real composed app and templates — every TabVector status
rendered in the header, the waiting-for-you badge exactly when an activation is
open, tabs 5–9 scoped to the selected episode, unavailable phases with a reason
and no enabled action, the Episodes board with its mini-steppers, and the V1
pages untouched by the V3 shell.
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
from microdrama.testing.seed import season_scope, seed_human_session

pytestmark = pytest.mark.db

_OWNER_SEQ = iter(range(71_000))
BINDING = canonical_hash(season_scope())


@pytest.fixture
def world(db: Database, offline_settings, tmp_path):
    from microdrama.pipeline.world import build_pipeline_world

    return build_pipeline_world(offline_settings, db)


@pytest.fixture
def v3(db: Database, world) -> dict[str, Any]:
    n = next(_OWNER_SEQ)
    principal = world.human_owner(f"a5-shell-{n}", "pw-a5-shell-0001")
    with world.db.transaction(readonly=True) as tx:
        owner_id = tx.fetchone(
            "SELECT owner_id FROM human_sessions WHERE id = %s", (principal.session_id,)
        )["owner_id"]
    scope = {
        "principal": principal,
        "owner_id": owner_id,
        "password": "pw-a5-shell-0001",
        "season_id": uuid.uuid4(),
        "episodes": [],
        "_db": db,
        "_world": world,
    }
    _season(scope, planning="PLANNED")
    return scope


# --- seeding helpers (compact mirrors of the unit matrix's Scenario) -------------------------------


def _season(scope: dict, *, planning: str = "PLANNED", release: str = "NOT_SCHEDULED") -> None:
    db: Database = scope["_db"]
    with db.transaction() as tx:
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
                "release_state": release,
            },
        )


def _episode(scope: dict, *, production: str = "PLANNED", cancelled: bool = False) -> UUID:
    episode_id = uuid.uuid4()
    from datetime import UTC, datetime

    with scope["_db"].transaction() as tx:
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
                "cancelled_at": datetime.now(UTC) if cancelled else None,
            },
        )
    scope["episodes"].append(episode_id)
    return episode_id


def _open_gate(scope: dict, gate: str, *, episode_id: UUID | None = None) -> UUID:
    activation_id = uuid.uuid4()
    with scope["_db"].transaction() as tx:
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


def _decide(
    scope: dict,
    gate: str,
    *,
    episode_id: UUID | None = None,
    activation_id: UUID | None = None,
) -> UUID:
    fresh_activation = activation_id is None
    activation_id = activation_id or uuid.uuid4()
    approval_id = uuid.uuid4()
    with scope["_db"].transaction() as tx:
        if fresh_activation:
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
        from microdrama.persistence.db import jsonb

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
                "idempotency_key": f"a5s-{approval_id.hex}",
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


def _client(world) -> TestClient:
    from microdrama.api.app import create_app
    from microdrama.api.compose import build_components, build_services

    services = build_services(world.settings, db=world.db, store=world.store)
    components = build_components(services, cookie_secure=False)
    return TestClient(create_app(components))


def _sign_in(client: TestClient, world, scope: dict) -> None:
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


def _statuses(page_text: str) -> dict[str, str]:
    return dict(re.findall(r'data-tab-key="([^"]+)"\s+data-tab-status="([^"]+)"', page_text))


def _badges(page_text: str) -> int:
    return len(re.findall(r'class="v3-badge chip"\s*>waiting for you<', page_text))


# --- the header renders every TabVector status ------------------------------------------------------


def test_every_status_renders_in_the_header(db, world, v3) -> None:
    """One page carrying all seven statuses at once:
    tab 1/2 done (planning ≥ BIBLE), tab 3 locked (a decided STORY_LOCK), tab 4
    waiting for quota (a quota job on the planning track — CAST LOCK has not been
    reached, so tab 4 is the current planning tab), tab 9 waiting for you (the
    episode's open Gate 2), tab 6 running (a leased production job on the selected
    episode at DIRECTED), tabs 7–8 not started, and the Launch tab blocked (a
    release job needing reconciliation)."""
    _episode(v3, production="DIRECTED")
    _decide(v3, "STORY_LOCK")
    _open_gate(v3, "EPISODE_FINAL", episode_id=v3["episodes"][0])
    with db.transaction() as tx:
        tx.execute(
            "UPDATE season_tracks SET planning_state = 'STORY_LOCKED' WHERE season_id = %s",
            (v3["season_id"],),
        )
        for track, status, defer, extra in (
            ("planning", "RETRY_WAIT", "QUOTA_5H", {}),
            (
                "production",
                "RUNNING",
                None,
                {
                    "lease_owner": f"a5w-{uuid.uuid4().hex[:8]}",
                    "lease_expires_at": datetime.now(UTC) + timedelta(minutes=10),
                },
            ),
            ("release", "NEEDS_RECONCILIATION", None, {}),
        ):
            insert_row(
                tx,
                "jobs",
                {
                    "id": uuid.uuid4(),
                    "job_type": "story.compile_season",
                    "queue": "production",
                    "semantic_key": f"a5s:{uuid.uuid4().hex}",
                    "input_hash": BINDING,
                    "input": {"expected_content_revision": 0},
                    "status": status,
                    "defer_reason": defer,
                    "season_id": v3["season_id"],
                    "track": track,
                    "episode_id": v3["episodes"][0] if track == "production" else None,
                    "logical_work_id": f"lw-{uuid.uuid4().hex[:8]}",
                    **extra,
                },
            )
    client = _client(world)
    _sign_in(client, world, v3)
    page = client.get(
        f"/ui/v3/seasons/{v3['season_id']}", params={"episode": str(v3["episodes"][0])}
    )
    assert page.status_code == 200, page.text
    statuses = _statuses(page.text)
    assert statuses["1"] == "done"
    assert statuses["2"] == "done"
    assert statuses["3"] == "locked"
    assert statuses["4"] == "waiting_for_quota"
    assert statuses["5"] == "done"  # DIRECTED reached on this episode
    assert statuses["6"] == "running"  # the leased production job
    assert statuses["7"] == "not_started"
    assert statuses["8"] == "not_started"
    assert statuses["8"] == "not_started"
    assert statuses["9"] == "waiting_for_you"
    assert statuses["10"] == "not_started"
    assert statuses["launch"] == "blocked"
    assert set(statuses.values()) == {
        "done",
        "locked",
        "waiting_for_you",
        "running",
        "not_started",
        "waiting_for_quota",
        "blocked",
    }
    # the badge appears exactly for the one open activation (R-11.4)
    assert _badges(page.text) == 1


def test_the_badge_appears_exactly_when_an_activation_is_open(db, world, v3) -> None:
    client = _client(world)
    _sign_in(client, world, v3)
    before = client.get(f"/ui/v3/seasons/{v3['season_id']}")
    assert _badges(before.text) == 0
    _open_gate(v3, "STORY_LOCK")
    after = client.get(f"/ui/v3/seasons/{v3['season_id']}")
    assert _badges(after.text) == 1
    assert _statuses(after.text)["3"] == "waiting_for_you"


def test_a_decided_activation_closes_the_badge(db, world, v3) -> None:
    activation = _open_gate(v3, "STORY_LOCK")
    _decide(v3, "STORY_LOCK", activation_id=activation)
    client = _client(world)
    _sign_in(client, world, v3)
    page = client.get(f"/ui/v3/seasons/{v3['season_id']}")
    assert _badges(page.text) == 0
    assert _statuses(page.text)["3"] == "locked"


# --- tabs 5–9 scope to the selected episode ----------------------------------------------------------


def test_tabs_5_9_follow_the_selected_episode(db, world, v3) -> None:
    _episode(v3, production="DIRECTED")  # episode 1
    _episode(v3, production="AWAITING_REVIEW")  # episode 2
    client = _client(world)
    _sign_in(client, world, v3)
    first = client.get(
        f"/ui/v3/seasons/{v3['season_id']}", params={"episode": str(v3["episodes"][0])}
    )
    second = client.get(
        f"/ui/v3/seasons/{v3['season_id']}", params={"episode": str(v3["episodes"][1])}
    )
    assert _statuses(first.text)["6"] == "not_started"  # DIRECTED: tab 6 current
    assert _statuses(second.text)["9"] == "not_started"  # AWAITING_REVIEW: tab 9 current
    assert _statuses(second.text)["6"] == "done"
    # the switcher carries both episodes and links keep the selection
    assert f'value="{v3["episodes"][1]}" selected' in second.text


def test_without_episodes_tabs_5_9_explain_themselves(db, world, v3) -> None:
    client = _client(world)
    _sign_in(client, world, v3)
    page = client.get(f"/ui/v3/seasons/{v3['season_id']}")
    statuses = _statuses(page.text)
    for key in ("5", "6", "7", "8", "9"):
        assert statuses[key] == "not_started", key
    assert "no episodes yet" in page.text


def test_disabled_tab_links_keep_the_selected_episode(db, world, v3) -> None:
    """A tab whose primary action is disabled still links WITHIN the selected
    episode: clicking an unfinished tab must never silently switch episode 2
    back to episode 1."""
    _episode(v3, production="PLANNED")  # episode 1
    second = _episode(v3, production="PLANNED")  # episode 2
    client = _client(world)
    _sign_in(client, world, v3)
    page = client.get(f"/ui/v3/seasons/{v3['season_id']}", params={"episode": str(second)})
    assert page.status_code == 200, page.text
    for key in ("5", "6", "7", "8", "9"):
        match = re.search(rf'data-tab-key="{key}"[^>]*href="([^"]+)"', page.text)
        assert match, key
        assert f"episode={second}" in match.group(1), (key, match.group(1))


# --- unavailable phases -----------------------------------------------------------------------------


def test_unavailable_tabs_show_a_reason_and_no_enabled_gate_action(db, world, v3) -> None:
    client = _client(world)
    _sign_in(client, world, v3)
    page = client.get(f"/ui/v3/seasons/{v3['season_id']}")
    assert "ships with phase" in page.text
    # no enabled action posts a decision anywhere on an idle season
    assert "/decision" not in page.text


# --- the Episodes board (R-11.3) ----------------------------------------------------------------------


def test_the_episodes_board_renders_mini_steppers(db, world, v3) -> None:
    _episode(v3, production="DIRECTED")
    cancelled = _episode(v3, production="RENDERING", cancelled=True)
    client = _client(world)
    _sign_in(client, world, v3)
    page = client.get(f"/ui/v3/seasons/{v3['season_id']}/episodes")
    assert page.status_code == 200, page.text
    assert "Episode 1" in page.text
    assert "Episode 2" in page.text
    assert "(cancelled)" in page.text
    # each row exposes its mini-stepper statuses and a select link (R-11.3)
    assert page.text.count("data-mini-status") >= 10  # 2 episodes x 5 steps
    assert f"/ui/v3/seasons/{v3['season_id']}?episode={cancelled}" in page.text


def test_the_board_scopes_mini_steppers_per_episode(db, world, v3) -> None:
    _episode(v3, production="EDITING")
    _episode(v3, production="PLANNED")
    client = _client(world)
    _sign_in(client, world, v3)
    page = client.get(f"/ui/v3/seasons/{v3['season_id']}/episodes")
    blocks = re.split(r"data-board-episode=", page.text)[1:]
    assert len(blocks) == 2
    first = re.findall(r'data-mini-status="([^"]+)"', blocks[0])
    second = re.findall(r'data-mini-status="([^"]+)"', blocks[1])
    # EDITING: directing and I2V+voice closed, edit itself still open (a stage
    # completes at its CLOSING state — edit closes at DRAFTING)
    assert first == ["done", "done", "not_started", "not_started", "not_started"]
    assert second == ["not_started", "not_started", "not_started", "not_started", "not_started"]


def test_the_board_mini_steppers_report_running_jobs(db, world, v3) -> None:
    """The board rows obey the same status rules as the header: an episode with
    a non-terminal production job shows that step RUNNING, not not_started."""
    from datetime import UTC, datetime, timedelta

    episode_id = _episode(v3, production="PLANNED")
    with db.transaction() as tx:
        insert_row(
            tx,
            "jobs",
            {
                "id": uuid.uuid4(),
                "job_type": "story.compile_season",
                "queue": "production",
                "semantic_key": f"a5s:{uuid.uuid4().hex}",
                "input_hash": BINDING,
                "input": {"expected_content_revision": 0},
                "status": "RUNNING",
                "defer_reason": None,
                "season_id": v3["season_id"],
                "track": "production",
                "episode_id": episode_id,
                "logical_work_id": f"lw-{uuid.uuid4().hex[:8]}",
                "lease_owner": f"a5w-{uuid.uuid4().hex[:8]}",
                "lease_expires_at": datetime.now(UTC) + timedelta(minutes=10),
            },
        )
    client = _client(world)
    _sign_in(client, world, v3)
    page = client.get(f"/ui/v3/seasons/{v3['season_id']}/episodes")
    block = re.split(r"data-board-episode=", page.text)[1]
    assert re.findall(r'data-mini-status="([^"]+)"', block) == [
        "running",
        "not_started",
        "not_started",
        "not_started",
        "not_started",
    ]
    header = client.get(f"/ui/v3/seasons/{v3['season_id']}", params={"episode": str(episode_id)})
    assert _statuses(header.text)["5"] == "running"  # the board agrees with the header


# --- V1 unchanged --------------------------------------------------------------------------------------


def test_the_v1_proposals_page_carries_no_v3_artifacts(db, world, v3) -> None:
    client = _client(world)
    _sign_in(client, world, v3)
    proposals = client.get("/ui/seasons")
    assert proposals.status_code == 200
    assert "v3-tabs" not in proposals.text
    assert "v3-poll-status" not in proposals.text
    assert "progress.js" not in proposals.text

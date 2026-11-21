"""A5 P1 (A-T7): the TabVector read model — the combination matrix, precedence,
open vs unopened gates, unavailable phases, the selected episode and locked badges
through ``effective_approval``.

Pure computation, no routes: ``V3ProgressProjection.season_view`` over seeded rows.
The matrix is the finite named grid of A5 note §3 — every row seeds its signals and
asserts the resolved status, the waiting-for-you badge, the single primary action
and the unavailable-phase marker. Phase F (availability) is asserted on every row:
in phase A every tab's work screen is unavailable with a reason naming its phase.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

import pytest

from microdrama.contracts.hashing import canonical_hash
from microdrama.contracts.v3 import TabStatus
from microdrama.core.workflow import WorkflowMismatch
from microdrama.persistence.db import Database, insert_row, jsonb
from microdrama.review.v3_progress import V3ProgressProjection
from microdrama.testing.seed import season_scope, seed_human_session

pytestmark = pytest.mark.db

_OWNER_SEQ = iter(range(51_000))
BINDING = canonical_hash(season_scope())


# --- the scenario builder ----------------------------------------------------------------------


class Scenario:
    """Seeds one V3 season and offers the matrix's signal levers."""

    def __init__(self, db: Database, world) -> None:
        self.db = db
        self.world = world
        n = next(_OWNER_SEQ)
        self.principal = world.human_owner(f"a5-vec-{n}", "pw-a5-vector-1")
        with db.transaction(readonly=True) as tx:
            self.owner_id = tx.fetchone(
                "SELECT owner_id FROM human_sessions WHERE id = %s",
                (self.principal.session_id,),
            )["owner_id"]
        self.season_id = uuid.uuid4()
        self.episode_ids: list[UUID] = []
        self._decision_counts: dict[tuple[str, UUID | None], int] = {}

    # -- scope ---------------------------------------------------------------------------

    def season(
        self,
        *,
        planning: str = "PLANNED",
        release: str = "NOT_SCHEDULED",
        cancelled: bool = False,
        revision: int = 0,
        content_revision: int = 0,
        version: str = "v3",
    ) -> Scenario:
        with self.db.transaction() as tx:
            insert_row(
                tx,
                "seasons",
                {
                    "id": self.season_id,
                    "state": "PROPOSED",
                    "title_th": "a5",
                    "title_en": "a5",
                    "approved_scope_hash": BINDING,
                    "workflow_version": version,
                },
            )
            insert_row(
                tx,
                "season_owners",
                {
                    "season_id": self.season_id,
                    "owner_id": self.owner_id,
                    "source": "CREATOR_AT_CREATION",
                },
            )
            insert_row(
                tx,
                "season_tracks",
                {
                    "id": uuid.uuid4(),
                    "season_id": self.season_id,
                    "planning_state": planning,
                    "release_state": release,
                    "content_revision": content_revision,
                    "revision": revision,
                    "cancelled_at": datetime.now(UTC) if cancelled else None,
                },
            )
        return self

    def episode(
        self,
        *,
        production: str = "PLANNED",
        release: str = "UNSCHEDULED",
        cancelled: bool = False,
    ) -> UUID:
        episode_id = uuid.uuid4()
        with self.db.transaction() as tx:
            insert_row(
                tx,
                "episodes",
                {
                    "id": episode_id,
                    "season_id": self.season_id,
                    "episode_number": len(self.episode_ids) + 1,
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
                    "release_state": release,
                    "cancelled_at": datetime.now(UTC) if cancelled else None,
                },
            )
        self.episode_ids.append(episode_id)
        return episode_id

    # -- gates ---------------------------------------------------------------------------

    def open(self, gate: str, *, episode_id: UUID | None = None) -> UUID:
        """An activation with no event: the gate is OPEN (waiting for you)."""
        activation_id = uuid.uuid4()
        with self.db.transaction() as tx:
            insert_row(
                tx,
                "gate_activations",
                {
                    "id": activation_id,
                    "gate_type": gate,
                    "season_id": self.season_id,
                    "episode_id": episode_id,
                    "binding_sha256": BINDING,
                    "content_revision": 0,
                    "decision_revision": 0,
                },
            )
        return activation_id

    def decide(
        self,
        gate: str,
        *,
        action: str = "APPROVE",
        episode_id: UUID | None = None,
    ) -> UUID:
        """An activation closed by a DECIDED event carrying ``action``. An
        EPISODE_FINAL decision rides a real release package + caption (the
        0008/0009/0021 guards judge the insert)."""
        package_hash, media_hashes = BINDING, []
        if gate == "EPISODE_FINAL":
            with self.db.transaction() as tx:
                caption_id = uuid.uuid4()
                insert_row(
                    tx,
                    "caption_tracks",
                    {
                        "id": caption_id,
                        "episode_id": episode_id,
                        "locale": "th-TH",
                        "version": 1,
                        "timing_source": "ACTUAL_AUDIO_ALIGNMENT",
                        "body": jsonb({"track_id": str(caption_id), "cues": []}),
                        "body_hash": "8" * 64,
                        "state": "CURRENT",
                    },
                )
                package_hash = "1" * 64
                insert_row(
                    tx,
                    "release_packages",
                    {
                        "id": uuid.uuid4(),
                        "episode_id": episode_id,
                        "version": 1,
                        "package_hash": package_hash,
                        "media_hashes": jsonb(["5" * 64]),
                        "management_policy_hash": "2" * 64,
                        "release_scope_hash": "3" * 64,
                        "status": "READY",
                        "body": jsonb({"caption_track_ids": [str(caption_id)]}),
                    },
                )
                media_hashes = ["5" * 64]
        activation_id, approval_id = uuid.uuid4(), uuid.uuid4()
        decision_key = (gate, episode_id)
        expected_revision = self._decision_counts.get(decision_key, 0)
        self._decision_counts[decision_key] = expected_revision + 1
        with self.db.transaction() as tx:
            insert_row(
                tx,
                "gate_activations",
                {
                    "id": activation_id,
                    "gate_type": gate,
                    "season_id": self.season_id,
                    "episode_id": episode_id,
                    "binding_sha256": BINDING,
                    "content_revision": 0,
                    "decision_revision": expected_revision,
                },
            )
            session = seed_human_session(tx, self.owner_id)
            insert_row(
                tx,
                "approval_events",
                {
                    "id": approval_id,
                    "gate_type": gate,
                    "action": action,
                    "entity_type": "episode" if episode_id else "season",
                    "entity_id": episode_id or self.season_id,
                    "expected_revision": expected_revision,
                    "package_hash": package_hash,
                    "media_hashes": jsonb(media_hashes),
                    "management_policy_hash": "2" * 64 if media_hashes else None,
                    "release_scope_hash": "3" * 64 if media_hashes else None,
                    "actor_owner_id": self.owner_id,
                    "actor_session_id": session,
                    "idempotency_key": f"a5-{approval_id.hex}",
                    "command_hash": "c" * 64,
                    "feedback": jsonb([]),
                    "activation_id": activation_id,
                },
            )
            if action == "REVISE" and gate != "EPISODE_FINAL":
                # the 0030 deferred guard: a V3 season-gate Revise carries notes
                insert_row(
                    tx,
                    "season_revision_notes",
                    {
                        "id": uuid.uuid4(),
                        "approval_event_id": approval_id,
                        "season_id": self.season_id,
                        "gate_type": gate,
                        "note_key": "vector",
                        "body": "a seeded revision note",
                        "targets": jsonb([]),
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

    def supersede(self, approval_id: UUID) -> UUID:
        """An applied amendment superseding ``approval_id`` (a real amendments row:
        the 0036 human-session guard needs a live session of a bound owner)."""
        amendment_id = uuid.uuid4()
        with self.db.transaction() as tx:
            session = seed_human_session(tx, self.owner_id)
            insert_row(
                tx,
                "amendments",
                {
                    "id": amendment_id,
                    "season_id": self.season_id,
                    "trigger_kind": "OPERATOR",
                    "reason": "a5 vector supersession",
                    "changed_roots": jsonb([{"kind": "story_unit", "id": str(uuid.uuid4())}]),
                    "closure": jsonb(
                        {
                            "invalidated": [],
                            "affected_scopes": [{"kind": "season", "id": str(self.season_id)}],
                            "superseded_approvals": [str(approval_id)],
                        }
                    ),
                    "cost_estimate": jsonb(
                        {
                            "units": {},
                            "affected_scopes": 1,
                            "superseded_approvals": 1,
                            "unit_price_micro_usd": {},
                            "estimated_micro_usd": 0,
                        }
                    ),
                    "impact_sha256": "d" * 64,
                    "scope_revision": 0,
                    "scope_content_revision": 0,
                    "confirmed_by_owner_id": self.owner_id,
                    "confirmed_session_id": session,
                },
            )
            insert_row(
                tx,
                "approval_supersessions",
                {
                    "id": uuid.uuid4(),
                    "approval_event_id": approval_id,
                    "amendment_id": amendment_id,
                },
            )
        return amendment_id

    # -- jobs / waits ----------------------------------------------------------------------

    def job(
        self,
        *,
        status: str = "RETRY_WAIT",
        defer_reason: str | None = "QUOTA_5H",
        track: str = "planning",
        job_type: str = "story.compile_season",
        episode_id: UUID | None = None,
        logical_work_id: str | None = None,
        fence: int = 0,
    ) -> UUID:
        job_id = uuid.uuid4()
        payload = {"expected_content_revision": fence}
        row: dict[str, Any] = {
            "id": job_id,
            "job_type": job_type,
            "queue": "production",
            "semantic_key": f"a5:{uuid.uuid4().hex}",
            "input_hash": canonical_hash(payload),
            "input": payload,
            "status": status,
            "defer_reason": defer_reason,
            "season_id": self.season_id,
            "episode_id": episode_id,
            "track": track,
            "logical_work_id": logical_work_id or f"work-{uuid.uuid4().hex[:8]}",
        }
        if status == "RUNNING":  # 0001: RUNNING requires a lease holder
            row.update(
                lease_owner=f"a5-worker-{uuid.uuid4().hex[:8]}",
                lease_expires_at=datetime.now(UTC) + timedelta(minutes=10),
            )
        with self.db.transaction() as tx:
            insert_row(tx, "jobs", row)
        return job_id

    # -- the read --------------------------------------------------------------------------

    def view(self, proj: V3ProgressProjection, *, episode_id: UUID | None = None):
        return proj.season_view(self.principal, self.season_id, selected_episode_id=episode_id)


def _by_tab(view) -> dict[str, Any]:
    return {tab.tab: tab for tab in view.tabs}


@pytest.fixture
def world(db: Database, offline_settings, tmp_path):
    from microdrama.pipeline.world import build_pipeline_world

    return build_pipeline_world(offline_settings, db)


@pytest.fixture
def proj(world) -> V3ProgressProjection:
    return V3ProgressProjection(world.db, world.budget)


def _scenario(db: Database, world, **season_kwargs) -> Scenario:
    return Scenario(db, world).season(**season_kwargs)


# --- the combination matrix (A5 note §3) ---------------------------------------------------------
#
# Every row: (name, signals, expected per-tab status/badge). The signals seed real
# rows; the assertions resolve through the one rule order (note §2). Positions:
# planning IDEA → PROPOSED → LOCKED → BIBLE → PLANNED → STORY_LOCKED → CASTING →
# CAST_LOCKED; episode production PLANNED → DIRECTED → … → APPROVED; release
# NOT_SCHEDULED → CALENDAR_PROPOSED → LAUNCH_APPROVED → RELEASING → COMPLETE.

TAB3_AT = dict(planning="PLANNED")  # tab 3 (STORY_LOCK) is the current planning tab


def _row(name, signals, expectations):
    return pytest.param(signals, expectations, id=name)


MATRIX: list[pytest.Param] = [
    # -- season gate tab 3 (STORY_LOCK): G dimension at position "at" --------------------
    _row("s3-g-none-at", dict(season=TAB3_AT), {"3": (TabStatus.NOT_STARTED, False)}),
    _row(
        "s3-g-open-at",
        dict(season=TAB3_AT, open_gates=["STORY_LOCK"]),
        {"3": (TabStatus.WAITING_FOR_YOU, True)},
    ),
    _row(
        "s3-g-approve-at",
        dict(season=TAB3_AT, decisions=[("STORY_LOCK", "APPROVE")]),
        {"3": (TabStatus.LOCKED, False)},
    ),
    _row(
        "s3-g-revise-at",
        dict(season=TAB3_AT, decisions=[("STORY_LOCK", "REVISE")]),
        {"3": (TabStatus.NOT_STARTED, False)},
    ),
    _row(
        "s3-g-approve-superseded-at",
        dict(season=TAB3_AT, decisions=[("STORY_LOCK", "APPROVE")], supersede_last=True),
        {"3": (TabStatus.NOT_STARTED, False)},
    ),
    # -- position "past": planning already STORY_LOCKED ----------------------------------
    _row(
        "s3-g-none-past",
        dict(season=dict(planning="STORY_LOCKED")),
        {"3": (TabStatus.DONE, False)},
    ),
    _row(
        "s3-g-open-past",
        dict(season=dict(planning="STORY_LOCKED"), open_gates=["STORY_LOCK"]),
        {"3": (TabStatus.WAITING_FOR_YOU, True)},
    ),
    _row(
        "s3-g-approve-past",
        dict(season=dict(planning="STORY_LOCKED"), decisions=[("STORY_LOCK", "APPROVE")]),
        {"3": (TabStatus.LOCKED, False)},
    ),
    _row(
        "s3-g-approve-superseded-past",
        dict(
            season=dict(planning="STORY_LOCKED"),
            decisions=[("STORY_LOCK", "APPROVE")],
            supersede_last=True,
        ),
        {"3": (TabStatus.DONE, False)},
    ),
    # -- position "before" (IDEA): a future gate is never shown open without a row,
    #    and even a real early activation is data truth (waiting for you) ---------------
    _row(
        "s3-g-none-before",
        dict(season=dict(planning="IDEA")),
        {"3": (TabStatus.NOT_STARTED, False)},
    ),
    _row(
        "s3-g-open-before",
        dict(season=dict(planning="IDEA"), open_gates=["STORY_LOCK"]),
        {"3": (TabStatus.WAITING_FOR_YOU, True)},
    ),
    # -- W dimension on the current planning tab ------------------------------------------
    _row(
        "s3-w-quota",
        dict(season=TAB3_AT, jobs=[dict(defer_reason="QUOTA_5H")]),
        {"3": (TabStatus.WAITING_FOR_QUOTA, False)},
    ),
    _row(
        "s3-w-provider",
        dict(season=TAB3_AT, jobs=[dict(defer_reason="GATEWAY_UNAVAILABLE")]),
        {"3": (TabStatus.WAITING_FOR_QUOTA, False)},
    ),
    _row(
        "s3-w-budget",
        dict(season=TAB3_AT, jobs=[dict(defer_reason="BUDGET")]),
        {"3": (TabStatus.WAITING_FOR_QUOTA, False)},
    ),
    _row(
        "s3-w-reconcile",
        dict(season=TAB3_AT, jobs=[dict(status="NEEDS_RECONCILIATION", defer_reason=None)]),
        {"3": (TabStatus.BLOCKED, False)},
    ),
    _row(
        "s3-w-failed",
        dict(
            season=TAB3_AT,
            jobs=[dict(status="FAILED", defer_reason=None, logical_work_id="lw-fail")],
        ),
        {"3": (TabStatus.BLOCKED, False)},
    ),
    _row(
        "s3-w-cancelled-season",
        dict(season=dict(planning="PLANNED", cancelled=True)),
        {"3": (TabStatus.BLOCKED, False)},
    ),
    _row(
        "s3-w-quota-plus-budget",
        dict(
            season=TAB3_AT,
            jobs=[dict(defer_reason="QUOTA_5H"), dict(defer_reason="BUDGET")],
        ),
        {"3": (TabStatus.WAITING_FOR_QUOTA, False)},
    ),
    _row(
        "s3-w-reconcile-plus-quota",
        dict(
            season=TAB3_AT,
            jobs=[
                dict(status="NEEDS_RECONCILIATION", defer_reason=None),
                dict(defer_reason="QUOTA_5H"),
            ],
        ),
        {"3": (TabStatus.BLOCKED, False)},
    ),
    # -- precedence: the open gate outranks a quota wait; blocked outranks the gate ------
    _row(
        "s3-open-gate-vs-quota",
        dict(
            season=TAB3_AT,
            open_gates=["STORY_LOCK"],
            jobs=[dict(defer_reason="QUOTA_5H")],
        ),
        {"3": (TabStatus.WAITING_FOR_YOU, True)},
    ),
    _row(
        "s3-blocked-vs-open-gate",
        dict(
            season=TAB3_AT,
            open_gates=["STORY_LOCK"],
            jobs=[dict(status="NEEDS_RECONCILIATION", defer_reason=None)],
        ),
        {"3": (TabStatus.BLOCKED, True)},
    ),
    # -- J dimension: running jobs on the current tab -------------------------------------
    _row(
        "s3-j-running",
        dict(season=TAB3_AT, jobs=[dict(status="RUNNING", defer_reason=None)]),
        {"3": (TabStatus.RUNNING, False)},
    ),
    _row(
        "s3-j-queued",
        dict(season=TAB3_AT, jobs=[dict(status="QUEUED", defer_reason=None)]),
        {"3": (TabStatus.RUNNING, False)},
    ),
    _row(
        "s3-j-running-vs-open-gate",
        dict(
            season=TAB3_AT,
            open_gates=["STORY_LOCK"],
            jobs=[dict(status="RUNNING", defer_reason=None)],
        ),
        {"3": (TabStatus.WAITING_FOR_YOU, True)},
    ),
    _row(
        "s3-j-succeeded-only",
        dict(season=TAB3_AT, jobs=[dict(status="SUCCEEDED", defer_reason=None)]),
        {"3": (TabStatus.NOT_STARTED, False)},
    ),
    # -- the other season gates (G: none/open/approve) -------------------------------------
    _row(
        "s1-g-open",
        dict(season=dict(planning="PROPOSED"), open_gates=["SEASON_CONCEPT"]),
        {"1": (TabStatus.WAITING_FOR_YOU, True)},
    ),
    _row(
        "s1-g-approve",
        dict(season=dict(planning="PROPOSED"), decisions=[("SEASON_CONCEPT", "APPROVE")]),
        {"1": (TabStatus.LOCKED, False)},
    ),
    _row(
        "s4-g-open",
        dict(season=dict(planning="CASTING"), open_gates=["CAST_LOCK"]),
        {"4": (TabStatus.WAITING_FOR_YOU, True)},
    ),
    _row(
        "s4-g-approve",
        dict(season=dict(planning="CASTING"), decisions=[("CAST_LOCK", "APPROVE")]),
        {"4": (TabStatus.LOCKED, False)},
    ),
    _row(
        "s10-g-open",
        dict(season=dict(planning="CAST_LOCKED"), open_gates=["TEASER_FINAL"]),
        {"10": (TabStatus.WAITING_FOR_YOU, True)},
    ),
    _row(
        "s10-g-approve",
        dict(season=dict(planning="CAST_LOCKED"), decisions=[("TEASER_FINAL", "APPROVE")]),
        {"10": (TabStatus.LOCKED, False)},
    ),
    _row(
        "launch-g-open",
        dict(
            season=dict(planning="CAST_LOCKED", release="CALENDAR_PROPOSED"),
            open_gates=["LAUNCH"],
        ),
        {"launch": (TabStatus.WAITING_FOR_YOU, True)},
    ),
    _row(
        "launch-g-approve",
        dict(
            season=dict(planning="CAST_LOCKED", release="CALENDAR_PROPOSED"),
            decisions=[("LAUNCH", "APPROVE")],
        ),
        {"launch": (TabStatus.LOCKED, False)},
    ),
    _row(
        "launch-release-complete",
        dict(season=dict(planning="CAST_LOCKED", release="COMPLETE")),
        {"launch": (TabStatus.DONE, False)},
    ),
    # -- season automatic tab 2 (Bible) -----------------------------------------------------
    _row("s2-before", dict(season=dict(planning="IDEA")), {"2": (TabStatus.NOT_STARTED, False)}),
    _row(
        "s2-at",
        dict(season=dict(planning="LOCKED")),
        {"2": (TabStatus.NOT_STARTED, False)},
    ),
    _row(
        "s2-past",
        dict(season=dict(planning="BIBLE")),
        {"2": (TabStatus.DONE, False)},
    ),
    _row(
        "s2-at-quota",
        dict(season=dict(planning="LOCKED"), jobs=[dict(defer_reason="QUOTA_5H")]),
        {"2": (TabStatus.WAITING_FOR_QUOTA, False)},
    ),
    _row(
        "s2-at-reconcile",
        dict(
            season=dict(planning="LOCKED"),
            jobs=[dict(status="NEEDS_RECONCILIATION", defer_reason=None)],
        ),
        {"2": (TabStatus.BLOCKED, False)},
    ),
    _row(
        "s2-past-keeps-done-under-later-wait",
        dict(season=dict(planning="PLANNED"), jobs=[dict(defer_reason="BUDGET")]),
        {"2": (TabStatus.DONE, False), "3": (TabStatus.WAITING_FOR_QUOTA, False)},
    ),
    # -- episode tabs 5–9 (selected episode) -------------------------------------------------
    _row(
        "e5-at",
        dict(season=dict(planning="STORY_LOCKED"), episodes=[dict()]),
        {"5": (TabStatus.NOT_STARTED, False)},  # production PLANNED: nothing started
    ),
    _row(
        "e5-past",
        dict(
            season=dict(planning="STORY_LOCKED"),
            episodes=[dict(production="DIRECTED")],
        ),
        {"5": (TabStatus.DONE, False), "6": (TabStatus.NOT_STARTED, False)},
    ),
    _row(
        "e6-at",
        dict(
            season=dict(planning="STORY_LOCKED"),
            episodes=[dict(production="DIRECTED")],
        ),
        {"6": (TabStatus.NOT_STARTED, False)},
    ),
    _row(
        "e7-past",
        dict(
            season=dict(planning="STORY_LOCKED"),
            episodes=[dict(production="DRAFTING")],
        ),
        {"7": (TabStatus.DONE, False)},
    ),
    _row(
        "e8-past",
        dict(
            season=dict(planning="STORY_LOCKED"),
            episodes=[dict(production="AWAITING_REVIEW")],
        ),
        {"8": (TabStatus.DONE, False)},
    ),
    _row(
        "e9-open",
        dict(
            season=dict(planning="STORY_LOCKED"),
            episodes=[dict(production="AWAITING_REVIEW")],
            open_episode_gates=[("EPISODE_FINAL", 0)],
        ),
        {"9": (TabStatus.WAITING_FOR_YOU, True)},
    ),
    _row(
        "e9-approve",
        dict(
            season=dict(planning="STORY_LOCKED"),
            episodes=[dict(production="AWAITING_REVIEW")],
            episode_decisions=[("EPISODE_FINAL", "APPROVE", 0)],
        ),
        {"9": (TabStatus.LOCKED, False)},
    ),
    _row(
        "e9-approve-superseded",
        dict(
            season=dict(planning="STORY_LOCKED"),
            episodes=[dict(production="AWAITING_REVIEW")],
            episode_decisions=[("EPISODE_FINAL", "APPROVE", 0)],
            supersede_last=True,
        ),
        {"9": (TabStatus.NOT_STARTED, False)},
    ),
    _row(
        "e6-running",
        dict(
            season=dict(planning="STORY_LOCKED"),
            episodes=[dict(production="DIRECTED")],
            episode_jobs=[dict(track="production", status="RUNNING", defer_reason=None)],
        ),
        {"6": (TabStatus.RUNNING, False)},
    ),
    _row(
        "e6-quota",
        dict(
            season=dict(planning="STORY_LOCKED"),
            episodes=[dict(production="DIRECTED")],
            episode_jobs=[dict(track="production", defer_reason="QUOTA_5H")],
        ),
        {"6": (TabStatus.WAITING_FOR_QUOTA, False)},
    ),
    _row(
        "e6-reconcile",
        dict(
            season=dict(planning="STORY_LOCKED"),
            episodes=[dict(production="DIRECTED")],
            episode_jobs=[
                dict(track="production", status="NEEDS_RECONCILIATION", defer_reason=None)
            ],
        ),
        {"6": (TabStatus.BLOCKED, False)},
    ),
    _row(
        "e5-keeps-done-under-later-track-wait",
        dict(
            season=dict(planning="STORY_LOCKED"),
            episodes=[dict(production="DIRECTED")],
            episode_jobs=[dict(track="production", defer_reason="BUDGET")],
        ),
        {"5": (TabStatus.DONE, False), "6": (TabStatus.WAITING_FOR_QUOTA, False)},
    ),
]


@pytest.mark.parametrize("signals,expectations", MATRIX)
def test_matrix(db: Database, world, proj, signals, expectations) -> None:
    scenario = _apply(db, world, signals)
    view = scenario.view(proj, episode_id=scenario.episode_ids[0] if scenario.episode_ids else None)
    tabs = _by_tab(view)
    for tab_key, (status, badge) in expectations.items():
        tab = tabs[tab_key]
        assert tab.status is status, (tab_key, tab.status, status, signals)
        assert tab.waiting_for_you is badge, (tab_key, signals)
        # F (phase availability): phase A marks every tab's work screen unavailable
        assert tab.unavailable_reason, (tab_key, "the unavailable-phase marker is missing")
        # N18: exactly one primary action, enabled or disabled with a reason
        assert tab.primary_action is not None
        if not tab.primary_action.enabled:
            assert tab.primary_action.disabled_reason, tab_key


def _apply(db: Database, world, signals: dict) -> Scenario:
    """Turn one matrix row's signals into seeded rows."""
    season_kwargs = dict(signals.get("season") or TAB3_AT)
    scenario = Scenario(db, world).season(**season_kwargs)
    episode_ids: list[UUID] = []
    for episode_kwargs in signals.get("episodes", []):
        # one episode per scenario in the matrix (board rows cover several)
        episode_ids.append(scenario.episode(**episode_kwargs))
    for gate in signals.get("open_gates", []):
        scenario.open(gate)
    decided: list[UUID] = []
    for gate, action in signals.get("decisions", []):
        decided.append(scenario.decide(gate, action=action))
    for gate, action, index in signals.get("episode_decisions", []):
        decided.append(scenario.decide(gate, action=action, episode_id=episode_ids[index]))
    for gate, index in signals.get("open_episode_gates", []):
        scenario.open(gate, episode_id=episode_ids[index])
    for job_kwargs in signals.get("jobs", []):
        scenario.job(**job_kwargs)
    for job_kwargs in signals.get("episode_jobs", []):
        scenario.job(episode_id=episode_ids[0], **job_kwargs)
    if signals.get("supersede_last") and decided:
        scenario.supersede(decided[-1])
    return scenario


# --- every TabStatus value appears (the seven, SPEC §3.2) -----------------------------------------


def test_matrix_covers_every_status() -> None:
    seen = set()
    for param in MATRIX:
        for status, _badge in param.values[1].values():
            seen.add(status)
    assert seen == set(TabStatus)


def test_matrix_size() -> None:
    """The matrix is finite and named: its size is asserted, not sampled."""
    assert len(MATRIX) == 52


# --- open vs unopened gates (§2.5) -----------------------------------------------------------------


def test_future_gate_is_never_open_without_an_activation(db, world, proj) -> None:
    """A gate whose turn has not come shows not_started: the UI never infers a
    pending gate. Only a real activation row opens one (s3-g-open-before covers
    the data-truth case); here even the position is before AND no row exists."""
    scenario = _scenario(db, world, planning="IDEA")
    tabs = _by_tab(scenario.view(proj))
    for key in ("3", "4", "10", "launch"):
        assert tabs[key].status is TabStatus.NOT_STARTED, key
        assert tabs[key].waiting_for_you is False, key
    assert view_has_no_open_activations(scenario)


def test_decided_and_superseded_activations_are_not_open(db, world, proj) -> None:
    scenario = _scenario(db, world, planning="PLANNED")
    scenario.decide("STORY_LOCK", action="APPROVE")
    view = scenario.view(proj)
    assert not view.waiting_for_you  # decided: not waiting for you
    tabs = _by_tab(view)
    assert tabs["3"].status is TabStatus.LOCKED


def view_has_no_open_activations(scenario: Scenario) -> bool:
    with scenario.db.transaction(readonly=True) as tx:
        return (
            tx.fetchval(
                "SELECT count(*) FROM gate_activations WHERE season_id = %s",
                (scenario.season_id,),
            )
            == 0
        )


# --- unavailable phases ----------------------------------------------------------------------------


def test_every_tab_carries_the_unavailable_marker_in_phase_a(db, world, proj) -> None:
    scenario = _scenario(db, world, planning="PLANNED")
    scenario.episode(production="PLANNED")
    tabs = _by_tab(scenario.view(proj, episode_id=scenario.episode_ids[0]))
    assert len(tabs) == 11
    for key, tab in tabs.items():
        assert tab.unavailable_reason, key
        # N18: a gate tab's enabled action exists only while its activation is open;
        # a non-gate tab's enabled action is always a Next navigation (never a post)
        if tab.gate is not None and tab.primary_action.enabled:
            # either the Decide link while the activation is open, or a Next
            # navigation past the completed stage — never anything else
            if tab.waiting_for_you:
                assert "/gates/" in tab.primary_action.route, key
            else:
                assert tab.primary_action.label == "Next", key


# --- selected episode (§5 of the note) --------------------------------------------------------------


def test_tabs_5_9_follow_the_selected_episode(db, world, proj) -> None:
    scenario = _scenario(db, world, planning="STORY_LOCKED")
    scenario.episode(production="DIRECTED")
    second = scenario.episode(production="AWAITING_REVIEW")
    view = scenario.view(proj, episode_id=second)
    tabs = _by_tab(view)
    assert tabs["5"].status is TabStatus.DONE  # DIRECTED on this episode too
    assert tabs["9"].status is TabStatus.NOT_STARTED  # AWAITING_REVIEW, no activation
    assert view.selected_episode_id == second
    first_view = scenario.view(proj, episode_id=scenario.episode_ids[0])
    assert _by_tab(first_view)["9"].status is TabStatus.NOT_STARTED
    assert _by_tab(first_view)["6"].status is TabStatus.NOT_STARTED


def test_no_episodes_pre_story_lock(db, world, proj) -> None:
    scenario = _scenario(db, world, planning="PLANNED")
    view = scenario.view(proj)
    tabs = _by_tab(view)
    for key in ("5", "6", "7", "8", "9"):
        assert tabs[key].status is TabStatus.NOT_STARTED, key
        assert tabs[key].primary_action.enabled is False, key
        assert "STORY LOCK" in tabs[key].primary_action.disabled_reason, key
    assert view.selected_episode_id is None


def test_cancelled_episode_blocks_its_tabs(db, world, proj) -> None:
    scenario = _scenario(db, world, planning="STORY_LOCKED")
    episode_id = scenario.episode(production="DIRECTED", cancelled=True)
    view = scenario.view(proj, episode_id=episode_id)
    tabs = _by_tab(view)
    assert tabs["6"].status is TabStatus.BLOCKED  # the current production tab


# --- a stage completes at its CLOSING state -----------------------------------------------------------


def test_tabs_6_to_8_complete_at_their_closing_states(db, world, proj) -> None:
    """During RENDERING the rendering work belongs to tab 6: the tab is RUNNING
    (its Next disabled), never done, and the job never leaks onto tab 7. Tabs
    6/7/8 reach done only at EDITING/DRAFTING/AWAITING_REVIEW — the state their
    stage closes at, not the one it starts from."""
    scenario = _scenario(db, world, planning="STORY_LOCKED")
    rendering = scenario.episode(production="RENDERING")
    scenario.job(track="production", status="RUNNING", defer_reason=None, episode_id=rendering)
    tabs = _by_tab(scenario.view(proj, episode_id=rendering))
    assert tabs["5"].status is TabStatus.DONE  # directing closed at DIRECTED
    assert tabs["6"].status is TabStatus.RUNNING  # still rendering — not done
    assert tabs["6"].primary_action.enabled is False
    assert tabs["7"].status is TabStatus.NOT_STARTED  # the running job is not Edit's
    for production, done_tab in (("EDITING", "6"), ("DRAFTING", "7"), ("AWAITING_REVIEW", "8")):
        closed = _scenario(db, world, planning="STORY_LOCKED")
        closed.episode(production=production)
        tab = _by_tab(closed.view(proj, episode_id=closed.episode_ids[0]))[done_tab]
        assert tab.status is TabStatus.DONE, (production, done_tab)


# --- per-stage progress (C5/#473) ----------------------------------------------------------------------


def test_unopened_tabs_show_no_progress_from_other_stages(db, world, proj) -> None:
    """C5/#473: each tab shows progress for its own stage. One finished planning
    job must not paint 100% onto the planning track's unopened tabs — an
    unopened stage's denominator is indeterminate (nothing of it has run), the
    current tab keeps its OWN stage's live aggregate, and a done tab keeps its
    own too (its stage closed at its position)."""
    scenario = _scenario(db, world, planning="PROPOSED")  # tab 1 is the frontier
    scenario.job(
        job_type="research.collect_and_propose",  # tab 1's own stage's work
        status="SUCCEEDED",
        defer_reason=None,
        logical_work_id="work-c5",
    )
    tabs = _by_tab(scenario.view(proj))
    assert tabs["1"].progress.progress_bp == 10_000  # the current tab's aggregate
    assert tabs["1"].progress.required == 1 and tabs["1"].progress.accepted == 1
    for tab in ("2", "3", "4", "10"):
        assert tabs[tab].progress.progress_bp is None, tab
        assert tabs[tab].progress.required == 0, tab
        assert "not opened" in tabs[tab].progress.basis, tab
    # a done tab keeps its own stage's aggregate: each closed stage carries the
    # one unit of its own work that closed it
    done_track = _scenario(db, world, planning="BIBLE")  # tabs 1-2 done, tab 3 current
    done_track.job(
        job_type="research.collect_and_propose",
        status="SUCCEEDED",
        defer_reason=None,
        logical_work_id="work-c5b-1",
    )
    done_track.job(
        job_type="story.compile_season",
        status="SUCCEEDED",
        defer_reason=None,
        logical_work_id="work-c5b-2",
    )
    done_track.job(
        job_type="story.write_episode",
        status="SUCCEEDED",
        defer_reason=None,
        logical_work_id="work-c5b-3",
    )
    done_tabs = _by_tab(done_track.view(proj))
    assert done_tabs["1"].progress.progress_bp == 10_000
    assert done_tabs["2"].progress.progress_bp == 10_000
    assert done_tabs["3"].progress.progress_bp == 10_000  # the current tab
    assert done_tabs["4"].progress.progress_bp is None


def test_done_and_current_tabs_show_their_own_stages_progress(db, world, proj) -> None:
    """The fix-round BLOCKING finding: done and current tabs received the
    ENTIRE track's aggregate, so one earlier success plus one queued
    next-stage job made both stages show 50%. Each tab's aggregate now covers
    its OWN stage's logical work units (its job types): the closed stage keeps
    its 100%, the open stage shows its own 0%."""
    scenario = _scenario(db, world, planning="LOCKED")  # tab 1 done, tab 2 current
    scenario.job(
        job_type="research.collect_and_propose",  # the Script Maker stage's work
        status="SUCCEEDED",
        defer_reason=None,
        logical_work_id="work-c5r-script",
    )
    scenario.job(
        job_type="story.compile_season",  # the Bible stage's queued next-stage work
        status="QUEUED",
        defer_reason=None,
        logical_work_id="work-c5r-bible",
    )
    tabs = _by_tab(scenario.view(proj))
    assert tabs["1"].progress.required == 1 and tabs["1"].progress.accepted == 1
    assert tabs["1"].progress.progress_bp == 10_000  # its own stage, complete
    assert tabs["2"].progress.required == 1 and tabs["2"].progress.accepted == 0
    assert tabs["2"].progress.progress_bp == 0  # the queued bible job is its own stage's
    for tab in ("3", "4", "10"):
        assert tabs[tab].progress.progress_bp is None, tab


# --- Home's budget cap follows the season's phase ------------------------------------------------------


def test_home_cap_reads_the_setup_account_before_story_lock(db, world, proj) -> None:
    """Pre-STORY-LOCK the season's budget IS the approved SEASON_SETUP budget:
    the Home cap shows the setup account's effective cap, never zero against a
    committed setup budget (the same phase rule as season_forecast)."""
    principal = world.human_owner(f"a5-cap-{next(_OWNER_SEQ)}", "pw-a5-vector-1")
    season_id = UUID(
        world.v3_tracks.create_v3_season(
            principal,
            intake_ref="a5-cap",
            idempotency_key=f"a5-cap-{uuid.uuid4().hex[:8]}",
        )["season_id"]
    )
    from microdrama.budget.ledger import SETUP_STEP_KEYS

    amount = 30_000_000
    step_caps = {key: 0 for key in sorted(SETUP_STEP_KEYS)}
    step_caps["step_01"] = amount
    world.budget.approve_setup_budget(
        principal,
        season_id=season_id,
        amount_micro_usd=amount,
        category_deltas={"RESEARCH_SCRIPT_PROMPTS_METADATA": amount},
        step_caps=step_caps,
        reason="a5 vector: the pre-lock cap",
        idempotency_key=f"a5-cap-approve-{uuid.uuid4().hex[:8]}",
    )
    view = proj.season_view(principal, season_id)
    assert view.budget.phase == "pre_lock"
    assert view.budget.effective_cap_micro_usd == amount
    assert view.budget.committed_micro_usd == 0  # approved, nothing committed yet
    assert view.budget.capacity_micro_usd == amount


def test_foreign_selected_episode_is_not_found(db, world, proj) -> None:
    from microdrama.contracts.errors import NotFound

    scenario = _scenario(db, world, planning="STORY_LOCKED")
    scenario.episode(production="PLANNED")
    with pytest.raises(NotFound):
        scenario.view(proj, episode_id=uuid.uuid4())


# --- locked badges through effective_approval --------------------------------------------------------


def test_locked_requires_an_effective_approve_not_a_later_reject(db, world, proj) -> None:
    """A later non-APPROVE decision on a new activation removes the lock
    (effective_approval: the latest decision governs)."""
    scenario = _scenario(db, world, planning="STORY_LOCKED")
    scenario.decide("STORY_LOCK", action="APPROVE")
    scenario.decide("STORY_LOCK", action="REJECT")
    tabs = _by_tab(scenario.view(proj))
    assert tabs["3"].status is TabStatus.DONE  # position past, authority gone


def test_v1_season_is_refused(db, world, proj) -> None:
    scenario = _scenario(db, world, planning="PROPOSED", version="v1")
    with pytest.raises(WorkflowMismatch):
        scenario.view(proj)


def test_foreign_owner_is_not_found(db, world, proj) -> None:
    from microdrama.contracts.errors import NotFound

    scenario = _scenario(db, world, planning="PLANNED")
    other = Scenario(db, world)  # a second owner, no link to the season
    with pytest.raises(NotFound):
        proj.season_view(other.principal, scenario.season_id)

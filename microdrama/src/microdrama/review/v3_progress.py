"""The A5 read model: one typed projection behind every V3 screen (design note §4).

``V3ProgressProjection.season_view`` computes the TabVector (note §1/§2) plus the
Home/board payloads from current rows in ONE readonly transaction — no locks (A4's
``plan`` precedent; LOCK-ORDER v1.3 needs no A5 row). Sources: ``season_tracks`` /
``episode_tracks``, the 0031 ``track_waits`` view, ``gate_activations`` (+ its
events and approval rows through A4's ``effective_approval``), V3 jobs (the 0031
work-scope columns) and A2's budget report helpers. There is no second store: two
reads of unchanged rows are identical, and no wall-clock value enters the vector
(``today_releases`` is bounded by the caller's ``now``).

Status truth rules (note §2, one rule order, first match wins):

1. a BLOCKED_*/CANCELLED wait on the tab's scope+track → ``blocked``;
2. an OPEN gate activation of the tab's own gate (episode gates only on the
   selected episode) → ``waiting_for_you`` — a future gate is never shown open
   without an activation row, and a DECIDED/SUPERSEDED activation is not open;
3. a WAITING_QUOTA/PROVIDER/BUDGET wait → ``waiting_for_quota``;
4. a non-terminal job (QUEUED/RUNNING/WAITING_EXTERNAL) → ``running``;
5. ``effective_approval`` answers an approval for the tab's gate → ``locked``
   (a REVISE/REJECT answer or a superseded APPROVE is no authority);
6. the track state is at/past the tab's done-position → ``done``;
7. otherwise → ``not_started``.

Waits and non-terminal jobs attach to the track's CURRENT tab (the first tab whose
done-position is not yet reached) — completed tabs keep their done/locked history
and future tabs stay not started. Several waits show together in ``waits``; the
status is only the worst one (rule 1 before 3, 2 between them).
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime, timedelta
from typing import Any
from uuid import UUID

from microdrama.budget import BudgetService
from microdrama.contracts.enums import GateType
from microdrama.contracts.principals import Principal
from microdrama.contracts.v3 import (
    BudgetStateV3,
    EpisodeBoardRow,
    ReleaseTodayRow,
    TabPrimaryAction,
    TabProgress,
    TabStatus,
    TabVector,
    V3SeasonProgress,
    WaitingItem,
    WaitRow,
)
from microdrama.core.auth import require_human_owner
from microdrama.core.v3_amendments import effective_approval
from microdrama.core.workflow import require_workflow
from microdrama.persistence.db import Database
from microdrama.review.scope import require_season_access

# --- the tab table (SPEC §2; N19: tab 8 = metadata, tab 9 = review) --------------------------------

_PLANNING_ORDER = (
    "IDEA",
    "PROPOSED",
    "LOCKED",
    "BIBLE",
    "PLANNED",
    "STORY_LOCKED",
    "CASTING",
    "CAST_LOCKED",
)
_PRODUCTION_ORDER = (
    "PLANNED",
    "DIRECTED",
    "RENDERING",
    "EDITING",
    "DRAFTING",
    "AWAITING_REVIEW",
    "APPROVED",
)
_RELEASE_ORDER = (
    "NOT_SCHEDULED",
    "CALENDAR_PROPOSED",
    "LAUNCH_APPROVED",
    "RELEASING",
    "COMPLETE",
)

#: done-position per tab: the track state at/past which the tab's stage is
#: complete — each tab completes at its stage's CLOSING state, never its starting
#: one: directing closes at DIRECTED, I2V+voice runs during RENDERING and closes
#: at EDITING, edit closes at DRAFTING, captions close at AWAITING_REVIEW, review
#: closes at APPROVED. A stage's own running job therefore lands on that stage's
#: tab, not on the next one.
#: Tab 10 has no phase-A position (the teaser artifacts are phase G, OQ-A2) — it is
#: ``locked`` through an effective TEASER_FINAL approval and otherwise positioned
#: by the planning track only.
_TAB_DONE_AT: dict[str, tuple[str, str, int]] = {
    "1": ("season", "planning", _PLANNING_ORDER.index("LOCKED")),
    "2": ("season", "planning", _PLANNING_ORDER.index("BIBLE")),
    "3": ("season", "planning", _PLANNING_ORDER.index("STORY_LOCKED")),
    "4": ("season", "planning", _PLANNING_ORDER.index("CAST_LOCKED")),
    "5": ("episode", "production", _PRODUCTION_ORDER.index("DIRECTED")),
    "6": ("episode", "production", _PRODUCTION_ORDER.index("EDITING")),
    "7": ("episode", "production", _PRODUCTION_ORDER.index("DRAFTING")),
    "8": ("episode", "production", _PRODUCTION_ORDER.index("AWAITING_REVIEW")),
    "9": ("episode", "production", _PRODUCTION_ORDER.index("APPROVED")),
    "launch": ("season", "release", _RELEASE_ORDER.index("COMPLETE")),
}
_TAB_LABELS: dict[str, str] = {
    "1": "Script Maker",
    "2": "Bible",
    "3": "Episode builder",
    "4": "Character bible",
    "5": "Directing",
    "6": "I2V + voice",
    "7": "Edit",
    "8": "Captions/hashtags/thumbnail",
    "9": "Review + approve",
    "10": "Teaser",
    "launch": "Launch",
}
_TAB_GATE: dict[str, GateType] = {
    "1": GateType.SEASON_CONCEPT,
    "3": GateType.STORY_LOCK,
    "4": GateType.CAST_LOCK,
    "9": GateType.EPISODE_FINAL,
    "10": GateType.TEASER_FINAL,
    "launch": GateType.LAUNCH,
}
#: The phase that ships each tab's work screen; phase A marks every one unavailable.
_TAB_PHASE: dict[str, str] = {
    "1": "B",
    "2": "B",
    "3": "B",
    "4": "C",
    "5": "D",
    "6": "D",
    "7": "E",
    "8": "E",
    "9": "F",
    "10": "G",
    "launch": "F",
}
_EPISODE_TABS = ("5", "6", "7", "8", "9")
_TRACK_OF_TAB: dict[str, str] = {
    "1": "planning",
    "2": "planning",
    "3": "planning",
    "4": "planning",
    "5": "production",
    "6": "production",
    "7": "production",
    "8": "production",
    "9": "production",
    "10": "planning",
    "launch": "release",
}
#: C5 (#473): the job types that run each tab's STAGE — a tab's progress
#: aggregate covers its own stage's logical work units, never the whole
#: track's (an earlier stage's success must not lift a later tab's percent,
#: and a queued next-stage job must not reopen a closed one). Grounded in the
#: JobSpec families: Script Maker runs the research proposals, Bible the
#: season compile, Episode builder the episode scripts; Directing prepares
#: the references, I2V renders the shots, Edit assembles, variants/hooks are
#: the caption stage's outputs, the review stage runs the QA family and
#: assembles the Gate 2 package, and Launch is the publication family. Tabs
#: whose phase has not shipped (4 Character bible — C, 10 Teaser — G) carry no
#: job types: an opened stage with nothing measuring it stays indeterminate,
#: and a job type this table does not name belongs to no stage — counted
#: nowhere, never misattributed to a stage it is not.
_TAB_STAGE_JOBS: dict[str, frozenset[str]] = {
    "1": frozenset({"research.collect_and_propose"}),
    "2": frozenset({"story.compile_season"}),
    "3": frozenset({"story.write_episode"}),
    "4": frozenset(),
    "5": frozenset({"references.prepare_episode"}),
    "6": frozenset({"render.shot"}),
    "7": frozenset({"edit.assemble_episode"}),
    "8": frozenset({"edit.variants_and_hooks"}),
    "9": frozenset(
        {"qa.technical", "qa.observe", "qa.compare", "qa.plan_repairs", "review.prepare_package"}
    ),
    "10": frozenset(),
    "launch": frozenset(
        {
            "publish.schedule_release",
            "publish.submit_slot",
            "publish.poll_status",
            "publish.reconcile_slot",
            "membership.sync_catalog",
        }
    ),
}

_BLOCKING_KINDS = frozenset({"BLOCKED_RECONCILE", "BLOCKED_FAILED", "CANCELLED"})
_WAITING_KINDS = frozenset({"WAITING_QUOTA", "WAITING_PROVIDER", "WAITING_BUDGET"})
_NON_TERMINAL = ["QUEUED", "RUNNING", "WAITING_EXTERNAL"]


def _home_route(season_id: UUID, tab: str, episode_id: UUID | None) -> str:
    base = f"/ui/v3/seasons/{season_id}?tab={tab}"
    return f"{base}&episode={episode_id}" if episode_id else base


class V3ProgressProjection:
    """Compute the V3 UI's read model from current rows. Construct once."""

    def __init__(self, db: Database, budget: BudgetService) -> None:
        self.db = db  # public: the A5 routes run their scope checks on the same pool
        self._db = db
        self.budget = budget  # public: the Costs screen renders the same access-checked read
        self._budget = budget

    # --- the season view -----------------------------------------------------------------

    def season_view(
        self,
        principal: Principal,
        season_id: UUID,
        *,
        selected_episode_id: UUID | None = None,
        now: datetime | None = None,
    ) -> V3SeasonProgress:
        require_human_owner(principal)
        with self._db.transaction(readonly=True) as tx:
            require_season_access(tx, principal, season_id)
            require_workflow(tx, season_id=season_id, expected="v3")
            track = tx.fetchone(
                "SELECT planning_state, release_state, content_revision, revision, "
                "cancelled_at FROM season_tracks WHERE season_id = %s",
                (season_id,),
            )
            episodes = self._episode_rows(tx, season_id, selected_episode_id)
            waits = self._wait_rows(tx, season_id)
            open_activations = self._open_activations(tx, season_id)
            view = self._compose(
                tx,
                season_id=season_id,
                track=dict(track) if track else {},
                episodes=episodes,
                selected_episode_id=selected_episode_id,
                waits=waits,
                open_activations=open_activations,
                now=now,
            )
        return view

    # --- pieces ---------------------------------------------------------------------------

    @staticmethod
    def _episode_rows(
        tx: Any, season_id: UUID, selected_episode_id: UUID | None
    ) -> list[dict[str, Any]]:
        """Every episode of the season with its track; the selected one resolved
        (default: the first by episode_number — OQ-A3). A selected id that is not
        one of the season's episodes is NotFound (a foreign probe learns nothing)."""
        from microdrama.contracts.errors import NotFound

        rows = tx.fetchall(
            "SELECT e.id, e.episode_number, et.production_state, et.release_state, "
            "et.revision, et.content_revision, "
            "et.cancelled_at IS NOT NULL AS cancelled "
            "FROM episodes e LEFT JOIN episode_tracks et ON et.episode_id = e.id "
            "WHERE e.season_id = %s ORDER BY e.episode_number, e.id",
            (season_id,),
        )
        if selected_episode_id is not None and not any(
            str(row["id"]) == str(selected_episode_id) for row in rows
        ):
            raise NotFound(f"episode {selected_episode_id} not found")
        return [dict(row) for row in rows]

    @staticmethod
    def _wait_rows(tx: Any, season_id: UUID) -> list[WaitRow]:
        return [
            WaitRow(
                track=row["track"],
                wait_kind=row["wait_kind"],
                effective_at=row["effective_at"],
                job_id=row["job_id"],
                operation_id=row["operation_id"],
                cause=row["cause"],
                episode_id=row["episode_id"],
                extension_id=row["extension_id"],
                dismissed=row["dismissed"],
            )
            for row in tx.fetchall(
                "SELECT track, wait_kind, effective_at, job_id, operation_id, cause, "
                "episode_id, extension_id, dismissed FROM track_waits "
                "WHERE season_id = %s ORDER BY track, wait_kind, job_id, operation_id",
                (season_id,),
            )
        ]

    @staticmethod
    def _open_activations(tx: Any, season_id: UUID) -> list[dict[str, Any]]:
        """Open activations (no event yet), scoped to this season. Extension-scope
        activations are carried but never mark a tab (no extension tabs in A5)."""
        return [
            dict(row)
            for row in tx.fetchall(
                "SELECT a.id, a.gate_type, a.season_id, a.episode_id, a.extension_id, "
                "a.binding_sha256, a.opened_at FROM gate_activations a "
                "WHERE a.season_id = %s AND NOT EXISTS "
                "(SELECT 1 FROM gate_activation_events e WHERE e.activation_id = a.id) "
                "ORDER BY a.opened_at, a.id",
                (season_id,),
            )
        ]

    # --- the rule order (note §2) ------------------------------------------------------------

    def _compose(
        self,
        tx: Any,
        *,
        season_id: UUID,
        track: dict[str, Any],
        episodes: Sequence[dict[str, Any]],
        selected_episode_id: UUID | None,
        waits: Sequence[WaitRow],
        open_activations: Sequence[dict[str, Any]],
        now: datetime | None,
    ) -> V3SeasonProgress:
        selected = None
        if selected_episode_id is not None:
            selected = next(
                (row for row in episodes if str(row["id"]) == str(selected_episode_id)),
                None,
            )
        elif episodes:
            selected = episodes[0]  # OQ-A3: default to the first episode

        planning = track.get("planning_state", "IDEA")
        release = track.get("release_state", "NOT_SCHEDULED")
        scope_states: dict[str, str] = {
            "planning": planning,
            "production": (selected or {}).get("production_state") or "PLANNED",
            "release": (selected or {}).get("release_state") or release,
        }

        # per-track signals, resolved once
        track_waits = self._waits_by_track(waits, selected)
        track_running = self._running_by_track(tx, season_id, selected)
        fences = {
            "planning": int(track.get("content_revision", 0)),
            "production": int((selected or {}).get("content_revision", 0) or 0),
            "release": int(track.get("content_revision", 0)),
        }
        stage_progress = self._progress_by_stage(tx, season_id, selected, fences)

        # the current tab per track: the first tab (in order) whose done-position
        # is not yet reached
        current_of_track = self._current_tabs(scope_states, selected is not None)

        waiting_items = self._waiting_items(season_id, open_activations)
        open_by_gate = self._open_by_gate(open_activations, selected)

        tabs: list[TabVector] = []
        for tab in (*map(str, range(1, 11)), "launch"):
            state = scope_states.get(_TRACK_OF_TAB[tab], "")
            position_done = self._position_done(tab, state, selected is not None)
            is_current = tab in current_of_track
            tabs.append(
                self._tab_vector(
                    tx,
                    season_id=season_id,
                    tab=tab,
                    selected=selected,
                    position_done=position_done,
                    is_current=is_current,
                    waits=track_waits.get(_TRACK_OF_TAB[tab], []),
                    running=track_running.get(_TRACK_OF_TAB[tab], False),
                    progress=self._tab_progress(
                        tab,
                        stage_progress.get(tab, TabProgress()),
                        position_done=position_done,
                        is_current=is_current,
                    ),
                    open_activation=open_by_gate.get(_TAB_GATE[tab]) if tab in _TAB_GATE else None,
                )
            )

        return V3SeasonProgress(
            season_id=season_id,
            scope_revision=int(track.get("revision", 0)),
            content_revision=int(track.get("content_revision", 0)),
            planning_state=planning,
            release_state=release,
            tabs=tabs,
            waiting_for_you=waiting_items,
            waits=list(waits),
            budget=self._budget_state(tx, season_id),
            today_releases=self._today_releases(tx, season_id, now),
            episodes=[
                EpisodeBoardRow(
                    episode_id=row["id"],
                    episode_number=int(row["episode_number"]),
                    production_state=row["production_state"] or "PLANNED",
                    release_state=row["release_state"] or "UNSCHEDULED",
                    cancelled=bool(row["cancelled"]),
                    revision=int(row["revision"] or 0),
                    mini=self._mini_statuses(tx, season_id, row, waits, open_activations),
                )
                for row in episodes
            ],
            selected_episode_id=(selected or {}).get("id"),
        )

    @staticmethod
    def _position_done(tab: str, state: str, has_episode: bool) -> bool:
        """True when the tab's stage is complete in its track's state. Without a
        selected episode the episode tabs never complete (no episodes exist to have
        progressed); tab 10's own completion is phase G data (OQ-A2)."""
        if tab == "10":
            return False
        scope_kind, column, done_at = _TAB_DONE_AT[tab]
        if scope_kind == "episode" and not has_episode:
            return False
        order = (
            _PLANNING_ORDER
            if column == "planning"
            else _PRODUCTION_ORDER
            if column == "production"
            else _RELEASE_ORDER
        )
        if state not in order:
            return False
        return order.index(state) >= done_at

    def _current_tabs(self, scope_states: dict[str, str], has_episode: bool) -> set[str]:
        """The current tab of each track: the first tab whose done-position is not
        reached (episode tabs only when an episode is selected)."""
        current: set[str] = set()
        for track_name in ("planning", "production", "release"):
            for tab in self._tabs_of_track(track_name):
                if not self._position_done(tab, scope_states.get(track_name, ""), has_episode):
                    current.add(tab)
                    break
        return current

    @staticmethod
    def _tabs_of_track(track_name: str) -> tuple[str, ...]:
        return tuple(tab for tab, t in _TRACK_OF_TAB.items() if t == track_name)

    @staticmethod
    def _tab_progress(
        tab: str, stage_aggregate: TabProgress, *, position_done: bool, is_current: bool
    ) -> TabProgress:
        """C5 (#473): each tab shows progress for its own stage — the aggregate
        handed in covers the tab's OWN stage's logical work units, never the
        whole track's (one earlier-stage success plus one queued next-stage
        job must not make both stages show 50%). It belongs to the CURRENT tab
        (the stage in flight) and to DONE tabs (their stage closed at its
        position); an UNOPENED tab's own stage has nothing to measure yet —
        its denominator is indeterminate, never another stage's percent (one
        finished planning job must not paint 100% onto the planning tabs that
        have not opened)."""
        if position_done or is_current:
            return stage_aggregate
        return TabProgress(
            required=0,
            accepted=0,
            progress_bp=None,
            basis=f"the {_TAB_LABELS[tab]} stage has not opened; nothing of it has run",
        )

    @staticmethod
    def _waits_by_track(
        waits: Sequence[WaitRow], selected: dict[str, Any] | None
    ) -> dict[str, list[WaitRow]]:
        """Waits per track for the displayed scope: season-track waits are the
        season's own; production waits are the SELECTED episode's (per-episode
        waits never leak onto another episode's tabs)."""
        out: dict[str, list[WaitRow]] = {"planning": [], "production": [], "release": []}
        selected_id = str(selected["id"]) if selected else None
        for wait in waits:
            if wait.track == "production":
                if (
                    selected_id is not None
                    and wait.episode_id
                    and str(wait.episode_id) == selected_id
                ):
                    out["production"].append(wait)
            elif wait.track == "release" and wait.episode_id is not None:
                if selected_id is not None and str(wait.episode_id) == selected_id:
                    out["release"].append(wait)
            else:
                out[wait.track].append(wait)
        return out

    def _running_by_track(
        self, tx: Any, season_id: UUID, selected: dict[str, Any] | None
    ) -> dict[str, bool]:
        """Any non-terminal job on the displayed scope of each track: planning is
        the season's own scope (episode- and extension-less); production is the
        SELECTED episode's; release is the season's (the Launch tab)."""
        planning = bool(
            tx.fetchval(
                "SELECT 1 FROM jobs WHERE season_id = %s AND track = 'planning' "
                "AND episode_id IS NULL AND extension_id IS NULL "
                "AND status = ANY(%s) LIMIT 1",
                (season_id, _NON_TERMINAL),
            )
        )
        production = bool(
            selected
            and tx.fetchval(
                "SELECT 1 FROM jobs WHERE season_id = %s AND track = 'production' "
                "AND episode_id = %s AND status = ANY(%s) LIMIT 1",
                (season_id, selected["id"], _NON_TERMINAL),
            )
        )
        release = bool(
            tx.fetchval(
                "SELECT 1 FROM jobs WHERE season_id = %s AND track = 'release' "
                "AND status = ANY(%s) LIMIT 1",
                (season_id, _NON_TERMINAL),
            )
        )
        return {"planning": planning, "production": production, "release": release}

    def _progress_by_stage(
        self, tx: Any, season_id: UUID, selected: dict[str, Any] | None, fences: dict[str, int]
    ) -> dict[str, TabProgress]:
        """The running percent's denominator, PER TAB (C5/#473): each tab's
        distinct logical work units are those of its OWN stage (the tab's job
        types) on the displayed scope+track, accepted = those with a current
        (not fence-stale) SUCCEEDED job — the V1 projection's truth rules on
        phase-A data. Zero required is indeterminate (progress_bp None), never
        zero percent."""
        out: dict[str, TabProgress] = {}
        scopes = {
            "planning": ("AND episode_id IS NULL AND extension_id IS NULL", ()),
            "production": (
                "AND episode_id = %s",
                (selected["id"],) if selected else None,
            ),
            "release": ("", ()),
        }
        for track_name, (episode_filter, extra) in scopes.items():
            tabs = self._tabs_of_track(track_name)
            if extra is None:
                for tab in tabs:
                    out[tab] = TabProgress(
                        required=0,
                        accepted=0,
                        progress_bp=None,
                        basis=f"no episode selected: {track_name} work units unknown",
                    )
                continue
            rows = tx.fetchall(
                "SELECT logical_work_id, job_type, bool_or(status = 'SUCCEEDED') AS accepted "
                "FROM jobs WHERE season_id = %s AND track = %s "
                + episode_filter
                + " AND logical_work_id IS NOT NULL "
                "AND COALESCE((input->>'expected_content_revision')::bigint, 0) >= %s "
                "GROUP BY logical_work_id, job_type",
                (season_id, track_name, *extra, fences.get(track_name, 0)),
            )
            units_of_tab: dict[str, list[bool]] = {tab: [] for tab in tabs}
            for row in rows:
                for tab in tabs:
                    if row["job_type"] in _TAB_STAGE_JOBS[tab]:
                        units_of_tab[tab].append(bool(row["accepted"]))
                        break
            for tab in tabs:
                units = units_of_tab[tab]
                required = len(units)
                accepted = sum(1 for unit in units if unit)
                out[tab] = TabProgress(
                    required=required,
                    accepted=accepted,
                    progress_bp=min(10_000, accepted * 10_000 // required) if required else None,
                    basis=f"{required} logical work unit(s) in the {_TAB_LABELS[tab]} stage",
                )
        return out

    @staticmethod
    def _open_by_gate(
        open_activations: Sequence[dict[str, Any]], selected: dict[str, Any] | None
    ) -> dict[GateType, dict[str, Any]]:
        """Open activations keyed by gate for THIS displayed scope: episode gates
        only when the activation's episode is the selected one."""
        out: dict[GateType, dict[str, Any]] = {}
        selected_id = str(selected["id"]) if selected else None
        for activation in open_activations:
            gate = GateType(activation["gate_type"])
            if activation["episode_id"] is not None:
                if selected_id and str(activation["episode_id"]) == selected_id:
                    out[gate] = activation
                continue
            if activation["extension_id"] is not None:
                continue  # no extension tabs in A5
            out[gate] = activation
        return out

    @staticmethod
    def _waiting_items(
        season_id: UUID, open_activations: Sequence[dict[str, Any]]
    ) -> list[WaitingItem]:
        return [
            WaitingItem(
                gate=GateType(row["gate_type"]),
                season_id=season_id,
                episode_id=row["episode_id"],
                extension_id=row["extension_id"],
                activation_id=row["id"],
                binding_sha256=row["binding_sha256"],
                opened_at=row["opened_at"],
                decide_route=(
                    f"/ui/v3/seasons/{season_id}/gates/{row['gate_type']}"
                    + (f"?episode={row['episode_id']}" if row["episode_id"] else "")
                ),
            )
            for row in open_activations
        ]

    def _tab_vector(
        self,
        tx: Any,
        *,
        season_id: UUID,
        tab: str,
        selected: dict[str, Any] | None,
        position_done: bool,
        is_current: bool,
        waits: Sequence[WaitRow],
        running: bool,
        progress: TabProgress,
        open_activation: dict[str, Any] | None,
    ) -> TabVector:
        scope: str = "episode" if tab in _EPISODE_TABS else "season"
        episode_id = selected["id"] if (scope == "episode" and selected) else None
        gate = _TAB_GATE.get(tab)
        waiting = open_activation is not None

        blocking = [w for w in waits if w.wait_kind in _BLOCKING_KINDS]
        quota = [w for w in waits if w.wait_kind in _WAITING_KINDS]

        # the one rule order (note §2)
        if is_current and blocking:
            status, reason = (
                TabStatus.BLOCKED,
                f"{blocking[0].wait_kind} on the {_TRACK_OF_TAB[tab]} track",
            )
        elif waiting:
            status, reason = TabStatus.WAITING_FOR_YOU, f"{gate.value if gate else ''} is open"
        elif is_current and quota:
            status, reason = (
                TabStatus.WAITING_FOR_QUOTA,
                f"{quota[0].wait_kind} until {quota[0].effective_at or 'unknown'}",
            )
        elif is_current and running:
            status, reason = TabStatus.RUNNING, "work is in flight"
        elif gate is not None and self._effective_approve(tx, gate, season_id, episode_id):
            status, reason = TabStatus.LOCKED, f"{gate.value} approved"
        elif position_done:
            status, reason = TabStatus.DONE, "stage complete"
        else:
            status, reason = TabStatus.NOT_STARTED, None

        unavailable = (
            f"the {tab if tab != 'launch' else 'Launch'} work screen ships with phase "
            f"{_TAB_PHASE[tab]}"
        )
        action = self._primary_action(
            season_id, tab, episode_id, status, position_done, waiting, selected
        )
        return TabVector(
            tab=tab,
            label=_TAB_LABELS[tab],
            scope=scope,
            status=status,
            status_reason=reason,
            progress=progress,
            primary_action=action,
            gate=gate,
            unavailable_reason=unavailable,
            waiting_for_you=waiting,
        )

    @staticmethod
    def _effective_approve(
        tx: Any, gate: GateType, season_id: UUID, episode_id: UUID | None
    ) -> bool:
        return (
            effective_approval(tx, gate=gate, season_id=season_id, episode_id=episode_id)
            is not None
        )

    @staticmethod
    def _primary_action(
        season_id: UUID,
        tab: str,
        episode_id: UUID | None,
        status: TabStatus,
        position_done: bool,
        waiting: bool,
        selected: dict[str, Any] | None,
    ) -> TabPrimaryAction:
        """N18: exactly one primary action. A gate tab with an open activation
        offers its decision screen (the ONLY thing that advances a gate); a
        completed automatic stage offers ``Next`` navigation (never an approval);
        everything else is disabled with its reason."""
        gate = _TAB_GATE.get(tab)
        if waiting and gate is not None:
            route = f"/ui/v3/seasons/{season_id}/gates/{gate.value}"
            if gate is GateType.EPISODE_FINAL and episode_id:
                route = f"{route}?episode={episode_id}"
            return TabPrimaryAction(
                label=f"Decide {_TAB_LABELS[tab]}",
                route=route,
                enabled=True,
                disabled_reason=None,
            )
        if tab in _EPISODE_TABS and selected is None:
            return TabPrimaryAction(
                label="Next",
                route=_home_route(season_id, tab, None),
                enabled=False,
                disabled_reason="no episodes yet — STORY LOCK creates them",
            )
        if position_done and not waiting:
            order = (*map(str, range(1, 11)), "launch")
            nxt = order[order.index(tab) + 1] if tab != "launch" else "launch"
            return TabPrimaryAction(
                label="Next",
                route=_home_route(season_id, nxt, episode_id),
                enabled=True,
                disabled_reason=None,
            )
        reason = {
            TabStatus.BLOCKED: "blocked — open Recovery from the Home page",
            TabStatus.WAITING_FOR_QUOTA: "waiting for quota/provider/budget — see Waits",
            TabStatus.RUNNING: "work is running",
            TabStatus.WAITING_FOR_YOU: "open the decision screen to act",
            TabStatus.LOCKED: "this gate is approved",
        }.get(status, "not started yet")
        return TabPrimaryAction(
            label="Next",
            route=_home_route(season_id, tab, episode_id),
            enabled=False,
            disabled_reason=reason,
        )

    # --- board / budget / releases -----------------------------------------------------------

    def _mini_statuses(
        self,
        tx: Any,
        season_id: UUID,
        episode_row: dict[str, Any],
        waits: Sequence[WaitRow],
        open_activations: Sequence[dict[str, Any]],
    ) -> list[TabStatus]:
        """The board's mini-stepper: tabs 5–9 resolved for THIS episode — the same
        rule order with the production scope fixed to this episode. Waits attach to
        the episode's current production tab; completed tabs keep their done state
        and tab 9 carries the Gate 2 answers."""
        episode_id = episode_row["id"]
        production = episode_row["production_state"] or "PLANNED"
        if production not in _PRODUCTION_ORDER:
            production = "PLANNED"
        prod_waits = [w for w in waits if w.track == "production" and w.episode_id == episode_id]
        blocking = [w for w in prod_waits if w.wait_kind in _BLOCKING_KINDS]
        quota = [w for w in prod_waits if w.wait_kind in _WAITING_KINDS]
        # the shared status rules: a non-terminal job makes the episode's current
        # tab RUNNING — the board row must agree with the header, not report
        # not_started for an episode whose work is in flight
        running = bool(
            tx.fetchval(
                "SELECT 1 FROM jobs WHERE season_id = %s AND track = 'production' "
                "AND episode_id = %s AND status = ANY(%s) LIMIT 1",
                (season_id, episode_id, _NON_TERMINAL),
            )
        )
        open_final = any(
            row["gate_type"] == GateType.EPISODE_FINAL.value and row["episode_id"] == episode_id
            for row in open_activations
        )
        approved = self._effective_approve(tx, GateType.EPISODE_FINAL, season_id, episode_id)
        current_seen = False
        statuses: list[TabStatus] = []
        for tab in _EPISODE_TABS:
            _, _, done_at = _TAB_DONE_AT[tab]
            done = _PRODUCTION_ORDER.index(production) >= done_at
            is_current = not (done or current_seen)
            current_seen = current_seen or not done
            # the note §2 order, production scope fixed to this episode: tab 9's
            # gate answers rank above its done-position (locked > done)
            if is_current and blocking:
                statuses.append(TabStatus.BLOCKED)
            elif tab == "9" and open_final:
                statuses.append(TabStatus.WAITING_FOR_YOU)
            elif tab == "9" and approved:
                statuses.append(TabStatus.LOCKED)
            elif is_current and quota:
                statuses.append(TabStatus.WAITING_FOR_QUOTA)
            elif is_current and running:
                statuses.append(TabStatus.RUNNING)
            elif done:
                statuses.append(TabStatus.DONE)
            else:
                statuses.append(TabStatus.NOT_STARTED)
        return statuses

    @staticmethod
    def _budget_state(tx: Any, season_id: UUID) -> BudgetStateV3:
        from microdrama.budget.reports import season_forecast
        from microdrama.contracts.errors import NotFound

        paid_blocked = bool(
            tx.fetchval(
                "SELECT 1 FROM budget_accounts WHERE season_id = %s "
                "AND paid_dispatch_blocked LIMIT 1",
                (season_id,),
            )
        )
        # the displayed cap follows the same phase rule as season_forecast: the
        # SEASON account's effective cap once STORY LOCK created it, otherwise
        # the SEASON_SETUP account's — pre-LOCK the season's budget IS the
        # approved setup budget, and a zero cap against a committed setup
        # budget contradicts the committed and capacity figures beside it
        cap = int(
            tx.fetchval(
                "SELECT COALESCE("
                "(SELECT max(md_effective_cap(id)) FROM budget_accounts "
                "WHERE season_id = %s AND scope_kind = 'SEASON'), "
                "(SELECT max(md_effective_cap(id)) FROM budget_accounts "
                "WHERE season_id = %s AND scope_kind = 'SEASON_SETUP'), 0)",
                (season_id, season_id),
            )
            or 0
        )
        try:
            forecast = season_forecast(tx, season_id)
        except NotFound:
            # a season without budget accounts (possible only outside the command
            # path) is shown as absent, never as zero money that exists
            return BudgetStateV3(
                phase="no_accounts",
                committed_micro_usd=0,
                setup_committed_micro_usd=0,
                effective_cap_micro_usd=cap,
                forecast_micro_usd=0,
                capacity_micro_usd=0,
                paid_dispatch_blocked=paid_blocked,
            )
        return BudgetStateV3(
            phase=forecast.phase,
            committed_micro_usd=forecast.committed_micro_usd,
            setup_committed_micro_usd=forecast.setup_committed_micro_usd,
            effective_cap_micro_usd=cap,
            forecast_micro_usd=forecast.forecast_micro_usd,
            capacity_micro_usd=forecast.capacity_micro_usd,
            paid_dispatch_blocked=paid_blocked,
        )

    @staticmethod
    def _today_releases(tx: Any, season_id: UUID, now: datetime | None) -> list[ReleaseTodayRow]:
        from microdrama.core.clock import SystemClock

        day = (now or SystemClock().now()).replace(tzinfo=None)
        start = day.replace(hour=0, minute=0, second=0, microsecond=0)
        return [
            ReleaseTodayRow(
                post_id=row["id"],
                episode_id=row["episode_id"],
                platform=row["platform"],
                release_slot=row["release_slot"],
                state=row["state"],
                local_time=row["local_time"],
                iana_zone=row["iana_zone"],
                scheduled_utc=row["scheduled_utc"],
            )
            for row in tx.fetchall(
                "SELECT pp.id, pp.episode_id, pp.platform, pp.release_slot, pp.state, "
                "pp.local_time, pp.iana_zone, pp.scheduled_utc FROM platform_posts pp "
                "JOIN episodes e ON e.id = pp.episode_id WHERE e.season_id = %s "
                "AND pp.scheduled_utc >= %s AND pp.scheduled_utc < %s "
                "ORDER BY pp.scheduled_utc, pp.id",
                (season_id, start, start + timedelta(days=1)),
            )
        ]


__all__ = ["V3ProgressProjection"]

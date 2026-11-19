"""Schedule firing: due schedules become durable jobs or direct actions (T029).

``TriggerScheduler.fire`` is invoked by the deployment timer (systemd/service
loop calling ``python -m microdrama.scheduling.fire``, or the demo runner) and
is safe to call concurrently or after a crash:

- job-schedules discover their due work from durable state (seasons, episodes,
  posts, operations) and enqueue frozen job types with period-bucketed semantic
  keys — one enqueue per period per entity, ever;
- action-schedules run their sweep directly: they are the "independent timer"
  the SPEC requires, never queued behind a blocked queue (W05 render dispatch
  under the episode's owned pod lease, W05 render-op reconciliation, W12
  janitors, and W03's cadence episode creation);
- the progression is complete without any runner method (build-review F01):
  the cadence schedule creates the next approved episode, W05 dispatches the
  initial routed attempts and accepts verified outputs, W06 proposes assembly
  only for a complete accepted shot set, W07 chains technical → observation →
  comparison → repairs → package, and W09 submits due slots (one proposal
  per slot in flight), polls both SUBMITTED and PROCESSING posts, and
  proposes the reconcile job for slots whose submit went ambiguous;
- firing state (``schedule_state`` rows) only prevents busy-spinning; missing
  state can never duplicate an effect because the semantic keys dedupe.

No schedule reads a secret, checks a capability or evaluates a gate: it only
proposes work. The owning services stay the sole authority.
"""

from __future__ import annotations

import os
import platform
import re
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

from microdrama.contracts.jobs import EpisodeStepInput, SeasonStepInput
from microdrama.core.workflow import require_workflow
from microdrama.persistence.db import Tx, jsonb

#: The scheduler singleton's advisory key (A6b §3): the two-integer namespace,
#: separate from every single-bigint caller by construction ("md_s" + "ched").
SCHEDULER_LOCK_KEY = (0x6D645F73, 0x63686564)

_TICK_HOST_RE = re.compile(r"^[a-z0-9][a-z0-9._\-]{0,80}$")


def _tick_host() -> str:
    """A hostname that always satisfies the scheduler_ticks CHECK."""
    raw = (platform.node() or "unknown").lower()[:81]
    cleaned = re.sub(r"[^a-z0-9._\-]", "-", raw) or "unknown"
    if not cleaned[0].isalnum():
        cleaned = "h" + cleaned[1:]
    return cleaned[:80] if _TICK_HOST_RE.match(cleaned) else "unknown"


class _LostOwnership(Exception):
    """Raised inside a tick whose singleton ownership was lost (§3)."""


@dataclass
class FireReport:
    fired: list[str] = field(default_factory=list)
    skipped: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)
    enqueued_jobs: int = 0
    actions: dict[str, Any] = field(default_factory=dict)

    def as_dict(self) -> dict[str, Any]:
        return {
            "fired": self.fired,
            "skipped": self.skipped,
            "errors": self.errors,
            "enqueued_jobs": self.enqueued_jobs,
            "actions": self.actions,
        }


def _typed_period(period_key: str) -> int | str:
    """The watermark comparison value: bucket keys compare as integers, calendar
    keys as ISO dates (lexicographic order is date order)."""
    return int(period_key) if period_key.isdigit() else period_key


def load_watermarks(tx: Tx) -> dict[str, tuple[int | str, str, datetime]]:
    """Per trigger: (typed latest claimed period, its raw key, its fired_at).

    The durable watermark (§5 N6-8): a candidate older than the watermark never
    fires. Latest is by the typed period — the newest claimed period, with that
    row's ``fired_at`` (the cutover transfers it verbatim, so V1 elapsed
    eligibility continues from the real last firing).
    """
    rows = tx.fetchall("SELECT trigger_id, period_key, fired_at FROM scheduler_firings")
    watermarks: dict[str, tuple[int | str, str, datetime]] = {}
    for row in rows:
        typed = _typed_period(row["period_key"])
        current = watermarks.get(row["trigger_id"])
        if current is None or typed >= current[0]:
            watermarks[row["trigger_id"]] = (typed, row["period_key"], row["fired_at"])
    return watermarks


def _manifest_loader(db):
    def load(episode_id):
        from microdrama.contracts.season import ShotManifest

        with db.transaction(readonly=True) as tx:
            row = tx.fetchone(
                "SELECT body FROM shot_manifests WHERE episode_id = %s AND status = 'CURRENT'",
                (episode_id,),
            )
        if row is None:
            raise LookupError(f"no CURRENT shot manifest for episode {episode_id}")
        return ShotManifest.model_validate(row["body"])

    return load


def _accepted_render_assets(db, episode_id) -> set[str]:
    """Shot ids with at least one ACCEPTED render asset (object-key order stable)."""
    with db.transaction(readonly=True) as tx:
        rows = tx.fetchall(
            "SELECT object_key FROM assets WHERE episode_id = %s "
            "AND object_key LIKE 'renders/%%' AND state = 'ACCEPTED'",
            (episode_id,),
        )
    shots: set[str] = set()
    for row in rows:
        parts = str(row["object_key"]).split("/")
        if len(parts) >= 4:
            shots.add(parts[2])
    return shots


class TriggerScheduler:
    """Fires the due schedules of one catalog against the composed world.

    A6b §3: every invocation is one tick under the singleton advisory lock —
    ``pg_try_advisory_lock(key1, key2)`` in the two-integer namespace on a
    dedicated connection. A tick that loses the race skips immediately and
    writes nothing (OQ-3). Ownership is re-checked before each independently
    started action; loss stops new actions and the tick ends
    ``ABORTED_LOST_OWNERSHIP``. The tick row records the explicit success
    definition (N6-11): SUCCEEDED iff the tick ran to completion with no
    trigger failure and no sweep-item failure.
    """

    def __init__(self, world, catalog, *, tick_lock=None) -> None:
        self.world = world
        self.catalog = catalog
        self._tick_lock = tick_lock

    # --- public ---------------------------------------------------------------------------

    def fire(self, *, now: datetime | None = None, only: set[str] | None = None) -> FireReport:
        instant = now or self.world.fakes.clock.now()
        report = FireReport()
        lock = (
            self._tick_lock()
            if self._tick_lock is not None
            else self.world.db.try_advisory_lock(*SCHEDULER_LOCK_KEY)
        )
        with lock as ownership:
            if not ownership.acquired:
                # OQ-3: a skip writes nothing and confers no freshness.
                report.skipped.append("scheduler-lock-held")
                return report
            tick_id = self._open_tick(instant)
            try:
                # §5 one-time cutover: under the singleton, inside the first
                # tick, transfer each live schedule_state watermark verbatim.
                # Idempotent; schedule_state is never written again (OQ-1).
                self._cutover_schedule_state(tick_id)
                with self.world.db.transaction(readonly=True) as tx:
                    watermarks = load_watermarks(tx)
                last_fired = {trigger_id: wm[2] for trigger_id, wm in watermarks.items()}
                for schedule in self.catalog.due(instant, last_fired=last_fired):
                    if only is not None and schedule.schedule_id not in only:
                        continue
                    if not ownership.still_held():
                        raise _LostOwnership(schedule.schedule_id)
                    raw = self.catalog.raw_period(schedule, instant)
                    typed = _typed_period(raw)
                    watermark = watermarks.get(schedule.schedule_id)
                    if watermark is not None and typed <= watermark[0]:
                        # Already claimed this period, or older than the durable
                        # watermark (clock rollback — N6-8): nothing is due.
                        continue
                    handler = getattr(self, f"_{schedule.schedule_id.replace('-', '_')}", None)
                    if handler is None:
                        report.skipped.append(schedule.schedule_id)
                        continue
                    # One schedule's failure never kills the tick: the error is
                    # recorded (skipped, with detail) and counts against success;
                    # the next firing retries from durable state — semantic keys
                    # keep every effect single.
                    try:
                        handler(instant, report)
                    except Exception as exc:  # noqa: BLE001 - the tick must survive
                        report.skipped.append(schedule.schedule_id)
                        report.errors.append(f"{schedule.schedule_id}: {exc}")
                        continue
                    report.fired.append(schedule.schedule_id)
                    self._claim(tick_id, schedule, raw, instant)
                    watermarks[schedule.schedule_id] = (typed, raw, instant)
            except _LostOwnership as lost:
                report.errors.append(
                    f"ownership: lost before {lost.args[0]}; tick aborted, "
                    "started actions finish through their canonical recovery"
                )
                self._close_tick(tick_id, instant, "ABORTED_LOST_OWNERSHIP", report)
                return report
            except Exception as exc:  # noqa: BLE001 - the tick row records the fault
                report.errors.append(f"tick: {exc}")
                self._close_tick(tick_id, instant, "FAILED", report)
                return report
            # N6-11: SUCCEEDED iff no trigger failure, no recovery failure and
            # no sweep-item failure occurred anywhere in the tick.
            self._close_tick(tick_id, instant, "FAILED" if report.errors else "SUCCEEDED", report)
        return report

    # --- the durable period identity (§4 claim rule, §5) --------------------------------------

    #: effect modes by trigger (§4's table). The INTENTS sweeps commit their
    #: claim with their first intent row (P4); every enqueue schedule and the
    #: summary commit claim+effects in one ATOMIC transaction (P4/P7).
    _EFFECT_MODES = frozenset(
        {
            "w05-render-dispatch",
            "w05-render-poll",
            "w12-workers-janitor",
            "w12-gpu-janitor",
            "llm-reconciler",
        }
    )

    def _effect_mode(self, schedule_id: str) -> str:
        return "INTENTS" if schedule_id in self._EFFECT_MODES else "ATOMIC"

    def _period_start(self, schedule, now: datetime) -> datetime:
        from microdrama.scheduling.registry import CalendarTrigger

        trigger = schedule.interval
        if isinstance(trigger, CalendarTrigger):
            return self.catalog.calendar_period_start(
                self.catalog.raw_period(schedule, now), trigger
            )
        bucket = int(self.catalog.raw_period(schedule, now))
        return datetime.fromtimestamp(bucket * trigger.interval.total_seconds(), tz=UTC)

    def _claim(self, tick_id, schedule, raw: str, instant: datetime) -> None:
        """Insert the durable firing row (the claim rule, §4): ON CONFLICT on the
        (trigger, raw period) identity does nothing — the loser of a claim race
        skips with no effects."""
        with self.world.db.transaction() as tx:
            tx.execute(
                "INSERT INTO scheduler_firings (id, trigger_id, trigger_kind, period_key, "
                "period_start, fired_at, tick_id, effect_mode) VALUES (%s, %s, %s, %s, %s, "
                "%s, %s, %s) ON CONFLICT (trigger_id, period_key) DO NOTHING",
                (
                    uuid4(),
                    schedule.schedule_id,
                    self._trigger_kind(schedule),
                    raw,
                    self._period_start(schedule, instant),
                    instant,
                    tick_id,
                    self._effect_mode(schedule.schedule_id),
                ),
            )

    def _cutover_schedule_state(self, tick_id) -> None:
        """§5: the one-time provenance-preserving transfer of every live
        schedule_state watermark into scheduler_firings ('CUTOVER' rows,
        fired_at verbatim). The presence of any firing row for a schedule marks
        its leg done; schedule_state is read here for the last time."""
        with self.world.db.transaction() as tx:
            rows = tx.fetchall(
                "SELECT ss.schedule_id, ss.last_fired_at FROM schedule_state ss "
                "WHERE NOT EXISTS (SELECT 1 FROM scheduler_firings f "
                "WHERE f.trigger_id = ss.schedule_id)"
            )
            by_id = {s.schedule_id: s for s in self.catalog.schedules}
            for row in rows:
                schedule = by_id.get(row["schedule_id"])
                if schedule is None:
                    continue
                raw = self.catalog.raw_period(schedule, row["last_fired_at"])
                tx.execute(
                    "INSERT INTO scheduler_firings (id, trigger_id, trigger_kind, period_key, "
                    "period_start, fired_at, tick_id, effect_mode) VALUES (%s, %s, %s, %s, "
                    "%s, %s, %s, 'CUTOVER') ON CONFLICT (trigger_id, period_key) DO NOTHING",
                    (
                        uuid4(),
                        schedule.schedule_id,
                        self._trigger_kind(schedule),
                        raw,
                        self._period_start(schedule, row["last_fired_at"]),
                        row["last_fired_at"],
                        tick_id,
                    ),
                )

    def _trigger_kind(self, schedule) -> str:
        from microdrama.scheduling.registry import CalendarTrigger

        return "calendar" if isinstance(schedule.interval, CalendarTrigger) else "interval"

    # --- the tick row (§3 steps 2 and 6) ----------------------------------------------------

    def _open_tick(self, instant: datetime) -> uuid4:
        """Insert the RUNNING tick row and close orphaned RUNNING rows.

        Under the singleton, any other RUNNING row has no live holder by
        construction (N6-11): it is closed ABORTED_LOST_OWNERSHIP with an
        error entry naming it, in the same transaction as the open.
        """
        tick_id = uuid4()
        with self.world.db.transaction() as tx:
            orphans = tx.fetchall(
                "SELECT id FROM scheduler_ticks WHERE status = 'RUNNING' AND id <> %s",
                (tick_id,),
            )
            tx.execute(
                "INSERT INTO scheduler_ticks (id, started_at, host, pid, status) "
                "VALUES (%s, %s, %s, %s, 'RUNNING')",
                (tick_id, instant, _tick_host(), os.getpid()),
            )
            for row in orphans:
                tx.execute(
                    "UPDATE scheduler_ticks SET status = 'ABORTED_LOST_OWNERSHIP', "
                    "finished_at = %s, errors = errors || %s::jsonb WHERE id = %s",
                    (
                        instant,
                        jsonb([f"orphaned tick {row['id']}: no live holder under the singleton"]),
                        row["id"],
                    ),
                )
        return tick_id

    def _close_tick(self, tick_id, instant: datetime, status: str, report: FireReport) -> None:
        with self.world.db.transaction() as tx:
            tx.execute(
                "UPDATE scheduler_ticks SET status = %s, finished_at = %s, fired = %s, "
                "errors = %s, report = %s WHERE id = %s",
                (
                    status,
                    instant,
                    jsonb(report.fired),
                    jsonb(report.errors),
                    jsonb(report.as_dict()),
                    tick_id,
                ),
            )

    # --- enqueue helpers --------------------------------------------------------------------

    def _enqueue(
        self,
        job_type: str,
        payload,
        report: FireReport,
        *,
        semantic_key: str,
        episode_id=None,
        season_id=None,
    ) -> None:
        with self.world.db.transaction() as tx:
            result = self.world.jobs.enqueue(
                tx,
                job_type=job_type,
                semantic_key=semantic_key,
                payload=payload,
                episode_id=episode_id,
                season_id=season_id,
            )
        if result.created:
            report.enqueued_jobs += 1

    def _period(self, schedule_id: str, now: datetime) -> str:
        schedule = next(s for s in self.catalog.schedules if s.schedule_id == schedule_id)
        return self.catalog.period_key(schedule, now)

    # --- job schedules ------------------------------------------------------------------------

    def _w01_research(self, now: datetime, report: FireReport) -> None:
        with self.world.db.transaction(readonly=True) as tx:
            seasons = tx.fetchall(
                "SELECT id FROM seasons WHERE state = 'PROPOSED' "
                "AND workflow_version = 'v1' ORDER BY created_at"
            )
        for season in seasons:
            self._enqueue(
                "research.collect_and_propose",
                SeasonStepInput(season_id=season["id"], trigger="scheduled"),
                report,
                semantic_key=f"{self._period('w01-research', now)}:{season['id']}",
                season_id=season["id"],
            )

    def _w02_compile_backstop(self, now: datetime, report: FireReport) -> None:
        with self.world.db.transaction(readonly=True) as tx:
            seasons = tx.fetchall(
                "SELECT s.id, s.approved_scope_version FROM seasons s "
                "WHERE s.state = 'SEASON_APPROVED' AND s.workflow_version = 'v1' "
                "AND NOT EXISTS ("
                "  SELECT 1 FROM canon_versions c WHERE c.season_id = s.id AND c.kind = 'PLANNED')"
            )
        for season in seasons:
            self._enqueue(
                "story.compile_season",
                SeasonStepInput(season_id=season["id"], trigger="backstop"),
                report,
                semantic_key=f"{self._period('w02-compile-backstop', now)}:{season['id']}",
                season_id=season["id"],
            )

    def _w03_episode_cadence(self, now: datetime, report: FireReport) -> None:
        """Create the next PLANNED episode inside the approved scope's count.

        F01: episode creation is cadence configuration, so the cadence schedule
        owns it — the same insert the integrator performed by hand (approved
        scope hash bound, sequential number), idempotent through the
        (season, episode_number) uniqueness the schema enforces.
        """
        from microdrama.contracts.season import SeasonScope
        from microdrama.persistence.db import insert_row

        with self.world.db.transaction(readonly=True) as tx:
            seasons = tx.fetchall(
                "SELECT s.id, s.approved_scope_hash, p.scope FROM seasons s "
                "JOIN season_proposals p ON p.season_id = s.id AND p.status = 'APPROVED' "
                "WHERE s.state = 'SEASON_APPROVED' AND s.workflow_version = 'v1' "
                "ORDER BY s.created_at"
            )
        created = 0
        for season in seasons:
            scope = SeasonScope.model_validate(season["scope"])
            with self.world.db.transaction() as tx:
                require_workflow(tx, season_id=season["id"], expected="v1")  # A1 §7 insert
                count = int(
                    tx.fetchval(
                        "SELECT count(*) FROM episodes WHERE season_id = %s", (season["id"],)
                    )
                    or 0
                )
                if count >= scope.expected_episode_count:
                    continue
                insert_row(
                    tx,
                    "episodes",
                    {
                        "id": uuid4(),
                        "season_id": season["id"],
                        "episode_number": count + 1,
                        "state": "PLANNED",
                        "approved_scope_hash": season["approved_scope_hash"],
                    },
                )
                created += 1
        report.actions["w03-cadence"] = {"episodes_created": created}

    def _w03_write(self, now: datetime, report: FireReport) -> None:
        with self.world.db.transaction(readonly=True) as tx:
            episodes = tx.fetchall(
                "SELECT e.id FROM episodes e JOIN seasons s ON s.id = e.season_id "
                "WHERE e.state = 'PLANNED' AND s.state = 'SEASON_APPROVED' "
                "AND s.workflow_version = 'v1' "
                "AND EXISTS (SELECT 1 FROM canon_versions c "
                "  WHERE c.season_id = s.id AND c.kind = 'PLANNED') "
                # IMP-01: later episodes wait for the episode-one identity lock —
                # proposing them earlier only produces typed refusals.
                "AND (e.episode_number = 1 OR e.identity_lock_id IS NOT NULL) "
                "AND e.id NOT IN (SELECT episode_id FROM scripts WHERE status = 'CURRENT')"
            )
        for episode in episodes:
            self._enqueue(
                "story.write_episode",
                EpisodeStepInput(episode_id=episode["id"], trigger="cadence"),
                report,
                semantic_key=f"{self._period('w03-write', now)}:{episode['id']}",
                episode_id=episode["id"],
            )

    def _w04_references(self, now: datetime, report: FireReport) -> None:
        with self.world.db.transaction(readonly=True) as tx:
            episodes = tx.fetchall(
                "SELECT e.id FROM episodes e JOIN seasons sn ON sn.id = e.season_id "
                "WHERE e.state IN ('SCRIPTING', 'REFERENCES') "
                "AND sn.workflow_version = 'v1' "
                "AND EXISTS (SELECT 1 FROM scripts s WHERE s.episode_id = e.id "
                "  AND s.status = 'CURRENT')"
            )
        for episode in episodes:
            self._enqueue(
                "references.prepare_episode",
                EpisodeStepInput(episode_id=episode["id"], trigger="scheduled"),
                report,
                semantic_key=f"{self._period('w04-references', now)}:{episode['id']}",
                episode_id=episode["id"],
            )

    def _w06_edit(self, now: datetime, report: FireReport) -> None:
        """Assemble ONLY episodes whose accepted shot set is complete (F01).

        Proposing assembly before every manifest shot has an ACCEPTED render
        produced premature assemblies from partial media; completeness is
        established against the CURRENT manifest before the job is proposed.
        """
        from microdrama.contracts.season import ShotManifest

        with self.world.db.transaction(readonly=True) as tx:
            candidates = tx.fetchall(
                "SELECT e.id FROM episodes e JOIN seasons sn ON sn.id = e.season_id "
                "WHERE e.state = 'RENDERING' AND sn.workflow_version = 'v1' "
                "AND NOT EXISTS ("
                "  SELECT 1 FROM edit_manifests m WHERE m.episode_id = e.id "
                "  AND m.variant_key = 'main')"
            )
        assemble = []
        for row in candidates:
            with self.world.db.transaction(readonly=True) as tx:
                manifest_row = tx.fetchone(
                    "SELECT body FROM shot_manifests WHERE episode_id = %s AND status = 'CURRENT'",
                    (row["id"],),
                )
            if manifest_row is None:
                continue
            manifest = ShotManifest.model_validate(manifest_row["body"])
            if {shot.shot_id for shot in manifest.shots} <= _accepted_render_assets(
                self.world.db, row["id"]
            ):
                assemble.append(row)
        with self.world.db.transaction(readonly=True) as tx:
            variants = tx.fetchall(
                "SELECT e.id FROM episodes e JOIN seasons sn ON sn.id = e.season_id "
                "WHERE e.state = 'AI_REVIEW' AND sn.workflow_version = 'v1' AND EXISTS ("
                "  SELECT 1 FROM edit_manifests m WHERE m.episode_id = e.id "
                "  AND m.variant_key = 'main' AND m.output_asset_id IS NOT NULL)"
                " AND NOT EXISTS (SELECT 1 FROM edit_manifests m2 "
                "  WHERE m2.episode_id = e.id AND m2.variant_key <> 'main')"
            )
        for episode in assemble:
            self._enqueue(
                "edit.assemble_episode",
                EpisodeStepInput(episode_id=episode["id"], trigger="scheduled"),
                report,
                semantic_key=f"{self._period('w06-edit', now)}:a:{episode['id']}",
                episode_id=episode["id"],
            )
        for episode in variants:
            self._enqueue(
                "edit.variants_and_hooks",
                EpisodeStepInput(episode_id=episode["id"], trigger="scheduled"),
                report,
                semantic_key=f"{self._period('w06-edit', now)}:v:{episode['id']}",
                episode_id=episode["id"],
            )

    def _w07_qa(self, now: datetime, report: FireReport) -> None:
        """The full QA continuation: technical → observe → compare → repairs → package.

        F01: each stage discovers its own due work from durable state and
        enqueues the frozen job type with a period-bucketed key — no runner
        method supplies the progression. Media changes (new assets from any
        lane, repairs included) re-run the technical pass, so a repaired episode
        re-collects its evidence before a new package is sealed.
        """
        period = self._period("w07-qa", now)
        # --- Pass 0: technical QA on changed media --------------------------------------
        with self.world.db.transaction(readonly=True) as tx:
            technical = tx.fetchall(
                "SELECT e.id, "
                "(SELECT max(a.created_at) FROM assets a WHERE a.episode_id = e.id) AS media_at "
                "FROM episodes e JOIN seasons sn ON sn.id = e.season_id "
                "WHERE e.state = 'AI_REVIEW' AND sn.workflow_version = 'v1' AND EXISTS ("
                "  SELECT 1 FROM edit_manifests m WHERE m.episode_id = e.id "
                "  AND m.variant_key = 'main' AND m.output_asset_id IS NOT NULL) "
                "AND NOT EXISTS ("
                "  SELECT 1 FROM jobs j WHERE j.episode_id = e.id "
                "  AND j.job_type = 'qa.technical' AND j.status = 'SUCCEEDED' "
                "  AND j.updated_at >= (SELECT max(a.created_at) FROM assets a "
                "    WHERE a.episode_id = e.id))"
            )
        for episode in technical:
            self._enqueue(
                "qa.technical",
                EpisodeStepInput(episode_id=episode["id"], trigger="scheduled"),
                report,
                semantic_key=f"{period}:tech:{episode['id']}",
                episode_id=episode["id"],
            )

        # --- Pass A: observation of the CURRENT master ----------------------------------
        with self.world.db.transaction(readonly=True) as tx:
            observe = tx.fetchall(
                "SELECT e.id, m.output_asset_id FROM episodes e "
                "JOIN seasons sn ON sn.id = e.season_id "
                "JOIN LATERAL (SELECT m2.output_asset_id FROM edit_manifests m2 "
                "  WHERE m2.episode_id = e.id AND m2.variant_key = 'main' "
                "  AND m2.output_asset_id IS NOT NULL "
                "  ORDER BY m2.version DESC LIMIT 1) m ON true "
                "WHERE e.state = 'AI_REVIEW' AND sn.workflow_version = 'v1' "
                "AND EXISTS (SELECT 1 FROM jobs j WHERE j.episode_id = e.id "
                "  AND j.job_type = 'qa.technical' AND j.status = 'SUCCEEDED')"
            )
        for episode in observe:
            asset = None
            with self.world.db.transaction(readonly=True) as tx:
                asset = tx.fetchone(
                    "SELECT sha256, descriptor FROM assets WHERE id = %s",
                    (episode["output_asset_id"],),
                )
            if asset is None:
                continue
            with self.world.db.transaction(readonly=True) as tx:
                observed = tx.fetchval(
                    "SELECT id FROM qa_observations WHERE episode_id = %s "
                    "AND media_sha256 ? %s LIMIT 1",
                    (episode["id"], asset["sha256"]),
                )
            if observed is not None:
                continue
            request = self._observation_request(episode["id"], episode["output_asset_id"], asset)
            self._enqueue(
                "qa.observe",
                request,
                report,
                semantic_key=f"{period}:obs:{episode['id']}",
                episode_id=episode["id"],
            )

        # --- Pass B: comparison of the latest observation -------------------------------
        with self.world.db.transaction(readonly=True) as tx:
            compare = tx.fetchall(
                "SELECT e.id, o.id AS observation_id, o.report_sha256 FROM episodes e "
                "JOIN seasons sn ON sn.id = e.season_id "
                "JOIN LATERAL (SELECT o2.id, o2.report_sha256 FROM qa_observations o2 "
                "  WHERE o2.episode_id = e.id ORDER BY o2.frozen_at DESC LIMIT 1) o ON true "
                "WHERE e.state = 'AI_REVIEW' AND sn.workflow_version = 'v1' AND NOT EXISTS ("
                "  SELECT 1 FROM qa_findings f WHERE f.observation_id = o.id)"
            )
        for episode in compare:
            request = self._comparison_request(
                episode["id"], episode["observation_id"], episode["report_sha256"]
            )
            if request is None:
                continue
            self._enqueue(
                "qa.compare",
                request,
                report,
                semantic_key=f"{period}:cmp:{episode['observation_id']}",
                episode_id=episode["id"],
            )

        # --- Repairs: the latest cycle's REPAIRABLE findings, once per cycle -------------
        with self.world.db.transaction(readonly=True) as tx:
            repairable = tx.fetchall(
                "SELECT e.id, (SELECT max(f.qa_cycle) FROM qa_findings f "
                "  WHERE f.episode_id = e.id) AS cycle FROM episodes e "
                "JOIN seasons sn ON sn.id = e.season_id "
                "WHERE sn.workflow_version = 'v1' "
                "AND e.state IN ('SCRIPTING', 'REFERENCES', 'RENDERING', 'ASSEMBLING', "
                "  'AI_REVIEW', 'AWAITING_FINAL_REVIEW') "
                "AND EXISTS (SELECT 1 FROM qa_findings f WHERE f.episode_id = e.id "
                "  AND f.outcome = 'REPAIRABLE' AND f.resolution = 'OPEN')"
            )
        for episode in repairable:
            with self.world.db.transaction(readonly=True) as tx:
                planned = tx.fetchone(
                    "SELECT id FROM repair_plans WHERE episode_id = %s "
                    "AND trigger = 'QA_FINDING' AND qa_cycle = %s "
                    "AND status IN ('PLANNED', 'RESERVED', 'EXECUTING')",
                    (episode["id"], episode["cycle"]),
                )
            if planned is not None:
                continue
            self._enqueue(
                "qa.plan_repairs",
                EpisodeStepInput(episode_id=episode["id"], trigger="scheduled"),
                report,
                semantic_key=f"{period}:rep:{episode['id']}:{episode['cycle']}",
                episode_id=episode["id"],
            )

        # --- Package: clean evidence, one open package at a time -------------------------
        with self.world.db.transaction(readonly=True) as tx:
            packaged = tx.fetchall(
                "SELECT e.id FROM episodes e JOIN seasons sn ON sn.id = e.season_id "
                "WHERE e.state = 'AI_REVIEW' AND sn.workflow_version = 'v1' AND EXISTS ("
                "  SELECT 1 FROM edit_manifests m WHERE m.episode_id = e.id "
                "  AND m.variant_key = 'main' AND m.output_asset_id IS NOT NULL) "
                "AND NOT EXISTS (SELECT 1 FROM qa_findings f WHERE f.episode_id = e.id "
                "  AND f.resolution = 'OPEN' AND (f.outcome IN ('REPAIRABLE', 'BLOCKED') "
                "    OR f.severity = 'CRITICAL')) "
                # MD-010: no package before the comparison pass has produced its
                # findings for this media (a PASS row counts — the point is that
                # Pass A and Pass B both ran).
                "AND EXISTS (SELECT 1 FROM qa_findings f2 WHERE f2.episode_id = e.id) "
                "AND NOT EXISTS (SELECT 1 FROM release_packages p WHERE p.episode_id = e.id "
                "  AND p.status IN ('DRAFT', 'READY', 'BLOCKED')) "
                "AND NOT EXISTS (SELECT 1 FROM jobs j WHERE j.episode_id = e.id "
                "  AND j.job_type = 'review.prepare_package' AND j.status IN "
                "  ('QUEUED', 'RUNNING', 'RETRY_WAIT', 'WAITING_EXTERNAL'))"
            )
        for episode in packaged:
            self._enqueue(
                "review.prepare_package",
                EpisodeStepInput(episode_id=episode["id"], trigger="scheduled"),
                report,
                semantic_key=f"{period}:pkg:{episode['id']}",
                episode_id=episode["id"],
            )

    @staticmethod
    def _observation_request(episode_id, asset_id, asset_row):
        from uuid import uuid4

        from microdrama.contracts.qa import (
            MediaUnderReview,
            NeutralQuestion,
            ObservationRequest,
        )

        duration = (asset_row["descriptor"] or {}).get("media", {}).get("duration_ms", 0)
        return ObservationRequest(
            request_id=uuid4(),
            episode_id=episode_id,
            media=[
                MediaUnderReview(
                    asset_id=asset_id, asset_sha256=asset_row["sha256"], duration_ms=duration
                )
            ],
            questions=[
                NeutralQuestion(question_id="q1", text="What is visibly present in the frame?")
            ],
        )

    def _comparison_request(self, episode_id, observation_id, report_sha256):
        from uuid import uuid4

        from microdrama.contracts.qa import ComparisonRequest

        with self.world.db.transaction(readonly=True) as tx:
            script = tx.fetchone(
                "SELECT id, version, body_hash FROM scripts WHERE episode_id = %s "
                "AND status = 'CURRENT'",
                (episode_id,),
            )
            canon = tx.fetchone(
                "SELECT version, facts_hash FROM canon_versions WHERE season_id = "
                "(SELECT season_id FROM episodes WHERE id = %s) AND kind = 'PLANNED' "
                "ORDER BY version DESC LIMIT 1",
                (episode_id,),
            )
        if script is None or canon is None:
            return None
        return ComparisonRequest(
            request_id=uuid4(),
            episode_id=episode_id,
            observation_report_id=observation_id,
            observation_report_sha256=report_sha256,
            script_id=script["id"],
            script_version=script["version"],
            script_sha256=script["body_hash"],
            canon_version=canon["version"],
            canon_sha256=canon["facts_hash"],
        )

    def _w09_publish_submit(self, now: datetime, report: FireReport) -> None:
        """Submit due SCHEDULED slots through the ordinary command path (F01).

        Discovery only: a slot is due when its scheduled instant passed and its
        dependency slots (if any) are verified; the publishing service remains
        the sole authority over capability, disclosure and idempotency.
        """
        from microdrama.publishing import metadata as metadata_versions
        from microdrama.publishing.commands import publication_command_for_post

        period = self._period("w09-publish-submit", now)
        with self.world.db.transaction(readonly=True) as tx:
            # One submit proposal per slot at a time: while a submit job is
            # still pending, a later period must not stack a second one under
            # a fresh period key — the stale sibling would execute against the
            # slot the first job already moved (HELD, PROCESSING, RETRY_WAIT)
            # and die on Conflict. Discovery dedupe only, the same guard the
            # W07 package stage uses; the service stays the sole authority.
            posts = tx.fetchall(
                "SELECT p.* FROM platform_posts p "
                "JOIN episodes pe ON pe.id = p.episode_id "
                "JOIN seasons ps ON ps.id = pe.season_id AND ps.workflow_version = 'v1' "
                "LEFT JOIN provider_operations po ON po.id = p.provider_operation_id "
                "WHERE (p.state = 'SCHEDULED' OR (p.state = 'SUBMITTED' "
                "  AND p.external_id IS NULL AND po.state = 'PENDING_SUBMIT' "
                "  AND p.attempt > 1)) AND p.scheduled_utc <= %s "
                # The payload's slot key has no serialized dedupe_key (it is a
                # computed hash); the identity fields the posts table itself
                # treats as unique identify the slot's submit jobs instead.
                "AND NOT EXISTS (SELECT 1 FROM jobs j "
                "  WHERE j.job_type = 'publish.submit_slot' "
                "  AND j.input -> 'slot' ->> 'episode_id' = p.episode_id::text "
                "  AND j.input -> 'slot' ->> 'platform' = p.platform "
                "  AND j.input -> 'slot' ->> 'account_ref' = p.account_ref "
                "  AND j.input -> 'slot' ->> 'release_slot' = p.release_slot "
                "  AND j.status IN ('QUEUED', 'RUNNING', 'RETRY_WAIT', 'WAITING_EXTERNAL')) "
                "ORDER BY p.scheduled_utc",
                (now,),
            )
        submitted = held = 0
        for post in posts:
            deps = post["depends_on"] or []
            if deps:
                with self.world.db.transaction(readonly=True) as tx:
                    verified = {
                        row["dedupe_key"]
                        for row in tx.fetchall(
                            "SELECT dedupe_key FROM platform_posts WHERE episode_id = %s "
                            "AND state = 'PUBLISHED_VERIFIED'",
                            (post["episode_id"],),
                        )
                    }
                if not set(deps) <= verified:
                    held += 1
                    continue
            allow_mock = bool(
                getattr(getattr(self.world, "settings", None), "is_offline_mock", False)
            )
            with self.world.db.transaction(readonly=True) as tx:
                package = tx.fetchone(
                    "SELECT id, body FROM release_packages WHERE id = %s AND status = 'APPROVED'",
                    (post["release_package_id"],),
                )
                current_metadata = metadata_versions.current_metadata(tx, post["id"])
                binding = (
                    (None, None)
                    if allow_mock
                    else metadata_versions.approved_live_binding(
                        tx, post=dict(post), approval_event_id=post["approval_event_id"]
                    )
                )
            if package is None:
                continue
            command = publication_command_for_post(
                None,
                post=dict(post),
                package_body=package["body"],
                approval_event_id=post["approval_event_id"],
                metadata=current_metadata[1] if current_metadata else None,
                metadata_version_id=current_metadata[0] if current_metadata else None,
                allow_mock_metadata=allow_mock,
                release_manifest=binding[0],
                approved_slot_metadata=binding[1],
            )
            self._enqueue(
                "publish.submit_slot",
                command,
                report,
                semantic_key=f"{period}:{post['id']}",
                episode_id=post["episode_id"],
            )
            submitted += 1
        report.actions["w09-submit"] = {"proposed": submitted, "waiting_deps": held}

    def _w09_publish_poll(self, now: datetime, report: FireReport) -> None:
        from microdrama.contracts.jobs import PlatformPostRef

        with self.world.db.transaction(readonly=True) as tx:
            # F01: an adapter may return PROCESSING directly at submission; that
            # row needs a poll job exactly like a SUBMITTED one. A slot without
            # an external id cannot be polled — its ambiguity is reconcile work.
            posts = tx.fetchall(
                "SELECT p.id FROM platform_posts p "
                "JOIN episodes pe ON pe.id = p.episode_id "
                "JOIN seasons ps ON ps.id = pe.season_id AND ps.workflow_version = 'v1' "
                "WHERE p.state IN ('SUBMITTED', 'PROCESSING') "
                "AND p.external_id IS NOT NULL AND p.updated_at <= %s ORDER BY p.updated_at",
                (now,),
            )
            # F01: an ambiguous submit (crash between sent and recorded, an
            # adapter timeout) parks its slot with the operation UNKNOWN or
            # past its deadline. The scheduler proposes the ordinary
            # reconcile job so the publication lane clears its own
            # ambiguity; the service re-checks due-ness under the slot lock,
            # and discovery stays single-flight per slot.
            ambiguous = tx.fetchall(
                "SELECT p.id FROM platform_posts p "
                "JOIN episodes pe ON pe.id = p.episode_id "
                "JOIN seasons ps ON ps.id = pe.season_id AND ps.workflow_version = 'v1' "
                "JOIN provider_operations po ON po.id = p.provider_operation_id "
                "WHERE (p.state = 'NEEDS_RECONCILIATION' "
                "  OR (p.state IN ('SUBMITTED', 'PROCESSING') AND p.external_id IS NULL)) "
                "AND (po.state = 'UNKNOWN' OR (po.state IN ('PENDING_SUBMIT', 'SUBMITTED', "
                "  'RUNNING') AND po.deadline_at <= %s)) "
                "AND NOT EXISTS (SELECT 1 FROM jobs j "
                "  WHERE j.job_type = 'publish.reconcile_slot' "
                "  AND j.input ->> 'platform_post_id' = p.id::text "
                "  AND j.status IN ('QUEUED', 'RUNNING', 'RETRY_WAIT', 'WAITING_EXTERNAL')) "
                "ORDER BY po.created_at",
                (now,),
            )
        for post in posts:
            self._enqueue(
                "publish.poll_status",
                PlatformPostRef(platform_post_id=post["id"]),
                report,
                semantic_key=f"{self._period('w09-publish-poll', now)}:{post['id']}",
            )
        for post in ambiguous:
            self._enqueue(
                "publish.reconcile_slot",
                PlatformPostRef(platform_post_id=post["id"]),
                report,
                semantic_key=f"{self._period('w09-publish-poll', now)}:rec:{post['id']}",
            )

    def _w11_analytics(self, now: datetime, report: FireReport) -> None:
        from microdrama.contracts.jobs import MetricWindowInput

        with self.world.db.transaction(readonly=True) as tx:
            verified = tx.fetchall(
                "SELECT p.id FROM platform_posts p "
                "JOIN episodes pe ON pe.id = p.episode_id "
                "JOIN seasons ps ON ps.id = pe.season_id AND ps.workflow_version = 'v1' "
                "WHERE p.state = 'PUBLISHED_VERIFIED'"
            )
        for row in verified:
            for window in self.world.analytics.due_windows(row["id"]):
                self._enqueue(
                    "analytics.snapshot",
                    MetricWindowInput(platform_post_id=row["id"], window=window.window),
                    report,
                    semantic_key=(
                        f"{self._period('w11-analytics', now)}:{row['id']}:{window.window.value}"
                    ),
                )

    # --- action schedules (never queued) --------------------------------------------------------

    def _w05_render_dispatch(self, now: datetime, report: FireReport) -> None:
        """Dispatch the initial routed attempts for un-dispatched manifest shots (F01).

        An episode entering RENDERING gets its pod lease first (claim + ensure:
        an OWNED pod exists before any paid dispatch), then every shot without a
        render.shot attempt dispatches through the ordinary router — the same
        reserve→request→job→submit path the repair lane uses. The lease is
        released by the existing stop-for-human-wait before Gate 2, so an owned
        pod demonstrably existed during rendering.
        """
        from microdrama.contracts.season import ShotManifest
        from microdrama.rendering.leases import PodLeaseClaimRequest
        from microdrama.rendering.routing import RouterShotDispatch

        dispatch_port = RouterShotDispatch(
            self.world.db,
            self.world.comfy,
            self.world.jobs,
            self.world.router,
            self.world.catalog,
            manifest_for=_manifest_loader(self.world.db),
            bindings_for=self.world.references.render_request_bindings,
        )
        with self.world.db.transaction(readonly=True) as tx:
            episodes = tx.fetchall(
                "SELECT e.id, e.episode_number FROM episodes e "
                "JOIN seasons s ON s.id = e.season_id AND s.workflow_version = 'v1' "
                "WHERE e.state = 'RENDERING' ORDER BY e.episode_number"
            )
        dispatched = leases = 0
        for episode in episodes:
            manifest_row = None
            with self.world.db.transaction(readonly=True) as tx:
                manifest_row = tx.fetchone(
                    "SELECT body FROM shot_manifests WHERE episode_id = %s AND status = 'CURRENT'",
                    (episode["id"],),
                )
            if manifest_row is None:
                continue
            manifest = ShotManifest.model_validate(manifest_row["body"])
            pending = []
            for shot in manifest.shots:
                used = dispatch_port.attempts_used(
                    episode_number=int(episode["episode_number"]), shot_id=shot.shot_id
                )
                if used == 0:
                    pending.append(shot)
            if not pending:
                continue
            # The owned pod precedes every dispatch (pilot rule: one episode owns
            # the GPU window). Claim is idempotent per semantic key.
            handle = self.world.leases.claim(
                PodLeaseClaimRequest(
                    episode_id=episode["id"],
                    semantic_key=f"pod.lease:{episode['id']}:render",
                    gpu_type="FAKE-GPU-24GB",
                    host_ram_gb=32,
                )
            )
            self.world.leases.ensure_pod(handle.lease.lease_id)
            leases += 1
            for shot in pending:
                used = dispatch_port.attempts_used(
                    episode_number=int(episode["episode_number"]), shot_id=shot.shot_id
                )
                dispatch_port.dispatch_repair(
                    episode_id=episode["id"],
                    episode_number=int(episode["episode_number"]),
                    shot_id=shot.shot_id,
                    attempt_number=used + 1,
                )
                dispatched += 1
        report.actions["w05-dispatch"] = {"shots": dispatched, "leases": leases}

    def _w05_render_poll(self, now: datetime, report: FireReport) -> None:
        """Reconcile stale in-flight render operations (submit/poll/recover, T013)."""
        from microdrama.contracts.enums import PrincipalKind, ProviderOperationState
        from microdrama.contracts.principals import Principal

        monitor = Principal(principal_id="svc:schedule-render", kind=PrincipalKind.SCHEDULER)
        from microdrama.contracts.enums import AssetState
        from microdrama.persistence.assets import asset_revision, set_asset_state

        with self.world.db.transaction(readonly=True) as tx:
            # F01: filter by the job type that owns the operation, never by a
            # provider string — the composed fake persists 'fake-comfy', which
            # the old 'comfy' filter silently missed.
            stale = tx.fetchall(
                "SELECT po.id, po.job_id FROM provider_operations po "
                "WHERE po.state IN ('PENDING_SUBMIT', 'SUBMITTED', 'RUNNING') "
                "AND EXISTS (SELECT 1 FROM jobs j WHERE j.id = po.job_id "
                "  AND j.job_type = 'render.shot' "
                "  AND EXISTS (SELECT 1 FROM seasons s2 WHERE s2.id = COALESCE("
                "    j.season_id, (SELECT e2.season_id FROM episodes e2 "
                "      WHERE e2.id = j.episode_id)) "
                "    AND s2.workflow_version = 'v1')) "
                "AND po.updated_at <= %s ORDER BY po.created_at",
                (now,),
            )
        polled = resolved = accepted = 0
        for operation in stale:
            try:
                status = self.world.comfy.poll(operation["id"])
            except Exception:  # noqa: BLE001 - ambiguous outcomes need reconcile, not death
                continue
            polled += 1
            if status.state is ProviderOperationState.SUCCEEDED and operation["job_id"]:
                for asset in status.assets:
                    with self.world.db.transaction() as tx:
                        set_asset_state(
                            tx,
                            asset.asset_id,
                            AssetState.ACCEPTED,
                            expected_revision=asset_revision(tx, asset.asset_id),
                        )
                    accepted += 1
                self.world.jobs.resolve_reconciliation(
                    operation["job_id"],
                    actor=monitor,
                    resolution="SUCCEEDED",
                    evidence=f"scheduled poll: operation {operation['id']} succeeded",
                    now=now,
                )
                resolved += 1
        report.actions["w05"] = {
            "polled": polled,
            "resolved": resolved,
            "assets_accepted": accepted,
        }

    def _w12_workers_janitor(self, now: datetime, report: FireReport) -> None:
        sweep = self.world.workers_janitor.sweep(now=now)
        report.actions["w12-workers"] = {
            "steps": len(sweep.steps),
            "failures": len(sweep.failures),
        }

    def _w12_gpu_janitor(self, now: datetime, report: FireReport) -> None:
        sweep = self.world.gpu_janitor.sweep()
        report.actions["w12-gpu"] = {
            "stopped_pods": len(sweep.stopped_pods),
            "orphan_pods": len(sweep.orphan_pods),
            "failures": len(sweep.failures),
        }

    def _llm_reconciler(self, now: datetime, report: FireReport) -> None:
        """The two-minute LLM reconciliation trigger (A6b §4; A0 §5.3, N6-6).

        Runs ``LlmReconciler.reconcile_due()`` under A0's audited own-worker
        contract (RESUME under its own identity and lease; in-flight operations
        never requeued; UNKNOWN left to the operator) with A3's fence on
        adoption. The intent row and the per-action ownership checks arrive with
        P5; until the composed world carries a reconciler the trigger claims its
        bucket and records that the sweep is not composed.
        """
        reconciler = getattr(self.world, "llm_reconciler", None)
        if reconciler is None:
            report.actions["llm-reconciler"] = {"composed": False}
            return
        actions = reconciler.reconcile_due()
        report.actions["llm-reconciler"] = {
            "actions": [
                {
                    "job_id": str(a.job_id),
                    "invocation_id": a.invocation_id,
                    "action": a.action,
                }
                for a in actions
            ]
        }

    def _v3_daily_summary(self, now: datetime, report: FireReport) -> None:
        """The 09:00 Bangkok daily summary (A6b §4-§5; A-T14 e).

        P7 replaces this interim body with the real emission: one firing
        transaction claiming the period and appending ``summary.daily`` (plus
        ``buffer.low`` / ``slo.below`` while breaching) on the same caller
        transaction, per the A6a payload pin (OQ-5). Until the pin is recorded,
        the trigger only claims its period so the calendar identity is durable.
        """
        report.actions["v3-summary"] = {"emission": "pending the A6a pin (OQ-5)"}


__all__ = ["FireReport", "SCHEDULER_LOCK_KEY", "TriggerScheduler", "load_watermarks"]

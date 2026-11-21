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
from datetime import UTC, datetime, timedelta
from datetime import date as _date_mod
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


class _TerminalRecovery(Exception):
    """A recovery/sweep failure an operator must decide (§4 TERMINAL: e.g. an
    UNKNOWN provider operation). Retryable failures use any other exception."""


#: A0's boundary table via the note's §4 llm_reconcile row: UNKNOWN/vanished
#: gateway work and an invocation nobody can name are TERMINAL (operator-owned);
#: an unreachable gateway is RETRYABLE (no change, the next period re-finds it).
#: None of them may ever be completed away — each is an unresolved outcome.
_LLM_TERMINAL_OUTCOMES = ("UNKNOWN_OPERATOR", "VANISHED_UNKNOWN", "SKIPPED_NO_EXTERNAL_ID")
_LLM_RETRYABLE_OUTCOMES = ("UNREACHABLE",)
_LLM_UNRESOLVED_OUTCOMES = _LLM_TERMINAL_OUTCOMES + _LLM_RETRYABLE_OUTCOMES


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
        # The live tick's ownership handle (set for the duration of one fire()
        # call — the singleton serialises ticks per scheduler instance). §3: the
        # INTENTS sweeps check it before each independently started action.
        self._ownership = None

    def _check_ownership(self, what: str) -> None:
        """§3 N6-1: before each independently started action inside a sweep.
        Loss raises _LostOwnership — nothing new starts; the started operation
        finishes only through its canonical recovery."""
        if self._ownership is None or not self._ownership.still_held():
            raise _LostOwnership(what)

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
            self._ownership = ownership
            tick_id = self._open_tick(instant)
            try:
                # §5 one-time cutover: under the singleton, inside the first
                # tick, transfer each live schedule_state watermark verbatim.
                # Idempotent; schedule_state is never written again (OQ-1).
                self._cutover_schedule_state(tick_id)
                with self.world.db.transaction(readonly=True) as tx:
                    watermarks = load_watermarks(tx)
                # §3 step 4 — the bounded recovery pass (N6R2-2): resolve
                # unfinished obligations independently of eligibility/claims.
                self._recovery_pass(tick_id, instant, report, ownership)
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
                    # the next firing retries from durable state — the durable
                    # period claim and the semantic keys keep every effect single.
                    try:
                        fired_now = handler(tick_id, raw, instant, report)
                    except _LostOwnership:
                        # loss of the singleton aborts the tick — not a trigger failure
                        raise
                    except Exception as exc:  # noqa: BLE001 - the tick must survive
                        report.skipped.append(schedule.schedule_id)
                        report.errors.append(f"{schedule.schedule_id}: {exc}")
                        continue
                    if fired_now:
                        report.fired.append(schedule.schedule_id)
                        watermarks[schedule.schedule_id] = (typed, raw, instant)
                # N6-1: ownership is re-checked after the FINAL action too — a
                # tick that lost the singleton during its last action closes
                # ABORTED_LOST_OWNERSHIP, never SUCCEEDED over the successor's
                # orphan-abort of this row.
                if not ownership.still_held():
                    raise _LostOwnership("tick-close")
                # N6-11: SUCCEEDED iff no trigger failure, no recovery failure and
                # no sweep-item failure occurred anywhere in the tick.
                self._close_tick(
                    tick_id, instant, "FAILED" if report.errors else "SUCCEEDED", report
                )
                return report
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
            finally:
                self._ownership = None

    # --- firing claims and effects (§4) -------------------------------------------------------

    def _fire_atomic(
        self, trigger_id: str, raw: str, tick_id, instant: datetime, effects, firing_id=None
    ) -> bool:
        """Claim the period and run ``effects(tx)`` in ONE transaction (§4's
        ATOMIC mode, §8 #3): the claim insert comes first, so a failing effect
        rolls the claim back with it — no firing row, no partial jobs. A claim
        that loses the race (no row returned) skips every effect."""
        with self.world.db.transaction() as tx:
            claimed = tx.fetchone(
                "INSERT INTO scheduler_firings (id, trigger_id, trigger_kind, period_key, "
                "period_start, fired_at, tick_id, effect_mode) VALUES (%s, %s, %s, %s, %s, "
                "%s, %s, %s) ON CONFLICT (trigger_id, period_key) DO NOTHING RETURNING id",
                (
                    firing_id or uuid4(),
                    trigger_id,
                    self._trigger_kind_for(trigger_id),
                    raw,
                    self._period_start_for(trigger_id, raw),
                    instant,
                    tick_id,
                    "ATOMIC",
                ),
            )
            if claimed is None:
                return False
            effects(tx)
        return True

    def _claim_only(self, trigger_id: str, raw: str, tick_id, instant: datetime) -> bool:
        """The interim INTENTS claim (until P5 opens the intent in the same
        transaction): post-success claim, same identity rules."""
        with self.world.db.transaction() as tx:
            claimed = tx.fetchone(
                "INSERT INTO scheduler_firings (id, trigger_id, trigger_kind, period_key, "
                "period_start, fired_at, tick_id, effect_mode) VALUES (%s, %s, %s, %s, %s, "
                "%s, %s, %s) ON CONFLICT (trigger_id, period_key) DO NOTHING RETURNING id",
                (
                    uuid4(),
                    trigger_id,
                    self._trigger_kind_for(trigger_id),
                    raw,
                    self._period_start_for(trigger_id, raw),
                    instant,
                    tick_id,
                    "INTENTS",
                ),
            )
            return claimed is not None

    def _schedule_by_id(self, trigger_id: str):
        return next(s for s in self.catalog.schedules if s.schedule_id == trigger_id)

    def _trigger_kind_for(self, trigger_id: str) -> str:
        from microdrama.scheduling.registry import CalendarTrigger

        schedule = self._schedule_by_id(trigger_id)
        return "calendar" if isinstance(schedule.interval, CalendarTrigger) else "interval"

    def _period_start_for(self, trigger_id: str, raw: str) -> datetime:
        from microdrama.scheduling.registry import CalendarTrigger

        schedule = self._schedule_by_id(trigger_id)
        trigger = schedule.interval
        if isinstance(trigger, CalendarTrigger):
            return self.catalog.calendar_period_start(raw, trigger)
        return datetime.fromtimestamp(int(raw) * trigger.interval.total_seconds(), tz=UTC)

    # --- effect intents (§4 lifecycle) --------------------------------------------------------

    def _open_intent(self, trigger_id: str, raw: str, tick_id, instant: datetime, effect: str):
        """Claim + intent committed first (§8 #4): the firing row and the PENDING
        intent in one transaction, BEFORE any external action. Returns the intent
        id, or None when the period was already claimed."""
        intent_id = uuid4()
        with self.world.db.transaction() as tx:
            claimed = tx.fetchone(
                "INSERT INTO scheduler_firings (id, trigger_id, trigger_kind, period_key, "
                "period_start, fired_at, tick_id, effect_mode) VALUES (%s, %s, %s, %s, %s, "
                "%s, %s, 'INTENTS') ON CONFLICT (trigger_id, period_key) DO NOTHING RETURNING id",
                (
                    uuid4(),
                    trigger_id,
                    self._trigger_kind_for(trigger_id),
                    raw,
                    self._period_start_for(trigger_id, raw),
                    instant,
                    tick_id,
                ),
            )
            if claimed is None:
                return None
            tx.execute(
                "INSERT INTO scheduler_effect_intents (id, trigger_id, period_key, effect, "
                "state, started_at, tick_id) VALUES (%s, %s, %s, %s, 'PENDING', %s, %s)",
                (intent_id, trigger_id, raw, effect, instant, tick_id),
            )
        return intent_id

    def _finish_intent(
        self,
        intent_id,
        instant: datetime,
        *,
        state: str,
        failure_kind: str | None = None,
        summary: dict | None = None,
    ) -> None:
        from microdrama.persistence.db import jsonb as _jsonb

        with self.world.db.transaction() as tx:
            tx.execute(
                "UPDATE scheduler_effect_intents SET state = %s, failure_kind = %s, "
                "finished_at = %s, summary = coalesce(%s, summary) WHERE id = %s",
                (state, failure_kind, instant, _jsonb(summary) if summary else None, intent_id),
            )

    # --- the bounded recovery pass (§3 step 4; N6R2-2) ----------------------------------------

    #: Recovery actions by effect name: each re-enters the effect's canonical
    #: recovery identity (§4's table) WITHOUT reclaiming the firing. The sweep
    #: effects are global re-scans: a later COMPLETED period durably covers an
    #: earlier unfinished obligation (supersede), else the pass re-runs the
    #: sweep and completes the original intent. Every adapter runs its sweep
    #: under the ownership guard (§3 N6-1: loss stops the next item) and feeds
    #: item failures into the tick's ``errors`` — a returned nonzero ``failures``
    #: count keeps the intent's retry obligation (N6-11).
    def _recover_gpu_janitor_sweep(self, row, instant: datetime, report: FireReport) -> dict:
        sweep = self.world.gpu_janitor.sweep(guard=self._ownership_guard())
        for failure in sweep.failures:
            report.errors.append(
                f"recovery gpu_janitor_sweep: {failure.subject} {failure.action}: {failure.detail}"
            )
        return {
            "stopped_pods": len(sweep.stopped_pods),
            "orphan_pods": len(sweep.orphan_pods),
            "failures": len(sweep.failures),
        }

    def _recover_workers_janitor_sweep(self, row, instant: datetime, report: FireReport) -> dict:
        sweep = self.world.workers_janitor.sweep(now=instant, guard=self._ownership_guard())
        for step in sweep.failures:
            report.errors.append(f"recovery workers_janitor_sweep: {step.name}: {step.error}")
        return {"steps": len(sweep.steps), "failures": len(sweep.failures)}

    def _recover_render_dispatch(self, row, instant: datetime, report: FireReport) -> dict:
        # re-enters at the original attempt identities (§4 recovery table); the
        # sweep itself appends each shot's failure to the tick's errors
        dispatched, leases, failures = self._render_dispatch_sweep(instant, report)
        return {"shots": dispatched, "leases": leases, "failures": failures}

    def _recover_render_poll(self, row, instant: datetime, report: FireReport) -> dict:
        # the sweep appends each operation's failure to the tick's errors; its
        # own return tuple IS the summary (the action map is the trigger's)
        polled, resolved, accepted, failures = self._render_poll_sweep(instant, report)
        return {
            "polled": polled,
            "resolved": resolved,
            "assets_accepted": accepted,
            "failures": failures,
        }

    def _recover_llm_reconcile(self, row, instant: datetime, report: FireReport) -> dict:
        reconciler = getattr(self.world, "llm_reconciler", None)
        if reconciler is None:
            return {"composed": False}
        actions = reconciler.reconcile_due(guard=self._ownership_guard())
        unresolved = self._llm_unresolved(actions)
        for action in unresolved:
            report.errors.append(self._llm_error_line(action))
        kind = self._llm_failure_kind(unresolved)
        return {
            "actions": [a.action for a in actions],
            "failures": len(unresolved),
            **({"failure_kind": kind} if kind else {}),
        }

    _RECOVERY_ACTIONS = {
        "gpu_janitor_sweep": _recover_gpu_janitor_sweep,
        "workers_janitor_sweep": _recover_workers_janitor_sweep,
        "render_dispatch": _recover_render_dispatch,
        "render_poll": _recover_render_poll,
        "llm_reconcile": _recover_llm_reconcile,
    }

    def _recovery_pass(self, tick_id, instant: datetime, report: FireReport, ownership) -> None:
        """Resolve unfinished obligations: intents still PENDING or FAILED with
        failure_kind RETRYABLE — independently of new-period eligibility and
        firing claims (a claimed period's unfinished work is recovered HERE,
        never by re-firing the period). TERMINAL obligations are never re-run
        (operator-owned). Bounded: one re-scan, never a replay of missed
        periods. Each recovery action is independently started — ownership
        checked, loss aborts the tick."""
        with self.world.db.transaction(readonly=True) as tx:
            rows = tx.fetchall(
                "SELECT * FROM scheduler_effect_intents WHERE state = 'PENDING' "
                "OR (state = 'FAILED' AND failure_kind = 'RETRYABLE') ORDER BY started_at"
            )
        for row in rows:
            if not ownership.still_held():
                raise _LostOwnership(f"recovery:{row['effect']}")
            action = self._RECOVERY_ACTIONS.get(row["effect"])
            if action is None:
                # No writer can create an obligation for an unwired effect (P5
                # wires the render/reconciler arms); an unknown name is a bug.
                report.errors.append(
                    f"recovery {row['trigger_id']}/{row['effect']}: no recovery action wired"
                )
                continue
            # durable successor cover: a later COMPLETED sweep of the same
            # trigger+effect finished this obligation — supersede, never re-run.
            with self.world.db.transaction(readonly=True) as tx:
                covered_by = tx.fetchval(
                    "SELECT period_key FROM scheduler_effect_intents i2 "
                    "WHERE i2.trigger_id = %s AND i2.effect = %s AND i2.state = 'COMPLETED' "
                    "AND i2.started_at > %s ORDER BY i2.started_at LIMIT 1",
                    (row["trigger_id"], row["effect"], row["started_at"]),
                )
            if covered_by is not None:
                self._finish_intent(
                    row["id"],
                    instant,
                    state="SUPERSEDED",
                    summary={"covered_by": covered_by},
                )
                report.actions.setdefault("recovery", []).append(
                    {
                        "effect": row["effect"],
                        "period": row["period_key"],
                        "superseded_by": covered_by,
                    }
                )
                continue
            try:
                summary = action(self, row, instant, report)
            except _LostOwnership:
                # loss of the singleton aborts the tick — not a sweep failure;
                # the intent stays PENDING for the next pass
                raise
            except Exception as exc:  # noqa: BLE001 - one obligation's failure is one error
                kind = "TERMINAL" if isinstance(exc, _TerminalRecovery) else "RETRYABLE"
                self._finish_intent(row["id"], instant, state="FAILED", failure_kind=kind)
                report.errors.append(f"recovery {row['trigger_id']}/{row['effect']}: {exc}")
                continue
            # a sweep that RETURNED with item failures keeps the retry
            # obligation open (N6-11): the intent is FAILED — never completed —
            # and the unfinished work counts against the tick's success
            item_failures = int(summary.get("failures", 0) or 0)
            if item_failures:
                kind = summary.get("failure_kind") or "RETRYABLE"
                self._finish_intent(
                    row["id"], instant, state="FAILED", failure_kind=kind, summary=summary
                )
                report.errors.append(
                    f"recovery {row['trigger_id']}/{row['effect']}: "
                    f"{item_failures} sweep item(s) still failing — obligation kept open"
                )
                continue
            self._finish_intent(
                row["id"], instant, state="COMPLETED", summary={"recovered": True, **summary}
            )
            report.actions.setdefault("recovery", []).append(
                {"effect": row["effect"], "period": row["period_key"], "completed": True}
            )

    # --- the durable period identity (§4 claim rule, §5) --------------------------------------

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
                        self._trigger_kind_for(schedule.schedule_id),
                        raw,
                        self._period_start_for(schedule.schedule_id, raw),
                        row["last_fired_at"],
                        tick_id,
                    ),
                )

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

    def _period(self, schedule_id: str, now: datetime) -> str:
        schedule = next(s for s in self.catalog.schedules if s.schedule_id == schedule_id)
        return self.catalog.period_key(schedule, now)

    # --- job schedules ------------------------------------------------------------------------

    def _w01_research(self, tick_id, raw: str, instant: datetime, report: FireReport) -> bool:
        with self.world.db.transaction(readonly=True) as tx:
            seasons = tx.fetchall(
                "SELECT id FROM seasons WHERE state = 'PROPOSED' "
                "AND workflow_version = 'v1' ORDER BY created_at"
            )
        period = self._period("w01-research", instant)

        def effects(tx):
            for season in seasons:
                result = self.world.jobs.enqueue(
                    tx,
                    job_type="research.collect_and_propose",
                    payload=SeasonStepInput(season_id=season["id"], trigger="scheduled"),
                    semantic_key=f"{period}:{season['id']}",
                    season_id=season["id"],
                )
                if result.created:
                    report.enqueued_jobs += 1

        return self._fire_atomic("w01-research", raw, tick_id, instant, effects)

    def _w02_compile_backstop(
        self, tick_id, raw: str, instant: datetime, report: FireReport
    ) -> bool:
        with self.world.db.transaction(readonly=True) as tx:
            seasons = tx.fetchall(
                "SELECT s.id, s.approved_scope_version FROM seasons s "
                "WHERE s.state = 'SEASON_APPROVED' AND s.workflow_version = 'v1' "
                "AND NOT EXISTS ("
                "  SELECT 1 FROM canon_versions c WHERE c.season_id = s.id AND c.kind = 'PLANNED')"
            )
        period = self._period("w02-compile-backstop", instant)

        def effects(tx):
            for season in seasons:
                result = self.world.jobs.enqueue(
                    tx,
                    job_type="story.compile_season",
                    payload=SeasonStepInput(season_id=season["id"], trigger="backstop"),
                    semantic_key=f"{period}:{season['id']}",
                    season_id=season["id"],
                )
                if result.created:
                    report.enqueued_jobs += 1

        return self._fire_atomic("w02-compile-backstop", raw, tick_id, instant, effects)

    def _w03_episode_cadence(
        self, tick_id, raw: str, instant: datetime, report: FireReport
    ) -> bool:
        """Create the next PLANNED episode inside the approved scope's count.

        F01: episode creation is cadence configuration, so the cadence schedule
        owns it — the same insert the integrator performed by hand (approved
        scope hash bound, sequential number), idempotent through the
        (season, episode_number) uniqueness the schema enforces. A6b §4: the
        insert sits INSIDE the firing transaction with A1's V1 refusal guard,
        so the cadence effect is atomic with its period identity (episodes
        only — no V3 tracks, N6-10).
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

        def effects(tx):
            nonlocal created
            for season in seasons:
                scope = SeasonScope.model_validate(season["scope"])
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

        fired = self._fire_atomic("w03-episode-cadence", raw, tick_id, instant, effects)
        if fired:
            report.actions["w03-cadence"] = {"episodes_created": created}
        return fired

    def _w03_write(self, tick_id, raw: str, instant: datetime, report: FireReport) -> bool:
        period = self._period("w03-write", instant)

        def effects(tx):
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
                result = self.world.jobs.enqueue(
                    tx,
                    job_type="story.write_episode",
                    payload=EpisodeStepInput(episode_id=episode["id"], trigger="cadence"),
                    semantic_key=f"{period}:{episode['id']}",
                    episode_id=episode["id"],
                )
                if result.created:
                    report.enqueued_jobs += 1

        return self._fire_atomic("w03-write", raw, tick_id, instant, effects)

    def _w04_references(self, tick_id, raw: str, instant: datetime, report: FireReport) -> bool:
        period = self._period("w04-references", instant)

        def effects(tx):
            episodes = tx.fetchall(
                "SELECT e.id FROM episodes e JOIN seasons sn ON sn.id = e.season_id "
                "WHERE e.state IN ('SCRIPTING', 'REFERENCES') "
                "AND sn.workflow_version = 'v1' "
                "AND EXISTS (SELECT 1 FROM scripts s WHERE s.episode_id = e.id "
                "  AND s.status = 'CURRENT')"
            )
            for episode in episodes:
                result = self.world.jobs.enqueue(
                    tx,
                    job_type="references.prepare_episode",
                    payload=EpisodeStepInput(episode_id=episode["id"], trigger="scheduled"),
                    semantic_key=f"{period}:{episode['id']}",
                    episode_id=episode["id"],
                )
                if result.created:
                    report.enqueued_jobs += 1

        return self._fire_atomic("w04-references", raw, tick_id, instant, effects)

    def _w06_edit(self, tick_id, raw: str, instant: datetime, report: FireReport) -> bool:
        """Assemble ONLY episodes whose accepted shot set is complete (F01).

        Proposing assembly before every manifest shot has an ACCEPTED render
        produced premature assemblies from partial media; completeness is
        established against the CURRENT manifest before the job is proposed.
        """
        from microdrama.contracts.season import ShotManifest

        period = self._period("w06-edit", instant)

        def effects(tx):
            candidates = tx.fetchall(
                "SELECT e.id FROM episodes e JOIN seasons sn ON sn.id = e.season_id "
                "WHERE e.state = 'RENDERING' AND sn.workflow_version = 'v1' "
                "AND NOT EXISTS ("
                "  SELECT 1 FROM edit_manifests m WHERE m.episode_id = e.id "
                "  AND m.variant_key = 'main')"
            )
            assemble = []
            for row in candidates:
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
            variants = tx.fetchall(
                "SELECT e.id FROM episodes e JOIN seasons sn ON sn.id = e.season_id "
                "WHERE e.state = 'AI_REVIEW' AND sn.workflow_version = 'v1' AND EXISTS ("
                "  SELECT 1 FROM edit_manifests m WHERE m.episode_id = e.id "
                "  AND m.variant_key = 'main' AND m.output_asset_id IS NOT NULL)"
                " AND NOT EXISTS (SELECT 1 FROM edit_manifests m2 "
                "  WHERE m2.episode_id = e.id AND m2.variant_key <> 'main')"
            )
            for episode in assemble:
                result = self.world.jobs.enqueue(
                    tx,
                    job_type="edit.assemble_episode",
                    payload=EpisodeStepInput(episode_id=episode["id"], trigger="scheduled"),
                    semantic_key=f"{period}:a:{episode['id']}",
                    episode_id=episode["id"],
                )
                if result.created:
                    report.enqueued_jobs += 1
            for episode in variants:
                result = self.world.jobs.enqueue(
                    tx,
                    job_type="edit.variants_and_hooks",
                    payload=EpisodeStepInput(episode_id=episode["id"], trigger="scheduled"),
                    semantic_key=f"{period}:v:{episode['id']}",
                    episode_id=episode["id"],
                )
                if result.created:
                    report.enqueued_jobs += 1

        return self._fire_atomic("w06-edit", raw, tick_id, instant, effects)

    def _w07_qa(self, tick_id, raw: str, instant: datetime, report: FireReport) -> bool:
        """The full QA continuation: technical → observe → compare → repairs → package.

        F01: each stage discovers its own due work from durable state and
        enqueues the frozen job type with a period-bucketed key — no runner
        method supplies the progression. Media changes (new assets from any
        lane, repairs included) re-run the technical pass, so a repaired episode
        re-collects its evidence before a new package is sealed. A6b §4: every
        pass's enqueues share the firing transaction (one claim, one period).
        """
        period = self._period("w07-qa", instant)

        def effects(tx):
            # --- Pass 0: technical QA on changed media --------------------------------------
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
                result = self.world.jobs.enqueue(
                    tx,
                    job_type="qa.technical",
                    payload=EpisodeStepInput(episode_id=episode["id"], trigger="scheduled"),
                    semantic_key=f"{period}:tech:{episode['id']}",
                    episode_id=episode["id"],
                )
                if result.created:
                    report.enqueued_jobs += 1

            # --- Pass A: observation of the CURRENT master ----------------------------------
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
                asset = tx.fetchone(
                    "SELECT sha256, descriptor FROM assets WHERE id = %s",
                    (episode["output_asset_id"],),
                )
                if asset is None:
                    continue
                observed = tx.fetchval(
                    "SELECT id FROM qa_observations WHERE episode_id = %s "
                    "AND media_sha256 ? %s LIMIT 1",
                    (episode["id"], asset["sha256"]),
                )
                if observed is not None:
                    continue
                request = self._observation_request(
                    episode["id"], episode["output_asset_id"], asset
                )
                result = self.world.jobs.enqueue(
                    tx,
                    job_type="qa.observe",
                    payload=request,
                    semantic_key=f"{period}:obs:{episode['id']}",
                    episode_id=episode["id"],
                )
                if result.created:
                    report.enqueued_jobs += 1

            # --- Pass B: comparison of the latest observation -------------------------------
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
                    tx, episode["id"], episode["observation_id"], episode["report_sha256"]
                )
                if request is None:
                    continue
                result = self.world.jobs.enqueue(
                    tx,
                    job_type="qa.compare",
                    payload=request,
                    semantic_key=f"{period}:cmp:{episode['observation_id']}",
                    episode_id=episode["id"],
                )
                if result.created:
                    report.enqueued_jobs += 1

            # --- Repairs: the latest cycle's REPAIRABLE findings, once per cycle -------------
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
                planned = tx.fetchone(
                    "SELECT id FROM repair_plans WHERE episode_id = %s "
                    "AND trigger = 'QA_FINDING' AND qa_cycle = %s "
                    "AND status IN ('PLANNED', 'RESERVED', 'EXECUTING')",
                    (episode["id"], episode["cycle"]),
                )
                if planned is not None:
                    continue
                result = self.world.jobs.enqueue(
                    tx,
                    job_type="qa.plan_repairs",
                    payload=EpisodeStepInput(episode_id=episode["id"], trigger="scheduled"),
                    semantic_key=f"{period}:rep:{episode['id']}:{episode['cycle']}",
                    episode_id=episode["id"],
                )
                if result.created:
                    report.enqueued_jobs += 1

            # --- Package: clean evidence, one open package at a time -------------------------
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
                result = self.world.jobs.enqueue(
                    tx,
                    job_type="review.prepare_package",
                    payload=EpisodeStepInput(episode_id=episode["id"], trigger="scheduled"),
                    semantic_key=f"{period}:pkg:{episode['id']}",
                    episode_id=episode["id"],
                )
                if result.created:
                    report.enqueued_jobs += 1

        return self._fire_atomic("w07-qa", raw, tick_id, instant, effects)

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

    @staticmethod
    def _comparison_request(tx, episode_id, observation_id, report_sha256):
        from uuid import uuid4

        from microdrama.contracts.qa import ComparisonRequest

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

    def _w09_publish_submit(self, tick_id, raw: str, instant: datetime, report: FireReport) -> bool:
        """Submit due SCHEDULED slots through the ordinary command path (F01).

        Discovery only: a slot is due when its scheduled instant passed and its
        dependency slots (if any) are verified; the publishing service remains
        the sole authority over capability, disclosure and idempotency. A6b §4:
        the per-post enqueues share the firing transaction (one claim, one period).
        """
        from microdrama.publishing import metadata as metadata_versions
        from microdrama.publishing.commands import publication_command_for_post

        period = self._period("w09-publish-submit", instant)
        now = instant
        submitted = held = 0

        def effects(tx):
            nonlocal submitted, held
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
            for post in posts:
                deps = post["depends_on"] or []
                if deps:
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
                result = self.world.jobs.enqueue(
                    tx,
                    job_type="publish.submit_slot",
                    payload=command,
                    semantic_key=f"{period}:{post['id']}",
                    episode_id=post["episode_id"],
                )
                if result.created:
                    report.enqueued_jobs += 1
                submitted += 1

        fired = self._fire_atomic("w09-publish-submit", raw, tick_id, instant, effects)
        if fired:
            report.actions["w09-submit"] = {"proposed": submitted, "waiting_deps": held}
        return fired

    def _w09_publish_poll(self, tick_id, raw: str, instant: datetime, report: FireReport) -> bool:
        from microdrama.contracts.jobs import PlatformPostRef

        now = instant
        period = self._period("w09-publish-poll", now)

        def effects(tx):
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
                result = self.world.jobs.enqueue(
                    tx,
                    job_type="publish.poll_status",
                    payload=PlatformPostRef(platform_post_id=post["id"]),
                    semantic_key=f"{period}:{post['id']}",
                )
                if result.created:
                    report.enqueued_jobs += 1
            for post in ambiguous:
                result = self.world.jobs.enqueue(
                    tx,
                    job_type="publish.reconcile_slot",
                    payload=PlatformPostRef(platform_post_id=post["id"]),
                    semantic_key=f"{period}:rec:{post['id']}",
                )
                if result.created:
                    report.enqueued_jobs += 1

        return self._fire_atomic("w09-publish-poll", raw, tick_id, instant, effects)

    def _w11_analytics(self, tick_id, raw: str, instant: datetime, report: FireReport) -> bool:
        from microdrama.contracts.jobs import MetricWindowInput

        now = instant
        period = self._period("w11-analytics", now)

        def effects(tx):
            verified = tx.fetchall(
                "SELECT p.id FROM platform_posts p "
                "JOIN episodes pe ON pe.id = p.episode_id "
                "JOIN seasons ps ON ps.id = pe.season_id AND ps.workflow_version = 'v1' "
                "WHERE p.state = 'PUBLISHED_VERIFIED'"
            )
            for row in verified:
                for window in self.world.analytics.due_windows(row["id"]):
                    result = self.world.jobs.enqueue(
                        tx,
                        job_type="analytics.snapshot",
                        payload=MetricWindowInput(platform_post_id=row["id"], window=window.window),
                        semantic_key=f"{period}:{row['id']}:{window.window.value}",
                    )
                    if result.created:
                        report.enqueued_jobs += 1

        return self._fire_atomic("w11-analytics", raw, tick_id, instant, effects)

    # --- action schedules (never queued) --------------------------------------------------------

    def _w05_render_dispatch(
        self, tick_id, raw: str, instant: datetime, report: FireReport
    ) -> bool:
        """Dispatch the initial routed attempts for un-dispatched manifest shots (F01).

        An episode entering RENDERING gets its pod lease first (claim + ensure:
        an OWNED pod exists before any paid dispatch), then every shot without a
        render.shot attempt dispatches through the ordinary router — the same
        reserve→request→job→submit path the repair lane uses. The lease is
        released by the existing stop-for-human-wait before Gate 2, so an owned
        pod demonstrably existed during rendering.
        """

        # §4 INTENTS: claim + intent committed first; the multi-transaction flow
        # runs below with still_held() before each independently started action
        # (each lease/pod action, each shot dispatch — N6-1). A lost race on the
        # period skips everything.
        intent_id = self._open_intent(
            "w05-render-dispatch", raw, tick_id, instant, "render_dispatch"
        )
        if intent_id is None:
            return False
        try:
            dispatched, leases, failures = self._render_dispatch_sweep(instant, report)
        except _LostOwnership:
            # the intent stays PENDING: the §3 step 4 recovery pass re-enters
            # the sweep at the canonical identities without reclaiming the period
            raise
        except Exception as exc:  # noqa: BLE001 - the whole sweep failed
            self._finish_intent(
                intent_id,
                instant,
                state="FAILED",
                failure_kind="RETRYABLE",
                summary={"error": str(exc)},
            )
            raise
        report.actions["w05-dispatch"] = {"shots": dispatched, "leases": leases}
        self._finish_intent(
            intent_id,
            instant,
            state="COMPLETED" if failures == 0 else "FAILED",
            failure_kind=None if failures == 0 else "RETRYABLE",
            summary={"shots": dispatched, "leases": leases, "failures": failures},
        )
        return True

    def _render_dispatch_sweep(self, instant: datetime, report: FireReport) -> tuple[int, int, int]:
        """The multi-transaction dispatch flow (§4): read-only manifest scan,
        pod-lease claim, ensure_pod, per-shot router dispatch — ownership
        checked before each independently started action. ensure_pod re-enters
        unless the lease is already ACTIVE with its pod bound (binding +
        activation are then the durable proof, valid across processes); a
        bound-but-CLAIMED lease means the verify/activate tail never ran and is
        re-ensured before any paid dispatch. The attempt identity comes from the
        scan — attempts_used re-finds every dispatched shot, and the dispatch
        number is NEVER recomputed from a later racy read, so a re-entered (or
        racing) sweep never mints attempt n+1."""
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
        dispatched = leases = failures = 0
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
            pending: list[tuple[Any, int]] = []
            for shot in manifest.shots:
                used = dispatch_port.attempts_used(
                    episode_number=int(episode["episode_number"]), shot_id=shot.shot_id
                )
                if used == 0:
                    pending.append((shot, used))
            if not pending:
                continue
            # The owned pod precedes every dispatch (pilot rule: one episode owns
            # the GPU window). Claim is idempotent per semantic key.
            self._check_ownership(f"w05-render-dispatch:lease:{episode['id']}")
            handle = self.world.leases.claim(
                PodLeaseClaimRequest(
                    episode_id=episode["id"],
                    semantic_key=f"pod.lease:{episode['id']}:render",
                    gpu_type="FAKE-GPU-24GB",
                    host_ram_gb=32,
                )
            )
            # An OWNED, verified, ACTIVE pod exists before any paid dispatch.
            # ensure_pod re-enters whenever the durable state does NOT prove the
            # verify/activate tail ran: a podless lease (the full acquire) or a
            # bound-but-CLAIMED lease — a crash between the pod binding and
            # verification leaves exactly that, and the durable binding alone is
            # not proof (paid dispatch must never run against an unverified
            # CLAIMED lease). Only a lease already ACTIVE with its pod bound is
            # carried as-is: binding + activation are then the durable proof,
            # and the re-entry must work across processes (N6R2-5's takeover).
            from microdrama.contracts.enums import LeaseState

            if handle.lease.pod_id is None or handle.lease.lease_state != LeaseState.ACTIVE:
                self._check_ownership(f"w05-render-dispatch:pod:{episode['id']}")
                self.world.leases.ensure_pod(handle.lease.lease_id)
            leases += 1
            for shot, scanned_used in pending:
                self._check_ownership(f"w05-render-dispatch:shot:{shot.shot_id}")
                # N6-1: the ORIGINAL identity from the scan. Never recompute
                # attempts_used + 1 here — a takeover that commits attempt n
                # between the scan and this dispatch must find this dispatch
                # deduped onto the same (episode, shot, attempt) key, never a
                # second paid attempt n+1.
                try:
                    dispatch_port.dispatch_repair(
                        episode_id=episode["id"],
                        episode_number=int(episode["episode_number"]),
                        shot_id=shot.shot_id,
                        attempt_number=scanned_used + 1,
                    )
                    dispatched += 1
                except Exception as exc:  # noqa: BLE001 - one shot's failure is one item
                    failures += 1
                    report.errors.append(f"w05-render-dispatch: shot {shot.shot_id}: {exc}")
        return dispatched, leases, failures

    def _w05_render_poll(self, tick_id, raw: str, instant: datetime, report: FireReport) -> bool:
        """Reconcile stale in-flight render operations (submit/poll/recover, T013).

        §4 INTENTS: claim + intent first; each poll action is independently
        started and ownership-checked. A killed poll re-polls from the
        operation's current state next period (coalesced — no replay of missed
        periods needed).
        """
        intent_id = self._open_intent("w05-render-poll", raw, tick_id, instant, "render_poll")
        if intent_id is None:
            return False
        try:
            polled, resolved, accepted, failures = self._render_poll_sweep(instant, report)
        except _LostOwnership:
            raise  # the intent stays PENDING; the recovery pass re-polls
        except Exception as exc:  # noqa: BLE001 - the whole sweep failed
            self._finish_intent(
                intent_id,
                instant,
                state="FAILED",
                failure_kind="RETRYABLE",
                summary={"error": str(exc)},
            )
            raise
        report.actions["w05"] = {
            "polled": polled,
            "resolved": resolved,
            "assets_accepted": accepted,
        }
        self._finish_intent(
            intent_id,
            instant,
            state="COMPLETED" if failures == 0 else "FAILED",
            failure_kind=None if failures == 0 else "RETRYABLE",
            summary={"polled": polled, "resolved": resolved, "failures": failures},
        )
        return True

    def _render_poll_sweep(
        self, instant: datetime, report: FireReport
    ) -> tuple[int, int, int, int]:
        """The multi-transaction reconciliation flow: next period re-polls from
        each operation's current state (coalesced — no replay of missed
        periods). Ownership checked before each poll action."""
        from microdrama.contracts.enums import AssetState, PrincipalKind, ProviderOperationState
        from microdrama.contracts.principals import Principal
        from microdrama.persistence.assets import asset_revision, set_asset_state

        now = instant
        monitor = Principal(principal_id="svc:schedule-render", kind=PrincipalKind.SCHEDULER)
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
        polled = resolved = accepted = failures = 0
        for operation in stale:
            self._check_ownership(f"w05-render-poll:op:{operation['id']}")
            try:
                status = self.world.comfy.poll(operation["id"])
            except Exception as exc:  # noqa: BLE001 - ambiguous outcomes need reconcile
                failures += 1
                report.errors.append(f"w05-render-poll: operation {operation['id']}: {exc}")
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
        return polled, resolved, accepted, failures

    def _w12_workers_janitor(
        self, tick_id, raw: str, instant: datetime, report: FireReport
    ) -> bool:
        """§4 INTENTS: claim + intent first, then the workers janitor sweep with
        the ownership guard before each step (the guard raises on loss; the
        transactions themselves are the component's own, unchanged — §8 #5)."""
        intent_id = self._open_intent(
            "w12-workers-janitor", raw, tick_id, instant, "workers_janitor_sweep"
        )
        if intent_id is None:
            return False
        sweep = self.world.workers_janitor.sweep(now=instant, guard=self._ownership_guard())
        for step in sweep.failures:
            report.errors.append(f"w12-workers-janitor: {step.name}: {step.error}")
        report.actions["w12-workers"] = {
            "steps": len(sweep.steps),
            "failures": len(sweep.failures),
        }
        self._finish_intent(
            intent_id,
            instant,
            state="COMPLETED" if not sweep.failures else "FAILED",
            failure_kind=None if not sweep.failures else "RETRYABLE",
            summary={"steps": len(sweep.steps), "failures": len(sweep.failures)},
        )
        return True

    def _w12_gpu_janitor(self, tick_id, raw: str, instant: datetime, report: FireReport) -> bool:
        """§4 INTENTS: claim + intent first, then the GPU janitor sweep with the
        ownership guard before each janitor item; evidence events dedupe through
        the append-once path (N6R2-1), so a recovered sweep's replay of the same
        canonical occurrence is a no-op."""
        intent_id = self._open_intent("w12-gpu-janitor", raw, tick_id, instant, "gpu_janitor_sweep")
        if intent_id is None:
            return False
        sweep = self.world.gpu_janitor.sweep(guard=self._ownership_guard())
        for failure in sweep.failures:
            report.errors.append(
                f"w12-gpu-janitor: {failure.subject} {failure.action}: {failure.detail}"
            )
        report.actions["w12-gpu"] = {
            "stopped_pods": len(sweep.stopped_pods),
            "orphan_pods": len(sweep.orphan_pods),
            "failures": len(sweep.failures),
        }
        self._finish_intent(
            intent_id,
            instant,
            state="COMPLETED" if not sweep.failures else "FAILED",
            failure_kind=None if not sweep.failures else "RETRYABLE",
            summary={
                "stopped_pods": len(sweep.stopped_pods),
                "orphan_pods": len(sweep.orphan_pods),
                "failures": len(sweep.failures),
            },
        )
        return True

    def _ownership_guard(self):
        """The guard handed to component sweeps (§3): raises _LostOwnership when
        the tick's singleton ownership is gone, before the next item starts."""

        def guard() -> None:
            self._check_ownership("sweep-item")

        return guard

    @staticmethod
    def _llm_unresolved(actions) -> list:
        """The reconcile actions whose outcome leaves work unresolved."""
        return [a for a in actions if a.action in _LLM_UNRESOLVED_OUTCOMES]

    @staticmethod
    def _llm_failure_kind(unresolved) -> str | None:
        """TERMINAL while any operator-owned outcome is present (A0's table),
        else RETRYABLE for the unreachable gateway, else None (all resolved)."""
        if any(a.action in _LLM_TERMINAL_OUTCOMES for a in unresolved):
            return "TERMINAL"
        return "RETRYABLE" if unresolved else None

    @staticmethod
    def _llm_error_line(action) -> str:
        return f"llm-reconciler: job {action.job_id} invocation {action.invocation_id}: {action.action}"

    def _llm_reconciler(self, tick_id, raw: str, instant: datetime, report: FireReport) -> bool:
        """The two-minute LLM reconciliation trigger (A6b §4; A0 §5.3, N6-6).

        §4 INTENTS: claim + intent first, then ``LlmReconciler.reconcile_due()``
        under A0's audited own-worker contract (RESUME under its own identity
        and lease; in-flight operations never requeued; UNKNOWN left to the
        operator) with A3's fence on adoption (a stale result is quarantined,
        never installed) and the ownership guard before each per-job action.
        """
        intent_id = self._open_intent("llm-reconciler", raw, tick_id, instant, "llm_reconcile")
        if intent_id is None:
            return False
        reconciler = getattr(self.world, "llm_reconciler", None)
        if reconciler is None:
            report.actions["llm-reconciler"] = {"composed": False}
            self._finish_intent(intent_id, instant, state="COMPLETED", summary={"composed": False})
            return True
        actions = reconciler.reconcile_due(guard=self._ownership_guard())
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
        # Unresolved reconciliation is never completed away (A0's boundary
        # table): VANISHED_UNKNOWN/UNKNOWN_OPERATOR/SKIPPED_NO_EXTERNAL_ID are
        # TERMINAL, UNREACHABLE RETRYABLE — every unresolved outcome enters the
        # tick's errors (N6-11), so unresolved work can never look like success.
        unresolved = self._llm_unresolved(actions)
        for action in unresolved:
            report.errors.append(self._llm_error_line(action))
        failure_kind = self._llm_failure_kind(unresolved)
        self._finish_intent(
            intent_id,
            instant,
            state="FAILED" if unresolved else "COMPLETED",
            failure_kind=failure_kind,
            summary={"actions": [a.action for a in actions]},
        )
        return True

    def _v3_daily_summary(self, tick_id, raw: str, instant: datetime, report: FireReport) -> bool:
        """The 09:00 Bangkok daily summary (A6b §4-§5; A-T14 e): ONE ATOMIC
        firing transaction — the claim first, then ``summary.daily`` (plus
        ``buffer.low`` / ``slo.below`` only while breaching) appended on the
        same caller transaction, so the emission is atomic with the period
        identity. At most one of each per period (the claim guarantees it).
        Payloads are built exactly per the A6a pin (OQ-5, recorded in the build
        report); every measured window is bounded by the CLAIMED date, never by
        execution time. An empty reporting scope (no non-cancelled V3 season)
        cannot satisfy the pin's ``season_ids ≥ 1`` and emits nothing.
        """
        from microdrama.core.events import append_event
        from microdrama.scheduling import metrics
        from microdrama.scheduling.registry import CalendarTrigger

        schedule = self._schedule_by_id("v3-daily-summary")
        trigger = schedule.interval
        assert isinstance(trigger, CalendarTrigger)
        claimed = _date_mod.fromisoformat(raw)

        # --- reads (readonly, outside the emission transaction) -----------------------
        with self.world.db.transaction(readonly=True) as tx:
            season_ids = metrics.reporting_season_ids(tx)
            if not season_ids:
                # nothing to summarise (the pin requires season_ids >= 1)
                report.actions["v3-summary"] = {"emitted": False, "scope": 0}
                return self._fire_atomic("v3-daily-summary", raw, tick_id, instant, lambda tx: None)
            buffer_gate = metrics.gate_active(tx, states=metrics.BUFFER_GATE_STATES)
            slo_gate = metrics.gate_active(tx, states=metrics.SLO_GATE_STATES)
            # N6-8: every measurement window is bounded by the CLAIMED date —
            # the buffer's "today" is the claimed summary date, never the
            # execution date (a Wed-before-09:00 catch-up runs for Tuesday and
            # must not measure against Wednesday's boundary).
            days_ahead = metrics.buffer_days_ahead(tx, local_today=claimed) if buffer_gate else None
            window_start, window_end = metrics.summary_date_window(claimed)
            approved_count = (
                metrics.slo_approved_count(tx, window_start=window_start, window_end=window_end)
                if slo_gate
                else None
            )
            catchup_start = window_end - timedelta(days=metrics.CATCHUP_WINDOW_DAYS)
            catchup = (
                metrics.catchup_count(tx, window_start=catchup_start, window_end=window_end)
                if slo_gate
                else 0
            )
            health_block = metrics.health(tx, now=instant, interval_s=60)
            firing_id = uuid4()

        def _common() -> dict[str, Any]:
            return {
                "schema_version": "1.0",
                "summary_date": claimed.isoformat(),
                "evaluated_at": instant,
                "season_ids": season_ids,
                "firing_id": firing_id,
                "link_path": f"/summary/{claimed.isoformat()}",
            }

        summary_payload = {
            **_common(),
            "health": {
                "last_success_age_s": health_block["last_success_age_s"],
                "interval_s": health_block["interval_s"],
                "healthy": health_block["healthy"],
                "errors_24h": health_block["errors_24h"],
            },
            "buffer": {
                "available": buffer_gate,
                "days_ahead": days_ahead,
                "target_days": metrics.BUFFER_TARGET_DAYS,
                "alert_below_days": metrics.BUFFER_ALERT_BELOW_DAYS,
                "reason": None if buffer_gate else "GATE_INACTIVE",
            },
            "slo": {
                "available": slo_gate,
                "approved_count": approved_count,
                # C8 (#476b): an unavailable SLO metric carries NONE of its
                # measurement values — not the config window, not a zero catch-up
                "window_days": metrics.SLO_WINDOW_DAYS if slo_gate else None,
                "required_numerator": metrics.SLO_REQUIRED_NUMERATOR,
                "required_denominator": metrics.SLO_REQUIRED_DENOMINATOR,
                "catchup_count": catchup if slo_gate else None,
                "catchup_window_days": metrics.CATCHUP_WINDOW_DAYS,
                "reason": None if slo_gate else "GATE_INACTIVE",
            },
        }
        alerts: list[tuple[str, dict[str, Any]]] = []
        if buffer_gate and metrics.buffer_low(days_ahead):
            alerts.append(
                (
                    "buffer.low",
                    {
                        **_common(),
                        "days_ahead": days_ahead,
                        "target_days": metrics.BUFFER_TARGET_DAYS,
                        "alert_below_days": metrics.BUFFER_ALERT_BELOW_DAYS,
                    },
                )
            )
        if slo_gate and metrics.slo_below(approved_count):
            alerts.append(
                (
                    "slo.below",
                    {
                        **_common(),
                        "approved_count": approved_count,
                        "window_days": metrics.SLO_WINDOW_DAYS,
                        "required_numerator": metrics.SLO_REQUIRED_NUMERATOR,
                        "required_denominator": metrics.SLO_REQUIRED_DENOMINATOR,
                        "catchup_count": catchup,
                        "catchup_window_days": metrics.CATCHUP_WINDOW_DAYS,
                    },
                )
            )

        # --- the emission: one transaction, claim first, events on the caller tx -----
        def effects(tx) -> None:
            aggregate_id = uuid4()  # one summary aggregate per firing
            append_event(
                tx,
                aggregate_type="v3_summary",
                aggregate_id=aggregate_id,
                event_type="summary.daily",
                payload=summary_payload,
                correlation_id=firing_id,
                occurred_at=instant,
            )
            for event_type, payload in alerts:
                append_event(
                    tx,
                    aggregate_type="v3_summary",
                    aggregate_id=aggregate_id,
                    event_type=event_type,
                    payload=payload,
                    correlation_id=firing_id,
                    occurred_at=instant,
                )

        fired = self._fire_atomic(
            "v3-daily-summary", raw, tick_id, instant, effects, firing_id=firing_id
        )
        if fired:
            report.actions["v3-summary"] = {
                "emitted": True,
                "alerts": [name for name, _ in alerts],
            }
        return fired


__all__ = ["FireReport", "SCHEDULER_LOCK_KEY", "TriggerScheduler", "load_watermarks"]

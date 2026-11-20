"""The scheduler's metric definitions as queries (A6b §6; spec §9.1.5, master §9.4).

Plain parameterised SQL — no new schema objects, one definition shared by the
09:00 summary trigger, readiness (A6c) and tests. Every query filters
``seasons.workflow_version = 'v3'`` and takes **parameterised, aware timestamps
derived from the injected clock and the claimed summary date — never SQL
``now()``** (N6-8). Authority is resolved through A4's ``effective_approval``
rule (spec §7.2): the queries below are that rule's SQL expression, and if the
two ever drift, A4's reader rules.

Rates are integers, never floats (N6-5): the SLO comparison is cross-multiplied
(``required_denominator × approved_count < required_numerator × window_days``),
and decimal rates are rendered for display only.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any
from uuid import UUID

from microdrama.persistence.db import Tx

#: master §9.4: ≥ 1.25 approved episodes/day while RELEASING, as integers.
SLO_REQUIRED_NUMERATOR = 5
SLO_REQUIRED_DENOMINATOR = 4
SLO_WINDOW_DAYS = 7

#: master §9.4: buffer ≥ 3 days ahead; the bot alerts below 2.
BUFFER_TARGET_DAYS = 3
BUFFER_ALERT_BELOW_DAYS = 2

#: master §9.4: catch-up capacity ≥ 2 episodes/day for 2 consecutive days —
#: reported, never alerted on.
CATCHUP_WINDOW_DAYS = 2

#: The summary's activation gates (OQ-4): buffer is evaluated while any
#: non-cancelled V3 season is LAUNCH_APPROVED or RELEASING; the SLO only while
#: RELEASING. Outside the gate the summary reports the metric unavailable and
#: no alert fires.
BUFFER_GATE_STATES = ("LAUNCH_APPROVED", "RELEASING")
SLO_GATE_STATES = ("RELEASING",)

_EFFECTIVE_EPISODE_FINAL = """
  CROSS JOIN LATERAL (                  -- A4's effective_approval rule, as SQL (N6R2-3):
    SELECT ae.id, ae.action, ae.created_at
    FROM gate_activation_events gae     -- the scope's LATEST DECIDED activation
    JOIN gate_activations ga ON ga.id = gae.activation_id      -- fact, ordered by the
    JOIN approval_events ae ON ae.id = gae.approval_event_id  -- persisted monotonic seq
    WHERE ga.gate_type = 'EPISODE_FINAL'                       -- (A1V2-1, A4's reader
      AND ga.season_id = s.id                                 -- order — timestamps are
      AND ga.episode_id = e.id                                -- NOT authority); none ->
      AND ga.extension_id IS NULL                             -- not approved. Supersession
      AND gae.kind = 'DECIDED'                                -- is judged on the SELECTED
    ORDER BY gae.seq DESC LIMIT 1) ea
"""
# (the latest DECIDED fact is selected first; supersession is judged on THAT
#  decision — pre-filtering superseded candidates away would resurrect an older
#  approval, which A4's reader never does)


def slo_approved_count(tx: Tx, *, window_start: datetime, window_end: datetime) -> int:
    """Distinct V3 episodes under an effective EPISODE_FINAL APPROVE whose
    approval's own timestamp falls inside the window. Authority is A4's reader:
    the scope's latest DECIDED EPISODE_FINAL fact (by the persisted seq) is
    selected first, then judged — an APPROVE that a supersession row
    invalidates answers NOT approved (an older live approval is never
    resurrected); supersede → reapprove restores the episode under the
    replacement approval's timestamp. Reapproving one episode counts once;
    cancelled episode scopes and cancelled season ancestors are excluded without
    any production-state change."""
    return int(
        tx.fetchval(
            "SELECT count(DISTINCT e.id) FROM episodes e "
            "JOIN seasons s ON s.id = e.season_id "
            "JOIN season_tracks st ON st.season_id = s.id "
            "JOIN episode_tracks et ON et.episode_id = e.id "
            + _EFFECTIVE_EPISODE_FINAL
            + "WHERE s.workflow_version = 'v3' "
            "AND st.cancelled_at IS NULL "
            "AND et.cancelled_at IS NULL "
            "AND ea.action = 'APPROVE' "
            "AND NOT EXISTS (SELECT 1 FROM approval_supersessions sup "
            "                WHERE sup.approval_event_id = ea.id) "
            "AND ea.created_at >= %s AND ea.created_at < %s",
            (window_start, window_end),
        )
        or 0
    )


def slo_below(count: int, window_days: int = SLO_WINDOW_DAYS) -> bool:
    """Below SLO iff ``4 × count < 5 × days`` — cross-multiplied, no division."""
    return SLO_REQUIRED_DENOMINATOR * count < SLO_REQUIRED_NUMERATOR * window_days


def buffer_days_ahead(tx: Tx, *, local_today: date) -> int:
    """Current approved full-episode obligations ahead of today, in days:
    distinct future Bangkok dates of scheduled posts bound to the episode's
    effective approval (A4's reader: latest DECIDED fact selected first, then
    judged — an ineffective latest decision binds nothing, so a stale-bound or
    resurrected approval's posts never count). A replacement post bound to the
    current effective approval does; promo/hook slot kinds never inflate the
    buffer; cancelled scopes are excluded."""
    return int(
        tx.fetchval(
            "SELECT count(DISTINCT (p.scheduled_utc AT TIME ZONE 'Asia/Bangkok')::date) "
            "FROM platform_posts p "
            "JOIN episodes e ON e.id = p.episode_id "
            "JOIN seasons s ON s.id = e.season_id "
            "JOIN season_tracks st ON st.season_id = s.id "
            "JOIN episode_tracks et ON et.episode_id = e.id "
            + _EFFECTIVE_EPISODE_FINAL
            + "WHERE s.workflow_version = 'v3' "
            "AND st.cancelled_at IS NULL "
            "AND et.cancelled_at IS NULL "
            "AND et.production_state = 'APPROVED' "
            "AND et.release_state IN ('UNSCHEDULED','SCHEDULED') "
            "AND p.state IN ('RELEASE_APPROVED','SCHEDULED') "
            "AND p.slot_kind = 'FULL_EPISODE' "
            "AND ea.action = 'APPROVE' "
            "AND NOT EXISTS (SELECT 1 FROM approval_supersessions sup "
            "                WHERE sup.approval_event_id = ea.id) "
            "AND (p.scheduled_utc AT TIME ZONE 'Asia/Bangkok')::date > %s "
            "AND p.approval_event_id = ea.id",
            (local_today,),
        )
        or 0
    )


def buffer_low(days_ahead: int) -> bool:
    return days_ahead < BUFFER_ALERT_BELOW_DAYS


def gate_active(tx: Tx, *, states: tuple[str, ...]) -> bool:
    """Whether any non-cancelled V3 season's release track sits in ``states``."""
    return bool(
        tx.fetchval(
            "SELECT EXISTS (SELECT 1 FROM season_tracks st "
            "JOIN seasons s ON s.id = st.season_id "
            "WHERE s.workflow_version = 'v3' AND st.cancelled_at IS NULL "
            "AND st.release_state = ANY(%s))",
            (list(states),),
        )
    )


def reporting_season_ids(tx: Tx) -> list[UUID]:
    """The reporting scope: the non-cancelled V3 seasons."""
    rows = tx.fetchall(
        "SELECT s.id FROM seasons s JOIN season_tracks st ON st.season_id = s.id "
        "WHERE s.workflow_version = 'v3' AND st.cancelled_at IS NULL ORDER BY s.id"
    )
    return [row["id"] for row in rows]


def catchup_count(tx: Tx, *, window_start: datetime, window_end: datetime) -> int:
    """Approved episodes over the catch-up window (reported, never alerted on)."""
    return slo_approved_count(tx, window_start=window_start, window_end=window_end)


def health(tx: Tx, *, now: datetime, interval_s: int) -> dict[str, Any]:
    """Spec §9.1.5 / N6-11: healthy iff the last SUCCEEDED tick's finish exists,
    is not in the future, and lies within 3 × the configured timer interval of
    the injected now. Skips confer nothing (OQ-3: a skip writes no row). Errors
    count per tick over the last 24 h (trigger and sweep-item failures both
    propagate into ``errors``)."""
    interval_s = int(interval_s)
    if interval_s < 1:
        raise ValueError(f"interval must be positive seconds, got {interval_s!r}")
    last = tx.fetchval("SELECT max(finished_at) FROM scheduler_ticks WHERE status = 'SUCCEEDED'")
    window_start = now - timedelta(hours=24)
    errors_24h = int(
        tx.fetchval(
            "SELECT coalesce(sum(jsonb_array_length(errors)), 0) FROM scheduler_ticks "
            "WHERE finished_at >= %s OR (status = 'RUNNING' AND started_at >= %s)",
            (window_start, window_start),
        )
        or 0
    )
    if last is None:
        return {
            "last_success_age_s": None,
            "interval_s": interval_s,
            "healthy": False,
            "errors_24h": errors_24h,
        }
    age_s = max(0, int((now - last).total_seconds())) if last <= now else None
    healthy = age_s is not None and age_s <= 3 * interval_s
    return {
        "last_success_age_s": age_s,
        "interval_s": interval_s,
        "healthy": bool(healthy),
        "errors_24h": errors_24h,
    }


def summary_date_window(claimed_date: date) -> tuple[datetime, datetime]:
    """The SLO window bounds, computed FROM THE CLAIMED DATE (never execution
    time — N6-8): the rolling 7 days ending at the claimed date's Bangkok
    midnight (exactly [end - 7 days, end))."""
    from zoneinfo import ZoneInfo

    end = datetime.combine(claimed_date, datetime.min.time(), tzinfo=ZoneInfo("Asia/Bangkok"))
    start = end - timedelta(days=SLO_WINDOW_DAYS)
    return start, end


__all__ = [
    "BUFFER_ALERT_BELOW_DAYS",
    "BUFFER_GATE_STATES",
    "BUFFER_TARGET_DAYS",
    "CATCHUP_WINDOW_DAYS",
    "SLO_GATE_STATES",
    "SLO_REQUIRED_DENOMINATOR",
    "SLO_REQUIRED_NUMERATOR",
    "SLO_WINDOW_DAYS",
    "buffer_days_ahead",
    "buffer_low",
    "catchup_count",
    "gate_active",
    "health",
    "reporting_season_ids",
    "slo_approved_count",
    "slo_below",
    "summary_date_window",
]

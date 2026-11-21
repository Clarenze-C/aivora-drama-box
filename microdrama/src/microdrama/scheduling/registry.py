"""The declarative W01–W12 schedule registry (T029; replaces the n8n exports).

Every automated trigger of the delivery architecture as one versioned,
code-native registry. Firing is a pure function of (registry, now): a schedule
due at an instant enqueues its durable job(s) through the frozen
``JobService`` — nothing else. No business rule lives here; the registry only
owns *when* work is proposed, never *whether* it may run (gates, budgets,
capabilities and idempotency all stay in the services).

Idempotency: each schedule's enqueues carry semantic keys derived from the
schedule id and the current period bucket, so a restarted or double-invoked
scheduler cannot double-fire a period (ON CONFLICT DO NOTHING, same as every
other producer).

Two schedules are special by design (W12): the janitors are independently
scheduled *actions*, not jobs — they sweep directly so a blocked queue can
never stop cleanup (SPEC §6/§8, T028).

Registry v2 (A6b §5): triggers are interval or calendar objects. A plain
``timedelta`` construction is coerced to an elapsed-interval trigger, so every
existing construction and test keeps its behaviour. The catalog derives the
**raw period token** for the durable ``scheduler_firings`` identity (a bucket
integer for interval triggers, the candidate's scheduled local date for
calendar triggers) while ``period_key`` keeps returning the prefixed
``sched:{schedule_id}:{token}`` form for job semantic keys (N6-3).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, time, timedelta
from zoneinfo import ZoneInfo

SCHEDULES_VERSION = "2"

# --- triggers (A6b §5) --------------------------------------------------------------------------


@dataclass(frozen=True)
class IntervalTrigger:
    """A fixed interval. ``eligibility='elapsed'`` (the V1 default) is due iff a
    full interval elapsed since the last durable firing; ``'bucket'`` is due iff
    the current bucket is unclaimed (new schedules only — N6-4)."""

    interval: timedelta
    eligibility: str = "elapsed"

    def __lt__(self, other: object) -> bool:
        return self.interval < other if isinstance(other, timedelta) else NotImplemented

    def __le__(self, other: object) -> bool:
        return self.interval <= other if isinstance(other, timedelta) else NotImplemented

    def __gt__(self, other: object) -> bool:
        return self.interval > other if isinstance(other, timedelta) else NotImplemented

    def __ge__(self, other: object) -> bool:
        return self.interval >= other if isinstance(other, timedelta) else NotImplemented


@dataclass(frozen=True)
class CalendarTrigger:
    """A wall-clock firing time in a fixed-offset zone (ICT, UTC+07:00 — no DST
    transitions in the IANA data). The period key is the candidate's scheduled
    local date; the candidate is the latest scheduled instant <= now (N6-8)."""

    local_time: time
    tz: str = "Asia/Bangkok"


# --- registry ------------------------------------------------------------------------------


@dataclass(frozen=True)
class Schedule:
    schedule_id: str
    workflow: str  # W01..W12 surface it belongs to
    interval: timedelta | IntervalTrigger | CalendarTrigger
    description: str

    def __post_init__(self) -> None:
        # N6-4: a plain timedelta keeps meaning elapsed eligibility, so every
        # existing construction (and the pinned registry tests) is unchanged.
        if isinstance(self.interval, timedelta):
            object.__setattr__(self, "interval", IntervalTrigger(self.interval))


class ScheduleCatalog:
    """The registry plus due-ness and semantic-key derivation (pure, no I/O)."""

    def __init__(self, schedules: tuple[Schedule, ...]) -> None:
        self._schedules = schedules

    @property
    def schedules(self) -> tuple[Schedule, ...]:
        return self._schedules

    def due(self, now: datetime, *, last_fired: dict[str, datetime]) -> list[Schedule]:
        """Schedules eligible for a firing decision at ``now``.

        Elapsed-interval schedules keep exactly today's gate (never due early);
        bucket-eligible and calendar schedules are always handed to the caller —
        their claim/watermark filter (§5 due rule) runs against the durable
        firing identity at fire time, not here.
        """
        due: list[Schedule] = []
        for schedule in self._schedules:
            trigger = schedule.interval
            if isinstance(trigger, CalendarTrigger):
                due.append(schedule)
                continue
            if trigger.eligibility == "bucket":
                due.append(schedule)
                continue
            last = last_fired.get(schedule.schedule_id)
            if last is None or now - last >= trigger.interval:
                due.append(schedule)
        return due

    def raw_period(self, schedule: Schedule, now: datetime) -> str:
        """The RAW period token stored on the firing row (§5, N6-3): a bucket
        integer for interval triggers, the candidate's scheduled local date for
        calendar triggers."""
        trigger = schedule.interval
        if isinstance(trigger, CalendarTrigger):
            return self.calendar_period(now, trigger)[1]
        bucket = int(now.timestamp() // trigger.interval.total_seconds())
        return str(bucket)

    def period_key(self, schedule: Schedule, now: datetime) -> str:
        """Stable per-period bucket: re-firing inside one period is a no-op.
        The prefix is mandatory on every job semantic key (N6-3)."""
        return f"sched:{schedule.schedule_id}:{self.raw_period(schedule, now)}"

    @staticmethod
    def calendar_period(now: datetime, trigger: CalendarTrigger) -> tuple[datetime, str]:
        """The latest scheduled instant <= ``now`` (as an aware UTC datetime) and
        its local date's ISO text. Midnight leaves the latest-due candidate
        unchanged; the candidate advances only past the scheduled time (N6R2-5)."""
        tz = ZoneInfo(trigger.tz)
        local_now = now.astimezone(tz)
        today = datetime.combine(local_now.date(), trigger.local_time, tzinfo=tz)
        if local_now >= today:
            candidate = today
        else:
            candidate = datetime.combine(
                local_now.date() - timedelta(days=1), trigger.local_time, tzinfo=tz
            )
        return candidate.astimezone(UTC), candidate.date().isoformat()

    @staticmethod
    def calendar_period_start(period_key: str, trigger: CalendarTrigger) -> datetime:
        """The claimed date's local midnight, as an aware UTC instant."""
        from datetime import date

        day = date.fromisoformat(period_key)
        return datetime.combine(day, time(0, 0), tzinfo=ZoneInfo(trigger.tz)).astimezone(UTC)


def default_catalog() -> ScheduleCatalog:
    """The standard pilot cadence (the automation plan's W01–W12 triggers)."""
    return ScheduleCatalog(
        (
            Schedule(
                "w01-research",
                "W01",
                timedelta(days=7),
                "Weekly bounded source research → season proposals (pre-Gate-1).",
            ),
            Schedule(
                "w02-compile-backstop",
                "W02",
                timedelta(days=7),
                "Reconciliation backstop: compile seasons whose Gate 1 approval did "
                "not enqueue it (the approval itself is the primary trigger).",
            ),
            Schedule(
                "w03-episode-cadence",
                "W03",
                timedelta(days=1),
                "Create the next PLANNED episode inside the approved scope's count "
                "(action — episode creation is cadence configuration).",
            ),
            Schedule(
                "w03-write",
                "W03",
                timedelta(days=1),
                "Daily cadence check: write the next episode inside the buffer rules.",
            ),
            Schedule(
                "w04-references",
                "W04",
                timedelta(days=1),
                "Daily reference/voice preparation for episodes with CURRENT scripts.",
            ),
            Schedule(
                "w05-render-dispatch",
                "W05",
                timedelta(minutes=15),
                "Claim the episode's owned pod and dispatch initial routed attempts "
                "for un-dispatched manifest shots (action).",
            ),
            Schedule(
                "w05-render-poll",
                "W05",
                timedelta(minutes=15),
                "Reconcile in-flight render operations (submit/poll/recover).",
            ),
            Schedule(
                "w06-edit",
                "W06",
                timedelta(hours=1),
                "Assemble episodes whose accepted shot set is complete (completeness "
                "is established against the CURRENT manifest before proposing).",
            ),
            Schedule(
                "w07-qa",
                "W07",
                timedelta(hours=1),
                "The QA continuation: technical on changed media, observation of the "
                "current master, comparison, repairs, then the review package.",
            ),
            Schedule(
                "w09-publish-submit",
                "W09",
                timedelta(minutes=5),
                "Submit due SCHEDULED slots whose dependencies are verified.",
            ),
            Schedule(
                "w09-publish-poll",
                "W09",
                timedelta(minutes=5),
                "Poll processing platform posts; reconcile ambiguous submissions.",
            ),
            Schedule(
                "w11-analytics",
                "W11",
                timedelta(hours=1),
                "Record due 24h/72h/7d windows; missing external data stays waiting.",
            ),
            Schedule(
                "w12-workers-janitor",
                "W12",
                timedelta(minutes=10),
                "Independent queue/budget-hold sweep (action, not a job).",
            ),
            Schedule(
                "w12-gpu-janitor",
                "W12",
                timedelta(minutes=10),
                "Independent orphan-pod/lease sweep (action, not a job).",
            ),
            # --- registry v2 (A6b §4-§5): the two V3 triggers -------------------
            Schedule(
                "v3-daily-summary",
                "W11",
                CalendarTrigger(time(9, 0)),
                "The 09:00 Bangkok daily summary: one summary.daily event plus "
                "buffer.low / slo.below while breaching (calendar, ATOMIC).",
            ),
            Schedule(
                "llm-reconciler",
                "W05",
                IntervalTrigger(timedelta(seconds=120), eligibility="bucket"),
                "The two-minute LLM reconciliation sweep under A0's audited "
                "own-worker contract (bucket eligibility bounds its cadence). "
                "Labelled W05 — the reconciliation surface: the registry's W labels "
                "are the W01..W12 surfaces (the pinned registry tests pin the set and "
                "pin W12 to exactly the two janitors), so the note's literal 'V3' "
                "label is recorded as a deviation in the build report.",
            ),
        )
    )


__all__ = [
    "SCHEDULES_VERSION",
    "CalendarTrigger",
    "IntervalTrigger",
    "Schedule",
    "ScheduleCatalog",
    "default_catalog",
]

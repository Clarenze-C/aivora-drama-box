"""S4 (A6b §5): calendar triggers, eligibility, catch-up and the cutover (A-T14 e,f).

Real PostgreSQL. The calendar candidate is the latest scheduled instant <= the
injected now and its period key is that candidate's scheduled local date; the
durable watermark per trigger refuses older candidates (clock rollback can never
resurrect a skipped period); catch-up fires at most the latest missed period
(there is no backlog storm); the one-time schedule_state -> scheduler_firings
cutover transfers watermarks exactly (fired_at verbatim, 'CUTOVER' rows) so no
period replays and no extra cadence episode appears at the upgrade.

Summary-emission cases (payloads, breaching alerts) live in this file only after
P7 pins the A6a contract (OQ-5).
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from uuid import UUID

import pytest

from microdrama.config import Settings
from microdrama.contracts.enums import ExecutionMode
from microdrama.persistence import Database
from microdrama.pipeline.world import build_pipeline_world
from microdrama.scheduling import (
    Schedule,
    ScheduleCatalog,
    TriggerScheduler,
    default_catalog,
)
from microdrama.testing.fakes import FakeClock

pytestmark = [pytest.mark.db]

# Wed 18 Nov 2026, 09:00 Bangkok = 02:00 UTC
WED_09 = datetime(2026, 11, 18, 2, 0, tzinfo=UTC)
WED_08 = datetime(2026, 11, 18, 1, 0, tzinfo=UTC)  # 08:00 Bangkok
WED_1030 = datetime(2026, 11, 18, 3, 30, tzinfo=UTC)  # 10:30 Bangkok
T0 = datetime(2026, 11, 18, 2, 0, tzinfo=UTC)


def _ns_world(db: Database) -> SimpleNamespace:
    return SimpleNamespace(db=db, fakes=SimpleNamespace(clock=FakeClock(T0)))


class _Quiet(TriggerScheduler):
    def _probe_a(self, tick_id, raw, instant, report) -> bool:
        report.actions.setdefault("probes", []).append("a")
        return self._claim_only("probe-a", raw, tick_id, instant)

    def _probe_b(self, tick_id, raw, instant, report) -> bool:
        report.actions.setdefault("probes", []).append("b")
        return self._claim_only("probe-b", raw, tick_id, instant)


def _firings(db: Database, trigger_id: str) -> list[dict]:
    with db.transaction(readonly=True) as tx:
        return [
            dict(r)
            for r in tx.fetchall(
                "SELECT period_key, period_start, fired_at, effect_mode "
                "FROM scheduler_firings WHERE trigger_id = %s ORDER BY fired_at, period_key",
                (trigger_id,),
            )
        ]


def _summary(db: Database) -> list[dict]:
    return _firings(db, "v3-daily-summary")


# --- the calendar candidate (N6-8, N6R2-5) ----------------------------------------------------


def test_catchup_at_wed_0800_claims_tuesday_and_advances_at_nine(db) -> None:
    """A Wed 08:00 run claims Tue's period; the Wed 10:00 run claims Wed's. The
    claimed date is the candidate's scheduled local date, never execution time;
    period_start is that date's local midnight (17:00 UTC the day before)."""
    scheduler = TriggerScheduler(_ns_world(db), default_catalog())
    first = scheduler.fire(now=WED_08, only={"v3-daily-summary"})
    assert "v3-daily-summary" in first.fired
    rows = _summary(db)
    assert [r["period_key"] for r in rows] == ["2026-11-17"]
    assert rows[0]["period_start"] == datetime(2026, 11, 16, 17, 0, tzinfo=UTC)
    assert rows[0]["fired_at"] == WED_08

    second = scheduler.fire(now=WED_1030, only={"v3-daily-summary"})
    assert "v3-daily-summary" in second.fired
    keys = [r["period_key"] for r in _summary(db)]
    assert keys == ["2026-11-17", "2026-11-18"]


def test_midnight_leaves_the_candidate_unchanged_nine_advances(db) -> None:
    """N6R2-5: at Wed 00:30 Bangkok the latest-due candidate is still Tue; 09:00
    advances it to Wed."""
    scheduler = TriggerScheduler(_ns_world(db), default_catalog())
    wed_0030 = datetime(2026, 11, 17, 17, 30, tzinfo=UTC)  # Wed 00:30 Bangkok
    scheduler.fire(now=wed_0030, only={"v3-daily-summary"})
    assert [r["period_key"] for r in _summary(db)] == ["2026-11-17"]
    # 08:59:59 still Tuesday's candidate -> already claimed -> nothing new
    wed_0859 = datetime(2026, 11, 18, 1, 59, 59, tzinfo=UTC)
    report = scheduler.fire(now=wed_0859, only={"v3-daily-summary"})
    assert report.fired == []
    assert [r["period_key"] for r in _summary(db)] == ["2026-11-17"]
    # 09:00:00 sharp advances to Wednesday
    report = scheduler.fire(now=WED_09, only={"v3-daily-summary"})
    assert report.fired == ["v3-daily-summary"]
    assert [r["period_key"] for r in _summary(db)] == ["2026-11-17", "2026-11-18"]


def test_backward_clock_never_resurrects_a_period(db) -> None:
    """N6-8: candidates older than the durable watermark never fire — calendar
    candidates compare as dates, bucket-eligible intervals as bucket integers."""
    scheduler = TriggerScheduler(_ns_world(db), default_catalog())
    scheduler.fire(now=WED_09, only={"v3-daily-summary", "llm-reconciler"})
    assert len(_summary(db)) == 1
    # clock rolled back a day: Tuesday's candidate is older than Wed's watermark
    tue_0800 = datetime(2026, 11, 17, 1, 0, tzinfo=UTC)
    report = scheduler.fire(now=tue_0800, only={"v3-daily-summary"})
    assert report.fired == []
    assert len(_summary(db)) == 1
    # the 120 s bucket trigger: an earlier bucket is refused the same way
    earlier = WED_09 - timedelta(seconds=60)
    report = scheduler.fire(now=earlier, only={"llm-reconciler"})
    assert report.fired == []
    reconciler_rows = _firings(db, "llm-reconciler")
    assert len(reconciler_rows) == 1


def test_bucket_eligibility_claims_each_120s_bucket_once(db) -> None:
    """The llm-reconciler's own cadence is bounded by its bucket: inside the
    bucket nothing re-fires; the next bucket claims once."""
    scheduler = TriggerScheduler(_ns_world(db), default_catalog())
    first = scheduler.fire(now=T0, only={"llm-reconciler"})
    assert first.fired == ["llm-reconciler"]
    inside = scheduler.fire(now=T0 + timedelta(seconds=119), only={"llm-reconciler"})
    assert inside.fired == []
    nxt = scheduler.fire(now=T0 + timedelta(seconds=120), only={"llm-reconciler"})
    assert nxt.fired == ["llm-reconciler"]
    rows = _firings(db, "llm-reconciler")
    assert len(rows) == 2
    assert rows[0]["period_key"] != rows[1]["period_key"]


def test_catchup_after_downtime_fires_only_the_latest_missed_period(db) -> None:
    """A-T14 (f): down Mon-Wed, resumed Wed 10:00 -> exactly one new firing
    (Wednesday's); Mon and Tue never replay."""
    scheduler = TriggerScheduler(_ns_world(db), default_catalog())
    scheduler.fire(now=datetime(2026, 11, 15, 3, 0, tzinfo=UTC), only={"v3-daily-summary"})
    # Monday claimed; "downtime" through Wed 10:00 Bangkok
    report = scheduler.fire(now=WED_1030, only={"v3-daily-summary"})
    assert report.fired == ["v3-daily-summary"]
    keys = [r["period_key"] for r in _summary(db)]
    assert keys == ["2026-11-15", "2026-11-18"], "Tue must never replay; Wed claims once"


def test_interval_multi_bucket_jump_claims_once_and_first_run_claims_once(db) -> None:
    """A-T14 (f): an interval trigger jumping several buckets claims only the
    latest; a first run ever claims the current latest-due period once."""
    catalog = ScheduleCatalog((Schedule("probe-a", "W", timedelta(hours=1), "hourly probe"),))
    scheduler = _Quiet(_ns_world(db), catalog)
    first = scheduler.fire(now=T0)
    assert first.fired == ["probe-a"]
    # three hours of "downtime": exactly one new claim at the current bucket
    report = scheduler.fire(now=T0 + timedelta(hours=3, minutes=1))
    assert report.fired == ["probe-a"]
    rows = _firings(db, "probe-a")
    assert len(rows) == 2
    bucket = int(T0.timestamp() // 3600)
    assert rows[0]["period_key"] == str(bucket)
    assert rows[1]["period_key"] == str(bucket + 3)


def test_claimed_period_is_never_refired_unique_key_backstop(db) -> None:
    """The unique (trigger, period) identity is the claim's backstop: a second
    claim of the same period is a no-op (ON CONFLICT DO NOTHING)."""
    catalog = ScheduleCatalog((Schedule("probe-a", "W", timedelta(hours=1), "hourly"),))
    scheduler = _Quiet(_ns_world(db), catalog)
    scheduler.fire(now=T0)
    scheduler.fire(now=T0 + timedelta(minutes=30))  # same bucket, not due anyway
    rows = _firings(db, "probe-a")
    assert len(rows) == 1


# --- the one-time cutover (N6-4, OQ-1) ---------------------------------------------------------


def _seed_cadence_season(db: Database) -> UUID:
    from microdrama.contracts.examples import season_scope
    from microdrama.contracts.hashing import canonical_hash
    from microdrama.persistence.db import insert_row
    from microdrama.testing.seed import seed_season

    scope = season_scope()
    scope_json = scope.model_dump(mode="json")
    with db.transaction() as tx:
        season_id = seed_season(tx, state="SEASON_APPROVED")
        insert_row(
            tx,
            "season_proposals",
            {
                "id": uuid.uuid4(),
                "season_id": season_id,
                "scope_version": 1,
                "scope": scope_json,
                "scope_hash": canonical_hash(scope),
                "status": "APPROVED",
            },
        )
    return season_id


def test_cutover_transfers_watermarks_exactly_no_replay_no_extra_episode(db, tmp_path) -> None:
    """The first fire after the upgrade transfers each schedule_state watermark
    verbatim (fired_at exact, effect_mode 'CUTOVER'), so a schedule fired 30 min
    ago is NOT due again: no immediate replay, no extra cadence episode, and
    schedule_state itself is untouched afterwards."""
    settings = Settings(
        execution_mode=ExecutionMode.OFFLINE_MOCK, object_store_root=tmp_path / "objects"
    )
    world = build_pipeline_world(settings, db)
    now = datetime(2026, 11, 18, 2, 0, tzinfo=UTC)
    season_id = _seed_cadence_season(db)
    legacy = now - timedelta(minutes=30)
    with db.transaction() as tx:
        for sid in ("w03-episode-cadence", "w03-write", "w05-render-dispatch"):
            tx.execute(
                "INSERT INTO schedule_state (schedule_id, last_fired_at) VALUES (%s, %s)",
                (sid, legacy),
            )
        with_state = tx.fetchall("SELECT schedule_id, last_fired_at FROM schedule_state ORDER BY 1")

    scheduler = TriggerScheduler(world, default_catalog())
    report = scheduler.fire(now=now)

    with db.transaction(readonly=True) as tx:
        cutovers = tx.fetchall(
            "SELECT trigger_id, period_key, period_start, fired_at FROM scheduler_firings "
            "WHERE effect_mode = 'CUTOVER' ORDER BY trigger_id"
        )
        state_after = tx.fetchall(
            "SELECT schedule_id, last_fired_at FROM schedule_state ORDER BY 1"
        )
        episodes = tx.fetchall(
            "SELECT count(*) AS c FROM episodes WHERE season_id = %s", (season_id,)
        )

    # the transfer is verbatim and provenance-marked
    assert {r["trigger_id"] for r in cutovers} == {
        "w03-episode-cadence",
        "w03-write",
        "w05-render-dispatch",
    }
    by_trigger = {r["trigger_id"]: r for r in cutovers}
    assert by_trigger["w03-episode-cadence"]["fired_at"] == legacy
    # the raw bucket token of the legacy instant, not of the transfer run
    cadence = next(s for s in default_catalog().schedules if s.schedule_id == "w03-episode-cadence")
    expected_bucket = str(int(legacy.timestamp() // cadence.interval.interval.total_seconds()))
    assert by_trigger["w03-episode-cadence"]["period_key"] == expected_bucket
    # schedule_state untouched (history preserved, never rewritten)
    assert [dict(r) for r in state_after] == [dict(r) for r in with_state]
    # a 30-minute-old watermark means the daily schedules are NOT due: no replay
    assert "w03-episode-cadence" not in report.fired
    assert "w03-write" not in report.fired
    assert episodes[0]["c"] == 0, "no extra cadence episode at the upgrade"


def test_cutover_is_idempotent_and_absent_schedules_fire_as_today(db, tmp_path) -> None:
    """A second fire adds no second CUTOVER row; schedules absent from
    schedule_state (the two new V3 triggers) fire immediately, exactly as
    today's due() treats a missing last_fired."""
    settings = Settings(
        execution_mode=ExecutionMode.OFFLINE_MOCK, object_store_root=tmp_path / "objects"
    )
    world = build_pipeline_world(settings, db)
    now = datetime(2026, 11, 18, 2, 0, tzinfo=UTC)
    with db.transaction() as tx:
        tx.execute(
            "INSERT INTO schedule_state (schedule_id, last_fired_at) VALUES (%s, %s)",
            ("w01-research", now - timedelta(minutes=30)),
        )
    scheduler = TriggerScheduler(world, default_catalog())
    scheduler.fire(now=now)
    scheduler.fire(now=now + timedelta(minutes=1))

    with db.transaction(readonly=True) as tx:
        cutovers = tx.fetchall(
            "SELECT trigger_id FROM scheduler_firings WHERE effect_mode = 'CUTOVER'"
        )
        w01_all = tx.fetchall(
            "SELECT effect_mode, count(*) AS c FROM scheduler_firings "
            "WHERE trigger_id = 'w01-research' GROUP BY effect_mode"
        )

    assert {r["trigger_id"] for r in cutovers} == {"w01-research"}
    modes = {r["effect_mode"]: r["c"] for r in w01_all}
    assert modes == {"CUTOVER": 1}, "no second transfer, and w01 not due again 1 min later"
    # the two new triggers (absent from schedule_state) fired as today
    for trigger in ("llm-reconciler", "v3-daily-summary"):
        rows = _firings(db, trigger)
        assert len(rows) == 1


def test_v1_job_keys_unchanged_after_cutover(db, tmp_path) -> None:
    """N6-3: after the cutover, an enqueue's semantic key keeps today's exact
    `sched:{schedule_id}:{bucket}:{entity}` bytes."""
    settings = Settings(
        execution_mode=ExecutionMode.OFFLINE_MOCK, object_store_root=tmp_path / "objects"
    )
    world = build_pipeline_world(settings, db)
    now = datetime(2026, 11, 18, 2, 0, tzinfo=UTC)
    from microdrama.testing.seed import seed_season

    with db.transaction() as tx:
        season_id = seed_season(tx, state="PROPOSED")
    scheduler = TriggerScheduler(world, default_catalog())
    report = scheduler.fire(now=now, only={"w01-research"})
    assert report.enqueued_jobs == 1
    with db.transaction(readonly=True) as tx:
        key = tx.fetchval("SELECT semantic_key FROM jobs")
    w01 = next(s for s in default_catalog().schedules if s.schedule_id == "w01-research")
    bucket = int(now.timestamp() // w01.interval.interval.total_seconds())
    assert key == f"sched:w01-research:{bucket}:{season_id}"

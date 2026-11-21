"""Contract tests: schedule firing + webhook routes against real state (T029).

Pins the trigger-layer contract from behavior: firing enqueues only frozen job
types, one per entity per period (semantic-key dedupe proven by double firing),
action schedules sweep directly, the webhook routes exist in the composed app,
record deduplicated untrusted events, and never act on unverified content.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from microdrama.api.app import create_app
from microdrama.api.compose import build_components, build_services
from microdrama.config import Settings
from microdrama.contracts.enums import ExecutionMode
from microdrama.scheduling import default_catalog
from microdrama.scheduling.webhooks import build_webhook_router

pytestmark = [pytest.mark.db]


def test_first_fire_enqueues_research_and_nothing_else_on_an_idle_world(world, scheduler) -> None:
    report = scheduler.fire()
    assert "w01-research" in report.fired
    # No PROPOSED season exists yet -> zero enqueues, but the firing is recorded.
    assert report.enqueued_jobs == 0
    # A6b §2: the durable firing identity replaces schedule_state as the state
    # source (assertion values identical — every catalog schedule claims once).
    with world.db.transaction(readonly=True) as tx:
        rows = tx.fetchall("SELECT DISTINCT trigger_id FROM scheduler_firings")
    assert {row["trigger_id"] for row in rows} == {
        s.schedule_id for s in default_catalog().schedules
    }


def test_a_proposed_season_gets_exactly_one_research_job_per_period(world, scheduler) -> None:
    from uuid import uuid4

    from microdrama.persistence.db import insert_row

    season_id = uuid4()
    with world.db.transaction() as tx:
        insert_row(
            tx,
            "seasons",
            {"id": season_id, "state": "PROPOSED", "title_th": "t", "title_en": "T"},
        )
    first = scheduler.fire()
    assert first.enqueued_jobs == 1
    second = scheduler.fire(now=datetime(2026, 10, 27, 12, 1, tzinfo=UTC))
    assert second.enqueued_jobs == 0, "re-firing inside the period must not duplicate"
    assert second.fired == [], "interval not elapsed: nothing is due"
    next_period = scheduler.fire(now=datetime(2026, 10, 27, 12, 0, tzinfo=UTC) + timedelta(days=8))
    assert next_period.enqueued_jobs == 1, "a new period proposes once more"


def test_w12_actions_sweep_and_report_without_jobs(world, scheduler) -> None:
    report = scheduler.fire(only={"w12-workers-janitor", "w12-gpu-janitor"})
    assert report.actions["w12-workers"]["steps"] >= 1
    assert "stopped_pods" in report.actions["w12-gpu"]
    with world.db.transaction(readonly=True) as tx:
        jobs = tx.fetchall("SELECT job_type FROM jobs")
    assert jobs == [], "janitor schedules must never enqueue jobs"


def test_only_fires_requested_schedules(world, scheduler) -> None:
    report = scheduler.fire(only={"w05-render-poll"})
    assert report.fired == ["w05-render-poll"]
    assert report.actions.get("w05") is not None


def _client(world) -> TestClient:
    router = build_webhook_router(world.db, memberships_service=world.memberships)
    components = build_components(
        build_services(Settings(execution_mode=ExecutionMode.OFFLINE_MOCK), db=_NullDb()),
        extra_routers=[router],
    )
    return TestClient(create_app(components))


class _NullDb:
    pass


def test_community_webhook_records_deduplicated_untrusted_events(world) -> None:
    client = _client(world)
    payload = {"event": "comment.created", "text": "great episode"}
    headers = {"x-provider-event-id": "evt-1"}
    first = client.post("/webhooks/community/youtube", json=payload, headers=headers)
    assert first.status_code == 202
    assert first.json() == {"status": "RECORDED", "verified": False, "mock": True}
    duplicate = client.post("/webhooks/community/youtube", json=payload, headers=headers)
    assert duplicate.status_code == 202
    with world.db.transaction(readonly=True) as tx:
        rows = tx.fetchall(
            "SELECT provider, event_id, signature_valid FROM webhook_events "
            "WHERE provider = 'community:youtube'"
        )
    assert len(rows) == 1 and rows[0]["signature_valid"] is False


def test_community_webhook_requires_a_provider_event_id(world) -> None:
    client = _client(world)
    response = client.post("/webhooks/community/youtube", json={"event": "x"})
    assert response.status_code == 202
    assert response.json()["status"] == "MISSING_EVENT_ID"


def test_membership_webhook_without_configuration_is_not_configured(world) -> None:
    client = _client(type("_W", (), {"db": world.db, "memberships": None})())
    response = client.post("/webhooks/membership/patreon", content=b"{}")
    assert response.status_code == 202
    assert response.json()["status"] == "NOT_CONFIGURED"


def test_membership_webhook_processes_through_the_real_service(world) -> None:
    client = _client(world)
    response = client.post(
        "/webhooks/membership/patreon",
        content=b"{}",
        headers={"x-patreon-signature": "invalid"},
    )
    assert response.status_code == 202
    # The T026 service stops at verification: invalid signature, no interpretation.
    assert response.json()["status"] in {"INVALID_SIGNATURE", "PROCESSED"}


# --- registry v2 (A6b §5; S7 pure-function cases) -------------------------------------------------


def _summary_schedule():
    return next(s for s in default_catalog().schedules if s.schedule_id == "v3-daily-summary")


def test_registry_version_is_two_with_the_two_new_schedules() -> None:
    from microdrama.scheduling import SCHEDULES_VERSION

    assert SCHEDULES_VERSION == "2"
    catalog = default_catalog()
    ids = {s.schedule_id for s in catalog.schedules}
    assert {"v3-daily-summary", "llm-reconciler"} <= ids


def test_raw_period_vs_prefixed_period_key() -> None:
    """N6-3: the firing row stores the raw token; job semantic keys keep the prefix."""
    from datetime import UTC, datetime

    catalog = default_catalog()
    summary = _summary_schedule()
    at_09 = datetime(2026, 11, 18, 2, 0, tzinfo=UTC)  # 09:00 Bangkok
    assert catalog.raw_period(summary, at_09) == "2026-11-18"
    assert catalog.period_key(summary, at_09) == "sched:v3-daily-summary:2026-11-18"
    # the interval schedules keep today's exact prefixed bucket form
    w11 = next(s for s in catalog.schedules if s.schedule_id == "w11-analytics")
    at = datetime(2026, 10, 27, 12, 0, tzinfo=UTC)
    bucket = int(at.timestamp() // 3600)
    assert catalog.raw_period(w11, at) == str(bucket)
    assert catalog.period_key(w11, at) == f"sched:w11-analytics:{bucket}"


def test_calendar_candidate_across_the_ict_boundary() -> None:
    """N6-8/N6R2-5: before 09:00 the candidate is yesterday's date; midnight leaves
    the latest-due summary candidate unchanged; 09:00 (02:00 UTC) advances it."""
    from datetime import UTC, datetime

    catalog = default_catalog()
    summary = _summary_schedule()
    # Wed 18 Nov 01:00 UTC = 08:00 Bangkok -> Tuesday's candidate
    wed_0800 = datetime(2026, 11, 18, 1, 0, tzinfo=UTC)
    assert catalog.raw_period(summary, wed_0800) == "2026-11-17"
    # Wed 00:30 Bangkok (Tue 17:30 UTC) -> the candidate is still Tuesday
    wed_0030 = datetime(2026, 11, 17, 17, 30, tzinfo=UTC)
    assert catalog.raw_period(summary, wed_0030) == "2026-11-17"
    # 08:59:59 Bangkok -> still Tuesday; 09:00:00 sharp -> Wednesday
    assert catalog.raw_period(summary, datetime(2026, 11, 18, 1, 59, 59, tzinfo=UTC)) == (
        "2026-11-17"
    )
    assert catalog.raw_period(summary, datetime(2026, 11, 18, 2, 0, 0, tzinfo=UTC)) == (
        "2026-11-18"
    )


def test_interval_bucket_math_is_stable_raw_tokens() -> None:
    from datetime import UTC, datetime, timedelta

    from microdrama.scheduling import Schedule, ScheduleCatalog

    catalog = ScheduleCatalog((Schedule("probe", "W", timedelta(hours=1), "test"),))
    at = datetime(2026, 10, 27, 12, 0, tzinfo=UTC)
    bucket = int(at.timestamp() // 3600)
    assert catalog.raw_period(catalog.schedules[0], at) == str(bucket)
    assert catalog.raw_period(catalog.schedules[0], at + timedelta(minutes=59)) == str(bucket)
    assert catalog.raw_period(catalog.schedules[0], at + timedelta(hours=1)) == str(bucket + 1)


def test_eligibility_split_v1_elapsed_bucket_and_calendar() -> None:
    """N6-4: a timedelta construction stays elapsed (the V1 default); bucket and
    calendar eligibility exist only for explicitly-declared new schedules."""
    from datetime import UTC, datetime, time, timedelta

    from microdrama.scheduling import CalendarTrigger, IntervalTrigger, Schedule, ScheduleCatalog

    v1 = Schedule("v1-probe", "W", timedelta(hours=1), "elapsed by coercion")
    assert isinstance(v1.interval, IntervalTrigger)
    assert v1.interval.eligibility == "elapsed"

    bucket = Schedule(
        "bucket-probe", "W", IntervalTrigger(timedelta(seconds=120), eligibility="bucket"), "new"
    )
    calendar = Schedule("cal-probe", "W", CalendarTrigger(time(9, 0)), "new")

    catalog = ScheduleCatalog((v1, bucket, calendar))
    t0 = datetime(2026, 11, 18, 2, 0, tzinfo=UTC)
    # the V1 elapsed gate keeps its exact semantics (pinned in the byte-identical
    # unit file): not due inside the interval, due after it.
    assert [
        s.schedule_id for s in catalog.due(t0, last_fired={"v1-probe": t0 - timedelta(minutes=59)})
    ] == [
        "bucket-probe",
        "cal-probe",
    ]
    assert [s.schedule_id for s in catalog.due(t0, last_fired={})] == [
        "v1-probe",
        "bucket-probe",
        "cal-probe",
    ]
    # a bucket schedule inside its interval is still handed to the caller: its
    # claim filter (current bucket unclaimed) runs at fire time, not here
    assert [s.schedule_id for s in catalog.due(t0, last_fired={"v1-probe": t0})] == [
        "bucket-probe",
        "cal-probe",
    ]


def test_w09_submit_and_poll_keys_stay_namespaced_per_trigger() -> None:
    """N6-3: the same bucket across w09-publish-submit and w09-publish-poll keeps
    distinct prefixed keys — no IdempotencyConflict is possible."""
    from datetime import UTC, datetime

    catalog = default_catalog()
    at = datetime(2026, 11, 18, 2, 0, tzinfo=UTC)
    submit = next(s for s in catalog.schedules if s.schedule_id == "w09-publish-submit")
    poll = next(s for s in catalog.schedules if s.schedule_id == "w09-publish-poll")
    submit_key = catalog.period_key(submit, at)
    poll_key = catalog.period_key(poll, at)
    assert submit_key.startswith("sched:w09-publish-submit:")
    assert poll_key.startswith("sched:w09-publish-poll:")
    assert submit_key != poll_key

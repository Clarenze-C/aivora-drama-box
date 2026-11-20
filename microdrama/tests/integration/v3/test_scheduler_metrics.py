"""S5 (A6b §6): the metric definitions and health (spec §9.1.5; master §9.4).

Real PostgreSQL against seeded V3 rows. Authority is A4's effective_approval
rule in SQL: reapproval counts once, a superseded approval drops out, supersede
→ reapprove restores the episode under the replacement's timestamp; cancelled
scopes (episode and season ancestor) drop without any production-state change.
The buffer counts distinct future Bangkok dates of FULL_EPISODE posts bound to
the effective approval; gating hides each metric outside its activation states;
rates stay integers (cross-multiplied); health needs a non-future successful
tick within 3 × the interval, and skips confer nothing.

Seeding note: ``approval_events.created_at`` is server clock-forced (0007:
audit time, never caller-supplied), so the SLO window tests claim a Bangkok
date two days ahead — every freshly seeded approval then falls inside its
window, and a window that closed a second ago excludes them all.
"""

from __future__ import annotations

import uuid
from datetime import UTC, date, datetime, timedelta
from uuid import UUID
from zoneinfo import ZoneInfo

import psycopg
import pytest

from microdrama.persistence import Database
from microdrama.persistence.db import jsonb
from microdrama.scheduling import metrics

pytestmark = [pytest.mark.db]

NOW = datetime(2026, 11, 18, 2, 0, tzinfo=UTC)  # 09:00 Bangkok, the summary instant
CLAIMED = date(2026, 11, 18)  # the buffer's parameterised local today
BANGKOK = ZoneInfo("Asia/Bangkok")

# the SLO tests claim two days ahead (see the module docstring)
SLO_CLAIMED = (datetime.now(UTC) + timedelta(days=2)).astimezone(BANGKOK).date()
SLO_WINDOW_START, SLO_WINDOW_END = metrics.summary_date_window(SLO_CLAIMED)


def _owner_session(conn) -> tuple[UUID, UUID]:
    owner, session = uuid.uuid4(), uuid.uuid4()
    conn.execute(
        "INSERT INTO owners (id, username, password_hash, active) VALUES (%s, %s, 'x', true)",
        (owner, f"s5-{owner.hex[:8]}"),
    )
    conn.execute(
        "INSERT INTO human_sessions (id, owner_id, token_hash, csrf_token_hash, expires_at) "
        "VALUES (%s, %s, %s, %s, now() + interval '1 hour')",
        (session, owner, f"tok-{session.hex}", f"csrf-{session.hex}"),
    )
    return owner, session


def _v3_season(conn, *, release_state: str = "RELEASING", cancelled: bool = False):
    season_id = uuid.uuid4()
    conn.execute(
        "INSERT INTO seasons (id, state, title_th, title_en, workflow_version) "
        "VALUES (%s, 'PROPOSED', 'v3', 'v3', 'v3')",
        (season_id,),
    )
    conn.execute(
        "INSERT INTO season_tracks (id, season_id, planning_state, release_state, "
        "cancelled_at) VALUES (%s, %s, 'STORY_LOCKED', %s, %s)",
        (uuid.uuid4(), season_id, release_state, NOW if cancelled else None),
    )
    return season_id


def _episode(conn, season_id: UUID, *, approved: bool = False, cancelled: bool = False):
    episode_id = uuid.uuid4()
    conn.execute(
        "INSERT INTO episodes (id, season_id, episode_number, state, approved_scope_hash) "
        "VALUES (%s, %s, (SELECT coalesce(max(episode_number), 0) + 1 FROM episodes "
        "WHERE season_id = %s), 'PLANNED', %s)",
        (episode_id, season_id, season_id, "2" * 64),
    )
    conn.execute(
        "INSERT INTO episode_tracks (id, episode_id, production_state, release_state, "
        "cancelled_at) VALUES (%s, %s, %s, %s, %s)",
        (
            uuid.uuid4(),
            episode_id,
            "APPROVED" if approved else "PLANNED",
            "SCHEDULED" if approved else "UNSCHEDULED",
            NOW if cancelled else None,
        ),
    )
    return episode_id


def _approve(conn, episode_id: UUID, *, superseded_by: UUID | None = None) -> UUID:
    """A decided EPISODE_FINAL APPROVE for a V3 episode: gate activation + the
    V3 decision identity (0030 validates the pair) + the READY package with its
    aligned caption the gate-2 guards require. created_at is the server clock."""
    owner, session = _owner_session(conn)
    approval_id = uuid.uuid4()
    package_hash = uuid.uuid4().hex + uuid.uuid4().hex[:32].ljust(32, "0")
    caption_id = uuid.uuid4()
    conn.execute(
        "UPDATE caption_tracks SET state = 'SUPERSEDED' WHERE episode_id = %s "
        "AND locale = 'th' AND state = 'CURRENT'",
        (episode_id,),
    )
    conn.execute(
        "INSERT INTO caption_tracks (id, episode_id, locale, version, timing_source, "
        "body, body_hash, state) VALUES (%s, %s, 'th', (SELECT coalesce(max(version), 0) + 1 "
        "FROM caption_tracks WHERE episode_id = %s), 'ACTUAL_AUDIO_ALIGNMENT', "
        "'{}'::jsonb, %s, 'CURRENT')",
        (caption_id, episode_id, episode_id, "3" * 64),
    )
    conn.execute(
        "INSERT INTO release_packages (id, episode_id, version, package_hash, body, "
        "media_hashes, management_policy_hash, release_scope_hash, status) VALUES "
        "(%s, %s, (SELECT coalesce(max(version), 0) + 1 FROM release_packages "
        "WHERE episode_id = %s), %s, %s, '[]'::jsonb, %s, %s, 'READY')",
        (
            uuid.uuid4(),
            episode_id,
            episode_id,
            package_hash,
            jsonb({"caption_track_ids": [str(caption_id)]}),
            "e" * 64,
            "f" * 64,
        ),
    )
    revision = int(
        conn.execute(
            "SELECT coalesce(max(expected_revision), -1) + 1 FROM approval_events "
            "WHERE entity_type = 'episode' AND entity_id = %s",
            (episode_id,),
        ).fetchone()[0]
    )
    activation_id = uuid.uuid4()
    conn.execute(
        "INSERT INTO gate_activations (id, gate_type, season_id, episode_id, "
        "binding_sha256, content_revision, decision_revision) VALUES "
        "(%s, 'EPISODE_FINAL', (SELECT season_id FROM episodes WHERE id = %s), %s, "
        "%s, 0, %s)",
        (activation_id, episode_id, episode_id, "b" * 64, revision),
    )
    conn.execute(
        "INSERT INTO approval_events (id, gate_type, action, entity_type, entity_id, "
        "expected_revision, package_hash, media_hashes, management_policy_hash, "
        "release_scope_hash, actor_owner_id, actor_session_id, idempotency_key, "
        "command_hash, activation_id) "
        "VALUES (%s, 'EPISODE_FINAL', 'APPROVE', 'episode', %s, %s, %s, "
        "'[\"sha\"]'::jsonb, %s, %s, %s, %s, %s, %s, %s)",
        (
            approval_id,
            episode_id,
            revision,
            package_hash,
            "b" * 64,
            "f" * 64,
            owner,
            session,
            f"s5-{approval_id.hex}",
            "c" * 64,
            activation_id,
        ),
    )
    conn.execute(
        "INSERT INTO gate_activation_events (id, activation_id, kind, approval_event_id) "
        "VALUES (%s, %s, 'DECIDED', %s)",
        (uuid.uuid4(), activation_id, approval_id),
    )
    if superseded_by is not None:
        conn.execute(
            "INSERT INTO approval_supersessions (id, approval_event_id, amendment_id) "
            "VALUES (%s, %s, %s)",
            (uuid.uuid4(), approval_id, superseded_by),
        )
    return approval_id


def _amendment(conn, season_id: UUID) -> UUID:
    from tests.integration.persistence.test_migrations import (
        _A4_AMENDMENT_INSERT,
        _a4_amendment_values,
    )

    row = conn.execute(
        "SELECT so.owner_id FROM season_owners so WHERE so.season_id = %s LIMIT 1",
        (season_id,),
    ).fetchone()
    owner, session = _owner_session(conn)
    if row is not None:
        owner = row[0]
    else:
        conn.execute(
            "INSERT INTO season_owners (season_id, owner_id, source) "
            "VALUES (%s, %s, 'CREATOR_AT_CREATION')",
            (season_id, owner),
        )
    amendment_id = uuid.uuid4()
    values = _a4_amendment_values(season_id, owner, session, f"s5-{amendment_id.hex}")
    conn.execute(_A4_AMENDMENT_INSERT, (amendment_id, *values[1:]))
    return amendment_id


def _post(
    conn,
    episode_id: UUID,
    approval_id: UUID,
    *,
    scheduled_utc: datetime,
    slot_kind: str = "FULL_EPISODE",
    state: str = "SCHEDULED",
):
    package_id = uuid.uuid4()
    conn.execute(
        "INSERT INTO release_packages (id, episode_id, version, package_hash, body, "
        "media_hashes, management_policy_hash, release_scope_hash, status) VALUES "
        "(%s, %s, (SELECT coalesce(max(version), 0) + 1 FROM release_packages "
        "WHERE episode_id = %s), %s, '{}'::jsonb, '[]'::jsonb, %s, %s, 'READY')",
        (
            package_id,
            episode_id,
            episode_id,
            uuid.uuid4().hex + uuid.uuid4().hex[:32].ljust(32, "0"),
            "e" * 64,
            "f" * 64,
        ),
    )
    asset_id = uuid.uuid4()
    conn.execute(
        "INSERT INTO assets (id, asset_kind, object_key, sha256, size_bytes, media_type, "
        "media, descriptor, state, provenance, episode_id) VALUES "
        "(%s, 'VIDEO', %s, %s, 1, 'video/mp4', %s, '{}'::jsonb, 'ACCEPTED', "
        "'FAKE_SYNTHETIC', %s)",
        (
            asset_id,
            f"renders/{asset_id}",
            "1" * 64,
            jsonb({"media_type": "video/mp4", "duration_ms": 1000}),
            episode_id,
        ),
    )
    post_id = uuid.uuid4()
    conn.execute(
        "INSERT INTO platform_posts (id, series_id, episode_id, part, locale, platform, "
        "account_ref, release_slot, dedupe_key, slot_kind, required, release_package_id, "
        "approval_event_id, asset_id, asset_sha256, state, iana_zone, local_time, "
        "scheduled_utc, client_token) VALUES "
        "(%s, %s, %s, 0, 'th', 'TIKTOK', 'acct', 'slot-1', %s, %s, true, %s, %s, %s, %s, "
        "%s, 'Asia/Bangkok', '19:00', %s, %s)",
        (
            post_id,
            uuid.uuid4(),
            episode_id,
            uuid.uuid4().hex + uuid.uuid4().hex[:32].ljust(32, "0"),
            slot_kind,
            package_id,
            approval_id,
            asset_id,
            "1" * 64,
            state,
            scheduled_utc,
            f"tok-{uuid.uuid4().hex}",
        ),
    )
    return post_id


# --- authority (N6-9, N6R2-3) ---------------------------------------------------------------


def test_slo_counts_distinct_episodes_and_respects_the_window(db: Database) -> None:
    with psycopg.connect(db.dsn) as conn:
        season = _v3_season(conn)
        inside = _episode(conn, season, approved=True)
        # reapproval: the same episode counts ONCE
        _approve(conn, inside)
        _approve(conn, inside)
        # multiple seasons aggregate
        season2 = _v3_season(conn)
        _approve(conn, _episode(conn, season2, approved=True))

    with db.transaction(readonly=True) as tx:
        count = metrics.slo_approved_count(
            tx, window_start=SLO_WINDOW_START, window_end=SLO_WINDOW_END
        )
        # a window that closed a second ago excludes every fresh approval
        past = metrics.slo_approved_count(
            tx,
            window_start=datetime.now(UTC) - timedelta(days=7),
            window_end=datetime.now(UTC) - timedelta(seconds=1),
        )
    assert count == 2, "inside+reapprove once, season2 once"
    assert past == 0, "the same approvals outside the window do not count"


def test_slo_supersede_reapprove_restores_under_the_replacement(db: Database) -> None:
    with psycopg.connect(db.dsn) as conn:
        season = _v3_season(conn)
        episode = _episode(conn, season, approved=True)
        amendment = _amendment(conn, season)
        _approve(conn, episode, superseded_by=amendment)
    with db.transaction(readonly=True) as tx:
        after_supersede = metrics.slo_approved_count(
            tx, window_start=SLO_WINDOW_START, window_end=SLO_WINDOW_END
        )
    assert after_supersede == 0, "a superseded approval has no current authority"
    with psycopg.connect(db.dsn) as conn:
        _approve(conn, episode)  # the replacement approval, later by the clock
    with db.transaction(readonly=True) as tx:
        after_reapprove = metrics.slo_approved_count(
            tx, window_start=SLO_WINDOW_START, window_end=SLO_WINDOW_END
        )
    assert after_reapprove == 1, "supersede -> reapprove restores the episode"


def test_cancellation_excludes_without_production_state_change(db: Database) -> None:
    with psycopg.connect(db.dsn) as conn:
        season = _v3_season(conn)
        kept = _episode(conn, season, approved=True)
        _approve(conn, kept)
        # a cancelled EPISODE scope (cancelled_at only — no state change)
        gone_episode = _episode(conn, season, approved=True)
        _approve(conn, gone_episode)
        conn.execute(
            "UPDATE episode_tracks SET cancelled_at = %s WHERE episode_id = %s",
            (NOW, gone_episode),
        )
        # an episode under a CANCELLED SEASON ancestor
        cancelled_season = _v3_season(conn, cancelled=True)
        gone_via_season = _episode(conn, cancelled_season, approved=True)
        _approve(conn, gone_via_season)
    with db.transaction(readonly=True) as tx:
        count = metrics.slo_approved_count(
            tx, window_start=SLO_WINDOW_START, window_end=SLO_WINDOW_END
        )
        seasons = metrics.reporting_season_ids(tx)
    assert count == 1
    assert seasons == [season]


def test_authority_never_resurrects_an_older_approval(db: Database) -> None:
    """A4's reader rule (the note's binding arbiter): the scope's LATEST DECIDED
    EPISODE_FINAL fact is selected first — by the persisted monotonic ``seq`` —
    and supersession is judged on THAT decision, never by pre-filtering
    superseded candidates away. Pre-filtering would resurrect the older APPROVE
    and corrupt both the SLO count and the buffer binding."""
    with psycopg.connect(db.dsn) as conn:
        season = _v3_season(conn)
        episode = _episode(conn, season, approved=True)
        older = _approve(conn, episode)  # the older APPROVE
        amendment = _amendment(conn, season)
        _approve(conn, episode, superseded_by=amendment)  # the LATEST decision, invalidated
        # a post still bound to the older approval: with the older approval
        # resurrected it would count toward the buffer
        _post(conn, episode, older, scheduled_utc=datetime.now(UTC) + timedelta(days=2))
    with db.transaction(readonly=True) as tx:
        count = metrics.slo_approved_count(
            tx, window_start=SLO_WINDOW_START, window_end=SLO_WINDOW_END
        )
        days = metrics.buffer_days_ahead(tx, local_today=CLAIMED)
    assert count == 0, "a superseded latest decision answers NOT approved — no resurrection"
    assert days == 0, "nothing binds while the scope has no effective approval"


# --- buffer scope (N6-9, N6R2-3) ---------------------------------------------------------------


def test_buffer_counts_distinct_future_dates_of_bound_posts(db: Database) -> None:
    with psycopg.connect(db.dsn) as conn:
        season = _v3_season(conn)
        ep1 = _episode(conn, season, approved=True)
        approval = _approve(conn, ep1)
        # two posts on the SAME future Bangkok date count once
        _post(conn, ep1, approval, scheduled_utc=NOW + timedelta(days=1))
        _post(conn, ep1, approval, scheduled_utc=NOW + timedelta(days=1, hours=2))
        # a distinct future date counts
        _post(conn, ep1, approval, scheduled_utc=NOW + timedelta(days=2))
        # a PAST date never counts
        _post(conn, ep1, approval, scheduled_utc=NOW - timedelta(days=1))
        # non-full-episode slot kinds never inflate the buffer
        _post(conn, ep1, approval, scheduled_utc=NOW + timedelta(days=3), slot_kind="PROMO_CUT")
        _post(conn, ep1, approval, scheduled_utc=NOW + timedelta(days=3), slot_kind="HOOK")
    with db.transaction(readonly=True) as tx:
        days = metrics.buffer_days_ahead(tx, local_today=CLAIMED)
    assert days == 2


def test_buffer_stale_bound_excluded_replacement_counts(db: Database) -> None:
    with psycopg.connect(db.dsn) as conn:
        season = _v3_season(conn)
        episode = _episode(conn, season, approved=True)
        amendment = _amendment(conn, season)
        stale = _approve(conn, episode, superseded_by=amendment)
        replacement = _approve(conn, episode)
        # a post still bound to the superseded approval never counts
        _post(conn, episode, stale, scheduled_utc=NOW + timedelta(days=1))
        # the replacement-bound post counts
        _post(conn, episode, replacement, scheduled_utc=NOW + timedelta(days=2))
    with db.transaction(readonly=True) as tx:
        days = metrics.buffer_days_ahead(tx, local_today=CLAIMED)
    assert days == 1


def test_buffer_alert_boundary(db: Database) -> None:
    assert metrics.buffer_low(1) and metrics.buffer_low(0)
    assert not metrics.buffer_low(2) and not metrics.buffer_low(3)


# --- activation gating (OQ-4) --------------------------------------------------------------------


def test_gating_hides_metrics_outside_their_states(db: Database) -> None:
    with psycopg.connect(db.dsn) as conn:
        _v3_season(conn, release_state="CALENDAR_PROPOSED")
    with db.transaction(readonly=True) as tx:
        assert not metrics.gate_active(tx, states=metrics.BUFFER_GATE_STATES)
        assert not metrics.gate_active(tx, states=metrics.SLO_GATE_STATES)
    with psycopg.connect(db.dsn) as conn:
        _v3_season(conn, release_state="LAUNCH_APPROVED")
    with db.transaction(readonly=True) as tx:
        assert metrics.gate_active(tx, states=metrics.BUFFER_GATE_STATES)
        assert not metrics.gate_active(tx, states=metrics.SLO_GATE_STATES)
    with psycopg.connect(db.dsn) as conn:
        _v3_season(conn, release_state="RELEASING")
    with db.transaction(readonly=True) as tx:
        assert metrics.gate_active(tx, states=metrics.BUFFER_GATE_STATES)
        assert metrics.gate_active(tx, states=metrics.SLO_GATE_STATES)


# --- integers (N6-5) ---------------------------------------------------------------------------


def test_slo_rates_stay_integers_at_the_boundary(db: Database) -> None:
    # 1.25/day over 7 days: 9 approved is at SLO, 8 is below (4×8 < 5×7)
    assert metrics.slo_below(8, window_days=7)
    assert not metrics.slo_below(9, window_days=7)
    assert metrics.slo_below(0) and not metrics.slo_below(35, window_days=28)


def test_metric_payloads_carry_the_pinned_integer_fields(db: Database) -> None:
    """The P7 payload's integer contract: every emitted block passes the
    persistence float guard (jsonb refuses floats at any depth) and the SLO
    fields cross-multiply (N6-5)."""
    block = {
        "approved_count": 9,
        "window_days": metrics.SLO_WINDOW_DAYS,
        "required_numerator": metrics.SLO_REQUIRED_NUMERATOR,
        "required_denominator": metrics.SLO_REQUIRED_DENOMINATOR,
        "catchup_count": 3,
        "catchup_window_days": metrics.CATCHUP_WINDOW_DAYS,
    }
    with db.transaction() as tx:
        tx.execute("SELECT %s::jsonb", (jsonb(block),))  # refuses any float inside
    assert all(isinstance(block[k], int) for k in block)


# --- health (N6-11) -----------------------------------------------------------------------------


def _tick(
    db: Database,
    *,
    status: str,
    finished_at: datetime | None,
    errors: list[str] | None = None,
    started_at: datetime | None = None,
) -> None:
    with db.transaction() as tx:
        tx.execute(
            "INSERT INTO scheduler_ticks (id, started_at, finished_at, host, pid, status, "
            "errors) VALUES (%s, %s, %s, 's5-host', 7, %s, %s)",
            (uuid.uuid4(), started_at or NOW, finished_at, status, jsonb(errors or [])),
        )


def test_health_passes_within_three_intervals(db: Database) -> None:
    _tick(db, status="SUCCEEDED", finished_at=NOW - timedelta(seconds=170))
    with db.transaction(readonly=True) as tx:
        result = metrics.health(tx, now=NOW, interval_s=60)
    assert result["healthy"] is True
    assert result["last_success_age_s"] == 170
    assert result["interval_s"] == 60


def test_health_stale_and_future_fail(db: Database) -> None:
    _tick(db, status="SUCCEEDED", finished_at=NOW - timedelta(seconds=181))
    with db.transaction(readonly=True) as tx:
        assert metrics.health(tx, now=NOW, interval_s=60)["healthy"] is False
    _tick(db, status="SUCCEEDED", finished_at=NOW + timedelta(minutes=5))
    with db.transaction(readonly=True) as tx:
        result = metrics.health(tx, now=NOW, interval_s=60)
    assert result["healthy"] is False
    assert result["last_success_age_s"] is None, "a future timestamp has no age"


def test_health_never_succeeded_and_skips_confer_nothing(db: Database) -> None:
    with db.transaction(readonly=True) as tx:
        result = metrics.health(tx, now=NOW, interval_s=60)
    assert result["healthy"] is False and result["last_success_age_s"] is None
    # a FAILED tick is not a success; a skip wrote nothing at all
    _tick(db, status="FAILED", finished_at=NOW - timedelta(seconds=10), errors=["w01-research: x"])
    with db.transaction(readonly=True) as tx:
        result = metrics.health(tx, now=NOW, interval_s=60)
    assert result["healthy"] is False
    assert result["errors_24h"] == 1


def test_health_counts_trigger_and_sweep_item_errors(db: Database) -> None:
    _tick(
        db,
        status="SUCCEEDED",
        finished_at=NOW - timedelta(seconds=30),
        errors=["w01-research: trigger failure", "w05-render-dispatch: shot sh1: item failure"],
    )
    with db.transaction(readonly=True) as tx:
        result = metrics.health(tx, now=NOW, interval_s=60)
    assert result["errors_24h"] == 2

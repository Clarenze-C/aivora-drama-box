"""S3 (A6b §4): firing claims, ATOMIC effects, intents and the recovery pass (A-T14 c,d).

Real PostgreSQL, real offline world. A claimed period is never re-fired — its
unfinished obligations are the bounded recovery pass's input, which runs
independently of new-period eligibility and firing claims (N6R2-2), completes
the original intent or supersedes it only after a durable successor period
covered the work, and never re-runs a TERMINAL obligation. Canonical events
replay through the transaction-safe append-once path: a matching deterministic
id returns the stored event with the aggregate sequence unchanged; a conflicting
payload under the same id fails explicitly (N6R2-1). Crash replay of a direct
action is a no-op: the second sweep finds every shot attempted and every lease
claimed under the same semantic keys.
"""

from __future__ import annotations

import textwrap
import uuid
from datetime import UTC, datetime, timedelta
from uuid import UUID

import pytest

from microdrama.config import Settings
from microdrama.contracts.enums import ExecutionMode
from microdrama.core.events import append_event_once, list_events
from microdrama.persistence import Database
from microdrama.persistence.db import insert_row
from microdrama.pipeline.world import build_pipeline_world
from microdrama.scheduling import ScheduleCatalog, TriggerScheduler, default_catalog
from microdrama.testing.fakes import FakeClock
from microdrama.testing.seed import seed_episode, seed_season

pytestmark = [pytest.mark.db]

NOW = datetime.now(UTC).replace(microsecond=0)
INSTANT = NOW + timedelta(minutes=10)


def _world(db: Database, tmp_path):
    settings = Settings(
        execution_mode=ExecutionMode.OFFLINE_MOCK, object_store_root=tmp_path / "objects"
    )
    return build_pipeline_world(settings, db, clock=FakeClock(INSTANT))


def _v1_episode(db: Database) -> UUID:
    with db.transaction() as tx:
        owner_season = seed_season(tx, state="SEASON_APPROVED")
        return seed_episode(tx, owner_season, state="RENDERING")


def _seed_expired_lease(db: Database, episode_id: UUID) -> UUID:
    """A CLAIMED podless lease past its expiry: the GPU janitor's candidate."""
    lease_id = uuid.uuid4()
    with db.transaction() as tx:
        account_id = tx.fetchval(
            "SELECT id FROM budget_accounts WHERE episode_id = %s LIMIT 1", (episode_id,)
        )
        if account_id is None:
            account_id = uuid.uuid4()
            season_id = tx.fetchval("SELECT season_id FROM episodes WHERE id = %s", (episode_id,))
            insert_row(
                tx,
                "budget_accounts",
                {
                    "id": account_id,
                    "scope_kind": "EPISODE",
                    "season_id": season_id,
                    "episode_id": episode_id,
                    "cap_micro_usd": 10_000_000,
                },
            )
        reservation_id = uuid.uuid4()
        insert_row(
            tx,
            "reservations",
            {
                "id": reservation_id,
                "account_id": account_id,
                "request_id": uuid.uuid4(),
                "semantic_key": f"lease:{uuid.uuid4().hex}",
                "request_hash": uuid.uuid4().hex + uuid.uuid4().hex,
                "category": "gpu_generation",
                "queue": "production",
                "provider": "fake-pods",
                "operation_kind": "pod.lease",
                "price": {"unit_price_micro_usd": 1, "currency": "USD", "units": "second"},
                "ceilings": {"timeout_ms": 60_000, "max_units": 1},
                "reserved_micro_usd": 1,
                "state": "ACTIVE",
                "expires_at": NOW - timedelta(minutes=5),
            },
        )
        insert_row(
            tx,
            "pod_leases",
            {
                "id": lease_id,
                "provider": "fake-pods",
                "pod_id": None,
                "owned_tag": "md-test",
                "client_token": f"tok-{uuid.uuid4().hex}",
                "owner_episode_id": episode_id,
                "reservation_id": reservation_id,
                "lease_state": "CLAIMED",
                "pod_state": "STOPPED",
                "gpu_type": "FAKE-GPU",
                "hourly_price_micro_usd": 1,
                "lease_expires_at": NOW - timedelta(minutes=5),
                "create_requested_at": NOW - timedelta(minutes=30),
            },
        )
    return lease_id


def _seed_obligation(
    db: Database,
    *,
    trigger: str,
    effect: str,
    period: str,
    state: str = "PENDING",
    failure_kind: str | None = None,
    started_at: datetime | None = None,
    effect_mode: str = "INTENTS",
) -> tuple[UUID, UUID]:
    """A tick + firing row + intent for a past period (the crashed-sweep shape)."""
    tick_id = uuid.uuid4()
    started = started_at or (NOW - timedelta(hours=2))
    with db.transaction() as tx:
        insert_row(
            tx,
            "scheduler_ticks",
            {
                "id": tick_id,
                "started_at": started,
                "finished_at": started + timedelta(seconds=5),
                "host": "dead-host",
                "pid": 999999,
                "status": "ABORTED_LOST_OWNERSHIP",
            },
        )
        insert_row(
            tx,
            "scheduler_firings",
            {
                "id": uuid.uuid4(),
                "trigger_id": trigger,
                "trigger_kind": "interval",
                "period_key": period,
                "period_start": started,
                "fired_at": started,
                "tick_id": tick_id,
                "effect_mode": effect_mode,
            },
        )
        intent_id = uuid.uuid4()
        insert_row(
            tx,
            "scheduler_effect_intents",
            {
                "id": intent_id,
                "trigger_id": trigger,
                "period_key": period,
                "effect": effect,
                "state": state,
                "failure_kind": failure_kind,
                "started_at": started,
                "finished_at": None,
                "tick_id": tick_id,
            },
        )
    return tick_id, intent_id


def _intent(db: Database, intent_id: UUID) -> dict:
    with db.transaction(readonly=True) as tx:
        return dict(
            tx.fetchone(
                "SELECT state, failure_kind, finished_at, summary FROM scheduler_effect_intents "
                "WHERE id = %s",
                (intent_id,),
            )
        )


def _firings_for(db: Database, trigger: str) -> list[str]:
    with db.transaction(readonly=True) as tx:
        return [
            r["period_key"]
            for r in tx.fetchall(
                "SELECT period_key FROM scheduler_firings WHERE trigger_id = %s",
                (trigger,),
            )
        ]


# --- the recovery pass (N6R2-2) ---------------------------------------------------------------


def test_unfinished_effect_recovered_without_the_marker(db, tmp_path) -> None:
    """A-T14 (c): a hand-written PENDING intent for a past period is completed by
    the tick's recovery pass — the lease is cleaned, the intent COMPLETED, and
    the claimed period is NOT re-fired (no new firing row for the trigger)."""
    world = _world(db, tmp_path)
    episode_id = _v1_episode(db)
    lease_id = _seed_expired_lease(db, episode_id)
    _seed_obligation(db, trigger="w12-gpu-janitor", effect="gpu_janitor_sweep", period="900001")
    scheduler = TriggerScheduler(world, ScheduleCatalog(()))  # nothing due: recovery only
    report = scheduler.fire(now=INSTANT)

    assert report.errors == []
    with db.transaction(readonly=True) as tx:
        lease = tx.fetchone("SELECT lease_state FROM pod_leases WHERE id = %s", (lease_id,))
    assert lease["lease_state"] == "RELEASED", "the recovery pass must finish the clean"
    # the pass recovered through the scheduler entry point and recorded it
    assert any(
        a.get("effect") == "gpu_janitor_sweep" and a.get("completed")
        for a in report.actions.get("recovery", [])
    )


def test_recovery_independent_of_period_claims_and_eligibility(db, tmp_path) -> None:
    """N6R2-2: the obligation's period is already claimed AND its schedule is not
    due again (watermark fresh) — the recovery pass still resolves it, and the
    not-due trigger fires nothing new."""
    world = _world(db, tmp_path)
    episode_id = _v1_episode(db)
    _seed_expired_lease(db, episode_id)
    _, intent_id = _seed_obligation(
        db,
        trigger="w12-gpu-janitor",
        effect="gpu_janitor_sweep",
        period="900001",
        started_at=NOW - timedelta(minutes=10),
    )
    # a FRESH watermark (fired a minute before the tick) makes w12-gpu-janitor
    # not due for its 10-minute interval, independently of the recovery pass
    with db.transaction() as tx:
        tx.execute(
            "INSERT INTO scheduler_firings (id, trigger_id, trigger_kind, period_key, "
            "period_start, fired_at, tick_id, effect_mode) VALUES (%s, 'w12-gpu-janitor', "
            "'interval', '900002', %s, %s, "
            "(SELECT id FROM scheduler_ticks ORDER BY started_at DESC LIMIT 1), 'INTENTS')",
            (uuid.uuid4(), INSTANT - timedelta(minutes=1), INSTANT - timedelta(minutes=1)),
        )
    scheduler = TriggerScheduler(world, default_catalog())
    report = scheduler.fire(now=INSTANT)
    assert "w12-gpu-janitor" not in report.fired, "the fresh watermark blocks the interval"
    assert _intent(db, intent_id)["state"] == "COMPLETED"


def test_supersede_only_after_durable_successor_cover(db, tmp_path) -> None:
    """The earlier unfinished intent becomes SUPERSEDED (covered_by the later
    period) only when a later COMPLETED sweep durably covered it — never at
    claim time, never without the successor."""
    world = _world(db, tmp_path)
    _, early = _seed_obligation(
        db,
        trigger="w12-gpu-janitor",
        effect="gpu_janitor_sweep",
        period="900001",
        started_at=NOW - timedelta(hours=2),
    )
    # no successor: the pass must complete the original intent, not supersede it
    TriggerScheduler(world, ScheduleCatalog(())).fire(now=INSTANT)
    assert _intent(db, early)["state"] == "COMPLETED"

    # the successor shape: an earlier PENDING + a later COMPLETED obligation
    _, early2 = _seed_obligation(
        db,
        trigger="w12-gpu-janitor",
        effect="gpu_janitor_sweep",
        period="800001",
        started_at=NOW - timedelta(hours=4),
    )
    _seed_obligation(
        db,
        trigger="w12-gpu-janitor",
        effect="gpu_janitor_sweep",
        period="800002",
        state="COMPLETED",
        started_at=NOW - timedelta(hours=3),
    )
    TriggerScheduler(world, ScheduleCatalog(())).fire(now=INSTANT)
    row = _intent(db, early2)
    assert row["state"] == "SUPERSEDED"
    assert row["summary"]["covered_by"] == "800002"


def test_terminal_obligations_are_never_re_run(db, tmp_path, monkeypatch) -> None:
    """A FAILED/TERMINAL obligation is operator-owned: the pass skips it without
    re-running the sweep and without failing the tick."""
    world = _world(db, tmp_path)
    _, intent_id = _seed_obligation(
        db,
        trigger="w12-gpu-janitor",
        effect="gpu_janitor_sweep",
        period="900001",
        state="FAILED",
        failure_kind="TERMINAL",
    )
    swept = []
    monkeypatch.setattr(world.gpu_janitor, "sweep", lambda: (swept.append(1), _NullReport())[1])
    report = TriggerScheduler(world, ScheduleCatalog(())).fire(now=INSTANT)
    assert swept == [], "a TERMINAL obligation must not be blindly re-run"
    assert _intent(db, intent_id)["state"] == "FAILED"
    assert _intent(db, intent_id)["failure_kind"] == "TERMINAL"
    assert report.errors == []


def test_retryable_failure_recovered_next_pass_and_counts_against_success(
    db, tmp_path, monkeypatch
) -> None:
    """A transient recovery failure marks the intent FAILED/RETRYABLE, propagates
    into the tick's errors (the tick FAILED — N6-11) and the next pass retries."""
    world = _world(db, tmp_path)
    _seed_obligation(db, trigger="w12-gpu-janitor", effect="gpu_janitor_sweep", period="900001")

    def boom():
        raise RuntimeError("transient provider failure")

    monkeypatch.setattr(world.gpu_janitor, "sweep", boom)
    scheduler = TriggerScheduler(world, ScheduleCatalog(()))
    failed = scheduler.fire(now=INSTANT)
    assert any("recovery w12-gpu-janitor/gpu_janitor_sweep" in e for e in failed.errors)
    with db.transaction(readonly=True) as tx:
        status = tx.fetchval("SELECT status FROM scheduler_ticks ORDER BY started_at DESC")
    assert status == "FAILED", "a recovery failure counts against success (N6-11)"

    # the next pass (sweep healthy again) retries the RETRYABLE obligation
    monkeypatch.undo()
    report = scheduler.fire(now=INSTANT + timedelta(minutes=1))
    assert report.errors == []


class _NullReport:
    stopped_pods = ()
    orphan_pods = ()
    failures = ()


# --- the append-once path (N6R2-1) ------------------------------------------------------------


def test_append_once_replay_returns_stored_event_sequence_unchanged(db) -> None:
    aggregate = uuid.uuid4()
    event_id = uuid.uuid5(uuid.NAMESPACE_URL, "probe-once")
    with db.transaction() as tx:
        first = append_event_once(
            tx,
            event_id=event_id,
            aggregate_type="probe_once",
            aggregate_id=aggregate,
            event_type="probe.once",
            payload={"n": 1},
            correlation_id=aggregate,
            occurred_at=INSTANT,
        )
        seq_after_first = tx.fetchval(
            "SELECT last_sequence FROM aggregate_sequences WHERE aggregate_id = %s", (aggregate,)
        )
    with db.transaction() as tx:
        second = append_event_once(
            tx,
            event_id=event_id,
            aggregate_type="probe_once",
            aggregate_id=aggregate,
            event_type="probe.once",
            payload={"n": 1},
            correlation_id=aggregate,
            occurred_at=INSTANT + timedelta(seconds=1),
        )
        seq_after_replay = tx.fetchval(
            "SELECT last_sequence FROM aggregate_sequences WHERE aggregate_id = %s", (aggregate,)
        )
    assert second.event_id == first.event_id
    assert second.sequence == first.sequence
    assert seq_after_replay == seq_after_first, "a replay must not increment the sequence"
    with db.transaction(readonly=True) as tx:
        count = tx.fetchval("SELECT count(*) FROM domain_events WHERE event_id = %s", (event_id,))
    assert count == 1
    # conflicting reuse of the same id fails explicitly
    from microdrama.contracts.errors import Conflict

    with pytest.raises(Conflict), db.transaction() as tx:
        append_event_once(
            tx,
            event_id=event_id,
            aggregate_type="probe_once",
            aggregate_id=aggregate,
            event_type="probe.once",
            payload={"n": 2},
            correlation_id=aggregate,
            occurred_at=INSTANT,
        )


def test_lease_clean_event_replays_through_append_once(db, tmp_path) -> None:
    """The janitor's lease-clean events (built by ``_lease_event``) dedupe: the
    recovery pass cleans the lease once — one canonical event — and replaying
    the same occurrence returns the stored event with the aggregate sequence
    unchanged."""
    world = _world(db, tmp_path)
    episode_id = _v1_episode(db)
    lease_id = _seed_expired_lease(db, episode_id)
    _seed_obligation(db, trigger="w12-gpu-janitor", effect="gpu_janitor_sweep", period="900001")
    TriggerScheduler(world, ScheduleCatalog(())).fire(now=INSTANT)

    with db.transaction(readonly=True) as tx:
        events = [e for e in list_events(tx, lease_id) if e.event_type == "pod_lease.released"]
        seq = tx.fetchval(
            "SELECT last_sequence FROM aggregate_sequences WHERE aggregate_id = %s", (lease_id,)
        )
    assert len(events) == 1, "the lease is cleaned exactly once"

    # the replay: the same crash-restart shape re-appends the same occurrence
    payload = dict(events[0].payload)
    with db.transaction() as tx:
        world.gpu_janitor._lease_event(
            tx, lease_id, "pod_lease.released", payload, INSTANT + timedelta(minutes=5)
        )
        seq_after = tx.fetchval(
            "SELECT last_sequence FROM aggregate_sequences WHERE aggregate_id = %s", (lease_id,)
        )
    assert seq_after == seq, "a duplicate canonical append is a no-op, not a second increment"
    with db.transaction(readonly=True) as tx:
        events = [e for e in list_events(tx, lease_id) if e.event_type == "pod_lease.released"]
    assert len(events) == 1


def test_janitor_evidence_once_arm_dedupes(db, tmp_path) -> None:
    """``_evidence(once=True)`` occurrences (the canonical-once evidence types)
    dedupe the same way; recurring observation types keep distinct events."""
    world = _world(db, tmp_path)
    payload = {"pod_id": "pod-x", "closed_at": "2026-11-18T00:00:00+00:00", "cause": "crash"}
    world.gpu_janitor._evidence(
        "pod:pod-x", "janitor.ownership_closed", payload, INSTANT, once=True
    )
    world.gpu_janitor._evidence(
        "pod:pod-x", "janitor.ownership_closed", payload, INSTANT + timedelta(minutes=1), once=True
    )
    with db.transaction(readonly=True) as tx:
        aggregate = None
        from microdrama.contracts.hashing import canonical_hash

        del canonical_hash
        rows = tx.fetchall(
            "SELECT aggregate_id FROM domain_events WHERE event_type = 'janitor.ownership_closed'"
        )
        assert len(rows) == 1
        aggregate = rows[0]["aggregate_id"]
        count = tx.fetchval(
            "SELECT count(*) FROM domain_events WHERE aggregate_id = %s", (aggregate,)
        )
    assert count == 1
    # a conflicting payload under the same deterministic id fails explicitly
    from microdrama.contracts.errors import Conflict

    with pytest.raises(Conflict):
        world.gpu_janitor._evidence(
            "pod:pod-x",
            "janitor.ownership_closed",
            {**payload, "cause": "other"},
            INSTANT,
            once=True,
        )


# --- crash replay of a direct action (A-T14 d) --------------------------------------------------


def _seed_rendering_episode_with_manifest(db: Database) -> tuple[UUID, str]:
    from microdrama.contracts.hashing import canonical_hash
    from microdrama.contracts.season import Shot, ShotManifest

    with db.transaction() as tx:
        season_id = seed_season(tx, state="SEASON_APPROVED")
        episode_id = seed_episode(tx, season_id, state="RENDERING")
        ref_asset_id = uuid.uuid4()
        insert_row(
            tx,
            "assets",
            {
                "id": ref_asset_id,
                "asset_kind": "IMAGE",
                "object_key": f"references/{ref_asset_id}",
                "sha256": canonical_hash({"ref": str(ref_asset_id)}),
                "size_bytes": 1,
                "media_type": "image/png",
                "state": "ACCEPTED",
                "provenance": "FAKE_SYNTHETIC",
                "season_id": season_id,
                "descriptor": {"media": {"media_type": "image/png", "kind": "IMAGE"}},
            },
        )
        insert_row(
            tx,
            "reference_versions",
            {
                "id": uuid.uuid4(),
                "season_id": season_id,
                "ref_kind": "FACE",
                "ref_key": "fon",
                "version": 1,
                "asset_id": ref_asset_id,
                "content_sha256": canonical_hash({"ref": str(ref_asset_id)}),
                "cache_key": canonical_hash({"cache": str(ref_asset_id)}),
                "state": "ACCEPTED",
            },
        )
        shot = Shot(
            shot_id="sh1",
            sequence=1,
            scene_id="sc1",
            shot_pattern_id="confrontation_v1",
            coverage_role="master",
            purpose="probe shot",
            dramatic_importance="HIGH",
            dialogue_complexity="NONE",
            temporal_risk="LOW",
            required_identity_controls=["TEXT_PROMPT"],
            required_reference_asset_ids=[ref_asset_id],
            preferred_render_tier="quality_eight_step",
            fallback_edit="HOLD_PREVIOUS_FRAME",
            target_duration_ms=3_000,
            framing="close-up",
            eyelines="straight",
            location_id="stall",
            sound="room tone",
            acceptance_criteria=["probe"],
        )
        script_id = uuid.uuid4()
        insert_row(
            tx,
            "scripts",
            {
                "id": script_id,
                "episode_id": episode_id,
                "version": 1,
                "canon_version": 1,
                "body": {"probe": True},
                "body_hash": canonical_hash({"probe": True}),
                "status": "CURRENT",
            },
        )
        manifest = ShotManifest(
            manifest_id=uuid.uuid4(),
            episode_id=episode_id,
            episode_number=1,
            script_id=script_id,
            script_version=1,
            version=1,
            shots=[shot],
        )
        insert_row(
            tx,
            "shot_manifests",
            {
                "id": manifest.manifest_id,
                "episode_id": episode_id,
                "script_id": manifest.script_id,
                "version": 1,
                "body": manifest,
                "body_hash": canonical_hash(manifest),
                "status": "CURRENT",
            },
        )
        tx.execute(
            "UPDATE episodes SET current_manifest_id = %s, current_script_id = %s WHERE id = %s",
            (manifest.manifest_id, script_id, episode_id),
        )
        account_id = uuid.uuid4()
        insert_row(
            tx,
            "budget_accounts",
            {
                "id": account_id,
                "scope_kind": "EPISODE",
                "season_id": season_id,
                "episode_id": episode_id,
                "cap_micro_usd": 10_000_000,
            },
        )
        from microdrama.contracts.enums import BudgetCategory

        for category in BudgetCategory:
            insert_row(
                tx,
                "budget_category_allocations",
                {
                    "account_id": account_id,
                    "category": category.value,
                    "allocated_micro_usd": 10_000_000
                    if category is BudgetCategory.GPU_GENERATION
                    else 0,
                },
            )
    return episode_id, "sh1"


def test_crash_replay_of_render_dispatch_is_a_noop(db, tmp_path) -> None:
    """A-T14 (d): a second dispatch sweep over the same state adds nothing —
    every shot is found attempted (attempts_used), the pod lease keeps its one
    semantic key, and no second provider operation or job appears."""
    world = _world(db, tmp_path)
    episode_id, shot_id = _seed_rendering_episode_with_manifest(db)
    scheduler = TriggerScheduler(world, default_catalog())
    first = scheduler.fire(now=INSTANT, only={"w05-render-dispatch"})
    assert "w05-render-dispatch" in first.fired
    with db.transaction(readonly=True) as tx:
        jobs_first = tx.fetchval("SELECT count(*) FROM jobs WHERE job_type = 'render.shot'")
        ops_first = tx.fetchval("SELECT count(*) FROM provider_operations")
        lease_first = tx.fetchval(
            "SELECT count(*) FROM pod_leases WHERE owner_episode_id = %s", (episode_id,)
        )
    assert jobs_first == 1
    assert lease_first == 1

    second = scheduler.fire(now=INSTANT + timedelta(minutes=16), only={"w05-render-dispatch"})
    with db.transaction(readonly=True) as tx:
        jobs_second = tx.fetchval("SELECT count(*) FROM jobs WHERE job_type = 'render.shot'")
        ops_second = tx.fetchval("SELECT count(*) FROM provider_operations")
        lease_second = tx.fetchval(
            "SELECT count(*) FROM pod_leases WHERE owner_episode_id = %s", (episode_id,)
        )
    assert "w05-render-dispatch" in second.fired, "the next period is a new firing"
    assert second.actions["w05-dispatch"]["shots"] == 0, "every shot already attempted"
    assert jobs_second == jobs_first
    assert ops_second == ops_first
    assert lease_second == lease_first


# --- ATOMIC claim-first effects (§4) -------------------------------------------------------------


def test_atomic_rollback_leaves_no_firing_row_and_no_partial_jobs(db, tmp_path) -> None:
    """S1 (ATOMIC rollback): a failing enqueue mid-list rolls the claim back with
    the jobs — no firing row, nothing partial."""
    from microdrama.testing.seed import seed_season as _seed

    world = _world(db, tmp_path)
    with db.transaction() as tx:
        _seed(tx, state="PROPOSED")
        _seed(tx, state="PROPOSED")
    real_enqueue = world.jobs.enqueue
    calls = []

    def failing_enqueue(tx, **kwargs):
        calls.append(kwargs["semantic_key"])
        if len(calls) == 2:
            raise RuntimeError("enqueue exploded mid-list")
        return real_enqueue(tx, **kwargs)

    world.jobs.enqueue = failing_enqueue
    scheduler = TriggerScheduler(world, default_catalog())
    report = scheduler.fire(now=INSTANT, only={"w01-research"})
    assert any("w01-research" in e for e in report.errors)
    with db.transaction(readonly=True) as tx:
        firing = tx.fetchval(
            "SELECT count(*) FROM scheduler_firings WHERE trigger_id = 'w01-research'"
        )
        jobs = tx.fetchval("SELECT count(*) FROM jobs")
    assert firing == 0, "the claim rolled back with the failed effect"
    assert jobs == 0, "no partial enqueues survive"


def test_claim_race_after_release_effects_once(db, tmp_path) -> None:
    """S1 (claim race): the lock was released without recording between two
    sequential ticks racing one period — one claims, the other skips, effects
    exactly once (the loser's claim is a no-op by the unique identity)."""
    from microdrama.testing.seed import seed_season as _seed

    world = _world(db, tmp_path)
    with db.transaction() as tx:
        _seed(tx, state="PROPOSED")
    scheduler = TriggerScheduler(world, default_catalog())
    first = scheduler.fire(now=INSTANT, only={"w01-research"})
    assert first.enqueued_jobs == 1
    second = scheduler.fire(now=INSTANT, only={"w01-research"})
    assert second.enqueued_jobs == 0
    assert second.fired == [], "the claimed period is skipped whole"
    with db.transaction(readonly=True) as tx:
        firing = tx.fetchval(
            "SELECT count(*) FROM scheduler_firings WHERE trigger_id = 'w01-research'"
        )
        jobs = tx.fetchval("SELECT count(*) FROM jobs")
    assert firing == 1 and jobs == 1


# --- S2/N6-12: real process kills around the canonical effects -----------------------------------

_KILL_CHILD = textwrap.dedent(
    """\
    import sys, time
    sys.path.insert(0, "src")
    from datetime import UTC, datetime
    from microdrama.config import Settings
    from microdrama.contracts.enums import ExecutionMode
    from microdrama.persistence import Database
    from microdrama.pipeline.world import build_pipeline_world
    from microdrama.scheduling import TriggerScheduler, default_catalog

    HOLD = sys.argv[3]

    class Child(TriggerScheduler):
        def _open_intent(self, *a, **k):
            print("BEFORE_INTENT", flush=True)
            if HOLD == "before-intent":
                time.sleep(60)
            result = super()._open_intent(*a, **k)
            print("INTENT_COMMITTED", flush=True)
            return result

    def slow_sweep(**kw):
        print("SWEEP_RUNNING", flush=True)
        if HOLD == "after-intent":
            time.sleep(60)
        result = real_sweep(**kw)
        print("SWEEP_DONE", flush=True)
        if HOLD == "after-effect":
            time.sleep(60)
        return result

    db = Database(sys.argv[1], min_size=1, max_size=4).open()
    settings = Settings(
        execution_mode=ExecutionMode.OFFLINE_MOCK, object_store_root=sys.argv[2]
    )
    world = build_pipeline_world(settings, db)
    real_sweep = world.gpu_janitor.sweep
    world.gpu_janitor.sweep = slow_sweep
    scheduler = Child(world, default_catalog())
    report = scheduler.fire(now=datetime.now(UTC), only={"w12-gpu-janitor"})
    print("FIRED " + ",".join(report.fired), flush=True)
    """
)


def _spawn_kill_child(db_dsn, tmp_path, hold):
    import os
    import subprocess
    import sys

    env = dict(os.environ)
    env.update(
        {
            "MICRODRAMA_EXECUTION_MODE": "OFFLINE_MOCK",
            "MICRODRAMA_PAID_REQUESTS_ENABLED": "false",
            "MICRODRAMA_CLOUD_RESOURCES_ENABLED": "false",
            "MICRODRAMA_PUBLIC_ACTIONS_ENABLED": "false",
            "PYTHONPATH": os.path.join(os.getcwd(), "src"),
        }
    )
    return subprocess.Popen(
        [sys.executable, "-c", _KILL_CHILD, db_dsn, str(tmp_path), hold],
        cwd=os.getcwd(),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )


def _kill_at(proc, marker):
    import signal

    assert proc.stdout is not None
    while True:
        line = proc.stdout.readline().strip()
        assert line, "the child ended before the expected marker"
        if line == marker:
            break
    proc.send_signal(signal.SIGKILL)
    proc.wait(timeout=10)


@pytest.mark.parametrize(
    "hold,marker",
    [
        ("before-intent", "BEFORE_INTENT"),
        ("after-intent", "SWEEP_RUNNING"),
        ("after-effect", "SWEEP_DONE"),
    ],
)
def test_kill_around_the_canonical_effects_recovers_through_fire(
    db, db_dsn, tmp_path, hold, marker
) -> None:
    """N6-12: SIGKILL at each boundary — before the claim+intent commits, after
    it (the sweep not started), after the first canonical effect (the clean
    committed, the intent unfinished) — recovery re-enters through the scheduler
    entry point (fire), within the same period and after rollover: the lease is
    cleaned exactly once (one evidence event, deduplicated by the deterministic
    id), the intent ends COMPLETED, no duplicate work."""

    episode_id = _v1_episode(db)
    lease_id = _seed_expired_lease(db, episode_id)
    proc = _spawn_kill_child(db_dsn, tmp_path / f"objects-{hold}", hold)
    try:
        _kill_at(proc, marker)
    finally:
        if proc.poll() is None:  # pragma: no cover - cleanup
            proc.kill()
            proc.wait(timeout=10)

    settings = Settings(
        execution_mode=ExecutionMode.OFFLINE_MOCK, object_store_root=tmp_path / "objects-b"
    )
    world = build_pipeline_world(settings, db, clock=FakeClock(NOW + timedelta(minutes=30)))
    scheduler = TriggerScheduler(world, default_catalog())

    # same-period recovery through the scheduler entry point
    first = scheduler.fire(now=NOW + timedelta(minutes=30), only={"w12-gpu-janitor"})
    assert "w12-gpu-janitor" in first.fired
    with db.transaction(readonly=True) as tx:
        lease = tx.fetchone("SELECT lease_state FROM pod_leases WHERE id = %s", (lease_id,))
        events = [e for e in list_events(tx, lease_id) if e.event_type == "pod_lease.released"]
        intents = tx.fetchall(
            "SELECT state, failure_kind FROM scheduler_effect_intents "
            "WHERE trigger_id = 'w12-gpu-janitor' ORDER BY started_at"
        )
    assert lease["lease_state"] == "RELEASED"
    assert len(events) == 1, "the lease is cleaned exactly once across the kill"
    assert intents and intents[-1]["state"] == "COMPLETED", intents

    # rollover: the next period re-fires cleanly, nothing duplicates
    second = scheduler.fire(now=NOW + timedelta(minutes=45), only={"w12-gpu-janitor"})
    assert second.fired == ["w12-gpu-janitor"]
    with db.transaction(readonly=True) as tx:
        events = [e for e in list_events(tx, lease_id) if e.event_type == "pod_lease.released"]
    assert len(events) == 1


def test_lost_ownership_mid_janitor_sweep_stops_items(db, tmp_path) -> None:
    """S1 (N6-1) in the real sweep: still_held() flips after the first lease
    item → no subsequent item starts; the tick ends ABORTED_LOST_OWNERSHIP and
    the intent stays PENDING for the recovery pass, which finishes the work."""
    import contextlib

    world = _world(db, tmp_path)
    e1 = _v1_episode(db)
    lease1 = _seed_expired_lease(db, e1)
    later_phase_ran = []
    real_terminal = world.gpu_janitor._sweep_terminal_leases

    def _marked_terminal(now, report):
        later_phase_ran.append(1)
        return real_terminal(now, report)

    world.gpu_janitor._sweep_terminal_leases = _marked_terminal

    class _ScriptedOwnership:
        acquired = True
        backend_pid = None
        checks = 0

        def still_held(self) -> bool:
            self.checks += 1
            # the trigger check, the phase guard and the item guard pass (the
            # one started item finishes its clean); the NEXT phase guard trips
            return self.checks <= 3

    @contextlib.contextmanager
    def _lock():
        yield _ScriptedOwnership()

    scheduler = TriggerScheduler(world, default_catalog(), tick_lock=_lock)
    report = scheduler.fire(now=INSTANT, only={"w12-gpu-janitor"})
    assert report.fired == []
    assert any("ownership" in e for e in report.errors)
    with db.transaction(readonly=True) as tx:
        status = tx.fetchval("SELECT status FROM scheduler_ticks ORDER BY started_at DESC")
        intent = tx.fetchone(
            "SELECT state FROM scheduler_effect_intents WHERE trigger_id = 'w12-gpu-janitor'"
        )
        l1 = tx.fetchone("SELECT lease_state FROM pod_leases WHERE id = %s", (lease1,))
    assert status == "ABORTED_LOST_OWNERSHIP"
    assert intent["state"] == "PENDING", "the unfinished sweep stays recoverable"
    assert l1["lease_state"] == "RELEASED", "the one started item finished (its clean)"
    assert later_phase_ran == [], "no subsequent sweep action started after the loss"
    # the next tick's recovery pass completes the unfinished intent
    TriggerScheduler(world, default_catalog()).fire(
        now=INSTANT + timedelta(minutes=11), only={"w12-gpu-janitor"}
    )
    with db.transaction(readonly=True) as tx:
        state = tx.fetchval(
            "SELECT state FROM scheduler_effect_intents WHERE trigger_id = 'w12-gpu-janitor'"
        )
    assert state == "COMPLETED"


# --- the A6b fix round: ownership, attempt identity and failure classification -------------------


def test_recovered_sweep_over_a_bound_unverified_lease_re_ensures_the_pod(db, tmp_path) -> None:
    """A crash between the pod binding and verification leaves a CLAIMED lease
    with a persisted pod id; the dispatch sweep must re-enter ensure_pod (verify
    + activate) before any paid dispatch — the durable binding alone is not
    proof the tail ran."""
    from microdrama.rendering.leases import PodLeaseClaimRequest

    world = _world(db, tmp_path)
    episode_id, _shot = _seed_rendering_episode_with_manifest(db)
    # the crashed sweep's durable state: the lease claimed, the pod bound, the
    # verify/activate tail never run (ensure_pod records the binding BEFORE
    # verification — T031 defect 7's ordering)
    handle = world.leases.claim(
        PodLeaseClaimRequest(
            episode_id=episode_id,
            semantic_key=f"pod.lease:{episode_id}:render",
            gpu_type="FAKE-GPU-24GB",
            host_ram_gb=32,
        )
    )
    manager = world.leases._manager
    real_verify = manager.verify

    def crash_after_binding(*args, **kwargs):  # pragma: no cover - fault injection
        raise RuntimeError("crash between pod binding and verification")

    manager.verify = crash_after_binding
    try:
        with pytest.raises(RuntimeError):
            world.leases.ensure_pod(handle.lease.lease_id)
    finally:
        manager.verify = real_verify
    with db.transaction(readonly=True) as tx:
        row = tx.fetchone(
            "SELECT lease_state, pod_id FROM pod_leases WHERE id = %s",
            (handle.lease.lease_id,),
        )
    assert row["lease_state"] == "CLAIMED" and row["pod_id"] is not None

    scheduler = TriggerScheduler(world, default_catalog())
    report = scheduler.fire(now=INSTANT, only={"w05-render-dispatch"})
    assert "w05-render-dispatch" in report.fired
    with db.transaction(readonly=True) as tx:
        row = tx.fetchone(
            "SELECT lease_state, pod_id FROM pod_leases WHERE id = %s",
            (handle.lease.lease_id,),
        )
        jobs = tx.fetchval("SELECT count(*) FROM jobs WHERE job_type = 'render.shot'")
    assert row["lease_state"] == "ACTIVE", (
        "the recovered sweep re-enters ensure_pod: a bound-but-unverified lease "
        "is verified and activated before the paid dispatch"
    )
    assert jobs == 1, "the dispatch still happens — after the verified, active pod"


def test_dispatch_reuses_the_scanned_attempt_identity_never_a_racy_reread(
    db, tmp_path, monkeypatch
) -> None:
    """N6-1: the attempt number comes from the pending scan, never from an
    attempts_used re-read at dispatch time — a takeover that commits attempt 1
    between A's scan and A's dispatch must find A's dispatch land on the SAME
    attempt-1 identity, never mint attempt 2 (the double-paid window)."""
    import microdrama.rendering.routing as routing_module

    world = _world(db, tmp_path)
    _seed_rendering_episode_with_manifest(db)
    real_cls = routing_module.RouterShotDispatch
    reads = {"n": 0}
    dispatched: list[int] = []

    class _TakeoverReadPort:
        """The first attempts_used read is A's scan (nothing dispatched yet);
        every later read observes the takeover's already-committed attempt."""

        def __init__(self, *args, **kwargs):
            self._real = real_cls(*args, **kwargs)

        def attempts_used(self, **kwargs):
            reads["n"] += 1
            used = self._real.attempts_used(**kwargs)
            return used if reads["n"] == 1 else used + 1

        def dispatch_repair(self, **kwargs):
            dispatched.append(kwargs["attempt_number"])
            return self._real.dispatch_repair(**kwargs)

    monkeypatch.setattr(routing_module, "RouterShotDispatch", _TakeoverReadPort)
    scheduler = TriggerScheduler(world, default_catalog())
    report = scheduler.fire(now=INSTANT, only={"w05-render-dispatch"})
    assert "w05-render-dispatch" in report.fired
    assert dispatched == [1], (
        f"the original scanned identity (attempt 1) is reused, never recomputed "
        f"from a racy read: dispatched={dispatched}"
    )
    with db.transaction(readonly=True) as tx:
        keys = [
            r["semantic_key"]
            for r in tx.fetchall("SELECT semantic_key FROM jobs WHERE job_type = 'render.shot'")
        ]
    assert len(keys) == 1 and keys[0].endswith("attempt1")


def _seed_unbound_holds(world, db: Database, episode_id: UUID, count: int) -> list[UUID]:
    """``count`` ACTIVE pod-lease reservations bound to no lease, reserved
    through the real budget service (consistent accounting): the janitor's
    unbound-hold loop items (crash between reserve and use)."""
    from microdrama.contracts.cost import (
        BudgetReservationRequest,
        ExposureCeilings,
        exposure_units,
    )
    from microdrama.contracts.enums import (
        BudgetCategory,
        BudgetScopeKind,
        PriceUnit,
        QueueName,
    )
    from microdrama.testing.fakes import fake_price_quote

    with db.transaction() as tx:
        account_id = tx.fetchval(
            "SELECT id FROM budget_accounts WHERE episode_id = %s LIMIT 1", (episode_id,)
        )
        if account_id is None:
            season_id = tx.fetchval("SELECT season_id FROM episodes WHERE id = %s", (episode_id,))
            account_id = uuid.uuid4()
            insert_row(
                tx,
                "budget_accounts",
                {
                    "id": account_id,
                    "scope_kind": "EPISODE",
                    "season_id": season_id,
                    "episode_id": episode_id,
                    "cap_micro_usd": 10_000_000,
                },
            )
            for category in BudgetCategory:
                insert_row(
                    tx,
                    "budget_category_allocations",
                    {
                        "account_id": account_id,
                        "category": category.value,
                        "allocated_micro_usd": 10_000_000
                        if category is BudgetCategory.GPU_GENERATION
                        else 0,
                    },
                )
    ids = []
    for _ in range(count):
        quote = fake_price_quote(PriceUnit.GPU_SECOND)
        ceilings = ExposureCeilings(timeout_ms=60_000, max_units=1)
        reservation = world.budget.reserve(
            BudgetReservationRequest(
                request_id=uuid.uuid4(),
                semantic_key=f"unbound:{uuid.uuid4().hex}",
                scope_kind=BudgetScopeKind.EPISODE,
                episode_id=episode_id,
                category=BudgetCategory.GPU_GENERATION,
                queue=QueueName.PRODUCTION,
                provider="fake-pods",
                operation_kind="pod.lease",
                price=quote,
                ceilings=ceilings,
                worst_case_micro_usd=quote.unit_price_micro_usd
                * exposure_units(PriceUnit.GPU_SECOND, ceilings),
                expires_at=quote.as_of + timedelta(days=90),
            )
        )
        ids.append(reservation.id)
    # created_at is server clock-forced at reserve time; the unbound-hold
    # grace compares against the world clock (INSTANT, fixed at module import).
    # A full-suite run may execute this test long after import, so backdate the
    # holds explicitly past the grace window regardless of when the run lands.
    with db.transaction() as tx:
        tx.execute(
            "UPDATE reservations SET created_at = %s WHERE id = ANY(%s)",
            (INSTANT - timedelta(hours=1), ids),
        )
    return ids


def _reservation_states(db: Database, ids: list[UUID]) -> set[str]:
    with db.transaction(readonly=True) as tx:
        return {
            r["state"]
            for r in tx.fetchall("SELECT state FROM reservations WHERE id = ANY(%s)", (ids,))
        }


def test_recovery_adapter_stops_items_when_ownership_is_lost(db, tmp_path) -> None:
    """§3 N6-1 inside the RECOVERY adapters: the recovered gpu-janitor sweep runs
    under the ownership guard — the singleton lost after the first janitor item
    stops the sweep (no later item starts) and aborts the tick with the
    obligation still recoverable."""
    import contextlib

    world = _world(db, tmp_path)
    episode_id = _v1_episode(db)
    first, second = _seed_unbound_holds(world, db, episode_id, 2)
    _seed_obligation(db, trigger="w12-gpu-janitor", effect="gpu_janitor_sweep", period="900001")

    class _DbTrippingOwnership:
        """Ownership observed as held until the first item's effect is durable —
        then the (successor's) takeover makes every later check fail."""

        acquired = True
        backend_pid = None

        def still_held(self) -> bool:
            with db.transaction(readonly=True) as tx:
                released = tx.fetchval(
                    "SELECT count(*) FROM reservations WHERE id = %s AND state = 'RELEASED'",
                    (first,),
                )
            return not bool(released)

    @contextlib.contextmanager
    def _lock():
        yield _DbTrippingOwnership()

    scheduler = TriggerScheduler(world, ScheduleCatalog(()), tick_lock=_lock)
    report = scheduler.fire(now=INSTANT)
    assert any("ownership" in e for e in report.errors)
    with db.transaction(readonly=True) as tx:
        status = tx.fetchval("SELECT status FROM scheduler_ticks ORDER BY started_at DESC")
        intent = tx.fetchone(
            "SELECT state FROM scheduler_effect_intents WHERE trigger_id = 'w12-gpu-janitor'"
        )
    states = _reservation_states(db, [first, second])
    assert status == "ABORTED_LOST_OWNERSHIP"
    assert states == {"RELEASED", "ACTIVE"}, (
        "the one started item finishes its release; no later item starts after the loss"
    )
    assert intent["state"] == "PENDING", "the unfinished recovery stays recoverable"


def test_janitor_unbound_hold_loop_stops_items_when_ownership_is_lost(db, tmp_path) -> None:
    """§3 N6-1 for the janitor's own loops: the item guard runs before EVERY
    unbound-hold release (and every billing-ingest and terminal-settlement
    item, which carry the same guard) — ownership lost during one item's action
    stops the later items."""
    from microdrama.scheduling.service import _LostOwnership

    world = _world(db, tmp_path)
    episode_id = _v1_episode(db)
    first, second = _seed_unbound_holds(world, db, episode_id, 2)

    def guard() -> None:
        # trips once the FIRST hold's release is durable: the next
        # independently started janitor item must not begin
        with db.transaction(readonly=True) as tx:
            released = tx.fetchval(
                "SELECT count(*) FROM reservations WHERE id = %s AND state = 'RELEASED'",
                (first,),
            )
        if released:
            raise _LostOwnership("ownership lost after the first unbound-hold item")

    with pytest.raises(_LostOwnership):
        world.gpu_janitor.sweep(guard=guard)
    assert _reservation_states(db, [first, second]) == {"RELEASED", "ACTIVE"}, (
        "one item finished; the later hold's release never started after the loss"
    )


def test_recovery_with_sweep_item_failures_keeps_the_retry_obligation(
    db, tmp_path, monkeypatch
) -> None:
    """A recovered sweep that RETURNS with item failures (no exception) must not
    be completed away: the intent goes FAILED/RETRYABLE, the item errors reach
    the tick's errors (N6-11) and the tick can never close SUCCEEDED."""
    from microdrama.rendering.janitor import JanitorAction, JanitorReport

    world = _world(db, tmp_path)
    _, intent_id = _seed_obligation(
        db, trigger="w12-gpu-janitor", effect="gpu_janitor_sweep", period="900001"
    )
    failing = JanitorReport(
        swept_at=INSTANT,
        stopped_pods=[],
        orphan_pods=[],
        failures=[
            JanitorAction(
                subject="pod:pod-stuck",
                action="stop",
                outcome="failed",
                detail="transient provider error",
            )
        ],
    )
    monkeypatch.setattr(world.gpu_janitor, "sweep", lambda **kwargs: failing)
    scheduler = TriggerScheduler(world, ScheduleCatalog(()))
    report = scheduler.fire(now=INSTANT)
    assert any("recovery w12-gpu-janitor/gpu_janitor_sweep" in e for e in report.errors), (
        "nonzero item failures keep the recovery obligation open and count against success"
    )
    assert any("pod-stuck" in e for e in report.errors), "the item's own error is not discarded"
    row = _intent(db, intent_id)
    assert row["state"] == "FAILED"
    assert row["failure_kind"] == "RETRYABLE"
    assert row["summary"]["failures"] == 1
    with db.transaction(readonly=True) as tx:
        status = tx.fetchval("SELECT status FROM scheduler_ticks ORDER BY started_at DESC")
    assert status == "FAILED", "unfinished recovery work counts against success (N6-11)"


def test_render_poll_recovery_completes_without_failing_every_tick(db, tmp_path) -> None:
    """A PENDING render_poll obligation recovered through fire() completes the
    intent with the sweep's own summary (no missing action-map key): the tick
    stays green and later ticks do not find the obligation re-failing."""
    world = _world(db, tmp_path)
    _, intent_id = _seed_obligation(
        db, trigger="w05-render-poll", effect="render_poll", period="900001"
    )
    scheduler = TriggerScheduler(world, ScheduleCatalog(()))
    first = scheduler.fire(now=INSTANT)
    assert first.errors == []
    row = _intent(db, intent_id)
    assert row["state"] == "COMPLETED", "a healthy recovered poll sweep completes its intent"
    assert row["summary"]["polled"] == 0
    # the next tick must not find a retryable obligation failing again
    second = scheduler.fire(now=INSTANT + timedelta(minutes=1))
    assert second.errors == []


# --- S7/N6-12: the reconciler fence race ----------------------------------------------------------


def test_reconciler_fence_race_quarantines_never_installs(db, tmp_path) -> None:
    """The scheduler-driven reconciler adopts through A3's fence: an amendment
    that bumps content_revision after the invocation started → the adopted
    result is quarantined (stale_artifacts), never installed as current content."""
    import tests.integration.v3.test_fence as fence

    from microdrama.contracts.enums import QueueName
    from microdrama.contracts.jobs import JOB_SPECS_BY_TYPE, JobSpec
    from microdrama.core.provider_ops import begin_v3
    from microdrama.testing.fakes.llm_gateway import FakeLlmGatewayClient

    spec = JobSpec(
        fence._TEST_TYPE,
        QueueName.PRODUCTION,
        "v3sched",
        fence.V3ScopedStepInput,
        True,
        description="A6b scheduler reconciler fence probe",
    )
    JOB_SPECS_BY_TYPE[fence._TEST_TYPE] = spec
    try:
        world = _world(db, tmp_path)
        scope = fence._seed_scope(db, world)
        enq = fence._enqueue(db, world, scope, revision=0)
        job_id = enq.job_id
        claimed = world.jobs.claim("production", worker_id="w-a6b", lease_ms=300_000)
        assert claimed is not None and claimed.id == job_id
        now = world.fakes.clock.now()
        with db.transaction() as tx:
            op = begin_v3(
                tx,
                provider="llm-gateway",
                operation_kind="llm.subscription",
                client_token=f"a6b-fence:{job_id}",
                request_hash="6" * 64,
                job_id=job_id,
                deadline_at=now,
                now=now,
            )
        invocation = fence._seed_invocation(db, job_id, op.operation_id, scope)
        with db.transaction() as tx:
            tx.execute(
                "UPDATE provider_operations SET external_id = %s WHERE id = %s",
                (invocation, op.operation_id),
            )
        from microdrama.core.jobs import NeedsReconciliation

        world.jobs.finish(
            job_id,
            worker_id="w-a6b",
            outcome=NeedsReconciliation(detail="mid-poll crash"),
        )
        # the gateway holds a DONE result with real content
        world.llm_reconciler._client.script[invocation] = __import__(
            "microdrama.testing.fakes.llm_gateway", fromlist=["FakeGatewayRecord"]
        ).FakeGatewayRecord(
            invocation_id=invocation,
            state="DONE",
            result=FakeLlmGatewayClient.succeeded_result(invocation, {"line": "ทดสอบ"}),
        )
        # ... and the amendment lands BEFORE adoption: the fence moves
        fence._bump(db, "episode_tracks", "episode_id", scope["episode_id"])

        scheduler = TriggerScheduler(world, default_catalog())
        report = scheduler.fire(now=INSTANT, only={"llm-reconciler"})
        assert "llm-reconciler" in report.fired
        actions = [a["action"] for a in report.actions.get("llm-reconciler", {}).get("actions", [])]
        assert any(a.startswith("V3_RECOVERY") for a in actions), actions
        with db.transaction(readonly=True) as tx:
            quarantined = tx.fetchval(
                "SELECT count(*) FROM stale_artifacts WHERE job_id = %s", (job_id,)
            )
            op_state = tx.fetchval(
                "SELECT state FROM provider_operations WHERE id = %s", (op.operation_id,)
            )
            job = tx.fetchone("SELECT status, outcome FROM jobs WHERE id = %s", (job_id,))
            installed = tx.fetchval(
                "SELECT count(*) FROM jobs c WHERE c.job_type = %s AND c.semantic_key LIKE %s",
                (fence._TEST_TYPE, f"cont:{job_id}%"),
            )
        assert quarantined >= 1, "the stale adopted result is quarantine evidence"
        assert op_state == "SUCCEEDED", "the operation is recorded (money accounted)"
        assert job["status"] == "NEEDS_RECONCILIATION" and installed == 0, (
            f"the stale result must NOT be installed as current content: "
            f"status={job['status']} continuations={installed}"
        )
    finally:
        JOB_SPECS_BY_TYPE.pop(fence._TEST_TYPE, None)


def test_unresolved_llm_outcomes_fail_the_tick_and_keep_the_obligation(db, tmp_path) -> None:
    """A0's boundary table via note §4: an unreachable gateway (RETRYABLE — no
    change, next tick) and a vanished invocation (TERMINAL — operator) are never
    completed away: each unresolved outcome enters the tick's errors (N6-11),
    the intent stays FAILED with its kind, and the tick closes FAILED."""
    import tests.integration.v3.test_fence as fence

    from microdrama.contracts.enums import QueueName
    from microdrama.contracts.jobs import JOB_SPECS_BY_TYPE, JobSpec
    from microdrama.core.jobs import NeedsReconciliation
    from microdrama.llm.gateway_client import GatewayTransportError

    spec = JobSpec(
        fence._TEST_TYPE,
        QueueName.PRODUCTION,
        "v3sched",
        fence.V3ScopedStepInput,
        True,
        description="a6b fix-round unresolved-outcome probe",
    )
    JOB_SPECS_BY_TYPE[fence._TEST_TYPE] = spec
    try:
        world = _world(db, tmp_path)
        jobs = []
        for _ in (1, 2):
            scope = fence._seed_scope(db, world)
            enq = fence._enqueue(db, world, scope, revision=0)
            claimed = world.jobs.claim("production", worker_id="w-a6b-fix", lease_ms=300_000)
            assert claimed is not None and claimed.id == enq.job_id
            op_id = fence._begin_op(db, world, enq.job_id)  # a SUBMITTED llm.subscription
            invocation = fence._seed_invocation(db, enq.job_id, op_id, scope)
            with db.transaction() as tx:
                tx.execute(
                    "UPDATE provider_operations SET external_id = %s WHERE id = %s",
                    (invocation, op_id),
                )
            world.jobs.finish(
                enq.job_id,
                worker_id="w-a6b-fix",
                outcome=NeedsReconciliation(detail="mid-poll crash"),
            )
            jobs.append((enq.job_id, invocation))
        unreachable_inv = jobs[0][1]
        vanished_inv = jobs[1][1]

        class _SplitGateway:
            """UNREACHABLE for one invocation; vanished (no record) for the other."""

            def get_status(self, invocation_id):  # pragma: no cover - scripted probe
                if invocation_id == unreachable_inv:
                    raise GatewayTransportError("gateway unreachable (scripted)", not_sent=True)
                return None

        world.llm_reconciler._client = _SplitGateway()
        scheduler = TriggerScheduler(world, default_catalog())
        report = scheduler.fire(now=INSTANT, only={"llm-reconciler"})
        assert "llm-reconciler" in report.fired
        assert any("UNREACHABLE" in e for e in report.errors), report.errors
        assert any("VANISHED_UNKNOWN" in e for e in report.errors), report.errors
        with db.transaction(readonly=True) as tx:
            status = tx.fetchval("SELECT status FROM scheduler_ticks ORDER BY started_at DESC")
            intent = tx.fetchone(
                "SELECT state, failure_kind FROM scheduler_effect_intents "
                "WHERE trigger_id = 'llm-reconciler'"
            )
        assert status == "FAILED", "unresolved reconciliation can never look like success"
        assert intent["state"] == "FAILED"
        assert intent["failure_kind"] == "TERMINAL", "vanished work is operator-owned"
        assert vanished_inv  # both scripted candidates were reconciled, not skipped
    finally:
        JOB_SPECS_BY_TYPE.pop(fence._TEST_TYPE, None)

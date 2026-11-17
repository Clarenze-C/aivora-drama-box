"""A1 §9 competing-transaction tests: the decision transaction's races (two
connections / two pool transactions, bounded waits) and the §8 GPU admission
protocol (open_gate vs live/resolved leases, N1R-8/N1R-9).
"""

from __future__ import annotations

import threading
import uuid
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

import psycopg
import pytest

from microdrama.contracts.enums import ApprovalAction, GateType
from microdrama.contracts.errors import GateNotReady, StaleRevision
from microdrama.contracts.hashing import canonical_hash
from microdrama.contracts.v3 import RevisionNoteTarget, RevisionTargetKind, V3DecisionCommand
from microdrama.core.v3_gates import GateBinding, GateHandlerRegistry, V3DecisionService
from microdrama.persistence.db import Database, Tx, insert_row
from microdrama.testing.seed import season_scope, seed_episode


def _seed_a2_budget_scaffold(tx: Tx, season_id: UUID) -> UUID:
    """A2: the budget scaffold the real v3 flow guarantees (create_v3_season +
    STORY LOCK), for gate tests that seed seasons directly: the budget mutex,
    the SEASON aggregate (zero counters, seven zero category rows) and the
    production steps. Every EPISODE account of the season is parented to it."""
    from microdrama.contracts.enums import BudgetCategory

    tx.execute(
        "INSERT INTO season_budget_mutex (season_id) VALUES (%s) "
        "ON CONFLICT (season_id) DO NOTHING",
        (season_id,),
    )
    season_account = uuid.uuid4()
    insert_row(
        tx,
        "budget_accounts",
        {
            "id": season_account,
            "scope_kind": "SEASON",
            "season_id": season_id,
            "cap_micro_usd": 100_000_000,
        },
    )
    for category in BudgetCategory:
        insert_row(
            tx,
            "budget_category_allocations",
            {
                "account_id": season_account,
                "category": category.value,
                "allocated_micro_usd": 0,
            },
        )
    for step_key, cap in (
        ("step_05", 10_000_000),
        ("step_06", 10_000_000),
        ("step_07", 10_000_000),
        ("step_08", 10_000_000),
        ("step_09", 10_000_000),
        ("episode_production", 100_000_000),
    ):
        tx.execute(
            "INSERT INTO budget_steps (season_id, step_key, cap_micro_usd) "
            "VALUES (%s, %s, %s) ON CONFLICT (season_id, step_key) DO NOTHING",
            (season_id, step_key, cap),
        )
    tx.execute(
        "UPDATE budget_accounts SET parent_account_id = %s "
        "WHERE season_id = %s AND scope_kind = 'EPISODE' AND parent_account_id IS NULL",
        (season_account, season_id),
    )
    return season_account


pytestmark = pytest.mark.db

_UNIT_ID = UUID("99999999-8888-7777-6666-555555555555")


class LockTestHandler:
    gate = GateType.STORY_LOCK
    is_test_handler = True
    park = None  # a threading.Event set inside on_decision before continuing
    entered = None  # a threading.Event set on entry

    def __init__(self, tracks: Any) -> None:
        self._tracks = tracks

    def binding(
        self, tx: Tx, *, season_id: UUID, episode_id: UUID | None, extension_id: UUID | None
    ) -> GateBinding:
        return GateBinding(
            gate=self.gate,
            season_id=season_id,
            episode_id=None,
            extension_id=None,
            activation_id=uuid.UUID(int=0),
            binding_sha256=tx.fetchval(
                "SELECT approved_scope_hash FROM seasons WHERE id = %s", (season_id,)
            ),
            binding_units=(RevisionNoteTarget(kind=RevisionTargetKind.STORY_UNIT, id=_UNIT_ID),),
            content_revision=-1,
            decision_revision=-1,
        )

    def conditions(self, tx: Tx, binding: GateBinding) -> list[str]:
        return []

    def on_decision(
        self,
        tx: Tx,
        *,
        principal: Any,
        command: V3DecisionCommand,
        binding: GateBinding,
        approval_event_id: UUID,
        now: datetime,
        correlation_id: UUID,
    ) -> None:
        if LockTestHandler.entered is not None:
            LockTestHandler.entered.set()
        if LockTestHandler.park is not None:
            LockTestHandler.park.wait(timeout=10)


@pytest.fixture
def world(db: Database, offline_settings, tmp_path):
    from microdrama.pipeline.world import build_pipeline_world

    return build_pipeline_world(offline_settings, db)


def _seed(db: Database, world) -> dict:
    principal = world.human_owner("v3-owner", "pw-lock-order-1")
    with world.db.transaction(readonly=True) as tx:
        owner = tx.fetchone(
            "SELECT owner_id FROM human_sessions WHERE id = %s", (principal.session_id,)
        )["owner_id"]
    with db.transaction() as tx:
        season_id = uuid.uuid4()
        insert_row(
            tx,
            "seasons",
            {
                "id": season_id,
                "state": "PROPOSED",
                "title_th": "ฤดูกาล v3",
                "title_en": "V3 season",
                "approved_scope_hash": canonical_hash(season_scope()),
                "workflow_version": "v3",
            },
        )
        insert_row(
            tx,
            "season_owners",
            {"season_id": season_id, "owner_id": owner, "source": "CREATOR_AT_CREATION"},
        )
        insert_row(
            tx,
            "season_tracks",
            {
                "id": uuid.uuid4(),
                "season_id": season_id,
                "planning_state": "PLANNED",
                "release_state": "NOT_SCHEDULED",
            },
        )
        _seed_a2_budget_scaffold(tx, season_id)
        activation_id = world.v3_tracks.open_gate(
            tx,
            gate=GateType.STORY_LOCK,
            season_id=season_id,
            binding_sha256=canonical_hash(season_scope()),
        )
    handler = LockTestHandler(world.v3_tracks)
    registry = GateHandlerRegistry(for_testing=True)
    registry.register(handler)
    service = V3DecisionService(
        db,
        clock=world.fakes.clock,
        ids=world.fakes.ids,
        idempotency=world.idempotency,
        registry=registry,
    )
    return {
        "season_id": season_id,
        "principal": principal,
        "activation_id": activation_id,
        "service": service,
        "binding": canonical_hash(season_scope()),
    }


def _command(
    scope: dict, *, action: ApprovalAction, key: str, revision: int = 0
) -> V3DecisionCommand:
    payload: dict[str, Any] = {
        "gate": "STORY_LOCK",
        "action": action.value,
        "season_id": str(scope["season_id"]),
        "activation_id": str(scope["activation_id"]),
        "expected_revision": revision,
        "expected_content_revision": 0,
        "binding_sha256": scope["binding"],
        "idempotency_key": key,
    }
    if action is ApprovalAction.REVISE:
        payload["notes"] = [{"note_key": "k", "body": "b"}]
    return V3DecisionCommand.model_validate(payload)


def _run(service, scope, command, outcomes: list, errors: list):
    try:
        outcomes.append(service.decide(scope["principal"], scope["season_id"], command))
    except Exception as exc:  # noqa: BLE001 - recorded and asserted by the test
        errors.append(exc)


# --- the decision races (N1R3-6) ----------------------------------------------------------------


def test_concurrent_distinct_key_decides_one_wins_loser_gets_gate_not_ready(
    db: Database, world
) -> None:
    scope = _seed(db, world)
    LockTestHandler.entered = threading.Event()
    LockTestHandler.park = threading.Event()
    try:
        winner_out: list = []
        winner_err: list = []
        loser_out: list = []
        loser_err: list = []
        winner = threading.Thread(
            target=_run,
            args=(
                scope["service"],
                scope,
                _command(scope, action=ApprovalAction.APPROVE, key="race-winner-0001"),
                winner_out,
                winner_err,
            ),
        )
        winner.start()
        assert LockTestHandler.entered.wait(timeout=10)  # the winner holds the track lock
        loser = threading.Thread(
            target=_run,
            args=(
                scope["service"],
                scope,
                _command(scope, action=ApprovalAction.REJECT, key="race-loser-0001"),
                loser_out,
                loser_err,
            ),
        )
        loser.start()
        LockTestHandler.park.set()  # release the winner; the loser then proceeds
        winner.join(timeout=15)
        loser.join(timeout=15)
        assert winner_err == []
        assert winner_out and winner_out[0].status_code == 202
        # N1R3-6: the distinct-key loser re-checks openness under the track lock and is
        # refused GateNotReady for the already-closed activation.
        assert len(loser_err) == 1 and isinstance(loser_err[0], GateNotReady), loser_err
        with db.transaction(readonly=True) as tx:
            assert (
                tx.fetchval(
                    "SELECT count(*) FROM gate_activation_events WHERE activation_id = %s",
                    (scope["activation_id"],),
                )
                == 1
            )  # exactly one DECIDED event
    finally:
        LockTestHandler.entered = None
        LockTestHandler.park = None


def test_same_key_concurrent_decide_replays_the_stored_response(db: Database, world) -> None:
    scope = _seed(db, world)
    LockTestHandler.entered = threading.Event()
    LockTestHandler.park = threading.Event()
    try:
        first_out: list = []
        first_err: list = []
        second_out: list = []
        second_err: list = []
        first = threading.Thread(
            target=_run,
            args=(
                scope["service"],
                scope,
                _command(scope, action=ApprovalAction.APPROVE, key="same-key-0001"),
                first_out,
                first_err,
            ),
        )
        first.start()
        assert LockTestHandler.entered.wait(timeout=10)
        second = threading.Thread(
            target=_run,
            args=(
                scope["service"],
                scope,
                _command(scope, action=ApprovalAction.APPROVE, key="same-key-0001"),
                second_out,
                second_err,
            ),
        )
        second.start()
        LockTestHandler.park.set()
        first.join(timeout=15)
        second.join(timeout=15)
        assert first_err == [] and second_err == []
        # The same-key loser replays the winner's stored response — never a second
        # decision, never a GateNotReady.
        assert first_out[0].replayed is False
        assert second_out[0].replayed is True
        assert first_out[0].body == second_out[0].body
        with db.transaction(readonly=True) as tx:
            assert (
                tx.fetchval(
                    "SELECT count(*) FROM approval_events WHERE entity_id = %s",
                    (scope["season_id"],),
                )
                == 1
            )
    finally:
        LockTestHandler.entered = None
        LockTestHandler.park = None


def test_decide_vs_advance_planning_serialized_by_the_track_lock(db: Database, world) -> None:
    scope = _seed(db, world)
    LockTestHandler.entered = threading.Event()
    LockTestHandler.park = threading.Event()
    try:
        out: list = []
        err: list = []
        decider = threading.Thread(
            target=_run,
            args=(
                scope["service"],
                scope,
                _command(scope, action=ApprovalAction.APPROVE, key="advance-race-001"),
                out,
                err,
            ),
        )
        decider.start()
        assert LockTestHandler.entered.wait(timeout=10)

        def advance() -> None:
            with world.db.transaction() as tx:
                try:
                    world.v3_tracks.advance_planning(
                        tx,
                        season_id=scope["season_id"],
                        to="STORY_LOCKED",
                        expected_revision=0,
                    )
                except Exception as exc:  # noqa: BLE001
                    err.append(exc)

        advancer = threading.Thread(target=advance)
        advancer.start()
        LockTestHandler.park.set()
        decider.join(timeout=15)
        advancer.join(timeout=15)
        assert err and isinstance(err[0], StaleRevision)  # serialized: no lost bump
        with db.transaction(readonly=True) as tx:
            track = tx.fetchone(
                "SELECT planning_state, revision FROM season_tracks WHERE season_id = %s",
                (scope["season_id"],),
            )
            assert track["revision"] == 1  # exactly one bump — the decision's
    finally:
        LockTestHandler.entered = None
        LockTestHandler.park = None


def test_open_gate_vs_open_gate_yields_one_activation(db: Database, world) -> None:
    scope = _seed(db, world)
    season_id = scope["season_id"]
    with db.transaction() as tx:
        first = world.v3_tracks.open_gate(
            tx,
            gate=GateType.CAST_LOCK,
            season_id=season_id,
            binding_sha256=canonical_hash(season_scope()),
        )
        second = world.v3_tracks.open_gate(
            tx,
            gate=GateType.CAST_LOCK,
            season_id=season_id,
            binding_sha256=canonical_hash(season_scope()),
        )
    assert first == second  # idempotent under the track lock
    with db.transaction(readonly=True) as tx:
        assert (
            tx.fetchval(
                "SELECT count(*) FROM gate_activations WHERE season_id = %s "
                "AND gate_type = 'CAST_LOCK'",
                (season_id,),
            )
            == 1
        )


# --- the §8 admission protocol --------------------------------------------------------------------


def _seed_v3_episode_scope(db: Database, world, *, season_id=None):
    """A V3 season + PLANNED episode + tracks (the GPU admission scope)."""
    with db.transaction() as tx:
        sid = season_id or uuid.uuid4()
        if season_id is None:
            insert_row(
                tx,
                "seasons",
                {
                    "id": sid,
                    "state": "PROPOSED",
                    "title_th": "v3",
                    "title_en": "v3",
                    "approved_scope_hash": canonical_hash(season_scope()),
                    "workflow_version": "v3",
                },
            )
            insert_row(
                tx,
                "season_tracks",
                {
                    "id": uuid.uuid4(),
                    "season_id": sid,
                    "planning_state": "PLANNED",
                    "release_state": "NOT_SCHEDULED",
                },
            )
            _seed_a2_budget_scaffold(tx, sid)
        episode_id = seed_episode(tx, sid)
        insert_row(
            tx,
            "episode_tracks",
            {
                "id": uuid.uuid4(),
                "episode_id": episode_id,
                "production_state": "PLANNED",
                "release_state": "UNSCHEDULED",
            },
        )
    return sid, episode_id


def _seed_lease(
    db: Database,
    episode_id: UUID,
    *,
    lease_state: str,
    stop_verified: bool = False,
    create_requested: bool = True,
    pod_id: str | None = "pod-1",
) -> UUID:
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
            # A2: parent the raw-seeded episode account to the season's aggregate
            # (the scaffold created it) so the hierarchy never sees it detached.
            tx.execute(
                "UPDATE budget_accounts SET parent_account_id = sa.id "
                "FROM budget_accounts sa WHERE budget_accounts.id = %s "
                "AND sa.season_id = %s AND sa.scope_kind = 'SEASON' "
                "AND budget_accounts.parent_account_id IS NULL",
                (account_id, season_id),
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
                "expires_at": datetime.now(UTC),
                "step_key": "step_05",  # A2/0033: a v3 reservation names its step
            },
        )
        lease_id = uuid.uuid4()
        insert_row(
            tx,
            "pod_leases",
            {
                "id": lease_id,
                "provider": "fake-pods",
                "pod_id": pod_id,
                "owned_tag": "md-test",
                "client_token": f"tok-{uuid.uuid4().hex}",
                "owner_episode_id": episode_id,
                "reservation_id": reservation_id,
                "lease_state": lease_state,
                "pod_state": "STOPPED" if stop_verified else "RUNNING",
                "gpu_type": "FAKE-GPU",
                "hourly_price_micro_usd": 1,
                "lease_expires_at": datetime.now(UTC),
                "stop_verified_at": datetime.now(UTC) if stop_verified else None,
                "create_requested_at": datetime.now(UTC) if create_requested else None,
            },
        )
    return lease_id


def test_open_gate_refused_while_a_lease_is_live(db: Database, world) -> None:
    season_id, episode_id = _seed_v3_episode_scope(db, world)
    _seed_lease(db, episode_id, lease_state="ACTIVE")
    with pytest.raises(GateNotReady), db.transaction() as tx:
        world.v3_tracks.open_gate(
            tx,
            gate=GateType.EPISODE_FINAL,
            season_id=season_id,
            episode_id=episode_id,
            binding_sha256=canonical_hash(season_scope()),
        )


def test_open_gate_admitted_after_verified_shutdown(db: Database, world) -> None:
    season_id, episode_id = _seed_v3_episode_scope(db, world)
    _seed_lease(db, episode_id, lease_state="RELEASED", stop_verified=True)
    with db.transaction() as tx:
        activation = world.v3_tracks.open_gate(
            tx,
            gate=GateType.EPISODE_FINAL,
            season_id=season_id,
            episode_id=episode_id,
            binding_sha256=canonical_hash(season_scope()),
        )
    assert activation is not None


def test_transferred_away_lease_does_not_block_after_final_holder_stop(db: Database, world) -> None:
    season_id, episode_id = _seed_v3_episode_scope(db, world)
    # The transferred-away root has NO verified stop of its own; the chain's final
    # holder does (N1R-9 — ownership of termination follows the transfer chain).
    root = _seed_lease(db, episode_id, lease_state="RELEASED", stop_verified=False)
    with db.transaction() as tx:
        final = _seed_lease(
            db, episode_id, lease_state="RELEASED", stop_verified=True, pod_id="pod-2"
        )
        tx.execute("UPDATE pod_leases SET transferred_from = %s WHERE id = %s", (root, final))
    with db.transaction() as tx:
        activation = world.v3_tracks.open_gate(
            tx,
            gate=GateType.EPISODE_FINAL,
            season_id=season_id,
            episode_id=episode_id,
            binding_sha256=canonical_hash(season_scope()),
        )
    assert activation is not None


def test_unverified_shutdown_of_a_created_pod_blocks(db: Database, world) -> None:
    season_id, episode_id = _seed_v3_episode_scope(db, world)
    _seed_lease(db, episode_id, lease_state="RELEASED", stop_verified=False)
    with pytest.raises(GateNotReady), db.transaction() as tx:
        world.v3_tracks.open_gate(
            tx,
            gate=GateType.EPISODE_FINAL,
            season_id=season_id,
            episode_id=episode_id,
            binding_sha256=canonical_hash(season_scope()),
        )


def test_durably_proven_no_create_never_blocks(db: Database, world) -> None:
    season_id, episode_id = _seed_v3_episode_scope(db, world)
    _seed_lease(
        db,
        episode_id,
        lease_state="RELEASED",
        stop_verified=False,
        create_requested=False,
        pod_id=None,
    )
    with db.transaction() as tx:
        activation = world.v3_tracks.open_gate(
            tx,
            gate=GateType.EPISODE_FINAL,
            season_id=season_id,
            episode_id=episode_id,
            binding_sha256=canonical_hash(season_scope()),
        )
    assert activation is not None


def test_lease_admission_refused_while_an_episode_gate_is_open(db: Database, world) -> None:
    season_id, episode_id = _seed_v3_episode_scope(db, world)
    with db.transaction() as tx:
        world.v3_tracks.open_gate(
            tx,
            gate=GateType.EPISODE_FINAL,
            season_id=season_id,
            episode_id=episode_id,
            binding_sha256=canonical_hash(season_scope()),
        )
    from microdrama.rendering.leases import PodLeaseClaimRequest

    with pytest.raises(GateNotReady):
        world.leases.claim(
            PodLeaseClaimRequest(
                episode_id=episode_id,
                semantic_key=f"pod.lease:{episode_id}:blocked",
                gpu_type="FAKE-GPU-24GB",
                host_ram_gb=32,
            )
        )


def test_season_gate_blocks_episode_admission_anywhere_in_the_season(db: Database, world) -> None:
    season_id, episode_id = _seed_v3_episode_scope(db, world)
    other_season, other_episode = _seed_v3_episode_scope(db, world)
    with db.transaction() as tx:
        world.v3_tracks.open_gate(
            tx,
            gate=GateType.TEASER_FINAL,
            season_id=season_id,
            binding_sha256=canonical_hash(season_scope()),
        )
    from microdrama.rendering.leases import PodLeaseClaimRequest

    with pytest.raises(GateNotReady):
        # A season-scope gate stops admission for ANY episode of the season (N1R-8)...
        world.leases.claim(
            PodLeaseClaimRequest(
                episode_id=episode_id,
                semantic_key=f"pod.lease:{episode_id}:season-wait",
                gpu_type="FAKE-GPU-24GB",
                host_ram_gb=32,
            )
        )
    # ...while an unrelated season's claim proceeds past the admission guard (any
    # later failure would be the pilot single-live-lease rule, never the gate).
    try:
        world.leases.claim(
            PodLeaseClaimRequest(
                episode_id=other_episode,
                semantic_key=f"pod.lease:{other_episode}:unaffected",
                gpu_type="FAKE-GPU-24GB",
                host_ram_gb=32,
            )
        )
    except GateNotReady as exc:
        if "gate activation" in str(exc):
            pytest.fail(f"unrelated season must not see the season gate wait: {exc}")
    except Exception:  # noqa: BLE001 - pilot-rule failures are fine here
        pass


def test_open_gate_races_a_claim_on_two_connections(db_dsn, db: Database, world) -> None:
    """The §8 two-connection race: whichever mutation gets the scope's track lock
    first wins; the other is refused — never both live (N1-8/17)."""
    season_id, episode_id = _seed_v3_episode_scope(db, world)
    from microdrama.rendering.leases import PodLeaseClaimRequest

    # Order 1: the gate opens first (committed), then the claim → admission refused.
    with db.transaction() as tx:
        world.v3_tracks.open_gate(
            tx,
            gate=GateType.EPISODE_FINAL,
            season_id=season_id,
            episode_id=episode_id,
            binding_sha256=canonical_hash(season_scope()),
        )
    with pytest.raises(GateNotReady):
        world.leases.claim(
            PodLeaseClaimRequest(
                episode_id=episode_id,
                semantic_key=f"pod.lease:{episode_id}:after-gate",
                gpu_type="FAKE-GPU-24GB",
                host_ram_gb=32,
            )
        )

    # Order 2 (a fresh scope): conn A holds the scope's track lock while making a
    # lease live; the gate's open (the service, conn B) waits on the track lock and
    # then sees the live lease -> refused until verified resolution.
    season2, episode2 = _seed_v3_episode_scope(db, world)
    lease_id = _seed_lease(db, episode2, lease_state="RELEASED", stop_verified=False)
    blocker = threading.Event()
    released = threading.Event()
    gate_errors: list[Exception] = []

    def hold_and_flip() -> None:
        with psycopg.connect(db_dsn) as conn:
            conn.execute("SET lock_timeout = '2s'")
            with conn.transaction():
                conn.execute(
                    "SELECT id FROM episode_tracks WHERE episode_id = %s FOR UPDATE",
                    (episode2,),
                )
                blocker.set()
                released.wait(timeout=10)
                conn.execute(
                    "UPDATE pod_leases SET lease_state = 'CLAIMED' WHERE id = %s", (lease_id,)
                )

    holder = threading.Thread(target=hold_and_flip)
    holder.start()
    assert blocker.wait(timeout=10)

    def open_the_gate() -> None:
        try:
            with db.transaction() as tx:
                world.v3_tracks.open_gate(
                    tx,
                    gate=GateType.STORY_LOCK,
                    season_id=season2,
                    binding_sha256=canonical_hash(season_scope()),
                )
        except Exception as exc:  # noqa: BLE001
            gate_errors.append(exc)

    opener = threading.Thread(target=open_the_gate)
    opener.start()
    import time

    time.sleep(0.3)  # let the opener block on the track row
    released.set()
    holder.join(timeout=10)
    opener.join(timeout=10)
    assert gate_errors and isinstance(gate_errors[0], GateNotReady), gate_errors


# --- A1V-2 (fix round 1): the leaf never locks before the scope track -----------------------------
#
# Each mutation below takes its scope's track locks FIRST and its leaf row (the
# lease / the activation) after. The proof: while a competing connection HOLDS the
# track and therefore parks the mutation before its leaf, the competitor can still
# take the leaf FOR UPDATE — the mutation holds no leaf lock while it waits for the
# track. The pre-fix order (leaf first) deadlocks or times out the competitor's
# probe instead. Two real connections; every wait is bounded by lock_timeout.


def _connect(db_dsn: str) -> psycopg.Connection:
    conn = psycopg.connect(db_dsn)
    conn.execute("SET lock_timeout = '2s'")
    return conn


def _seed_v3_activation_scope(db: Database, world) -> tuple[uuid.UUID, uuid.UUID, uuid.UUID]:
    """A V3 season + PLANNED episode + tracks + one open EPISODE_FINAL activation."""
    season_id, episode_id = _seed_v3_episode_scope(db, world)
    with db.transaction() as tx:
        activation_id = world.v3_tracks.open_gate(
            tx,
            gate=GateType.EPISODE_FINAL,
            season_id=season_id,
            episode_id=episode_id,
            binding_sha256=canonical_hash(season_scope()),
        )
    return season_id, episode_id, activation_id  # type: ignore[return-value]


def test_a1v2_pod_binding_never_holds_the_lease_before_the_track(db_dsn, db, world) -> None:
    season_id, episode_id = _seed_v3_episode_scope(db, world)
    lease_id = _seed_lease(db, episode_id, lease_state="CLAIMED", pod_id=None)
    holder = threading.Event()
    released = threading.Event()
    bind_errors: list[Exception] = []

    def hold_tracks_and_probe_leaf() -> None:
        with _connect(db_dsn) as conn:
            with conn.transaction():
                conn.execute(
                    "SELECT id FROM season_tracks WHERE season_id = %s FOR UPDATE",
                    (season_id,),
                )
                conn.execute(
                    "SELECT id FROM episode_tracks WHERE episode_id = %s FOR UPDATE",
                    (episode_id,),
                )
                holder.set()
                released.wait(timeout=10)
                # The probe: while the binding waits for the track, the lease row
                # must be free (the pre-fix order held it → deadlock/timeout here).
                conn.execute("SELECT id FROM pod_leases WHERE id = %s FOR UPDATE", (lease_id,))

    probe = threading.Thread(target=hold_tracks_and_probe_leaf)
    probe.start()
    assert holder.wait(timeout=10)

    def bind() -> None:
        try:
            world.leases._record_pod_id(lease_id, "pod-a1v2")  # noqa: SLF001 - the audited tx
        except Exception as exc:  # noqa: BLE001
            bind_errors.append(exc)

    binder = threading.Thread(target=bind)
    binder.start()
    import time

    time.sleep(0.4)  # the binder parks on the episode track lock
    released.set()
    probe.join(timeout=12)
    binder.join(timeout=12)
    assert bind_errors == [], bind_errors
    with db.transaction(readonly=True) as tx:
        assert tx.fetchval("SELECT pod_id FROM pod_leases WHERE id = %s", (lease_id,)) == (
            "pod-a1v2"
        )


def test_a1v2_activation_never_holds_the_lease_before_the_track(db_dsn, db, world) -> None:
    season_id, episode_id = _seed_v3_episode_scope(db, world)
    lease_id = _seed_lease(db, episode_id, lease_state="CLAIMED", pod_id="pod-a1v2-b")
    holder = threading.Event()
    released = threading.Event()
    activate_errors: list[Exception] = []

    def hold_tracks_and_probe_leaf() -> None:
        with _connect(db_dsn) as conn:
            with conn.transaction():
                conn.execute(
                    "SELECT id FROM season_tracks WHERE season_id = %s FOR UPDATE",
                    (season_id,),
                )
                conn.execute(
                    "SELECT id FROM episode_tracks WHERE episode_id = %s FOR UPDATE",
                    (episode_id,),
                )
                holder.set()
                released.wait(timeout=10)
                conn.execute("SELECT id FROM pod_leases WHERE id = %s FOR UPDATE", (lease_id,))

    probe = threading.Thread(target=hold_tracks_and_probe_leaf)
    probe.start()
    assert holder.wait(timeout=10)

    def activate() -> None:
        try:
            from microdrama.contracts.enums import PodState, Provenance
            from microdrama.contracts.providers import PodInfo

            pod = PodInfo(
                pod_id="pod-a1v2-b",
                name="md-render-a1v2",
                state=PodState.RUNNING,
                gpu_type="FAKE-GPU",
                hourly_price_micro_usd=1,
                created_at=datetime.now(UTC),
                provenance=Provenance.FAKE_SYNTHETIC,
            )
            world.leases._activate(lease_id, pod)  # noqa: SLF001 - the audited tx
        except Exception as exc:  # noqa: BLE001
            activate_errors.append(exc)

    activator = threading.Thread(target=activate)
    activator.start()
    import time

    time.sleep(0.4)
    released.set()
    probe.join(timeout=12)
    activator.join(timeout=12)
    assert activate_errors == [], activate_errors
    with db.transaction(readonly=True) as tx:
        assert (
            tx.fetchval("SELECT lease_state FROM pod_leases WHERE id = %s", (lease_id,)) == "ACTIVE"
        )


def test_a1v2_supersede_never_holds_the_activation_before_the_track(db_dsn, db, world) -> None:
    season_id, episode_id, activation_id = _seed_v3_activation_scope(db, world)
    holder = threading.Event()
    released = threading.Event()
    supersede_errors: list[Exception] = []

    def hold_track_and_probe_leaf() -> None:
        with _connect(db_dsn) as conn:
            with conn.transaction():
                conn.execute(
                    "SELECT id FROM season_tracks WHERE season_id = %s FOR UPDATE",
                    (season_id,),
                )
                conn.execute(
                    "SELECT id FROM episode_tracks WHERE episode_id = %s FOR UPDATE",
                    (episode_id,),
                )
                holder.set()
                released.wait(timeout=10)
                # While supersede waits for the track, the activation row must be
                # free (the pre-fix order locked it first → deadlock here).
                conn.execute(
                    "SELECT id FROM gate_activations WHERE id = %s FOR UPDATE",
                    (activation_id,),
                )

    probe = threading.Thread(target=hold_track_and_probe_leaf)
    probe.start()
    assert holder.wait(timeout=10)

    def supersede() -> None:
        try:
            with world.db.transaction() as tx:
                world.v3_tracks.supersede_gate(tx, activation_id=activation_id)
        except Exception as exc:  # noqa: BLE001
            supersede_errors.append(exc)

    superseder = threading.Thread(target=supersede)
    superseder.start()
    import time

    time.sleep(0.4)
    released.set()
    probe.join(timeout=12)
    superseder.join(timeout=12)
    assert supersede_errors == [], supersede_errors
    with db.transaction(readonly=True) as tx:
        assert (
            tx.fetchval(
                "SELECT kind FROM gate_activation_events WHERE activation_id = %s",
                (activation_id,),
            )
            == "SUPERSEDED"
        )


def test_a1v2_transfer_takes_the_destination_track_before_the_old_lease(
    db_dsn, db, world, monkeypatch
) -> None:
    """The final transfer transaction takes the DESTINATION track locks before the
    old lease row. The proof parks the transfer at its admission guard — the moment
    its final transaction starts taking locks — and shows the old lease is still
    free: the pre-fix order had already locked the lease by then, and a competitor
    holding the track deadlocked against it."""
    from microdrama.contracts.season import CostPolicy
    from microdrama.rendering import leases as leases_module
    from microdrama.rendering.leases import PodLeaseClaimRequest

    with db.transaction() as tx:
        season_id = uuid.uuid4()
        insert_row(
            tx,
            "seasons",
            {
                "id": season_id,
                "state": "PROPOSED",
                "title_th": "v3",
                "title_en": "v3",
                "approved_scope_hash": canonical_hash(season_scope()),
                "workflow_version": "v3",
            },
        )
        insert_row(
            tx,
            "season_tracks",
            {
                "id": uuid.uuid4(),
                "season_id": season_id,
                "planning_state": "PLANNED",
                "release_state": "NOT_SCHEDULED",
            },
        )
        _season_account = _seed_a2_budget_scaffold(tx, season_id)
        from microdrama.testing.seed import seed_episode

        source_id = seed_episode(tx, season_id, number=1)
        dest_id = seed_episode(tx, season_id, number=2)
        for episode_id in (source_id, dest_id):
            insert_row(
                tx,
                "episode_tracks",
                {
                    "id": uuid.uuid4(),
                    "episode_id": episode_id,
                    "production_state": "PLANNED",
                    "release_state": "UNSCHEDULED",
                },
            )
        world.budget.open_episode_account(
            tx,
            season_id=season_id,
            episode_id=source_id,
            policy=CostPolicy(),
            parent_account_id=_season_account,
        )
        world.budget.open_episode_account(
            tx,
            season_id=season_id,
            episode_id=dest_id,
            policy=CostPolicy(),
            parent_account_id=_season_account,
        )
    handle = world.leases.claim(
        PodLeaseClaimRequest(
            episode_id=source_id,
            semantic_key=f"pod.lease:{source_id}:a1v2-transfer",
            gpu_type="FAKE-GPU-24GB",
            host_ram_gb=32,
        )
    )
    lease_id = handle.lease.lease_id
    world.leases.ensure_pod(lease_id)

    # Park the FINAL transfer transaction at its admission guard (the budget
    # reserve's guard lives in budget.service and is not patched).
    real_guard = leases_module.v3_lease_admission_guard
    guard_entered = threading.Event()
    guard_release = threading.Event()

    def parked_guard(tx, **kwargs):
        guard_entered.set()
        assert guard_release.wait(timeout=10)
        return real_guard(tx, **kwargs)

    monkeypatch.setattr(leases_module, "v3_lease_admission_guard", parked_guard)

    transfer_errors: list[Exception] = []

    def do_transfer() -> None:
        try:
            world.leases.transfer(
                lease_id,
                to_episode_id=dest_id,
                to_semantic_key=f"pod.lease:{dest_id}:a1v2-transfer",
            )
        except Exception as exc:  # noqa: BLE001
            transfer_errors.append(exc)

    transferrer = threading.Thread(target=do_transfer)
    transferrer.start()
    assert guard_entered.wait(timeout=15)  # the final tx starts taking locks now

    with _connect(db_dsn) as conn:
        with conn.transaction():
            # Take the destination track in §6 order, then the old lease: while the
            # parked transfer waits for the track it must hold NO lease lock (the
            # pre-fix order held the lease here and deadlocked this probe).
            conn.execute(
                "SELECT id FROM season_tracks WHERE season_id = %s FOR UPDATE",
                (season_id,),
            )
            conn.execute(
                "SELECT id FROM episode_tracks WHERE episode_id = %s FOR UPDATE",
                (dest_id,),
            )
            conn.execute("SELECT id FROM pod_leases WHERE id = %s FOR UPDATE", (lease_id,))

    guard_release.set()
    transferrer.join(timeout=15)
    monkeypatch.undo()
    assert transfer_errors == [], transfer_errors
    with db.transaction(readonly=True) as tx:
        assert (
            tx.fetchval("SELECT lease_state FROM pod_leases WHERE id = %s", (lease_id,))
            == "RELEASED"
        )
        assert (
            tx.fetchval(
                "SELECT count(*) FROM pod_leases WHERE owner_episode_id = %s "
                "AND lease_state = 'ACTIVE'",
                (dest_id,),
            )
            == 1
        )


# --- A1V-5 (fix round 1): the complete scope predicate ---------------------------------------------


def _seed_extension_scope(db: Database, world):
    """A V3 season with episodes 1..4 and an extension covering 2..4."""
    with db.transaction() as tx:
        season_id = uuid.uuid4()
        insert_row(
            tx,
            "seasons",
            {
                "id": season_id,
                "state": "PROPOSED",
                "title_th": "v3",
                "title_en": "v3",
                "approved_scope_hash": canonical_hash(season_scope()),
                "workflow_version": "v3",
            },
        )
        insert_row(
            tx,
            "season_tracks",
            {
                "id": uuid.uuid4(),
                "season_id": season_id,
                "planning_state": "PLANNED",
                "release_state": "NOT_SCHEDULED",
            },
        )
        _seed_a2_budget_scaffold(tx, season_id)
        episodes = {number: seed_episode(tx, season_id, number=number) for number in (1, 2, 3, 4)}
        for episode_id in episodes.values():
            insert_row(
                tx,
                "episode_tracks",
                {
                    "id": uuid.uuid4(),
                    "episode_id": episode_id,
                    "production_state": "PLANNED",
                    "release_state": "UNSCHEDULED",
                },
            )
        extension_id = uuid.uuid4()
        insert_row(
            tx,
            "season_extensions",
            {
                "id": extension_id,
                "season_id": season_id,
                "planning_state": "PLANNED",
                "episode_start": 2,
                "episode_end": 4,
            },
        )
    return season_id, episodes, extension_id


def test_a1v5_extension_gate_checks_every_episode_in_its_range(db: Database, world) -> None:
    """An unresolved stopped lease on ANY episode of the extension's range blocks
    the extension gate — not just the first episode the old LIMIT 1 probe found."""
    season_id, episodes, extension_id = _seed_extension_scope(db, world)
    # Episode 4 is the LAST of the range; the old probe looked at episode 2 only.
    _seed_lease(db, episodes[4], lease_state="RELEASED", stop_verified=False)
    with pytest.raises(GateNotReady), db.transaction() as tx:
        world.v3_tracks.open_gate(
            tx,
            gate=GateType.STORY_LOCK,
            season_id=season_id,
            extension_id=extension_id,
            binding_sha256=canonical_hash(season_scope()),
        )


def test_a1v5_extension_wait_covers_only_its_range(db: Database, world) -> None:
    """An open extension activation refuses admission inside its range and leaves
    every other scope of the season unaffected."""
    from microdrama.rendering.leases import PodLeaseClaimRequest

    season_id, episodes, extension_id = _seed_extension_scope(db, world)
    other_season, other_episode = _seed_v3_episode_scope(db, world)
    with db.transaction() as tx:
        world.v3_tracks.open_gate(
            tx,
            gate=GateType.STORY_LOCK,
            season_id=season_id,
            extension_id=extension_id,
            binding_sha256=canonical_hash(season_scope()),
        )
    # In range (episode 3): refused.
    with pytest.raises(GateNotReady):
        world.leases.claim(
            PodLeaseClaimRequest(
                episode_id=episodes[3],
                semantic_key=f"pod.lease:{episodes[3]}:ext-wait",
                gpu_type="FAKE-GPU-24GB",
                host_ram_gb=32,
            )
        )
    # Outside the range (episode 1): the extension wait never reaches it — any
    # refusal here must be the pilot rule, never the gate.
    try:
        world.leases.claim(
            PodLeaseClaimRequest(
                episode_id=episodes[1],
                semantic_key=f"pod.lease:{episodes[1]}:outside-range",
                gpu_type="FAKE-GPU-24GB",
                host_ram_gb=32,
            )
        )
    except GateNotReady as exc:
        if "gate activation" in str(exc) or "extension" in str(exc):
            pytest.fail(f"episode 1 is outside the extension's range: {exc}")
    except Exception:  # noqa: BLE001 - pilot-rule failures are fine here
        pass
    # An unrelated season is unaffected too.
    try:
        world.leases.claim(
            PodLeaseClaimRequest(
                episode_id=other_episode,
                semantic_key=f"pod.lease:{other_episode}:other-season",
                gpu_type="FAKE-GPU-24GB",
                host_ram_gb=32,
            )
        )
    except GateNotReady as exc:
        if "gate activation" in str(exc) or "extension" in str(exc):
            pytest.fail(f"an unrelated season must not see the extension wait: {exc}")
    except Exception:  # noqa: BLE001
        pass


def test_a1v5_heartbeat_refused_during_a_season_wait(db: Database, world) -> None:
    """An ACTIVE lease cannot heartbeat through a SEASON-scope wait (the old check
    covered the episode's own activation only)."""
    season_id, episode_id = _seed_v3_episode_scope(db, world)
    # The gate opens first (§8 admits it only at zero live exposure); the live
    # lease below is the raced/stale state the heartbeat guard defends against,
    # seeded directly rather than through the refused claim path.
    with db.transaction() as tx:
        world.v3_tracks.open_gate(
            tx,
            gate=GateType.TEASER_FINAL,
            season_id=season_id,
            binding_sha256=canonical_hash(season_scope()),
        )
    lease_id = _seed_lease(db, episode_id, lease_state="ACTIVE")
    from microdrama.contracts.errors import PolicyDenied

    with pytest.raises(PolicyDenied):
        world.leases.heartbeat(lease_id)


def test_a1v5_heartbeat_refused_during_a_covering_extension_wait(db: Database, world) -> None:
    """An ACTIVE lease cannot heartbeat through an extension-scope wait whose
    range covers its episode."""
    season_id, episodes, extension_id = _seed_extension_scope(db, world)
    # Gate first (zero live exposure), then the raced live lease on episode 2 —
    # inside the extension's 2..4 range.
    with db.transaction() as tx:
        world.v3_tracks.open_gate(
            tx,
            gate=GateType.STORY_LOCK,
            season_id=season_id,
            extension_id=extension_id,
            binding_sha256=canonical_hash(season_scope()),
        )
    lease_id = _seed_lease(db, episodes[2], lease_state="ACTIVE")
    from microdrama.contracts.errors import PolicyDenied

    with pytest.raises(PolicyDenied):
        world.leases.heartbeat(lease_id)


def test_a1v5_janitor_cause_follows_the_complete_predicate(db: Database, world) -> None:
    """The janitor's human_wait cause covers an in-range extension wait and never
    an out-of-range episode of the same season."""
    from datetime import UTC, datetime, timedelta

    season_id, episodes, extension_id = _seed_extension_scope(db, world)
    # Gate first (zero live exposure). The pilot rule allows ONE live lease at a
    # time (pod_leases_single_live_lease_idx), so the in-range and out-of-range
    # leases are seeded sequentially, resolving the first before the second.
    with db.transaction() as tx:
        world.v3_tracks.open_gate(
            tx,
            gate=GateType.STORY_LOCK,
            season_id=season_id,
            extension_id=extension_id,
            binding_sha256=canonical_hash(season_scope()),
        )
    janitor = world.gpu_janitor
    now = datetime.now(UTC) + timedelta(hours=1)

    def cause_of(lease_id: UUID) -> str | None:
        with db.transaction(readonly=True) as tx:
            row = tx.fetchone(
                "SELECT l.*, e.state AS episode_state FROM pod_leases l "
                "LEFT JOIN episodes e ON e.id = l.owner_episode_id WHERE l.id = %s",
                (lease_id,),
            )
        return janitor._cause(dict(row), now)  # noqa: SLF001 - the audited predicate

    in_range = _seed_lease(db, episodes[3], lease_state="ACTIVE", pod_id="pod-a1v5-in")
    assert cause_of(in_range) == "human_wait"
    with db.transaction() as tx:
        tx.execute(
            "UPDATE pod_leases SET lease_state = 'RELEASED', stop_verified_at = %s WHERE id = %s",
            (datetime.now(UTC), in_range),
        )
    out_range = _seed_lease(db, episodes[1], lease_state="ACTIVE", pod_id="pod-a1v5-out")
    assert cause_of(out_range) != "human_wait"


# --- A1V2-1 (fix round 2): terminal facts order by the persisted sequence, not tx-start now() --
#
# 0030 defaulted gate_activation_events.created_at to now() — the TRANSACTION-START
# instant. A superseding transaction that started before the deciding transaction but
# superseded the replacement AFTER the APPROVE committed therefore persisted a
# SUPERSEDED fact with an EARLIER created_at: the §6 proof read the DECIDED fact as
# the scope's latest terminal fact, and since supersession leaves the revision and
# the fence untouched, the superseded approval still authorised the standalone edge.
# Equal timestamps failed the same way through the random-UUID tiebreak. The fix
# persists a monotonic sequence allocated under the scope lock (every writer holds
# the scope's track row FOR UPDATE when it appends), so seq order is real write
# order; the proof orders by it.


def test_a1v2_1_reversed_tx_start_superseding_after_the_approve_never_authorises(
    db_dsn, db: Database, world
) -> None:
    """Two real connections: conn B pins its transaction start (now()) FIRST, the
    decide commits its APPROVE in between, and only then does B run the replacement
    cycle — so the SUPERSEDED fact carries the earlier created_at yet is the later
    terminal fact. The standalone edge must refuse."""
    scope = _seed(db, world)
    parked = threading.Event()  # B's transaction has started; its now() is pinned
    approve_committed = threading.Event()
    supersede_errors: list[Exception] = []

    def earlier_start_later_supersede() -> None:
        try:
            conn = _connect(db_dsn)
            try:
                tx = Tx(conn)
                tx.execute("SELECT now()")  # pin B's tx-start timestamp
                parked.set()
                assert approve_committed.wait(timeout=10)
                # The decide committed: the scope's track lock is free. Both facts
                # below land with created_at = B's EARLIER transaction start.
                replacement = world.v3_tracks.open_gate(
                    tx,
                    gate=GateType.STORY_LOCK,
                    season_id=scope["season_id"],
                    binding_sha256=scope["binding"],
                )
                world.v3_tracks.supersede_gate(tx, activation_id=replacement)
                conn.commit()
            finally:
                conn.close()
        except Exception as exc:  # noqa: BLE001 - recorded and asserted by the test
            supersede_errors.append(exc)

    replacer = threading.Thread(target=earlier_start_later_supersede)
    replacer.start()
    assert parked.wait(timeout=10)

    # The deciding transaction starts strictly AFTER B pinned its now(), so its
    # DECIDED fact carries the LATER created_at — and commits before the supersede.
    result = scope["service"].decide(
        scope["principal"],
        scope["season_id"],
        _command(scope, action=ApprovalAction.APPROVE, key="a1v2-1-reversed-start"),
    )
    assert result.status_code == 202
    approve_committed.set()
    replacer.join(timeout=12)
    assert supersede_errors == [], supersede_errors

    with db.transaction(readonly=True) as tx:
        stamps = {
            row["kind"]: row["created_at"]
            for row in tx.fetchall(
                "SELECT e.kind, e.created_at FROM gate_activation_events e "
                "JOIN gate_activations a ON a.id = e.activation_id "
                "WHERE a.season_id = %s",
                (scope["season_id"],),
            )
        }
    assert set(stamps) == {"DECIDED", "SUPERSEDED"}
    assert stamps["DECIDED"] > stamps["SUPERSEDED"]  # the persisted order is INVERTED

    # The proof must still refuse: the supersession is the later terminal fact.
    with pytest.raises(GateNotReady), db.transaction() as tx:
        world.v3_tracks.advance_planning(
            tx, season_id=scope["season_id"], to="STORY_LOCKED", expected_revision=1
        )

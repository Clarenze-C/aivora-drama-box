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

#: B1 §5 D2: this file's synthetic proposal slot for STORY LOCK Approves.
_PROPOSAL_TARGET_ID = uuid.uuid5(uuid.NAMESPACE_URL, "b1-lock-order-proposal")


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
    elif action is ApprovalAction.APPROVE:
        # B1 §5 D2: a STORY LOCK Approve carries its proposal target — a stable
        # slot id so the same-key replay builds byte-identical command content.
        payload["target"] = {"kind": "proposal", "id": str(_PROPOSAL_TARGET_ID)}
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


# --- A3 §7: the seven competing-transaction tests (LOCK-ORDER v1.3) ------------------------------
#
# Two connections (the shared pool + raw psycopg), real PostgreSQL, every wait
# bounded (lock_timeout on both sides), interleavings synchronized with explicit
# barriers: the parked side holds every lock it has taken so far (its serialized
# section is open) and the opponent always starts from its own connection, its
# start barrier before its first lock. The lock tracer stays enforcing for every
# pooled transaction (the conftest default), so each race also re-proves LO-1.


@pytest.fixture
def a3_spec():
    """A test-registered V3 job type for the A3 races (V3 job types are distinct
    and registered per phase)."""
    from microdrama.contracts.enums import QueueName
    from microdrama.contracts.jobs import JobSpec
    from microdrama.contracts.v3 import V3ScopedStepInput
    from microdrama.core.jobs import JOB_SPECS_BY_TYPE

    spec = JobSpec(
        "v3.lockrace.step",
        QueueName.PRODUCTION,
        "v3lock",
        V3ScopedStepInput,
        True,
        description="A3 lock-order race step",
    )
    JOB_SPECS_BY_TYPE[spec.job_type] = spec
    yield spec
    JOB_SPECS_BY_TYPE.pop(spec.job_type, None)


@pytest.fixture
def a3_bounded(monkeypatch):
    """Bounded waits for the A3 races: every pooled transaction carries a
    PostgreSQL ``lock_timeout`` (a stuck wait fails in seconds, never hangs a
    thread join) and ``run_in_transaction`` retries are disabled — a deadlock
    must surface, never be retried into a pass."""
    import contextlib

    from microdrama.persistence.db import Database as _Db

    original_run = _Db.run_in_transaction

    def no_retry_run(self, fn, *, isolation=None, retries=0):  # noqa: ARG001
        if isolation is None:
            from microdrama.persistence.db import IsolationLevel

            isolation = IsolationLevel.READ_COMMITTED
        return original_run(self, fn, isolation=isolation, retries=0)

    monkeypatch.setattr(_Db, "run_in_transaction", no_retry_run)
    traced = _Db.transaction

    @contextlib.contextmanager
    def bounded(self, *, isolation=None, readonly=False):
        kwargs = {"readonly": readonly}
        if isolation is not None:
            kwargs["isolation"] = isolation
        with traced(self, **kwargs) as tx:
            tx.execute("SET LOCAL lock_timeout = '15000ms'")
            yield tx

    monkeypatch.setattr(_Db, "transaction", bounded)


class _Park:
    """A one-shot thread barrier: ``wait_entered`` blocks until the parked
    statement ran (its locks are held), ``release`` lets it continue."""

    def __init__(self) -> None:
        self.entered = threading.Event()
        self.release = threading.Event()

    def maybe_park(self, key: str = "") -> None:
        if not self.entered.is_set():
            self.entered.set()
            assert self.release.wait(timeout=15), f"park {key!r} never released"


class _ParkedTx:
    """A Tx proxy that parks the calling thread right after the first statement
    whose SQL contains ``marker`` — inside the same pooled transaction, with
    every lock taken so far still held (the tracer still sees each statement:
    the proxy forwards to the traced Tx)."""

    def __init__(self, tx, marker: str, park: _Park) -> None:
        self._tx = tx
        self._marker = marker
        self._park = park

    def _after(self, sql: str) -> None:
        if self._marker in sql:
            self._park.maybe_park(self._marker)

    def execute(self, sql, params=()):  # noqa: ANN001
        out = self._tx.execute(sql, params)
        self._after(sql)
        return out

    def fetchone(self, sql, params=()):  # noqa: ANN001
        out = self._tx.fetchone(sql, params)
        self._after(sql)
        return out

    def fetchall(self, sql, params=()):  # noqa: ANN001
        out = self._tx.fetchall(sql, params)
        self._after(sql)
        return out

    def fetchval(self, sql, params=()):  # noqa: ANN001
        out = self._tx.fetchval(sql, params)
        self._after(sql)
        return out

    def __getattr__(self, name):
        return getattr(self._tx, name)


def _a3_run(target, /, *args):
    """Run ``target`` on a thread; collect its result or error."""
    out: list = []
    err: list = []

    def wrapper() -> None:
        try:
            out.append(target(*args))
        except BaseException as exc:  # noqa: BLE001 - recorded and asserted
            err.append(exc)

    thread = threading.Thread(target=wrapper)
    thread.start()
    return thread, out, err


def _a3_seed(db: Database, world) -> dict:
    """A V3 season + episode with tracks (planning PLANNED / production PLANNED),
    an owner principal, and the A2 budget scaffold."""
    tag = uuid.uuid4().hex[:8]
    principal = world.human_owner(f"v3-race-owner-{tag}", "pw-race-0123456789")
    with world.db.transaction(readonly=True) as tx:
        owner = tx.fetchone(
            "SELECT owner_id FROM human_sessions WHERE id = %s", (principal.session_id,)
        )["owner_id"]
    with db.transaction() as tx:
        season_id = uuid.uuid4()
        episode_id = uuid.uuid4()
        insert_row(
            tx,
            "seasons",
            {
                "id": season_id,
                "state": "PROPOSED",
                "title_th": "ฤดูกาล v3",
                "title_en": "V3 race season",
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
        insert_row(
            tx,
            "episodes",
            {
                "id": episode_id,
                "season_id": season_id,
                "episode_number": 1,
                "state": "PLANNED",
                "approved_scope_hash": canonical_hash(season_scope()),
            },
        )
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
        season_account = _seed_a2_budget_scaffold(tx, season_id)
    return {
        "season_id": season_id,
        "episode_id": episode_id,
        "principal": principal,
        "season_account": season_account,
    }


def _a3_payload(scope: dict, *, revision: int = 0):
    from microdrama.contracts.v3 import V3ScopedStepInput

    return V3ScopedStepInput(
        season_id=scope["season_id"],
        episode_id=scope["episode_id"],
        track="production",
        expected_content_revision=revision,
    )


def _a3_enqueue(db: Database, world, scope: dict, *, key: str, revision: int = 0, tx_proxy=None):
    """Enqueue a production-track V3 episode job on the caller's transaction (or
    a fresh pooled one); returns the EnqueueResult."""
    from microdrama.core.jobs import JOB_SPECS_BY_TYPE  # noqa: F401 - spec registered

    payload = _a3_payload(scope, revision=revision)
    if tx_proxy is not None:
        return world.jobs.enqueue(
            tx_proxy,
            job_type="v3.lockrace.step",
            semantic_key=key,
            payload=payload,
            season_id=scope["season_id"],
            episode_id=scope["episode_id"],
            track=payload.track,
            logical_work_id=key,
        )
    with db.transaction() as tx:
        return world.jobs.enqueue(
            tx,
            job_type="v3.lockrace.step",
            semantic_key=key,
            payload=payload,
            season_id=scope["season_id"],
            episode_id=scope["episode_id"],
            track=payload.track,
            logical_work_id=key,
        )


def _a3_amend(db: Database, world, scope: dict, *, ref: str, mark_episode: bool = True) -> dict:
    """The §6.1 amendment: a season planning rewind (PLANNED -> BIBLE) whose
    closure marks the episode scope — bumps its content_revision and sweeps its
    cancellable jobs. Runs on its own pooled transaction (track FOR UPDATE ->
    job FOR UPDATE, the §6 chain)."""
    from microdrama.core.v3_tracks import AmendmentCoordinator

    with db.transaction() as tx:
        return world.v3_tracks.rewind_for_amendment(
            tx,
            season_id=scope["season_id"],
            to="BIBLE",
            amendment_ref=ref,
            coordinator=AmendmentCoordinator(impact_sha256="a" * 64),
            expected_revision=0,
            content_bumps=[{"kind": "episode", "id": scope["episode_id"]}]
            if mark_episode
            else None,
        )


def _a3_raw_hold(db_dsn: str, hold_sql: str, hold_params: tuple, flip_sql: str, flip_params: tuple):
    """A raw-connection amendment holder: takes the hold lock (barrier 1), parks,
    applies the flip (the bump) and commits when released (barrier 2)."""
    park = _Park()
    out: list = []
    err: list = []

    def runner() -> None:
        try:
            with psycopg.connect(db_dsn) as conn:
                conn.execute("SET lock_timeout = '10s'")
                with conn.transaction():
                    conn.execute(hold_sql, hold_params).fetchone()
                    park.entered.set()
                    assert park.release.wait(timeout=15)
                    conn.execute(flip_sql, flip_params)
            out.append(True)
        except BaseException as exc:  # noqa: BLE001
            err.append(exc)

    thread = threading.Thread(target=runner)
    thread.start()
    return thread, park, out, err


def test_a3_t1_enqueue_vs_amendment_both_orders(db_dsn, db, world, a3_spec, a3_bounded) -> None:
    """§7.1: the enqueue's fence SHARE and the amendment's track FOR UPDATE
    serialize in both orders — the fence is inside the enqueue transaction, so
    an amendment cannot interleave between the fence read and the job INSERT."""
    from microdrama.core.v3_tracks import StaleContentRevision  # noqa: F401

    scope = _a3_seed(db, world)

    # Order 1 — enqueue holds the fence SHARE (parked after the job INSERT);
    # the amendment waits, then its bump + sweep cancel the committed job.
    park = _Park()

    def enqueue_holding() -> None:
        with db.transaction() as tx:
            _a3_enqueue(
                db, world, scope, key="race-t1-a", tx_proxy=_ParkedTx(tx, "INSERT INTO jobs", park)
            )

    enqueuer, enq_out, enq_err = _a3_run(enqueue_holding)
    assert park.entered.wait(timeout=15)
    amend_out: list = []
    amend_err: list = []

    def amend() -> None:
        try:
            amend_out.append(_a3_amend(db, world, scope, ref="race-t1-amend"))
        except BaseException as exc:  # noqa: BLE001
            amend_err.append(exc)

    amender = threading.Thread(target=amend)
    amender.start()
    import time

    time.sleep(0.3)  # the amendment parks on the track FOR UPDATE
    park.release.set()
    enqueuer.join(timeout=15)
    amender.join(timeout=15)
    assert enq_err == [], enq_err
    assert amend_err == [], amend_err
    with db.transaction(readonly=True) as tx:
        job = tx.fetchone("SELECT status, outcome FROM jobs WHERE semantic_key = 'race-t1-a'")
        assert job["status"] == "CANCELLED"  # the amendment's sweep cancelled it
        assert job["outcome"]["reason"].startswith("amendment race-t1-amend")
        assert (
            tx.fetchval(
                "SELECT content_revision FROM episode_tracks WHERE episode_id = %s",
                (scope["episode_id"],),
            )
            == 1
        )

    # Order 2 — the amendment holds the track FOR UPDATE (uncommitted bump); the
    # enqueue's fence SHARE waits, and after the bump commits it refuses: no job row.
    scope2 = _a3_seed(db, world)
    holder, hold, raw_out, raw_err = _a3_raw_hold(
        db_dsn,
        "SELECT id FROM season_tracks WHERE season_id = %s FOR UPDATE",
        (scope2["season_id"],),
        "UPDATE episode_tracks SET content_revision = content_revision + 1 WHERE episode_id = %s",
        (scope2["episode_id"],),
    )
    assert hold.entered.wait(timeout=15)
    enq2_thread, _, enq2_err = _a3_run(lambda: _a3_enqueue(db, world, scope2, key="race-t1-b"))
    time.sleep(0.3)  # the enqueue parks on the fence SHARE
    hold.release.set()
    holder.join(timeout=15)
    enq2_thread.join(timeout=15)
    assert raw_err == [], raw_err
    assert len(enq2_err) == 1, enq2_err
    assert type(enq2_err[0]).__name__ == "StaleContentRevision", enq2_err
    with db.transaction(readonly=True) as tx:
        assert tx.fetchval("SELECT count(*) FROM jobs WHERE semantic_key = 'race-t1-b'") == 0


def _a3_claim_until(db: Database, world, job_id: UUID, *, worker: str) -> None:
    """Claim (up to a bounded number of pulls) until ``job_id`` is leased by
    ``worker``; other claimable jobs stay claimed (still cancellable, still in
    their own scopes)."""
    for _ in range(8):
        claimed = world.jobs.claim("production", worker_id=worker, lease_ms=300_000)
        if claimed is None:
            break
        if claimed.id == job_id:
            return
    raise AssertionError(f"job {job_id} never surfaced from the queue")


def _a3_collectable(db: Database, world, scope: dict, *, key: str) -> tuple[UUID, UUID]:
    """A claimed V3 job with one SUBMITTED provider operation (the LLM shape —
    unmetered, no reservation): the collector's normal input."""
    from microdrama.contracts.cost import ProviderOperationResult
    from microdrama.contracts.enums import (
        PrincipalKind,  # noqa: F401
        Provenance,
        ProviderOperationState,
    )
    from microdrama.core import provider_ops

    enqueued = _a3_enqueue(db, world, scope, key=key)
    _a3_claim_until(db, world, enqueued.job_id, worker="w-race")
    now = world.fakes.clock.now()
    with db.transaction() as tx:
        op = provider_ops.begin(
            tx,
            provider="llm-gateway",
            operation_kind="llm.subscription",
            client_token=f"race-op:{enqueued.job_id}",
            request_hash="a" * 64,
            job_id=enqueued.job_id,
            deadline_at=now,
            now=now,
        )
        provider_ops.record_result(
            tx,
            op.operation_id,
            ProviderOperationResult(
                operation_id=op.operation_id,
                state=ProviderOperationState.SUBMITTED,
                provenance=Provenance.LIVE_PROVIDER,
            ),
            now=now,
        )
    return enqueued.job_id, op.operation_id


class _RaceAsset:
    def __init__(self, key: str) -> None:
        self.asset_id = uuid.uuid4()
        self.object_key = f"v3-race/{key}.bin"
        self.sha256 = "c" * 64


def _a3_collect(
    db,
    world,
    job_id: UUID,
    operation_id: UUID,
    *,
    park: _Park | None = None,
    accept_calls: list | None = None,
    settle_calls: list | None = None,
):
    from microdrama.contracts.cost import ProviderOperationResult
    from microdrama.contracts.enums import Provenance, ProviderOperationState
    from microdrama.core.v3_collect import collect_paid_result

    def persist(tx, item):  # noqa: ANN001
        if park is not None:
            park.maybe_park("collect persist")
        return _RaceAsset(f"out-{item}")

    def accept(tx, job_row, assets):  # noqa: ANN001
        if accept_calls is not None:
            accept_calls.append(str(job_row["id"]))

    def settle() -> None:
        if settle_calls is not None:
            settle_calls.append(operation_id)

    return collect_paid_result(
        world.db,
        jobs=world.jobs,
        job_id=job_id,
        operation_id=operation_id,
        result=ProviderOperationResult(
            operation_id=operation_id,
            state=ProviderOperationState.SUCCEEDED,
            provenance=Provenance.LIVE_PROVIDER,
        ),
        now=world.fakes.clock.now(),
        prepared=[0],
        persist=persist,
        accept=accept,
        settle=settle,
        worker_id="w-race",
        receipt_refs=[],
    )


def test_a3_t2_collector_vs_amendment_both_orders(db_dsn, db, world, a3_spec, a3_bounded) -> None:
    """§7.2 (the A-T12a core): the collector's fence SHARE and the amendment's
    track FOR UPDATE serialize; no intermediate write ever lands as current at
    N+1 — the collector's committed N-writes stay at N behind the moved fence."""
    import time

    from microdrama.core.v3_tracks import StaleContentRevision

    scope = _a3_seed(db, world)
    job_id, operation_id = _a3_collectable(db, world, scope, key="race-t2-a")
    accept_calls: list = []
    settle_calls: list = []
    park = _Park()

    def collect_holding():
        return _a3_collect(
            db,
            world,
            job_id,
            operation_id,
            park=park,
            accept_calls=accept_calls,
            settle_calls=settle_calls,
        )

    collector, col_out, col_err = _a3_run(collect_holding)
    assert park.entered.wait(timeout=15)
    amend_out: list = []
    amend_err: list = []

    def amend() -> None:
        try:
            amend_out.append(_a3_amend(db, world, scope, ref="race-t2-amend"))
        except BaseException as exc:  # noqa: BLE001
            amend_err.append(exc)

    amender = threading.Thread(target=amend)
    amender.start()
    time.sleep(0.3)  # the amendment parks on the track FOR UPDATE
    park.release.set()
    collector.join(timeout=15)
    amender.join(timeout=15)
    assert col_err == [], col_err
    assert amend_err == [], amend_err
    collected = col_out[0]
    assert collected.classification == "current" and collected.installed
    assert accept_calls and settle_calls == [operation_id]  # N-writes committed
    with db.transaction(readonly=True) as tx:
        # the amendment's closure saw the committed N-writes: the fence moved
        # with the bump and the (still RUNNING) job was swept — CANCELLED
        assert tx.fetchval("SELECT status FROM jobs WHERE id = %s", (job_id,)) == "CANCELLED"
        assert (
            tx.fetchval(
                "SELECT content_revision FROM episode_tracks WHERE episode_id = %s",
                (scope["episode_id"],),
            )
            == 1
        )
    # nothing A wrote is current at N+1: fresh work at the old fence is refused
    with pytest.raises(StaleContentRevision):
        _a3_enqueue(db, world, scope, key="race-t2-after-0", revision=0)
    _a3_enqueue(db, world, scope, key="race-t2-after-1", revision=1)

    # Order 2 — the amendment's bump commits first; the collector classifies
    # 'stale' at the ordered lock: quarantine evidence, money normal, NO install.
    scope2 = _a3_seed(db, world)
    job2, op2 = _a3_collectable(db, world, scope2, key="race-t2-b")
    holder, hold, raw_out, raw_err = _a3_raw_hold(
        db_dsn,
        "SELECT id FROM episode_tracks WHERE episode_id = %s FOR UPDATE",
        (scope2["episode_id"],),
        "UPDATE episode_tracks SET content_revision = content_revision + 1 WHERE episode_id = %s",
        (scope2["episode_id"],),
    )
    assert hold.entered.wait(timeout=15)
    accept2: list = []
    settle2: list = []
    collector2, col2_out, col2_err = _a3_run(
        lambda: _a3_collect(db, world, job2, op2, accept_calls=accept2, settle_calls=settle2)
    )
    time.sleep(0.3)  # the collector parks on the fence SHARE
    hold.release.set()
    holder.join(timeout=15)
    collector2.join(timeout=15)
    assert raw_err == [], raw_err
    assert col2_err == [], col2_err
    assert col2_out[0].classification == "stale"
    assert col2_out[0].installed is False
    assert accept2 == [] and settle2 == [op2]
    with db.transaction(readonly=True) as tx:
        assert tx.fetchval("SELECT count(*) FROM stale_artifacts WHERE job_id = %s", (job2,)) == 1


def _a3_park_job_lock(monkeypatch, park: _Park, job_id: UUID) -> None:
    """Park the JobService right after ``_lock`` takes the job row FOR UPDATE —
    inside whatever service transaction runs next for ``job_id`` (the resolve /
    cancellation chains' #5 point)."""
    from microdrama.core.jobs import JobService

    original = JobService._lock

    def parked_lock(tx, target_id):  # noqa: ANN001
        row = original(tx, target_id)
        if target_id == job_id:
            park.maybe_park("job _lock")
        return row

    monkeypatch.setattr(JobService, "_lock", staticmethod(parked_lock))


def _a3_quarantined_job(db: Database, world, scope: dict, *, key: str) -> tuple[UUID, UUID]:
    from microdrama.contracts.cost import ProviderOperationResult
    from microdrama.contracts.enums import (
        JobStatus,
        Provenance,
        ProviderOperationState,
    )
    from microdrama.core import provider_ops
    from microdrama.core.jobs import NeedsReconciliation

    job_id, operation_id = _a3_collectable(db, world, scope, key=key)
    now = world.fakes.clock.now()
    with db.transaction() as tx:
        provider_ops.record_result(
            tx,
            operation_id,
            ProviderOperationResult(
                operation_id=operation_id,
                state=ProviderOperationState.SUCCEEDED,
                provenance=Provenance.LIVE_PROVIDER,
            ),
            now=now,
        )
    world.jobs.finish(
        job_id, worker_id="w-race", outcome=NeedsReconciliation(detail="race quarantine")
    )
    assert world.jobs.get(job_id).status is JobStatus.NEEDS_RECONCILIATION
    return job_id, operation_id


def _a3_operator(world):
    from microdrama.contracts.principals import Principal, PrincipalKind

    return Principal(principal_id="svc:a3-race", kind=PrincipalKind.SCHEDULER)


def test_a3_t3_resolve_reconciliation_vs_amendment_both_orders(
    db_dsn, db, world, a3_spec, a3_bounded, monkeypatch
) -> None:
    """§7.3: fence SHARE -> job FOR UPDATE (resolve) against track FOR UPDATE ->
    job FOR UPDATE (amendment): both orders complete without deadlock; when the
    amendment wins, the resolution records quarantined + stale evidence."""
    import time

    from microdrama.contracts.enums import JobStatus

    operator = _a3_operator(world)
    scope = _a3_seed(db, world)
    job_id, operation_id = _a3_quarantined_job(db, world, scope, key="race-t3-a")
    park = _Park()
    _a3_park_job_lock(monkeypatch, park, job_id)

    def resolve_holding():
        return world.jobs.resolve_reconciliation(
            job_id, actor=operator, resolution="SUCCEEDED", evidence="recorded success"
        )

    resolver, res_out, res_err = _a3_run(resolve_holding)
    assert park.entered.wait(timeout=15)
    amend_out: list = []
    amend_err: list = []

    def amend() -> None:
        try:
            amend_out.append(_a3_amend(db, world, scope, ref="race-t3-amend"))
        except BaseException as exc:  # noqa: BLE001
            amend_err.append(exc)

    amender = threading.Thread(target=amend)
    amender.start()
    time.sleep(0.3)  # the amendment parks on the track FOR UPDATE
    park.release.set()
    resolver.join(timeout=15)
    amender.join(timeout=15)
    assert res_err == [], res_err
    assert amend_err == [], amend_err  # order 1 completes without deadlock
    assert res_out[0].status is JobStatus.SUCCEEDED
    with db.transaction(readonly=True) as tx:
        assert (
            tx.fetchval("SELECT count(*) FROM stale_artifacts WHERE job_id = %s", (job_id,)) == 0
        )  # the resolution was current when it committed

    # Order 2 — the amendment wins: the bump commits while the resolver waits at
    # the ordered scope lock; the resolution still records the success, but
    # quarantined, with stale_artifacts evidence and no installation.
    scope2 = _a3_seed(db, world)
    job2, op2 = _a3_quarantined_job(db, world, scope2, key="race-t3-b")
    holder, hold, raw_out, raw_err = _a3_raw_hold(
        db_dsn,
        "SELECT id FROM season_tracks WHERE season_id = %s FOR UPDATE",
        (scope2["season_id"],),
        "UPDATE episode_tracks SET content_revision = content_revision + 1 WHERE episode_id = %s",
        (scope2["episode_id"],),
    )
    assert hold.entered.wait(timeout=15)
    resolver2, res2_out, res2_err = _a3_run(
        lambda: world.jobs.resolve_reconciliation(
            job2, actor=operator, resolution="SUCCEEDED", evidence="recorded success"
        )
    )
    time.sleep(0.3)  # the resolver parks on the fence SHARE
    hold.release.set()
    holder.join(timeout=15)
    resolver2.join(timeout=15)
    assert raw_err == [], raw_err
    assert res2_err == [], res2_err
    resolved2 = res2_out[0]
    assert resolved2.status is JobStatus.SUCCEEDED
    assert resolved2.outcome["quarantined"] is True
    with db.transaction(readonly=True) as tx:
        assert tx.fetchval("SELECT count(*) FROM stale_artifacts WHERE job_id = %s", (job2,)) == 1


def test_a3_t4_cancel_in_vs_live_worker(
    db_dsn, db, world, a3_spec, a3_bounded, monkeypatch
) -> None:
    """§7.4: cancel_in under the §6 chain (track FOR UPDATE -> job FOR UPDATE)
    against a live worker's guard (#5 SHARE): the worker's next guard/finish
    raises Conflict after the cancellation commits — stop-without-finish; the
    operation row is untouched and stays a blocking wait."""
    import time

    from microdrama.contracts.errors import Conflict

    scope = _a3_seed(db, world)
    job_id, operation_id = _a3_collectable(db, world, scope, key="race-t4")
    park = _Park()
    _a3_park_job_lock(monkeypatch, park, job_id)

    def cancel_holding() -> None:
        with db.transaction() as tx:
            _a3_sweep_only(tx, world, scope)

    canceller, _can_out, can_err = _a3_run(cancel_holding)
    assert park.entered.wait(timeout=15)
    guard_err: list = []

    def worker_guard() -> None:
        try:
            with db.transaction() as tx:
                world.jobs.lease_guard(tx, job_id, worker_id="w-race")
        except BaseException as exc:  # noqa: BLE001
            guard_err.append(exc)

    worker = threading.Thread(target=worker_guard)
    worker.start()
    time.sleep(0.3)  # the worker's SHARE parks on the cancellation's FOR UPDATE
    park.release.set()
    canceller.join(timeout=15)
    worker.join(timeout=15)
    assert can_err == [], can_err
    assert len(guard_err) == 1 and isinstance(guard_err[0], Conflict), guard_err
    # stop-without-finish: the worker's finish is refused too, nothing recorded
    from microdrama.core.jobs import Succeeded

    with pytest.raises(Conflict):
        world.jobs.finish(
            job_id,
            worker_id="w-race",
            outcome=Succeeded(result={}),
        )
    with db.transaction(readonly=True) as tx:
        job = tx.fetchone("SELECT status, lease_owner FROM jobs WHERE id = %s", (job_id,))
        assert job["status"] == "CANCELLED" and job["lease_owner"] is None
        # the operation and its reservation story are untouched: it keeps
        # blocking track_waits until §4.1 settles it
        assert (
            tx.fetchval("SELECT state FROM provider_operations WHERE id = %s", (operation_id,))
            == "SUBMITTED"
        )
        wait = tx.fetchone(
            "SELECT operation_id FROM track_waits WHERE operation_id = %s", (operation_id,)
        )
        assert wait is not None


def _a3_sweep_only(tx, world, scope: dict) -> None:
    """The §6 cancellation chain on the caller's transaction: #2a FOR UPDATE ->
    #3 episode FOR UPDATE -> the §6.1 sweep (cancel_in per cancellable job)."""
    from microdrama.core.v3_tracks import CANCELLABLE_STATUSES

    tx.fetchone(
        "SELECT id FROM season_tracks WHERE season_id = %s FOR UPDATE", (scope["season_id"],)
    )
    tx.fetchone(
        "SELECT et.id FROM episode_tracks et JOIN episodes e ON e.id = et.episode_id "
        "WHERE et.episode_id = %s AND e.season_id = %s FOR UPDATE OF et",
        (scope["episode_id"], scope["season_id"]),
    )
    for row in tx.fetchall(
        "SELECT id FROM jobs WHERE track IS NOT NULL AND season_id = %s "
        "AND episode_id = %s AND status = ANY(%s) ORDER BY id",
        (scope["season_id"], scope["episode_id"], list(CANCELLABLE_STATUSES)),
    ):
        world.jobs.cancel_in(tx, row["id"], reason="amendment race-t4", now=None)


def test_a3_t5_claim_vs_amendment_and_cancel_both_orders(
    db_dsn, db, world, a3_spec, a3_bounded
) -> None:
    """§7.5 (N3R3-4, N3-4): claim admission against an amendment and against
    cancel_season, both synchronized orders. Amendment/cancel committed first ->
    admission refuses (STALE_CONTENT / SCOPE_CANCELLED), never leased. Admission
    first -> the job leases, but its first fenced mutation raises and never
    writes; a current job leases normally in both orders."""

    from microdrama.contracts.enums import JobStatus
    from microdrama.core.v3_tracks import (
        ScopeCancelled,
        StaleContentRevision,
        fence,
        resolve_fence_scope,
    )

    # (1a-i) the rewind amendment committed first (bump + sweep): the job is
    # cancelled by the sweep before the claim ever sees it — never leased
    scope = _a3_seed(db, world)
    enq = _a3_enqueue(db, world, scope, key="race-t5-amend-first")
    _a3_amend(db, world, scope, ref="race-t5-amend")  # committed bump + sweep
    claimed = world.jobs.claim("production", worker_id="w-t5", lease_ms=60_000)
    assert claimed is None or claimed.id != enq.job_id  # never leased
    job = world.jobs.get(enq.job_id)
    assert job.status is JobStatus.CANCELLED
    assert job.outcome["reason"].startswith("amendment race-t5-amend")

    # (1a-ii) a committed bump WITHOUT a sweep (the job stayed QUEUED): the
    # claim's admission arm finishes it CANCELLED/STALE_CONTENT, never leased
    scope_a2 = _a3_seed(db, world)
    enq_a2 = _a3_enqueue(db, world, scope_a2, key="race-t5-bump-first")
    with db.transaction() as tx:
        tx.execute(
            "UPDATE episode_tracks SET content_revision = content_revision + 1 "
            "WHERE episode_id = %s",
            (scope_a2["episode_id"],),
        )
    claimed_a2 = world.jobs.claim("production", worker_id="w-t5", lease_ms=60_000)
    assert claimed_a2 is None or claimed_a2.id != enq_a2.job_id
    job_a2 = world.jobs.get(enq_a2.job_id)
    assert job_a2.status is JobStatus.CANCELLED
    assert job_a2.error_code == "STALE_CONTENT"  # the admission arm's classification

    # (1b) cancel_season committed first: admission SCOPE_CANCELLED
    scope_b = _a3_seed(db, world)
    enq_b = _a3_enqueue(db, world, scope_b, key="race-t5-cancel-first")
    world.v3_tracks.cancel_season(
        scope_b["principal"],
        season_id=scope_b["season_id"],
        expected_revision=0,
        reason="race t5",
        idempotency_key="race-t5-cancel",
    )
    claimed_b = world.jobs.claim("production", worker_id="w-t5", lease_ms=60_000)
    assert claimed_b is None or claimed_b.id != enq_b.job_id
    job_b = world.jobs.get(enq_b.job_id)
    assert job_b.status is JobStatus.CANCELLED  # the sweep won; never leased

    # (1b-ii) a sweep-less scope cancel (the track's cancelled_at alone): the
    # job stays QUEUED and the claim's admission arm refuses it SCOPE_CANCELLED
    scope_b2 = _a3_seed(db, world)
    enq_b2 = _a3_enqueue(db, world, scope_b2, key="race-t5-cancel-nosweep")
    with db.transaction() as tx:
        tx.execute(
            "UPDATE season_tracks SET cancelled_at = now() WHERE season_id = %s",
            (scope_b2["season_id"],),
        )
    claimed_b2 = world.jobs.claim("production", worker_id="w-t5", lease_ms=60_000)
    assert claimed_b2 is None or claimed_b2.id != enq_b2.job_id
    job_b2 = world.jobs.get(enq_b2.job_id)
    assert job_b2.status is JobStatus.CANCELLED
    assert job_b2.error_code == "SCOPE_CANCELLED"

    # (2a) admission first vs the amendment: the claim's plain reads see N, the
    # job leases, the amendment's bump commits under the held track and its
    # sweep cancels the RUNNING job — the first fenced mutation never writes.
    scope2 = _a3_seed(db, world)
    enq2 = _a3_enqueue(db, world, scope2, key="race-t5-admission-first")
    holder, hold, raw_out, raw_err = _a3_raw_hold(
        db_dsn,
        "SELECT id FROM season_tracks WHERE season_id = %s FOR UPDATE",
        (scope2["season_id"],),
        "UPDATE episode_tracks SET content_revision = content_revision + 1 WHERE episode_id = %s",
        (scope2["episode_id"],),
    )
    assert hold.entered.wait(timeout=15)
    leased = world.jobs.claim("production", worker_id="w-t5b", lease_ms=60_000)
    assert leased is not None and leased.id == enq2.job_id  # admission won
    hold.release.set()
    holder.join(timeout=15)
    assert raw_err == [], raw_err
    with db.transaction(readonly=True) as tx:
        assert (
            tx.fetchval(
                "SELECT content_revision FROM episode_tracks WHERE episode_id = %s",
                (scope2["episode_id"],),
            )
            == 1
        )
    # the handler's first fenced mutation raises — never a write
    with db.transaction() as tx, pytest.raises(StaleContentRevision):
        row = tx.fetchone("SELECT * FROM jobs WHERE id = %s", (enq2.job_id,))
        fence(tx, resolve_fence_scope(row), expected=0)

    # (2b) admission first vs cancel_season: same race, ScopeCancelled at the
    # mutation fence; enqueue after the committed sweep refuses too (N3-4)
    scope3 = _a3_seed(db, world)
    enq3 = _a3_enqueue(db, world, scope3, key="race-t5-adm-cancel")
    holder3, hold3, _raw3, raw3_err = _a3_raw_hold(
        db_dsn,
        "SELECT id FROM season_tracks WHERE season_id = %s FOR UPDATE",
        (scope3["season_id"],),
        "UPDATE season_tracks SET cancelled_at = now() WHERE season_id = %s",
        (scope3["season_id"],),
    )
    assert hold3.entered.wait(timeout=15)
    leased3 = world.jobs.claim("production", worker_id="w-t5c", lease_ms=60_000)
    assert leased3 is not None and leased3.id == enq3.job_id
    hold3.release.set()
    holder3.join(timeout=15)
    assert raw3_err == [], raw3_err
    with db.transaction() as tx, pytest.raises(ScopeCancelled):
        row = tx.fetchone("SELECT * FROM jobs WHERE id = %s", (enq3.job_id,))
        fence(tx, resolve_fence_scope(row), expected=0)
    with pytest.raises(ScopeCancelled):
        _a3_enqueue(db, world, scope3, key="race-t5-after-cancel")

    # (3) a current job leases normally in both orders
    scope4 = _a3_seed(db, world)
    enq4 = _a3_enqueue(db, world, scope4, key="race-t5-current")
    leased4 = world.jobs.claim("production", worker_id="w-t5d", lease_ms=60_000)
    assert leased4 is not None and leased4.id == enq4.job_id
    assert world.jobs.get(enq4.job_id).status is JobStatus.RUNNING
    with db.transaction() as tx:
        row = tx.fetchone("SELECT * FROM jobs WHERE id = %s", (enq4.job_id,))
        assert fence(tx, resolve_fence_scope(row), expected=0) == 0


def _a3_paid_scaffold(db: Database, world, scope: dict) -> UUID:
    """An EPISODE budget account + ACTIVE reservation through the REAL budget
    service (counters, step and aggregate mirrors all consistent), so the
    service's own paths accept it — release, the t7a opponent, must genuinely
    commit. The account is parented to the season aggregate and carries every
    category row (GPU covers the hold): the scaffold the real v3 flow
    guarantees, not a bare row."""
    from datetime import timedelta

    from microdrama.contracts.cost import BudgetReservationRequest, ExposureCeilings
    from microdrama.contracts.enums import (
        BudgetCategory,
        BudgetScopeKind,
        PriceUnit,
        QueueName,
    )
    from microdrama.testing.fakes import fake_price_quote

    with db.transaction() as tx:
        account_id = uuid.uuid4()
        insert_row(
            tx,
            "budget_accounts",
            {
                "id": account_id,
                "scope_kind": "EPISODE",
                "season_id": scope["season_id"],
                "episode_id": scope["episode_id"],
                "parent_account_id": scope["season_account"],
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
                    "allocated_micro_usd": 2_000_000
                    if category is BudgetCategory.GPU_GENERATION
                    else 0,
                },
            )
        tx.execute(
            "INSERT INTO budget_steps (season_id, step_key, cap_micro_usd) "
            "VALUES (%s, 'step_06', 10000000) ON CONFLICT DO NOTHING",
            (scope["season_id"],),
        )
    price = fake_price_quote(unit=PriceUnit.GPU_SECOND)
    reservation = world.budget.reserve(
        BudgetReservationRequest(
            request_id=uuid.uuid4(),
            semantic_key=f"race-res:{uuid.uuid4().hex}",
            scope_kind=BudgetScopeKind.EPISODE,
            episode_id=scope["episode_id"],
            season_id=scope["season_id"],
            category=BudgetCategory.GPU_GENERATION,
            queue=QueueName.PRODUCTION,
            provider="runpod",
            operation_kind="render.comfy",
            price=price,
            ceilings=ExposureCeilings(timeout_ms=60_000, max_units=1),
            worst_case_micro_usd=1_000_000,
            expires_at=price.as_of + timedelta(days=90),
            step_key="step_06",
        )
    )
    return reservation.id


def _a3_begin_v3(
    db, world, job_id: UUID, reservation_id: UUID | None, *, token: str, tx_proxy=None
):
    from microdrama.core.provider_ops import begin_v3

    now = world.fakes.clock.now()

    def run(tx):  # noqa: ANN001
        return begin_v3(
            tx,
            provider="runpod" if reservation_id is not None else "llm-gateway",
            operation_kind="render.comfy" if reservation_id is not None else "llm.subscription",
            client_token=token,
            request_hash="e" * 64,
            job_id=job_id,
            deadline_at=now,
            now=now,
            reservation_id=reservation_id,
        )

    if tx_proxy is not None:
        return run(tx_proxy)
    with db.transaction() as tx:
        return run(tx)


def test_a3_t6_begin_vs_begin_and_rearm_vs_rearm(db, world, a3_spec, a3_bounded) -> None:
    """§7.6 (N3-5, N3R3-2): two connections begin on one job — exactly one
    INSERT, the other replays the same client_token row (the 6a advisory
    serialises them); the same one-writer proof for two concurrent rearms of
    one NOT_FOUND operation — exactly one rearm commits."""
    import time

    from microdrama.contracts.cost import ProviderOperationResult
    from microdrama.contracts.enums import Provenance, ProviderOperationState
    from microdrama.contracts.errors import InvalidTransition
    from microdrama.core import provider_ops
    from microdrama.core.provider_ops import resubmit_allowed_v3

    # LLM shape (unmetered): advisory-serialised, one INSERT + one replay
    scope = _a3_seed(db, world)
    enq = _a3_enqueue(db, world, scope, key="race-t6-llm")
    park = _Park()

    def begin_holding():
        with db.transaction() as tx:
            return _a3_begin_v3(
                db,
                world,
                enq.job_id,
                None,
                token="race-t6:llm",
                tx_proxy=_ParkedTx(tx, "INSERT INTO provider_operations", park),
            )

    first, first_out, first_err = _a3_run(begin_holding)
    assert park.entered.wait(timeout=15)
    second, second_out, second_err = _a3_run(
        lambda: _a3_begin_v3(db, world, enq.job_id, None, token="race-t6:llm")
    )
    time.sleep(0.3)  # the second begin parks on the 6a advisory
    park.release.set()
    first.join(timeout=15)
    second.join(timeout=15)
    assert first_err == [], first_err
    assert second_err == [], second_err
    assert first_out[0].operation_id == second_out[0].operation_id  # replay, not a copy
    with db.transaction(readonly=True) as tx:
        assert (
            tx.fetchval("SELECT count(*) FROM provider_operations WHERE job_id = %s", (enq.job_id,))
            == 1
        )

    # paid shape: one job + one reservation, same one-writer proof
    scope2 = _a3_seed(db, world)
    enq2 = _a3_enqueue(db, world, scope2, key="race-t6-paid")
    reservation_id = _a3_paid_scaffold(db, world, scope2)
    park2 = _Park()

    def begin_paid_holding():
        with db.transaction() as tx:
            return _a3_begin_v3(
                db,
                world,
                enq2.job_id,
                reservation_id,
                token="race-t6:paid",
                tx_proxy=_ParkedTx(tx, "INSERT INTO provider_operations", park2),
            )

    first2, first2_out, first2_err = _a3_run(begin_paid_holding)
    assert park2.entered.wait(timeout=15)
    second2, second2_out, second2_err = _a3_run(
        lambda: _a3_begin_v3(db, world, enq2.job_id, reservation_id, token="race-t6:paid")
    )
    time.sleep(0.3)
    park2.release.set()
    first2.join(timeout=15)
    second2.join(timeout=15)
    assert first2_err == [], first2_err
    assert second2_err == [], second2_err
    assert first2_out[0].operation_id == second2_out[0].operation_id
    with db.transaction(readonly=True) as tx:
        assert (
            tx.fetchval(
                "SELECT count(*) FROM provider_operations WHERE job_id = %s", (enq2.job_id,)
            )
            == 1
        )

    # rearm vs rearm on one NOT_FOUND operation: exactly one rearm commits
    scope3 = _a3_seed(db, world)
    enq3 = _a3_enqueue(db, world, scope3, key="race-t6-rearm")
    reservation3 = _a3_paid_scaffold(db, world, scope3)
    now = world.fakes.clock.now()
    with db.transaction() as tx:
        op = _a3_begin_v3(db, world, enq3.job_id, reservation3, token="race-t6:rearm")
        provider_ops.record_result(
            tx,
            op.operation_id,
            ProviderOperationResult(
                operation_id=op.operation_id,
                state=ProviderOperationState.NOT_FOUND,
                provenance=Provenance.LIVE_PROVIDER,
            ),
            now=now,
        )
    park3 = _Park()

    def rearm_holding():
        with db.transaction() as tx:
            return resubmit_allowed_v3(
                _ParkedTx(tx, "UPDATE provider_operations", park3), op.operation_id, now=now
            )

    rearm1, rearm1_out, rearm1_err = _a3_run(rearm_holding)
    assert park3.entered.wait(timeout=15)
    rearm2, rearm2_out, rearm2_err = _a3_run(lambda: _a3_rearm(db, world, op.operation_id))
    time.sleep(0.3)  # the second rearm parks on the 6a advisory
    park3.release.set()
    rearm1.join(timeout=15)
    rearm2.join(timeout=15)
    assert rearm1_err == [], rearm1_err
    assert len(rearm2_err) == 1 and isinstance(rearm2_err[0], InvalidTransition), rearm2_err
    with db.transaction(readonly=True) as tx:
        row = tx.fetchone(
            "SELECT state, attempt FROM provider_operations WHERE id = %s", (op.operation_id,)
        )
        assert row["state"] == "PENDING_SUBMIT" and row["attempt"] == 2  # exactly one rearm


def _a3_rearm(db: Database, world, operation_id: UUID):
    from microdrama.core.provider_ops import resubmit_allowed_v3

    with db.transaction() as tx:
        return resubmit_allowed_v3(tx, operation_id, now=world.fakes.clock.now())


def test_a3_t7a_paid_begin_and_rearm_vs_release_both_interleavings(
    db, world, a3_spec, a3_bounded
) -> None:
    """§7.7(a) (N3R3-2): the V3 paid begin/rearm paths take #7b AFTER #6, each
    audited separately, each against a concurrent budget release's #7 chain, in
    both synchronized interleavings — deadlock-free; whichever wins, the loser
    sees the committed state and refuses whole. A release is never lost and an
    ineligible reservation never begins or rearms."""
    import time

    from microdrama.contracts.errors import Conflict

    # begin, interleaving 1 — release wins: begin parked after the 6a advisories
    # and the client-token replay check, BEFORE the operation INSERT — an
    # uncommitted INSERT would pin the reservation row FOR KEY SHARE through the
    # reservation_id FK and the release could never win. The release sees no
    # operation, commits RELEASED; begin's INSERT lands, its #7b FOR SHARE then
    # validates the committed state and refuses — the INSERT rolls back whole.
    scope = _a3_seed(db, world)
    enq = _a3_enqueue(db, world, scope, key="race-t7a-b1")
    reservation = _a3_paid_scaffold(db, world, scope)
    park = _Park()

    def begin_holding():
        with db.transaction() as tx:
            return _a3_begin_v3(
                db,
                world,
                enq.job_id,
                reservation,
                token="race-t7a:b1",
                tx_proxy=_ParkedTx(tx, "AND client_token = %s", park),
            )

    begin_t, _b_out, begin_err = _a3_run(begin_holding)
    assert park.entered.wait(timeout=15)
    rel_t, _r_out, rel_err = _a3_run(lambda: world.budget.release(reservation, reason="race t7a"))
    rel_t.join(timeout=15)
    assert rel_err == [], rel_err  # the release committed
    park.release.set()
    begin_t.join(timeout=15)
    assert len(begin_err) == 1 and isinstance(begin_err[0], Conflict), begin_err
    with db.transaction(readonly=True) as tx:
        assert (
            tx.fetchval("SELECT count(*) FROM provider_operations WHERE job_id = %s", (enq.job_id,))
            == 0
        )  # rolled back whole
        assert (
            tx.fetchval("SELECT state FROM reservations WHERE id = %s", (reservation,))
            == "RELEASED"
        )

    # begin, interleaving 2 — begin wins: parked AFTER the #7b validation SHARE
    # (6a+6c+7b held); the release blocks on the reservation row, then sees the
    # committed PENDING_SUBMIT operation and refuses — the hold is never lost.
    scope2 = _a3_seed(db, world)
    enq2 = _a3_enqueue(db, world, scope2, key="race-t7a-b2")
    reservation2 = _a3_paid_scaffold(db, world, scope2)
    park2 = _Park()

    def begin_holding_2():
        with db.transaction() as tx:
            return _a3_begin_v3(
                db,
                world,
                enq2.job_id,
                reservation2,
                token="race-t7a:b2",
                tx_proxy=_ParkedTx(tx, "FROM reservations WHERE id = %s FOR SHARE", park2),
            )

    begin2_t, begin2_out, begin2_err = _a3_run(begin_holding_2)
    assert park2.entered.wait(timeout=15)
    rel2_t, _r2_out, rel2_err = _a3_run(
        lambda: world.budget.release(reservation2, reason="race t7a-2")
    )
    time.sleep(0.3)  # the release parks on the reservation row (7b)
    park2.release.set()
    begin2_t.join(timeout=15)
    rel2_t.join(timeout=15)
    assert begin2_err == [], begin2_err  # the begin committed (#6 -> #7b, eligible)
    assert len(rel2_err) == 1 and isinstance(rel2_err[0], Conflict), rel2_err
    with db.transaction(readonly=True) as tx:
        assert (
            tx.fetchval("SELECT state FROM reservations WHERE id = %s", (reservation2,)) == "ACTIVE"
        )
        assert (
            tx.fetchval("SELECT state FROM provider_operations WHERE job_id = %s", (enq2.job_id,))
            == "PENDING_SUBMIT"
        )

    # rearm, interleaving 1 — release wins: the rearm parked AFTER its operation
    # UPDATE (before #7b); the release commits; the rearm's #7b validation
    # refuses and the rearm rolls back whole.
    scope3 = _a3_seed(db, world)
    enq3 = _a3_enqueue(db, world, scope3, key="race-t7a-r1")
    reservation3 = _a3_paid_scaffold(db, world, scope3)
    now = world.fakes.clock.now()
    from microdrama.contracts.cost import ProviderOperationResult
    from microdrama.contracts.enums import Provenance, ProviderOperationState
    from microdrama.core import provider_ops
    from microdrama.core.provider_ops import resubmit_allowed_v3

    with db.transaction() as tx:
        op3 = _a3_begin_v3(db, world, enq3.job_id, reservation3, token="race-t7a:r1")
        provider_ops.record_result(
            tx,
            op3.operation_id,
            ProviderOperationResult(
                operation_id=op3.operation_id,
                state=ProviderOperationState.NOT_FOUND,
                provenance=Provenance.LIVE_PROVIDER,
            ),
            now=now,
        )
    park3 = _Park()

    def rearm_holding():
        with db.transaction() as tx:
            return resubmit_allowed_v3(
                _ParkedTx(tx, "UPDATE provider_operations", park3), op3.operation_id, now=now
            )

    rearm_t, _rm_out, rearm_err = _a3_run(rearm_holding)
    assert park3.entered.wait(timeout=15)
    rel3_t, _r3_out, rel3_err = _a3_run(
        lambda: world.budget.release(reservation3, reason="race t7a-3")
    )
    rel3_t.join(timeout=15)
    assert rel3_err == [], rel3_err
    park3.release.set()
    rearm_t.join(timeout=15)
    assert len(rearm_err) == 1 and isinstance(rearm_err[0], Conflict), rearm_err
    with db.transaction(readonly=True) as tx:
        assert (
            tx.fetchval("SELECT state FROM provider_operations WHERE id = %s", (op3.operation_id,))
            == "NOT_FOUND"
        )  # the rearm rolled back whole
        assert (
            tx.fetchval("SELECT state FROM reservations WHERE id = %s", (reservation3,))
            == "RELEASED"
        )

    # rearm, interleaving 2 — rearm wins: parked after its #7b validation SHARE;
    # the release then refuses on the committed PENDING_SUBMIT.
    scope4 = _a3_seed(db, world)
    enq4 = _a3_enqueue(db, world, scope4, key="race-t7a-r2")
    reservation4 = _a3_paid_scaffold(db, world, scope4)
    with db.transaction() as tx:
        op4 = _a3_begin_v3(db, world, enq4.job_id, reservation4, token="race-t7a:r2")
        provider_ops.record_result(
            tx,
            op4.operation_id,
            ProviderOperationResult(
                operation_id=op4.operation_id,
                state=ProviderOperationState.NOT_FOUND,
                provenance=Provenance.LIVE_PROVIDER,
            ),
            now=now,
        )
    park4 = _Park()

    def rearm_holding_2():
        with db.transaction() as tx:
            return resubmit_allowed_v3(
                _ParkedTx(tx, "FROM reservations WHERE id = %s FOR SHARE", park4),
                op4.operation_id,
                now=now,
            )

    rearm4_t, _rm4_out, rearm4_err = _a3_run(rearm_holding_2)
    assert park4.entered.wait(timeout=15)
    rel4_t, _r4_out, rel4_err = _a3_run(
        lambda: world.budget.release(reservation4, reason="race t7a-4")
    )
    time.sleep(0.3)
    park4.release.set()
    rearm4_t.join(timeout=15)
    rel4_t.join(timeout=15)
    assert rearm4_err == [], rearm4_err
    assert len(rel4_err) == 1 and isinstance(rel4_err[0], Conflict), rel4_err
    with db.transaction(readonly=True) as tx:
        assert (
            tx.fetchval("SELECT state FROM provider_operations WHERE id = %s", (op4.operation_id,))
            == "PENDING_SUBMIT"
        )
        assert (
            tx.fetchval("SELECT state FROM reservations WHERE id = %s", (reservation4,)) == "ACTIVE"
        )


def test_a3_t7b_paid_rearm_vs_settlement_and_v1_shape(db, world, a3_spec, a3_bounded) -> None:
    """§7.7(b) (N3R3-2): a committed begin/rearm's operation settles exactly
    once against a concurrent settlement — both orders deadlock-free, no double
    settlement, no settle-then-rearm of the same operation. The V1
    ``provider_ops.begin`` #7→#6 shape stays unchanged for V1 callers (W1)."""
    import time

    from microdrama.contracts.cost import ProviderOperationResult
    from microdrama.contracts.enums import Provenance, ProviderOperationState
    from microdrama.contracts.errors import InvalidTransition
    from microdrama.core import provider_ops
    from microdrama.core.provider_ops import resubmit_allowed_v3

    now = world.fakes.clock.now()

    def _result(op_id, state):  # noqa: ANN001
        return ProviderOperationResult(
            operation_id=op_id, state=state, provenance=Provenance.LIVE_PROVIDER
        )

    # settle vs settle on one SUBMITTED operation: exactly one settlement
    scope = _a3_seed(db, world)
    enq = _a3_enqueue(db, world, scope, key="race-t7b-s1")
    reservation = _a3_paid_scaffold(db, world, scope)
    with db.transaction() as tx:
        op = _a3_begin_v3(db, world, enq.job_id, reservation, token="race-t7b:s1")
        provider_ops.record_result(
            tx,
            op.operation_id,
            _result(op.operation_id, ProviderOperationState.SUBMITTED),
            now=now,
        )
    park = _Park()

    def settle_holding():
        with db.transaction() as tx:
            provider_ops.record_result(
                _ParkedTx(tx, "UPDATE provider_operations", park),
                op.operation_id,
                _result(op.operation_id, ProviderOperationState.SUCCEEDED),
                now=now,
            )

    settle_t, _s_out, settle_err = _a3_run(settle_holding)
    assert park.entered.wait(timeout=15)
    settle2_t, _s2_out, settle2_err = _a3_run(lambda: _a3_settle(db, world, op.operation_id))
    time.sleep(0.3)  # the second settlement parks on the operation row
    park.release.set()
    settle_t.join(timeout=15)
    settle2_t.join(timeout=15)
    assert settle_err == [], settle_err
    assert len(settle2_err) == 1, settle2_err  # no double settlement
    with db.transaction(readonly=True) as tx:
        assert (
            tx.fetchval("SELECT state FROM provider_operations WHERE id = %s", (op.operation_id,))
            == "SUCCEEDED"
        )

    # rearm vs settlement on one NOT_FOUND operation — both orders deadlock-free,
    # the operation row serialises them, no settle-then-rearm of the same op:
    # rearm-committed order — the blocked settlement applies SUCCEEDED to the
    # committed PENDING_SUBMIT (a legal provider completion, exactly-once: the
    # state machine validated against the committed state, one terminal row);
    # settle-committed order — the blocked rearm refuses on SUCCEEDED.
    scope2 = _a3_seed(db, world)
    enq2 = _a3_enqueue(db, world, scope2, key="race-t7b-r1")
    reservation2 = _a3_paid_scaffold(db, world, scope2)
    with db.transaction() as tx:
        op2 = _a3_begin_v3(db, world, enq2.job_id, reservation2, token="race-t7b:r1")
        provider_ops.record_result(
            tx,
            op2.operation_id,
            _result(op2.operation_id, ProviderOperationState.NOT_FOUND),
            now=now,
        )
    park2 = _Park()

    def rearm_holding():
        with db.transaction() as tx:
            return resubmit_allowed_v3(
                _ParkedTx(tx, "UPDATE provider_operations", park2), op2.operation_id, now=now
            )

    rearm_t, _rm_out, rearm_err = _a3_run(rearm_holding)
    assert park2.entered.wait(timeout=15)
    settle3_t, _s3_out, settle3_err = _a3_run(lambda: _a3_settle(db, world, op2.operation_id))
    time.sleep(0.3)  # the settlement parks on the operation row the rearm holds
    park2.release.set()
    rearm_t.join(timeout=15)
    settle3_t.join(timeout=15)
    assert rearm_err == [], rearm_err  # the rearm committed (PENDING_SUBMIT)
    assert settle3_err == [], settle3_err  # SUCCEEDED from PENDING_SUBMIT: legal, once
    with db.transaction(readonly=True) as tx:
        row2 = tx.fetchone(
            "SELECT state, attempt FROM provider_operations WHERE id = %s", (op2.operation_id,)
        )
        assert row2["state"] == "SUCCEEDED" and row2["attempt"] == 2  # one rearm, one settle
    with pytest.raises(InvalidTransition):
        _a3_rearm(db, world, op2.operation_id)  # terminal: no rearm of the settled row

    # (A settle-committed-then-concurrent-rearm order on ONE row cannot be
    # constructed: the state machine gives the two writers disjoint legal
    # pre-states — the rearm is legal only from NOT_FOUND, and every settlement
    # edge from NOT_FOUND is refused before any write — so "no settle-then-rearm"
    # holds by construction and is asserted sequentially above.)

    # the V1 begin shape (reservation SHARE before the advisories, W1) is
    # unchanged for V1 callers; no V3 path takes it (begin_v3 audited above)
    scope3 = _a3_seed(db, world)
    enq3 = _a3_enqueue(db, world, scope3, key="race-t7b-v1")
    reservation3 = _a3_paid_scaffold(db, world, scope3)
    with db.transaction() as tx:
        v1_op = provider_ops.begin(
            tx,
            provider="runpod",
            operation_kind="render.comfy",
            client_token=f"race-t7b:v1:{enq3.job_id}",
            request_hash="e" * 64,
            job_id=enq3.job_id,
            deadline_at=now,
            now=now,
            reservation_id=reservation3,
        )
        assert v1_op.state is ProviderOperationState.PENDING_SUBMIT


def _a3_settle(db: Database, world, operation_id: UUID) -> None:
    from microdrama.contracts.cost import ProviderOperationResult
    from microdrama.contracts.enums import Provenance, ProviderOperationState
    from microdrama.core import provider_ops

    with db.transaction() as tx:
        provider_ops.record_result(
            tx,
            operation_id,
            ProviderOperationResult(
                operation_id=operation_id,
                state=ProviderOperationState.SUCCEEDED,
                provenance=Provenance.LIVE_PROVIDER,
            ),
            now=world.fakes.clock.now(),
        )


# --- B1 (OB-2c): the three B1 tables are L27-guarded, never LEAF, never unregistered -------


def test_b1_tables_are_l27_guarded_not_leaf(db: Database) -> None:
    """B1 §8 (OB-2c): the tracer classifies ``v3_story_documents``,
    ``v3_episode_story_bindings`` and ``v3_generation_rounds`` as guarded by the
    owning season's L27 row — not LEAF, not unregistered — while
    ``v3_llm_prompts`` is deliberately unguarded (a standalone short transaction,
    B1 §8 row 4)."""
    import lock_tracer as lt

    for table in ("v3_story_documents", "v3_episode_story_bindings", "v3_generation_rounds"):
        assert table in lt.L27_GUARDED_TABLES
        assert lt.TABLE_RANKS.get(table) is None or lt.TABLE_RANKS[table] != lt.LEAF
    assert "v3_llm_prompts" not in lt.L27_GUARDED_TABLES
    assert "v3_llm_prompts" not in lt.TABLE_RANKS


def test_b1_generation_round_row_requires_the_scope_track_lock(db: Database) -> None:
    """The guard is functional: a waiting lock on a B1 table's row without the
    owning season's ``season_tracks`` row held is an LO-3 breach; with the guard
    held first, the same lock is clean."""
    import lock_tracer as lt

    season_id = uuid.uuid4()
    with db.transaction() as tx:
        insert_row(
            tx,
            "seasons",
            {
                "id": season_id,
                "state": "PROPOSED",
                "title_th": "b1",
                "title_en": "b1",
                "approved_scope_hash": canonical_hash(season_scope()),
                "workflow_version": "v3",
            },
        )
        tx.execute(
            "INSERT INTO season_tracks (id, season_id, planning_state, release_state) "
            "VALUES (%s, %s, 'IDEA', 'NOT_SCHEDULED')",
            (uuid.uuid4(), season_id),
        )
        tx.execute(
            "INSERT INTO v3_generation_rounds (planning_scope_id, generation_round) VALUES (%s, 1)",
            (season_id,),
        )

    with pytest.raises(lt.LockOrderViolation, match="LO-3"):
        with db.transaction() as tx:
            tx.fetchone(
                "SELECT generation_round FROM v3_generation_rounds "
                "WHERE planning_scope_id = %s FOR UPDATE",
                (season_id,),
            )

    with db.transaction() as tx:  # guard held first: the same lock is clean
        tx.fetchone(
            "SELECT revision FROM season_tracks WHERE season_id = %s FOR UPDATE", (season_id,)
        )
        row = tx.fetchone(
            "SELECT generation_round FROM v3_generation_rounds "
            "WHERE planning_scope_id = %s FOR UPDATE",
            (season_id,),
        )
        assert row is not None and row["generation_round"] == 1

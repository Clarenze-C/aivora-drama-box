"""A2 P5 (§4): the STORY LOCK decision attaches the budget.

`create_v3_episodes_in` runs INSIDE the LOCK decision's transaction (§7 row 3):
episodes + tracks + the SEASON aggregate + the parent attach + production steps
ride the decision's commit, the §4 validations refuse inside it (OQ-1's
committed-setup bound, N2-10's binding count), and a setup mutation racing the
attach re-reads the attachment under the mutex instead of trusting its
pre-mutex identity read (N2-1).
"""

from __future__ import annotations

import threading
import uuid
from datetime import timedelta
from typing import Any
from uuid import UUID

import pytest

from microdrama.contracts.cost import BudgetReservationRequest, ExposureCeilings
from microdrama.contracts.enums import (
    ApprovalAction,
    BudgetCategory,
    BudgetScopeKind,
    GateType,
    PriceUnit,
    QueueName,
)
from microdrama.contracts.errors import Conflict
from microdrama.contracts.hashing import canonical_hash
from microdrama.contracts.v3 import RevisionNoteTarget, RevisionTargetKind, V3DecisionCommand
from microdrama.core.v3_gates import GateBinding, GateHandlerRegistry, V3DecisionService
from microdrama.persistence.db import Database, Tx
from microdrama.testing.fakes import fake_price_quote
from microdrama.testing.seed import season_scope

pytestmark = pytest.mark.db

_UNIT_ID = UUID("99999999-8888-7777-6666-555555555555")
BINDING = canonical_hash(season_scope())


class StoryLockAttachHandler:
    """The §4 STORY LOCK budget step as a gate handler: on APPROVE it runs
    ``create_v3_episodes_in`` inside the decision transaction, passing the
    command's binding hash and the count recomputed from the binding (N2-10)."""

    gate = GateType.STORY_LOCK
    is_test_handler = True
    entered: threading.Event | None = None
    park: threading.Event | None = None
    hold_mutex_first = False  # the race variant parks holding the season mutex
    created: list[UUID] | None = None

    def __init__(self, tracks: Any, *, count: int, binding_count: int | None) -> None:
        self._tracks = tracks
        self._count = count
        self._binding_count = binding_count

    def binding(
        self, tx: Tx, *, season_id: UUID, episode_id: UUID | None, extension_id: UUID | None
    ) -> GateBinding:
        return GateBinding(
            gate=self.gate,
            season_id=season_id,
            episode_id=None,
            extension_id=None,
            activation_id=uuid.UUID(int=0),
            binding_sha256=BINDING,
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
        now: Any,
        correlation_id: UUID,
    ) -> None:
        if self.hold_mutex_first:
            # the race variant: hold the 7a mutex before the attach, so the
            # racing setup mutation reads its identity pre-attach and then
            # blocks here — exactly the §4 interleaving
            tx.fetchone(
                "SELECT 1 FROM season_budget_mutex WHERE season_id = %s FOR UPDATE",
                (command.season_id,),
            )
        if self.entered is not None:
            self.entered.set()
        if self.park is not None:
            self.park.wait(timeout=10)
        if command.action is ApprovalAction.APPROVE:
            self.created = self._tracks.create_v3_episodes_in(
                tx,
                season_id=command.season_id,
                count=self._count,
                binding_count=self._binding_count,
                binding_hash=command.binding_sha256,
            )


@pytest.fixture
def world(db: Database, offline_settings, tmp_path):
    from microdrama.pipeline.world import build_pipeline_world

    return build_pipeline_world(offline_settings, db)


def _season(world, *, setup_amount: int = 30_000_000) -> tuple[Any, UUID]:
    """A v3 season through the REAL pre-LOCK protocol (§4): create + approve."""
    principal = world.human_owner(f"p5-owner-{uuid.uuid4().hex[:6]}", "pw-p5-attach-01")
    result = world.v3_tracks.create_v3_season(
        principal, intake_ref="p5", idempotency_key=f"p5-season-{uuid.uuid4().hex[:8]}"
    )
    season_id = UUID(result["season_id"])
    from microdrama.budget.ledger import SETUP_STEP_KEYS

    step_caps = {key: 0 for key in sorted(SETUP_STEP_KEYS)}
    step_caps["step_01"] = setup_amount
    world.budget.approve_setup_budget(
        principal,
        season_id=season_id,
        amount_micro_usd=setup_amount,
        category_deltas={"RESEARCH_SCRIPT_PROMPTS_METADATA": setup_amount},
        step_caps=step_caps,
        reason="P5 setup approval",
        idempotency_key=f"p5-approve-{uuid.uuid4().hex[:8]}",
    )
    return principal, season_id


def _open_lock_gate(world, season_id: UUID) -> UUID:
    with world.db.transaction() as tx:
        return world.v3_tracks.open_gate(
            tx, gate=GateType.STORY_LOCK, season_id=season_id, binding_sha256=BINDING
        )


def _command(world, principal, season_id: UUID, activation_id: UUID, *, key: str):
    return V3DecisionCommand.model_validate(
        {
            "gate": "STORY_LOCK",
            "action": "APPROVE",
            "season_id": str(season_id),
            "activation_id": str(activation_id),
            "expected_revision": 0,
            "expected_content_revision": 0,
            "binding_sha256": BINDING,
            "idempotency_key": key,
            # B1 §5 D2: a STORY LOCK Approve carries its proposal target (a
            # stable synthetic slot id — the attach tests have no rounds).
            "target": {"kind": "proposal", "id": str(uuid.uuid4())},
        }
    )


def _decide(world, principal, season_id: UUID, activation_id: UUID, handler, *, key: str):
    registry = GateHandlerRegistry(for_testing=True)
    registry.register(handler)
    service = V3DecisionService(
        world.db,
        clock=world.fakes.clock,
        ids=world.fakes.ids,
        idempotency=world.idempotency,
        registry=registry,
    )
    return service.decide(
        principal, season_id, _command(world, principal, season_id, activation_id, key=key)
    )


def test_story_lock_decision_attaches_the_budget(world, db: Database) -> None:
    """§4 steps 1-8 + the attach in ONE transaction: episodes carry the binding
    hash, the SEASON aggregate takes the setup counters (AR-1), parents and
    production steps land, and the decision's revision advances exactly once."""
    from microdrama.budget.ledger import setup_account_id

    principal, season_id = _season(world)
    activation_id = _open_lock_gate(world, season_id)
    handler = StoryLockAttachHandler(world.v3_tracks, count=2, binding_count=2)
    _decide(world, principal, season_id, activation_id, handler, key="p5-attach-0001")
    assert handler.created and len(handler.created) == 2
    with db.transaction(readonly=True) as tx:
        episodes = tx.fetchall(
            "SELECT id, approved_scope_hash FROM episodes WHERE season_id = %s "
            "ORDER BY episode_number",
            (season_id,),
        )
        assert len(episodes) == 2
        assert all(row["approved_scope_hash"] == BINDING for row in episodes)
        assert (
            tx.fetchval(
                "SELECT count(*) FROM episode_tracks et JOIN episodes e "
                "ON e.id = et.episode_id WHERE e.season_id = %s",
                (season_id,),
            )
            == 2
        )
        season_account = tx.fetchval(
            "SELECT id FROM budget_accounts WHERE season_id = %s AND scope_kind = 'SEASON'",
            (season_id,),
        )
        assert season_account is not None
        season_row = tx.fetchone("SELECT * FROM budget_accounts WHERE id = %s", (season_account,))
        assert season_row["cap_micro_usd"] == 20_000_000  # 2 × US$10 base
        setup = setup_account_id(tx, season_id)
        setup_row = tx.fetchone("SELECT * FROM budget_accounts WHERE id = %s", (setup,))
        assert str(setup_row["parent_account_id"]) == str(season_account)
        steps = {
            row["step_key"]: row
            for row in tx.fetchall("SELECT * FROM budget_steps WHERE season_id = %s", (season_id,))
        }
        assert set(steps) >= {
            "step_01",
            "step_05",
            "step_06",
            "step_07",
            "step_08",
            "step_09",
            "episode_production",
        }
        assert steps["episode_production"]["cap_micro_usd"] == 20_000_000
        assert (
            tx.fetchval("SELECT revision FROM season_tracks WHERE season_id = %s", (season_id,))
            == 1
        )


def test_story_lock_refuses_when_setup_exceeds_the_envelope_oq1(world, db: Database) -> None:
    """OQ-1: US$30 committed setup against a 2-episode (US$20) envelope refuses
    inside the decision, naming both numbers — and NOTHING is written."""
    principal, season_id = _season(world)
    world.budget.reserve(
        BudgetReservationRequest(
            request_id=uuid.uuid4(),
            semantic_key="p5-setup-spend",
            scope_kind=BudgetScopeKind.SEASON_SETUP,
            episode_id=None,
            season_id=season_id,
            category=BudgetCategory.RESEARCH_SCRIPT_PROMPTS_METADATA,
            queue=QueueName.PRODUCTION,
            provider="runpod",
            operation_kind="storage.write",
            price=fake_price_quote(PriceUnit.GPU_SECOND),
            ceilings=ExposureCeilings(timeout_ms=60_000, max_units=1),
            worst_case_micro_usd=30_000_000,
            expires_at=fake_price_quote(PriceUnit.GPU_SECOND).as_of + timedelta(days=90),
            step_key="step_01",
        )
    )
    activation_id = _open_lock_gate(world, season_id)
    handler = StoryLockAttachHandler(world.v3_tracks, count=2, binding_count=2)
    with pytest.raises(Conflict, match="setup commitment exceeds"):
        _decide(world, principal, season_id, activation_id, handler, key="p5-oq1-0001")
    with db.transaction(readonly=True) as tx:
        assert tx.fetchval("SELECT count(*) FROM episodes WHERE season_id = %s", (season_id,)) == 0
        assert (
            tx.fetchval(
                "SELECT count(*) FROM budget_accounts WHERE season_id = %s "
                "AND scope_kind = 'SEASON'",
                (season_id,),
            )
            == 0
        )
        assert (
            tx.fetchval("SELECT revision FROM season_tracks WHERE season_id = %s", (season_id,))
            == 0
        )
        assert (
            tx.fetchval(
                "SELECT count(*) FROM gate_activation_events WHERE activation_id = %s",
                (activation_id,),
            )
            == 0
        )  # the whole decision rolled back; the activation is still decidable


def test_story_lock_binding_count_mismatch_refuses_n2r4(world, db: Database) -> None:
    """N2-10: the operator approved a specific count — a handler passing a
    different one refuses and rolls the whole decision back."""
    principal, season_id = _season(world)
    activation_id = _open_lock_gate(world, season_id)
    handler = StoryLockAttachHandler(world.v3_tracks, count=3, binding_count=2)
    with pytest.raises(Conflict, match="different episode count"):
        _decide(world, principal, season_id, activation_id, handler, key="p5-n2r4-001")
    with db.transaction(readonly=True) as tx:
        assert tx.fetchval("SELECT count(*) FROM episodes WHERE season_id = %s", (season_id,)) == 0


def test_setup_mutation_races_the_attach_stale_parent(world, db: Database, db_dsn: str) -> None:
    """§4's stale-parent race (N2-1/N2-15): the setup reserve reads its identity
    BEFORE the attach, then blocks on the season mutex the LOCK decision holds;
    once the decision commits the attach, the mutation RE-READS the attachment
    under the mutex, locks the now-existing parent and admits against the
    attached season — never a detached parent, never a skipped mirror."""

    principal, season_id = _season(world)
    activation_id = _open_lock_gate(world, season_id)
    entered = threading.Event()
    park = threading.Event()
    StoryLockAttachHandler.entered = entered
    StoryLockAttachHandler.park = park
    StoryLockAttachHandler.hold_mutex_first = True
    reserve_out: list = []
    reserve_err: list = []

    def attach() -> None:
        handler = StoryLockAttachHandler(world.v3_tracks, count=2, binding_count=2)
        try:
            _decide(world, principal, season_id, activation_id, handler, key="p5-race-0001")
        except Exception as exc:  # noqa: BLE001 - recorded and asserted below
            reserve_err.append(exc)

    try:
        attacher = threading.Thread(target=attach)
        attacher.start()
        assert entered.wait(timeout=15)  # the decision holds 2a + the 7a mutex

        def setup_mutation() -> None:
            try:
                reserve_out.append(
                    world.budget.reserve(
                        BudgetReservationRequest(
                            request_id=uuid.uuid4(),
                            semantic_key="p5-race-setup-hold",
                            scope_kind=BudgetScopeKind.SEASON_SETUP,
                            episode_id=None,
                            season_id=season_id,
                            category=BudgetCategory.RESEARCH_SCRIPT_PROMPTS_METADATA,
                            queue=QueueName.PRODUCTION,
                            provider="runpod",
                            operation_kind="storage.write",
                            price=fake_price_quote(PriceUnit.GPU_SECOND),
                            ceilings=ExposureCeilings(timeout_ms=60_000, max_units=1),
                            worst_case_micro_usd=1_000_000,
                            expires_at=fake_price_quote(PriceUnit.GPU_SECOND).as_of
                            + timedelta(days=90),
                            step_key="step_01",
                        )
                    )
                )
            except Exception as exc:  # noqa: BLE001 - recorded and asserted below
                reserve_err.append(exc)

        mutator = threading.Thread(target=setup_mutation)
        mutator.start()
        # confirm the mutation is BLOCKED on the mutex the decision holds (the
        # barrier is asymmetric: the decision parks holding it, the mutation is
        # observed waiting — never a rendezvous inside the lock holder)
        blocked = False
        for _ in range(40):
            with db.transaction(readonly=True) as tx:
                waiting = tx.fetchval(
                    "SELECT count(*) FROM pg_stat_activity "
                    "WHERE datname = current_database() AND wait_event_type = 'Lock'"
                )
            if waiting:
                blocked = True
                break
            import time

            time.sleep(0.25)
        assert blocked, "the setup mutation never blocked on the season mutex"
        park.set()  # release the decision: the attach commits, the mutation proceeds
        attacher.join(timeout=20)
        mutator.join(timeout=20)
        assert reserve_err == [], reserve_err
        assert reserve_out and reserve_out[0].reserved_micro_usd == 1_000_000
        with db.transaction(readonly=True) as tx:
            season_account = tx.fetchval(
                "SELECT id FROM budget_accounts WHERE season_id = %s AND scope_kind = 'SEASON'",
                (season_id,),
            )
            season_row = tx.fetchone(
                "SELECT * FROM budget_accounts WHERE id = %s", (season_account,)
            )
            # the post-attach mutation mirrored into the parent it re-read under
            # the mutex (never skipped: 30M approved headroom, 1M committed here)
            assert season_row["reserved_outstanding_micro_usd"] == 1_000_000
            assert (
                tx.fetchval("SELECT count(*) FROM episodes WHERE season_id = %s", (season_id,)) == 2
            )
    finally:
        StoryLockAttachHandler.entered = None
        StoryLockAttachHandler.park = None
        StoryLockAttachHandler.hold_mutex_first = False


# --- A2 fix round 1: the production helper requires the approved binding inputs (A2R-10) ------------


def test_story_lock_helper_requires_binding_inputs_and_cap_agreement(world, db: Database) -> None:
    """A2R-10: ``create_v3_episodes_in`` requires the approved decision's
    binding inputs (``binding_count`` is mandatory — the N2-10 count comparison
    can never be skipped) and refuses a ``CostPolicy`` whose episode cap
    disagrees with the plan's per-episode base cap (the aggregate is planned on
    one number while the episode accounts open on the other)."""
    principal = world.human_owner(f"a2r10-owner-{uuid.uuid4().hex[:6]}", "pw-a2r10-attach-01")
    result = world.v3_tracks.create_v3_season(
        principal, intake_ref="a2r10", idempotency_key=f"a2r10-{uuid.uuid4().hex[:8]}"
    )
    season_id = UUID(result["season_id"])
    from microdrama.budget.ledger import SETUP_STEP_KEYS
    from microdrama.contracts.errors import Conflict
    from microdrama.contracts.primitives import DEFAULT_BUDGET_ALLOCATION_MICRO_USD
    from microdrama.contracts.season import CostPolicy

    def policy_with_cap(cap: int) -> CostPolicy:
        """A consistent policy for ``cap``: nearly all on GPU, the shutdown
        reserve inside recovery, the allocation summing exactly to the cap."""
        allocation = {key: 0 for key in DEFAULT_BUDGET_ALLOCATION_MICRO_USD}
        allocation[BudgetCategory.GPU_GENERATION] = cap - 250_000
        allocation[BudgetCategory.RECOVERY_HEADROOM] = 250_000
        return CostPolicy(episode_cap_micro_usd=cap, allocation_micro_usd=allocation)

    step_caps = {key: 0 for key in sorted(SETUP_STEP_KEYS)}
    step_caps["step_01"] = 1_000_000
    world.budget.approve_setup_budget(
        principal,
        season_id=season_id,
        amount_micro_usd=1_000_000,
        category_deltas={"RESEARCH_SCRIPT_PROMPTS_METADATA": 1_000_000},
        step_caps=step_caps,
        reason="A2R-10 setup approval",
        idempotency_key=f"a2r10-approve-{uuid.uuid4().hex[:8]}",
    )
    # the binding inputs are REQUIRED: omitting binding_count/binding_hash is a
    # caller bug, never a skipped validation
    with pytest.raises(TypeError):
        with db.transaction() as tx:
            world.v3_tracks.create_v3_episodes_in(tx, season_id=season_id, count=2)
    with pytest.raises(TypeError):
        with db.transaction() as tx:
            world.v3_tracks.create_v3_episodes_in(tx, season_id=season_id, count=2, binding_count=2)
    # a CostPolicy that disagrees with the plan's base cap refuses: the season
    # aggregate is planned on 10M/episode while the episodes would open at 8M
    mismatched = policy_with_cap(8_000_000)
    with pytest.raises(Conflict, match="disagree"):
        with db.transaction() as tx:
            world.v3_tracks.create_v3_episodes_in(
                tx,
                season_id=season_id,
                count=2,
                binding_count=2,
                binding_hash="ee" * 32,
                cost_policy=mismatched,
            )
    # the AGREEING policy builds the consistent plan (base cap = policy cap)
    with db.transaction() as tx:
        episodes = world.v3_tracks.create_v3_episodes_in(
            tx,
            season_id=season_id,
            count=2,
            binding_count=2,
            binding_hash="ee" * 32,
            cost_policy=policy_with_cap(8_000_000),
            per_episode_base_cap_micro_usd=8_000_000,
            production_step_cap_micro_usd=1_500_000,  # 5 x 1.5M x 2 fits the 16M envelope
        )
    assert len(episodes) == 2
    with db.transaction(readonly=True) as tx:
        season_cap = tx.fetchval(
            "SELECT cap_micro_usd FROM budget_accounts WHERE scope_kind='SEASON' "
            "AND season_id = %s",
            (season_id,),
        )
        episode_cap = tx.fetchval(
            "SELECT cap_micro_usd FROM budget_accounts WHERE scope_kind='EPISODE' "
            "AND season_id = %s LIMIT 1",
            (season_id,),
        )
    assert season_cap == 2 * 8_000_000 and episode_cap == 8_000_000

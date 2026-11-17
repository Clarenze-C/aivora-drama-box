"""Atomic US$10 budget accounting (T005).

Every public method is one database transaction. The first statement that touches an account
takes ``SELECT ... FOR UPDATE`` on its ``budget_accounts`` row, so all money movement for one
account is serialized and reads inside the transaction see the committed counters. Amounts are
``int`` micro-USD; no floats and no Decimal arithmetic are used for money.
"""

from __future__ import annotations

import threading
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime
from typing import Any
from uuid import NAMESPACE_URL, UUID, uuid5

import psycopg

from microdrama.budget import policy
from microdrama.budget.ledger import (
    MAX_CLOSED_REASON_LENGTH,
    PRODUCTION_STEP_KEYS,
    AccountRow,
    CategoryRow,
    Ledger,
    ReservationRow,
    ReservationState,
    StepRow,
    episode_account_id,
    lock_account,
    lock_account_in_season,
    lock_budget_hierarchy,
    lock_categories,
    lock_envelope,
    lock_reservation,
    lock_step,
    research_account_id,
    reservation_account_id,
    reservation_from_row,
    reservations_matching,
    setup_account_id,
    step_from_row,
)
from microdrama.budget.reports import cost_view_for_episode, summary_for_episode
from microdrama.config import Settings
from microdrama.contracts.cost import (
    BillingInvoiceVerification,
    BudgetReservationRequest,
    RunpodBillingAllocation,
    RunpodBillingBucketObservation,
    UsageReceipt,
    reservation_request_hash,
    validate_billing_invoice_verification,
)
from microdrama.contracts.enums import (
    BudgetCategory,
    BudgetScopeKind,
    CostBasis,
    PriceUnit,
    Provenance,
    ReceiptKind,
)
from microdrama.contracts.errors import (
    BudgetExhausted,
    Conflict,
    DuplicateSemanticKey,
    IdempotencyConflict,
    MicrodramaError,
    NotFound,
    ProtectedReserveViolation,
    SchemaInvalid,
    ServiceUnavailable,
    StaleRevision,
    Unauthorized,
    UnsupportedScope,
)
from microdrama.contracts.hashing import canonical_hash
from microdrama.contracts.infra import Clock, IdGenerator
from microdrama.contracts.release import CostSummary
from microdrama.contracts.routes import CostView
from microdrama.contracts.season import CostPolicy
from microdrama.persistence.db import Database, Tx, insert_row, jsonb, translate_db_error

_RECOVERY = BudgetCategory.RECOVERY_HEADROOM
_RESEARCH = BudgetCategory.RESEARCH_SCRIPT_PROMPTS_METADATA
_METERED = BudgetCategory.METERED_MANAGEMENT

# Research spend that is settled and not yet attributed. Only amounts that entered ``settled``
# are attributable: unreserved non-credit charges, and reservation settlements (the final amount).
# Reservation-linked ACCRUAL/ADJUSTMENT charges on an open reservation sit in ``accrued`` and are
# counted again inside the final settlement, so they are excluded to avoid double attribution.
# Late adjustments on a closed reservation are settled but not attributed: they stay on the
# research account, which is the safe direction for attribution.
_RESEARCH_SOURCE_SQL = """
SELECT c.id, c.receipt_id, c.amount_micro_usd, c.cost_basis
  FROM charges c
 WHERE c.account_id = %s
   AND c.kind <> 'CREDIT'
   AND c.amount_micro_usd > 0
   AND (c.reservation_id IS NULL OR c.kind = 'SETTLEMENT')
   AND NOT EXISTS (SELECT 1 FROM cost_allocations a WHERE a.source_charge_id = c.id)
 ORDER BY c.observed_at, c.receipt_id
"""

_OVERLAP_SQL = """
SELECT id FROM pod_usage_intervals
 WHERE provider = %s AND pod_id = %s
   AND tstzrange(interval_start, interval_end, '[)') && tstzrange(%s, %s, '[)')
"""


@dataclass(frozen=True)
class Reservation:
    """A reservation as the service reports it. ``replayed`` marks an idempotent return."""

    id: UUID
    account_id: UUID
    category: BudgetCategory
    semantic_key: str
    state: ReservationState
    reserved_micro_usd: int
    accrued_micro_usd: int
    settled_micro_usd: int
    replayed: bool = False
    closed_reason: str | None = None
    step_key: str | None = None  # the immutable v3 budget step (None for v1)


@dataclass(frozen=True)
class ChargeResult:
    charge_id: UUID
    receipt_id: UUID
    account_id: UUID
    replayed: bool
    overrun_recorded_micro_usd: int = 0


@dataclass(frozen=True)
class ResearchAllocation:
    source_charge_id: UUID
    target_account_id: UUID
    episode_id: UUID
    amount_micro_usd: int


def split_first_takes_remainder(amount: int, parts: int) -> list[int]:
    """Integer split: equal shares, with the remainder added to the first share (deterministic)."""
    if parts < 1 or amount < 0:
        raise ValueError("split needs at least one part and a non-negative amount")
    base, remainder = divmod(amount, parts)
    return [base + remainder, *([base] * (parts - 1))]


def _micro(value: object, name: str) -> int:
    if type(value) is not int or value < 0:
        raise SchemaInvalid(f"{name} must be a non-negative integer micro-USD", field=name)
    return value


def _closed_reason(reason: str) -> str:
    """Validate a release reason for reservations.closed_reason (one line, 1..500 characters)."""
    cleaned = reason.strip() if isinstance(reason, str) else ""
    if not cleaned:
        raise SchemaInvalid("release requires a reason")
    if len(cleaned) > MAX_CLOSED_REASON_LENGTH or "\n" in cleaned or "\r" in cleaned:
        raise SchemaInvalid(
            "release reason must be one line of at most 500 characters",
            max_length=MAX_CLOSED_REASON_LENGTH,
        )
    return cleaned


def _as_reservation(row: ReservationRow, *, replayed: bool = False) -> Reservation:
    return Reservation(
        id=row.id,
        account_id=row.account_id,
        category=row.category,
        semantic_key=row.semantic_key,
        state=row.state,
        reserved_micro_usd=row.reserved,
        accrued_micro_usd=row.accrued,
        settled_micro_usd=row.settled,
        replayed=replayed,
        closed_reason=row.closed_reason,
        step_key=row.step_key,
    )


def _season_version(tx: Tx, season_id: UUID) -> str | None:
    from microdrama.core.workflow import season_workflow_version

    return season_workflow_version(tx, season_id=season_id)


def _reservation_step_hint(tx: Tx, reservation_id: UUID) -> str | None:
    """The reservation's immutable step_key, read without locking (identity)."""
    return tx.fetchval("SELECT step_key FROM reservations WHERE id = %s", (reservation_id,))


def resolve_reservation_account(tx: Tx, request: BudgetReservationRequest) -> UUID:
    """Explicit scope lookup (AC-10, A2 §3.1) — the V1 fallback kept for V1 only.

    An unkindled scope is a hard ``UNSUPPORTED_SCOPE`` refusal, never a silent
    ride on the research envelope; a v3 season has no research envelope and a v1
    season has no setup account.
    """
    if request.scope_kind is BudgetScopeKind.EPISODE:
        return episode_account_id(tx, request.episode_id)  # ledger.py lookup
    if request.scope_kind is BudgetScopeKind.SEASON_RESEARCH:
        if _season_version(tx, request.season_id) == "v3":
            raise UnsupportedScope(
                "v3 seasons have no research envelope", season_id=str(request.season_id)
            )
        return research_account_id(tx, request.season_id)  # ledger.py lookup
    if request.scope_kind is BudgetScopeKind.SEASON_SETUP:
        if _season_version(tx, request.season_id) != "v3":
            raise UnsupportedScope(
                "setup accounts exist only for v3 seasons", season_id=str(request.season_id)
            )
        return setup_account_id(tx, request.season_id)  # 0032 unique index
    raise UnsupportedScope(f"unsupported budget scope kind: {request.scope_kind}")


class BudgetService:
    """Money-safe budget accounting over the frozen ``budget_*``/``reservations``/``charges`` tables.

    Rules later lanes depend on:
    - Research attribution (allocate_research_cost): the season research account keeps its full
      settled spend, and each episode's settled spend gains its share as a ``cost_allocations``
      row. Summing research plus episode accounts double-counts by design; any portfolio total must
      read ``cost_allocations`` to avoid it.
    - Overrun block: once an observed overrun is recorded, paid dispatch stops for the episode.
      reserve() refuses new work and replays of earlier reservations (see reserve()).
    - Non-USD receipts are refused with UnknownPrice and are NOT recorded (there is no FX). Operators
      must treat such a refusal as unrecorded real spend (see record_usage()).
    - Research attribution order: the orchestrator (T029) attributes research right after opening
      the episode accounts and before any paid work (see allocate_research_cost()).
    - Shutdown/cleanup privilege: only production GPU, recovery or storage requests may use the
      shutdown reserve or bypass the blocked flag. Any other request that asks for it is refused
      with PolicyDenied (see reserve()).
    - Late billing after a close: only ADJUSTMENT receipts may arrive on a SETTLED or RELEASED
      reservation. A SETTLEMENT or ACCRUAL there is refused with Conflict and nothing is written.
    - Release with provider work in flight is refused with Conflict (see release()).
    """

    def __init__(
        self,
        db: Database,
        clock: Clock,
        ids: IdGenerator,
        settings: Settings,
        *,
        idempotency: Any | None = None,
    ) -> None:
        self._db = db
        self._clock = clock
        self._ids = ids
        self._settings = settings
        self._idempotency = idempotency  # A2 §5/§7 command idempotency
        self._id_lock = threading.Lock()

    # --- plumbing ----------------------------------------------------------------------

    def _new_id(self) -> UUID:
        # Serialized so a shared, non-thread-safe IdGenerator stays correct under concurrency.
        with self._id_lock:
            return self._ids.new_id()

    def _now(self) -> datetime:
        now = self._clock.now()
        if now.tzinfo is None or now.utcoffset() is None:
            raise SchemaInvalid("clock must return a timezone-aware instant")
        return now

    def _ledger(
        self,
        tx: Tx,
        account: AccountRow,
        categories: dict[BudgetCategory, CategoryRow],
        *,
        steps: dict[str, StepRow] | None = None,
        envelope: StepRow | None = None,
        parent: AccountRow | None = None,
    ) -> Ledger:
        return Ledger(
            tx,
            account,
            categories,
            now=self._now(),
            new_id=self._new_id,
            steps=steps,
            envelope=envelope,
            parent=parent,
        )

    # --- account opening ---------------------------------------------------------------

    def open_episode_account(
        self,
        tx: Tx,
        *,
        season_id: UUID,
        episode_id: UUID,
        policy: CostPolicy,
        parent_account_id: UUID | None = None,
    ) -> UUID:
        """Open the episode budget (idempotent). The cap is fixed here and cannot be raised later.

        A v3 episode account names its season's SEASON account as its parent at
        creation (§4 step 5); a v1 account passes no parent.
        """
        episode = tx.fetchone("SELECT season_id FROM episodes WHERE id = %s", (episode_id,))
        if episode is None:
            raise NotFound("episode not found", episode_id=str(episode_id))
        if episode["season_id"] != season_id:
            raise Conflict("episode belongs to a different season", episode_id=str(episode_id))
        account_id = self._new_id()
        created = tx.fetchone(
            "INSERT INTO budget_accounts (id, scope_kind, season_id, episode_id, cap_micro_usd, "
            "shutdown_reserve_micro_usd, parent_account_id) "
            "VALUES (%s, 'EPISODE', %s, %s, %s, %s, %s) "
            "ON CONFLICT (episode_id) WHERE scope_kind = 'EPISODE' DO NOTHING RETURNING id",
            (
                account_id,
                season_id,
                episode_id,
                policy.episode_cap_micro_usd,
                policy.shutdown_reserve_micro_usd,
                parent_account_id,
            ),
        )
        if created is None:
            existing = tx.fetchone(
                "SELECT id, cap_micro_usd, shutdown_reserve_micro_usd FROM budget_accounts "
                "WHERE scope_kind = 'EPISODE' AND episode_id = %s",
                (episode_id,),
            )
            if existing is None:
                raise Conflict("episode budget changed while opening", episode_id=str(episode_id))
            allocated = self._allocations(tx, existing["id"])
            if (
                existing["cap_micro_usd"] != policy.episode_cap_micro_usd
                or existing["shutdown_reserve_micro_usd"] != policy.shutdown_reserve_micro_usd
                or allocated != dict(policy.allocation_micro_usd)
            ):
                raise Conflict(
                    "episode budget already opened with a different policy (the cap is immutable)",
                    episode_id=str(episode_id),
                )
            return existing["id"]
        self._insert_categories(tx, account_id, dict(policy.allocation_micro_usd))
        return account_id

    def open_research_account(self, tx: Tx, *, season_id: UUID, envelope_micro_usd: int) -> UUID:
        """Open the pre-Gate-1 research envelope for a season (idempotent, no shutdown reserve)."""
        _micro(envelope_micro_usd, "envelope_micro_usd")
        if not 0 < envelope_micro_usd <= 10_000_000:
            raise SchemaInvalid("research envelope must be within (0, US$10]")
        season = tx.fetchone("SELECT id FROM seasons WHERE id = %s", (season_id,))
        if season is None:
            raise NotFound("season not found", season_id=str(season_id))
        account_id = self._new_id()
        created = tx.fetchone(
            "INSERT INTO budget_accounts (id, scope_kind, season_id, cap_micro_usd, "
            "shutdown_reserve_micro_usd) VALUES (%s, 'SEASON_RESEARCH', %s, %s, 0) "
            "ON CONFLICT (season_id) WHERE scope_kind = 'SEASON_RESEARCH' DO NOTHING RETURNING id",
            (account_id, season_id, envelope_micro_usd),
        )
        if created is None:
            existing = tx.fetchone(
                "SELECT id, cap_micro_usd FROM budget_accounts "
                "WHERE scope_kind = 'SEASON_RESEARCH' AND season_id = %s",
                (season_id,),
            )
            if existing is None or existing["cap_micro_usd"] != envelope_micro_usd:
                raise Conflict(
                    "research envelope already opened with a different amount",
                    season_id=str(season_id),
                )
            return existing["id"]
        allocations = {category: 0 for category in BudgetCategory}
        allocations[_RESEARCH] = envelope_micro_usd
        self._insert_categories(tx, account_id, allocations)
        return account_id

    def open_setup_account(self, tx: Tx, *, season_id: UUID) -> UUID:
        """Open the v3 SEASON_SETUP account (idempotent): base cap 0, shutdown 0.

        No paid setup work before approval (AC-13): effective cap 0 refuses every
        admission at the child check. All seven category rows exist at 0
        (``lock_categories`` requires the full set).
        """
        account_id = self._new_id()
        created = tx.fetchone(
            "INSERT INTO budget_accounts (id, scope_kind, season_id, cap_micro_usd, "
            "shutdown_reserve_micro_usd) VALUES (%s, 'SEASON_SETUP', %s, 0, 0) "
            "ON CONFLICT (season_id) WHERE scope_kind = 'SEASON_SETUP' DO NOTHING RETURNING id",
            (account_id, season_id),
        )
        if created is None:
            existing = tx.fetchone(
                "SELECT id, cap_micro_usd, shutdown_reserve_micro_usd FROM budget_accounts "
                "WHERE scope_kind = 'SEASON_SETUP' AND season_id = %s",
                (season_id,),
            )
            if existing is None or existing["cap_micro_usd"] != 0:
                raise Conflict(
                    "setup budget already opened with a different amount",
                    season_id=str(season_id),
                )
            if self._allocations(tx, existing["id"]) != {
                category: 0 for category in BudgetCategory
            }:
                raise Conflict(
                    "setup budget categories are not the zero baseline",
                    season_id=str(season_id),
                )
            return existing["id"]
        self._insert_categories(tx, account_id, {category: 0 for category in BudgetCategory})
        return account_id

    def open_season_account(
        self,
        tx: Tx,
        *,
        season_id: UUID,
        cap_micro_usd: int,
        reserved: int,
        accrued: int,
        settled: int,
    ) -> UUID:
        """Open the v3 SEASON account at STORY LOCK (idempotent), attaching the setup
        exposure: its counters START as the setup counters (AR-1 — setup consumes the
        envelope, never adds to it)."""
        _micro(cap_micro_usd, "cap_micro_usd")
        account_id = self._new_id()
        created = tx.fetchone(
            "INSERT INTO budget_accounts (id, scope_kind, season_id, cap_micro_usd, "
            "shutdown_reserve_micro_usd, reserved_outstanding_micro_usd, accrued_micro_usd, "
            "settled_micro_usd) VALUES (%s, 'SEASON', %s, %s, 0, %s, %s, %s) "
            "ON CONFLICT (season_id) WHERE scope_kind = 'SEASON' DO NOTHING RETURNING id",
            (account_id, season_id, cap_micro_usd, reserved, accrued, settled),
        )
        if created is None:
            existing = tx.fetchone(
                "SELECT id, cap_micro_usd, reserved_outstanding_micro_usd, accrued_micro_usd, "
                "settled_micro_usd FROM budget_accounts WHERE scope_kind = 'SEASON' "
                "AND season_id = %s",
                (season_id,),
            )
            if existing is None or (
                existing["cap_micro_usd"],
                existing["reserved_outstanding_micro_usd"],
                existing["accrued_micro_usd"],
                existing["settled_micro_usd"],
            ) != (cap_micro_usd, reserved, accrued, settled):
                raise Conflict(
                    "season budget already opened differently",
                    season_id=str(season_id),
                )
            return existing["id"]
        self._insert_categories(tx, account_id, {category: 0 for category in BudgetCategory})
        return account_id

    def _insert_categories(
        self, tx: Tx, account_id: UUID, allocations: dict[BudgetCategory, int]
    ) -> None:
        for category in BudgetCategory:
            tx.execute(
                "INSERT INTO budget_category_allocations (account_id, category, allocated_micro_usd, "
                "protected) VALUES (%s, %s, %s, %s)",
                (
                    account_id,
                    category.value,
                    allocations[category],
                    category is not _METERED,
                ),
            )

    @staticmethod
    def _allocations(tx: Tx, account_id: UUID) -> dict[BudgetCategory, int]:
        rows = tx.fetchall(
            "SELECT category, allocated_micro_usd FROM budget_category_allocations "
            "WHERE account_id = %s",
            (account_id,),
        )
        return {BudgetCategory(row["category"]): row["allocated_micro_usd"] for row in rows}

    # --- reservations ------------------------------------------------------------------

    def reserve(self, request: BudgetReservationRequest) -> Reservation:
        """Check and hold worst-case exposure before a paid dispatch, in one transaction.

        Refusals (nothing is held): PolicyDenied for queue/category ownership, UnknownPrice for a
        missing, non-USD, synthetic-outside-mock or zero exposure price, BudgetExhausted for the cap,
        a category without room (production may spill from recovery, others may not), a blocked
        account, or a recovery reservation that would break the shutdown reserve.

        Blocked accounts: once an observed overrun is recorded, every reserve() with
        ``is_shutdown_or_cleanup=False`` is refused with BudgetExhausted, including an idempotent
        replay of an earlier reservation. A caller that retries after an overrun must not dispatch.

        Cleanup: ``is_shutdown_or_cleanup=True`` bypasses only the blocked flag and the shutdown
        reserve, and only for production ``pod.stop``/``pod.terminate`` in GPU or recovery work and
        ``storage.cleanup`` in CPU/storage or recovery work (policy.shutdown_grant; PolicyDenied for
        anything else, including a flagged render). It still has to fit under the cap, so after an
        overrun it is usually refused too.
        The GPU shutdown path therefore must stop the pod whether or not reserve() succeeds, and
        record the interval through record_gpu_interval(), which is not blocked.

        Recovery: a direct (non-cleanup) reservation in RECOVERY_HEADROOM must leave the shutdown
        reserve free. Spill from recovery into production categories also keeps it free, unless the
        request is cleanup.
        """
        with self._db.transaction() as tx:
            # A1 §8 (N1R-8): the LEASE reservation transaction takes the scope's track
            # rows FOR UPDATE first and re-checks the gate-activation admission
            # predicate before its INSERT. A V1 scope (no tracks, workflow 'v1')
            # passes untouched; only pod-lease reservations reach this arm.
            if request.episode_id is not None and request.operation_kind == "pod.lease":
                from microdrama.core.v3_gates import v3_lease_admission_guard

                v3_lease_admission_guard(tx, episode_id=request.episode_id)
            return self.reserve_in_transaction(tx, request)

    def reserve_in_transaction(self, tx: Tx, request: BudgetReservationRequest) -> Reservation:
        """Canonical admission inside the caller-owned transaction; all guards remain.

        V3 admission order (A2 §3.3, AC-13/AC-12): unit price/ceiling → hierarchy
        (mutex → SEASON) → child → step → categories → blocked/replay/expiry/scope
        → step cap → child cap (effective) → recovery headroom + spill feasibility
        → season aggregate → one atomic tail. Every check completes before any
        write (N2-14). Authorized V3 cleanup (``cleanup_exempt``) is exempt from
        the exhausted step, category, child-cap and season-aggregate refusals and
        from spill feasibility — and performs no allocation transfer (N2R2-5); its
        overrun is recorded truthfully at admission (N2-6). V1 keeps today's
        behaviour byte-for-byte (fit-the-cap cleanup included, OQ-7).
        """
        policy.check_queue_may_reserve(request.queue, request.category)
        policy.check_price_admissible(request, self._settings)
        if request.scope_kind is BudgetScopeKind.SEASON_RESEARCH and request.episode_id is not None:
            raise SchemaInvalid("season research reservations must not name an episode")
        request_hash = reservation_request_hash(request)  # A2R-3: historical form for stepless v1
        # One rule for both the shutdown floor and the blocked-account bypass (PolicyDenied when the
        # flag is set outside production GPU/recovery/storage categories).
        cleanup = policy.shutdown_grant(
            request.queue,
            request.category,
            request.operation_kind,
            request.is_shutdown_or_cleanup,
        )
        if request.provider.casefold() == "runpod" and not cleanup:
            unresolved_recovery = tx.fetchval(
                "SELECT EXISTS (SELECT 1 FROM runpod_billing_allocations a "
                "LEFT JOIN runpod_billing_recovery_resolutions r USING (allocation_id) "
                "WHERE a.owner_kind='RECOVERY' AND a.delta_micro_usd>0 AND r.allocation_id IS NULL)"
            )
            if unresolved_recovery:
                raise BudgetExhausted(
                    "Runpod paid dispatch is blocked by unresolved provider billing recovery exposure",
                    provider="runpod",
                )
        account_id = resolve_reservation_account(tx, request)  # §3.1 (explicit lookup)
        parent = lock_budget_hierarchy(tx, account_id)  # §3.2 — mutex → SEASON (N2-1)
        acct = lock_account(tx, account_id)  # the child (ledger.py lock)
        v3 = acct.scope_kind == "SEASON_SETUP" or parent is not None
        cleanup_exempt = v3 and cleanup  # authorized V3 cleanup only; V1 is never exempt
        step: StepRow | None = None
        envelope: StepRow | None = None
        if v3:
            if request.step_key is None:
                raise SchemaInvalid(
                    "v3 reservations must name a budget step", account_id=str(acct.id)
                )
            step = lock_step(tx, acct.season_id, request.step_key)  # 0033 row
            if step is None:
                # no step row: an unbudgeted season (pre-approval) has a zero step
                # cap — admission refuses as exhausted, never as a silent pass
                raise BudgetExhausted(
                    "step budget exhausted",
                    account_id=str(acct.id),
                    step_key=request.step_key,
                    step_cap_micro_usd=0,
                    step_committed_micro_usd=0,
                    requested_micro_usd=request.worst_case_micro_usd,
                )
            if step.step_key in PRODUCTION_STEP_KEYS:
                envelope = lock_envelope(tx, acct.season_id)  # the §2.2 mirror
        cats = lock_categories(tx, account_id)
        ledger = self._ledger(
            tx,
            acct,
            cats,
            steps={step.step_key: step} if step is not None else None,
            envelope=envelope,
            parent=parent,
        )
        # An observed overrun stops all new paid work; shutdown/cleanup is exempt from this
        # flag but still bound by the cap check below.
        if acct.blocked and not cleanup:
            raise BudgetExhausted(
                "paid dispatch is blocked by an observed overrun",
                account_id=str(acct.id),
                blocked_reason=acct.blocked_reason,
            )
        if v3 and parent is not None and parent.blocked and not cleanup_exempt:
            raise BudgetExhausted(  # 3.3 truthfulness: a season overrun blocks every child
                "paid dispatch is blocked by a season overrun",
                account_id=str(parent.id),
                blocked_reason=parent.blocked_reason,
            )
        if request.season_id is not None and request.season_id != acct.season_id:
            raise Conflict("reservation season does not match its budget account")
        existing = reservations_matching(tx, request.request_id, request.semantic_key)
        if existing:
            if (
                len(existing) == 1
                and existing[0].account_id == acct.id
                and existing[0].request_hash == request_hash
            ):
                return _as_reservation(existing[0], replayed=True)
            raise IdempotencyConflict(
                "semantic key or request id was reused with different content",
                semantic_key=request.semantic_key,
            )
        if request.expires_at <= ledger.now:
            raise SchemaInvalid("reservation expiry must be in the future")

        worst = request.worst_case_micro_usd
        floor = 0 if cleanup else acct.shutdown_reserve
        # 2. step cap — no spill between steps (refuse, never borrow; N2-7):
        if v3 and step is not None and step.committed + worst > step.cap and not cleanup_exempt:
            raise BudgetExhausted(
                "step budget exhausted",
                account_id=str(acct.id),
                step_key=step.step_key,
                step_cap_micro_usd=step.cap,
                step_committed_micro_usd=step.committed,
                requested_micro_usd=worst,
            )
        # 3. child account cap (effective; equals the base cap without amendments):
        if acct.committed + worst + floor > acct.effective_cap and not cleanup_exempt:
            raise BudgetExhausted(
                "episode allowance exhausted",
                account_id=str(acct.id),
                cap_micro_usd=acct.effective_cap,
                committed_micro_usd=acct.committed,
                requested_micro_usd=worst,
                shutdown_reserve_micro_usd=floor,
            )
        category = cats[request.category]
        if (
            request.category is _RECOVERY
            and not cleanup
            and category.committed + worst + acct.shutdown_reserve > category.allocated
        ):
            raise BudgetExhausted(
                "recovery headroom must keep the shutdown reserve free",
                account_id=str(acct.id),
                allocated_micro_usd=category.allocated,
                committed_micro_usd=category.committed,
                requested_micro_usd=worst,
            )
        # Spill FEASIBILITY is computed without mutation (N2-14); the transfer is
        # written in the atomic tail below. cleanup_exempt skips it entirely
        # (N2R2-5): authorized cleanup never depends on available recovery
        # allocation, and no transfer is attempted, funded or not.
        shortfall = category.committed + worst - category.allocated
        spill_shortfall = 0
        if shortfall > 0 and not cleanup_exempt:
            if not policy.spill_allowed(request.queue, request.category):
                raise BudgetExhausted(
                    "category allocation exhausted",
                    account_id=str(acct.id),
                    category=request.category.value,
                    allocated_micro_usd=category.allocated,
                    committed_micro_usd=category.committed,
                    requested_micro_usd=worst,
                )
            ledger.spill_feasible(target=request.category, shortfall=shortfall, floor=floor)
            spill_shortfall = shortfall
        # 4. the SEASON aggregate (post-LOCK only; the locked parent row is mirrored):
        if (
            v3
            and parent is not None
            and parent.committed + worst > parent.effective_cap
            and not cleanup_exempt
        ):
            raise BudgetExhausted(
                "season envelope exhausted",
                account_id=str(parent.id),
                cap_micro_usd=parent.effective_cap,
                committed_micro_usd=parent.committed,
                requested_micro_usd=worst,
            )
        # Every admission check is complete before any write; one atomic tail (N2-14).
        if spill_shortfall > 0:
            ledger.apply_spill(
                target=request.category,
                shortfall=spill_shortfall,
                reason=f"auto-spill:{request.semantic_key}",
            )
        reservation_id = self._new_id()
        insert_row(
            tx,
            "reservations",
            {
                "id": reservation_id,
                "account_id": acct.id,
                "request_id": request.request_id,
                "semantic_key": request.semantic_key,
                "request_hash": request_hash,
                "category": request.category.value,
                "queue": request.queue.value,
                "job_id": request.job_id,
                "provider": request.provider,
                "operation_kind": request.operation_kind,
                "price": jsonb(request.price),
                "ceilings": jsonb(request.ceilings),
                "is_shutdown_or_cleanup": cleanup,
                "reserved_micro_usd": worst,
                "state": ReservationState.ACTIVE.value,
                "expires_at": request.expires_at,
                "season_id": acct.season_id,
                "episode_id": acct.episode_id,
                "step_key": request.step_key,
            },
        )
        ledger.move(request.category, reserved=worst, step_key=request.step_key)
        if cleanup_exempt:
            ledger.pre_record_overrun()  # N2-6/N2R2-5: child+parent overrun before flush
        ledger.flush()
        return Reservation(
            id=reservation_id,
            account_id=acct.id,
            category=request.category,
            semantic_key=request.semantic_key,
            state=ReservationState.ACTIVE,
            reserved_micro_usd=worst,
            accrued_micro_usd=0,
            settled_micro_usd=0,
            step_key=request.step_key,
        )

    def release(self, reservation_id: UUID, *, reason: str) -> Reservation:
        """Free an ACTIVE reservation that has no usage. Usage must be settled, never released.

        The stripped reason is persisted as ``closed_reason``. It must be non-empty, at most 500
        characters and a single line (SchemaInvalid otherwise). A RELEASED reservation is terminal:
        its state and reason never change again. Late ADJUSTMENT usage may still add to its settled
        amount.

        Refused with Conflict while any provider operation on the reservation is PENDING_SUBMIT,
        SUBMITTED, RUNNING or UNKNOWN, or while usage has accrued. Release again after those
        operations are terminal. The core lane must not create a provider operation for a reservation
        that is no longer ACTIVE; this check is only as strong as that guard.
        """
        with self._db.transaction() as tx:
            return self.release_in_transaction(tx, reservation_id, reason=reason)

    def release_in_transaction(self, tx: Tx, reservation_id: UUID, *, reason: str) -> Reservation:
        """Canonical release for atomic experiment closure; every existing guard applies.

        A2 prepends the budget hierarchy (mutex → SEASON) before the child for V3
        accounts (§8.2); today's child → categories → reservation order is
        otherwise preserved.
        """
        cleaned = _closed_reason(reason)
        account_id = reservation_account_id(tx, reservation_id)
        parent = lock_budget_hierarchy(tx, account_id)
        acct = lock_account(tx, account_id)
        step = envelope = None
        if _season_version(tx, acct.season_id) == "v3":
            # the reservation's step is immutable identity: a plain read is stable
            step = lock_step(tx, acct.season_id, _reservation_step_hint(tx, reservation_id))
            if step.step_key in PRODUCTION_STEP_KEYS:
                envelope = lock_envelope(tx, acct.season_id)
        cats = lock_categories(tx, account_id)
        res = lock_reservation(tx, reservation_id)
        if res.state is not ReservationState.ACTIVE:
            raise Conflict("only an ACTIVE reservation can be released", state=res.state.value)
        if res.provider.casefold() == "runpod":
            # T045 R8/G13: a Runpod hold bound to a lease may only be released on
            # durable proof that no create was ever sent. Anything else (a create was
            # requested, or a pod is bound) must close through billing finality (R7).
            lease = tx.fetchone(
                "SELECT create_requested_at, pod_id FROM pod_leases "
                "WHERE reservation_id = %s LIMIT 1",
                (reservation_id,),
            )
            if lease is not None and not (
                lease["create_requested_at"] is None and lease["pod_id"] is None
            ):
                raise Conflict(
                    "a runpod lease hold is released only through billing finality; "
                    "durable proof that no create was sent is missing",
                    reservation_id=str(reservation_id),
                )
        if res.accrued != 0:
            raise Conflict(
                "usage was accrued against this reservation; it must be settled, not released"
            )
        in_flight = tx.fetchall(
            "SELECT id, state FROM provider_operations WHERE reservation_id = %s "
            "AND state IN ('PENDING_SUBMIT', 'SUBMITTED', 'RUNNING', 'UNKNOWN') "
            "ORDER BY id LIMIT 5",
            (reservation_id,),
        )
        if in_flight:
            raise Conflict(
                "provider work is still in flight on this reservation; release only after "
                "every operation is terminal",
                reservation_id=str(reservation_id),
                operations=[str(row["id"]) for row in in_flight],
                states=[row["state"] for row in in_flight],
            )
        ledger = self._ledger(
            tx,
            acct,
            cats,
            steps={step.step_key: step} if step is not None else None,
            envelope=envelope,
            parent=parent,
        )
        ledger.release(res, reason=cleaned)
        ledger.flush()
        return _as_reservation(res)

    def expire_stale(self) -> int:
        """Expire ACTIVE reservations whose ``expires_at`` the injected clock has passed.

        Takes no instant from the caller: the time comes only from the clock given to the service,
        so the sweep and every other accounting step agree on "now". Expired exposure stays counted
        as spent until a settlement reconciles it.
        """
        when = self._now()
        expired_total = 0
        with self._db.transaction() as tx:
            rows = tx.fetchall(
                "SELECT DISTINCT account_id FROM reservations "
                "WHERE state = 'ACTIVE' AND expires_at <= %s ORDER BY account_id",
                (when,),
            )
            accounts = [row["account_id"] for row in rows]
            # C7 fix (LOCK-ORDER §5, N2R2-4): every required season mutex (7a) is
            # taken in season_id order BEFORE any season's 7b locks — a second
            # season's mutex can never land after a first season's budget chain.
            # V1 seasons have no mutex row; lock_budget_hierarchy is a no-op there.
            account_info = {
                account_id: info
                for account_id in accounts
                if (
                    info := tx.fetchone(
                        "SELECT a.season_id, s.workflow_version FROM budget_accounts a "
                        "JOIN seasons s ON s.id = a.season_id WHERE a.id = %s",
                        (account_id,),
                    )
                )
                is not None
            }
            seasons = sorted({info["season_id"] for info in account_info.values()})
            for season_id in seasons:
                if not any(
                    info["workflow_version"] == "v3"
                    for info in account_info.values()
                    if info["season_id"] == season_id
                ):
                    continue  # V1 seasons have no mutex row
                tx.fetchone(
                    "SELECT 1 FROM season_budget_mutex WHERE season_id = %s FOR UPDATE",
                    (season_id,),
                )  # a missing mutex row is corruption: lock_budget_hierarchy raises below
            # A2R-6 (LOCK-ORDER v1.3 rank 7b): a transaction spanning several
            # seasons takes COMPLETE per-season blocks in season_id order — and
            # inside one season the family order is accounts (SEASON first, then
            # children by id) → budget_steps (step_key) → envelope → categories →
            # reservations, never per-account interleaved chains.
            for season_id in seasons:
                season_accounts = sorted(
                    account_id
                    for account_id, info in account_info.items()
                    if info["season_id"] == season_id
                )
                # the hierarchy locks the season's mutex (re-entrant here) and the
                # SEASON account; every child account of the block follows, id order
                parents: dict[UUID, AccountRow | None] = {}
                locked_accounts: dict[UUID, AccountRow] = {}
                season_parent: AccountRow | None = None
                for account_id in season_accounts:
                    info = account_info[account_id]
                    v3 = info["workflow_version"] == "v3"
                    if v3:
                        hierarchy_parent = lock_budget_hierarchy(tx, account_id)
                        if season_parent is None:
                            season_parent = hierarchy_parent
                    else:
                        hierarchy_parent = None
                    # every ledger of the season shares ONE parent row object —
                    # the same database row, mirrored and flushed sequentially
                    parents[account_id] = season_parent if v3 else None
                    locked_accounts[account_id] = lock_account(tx, account_id)
                due_candidates = {
                    account_id: tx.fetchall(
                        "SELECT id, step_key FROM reservations WHERE account_id = %s "
                        "AND state = 'ACTIVE' AND expires_at <= %s ORDER BY id",
                        (account_id, when),
                    )
                    for account_id in season_accounts
                }
                season_accounts = [
                    account_id for account_id in season_accounts if due_candidates[account_id]
                ]
                if not season_accounts:
                    continue
                # the season's step block (one ORDER BY step_key query over every
                # needed key), then the envelope once
                steps: dict[str, StepRow] | None = None
                envelope: StepRow | None = None
                v3_season = account_info[season_accounts[0]]["workflow_version"] == "v3"
                if v3_season:
                    step_keys = sorted(
                        {
                            row["step_key"]
                            for account_id in season_accounts
                            for row in due_candidates[account_id]
                            if row["step_key"] is not None
                        }
                    )
                    if step_keys:
                        steps = {
                            row["step_key"]: step_from_row(row)
                            for row in tx.fetchall(
                                "SELECT * FROM budget_steps WHERE season_id = %s "
                                "AND step_key = ANY(%s) ORDER BY step_key FOR UPDATE",
                                (season_id, step_keys),
                            )
                        }
                    if any(key in PRODUCTION_STEP_KEYS for key in step_keys):
                        envelope = lock_envelope(tx, season_id)
                # categories per account, account id order
                cats = {
                    account_id: lock_categories(tx, account_id) for account_id in season_accounts
                }
                # the due reservation rows per account, id order (7b last)
                due = {
                    account_id: tx.fetchall(
                        "SELECT * FROM reservations WHERE account_id = %s "
                        "AND state = 'ACTIVE' AND expires_at <= %s ORDER BY id FOR UPDATE",
                        (account_id, when),
                    )
                    for account_id in season_accounts
                }
                for account_id in season_accounts:
                    ledger = Ledger(
                        tx,
                        locked_accounts[account_id],
                        cats[account_id],
                        now=when,
                        new_id=self._new_id,
                        steps=steps,
                        envelope=envelope,
                        parent=parents[account_id],
                    )
                    for res_row in due[account_id]:
                        res = reservation_from_row(res_row)
                        ledger.expire(res)
                        expired_total += 1
                    ledger.flush()  # shared mirror rows (parent/steps/envelope) keep
                    # their in-memory revisions current across the block's
                    # sequential flushes, so a later account's flush passes its
                    # own revision guard on the same rows
        return expired_total

    # --- usage -------------------------------------------------------------------------

    def _lock_budget_blocks_for_episodes(self, tx: Tx, episode_ids) -> None:
        """A2R-6 (LOCK-ORDER v1.3 rank 7b): pre-lock the COMPLETE per-season 7b
        blocks — SEASON + the batch's accounts (id order) → the production step
        block + envelope → the accounts' categories — in season_id order, BEFORE
        the per-allocation reconciliation chains run. The reconcile calls that
        follow are then re-entrant no-ops on these rows (their own chains stay
        single-account conformant), so a composed ingestion/verification
        transaction takes family blocks per season, never interleaved
        per-account chains. V1 seasons have no mutex/steps: the accounts and
        categories still form the family block."""
        from microdrama.core.workflow import season_workflow_version

        episodes = sorted({str(episode_id) for episode_id in episode_ids})
        if not episodes:
            return
        rows = tx.fetchall(
            "SELECT e.id AS episode_id, a.id AS account_id, a.season_id "
            "FROM episodes e LEFT JOIN budget_accounts a "
            "ON a.episode_id = e.id AND a.scope_kind = 'EPISODE' "
            "WHERE e.id = ANY(%s)",
            (episodes,),
        )
        by_season: dict[str, list[str]] = {}
        for row in rows:
            if row["account_id"] is not None:
                by_season.setdefault(str(row["season_id"]), []).append(str(row["account_id"]))
        for season_id in sorted(by_season):
            accounts = sorted(set(by_season[season_id]))
            v3 = season_workflow_version(tx, season_id=UUID(season_id)) == "v3"
            if v3:
                for account_id in accounts:  # locks the mutex (re-entrant) + SEASON
                    lock_budget_hierarchy(tx, UUID(account_id))
            locked = {account_id: lock_account(tx, UUID(account_id)) for account_id in accounts}
            if v3:
                tx.fetchall(
                    "SELECT * FROM budget_steps WHERE season_id = %s AND step_key IN "
                    "('step_05','step_06','step_07','step_08','step_09') "
                    "ORDER BY step_key FOR UPDATE",
                    (UUID(season_id),),
                )
                lock_envelope(tx, UUID(season_id))
            for account_id in accounts:
                lock_categories(tx, UUID(account_id))
            _ = locked  # the rows are re-read by the reconcile chains that follow

    def reconcile_provider_allocation(
        self,
        bucket: RunpodBillingBucketObservation,
        allocation: RunpodBillingAllocation,
        *,
        step_key: str | None = None,
    ) -> ChargeResult | None:
        with self._db.transaction() as tx:
            return self.reconcile_provider_allocation_in_transaction(
                tx, bucket, allocation, step_key=step_key
            )

    def reconcile_provider_allocation_in_transaction(
        self,
        tx: Tx,
        bucket: RunpodBillingBucketObservation,
        allocation: RunpodBillingAllocation,
        *,
        step_key: str | None = None,
    ) -> ChargeResult | None:
        """Idempotently accrue a positive provider-reported allocation delta.

        Negative revisions are retained as evidence only: they never decrement committed
        spend or restore allowance. Recovery allocations remain unassigned and block new
        Runpod reservations until an audited explicit reassignment is recorded.

        A2R-2: a GPU delta covered by a lease-window reservation posts under that
        reservation's immutable step; an unreserved V3 delta requires the caller's
        explicit ``step_key`` and refuses loudly without one (0033 refuses a
        stepless V3 charge at insert time — the refusal must come first).
        """
        if allocation.bucket_observation_id != bucket.observation_id:
            raise SchemaInvalid("billing allocation does not match bucket observation")
        if (
            allocation.bucket_identity_sha256 != bucket.bucket_identity_sha256
            or allocation.bucket_revision != bucket.revision
        ):
            raise SchemaInvalid("billing allocation does not match bucket identity and revision")
        if bucket.finality_state.value not in ("ALLOCATED_PROVIDER_REPORTED", "INVOICE_VERIFIED"):
            raise Conflict("pending or disputed provider bucket cannot accrue budget usage")
        tx.fetchval(
            "SELECT pg_advisory_xact_lock(hashtextextended(%s,451047))",
            (str(allocation.allocation_id),),
        )
        existing = tx.fetchone(
            "SELECT * FROM runpod_billing_budget_postings WHERE allocation_id=%s FOR UPDATE",
            (allocation.allocation_id,),
        )
        if existing is not None:
            if existing["delta_micro_usd"] != allocation.delta_micro_usd:
                raise IdempotencyConflict("billing allocation posting replay differs")
            charge_id = existing["charge_id"]
            return (
                ChargeResult(
                    charge_id=charge_id,
                    receipt_id=uuid5(NAMESPACE_URL, f"runpod-billing:{allocation.allocation_id}"),
                    account_id=existing["account_id"],
                    replayed=True,
                )
                if charge_id
                else None
            )
        if allocation.delta_micro_usd == 0:
            # T045 R2: a zero-delta allocation row is durable evidence only. It posts
            # nothing, and in particular a zero-delta RECOVERY row must never create
            # RECOVERY_PENDING exposure or block later Runpod reservations.
            return None
        if allocation.owner_kind == "RECOVERY":
            tx.execute(
                "INSERT INTO runpod_billing_budget_postings "
                "(allocation_id,delta_micro_usd,posting_state) VALUES (%s,%s,'RECOVERY_PENDING')",
                (allocation.allocation_id, allocation.delta_micro_usd),
            )
            return None

        episode_id = UUID(str(allocation.owner_id))
        category = (
            BudgetCategory.GPU_GENERATION
            if allocation.component.value == "GPU"
            else BudgetCategory.CPU_STORAGE_TRANSFER
        )
        positive = allocation.delta_micro_usd > 0
        if positive:
            account_id = episode_account_id(tx, episode_id)
            # hierarchy before the child (C3 fix): mutex → SEASON → child
            parent = lock_budget_hierarchy(tx, account_id)
            account = lock_account(tx, account_id)
            v3 = parent is not None or account.scope_kind == "SEASON_SETUP"
            steps: dict[str, StepRow] | None = None
            envelope: StepRow | None = None
            if v3:
                # the production step block + envelope (a family block, before the
                # categories): whichever lease-window reservation is selected below,
                # its step row is already locked (§8.2's reconcile row: child →
                # categories → _lease_window_reservation → charge).
                steps = {
                    row["step_key"]: step_from_row(row)
                    for row in tx.fetchall(
                        "SELECT * FROM budget_steps WHERE season_id = %s AND step_key IN "
                        "('step_05','step_06','step_07','step_08','step_09') "
                        "ORDER BY step_key FOR UPDATE",
                        (account.season_id,),
                    )
                }
                envelope = lock_envelope(tx, account.season_id)
            categories = lock_categories(tx, account_id)
            reservation = None
            if category is BudgetCategory.GPU_GENERATION:
                # T045 R2 (G2): GPU posts against the reservation of the lease whose
                # compute window overlaps this bucket (earliest overlap for that episode
                # on that Pod); uncovered existence uses the chain root's lease. Never
                # "newest reservation per account".
                # Rank 7b's within-chain order (account → steps → categories →
                # reservations) puts the category rows BEFORE this reservation lock.
                reservation = self._lease_window_reservation(tx, bucket, episode_id)
            reservation_step = self._resolve_posting_step(
                reservation=reservation,
                v3=v3,
                steps=steps,
                explicit_step=step_key,
                context="provider allocation",
            )
            receipt = UsageReceipt(
                receipt_id=uuid5(NAMESPACE_URL, f"runpod-billing:{allocation.allocation_id}"),
                provider="runpod",
                provider_receipt_id=f"billing-allocation:{allocation.allocation_id}",
                kind=ReceiptKind.ADJUSTMENT,
                cost_basis=CostBasis.PROVIDER_REPORTED,
                reservation_id=reservation.id if reservation else None,
                episode_id=episode_id,
                category=category,
                amount_micro_usd=allocation.delta_micro_usd,
                units=0,
                unit=PriceUnit.GIGABYTE
                if allocation.component.value == "DISK"
                else PriceUnit.GPU_SECOND,
                observed_at=bucket.observed_at,
                provenance=Provenance.LIVE_PROVIDER,
                step_key=reservation_step,
            )
            policy.check_receipt_admissible(receipt, self._settings)
            result = self._post_charge(
                tx,
                self._ledger(
                    tx, account, categories, steps=steps, envelope=envelope, parent=parent
                ),
                receipt,
                reservation,
            )
            tx.execute(
                "INSERT INTO runpod_billing_budget_postings "
                "(allocation_id,account_id,reservation_id,charge_id,delta_micro_usd,posting_state) "
                "VALUES (%s,%s,%s,%s,%s,'PROVIDER_REPORTED')",
                (
                    allocation.allocation_id,
                    account_id,
                    reservation.id if reservation else None,
                    result.charge_id,
                    allocation.delta_micro_usd,
                ),
            )
            return result

        account_id = episode_account_id(tx, episode_id)
        tx.execute(
            "INSERT INTO runpod_billing_budget_postings "
            "(allocation_id,account_id,delta_micro_usd,posting_state) VALUES (%s,%s,%s,'NEGATIVE_EVIDENCE')",
            (allocation.allocation_id, account_id, allocation.delta_micro_usd),
        )
        return None

    def record_provider_invoice_verification(
        self,
        bucket: RunpodBillingBucketObservation,
        verification: BillingInvoiceVerification,
    ) -> None:
        """Record matched invoice finality without reducing any previously committed spend."""
        validate_billing_invoice_verification(bucket, verification)
        if verification.result.value != "MATCHED":
            raise Conflict("mismatched billing evidence cannot finalize budget accruals")
        with self._db.transaction() as tx:
            self.record_provider_invoice_verification_in_transaction(tx, bucket, verification)

    def record_provider_invoice_verification_in_transaction(
        self,
        tx: Tx,
        bucket: RunpodBillingBucketObservation,
        verification: BillingInvoiceVerification,
    ) -> None:
        """Persist matched finality in the same transaction as invoice evidence ingestion."""
        validate_billing_invoice_verification(bucket, verification)
        if verification.result.value != "MATCHED":
            raise Conflict("mismatched billing evidence cannot finalize budget accruals")
        tx.fetchval(
            "SELECT pg_advisory_xact_lock(hashtextextended(%s,451048))",
            (str(bucket.observation_id),),
        )
        row = tx.fetchone(
            "SELECT verification_id,billed_amount_micro_usd FROM runpod_billing_budget_finalizations "
            "WHERE bucket_observation_id=%s FOR UPDATE",
            (bucket.observation_id,),
        )
        expected = (verification.verification_id, bucket.total_amount_micro_usd)
        if row is not None:
            if (row["verification_id"], row["billed_amount_micro_usd"]) != expected:
                raise IdempotencyConflict("billing finalization replay differs")
            return
        tx.execute(
            "INSERT INTO runpod_billing_budget_finalizations "
            "(bucket_observation_id,verification_id,billed_amount_micro_usd) VALUES (%s,%s,%s)",
            (bucket.observation_id, verification.verification_id, bucket.total_amount_micro_usd),
        )

    def resolve_billing_recovery(
        self,
        allocation_id: UUID,
        *,
        assigned_episode_id: UUID,
        actor_ref: str,
        reason: str,
        step_key: str | None = None,
    ) -> None:
        """Audited human reassignment removes one recovery-pool paid-dispatch blocker.

        A2R-2: the reassignment charge carries a complete step attribution — a
        GPU delta covered by a lease-window reservation derives its step from
        that reservation's immutable identity; any other V3 reassignment
        requires the caller's explicit ``step_key`` (the audited operator names
        the budget step the exposure belongs to) and refuses loudly without
        one. V1 reassignments stay stepless (``step_key`` must be None).
        """
        if not actor_ref.strip() or not reason.strip():
            raise SchemaInvalid("recovery reassignment requires actor and reason")
        with self._db.transaction() as tx:
            tx.fetchval(
                "SELECT pg_advisory_xact_lock(hashtextextended(%s,451049))",
                (str(allocation_id),),
            )
            existing = tx.fetchone(
                "SELECT assigned_episode_id,actor_ref,reason FROM runpod_billing_recovery_resolutions "
                "WHERE allocation_id=%s",
                (allocation_id,),
            )
            if existing is not None:
                if (existing["assigned_episode_id"], existing["actor_ref"], existing["reason"]) != (
                    assigned_episode_id,
                    actor_ref.strip(),
                    reason.strip(),
                ):
                    raise IdempotencyConflict("recovery reassignment replay differs")
                return
            row = tx.fetchone(
                "SELECT a.owner_kind,a.delta_micro_usd,a.component,a.payload AS allocation,b.payload AS bucket "
                "FROM runpod_billing_allocations a JOIN runpod_billing_buckets b "
                "ON b.observation_id=a.bucket_observation_id WHERE a.allocation_id=%s FOR UPDATE OF a",
                (allocation_id,),
            )
            if row is None or row["owner_kind"] != "RECOVERY":
                raise NotFound(
                    "recovery billing allocation not found", allocation_id=str(allocation_id)
                )
            account_id = episode_account_id(tx, assigned_episode_id)
            charge_id: UUID | None = None
            if row["delta_micro_usd"] > 0:
                bucket = RunpodBillingBucketObservation.model_validate(row["bucket"])
                category = (
                    BudgetCategory.GPU_GENERATION
                    if row["component"] == "GPU"
                    else BudgetCategory.CPU_STORAGE_TRANSFER
                )
                # hierarchy before the child (C3 fix): mutex → SEASON → child,
                # then the step block + envelope (A2R-2: the 7b order — the
                # charge mirrors its step and the production envelope), then
                # the categories, then the lease-window reservation a GPU delta
                # may post against.
                parent = lock_budget_hierarchy(tx, account_id)
                account = lock_account(tx, account_id)
                v3 = parent is not None or account.scope_kind == "SEASON_SETUP"
                steps: dict[str, StepRow] | None = None
                envelope: StepRow | None = None
                if v3:
                    steps = {
                        step_row["step_key"]: step_from_row(step_row)
                        for step_row in tx.fetchall(
                            "SELECT * FROM budget_steps WHERE season_id = %s AND step_key IN "
                            "('step_05','step_06','step_07','step_08','step_09') "
                            "ORDER BY step_key FOR UPDATE",
                            (account.season_id,),
                        )
                    }
                    envelope = lock_envelope(tx, account.season_id)
                categories = lock_categories(tx, account_id)
                reservation = None
                interval_already_attributed = False
                if category is BudgetCategory.GPU_GENERATION:
                    reservation = self._lease_window_reservation(tx, bucket, assigned_episode_id)
                    if (
                        reservation is not None
                        and tx.fetchone(
                            _OVERLAP_SQL,
                            ("runpod", bucket.pod_id, bucket.bucket_start, bucket.bucket_end),
                        )
                        is not None
                    ):
                        # The root-lease fallback links this delta to the very
                        # hold that already carries the pod's attributed
                        # interval (the janitor's late-pod adjustment): the
                        # recovery delta is the SAME liability, so record the
                        # audited reassignment and post no second charge on the
                        # closed hold (HC2: exactly one ADJUSTMENT per interval;
                        # an adjustment after settlement is additive — A2R-4 —
                        # and would double-bill the window).
                        interval_already_attributed = True
                if interval_already_attributed:
                    charge_id = None
                else:
                    posting_step = self._resolve_posting_step(
                        reservation=reservation,
                        v3=v3,
                        steps=steps,
                        explicit_step=step_key,
                        context="recovery reassignment",
                    )
                    receipt = UsageReceipt(
                        receipt_id=uuid5(NAMESPACE_URL, f"runpod-billing:{allocation_id}"),
                        provider="runpod",
                        provider_receipt_id=f"billing-allocation:{allocation_id}",
                        kind=ReceiptKind.ADJUSTMENT,
                        cost_basis=CostBasis.PROVIDER_REPORTED,
                        reservation_id=reservation.id if reservation is not None else None,
                        episode_id=assigned_episode_id,
                        category=category,
                        amount_micro_usd=row["delta_micro_usd"],
                        units=0,
                        unit=PriceUnit.GIGABYTE
                        if row["component"] == "DISK"
                        else PriceUnit.GPU_SECOND,
                        observed_at=bucket.observed_at,
                        provenance=Provenance.LIVE_PROVIDER,
                        step_key=posting_step,
                    )
                    policy.check_receipt_admissible(receipt, self._settings)
                    replay = self._replay(tx, receipt, account_id)
                    if replay is not None:
                        charge_id = replay.charge_id
                    else:
                        charge_id = self._post_charge(
                            tx,
                            self._ledger(
                                tx,
                                account,
                                categories,
                                steps=steps,
                                envelope=envelope,
                                parent=parent,
                            ),
                            receipt,
                            reservation,
                        ).charge_id
            tx.execute(
                "INSERT INTO runpod_billing_recovery_resolutions "
                "(allocation_id,assigned_episode_id,charge_id,actor_ref,reason,resolved_at) "
                "VALUES (%s,%s,%s,%s,%s,%s)",
                (
                    allocation_id,
                    assigned_episode_id,
                    charge_id,
                    actor_ref.strip(),
                    reason.strip(),
                    self._now(),
                ),
            )

    def record_usage(self, receipt: UsageReceipt) -> ChargeResult:
        """Record one usage receipt. Replays are idempotent; overruns are recorded, never hidden.

        Late billing: on a SETTLED or RELEASED reservation only ADJUSTMENT is accepted (added to
        settled). A SETTLEMENT or ACCRUAL there is refused with Conflict and nothing is written. The
        provider adapter must send late billing as ADJUSTMENT and must never drop a Conflict, because
        the spend is still real.

        An ADJUSTMENT is additive. A provider that restates a final total must send the DIFFERENCE
        between the new total and what was already recorded as an ADJUSTMENT, never the new total.

        Refusals (nothing is recorded): UnknownPrice for a non-USD receipt. There is no FX, so the
        spend must be investigated by operators, not dropped. PolicyDenied for a synthetic receipt
        outside OFFLINE_MOCK, or a measured receipt inside it. Conflict or IdempotencyConflict for
        mismatched scope, category or provider, or a reused receipt key with different content.

        Recorded receipts never raise for an overrun. An overrun is recorded, blocks further paid
        dispatch, and is returned as ``overrun_recorded_micro_usd``. Late usage on an expired
        reservation counts max(reserved, actual usage), so usage within the worst case adds nothing.
        """
        policy.check_receipt_admissible(receipt, self._settings)
        if (
            receipt.reservation_id is None
            and receipt.episode_id is None
            and receipt.season_id is None
        ):
            raise SchemaInvalid("receipt names neither a reservation, an episode nor a season")
        with self._db.transaction() as tx:
            return self.record_usage_in_transaction(tx, receipt)

    def record_usage_in_transaction(self, tx: Tx, receipt: UsageReceipt) -> ChargeResult:
        """The ``record_usage`` core inside a caller-owned transaction (T045-FIX A-S3).

        The caller holds any row locks it needs (the settlement path holds the
        reservation lock) and everything — replay check, scope check, ledger post —
        commits with the caller's transaction.
        """
        account_id = self._receipt_account_id(tx, receipt)
        parent = lock_budget_hierarchy(tx, account_id)
        acct = lock_account(tx, account_id)
        step = envelope = None
        if receipt.step_key is not None:
            step = lock_step(tx, acct.season_id, receipt.step_key)
            if step.step_key in PRODUCTION_STEP_KEYS:
                envelope = lock_envelope(tx, acct.season_id)
        cats = lock_categories(tx, account_id)
        ledger = self._ledger(
            tx,
            acct,
            cats,
            steps={step.step_key: step} if step is not None else None,
            envelope=envelope,
            parent=parent,
        )
        replay = self._replay(tx, receipt, acct.id)
        if replay is not None:
            return replay
        self._check_scope(receipt, acct)
        reservation = self._linked_reservation(tx, receipt, acct.id)
        return self._post_charge(tx, ledger, receipt, reservation)

    def _record_gpu_interval(
        self,
        *,
        lease_id: UUID,
        provider: str,
        pod_id: str,
        account_id: UUID,
        interval_start: datetime,
        interval_end: datetime,
        basis: str,
        receipt: UsageReceipt,
    ) -> ChargeResult:
        """Attribute one paid GPU interval to its lease exactly once.

        An exact replay of the same receipt returns the earlier result. Any other overlap on the
        same pod is refused as ``Conflict`` with totals unchanged (warm-pod reuse cannot double
        count an interval).
        """
        if basis not in policy.POD_INTERVAL_BASES:
            raise SchemaInvalid("unknown pod interval basis", basis=basis)
        if interval_end <= interval_start:
            raise SchemaInvalid("pod interval must end after it starts")
        if receipt.provider != provider:
            raise SchemaInvalid("receipt provider does not match the interval provider")
        if receipt.interval_start != interval_start or receipt.interval_end != interval_end:
            raise SchemaInvalid("receipt interval does not match the attributed interval")
        if receipt.reservation_id is None:
            raise Conflict("a GPU interval must be attributed to its lease reservation")
        policy.check_receipt_admissible(receipt, self._settings)
        with self._db.transaction() as tx:
            parent = lock_budget_hierarchy(tx, account_id)
            acct = lock_account(tx, account_id)
            step = envelope = None
            if receipt.step_key is not None:
                step = lock_step(tx, acct.season_id, receipt.step_key)
                if step.step_key in PRODUCTION_STEP_KEYS:
                    envelope = lock_envelope(tx, acct.season_id)
            cats = lock_categories(tx, account_id)
            ledger = self._ledger(
                tx,
                acct,
                cats,
                steps={step.step_key: step} if step is not None else None,
                envelope=envelope,
                parent=parent,
            )
            lease = tx.fetchone(
                "SELECT l.provider, l.pod_id, l.reservation_id, r.account_id, r.category "
                "FROM pod_leases l JOIN reservations r ON r.id = l.reservation_id "
                "WHERE l.id = %s",
                (lease_id,),
            )
            if lease is None:
                raise NotFound("pod lease not found", lease_id=str(lease_id))
            if lease["provider"] != provider or lease["pod_id"] != pod_id:
                raise Conflict("interval provider or pod does not match the lease")
            if lease["account_id"] != acct.id:
                raise Conflict("lease belongs to a different budget account")
            if receipt.reservation_id != lease["reservation_id"]:
                raise Conflict("GPU interval must be attributed to the lease reservation")
            if receipt.category.value != lease["category"]:
                raise Conflict("GPU interval category does not match the lease reservation")
            self._check_scope(receipt, acct)
            replay = self._replay(tx, receipt, acct.id)
            if replay is not None:
                self._check_interval_replay(
                    tx, replay.charge_id, lease_id, provider, pod_id, interval_start, interval_end
                )
                return replay
            overlapping = tx.fetchall(
                _OVERLAP_SQL, (provider, pod_id, interval_start, interval_end)
            )
            if overlapping:
                raise Conflict(
                    "interval already attributed",
                    provider=provider,
                    pod_id=pod_id,
                    overlapping_intervals=len(overlapping),
                )
            reservation = self._linked_reservation(tx, receipt, acct.id)
            return self._post_charge(
                tx,
                ledger,
                receipt,
                reservation,
                pod_lease_id=lease_id,
                interval=(provider, pod_id, interval_start, interval_end, basis, lease_id),
            )

    def record_gpu_interval(
        self,
        *,
        lease_id: UUID,
        provider: str,
        pod_id: str,
        account_id: UUID,
        interval_start: datetime,
        interval_end: datetime,
        basis: str,
        receipt: UsageReceipt,
    ) -> ChargeResult:
        """Attribute one paid GPU interval to its lease exactly once.

        An exact replay of the same receipt returns the earlier result. Any other overlap on the
        same pod is refused as ``Conflict`` with totals unchanged. Warm-pod reuse across episodes
        cannot double count an interval either: the database exclusion constraint on the pod's
        intervals (not serialized by one account lock) is mapped to the same conflict. Two
        simultaneous reports of the same interval from different accounts can even deadlock
        inside that exclusion index; that loser rolls back whole and is mapped to the same
        ``Conflict``, never a transient failure.
        """
        try:
            return self._record_gpu_interval(
                lease_id=lease_id,
                provider=provider,
                pod_id=pod_id,
                account_id=account_id,
                interval_start=interval_start,
                interval_end=interval_end,
                basis=basis,
                receipt=receipt,
            )
        except DuplicateSemanticKey as exc:
            if "pod_usage_intervals" in str(exc.details.get("constraint") or ""):
                raise Conflict(
                    "interval already attributed", provider=provider, pod_id=pod_id
                ) from exc
            raise
        except ServiceUnavailable as exc:
            # The two account locks differ, so the pod's EXCLUDE gist index is the only thing
            # serialising a warm-pod race; Postgres can abort one racer with a deadlock (40P01)
            # inside the speculative insertion. The loser's transaction rolled back whole, so the
            # interval stays attributed exactly once and the documented Conflict is the honest
            # answer — a retry would only find the winner's interval and conflict anyway.
            if exc.details.get("sqlstate") == "40P01":
                raise Conflict(
                    "interval already attributed", provider=provider, pod_id=pod_id
                ) from exc
            raise

    def _receipt_account_id(self, tx: Tx, receipt: UsageReceipt) -> UUID:
        if receipt.reservation_id is not None:
            return reservation_account_id(tx, receipt.reservation_id)
        if receipt.episode_id is not None:
            return episode_account_id(tx, receipt.episode_id)
        # a season-named receipt: v1 → the research envelope, v3 → the setup
        # account (a V3 season's unreserved receipts are setup spend, §3.1)
        if receipt.season_id is not None and _season_version(tx, receipt.season_id) == "v3":
            return setup_account_id(tx, receipt.season_id)
        return research_account_id(tx, receipt.season_id)

    @staticmethod
    def _resolve_posting_step(
        *,
        reservation: ReservationRow | None,
        v3: bool,
        steps: dict[str, StepRow] | None,
        explicit_step: str | None,
        context: str,
    ) -> str | None:
        """A2R-2: complete step attribution on every posting path. A linked
        posting derives its step from the reservation's immutable identity
        (an explicit step that disagrees refuses); an unreserved V3 posting
        requires the caller's explicit, budgeted step and refuses loudly
        without one — never a stepless V3 charge. V1 stays stepless."""
        if reservation is not None:
            if explicit_step is not None and explicit_step != reservation.step_key:
                raise Conflict(
                    f"the explicit {context} step disagrees with the linked reservation's step",
                    explicit_step=explicit_step,
                    reservation_step=reservation.step_key,
                )
            return reservation.step_key
        if not v3:
            if explicit_step is not None:
                raise SchemaInvalid(f"v1 {context} receipts carry no budget step")
            return None
        if explicit_step is None:
            raise Conflict(
                f"an unreserved v3 {context} cannot post without an explicit budget step"
            )
        if steps is None or explicit_step not in steps:
            raise Conflict(
                f"the {context} step is not a budgeted step of this account kind",
                step_key=explicit_step,
            )
        return explicit_step

    @staticmethod
    def _check_scope(receipt: UsageReceipt, acct: AccountRow) -> None:
        """A receipt may only post to the episode or season its account belongs to."""
        if receipt.episode_id is not None and receipt.episode_id != acct.episode_id:
            raise Conflict(
                "receipt episode does not match its budget account",
                episode_id=str(receipt.episode_id),
            )
        if receipt.season_id is not None and receipt.season_id != acct.season_id:
            raise Conflict(
                "receipt season does not match its budget account", season_id=str(receipt.season_id)
            )

    @staticmethod
    def _lease_window_reservation(
        tx: Tx, bucket: RunpodBillingBucketObservation, episode_id: UUID
    ) -> ReservationRow | None:
        """Resolve the reservation a GPU billing delta posts against (T045 R2).

        The lease whose compute window overlaps the bucket, taking the earliest overlap
        for that episode on that Pod; uncovered existence falls back to the chain root's
        lease. Returns ``None`` when no durable lease links this episode to the bucket,
        in which case the delta posts unreserved.
        """
        row = tx.fetchone(
            "SELECT r.* FROM pod_leases l JOIN reservations r ON r.id = l.reservation_id "
            "WHERE l.provider='runpod' AND l.pod_id=%s AND l.owner_episode_id=%s "
            "AND r.category='GPU_GENERATION' "
            "AND COALESCE(l.compute_window_start_at, l.create_requested_at, l.created_at) < %s "
            "AND COALESCE(l.compute_window_end_at, l.stop_verified_at, l.terminate_verified_at, %s) > %s "
            "ORDER BY GREATEST(COALESCE(l.compute_window_start_at, l.create_requested_at, "
            "l.created_at), %s) ASC, l.created_at ASC LIMIT 1 FOR UPDATE OF r",
            (
                bucket.pod_id,
                episode_id,
                bucket.bucket_end,
                bucket.bucket_end,
                bucket.bucket_start,
                bucket.bucket_start,
            ),
        )
        if row is None:
            # Uncovered existence belongs to the root lease's episode: use its hold.
            row = tx.fetchone(
                "SELECT r.* FROM pod_leases l JOIN reservations r ON r.id = l.reservation_id "
                "WHERE l.provider='runpod' AND l.pod_id=%s AND l.transferred_from IS NULL "
                "AND l.owner_episode_id=%s AND r.category='GPU_GENERATION' "
                "ORDER BY l.created_at ASC LIMIT 1 FOR UPDATE OF r",
                (bucket.pod_id, episode_id),
            )
        return reservation_from_row(row) if row is not None else None

    def _linked_reservation(
        self, tx: Tx, receipt: UsageReceipt, account_id: UUID
    ) -> ReservationRow | None:
        if receipt.reservation_id is None:
            return None
        reservation = lock_reservation(tx, receipt.reservation_id)
        if reservation.account_id != account_id:
            raise Conflict("receipt reservation belongs to a different budget account")
        if reservation.category is not receipt.category:
            raise Conflict("receipt category does not match its reservation")
        if reservation.provider != receipt.provider:
            raise Conflict("receipt provider does not match its reservation")
        if reservation.step_key != receipt.step_key:
            raise Conflict("receipt step does not match its reservation")
        return reservation

    def _replay(self, tx: Tx, receipt: UsageReceipt, account_id: UUID) -> ChargeResult | None:
        """Return the earlier result for an identical receipt; refuse any other reuse of its keys."""
        rows = tx.fetchall(
            "SELECT * FROM charges WHERE (provider = %s AND provider_receipt_id = %s) "
            "OR receipt_id = %s",
            (receipt.provider, receipt.provider_receipt_id, receipt.receipt_id),
        )
        if not rows:
            return None
        row = rows[0]
        same_keys = (
            len(rows) == 1
            and row["provider"] == receipt.provider
            and row["provider_receipt_id"] == receipt.provider_receipt_id
            and row["receipt_id"] == receipt.receipt_id
        )
        if not same_keys or row["account_id"] != account_id:
            raise IdempotencyConflict(
                "receipt key was already used for a different receipt",
                provider=receipt.provider,
                provider_receipt_id=receipt.provider_receipt_id,
            )
        stored = UsageReceipt.model_validate(row["receipt"])
        if canonical_hash(stored) != canonical_hash(receipt):
            raise IdempotencyConflict(
                "receipt replayed with different content",
                provider=receipt.provider,
                provider_receipt_id=receipt.provider_receipt_id,
            )
        return ChargeResult(
            charge_id=row["id"],
            receipt_id=row["receipt_id"],
            account_id=row["account_id"],
            replayed=True,
        )

    @staticmethod
    def _check_interval_replay(
        tx: Tx,
        charge_id: UUID,
        lease_id: UUID,
        provider: str,
        pod_id: str,
        start: datetime,
        end: datetime,
    ) -> None:
        row = tx.fetchone("SELECT * FROM pod_usage_intervals WHERE charge_id = %s", (charge_id,))
        if row is None or (
            row["lease_id"],
            row["provider"],
            row["pod_id"],
            row["interval_start"],
            row["interval_end"],
        ) != (lease_id, provider, pod_id, start, end):
            raise Conflict("receipt was already recorded without this pod interval attribution")

    @staticmethod
    def _insert_charge(tx: Tx, values: dict) -> None:
        """Insert a charge with ``created_at = clock_timestamp()`` taken at insert time.

        Inserts happen under the account lock, so for one account ``created_at`` orders the charges in
        the order they were applied. The invariant checker relies on that order to tell usage that
        arrived while a reservation was open from late billing after it closed.
        """
        columns = list(values)
        placeholders = ", ".join(["%s"] * len(columns))
        tx.execute(
            f"INSERT INTO charges ({', '.join(columns)}, created_at) "
            f"VALUES ({placeholders}, clock_timestamp())",
            list(values.values()),
        )

    def _post_charge(
        self,
        tx: Tx,
        ledger: Ledger,
        receipt: UsageReceipt,
        reservation: ReservationRow | None,
        *,
        pod_lease_id: UUID | None = None,
        interval: tuple[str, str, datetime, datetime, str, UUID] | None = None,
    ) -> ChargeResult:
        account = ledger.account
        charge_id = self._new_id()
        ledger.apply_receipt(receipt, reservation)
        self._insert_charge(
            tx,
            {
                "id": charge_id,
                "account_id": account.id,
                "reservation_id": reservation.id if reservation is not None else None,
                "receipt_id": receipt.receipt_id,
                "provider": receipt.provider,
                "provider_receipt_id": receipt.provider_receipt_id,
                "kind": receipt.kind.value,
                "cost_basis": receipt.cost_basis.value,
                "provenance": receipt.provenance.value,
                "category": receipt.category.value,
                "amount_micro_usd": receipt.amount_micro_usd,
                "units": receipt.units,
                "unit": receipt.unit.value,
                "interval_start": receipt.interval_start,
                "interval_end": receipt.interval_end,
                "observed_at": receipt.observed_at,
                "job_id": receipt.job_id,
                "season_id": account.season_id,
                "episode_id": account.episode_id,
                "pod_lease_id": pod_lease_id,
                "step_key": receipt.step_key,
                "receipt": jsonb(receipt),
            },
        )
        if interval is not None:
            provider, pod_id, start, end, basis, lease_id = interval
            insert_row(
                tx,
                "pod_usage_intervals",
                {
                    "id": self._new_id(),
                    "provider": provider,
                    "pod_id": pod_id,
                    "lease_id": lease_id,
                    "account_id": account.id,
                    "charge_id": charge_id,
                    "interval_start": start,
                    "interval_end": end,
                    "basis": basis,
                    "amount_micro_usd": receipt.amount_micro_usd,
                },
            )
        profile = (
            f"{reservation.provider}:{reservation.operation_kind}"
            if reservation is not None
            else None
        )
        increment = ledger.check_overrun(charge_id=charge_id, profile=profile)
        parent_increment = ledger.check_parent_overrun(
            charge_id=charge_id, profile=profile
        )  # the separate SEASON-level check (N2-15)
        ledger.flush()
        return ChargeResult(
            charge_id=charge_id,
            receipt_id=receipt.receipt_id,
            account_id=account.id,
            replayed=False,
            overrun_recorded_micro_usd=increment + parent_increment,
        )

    # --- transfers ---------------------------------------------------------------------

    def transfer(
        self,
        account_id: UUID,
        *,
        from_category: BudgetCategory,
        to_category: BudgetCategory,
        amount: int,
        reason: str,
    ) -> None:
        """Move allocation inside the episode total without touching committed funds."""
        _micro(amount, "amount")
        if amount == 0:
            raise SchemaInvalid("transfer amount must be positive")
        if from_category is to_category:
            raise SchemaInvalid("transfer needs two different categories")
        if not reason or not reason.strip():
            raise SchemaInvalid("transfer requires a reason")
        with self._db.transaction() as tx:
            lock_budget_hierarchy(tx, account_id)  # 7a → SEASON before the child
            acct = lock_account(tx, account_id)
            cats = lock_categories(tx, account_id)
            if to_category is _METERED and from_category is not _METERED:
                raise ProtectedReserveViolation(
                    "metered management may never receive protected funds",
                    from_category=from_category.value,
                )
            source = cats[from_category]
            if source.allocated - amount < source.committed:
                raise ProtectedReserveViolation(
                    "transfer would leave the source category below its committed spend",
                    category=from_category.value,
                    committed_micro_usd=source.committed,
                    requested_micro_usd=amount,
                )
            if from_category is _RECOVERY and (
                source.allocated - amount - source.committed < acct.shutdown_reserve
            ):
                raise ProtectedReserveViolation(
                    "transfer would take recovery headroom below the shutdown reserve",
                    shutdown_reserve_micro_usd=acct.shutdown_reserve,
                )
            ledger = self._ledger(tx, acct, cats)
            ledger.move_allocation(
                source=from_category, target=to_category, amount=amount, reason=reason
            )
            ledger.flush()

    # --- research ----------------------------------------------------------------------

    def allocate_research_cost(
        self,
        *,
        season_id: UUID,
        episode_ids: Iterable[UUID],
        basis: str,
        tx: Tx | None = None,
    ) -> list[ResearchAllocation]:
        """Attribute settled research spend to episodes, once per (source charge, episode).

        The research account keeps the full settled charge. Each episode's settled spend gains its
        share (integer split, remainder to the first episode in ``episode_ids``). Already-allocated
        charges are skipped, so a rerun changes nothing. Only unreserved charges and reservation
        settlements are attributable. Late ACCRUAL/ADJUSTMENT usage on a closed reservation stays on
        the research account and is not attributed.

        Each share must fit the episode and the RESEARCH category, with no spill from recovery:
        - committed + share + shutdown reserve must stay within the episode cap, and
        - RESEARCH committed + share must stay within the RESEARCH allocation.
        A share that does not fit refuses the whole call with BudgetExhausted and writes nothing.
        The unattributed residue stays on the research account; the error names it. The orchestrator
        must attribute research right after opening the episode accounts and before any paid
        work, so the shares fit the empty allowance.

        Pass ``tx`` to run inside a caller-owned transaction (the story lane does this
        inside its write claim, where the episode row and season are already locked);
        without it the allocation owns its own transaction.
        """
        episodes = list(episode_ids)
        if not episodes:
            raise SchemaInvalid("research allocation needs at least one episode")
        if len(set(episodes)) != len(episodes):
            raise SchemaInvalid("research allocation episodes must be distinct")
        if not basis or not basis.strip():
            raise SchemaInvalid("research allocation requires a basis")
        if tx is not None:
            return self._allocate_research_cost(tx, season_id, episodes, basis)
        with self._db.transaction() as owned:
            return self._allocate_research_cost(owned, season_id, episodes, basis)

    def _allocate_research_cost(
        self, tx: Tx, season_id: UUID, episodes: list[UUID], basis: str
    ) -> list[ResearchAllocation]:
        results: list[ResearchAllocation] = []
        research_id = research_account_id(tx, season_id)
        target_ids = {ep: episode_account_id(tx, ep) for ep in episodes}
        # A2R-5's ruled principle on the research path too: validate immutable
        # target ancestry BEFORE locking — a mismatched target is refused
        # without being locked, so a foreign season's account never enters the
        # family block (locking one under this season's held block is an LO-1
        # per-season violation, however the season ids sort).
        target_seasons = {
            row["id"]: row["season_id"]
            for row in tx.fetchall(
                "SELECT id, season_id FROM budget_accounts WHERE id = ANY(%s)",
                (sorted(target_ids.values()),),
            )
        }
        for episode_id, account_id in target_ids.items():
            if target_seasons.get(account_id) != season_id:
                raise Conflict(
                    "episode budget belongs to a different season",
                    episode_id=str(episode_id),
                )
        # A2R-6 (LOCK-ORDER v1.3 rank 7b): one family block — EVERY account
        # (id order) first, then every account's categories — never interleaved
        # per-account chains.
        ordered_ids = sorted({research_id, *target_ids.values()})
        accounts = {account_id: lock_account(tx, account_id) for account_id in ordered_ids}
        locked: dict[UUID, tuple] = {
            account_id: (accounts[account_id], lock_categories(tx, account_id))
            for account_id in ordered_ids
        }
        ledgers = {
            account_id: self._ledger(tx, acct, cats) for account_id, (acct, cats) in locked.items()
        }
        sources = tx.fetchall(_RESEARCH_SOURCE_SQL, (research_id,))
        residue = sum(source["amount_micro_usd"] for source in sources)
        for source in sources:
            shares = split_first_takes_remainder(source["amount_micro_usd"], len(episodes))
            for episode_id, share in zip(episodes, shares, strict=True):
                if share == 0:
                    continue
                target_id = target_ids[episode_id]
                ledger = ledgers[target_id]
                self._check_research_share(
                    ledger, episode_id=episode_id, share=share, residue=residue
                )
                insert_row(
                    tx,
                    "cost_allocations",
                    {
                        "id": self._new_id(),
                        "source_charge_id": source["id"],
                        "source_account_id": research_id,
                        "target_account_id": target_id,
                        "amount_micro_usd": share,
                        "basis": basis,
                    },
                )
                ledger.move(_RESEARCH, settled=share)
                results.append(
                    ResearchAllocation(
                        source_charge_id=source["id"],
                        target_account_id=target_id,
                        episode_id=episode_id,
                        amount_micro_usd=share,
                    )
                )
        for ledger in ledgers.values():
            ledger.flush()
        return results

    @staticmethod
    def _check_research_share(
        ledger: Ledger, *, episode_id: UUID, share: int, residue: int
    ) -> None:
        """Refuse a research share that would exceed the episode cap or the RESEARCH allocation."""
        acct = ledger.account
        research = ledger.categories[_RESEARCH]
        details = {
            "episode_id": str(episode_id),
            "share_micro_usd": share,
            "unattributed_micro_usd": residue,
            "cap_micro_usd": acct.cap,
            "shutdown_reserve_micro_usd": acct.shutdown_reserve,
            "committed_micro_usd": acct.committed,
            "research_allocated_micro_usd": research.allocated,
            "research_committed_micro_usd": research.committed,
        }
        if acct.committed + share + acct.shutdown_reserve > acct.cap:
            raise BudgetExhausted(
                "research share does not fit the episode allowance (cap less shutdown reserve); "
                "the residue stays on the research account",
                limit="episode_allowance",
                **details,
            )
        if research.committed + share > research.allocated:
            raise BudgetExhausted(
                "research share exceeds the RESEARCH allocation (no spill); the residue stays on "
                "the research account",
                limit="research_allocation",
                **details,
            )

    # --- cap amendments (AC-11, §5) ------------------------------------------------------

    def _wake_budget_jobs(self, tx: Tx, *, season_id: UUID, episode_id: UUID | None) -> int:
        """The durable wakeup (§5): RETRY_WAIT/BUDGET jobs retry now, in this transaction.

        The target job rows are locked (#5, id order) BEFORE the budget chain
        (#7) and re-checked in the UPDATE — no competing transaction takes
        job→budget locks (A2's only new order; A3 must preserve it).
        """
        rows = tx.fetchall(
            "SELECT id FROM jobs WHERE status = 'RETRY_WAIT' AND defer_reason = 'BUDGET' "
            "AND season_id = %s AND (%s::uuid IS NULL OR episode_id = %s) ORDER BY id FOR UPDATE",
            (season_id, episode_id, episode_id),
        )
        if not rows:
            return 0
        return tx.execute(
            "UPDATE jobs SET run_after = now() WHERE id = ANY(%s)",
            ([row["id"] for row in rows],),
        )

    def _amendment_common(
        self,
        tx: Tx,
        principal: Any,
        *,
        account_id: UUID,
        expected_old_effective: int,
        expected_revision: int,
        new_effective: int,
        category_deltas: dict[str, int],
        step_deltas: dict[str, int],
        reason: str,
        idempotency_key: str,
    ) -> tuple[int, dict[str, Any]]:
        """The shared §5 transaction body for both amendment commands."""
        from microdrama.core.events import append_event
        from microdrama.core.workflow import require_workflow
        from microdrama.review.scope import require_season_access

        cleaned_reason = reason.strip() if isinstance(reason, str) else ""
        if not 1 <= len(cleaned_reason) <= 500:
            raise SchemaInvalid("an amendment requires a reason of 1..500 characters")
        # account-scope authorization (N2-9): a foreign scope is NotFound, before
        # any workflow or financial detail is exposed.
        season_row = tx.fetchone(
            "SELECT season_id FROM budget_accounts WHERE id = %s", (account_id,)
        )
        if season_row is None:
            raise NotFound("budget account not found", account_id=str(account_id))
        require_season_access(tx, principal, season_row["season_id"])
        require_workflow(tx, season_id=season_row["season_id"], expected="v3")
        # §5 order: the RETRY_WAIT job rows (#5) BEFORE the budget chain (#7).
        episode_id = tx.fetchval(
            "SELECT episode_id FROM budget_accounts WHERE id = %s", (account_id,)
        )
        woken = self._wake_budget_jobs(tx, season_id=season_row["season_id"], episode_id=episode_id)
        # the hierarchy (mutex → SEASON), then the account and the prior tip under
        # the locks; md_apply_cap_amendment re-runs the same protocol in SQL.
        parent = lock_budget_hierarchy(tx, account_id)
        acct = lock_account(tx, account_id)
        tip = tx.fetchone(
            "SELECT id, account_revision, new_effective_micro_usd "
            "FROM account_cap_amendments WHERE account_id = %s "
            "ORDER BY account_revision DESC LIMIT 1 FOR UPDATE",
            (account_id,),
        )
        tip_revision = tip["account_revision"] if tip is not None else 0
        if expected_revision != tip_revision:
            raise StaleRevision(
                "the account is at a different amendment revision",
                current_revision=tip_revision,
                expected_revision=expected_revision,
            )
        owner = tx.fetchval(
            "SELECT owner_id FROM human_sessions WHERE id = %s",
            (principal.session_id,),
        )
        if owner is None:
            raise Unauthorized("a cap amendment requires a live human owner session")
        amendment_id = self._new_id()
        try:
            revision = tx.fetchval(
                "SELECT md_apply_cap_amendment(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                (
                    account_id,
                    tip["id"] if tip is not None else None,
                    expected_old_effective,
                    new_effective,
                    jsonb(category_deltas),
                    jsonb(step_deltas) if step_deltas else None,
                    owner,
                    principal.session_id,
                    cleaned_reason,
                    idempotency_key,
                    amendment_id,
                ),
            )
        except psycopg.Error as exc:
            # the function's under-lock prior-tip RAISE surfaces as a raw psycopg
            # error at this statement (the transaction boundary translates only on
            # the way out) — translate here, the v3_approvals.py:94 pattern.
            translated = translate_db_error(exc)
            if "stale amendment revision" in translated.message:
                raise StaleRevision(
                    "the account's effective cap moved since the command was prepared",
                    account_id=str(account_id),
                ) from exc
            raise translated from exc
        except MicrodramaError as exc:
            if "stale amendment revision" in exc.message:
                raise StaleRevision(
                    "the account's effective cap moved since the command was prepared",
                    account_id=str(account_id),
                ) from exc
            raise
        assert revision is not None
        if parent is not None:  # the parent row was locked by the hierarchy helper
            pass
        append_event(
            tx,
            aggregate_type="season",
            aggregate_id=acct.season_id,
            event_type="budget.cap_amended",
            payload={
                "account_id": str(account_id),
                "scope_kind": acct.scope_kind,
                "season_id": str(acct.season_id),
                "old_effective_micro_usd": expected_old_effective,
                "new_effective_micro_usd": new_effective,
                "reason": cleaned_reason,
                "actor_owner_id": str(owner),
                "revision": int(revision),
            },
            correlation_id=self._new_id(),
            occurred_at=self._now(),
        )
        return 200, {
            "amendment_id": str(amendment_id),
            "account_id": str(account_id),
            "old_effective_micro_usd": expected_old_effective,
            "new_effective_micro_usd": new_effective,
            "account_revision": int(revision),
            "woken_jobs": woken,
        }

    def amend_account_cap(
        self,
        principal: Any,
        *,
        account_id: UUID,
        expected_old_effective: int,
        expected_revision: int,
        new_effective: int,
        category_deltas: dict[str, int],
        step_deltas: dict[str, int] | None,
        reason: str,
        idempotency_key: str,
    ) -> dict[str, Any]:
        """Any later effective-cap change on a v3 account (AC-11, §5).

        Human session + season access; serialised with admission on the §6 chain
        through md_apply_cap_amendment. A refusal writes nothing.
        """
        from microdrama.core.auth import require_human_owner

        require_human_owner(principal)
        result = self._idempotency.execute(
            scope="POST /v3/budget/amend-account-cap",
            key=idempotency_key,
            principal_id=principal.principal_id,
            request_hash=canonical_hash(
                {
                    "account_id": str(account_id),
                    "expected_old_effective": expected_old_effective,
                    "expected_revision": expected_revision,
                    "new_effective": new_effective,
                    "category_deltas": category_deltas,
                    "step_deltas": step_deltas or {},
                    "reason": reason,
                }
            ),
            action=lambda tx: self._amendment_common(
                tx,
                principal,
                account_id=account_id,
                expected_old_effective=expected_old_effective,
                expected_revision=expected_revision,
                new_effective=new_effective,
                category_deltas=category_deltas,
                step_deltas=step_deltas or {},
                reason=reason,
                idempotency_key=idempotency_key,
            ),
        )
        return dict(result.body, replayed=result.replayed)

    def approve_setup_budget(
        self,
        principal: Any,
        *,
        season_id: UUID,
        amount_micro_usd: int,
        category_deltas: dict[str, int],
        step_caps: dict[str, int],
        reason: str,
        idempotency_key: str,
    ) -> dict[str, Any]:
        """The setup approval: an amendment on the SEASON_SETUP account from 0 (§5).

        Writes the initial budget_steps caps (step_01..step_04, step_10, launch —
        INSERTs, untouched by the amendment-only UPDATE guard) and lifts the
        effective cap from base 0 to the approved amount.
        """
        from microdrama.budget.ledger import SETUP_STEP_KEYS
        from microdrama.core.auth import require_human_owner

        require_human_owner(principal)
        _micro(amount_micro_usd, "amount_micro_usd")
        if set(step_caps) - SETUP_STEP_KEYS:
            raise SchemaInvalid("setup step caps may only name setup steps")
        result = self._idempotency.execute(
            scope="POST /v3/budget/approve-setup-budget",
            key=idempotency_key,
            principal_id=principal.principal_id,
            request_hash=canonical_hash(
                {
                    "season_id": str(season_id),
                    "amount_micro_usd": amount_micro_usd,
                    "category_deltas": category_deltas,
                    "step_caps": step_caps,
                    "reason": reason,
                }
            ),
            action=lambda tx: self._approve_setup_in(
                tx,
                principal,
                season_id=season_id,
                amount_micro_usd=amount_micro_usd,
                category_deltas=category_deltas,
                step_caps=step_caps,
                reason=reason,
                idempotency_key=idempotency_key,
            ),
        )
        return dict(result.body, replayed=result.replayed)

    def _approve_setup_in(
        self,
        tx: Tx,
        principal: Any,
        *,
        season_id: UUID,
        amount_micro_usd: int,
        category_deltas: dict[str, int],
        step_caps: dict[str, int],
        reason: str,
        idempotency_key: str,
    ) -> tuple[int, dict[str, Any]]:

        account_id = setup_account_id(tx, season_id)
        # Initial step caps are INSERTs of rows that do not exist yet (§2.2);
        # md_apply_cap_amendment's step UPDATEs then find them and pass the
        # amendment-only guard through this transaction's amendment row.
        for step_key in sorted(step_caps):
            tx.execute(
                "INSERT INTO budget_steps (season_id, step_key, cap_micro_usd) "
                "VALUES (%s, %s, %s) ON CONFLICT (season_id, step_key) DO NOTHING",
                (season_id, step_key, step_caps[step_key]),
            )
        return self._amendment_common(
            tx,
            principal,
            account_id=account_id,
            expected_old_effective=0,
            expected_revision=0,
            new_effective=amount_micro_usd,
            category_deltas=category_deltas,
            step_deltas=step_caps,
            reason=reason,
            idempotency_key=idempotency_key,
        )

    # --- reports -----------------------------------------------------------------------

    def summary(self, episode_id: UUID) -> CostSummary:
        return summary_for_episode(self._db, episode_id)

    def cost_view(self, episode_id: UUID) -> CostView:
        return cost_view_for_episode(self._db, episode_id, self._now())

    def cost_view_checked(self, principal: Any, episode_id: UUID) -> CostView:
        """``GET /episodes/{id}/costs`` with exactly one V3-only addition
        (N2R2-7/N2R3-5): for a V3 episode, service credentials and owners of
        another season map to NotFound BEFORE any financial read. V1 episode ids
        keep today's request/response behaviour byte-identical."""
        from microdrama.review.scope import require_season_access

        with self._db.transaction(readonly=True) as tx:
            season_id = tx.fetchval(
                "SELECT s.id FROM episodes e JOIN seasons s ON s.id = e.season_id WHERE e.id = %s",
                (episode_id,),
            )
            if season_id is None:
                raise NotFound("episode not found", episode_id=str(episode_id))
            version = tx.fetchval(
                "SELECT workflow_version FROM seasons WHERE id = %s", (season_id,)
            )
            if version == "v3":
                if not getattr(principal, "is_human_owner", False):
                    # the explicit mapping (N2R3-5): require_season_access would
                    # raise Unauthorized for service credentials; the promised
                    # response is NotFound, before any financial read
                    raise NotFound(f"episode {episode_id} not found")
                require_season_access(tx, principal, season_id)
        return cost_view_for_episode(self._db, episode_id, self._now())

    def season_costs(self, principal: Any, season_id: UUID) -> Any:
        """``GET /v3/seasons/{season_id}/costs`` (§6): access before detail, in
        that order (N2R2-7/N2R3-5) — service principals map to NotFound FIRST,
        then the ownership helper (a foreign scope is NotFound and never learns
        the workflow version), and only then the workflow check."""
        from microdrama.core.workflow import require_workflow
        from microdrama.review.scope import require_season_access

        if not getattr(principal, "is_human_owner", False):
            raise NotFound(f"season {season_id} not found")
        with self._db.transaction(readonly=True) as tx:
            row = tx.fetchone("SELECT id FROM seasons WHERE id = %s", (season_id,))
            if row is None:
                raise NotFound(f"season {season_id} not found")
            require_season_access(tx, principal, season_id)
            require_workflow(tx, season_id=season_id, expected="v3")
        from microdrama.budget.reports import season_costs_v3

        return season_costs_v3(self._db, season_id)

    def attribute_setup_cost(
        self,
        *,
        season_id: UUID,
        source_charge_id: UUID,
        shares: dict[UUID, int],
        basis: str = "setup-attribution",
    ) -> list[UUID]:
        """§6/AC-14: V3 attribution inserts ``cost_allocations`` rows (source =
        the setup account) WITHOUT ledger moves and WITHOUT the V1 research-share
        refusals — allocations are display-only and never episode-cap
        consumption. Locks: 7a mutex → SEASON → source (setup) → target accounts
        in id order, each target's locking query CONSTRAINED to the owning
        season (A2R-5: a mismatched target is refused without being locked);
        exactly-once per (source charge, target) is the existing UNIQUE — a
        replay with the same amount is a no-op, a different amount refuses — and
        the attribution total is validated ACROSS CALLS (A2R-8): existing
        allocations plus the new targets' shares may not exceed the source
        charge."""
        with self._db.transaction() as tx:
            return self.attribute_setup_cost_in_transaction(
                tx,
                season_id=season_id,
                source_charge_id=source_charge_id,
                shares=shares,
                basis=basis,
            )

    def attribute_setup_cost_in_transaction(
        self,
        tx: Tx,
        *,
        season_id: UUID,
        source_charge_id: UUID,
        shares: dict[UUID, int],
        basis: str = "setup-attribution",
    ) -> list[UUID]:
        """The ``attribute_setup_cost`` core inside a caller-owned transaction
        (the ``record_usage_in_transaction`` pattern): the caller can observe
        the refusal's lock behaviour while its own transaction stays open
        (A2R-5's NOWAIT probe)."""
        from microdrama.core.workflow import require_workflow

        require_workflow(tx, season_id=season_id, expected="v3")
        source_id = setup_account_id(tx, season_id)
        lock_budget_hierarchy(tx, source_id)  # 7a mutex → SEASON
        lock_account(tx, source_id)  # the source (setup) account
        charge = tx.fetchone(
            "SELECT id, account_id, amount_micro_usd FROM charges WHERE id = %s",
            (source_charge_id,),
        )
        if charge is None or str(charge["account_id"]) != str(source_id):
            raise NotFound(
                "the source charge does not belong to the season's setup account",
                charge_id=str(source_charge_id),
            )
        # A2R-8: the attribution total is validated across CALLS, not just
        # this one — existing allocations for the source charge plus the
        # NEW targets' shares may not exceed the source amount (identical
        # replays of already-attributed targets add nothing). The read is
        # stable under the season mutex + source lock this method holds.
        existing_allocations = {
            row["target_account_id"]: int(row["amount_micro_usd"])
            for row in tx.fetchall(
                "SELECT target_account_id, amount_micro_usd FROM cost_allocations "
                "WHERE source_charge_id = %s",
                (source_charge_id,),
            )
        }
        for target_account_id, amount in existing_allocations.items():
            if target_account_id in shares and amount != shares[target_account_id]:
                raise IdempotencyConflict(
                    "attribution replay differs for the target account",
                    target_account_id=str(target_account_id),
                )
        new_targets = [target for target in shares if target not in existing_allocations]
        projected_total = sum(existing_allocations.values()) + sum(
            shares[target] for target in new_targets
        )
        if projected_total > int(charge["amount_micro_usd"]):
            raise SchemaInvalid(
                "attribution shares may not exceed the source charge",
                source_charge_id=str(source_charge_id),
                already_attributed_micro_usd=sum(existing_allocations.values()),
                requested_new_micro_usd=sum(shares[target] for target in new_targets),
                source_amount_micro_usd=int(charge["amount_micro_usd"]),
            )
        created: list[UUID] = []
        for target_account_id in sorted(shares, key=str):
            # A2R-5: the locking query is constrained to the owning season —
            # a mismatched target is refused without being locked
            lock_account_in_season(tx, target_account_id, season_id)
            if target_account_id in existing_allocations:
                continue  # an identical replay (validated above): no new row
            allocation_id = self._new_id()
            tx.execute(
                "INSERT INTO cost_allocations (id, source_charge_id, source_account_id, "
                "target_account_id, amount_micro_usd, basis) "
                "VALUES (%s, %s, %s, %s, %s, %s)",
                (
                    allocation_id,
                    source_charge_id,
                    source_id,
                    target_account_id,
                    shares[target_account_id],
                    basis,
                ),
            )
            created.append(allocation_id)
        return created


__all__ = [
    "BudgetService",
    "ChargeResult",
    "Reservation",
    "ResearchAllocation",
    "split_first_takes_remainder",
]

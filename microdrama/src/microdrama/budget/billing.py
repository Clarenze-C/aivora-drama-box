"""Durable reconciliation of time-bucketed Runpod billing observations.

Provider amounts are parsed from their JSON lexical representation. This module never
turns provider buckets into GPU interval receipts: buckets can cross lease transfers.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Any
from uuid import NAMESPACE_URL, UUID, uuid4, uuid5

from microdrama.contracts.cost import (
    BillingAllocationBasis,
    BillingComponent,
    BillingFinalityState,
    BillingInvoiceVerification,
    BillingQueryState,
    BillingVerificationResult,
    RunpodBillingAllocation,
    RunpodBillingBucketObservation,
    RunpodBillingQueryObservation,
    UsageReceipt,
    validate_billing_invoice_verification,
    validate_runpod_billing_allocations,
    validate_runpod_billing_query,
    validate_runpod_billing_revision,
)
from microdrama.contracts.enums import (
    BudgetCategory,
    CostBasis,
    PriceUnit,
    Provenance,
    ReceiptKind,
)
from microdrama.contracts.errors import (
    Conflict,
    DuplicateSemanticKey,
    IdempotencyConflict,
    NotFound,
    SchemaInvalid,
    ServiceUnavailable,
)
from microdrama.contracts.hashing import sha256_hex
from microdrama.core.events import append_event
from microdrama.persistence.db import Database, Tx, jsonb, update_with_revision

MICRO_USD = Decimal(1_000_000)
# T045 R4: how long a billing bucket stays "open" after its end before it is stored
# as settled provider evidence. An unverified assumption about Runpod settlement,
# configurable per repository instance and documented in the runbook.
DEFAULT_SETTLE_LAG = timedelta(minutes=15)


@dataclass(frozen=True)
class InvoicePeriodResult:
    """Outcome of one pod-scoped period invoice verification (T045 R5)."""

    period_evidence_id: UUID
    outcome: str  # MATCHED | MATCHED_ZERO | MISMATCHED
    amount_micro_usd: int
    bucket_sum_micro_usd: int
    replayed: bool = False


@dataclass(frozen=True)
class LeaseBillingReadiness:
    """Per-lease billing finality (T045 R7); BILLED is the only spend-release signal.

    ``REOPENED`` is derived, never stored: it means some covering bucket revision is
    newer than the lease's BILLED settlement (its positive delta posts an ADJUSTMENT on
    the closed reservation; a negative one is evidence only).
    """

    lease_id: UUID
    state: (
        str  # PENDING_PROVIDER_FINALITY | AWAITING_INVOICE | DISPUTED | RECOVERY_REQUIRED | BILLED
    )
    pending_since: datetime | None
    billed_micro_usd: int | None = None
    reopened: bool = False
    missing_windows: tuple[tuple[datetime, datetime], ...] = ()


def amount_to_micro_usd(value: str | int | Decimal) -> int:
    """Convert a JSON number lexeme to integer micro-USD using half-up rounding."""
    if isinstance(value, float):
        raise ValueError("billing money must not pass through binary float")
    try:
        amount = Decimal(value)
    except (InvalidOperation, TypeError, ValueError) as exc:
        raise ValueError("malformed billing amount") from exc
    if not amount.is_finite() or amount < 0:
        raise ValueError("billing amount must be finite and non-negative")
    return int((amount * MICRO_USD).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def parse_provider_bucket(raw: dict[str, Any]) -> dict[str, int]:
    """Parse provider bucket component fields without float arithmetic."""
    if any(
        isinstance(raw.get(key), float)
        for key in ("totalAmount", "gpuAmount", "cpuAmount", "diskAmount")
    ):
        # JSON callers should use parse_float=Decimal; reject already-rounded values.
        raise ValueError("provider billing JSON must be decoded with Decimal")
    if raw.get("currency", "USD") != "USD":
        raise ValueError("only USD provider buckets can be allocated")
    amounts = {
        name: amount_to_micro_usd(raw[key])
        for name, key in (
            ("total", "totalAmount"),
            ("gpu", "gpuAmount"),
            ("cpu", "cpuAmount"),
            ("disk", "diskAmount"),
        )
    }
    if amounts["total"] != amounts["gpu"] + amounts["cpu"] + amounts["disk"]:
        raise ValueError("provider bucket total does not equal GPU + CPU + disk")
    return amounts


def decode_provider_json(body: str) -> Any:
    """Decode provider JSON retaining decimal number lexemes exactly."""
    return json.loads(body, parse_float=Decimal, parse_int=int)


def largest_remainder(total: int, weights: list[tuple[str, int]]) -> dict[str, int]:
    """Split signed integer micro-USD deterministically, conserving the exact total."""
    if not weights or any(weight < 0 for _, weight in weights):
        raise ValueError("allocation weights must be non-empty and non-negative")
    denominator = sum(weight for _, weight in weights)
    if denominator == 0:
        return {key: 0 for key, _ in weights}
    sign = -1 if total < 0 else 1
    magnitude = abs(total)
    floors = {key: magnitude * weight // denominator for key, weight in weights}
    remainder = magnitude - sum(floors.values())
    ranking = sorted(weights, key=lambda item: (-(magnitude * item[1] % denominator), item[0]))
    for key, _ in ranking[:remainder]:
        floors[key] += 1
    return {key: sign * value for key, value in floors.items()}


def _ceil_seconds(delta: timedelta) -> int:
    """Whole seconds, rounding a sub-second interval up to one (never zero).

    T045-FIX B-N1: pure integer arithmetic on the timedelta's exact fields - money
    and time math never passes through a binary float.
    """
    microseconds = (delta.days * 86_400 + delta.seconds) * 1_000_000 + delta.microseconds
    return max(1, -(-microseconds // 1_000_000))


def _plan_billing_advisories(tx: Tx, plan: list[tuple[int, str]]) -> None:
    """Take one sorted LO-2 block of billing advisory keys (A2 §8.2, C1/C2 fix).

    Every 6b key the transaction may need — before its first 6c row or rank-7
    lock; later acquisitions of the same keys are re-entrant no-ops.
    """
    for seed, key in sorted(plan, key=lambda item: (_SEED_TO_6B_ORDER[item[0]], item[1])):
        tx.fetchval(f"SELECT pg_advisory_xact_lock(hashtextextended(%s, {seed}))", (key,))


_SEED_TO_6B_ORDER = {451045: 0, 451046: 1, 451047: 2, 451048: 3, 451049: 4, 451050: 5, 451051: 6}


def _lock_budget_mutexes_for_episodes(tx: Tx, episode_ids) -> None:
    """Pre-lock every involved v3 season's budget mutex (7a, season_id order).

    A2 §8.2 cross-season ordering (N2R2-4/N2-5): an ingestion/verification batch
    whose buckets map to episodes of several seasons takes ALL required mutexes
    in season_id order before any season's 7b locks. V1 seasons have no mutex row
    and are skipped (no acquisition, no observable change for V1 batches).
    """
    episodes = sorted({str(episode_id) for episode_id in episode_ids})
    if not episodes:
        return
    rows = tx.fetchall(
        "SELECT DISTINCT s.id FROM episodes e JOIN seasons s ON s.id = e.season_id "
        "WHERE e.id = ANY(%s) AND s.workflow_version = 'v3'",
        (episodes,),
    )
    for row in sorted(rows, key=lambda r: str(r["id"])):
        tx.fetchone(
            "SELECT 1 FROM season_budget_mutex WHERE season_id = %s FOR UPDATE",
            (row["id"],),
        )


class BillingRepository:
    """Append-only persistence for canonical 2.13 billing records."""

    def __init__(
        self,
        db: Database,
        budget_service: Any | None = None,
        *,
        settle_lag: timedelta = DEFAULT_SETTLE_LAG,
    ) -> None:
        self.db = db
        self.budget_service = budget_service
        # An unverified assumption about how long Runpod keeps reshaping a bucket: a
        # bucket is only "closed" (storable) once its end is this far behind the
        # observation. Configurable because it is an assumption, not a documented fact.
        self.settle_lag = settle_lag

    def _classify(
        self,
        query: RunpodBillingQueryObservation,
        buckets: list[RunpodBillingBucketObservation],
    ) -> tuple[
        RunpodBillingQueryObservation,
        list[RunpodBillingBucketObservation],
        list[RunpodBillingBucketObservation],
    ]:
        """T045 R4: split the response into closed (stored) and open (skipped) buckets."""
        closed, open_buckets = [], []
        for bucket in buckets:
            if bucket.bucket_end <= bucket.observed_at - self.settle_lag:
                closed.append(bucket)
            else:
                open_buckets.append(bucket)
        effective = query
        if open_buckets:
            update: dict[str, Any] = {}
            if not closed:
                # Every returned bucket is open: the query as a whole is UNKNOWN — it
                # is not evidence of zero and not coverage.
                update = {
                    "result_state": BillingQueryState.UNKNOWN,
                    "unknown_reason": "every returned bucket was still open at observed_at",
                    "bucket_observation_ids": [],
                }
            else:
                update = {"bucket_observation_ids": [b.observation_id for b in closed]}
            effective = RunpodBillingQueryObservation.model_validate(
                effective.model_dump(mode="python") | update
            )
        return effective, closed, open_buckets

    def ingest(
        self,
        query: RunpodBillingQueryObservation,
        buckets: list[RunpodBillingBucketObservation],
        allocations: list[RunpodBillingAllocation] | None = None,
    ) -> None:
        """Store one provider response. The repository derives the stored state (R4).

        Only closed buckets (``bucket_end`` at least ``settle_lag`` behind the
        observation) are stored, as ``ALLOCATED_PROVIDER_REPORTED``; malformed ones stay
        ``DISPUTED``. Open buckets are recorded in the skipped table instead, and an
        all-open response is recorded as an ``UNKNOWN`` query. A bucket presented as
        ``INVOICE_VERIFIED`` or ``PENDING_PROVIDER_FINALITY`` is refused: finality is
        derived here or written by the internal invoice path only (T045-FIX A-N1: the
        internal verified-finality flag lives on the private ingest core, unreachable
        from this public call).
        """
        for bucket in buckets:
            if bucket.finality_state is BillingFinalityState.INVOICE_VERIFIED:
                raise SchemaInvalid(
                    "INVOICE_VERIFIED is written only by the invoice verification path; "
                    "API ingest must present an unsettled bucket"
                )
            if bucket.finality_state is BillingFinalityState.PENDING_PROVIDER_FINALITY:
                raise SchemaInvalid(
                    "PENDING_PROVIDER_FINALITY is a lease readiness state; ingest must "
                    "present an allocatable or disputed bucket"
                )
        query, buckets, open_buckets = self._classify(query, buckets)
        allocations = allocations or []

        def operation(tx: Tx) -> None:
            self._ingest_in_transaction(tx, query, buckets, open_buckets, allocations)

        self.db.run_in_transaction(operation)

    def _ingest_in_transaction(
        self,
        tx: Tx,
        query: RunpodBillingQueryObservation,
        buckets: list[RunpodBillingBucketObservation],
        open_buckets: list[RunpodBillingBucketObservation],
        allocations: list[RunpodBillingAllocation],
        *,
        verified_finality: bool = False,
    ) -> None:
        """The ingest core, inside a caller-owned transaction (R5 composes it).

        A2 (LOCK-ORDER §8.2, C1 fix): the transaction plans EVERY billing advisory
        key it may need — 451045 (the query), 451046 (each bucket identity),
        451047 (each allocation), 451050 (each ingested Pod's guard; A2 fix1b,
        the A2R-1 residual) — as one sorted block before its first 6c row or
        rank-7 lock, and pre-locks every involved season's budget mutex (7a,
        season_id order); the bucket loop reuses the plan (re-entrant
        acquisitions) and never takes a new 6b key below a held rank-7 lock.
        Derived allocations are computed from an unlocked prior read so their
        keys join the plan; the locked prior read below stays the validation
        authority.
        """
        plan: list[tuple[int, str]] = [(451045, str(query.query_id))]
        plan.extend((451046, bucket.bucket_identity_sha256) for bucket in buckets)
        # A2 fix1b (the A2R-1 residual): the per-Pod guard verify_invoice_period
        # holds across its whole period decision — the same (451050,
        # "{provider_account_ref}:{pod_id}") key, LAST in the family's sort
        # order. Taking it in THIS plan (same sorted block, no separate lock
        # call) means an ingester can never add a Pod's bucket between the
        # verification's final revalidation and its evidence insert: bucket
        # membership for the Pod serializes against the decision either way.
        plan.extend(
            (451050, f"{ref}:{pod_id}")
            for ref, pod_id in sorted(
                {(bucket.provider_account_ref, bucket.pod_id) for bucket in buckets}
            )
        )
        planned: dict[Any, list[RunpodBillingAllocation]] = {}
        for bucket in buckets:
            bucket_allocations = [
                a for a in allocations if a.bucket_observation_id == bucket.observation_id
            ]
            if not bucket_allocations and bucket.finality_state in (
                BillingFinalityState.ALLOCATED_PROVIDER_REPORTED,
                BillingFinalityState.INVOICE_VERIFIED,
            ):
                prior_plain = tx.fetchone(
                    "SELECT payload FROM runpod_billing_buckets "
                    "WHERE bucket_identity_sha256=%s ORDER BY revision DESC LIMIT 1",
                    (bucket.bucket_identity_sha256,),
                )
                prior_plain_model = (
                    RunpodBillingBucketObservation.model_validate(prior_plain["payload"])
                    if prior_plain is not None
                    else None
                )
                bucket_allocations = self.derive_allocations(tx, bucket, prior_plain_model)
            planned[bucket.observation_id] = bucket_allocations
            plan.extend((451047, str(a.allocation_id)) for a in bucket_allocations)
        _plan_billing_advisories(tx, plan)
        _lock_budget_mutexes_for_episodes(
            tx,
            [
                a.owner_id
                for allocs in planned.values()
                for a in allocs
                if a.owner_kind == "EPISODE"
            ],
        )
        if self.budget_service is not None:
            # A2R-6: the complete per-season 7b blocks precede the bucket loop —
            # the per-allocation reconcile chains below are re-entrant on them
            self.budget_service._lock_budget_blocks_for_episodes(
                tx,
                [
                    a.owner_id
                    for allocs in planned.values()
                    for a in allocs
                    if a.owner_kind == "EPISODE"
                ],
            )
        tx.fetchval(
            "SELECT pg_advisory_xact_lock(hashtextextended(%s, 451045))",
            (str(query.query_id),),
        )  # re-entrant under the plan
        existing_query = tx.fetchone(
            "SELECT payload FROM runpod_billing_queries WHERE query_id=%s FOR UPDATE",
            (query.query_id,),
        )
        if existing_query is not None:
            if RunpodBillingQueryObservation.model_validate(existing_query["payload"]) != query:
                raise IdempotencyConflict("billing query ID replayed with different content")
            return
        tx.execute(
            "INSERT INTO runpod_billing_queries (query_id,provider_account_ref,observed_at,result_state,payload) "
            "VALUES (%s,%s,%s,%s,%s) ON CONFLICT (query_id) DO NOTHING",
            (
                query.query_id,
                query.provider_account_ref,
                query.observed_at,
                query.result_state.value,
                jsonb(query),
            ),
        )
        for bucket in open_buckets:
            tx.execute(
                "INSERT INTO runpod_billing_query_skipped_buckets (skip_id,query_id,"
                "provider_account_ref,pod_id,bucket_start,bucket_end,bucket_size_seconds,"
                "observed_at,reason) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,'OPEN_BUCKET') "
                "ON CONFLICT (query_id,pod_id,bucket_start,bucket_end) DO NOTHING",
                (
                    uuid4(),
                    query.query_id,
                    query.provider_account_ref,
                    bucket.pod_id,
                    bucket.bucket_start,
                    bucket.bucket_end,
                    bucket.bucket_size_seconds,
                    bucket.observed_at,
                ),
            )
        for bucket in buckets:
            tx.fetchval(
                "SELECT pg_advisory_xact_lock(hashtextextended(%s, 451046))",
                (bucket.bucket_identity_sha256,),
            )
            prior = tx.fetchone(
                "SELECT * FROM runpod_billing_buckets WHERE bucket_identity_sha256=%s "
                "ORDER BY revision DESC LIMIT 1 FOR UPDATE",
                (bucket.bucket_identity_sha256,),
            )
            if (
                prior
                and prior["raw_response_sha256"] == bucket.raw_response_sha256
                and not verified_finality
            ):
                if RunpodBillingBucketObservation.model_validate(prior["payload"]) != bucket:
                    raise IdempotencyConflict(
                        "billing response hash replayed with different bucket content"
                    )
                continue
            prior_model = (
                RunpodBillingBucketObservation.model_validate(prior["payload"]) if prior else None
            )
            validate_runpod_billing_revision(prior_model, bucket)
            bucket_allocations = planned[bucket.observation_id]  # planned above the locks
            validate_runpod_billing_allocations(bucket, bucket_allocations, prior=prior_model)
            tx.execute(
                "INSERT INTO runpod_billing_buckets (observation_id,bucket_identity_sha256,revision,prior_observation_id,query_id,provider_account_ref,pod_id,bucket_start,bucket_end,bucket_size_seconds,raw_response_sha256,observed_at,currency,total_amount_micro_usd,gpu_amount_micro_usd,cpu_amount_micro_usd,disk_amount_micro_usd,finality_state,invoice_verification_id,payload) "
                "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                (
                    bucket.observation_id,
                    bucket.bucket_identity_sha256,
                    bucket.revision,
                    bucket.prior_observation_id,
                    bucket.query_id,
                    bucket.provider_account_ref,
                    bucket.pod_id,
                    bucket.bucket_start,
                    bucket.bucket_end,
                    bucket.bucket_size_seconds,
                    bucket.raw_response_sha256,
                    bucket.observed_at,
                    bucket.currency,
                    bucket.total_amount_micro_usd,
                    bucket.gpu_amount_micro_usd,
                    bucket.cpu_amount_micro_usd,
                    bucket.disk_amount_micro_usd,
                    bucket.finality_state.value,
                    bucket.invoice_verification_id,
                    jsonb(bucket),
                ),
            )
            for allocation in bucket_allocations:
                tx.execute(
                    "INSERT INTO runpod_billing_allocations (allocation_id,bucket_observation_id,bucket_identity_sha256,bucket_revision,component,owner_kind,owner_id,allocation_basis,delta_micro_usd,payload) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                    (
                        allocation.allocation_id,
                        allocation.bucket_observation_id,
                        allocation.bucket_identity_sha256,
                        allocation.bucket_revision,
                        allocation.component.value,
                        allocation.owner_kind,
                        str(allocation.owner_id),
                        allocation.allocation_basis.value,
                        allocation.delta_micro_usd,
                        jsonb(allocation),
                    ),
                )
                if self.budget_service is not None:
                    self.budget_service.reconcile_provider_allocation_in_transaction(
                        tx, bucket, allocation
                    )
        effective_allocations = list(allocations)
        effective_allocations.extend(
            a
            for bucket in buckets
            for a in tx.fetchall(
                "SELECT payload FROM runpod_billing_allocations WHERE bucket_observation_id=%s",
                (bucket.observation_id,),
            )
            for a in [RunpodBillingAllocation.model_validate(a["payload"])]
            if a not in effective_allocations
        )
        prior_observations: dict[Any, RunpodBillingBucketObservation] = {}
        for bucket in buckets:
            if bucket.prior_observation_id is not None:
                row = tx.fetchone(
                    "SELECT payload FROM runpod_billing_buckets WHERE observation_id=%s",
                    (bucket.prior_observation_id,),
                )
                if row is None:
                    raise SchemaInvalid("billing bucket revision references a missing prior")
                prior_observations[bucket.observation_id] = (
                    RunpodBillingBucketObservation.model_validate(row["payload"])
                )
        validate_runpod_billing_query(
            query, buckets, effective_allocations, prior_observations=prior_observations
        )

    def _verify_invoice(
        self, bucket: RunpodBillingBucketObservation, verification: BillingInvoiceVerification
    ) -> None:
        """Write one per-bucket invoice verification (T045-FIX A-N2: internal).

        Under R5 the only public verification is :meth:`verify_invoice_period`; this
        per-bucket step is what it composes for each matched bucket, and the mismatch
        dispute record it writes for an unmatched one.
        """
        validate_billing_invoice_verification(bucket, verification)

        def operation(tx: Tx) -> None:
            # LO-C3 fix (LOCK-ORDER §3/§8.2): the bucket row is guarded — its
            # 451046 (and the finalization's 451048) are planned BEFORE the row
            # lock, so the guard is always held by the acquirer.
            _plan_billing_advisories(
                tx,
                [
                    (451046, bucket.bucket_identity_sha256),
                    # the finalization guard keys on the bucket OBSERVATION (the
                    # row record_provider_invoice_verification locks under it)
                    (451048, str(bucket.observation_id)),
                ],
            )
            row = tx.fetchone(
                # locked by bucket identity (the 451046 guard's key domain); the
                # payload comparison below still pins the exact observation
                "SELECT payload FROM runpod_billing_buckets "
                "WHERE bucket_identity_sha256=%s ORDER BY revision DESC LIMIT 1 FOR UPDATE",
                (bucket.bucket_identity_sha256,),
            )
            if (
                row is None
                or RunpodBillingBucketObservation.model_validate(row["payload"]) != bucket
            ):
                raise ValueError(
                    "invoice verification bucket is not the persisted current observation"
                )
            tx.execute(
                "INSERT INTO runpod_billing_invoice_verifications (verification_id,bucket_observation_id,bucket_identity_sha256,evidence_sha256,verified_at,result,payload) VALUES (%s,%s,%s,%s,%s,%s,%s)",
                (
                    verification.verification_id,
                    bucket.observation_id,
                    bucket.bucket_identity_sha256,
                    verification.evidence_sha256,
                    verification.verified_at,
                    verification.result.value,
                    jsonb(verification),
                ),
            )
            if (
                self.budget_service is not None
                and verification.result is BillingVerificationResult.MATCHED
            ):
                # Only matched evidence may finalize budget accruals. Mismatched
                # evidence is the dispute record itself: it must commit durably
                # (above) and must never post a finalization or touch the ledger.
                self.budget_service.record_provider_invoice_verification_in_transaction(
                    tx, bucket, verification
                )

        self.db.run_in_transaction(operation)

    def verify_invoice_period(
        self,
        *,
        provider_account_ref: str,
        pod_id: str,
        period_start: datetime,
        period_end: datetime,
        amount_micro_usd: int,
        currency: str,
        evidence_sha256: str,
        source: str,
        observed_at: datetime,
        supersedes_evidence_id: UUID | None = None,
        actor_ref: str | None = None,
        reason: str | None = None,
    ) -> InvoicePeriodResult:
        """Verify one invoice against the Pod's billed buckets over a period (R5).

        Account-wide scope is dropped on purpose: invoice totals include work this
        pipeline never ingests. One transaction, serialized per Pod, writes the period
        evidence row and - on a match - the internal INVOICE_VERIFIED bucket revisions,
        per-bucket verifications and budget finalizations. Mismatches persist the period
        row only. Replay is idempotent; conflicting or superseding evidence follows R6.
        """
        for label, value in (
            ("period_start", period_start),
            ("period_end", period_end),
            ("observed_at", observed_at),
        ):
            if value.tzinfo is None or value.utcoffset() is None:
                raise SchemaInvalid(f"{label} must be timezone-aware")
        if period_end <= period_start:
            raise SchemaInvalid("invoice period must be non-empty")
        if amount_micro_usd < 0:
            raise SchemaInvalid("invoice amount must be non-negative")
        if source not in ("INVOICE", "CONSOLE"):
            raise SchemaInvalid("invoice evidence source must be INVOICE or CONSOLE")
        audit = (supersedes_evidence_id, actor_ref, reason)
        if any(item is not None for item in audit) and not all(
            item is not None and str(item).strip() for item in audit
        ):
            raise SchemaInvalid(
                "an explicit supersede requires supersedes_evidence_id, actor and reason"
            )

        def operation(tx: Tx) -> InvoicePeriodResult:
            # A2 (N2R4-2, LOCK-ORDER §6): the FULL advisory plan — 451045 (every
            # synthetic query) → 451046 (every bucket) → 451047 (every allocation
            # the inner reconciliation may post) → 451048 (every finalization) →
            # 451050 (the period key, LAST in the block) — and every involved
            # season's budget mutex come FIRST, at the outermost boundary, before
            # the evidence reads, the insert and the MATCHED loop; the loop and
            # its inner ingest/reconcile calls then reuse the plan (re-entrant
            # acquisitions only).
            period_rows = tx.fetchall(
                "SELECT DISTINCT ON (bucket_identity_sha256) * FROM runpod_billing_buckets "
                "WHERE provider_account_ref=%s AND pod_id=%s AND bucket_start < %s "
                "AND bucket_end > %s ORDER BY bucket_identity_sha256, revision DESC",
                (provider_account_ref, pod_id, period_end, period_start),
            )
            evidence_id = uuid4()
            prior_allocation_rows = {
                row["observation_id"]: tx.fetchall(
                    "SELECT allocation_id, component, owner_id FROM runpod_billing_allocations "
                    "WHERE bucket_observation_id=%s",
                    (row["observation_id"],),
                )
                for row in period_rows
            }
            billing_plan: list[tuple[int, str]] = [
                (
                    451045,
                    str(
                        uuid5(
                            NAMESPACE_URL,
                            f"runpod-period-query:{evidence_id}:{row['bucket_identity_sha256']}",
                        )
                    ),
                )
                for row in period_rows
            ]
            billing_plan += [(451046, row["bucket_identity_sha256"]) for row in period_rows]
            for row in period_rows:
                for prior_allocation in prior_allocation_rows[row["observation_id"]]:
                    billing_plan.append(
                        (
                            451047,
                            str(
                                uuid5(
                                    NAMESPACE_URL,
                                    f"runpod-period-alloc:{evidence_id}:"
                                    f"{row['bucket_identity_sha256']}:"
                                    f"{prior_allocation['component']}:"
                                    f"{prior_allocation['owner_id']}",
                                )
                            ),
                        )
                    )
                    # A2R-14: a MATCHED verification finalizes the budget accrual
                    # of any prior allocation a billing-only ingest recorded but
                    # never posted — that reconcile takes THIS advisory key, so
                    # it joins the plan up front (LO-2)
                    billing_plan.append((451047, str(prior_allocation["allocation_id"])))
            billing_plan += [
                (
                    451048,
                    # the finalization guard keys on the VERIFIED observation id
                    # (runpod-verified:{evidence_id}:{bucket}) — the observation
                    # whose finalization row the inner call locks under it
                    str(
                        uuid5(
                            NAMESPACE_URL,
                            f"runpod-verified:{evidence_id}:{row['bucket_identity_sha256']}",
                        )
                    ),
                )
                for row in period_rows
            ]
            billing_plan.append((451050, f"{provider_account_ref}:{pod_id}"))
            _plan_billing_advisories(tx, billing_plan)
            _lock_budget_mutexes_for_episodes(
                tx,
                [
                    prior_allocation["owner_id"]
                    for allocations in prior_allocation_rows.values()
                    for prior_allocation in allocations
                    if prior_allocation["owner_id"] != "recovery_pool"
                ],
            )
            if self.budget_service is not None:
                # A2R-6: the complete per-season 7b blocks precede the MATCHED
                # loop; the inner ingests' reconcile chains are re-entrant on them
                self.budget_service._lock_budget_blocks_for_episodes(
                    tx,
                    [
                        prior_allocation["owner_id"]
                        for allocations in prior_allocation_rows.values()
                        for prior_allocation in allocations
                        if prior_allocation["owner_id"] != "recovery_pool"
                    ],
                )
            # A2R-1: the snapshot above was read BEFORE this plan was held, so an
            # ingester may have committed a new bucket revision or allocation in
            # that window. Revalidate under the held plan: with every 451046
            # bucket key and every involved season mutex held, the re-read is
            # stable with respect to ingestion — anything that still moved means
            # the plan was built from a stale snapshot, and the whole transaction
            # restarts on a fresh one (bounded by run_in_transaction's retries;
            # on exhaustion the retryable error surfaces). Never persist evidence
            # decided against a snapshot that was not serialized.
            fresh_rows = tx.fetchall(
                "SELECT DISTINCT ON (bucket_identity_sha256) * FROM runpod_billing_buckets "
                "WHERE provider_account_ref=%s AND pod_id=%s AND bucket_start < %s "
                "AND bucket_end > %s ORDER BY bucket_identity_sha256, revision DESC",
                (provider_account_ref, pod_id, period_end, period_start),
            )
            fresh_allocations = {
                row["observation_id"]: tx.fetchall(
                    "SELECT allocation_id, component, owner_id FROM runpod_billing_allocations "
                    "WHERE bucket_observation_id=%s",
                    (row["observation_id"],),
                )
                for row in fresh_rows
            }
            if fresh_rows != period_rows or fresh_allocations != prior_allocation_rows:
                raise ServiceUnavailable(
                    "invoice verification snapshot changed while its plan was acquired; "
                    "restarting on a fresh snapshot",
                    retryable=True,
                    restart=True,  # the driver's own bounded restart loop handles this
                )
            existing = tx.fetchone(
                "SELECT * FROM runpod_billing_period_evidence WHERE provider_account_ref=%s "
                "AND pod_id=%s AND period_start=%s AND period_end=%s AND evidence_sha256=%s",
                (provider_account_ref, pod_id, period_start, period_end, evidence_sha256),
            )
            if existing is not None:
                if (
                    existing["amount_micro_usd"] != amount_micro_usd
                    or existing["currency"] != currency
                ):
                    raise IdempotencyConflict(
                        "invoice evidence replayed with a different amount or currency"
                    )
                return InvoicePeriodResult(
                    period_evidence_id=existing["period_evidence_id"],
                    outcome=existing["outcome"],
                    amount_micro_usd=existing["amount_micro_usd"],
                    bucket_sum_micro_usd=existing["bucket_sum_micro_usd"],
                    replayed=True,
                )
            if currency != "USD":
                raise SchemaInvalid("invoice verification must be denominated in USD")
            if supersedes_evidence_id is not None:
                target = tx.fetchone(
                    "SELECT * FROM runpod_billing_period_evidence WHERE period_evidence_id=%s",
                    (supersedes_evidence_id,),
                )
                if (
                    target is None
                    or target["provider_account_ref"] != provider_account_ref
                    or target["pod_id"] != pod_id
                    or target["period_start"] >= period_end
                    or target["period_end"] <= period_start
                ):
                    raise SchemaInvalid("superseded evidence must exist for the same Pod period")
            else:
                verified_overlap = tx.fetchone(
                    "SELECT period_evidence_id FROM runpod_billing_period_evidence "
                    "WHERE provider_account_ref=%s AND pod_id=%s AND period_start < %s "
                    "AND period_end > %s AND outcome IN ('MATCHED','MATCHED_ZERO')",
                    (provider_account_ref, pod_id, period_end, period_start),
                )
                if verified_overlap is not None:
                    raise Conflict(
                        "new invoice evidence for an already-verified period requires an "
                        "explicit supersede",
                        period_evidence_id=str(verified_overlap["period_evidence_id"]),
                    )
            covering_query = tx.fetchone(
                # T045-FIX A-N3: the covering query must be Pod-scoped — a BUCKETS
                # query counts only when it observed this Pod and no other. An EMPTY
                # query carries no bucket evidence either way (the query contract has
                # no pod field), so it stays valid coverage for the billed-zero route.
                "SELECT * FROM runpod_billing_queries q WHERE q.provider_account_ref=%s "
                "AND q.result_state IN ('BUCKETS','EMPTY') "
                # T031 invoice step (2026-11-05, live): the janitor requests from
                # the lease's window start - mid-bucket - while invoice periods
                # must sit on bucket boundaries, so requested-window coverage
                # alone can never hold. The provider's RESOLVED window (what it
                # actually answered for, stored on every query) covers the
                # bucket; either window suffices.
                "AND (((q.payload->>'requested_window_start')::timestamptz <= %s "
                "AND (q.payload->>'requested_window_end')::timestamptz >= %s) "
                "OR ((q.payload->>'provider_resolved_window_start')::timestamptz <= %s "
                "AND (q.payload->>'provider_resolved_window_end')::timestamptz >= %s)) "
                "AND q.observed_at >= %s "
                "AND (q.result_state = 'EMPTY' OR ("
                "EXISTS (SELECT 1 FROM runpod_billing_buckets b "
                "WHERE b.query_id = q.query_id AND b.pod_id = %s) "
                "AND NOT EXISTS (SELECT 1 FROM runpod_billing_buckets b "
                "WHERE b.query_id = q.query_id AND b.pod_id <> %s))) "
                "ORDER BY q.observed_at DESC LIMIT 1",
                (
                    provider_account_ref,
                    period_start,
                    period_end,
                    period_start,
                    period_end,
                    period_end + self.settle_lag,
                    pod_id,
                    pod_id,
                ),
            )
            if covering_query is None:
                raise Conflict("no completed billing query covers the period after the settle lag")
            # T045-FIX A-B1: a skip only refuses the period while no stored closed
            # bucket of the same identity was observed at or after the skip. Once a
            # later poll closed it, the skip is historical, not an open question.
            unresolved_skip = tx.fetchone(
                "SELECT s.skip_id FROM runpod_billing_query_skipped_buckets s "
                "WHERE s.provider_account_ref=%s AND s.pod_id=%s AND s.bucket_start < %s "
                "AND s.bucket_end > %s AND NOT EXISTS ("
                "SELECT 1 FROM runpod_billing_buckets b "
                "WHERE b.provider_account_ref = s.provider_account_ref "
                "AND b.pod_id = s.pod_id AND b.bucket_start = s.bucket_start "
                "AND b.bucket_end = s.bucket_end "
                "AND b.bucket_size_seconds = s.bucket_size_seconds "
                "AND b.observed_at >= s.observed_at) LIMIT 1",
                (provider_account_ref, pod_id, period_end, period_start),
            )
            if unresolved_skip is not None:
                raise Conflict(
                    "the period still contains skipped-open buckets; retry once they settle"
                )
            rows = period_rows  # revalidated above: stable under the held plan (A2R-1)
            # T045-FIX A-N4: a bucket that straddles a period edge must refuse the
            # verification even when aligned buckets exist at both edges — its amount
            # is not this period's.
            straddling = [
                row
                for row in rows
                if row["bucket_start"] < period_start or row["bucket_end"] > period_end
            ]
            if straddling:
                raise SchemaInvalid(
                    "a billing bucket straddles the period edge; pick a period on bucket boundaries"
                )
            if rows:
                if not (
                    any(row["bucket_start"] == period_start for row in rows)
                    and any(row["bucket_end"] == period_end for row in rows)
                ):
                    raise SchemaInvalid("invoice period edges must lie on bucket boundaries")
            bucket_sum = sum(int(row["total_amount_micro_usd"]) for row in rows)
            matched_zero = amount_micro_usd == 0 and not rows
            if matched_zero and covering_query["result_state"] != "EMPTY":
                raise Conflict(
                    "a billed-zero period requires an EMPTY query covering it after the lag"
                )
            outcome = (
                "MATCHED"
                if rows and bucket_sum == amount_micro_usd
                else "MATCHED_ZERO"
                if matched_zero
                else "MISMATCHED"
            )
            # The N2R4-2 plan was taken at the top of this operation (see
            # above): everything below — the evidence insert, the MATCHED loop
            # and its inner ingest/reconcile calls — reuses it (re-entrant
            # acquisitions only).
            tx.execute(
                "INSERT INTO runpod_billing_period_evidence (period_evidence_id,"
                "provider_account_ref,pod_id,period_start,period_end,amount_micro_usd,currency,"
                "evidence_sha256,evidence_source,observed_at,outcome,bucket_sum_micro_usd,"
                "supersedes_evidence_id,actor_ref,reason) VALUES "
                "(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                (
                    evidence_id,
                    provider_account_ref,
                    pod_id,
                    period_start,
                    period_end,
                    amount_micro_usd,
                    currency,
                    evidence_sha256,
                    source,
                    observed_at,
                    outcome,
                    bucket_sum,
                    supersedes_evidence_id,
                    actor_ref.strip() if actor_ref else None,
                    reason.strip() if reason else None,
                ),
            )
            if outcome == "MATCHED":
                for row in rows:
                    self._verify_bucket_revision_in_transaction(
                        tx,
                        row=row,
                        provider_account_ref=provider_account_ref,
                        evidence_id=evidence_id,
                        evidence_sha256=evidence_sha256,
                        source=source,
                        observed_at=observed_at,
                        period=(period_start, period_end),
                    )
            return InvoicePeriodResult(
                period_evidence_id=evidence_id,
                outcome=outcome,
                amount_micro_usd=amount_micro_usd,
                bucket_sum_micro_usd=bucket_sum,
            )

        # A2R-1: the stale-snapshot restart is DETERMINISTIC (rebuild the plan
        # on fresh data), so it rides its own bounded loop here — never the
        # deadlock-retry loop, which race assertions may legitimately disable
        # (A2R-14). On exhaustion the retryable error surfaces.
        restarts_left = 3
        while True:
            try:
                return self.db.run_in_transaction(operation)
            except ServiceUnavailable as exc:
                if not exc.details.get("restart") or restarts_left == 0:
                    raise
                restarts_left -= 1
            except DuplicateSemanticKey as exc:
                # A concurrent verification won the unique keys: surface the typed
                # replay answer instead of an integrity error (R6).
                constraint = str(exc.details.get("constraint") or "")
                if "period_evidence" in constraint:
                    raise IdempotencyConflict(
                        "invoice evidence was already recorded for this period"
                    ) from exc
                raise Conflict("invoice evidence conflicts with an existing verification") from exc

    def _verify_bucket_revision_in_transaction(
        self,
        tx: Tx,
        *,
        row: Any,
        provider_account_ref: str,
        evidence_id: UUID,
        evidence_sha256: str,
        source: str,
        observed_at: datetime,
        period: tuple[datetime, datetime],
    ) -> None:
        """Write one bucket's internal INVOICE_VERIFIED revision and its evidence (R5)."""
        if row["finality_state"] == "DISPUTED":
            raise Conflict(
                "a disputed bucket cannot be invoice-matched until the provider data is corrected"
            )
        prior = RunpodBillingBucketObservation.model_validate(row["payload"])
        if row["finality_state"] == "INVOICE_VERIFIED":
            return  # already verified by an earlier overlapping period
        verification_id = uuid5(
            NAMESPACE_URL,
            f"runpod-period-verification:{evidence_id}:{row['bucket_identity_sha256']}",
        )
        verified_payload = prior.model_dump(mode="python")
        verified_payload.update(
            observation_id=uuid5(
                NAMESPACE_URL,
                f"runpod-verified:{evidence_id}:{row['bucket_identity_sha256']}",
            ),
            query_id=uuid5(
                NAMESPACE_URL,
                f"runpod-period-query:{evidence_id}:{row['bucket_identity_sha256']}",
            ),
            revision=prior.revision + 1,
            prior_observation_id=prior.observation_id,
            prior_raw_response_sha256=prior.raw_response_sha256,
            observed_at=observed_at,
            finality_state=BillingFinalityState.INVOICE_VERIFIED,
            invoice_verification_id=verification_id,
        )
        verified = RunpodBillingBucketObservation.model_validate(verified_payload)
        # A2 (N2R4-2): the verified revision carries EXPLICIT zero-delta
        # allocations with deterministic ids — every 451047 key the inner
        # reconciliation may touch is plannable by verify_invoice_period's
        # up-front plan, and nothing new is acquired below held rank-7 locks.
        prior_allocation_rows_full = tx.fetchall(
            "SELECT payload FROM runpod_billing_allocations WHERE bucket_observation_id=%s",
            (prior.observation_id,),
        )
        prior_allocations = [
            RunpodBillingAllocation.model_validate(item["payload"])
            for item in prior_allocation_rows_full
        ]
        verified_allocations = [
            RunpodBillingAllocation(
                allocation_id=uuid5(
                    NAMESPACE_URL,
                    f"runpod-period-alloc:{evidence_id}:"
                    f"{verified.bucket_identity_sha256}:{allocation.component}:"
                    f"{allocation.owner_id}",
                ),
                bucket_identity_sha256=verified.bucket_identity_sha256,
                bucket_observation_id=verified.observation_id,
                bucket_revision=verified.revision,
                component=allocation.component,
                owner_kind=allocation.owner_kind,
                owner_id=allocation.owner_id,
                allocation_basis=allocation.allocation_basis,
                delta_micro_usd=0,
                allocated_at=observed_at,
            )
            for allocation in prior_allocations
        ]
        if self.budget_service is not None:
            # A2R-14: matched evidence FINALIZES the budget accrual of any prior
            # allocation a billing-only ingest recorded but never posted (the
            # posting table is the exactly-once guard; the verified revision's
            # own zero-delta allocations stay evidence-only). The reconcile
            # rides the caller's plan (451047 on the prior allocation id) and
            # the pre-locked 7b blocks — real, non-zero charge posting DURING
            # verification, under the same serialization.
            for allocation in prior_allocations:
                if allocation.delta_micro_usd <= 0 or allocation.owner_kind != "EPISODE":
                    continue
                posted = tx.fetchone(
                    "SELECT 1 FROM runpod_billing_budget_postings WHERE allocation_id=%s",
                    (allocation.allocation_id,),
                )
                if posted is None:
                    self.budget_service.reconcile_provider_allocation_in_transaction(
                        tx, prior, allocation
                    )
        query = RunpodBillingQueryObservation(
            query_id=verified.query_id,
            provider_account_ref=provider_account_ref,
            requested_window_start=period[0],
            requested_window_end=period[1],
            provider_resolved_window_start=period[0],
            provider_resolved_window_end=period[1],
            bucket_size_seconds=verified.bucket_size_seconds,
            raw_response_sha256=sha256_hex(
                f"runpod-period-evidence:{evidence_sha256}:{row['bucket_identity_sha256']}".encode()
            ),
            observed_at=observed_at,
            result_state=BillingQueryState.BUCKETS,
            bucket_observation_ids=[verified.observation_id],
        )
        self._ingest_in_transaction(
            tx, query, [verified], [], verified_allocations, verified_finality=True
        )
        verification = BillingInvoiceVerification(
            verification_id=verification_id,
            provider_account_ref=provider_account_ref,
            bucket_identity_sha256=verified.bucket_identity_sha256,
            bucket_observation_id=verified.observation_id,
            bucket_revision=verified.revision,
            evidence_source=source,  # type: ignore[arg-type]
            evidence_sha256=evidence_sha256,
            evidence_observed_at=observed_at,
            verified_at=observed_at,
            currency="USD",
            amount_micro_usd=verified.total_amount_micro_usd,
            result=BillingVerificationResult.MATCHED,
        )
        validate_billing_invoice_verification(verified, verification)
        tx.execute(
            "INSERT INTO runpod_billing_invoice_verifications (verification_id,bucket_observation_id,bucket_identity_sha256,evidence_sha256,verified_at,result,payload) VALUES (%s,%s,%s,%s,%s,%s,%s)",
            (
                verification.verification_id,
                verified.observation_id,
                verified.bucket_identity_sha256,
                verification.evidence_sha256,
                verification.verified_at,
                verification.result.value,
                jsonb(verification),
            ),
        )
        if self.budget_service is not None:
            self.budget_service.record_provider_invoice_verification_in_transaction(
                tx, verified, verification
            )

    def resolve_podless_create(
        self,
        lease_id: UUID,
        *,
        actor_ref: str,
        reason: str,
        evidence_sha256: str,
        now: datetime | None = None,
    ) -> None:
        """T045-FIX A-S1: the audited operator resolution for a sent-but-podless create.

        The operator attests that the provider console shows no Pod and no charge for
        the owned name and period. The attestation (actor, reason, evidence sha,
        instant) is durable and one-per-lease; it posts the deterministic BILLED 0
        SETTLEMENT, which releases the hold's remainder. Refused once a Pod is
        attached (the stray-adoption path owns that case) and for an empty actor or
        reason. A later-appearing Pod cannot double-settle: the receipt key is stable
        and later provider cost arrives as REOPENED adjustments. ``now`` stamps the
        attestation (the wall clock by default; tests pin it to their fixture world).

        T031 H-2 §6.1: this wrapper takes the shared lock order - account and
        categories BEFORE the billing advisory lock and the L rows. Callers
        already inside a full-order benchmark transaction (locks 1-5 held) call
        ``resolve_podless_create_in_tx`` instead.
        """

        def wrapper(tx: Tx) -> None:
            from microdrama.budget.ledger import lock_account, lock_categories

            account_id = tx.fetchval(
                "SELECT r.account_id FROM pod_leases l JOIN reservations r "
                "ON r.id=l.reservation_id WHERE l.id=%s",
                (lease_id,),
            )
            if account_id is not None:
                lock_account(tx, account_id)
                lock_categories(tx, account_id)
            self.resolve_podless_create_in_tx(
                tx,
                lease_id,
                actor_ref=actor_ref,
                reason=reason,
                evidence_sha256=evidence_sha256,
                now=now,
            )

        self.db.run_in_transaction(wrapper)

    def resolve_podless_create_in_tx(
        self,
        tx: Tx,
        lease_id: UUID,
        *,
        actor_ref: str,
        reason: str,
        evidence_sha256: str,
        now: datetime | None = None,
    ) -> None:
        """The §6.1 in-transaction core; the caller holds locks 1-5 already."""
        if not str(actor_ref or "").strip():
            raise SchemaInvalid("a podless-create resolution requires an actor")
        if not str(reason or "").strip():
            raise SchemaInvalid("a podless-create resolution requires a reason")
        if not (
            isinstance(evidence_sha256, str)
            and len(evidence_sha256) == 64
            and all(c in "0123456789abcdef" for c in evidence_sha256)
        ):
            raise SchemaInvalid("a podless-create resolution requires a sha256 evidence hash")
        # T045-FIX RR-N1: the budget service is required BEFORE anything is written - a
        # budget-less repository refuses without leaving a durable resolution behind,
        # and the resolution and its BILLED 0 settlement commit in ONE transaction.
        if self.budget_service is None:
            raise Conflict(
                "a podless-create resolution requires the budget service to post the "
                "BILLED 0 settlement"
            )
        stamped_now = now or datetime.now(UTC)
        tx.fetchval("SELECT pg_advisory_xact_lock(hashtextextended(%s, 451051))", (str(lease_id),))
        lease = tx.fetchone("SELECT * FROM pod_leases WHERE id = %s FOR UPDATE", (lease_id,))
        if lease is None:
            raise NotFound("pod lease not found", lease_id=str(lease_id))
        if lease["pod_id"] is not None:
            raise Conflict(
                "the lease has a Pod attached; the stray-adoption path applies",
                lease_id=str(lease_id),
                pod_id=lease["pod_id"],
            )
        if lease["create_requested_at"] is None:
            raise Conflict(
                "no create was ever sent for this lease; the hold releases on that "
                "proof without a resolution",
                lease_id=str(lease_id),
            )
        existing = tx.fetchone(
            "SELECT resolved_at FROM runpod_podless_create_resolutions WHERE lease_id=%s",
            (lease_id,),
        )
        # The settlement receipt is byte-identical on a replay: its observed_at is
        # the stored resolution instant, so record_usage_in_transaction replays as
        # a no-op instead of an IdempotencyConflict.
        observed_at = existing["resolved_at"] if existing is not None else stamped_now
        if existing is None:
            tx.execute(
                "INSERT INTO runpod_podless_create_resolutions (resolution_id, lease_id, "
                "actor_ref, reason, evidence_sha256, resolved_at) VALUES (%s,%s,%s,%s,%s,%s)",
                (
                    uuid5(NAMESPACE_URL, f"runpod-podless-resolve:{lease_id}"),
                    lease_id,
                    actor_ref.strip(),
                    reason.strip(),
                    evidence_sha256,
                    stamped_now,
                ),
            )
            if lease["compute_window_end_at"] is None:
                # Bound the window at the resolution instant; nothing else ends it.
                # T045-FIX RR-N1: through update_with_revision, like every lease write.
                update_with_revision(
                    tx,
                    "pod_leases",
                    lease_id,
                    lease["revision"],
                    {"compute_window_end_at": stamped_now},
                    now=stamped_now,
                )
            append_event(
                tx,
                aggregate_type="pod_lease",
                aggregate_id=lease_id,
                event_type="billing.podless_create_resolved",
                payload={
                    "actor_ref": actor_ref.strip(),
                    "reason": reason.strip(),
                    "evidence_sha256": evidence_sha256,
                },
                correlation_id=lease_id,
                occurred_at=stamped_now,
            )
        # The BILLED 0 settlement posts in the SAME transaction as the resolution
        # (T045-FIX RR-N1); on replay the receipt id makes it a no-op.
        receipt = UsageReceipt(
            receipt_id=uuid5(NAMESPACE_URL, f"runpod-podless-resolve:{lease_id}"),
            provider="runpod",
            provider_receipt_id=f"podlease-podless:{lease_id}",
            kind=ReceiptKind.SETTLEMENT,
            cost_basis=CostBasis.BILLED,
            reservation_id=lease["reservation_id"],
            episode_id=None,
            season_id=None,
            category=BudgetCategory.GPU_GENERATION,
            amount_micro_usd=0,
            currency="USD",
            units=0,
            unit=PriceUnit.GPU_SECOND,
            interval_start=None,
            interval_end=None,
            observed_at=observed_at,
            provenance=Provenance.LIVE_PROVIDER,
        )
        self.budget_service.record_usage_in_transaction(tx, receipt)

    @staticmethod
    def matched_invoice_periods(
        tx: Tx, lease: Any, window_start: datetime, coverage_end: datetime
    ) -> list[Any]:
        """MATCHED/MATCHED_ZERO period evidence overlapping the lease's coverage."""
        account_ref = lease["provider_account_ref"]
        return tx.fetchall(
            "SELECT * FROM runpod_billing_period_evidence WHERE pod_id=%s "
            "AND (%s::text IS NULL OR provider_account_ref=%s) AND period_start < %s "
            "AND period_end > %s AND outcome IN ('MATCHED','MATCHED_ZERO') "
            "AND NOT EXISTS (SELECT 1 FROM runpod_billing_period_evidence s "
            "WHERE s.supersedes_evidence_id = runpod_billing_period_evidence.period_evidence_id) "
            "ORDER BY period_start, period_end",
            (lease["pod_id"], account_ref, account_ref, coverage_end, window_start),
        )

    @staticmethod
    def derive_allocations(
        tx: Tx,
        bucket: RunpodBillingBucketObservation,
        prior: RunpodBillingBucketObservation | None = None,
    ) -> list[RunpodBillingAllocation]:
        """Build signed revision deltas from durable lease windows and storage ownership.

        T045 R1 (G1): Runpod reports no usage intervals, so lease episodes come from
        ``pod_leases`` compute windows. The GPU/CPU denominator is the Pod's existence
        seconds inside the bucket - from the chain root's ``create_requested_at`` to the
        last lease's verified stop or terminate - never the bucket length: a partly used
        hour is allocated to the episodes that existed in it. Existence covered by no
        lease goes to the root lease's episode, or to the recovery pool when the Pod has
        no root lease. Disk is allocated by storage-ownership seconds; existence the
        ownership rows do not cover is recovery, never a neighbouring episode.
        """
        start, end = bucket.bucket_start, bucket.bucket_end
        # T045-FIX B-N1: exact integer seconds - never the float seconds form.
        duration = max(1, (end - start) // timedelta(seconds=1))
        leases = tx.fetchall(
            "SELECT id, owner_episode_id::text AS owner, transferred_from, "
            "COALESCE(compute_window_start_at, create_requested_at, created_at) AS window_start, "
            "COALESCE(compute_window_end_at, stop_verified_at, terminate_verified_at) AS window_end "
            "FROM pod_leases WHERE provider='runpod' AND pod_id=%s ORDER BY created_at",
            (bucket.pod_id,),
        )
        root = next((row for row in leases if row["transferred_from"] is None), None)

        def clip(window_start: datetime, window_end: datetime | None) -> tuple[datetime, datetime]:
            return max(start, window_start), min(end, window_end or end)

        gpu_cpu_weights: dict[str, int] = {}
        existence: tuple[datetime, datetime] | None = None
        if leases:
            # The chain exists from the root's create request (the earliest lease window
            # when no root is recorded) until the last lease's verified stop or
            # terminate; while that is still unknown, the bucket end is the
            # conservative bound.
            chain_start = (
                root["window_start"] if root is not None else min(r["window_start"] for r in leases)
            )
            lo, hi = clip(chain_start, max((row["window_end"] or end) for row in leases))
            if hi > lo:
                existence = (lo, hi)
        if existence is not None:
            for row in leases:
                lo, hi = clip(row["window_start"], row["window_end"])
                if hi > lo:
                    seconds = _ceil_seconds(hi - lo)
                    gpu_cpu_weights[row["owner"]] = gpu_cpu_weights.get(row["owner"], 0) + seconds
            covered = sum(gpu_cpu_weights.values())
            existence_seconds = _ceil_seconds(existence[1] - existence[0])
            if covered < existence_seconds:
                # Existence covered by no lease belongs to the root lease's episode,
                # or to the recovery pool when the Pod has no root lease.
                uncovered = existence_seconds - covered
                if root is not None:
                    gpu_cpu_weights[root["owner"]] = (
                        gpu_cpu_weights.get(root["owner"], 0) + uncovered
                    )
                else:
                    gpu_cpu_weights["recovery_pool"] = uncovered
        if not gpu_cpu_weights:
            # No recorded existence at all: a non-zero bucket is 100% recovery.
            gpu_cpu_weights = {"recovery_pool": duration}

        disk_owners = tx.fetchall(
            "SELECT owner_episode_id::text AS owner, "
            "CEIL(EXTRACT(EPOCH FROM LEAST(COALESCE(valid_until,%s),%s)"
            "-GREATEST(valid_from,%s)))::bigint AS seconds "
            "FROM pod_storage_ownership WHERE provider='runpod' AND pod_id=%s "
            "AND valid_from<%s AND COALESCE(valid_until,%s)>%s",
            # 5 is ``valid_from < end`` and 6 is ``COALESCE(valid_until, end) > start``:
            # an open row (valid_until NULL) extends to the bucket end and stays
            # eligible — the pre-T045 binding excluded exactly those rows. CEIL so a
            # sub-second ownership (a canary that lived seconds) still counts as one
            # second of owner weight instead of vanishing to a zero-weight row.
            (end, end, start, bucket.pod_id, end, end, start),
        )
        disk_weights: dict[str, int] = {}
        for row in disk_owners:
            seconds = max(0, int(row["seconds"]))
            if seconds > 0:
                # A zero-second ownership row carries no weight: a zero-weight owner
                # must not swallow the component as a zero delta — uncovered disk is
                # recovery, and conservation holds.
                disk_weights[row["owner"]] = disk_weights.get(row["owner"], 0) + seconds
        if existence is not None:
            disk_covered = sum(disk_weights.values())
            if disk_covered < existence_seconds:
                disk_weights["recovery_pool"] = (
                    disk_weights.get("recovery_pool", 0) + existence_seconds - disk_covered
                )
        if not disk_weights:
            disk_weights = {"recovery_pool": duration}

        created = datetime.now(UTC)
        fields = {
            BillingComponent.GPU: "gpu_amount_micro_usd",
            BillingComponent.CPU: "cpu_amount_micro_usd",
            BillingComponent.DISK: "disk_amount_micro_usd",
        }
        prior_amounts = {
            BillingComponent.GPU: prior.gpu_amount_micro_usd if prior else 0,
            BillingComponent.CPU: prior.cpu_amount_micro_usd if prior else 0,
            BillingComponent.DISK: prior.disk_amount_micro_usd if prior else 0,
        }
        output: list[RunpodBillingAllocation] = []
        for component, field in fields.items():
            weights = disk_weights if component is BillingComponent.DISK else gpu_cpu_weights
            basis = (
                BillingAllocationBasis.STORAGE_OWNER
                if component is BillingComponent.DISK
                else BillingAllocationBasis.MEASURED_OVERLAP
            )
            delta = int(getattr(bucket, field)) - prior_amounts[component]
            shares = largest_remainder(delta, sorted(weights.items()))
            for owner, amount in shares.items():
                recovery = owner == "recovery_pool"
                output.append(
                    RunpodBillingAllocation(
                        allocation_id=uuid4(),
                        bucket_identity_sha256=bucket.bucket_identity_sha256,
                        bucket_observation_id=bucket.observation_id,
                        bucket_revision=bucket.revision,
                        component=component,
                        owner_kind="RECOVERY" if recovery else "EPISODE",
                        owner_id="recovery_pool" if recovery else owner,
                        allocation_basis=BillingAllocationBasis.UNCOVERED if recovery else basis,
                        delta_micro_usd=amount,
                        allocated_at=created,
                    )
                )
        return output


def _lease_readiness_in_transaction(tx: Tx, lease: Any) -> LeaseBillingReadiness:
    """R7 readiness for one lease row, inside a caller-owned read transaction."""
    lease_id = lease["id"]
    resolved_podless = tx.fetchval(
        "SELECT 1 FROM runpod_podless_create_resolutions "
        "WHERE lease_id=%s AND contradicted_at IS NULL",
        (lease_id,),
    )
    if resolved_podless is not None:
        # T045-FIX A-S1: the audited operator resolution is the durable proof that no
        # Pod and no charge exist for this sent create; the lease is BILLED at 0.
        # T045-FIX RR-S4: a Pod the janitor adopted after the resolution contradicts
        # it - from then on readiness is computed from the Pod's own billing below,
        # never BILLED 0 from the resolution.
        return LeaseBillingReadiness(lease_id, "BILLED", None, billed_micro_usd=0)
    if lease["pod_id"] is None and lease["create_requested_at"] is not None:
        # T045-FIX A-S1: a create was sent and no Pod was ever attached. A closed
        # window alone is not proof that nothing was charged — only the audited
        # resolution (or a stray adoption, which attaches the Pod) can make this
        # lease final.
        return LeaseBillingReadiness(
            lease_id,
            "PENDING_PROVIDER_FINALITY",
            lease["compute_window_end_at"] or lease["updated_at"],
        )
    pending_since = lease["compute_window_end_at"] or lease["updated_at"]
    window_start = lease["compute_window_start_at"] or lease["create_requested_at"]
    if window_start is None and lease["pod_id"] is None:
        # Nothing was ever sent for this lease: no compute window, nothing to bill.
        return LeaseBillingReadiness(lease_id, "BILLED", None, billed_micro_usd=0)
    if window_start is None:
        # T045-FIX A-S4: a Pod is attached but no window start is recorded — the
        # provider owns when compute began, and that is not yet final.
        return LeaseBillingReadiness(lease_id, "PENDING_PROVIDER_FINALITY", pending_since)
    if lease["compute_window_end_at"] is None:
        return LeaseBillingReadiness(lease_id, "PENDING_PROVIDER_FINALITY", pending_since)
    window_end = lease["compute_window_end_at"]

    storage_rows = tx.fetchall(
        "SELECT valid_until FROM pod_storage_ownership WHERE provider=%s AND pod_id=%s "
        "AND owner_episode_id=%s",
        (lease["provider"], lease["pod_id"], lease["owner_episode_id"]),
    )
    storage_end = window_end
    for row in storage_rows:
        end = row["valid_until"] or lease["terminate_verified_at"]
        if end is None:
            # Storage is still owned with no verified terminate: the window is open.
            return LeaseBillingReadiness(lease_id, "PENDING_PROVIDER_FINALITY", pending_since)
        storage_end = max(storage_end, end)
    coverage_end = max(window_end, storage_end)

    buckets = tx.fetchall(
        "SELECT DISTINCT ON (bucket_identity_sha256) observation_id, bucket_start, "
        "bucket_end, total_amount_micro_usd, finality_state, revision, observed_at "
        "FROM runpod_billing_buckets WHERE pod_id=%s "
        "AND (%s::text IS NULL OR provider_account_ref=%s) AND bucket_start < %s "
        "AND bucket_end > %s ORDER BY bucket_identity_sha256, revision DESC",
        (
            lease["pod_id"],
            lease["provider_account_ref"],
            lease["provider_account_ref"],
            coverage_end,
            window_start,
        ),
    )
    if any(row["finality_state"] == "DISPUTED" for row in buckets):
        return LeaseBillingReadiness(lease_id, "DISPUTED", pending_since)
    mismatched_open = tx.fetchone(
        "SELECT period_evidence_id FROM runpod_billing_period_evidence WHERE pod_id=%s "
        "AND (%s::text IS NULL OR provider_account_ref=%s) AND outcome='MISMATCHED' "
        "AND period_start < %s AND period_end > %s AND NOT EXISTS ("
        "SELECT 1 FROM runpod_billing_period_evidence newer WHERE newer.pod_id=%s "
        "AND newer.supersedes_evidence_id = runpod_billing_period_evidence.period_evidence_id)",
        (
            lease["pod_id"],
            lease["provider_account_ref"],
            lease["provider_account_ref"],
            coverage_end,
            window_start,
            lease["pod_id"],
        ),
    )
    if mismatched_open is not None:
        return LeaseBillingReadiness(lease_id, "DISPUTED", pending_since)
    unresolved_recovery = tx.fetchval(
        "SELECT EXISTS (SELECT 1 FROM runpod_billing_allocations a "
        "JOIN runpod_billing_buckets b ON b.observation_id=a.bucket_observation_id "
        "LEFT JOIN runpod_billing_recovery_resolutions r USING (allocation_id) "
        "WHERE b.pod_id=%s AND a.owner_kind='RECOVERY' AND a.delta_micro_usd>0 "
        "AND r.allocation_id IS NULL)",
        (lease["pod_id"],),
    )
    if unresolved_recovery:
        return LeaseBillingReadiness(lease_id, "RECOVERY_REQUIRED", pending_since)

    posted_gpu = lambda: int(  # noqa: E731 - local readability
        tx.fetchval(
            "SELECT COALESCE(SUM(amount_micro_usd),0)::bigint FROM charges "
            "WHERE reservation_id=%s AND category='GPU_GENERATION' "
            "AND kind IN ('ACCRUAL','ADJUSTMENT')",
            (lease["reservation_id"],),
        )
        or 0
    )
    # REOPENED is derived: a settled lease whose covering evidence moved again. The
    # revision's positive delta posts an ADJUSTMENT on the closed reservation; the
    # state stays BILLED because the settlement already released the remainder.
    reservation_state = tx.fetchval(
        "SELECT state FROM reservations WHERE id=%s", (lease["reservation_id"],)
    )
    if reservation_state == "SETTLED":
        settled_at = tx.fetchval(
            "SELECT created_at FROM charges WHERE reservation_id=%s "
            "AND kind='SETTLEMENT' ORDER BY created_at DESC LIMIT 1",
            (lease["reservation_id"],),
        )
        if settled_at is not None:
            newer_revision = tx.fetchval(
                "SELECT EXISTS (SELECT 1 FROM runpod_billing_buckets b "
                "WHERE b.pod_id=%s AND b.observed_at > %s AND b.bucket_start < %s "
                "AND b.bucket_end > %s)",
                (lease["pod_id"], settled_at, coverage_end, window_start),
            )
            later_adjustment = tx.fetchval(
                "SELECT EXISTS (SELECT 1 FROM charges WHERE reservation_id=%s "
                "AND kind='ADJUSTMENT' AND created_at > %s)",
                (lease["reservation_id"], settled_at),
            )
            if newer_revision or later_adjustment:
                return LeaseBillingReadiness(
                    lease_id, "BILLED", None, billed_micro_usd=posted_gpu(), reopened=True
                )

    evidence = BillingRepository.matched_invoice_periods(tx, lease, window_start, coverage_end)
    cursor = window_start
    missing: list[tuple[datetime, datetime]] = []
    for row in sorted(evidence, key=lambda item: (item["period_start"], item["period_end"])):
        start = max(window_start, row["period_start"])
        end = min(coverage_end, row["period_end"])
        if end <= cursor:
            continue
        if start > cursor:
            missing.append((cursor, start))
        cursor = max(cursor, end)
    if cursor < coverage_end:
        missing.append((cursor, coverage_end))
    all_verified = all(row["finality_state"] == "INVOICE_VERIFIED" for row in buckets)
    if not missing and all_verified:
        return LeaseBillingReadiness(
            lease_id, "BILLED", None, billed_micro_usd=posted_gpu(), reopened=False
        )
    # Buckets missing or unverified: awaiting an invoice when the missing time has
    # already been queried past the settle lag, pending provider finality otherwise.
    for gap_start, gap_end in missing:
        # T045-FIX A-N3 (readiness side): the gap query must be Pod-scoped like the
        # verification covering query — another Pod's response is not this lease's
        # coverage. Conservative: an unscoped-looking query leaves the lease pending.
        queried = tx.fetchval(
            "SELECT EXISTS (SELECT 1 FROM runpod_billing_queries q WHERE "
            "(%s::text IS NULL OR q.provider_account_ref=%s) "
            "AND q.result_state IN ('BUCKETS','EMPTY') "
            "AND (q.payload->>'requested_window_start')::timestamptz <= %s "
            "AND (q.payload->>'requested_window_end')::timestamptz >= %s "
            "AND q.observed_at >= %s "
            "AND (q.result_state = 'EMPTY' OR ("
            "EXISTS (SELECT 1 FROM runpod_billing_buckets b WHERE b.query_id=q.query_id "
            "AND b.pod_id=%s) "
            "AND NOT EXISTS (SELECT 1 FROM runpod_billing_buckets b WHERE b.query_id=q.query_id "
            "AND b.pod_id<>%s))))",
            (
                lease["provider_account_ref"],
                lease["provider_account_ref"],
                gap_start,
                gap_end,
                gap_end + DEFAULT_SETTLE_LAG,
                lease["pod_id"],
                lease["pod_id"],
            ),
        )
        if not queried:
            return LeaseBillingReadiness(
                lease_id,
                "PENDING_PROVIDER_FINALITY",
                pending_since,
                missing_windows=tuple(missing),
            )
    return LeaseBillingReadiness(
        lease_id, "AWAITING_INVOICE", pending_since, missing_windows=tuple(missing)
    )


def lease_billing_readiness(db: Database, lease_id: UUID) -> LeaseBillingReadiness:
    """Readiness for one lease (R7). Read-only; never a spend-release side effect."""
    with db.transaction(readonly=True) as tx:
        lease = tx.fetchone("SELECT * FROM pod_leases WHERE id=%s", (lease_id,))
        if lease is None:
            raise NotFound("pod lease not found", lease_id=str(lease_id))
        return _lease_readiness_in_transaction(tx, lease)


def settle_billed_lease(db: Database, budget: Any, *, lease_id: UUID, context: str) -> int:
    """Post the deterministic BILLED settlement for a final lease (R7).

    The amount is the sum of GPU ACCRUAL + ADJUSTMENT postings on the lease's
    reservation — no new money; it may be 0. The ledger's SETTLEMENT releases exactly
    the unused remainder (including from an EXPIRED reservation). A replay is a no-op.
    Any posted-versus-invoice overstatement is stored as evidence.

    T045-FIX A-S3: readiness, the posted sum and the SETTLEMENT are computed and
    posted in ONE transaction that holds the reservation row lock (and the account
    lock, in the ledger's own order), so a concurrent ADJUSTMENT either lands before
    the read (included in the settled total) or after the post (added to settled) — a
    stale SETTLEMENT that silently drops it is impossible.
    """
    with db.transaction() as tx:
        lease = tx.fetchone("SELECT * FROM pod_leases WHERE id=%s", (lease_id,))
        if lease is None:
            raise NotFound("pod lease not found", lease_id=str(lease_id))
        # Hold the reservation row for the whole decision: lock in the ledger's order
        # (account first) so this does not invert against concurrent usage posts.
        account_id = tx.fetchval(
            "SELECT account_id FROM reservations WHERE id=%s", (lease["reservation_id"],)
        )
        if account_id is None:
            raise NotFound(
                "lease reservation not found", reservation_id=str(lease["reservation_id"])
            )
        # A2 (C3 fix, §8.2): the full §6-#7 chain (mutex → SEASON → child →
        # step → categories) precedes the reservation row, so this transaction
        # and the record_usage post below share one conforming order — the
        # helper's inner acquisitions become re-entrant no-ops. A no-op chain
        # prefix for V1 seasons (no mutex row, no step).
        from microdrama.budget.ledger import (
            PRODUCTION_STEP_KEYS,
            lock_account,
            lock_budget_hierarchy,
            lock_categories,
            lock_envelope,
            lock_step,
        )

        lock_budget_hierarchy(tx, account_id)
        settle_account = lock_account(tx, account_id)
        step_hint = tx.fetchval(
            "SELECT step_key FROM reservations WHERE id = %s", (lease["reservation_id"],)
        )
        settle_step = lock_step(tx, settle_account.season_id, step_hint) if step_hint else None
        if settle_step is not None and settle_step.step_key in PRODUCTION_STEP_KEYS:
            lock_envelope(tx, settle_account.season_id)
        lock_categories(tx, account_id)
        tx.execute("SELECT 1 FROM reservations WHERE id=%s FOR UPDATE", (lease["reservation_id"],))
        settled_state = tx.fetchone(
            "SELECT state, settled_micro_usd FROM reservations WHERE id=%s",
            (lease["reservation_id"],),
        )
        if settled_state["state"] in ("SETTLED", "RELEASED"):
            # One final amount per reservation — the ledger's own invariant. The
            # invoice path, a replayed sweep or a podless-create resolution already
            # posted it (A-S1); this sweep reports that outcome, never a second final.
            return int(settled_state["settled_micro_usd"] or 0)
        readiness = _lease_readiness_in_transaction(tx, lease)
        if readiness.state != "BILLED":
            raise Conflict(
                "lease billing is not final; the hold stays",
                lease_id=str(lease_id),
                state=readiness.state,
            )
        total = readiness.billed_micro_usd or 0
        # T045-FIX A-S5: the overstatement evidence is Pod-level — the sum of the
        # distinct non-superseded MATCHED/MATCHED_ZERO periods against the total
        # posted for ALL leases of this Pod (a transferred chain shares the bill).
        # Evidence only; no money moves.
        invoice_sum = 0
        seen_periods: set[UUID] = set()
        pod_leases = tx.fetchall(
            "SELECT * FROM pod_leases WHERE provider='runpod' AND pod_id=%s ORDER BY created_at",
            (lease["pod_id"],),
        )
        if pod_leases:
            for pod_lease in pod_leases:
                for row in BillingRepository.matched_invoice_periods(
                    tx,
                    pod_lease,
                    pod_lease["compute_window_start_at"] or pod_lease["create_requested_at"],
                    pod_lease["compute_window_end_at"],
                ):
                    if row["period_evidence_id"] not in seen_periods:
                        seen_periods.add(row["period_evidence_id"])
                        invoice_sum += int(row["amount_micro_usd"])
            pod_posted = int(
                tx.fetchval(
                    "SELECT COALESCE(SUM(c.amount_micro_usd),0)::bigint FROM charges c "
                    "JOIN pod_leases l ON l.reservation_id = c.reservation_id "
                    "WHERE l.provider='runpod' AND l.pod_id=%s "
                    "AND c.category='GPU_GENERATION' AND c.kind IN ('ACCRUAL','ADJUSTMENT')",
                    (lease["pod_id"],),
                )
                or 0
            )
        else:  # a podless resolution: nothing was ever posted or invoiced
            pod_posted = 0
        receipt = UsageReceipt(
            receipt_id=uuid5(NAMESPACE_URL, f"runpod-billed-settle:{lease_id}"),
            provider=lease["provider"],
            provider_receipt_id=f"podlease-billed:{lease_id}",
            kind=ReceiptKind.SETTLEMENT,
            cost_basis=CostBasis.BILLED,
            reservation_id=lease["reservation_id"],
            episode_id=lease["owner_episode_id"],
            season_id=None,
            category=BudgetCategory.GPU_GENERATION,
            amount_micro_usd=total,
            currency="USD",
            units=0,
            unit=PriceUnit.GPU_SECOND,
            interval_start=None,
            interval_end=None,
            observed_at=lease["updated_at"],
            provenance=Provenance.LIVE_PROVIDER,
            step_key=step_hint,  # A2R-2: linked — the reservation's immutable step
        )
        result = budget.record_usage_in_transaction(tx, receipt)
        if not result.replayed and pod_posted > invoice_sum:
            append_event(
                tx,
                aggregate_type="pod_lease",
                aggregate_id=lease_id,
                event_type="billing.overstatement_recorded",
                payload={
                    "posted_micro_usd": pod_posted,
                    "invoice_micro_usd": invoice_sum,
                    "overstatement_micro_usd": pod_posted - invoice_sum,
                    "context": context,
                    "scope": "pod",
                },
                correlation_id=lease_id,
                occurred_at=datetime.now(UTC),
            )
    return total


def raw_body_sha256(body: bytes) -> str:
    return hashlib.sha256(body).hexdigest()

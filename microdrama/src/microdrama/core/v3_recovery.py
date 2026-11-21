"""The A3 §4.1 cancelled-operation recovery: discovery, the durable completion
predicate and the pass that drives the authorised settlement arms.

Discovery is **V3-only** (``track IS NOT NULL``) and independent of routing and of
A0's in-flight-only candidate scan (N3R2-4/N3R4-1): a CANCELLED job with
operations that are unresolved (PENDING_SUBMIT / SUBMITTED / RUNNING / UNKNOWN)
**or terminal with an incomplete aftermath** — evidence missing for an uninstalled
result, settlement incomplete, ``outcome.settled_after_cancel`` not recorded — a
stale NEEDS_RECONCILIATION job with the same incompletions (routed in before
RESUME/admission, N3R3-1), and **a recovery-closed job whose accounting item
survived the closure** (A3R-4): a quarantined SUCCEEDED or reconciled FAILED
resolution with an operation whose settlement is still incomplete — the durable
aftermath item that keeps ``resolve_reconciliation``'s closure accountable — and
(C1/#472) an ORDINARY FAILED job with the same incompletions, so a terminal
failure's still-held reservation always has a settling path. This
closes the crash case an in-flight-only scan can never see again: a worker dying
right after the result transaction commits a terminal operation on a job that can
never be re-claimed. The durable completion predicate is defined on the operation
row itself and the pass retries it idempotently.

Permission (N3-3): every arm here is observation/settlement only — it records
legal results, preserves evidence and settles accounting; it never creates,
rearms or submits work, never installs content, never enqueues continuations.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Any
from uuid import UUID

from microdrama.persistence.db import Database, Tx

_IN_FLIGHT = ("PENDING_SUBMIT", "SUBMITTED", "RUNNING", "UNKNOWN")

#: A3R-4: the job populations the paid arm serves — CANCELLED (§4.1's original
#: arm), stale/cancelled-scope NEEDS_RECONCILIATION (routed in before RESUME),
#: the recovery-closed SUCCEEDED(quarantined)/FAILED(reconciled) jobs whose
#: accounting item survived the closure, and (C1/#472) ORDINARY FAILED jobs,
#: whose still-held reservation settles through the same arm.
_PAID_ARM_STATUSES = frozenset({"CANCELLED", "NEEDS_RECONCILIATION", "SUCCEEDED", "FAILED"})


@dataclass(frozen=True)
class RecoveryCandidate:
    """One (job, operation) the pass must settle or complete."""

    job_id: UUID
    operation_id: UUID
    job_status: str
    operation_kind: str
    operation_state: str
    unresolved: bool
    needs_evidence: bool
    needs_settlement: bool
    needs_job_aftermath: bool
    #: A3R-4: the ADVISORY plain-read scope classification of a
    #: NEEDS_RECONCILIATION candidate ('current' | 'stale' | 'cancelled' |
    #: 'future'); None for every other population. Routing only — the settlement
    #: arm re-validates authoritatively under the fence locks.
    scope_classification: str | None = None


def _plain_classification(tx: Tx, row: Any) -> str:
    """The advisory (plain-read, lock-free) classification used to ROUTE a
    NEEDS_RECONCILIATION candidate: 'cancelled', 'stale', 'future' (a fence value
    from the future — corruption, surfaced, never settled here) or 'current'.
    Staleness and cancellation are monotone, so a non-current plain read can
    never flip back; a current one may go stale right after, and the next pass
    then picks the job up."""
    from microdrama.core.v3_tracks import (
        current_revision,
        expected_revision_of,
        resolve_fence_scope,
        scope_cancelled,
    )

    scope = resolve_fence_scope(row)
    if scope is None:  # pragma: no cover - discovery is V3-only
        return "current"
    if scope_cancelled(tx, scope):
        return "cancelled"
    actual = current_revision(tx, scope)
    expected = expected_revision_of(row)
    if actual > expected:
        return "stale"
    if actual < expected:
        return "future"
    return "current"


def _operation_aftermath_complete(
    tx: Tx, row: Any, *, quarantine_evidence: bool = True
) -> tuple[bool, bool, bool]:
    """(needs_evidence, needs_settlement, needs_job_aftermath) for one terminal
    operation of a CANCELLED or stale NEEDS_RECONCILIATION V3 job — the durable
    completion predicate's per-operation part (N3R4-1: the two populations'
    predicates are defined separately). ``quarantine_evidence`` is False for an
    ordinary (non-reconciled) FAILED job (C1/#472): its terminal operations were
    closed by the normal finish path, so only an unsettled reservation (A3R-5's
    failed-with-usage hold) can still be open — the succeeded-result quarantine
    rule belongs to cancelled/stale scopes, where installation is the hazard."""
    needs_evidence = False
    if quarantine_evidence and row["op_state"] == "SUCCEEDED":
        # a succeeded result on a cancelled/stale scope must never install: its
        # quarantine evidence row must exist
        evidence = tx.fetchval(
            "SELECT id FROM stale_artifacts WHERE job_id = %s AND operation_id = %s",
            (row["job_id"], row["operation_id"]),
        )
        needs_evidence = evidence is None
    needs_settlement = False
    if row["reservation_id"] is not None:
        reservation_state = tx.fetchval(
            "SELECT state FROM reservations WHERE id = %s", (row["reservation_id"],)
        )
        # A3R-5: required accounting is derived from the RESERVATION and the
        # persisted result evidence, never from submitted_at — a legal
        # PENDING_SUBMIT→FAILED result (a lost submit acknowledgement followed
        # by authoritative failure evidence with usage) never sets that
        # timestamp, and its incurred cost stays accountable until the settler
        # closes the hold. ACTIVE (or EXPIRED-with-exposure) holds retain the
        # exposure; SETTLED/RELEASED are complete.
        needs_settlement = reservation_state in ("ACTIVE", "EXPIRED")
    outcome = row["job_outcome"] or {}
    needs_job_aftermath = row["job_status"] == "CANCELLED" and "settled_after_cancel" not in outcome
    return needs_evidence, needs_settlement, needs_job_aftermath


def discover_recovery_candidates(tx: Tx) -> list[RecoveryCandidate]:
    """The §4.1 discovery sweep (a plain read; the pass retries it idempotently).

    Selects CANCELLED V3 jobs with unresolved-or-incomplete operations,
    NEEDS_RECONCILIATION V3 jobs whose scope is cancelled or stale with the same
    operation incompletions (routed in before RESUME/admission, N3R3-1), and —
    A3R-4 — recovery-closed jobs (a quarantined SUCCEEDED or reconciled FAILED
    resolution) whose operations still have an incomplete aftermath, so the
    accounting item survives the closure. C1 (#472) adds the ORDINARY FAILED
    job: a terminal failure whose operation left an unsettled reservation (or an
    unresolved operation) is a settlement candidate too — the pass no longer
    skips ordinary failures, whose exposure would otherwise stay held with no
    path. V1 rows (``track IS NULL``) are never selected."""
    rows = tx.fetchall(
        "SELECT j.id AS job_id, j.status AS job_status, j.outcome AS job_outcome, "
        "j.track AS track, j.season_id AS season_id, j.episode_id AS episode_id, "
        "j.extension_id AS extension_id, j.input AS input, "
        "po.id AS operation_id, po.operation_kind AS operation_kind, "
        "po.state AS op_state, po.reservation_id AS reservation_id, po.submitted_at AS submitted_at "
        "FROM jobs j JOIN provider_operations po ON po.job_id = j.id "
        "WHERE j.track IS NOT NULL "
        "AND (j.status IN ('CANCELLED', 'NEEDS_RECONCILIATION') "
        "OR (j.status = 'SUCCEEDED' AND j.outcome @> '{\"quarantined\": true}'::jsonb) "
        "OR j.status = 'FAILED') "
        "ORDER BY j.id, po.id"
    )
    candidates: list[RecoveryCandidate] = []
    for row in rows:
        classification = (
            _plain_classification(tx, row) if row["job_status"] == "NEEDS_RECONCILIATION" else None
        )
        ordinary_failed = row["job_status"] == "FAILED" and not (
            (row["job_outcome"] or {}).get("reconciled")
        )
        unresolved = row["op_state"] in _IN_FLIGHT
        if not unresolved:
            (
                needs_evidence,
                needs_settlement,
                needs_job_aftermath,
            ) = _operation_aftermath_complete(tx, row, quarantine_evidence=not ordinary_failed)
            if not (needs_evidence or needs_settlement or needs_job_aftermath):
                continue
        else:
            needs_evidence = needs_settlement = False
            needs_job_aftermath = row["job_status"] == "CANCELLED" and (
                "settled_after_cancel" not in (row["job_outcome"] or {})
            )
        candidates.append(
            RecoveryCandidate(
                job_id=row["job_id"],
                operation_id=row["operation_id"],
                job_status=row["job_status"],
                operation_kind=row["operation_kind"],
                operation_state=row["op_state"],
                unresolved=unresolved,
                needs_evidence=needs_evidence,
                needs_settlement=needs_settlement,
                needs_job_aftermath=needs_job_aftermath,
                scope_classification=classification,
            )
        )
    return candidates


def run_recovery_pass(
    db: Database,
    *,
    jobs: Any,
    clock: Any,
    llm_client: Any = None,
    llm_settle: Callable[..., str] | None = None,
    paid_probe: Callable[[RecoveryCandidate], Any] | None = None,
    paid_settler: Callable[[RecoveryCandidate], None] | None = None,
    actor: Any = None,
    now: datetime | None = None,
) -> list[str]:
    """One §4.1 pass: discover, then settle each candidate through its arm.

    - ``llm.subscription`` operations settle through ``settle_under_recovery``
      (``llm_settle``; the pass fetches the gateway record outside every
      transaction when ``llm_client`` is given, else the caller-supplied
      ``llm_settle`` fetches its own).
    - paid kinds settle through ``JobService.settle_cancelled_operations`` over
      the evidence ``paid_probe`` returns (``ProviderOperationResult`` | None —
      None leaves the operation untouched: UNKNOWN without recoverable external
      evidence stays UNKNOWN for the operator, exposure held), with
      ``paid_settler`` posting money AFTER the settlement transaction commits
      (LO-2 keeps the 6b advisories ahead of any 6c lock). A3R-4 + C1 (#472):
      the arm serves CANCELLED, stale/cancelled-scope NEEDS_RECONCILIATION,
      recovery-closed and ORDINARY FAILED jobs (a terminal failure's unsettled
      reservation settles; the job STAYS FAILED); a CURRENT NEEDS_RECONCILIATION
      job is left for the operator's RESUME
      (A0), never probed here. The settler is idempotent (canonical receipts)
      and re-runs on every pass until the durable completion predicate — the
      reservation closed — succeeds (A3R-3).
    - stale NEEDS_RECONCILIATION jobs: the arms settle operations and evidence
      only — the job's own resolution stays with the audited operator command
      (``resolve_reconciliation``), whose quarantined SUCCEEDED closes it.
    """
    from microdrama.contracts.cost import ProviderOperationResult
    from microdrama.contracts.enums import PrincipalKind
    from microdrama.contracts.principals import Principal

    principal = actor or Principal(principal_id="v3-recovery-pass", kind=PrincipalKind.SCHEDULER)
    dispositions: list[str] = []
    with db.transaction(readonly=True) as tx:
        candidates = discover_recovery_candidates(tx)
    for candidate in candidates:
        instant = now or clock.now()
        if candidate.operation_kind == "llm.subscription" and llm_settle is not None:
            if llm_client is None:
                dispositions.append("llm:no_client")
                continue
            with db.transaction(readonly=True) as tx:
                invocation = tx.fetchval(
                    "SELECT li.invocation_id::text FROM llm_invocations li "
                    "WHERE li.operation_id = %s",
                    (candidate.operation_id,),
                )
            if invocation is None:
                dispositions.append("llm:no_invocation")
                continue
            try:
                record = llm_client.get_status(invocation)
            except Exception:  # noqa: BLE001 - unreachable gateway: retried next pass
                dispositions.append("llm:unreachable")
                continue
            dispositions.append(
                f"llm:{llm_settle(candidate.job_id, candidate.operation_id, invocation, record=record)}"
            )
            continue
        if (
            candidate.operation_kind != "llm.subscription"
            and paid_probe is not None
            and candidate.job_status in _PAID_ARM_STATUSES
        ):
            if candidate.job_status == "NEEDS_RECONCILIATION" and (
                candidate.scope_classification in ("current", "future")
            ):
                # A3R-4: a current NR job resumes through the operator (A0); a
                # fence value from the future is corruption — surfaced, never
                # settled by this pass.
                dispositions.append(f"paid:nr_left:{candidate.scope_classification or 'current'}")
                continue
            result = paid_probe(candidate)
            if result is None:
                dispositions.append("paid:unknown_left")
                continue
            if not isinstance(result, ProviderOperationResult):
                raise TypeError("paid_probe must return a ProviderOperationResult or None")
            with db.transaction() as tx:
                jobs.settle_cancelled_operations(
                    tx,
                    job_id=candidate.job_id,
                    results=[result],
                    actor=principal,
                    evidence=f"v3 recovery pass: operation {candidate.operation_id}",
                    now=instant,
                )
            if paid_settler is not None:
                paid_settler(candidate)
            dispositions.append(f"paid:settled:{result.state.value}")
            continue
        dispositions.append(f"skipped:{candidate.job_status}:{candidate.operation_state}")
    return dispositions


__all__ = [
    "RecoveryCandidate",
    "discover_recovery_candidates",
    "run_recovery_pass",
]

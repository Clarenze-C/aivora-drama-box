"""The V3 collector and the paid-submit admission seam (A3 §3.2, N3-6).

One named collector with **one caller-owned transaction**. Provider bytes are
prepared **outside** it (fetch + verify, the ``_collect_outputs`` discipline); the
transaction itself is entered through ordered ``fence_classify`` locking, never
the throwing ``fence()`` (N3R3-1) — a stale or cancelled result is the collector's
*normal input*. Inside the one transaction: classification at the ordered lock →
lease validation for current worker execution (``lease_guard``) or recovery
revalidation without a worker lease → ``record_result`` → asset registration
(``persist_output``-shaped persistence) → and, fenced on the same read, either
installation/acceptance (**current worker execution only**) or ``record_stale``
(quarantine and accounting committed **without installation**).

**Acceptance lives only here**: a V3 asset never becomes ``ACCEPTED`` outside this
transaction. Money settlement is invoked with the recorded result AFTER commit and
is idempotent — crash recovery between result persistence and settlement re-derives
settlement from the committed operation state on the next pass (exactly-once per
canonical receipt, A2 §3).
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Any
from uuid import UUID

from microdrama.contracts.cost import ProviderOperationResult
from microdrama.core import provider_ops
from microdrama.core.jobs import JobService, LlmLeaseLost
from microdrama.core.v3_tracks import (
    current_revision,
    expected_revision_of,
    fence_classify,
    record_stale,
    resolve_fence_scope,
)
from microdrama.persistence.db import Database, Tx

#: Registers one prepared provider output inside the caller's transaction (the
#: ``rendering.comfy_assets.persist_output`` shape); returns its AssetDescriptor.
PersistFn = Callable[[Tx, Any], Any]

#: Installs collected content (current worker execution only): acceptance,
#: continuation stamping — never called for a stale or cancelled classification.
AcceptFn = Callable[[Tx, Mapping[str, Any], Sequence[Any]], None]

#: Posts money for the recorded result AFTER the transaction commits; must be
#: idempotent per canonical receipt (``_settle_if_needed`` semantics).
SettleFn = Callable[[], None]


@dataclass(frozen=True)
class CollectedResult:
    """What one collection proved and did."""

    classification: str  # 'current' | 'stale' | 'cancelled'
    installed: bool
    stale_artifact_id: UUID | None
    operation_state: str


def paid_submit_admission(
    tx: Tx,
    *,
    job_row: Any,
    worker_id: str,
    jobs: JobService,
    now: datetime | None = None,
) -> None:
    """The fenced V3 paid submit admission (§3.2): ``fence()`` SHARE (#2/3, ancestor
    chain) FIRST, then the ``lease_guard`` job SHARE (#5) — the caller then begins
    or re-arms the operation in the SAME transaction (#6 → #7, N3R3-2: use
    ``provider_ops.begin_v3`` / ``resubmit_allowed_v3``). Stale/cancelled → no
    begin, no provider call, no money: the caller sees ``StaleContentRevision`` /
    ``ScopeCancelled`` before anything is written."""
    scope = resolve_fence_scope(job_row)
    if scope is not None:
        from microdrama.core.v3_tracks import fence

        fence(tx, scope, expected=expected_revision_of(job_row))
    jobs.lease_guard(
        tx,
        job_row["id"] if isinstance(job_row, Mapping) else job_row.id,
        worker_id=worker_id,
        now=now,
    )


def collect_paid_result(
    db: Database,
    *,
    jobs: JobService,
    job_id: UUID,
    operation_id: UUID,
    result: ProviderOperationResult,
    now: datetime,
    prepared: Sequence[Any] = (),
    persist: PersistFn | None = None,
    accept: AcceptFn | None = None,
    settle: SettleFn | None = None,
    worker_id: str | None = None,
    receipt_refs: list[dict[str, Any]] | None = None,
) -> CollectedResult:
    """Collect one provider result for a V3 job through the one collector
    transaction (§3.2, N3-6).

    - ``prepared`` (already fetched + verified OUTSIDE) are registered inside the
      transaction through ``persist(tx, item)`` — registration is evidence, it
      happens for every classification.
    - ``accept(tx, job_row, assets)`` runs ONLY when the classification is
      'current' AND a live worker lease validated (``worker_id``) — installation
      never happens for a stale/cancelled/recovery collection.
    - A stale or cancelled classification appends ``record_stale`` in the same
      transaction instead (quarantine + accounting, no installation).
    - ``settle()`` runs after commit with the recorded result — idempotent money
      (crash between result persistence and settlement re-derives it on the next
      pass, exactly-once per canonical receipt).
    - Lease loss at the guard (current execution) converts to ``LlmLeaseLost``:
      stop, no finish, no further provider call (N3-8).
    """
    with db.transaction() as tx:
        job_row = tx.fetchone("SELECT * FROM jobs WHERE id = %s", (job_id,))
        if job_row is None:
            from microdrama.contracts.errors import NotFound

            raise NotFound(f"job {job_id} not found")
        scope = resolve_fence_scope(job_row)
        if scope is None:
            from microdrama.contracts.errors import Conflict

            raise Conflict("the V3 collector is for tracked (v3) jobs only", job_id=str(job_id))
        classification = fence_classify(tx, scope, expected=expected_revision_of(job_row))
        install = False
        if classification == "current" and worker_id is not None:
            try:
                jobs.lease_guard(tx, job_id, worker_id=worker_id, now=now)
                install = True
            except Exception as exc:  # the LlmLeaseLost conversion (N3-8)
                from microdrama.contracts.errors import Conflict as _Conflict

                if isinstance(exc, _Conflict):
                    raise LlmLeaseLost() from exc
                raise
        else:
            # The recovery arm (§3.2/§4.1): the job/operation are revalidated
            # under these same ordered locks, without requiring a worker lease —
            # the collector IS the audited recovery pass here. Lock the job row
            # (rank #5, after the #2/3 fence) so the evidence, the operation
            # update and the job's aftermath commit atomically.
            tx.fetchone("SELECT id FROM jobs WHERE id = %s FOR UPDATE", (job_id,))
        # Terminal replay (a crash after commit, re-polled): the operation already
        # carries this terminal state — record_result would refuse the no-op
        # transition, so the replay skips it, and everything that committed
        # atomically with that terminal write (installation, quarantine evidence)
        # is not re-derived either. Registration re-runs idempotently and
        # settlement ALWAYS re-runs after commit — that is the crash-window
        # closer between result persistence and settlement (N3R2-4).
        current_op = tx.fetchone(
            "SELECT state FROM provider_operations WHERE id = %s", (operation_id,)
        )
        if current_op is None:
            from microdrama.contracts.errors import NotFound

            raise NotFound(f"provider operation {operation_id} not found")
        replayed = current_op["state"] == result.state.value
        if replayed:
            updated = provider_ops.load(tx, operation_id)
        else:
            updated = provider_ops.record_result(tx, operation_id, result, now=now)
        assets: list[Any] = []
        if persist is not None:
            for item in prepared:
                assets.append(persist(tx, item))
        stale_artifact_id: UUID | None = None
        if install and not replayed:
            if accept is not None:
                accept(tx, job_row, assets)
        elif classification != "current" and not replayed:
            stale_artifact_id = record_stale(
                tx,
                job_row=job_row,
                operation_id=operation_id,
                artifact_refs=[
                    {
                        "kind": "provider_output",
                        "id": str(
                            getattr(asset, "asset_id", None)
                            or getattr(asset, "object_key", "")
                            or index
                        ),
                        "object_key": str(getattr(asset, "object_key", "") or ""),
                        "sha256": str(getattr(asset, "sha256", "") or ""),
                    }
                    for index, asset in enumerate(assets)
                ],
                receipt_refs=receipt_refs or [],
                expected=expected_revision_of(job_row),
                actual=current_revision(tx, scope),
                reason=(
                    "cancelled_operation_result"
                    if classification == "cancelled"
                    else "stale_content_revision"
                ),
                now=now,
            )
    if settle is not None:
        settle()
    return CollectedResult(
        classification=classification,
        installed=install and not replayed,
        stale_artifact_id=stale_artifact_id,
        operation_state=updated.state.value,
    )


__all__ = [
    "CollectedResult",
    "collect_paid_result",
    "paid_submit_admission",
]

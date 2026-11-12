"""The automatic LLM reconciler (A0 spec §5.3; A0S-1/A0S-2).

A scheduler job (every 2 min in production; A0 also ships the CLI entry point
``python -m microdrama.llm.reconciler``). It acts on jobs in
``NEEDS_RECONCILIATION`` whose blocking operations are all ``llm.subscription``:

- it takes the job through the audited ``RESUME`` resolution **under its own
  worker identity and lease** (a SCHEDULER principal), and **never puts a job
  back in the queue while a linked operation is in flight** — settled work is
  left to the janitor's ordinary requeue after the reconciler's short lease
  expires (``requeue_expired`` quarantines, never requeues, in-flight work);
- it reconciles **from the operation's current state using only legal
  ``ALLOWED_MOVES``**: an observation identical to the current state is a no-op,
  it never repeats ``SUBMITTED`` and never moves ``RUNNING`` back to it;
- previously accepted/running work that the gateway no longer knows becomes
  ``UNKNOWN`` and is left for the operator (authoritative no-execution evidence
  would be needed for ``NOT_FOUND`` or readmission).

Row by row (operation state × gateway answer):

| Operation state    | Gateway answer         | Action                                       |
|--------------------|------------------------|----------------------------------------------|
| PENDING_SUBMIT     | the record exists      | ``SUBMITTED`` → finish ``WaitExternal``      |
| PENDING_SUBMIT     | 404                    | ``NOT_FOUND`` → settled; janitor requeues    |
| SUBMITTED/RUNNING  | accepted or running    | ``RUNNING`` if not already → ``WaitExternal``|
| SUBMITTED/RUNNING  | DONE                   | matching terminal (mirror kept) → requeue    |
| SUBMITTED/RUNNING  | REFUSED                | ``REFUSED_PRELAUNCH`` (evidence) → requeue   |
| SUBMITTED/RUNNING  | CANCELLED              | ``CANCELLED`` → requeue                      |
| SUBMITTED/RUNNING  | 404 (vanished)         | ``UNKNOWN`` → back to NEEDS_RECONCILIATION   |
| any                | UNKNOWN                | skipped before resume (the operator's row)   |
| any                | gateway unreachable    | no change (probed before resuming)           |
"""

from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from microdrama.contracts.cost import ProviderOperationResult, ProviderOperationState
from microdrama.contracts.enums import PrincipalKind, Provenance
from microdrama.contracts.infra import Clock
from microdrama.contracts.principals import Principal
from microdrama.core import provider_ops
from microdrama.core.jobs import JobService, NeedsReconciliation, WaitExternal
from microdrama.llm.gateway_client import (
    GatewayApiError,
    GatewayTransportError,
    LlmGatewayClient,
)
from microdrama.llm.step import POLL_AFTER_MS, mirror_invocation_result
from microdrama.persistence import Database

RECONCILER_WORKER_ID = "llm-reconciler"
#: short on purpose: settled work is requeued by the janitor once it expires,
#: and an in-flight op makes the janitor quarantine instead of requeue
RECONCILER_LEASE_MS = 2_000


@dataclass(frozen=True)
class ReconcileAction:
    job_id: UUID
    invocation_id: str
    operation_state: str
    gateway_state: str | None
    action: str


def reconciler_principal() -> Principal:
    """The reconciler's audited SCHEDULER identity (an automated operator kind)."""
    return Principal(principal_id="llm-auto-reconciler", kind=PrincipalKind.SCHEDULER)


class LlmReconciler:
    def __init__(
        self,
        jobs: JobService,
        db: Database,
        client: LlmGatewayClient,
        clock: Clock,
        *,
        worker_id: str = RECONCILER_WORKER_ID,
        lease_ms: int = RECONCILER_LEASE_MS,
        provenance: Provenance = Provenance.LIVE_PROVIDER,
    ) -> None:
        self._jobs = jobs
        self._db = db
        self._client = client
        self._clock = clock
        self._worker_id = worker_id
        self._lease_ms = lease_ms
        self._provenance = provenance

    # -- discovery ---------------------------------------------------------------------------

    def _candidates(self) -> list[dict[str, Any]]:
        """In-flight llm.subscription operations of NEEDS_RECONCILIATION jobs whose
        in-flight operations are all llm.subscription and none is UNKNOWN (the
        UNKNOWN row is the operator's, so those jobs are never touched)."""
        with self._db.transaction(readonly=True) as tx:
            rows = tx.fetchall(
                "SELECT j.id AS job_id, po.id AS operation_id, po.state AS state, "
                "po.external_id AS external_id, po.operation_kind AS operation_kind "
                "FROM jobs j JOIN provider_operations po ON po.job_id = j.id "
                "WHERE j.status = 'NEEDS_RECONCILIATION' "
                "AND po.state IN ('PENDING_SUBMIT','SUBMITTED','RUNNING','UNKNOWN') "
                "ORDER BY j.created_at, po.created_at"
            )
        by_job: dict[UUID, list[dict[str, Any]]] = {}
        for row in rows:
            by_job.setdefault(row["job_id"], []).append(dict(row))
        candidates: list[dict[str, Any]] = []
        for ops in by_job.values():
            if all(
                op["operation_kind"] == provider_ops.LLM_SUBSCRIPTION_KIND
                and op["state"] != ProviderOperationState.UNKNOWN.value
                for op in ops
            ):
                candidates.extend(ops)
        return candidates

    # -- one pass ------------------------------------------------------------------------------

    def reconcile_due(self) -> list[ReconcileAction]:
        return [
            action for op in self._candidates() if (action := self._reconcile_one(op)) is not None
        ]

    def _reconcile_one(self, op: dict[str, Any]) -> ReconcileAction | None:
        invocation_id = op["external_id"]
        if invocation_id is None:
            # the operation never recorded its invocation id: the operator resolves
            return ReconcileAction(
                op["job_id"], "<unrecorded>", op["state"], None, "SKIPPED_NO_EXTERNAL_ID"
            )
        # probe before resuming: an unreachable gateway is "no change" (§5.3), and
        # resuming first would loop with the janitor's quarantine (A0S-1)
        try:
            record = self._client.get_status(invocation_id)
        except GatewayTransportError:
            return ReconcileAction(op["job_id"], invocation_id, op["state"], None, "UNREACHABLE")
        except GatewayApiError as exc:
            return ReconcileAction(
                op["job_id"], invocation_id, op["state"], None, f"API_ERROR_{exc.status}"
            )
        gateway_state = (record or {}).get("state")
        result = (record or {}).get("result") or {}
        # resume under our own audited identity and lease (A0S-1)
        self._jobs.resolve_reconciliation(
            op["job_id"],
            actor=reconciler_principal(),
            resolution="RESUME",
            evidence=(f"llm auto-reconciler: operation {op['state']}, gateway {gateway_state}"),
            worker_id=self._worker_id,
            lease_ms=self._lease_ms,
            now=self._clock.now(),
        )
        state = ProviderOperationState(op["state"])
        if state is ProviderOperationState.PENDING_SUBMIT:
            if record is not None:
                self._record(op, ProviderOperationState.SUBMITTED, external_id=invocation_id)
                self._finish_wait(op, invocation_id)
                return ReconcileAction(
                    op["job_id"], invocation_id, "PENDING_SUBMIT", gateway_state, "SUBMITTED_WAIT"
                )
            self._record(op, ProviderOperationState.NOT_FOUND, error_code="RECONCILED_NOT_FOUND")
            return ReconcileAction(
                op["job_id"], invocation_id, "PENDING_SUBMIT", None, "NOT_FOUND_SETTLED"
            )
        # SUBMITTED / RUNNING
        if record is None:
            # previously accepted work has vanished: UNKNOWN, never NOT_FOUND (A0S-2)
            self._record(op, ProviderOperationState.UNKNOWN)
            self._leave_for_operator(
                op, invocation_id, "the gateway no longer knows this invocation"
            )
            return ReconcileAction(
                op["job_id"], invocation_id, state.value, None, "VANISHED_UNKNOWN"
            )
        if gateway_state in ("ACCEPTED", "LAUNCH_INTENT", "RUNNING", "CANCEL_REQUESTED"):
            if state is ProviderOperationState.SUBMITTED:  # no-op if already RUNNING
                self._record(op, ProviderOperationState.RUNNING, external_id=invocation_id)
            self._finish_wait(op, invocation_id)
            return ReconcileAction(
                op["job_id"], invocation_id, state.value, gateway_state, "RUNNING_WAIT"
            )
        if gateway_state == "REFUSED":
            self._record(
                op,
                ProviderOperationState.REFUSED_PRELAUNCH,
                launched=False,
                refusal_reason=str(result.get("refusal_reason") or "QUOTA_UNREADABLE"),
            )
            return ReconcileAction(
                op["job_id"], invocation_id, state.value, gateway_state, "REFUSED_PRELAUNCH_SETTLED"
            )
        if gateway_state == "CANCELLED":
            self._record(op, ProviderOperationState.CANCELLED)
            return ReconcileAction(
                op["job_id"], invocation_id, state.value, gateway_state, "CANCELLED_SETTLED"
            )
        if gateway_state == "UNKNOWN":
            self._record(op, ProviderOperationState.UNKNOWN)
            self._leave_for_operator(op, invocation_id, "the gateway reports UNKNOWN")
            return ReconcileAction(
                op["job_id"], invocation_id, state.value, gateway_state, "UNKNOWN_OPERATOR"
            )
        if gateway_state == "DONE":
            outcome = str(result.get("outcome") or "")
            target = (
                ProviderOperationState.SUCCEEDED
                if outcome == "SUCCEEDED"
                else ProviderOperationState.FAILED
            )
            with self._db.transaction() as tx:
                provider_ops.record_result(
                    tx,
                    op["operation_id"],
                    ProviderOperationResult(
                        operation_id=op["operation_id"],
                        state=target,
                        external_id=invocation_id,
                        error_code=None
                        if target is ProviderOperationState.SUCCEEDED
                        else (outcome or "LLM_FAILED"),
                        provenance=self._provenance,
                    ),
                    now=self._clock.now(),
                )
                if record is not None:
                    mirror_invocation_result(
                        tx,
                        invocation_id,
                        record,
                        result,
                        result.get("structured_output_text"),
                    )
            return ReconcileAction(
                op["job_id"], invocation_id, state.value, gateway_state, "DONE_SETTLED"
            )
        return ReconcileAction(op["job_id"], invocation_id, state.value, gateway_state, "NO_CHANGE")

    # -- helpers ---------------------------------------------------------------------------------

    def _record(self, op: dict[str, Any], target: ProviderOperationState, **extra: Any) -> None:
        result = ProviderOperationResult(
            operation_id=op["operation_id"],
            state=target,
            provenance=self._provenance,
            **extra,
        )
        with self._db.transaction() as tx:
            provider_ops.record_result(tx, op["operation_id"], result, now=self._clock.now())

    def _finish_wait(self, op: dict[str, Any], invocation_id: str) -> None:
        self._jobs.finish(
            op["job_id"],
            worker_id=self._worker_id,
            outcome=WaitExternal(external_id=invocation_id, poll_after_ms=POLL_AFTER_MS),
            now=self._clock.now(),
        )

    def _leave_for_operator(self, op: dict[str, Any], invocation_id: str, detail: str) -> None:
        self._jobs.finish(
            op["job_id"],
            worker_id=self._worker_id,
            outcome=NeedsReconciliation(detail=detail, external_id=invocation_id),
            now=self._clock.now(),
        )


def main(argv: list[str] | None = None) -> int:  # pragma: no cover - CLI entry
    parser = argparse.ArgumentParser(description="the A0 automatic LLM reconciler")
    parser.add_argument("--socket", default="/run/dramabox-llm/gw.sock")
    parser.add_argument("--database-url", default=None)
    args = parser.parse_args(argv)
    from microdrama.config import Settings
    from microdrama.core.clock import SystemClock, UuidIds
    from microdrama.persistence import Database as LiveDatabase

    settings = Settings.from_env()
    database_url = args.database_url or settings.database_url
    if not database_url:
        print(
            "a database URL is required (MICRODRAMA_DATABASE_URL or --database-url)",
            file=sys.stderr,
        )
        return 2
    db: LiveDatabase = LiveDatabase(database_url)
    jobs = JobService(db, SystemClock(), UuidIds())
    reconciler = LlmReconciler(jobs, db, LlmGatewayClient(args.socket), SystemClock())
    for action in reconciler.reconcile_due():
        print(f"{action.job_id} {action.operation_state} -> {action.action}")
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())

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
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from microdrama.contracts.cost import ProviderOperationResult, ProviderOperationState
from microdrama.contracts.enums import DeferReason, PrincipalKind, Provenance
from microdrama.contracts.errors import Conflict
from microdrama.contracts.infra import Clock
from microdrama.contracts.principals import Principal
from microdrama.core import provider_ops
from microdrama.core.jobs import (
    Deferred,
    Failed,
    JobOutcome,
    JobService,
    NeedsReconciliation,
    WaitExternal,
)
from microdrama.llm.gateway_client import (
    GatewayApiError,
    GatewayTransportError,
    LlmGatewayClient,
)
from microdrama.llm.result_validation import validate_gateway_result
from microdrama.llm.step import (
    _REFUSAL_TO_DEFER,
    POLL_AFTER_MS,
    clamp_retry_ms,
    frozen_policy_identity,
    frozen_schema_text,
    mirror_invocation_result,
)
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
        expected_policy_identity: str | None = None,
    ) -> None:
        self._jobs = jobs
        self._db = db
        self._client = client
        self._clock = clock
        self._worker_id = worker_id
        self._lease_ms = lease_ms
        self._provenance = provenance
        self._expected_policy_identity = expected_policy_identity

    # -- discovery ---------------------------------------------------------------------------

    def _candidates(self) -> list[dict[str, Any]]:
        """In-flight llm.subscription operations of NEEDS_RECONCILIATION jobs whose
        in-flight operations are all llm.subscription and none is UNKNOWN (the
        UNKNOWN row is the operator's, so those jobs are never touched). The
        invocation id is recovered through ``llm_invocations.operation_id`` when
        ``external_id`` is still null (AD-3: the real pending-submit crash)."""
        with self._db.transaction(readonly=True) as tx:
            rows = tx.fetchall(
                "SELECT j.id AS job_id, po.id AS operation_id, po.state AS state, "
                "po.external_id AS external_id, po.operation_kind AS operation_kind, "
                "j.track AS track, "
                "li.invocation_id::text AS invocation_id "
                "FROM jobs j JOIN provider_operations po ON po.job_id = j.id "
                "LEFT JOIN llm_invocations li ON li.operation_id = po.id "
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

    def reconcile_due(self, *, guard: Callable[[], None] | None = None) -> list[ReconcileAction]:
        """Reconcile every due candidate. ``guard`` (A6b §3): called before each
        per-job reconcile action; raising stops before the next action starts —
        an already-started action finishes through its canonical recovery."""
        actions: list[ReconcileAction] = []
        for op in self._candidates():
            if guard is not None:
                guard()
            if (action := self._reconcile_one(op)) is not None:
                actions.append(action)
        return actions

    def _reconcile_one(self, op: dict[str, Any]) -> ReconcileAction | None:
        invocation_id = op.get("external_id") or op.get("invocation_id")
        if invocation_id is None:
            # neither the operation nor llm_invocations knows the id: the
            # operator resolves (unreachable for llm.subscription — the
            # invocation row is written in the same transaction as begin)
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
        # A3 §3.2/§4.1: the auto-reconciler adopts results through the same rule —
        # settle first, classify at the ordered lock, install only when current.
        # A V3 job that is cancelled or stale-recovering never enters ensure's
        # admission arm (and never RESUMEs — §3.2's reconciliation row): its
        # gateway answer settles through the recovery entry, observation-only.
        if op.get("track") is not None:
            with self._db.transaction(readonly=True) as rtx:
                job = rtx.fetchone(
                    "SELECT track, season_id, episode_id, extension_id, input "
                    "FROM jobs WHERE id = %s",
                    (op["job_id"],),
                )
                from microdrama.core.v3_tracks import (
                    current_revision,
                    resolve_fence_scope,
                    scope_cancelled,
                )

                scope = resolve_fence_scope(job) if job is not None else None
                cancelled = scope_cancelled(rtx, scope) if scope is not None else False
                actual = current_revision(rtx, scope) if scope is not None else None
            if scope is not None:
                expected = int((job["input"] or {}).get("expected_content_revision") or 0)
                if cancelled or actual > expected:
                    from microdrama.llm.cancel_outbox import settle_llm_under_recovery

                    disposition = settle_llm_under_recovery(
                        self._db,
                        job_id=op["job_id"],
                        operation_id=op["operation_id"],
                        invocation_id=invocation_id,
                        record=record,
                        clock=self._clock,
                        provenance=self._provenance,
                        expected_policy_identity=self._expected_policy_identity,
                    )
                    return ReconcileAction(
                        op["job_id"],
                        invocation_id,
                        op["state"],
                        gateway_state,
                        f"V3_RECOVERY_{disposition.upper()}",
                    )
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
        # AD-5: every mutation below is fenced — the job row is locked and the
        # reconciler's lease re-verified in the SAME transaction as the
        # operation write (job lock before operation lock), and the job outcome
        # is applied there too. A janitor that expires the lease mid-pass makes
        # the whole settlement raise Conflict BEFORE anything is written.
        try:
            return self._settle(op, invocation_id, gateway_state, record, result)
        except Conflict:
            return ReconcileAction(
                op["job_id"], invocation_id, op["state"], gateway_state, "LEASE_LOST"
            )

    def _settle(
        self,
        op: dict[str, Any],
        invocation_id: str,
        gateway_state: str | None,
        record: dict[str, Any] | None,
        result: dict[str, Any],
    ) -> ReconcileAction:
        state = ProviderOperationState(op["state"])
        # AD-13: a gateway UNKNOWN answer has precedence over every "the record
        # exists" row — straight to the operator, whatever the operation state
        if gateway_state == "UNKNOWN":
            self._fenced(
                op,
                ProviderOperationState.UNKNOWN,
                NeedsReconciliation(
                    detail="the gateway reports UNKNOWN", external_id=invocation_id
                ),
            )
            return ReconcileAction(
                op["job_id"], invocation_id, state.value, gateway_state, "UNKNOWN_OPERATOR"
            )
        if state is ProviderOperationState.PENDING_SUBMIT:
            if record is not None:
                self._fenced(
                    op,
                    ProviderOperationState.SUBMITTED,
                    WaitExternal(external_id=invocation_id, poll_after_ms=POLL_AFTER_MS),
                    external_id=invocation_id,
                )
                return ReconcileAction(
                    op["job_id"], invocation_id, "PENDING_SUBMIT", gateway_state, "SUBMITTED_WAIT"
                )
            # AD-4: settled NOT_FOUND resumes the handler under the reconciler's
            # lease (WAITING_EXTERNAL, no attempt burn): the next claim rearms
            # or defers per §5.1 — never a janitor LEASE_EXPIRED
            self._fenced(
                op,
                ProviderOperationState.NOT_FOUND,
                WaitExternal(external_id=invocation_id, poll_after_ms=POLL_AFTER_MS),
                error_code="RECONCILED_NOT_FOUND",
            )
            return ReconcileAction(
                op["job_id"], invocation_id, "PENDING_SUBMIT", None, "NOT_FOUND_SETTLED"
            )
        # SUBMITTED / RUNNING
        if record is None:
            # previously accepted work has vanished: UNKNOWN, never NOT_FOUND (A0S-2)
            self._fenced(
                op,
                ProviderOperationState.UNKNOWN,
                NeedsReconciliation(
                    detail="the gateway no longer knows this invocation",
                    external_id=invocation_id,
                ),
            )
            return ReconcileAction(
                op["job_id"], invocation_id, state.value, None, "VANISHED_UNKNOWN"
            )
        if gateway_state in ("ACCEPTED", "LAUNCH_INTENT", "RUNNING", "CANCEL_REQUESTED"):
            if state is ProviderOperationState.SUBMITTED:  # no-op if already RUNNING
                self._fenced(
                    op,
                    ProviderOperationState.RUNNING,
                    WaitExternal(external_id=invocation_id, poll_after_ms=POLL_AFTER_MS),
                    external_id=invocation_id,
                )
            else:
                self._fenced(
                    op,
                    None,
                    WaitExternal(external_id=invocation_id, poll_after_ms=POLL_AFTER_MS),
                )
            return ReconcileAction(
                op["job_id"], invocation_id, state.value, gateway_state, "RUNNING_WAIT"
            )
        if gateway_state == "REFUSED":
            reason = str(result.get("refusal_reason") or "QUOTA_UNREADABLE")
            retry_ms = clamp_retry_ms(result.get("retry_at_ms"), self._clock.now())
            # AD-4: the deferral keeps the gateway's quota timing (clamped),
            # applied under the reconciler's lease with attempt accounting intact.
            # AD5-7: the refusal settlement is MIRRORED — the attempt row and
            # its quota readings reach the invocation records
            self._fenced(
                op,
                ProviderOperationState.REFUSED_PRELAUNCH,
                Deferred(_REFUSAL_TO_DEFER.get(reason, DeferReason.QUOTA_UNREADABLE), retry_ms),
                launched=False,
                refusal_reason=reason,
                retry_after_ms=retry_ms,
                mirror=lambda tx: mirror_invocation_result(tx, invocation_id, record, result, None),
            )
            return ReconcileAction(
                op["job_id"], invocation_id, state.value, gateway_state, "REFUSED_PRELAUNCH_SETTLED"
            )
        if gateway_state == "CANCELLED":
            # the handler's §5.1 replay raises Failed("CANCELLED"); the
            # reconciler applies the same outcome under its own lease (AD-4).
            # AD5-7: the cancellation settlement is mirrored too
            self._fenced(
                op,
                ProviderOperationState.CANCELLED,
                Failed(error_code="CANCELLED"),
                mirror=lambda tx: mirror_invocation_result(tx, invocation_id, record, result, None),
            )
            return ReconcileAction(
                op["job_id"], invocation_id, state.value, gateway_state, "CANCELLED_SETTLED"
            )
        if gateway_state == "DONE":
            outcome = str(result.get("outcome") or "")
            target = (
                ProviderOperationState.SUCCEEDED
                if outcome == "SUCCEEDED"
                else ProviderOperationState.FAILED
            )
            error_code = (
                None if target is ProviderOperationState.SUCCEEDED else (outcome or "LLM_FAILED")
            )
            structured_text = result.get("structured_output_text")
            # AD-9: recovery validates through the SAME envelope + integrity +
            # frozen-schema rules as normal adoption — an invalid SUCCEEDED is
            # a failed attempt (INVALID_OUTPUT), never an adopted result.
            # AD6-4: the identity binding is the invocation's OWN persisted
            # frozen identity; the configured identity is only the fallback
            # for a call whose frozen identity never persisted
            attempts = record.get("attempts") or []
            latest = attempts[-1] if attempts else {}
            violation = validate_gateway_result(
                result,
                invocation_id=invocation_id,
                attempt=int(latest.get("attempt") or 1),
                schema_text=frozen_schema_text(self._db, invocation_id),
                expected_policy_identity=frozen_policy_identity(self._db, invocation_id)
                or self._expected_policy_identity,
            )
            if violation is not None:
                target = ProviderOperationState.FAILED
                error_code = "INVALID_OUTPUT"
                structured_text = None
            self._fenced(
                op,
                target,
                WaitExternal(external_id=invocation_id, poll_after_ms=POLL_AFTER_MS),
                external_id=invocation_id,
                error_code=error_code,
                mirror=lambda tx: mirror_invocation_result(
                    tx, invocation_id, record, result, structured_text
                ),
            )
            return ReconcileAction(
                op["job_id"], invocation_id, state.value, gateway_state, "DONE_SETTLED"
            )
        return ReconcileAction(op["job_id"], invocation_id, state.value, gateway_state, "NO_CHANGE")

    # -- helpers ---------------------------------------------------------------------------------

    def _fenced(
        self,
        op: dict[str, Any],
        target: ProviderOperationState | None,
        outcome: JobOutcome | Deferred,
        *,
        external_id: str | None = None,
        error_code: str | None = None,
        launched: bool | None = None,
        refusal_reason: str | None = None,
        retry_after_ms: int | None = None,
        mirror: Any = None,
    ) -> None:
        """One fenced settlement (AD-5): lock the job, re-verify the reconciler's
        lease, record the operation result (and mirror the invocation records),
        then apply the job outcome — all in a single transaction. ``target`` None
        means the operation is not moved (an identical observation is a no-op)."""
        operation_result = None
        if target is not None:
            operation_result = ProviderOperationResult(
                operation_id=op["operation_id"],
                state=target,
                external_id=external_id,
                error_code=error_code,
                launched=launched,
                refusal_reason=refusal_reason,
                retry_after_ms=retry_after_ms,
                provenance=self._provenance,
            )
        self._jobs.finish_with_operation(
            op["job_id"],
            worker_id=self._worker_id,
            outcome=outcome,
            operation_result=operation_result,
            mirror=mirror,
            now=self._clock.now(),
        )


def main(argv: list[str] | None = None) -> int:  # pragma: no cover - CLI entry
    parser = argparse.ArgumentParser(description="the A0 automatic LLM reconciler")
    parser.add_argument("--socket", default="/run/dramabox-llm/gw.sock")
    parser.add_argument("--database-url", default=None)
    parser.add_argument(
        "--expected-policy-identity",
        default=None,
        help="bind adopted DONE results to the qualified identity (AD5-4)",
    )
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
    # AD-12: the pool must be OPENED before any query — the Database context
    # manager opens and closes it around the pass
    with LiveDatabase(database_url) as db:
        jobs = JobService(db, SystemClock(), UuidIds())
        reconciler = LlmReconciler(
            jobs,
            db,
            LlmGatewayClient(args.socket),
            SystemClock(),
            expected_policy_identity=args.expected_policy_identity,
        )
        for action in reconciler.reconcile_due():
            print(f"{action.job_id} {action.operation_state} -> {action.action}")
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())

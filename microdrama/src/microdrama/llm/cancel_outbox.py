"""The outbox consumer ``llm_gateway_cancel`` (A0 spec §5.4, A0C-8).

``JobService.cancel()`` persists the intent (``llm_invocations.cancel_requested_at_ms``)
and emits ``llm.cancel_requested`` in the cancel transaction; delivery to the host
gateway happens through the existing ``OutboxDispatcher``. Because a dispatcher
publishes **every** pending event through one callable, this module provides the
routing publish wrapper: ``llm.cancel_requested`` events are POSTed to the gateway
(a raise keeps them pending, so the dispatcher's next pass retries until the
gateway acknowledges); everything else goes to the composition's default publish
callable unchanged.

A cancelled job is terminal and is never claimed again, so no worker poll can
adopt the confirmation: ``adopt_confirmed_cancels`` is the consumer's second
stage — for every persisted cancel intent whose operation is still in flight it
reads the gateway and records ``CANCELLED`` **only after the gateway confirms**
(§5.4). It is idempotent and safe to run on every consumer tick.
"""

from __future__ import annotations

import hashlib
from collections.abc import Callable, Mapping
from typing import Any
from uuid import UUID

from microdrama.contracts.cost import ProviderOperationResult, ProviderOperationState
from microdrama.contracts.enums import Provenance
from microdrama.contracts.errors import InvalidTransition
from microdrama.contracts.events import DomainEvent
from microdrama.contracts.infra import Clock
from microdrama.core import provider_ops
from microdrama.llm.gateway_client import (
    GatewayApiError,
    GatewayTransportError,
    LlmGatewayClient,
)
from microdrama.llm.result_validation import validate_gateway_result
from microdrama.llm.step import (
    frozen_policy_identity,
    frozen_schema_text,
    mirror_invocation_result,
)
from microdrama.persistence import Database
from microdrama.persistence.db import jsonb

CANCEL_EVENT_TYPE = "llm.cancel_requested"


def publish_llm_cancel(event: DomainEvent, client: LlmGatewayClient) -> None:
    """POST one cancellation to the gateway. Raising keeps the event pending
    (retry until acknowledged); a 404 means the gateway never accepted the
    invocation, which acknowledges the intent as satisfied."""
    if event.event_type != CANCEL_EVENT_TYPE:
        raise ValueError(f"not a {CANCEL_EVENT_TYPE} event: {event.event_type}")
    invocation_id = str(event.payload.get("invocation_id") or "")
    if not invocation_id:
        raise ValueError(f"{CANCEL_EVENT_TYPE} without an invocation_id")
    client.cancel(invocation_id)  # GatewayApiError/transport errors raise → retried


def route_llm_cancel(
    client: LlmGatewayClient,
    default_publish: Callable[[DomainEvent], None],
) -> Callable[[DomainEvent], None]:
    """A publish callable for the composition's OutboxDispatcher: cancellation
    events go to the gateway, everything else to ``default_publish``."""

    def publish(event: DomainEvent) -> None:
        if event.event_type == CANCEL_EVENT_TYPE:
            publish_llm_cancel(event, client)
            return
        default_publish(event)

    return publish


def _validated_adoption_result(
    db: Database,
    invocation_id: str,
    record: dict,
    result: dict,
    *,
    expected_policy_identity: str | None,
) -> tuple[ProviderOperationState, str | None, dict]:
    """AD5-4: an adopted DONE answer is validated against the SAME envelope,
    integrity, frozen-schema and identity rules as normal adoption — a bare
    ``{"outcome": "SUCCEEDED"}`` probe settles FAILED/INVALID_OUTPUT, never an
    adopted success. AD6-4: the identity binding is the invocation's OWN
    persisted frozen identity — never the caller's current configuration
    (with frozen identity A and configured identity B, a result claiming B is
    foreign and settles INVALID_OUTPUT; omitted configuration still binds).
    Returns (target, error_code, mirror_result)."""
    attempts = record.get("attempts") or []
    latest = attempts[-1] if attempts else {}
    binding = frozen_policy_identity(db, invocation_id) or expected_policy_identity
    violation = validate_gateway_result(
        result,
        invocation_id=invocation_id,
        attempt=int(latest.get("attempt") or 1),
        schema_text=frozen_schema_text(db, invocation_id),
        expected_policy_identity=binding,
    )
    if violation is not None:
        # nothing of an invalid result is adoptable evidence
        return ProviderOperationState.FAILED, "INVALID_OUTPUT", {"outcome": "INVALID_OUTPUT"}
    outcome = str(result.get("outcome") or "")
    if outcome == "SUCCEEDED":
        return ProviderOperationState.SUCCEEDED, None, result
    return ProviderOperationState.FAILED, outcome or "LLM_FAILED", result


def adopt_confirmed_cancels(
    db: Database,
    client: LlmGatewayClient,
    *,
    clock: Clock,
    provenance: Provenance = Provenance.LIVE_PROVIDER,
    expected_policy_identity: str | None = None,
) -> int:
    """Settle in-flight operations whose cancellation the gateway has answered
    (§5.4: CANCELLED is recorded only after the gateway confirms).

    A0-D fix1 AD-11 — the completion race: the gateway may answer the cancel
    with an already-terminal state (it completed just before the cancel
    arrived). Every authoritative terminal answer is reconciled: the job stays
    cancelled, the operation settles to what actually happened (content output
    discarded — metering only), and nothing is left in flight forever.

    A0-D fix2 AD5-4 — every adopted DONE/CANCELLED result is validated (the
    shared envelope/identity/schema rules) before anything is settled or
    mirrored. AD5-7 — every settlement mirrors its attempt evidence and quota.
    AD5-8 — a PENDING_SUBMIT operation whose POST the gateway provably received
    advances through the legal SUBMITTED transition first, so a lost
    acknowledgement can never strand the cancelled job's blocking operation.

    A3 §4.1 extension — the missing recovery branches and the V3 evidence hooks:
    UNKNOWN operations join the candidate scan (they are the operator's surface,
    but a gateway answer still settles them); a 404 settles a PENDING_SUBMIT to
    NOT_FOUND (the gateway's authoritative no-record answer) and records UNKNOWN
    for a previously-accepted invocation; and on the completion race the AD-11
    settlement is preserved **and** the ``stale_artifacts`` evidence row
    (``cancelled_operation_result``) is appended for the uninstalled result of a
    V3 job instead of discarding it. Returns how many operations were adopted;
    unreachable gateways and not-yet-terminal invocations are retried on the
    next pass."""
    with db.transaction(readonly=True) as tx:
        rows = tx.fetchall(
            "SELECT po.id AS operation_id, po.state AS state, po.job_id AS job_id, "
            "j.track AS job_track, j.season_id AS job_season_id, j.episode_id AS job_episode_id, "
            "j.extension_id AS job_extension_id, j.input AS job_input, "
            "li.invocation_id AS invocation_id "
            "FROM llm_invocations li JOIN provider_operations po ON po.id = li.operation_id "
            "JOIN jobs j ON j.id = po.job_id "
            "WHERE li.cancel_requested_at_ms IS NOT NULL "
            "AND (po.state IN ('PENDING_SUBMIT','SUBMITTED','RUNNING') "
            "     OR (po.state = 'UNKNOWN' AND j.track IS NOT NULL)) "
            "ORDER BY li.cancel_requested_at_ms"
        )
    adopted = 0
    for row in rows:
        invocation_id = str(row["invocation_id"])
        try:
            record = client.get_status(invocation_id)
        except (GatewayTransportError, GatewayApiError):
            continue  # the gateway is unreachable: retried on the next pass
        if record is None:
            # V1 rows keep AD6-7's ruled behaviour exactly: a record the gateway
            # never had is skipped explicitly and retried on the next pass.
            if row["job_track"] is None:
                continue
            # A3 §4.1 (the missing-gateway-record branch), V3 only: a 404 IS an
            # answer. A PENDING_SUBMIT the gateway never accepted settles
            # NOT_FOUND (authoritative no-execution evidence); an invocation the
            # gateway previously accepted (SUBMITTED/RUNNING/UNKNOWN) is
            # recorded UNKNOWN — honest record-loss evidence for the operator
            # (A0S-2's rule: vanished-after-accept is never NOT_FOUND).
            state = ProviderOperationState(row["state"])
            target = (
                ProviderOperationState.NOT_FOUND
                if state is ProviderOperationState.PENDING_SUBMIT
                else ProviderOperationState.UNKNOWN
            )
            with db.transaction() as tx:
                try:
                    provider_ops.record_result(
                        tx,
                        row["operation_id"],
                        ProviderOperationResult(
                            operation_id=row["operation_id"],
                            state=target,
                            error_code=(
                                "GATEWAY_NO_RECORD"
                                if target is ProviderOperationState.NOT_FOUND
                                else "GATEWAY_RECORD_LOST"
                            ),
                            provenance=provenance,
                        ),
                        now=clock.now(),
                    )
                except InvalidTransition:
                    continue  # another writer settled it first
            adopted += 1
            continue
        gateway_state = record.get("state")
        result = (record or {}).get("result") or {}
        attempts = record.get("attempts") or []
        pending_submit = row["state"] == ProviderOperationState.PENDING_SUBMIT.value

        def settle(
            target: ProviderOperationState,
            *,
            error_code: str | None = None,
            launched: bool | None = None,
            refusal_reason: str | None = None,
            mirror_result: dict | None = None,
            _operation_id=row["operation_id"],
            _invocation_id=invocation_id,
            _record=record,
            _pending_submit=pending_submit,
            _provenance=provenance,
            _row=row,
        ) -> bool:
            """Record the terminal answer (through SUBMITTED when the gateway
            provably received a POST we never saw acknowledged — AD5-8), then
            mirror the settlement's evidence (AD5-7). False when another
            writer settled the operation first."""
            with db.transaction() as tx:
                try:
                    if _pending_submit:
                        provider_ops.record_result(
                            tx,
                            _operation_id,
                            ProviderOperationResult(
                                operation_id=_operation_id,
                                state=ProviderOperationState.SUBMITTED,
                                external_id=_invocation_id,
                                provenance=_provenance,
                            ),
                            now=clock.now(),
                        )
                    provider_ops.record_result(
                        tx,
                        _operation_id,
                        ProviderOperationResult(
                            operation_id=_operation_id,
                            state=target,
                            external_id=_invocation_id,
                            error_code=error_code,
                            launched=launched,
                            refusal_reason=refusal_reason,
                            provenance=_provenance,
                        ),
                        now=clock.now(),
                    )
                except InvalidTransition:
                    return False  # another writer settled it first
                if mirror_result is not None:
                    mirror_invocation_result(tx, _invocation_id, _record, mirror_result, None)
            return True

        if gateway_state == "CANCELLED":
            if pending_submit and not any(bool(a.get("launched")) for a in attempts):
                # §5.5(4): the direct kind-limited edge, with launched=false
                # evidence; nothing launched, so there is no metering to mirror
                if settle(
                    ProviderOperationState.CANCELLED,
                    launched=False,
                    mirror_result={},
                ):
                    adopted += 1
            else:
                # SUBMITTED/RUNNING, or a PENDING_SUBMIT whose lost POST the
                # gateway provably received and launched (AD5-8: settle through
                # SUBMITTED, never stranded); the attempt entry and any metering
                # the cancelled result carried are mirrored (AD5-7)
                mirror_payload = result if isinstance(result, dict) and result else {}
                if settle(ProviderOperationState.CANCELLED, mirror_result=mirror_payload):
                    adopted += 1
        elif gateway_state == "DONE":
            # the completion race: settle to what actually happened (validated,
            # AD5-4); the job is terminal (CANCELLED), so the content output is
            # discarded and only the metering evidence is kept (AD5-7)
            target, error_code, mirror_result = _validated_adoption_result(
                db,
                invocation_id,
                record,
                result,
                expected_policy_identity=expected_policy_identity,
            )
            if settle(target, error_code=error_code, mirror_result=mirror_result):
                # A3 §4.1 evidence hook: a V3 job's uninstalled result becomes
                # quarantine evidence instead of being discarded (the AD-11
                # settlement above is preserved: metering kept, job cancelled).
                if row["job_track"] is not None and target is ProviderOperationState.SUCCEEDED:
                    _append_v3_evidence(
                        db,
                        row=row,
                        operation_id=row["operation_id"],
                        result_payload=mirror_result,
                        reason="cancelled_operation_result",
                        clock=clock,
                    )
                adopted += 1
        elif gateway_state == "REFUSED":
            if settle(
                ProviderOperationState.REFUSED_PRELAUNCH,
                launched=False,
                refusal_reason=str(result.get("refusal_reason") or "QUOTA_UNREADABLE"),
                mirror_result=result if result else {},
            ):
                adopted += 1
        else:
            continue  # no authoritative terminal answer yet
    return adopted


def _append_v3_evidence(
    db: Database,
    *,
    row: Mapping[str, Any],
    operation_id: UUID,
    result_payload: Any,
    reason: str,
    clock: Clock,
) -> UUID | None:
    """The A3 §4.1 quarantine-evidence hook: append the ``stale_artifacts`` row
    for a V3 job's uninstalled result (idempotent per (job, operation)). The
    structured output text is evidence by hash; it is never installed."""
    from microdrama.core.v3_tracks import current_revision, record_stale, resolve_fence_scope

    text = None
    if isinstance(result_payload, Mapping):
        text = result_payload.get("structured_output_text")
    sha = None
    if isinstance(text, str) and text:
        sha = hashlib.sha256(text.encode()).hexdigest()
    job_row = {
        "id": row["job_id"],
        "season_id": row["job_season_id"],
        "episode_id": row["job_episode_id"],
        "extension_id": row["job_extension_id"],
        "track": row["job_track"],
        "input": row["job_input"],
    }
    scope = resolve_fence_scope(job_row)
    if scope is None:  # pragma: no cover - the caller gates on job_track
        return None
    expected = int((row["job_input"] or {}).get("expected_content_revision") or 0)
    with db.transaction() as tx:
        return record_stale(
            tx,
            job_row=job_row,
            operation_id=operation_id,
            artifact_refs=[
                {
                    "kind": "llm.structured_output",
                    "id": str(row.get("invocation_id") or operation_id),
                    "object_key": None,
                    "sha256": sha,
                }
            ],
            receipt_refs=[],
            expected=expected,
            actual=current_revision(tx, scope),
            reason=reason,
            now=clock.now(),
        )


def settle_llm_under_recovery(
    db: Database,
    *,
    job_id: UUID,
    operation_id: UUID,
    invocation_id: str,
    record: dict | None,
    clock: Clock,
    provenance: Provenance = Provenance.LIVE_PROVIDER,
    expected_policy_identity: str | None = None,
) -> str:
    """A3 §3.2/§4.1 ``LlmStep.settle_under_recovery``'s body — the
    observation/settlement entry N3-3 requires (N3R2-2): drives the same state
    dispatch as ``ensure`` for the operation's current state against the
    gateway's answer (fetched OUTSIDE by the caller), but never under
    ``_guarded`` and structurally never calls begin/rearm/submit — a NOT_FOUND
    operation in recovery is recorded and left, never rearmed (N3R2-1).

    One transaction: ``fence_classify`` SHARE (#2/3, the ordered scope lock —
    N3R3-1) → job FOR UPDATE (#5, the audited recovery principal: no worker
    lease) → operation UPDATE (#6c) → metering mirror + quarantine evidence.
    The job stays CANCELLED (``outcome.settled_after_cancel``); a stale
    NEEDS_RECONCILIATION job whose operations are all recorded successes takes
    the existing NEEDS_RECONCILIATION→SUCCEEDED transition with
    ``outcome.quarantined`` (OQ-3). Returns the disposition: 'settled:<STATE>',
    'in_flight', 'unknown' (the operator's surface), 'not_found_left'."""
    from microdrama.contracts.enums import JobStatus
    from microdrama.core import provider_ops

    _S = ProviderOperationState
    from microdrama.core.v3_tracks import (
        current_revision,
        expected_revision_of,
        fence_classify,
        record_stale,
        resolve_fence_scope,
    )

    with db.transaction() as tx:
        job_row = tx.fetchone("SELECT * FROM jobs WHERE id = %s", (job_id,))
        if job_row is None:
            from microdrama.contracts.errors import NotFound

            raise NotFound(f"job {job_id} not found")
        scope = resolve_fence_scope(job_row)
        if scope is None:
            from microdrama.contracts.errors import WorkflowMismatch

            raise WorkflowMismatch(
                "settle_under_recovery is the V3 recovery entry; this job has no work scope",
                expected="v3",
            )
        expected = expected_revision_of(job_row)
        classification = fence_classify(tx, scope, expected=expected)
        locked_job = tx.fetchone("SELECT * FROM jobs WHERE id = %s FOR UPDATE", (job_id,))
        op_row = tx.fetchone(
            "SELECT * FROM provider_operations WHERE id = %s FOR UPDATE", (operation_id,)
        )
        if op_row is None:
            from microdrama.contracts.errors import NotFound

            raise NotFound(f"provider operation {operation_id} not found")
        state = _S(op_row["state"])

        def _finish_job_aftermath(target: _S) -> None:
            """CANCELLED stays CANCELLED with settled_after_cancel; a stale
            NEEDS_RECONCILIATION job whose linked operations are now all
            recorded successes takes the legal quarantined resolution."""
            if locked_job["status"] == JobStatus.CANCELLED.value:
                outcome = dict(locked_job["outcome"] or {})
                outcome["settled_after_cancel"] = {
                    "state": target.value,
                    "at": clock.now().isoformat(),
                }
                tx.execute(
                    "UPDATE jobs SET outcome = %s, updated_at = %s WHERE id = %s",
                    (jsonb(outcome), clock.now(), job_id),
                )

        if record is None:
            # a 404: PENDING_SUBMIT → NOT_FOUND (no-execution evidence);
            # previously accepted work → UNKNOWN for the operator (A0S-2)
            target = _S.NOT_FOUND if state is _S.PENDING_SUBMIT else _S.UNKNOWN
            if target is _S.NOT_FOUND and state is _S.PENDING_SUBMIT:
                provider_ops.record_result(
                    tx,
                    operation_id,
                    ProviderOperationResult(
                        operation_id=operation_id,
                        state=_S.NOT_FOUND,
                        error_code="GATEWAY_NO_RECORD",
                        provenance=provenance,
                    ),
                    now=clock.now(),
                )
                _finish_job_aftermath(_S.NOT_FOUND)
                return "settled:NOT_FOUND"
            if state is _S.NOT_FOUND:
                return "not_found_left"  # recorded and left, never rearmed (N3R2-1)
            if state in (_S.SUBMITTED, _S.RUNNING):
                provider_ops.record_result(
                    tx,
                    operation_id,
                    ProviderOperationResult(
                        operation_id=operation_id,
                        state=_S.UNKNOWN,
                        error_code="GATEWAY_RECORD_LOST",
                        provenance=provenance,
                    ),
                    now=clock.now(),
                )
                return "unknown"
            if state is _S.UNKNOWN:
                return "unknown"  # already the operator's surface
            # terminal states with a vanished record: nothing to settle
            _finish_job_aftermath(state)
            return f"settled:{state.value}"

        gateway_state = record.get("state")
        result = record.get("result") or {}
        if gateway_state in ("ACCEPTED", "LAUNCH_INTENT", "RUNNING", "CANCEL_REQUESTED"):
            if state is _S.PENDING_SUBMIT:
                provider_ops.record_result(
                    tx,
                    operation_id,
                    ProviderOperationResult(
                        operation_id=operation_id,
                        state=_S.SUBMITTED,
                        external_id=invocation_id,
                        provenance=provenance,
                    ),
                    now=clock.now(),
                )
            return "in_flight"
        if gateway_state == "DONE":
            target, error_code, mirror_result = _validated_adoption_result(
                db,
                invocation_id,
                record,
                result,
                expected_policy_identity=expected_policy_identity,
            )
            if state is _S.PENDING_SUBMIT:
                provider_ops.record_result(
                    tx,
                    operation_id,
                    ProviderOperationResult(
                        operation_id=operation_id,
                        state=_S.SUBMITTED,
                        external_id=invocation_id,
                        provenance=provenance,
                    ),
                    now=clock.now(),
                )
            provider_ops.record_result(
                tx,
                operation_id,
                ProviderOperationResult(
                    operation_id=operation_id,
                    state=target,
                    external_id=invocation_id,
                    error_code=error_code,
                    provenance=provenance,
                ),
                now=clock.now(),
            )
            mirror_invocation_result(tx, invocation_id, record, mirror_result, None)
            # this path is never current execution (§3.2): an adopted success is
            # always an uninstalled result — the evidence row records it, whether
            # the scope raced ahead ('stale_content_revision') or the job was
            # cancelled at an unchanged revision ('cancelled_operation_result',
            # the N3-4 equal-revision case).
            if target is _S.SUCCEEDED:
                structured = (
                    mirror_result.get("structured_output_text")
                    if isinstance(mirror_result, Mapping)
                    else None
                )
                record_stale(
                    tx,
                    job_row=job_row,
                    operation_id=operation_id,
                    artifact_refs=[
                        {
                            "kind": "llm.structured_output",
                            "id": invocation_id,
                            "object_key": None,
                            "sha256": (
                                hashlib.sha256(structured.encode()).hexdigest()
                                if isinstance(structured, str) and structured
                                else None
                            ),
                        }
                    ],
                    receipt_refs=[],
                    expected=expected,
                    actual=current_revision(tx, scope),
                    reason=(
                        "cancelled_operation_result"
                        if classification != "stale"
                        else "stale_content_revision"
                    ),
                    now=clock.now(),
                )
            _finish_job_aftermath(target)
            return f"settled:{target.value}"
        if gateway_state == "REFUSED":
            provider_ops.record_result(
                tx,
                operation_id,
                ProviderOperationResult(
                    operation_id=operation_id,
                    state=_S.REFUSED_PRELAUNCH,
                    external_id=invocation_id,
                    launched=False,
                    refusal_reason=str(result.get("refusal_reason") or "QUOTA_UNREADABLE"),
                    provenance=provenance,
                ),
                now=clock.now(),
            )
            mirror_invocation_result(tx, invocation_id, record, result or {}, None)
            _finish_job_aftermath(_S.REFUSED_PRELAUNCH)
            return "settled:REFUSED_PRELAUNCH"
        if gateway_state == "CANCELLED":
            launched_evidence = None
            if state is _S.PENDING_SUBMIT and not any(
                bool(a.get("launched")) for a in record.get("attempts") or []
            ):
                launched_evidence = False
            provider_ops.record_result(
                tx,
                operation_id,
                ProviderOperationResult(
                    operation_id=operation_id,
                    state=_S.CANCELLED,
                    external_id=invocation_id,
                    launched=launched_evidence,
                    provenance=provenance,
                ),
                now=clock.now(),
            )
            mirror_invocation_result(tx, invocation_id, record, result or {}, None)
            _finish_job_aftermath(_S.CANCELLED)
            return "settled:CANCELLED"
        if gateway_state == "UNKNOWN":
            if state in (_S.SUBMITTED, _S.RUNNING, _S.PENDING_SUBMIT):
                provider_ops.record_result(
                    tx,
                    operation_id,
                    ProviderOperationResult(
                        operation_id=operation_id,
                        state=_S.UNKNOWN,
                        provenance=provenance,
                    ),
                    now=clock.now(),
                )
            return "unknown"
        return "in_flight"


__all__ = [
    "CANCEL_EVENT_TYPE",
    "adopt_confirmed_cancels",
    "publish_llm_cancel",
    "route_llm_cancel",
]

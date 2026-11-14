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

from collections.abc import Callable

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
    Returns how many operations were adopted; unreachable gateways and
    not-yet-terminal invocations are retried on the next pass."""
    with db.transaction(readonly=True) as tx:
        rows = tx.fetchall(
            "SELECT po.id AS operation_id, po.state AS state, "
            "li.invocation_id AS invocation_id "
            "FROM llm_invocations li JOIN provider_operations po ON po.id = li.operation_id "
            "WHERE li.cancel_requested_at_ms IS NOT NULL "
            "AND po.state IN ('PENDING_SUBMIT','SUBMITTED','RUNNING') "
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
            # AD6-7: a 404 is not an answer — the gateway never knew this
            # invocation (a lost accept), so there is nothing to adopt here;
            # the sweep CONTINUES with the other operations instead of
            # aborting on a None record (round 2 raised AttributeError)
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


__all__ = [
    "CANCEL_EVENT_TYPE",
    "adopt_confirmed_cancels",
    "publish_llm_cancel",
    "route_llm_cancel",
]

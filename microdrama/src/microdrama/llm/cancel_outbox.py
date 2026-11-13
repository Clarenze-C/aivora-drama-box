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
from microdrama.llm.step import mirror_invocation_result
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


def adopt_confirmed_cancels(
    db: Database,
    client: LlmGatewayClient,
    *,
    clock: Clock,
    provenance: Provenance = Provenance.LIVE_PROVIDER,
) -> int:
    """Settle in-flight operations whose cancellation the gateway has answered
    (§5.4: CANCELLED is recorded only after the gateway confirms).

    A0-D fix1 AD-11 — the completion race: the gateway may answer the cancel
    with an already-terminal state (it completed just before the cancel
    arrived). Every authoritative terminal answer is reconciled: the job stays
    cancelled, the operation settles to what actually happened (content output
    discarded — metering only), and nothing is left in flight forever.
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
        gateway_state = (record or {}).get("state")
        result = (record or {}).get("result") or {}
        pending_submit = row["state"] == ProviderOperationState.PENDING_SUBMIT.value
        if gateway_state == "CANCELLED":
            if pending_submit and any(
                bool(a.get("launched")) for a in record.get("attempts") or []
            ):
                # §5.5(4): PENDING_SUBMIT -> CANCELLED needs gateway evidence
                # that no attempt launched; a launched attempt belongs to
                # reconciliation
                continue
            operation_result = ProviderOperationResult(
                operation_id=row["operation_id"],
                state=ProviderOperationState.CANCELLED,
                external_id=invocation_id,
                launched=False if pending_submit else None,
                provenance=provenance,
            )
            mirror = None
        elif gateway_state == "DONE" and not pending_submit:
            # the completion race: settle to what actually happened; the job is
            # terminal (CANCELLED), so the content output is discarded and only
            # the metering evidence is kept
            outcome = str(result.get("outcome") or "")
            target = (
                ProviderOperationState.SUCCEEDED
                if outcome == "SUCCEEDED"
                else ProviderOperationState.FAILED
            )
            operation_result = ProviderOperationResult(
                operation_id=row["operation_id"],
                state=target,
                external_id=invocation_id,
                error_code=None
                if target is ProviderOperationState.SUCCEEDED
                else (outcome or "LLM_FAILED"),
                provenance=provenance,
            )

            def mirror(
                tx,
                *,
                _invocation_id=invocation_id,
                _record=record,
                _result=result,  # noqa: ANN001, ANN003
            ) -> None:
                mirror_invocation_result(tx, _invocation_id, _record, _result, None)

        elif gateway_state == "REFUSED" and not pending_submit:
            operation_result = ProviderOperationResult(
                operation_id=row["operation_id"],
                state=ProviderOperationState.REFUSED_PRELAUNCH,
                external_id=invocation_id,
                launched=False,
                refusal_reason=str(result.get("refusal_reason") or "QUOTA_UNREADABLE"),
                provenance=provenance,
            )
            mirror = None
        else:
            continue  # no authoritative terminal answer yet
        with db.transaction() as tx:
            try:
                provider_ops.record_result(
                    tx, row["operation_id"], operation_result, now=clock.now()
                )
            except InvalidTransition:
                continue  # another writer settled it first
            if mirror is not None:
                mirror(tx)
        adopted += 1
    return adopted


__all__ = [
    "CANCEL_EVENT_TYPE",
    "adopt_confirmed_cancels",
    "publish_llm_cancel",
    "route_llm_cancel",
]

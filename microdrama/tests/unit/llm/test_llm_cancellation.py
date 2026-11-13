"""A0-12: cancellation forwarding (§5.4) — intent persisted in the cancel
transaction, delivered through the outbox, retried until acknowledged, and the
operation's CANCELLED recorded only after the gateway confirms."""

from __future__ import annotations

import pytest
from llm_world import make_llm_handler

from microdrama.core.events import OutboxDispatcher
from microdrama.llm.cancel_outbox import adopt_confirmed_cancels, route_llm_cancel
from microdrama.testing.fakes.llm_gateway import FakeLlmGatewayClient

pytestmark = pytest.mark.db


def _submitted_job(world):
    job_id = world.enqueue_llm_job()
    call = world.call_for(job_id)
    world.client.script_invocation(call.invocation_id, state="RUNNING")
    world.runtime(make_llm_handler(world)).run_cycle()  # SUBMITTED → WAITING_EXTERNAL
    assert world.op_row(job_id)["state"] == "SUBMITTED"
    return job_id, call


def test_cancel_persists_the_intent_and_emits_the_outbox_event(llm_world):
    world = llm_world
    job_id, call = _submitted_job(world)
    world.jobs.cancel(job_id, reason="operator stopped the run")
    job = world.job_row(job_id)
    assert job["status"] == "CANCELLED"  # the job itself, as today
    op = world.op_row(job_id)
    assert op["state"] == "SUBMITTED"  # NOT cancelled: no confirmation yet
    invocation = world.invocation_row(call.logical_call_id)
    assert invocation["cancel_requested_at_ms"] is not None
    with world.db.transaction(readonly=True) as tx:
        events = tx.fetchall(
            "SELECT payload FROM domain_events WHERE event_type = 'llm.cancel_requested' "
            "AND aggregate_id = %s",
            (job_id,),
        )
    assert len(events) == 1
    assert events[0]["payload"]["invocation_id"] == call.invocation_id
    assert events[0]["payload"]["reason"] == "operator stopped the run"


def test_the_outbox_delivers_the_cancel_and_only_then_may_the_op_settle(llm_world):
    world = llm_world
    job_id, call = _submitted_job(world)
    world.jobs.cancel(job_id, reason="stop")
    delivered: list = []
    dispatcher = OutboxDispatcher(
        world.db,
        transport="llm_gateway_cancel",
        publish=route_llm_cancel(world.client, lambda event: delivered.append(event)),
    )
    # one dispatcher drains every pending event in global order: the cancel is
    # routed to the gateway (§5.4), everything else to the default sink
    dispatched = dispatcher.dispatch_pending()
    assert dispatched >= 1
    assert world.client.cancels == [call.invocation_id]
    with world.db.transaction(readonly=True) as tx:
        cancel_dispatched = tx.fetchone(
            "SELECT 1 AS present FROM domain_events e JOIN event_dispatches d "
            "ON d.event_id = e.event_id WHERE e.event_type = 'llm.cancel_requested' "
            "AND e.aggregate_id = %s AND d.transport = 'llm_gateway_cancel'",
            (job_id,),
        )
    assert cancel_dispatched is not None
    assert dispatcher.dispatch_pending() == 0  # idempotent: nothing pending remains
    # the gateway now shows CANCELLED: the consumer adopts the confirmation —
    # a cancelled job is terminal and never claimed again, so no worker poll
    # can record it (§5.4: CANCELLED only after the gateway confirms)
    world.client.script[call.invocation_id].state = "CANCELLED"
    assert adopt_confirmed_cancels(world.db, world.client, clock=world.clock) == 1
    assert adopt_confirmed_cancels(world.db, world.client, clock=world.clock) == 0
    assert world.op_row(job_id)["state"] == "CANCELLED"


def test_a_delivery_failure_stays_pending_and_retries_after_the_outage(llm_world):
    world = llm_world
    job_id, call = _submitted_job(world)
    world.jobs.cancel(job_id, reason="stop")
    world.client.down = "after_send"  # the gateway outage
    dispatcher = OutboxDispatcher(
        world.db,
        transport="llm_gateway_cancel",
        publish=route_llm_cancel(world.client, lambda event: None),
    )
    with pytest.raises(Exception, match="after send"):
        dispatcher.dispatch_pending()
    # nothing marked dispatched: the intent is not lost
    with world.db.transaction(readonly=True) as tx:
        pending = tx.fetchone(
            "SELECT count(*) AS n FROM domain_events e WHERE event_type = 'llm.cancel_requested' "
            "AND NOT EXISTS (SELECT 1 FROM event_dispatches d WHERE d.event_id = e.event_id)"
        )
    assert pending["n"] == 1
    world.client.down = None  # the outage ends
    assert dispatcher.dispatch_pending() == 1
    assert world.client.cancels == [call.invocation_id]


def test_ad3_cancellation_forwards_without_a_recorded_external_id(llm_world):
    """AD-3: a pending-submit crash leaves ``external_id`` NULL — the cancel
    transaction still forwards the intent by recovering the invocation id from
    ``llm_invocations.operation_id``."""
    from microdrama.llm.gateway_client import GatewayTransportError

    world = llm_world
    job_id = world.enqueue_llm_job()
    call = world.call_for(job_id)
    world.client.script_invocation(call.invocation_id, state="ACCEPTED")
    inner = world.client

    class LostAck:
        def accept(self, invocation_id, request_text):
            inner.accept(invocation_id, request_text)
            raise GatewayTransportError("the acknowledgement was lost", not_sent=False)

        def get_status(self, invocation_id):
            raise GatewayTransportError("the bounded GET is unreachable", not_sent=False)

        def __getattr__(self, name):
            return getattr(inner, name)

    world.step._client = LostAck()
    world.runtime(make_llm_handler(world)).run_cycle()
    assert world.op_row(job_id)["state"] == "PENDING_SUBMIT"
    assert world.op_row(job_id)["external_id"] is None
    # the operator cancels while the mid-step worker still holds the job (the
    # window before the janitor quarantines the expired lease)
    with world.db.transaction() as tx:
        tx.execute(
            "UPDATE jobs SET status = 'RUNNING', lease_owner = 'worker-1', "
            "lease_expires_at = now() + interval '5 minutes' WHERE id = %s",
            (job_id,),
        )
    world.jobs.cancel(job_id, reason="operator stopped the run")
    invocation = world.invocation_row(call.logical_call_id)
    assert invocation["cancel_requested_at_ms"] is not None  # forwarded anyway
    with world.db.transaction(readonly=True) as tx:
        events = tx.fetchall(
            "SELECT payload FROM domain_events WHERE event_type = 'llm.cancel_requested' "
            "AND aggregate_id = %s",
            (job_id,),
        )
    assert len(events) == 1
    assert events[0]["payload"]["invocation_id"] == call.invocation_id
    # the outbox delivers it and the consumer adopts the confirmation (no
    # attempt ever launched: the PENDING_SUBMIT -> CANCELLED evidence holds)
    dispatcher = OutboxDispatcher(
        world.db,
        transport="llm_gateway_cancel",
        publish=route_llm_cancel(world.client, lambda event: None),
    )
    assert dispatcher.dispatch_pending() >= 1
    world.client.script[call.invocation_id].state = "CANCELLED"
    assert adopt_confirmed_cancels(world.db, world.client, clock=world.clock) == 1
    assert world.op_row(job_id)["state"] == "CANCELLED"


def test_ad11_a_completion_race_settles_the_operation_and_discards_content(llm_world):
    """AD-11: the gateway completes just before the cancel arrives. Delivery is
    acknowledged with the existing DONE state — the adoption must reconcile
    that authoritative terminal answer: the operation settles (nothing left in
    flight), the job stays cancelled, and the content output is discarded."""
    world = llm_world
    job_id, call = _submitted_job(world)
    # the gateway finished between the submit and the cancel
    record = world.client.script[call.invocation_id]
    record.state = "DONE"
    record.result = FakeLlmGatewayClient.succeeded_result(
        call.invocation_id, {"line": "จบก่อน", "confidence": 0.5}
    )
    world.jobs.cancel(job_id, reason="operator stopped the run")
    dispatcher = OutboxDispatcher(
        world.db,
        transport="llm_gateway_cancel",
        publish=route_llm_cancel(world.client, lambda event: None),
    )
    assert dispatcher.dispatch_pending() >= 1  # the DONE answer acknowledges delivery
    assert adopt_confirmed_cancels(world.db, world.client, clock=world.clock) == 1
    op = world.op_row(job_id)
    assert op["state"] == "SUCCEEDED"  # settled from the authoritative answer
    assert world.job_row(job_id)["status"] == "CANCELLED"  # the job stays cancelled
    invocation = world.invocation_row(call.logical_call_id)
    # metering is kept, the content output is discarded (§4.3)
    assert invocation["structured_output_text"] is None
    assert invocation["cost_estimate_microusd"] == 1250
    assert adopt_confirmed_cancels(world.db, world.client, clock=world.clock) == 0

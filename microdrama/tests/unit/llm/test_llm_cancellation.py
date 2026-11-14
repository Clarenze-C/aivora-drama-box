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


# --- A0-D fix2 AD5-4/AD5-7/AD5-8: validated, mirrored, unstranded adoption ------------------


def _cancel_and_deliver(world, job_id):
    world.jobs.cancel(job_id, reason="operator stopped the run")
    dispatcher = OutboxDispatcher(
        world.db,
        transport="llm_gateway_cancel",
        publish=route_llm_cancel(world.client, lambda event: None),
    )
    assert dispatcher.dispatch_pending() >= 1


def test_ad5_4_adoption_validates_before_adopting_a_bare_success(llm_world):
    """AD5-4: the adoption chose success solely from ``outcome`` — a probe
    adopting ``{"outcome": "SUCCEEDED"}`` (no envelope, output or hash) settled
    SUCCEEDED without ever calling the shared validator."""
    world = llm_world
    job_id, call = _submitted_job(world)
    record = world.client.script[call.invocation_id]
    record.state = "DONE"
    record.result = {"outcome": "SUCCEEDED"}  # a bare success: no envelope at all
    record.attempts = [{"attempt": 1, "launched": True}]
    _cancel_and_deliver(world, job_id)
    assert (
        adopt_confirmed_cancels(
            world.db, world.client, clock=world.clock, expected_policy_identity="fake-identity"
        )
        == 1
    )
    op = world.op_row(job_id)
    assert op["state"] == "FAILED" and op["last_result"]["error_code"] == "INVALID_OUTPUT"
    invocation = world.invocation_row(call.logical_call_id)
    assert invocation["structured_output_text"] is None  # nothing was adopted


def test_ad5_7_cancellation_adoption_mirrors_the_attempt_and_its_quota(llm_world):
    """AD5-7: the CANCELLED adoption set ``mirror=None`` — the settled attempt
    (and the metering its result carried) never reached the records."""
    import uuid as uuid_mod

    world = llm_world
    job_id, call = _submitted_job(world)
    record = world.client.script[call.invocation_id]
    cancelled_result = FakeLlmGatewayClient.succeeded_result(call.invocation_id, {"line": "x"})
    cancelled_result.update(
        {
            "outcome": "CANCELLED",
            "quota_before": {
                "5h_bp": 500,
                "5h_reset_ms": 1_800_000_000_000,
                "week_bp": 100,
                "week_reset_ms": 1_900_000_000_000,
            },
            "quota_after": {
                "5h_bp": 510,
                "5h_reset_ms": 1_800_000_000_000,
                "week_bp": 110,
                "week_reset_ms": 1_900_000_000_000,
            },
        }
    )
    record.state = "CANCELLED"
    record.result = cancelled_result
    record.attempts = [{"attempt": 1, "launched": True, "outcome": "CANCELLED"}]
    _cancel_and_deliver(world, job_id)
    assert (
        adopt_confirmed_cancels(
            world.db, world.client, clock=world.clock, expected_policy_identity="fake-identity"
        )
        == 1
    )
    assert world.op_row(job_id)["state"] == "CANCELLED"
    with world.db.transaction(readonly=True) as tx:
        attempts = tx.fetchall(
            "SELECT attempt, outcome FROM llm_invocation_attempts WHERE invocation_id = %s",
            (uuid_mod.UUID(call.invocation_id),),
        )
        quotas = tx.fetchall(
            "SELECT attempt, five_hour_before_bp FROM quota_observations WHERE invocation_id = %s",
            (uuid_mod.UUID(call.invocation_id),),
        )
    assert [(a["attempt"], a["outcome"]) for a in attempts] == [(1, "CANCELLED")]
    assert [(q["attempt"], q["five_hour_before_bp"]) for q in quotas] == [(1, 500)]


# --- A0-D fix2 AD5-8: pending-submit cancellation races are never stranded -------------------


def _pending_submit_job(world):
    """A cancelled job whose operation is still PENDING_SUBMIT (the submit POST
    may or may not have reached the gateway — the ack was lost)."""
    from microdrama.llm.gateway_client import GatewayTransportError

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
    world.step._client = inner
    # the operator cancels while the mid-step worker still holds the job (the
    # window before the janitor quarantines the expired lease), as in AD-3
    with world.db.transaction() as tx:
        tx.execute(
            "UPDATE jobs SET status = 'RUNNING', lease_owner = 'worker-1', "
            "lease_expires_at = now() + interval '5 minutes' WHERE id = %s",
            (job_id,),
        )
    _cancel_and_deliver(world, job_id)
    return job_id, call


def test_ad5_8_a_launched_cancel_ack_loss_settles_through_submission(llm_world):
    """AD5-8: the gateway CANCELLED a launched attempt, but the op sat at
    PENDING_SUBMIT — round 1 skipped it forever (§5.5(4) guarded the direct
    edge), leaving the cancelled job's blocking operation stranded."""
    world = llm_world
    job_id, call = _pending_submit_job(world)
    record = world.client.script[call.invocation_id]
    record.state = "CANCELLED"
    record.attempts = [{"attempt": 1, "launched": True, "outcome": "CANCELLED"}]
    assert adopt_confirmed_cancels(world.db, world.client, clock=world.clock) == 1
    assert world.op_row(job_id)["state"] == "CANCELLED"  # settled, not stranded
    assert world.job_row(job_id)["status"] == "CANCELLED"
    assert adopt_confirmed_cancels(world.db, world.client, clock=world.clock) == 0


def test_ad5_8_b_a_pending_submit_completion_race_settles(llm_world):
    """AD5-8: the lost-ack POST actually reached the gateway and the call
    completed before the cancel — the adoption settles the DONE answer through
    the legal submission transition; content stays discarded."""
    world = llm_world
    job_id, call = _pending_submit_job(world)
    record = world.client.script[call.invocation_id]
    record.state = "DONE"
    record.result = FakeLlmGatewayClient.succeeded_result(
        call.invocation_id, {"line": "done anyway", "confidence": 0.5}
    )
    record.attempts = [{"attempt": 1, "launched": True, "outcome": "SUCCEEDED"}]
    assert (
        adopt_confirmed_cancels(
            world.db, world.client, clock=world.clock, expected_policy_identity="fake-identity"
        )
        == 1
    )
    op = world.op_row(job_id)
    assert op["state"] == "SUCCEEDED" and op["external_id"] == call.invocation_id
    invocation = world.invocation_row(call.logical_call_id)
    assert invocation["structured_output_text"] is None  # content discarded
    assert invocation["cost_estimate_microusd"] == 1250  # metering kept


def test_ad5_8_c_a_pending_submit_refusal_settles(llm_world):
    """AD5-8: the lost-ack POST was refused at admission — the adoption settles
    REFUSED_PRELAUNCH through SUBMITTED with its evidence."""
    world = llm_world
    job_id, call = _pending_submit_job(world)
    record = world.client.script[call.invocation_id]
    record.state = "REFUSED"
    record.result = {"outcome": "REFUSED", "launched": False, "refusal_reason": "QUOTA_5H"}
    record.attempts = [
        {"attempt": 1, "launched": False, "outcome": "REFUSED", "refusal_reason": "QUOTA_5H"}
    ]
    assert adopt_confirmed_cancels(world.db, world.client, clock=world.clock) == 1
    op = world.op_row(job_id)
    assert op["state"] == "REFUSED_PRELAUNCH"
    assert op["last_result"]["refusal_reason"] == "QUOTA_5H"


# --- A0-D fix3 AD6-4: recovery binds to the invocation's OWN frozen identity ------------------


def test_ad6_4_a_adoption_binds_done_validation_to_the_frozen_identity(llm_world):
    """AD6-4: the DONE validation's identity came from the caller's CURRENT
    configuration — with the call frozen under identity A and the adoption run
    configured for identity B, a result claiming B was adopted SUCCEEDED
    (round 2). The binding is the invocation's OWN persisted frozen identity:
    a foreign claim settles FAILED/INVALID_OUTPUT whatever the configuration
    says."""
    world = llm_world
    job_id, call = _submitted_job(world)  # frozen identity: fake-identity (A)
    record = world.client.script[call.invocation_id]
    hijacked = FakeLlmGatewayClient.succeeded_result(call.invocation_id, {"line": "x"})
    hijacked["policy_identity"] = "sha256:someone-else"  # claims B
    record.state = "DONE"
    record.result = hijacked
    record.attempts = [{"attempt": 1, "launched": True}]
    _cancel_and_deliver(world, job_id)
    assert (
        adopt_confirmed_cancels(
            world.db,
            world.client,
            clock=world.clock,
            expected_policy_identity="sha256:someone-else",  # the moved-on config
        )
        == 1
    )
    op = world.op_row(job_id)
    assert op["state"] == "FAILED" and op["last_result"]["error_code"] == "INVALID_OUTPUT"
    assert world.invocation_row(call.logical_call_id)["structured_output_text"] is None


def test_ad6_4_b_adoption_with_no_configured_identity_still_binds(llm_world):
    """AD6-4: omitting the configuration entirely must not accept foreign
    identities either — the frozen identity binds (round 2 fell back to None
    and validated nothing)."""
    world = llm_world
    job_id, call = _submitted_job(world)  # frozen identity: fake-identity
    record = world.client.script[call.invocation_id]
    hijacked = FakeLlmGatewayClient.succeeded_result(call.invocation_id, {"line": "x"})
    hijacked["policy_identity"] = "sha256:someone-else"
    record.state = "DONE"
    record.result = hijacked
    record.attempts = [{"attempt": 1, "launched": True}]
    _cancel_and_deliver(world, job_id)
    assert adopt_confirmed_cancels(world.db, world.client, clock=world.clock) == 1
    op = world.op_row(job_id)
    assert op["state"] == "FAILED" and op["last_result"]["error_code"] == "INVALID_OUTPUT"


# --- A0-D fix3 AD6-7: a gateway 404 never aborts the cancellation sweep -----------------------


def test_ad6_7_a_gateway_404_is_skipped_and_the_sweep_continues(llm_world):
    """AD6-7: a 404 status (``get_status`` → None) hit the unconditional
    ``record.get`` and raised AttributeError, aborting the whole sweep
    (round 2). A record the gateway never had is skipped explicitly; the
    OTHER operations in the same pass still settle."""

    world = llm_world
    job_a, call_a = _submitted_job(world)
    job_b, call_b = _submitted_job(world)
    # A cancels first (the sweep visits it first), then B
    world.jobs.cancel(job_a, reason="stop a")
    world.jobs.cancel(job_b, reason="stop b")

    class _StatusMissingClient:
        """The gateway answers A's cancel but no longer knows A on STATUS
        (a lost accept): get_status 404 → None, everything else proxies."""

        def __init__(self, inner, missing):
            self._inner = inner
            self._missing = missing

        def get_status(self, invocation_id):
            if invocation_id in self._missing:
                self._inner.calls.append(("get", invocation_id))
                return None
            return self._inner.get_status(invocation_id)

        def __getattr__(self, name):
            return getattr(self._inner, name)

    record_b = world.client.script[call_b.invocation_id]
    cancelled = FakeLlmGatewayClient.succeeded_result(call_b.invocation_id, {"line": "x"})
    cancelled.update({"outcome": "CANCELLED", "launched": False})
    record_b.state = "CANCELLED"
    record_b.result = cancelled
    record_b.attempts = [{"attempt": 1, "launched": False, "outcome": "CANCELLED"}]
    dispatcher = OutboxDispatcher(
        world.db,
        transport="llm_gateway_cancel",
        publish=route_llm_cancel(world.client, lambda event: None),
    )
    assert dispatcher.dispatch_pending() >= 2
    # the sweep neither raises nor stops at the 404: B is adopted in the same pass
    client = _StatusMissingClient(world.client, {call_a.invocation_id})
    assert adopt_confirmed_cancels(world.db, client, clock=world.clock) == 1
    assert world.op_row(job_b)["state"] == "CANCELLED"
    with world.db.transaction(readonly=True) as tx:
        rows = tx.fetchall(
            "SELECT po.id, po.state FROM provider_operations po "
            "JOIN jobs j ON j.id = po.job_id WHERE j.id IN (%s, %s)",
            (job_a, job_b),
        )
    assert {r["state"] for r in rows} == {"SUBMITTED", "CANCELLED"}

"""A0-9: the auto-reconciler (§5.3) — every table row, under its own lease, and
never a re-queue while an operation is in flight (A0S-1/A0S-2)."""

from __future__ import annotations

import pytest
from llm_world import LlmWorld, make_llm_handler

from microdrama.contracts.principals import Principal
from microdrama.llm.reconciler import LlmReconciler, reconciler_principal
from microdrama.testing.fakes.llm_gateway import FakeLlmGatewayClient

pytestmark = pytest.mark.db


def _quarantined_job(world: LlmWorld, *, gateway_state: str = "RUNNING"):
    """Drive a job into NEEDS_RECONCILIATION with an in-flight llm op: submit,
    then expire the worker lease and run the janitor."""
    job_id = world.enqueue_llm_job()
    call = world.call_for(job_id)
    world.client.script_invocation(call.invocation_id, state=gateway_state)
    runtime = world.runtime(make_llm_handler(world))
    runtime.run_cycle()  # SUBMITTED → WAITING_EXTERNAL (no lease held)
    # force the ambiguity: the operation is SUBMITTED but the job must be
    # NEEDS_RECONCILIATION — a mid-poll crash is modelled by resolving the job
    # through the operator path the janitor produces: expire a RUNNING lease.
    with world.db.transaction() as tx:
        tx.execute(
            "UPDATE jobs SET status = 'RUNNING', lease_owner = 'worker-1', "
            "lease_expires_at = %s WHERE id = %s",
            (world.clock.now(), job_id),
        )
    world.clock.advance(ms=1)
    world.jobs.requeue_expired()  # in-flight op → NEEDS_RECONCILIATION
    assert world.job_row(job_id)["status"] == "NEEDS_RECONCILIATION"
    return job_id, call


def test_reconciler_resumes_submitted_to_running_and_waits(llm_world):
    world = llm_world
    job_id, call = _quarantined_job(world)
    record = world.client.script[call.invocation_id]
    record.state = "RUNNING"
    from microdrama.contracts.enums import Provenance

    reconciler = LlmReconciler(
        world.jobs,
        world.db,
        world.client,
        world.clock,
        provenance=Provenance.FAKE_SYNTHETIC,
    )
    actions = reconciler.reconcile_due()
    assert [a.action for a in actions] == ["RUNNING_WAIT"]
    assert world.op_row(job_id)["state"] == "RUNNING"  # SUBMITTED → RUNNING, legal
    job = world.job_row(job_id)
    assert job["status"] == "WAITING_EXTERNAL" and job["lease_owner"] is None
    # the reconciler never repeats the observation: the job left reconciliation
    # (WAITING_EXTERNAL, no lease), so a second pass finds nothing to do
    world.clock.advance(ms=5_000)
    assert reconciler.reconcile_due() == []
    with world.db.transaction(readonly=True) as tx:
        transitions = tx.fetchall(
            "SELECT payload->>'to' AS target FROM domain_events "
            "WHERE event_type = 'provider_operation.state_changed' AND aggregate_id = %s",
            (world.op_row(job_id)["id"],),
        )
    targets = [t["target"] for t in transitions]
    assert targets.count("RUNNING") == 1  # never moved RUNNING back or repeated


def test_reconciler_settles_a_done_result_and_the_handler_adopts_it(llm_world):
    world = llm_world
    job_id, call = _quarantined_job(world)
    record = world.client.script[call.invocation_id]
    record.state = "DONE"
    record.result = FakeLlmGatewayClient.succeeded_result(
        call.invocation_id, {"line": "กลับมา", "confidence": 0.5}
    )
    from microdrama.contracts.enums import Provenance

    reconciler = LlmReconciler(
        world.jobs,
        world.db,
        world.client,
        world.clock,
        provenance=Provenance.FAKE_SYNTHETIC,
    )
    assert [a.action for a in reconciler.reconcile_due()] == ["DONE_SETTLED"]
    assert world.op_row(job_id)["state"] == "SUCCEEDED"
    invocation = world.invocation_row(call.logical_call_id)
    assert invocation["structured_output_text"] == record.result["structured_output_text"]
    # settled: the reconciler's short lease expires and the janitor requeues the
    # job; the ordinary worker then replays the terminal operation (the requeue
    # keeps the job's earlier run_after — the next poll boundary — so claim
    # happens once time passes it)
    world.clock.advance(ms=3_000)
    world.jobs.requeue_expired()
    assert world.job_row(job_id)["status"] == "QUEUED"
    world.clock.advance(ms=5_000)  # past the stale run_after from the last WaitExternal
    runtime = world.runtime(make_llm_handler(world))
    runtime.run_cycle()
    assert world.job_row(job_id)["status"] == "SUCCEEDED"


def test_reconciler_takes_a_refused_result_to_refused_prelaunch(llm_world):
    world = llm_world
    job_id, call = _quarantined_job(world)
    record = world.client.script[call.invocation_id]
    record.state = "REFUSED"
    record.result = {"outcome": "REFUSED", "launched": False, "refusal_reason": "QUOTA_5H"}
    from microdrama.contracts.enums import Provenance

    reconciler = LlmReconciler(
        world.jobs,
        world.db,
        world.client,
        world.clock,
        provenance=Provenance.FAKE_SYNTHETIC,
    )
    assert [a.action for a in reconciler.reconcile_due()] == ["REFUSED_PRELAUNCH_SETTLED"]
    op = world.op_row(job_id)
    assert op["state"] == "REFUSED_PRELAUNCH"
    assert op["last_result"]["refusal_reason"] == "QUOTA_5H"
    assert op["last_result"]["launched"] is False


def test_reconciler_takes_cancelled_and_requeues_for_the_handler(llm_world):
    world = llm_world
    job_id, call = _quarantined_job(world)
    world.client.script[call.invocation_id].state = "CANCELLED"
    from microdrama.contracts.enums import Provenance

    reconciler = LlmReconciler(
        world.jobs,
        world.db,
        world.client,
        world.clock,
        provenance=Provenance.FAKE_SYNTHETIC,
    )
    assert [a.action for a in reconciler.reconcile_due()] == ["CANCELLED_SETTLED"]
    assert world.op_row(job_id)["state"] == "CANCELLED"
    world.clock.advance(ms=3_000)
    world.jobs.requeue_expired()
    assert world.job_row(job_id)["status"] == "QUEUED"
    world.clock.advance(ms=5_000)  # past the stale run_after from the last WaitExternal
    world.runtime(make_llm_handler(world)).run_cycle()  # replay → Failed("CANCELLED")
    job = world.job_row(job_id)
    assert job["status"] == "FAILED" and job["error_code"] == "CANCELLED"


def test_vanished_accepted_work_becomes_unknown_never_not_found(llm_world):
    world = llm_world
    job_id, call = _quarantined_job(world)
    del world.client.script[call.invocation_id]  # the gateway answers 404
    from microdrama.contracts.enums import Provenance

    reconciler = LlmReconciler(
        world.jobs,
        world.db,
        world.client,
        world.clock,
        provenance=Provenance.FAKE_SYNTHETIC,
    )
    assert [a.action for a in reconciler.reconcile_due()] == ["VANISHED_UNKNOWN"]
    assert world.op_row(job_id)["state"] == "UNKNOWN"
    assert world.job_row(job_id)["status"] == "NEEDS_RECONCILIATION"  # for the operator
    # and a later pass never touches a job with an UNKNOWN operation
    assert reconciler.reconcile_due() == []


def test_pending_submit_with_a_record_submits_and_waits(llm_world):
    world = llm_world
    job_id, call = _quarantined_job(world, gateway_state="ACCEPTED")
    # force the operation back to PENDING_SUBMIT (the crash-before-accept case)
    with world.db.transaction() as tx:
        tx.execute(
            "UPDATE provider_operations SET state = 'PENDING_SUBMIT' "
            "WHERE job_id = %s AND state = 'SUBMITTED'",
            (job_id,),
        )
    world.client.script[call.invocation_id].state = "RUNNING"
    from microdrama.contracts.enums import Provenance

    reconciler = LlmReconciler(
        world.jobs,
        world.db,
        world.client,
        world.clock,
        provenance=Provenance.FAKE_SYNTHETIC,
    )
    assert [a.action for a in reconciler.reconcile_due()] == ["SUBMITTED_WAIT"]
    assert world.op_row(job_id)["state"] == "SUBMITTED"
    assert world.job_row(job_id)["status"] == "WAITING_EXTERNAL"


def test_pending_submit_with_a_404_settles_not_found(llm_world):
    world = llm_world
    job_id, call = _quarantined_job(world, gateway_state="ACCEPTED")
    with world.db.transaction() as tx:
        tx.execute(
            "UPDATE provider_operations SET state = 'PENDING_SUBMIT' "
            "WHERE job_id = %s AND state = 'SUBMITTED'",
            (job_id,),
        )
    del world.client.script[call.invocation_id]
    from microdrama.contracts.enums import Provenance

    reconciler = LlmReconciler(
        world.jobs,
        world.db,
        world.client,
        world.clock,
        provenance=Provenance.FAKE_SYNTHETIC,
    )
    assert [a.action for a in reconciler.reconcile_due()] == ["NOT_FOUND_SETTLED"]
    assert world.op_row(job_id)["state"] == "NOT_FOUND"
    world.clock.advance(ms=3_000)
    world.jobs.requeue_expired()  # settled → the ordinary requeue path
    assert world.job_row(job_id)["status"] == "QUEUED"


def test_an_unreachable_gateway_changes_nothing_and_never_resumes(llm_world):
    world = llm_world
    job_id, _ = _quarantined_job(world)
    world.client.down = "connect"
    from microdrama.contracts.enums import Provenance

    reconciler = LlmReconciler(
        world.jobs,
        world.db,
        world.client,
        world.clock,
        provenance=Provenance.FAKE_SYNTHETIC,
    )
    assert [a.action for a in reconciler.reconcile_due()] == ["UNREACHABLE"]
    job = world.job_row(job_id)
    assert job["status"] == "NEEDS_RECONCILIATION"  # untouched: no lease, no queue
    assert job["lease_owner"] is None


def test_the_reconciler_uses_the_audited_scheduler_principal():
    principal = reconciler_principal()
    assert isinstance(principal, Principal)
    assert principal.kind.value == "SCHEDULER"


def test_a_pending_llm_job_past_the_lease_waits_external_without_a_lease(llm_world):
    """A0-9: real time past the 300 s lease while pending → WAITING_EXTERNAL with
    no lease; the late result is adopted on the next poll."""
    world = llm_world
    job_id = world.enqueue_llm_job()
    call = world.call_for(job_id)
    world.client.script_invocation(call.invocation_id, state="RUNNING")
    runtime = world.runtime(make_llm_handler(world), lease_ms=300_000)
    runtime.run_cycle()  # SUBMITTED → WAITING_EXTERNAL
    job = world.job_row(job_id)
    assert job["status"] == "WAITING_EXTERNAL" and job["lease_owner"] is None
    assert world.jobs.requeue_expired() == 0  # nothing RUNNING: no janitor action
    world.clock.advance(seconds=400)  # real time well past 300 s
    record = world.client.script[call.invocation_id]
    record.state = "DONE"
    record.result = FakeLlmGatewayClient.succeeded_result(
        call.invocation_id, {"line": "ช้าแต่ถึง", "confidence": 0.5}
    )
    runtime.run_cycle()  # the late result is adopted
    assert world.job_row(job_id)["status"] == "SUCCEEDED"


def test_forced_lease_loss_mid_step_writes_nothing_and_finishes_nothing(llm_world):
    """A0-9: forced lease loss mid-step → no guarded write, no finish(); the
    janitor quarantines; the reconciler resolves it under its own authority."""
    world = llm_world
    job_id = world.enqueue_llm_job()
    call = world.call_for(job_id)
    world.client.script_invocation(call.invocation_id, state="RUNNING")

    class LeaseBomb:
        """The gateway answer arrives after the lease has expired."""

        def __init__(self, inner, clock):
            self.inner = inner
            self.clock = clock

        def get_status(self, invocation_id):
            self.clock.advance(seconds=400)  # the lease (300 s) is gone
            return self.inner.get_status(invocation_id)

        def __getattr__(self, name):
            return getattr(self.inner, name)

    runtime = world.runtime(make_llm_handler(world), lease_ms=300_000)
    runtime.run_cycle()  # submit → SUBMITTED → WAITING_EXTERNAL
    assert world.op_row(job_id)["state"] == "SUBMITTED"
    world.clock.advance(ms=5_000)
    world.step._client = LeaseBomb(world.client, world.clock)
    report = runtime.run_cycle()  # the poll's guarded write finds the lease gone
    assert report.reports[0].action == "LEASE_LOST"
    job = world.job_row(job_id)
    assert job["status"] == "RUNNING"  # no finish happened
    assert world.op_row(job_id)["state"] == "SUBMITTED"  # no guarded write
    # the janitor quarantines the expired job with the operation in flight
    world.clock.advance(seconds=1)
    world.jobs.requeue_expired()
    assert world.job_row(job_id)["status"] == "NEEDS_RECONCILIATION"
    # the reconciler resolves it under its own lease: the record exists and is
    # running → SUBMITTED moves to RUNNING (a legal observation), then it waits
    world.step._client = world.client
    from microdrama.contracts.enums import Provenance

    reconciler = LlmReconciler(
        world.jobs,
        world.db,
        world.client,
        world.clock,
        provenance=Provenance.FAKE_SYNTHETIC,
    )
    assert [a.action for a in reconciler.reconcile_due()] == ["RUNNING_WAIT"]
    assert world.job_row(job_id)["status"] == "WAITING_EXTERNAL"

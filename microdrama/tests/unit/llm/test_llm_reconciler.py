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
    # A0-D fix1 AD-4: settled work is resumed under the reconciler's own lease —
    # WAITING_EXTERNAL, no janitor requeue, no attempt burn — and the ordinary
    # worker replays the terminal operation on the next claim
    assert world.job_row(job_id)["status"] == "WAITING_EXTERNAL"
    world.jobs.requeue_expired()  # a janitor pass changes nothing
    world.clock.advance(ms=5_000)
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
    # A0-D fix1 AD-4: the reconciler applies the handler's replay outcome under
    # its own lease — Failed("CANCELLED") directly, no janitor, no requeue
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
    # A0-D fix1 AD-4: the handler resumes under the reconciler's lease — the
    # next claim rearms the operation and resubmits (§5.1/§5.3)
    assert world.job_row(job_id)["status"] == "WAITING_EXTERNAL"
    world.clock.advance(ms=5_000)
    world.client.script_invocation(call.invocation_id, state="ACCEPTED")
    world.runtime(make_llm_handler(world)).run_cycle()  # rearm → submit → SUBMITTED
    assert world.op_row(job_id)["state"] == "SUBMITTED"
    assert world.op_row(job_id)["attempt"] == 2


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


# --- A0-D fix1: AD-3 / AD-4 / AD-5 / AD-13 ------------------------------------------------


def _lost_ack_job(world):
    """The REAL pending-submit crash condition (AD-3): the operation never
    recorded its SUBMITTED write, so ``external_id`` is NULL — the POST was
    accepted by the gateway but the acknowledgement was lost, and the bounded
    GET was unreachable. The invocation id exists only on llm_invocations."""
    from microdrama.llm.gateway_client import GatewayTransportError

    job_id = world.enqueue_llm_job()
    call = world.call_for(job_id)
    world.client.script_invocation(call.invocation_id, state="ACCEPTED")
    inner = world.client

    class LostAck:
        def accept(self, invocation_id, request_text):
            inner.accept(invocation_id, request_text)  # the POST made it
            raise GatewayTransportError("the acknowledgement was lost", not_sent=False)

        def get_status(self, invocation_id):
            raise GatewayTransportError("the bounded GET is unreachable", not_sent=False)

        def __getattr__(self, name):
            return getattr(inner, name)

    world.step._client = LostAck()
    world.runtime(make_llm_handler(world)).run_cycle()
    assert world.job_row(job_id)["status"] == "NEEDS_RECONCILIATION"
    assert world.op_row(job_id)["state"] == "PENDING_SUBMIT"
    assert world.op_row(job_id)["external_id"] is None  # the real crash shape
    return job_id, call


def _reconciler(world):
    from microdrama.contracts.enums import Provenance

    return LlmReconciler(
        world.jobs,
        world.db,
        world.client,
        world.clock,
        provenance=Provenance.FAKE_SYNTHETIC,
    )


def test_ad3_a_pending_submit_crash_is_recovered_from_llm_invocations(llm_world):
    world = llm_world
    job_id, call = _lost_ack_job(world)
    assert [a.action for a in _reconciler(world).reconcile_due()] == ["SUBMITTED_WAIT"]
    op = world.op_row(job_id)
    assert op["state"] == "SUBMITTED"
    assert op["external_id"] == call.invocation_id  # recovered and persisted
    assert world.job_row(job_id)["status"] == "WAITING_EXTERNAL"


def test_ad4_completed_work_at_max_attempts_is_adopted_not_lease_expired(llm_world):
    world = llm_world
    job_id, call = _quarantined_job(world)
    with world.db.transaction() as tx:
        tx.execute("UPDATE jobs SET attempt = max_attempts WHERE id = %s", (job_id,))
    record = world.client.script[call.invocation_id]
    record.state = "DONE"
    record.result = FakeLlmGatewayClient.succeeded_result(
        call.invocation_id, {"line": "จบที่ห้า", "confidence": 0.5}
    )
    assert [a.action for a in _reconciler(world).reconcile_due()] == ["DONE_SETTLED"]
    # settled under the reconciler's own lease: the handler resumes on the
    # next claim — the janitor never sees an expired RUNNING lease, so work at
    # max_attempts is adopted instead of FAILED/LEASE_EXPIRED
    job = world.job_row(job_id)
    assert job["status"] == "WAITING_EXTERNAL"
    world.jobs.requeue_expired()  # a janitor pass changes nothing
    assert world.job_row(job_id)["status"] == "WAITING_EXTERNAL"
    world.clock.advance(ms=5_000)
    world.runtime(make_llm_handler(world)).run_cycle()
    job = world.job_row(job_id)
    assert job["status"] == "SUCCEEDED" and job["error_code"] is None
    assert world.op_row(job_id)["state"] == "SUCCEEDED"


def test_ad4_refusal_recovery_keeps_the_quota_deferral_timing(llm_world):
    world = llm_world
    job_id, call = _quarantined_job(world)
    now_ms = int(world.clock.now().timestamp() * 1000)
    record = world.client.script[call.invocation_id]
    record.state = "REFUSED"
    record.result = {
        "outcome": "REFUSED",
        "launched": False,
        "refusal_reason": "QUOTA_5H",
        "retry_at_ms": now_ms + 600_000,
    }
    record.attempts = [{"attempt": 1, "launched": False, "refusal_reason": "QUOTA_5H"}]
    calls_before = list(world.client.calls)
    assert [a.action for a in _reconciler(world).reconcile_due()] == ["REFUSED_PRELAUNCH_SETTLED"]
    op = world.op_row(job_id)
    assert op["state"] == "REFUSED_PRELAUNCH"
    assert op["last_result"]["launched"] is False
    job = world.job_row(job_id)
    # the deferral keeps the gateway's quota timing instead of an immediate rearm
    assert job["status"] == "RETRY_WAIT"
    assert job["defer_reason"] == "QUOTA_5H"
    waited_ms = (job["run_after"] - world.clock.now()).total_seconds() * 1000
    assert 590_000 <= waited_ms <= 600_000
    # no resubmission happened before the deferral (the reconciler only probed)
    new_calls = world.client.calls[len(calls_before) :]
    assert not [c for c in new_calls if c[0] in ("accept", "readmit")]
    assert job["attempt"] == 1  # attempt accounting preserved


def test_ad5_a_lease_lost_pass_writes_nothing_and_the_next_pass_resolves(llm_world):
    world = llm_world
    job_id, call = _quarantined_job(world)
    record = world.client.script[call.invocation_id]
    record.state = "DONE"
    record.result = FakeLlmGatewayClient.succeeded_result(
        call.invocation_id, {"line": "รออีกนิด", "confidence": 0.5}
    )

    class ResumeBomb:
        """The janitor wins the instant the lease is taken: by the time the
        reconciler settles, its lease is long gone (the AD-5 fence)."""

        def __init__(self, jobs, clock):
            self.jobs = jobs
            self.clock = clock

        def resolve_reconciliation(self, *args, **kwargs):
            job = self.jobs.resolve_reconciliation(*args, **kwargs)
            self.clock.advance(seconds=10)  # past the reconciler's 2 s lease
            return job

        def __getattr__(self, name):
            return getattr(self.jobs, name)

    from microdrama.contracts.enums import Provenance

    fenced = LlmReconciler(
        ResumeBomb(world.jobs, world.clock),
        world.db,
        world.client,
        world.clock,
        provenance=Provenance.FAKE_SYNTHETIC,
    )
    actions = [a.action for a in fenced.reconcile_due()]
    assert actions == ["LEASE_LOST"]
    # nothing was written: the operation stays in flight, the job stays RUNNING
    assert world.op_row(job_id)["state"] == "SUBMITTED"
    assert world.job_row(job_id)["status"] == "RUNNING"
    # the janitor quarantines the expired lease; a healthy pass resolves it
    world.clock.advance(seconds=1)
    world.jobs.requeue_expired()
    assert world.job_row(job_id)["status"] == "NEEDS_RECONCILIATION"
    assert [a.action for a in _reconciler(world).reconcile_due()] == ["DONE_SETTLED"]
    assert world.op_row(job_id)["state"] == "SUCCEEDED"
    assert world.job_row(job_id)["status"] == "WAITING_EXTERNAL"


def test_ad13_pending_submit_with_gateway_unknown_goes_to_the_operator(llm_world):
    world = llm_world
    job_id, call = _quarantined_job(world, gateway_state="ACCEPTED")
    with world.db.transaction() as tx:
        tx.execute(
            "UPDATE provider_operations SET state = 'PENDING_SUBMIT' "
            "WHERE job_id = %s AND state = 'SUBMITTED'",
            (job_id,),
        )
    world.client.script[call.invocation_id].state = "UNKNOWN"
    assert [a.action for a in _reconciler(world).reconcile_due()] == ["UNKNOWN_OPERATOR"]
    assert world.op_row(job_id)["state"] == "UNKNOWN"
    assert world.job_row(job_id)["status"] == "NEEDS_RECONCILIATION"  # the operator's row


# --- A0-D fix2 AD5-7: every settlement mirrors; AD5-4: recovery binds the identity ----------


def test_ad5_7_a_refusal_settlement_mirrors_the_refusal_and_its_quota(llm_world):
    """AD5-7: the reconciler's REFUSED branch settled the operation without a
    mirror — the refusal evidence (and its quota readings) never reached the
    invocation records."""
    import uuid as uuid_mod

    world = llm_world
    job_id, call = _quarantined_job(world)
    record = world.client.script[call.invocation_id]
    refused = FakeLlmGatewayClient.succeeded_result(call.invocation_id, {"line": "x"})
    refused.update(
        {
            "outcome": "REFUSED",
            "launched": False,
            "refusal_reason": "QUOTA_5H",
            "retry_at_ms": 1,
            "quota_before": {
                "5h_bp": 4000,
                "5h_reset_ms": 1_800_000_000_000,
                "week_bp": 2500,
                "week_reset_ms": 1_900_000_000_000,
            },
            "quota_after": {
                "5h_bp": 4000,
                "5h_reset_ms": 1_800_000_000_000,
                "week_bp": 2500,
                "week_reset_ms": 1_900_000_000_000,
            },
        }
    )
    record.state = "REFUSED"
    record.result = refused
    record.attempts = [
        {"attempt": 1, "launched": False, "outcome": "REFUSED", "refusal_reason": "QUOTA_5H"}
    ]
    from microdrama.contracts.enums import Provenance

    reconciler = LlmReconciler(
        world.jobs, world.db, world.client, world.clock, provenance=Provenance.FAKE_SYNTHETIC
    )
    assert [a.action for a in reconciler.reconcile_due()] == ["REFUSED_PRELAUNCH_SETTLED"]
    with world.db.transaction(readonly=True) as tx:
        attempts = tx.fetchall(
            "SELECT attempt, outcome, refusal_reason FROM llm_invocation_attempts "
            "WHERE invocation_id = %s",
            (uuid_mod.UUID(call.invocation_id),),
        )
        quotas = tx.fetchall(
            "SELECT attempt, five_hour_before_bp FROM quota_observations WHERE invocation_id = %s",
            (uuid_mod.UUID(call.invocation_id),),
        )
    assert [(a["attempt"], a["outcome"]) for a in attempts] == [(1, "REFUSED")]
    assert [(q["attempt"], q["five_hour_before_bp"]) for q in quotas] == [(1, 4000)]


def test_ad5_7_a_cancellation_settlement_mirrors_the_attempt(llm_world):
    """AD5-7: the reconciler's CANCELLED branch settled without a mirror."""
    import uuid as uuid_mod

    world = llm_world
    job_id, call = _quarantined_job(world)
    record = world.client.script[call.invocation_id]
    record.state = "CANCELLED"
    record.result = {}
    record.attempts = [{"attempt": 1, "launched": True, "outcome": "CANCELLED"}]
    from microdrama.contracts.enums import Provenance

    reconciler = LlmReconciler(
        world.jobs, world.db, world.client, world.clock, provenance=Provenance.FAKE_SYNTHETIC
    )
    assert [a.action for a in reconciler.reconcile_due()] == ["CANCELLED_SETTLED"]
    with world.db.transaction(readonly=True) as tx:
        attempts = tx.fetchall(
            "SELECT attempt, outcome FROM llm_invocation_attempts WHERE invocation_id = %s",
            (uuid_mod.UUID(call.invocation_id),),
        )
    assert [(a["attempt"], a["outcome"]) for a in attempts] == [(1, "CANCELLED")]


def test_ad5_4_recovery_binds_the_expected_identity(llm_world):
    """AD5-4: the reconciler's DONE validation omitted the expected identity —
    a result claiming someone else's identity was adopted as SUCCEEDED."""
    world = llm_world
    job_id, call = _quarantined_job(world)
    record = world.client.script[call.invocation_id]
    record.state = "DONE"
    hijacked = FakeLlmGatewayClient.succeeded_result(
        call.invocation_id, {"line": "mine", "confidence": 0.5}
    )
    hijacked["policy_identity"] = "sha256:someone-else"
    record.result = hijacked
    record.attempts = [{"attempt": 1, "launched": True, "outcome": "SUCCEEDED"}]
    from microdrama.contracts.enums import Provenance

    reconciler = LlmReconciler(
        world.jobs,
        world.db,
        world.client,
        world.clock,
        provenance=Provenance.FAKE_SYNTHETIC,
        expected_policy_identity="fake-identity",
    )
    assert [a.action for a in reconciler.reconcile_due()] == ["DONE_SETTLED"]
    op = world.op_row(job_id)
    assert op["state"] == "FAILED"
    assert op["last_result"]["error_code"] == "INVALID_OUTPUT"
    invocation = world.invocation_row(call.logical_call_id)
    assert invocation["structured_output_text"] is None


def test_ad6_4_recovery_binds_the_frozen_identity_over_the_changed_configuration(llm_world):
    """AD6-4: the reconciler's DONE validation took its identity from the
    CURRENT configuration — with the call frozen under identity A and the
    reconciler reconfigured for identity B, a result claiming B was adopted
    SUCCEEDED (round 2). The binding is the invocation's OWN persisted frozen
    identity."""
    world = llm_world
    job_id, call = _quarantined_job(world)
    record = world.client.script[call.invocation_id]
    moved_on = FakeLlmGatewayClient.succeeded_result(
        call.invocation_id, {"line": "mine", "confidence": 0.5}
    )
    moved_on["policy_identity"] = "sha256:identity-b"  # claims the NEW config
    record.state = "DONE"
    record.result = moved_on
    record.attempts = [{"attempt": 1, "launched": True, "outcome": "SUCCEEDED"}]
    from microdrama.contracts.enums import Provenance

    reconciler = LlmReconciler(
        world.jobs,
        world.db,
        world.client,
        world.clock,
        provenance=Provenance.FAKE_SYNTHETIC,
        expected_policy_identity="sha256:identity-b",  # the moved-on configuration
    )
    assert [a.action for a in reconciler.reconcile_due()] == ["DONE_SETTLED"]
    op = world.op_row(job_id)
    assert op["state"] == "FAILED"
    assert op["last_result"]["error_code"] == "INVALID_OUTPUT"
    assert world.invocation_row(call.logical_call_id)["structured_output_text"] is None

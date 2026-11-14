"""A0-1 (= V3-AT-27): every §5.1 row, through a real test V3 handler and the
real WorkerRuntime, against real PostgreSQL and the fake gateway (§5.8)."""

from __future__ import annotations

import json
import uuid

import pytest
from llm_world import SCHEMA_TEXT, make_llm_handler

from microdrama.llm.gateway_client import GatewayTransportError
from microdrama.testing.fakes.llm_gateway import FakeLlmGatewayClient

pytestmark = pytest.mark.db


def _output(call) -> dict:
    return {"line": "เธอปิดประตูไว้ข้างหลัง", "confidence": 0.5}


def _ungated_step(world):
    """The §5.7 gate is proven separately (test_llm_gate.py); the transport rows
    script the gateway DOWN, which the gate would (correctly) refuse first, so
    these rows run with the gate seam off (§5.7 "tests use injection seams")."""
    from microdrama.contracts.enums import Provenance

    world.step = type(world.step)(
        world.jobs,
        world.db,
        world.client,
        world.clock,
        world.settings,
        expected_policy_identity="fake-identity",
        provenance=Provenance.FAKE_SYNTHETIC,
        gate=False,
    )
    return world.step


def test_happy_path_submit_poll_adopt_and_the_records(llm_world):
    world = llm_world
    job_id = world.enqueue_llm_job()
    call = world.call_for(job_id)
    record = world.client.script_invocation(call.invocation_id, state="ACCEPTED")
    runtime = world.runtime(make_llm_handler(world))

    runtime.run_cycle()  # claim 1: accept → SUBMITTED → WaitExternal
    job = world.job_row(job_id)
    assert job["status"] == "WAITING_EXTERNAL" and job["lease_owner"] is None
    op = world.op_row(job_id)
    assert op["state"] == "SUBMITTED" and op["external_id"] == call.invocation_id
    assert op["operation_kind"] == "llm.subscription" and op["reservation_id"] is None

    record.state = "RUNNING"
    world.clock.advance(ms=5_000)
    runtime.run_cycle()  # claim 2: poll → RUNNING (once) → WaitExternal
    assert world.op_row(job_id)["state"] == "RUNNING"

    record.state = "DONE"
    record.result = FakeLlmGatewayClient.succeeded_result(call.invocation_id, _output(call))
    world.clock.advance(ms=5_000)
    runtime.run_cycle()  # claim 3: DONE + SUCCEEDED → LlmDone → Succeeded
    job = world.job_row(job_id)
    assert job["status"] == "SUCCEEDED"
    # the fractional structured output lives as TEXT everywhere (A0R-10); the
    # handler stores the canonical text, never a float, in its own result JSON
    assert (
        job["outcome"]["result"]["structured_output_text"]
        == (record.result["structured_output_text"])
    )
    assert world.op_row(job_id)["state"] == "SUCCEEDED"

    # §5.6/A0-10 records: one invocation row, one attempt row, byte-exact texts
    invocation = world.invocation_row(call.logical_call_id)
    assert invocation["invocation_id"] == uuid.UUID(call.invocation_id)
    assert invocation["frozen_call_sha256"] == call.frozen_call_sha256
    assert json.loads(invocation["frozen_call_text"])["schema_text"] == SCHEMA_TEXT
    assert json.loads(SCHEMA_TEXT)["properties"]["confidence"]["minimum"] == 0.25  # fractional
    assert invocation["structured_output_text"] == record.result["structured_output_text"]
    assert invocation["cost_estimate_microusd"] == 1250
    with world.db.transaction(readonly=True) as tx:
        attempts = tx.fetchall(
            "SELECT * FROM llm_invocation_attempts WHERE invocation_id = %s",
            (uuid.UUID(call.invocation_id),),
        )
        charges = tx.fetchall("SELECT * FROM charges")
    assert len(attempts) == 1 and attempts[0]["outcome"] == "SUCCEEDED"
    assert charges == []  # unmetered: no reservation, no receipt, no charge (§5.5(5))


def test_terminal_replay_returns_the_same_result_without_new_transitions(llm_world):
    world = llm_world
    job_id = world.enqueue_llm_job()
    call = world.call_for(job_id)
    world.client.script_invocation(call.invocation_id, state="ACCEPTED")

    seen: list[dict] = []

    def handler(ctx):
        first = world.step.ensure(ctx, call)
        second = world.step.ensure(ctx, call)  # §5.1 terminal replay: load() only
        seen.extend((first.structured_output, second.structured_output))
        from microdrama.core.jobs import Succeeded

        return Succeeded(result={"structured_output_text": second.structured_output_text})

    runtime = world.runtime(handler)
    runtime.run_cycle()  # submit → SUBMITTED → WaitExternal
    world.clock.advance(ms=5_000)
    record = world.client.script[call.invocation_id]
    record.state = "DONE"
    record.result = FakeLlmGatewayClient.succeeded_result(call.invocation_id, _output(call))
    runtime.run_cycle()  # one claim: adopt, then replay
    assert world.job_row(job_id)["status"] == "SUCCEEDED"
    assert seen[0] == seen[1] == _output(call)
    with world.db.transaction(readonly=True) as tx:
        transitions = tx.fetchall(
            "SELECT payload->>'to' AS target FROM domain_events "
            "WHERE aggregate_id = %s AND event_type = 'provider_operation.state_changed'",
            (world.op_row(job_id)["id"],),
        )
    targets = [t["target"] for t in transitions]
    assert targets.count("SUCCEEDED") == 1  # no repeated terminal transition


def test_connect_level_failure_not_found_defer_and_ten_strike_block(llm_world):
    world = llm_world
    _ungated_step(world)
    job_id = world.enqueue_llm_job()
    world.client.down = "connect"
    runtime = world.runtime(make_llm_handler(world))

    runtime.run_cycle()  # 1st failure: NOT_FOUND + GATEWAY_UNAVAILABLE defer
    job = world.job_row(job_id)
    assert job["status"] == "RETRY_WAIT"
    assert job["defer_reason"] == "GATEWAY_UNAVAILABLE"
    assert job["attempt"] == 0  # the claim incremented 0→1; the defer refunded it
    assert world.op_row(job_id)["state"] == "NOT_FOUND"
    assert world.op_row(job_id)["last_result"]["error_code"] == "TRANSPORT_NOT_SENT"

    for cycle in range(2, 10):  # failures 2..9: rearms 2..9, same deferral
        world.clock.advance(ms=60_000)
        runtime.run_cycle()
        assert world.job_row(job_id)["status"] == "RETRY_WAIT", f"cycle {cycle}"
        assert world.op_row(job_id)["attempt"] == cycle

    world.clock.advance(ms=60_000)
    runtime.run_cycle()  # failure 10: blocked
    job = world.job_row(job_id)
    assert job["status"] == "FAILED" and job["error_code"] == "LLM_BLOCKED"
    assert world.op_row(job_id)["state"] == "NOT_FOUND"


def test_after_send_failure_get_found_submits_get_404_defers_get_unreachable_needs_reconciliation(
    llm_world,
):
    world = llm_world
    _ungated_step(world)
    # (a) the bounded GET finds the record: SUBMITTED, no second execution
    job_id = world.enqueue_llm_job()
    call = world.call_for(job_id)
    world.client.script_invocation(call.invocation_id, state="RUNNING")

    class AfterSendOnce:
        """accept fails after send; the following GET succeeds (the honest case)."""

        def __init__(self, inner):
            self.inner = inner
            self.fired = False

        def accept(self, invocation_id, request_text):
            if not self.fired:
                self.fired = True
                raise GatewayTransportError("boom after send", not_sent=False)
            return self.inner.accept(invocation_id, request_text)

        def __getattr__(self, name):
            return getattr(self.inner, name)

    world.step._client = AfterSendOnce(world.client)
    world.runtime(make_llm_handler(world)).run_cycle()
    assert world.job_row(job_id)["status"] == "WAITING_EXTERNAL"
    assert world.op_row(job_id)["state"] == "SUBMITTED"

    # (b) the bounded GET is a 404: NOT_FOUND + deferral
    job2 = world.enqueue_llm_job()

    class AfterSendAlways:
        def __init__(self, inner):
            self.inner = inner

        def accept(self, invocation_id, request_text):
            raise GatewayTransportError("boom after send", not_sent=False)

        def get_status(self, invocation_id):
            return self.inner.get_status(invocation_id)  # 404: not scripted

        def __getattr__(self, name):
            return getattr(self.inner, name)

    world.step._client = AfterSendAlways(world.client)
    world.runtime(make_llm_handler(world)).run_cycle()
    job2_row = world.job_row(job2)
    assert job2_row["status"] == "RETRY_WAIT"
    assert job2_row["defer_reason"] == "GATEWAY_UNAVAILABLE"
    assert world.op_row(job2)["state"] == "NOT_FOUND"

    # (c) the bounded GET is unreachable too: PENDING_SUBMIT + NeedsReconciliation
    job3 = world.enqueue_llm_job()

    class AfterSendAndDown:
        def __init__(self, inner):
            self.inner = inner

        def accept(self, invocation_id, request_text):
            raise GatewayTransportError("boom after send", not_sent=False)

        def get_status(self, invocation_id):
            raise GatewayTransportError("still down", not_sent=False)

        def __getattr__(self, name):
            return getattr(self.inner, name)

    world.step._client = AfterSendAndDown(world.client)
    world.runtime(make_llm_handler(world)).run_cycle()
    assert world.job_row(job3)["status"] == "NEEDS_RECONCILIATION"
    assert world.op_row(job3)["state"] == "PENDING_SUBMIT"  # untouched, per §5.1


def test_refusal_defer_rearm_readmit_success_round_trip(llm_world):
    world = llm_world
    job_id = world.enqueue_llm_job()
    call = world.call_for(job_id)
    runtime = world.runtime(make_llm_handler(world))

    # the gateway refuses attempt 1 pre-launch; retry_at is 10 minutes out
    now_ms = int(world.clock.now().timestamp() * 1000)
    refused = FakeLlmGatewayClient.succeeded_result(call.invocation_id, _output(call))
    refused.update(
        {
            "outcome": "REFUSED",
            "launched": False,
            "refusal_reason": "QUOTA_5H",
            "retry_at_ms": now_ms + 600_000,
        }
    )
    record = world.client.script_invocation(call.invocation_id, state="REFUSED", result=refused)
    record.attempts = [{"attempt": 1, "launched": False, "refusal_reason": "QUOTA_5H"}]

    runtime.run_cycle()  # submit: accept replays the REFUSED record → readmit → SUBMITTED
    assert world.job_row(job_id)["status"] == "WAITING_EXTERNAL"
    assert world.op_row(job_id)["state"] == "SUBMITTED"

    # the readmitted attempt is refused too: the poll observes REFUSED → defers
    record.attempts[-1] = {"attempt": 2, "launched": False, "refusal_reason": "QUOTA_5H"}
    record.state = "REFUSED"
    world.clock.advance(ms=5_000)
    runtime.run_cycle()  # poll → REFUSED_PRELAUNCH + LlmDeferred(QUOTA_5H)
    job = world.job_row(job_id)
    assert job["status"] == "RETRY_WAIT"
    assert job["defer_reason"] == "QUOTA_5H"
    waited_s = job["run_after"].timestamp() - job["updated_at"].timestamp()
    # clamp(retry_at − now_at_deferral, 60 s, 6 h): retry_at was fixed at script
    # time, the deferral happens two polls later
    assert 590_000 <= waited_s * 1000 <= 601_000
    op = world.op_row(job_id)
    assert op["state"] == "REFUSED_PRELAUNCH"
    assert op["last_result"]["launched"] is False
    assert op["last_result"]["refusal_reason"] == "QUOTA_5H"
    assert job["attempt"] == 1  # a polling claim does not increment; no refund due
    # (§5.2/A0-6: the refund happens only on an incrementing claim)

    # the quota resets: the refused operation rearms, the gateway readmits, and
    # the third gateway attempt succeeds
    world.clock.advance(ms=600_000)
    record.state = "REFUSED"  # the rearm readmits through the refused record
    runtime.run_cycle()  # rearm → accept(REFUSED record) → readmit(2) → SUBMITTED
    assert world.op_row(job_id)["state"] == "SUBMITTED"
    assert world.op_row(job_id)["attempt"] == 2  # two rearms: 1 → 2
    assert ("readmit", call.invocation_id) in world.client.calls

    record.state = "RUNNING"
    world.clock.advance(ms=5_000)
    runtime.run_cycle()
    record.state = "DONE"
    record.result = FakeLlmGatewayClient.succeeded_result(call.invocation_id, _output(call))
    record.result["attempt"] = 3
    world.clock.advance(ms=5_000)
    runtime.run_cycle()
    assert world.job_row(job_id)["status"] == "SUCCEEDED"


def test_readmit_replay_of_a_lost_acknowledge_still_submits_once(llm_world):
    world = llm_world
    job_id = world.enqueue_llm_job()
    call = world.call_for(job_id)
    refused = {"outcome": "REFUSED", "launched": False, "refusal_reason": "CONCURRENCY"}
    record = world.client.script_invocation(call.invocation_id, state="REFUSED", result=refused)
    # a lost acknowledgement already created attempt 2 (the readmit replay case)
    record.attempts = [
        {"attempt": 1, "launched": False, "refusal_reason": "CONCURRENCY"},
        {"attempt": 2, "launched": True},
    ]
    record.state = "REFUSED"  # accept() replays the current record
    world.runtime(make_llm_handler(world)).run_cycle()
    # accept returned the REFUSED record; readmit(1) replays attempt 2 → SUBMITTED
    assert world.op_row(job_id)["state"] == "SUBMITTED"
    assert [c for c in world.client.calls if c[0] == "readmit"] == [("readmit", call.invocation_id)]


def test_isolation_failure_is_settled_before_the_job_blocks(llm_world):
    world = llm_world
    job_id = world.enqueue_llm_job()
    call = world.call_for(job_id)
    runtime = world.runtime(make_llm_handler(world))
    world.client.script_invocation(call.invocation_id, state="RUNNING")
    runtime.run_cycle()  # SUBMITTED
    world.clock.advance(ms=5_000)
    record = world.client.script[call.invocation_id]
    record.state = "DONE"
    record.result = {
        "outcome": "ISOLATION_VIOLATION",
        "launched": True,
        "effective_tools": ["Bash"],
    }
    runtime.run_cycle()
    job = world.job_row(job_id)
    assert job["status"] == "FAILED" and job["error_code"] == "LLM_BLOCKED"
    op = world.op_row(job_id)  # A0R-4: settled FIRST
    assert op["state"] == "FAILED" and op["last_result"]["error_code"] == "ISOLATION_VIOLATION"


def test_attempt_failure_outcomes_fail_the_attempt(llm_world):
    world = llm_world
    job_id = world.enqueue_llm_job()
    call = world.call_for(job_id)
    runtime = world.runtime(make_llm_handler(world))
    world.client.script_invocation(call.invocation_id, state="RUNNING")
    runtime.run_cycle()  # SUBMITTED
    world.clock.advance(ms=5_000)
    record = world.client.script[call.invocation_id]
    record.state = "DONE"
    record.result = {"outcome": "CAP_EXCEEDED", "launched": True}
    runtime.run_cycle()
    job = world.job_row(job_id)
    # the test handler maps LlmCallFailed to Failed: an attempt failure that this
    # handler chooses not to retry (a retrying handler would use RetryLater with a
    # new logical_call_id)
    assert job["status"] == "FAILED" and job["error_code"] == "CAP_EXCEEDED"
    assert world.op_row(job_id)["state"] == "FAILED"


def test_invalid_structured_output_fails_with_invalid_output(llm_world):
    world = llm_world
    job_id = world.enqueue_llm_job()
    call = world.call_for(job_id)
    runtime = world.runtime(make_llm_handler(world))
    world.client.script_invocation(call.invocation_id, state="RUNNING")
    runtime.run_cycle()  # SUBMITTED
    world.clock.advance(ms=5_000)
    record = world.client.script[call.invocation_id]
    record.state = "DONE"
    record.result = {"outcome": "SUCCEEDED", "launched": True, "structured_output_text": "[1,2]"}
    runtime.run_cycle()
    assert world.job_row(job_id)["error_code"] == "INVALID_OUTPUT"
    assert world.op_row(job_id)["last_result"]["error_code"] == "INVALID_OUTPUT"


def test_gateway_cancelled_leads_to_failed_cancelled(llm_world):
    world = llm_world
    job_id = world.enqueue_llm_job()
    call = world.call_for(job_id)
    world.client.script_invocation(call.invocation_id, state="RUNNING")
    runtime = world.runtime(make_llm_handler(world))
    runtime.run_cycle()  # SUBMITTED
    world.clock.advance(ms=5_000)
    world.client.script[call.invocation_id].state = "CANCELLED"
    runtime.run_cycle()  # poll: CANCELLED → record CANCELLED → Failed("CANCELLED")
    job = world.job_row(job_id)
    assert job["status"] == "FAILED" and job["error_code"] == "CANCELLED"
    assert world.op_row(job_id)["state"] == "CANCELLED"


def test_gateway_unknown_leaves_reconciliation(llm_world):
    world = llm_world
    job_id = world.enqueue_llm_job()
    call = world.call_for(job_id)
    world.client.script_invocation(call.invocation_id, state="RUNNING")
    runtime = world.runtime(make_llm_handler(world))
    runtime.run_cycle()
    world.clock.advance(ms=5_000)
    world.client.script[call.invocation_id].state = "UNKNOWN"
    runtime.run_cycle()
    assert world.job_row(job_id)["status"] == "NEEDS_RECONCILIATION"
    assert world.op_row(job_id)["state"] == "UNKNOWN"


# --- A0-D fix1: AD-6 / AD-9 / AD-10 ----------------------------------------------------------


def test_ad9_an_empty_object_against_a_required_schema_is_invalid_output(llm_world):
    world = llm_world
    job_id = world.enqueue_llm_job()
    call = world.call_for(job_id)
    runtime = world.runtime(make_llm_handler(world))
    world.client.script_invocation(call.invocation_id, state="RUNNING")
    runtime.run_cycle()  # SUBMITTED
    world.clock.advance(ms=5_000)
    record = world.client.script[call.invocation_id]
    record.state = "DONE"
    # {} against the frozen schema, which requires "line" (§5.1: schema-valid
    # output; the review's probe) — and a sha that honestly covers the {}
    record.result = FakeLlmGatewayClient.succeeded_result(call.invocation_id, {})
    runtime.run_cycle()
    assert world.job_row(job_id)["error_code"] == "INVALID_OUTPUT"
    assert world.op_row(job_id)["state"] == "FAILED"
    assert world.op_row(job_id)["last_result"]["error_code"] == "INVALID_OUTPUT"


def test_ad9_a_tampered_output_sha_is_invalid_output(llm_world):
    import hashlib

    world = llm_world
    job_id = world.enqueue_llm_job()
    call = world.call_for(job_id)
    runtime = world.runtime(make_llm_handler(world))
    world.client.script_invocation(call.invocation_id, state="RUNNING")
    runtime.run_cycle()
    world.clock.advance(ms=5_000)
    record = world.client.script[call.invocation_id]
    record.state = "DONE"
    result = FakeLlmGatewayClient.succeeded_result(call.invocation_id, _output(call))
    result["structured_output_sha256"] = hashlib.sha256(b"tampered").hexdigest()
    record.result = result
    runtime.run_cycle()
    assert world.job_row(job_id)["error_code"] == "INVALID_OUTPUT"


def test_ad6_red_health_still_settles_the_isolation_failure(llm_world):
    """AD-6: after a real ISOLATION_VIOLATION the gateway health is red — the
    existing operation must still be polled and settled (FAILED first, then
    LlmBlocked), not refused at the gate."""
    world = llm_world
    job_id = world.enqueue_llm_job()
    call = world.call_for(job_id)
    runtime = world.runtime(make_llm_handler(world))  # the gate is ON
    world.client.script_invocation(call.invocation_id, state="RUNNING")
    runtime.run_cycle()  # SUBMITTED → WAITING_EXTERNAL
    world.clock.advance(ms=5_000)
    record = world.client.script[call.invocation_id]
    record.state = "DONE"
    record.result = {"outcome": "ISOLATION_VIOLATION", "launched": True}
    world.client.health_ok = False  # the real gateway turned red
    runtime.run_cycle()  # the poll must proceed: settle FAILED, then LlmBlocked
    job = world.job_row(job_id)
    assert job["status"] == "FAILED" and job["error_code"] == "LLM_BLOCKED"
    op = world.op_row(job_id)
    assert op["state"] == "FAILED" and op["last_result"]["error_code"] == "ISOLATION_VIOLATION"


def test_ad6_a_gateway_outage_defers_instead_of_failing_the_job(llm_world):
    """AD-6: an unreachable gateway at submission follows the documented
    transport-deferral path (connect-level → NOT_FOUND + GATEWAY_UNAVAILABLE
    deferral), gate ON — the health probe being unreachable is not admission
    evidence."""
    world = llm_world
    job_id = world.enqueue_llm_job()
    world.client.down = "connect"
    runtime = world.runtime(make_llm_handler(world))  # the gate is ON
    runtime.run_cycle()
    job = world.job_row(job_id)
    assert job["status"] == "RETRY_WAIT"
    assert job["defer_reason"] == "GATEWAY_UNAVAILABLE"
    assert world.op_row(job_id)["state"] == "NOT_FOUND"


def test_ad10_every_settled_attempt_and_its_quota_observation_are_persisted(llm_world):
    """AD-10: a refusal followed by a success keeps EVERY settled attempt row
    and a quota observation per attempt that carried readings."""
    world = llm_world
    job_id = world.enqueue_llm_job()
    call = world.call_for(job_id)
    runtime = world.runtime(make_llm_handler(world))

    quota = {
        # AD5-5: A0-R1's field names (strict_quota_snapshot)
        "5h_bp": 1000,
        "5h_reset_ms": 1_800_000_000_000,
        "week_bp": 2500,
        "week_reset_ms": 1_900_000_000_000,
    }
    refused = FakeLlmGatewayClient.succeeded_result(call.invocation_id, _output(call))
    refused.update(
        {
            "outcome": "REFUSED",
            "launched": False,
            "refusal_reason": "QUOTA_5H",
            "retry_at_ms": 1,
            "quota_before": quota,
            "quota_after": quota,
            "concurrent_jobs": 0,
        }
    )
    record = world.client.script_invocation(call.invocation_id, state="REFUSED", result=refused)
    record.attempts = [
        {"attempt": 1, "launched": False, "outcome": "REFUSED", "refusal_reason": "QUOTA_5H"}
    ]
    runtime.run_cycle()  # submit → readmit(1) → SUBMITTED
    # the readmitted attempt is refused too, with its own readings
    record.attempts[-1] = {  # the fake's readmit created entry 2; it now settles
        "attempt": 2,
        "launched": False,
        "outcome": "REFUSED",
        "refusal_reason": "QUOTA_5H",
    }
    # the real gateway's result envelope names its OWN attempt (the envelope
    # check rejects any other); AD6-6 binds the readings to the named attempt
    record.result = {**refused, "attempt": 2}
    record.state = "REFUSED"  # the fake's readmit reset it to ACCEPTED
    world.clock.advance(ms=5_000)
    runtime.run_cycle()  # poll → REFUSED_PRELAUNCH + deferral (both attempts kept)

    # the quota resets; the rearm readmits to gateway attempt 3, which succeeds
    world.clock.advance(ms=60_000)
    runtime.run_cycle()  # rearm → accept(REFUSED) → readmit(2) → SUBMITTED
    record.attempts[-1] = {  # the fake's readmit created entry 3; it now settles
        "attempt": 3,
        "launched": True,
        "outcome": "SUCCEEDED",
    }
    record.state = "DONE"
    succeeded = FakeLlmGatewayClient.succeeded_result(call.invocation_id, _output(call))
    succeeded["attempt"] = 3
    succeeded["quota_before"] = {**quota, "5h_bp": 1100}
    succeeded["quota_after"] = {**quota, "5h_bp": 1200}
    record.result = succeeded
    world.clock.advance(ms=5_000)
    runtime.run_cycle()
    assert world.job_row(job_id)["status"] == "SUCCEEDED"
    with world.db.transaction(readonly=True) as tx:
        attempts = tx.fetchall(
            "SELECT attempt, outcome, launched, refusal_reason FROM llm_invocation_attempts "
            "WHERE invocation_id = %s ORDER BY attempt",
            (uuid.UUID(call.invocation_id),),
        )
        quotas = tx.fetchall(
            "SELECT attempt, five_hour_before_bp, five_hour_after_bp, unreadable, "
            "concurrent_jobs_ms, uncertainty FROM quota_observations "
            "WHERE invocation_id = %s ORDER BY attempt",
            (uuid.UUID(call.invocation_id),),
        )
    assert [(a["attempt"], a["outcome"]) for a in attempts] == [
        (1, "REFUSED"),  # no settled attempt is lost
        (2, "REFUSED"),
        (3, "SUCCEEDED"),
    ]
    assert attempts[0]["refusal_reason"] == "QUOTA_5H" and attempts[0]["launched"] is False
    # one quota observation per attempt whose settlement carried readings.
    # AD5-7: attempt 1's refusal quota is preserved too (the submit path
    # mirrors the refusal settlement before readmitting — round 1 lost it and
    # this test wrongly accepted three attempts with two quota rows)
    assert [q["attempt"] for q in quotas] == [1, 2, 3]
    assert quotas[0]["five_hour_before_bp"] == 1000
    assert quotas[2]["five_hour_after_bp"] == 1200
    assert all(q["unreadable"] is False and q["uncertainty"] == [] for q in quotas)


def test_ad10_a_conflicting_attempt_replay_is_rejected(llm_world):
    """AD-10: replaying different evidence for the same (invocation, attempt)
    is a Conflict, never a silent ignore."""
    from microdrama.contracts.errors import Conflict as ContractConflict
    from microdrama.llm.step import mirror_invocation_result

    world = llm_world
    job_id = world.enqueue_llm_job()
    call = world.call_for(job_id)
    runtime = world.runtime(make_llm_handler(world))
    record = world.client.script_invocation(call.invocation_id, state="RUNNING")
    runtime.run_cycle()  # SUBMITTED
    record.state = "DONE"
    record.result = FakeLlmGatewayClient.succeeded_result(call.invocation_id, _output(call))
    record.attempts = [{"attempt": 1, "launched": True, "outcome": "SUCCEEDED"}]
    world.clock.advance(ms=5_000)
    runtime.run_cycle()  # adopts + mirrors attempt 1
    tampered_record = {
        "state": record.state,
        "attempts": [
            {**record.attempts[0], "launched": False, "outcome": "REFUSED"}  # different evidence
        ],
    }
    with pytest.raises(ContractConflict):
        with world.db.transaction() as tx:
            mirror_invocation_result(
                tx,
                call.invocation_id,
                tampered_record,
                record.result,
                record.result["structured_output_text"],
            )


# --- A0-D fix2 AD5-1: the frozen request carries the expected identity ----------------------


def test_ad5_1_the_step_freezes_and_propagates_the_expected_identity(llm_world):
    """AD5-1: the request the producer POSTs must include the policy identity
    the gateway freezes and binds settlement to — the round-2 regression was
    exactly this producer mismatch (normal calls failed admission 400)."""
    world = llm_world
    job_id = world.enqueue_llm_job()
    call = world.call_for(job_id)
    world.client.script_invocation(call.invocation_id, state="ACCEPTED")
    runtime = world.runtime(make_llm_handler(world))

    runtime.run_cycle()  # claim 1: accept → SUBMITTED
    posted = world.client.script[call.invocation_id].request_text
    assert posted is not None, "the submit must have POSTed the frozen request"
    request = json.loads(posted)
    assert request["policy_identity"] == "fake-identity"
    # the persisted frozen call carries the identity too (it IS the frozen call)
    frozen = json.loads(world.invocation_row(call.logical_call_id)["frozen_call_text"])
    assert frozen["policy_identity"] == "fake-identity"
    # and request_text is byte-stable across claims (a changed hash would 409)
    assert call.request_text == posted


def test_ad5_1_a_call_frozen_without_an_identity_is_filled_from_the_step(llm_world):
    """The step guarantees the binding: a handler that forgot the identity
    still freezes the step's expected (qualified) identity — deterministically,
    so the request hash never changes between claims."""
    world = llm_world
    job_id = world.enqueue_llm_job()
    complete = world.call_for(job_id)
    from dataclasses import replace

    bare = replace(complete, policy_identity=None)
    world.client.script_invocation(complete.invocation_id, state="ACCEPTED")
    seen: list[str] = []

    def handler(ctx):
        step_call = bare
        # the step must freeze the identity itself; ensure() is the producer
        try:
            world.step.ensure(ctx, step_call)
        except Exception as exc:  # LlmWait expected on the first claim
            from microdrama.core.jobs import LlmWait

            assert isinstance(exc, LlmWait), exc
        seen.append(world.client.script[complete.invocation_id].request_text or "")
        from microdrama.core.jobs import LlmWait

        raise LlmWait(complete.invocation_id, 5_000)

    world.runtime(handler).run_cycle()
    assert seen and json.loads(seen[0]).get("policy_identity") == "fake-identity"


def test_ad5_1_an_unexpected_frozen_identity_is_refused_at_admission(llm_world):
    """The frozen identity is bound to qualification: a call frozen with an
    identity other than the step's expected one never POSTs."""
    from dataclasses import replace

    world = llm_world
    job_id = world.enqueue_llm_job()
    call = replace(world.call_for(job_id), policy_identity="sha256:someone-else")
    world.client.script_invocation(call.invocation_id, state="ACCEPTED")

    def handler(ctx):
        world.step.ensure(ctx, call)

    runtime = world.runtime(handler)
    runtime.run_cycle()
    job = world.job_row(job_id)
    assert job["status"] == "FAILED" and job["error_code"] == "LLM_GATEWAY_UNHEALTHY"
    assert ("accept", call.invocation_id) not in world.client.calls
    with world.db.transaction(readonly=True) as tx:
        row = tx.fetchone(
            "SELECT count(*) AS n FROM provider_operations WHERE job_id = %s", (job_id,)
        )
    assert row["n"] == 0, "a refused admission must not leave a blocking intent"


# --- A0-D fix2 AD5-5: the quota mapper reads the A0-R1 field names --------------------------


def test_ad5_5_quota_mapping_reads_the_a0_r1_field_names(llm_world):
    """AD5-5: A0-R1 emits ``5h_bp``/``5h_reset_ms``/``week_bp``/``week_reset_ms``
    (``strict_quota_snapshot``); the mapper must read exactly those names — the
    five_hour_*/week_* spellings lose both five-hour readings and both resets."""
    world = llm_world
    job_id = world.enqueue_llm_job()
    call = world.call_for(job_id)
    record = world.client.script_invocation(call.invocation_id, state="RUNNING")
    runtime = world.runtime(make_llm_handler(world))
    runtime.run_cycle()  # SUBMITTED → RUNNING

    started = 1_800_000_000_000
    result = FakeLlmGatewayClient.succeeded_result(call.invocation_id, _output(call))
    result.update(
        {
            "quota_before": {
                "5h_bp": 1000,
                "5h_reset_ms": started + 3_600_000,
                "week_bp": 2500,
                "week_reset_ms": started + 86_400_000,
            },
            "quota_after": {
                "5h_bp": 1100,
                "5h_reset_ms": started + 3_600_000,
                "week_bp": 2510,
                "week_reset_ms": started + 86_400_000,
            },
            "concurrent_jobs": 0,
        }
    )
    result.pop("policy_identity", None)
    result["policy_identity"] = "fake-identity"
    record.state = "DONE"
    record.result = result
    record.attempts = [{"attempt": 1, "launched": True, "outcome": "SUCCEEDED"}]
    world.clock.advance(ms=5_000)
    runtime.run_cycle()  # adopt + mirror the quota observation
    assert world.job_row(job_id)["status"] == "SUCCEEDED"
    with world.db.transaction(readonly=True) as tx:
        quotas = tx.fetchall(
            "SELECT * FROM quota_observations WHERE invocation_id = %s",
            (uuid.UUID(call.invocation_id),),
        )
    assert len(quotas) == 1
    row = quotas[0]
    assert row["five_hour_before_bp"] == 1000 and row["five_hour_after_bp"] == 1100
    assert row["five_hour_reset_at_ms"] == started + 3_600_000
    assert row["week_before_bp"] == 2500 and row["week_after_bp"] == 2510
    assert row["week_reset_at_ms"] == started + 86_400_000
    assert row["unreadable"] is False and row["uncertainty"] == []


# --- A0-D fix2 AD5-9: gate new admissions BEFORE creating/rearming their intent -------------


def test_ad5_9_red_health_refusal_creates_no_local_intent(llm_world):
    """AD5-9: a reachable-but-red gateway must refuse a NEW admission before
    the operation is created — round 1 began (PENDING_SUBMIT) first and then
    raised, leaving blocking work locally despite no POST."""
    world = llm_world
    job_id = world.enqueue_llm_job()
    call = world.call_for(job_id)
    world.client.script_invocation(call.invocation_id, state="ACCEPTED")
    world.client.health_ok = False  # reachable, red
    runtime = world.runtime(make_llm_handler(world))  # the gate is ON
    runtime.run_cycle()
    job = world.job_row(job_id)
    assert job["status"] == "FAILED" and job["error_code"] == "LLM_GATEWAY_UNHEALTHY"
    assert ("accept", call.invocation_id) not in world.client.calls
    with world.db.transaction(readonly=True) as tx:
        row = tx.fetchone(
            "SELECT count(*) AS n FROM provider_operations WHERE job_id = %s", (job_id,)
        )
    assert row["n"] == 0, "a refused admission must not leave a blocking intent"


def test_ad5_9_red_health_refuses_a_rearm_without_touching_the_settled_op(llm_world):
    """AD5-9: re-arming a REFUSED_PRELAUNCH operation is a new admission too —
    the gate runs before the rearm, and the settled op is left untouched."""
    world = llm_world
    job_id = world.enqueue_llm_job()
    call = world.call_for(job_id)
    record = world.client.script_invocation(call.invocation_id, state="REFUSED")
    refused = FakeLlmGatewayClient.succeeded_result(call.invocation_id, _output(call))
    refused.update(
        {
            "outcome": "REFUSED",
            "launched": False,
            "refusal_reason": "QUOTA_5H",
            "retry_at_ms": 1,
        }
    )
    record.result = refused
    record.attempts = [
        {"attempt": 1, "launched": False, "outcome": "REFUSED", "refusal_reason": "QUOTA_5H"}
    ]
    runtime = world.runtime(make_llm_handler(world))
    runtime.run_cycle()  # submit → accept(REFUSED) → readmit → SUBMITTED
    # the readmitted attempt is refused too (the fake's readmit set ACCEPTED)
    record.attempts[-1] = {
        "attempt": 2,
        "launched": False,
        "outcome": "REFUSED",
        "refusal_reason": "QUOTA_5H",
    }
    record.state = "REFUSED"
    world.clock.advance(ms=5_000)
    runtime.run_cycle()  # poll → REFUSED_PRELAUNCH + deferral
    op = world.op_row(job_id)
    assert op["state"] == "REFUSED_PRELAUNCH"

    # the deferral elapses; the gateway is red now: the rearm must be refused
    world.client.health_ok = False
    world.clock.advance(ms=60_000)
    runtime.run_cycle()
    job = world.job_row(job_id)
    assert job["status"] == "FAILED" and job["error_code"] == "LLM_GATEWAY_UNHEALTHY"
    assert world.op_row(job_id)["state"] == "REFUSED_PRELAUNCH"  # untouched
    assert ("readmit", call.invocation_id) not in world.client.calls[-2:]


# --- A0-D fix2 AD5-6: conflicting result and quota replays ----------------------------------


def _settled_invocation(world, output):
    """Submit → RUNNING → DONE(SUCCEEDED): one mirrored settlement."""
    job_id = world.enqueue_llm_job()
    call = world.call_for(job_id)
    record = world.client.script_invocation(call.invocation_id, state="RUNNING")
    runtime = world.runtime(make_llm_handler(world))
    runtime.run_cycle()  # SUBMITTED → RUNNING
    record.state = "DONE"
    record.result = FakeLlmGatewayClient.succeeded_result(call.invocation_id, output)
    record.attempts = [{"attempt": 1, "launched": True, "outcome": "SUCCEEDED"}]
    world.clock.advance(ms=5_000)
    runtime.run_cycle()
    assert world.job_row(job_id)["status"] == "SUCCEEDED"
    return job_id, call, record


def test_ad5_6_a_conflicting_result_replay_raises(llm_world):
    """AD5-6: unchanged attempt metadata but a changed output/hash must raise
    Conflict — round 1 silently replaced the invocation's result."""
    from microdrama.contracts.errors import Conflict as ContractConflict
    from microdrama.llm.step import mirror_invocation_result

    world = llm_world
    job_id, call, record = _settled_invocation(world, {"line": "one", "confidence": 0.5})
    tampered = FakeLlmGatewayClient.succeeded_result(call.invocation_id, {"line": "two"})
    with pytest.raises(ContractConflict):
        with world.db.transaction() as tx:
            mirror_invocation_result(
                tx,
                call.invocation_id,
                {"state": "DONE", "attempts": list(record.attempts)},
                tampered,
                tampered["structured_output_text"],
            )
    # the stored evidence is untouched
    assert (
        world.invocation_row(call.logical_call_id)["structured_output_text"]
        == (record.result["structured_output_text"])
    )


def test_ad5_6_b_a_conflicting_quota_replay_raises(llm_world):
    """AD5-6: a changed quota for the same attempt is a Conflict too — round 1
    kept the OLD quota row (ON CONFLICT DO NOTHING) while the result changed."""
    from microdrama.contracts.errors import Conflict as ContractConflict
    from microdrama.llm.step import mirror_invocation_result

    world = llm_world
    quota = {
        "5h_bp": 1000,
        "5h_reset_ms": 1_800_000_000_000,
        "week_bp": 2500,
        "week_reset_ms": 1_900_000_000_000,
    }
    job_id = world.enqueue_llm_job()
    call = world.call_for(job_id)
    record = world.client.script_invocation(call.invocation_id, state="RUNNING")
    runtime = world.runtime(make_llm_handler(world))
    runtime.run_cycle()
    result = FakeLlmGatewayClient.succeeded_result(call.invocation_id, {"line": "q"})
    result["quota_before"] = dict(quota)
    result["quota_after"] = {**quota, "5h_bp": 1010}
    record.state = "DONE"
    record.result = result
    record.attempts = [{"attempt": 1, "launched": True, "outcome": "SUCCEEDED"}]
    world.clock.advance(ms=5_000)
    runtime.run_cycle()
    # the same attempt, the same output, DIFFERENT quota readings
    tampered_quota = {**result, "quota_after": {**quota, "5h_bp": 9999}}
    with pytest.raises(ContractConflict):
        with world.db.transaction() as tx:
            mirror_invocation_result(
                tx,
                call.invocation_id,
                {"state": "DONE", "attempts": list(record.attempts)},
                tampered_quota,
                result["structured_output_text"],
            )


def test_ad5_6_c_a_distinct_later_attempt_supersedes_the_invocation_result(llm_world):
    """AD5-6: a genuinely later attempt may supersede the invocation-level
    mirror — conflict detection must not freeze the first result forever."""
    from microdrama.llm.step import mirror_invocation_result

    world = llm_world
    job_id, call, record = _settled_invocation(world, {"line": "one"})
    later = FakeLlmGatewayClient.succeeded_result(call.invocation_id, {"line": "two"})
    later["attempt"] = 2
    with world.db.transaction() as tx:
        mirror_invocation_result(
            tx,
            call.invocation_id,
            {
                "state": "DONE",
                "attempts": [
                    record.attempts[0],
                    {"attempt": 2, "launched": True, "outcome": "SUCCEEDED"},
                ],
                # the faithful status shape (AD7-2): the record exposes every
                # settled attempt's durable payload — attempt 1's exactly as it
                # settled, attempt 2's the superseding result
                "results": {"1": record.results["1"], "2": later},
            },
            later,
            later["structured_output_text"],
        )
    invocation = world.invocation_row(call.logical_call_id)
    assert invocation["structured_output_text"] == later["structured_output_text"]
    with world.db.transaction(readonly=True) as tx:
        rows = tx.fetchall(
            "SELECT attempt FROM llm_invocation_attempts WHERE invocation_id = %s ORDER BY attempt",
            (uuid.UUID(call.invocation_id),),
        )
    assert [r["attempt"] for r in rows] == [1, 2]


# --- A0-D fix3 AD6-1: the frozen identity is persisted once, reloaded forever ----------------


def test_ad6_1_the_persisted_identity_is_reloaded_not_refilled(llm_world):
    """AD6-1: an EXISTING call's frozen identity is reloaded from the persisted
    frozen call — populated only once at first freeze, never refilled from
    current configuration. Recomposing the step with a different expected
    identity (A→B) must not move the request hash of the same invocation: the
    replayed POST would otherwise conflict (round 2 refilled B on every claim)."""
    from dataclasses import replace

    from microdrama.contracts.enums import Provenance
    from microdrama.llm.step import LlmStep

    world = llm_world
    job_id = world.enqueue_llm_job()
    call = replace(world.call_for(job_id), policy_identity=None)
    world.client.script_invocation(call.invocation_id, state="ACCEPTED")

    def handler(ctx):
        world.step.ensure(ctx, call)

    runtime = world.runtime(handler)
    runtime.run_cycle()  # claim 1: the identity is populated ONCE (identity A)
    posted_a = world.client.script[call.invocation_id].request_text
    assert posted_a is not None and json.loads(posted_a)["policy_identity"] == "fake-identity"

    # the step is recomposed with a DIFFERENT configured identity (A→B), and
    # the operation returns to PENDING_SUBMIT (the durable state a crash or
    # the reconciler leaves before a resubmission)
    world.step = LlmStep(
        world.jobs,
        world.db,
        world.client,
        world.clock,
        world.settings,
        expected_policy_identity="sha256:identity-b",
        provenance=Provenance.FAKE_SYNTHETIC,
    )
    with world.db.transaction() as tx:
        tx.execute(
            "UPDATE provider_operations SET state = 'PENDING_SUBMIT' "
            "WHERE provider = %s AND client_token = %s",
            ("dramabox-llm-gateway", call.invocation_id),
        )
    # claim 2 must actually run: past the poll window, else the cycle finds no
    # claimable job and the resubmission never happens
    world.clock.advance(ms=10_000)
    accepts_before = [c for c in world.client.calls if c == ("accept", call.invocation_id)]
    world.runtime(handler).run_cycle()  # claim 2: resubmits the frozen request
    accepts_after = [c for c in world.client.calls if c == ("accept", call.invocation_id)]
    assert len(accepts_after) == len(accepts_before) + 1, "claim 2 resubmitted the frozen POST"

    # the frozen request never moved: identity A replayed byte-identically
    assert world.client.script[call.invocation_id].request_text == posted_a
    frozen = json.loads(world.invocation_row(call.logical_call_id)["frozen_call_text"])
    assert frozen["policy_identity"] == "fake-identity"
    assert world.job_row(job_id)["status"] != "FAILED"


# --- A0-D fix4 AD7-1: DONE validation binds to the frozen call's identity ----------------------


def test_ad7_1_an_identity_a_result_completes_under_b_configuration(llm_world):
    """AD7-1: the frozen identity survives the A→B configuration change all
    the way through COMPLETION (fix3 stopped at the replayed POST): the honest
    identity-A result of an invocation frozen under A must settle SUCCEEDED
    while the step is configured for B — round 3 validated DONE against the
    CONFIGURED identity, so the valid A result settled FAILED/INVALID_OUTPUT."""
    from microdrama.contracts.enums import Provenance
    from microdrama.llm.step import LlmStep

    world = llm_world
    job_id = world.enqueue_llm_job()
    call = world.call_for(job_id)  # frozen with policy_identity A ("fake-identity")
    record = world.client.script_invocation(call.invocation_id, state="ACCEPTED")
    runtime = world.runtime(make_llm_handler(world))
    runtime.run_cycle()  # claim 1: accept → SUBMITTED, the call frozen under A
    posted_a = world.client.script[call.invocation_id].request_text
    assert posted_a is not None and json.loads(posted_a)["policy_identity"] == "fake-identity"

    # the step is recomposed with a DIFFERENT configured identity (A→B)…
    world.step = LlmStep(
        world.jobs,
        world.db,
        world.client,
        world.clock,
        world.settings,
        expected_policy_identity="sha256:identity-b",
        provenance=Provenance.FAKE_SYNTHETIC,
    )
    # …and the gateway settles DONE with the honest identity-A result
    result = FakeLlmGatewayClient.succeeded_result(call.invocation_id, _output(call))
    record.state = "DONE"
    record.result = result
    record.attempts = [{"attempt": 1, "launched": True, "outcome": "SUCCEEDED"}]
    world.clock.advance(ms=5_000)
    world.runtime(make_llm_handler(world)).run_cycle()  # claim 2: poll → DONE

    # the completion validates against the FROZEN identity (A), never B
    assert world.op_row(job_id)["state"] == "SUCCEEDED"
    assert world.job_row(job_id)["status"] == "SUCCEEDED"
    invocation = world.invocation_row(call.logical_call_id)
    assert invocation["outcome"] == "SUCCEEDED"
    assert invocation["policy_identity"] == "fake-identity"
    assert invocation["structured_output_text"] == result["structured_output_text"]


# --- A0-D fix3 AD6-5: complete per-attempt result evidence on replay -------------------------
#
# round 2's test_ad5_6_a/b (above) stay the record for outcome/hash/usage/cost
# and quota readings; AD6-5 below extends the compared evidence to the
# auxiliary fields and to field ABSENCE.


def _ad6_5_settled(world, result_extra: dict) -> tuple:
    """Settle attempt 1 with quota readings, then hand back the pieces an
    AD6-5 replay mutates."""
    job_id = world.enqueue_llm_job()
    call = world.call_for(job_id)
    record = world.client.script_invocation(call.invocation_id, state="RUNNING")
    runtime = world.runtime(make_llm_handler(world))
    runtime.run_cycle()
    result = FakeLlmGatewayClient.succeeded_result(call.invocation_id, {"line": "ad6-5"})
    result.update(result_extra)
    quota = {
        "5h_bp": 1000,
        "5h_reset_ms": 1_800_000_000_000,
        "week_bp": 2500,
        "week_reset_ms": 1_900_000_000_000,
    }
    result.setdefault("quota_before", dict(quota))
    result.setdefault("quota_after", {**quota, "5h_bp": 1010})
    record.state = "DONE"
    record.result = result
    record.attempts = [{"attempt": 1, "launched": True, "outcome": "SUCCEEDED"}]
    world.clock.advance(ms=5_000)
    runtime.run_cycle()
    return job_id, call, record, result


@pytest.mark.parametrize(
    "mutation",
    [
        pytest.param({"policy_identity": "sha256:someone-else"}, id="changed-identity"),
        pytest.param({"cli_version": "9.9.999"}, id="changed-cli-version"),
        pytest.param({"usage_unavailable": True}, id="flipped-usage-unavailable"),
    ],
)
def test_ad6_5_a_same_attempt_replay_with_changed_auxiliary_evidence_raises(llm_world, mutation):
    """AD6-5: the replay comparison covers the COMPLETE per-attempt result
    evidence — a changed policy identity, CLI version or usage_unavailable on
    the SAME attempt is a Conflict (round 2 compared only outcome/hash/usage/
    cost, so these replayed silently and overwrote the stored evidence)."""
    from microdrama.contracts.errors import Conflict as ContractConflict
    from microdrama.llm.step import mirror_invocation_result

    world = llm_world
    _job_id, call, record, result = _ad6_5_settled(world, {})
    tampered = {**result, **mutation}
    with pytest.raises(ContractConflict):
        with world.db.transaction() as tx:
            mirror_invocation_result(
                tx,
                call.invocation_id,
                {"state": "DONE", "attempts": list(record.attempts)},
                tampered,
                result["structured_output_text"],
            )
    # the stored evidence is untouched
    row = world.invocation_row(call.logical_call_id)
    assert row["policy_identity"] == "fake-identity" and row["cli_version"] == "2.1.322"


def test_ad6_5_b_a_replay_that_removes_recorded_quota_evidence_raises(llm_world):
    """AD6-5: field absence is evidence too — replaying the SAME attempt with
    its previously recorded quota readings REMOVED is a Conflict (round 2
    returned early on a result without readings and kept the stale row)."""
    from microdrama.contracts.errors import Conflict as ContractConflict
    from microdrama.llm.step import mirror_invocation_result

    world = llm_world
    _job_id, call, record, result = _ad6_5_settled(world, {})
    stripped = {
        k: v
        for k, v in result.items()
        if k not in ("quota_before", "quota_after", "concurrent_jobs")
    }
    with pytest.raises(ContractConflict):
        with world.db.transaction() as tx:
            mirror_invocation_result(
                tx,
                call.invocation_id,
                {"state": "DONE", "attempts": list(record.attempts)},
                stripped,
                result["structured_output_text"],
            )
    with world.db.transaction(readonly=True) as tx:
        rows = tx.fetchall(
            "SELECT attempt FROM quota_observations WHERE invocation_id = %s",
            (uuid.UUID(call.invocation_id),),
        )
    assert [r["attempt"] for r in rows] == [1], "the recorded quota evidence must survive"


# --- A0-D fix3 AD6-6: a result is bound to its attempt ----------------------------------------


def test_ad6_6_a_result_less_cancellation_derives_from_its_attempt_entry(llm_world):
    """AD6-6: after refusal 1 (result 1 recorded), readmission and a queued
    cancellation 2, the status body's stale ``result`` is attempt 1's — the
    mirror must NOT assign it to attempt 2: the invocation settles CANCELLED
    from attempt 2's own entry and attempt 1's quota stays attempt 1's (round
    2 stored outcome REFUSED and duplicated the quota under attempt 2)."""
    from microdrama.llm.step import mirror_invocation_result

    world = llm_world
    quota = {
        "5h_bp": 2000,
        "5h_reset_ms": 1_800_000_000_000,
        "week_bp": 2500,
        "week_reset_ms": 1_900_000_000_000,
    }
    refused = {
        "schema": "ai-route.result/3",
        "invocation_id": None,  # filled below
        "attempt": 1,
        "outcome": "REFUSED",
        "launched": False,
        "refusal_reason": "QUOTA_UNREADABLE",
        "retry_at_ms": 1_800_005_000_000,
        "policy_identity": "fake-identity",
        "cli_version": "2.1.322",
        "quota_before": dict(quota),
        "quota_after": dict(quota),
        "ended_at_ms": 1_800_000_000_000,
    }
    job_id = world.enqueue_llm_job()
    call = world.call_for(job_id)
    refused["invocation_id"] = call.invocation_id
    # the invocation row must exist before any mirror (the §5.1 flow creates
    # it): attempt 1 refused through the real step, readmitted to attempt 2
    scripted = world.client.script_invocation(call.invocation_id, state="REFUSED", result=refused)
    scripted.attempts = [{"attempt": 1, "launched": False}]
    world.runtime(make_llm_handler(world)).run_cycle()  # refuse + readmit → attempt 2
    assert scripted.attempts[-1]["attempt"] == 2, "readmission opened attempt 2"
    record = {
        "state": "CANCELLED",
        "attempts": [
            # attempt 1 exactly as the refusal cycle persisted its evidence
            {"attempt": 1, "launched": False, "outcome": "REFUSED"},
            {
                "attempt": 2,
                "launched": False,
                "outcome": "CANCELLED",
                "ended_at_ms": 2,
            },
        ],
        "results": {"1": refused},
        "result": refused,  # the round-2 gateway still exposed attempt 1's result
    }
    with world.db.transaction() as tx:
        mirror_invocation_result(tx, call.invocation_id, record, refused, None)
    invocation = world.invocation_row(call.logical_call_id)
    assert invocation["outcome"] == "CANCELLED", "the cancellation is attempt 2's own outcome"
    with world.db.transaction(readonly=True) as tx:
        attempts = tx.fetchall(
            "SELECT attempt, outcome FROM llm_invocation_attempts "
            "WHERE invocation_id = %s ORDER BY attempt",
            (uuid.UUID(call.invocation_id),),
        )
        quotas = tx.fetchall(
            "SELECT attempt FROM quota_observations WHERE invocation_id = %s ORDER BY attempt",
            (uuid.UUID(call.invocation_id),),
        )
    assert [(a["attempt"], a["outcome"]) for a in attempts] == [
        (1, "REFUSED"),
        (2, "CANCELLED"),
    ]
    assert [q["attempt"] for q in quotas] == [1], "attempt 2 has no quota of its own"


# --- A0-D fix4 AD7-2: immutable complete result evidence per attempt --------------------------


def _ad7_2_two_settled_attempts(world) -> tuple:
    """Attempts 1 (a pre-launch refusal carrying quota evidence) and 2 (a
    success carrying quota evidence) both settle through the real step; the
    pieces an AD7-2 historical replay mutates."""
    quota = {
        "5h_bp": 1500,
        "5h_reset_ms": 1_800_000_000_000,
        "week_bp": 2500,
        "week_reset_ms": 1_900_000_000_000,
    }
    job_id = world.enqueue_llm_job()
    call = world.call_for(job_id)
    refused = FakeLlmGatewayClient.succeeded_result(call.invocation_id, _output(call))
    refused.update(
        {
            "outcome": "REFUSED",
            "launched": False,
            "refusal_reason": "QUOTA_5H",
            "retry_at_ms": 1,
            "quota_before": dict(quota),
            "quota_after": dict(quota),
        }
    )
    record = world.client.script_invocation(call.invocation_id, state="REFUSED", result=refused)
    record.attempts = [
        {"attempt": 1, "launched": False, "outcome": "REFUSED", "refusal_reason": "QUOTA_5H"}
    ]
    runtime = world.runtime(make_llm_handler(world))
    runtime.run_cycle()  # accept replays the refusal → mirrored → readmit 2 → SUBMITTED
    assert world.op_row(job_id)["state"] == "SUBMITTED"

    success = FakeLlmGatewayClient.succeeded_result(call.invocation_id, _output(call), attempt=2)
    success["quota_before"] = dict(quota)
    success["quota_after"] = {**quota, "5h_bp": 1510}
    record.state = "DONE"
    record.result = success
    record.attempts = [
        dict(record.attempts[0]),
        {"attempt": 2, "launched": True, "outcome": "SUCCEEDED"},
    ]
    world.clock.advance(ms=5_000)
    runtime.run_cycle()  # poll → DONE → SUCCEEDED
    assert world.job_row(job_id)["status"] == "SUCCEEDED"
    return job_id, call, record, refused, success


@pytest.mark.parametrize(
    "mutation",
    [
        pytest.param({"cli_version": "9.9.999"}, id="changed-cli-version"),
        pytest.param({"policy_identity": "sha256:someone-else"}, id="changed-identity"),
        pytest.param({"usage_unavailable": True}, id="flipped-usage-unavailable"),
    ],
)
def test_ad7_2_a_a_historical_replay_with_changed_result_evidence_raises(llm_world, mutation):
    """AD7-2: after attempts 1 and 2 settle, replaying the record with attempt
    1's exposed payload changed raised NO Conflict at round 3 — attempt 1's
    number is below prior_max (the invocation-level comparison never runs for
    it) and the historical payload processing compared only the quota
    readings. The attempt row now pins the COMPLETE per-attempt result
    evidence, so the doctored historical payload is a Conflict."""
    from microdrama.contracts.errors import Conflict as ContractConflict
    from microdrama.llm.step import mirror_invocation_result

    world = llm_world
    _job_id, call, record, refused, success = _ad7_2_two_settled_attempts(world)
    doctored = {**refused, **mutation}
    replay = {
        "state": "DONE",
        "attempts": [dict(entry) for entry in record.attempts],
        "results": {"1": doctored, "2": success},
        # the settling result replays byte-identically: every check round 3
        # ran passes, and only the historical payload is doctored
        "result": success,
    }
    with pytest.raises(ContractConflict):
        with world.db.transaction() as tx:
            mirror_invocation_result(
                tx, call.invocation_id, replay, success, success["structured_output_text"]
            )
    # the stored evidence is untouched
    invocation = world.invocation_row(call.logical_call_id)
    assert invocation["outcome"] == "SUCCEEDED"
    assert invocation["policy_identity"] == "fake-identity"
    assert invocation["cli_version"] == "2.1.322"


def test_ad7_2_b_a_historical_replay_that_removes_a_field_raises(llm_world):
    """AD7-2: field absence is evidence on the per-attempt payload too — a
    replay whose exposed attempt-1 payload lost its ``cli_version`` (not just
    changed it) is a Conflict, exactly like the quota readings it already
    applied to."""
    from microdrama.contracts.errors import Conflict as ContractConflict
    from microdrama.llm.step import mirror_invocation_result

    world = llm_world
    _job_id, call, record, refused, success = _ad7_2_two_settled_attempts(world)
    stripped = {k: v for k, v in refused.items() if k != "cli_version"}
    replay = {
        "state": "DONE",
        "attempts": [dict(entry) for entry in record.attempts],
        "results": {"1": stripped, "2": success},
        "result": success,
    }
    with pytest.raises(ContractConflict):
        with world.db.transaction() as tx:
            mirror_invocation_result(
                tx, call.invocation_id, replay, success, success["structured_output_text"]
            )


def test_ad7_2_c_an_identical_historical_replay_still_passes(llm_world):
    """AD7-2 control: a byte-identical replay of the settled record — both
    attempt payloads exposed exactly as they settled — is still a no-op, never
    a Conflict (the pinning must not break legitimate replays)."""
    from microdrama.llm.step import mirror_invocation_result

    world = llm_world
    _job_id, call, record, refused, success = _ad7_2_two_settled_attempts(world)
    replay = {
        "state": "DONE",
        "attempts": [dict(entry) for entry in record.attempts],
        "results": {"1": refused, "2": success},
        "result": success,
    }
    with world.db.transaction() as tx:
        mirror_invocation_result(
            tx, call.invocation_id, replay, success, success["structured_output_text"]
        )
    invocation = world.invocation_row(call.logical_call_id)
    assert invocation["outcome"] == "SUCCEEDED"  # untouched
    with world.db.transaction(readonly=True) as tx:
        rows = tx.fetchall(
            "SELECT attempt, outcome FROM llm_invocation_attempts "
            "WHERE invocation_id = %s ORDER BY attempt",
            (uuid.UUID(call.invocation_id),),
        )
    assert [(r["attempt"], r["outcome"]) for r in rows] == [
        (1, "REFUSED"),
        (2, "SUCCEEDED"),
    ]


# --- A0-D fix5 AD8-1: raw quota/concurrency evidence in the per-attempt hash ------------------


def _ad8_1_two_settled_attempts(world, *, first_attempt_quota: bool) -> tuple:
    """AD8-1 fixture: attempts 1 (a pre-launch refusal) and 2 (a success with
    quota) settle through the real step. ``first_attempt_quota`` picks the
    shape the replay attacks: a quota-LESS attempt-1 payload (readings added
    later) or a quota-carrying one (readings doctored later)."""
    quota = {
        "5h_bp": 1500,
        "5h_reset_ms": 1_800_000_000_000,
        "week_bp": 2500,
        "week_reset_ms": 1_900_000_000_000,
    }
    job_id = world.enqueue_llm_job()
    call = world.call_for(job_id)
    refused = FakeLlmGatewayClient.succeeded_result(call.invocation_id, _output(call))
    refused.update(
        {
            "outcome": "REFUSED",
            "launched": False,
            "refusal_reason": "QUOTA_5H",
            "retry_at_ms": 1,
        }
    )
    if first_attempt_quota:
        refused.update({"quota_before": dict(quota), "quota_after": dict(quota)})
    record = world.client.script_invocation(call.invocation_id, state="REFUSED", result=refused)
    record.attempts = [
        {"attempt": 1, "launched": False, "outcome": "REFUSED", "refusal_reason": "QUOTA_5H"}
    ]
    runtime = world.runtime(make_llm_handler(world))
    runtime.run_cycle()  # accept replays the refusal → mirrored → readmit 2 → SUBMITTED
    assert world.op_row(job_id)["state"] == "SUBMITTED"

    success = FakeLlmGatewayClient.succeeded_result(call.invocation_id, _output(call), attempt=2)
    success["quota_before"] = dict(quota)
    success["quota_after"] = {**quota, "5h_bp": 1510}
    record.state = "DONE"
    record.result = success
    record.attempts = [
        dict(record.attempts[0]),
        {"attempt": 2, "launched": True, "outcome": "SUCCEEDED"},
    ]
    world.clock.advance(ms=5_000)
    runtime.run_cycle()  # poll → DONE → SUCCEEDED
    assert world.job_row(job_id)["status"] == "SUCCEEDED"
    return job_id, call, record, refused, success


def _ad8_1_quota_attempts(world, invocation_id) -> set[int]:
    """The attempts that have a quota_observations row."""
    with world.db.transaction(readonly=True) as tx:
        rows = tx.fetchall(
            "SELECT attempt FROM quota_observations WHERE invocation_id = %s",
            (uuid.UUID(invocation_id),),
        )
    return {row["attempt"] for row in rows}


@pytest.mark.parametrize(
    "addition",
    [
        pytest.param(
            {
                "quota_before": {
                    "5h_bp": 1500,
                    "5h_reset_ms": 1_800_000_000_000,
                    "week_bp": 2500,
                    "week_reset_ms": 1_900_000_000_000,
                },
                "quota_after": {
                    "5h_bp": 1505,
                    "5h_reset_ms": 1_800_000_000_000,
                    "week_bp": 2500,
                    "week_reset_ms": 1_900_000_000_000,
                },
            },
            id="quota-readings-added",
        ),
        pytest.param({"concurrent_jobs": 7}, id="concurrent-jobs-added"),
        pytest.param({"concurrent_jobs_ms": 7}, id="concurrent-jobs-ms-added"),
    ],
)
def test_ad8_1_a_a_historical_replay_adding_raw_evidence_raises(llm_world, addition):
    """AD8-1: the round-4 evidence hash covered the normalized quota columns'
    source fields but not the RAW quota/concurrency payloads — after attempts 1
    (quota-less) and 2 settle, a replay that ADDS quota readings to attempt 1's
    exposed payload raised no Conflict and inserted a fabricated quota
    observation. Field presence is evidence: the raw payload joins the hash."""
    from microdrama.contracts.errors import Conflict as ContractConflict
    from microdrama.llm.step import mirror_invocation_result

    world = llm_world
    _job_id, call, record, refused, success = _ad8_1_two_settled_attempts(
        world, first_attempt_quota=False
    )
    assert _ad8_1_quota_attempts(world, call.invocation_id) == {2}, (
        "attempt 1 settled without readings: no quota row of its own"
    )
    doctored = {**refused, **addition}
    replay = {
        "state": "DONE",
        "attempts": [dict(entry) for entry in record.attempts],
        "results": {"1": doctored, "2": success},
        # the settling result replays byte-identically; only the historical
        # payload gains evidence the settlement never saw
        "result": success,
    }
    with pytest.raises(ContractConflict):
        with world.db.transaction() as tx:
            mirror_invocation_result(
                tx, call.invocation_id, replay, success, success["structured_output_text"]
            )
    assert _ad8_1_quota_attempts(world, call.invocation_id) == {2}, (
        "the fabricated attempt-1 observation was never inserted"
    )


def test_ad8_1_b_a_historical_replay_changing_quota_reset_timing_raises(llm_world):
    """AD8-1: changing ONLY ``quota_after``'s reset timing passed silently —
    the evidence hash ignored the raw payloads, and the quota row's
    normalization (``reset(before) or reset(after)``) selected the unchanged
    ``quota_before`` value, so no comparison ever saw the change. The raw
    payload joins the hash: any reset-timing change is a Conflict."""
    from microdrama.contracts.errors import Conflict as ContractConflict
    from microdrama.llm.step import mirror_invocation_result

    world = llm_world
    _job_id, call, record, refused, success = _ad8_1_two_settled_attempts(
        world, first_attempt_quota=True
    )
    assert _ad8_1_quota_attempts(world, call.invocation_id) == {1, 2}
    doctored = {
        **refused,
        "quota_after": {
            **refused["quota_after"],
            "5h_reset_ms": 1_800_000_000_000 + 3_600_000,
            "week_reset_ms": 1_900_000_000_000 + 3_600_000,
        },
    }
    replay = {
        "state": "DONE",
        "attempts": [dict(entry) for entry in record.attempts],
        "results": {"1": doctored, "2": success},
        "result": success,
    }
    with pytest.raises(ContractConflict):
        with world.db.transaction() as tx:
            mirror_invocation_result(
                tx, call.invocation_id, replay, success, success["structured_output_text"]
            )
    with world.db.transaction(readonly=True) as tx:
        row = tx.fetchone(
            "SELECT five_hour_reset_at_ms, week_reset_at_ms FROM quota_observations "
            "WHERE invocation_id = %s AND attempt = 1",
            (uuid.UUID(call.invocation_id),),
        )
    assert row["five_hour_reset_at_ms"] == 1_800_000_000_000, "the stored reading is untouched"
    assert row["week_reset_at_ms"] == 1_900_000_000_000


def test_ad8_1_c_an_identical_replay_with_raw_evidence_still_passes(llm_world):
    """AD8-1 control: a byte-identical replay — both attempt payloads exposed
    exactly as they settled, raw quota readings included — stays a no-op; the
    pinning must not break legitimate replays."""
    from microdrama.llm.step import mirror_invocation_result

    world = llm_world
    _job_id, call, record, refused, success = _ad8_1_two_settled_attempts(
        world, first_attempt_quota=True
    )
    replay = {
        "state": "DONE",
        "attempts": [dict(entry) for entry in record.attempts],
        "results": {"1": refused, "2": success},
        "result": success,
    }
    with world.db.transaction() as tx:
        mirror_invocation_result(
            tx, call.invocation_id, replay, success, success["structured_output_text"]
        )
    assert world.invocation_row(call.logical_call_id)["outcome"] == "SUCCEEDED"


# --- A0-D fix2 AD5-7: readmission preserves the refused attempt's quota ---------------------


def test_ad5_7_readmit_preserves_the_refused_attempts_quota(llm_world):
    """AD5-7: the submit path readmits a refused invocation without mirroring
    its settlement — the refused attempt's quota observation was lost (the
    round-1 test accepted three attempts but only two quota rows)."""
    world = llm_world
    job_id = world.enqueue_llm_job()
    call = world.call_for(job_id)
    quota = {
        "5h_bp": 3000,
        "5h_reset_ms": 1_800_000_000_000,
        "week_bp": 2500,
        "week_reset_ms": 1_900_000_000_000,
    }
    refused = FakeLlmGatewayClient.succeeded_result(call.invocation_id, _output(call))
    refused.update(
        {
            "outcome": "REFUSED",
            "launched": False,
            "refusal_reason": "QUOTA_5H",
            "retry_at_ms": 1,
            "quota_before": dict(quota),
            "quota_after": dict(quota),
        }
    )
    record = world.client.script_invocation(call.invocation_id, state="REFUSED", result=refused)
    record.attempts = [
        {"attempt": 1, "launched": False, "outcome": "REFUSED", "refusal_reason": "QUOTA_5H"}
    ]
    world.runtime(make_llm_handler(world)).run_cycle()  # submit → readmit → SUBMITTED
    with world.db.transaction(readonly=True) as tx:
        rows = tx.fetchall(
            "SELECT attempt, five_hour_before_bp FROM quota_observations WHERE invocation_id = %s",
            (uuid.UUID(call.invocation_id),),
        )
    assert [(r["attempt"], r["five_hour_before_bp"]) for r in rows] == [(1, 3000)]

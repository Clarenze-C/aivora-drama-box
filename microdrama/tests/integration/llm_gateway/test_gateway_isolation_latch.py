"""AD-7: the qualification-bound isolation quarantine survives restarts and
stops queued launches.

A real ``ISOLATION_VIOLATION`` latches health red durably (a file in the
root-owned store, bound to the frozen policy identity). A restart restores the
latch BEFORE serving, ``pump()`` refuses to launch queued work while it is
latched, and only an explicit requalification bound to the configured expected
policy identity clears it.
"""

from __future__ import annotations

import time

from gw_helpers import accept_invocation, requires_systemd, wait_for_state

pytestmark = requires_systemd


def _wait_no_execution(gateway, invocation_id: str, seconds: float = 3.0) -> bool:
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if (gateway.store / "invocations" / invocation_id / "executions.txt").exists():
            return False
        time.sleep(0.1)
    return True


def test_ad7_the_latch_survives_a_restart_and_blocks_queued_launches(gateway_factory):
    gateway = gateway_factory("--poll-interval-ms", "300")
    violation = accept_invocation(gateway.client, scenario="isolation_violation")
    wait_for_state(gateway.client, violation, ("DONE",))
    health = gateway.client.get("/v1/health")[1]
    assert health["ok"] is False
    assert health["last_isolation_violation"]["invocation_id"] == violation
    # a second invocation is queued behind the red gateway
    queued = accept_invocation(gateway.client, scenario="ok")
    # the gateway dies hard and comes back on the same store
    gateway.kill()
    restarted = gateway_factory("--poll-interval-ms", "300")
    health = restarted.client.get("/v1/health")[1]
    # the latch is restored before serving: still red, still bound to the
    # violation, without requalification
    assert health["ok"] is False
    assert health["last_isolation_violation"]["invocation_id"] == violation
    # and the queued work is NOT launched while latched (pump refuses)
    assert _wait_no_execution(restarted, queued, seconds=3.0), "queued work launched while latched"
    status, body = restarted.client.get(f"/v1/invocations/{queued}")
    assert status == 200 and body["state"] == "ACCEPTED"


def test_ad7_requalification_bound_to_the_expected_identity_clears_the_latch(gateway_factory):
    gateway = gateway_factory(
        "--poll-interval-ms", "300", "--expected-policy-identity", "sha256:qualification-2"
    )
    violation = accept_invocation(gateway.client, scenario="isolation_violation")
    wait_for_state(gateway.client, violation, ("DONE",))
    queued = accept_invocation(gateway.client, scenario="ok")
    assert _wait_no_execution(gateway, queued, seconds=2.0)
    # a different identity does not requalify
    status, body = gateway.client.post("/v1/requalify", {"policy_identity": "wrong"})
    assert status == 409
    assert gateway.client.get("/v1/health")[1]["ok"] is False
    assert _wait_no_execution(gateway, queued, seconds=1.5)
    # the configured expected identity starts the VERIFIED requalification
    # (A0-D fix2 AD5-10): a probe runs through the production launch path and
    # only its validated, identity-bound SUCCEEDED clears the latch
    status, body = gateway.client.post(
        "/v1/requalify", {"policy_identity": "sha256:qualification-2"}
    )
    assert status == 202, body
    assert body["requalified"] is False, "a probe must pass before clearance"
    probe_id = body["probe"]["invocation_id"]
    probe_final = wait_for_state(gateway.client, probe_id, ("DONE",), timeout=60)
    assert probe_final["result"]["outcome"] == "SUCCEEDED"
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        if gateway.client.get("/v1/health")[1]["ok"]:
            break
        time.sleep(0.2)
    assert gateway.client.get("/v1/health")[1]["ok"] is True
    final = wait_for_state(gateway.client, queued, ("DONE",), timeout=30)
    assert final["state"] == "DONE"

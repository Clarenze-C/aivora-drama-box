"""Unit containment (A0-4): whole-cgroup kills reap TERM-ignoring setsid grandchildren.

Deadline containment uses the ``--runtime-max-sec`` test seam (production derives
RuntimeMaxSec = deadline_s + 60); cancel containment uses the real stop path with
``--timeout-stop-sec 2`` (production 10 s).
"""

from __future__ import annotations

import errno
import os
import time

from gw_helpers import (
    accept_invocation,
    read_grandchild_pid,
    requires_systemd,
    wait_for_state,
)

pytestmark = requires_systemd


def _assert_pid_gone(pid: int) -> None:
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        try:
            os.kill(pid, 0)
        except OSError as exc:
            assert exc.errno == errno.ESRCH
            return
        time.sleep(0.2)
    raise AssertionError(f"pid {pid} survived the cgroup kill")


def test_runtime_max_sec_kills_the_whole_cgroup_including_the_grandchild(gateway_factory):
    gateway = gateway_factory("--runtime-max-sec", "3")
    invocation_id = accept_invocation(gateway.client, scenario="hang")
    wait_for_state(gateway.client, invocation_id, ("RUNNING",))
    grandchild_pid = read_grandchild_pid(gateway.store, invocation_id)
    # the unit hard-deadline kills the TERM-ignoring setsid grandchild; no result
    # was written, so the attempt is UNKNOWN, never relaunched
    final = wait_for_state(gateway.client, invocation_id, ("UNKNOWN",), timeout=60)
    assert final["state"] == "UNKNOWN"
    _assert_pid_gone(grandchild_pid)


def test_a_well_behaved_deadline_writes_its_result_before_the_unit_dies(gateway_factory):
    gateway = gateway_factory("--runtime-max-sec", "30")
    invocation_id = accept_invocation(gateway.client, scenario="deadline")
    final = wait_for_state(gateway.client, invocation_id, ("DONE",), timeout=60)
    assert final["state"] == "DONE"
    assert final["attempts"][-1]["outcome"] == "DEADLINE"


def test_cancel_escalates_to_kill_when_term_is_ignored(gateway_factory):
    gateway = gateway_factory()  # --timeout-stop-sec 2 from the fixture
    invocation_id = accept_invocation(gateway.client, scenario="hang")
    wait_for_state(gateway.client, invocation_id, ("RUNNING",))
    grandchild_pid = read_grandchild_pid(gateway.store, invocation_id)
    status, _ = gateway.client.post(f"/v1/invocations/{invocation_id}/cancel", {})
    assert status == 202
    final = wait_for_state(gateway.client, invocation_id, ("CANCELLED",), timeout=60)
    assert final["state"] == "CANCELLED"
    _assert_pid_gone(grandchild_pid)
    # the gateway itself is untouched and keeps serving
    assert gateway.client.get("/v1/health")[0] == 200

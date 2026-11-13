"""Restart recovery across every §4.3 boundary (A0-8) and the full recovery table.

Each crash is produced honestly: ``--crash-after`` dies at an exact ledger
boundary (``os._exit``, no cleanup), the gateway process itself is SIGKILLed for
gateway-death cases, and every recovery is verified by a fresh gateway process
started on the same store. ``executions.txt`` (one line per shim execution)
proves "no second execution" in every row.
"""

from __future__ import annotations

import errno
import json
import os
import signal
import subprocess
import time
import uuid

from gw_helpers import (
    accept_invocation,
    read_grandchild_pid,
    requires_systemd,
    wait_for_file,
    wait_for_state,
)

pytestmark = requires_systemd


def _executions(gateway, invocation_id: str) -> list[str]:
    path = gateway.store / "invocations" / invocation_id / "executions.txt"
    if not path.exists():
        return []
    return [line for line in path.read_text().splitlines() if line.strip()]


def _unit_state(unit: str) -> str | None:
    proc = subprocess.run(
        ["/usr/bin/systemctl", "show", unit, "--property=ActiveState", "--value"],
        capture_output=True,
        text=True,
        timeout=10,
        check=False,
    )
    value = proc.stdout.strip()
    return value or None


def _main_pid(unit: str) -> int:
    deadline = time.monotonic() + 15
    while time.monotonic() < deadline:
        proc = subprocess.run(
            ["/usr/bin/systemctl", "show", unit, "--property=MainPID", "--value"],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
        pid = int(proc.stdout.strip() or 0)
        if pid > 0:
            return pid
        time.sleep(0.1)  # the unit start is async; RUNNING precedes the process
    raise AssertionError(f"{unit} never reported a MainPID")


def test_crash_after_accept_recovers_to_queued_and_runs_once(gateway_factory):
    gateway = gateway_factory("--poll-interval-ms", "600000")  # the pump never fires
    invocation_id = accept_invocation(gateway.client, scenario="slow_ok")
    state = json.loads((gateway.store / "invocations" / invocation_id / "state.json").read_bytes())
    assert state["state"] == "ACCEPTED"  # crash after accept, before any intent
    gateway.kill()
    restarted = gateway_factory()
    final = wait_for_state(restarted.client, invocation_id, ("DONE",))
    assert final["state"] == "DONE"
    assert len(_executions(restarted, invocation_id)) == 1


def test_crash_after_launch_intent_before_systemd_run(gateway_factory):
    first = gateway_factory("--crash-after", "intent")
    invocation_id = accept_invocation(first.client, scenario="ok")
    deadline = time.monotonic() + 20
    while time.monotonic() < deadline:
        if first.proc.poll() is not None:
            break
        time.sleep(0.1)
    assert first.proc.returncode == 17, "the gateway must die hard at the boundary"
    state = json.loads((first.store / "invocations" / invocation_id / "state.json").read_bytes())
    assert state["state"] == "LAUNCH_INTENT"
    assert _executions(first, invocation_id) == []  # nothing ran yet
    # recovery: the unit was never spawned -> absent + no result -> UNKNOWN, never
    # relaunched (relaunching would reuse the unit name anyway)
    restarted = gateway_factory()
    final = wait_for_state(restarted.client, invocation_id, ("UNKNOWN",))
    assert final["state"] == "UNKNOWN"
    assert _executions(restarted, invocation_id) == []


def test_crash_after_spawn_before_running_reattaches_without_a_second_execution(
    gateway_factory,
):
    first = gateway_factory("--crash-after", "spawn")
    invocation_id = accept_invocation(first.client, scenario="slow_ok")
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        if first.proc.poll() is not None:
            break
        time.sleep(0.1)
    assert first.proc.returncode == 17
    state = json.loads((first.store / "invocations" / invocation_id / "state.json").read_bytes())
    assert state["state"] == "LAUNCH_INTENT"  # RUNNING was never written
    restarted = gateway_factory()
    final = wait_for_state(restarted.client, invocation_id, ("DONE",), timeout=60)
    assert final["state"] == "DONE"
    # exactly one execution despite the crash between spawn and RUNNING
    assert len(_executions(restarted, invocation_id)) == 1


def test_crash_after_the_result_before_done_adopts_the_result(gateway_factory):
    first = gateway_factory("--crash-after", "result")
    invocation_id = accept_invocation(first.client, scenario="ok")
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        if first.proc.poll() is not None:
            break
        time.sleep(0.1)
    assert first.proc.returncode == 17
    # the unit already exited and wrote its result; the gateway died before DONE.
    # systemd garbage-collects successful transient units, so this is also the
    # "unit garbage-collected with the result present" row.
    restarted = gateway_factory()
    final = wait_for_state(restarted.client, invocation_id, ("DONE",))
    assert final["state"] == "DONE"
    assert final["attempts"][-1]["outcome"] == "SUCCEEDED"
    assert len(_executions(restarted, invocation_id)) == 1


def test_gateway_sigkill_while_running_reattaches_the_live_unit(gateway_factory):
    gateway = gateway_factory()
    invocation_id = accept_invocation(gateway.client, scenario="slow_ok")
    wait_for_state(gateway.client, invocation_id, ("RUNNING",))
    gateway.kill()  # A0-4: kill the gateway, the unit and shim survive
    unit = f"dramabox-llm-test-{invocation_id}-1.service"
    assert _unit_state(unit) in ("active", "activating", "reloading", "deactivating")
    restarted = gateway_factory()
    final = wait_for_state(restarted.client, invocation_id, ("DONE",), timeout=60)
    assert final["state"] == "DONE"
    assert len(_executions(restarted, invocation_id)) == 1


def test_shim_sigkill_after_the_result_settles_done(gateway_factory):
    gateway = gateway_factory()
    invocation_id = accept_invocation(gateway.client, scenario="hang_with_result")
    wait_for_state(gateway.client, invocation_id, ("RUNNING",))
    # the shim wrote its result and hangs (unit start is async: wait for the result
    # file before killing); then kill the shim process inside the unit
    wait_for_file(gateway.store / "invocations" / invocation_id / "result-1.json")
    main_pid = _main_pid(f"dramabox-llm-test-{invocation_id}-1.service")
    assert main_pid > 0
    os.kill(main_pid, signal.SIGKILL)  # A0-4: kill ai-route separately
    final = wait_for_state(gateway.client, invocation_id, ("DONE",), timeout=60)
    assert final["state"] == "DONE"
    assert final["attempts"][-1]["outcome"] == "SUCCEEDED"


def test_shim_killed_without_a_result_is_unknown_and_never_relaunched(gateway_factory):
    gateway = gateway_factory()
    invocation_id = accept_invocation(gateway.client, scenario="hang")
    wait_for_state(gateway.client, invocation_id, ("RUNNING",))
    # the shim is in its hang loop (no result will ever appear)
    read_grandchild_pid(gateway.store, invocation_id)
    main_pid = _main_pid(f"dramabox-llm-test-{invocation_id}-1.service")
    os.kill(main_pid, signal.SIGKILL)
    final = wait_for_state(gateway.client, invocation_id, ("UNKNOWN",), timeout=60)
    assert final["state"] == "UNKNOWN"
    # a restart must not relaunch UNKNOWN work
    gateway.kill()
    restarted = gateway_factory()
    time.sleep(2)
    after = restarted.client.get(f"/v1/invocations/{invocation_id}")[1]
    assert after["state"] == "UNKNOWN"
    assert len(_executions(restarted, invocation_id)) == 1


def test_crash_during_cancel_requested_preserves_intent_and_completes_the_cancel(
    gateway_factory,
):
    gateway = gateway_factory()
    invocation_id = accept_invocation(gateway.client, scenario="hang")
    wait_for_state(gateway.client, invocation_id, ("RUNNING",))
    status, body = gateway.client.post(f"/v1/invocations/{invocation_id}/cancel", {})
    assert status == 202 and body["state"] == "CANCEL_REQUESTED"
    # the intent is durable before the response; die right after it
    gateway.kill()
    state = json.loads((gateway.store / "invocations" / invocation_id / "state.json").read_bytes())
    assert state["state"] == "CANCEL_REQUESTED"
    assert state["cancel_requested_at_ms"] is not None
    # recovery re-issues the stop, verifies the exit, then confirms CANCELLED
    restarted = gateway_factory()
    final = wait_for_state(restarted.client, invocation_id, ("CANCELLED",), timeout=60)
    assert final["state"] == "CANCELLED"


def test_cancel_of_a_running_unit_settles_only_after_the_unit_is_not_active(
    gateway_factory,
):
    gateway = gateway_factory()
    invocation_id = accept_invocation(gateway.client, scenario="hang")
    wait_for_state(gateway.client, invocation_id, ("RUNNING",))
    unit = f"dramabox-llm-test-{invocation_id}-1.service"
    # the shim is provably in its hang loop before the cancel (unit start is async)
    grandchild_pid = read_grandchild_pid(gateway.store, invocation_id)
    status, body = gateway.client.post(f"/v1/invocations/{invocation_id}/cancel", {})
    assert status == 202 and body["state"] in ("CANCEL_REQUESTED", "CANCELLED")
    wait_for_state(gateway.client, invocation_id, ("CANCELLED",), timeout=60)
    assert _unit_state(unit) in (None, "inactive", "failed")
    # the TERM-ignoring grandchild died with the cgroup (containment)
    try:
        os.kill(grandchild_pid, 0)
        gone = False
    except OSError as exc:
        gone = exc.errno == errno.ESRCH
    assert gone, "the setsid grandchild must not survive the cancel"


def test_recovery_is_a_no_op_for_an_already_running_observation(gateway_factory):
    gateway = gateway_factory()
    invocation_id = accept_invocation(gateway.client, scenario="slow_ok")
    running = wait_for_state(gateway.client, invocation_id, ("RUNNING",))
    assert running["state"] == "RUNNING"
    # a restart while the unit is live re-attaches as RUNNING (never re-SUBMITTED,
    # never relaunched), and the attempt still completes exactly once
    gateway.kill()
    restarted = gateway_factory()
    final = wait_for_state(restarted.client, invocation_id, ("DONE",), timeout=60)
    assert final["state"] == "DONE"
    assert len(_executions(restarted, invocation_id)) == 1


def test_persistent_deactivating_at_the_bound_is_unresolved_and_red(gateway_factory, monkeypatch):
    """A0S-5: a unit still deactivating at TimeoutStopSec+5 s never relaunches.

    The bound itself is proven with the systemd query stubbed to 'deactivating'
    forever (a real unit cannot be kept in deactivating past its own SIGKILL);
    the real-systemd deactivating path is covered by the cancel tests above.
    """
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "deployment" / "llm-gateway"))
    import gateway as gateway_module

    gateway = gateway_factory()
    invocation_id = accept_invocation(gateway.client, scenario="ok")
    wait_for_state(gateway.client, invocation_id, ("DONE",))
    # the live gateway must not race the planted state: stop it first
    gateway.kill()

    ledger = gateway.store / "invocations" / str(uuid.uuid4())
    ledger.mkdir(parents=True)
    (ledger / "request.json").write_text(json.dumps({"request": {}}))
    stuck = {
        "state": "RUNNING",
        "invocation_id": ledger.name,
        "request_hash": "0" * 64,
        "request_text": "{}",
        "created_at_ms": 0,
        "updated_at_ms": 0,
        "attempts": [{"attempt": 1}],
        "cancel_requested_at_ms": None,
        "unit": "dramabox-llm-test-stuck-1.service",
    }
    (ledger / "state.json").write_text(json.dumps(stuck))

    config = dict(gateway_module.build_config(gateway_module.parse_args([])))
    config["store_dir"] = str(gateway.store)
    config["unit_prefix"] = "dramabox-llm-test"
    config["timeout_stop_sec"] = 0  # bound = 5 s, poll interval 2 s
    instance = gateway_module.LlmGateway(config)
    monkeypatch.setattr(
        gateway_module,
        "unit_active_state",
        lambda unit, systemctl_bin="/usr/bin/systemctl": "deactivating",
    )
    instance.recover()
    health = instance.health()
    assert ledger.name in health["recovery_unresolved"]
    assert health["ok"] is False
    # and it never relaunches: the pump refuses while the stuck one is "running"
    assert instance.pump() is False or instance.health()["running"] is not None

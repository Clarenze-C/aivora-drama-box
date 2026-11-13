"""AD-1 / AD-8: the complete frozen request reaches the real A0-R1 interface,
and systemd failures are never mistaken for proof that nothing is running.

AD-1 (end to end, real transient units): the gateway must propagate model,
deadline, prompt, schema and budget through the flags the real CLI validates
and bind the frozen request's policy identity; the enforcing shim refuses any
incomplete interface exactly like the real CLI (exit 2, no result).

AD-8: a timed-out ``systemd-run`` may already have created its unit — the
gateway reconciles the ambiguous launch by deterministic unit name; a failed or
timed-out ``systemctl show`` is an inspection failure, never absence, so
nothing is settled on it and no cancel is falsely confirmed.
"""

from __future__ import annotations

import json
import subprocess
import sys
import textwrap
import time
import uuid
from pathlib import Path

from gw_helpers import (
    REPO,
    SHIM_SRC,
    SYSTEM_PYTHON,
    TEST_UNIT_PREFIX,
    accept_invocation,
    requires_systemd,
    wait_for_state,
)

pytestmark = requires_systemd


# --- AD-1: the interface, end to end ----------------------------------------------------


def test_ad1_the_complete_frozen_request_reaches_the_role_interface(gateway_factory):
    gateway = gateway_factory()
    invocation_id = accept_invocation(
        gateway.client, scenario="ok", model="opus", max_budget_microusd=500_000, deadline_s=77
    )
    final = wait_for_state(gateway.client, invocation_id, ("DONE",))
    assert final["state"] == "DONE"
    result = json.loads(
        (gateway.store / "invocations" / invocation_id / "result-1.json").read_bytes()
    )
    # the shim echoes the model it was actually given and is bound to the
    # frozen request's policy identity — both only exist through the interface
    assert result["requested_model"] == "opus"
    assert result["policy_identity"] == "test-identity"


def test_ad1_an_incomplete_request_is_refused_at_accept(gateway_factory):
    gateway = gateway_factory()
    incomplete = {
        "model": "sonnet",
        "prompt": "p",
        "scenario": "ok",
        "deadline_s": 60,
    }
    from gw_helpers import canonical_request

    status, body = gateway.client.post(
        "/v1/invocations",
        {"invocation_id": str(uuid.uuid4()), "request_text": canonical_request(incomplete)},
    )
    assert status == 400, body
    assert body["error"] == "BAD_REQUEST_TEXT"


def test_ad1_the_shim_refuses_an_interface_violation_like_the_real_cli(tmp_path: Path):
    """The shim enforces the same interface as the real CLI: a missing --model
    (or any other violation) refuses with exit 2 and NO result file."""
    result_path = tmp_path / "result-1.json"
    proc = subprocess.run(
        [
            SYSTEM_PYTHON,
            str(SHIM_SRC),
            str(tmp_path / "prompt.txt"),  # positional prompt file
            "--deadline-s",
            "60",
            "--invocation-id",
            str(uuid.uuid4()),
            "--attempt",
            "1",
            "--result-json",
            str(result_path),
        ],
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    (tmp_path / "prompt.txt").write_text("prompt\n")  # exists for the next case
    assert proc.returncode == 2, proc.stderr
    assert "allowlist" in proc.stderr
    assert not result_path.exists(), "a refused interface must not write a result"
    # and the complete interface runs
    proc = subprocess.run(
        [
            SYSTEM_PYTHON,
            str(SHIM_SRC),
            str(tmp_path / "prompt.txt"),
            "--model",
            "sonnet",
            "--max-budget-microusd",
            "1000000",
            "--deadline-s",
            "60",
            "--invocation-id",
            str(uuid.uuid4()),
            "--attempt",
            "1",
            "--result-json",
            str(result_path),
        ],
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    assert result_path.is_file()


# --- AD-8: ambiguous launches and inspection failures ------------------------------------


def _wrapper_dir(tmp_path: Path) -> Path:
    wrapper_dir = tmp_path / "wrappers"
    wrapper_dir.mkdir(exist_ok=True)
    return wrapper_dir


def _slow_systemd_run_wrapper(wrapper_dir: Path) -> Path:
    """Start the REAL systemd-run with the exact argv, then outlive the
    gateway's systemd-run timeout: the launch itself is ambiguous."""
    wrapper = wrapper_dir / "systemd-run-slow"
    wrapper.write_text(
        textwrap.dedent(
            """\
            #!/bin/sh
            /usr/bin/systemd-run "$@" &
            sleep 60
            """
        )
    )
    wrapper.chmod(0o755)
    return wrapper


def _flaky_systemctl_wrapper(wrapper_dir: Path, flag: Path) -> Path:
    """Exec the real systemctl, except `show` fails while the flag file exists:
    a failed inspection must never look like absence."""
    wrapper = wrapper_dir / "systemctl-flaky"
    wrapper.write_text(
        textwrap.dedent(
            f"""\
            #!/bin/sh
            if [ "$1" = "show" ] && [ -f "{flag}" ]; then
                echo "simulated systemd inspection failure" >&2
                exit 1
            fi
            exec /usr/bin/systemctl "$@"
            """
        )
    )
    wrapper.chmod(0o755)
    return wrapper


def test_ad8_a_timed_out_systemd_run_is_reconciled_by_unit_name(gateway_factory, tmp_path):
    wrapper = _slow_systemd_run_wrapper(_wrapper_dir(tmp_path))
    gateway = gateway_factory(
        "--systemd-run-command",
        str(wrapper),
        "--systemd-run-timeout-s",
        "2",
    )
    invocation_id = accept_invocation(gateway.client, scenario="ok")
    # the wrapper's systemd-run really created the unit; the gateway timed out
    # waiting for the wrapper and must re-attach by deterministic unit name
    final = wait_for_state(gateway.client, invocation_id, ("RUNNING", "DONE"), timeout=30)
    final = wait_for_state(gateway.client, invocation_id, ("DONE",), timeout=60)
    assert final["state"] == "DONE"
    executions = (gateway.store / "invocations" / invocation_id / "executions.txt").read_text()
    assert len(executions.strip().splitlines()) == 1, "exactly one execution, never two"


def test_ad8_a_failed_systemctl_show_never_settles_completed_work(gateway_factory, tmp_path):
    wrapper_dir = _wrapper_dir(tmp_path)
    flag = wrapper_dir / "inspection-down"
    flag.write_text("down\n")
    wrapper = _flaky_systemctl_wrapper(wrapper_dir, flag)
    gateway = gateway_factory("--systemctl-command", str(wrapper))
    invocation_id = accept_invocation(gateway.client, scenario="ok")
    # wait until the shim provably wrote its result...
    result_path = gateway.store / "invocations" / invocation_id / "result-1.json"
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline and not result_path.exists():
        time.sleep(0.1)
    assert result_path.is_file(), "the shim must finish while inspection is down"
    # ...and give the supervisor several passes: an inspection failure is NOT
    # proof the unit is gone, so nothing may settle
    time.sleep(2.0)
    status, body = gateway.client.get(f"/v1/invocations/{invocation_id}")
    assert status == 200 and body["state"] in ("RUNNING", "LAUNCH_INTENT"), body
    # once systemd answers again, the result is adopted — exactly once
    flag.unlink()
    final = wait_for_state(gateway.client, invocation_id, ("DONE",), timeout=30)
    assert final["state"] == "DONE"
    executions = (gateway.store / "invocations" / invocation_id / "executions.txt").read_text()
    assert len(executions.strip().splitlines()) == 1


def test_ad8_a_failed_show_does_not_fake_a_cancelled_confirmation(gateway_factory, tmp_path):
    wrapper_dir = _wrapper_dir(tmp_path)
    flag = wrapper_dir / "inspection-down"
    flag.write_text("down\n")
    wrapper = _flaky_systemctl_wrapper(wrapper_dir, flag)
    gateway = gateway_factory("--systemctl-command", str(wrapper))
    invocation_id = accept_invocation(gateway.client, scenario="hang")
    wait_for_state(gateway.client, invocation_id, ("RUNNING",))
    status, body = gateway.client.post(f"/v1/invocations/{invocation_id}/cancel", {})
    assert status == 202
    # the unit cannot be proven not-active: the cancel stays requested, never
    # falsely confirmed
    assert body["state"] in ("CANCEL_REQUESTED", "RUNNING"), body
    time.sleep(1.0)
    status, still = gateway.client.get(f"/v1/invocations/{invocation_id}")
    assert still["state"] in ("CANCEL_REQUESTED", "RUNNING"), still
    flag.unlink()
    final = wait_for_state(gateway.client, invocation_id, ("CANCELLED",), timeout=60)
    assert final["state"] == "CANCELLED"


# --- AD-8: the pump settlement matrix (in-process; systemd queries stubbed) ---------------


def _load_gateway_module():
    sys.path.insert(0, str(REPO / "deployment" / "llm-gateway"))
    import gateway as gateway_module

    return gateway_module


def _process_gateway(gateway_module, tmp_path: Path):
    config = dict(
        gateway_module.build_config(
            gateway_module.parse_args(
                [
                    "--store-dir",
                    str(tmp_path / "store"),
                    "--socket-dir",
                    str(tmp_path / "run"),
                    "--unit-prefix",
                    TEST_UNIT_PREFIX,
                ]
            )
        )
    )
    return gateway_module.LlmGateway(config)


def _seed_invocation(gateway_module, gateway, *, scenario: str = "ok") -> str:
    invocation_id = str(uuid.uuid4())
    payload = {
        "model": "sonnet",
        "profile": "dramabox-llm",
        "prompt": "p",
        "schema": {"type": "object"},
        "max_budget_microusd": 1_000_000,
        "deadline_s": 60,
        "policy_identity": "test-identity",
        "scenario": scenario,
    }
    text = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    gateway.accept(invocation_id, text)
    return invocation_id


def test_ad8_a_refused_systemd_run_settles_only_when_the_unit_is_authoritatively_absent(
    tmp_path, monkeypatch
):
    module = _load_gateway_module()
    gateway = _process_gateway(module, tmp_path)
    invocation_id = _seed_invocation(module, gateway)

    class Refused:
        def __call__(self, argv, **kwargs):
            import types

            return types.SimpleNamespace(returncode=1, stdout="", stderr="could not start")

    monkeypatch.setattr(module, "_systemd_run_spawn", Refused())
    monkeypatch.setattr(
        module, "unit_active_state", lambda unit, systemctl_bin="/usr/bin/systemctl": None
    )
    assert gateway.pump() is True
    state = json.loads(
        (tmp_path / "store" / "invocations" / invocation_id / "state.json").read_bytes()
    )
    assert state["state"] == "DONE"
    assert state["final_outcome"] == "ISOLATION_UNAVAILABLE"
    assert state["attempts"][-1]["launched"] is False
    assert invocation_id in gateway.finished  # the queue slot was released


def test_ad8_a_timed_out_systemd_run_with_a_live_unit_reattaches(tmp_path, monkeypatch):
    module = _load_gateway_module()
    gateway = _process_gateway(module, tmp_path)
    invocation_id = _seed_invocation(module, gateway)

    def timeout(argv, **kwargs):
        raise subprocess.TimeoutExpired(cmd="systemd-run", timeout=2)

    monkeypatch.setattr(module, "_systemd_run_spawn", timeout)
    monkeypatch.setattr(
        module, "unit_active_state", lambda unit, systemctl_bin="/usr/bin/systemctl": "active"
    )
    assert gateway.pump() is True
    state = json.loads(
        (tmp_path / "store" / "invocations" / invocation_id / "state.json").read_bytes()
    )
    assert state["state"] == "RUNNING"  # re-attached by deterministic unit name


def test_ad8_an_uninspectable_ambiguous_launch_stays_blocking(tmp_path, monkeypatch):
    module = _load_gateway_module()
    gateway = _process_gateway(module, tmp_path)
    first = _seed_invocation(module, gateway)
    second = _seed_invocation(module, gateway)

    def timeout(argv, **kwargs):
        raise subprocess.TimeoutExpired(cmd="systemd-run", timeout=2)

    def uninspectable(unit, systemctl_bin="/usr/bin/systemctl"):
        raise module.SystemdInspectionError("systemd is not answering")

    monkeypatch.setattr(module, "_systemd_run_spawn", timeout)
    monkeypatch.setattr(module, "unit_active_state", uninspectable)
    assert gateway.pump() is True  # a pass ran, but nothing settled
    state = json.loads((tmp_path / "store" / "invocations" / first / "state.json").read_bytes())
    assert state["state"] == "LAUNCH_INTENT"  # unresolved work stays blocking
    assert first not in gateway.finished
    # and the queue slot is NOT released: the next queued invocation must not
    # launch while the ambiguous one blocks
    assert gateway.pump() is False
    second_state = tmp_path / "store" / "invocations" / second / "state.json"
    assert json.loads(second_state.read_bytes())["state"] == "ACCEPTED"


def test_ad8_recovery_marks_an_uninspectable_unit_unresolved(tmp_path, monkeypatch):
    module = _load_gateway_module()
    gateway = _process_gateway(module, tmp_path)
    invocation_id = _seed_invocation(module, gateway, scenario="slow_ok")
    ledger = gateway.ledger(invocation_id)
    ledger.update(state="RUNNING", unit=gateway.unit_name(invocation_id, 1))

    def uninspectable(unit, systemctl_bin="/usr/bin/systemctl"):
        raise module.SystemdInspectionError("systemd is not answering")

    monkeypatch.setattr(module, "unit_active_state", uninspectable)
    gateway.recover()
    assert invocation_id in gateway.recovery_unresolved
    health = gateway.health()
    assert health["ok"] is False
    assert invocation_id in health["recovery_unresolved"]

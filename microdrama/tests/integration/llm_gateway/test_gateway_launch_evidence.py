"""A0-D fix2 AD5-2/AD5-10: honest launch evidence and verified requalification.

AD5-2 — an exited transient unit is NOT proof the attempt never launched:
systemd GCs finished transient units back to ``inactive``/``not-found``, which
is byte-identical to a unit that was never created. A timed-out launcher may
have completed its execution already, so settlement must reconcile the durable
result first and retain UNKNOWN when non-execution cannot be established.

AD5-10 — clearing the isolation quarantine needs a VERIFIED, DURABLE
qualification: the requalify route runs a real probe invocation through the
production launch path and latches a receipt only on a validated,
identity-bound SUCCEEDED. A restart honors the receipt instead of relatching
the historical violation.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import time
import uuid
from pathlib import Path

from gw_helpers import (
    REPO,
    TEST_UNIT_PREFIX,
    accept_invocation,
    requires_systemd,
    wait_for_state,
)

pytestmark = requires_systemd

sys.path.insert(0, str(REPO / "deployment" / "llm-gateway"))

import gateway as gateway_module  # noqa: E402


def _process_gateway(tmp_path: Path) -> gateway_module.LlmGateway:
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


def _seed_invocation(gateway: gateway_module.LlmGateway, *, scenario: str = "ok") -> str:
    invocation_id = str(uuid.uuid4())
    payload = {
        "model": "sonnet",
        "profile": "dramabox-llm",
        "prompt": "p",
        "schema": {
            "type": "object",
            "required": ["line"],
            "properties": {"line": {"type": "string"}},
        },
        "max_budget_microusd": 1_000_000,
        "deadline_s": 60,
        "policy_identity": "test-identity",
        "scenario": scenario,
    }
    text = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    gateway.accept(invocation_id, text)
    return invocation_id


def _write_valid_result(
    gateway: gateway_module.LlmGateway, invocation_id: str, attempt: int = 1
) -> None:
    """A §3.5 result the settlement reader accepts (identity-bound)."""
    text = json.dumps({"line": f"ok-{invocation_id}-{attempt}"}, sort_keys=True)
    payload = {
        "schema": "ai-route.result/3",
        "invocation_id": invocation_id,
        "attempt": attempt,
        "launched": True,
        "outcome": "SUCCEEDED",
        "policy_identity": "test-identity",
        "structured_output_text": text,
        "structured_output_sha256": hashlib.sha256(text.encode()).hexdigest(),
    }
    path = gateway.store / "invocations" / invocation_id / f"result-{attempt}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    data = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_bytes(data)
    tmp.replace(path)


def _state(gateway: gateway_module.LlmGateway, invocation_id: str) -> dict:
    return json.loads((gateway.store / "invocations" / invocation_id / "state.json").read_bytes())


# --- AD5-2: the pump's ambiguous-launch settlement matrix ------------------------------------


def test_ad5_2_a_timed_out_launcher_whose_unit_exited_settles_from_the_result(
    tmp_path, monkeypatch
):
    """The launcher timed out, the unit already ran and exited (systemd shows
    it 'failed'), and its valid result file exists: settlement comes from the
    durable result — never a false ISOLATION_UNAVAILABLE launched=false."""
    gateway = _process_gateway(tmp_path)
    invocation_id = _seed_invocation(gateway)

    def timeout(argv, **kwargs):
        raise subprocess.TimeoutExpired(cmd="systemd-run", timeout=2)

    monkeypatch.setattr(gateway_module, "_systemd_run_spawn", timeout)
    monkeypatch.setattr(
        gateway_module,
        "unit_active_state",
        lambda unit, systemctl_bin="/usr/bin/systemctl": "failed",
    )
    _write_valid_result(gateway, invocation_id, attempt=1)
    assert gateway.pump() is True
    state = _state(gateway, invocation_id)
    assert state["state"] == "DONE" and state["final_outcome"] == "SUCCEEDED"
    assert state["attempts"][-1]["launched"] is True  # the execution happened
    assert invocation_id in gateway.finished


def test_ad5_2_an_exited_unit_without_a_valid_result_is_unknown(tmp_path, monkeypatch):
    """The launcher timed out, the unit is not live, and there is no valid
    durable result: non-execution cannot be established (an exited transient
    unit is indistinguishable from a never-created one) — UNKNOWN, never
    ISOLATION_UNAVAILABLE launched=false, and never relaunched."""
    gateway = _process_gateway(tmp_path)
    invocation_id = _seed_invocation(gateway)

    def timeout(argv, **kwargs):
        raise subprocess.TimeoutExpired(cmd="systemd-run", timeout=2)

    monkeypatch.setattr(gateway_module, "_systemd_run_spawn", timeout)
    monkeypatch.setattr(
        gateway_module,
        "unit_active_state",
        lambda unit, systemctl_bin="/usr/bin/systemctl": "inactive",
    )
    assert gateway.pump() is True
    state = _state(gateway, invocation_id)
    assert state["state"] == "UNKNOWN" and state["final_outcome"] == "UNKNOWN"
    assert state["attempts"][-1].get("launched") is not False
    assert invocation_id in gateway.finished
    # never relaunched: the next pump pass does nothing
    assert gateway.pump() is False


def test_ad5_2_a_completed_systemd_run_refusal_is_still_authoritative_absence(
    tmp_path, monkeypatch
):
    """A completed (non-zero) systemd-run is a synchronous refusal — the start
    request never created a unit, so ISOLATION_UNAVAILABLE launched=false
    remains the honest settlement (round-1 AD-8, unchanged)."""
    import types

    gateway = _process_gateway(tmp_path)
    invocation_id = _seed_invocation(gateway)

    class Refused:
        def __call__(self, argv, **kwargs):
            return types.SimpleNamespace(returncode=1, stdout="", stderr="could not start")

    monkeypatch.setattr(gateway_module, "_systemd_run_spawn", Refused())
    monkeypatch.setattr(
        gateway_module, "unit_active_state", lambda unit, systemctl_bin="/usr/bin/systemctl": None
    )
    assert gateway.pump() is True
    state = _state(gateway, invocation_id)
    assert state["state"] == "DONE" and state["final_outcome"] == "ISOLATION_UNAVAILABLE"
    assert state["attempts"][-1]["launched"] is False


def test_ad5_2_a_real_timed_out_launcher_that_ran_is_never_false_absence(gateway_factory, tmp_path):
    """End to end (real systemd): a wrapper starts the REAL unit, waits for it
    to finish writing its result, then outlives the gateway's systemd-run
    timeout — the launcher looks failed, the unit is already gone, but the
    durable result proves the execution. The gateway must settle DONE from the
    result file, not ISOLATION_UNAVAILABLE launched=false."""
    wrapper_dir = tmp_path / "wrappers"
    wrapper_dir.mkdir(exist_ok=True)
    wrapper = wrapper_dir / "systemd-run-run-then-timeout"
    wrapper.write_text(
        "#!/bin/sh\n"
        '/usr/bin/systemd-run "$@" &\n'
        'result=""; prev=""\n'
        'for arg in "$@"; do\n'
        '  case "$prev" in --result-json) result="$arg" ;; esac\n'
        '  prev="$arg"\n'
        "done\n"
        'i=0; while [ $i -lt 100 ] && [ ! -f "$result" ]; do sleep 0.1; i=$((i+1)); done\n'
        "sleep 60\n"
    )
    wrapper.chmod(0o755)
    gateway = gateway_factory(
        "--systemd-run-command",
        str(wrapper),
        "--systemd-run-timeout-s",
        "2",
        "--poll-interval-ms",
        "2000",
    )
    invocation_id = accept_invocation(gateway.client, scenario="ok")
    final = wait_for_state(
        gateway.client, invocation_id, ("DONE", "UNKNOWN", "REFUSED"), timeout=60
    )
    assert final["state"] == "DONE", final
    assert final["attempts"][-1].get("launched") is not False
    if final.get("result"):
        assert final["result"]["outcome"] == "SUCCEEDED"
    executions = (gateway.store / "invocations" / invocation_id / "executions.txt").read_text()
    assert len(executions.strip().splitlines()) == 1  # exactly one execution


# --- AD5-10: verified, durable requalification ------------------------------------------------


def _latch_a_violation(gateway) -> str:
    invocation_id = accept_invocation(gateway.client, scenario="isolation_violation")
    final = wait_for_state(gateway.client, invocation_id, ("DONE",), timeout=60)
    assert final["state"] == "DONE"
    status, health = gateway.client.get("/v1/health")
    assert status == 200 and not health["ok"], health
    assert health["last_isolation_violation"] is not None
    return invocation_id


def test_ad5_10_requalification_requires_a_passing_probe_and_survives_restart(gateway_factory):
    gateway = gateway_factory("--expected-policy-identity", "test-identity")
    _latch_a_violation(gateway)

    # a restart rediscovers the violation and relatches (AD-7, unchanged)...
    gateway.kill()
    restarted = gateway_factory("--expected-policy-identity", "test-identity")
    status, health = restarted.client.get("/v1/health")
    assert not health["ok"] and health["last_isolation_violation"] is not None

    # ...and the wrong identity is still refused
    status, body = restarted.client.post("/v1/requalify", {"policy_identity": "sha256:other"})
    assert status == 409, body

    # the configured identity now runs a REAL probe through the launch path
    status, body = restarted.client.post("/v1/requalify", {"policy_identity": "test-identity"})
    assert status == 202, body
    assert body["requalified"] is False, "the probe must run before clearance"
    probe_id = body["probe"]["invocation_id"]
    final = wait_for_state(restarted.client, probe_id, ("DONE", "REFUSED", "UNKNOWN"), timeout=60)
    assert final["state"] == "DONE", final
    assert final["result"]["outcome"] == "SUCCEEDED"

    # the validated, identity-bound pass cleared the latch durably
    receipt = json.loads((restarted.store / "qualification_receipt.json").read_bytes())
    assert receipt["policy_identity"] == "test-identity"
    assert receipt["outcome"] == "SUCCEEDED"
    status, health = restarted.client.get("/v1/health")
    assert health["ok"] and health["last_isolation_violation"] is None

    # normal work flows again
    invocation_id = accept_invocation(restarted.client, scenario="ok")
    final = wait_for_state(restarted.client, invocation_id, ("DONE",), timeout=60)
    assert final["state"] == "DONE"

    # the restart AFTER requalification honors the receipt: no relatch (AD5-10)
    restarted.stop()
    third = gateway_factory("--expected-policy-identity", "test-identity")
    status, health = third.client.get("/v1/health")
    assert health["ok"], health
    assert health["last_isolation_violation"] is None


def test_ad5_10_a_failing_probe_keeps_the_quarantine(gateway_factory):
    gateway = gateway_factory(
        "--expected-policy-identity",
        "test-identity",
        "--requalify-scenario",
        "isolation_violation",
    )
    _latch_a_violation(gateway)
    status, body = gateway.client.post("/v1/requalify", {"policy_identity": "test-identity"})
    assert status == 202 and body["requalified"] is False
    probe_id = body["probe"]["invocation_id"]
    final = wait_for_state(gateway.client, probe_id, ("DONE",), timeout=60)
    assert final["state"] == "DONE"  # the probe itself violated isolation
    status, health = gateway.client.get("/v1/health")
    assert not health["ok"], "a failing probe must not clear the quarantine"
    assert not (gateway.store / "qualification_receipt.json").exists()
    # and queued work stays quarantined while the latch holds
    invocation_id = accept_invocation(gateway.client, scenario="ok")
    time.sleep(2.0)
    state = json.loads((gateway.store / "invocations" / invocation_id / "state.json").read_bytes())
    assert state["state"] == "ACCEPTED"  # never launched


# --- A0-D fix3 AD6-2: absence alone never establishes non-execution --------------------------


def test_ad6_2_a_timed_out_launcher_whose_unit_was_never_loaded_settles_from_the_result(
    tmp_path, monkeypatch
):
    """AD6-2: the absent-unit (never_created) branch recorded
    ISOLATION_UNAVAILABLE launched=false WITHOUT consulting the durable
    result — a timed-out launch whose unit already ran and GC'd to not-loaded
    with a valid result produced false non-execution evidence (round 2 never
    called the result reader on this branch). The result decides here too."""
    gateway = _process_gateway(tmp_path)
    invocation_id = _seed_invocation(gateway)

    def timeout(argv, **kwargs):
        raise subprocess.TimeoutExpired(cmd="systemd-run", timeout=2)

    monkeypatch.setattr(gateway_module, "_systemd_run_spawn", timeout)
    monkeypatch.setattr(
        gateway_module,
        "unit_active_state",
        lambda unit, systemctl_bin="/usr/bin/systemctl": None,  # never_loaded
    )
    _write_valid_result(gateway, invocation_id, attempt=1)
    assert gateway.pump() is True
    state = _state(gateway, invocation_id)
    assert state["state"] == "DONE" and state["final_outcome"] == "SUCCEEDED"
    assert state["attempts"][-1]["launched"] is True  # the execution happened
    assert invocation_id in gateway.finished


def test_ad6_2_a_timed_out_launcher_with_no_unit_and_no_result_is_unknown(tmp_path, monkeypatch):
    """AD6-2: without a result, a timed-out launcher whose unit name is not
    loaded still cannot PROVE non-execution (LoadState is not durable on this
    systemd) — UNKNOWN, exactly like the exited classification."""
    gateway = _process_gateway(tmp_path)
    invocation_id = _seed_invocation(gateway)

    def timeout(argv, **kwargs):
        raise subprocess.TimeoutExpired(cmd="systemd-run", timeout=2)

    monkeypatch.setattr(gateway_module, "_systemd_run_spawn", timeout)
    monkeypatch.setattr(
        gateway_module, "unit_active_state", lambda unit, systemctl_bin="/usr/bin/systemctl": None
    )
    assert gateway.pump() is True
    state = _state(gateway, invocation_id)
    assert state["state"] == "UNKNOWN" and state["final_outcome"] == "UNKNOWN"
    assert state["attempts"][-1].get("launched") is not False

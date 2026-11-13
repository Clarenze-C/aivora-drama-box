"""Gateway API behaviour: acceptance idempotency, readmit, cancel, health (§4.2; A0-7)."""

from __future__ import annotations

import hashlib
import json
import subprocess
import threading
import uuid

from gw_helpers import (
    GATEWAY_PY,
    SYSTEM_PYTHON,
    TEST_UNIT_PREFIX,
    accept_invocation,
    canonical_request,
    requires_systemd,
    wait_for_state,
)

pytestmark = requires_systemd


def _post(client, invocation_id: str, payload: dict, path: str = "/v1/invocations"):
    return client.post(
        path, {"invocation_id": invocation_id, "request_text": canonical_request(payload)}
    )


def complete_request(**extra: object) -> dict:
    """The complete frozen request (AD-1): model, profile, prompt, budget,
    deadline and the expected policy identity — the gateway refuses anything
    less because every field rides the A0-R1 interface at launch."""
    base = {
        "model": "sonnet",
        "profile": "dramabox-llm",
        "prompt": "p",
        "schema": {"type": "object"},
        "max_budget_microusd": 1_000_000,
        "deadline_s": 60,
        "policy_identity": "test-identity",
    }
    return {**base, **extra}


def test_same_id_same_hash_returns_the_current_record_and_one_attempt(gateway_factory):
    gateway = gateway_factory()
    invocation_id = str(uuid.uuid4())
    payload = complete_request(scenario="slow_ok")
    status, body = _post(gateway.client, invocation_id, payload)
    assert status == 202 and body["state"] == "ACCEPTED"
    status, replay = _post(gateway.client, invocation_id, payload)
    assert status == 202 and replay["replayed"] is True
    assert [a["attempt"] for a in replay["attempts"]] == [1]
    final = wait_for_state(gateway.client, invocation_id, ("DONE", "REFUSED"))
    assert final["state"] == "DONE"


def test_concurrent_duplicate_posts_create_exactly_one_attempt(gateway_factory):
    gateway = gateway_factory()
    invocation_id = str(uuid.uuid4())
    payload = complete_request(scenario="slow_ok")
    results: list[tuple[int, dict]] = []
    lock = threading.Lock()

    def fire() -> None:
        outcome = _post(gateway.client, invocation_id, payload)
        with lock:
            results.append(outcome)

    threads = [threading.Thread(target=fire) for _ in range(6)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert all(status == 202 for status, _ in results)
    wait_for_state(gateway.client, invocation_id, ("DONE",))
    executions = (gateway.store / "invocations" / invocation_id / "executions.txt").read_text()
    assert len(executions.strip().splitlines()) == 1, executions


def test_a_different_hash_for_the_same_id_is_a_409(gateway_factory):
    gateway = gateway_factory()
    invocation_id = str(uuid.uuid4())
    first = complete_request(prompt="p1", scenario="slow_ok")
    status, _ = _post(gateway.client, invocation_id, first)
    assert status == 202
    status, body = _post(gateway.client, invocation_id, {**first, "prompt": "different"})
    assert status == 409 and body["error"] == "REQUEST_HASH_CONFLICT"


def test_the_request_hash_is_sha256_of_the_exact_request_text(gateway_factory):
    gateway = gateway_factory()
    invocation_id = str(uuid.uuid4())
    text = canonical_request(complete_request(prompt="hash proof", scenario="ok"))
    status, _ = gateway.client.post(
        "/v1/invocations", {"invocation_id": invocation_id, "request_text": text}
    )
    assert status == 202
    stored = json.loads(
        (gateway.store / "invocations" / invocation_id / "request.json").read_bytes()
    )
    assert stored["request_hash"] == hashlib.sha256(text.encode("utf-8")).hexdigest()
    assert stored["request"] == json.loads(text)


def test_readmit_after_refusal_creates_exactly_one_new_attempt(gateway_factory):
    gateway = gateway_factory()
    invocation_id = accept_invocation(gateway.client, scenario="refused_QUOTA_5H")
    refused = wait_for_state(gateway.client, invocation_id, ("REFUSED",))
    assert refused["attempts"][-1]["launched"] is False
    assert refused["attempts"][-1]["refusal_reason"] == "QUOTA_5H"
    # readmit with the wrong prior attempt is a 409
    status, body = gateway.client.post(
        f"/v1/invocations/{invocation_id}/readmit", {"expected_prior_attempt": 7}
    )
    assert status == 409 and body["error"] == "READMIT_MISMATCH"
    # the right one creates attempt 2, which runs and succeeds (the quota reset)
    status, body = gateway.client.post(
        f"/v1/invocations/{invocation_id}/readmit", {"expected_prior_attempt": 1}
    )
    assert status == 202 and body["attempt"] == 2
    final = wait_for_state(gateway.client, invocation_id, ("DONE",))
    assert final["attempts"][-1]["outcome"] == "SUCCEEDED"
    # a lost acknowledgement replays the attempt it created instead of creating another
    status, replay = gateway.client.post(
        f"/v1/invocations/{invocation_id}/readmit", {"expected_prior_attempt": 1}
    )
    assert status == 202 and replay["replay"] is True and replay["attempt"] == 2
    executions = (gateway.store / "invocations" / invocation_id / "executions.txt").read_text()
    assert len(executions.strip().splitlines()) == 2, executions


def test_readmit_of_a_launched_attempt_is_refused(gateway_factory):
    gateway = gateway_factory()
    invocation_id = accept_invocation(gateway.client, scenario="ok")
    wait_for_state(gateway.client, invocation_id, ("DONE",))
    status, body = gateway.client.post(
        f"/v1/invocations/{invocation_id}/readmit", {"expected_prior_attempt": 1}
    )
    assert status == 409 and body["error"] == "READMIT_MISMATCH"


def test_cancelling_a_queued_invocation_never_launches_it(gateway_factory):
    gateway = gateway_factory()
    # two invocations: the first runs (max 1, ~2 s), the second waits queued
    first = accept_invocation(gateway.client, scenario="slow_ok")
    second = accept_invocation(gateway.client, scenario="ok")
    wait_for_state(gateway.client, first, ("RUNNING",))
    status, body = gateway.client.post(f"/v1/invocations/{second}/cancel", {})
    assert status == 202 and body["state"] == "CANCELLED"
    final = wait_for_state(gateway.client, second, ("CANCELLED",))
    assert final["attempts"][-1]["launched"] is False
    # the queued invocation was never executed: no shim run at all
    assert not (gateway.store / "invocations" / second / "executions.txt").exists()
    # idempotent: cancelling again returns the same terminal state
    status, again = gateway.client.post(f"/v1/invocations/{second}/cancel", {})
    assert status == 202 and again["state"] == "CANCELLED" and again["already"] is True


def test_the_queue_is_fifo_with_at_most_one_running_attempt(gateway_factory):
    gateway = gateway_factory()
    ids = [accept_invocation(gateway.client, scenario="ok") for _ in range(3)]
    stamps: list[tuple[float, str]] = []
    for invocation_id in ids:
        wait_for_state(gateway.client, invocation_id, ("DONE",))
        line = (gateway.store / "invocations" / invocation_id / "executions.txt").read_text()
        stamps.append((float(line.strip().split(" ")[2]), invocation_id))
    executed_order = [invocation_id for _, invocation_id in sorted(stamps)]
    assert executed_order == ids, "attempts must run in FIFO accept order"
    # at most one at a time: the execution windows never overlap
    windows = []
    for _, invocation_id in sorted(stamps):
        result = json.loads(
            next(
                p.read_bytes()
                for p in (gateway.store / "invocations" / invocation_id).glob("result-*.json")
            )
        )
        windows.append((result["started_at_ms"], result["ended_at_ms"]))
    windows.sort()
    for (_, end), (start, _) in zip(windows, windows[1:], strict=False):
        assert start >= end, "two attempts ran concurrently"
    health = gateway.client.get("/v1/health")[1]
    assert health["queue_depth"] == 0 and health["running"] is None


def test_unknown_invocation_is_a_404(gateway_factory):
    gateway = gateway_factory()
    status, body = gateway.client.get(f"/v1/invocations/{uuid.uuid4()}")
    assert status == 404 and body["error"] == "NOT_FOUND"
    status, body = gateway.client.post(
        f"/v1/invocations/{uuid.uuid4()}/readmit", {"expected_prior_attempt": 1}
    )
    assert status == 404


def test_an_isolation_violation_turns_health_red(gateway_factory):
    gateway = gateway_factory()
    invocation_id = accept_invocation(gateway.client, scenario="isolation_violation")
    wait_for_state(gateway.client, invocation_id, ("DONE",))
    health = gateway.client.get("/v1/health")[1]
    assert health["ok"] is False
    assert health["last_isolation_violation"]["invocation_id"] == invocation_id


def test_tombstones_block_a_rerun_after_pruning(gateway_factory):
    gateway = gateway_factory()
    invocation_id = accept_invocation(gateway.client, scenario="ok")
    wait_for_state(gateway.client, invocation_id, ("DONE",))
    # one --once pass with zero retention prunes the terminal payload into a tombstone
    subprocess.run(
        [
            SYSTEM_PYTHON,
            str(GATEWAY_PY),
            "--store-dir",
            str(gateway.store),
            "--socket-dir",
            str(gateway.store / "unused-socket-dir"),
            "--unit-prefix",
            TEST_UNIT_PREFIX,
            "--retention-days",
            "0",
            "--tombstone-days",
            "400",
            "--once",
        ],
        capture_output=True,
        timeout=60,
        check=False,
    )
    tomb = gateway.store / "tombstones" / f"{invocation_id}.json"
    assert tomb.is_file(), "the payload must be pruned into a tombstone"
    assert not (gateway.store / "invocations" / invocation_id).exists()
    # GET after pruning answers from the tombstone
    status, body = gateway.client.get(f"/v1/invocations/{invocation_id}")
    assert status == 200 and body["pruned"] is True and body["state"] == "DONE"
    # the same invocation id can never be accepted again
    status, body = _post(
        gateway.client,
        invocation_id,
        complete_request(scenario="ok"),
    )
    assert status == 409 and body["error"] == "PRUNED_TOMBSTONE"

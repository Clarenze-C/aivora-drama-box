"""Shared fixtures for the dramabox-llm-gateway integration tests (A0 §4).

These tests need root and a real systemd: they launch real transient units named
``dramabox-llm-test-*`` (never the production prefix), run the fake ai-route shim
(never the real ai-route or claude), and use a temporary socket directory, store
and group created only for the test run. They never touch ``/run/dramabox-llm``
or ``/var/lib/dramabox-llm``.
"""

from __future__ import annotations

import http.client
import json
import os
import shutil
import signal
import socket
import subprocess
import time
import uuid
from pathlib import Path
from typing import Any

import pytest

REPO = Path(__file__).resolve().parents[3]
GATEWAY_PY = REPO / "deployment" / "llm-gateway" / "gateway.py"
SHIM_SRC = Path(__file__).resolve().parents[2] / "fixtures" / "llm_gateway" / "ai_route_shim.py"
SYSTEM_PYTHON = "/usr/bin/python3"
TEST_UNIT_PREFIX = "dramabox-llm-test"

requires_systemd = pytest.mark.skipif(
    os.geteuid() != 0 or not Path("/run/systemd/system").is_dir(),
    reason="the gateway tests need root and a real systemd (A0-4/A0-8/A0-11)",
)


def canonical_request(payload: dict[str, Any]) -> str:
    return json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


class UnixClient:
    """A minimal HTTP client over the gateway's Unix socket (stdlib only)."""

    def __init__(self, socket_path: str, timeout: float = 10.0) -> None:
        self.socket_path = socket_path
        self.timeout = timeout

    def _connect(self) -> http.client.HTTPConnection:
        conn = http.client.HTTPConnection("localhost", timeout=self.timeout)
        sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        sock.settimeout(self.timeout)
        sock.connect(self.socket_path)
        conn.sock = sock
        return conn

    def request(
        self, method: str, path: str, body: dict[str, Any] | None = None
    ) -> tuple[int, dict]:
        conn = self._connect()
        try:
            payload = canonical_request(body).encode() if body is not None else None
            headers = {"Content-Type": "application/json"} if payload else {}
            conn.request(method, path, body=payload, headers=headers)
            response = conn.getresponse()
            raw = response.read()
            parsed = json.loads(raw) if raw else {}
            return response.status, parsed
        finally:
            conn.close()

    def get(self, path: str) -> tuple[int, dict]:
        return self.request("GET", path)

    def post(self, path: str, body: dict[str, Any] | None = None) -> tuple[int, dict]:
        return self.request("POST", path, body or {})


class GatewayProcess:
    def __init__(self, proc: subprocess.Popen, socket_path: str, store: Path) -> None:
        self.proc = proc
        self.socket_path = str(socket_path)
        self.store = store
        self.client = UnixClient(self.socket_path)

    def stop(self, sig: int = signal.SIGTERM, timeout: float = 15.0) -> None:
        if self.proc.poll() is None:
            self.proc.send_signal(sig)
            try:
                self.proc.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.wait(timeout=10)

    def kill(self) -> None:
        self.stop(sig=signal.SIGKILL)


def wait_for_state(
    client: UnixClient, invocation_id: str, states: tuple[str, ...], timeout: float = 30.0
) -> dict[str, Any]:
    deadline = time.monotonic() + timeout
    last: dict[str, Any] = {}
    while time.monotonic() < deadline:
        status, body = client.get(f"/v1/invocations/{invocation_id}")
        assert status == 200, f"GET status failed: {status} {body}"
        last = body
        if body.get("state") in states:
            return body
        time.sleep(0.2)
    raise AssertionError(f"invocation {invocation_id} never reached {states}; last: {last}")


def wait_for_file(path: Path, timeout: float = 15.0) -> None:
    """Wait for a file the unit's process writes asynchronously (unit start is async:
    the gateway's RUNNING ledger write precedes the shim's first write)."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if Path(path).exists():
            return
        time.sleep(0.1)
    raise AssertionError(f"{path} never appeared within {timeout}s")


def read_grandchild_pid(store: Path, invocation_id: str) -> int:
    wait_for_file(store / "invocations" / invocation_id / "grandchild.pid")
    return int((store / "invocations" / invocation_id / "grandchild.pid").read_text())


def stop_test_units() -> None:
    """Leave no test unit loaded afterwards (our own prefix only)."""
    for action in ("stop", "reset-failed"):
        subprocess.run(
            ["/usr/bin/systemctl", action, f"{TEST_UNIT_PREFIX}-*.service"],
            capture_output=True,
            timeout=30,
            check=False,
        )


@pytest.fixture()
def gateway_factory(tmp_path: Path):
    """Start gateway instances against a temporary socket dir + store (A0 seams)."""
    started: list[GatewayProcess] = []
    socket_dir = tmp_path / "run"
    store = tmp_path / "store"
    shim_dir = store / "shim"
    shim_dir.mkdir(parents=True, exist_ok=True)
    shim = shim_dir / "ai_route_shim.py"
    shutil.copyfile(SHIM_SRC, shim)

    def start(*extra: str) -> GatewayProcess:
        argv = [
            SYSTEM_PYTHON,
            str(GATEWAY_PY),
            "--socket-dir",
            str(socket_dir),
            "--store-dir",
            str(store),
            "--unit-prefix",
            TEST_UNIT_PREFIX,
            "--ai-route-command",
            f"{SYSTEM_PYTHON} {shim}",
            "--poll-interval-ms",
            "150",
            "--timeout-stop-sec",
            "2",
            "--socket-dir-gid",
            "0",
            *extra,
        ]
        proc = subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        gateway = GatewayProcess(proc, socket_dir / "gw.sock", store)
        started.append(gateway)
        deadline = time.monotonic() + 15
        while time.monotonic() < deadline:
            if proc.poll() is not None:
                out, err = proc.communicate(timeout=5)
                raise AssertionError(
                    f"gateway died at startup: {err.decode()[-500:]} {out.decode()[-200:]}"
                )
            if Path(gateway.socket_path).exists():
                try:
                    status, _ = gateway.client.get("/v1/health")
                    if status == 200:
                        return gateway
                except (OSError, http.client.HTTPException):
                    pass
            time.sleep(0.1)
        gateway.kill()
        raise AssertionError("gateway never became healthy")

    try:
        yield start
    finally:
        for gateway in started:
            gateway.stop()
        stop_test_units()


def accept_invocation(client: UnixClient, scenario: str = "ok", **request_extra: Any) -> str:
    invocation_id = str(uuid.uuid4())
    payload = {
        "model": "sonnet",
        "profile": "dramabox-llm",
        "prompt": "test prompt",
        "schema": {"type": "object"},
        "max_budget_microusd": 1_000_000,
        "deadline_s": 60,
        "policy_identity": "test-identity",
        "scenario": scenario,
        **request_extra,
    }
    status, body = client.post(
        "/v1/invocations",
        {"invocation_id": invocation_id, "request_text": canonical_request(payload)},
    )
    assert status == 202, f"accept failed: {status} {body}"
    return invocation_id

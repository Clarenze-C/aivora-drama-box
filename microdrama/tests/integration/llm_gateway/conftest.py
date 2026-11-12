"""Shared fixtures for the dramabox-llm-gateway integration tests (A0 §4).

These tests need root and a real systemd: they launch real transient units named
``dramabox-llm-test-*`` (never the production prefix), run the fake ai-route shim
(never the real ai-route or claude), and use a temporary socket directory, store
and group created only for the test run. They never touch ``/run/dramabox-llm``
or ``/var/lib/dramabox-llm``.

The store lives under ``/run/a0d-llm-gwtest-<pid>/`` — never under /tmp: the
units run with ``PrivateTmp=yes`` (§4.3), which hides /tmp from them, so a /tmp
store can neither be a ReadWritePath nor hold the shim the unit executes.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import time
from pathlib import Path

import pytest
from gw_helpers import (  # noqa: F401 - re-exported for the test modules
    GATEWAY_PY,
    SHIM_SRC,
    SYSTEM_PYTHON,
    TEST_UNIT_PREFIX,
    GatewayProcess,
    UnixClient,
    accept_invocation,
    canonical_request,
    requires_systemd,
    stop_test_units,
    wait_for_state,
)


@pytest.fixture()
def gateway_factory(tmp_path: Path):
    """Start gateway instances against a temporary socket dir + store (A0 seams)."""
    started: list[GatewayProcess] = []
    run_root = Path("/run") / f"a0d-llm-gwtest-{os.getpid()}"
    default_socket_dir = run_root / "run"
    store = run_root / "store"
    shim_dir = store / "shim"
    shim_dir.mkdir(parents=True, exist_ok=True)
    shim = shim_dir / "ai_route_shim.py"
    shutil.copyfile(SHIM_SRC, shim)

    def start(*extra: str, socket_dir: Path | None = None) -> GatewayProcess:
        effective_socket_dir = socket_dir or default_socket_dir
        argv = [
            SYSTEM_PYTHON,
            str(GATEWAY_PY),
            "--socket-dir",
            str(effective_socket_dir),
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
        gateway = GatewayProcess(proc, effective_socket_dir / "gw.sock", store)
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
                except (OSError, Exception):  # noqa: BLE001 - probe until healthy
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
        shutil.rmtree(run_root, ignore_errors=True)

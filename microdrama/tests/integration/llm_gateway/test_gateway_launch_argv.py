"""The exact §4.3 systemd-run argv: every property one argv element (A0R-6).

Pure construction test — no systemd needed. The isolation properties are the
production defaults; the containment/recovery tests exercise them for real.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "deployment" / "llm-gateway"))

from gateway import DEFAULT_INACCESSIBLE_PATHS, DEFAULT_READWRITE_PATHS, DEFAULT_SETENV, LlmGateway  # noqa: E402


def _gateway(tmp_path: Path) -> LlmGateway:
    config = {
        "socket_dir": str(tmp_path / "run"),
        "socket_name": "gw.sock",
        "store_dir": str(tmp_path / "store"),
        "unit_prefix": "dramabox-llm",
        "ai_route_command": [
            "/usr/bin/python3.12",
            "/root/.claude/scripts/ai_route.py",
            "dramabox-llm",
        ],
        "readwrite_paths": list(DEFAULT_READWRITE_PATHS),
        "inaccessible_paths": list(DEFAULT_INACCESSIBLE_PATHS),
        "setenv": list(DEFAULT_SETENV),
        "expected_policy_identity": None,
        "poll_interval_ms": 500,
        "retention_days": 30,
        "tombstone_days": 400,
        "verbose": False,
        "timeout_stop_sec": 10,
        "runtime_max_sec": None,
        "socket_dir_mode": "0750",
        "socket_dir_gid": 64010,
        "socket_mode": "0660",
        "crash_after": None,
    }
    return LlmGateway(config)


def _frozen_request(tmp_path: Path, gateway: LlmGateway, *, deadline_s: int = 600) -> str:
    invocation_id = "3f2a8f6e-1111-4000-8000-000000000001"
    ledger = gateway.ledger(invocation_id)
    record = {
        "invocation_id": invocation_id,
        "request_hash": "0" * 64,
        "request": {"model": "sonnet", "deadline_s": deadline_s},
    }
    ledger.write_request("{}", "0" * 64, record)
    return invocation_id


def test_every_property_is_one_argv_element_in_the_documented_order(tmp_path: Path) -> None:
    gateway = _gateway(tmp_path)
    invocation_id = _frozen_request(tmp_path, gateway, deadline_s=600)
    argv = gateway._launch_argv(invocation_id, 2)
    store = str((tmp_path / "store").resolve())
    expected = [
        "/usr/bin/systemd-run",
        "--unit=dramabox-llm-3f2a8f6e-1111-4000-8000-000000000001-2.service",
        "--quiet",
        "--property=KillMode=control-group",
        "--property=RuntimeMaxSec=660",  # deadline_s + 60
        "--property=TimeoutStopSec=10",
        "--property=ProtectSystem=strict",
        "--property=ReadWritePaths=/root/.claude /root/.claude.json /root/.cache/ai-route " + store,
        "--property=InaccessiblePaths=" + " ".join(DEFAULT_INACCESSIBLE_PATHS),
        "--property=PrivateTmp=yes",
        "--property=NoNewPrivileges=yes",
    ]
    expected += [f"--setenv={entry}" for entry in DEFAULT_SETENV]
    expected += [
        "/usr/bin/python3.12",
        "/root/.claude/scripts/ai_route.py",
        "dramabox-llm",
        "--invocation-id",
        invocation_id,
        "--attempt",
        "2",
        "--result-json",
        str((tmp_path / "store" / "invocations" / invocation_id / "result-2.json").resolve()),
    ]
    assert argv == expected
    # no argv element carries a shell quote or a space inside a property *name*
    for element in argv:
        assert "\n" not in element and "\t" not in element
        if element.startswith("--property="):
            assert "=" in element and len(element.split("=", 1)) == 2


def test_the_fixed_environment_is_exactly_the_documented_set() -> None:
    assert DEFAULT_SETENV == (
        "PATH=/usr/bin:/bin",
        "HOME=/root",
        "LANG=C.UTF-8",
        "TZ=UTC",
        "TERM=dumb",
    )
    # the credential directory is readable but never on PATH
    assert "OTEL_RESOURCE_ATTRIBUTES" not in DEFAULT_SETENV


def test_the_sandbox_mask_covers_the_host_tree_but_not_the_store(tmp_path: Path) -> None:
    gateway = _gateway(tmp_path)
    invocation_id = _frozen_request(tmp_path, gateway)
    argv = gateway._launch_argv(invocation_id, 1)
    inaccessible = next(e for e in argv if e.startswith("--property=InaccessiblePaths="))
    assert (
        "-/root/AIVORA" in inaccessible
        and "-/root/.secrets" in inaccessible
        and "-/data" in inaccessible
    )
    readwrite = next(e for e in argv if e.startswith("--property=ReadWritePaths="))
    assert str((tmp_path / "store").resolve()) in readwrite
    assert "/root" != readwrite.split("=", 1)[1].strip(), "/root must never be writable wholesale"

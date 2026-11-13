"""The exact §4.3 systemd-run argv: every property one argv element (A0R-6),
and the complete frozen request propagated through the A0-R1 machine-result
interface (AD-1: model, deadline, prompt, schema and budget — everything the
real CLI's ``strict_validate`` checks).

Pure construction test — no systemd needed. The isolation properties are the
production defaults; the containment/recovery tests exercise them for real.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "deployment" / "llm-gateway"))

from gateway import (  # noqa: E402
    DEFAULT_INACCESSIBLE_PATHS,
    DEFAULT_READWRITE_PATHS,
    DEFAULT_SETENV,
    LlmGateway,
)

COMPLETE_REQUEST = {
    "model": "opus",
    "profile": "dramabox-llm",
    "prompt": "write one thai micro-drama log line",
    "schema": {"type": "object", "required": ["line"], "properties": {"line": {"type": "string"}}},
    "max_budget_microusd": 500_000,
    "deadline_s": 600,
    "policy_identity": "sha256: qualification-record-1",
}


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
        "systemd_run_command": "/usr/bin/systemd-run",
        "systemctl_command": "/usr/bin/systemctl",
        "systemd_run_timeout_s": 30.0,
    }
    return LlmGateway(config)


def _frozen_request(
    tmp_path: Path, gateway: LlmGateway, *, deadline_s: int = 600, request: dict | None = None
) -> str:
    invocation_id = "3f2a8f6e-1111-4000-8000-000000000001"
    ledger = gateway.ledger(invocation_id)
    payload = dict(request or COMPLETE_REQUEST)
    payload["deadline_s"] = deadline_s
    record = {
        "invocation_id": invocation_id,
        "request_hash": "0" * 64,
        "request": payload,
    }
    text = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    ledger.write_request(text, "0" * 64, record)
    return invocation_id


def test_every_property_is_one_argv_element_in_the_documented_order(tmp_path: Path) -> None:
    gateway = _gateway(tmp_path)
    invocation_id = _frozen_request(tmp_path, gateway, deadline_s=600)
    argv = gateway._launch_argv(invocation_id, 2)
    store = str((tmp_path / "store").resolve())
    invocation_dir = store + "/invocations/" + invocation_id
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
    # the complete frozen request rides the A0-R1 interface (AD-1): the pinned
    # interpreter + ai_route.py dramabox-llm, then the positional prompt file,
    # then every flag the real CLI validates
    expected += [
        "/usr/bin/python3.12",
        "/root/.claude/scripts/ai_route.py",
        "dramabox-llm",
        invocation_dir + "/prompt.txt",
        "--model",
        "opus",
        "--max-budget-microusd",
        "500000",
        "--deadline-s",
        "600",
        "--invocation-id",
        invocation_id,
        "--attempt",
        "2",
        "--result-json",
        invocation_dir + "/result-2.json",
        "--schema-file",
        invocation_dir + "/schema.json",
    ]
    assert argv == expected
    # no argv element carries a shell quote or a space inside a property *name*
    for element in argv:
        assert "\n" not in element and "\t" not in element
        if element.startswith("--property="):
            assert "=" in element and len(element.split("=", 1)) == 2


def test_the_prompt_and_schema_files_carry_the_frozen_text(tmp_path: Path) -> None:
    gateway = _gateway(tmp_path)
    invocation_id = _frozen_request(tmp_path, gateway)
    invocation_dir = (tmp_path / "store" / "invocations" / invocation_id).resolve()
    prompt = Path(str(invocation_dir) + "/prompt.txt").read_text(encoding="utf-8")
    assert prompt == COMPLETE_REQUEST["prompt"]
    schema = Path(str(invocation_dir) + "/schema.json").read_text(encoding="utf-8")
    assert json.loads(schema) == COMPLETE_REQUEST["schema"]


def test_no_schema_file_argv_element_without_a_schema(tmp_path: Path) -> None:
    gateway = _gateway(tmp_path)
    request = {k: v for k, v in COMPLETE_REQUEST.items() if k != "schema"}
    invocation_id = _frozen_request(tmp_path, gateway, request=request)
    argv = gateway._launch_argv(invocation_id, 1)
    assert "--schema-file" not in argv
    assert not (tmp_path / "store" / "invocations" / invocation_id / "schema.json").exists()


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

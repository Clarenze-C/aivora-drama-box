#!/usr/bin/env python3
"""The fake ai-route shim for the LLM gateway tests (A0-4/A0-7/A0-8).

NEVER the real ``ai_route.py`` or ``claude``: this shim stands in for the
``dramabox-llm`` role inside the transient test units. It receives the
machine-result flags (``--invocation-id``, ``--attempt``, ``--result-json``),
reads its scenario from the frozen gateway request (``request.json`` beside the
result file's parent directory) and plays it:

- ``ok`` (default): write a SUCCEEDED result and exit.
- ``refused_<reason>``: write a REFUSED admission refusal (``launched=false``)
  with ``retry_at_ms`` on attempt 1 only — later attempts model the quota reset
  and succeed, so a readmission test can run to completion.
- ``isolation_unavailable`` / ``isolation_violation``: the matching outcome.
- ``deadline``: write a DEADLINE result (the well-behaved internal deadline).
- ``slow_ok``: sleep two seconds, then ``ok``.
- ``hang``: spawn a ``setsid`` grandchild that ignores TERM, then sleep an hour
  (containment proofs kill the whole cgroup; RuntimeMaxSec/stop must reap it).
- ``hang_with_result``: write the result first, then hang like ``hang``.

Every result follows the §3.5 write order: ``<path>.tmp`` -> fsync -> rename ->
fsync the directory. Each execution appends one line to ``executions.txt`` in
the invocation directory so the tests can prove "no second execution" across
every crash boundary. The result payload is ``ai-route.result/3``.
"""

from __future__ import annotations

import hashlib
import json
import os
import signal
import sys
import time
from pathlib import Path

SCHEMA = "ai-route.result/3"


def fsync_dir(path: Path) -> None:
    fd = os.open(path, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def write_result(path: Path, payload: dict) -> None:
    data = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    tmp = path.with_name(path.name + ".tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    try:
        os.write(fd, data)
        os.fsync(fd)
    finally:
        os.close(fd)
    os.replace(tmp, path)
    fsync_dir(path.parent)


def spawn_term_ignoring_grandchild(invocation_dir: Path) -> None:
    pid = os.fork()
    if pid == 0:  # the grandchild: its own session, TERM-proof
        os.setsid()
        signal.signal(signal.SIGTERM, signal.SIG_IGN)
        try:
            (invocation_dir / "grandchild_alive").write_text("alive\n")
        except OSError:
            pass
        while True:
            time.sleep(3600)
    (invocation_dir / "grandchild.pid").write_text(f"{pid}\n")


def main() -> int:
    invocation_id, attempt, result_path = "", 1, ""
    args = sys.argv[1:]
    index = 0
    while index < len(args):  # flag/value pairs, as the gateway passes them
        flag = args[index]
        value = args[index + 1] if index + 1 < len(args) else ""
        if flag == "--invocation-id" and value:
            invocation_id = value
        elif flag == "--attempt" and value:
            attempt = int(value)
        elif flag == "--result-json" and value:
            result_path = value
        index += 2
    if not result_path:
        print("shim: missing --result-json", file=sys.stderr)
        return 2
    path = Path(result_path).absolute()
    invocation_dir = path.parent
    invocation_dir.mkdir(parents=True, exist_ok=True)
    with (invocation_dir / "executions.txt").open("a") as log:
        log.write(f"{invocation_id} {attempt} {time.time()}\n")

    scenario = "ok"
    request_file = invocation_dir / "request.json"
    if request_file.is_file():
        try:
            request = json.loads(request_file.read_bytes()).get("request", {})
            scenario = str(request.get("scenario", "ok"))
        except (ValueError, OSError):
            pass

    started = int(time.time() * 1000)
    base = {
        "schema": SCHEMA,
        "invocation_id": invocation_id,
        "attempt": attempt,
        "launched": True,
        "role": "dramabox-llm",
        "requested_model": "sonnet",
        "cli_version": "2.1.322",
        "policy_identity": "test-identity",
        "started_at_ms": started,
        "session_id": "shim-session",
        "num_turns": 1,
        "subtype": "success",
        "is_error": False,
        "effective_tools": ["StructuredOutput"],
        "mcp_servers": [],
        "tool_calls": ["StructuredOutput"],
        "model_usage": {"claude-sonnet": {"input": 100, "output": 50}},
        "cost_estimate_microusd": 1250,
        "quota_before": {
            "five_hour_bp": 1000,
            "five_hour_reset_at_ms": started + 3_600_000,
            "week_bp": 2500,
            "week_reset_at_ms": started + 86_400_000,
        },
        "quota_after": {
            "five_hour_bp": 1100,
            "five_hour_reset_at_ms": started + 3_600_000,
            "week_bp": 2510,
            "week_reset_at_ms": started + 86_400_000,
        },
        "concurrent_jobs_ms": 0,
    }

    def finish(outcome: str, **extra: object) -> int:
        payload = {**base, "outcome": outcome, **extra}
        payload["ended_at_ms"] = int(time.time() * 1000)
        payload["duration_ms"] = payload["ended_at_ms"] - started
        payload["exit_code"] = 0
        if outcome == "SUCCEEDED":
            text = json.dumps({"answer": f"ok-{invocation_id}-{attempt}"}, sort_keys=True)
            payload["result_text"] = text
            payload["structured_output_text"] = text
            payload["structured_output_sha256"] = hashlib.sha256(text.encode()).hexdigest()
        write_result(path, payload)
        return 0

    if scenario == "hang":
        spawn_term_ignoring_grandchild(invocation_dir)
        time.sleep(3600)
        return 0
    if scenario == "hang_with_result":
        finish("SUCCEEDED")
        spawn_term_ignoring_grandchild(invocation_dir)
        time.sleep(3600)
        return 0
    if scenario == "slow_ok":
        time.sleep(2)
        return finish("SUCCEEDED")
    if scenario == "deadline":
        return finish("DEADLINE")
    if scenario.startswith("refused_"):
        if attempt > 1:  # the simulated quota reset: readmission succeeds
            return finish("SUCCEEDED")
        reason = scenario[len("refused_") :]
        return finish(
            "REFUSED", launched=False, refusal_reason=reason, retry_at_ms=started + 600_000
        )
    if scenario == "isolation_unavailable":
        return finish("ISOLATION_UNAVAILABLE", launched=False)
    if scenario == "isolation_violation":
        payload = {**base, "outcome": "ISOLATION_VIOLATION", "effective_tools": ["Bash"]}
        payload["ended_at_ms"] = int(time.time() * 1000)
        payload["exit_code"] = 0
        write_result(path, payload)
        return 0
    if scenario == "quota_unreadable":
        return finish(
            "SUCCEEDED",
            cost_estimate_microusd=None,
            usage_unavailable=True,
            quota_before={"unreadable": True},
            quota_after={"unreadable": True},
        )
    return finish("SUCCEEDED")


if __name__ == "__main__":
    raise SystemExit(main())

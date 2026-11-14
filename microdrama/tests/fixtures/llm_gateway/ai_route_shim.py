#!/usr/bin/env python3
"""The fake ai-route shim for the LLM gateway tests (A0-4/A0-7/A0-8; AD-1).

NEVER the real ``ai_route.py`` or ``claude``: this shim stands in for the
``dramabox-llm`` role inside the transient test units. It enforces the SAME
machine-result interface the real A0-R1 CLI validates (``strict_validate`` in
``~/.claude/scripts/ai_route.py``): the positional prompt file, ``--model``
(from the role allowlist), ``--max-budget-microusd`` (1..3,000,000),
``--deadline-s`` (> 0), ``--invocation-id <uuid>``, ``--attempt <n> >= 1``,
``--result-json <path>`` and the optional ``--schema-file`` (readable JSON).
An interface violation refuses exactly like the real CLI: a message on stderr,
exit 2, and NO result file — the gateway then sees an absent result, never a
silent success (AD-1: the shim must not re-read ``request.json`` in place of
the interface).

The scenario to play still comes from the frozen gateway request
(``request.json`` beside the result file's parent directory):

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

The result binds the frozen request's identity (``policy_identity`` from
``request.json``) and echoes the model the gateway actually passed
(``requested_model`` from ``--model``), so tests can prove the complete frozen
request was propagated through the interface (AD-1).

Every result follows the §3.5 write order: ``<path>.tmp`` -> fsync -> rename ->
fsync the directory. Each execution appends one line to ``executions.txt`` in
the invocation directory so the tests can prove "no second execution" across
every crash boundary. The result payload is ``ai-route.result/3``.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import signal
import sys
import time
import uuid
from pathlib import Path

SCHEMA = "ai-route.result/3"
#: the role's model allowlist (spec §3.1: {sonnet, opus}); the shim enforces
#: exactly what the real CLI's strict_validate enforces against models.json
MODEL_ALLOWLIST = ("sonnet", "opus")
MAX_BUDGET_MICROUSD = 3_000_000
DEFAULT_BUDGET_MICROUSD = 1_000_000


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


def parse_interface(argv: list[str]) -> argparse.Namespace:
    """The A0-R1 machine-result interface, enforced exactly like the real CLI
    (AD-1). A violation raises SystemExit(2) BEFORE any result is written."""
    parser = argparse.ArgumentParser(
        prog="ai_route_shim", description="the fake dramabox-llm role (AD-1 interface)"
    )
    parser.add_argument("prompt_file", help="prompt file (the positional prompt)")
    parser.add_argument("--model", help="a model from the role allowlist (sonnet, opus)")
    parser.add_argument("--max-budget-microusd", type=int, default=None)
    parser.add_argument("--deadline-s", type=int, default=None)
    parser.add_argument("--invocation-id", default=None)
    parser.add_argument("--attempt", type=int, default=None)
    parser.add_argument("--result-json", default=None)
    parser.add_argument("--schema-file", default=None)
    args = parser.parse_args(argv)
    if args.model not in MODEL_ALLOWLIST:
        parser.error(
            f"--model {args.model!r} is not in the dramabox-llm allowlist {list(MODEL_ALLOWLIST)}"
        )
    micro = args.max_budget_microusd
    if micro is None:
        micro = DEFAULT_BUDGET_MICROUSD
    if not 0 < micro <= MAX_BUDGET_MICROUSD:
        parser.error(
            f"--max-budget-microusd must be an integer in 1..{MAX_BUDGET_MICROUSD} (micro-USD)"
        )
    args.max_budget_microusd = micro
    if args.deadline_s is None or args.deadline_s <= 0:
        parser.error("dramabox-llm needs --deadline-s (seconds, > 0)")
    if not args.invocation_id or args.attempt is None or args.attempt < 1 or not args.result_json:
        parser.error(
            "dramabox-llm needs --invocation-id <uuid>, --attempt <n>=1 and --result-json <path>"
        )
    try:
        uuid.UUID(args.invocation_id)
    except ValueError:
        parser.error(f"--invocation-id {args.invocation_id!r} is not a UUID")
    try:
        prompt = Path(args.prompt_file).read_text(encoding="utf-8")
    except OSError as exc:
        parser.error(f"cannot read the prompt file: {exc}")
    if not prompt.strip():
        parser.error("dramabox-llm needs a non-empty prompt")
    args.prompt_text = prompt
    if args.schema_file:
        try:
            json.loads(Path(args.schema_file).read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            parser.error(f"--schema-file is not readable JSON: {exc}")
    return args


def main() -> int:
    args = parse_interface(sys.argv[1:])
    invocation_id, attempt = args.invocation_id, args.attempt
    path = Path(args.result_json).absolute()
    invocation_dir = path.parent
    invocation_dir.mkdir(parents=True, exist_ok=True)
    with (invocation_dir / "executions.txt").open("a") as log:
        log.write(f"{invocation_id} {attempt} {time.time()}\n")

    scenario = "ok"
    request_file = invocation_dir / "request.json"
    policy_identity = None
    if request_file.is_file():
        try:
            request = json.loads(request_file.read_bytes()).get("request", {})
            scenario = str(request.get("scenario", "ok"))
            policy_identity = request.get("policy_identity")
        except (ValueError, OSError):
            pass

    started = int(time.time() * 1000)
    base = {
        "schema": SCHEMA,
        "invocation_id": invocation_id,
        "attempt": attempt,
        "launched": True,
        "role": "dramabox-llm",
        "requested_model": args.model,
        "cli_version": "2.1.322",
        # AD-1: the result is bound to the frozen request's expected identity
        "policy_identity": policy_identity,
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
            # AD5-5: A0-R1's strict_quota_snapshot field names, verbatim
            "5h_bp": 1000,
            "5h_reset_ms": started + 3_600_000,
            "week_bp": 2500,
            "week_reset_ms": started + 86_400_000,
        },
        "quota_after": {
            "5h_bp": 1100,
            "5h_reset_ms": started + 3_600_000,
            "week_bp": 2510,
            "week_reset_ms": started + 86_400_000,
        },
        "concurrent_jobs": 0,
    }

    def finish(outcome: str, **extra: object) -> int:
        payload = {**base, "outcome": outcome, **extra}
        payload["ended_at_ms"] = int(time.time() * 1000)
        payload["duration_ms"] = payload["ended_at_ms"] - started
        payload["exit_code"] = 0
        if outcome == "SUCCEEDED":
            text = json.dumps({"line": f"ok-{invocation_id}-{attempt}"}, sort_keys=True)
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

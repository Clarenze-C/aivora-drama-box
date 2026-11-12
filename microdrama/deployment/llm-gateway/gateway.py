#!/usr/bin/env python3
"""dramabox-llm-gateway: the host-side LLM invocation service (A0 spec v0.4 §4).

A stdlib-only Python service (pinned interpreter, run as root via the systemd unit in
``install/``) that accepts LLM invocations over an HTTP API on a Unix socket, durably
records every launch step, runs each attempt in its own transient systemd unit, and
supervises/collapses the result. The durable result file — never the unit's presence —
is the source of truth.

Durable layout under ``--store-dir`` (0700, umask 077)::

    invocations/<invocation_id>/request.json     immutable frozen request (first attempt)
    invocations/<invocation_id>/state.json       the launch ledger (fsync after each write)
    invocations/<invocation_id>/result-<n>.json  each attempt's ai-route result
    tombstones/<invocation_id>.json              kept 400 days after payload pruning

Launch ledger order per attempt (§4.3): request.json → LAUNCH_INTENT{n} → systemd-run
(each property one argv element) → RUNNING → on unit exit classify by the explicit
outcome first (REFUSED → REFUSED; everything else → DONE with that outcome) →
``systemctl reset-failed`` if needed. Every state write is fsynced (tmp → fsync →
rename → fsync directory) before the next step runs.

Restart recovery (§4.3 table, read with ``systemctl show``; absent = not loaded):

  | Ledger state          | Unit                          | Result | Recovers to                     |
  |-----------------------|-------------------------------|--------|---------------------------------|
  | ACCEPTED              | —                             | —      | ACCEPTED, re-queued FIFO        |
  | LAUNCH_INTENT/RUNNING | activating/active/reloading   | —      | RUNNING (re-attach)             |
  | CANCEL_REQUESTED      | activating/active/reloading   | —      | stays; re-issue stop and verify |
  | any                   | deactivating                  | —      | poll 2 s up to TimeoutStopSec+5 |
  |                       |                               |        | s, then the rows below; still   |
  |                       |                               |        | deactivating at the bound: keep |
  |                       |                               |        | cancel intent, recovery         |
  |                       |                               |        | unresolved (health red), never  |
  |                       |                               |        | relaunch (A0S-5)                |
  | CANCEL_REQUESTED      | absent/inactive/failed        | either | CANCELLED (result kept for      |
  |                       |                               |        | metering, output discarded)     |
  | LAUNCH_INTENT/RUNNING | absent/inactive/failed        | valid  | DONE/REFUSED per its outcome    |
  | LAUNCH_INTENT/RUNNING | absent/inactive/failed        | none   | UNKNOWN (never relaunch)        |

Queue: FIFO, at most one running attempt. Retention: payloads 30 days, tombstones
400 days; a tombstone blocks a re-run of the same invocation id after pruning.

Test seams (never touching the production paths): ``--socket-dir``, ``--store-dir``,
``--unit-prefix`` (tests use ``dramabox-llm-test``), ``--ai-route-command`` (tests use
a shim; the real ``/root/.claude/scripts/ai_route.py`` is the production default),
``--readwrite-path``/``--inaccessible-path``/``--setenv`` overrides, and ``--once``
(a single supervision pass, then exit — used by tests to exercise recovery).

Crash-injection and timing seams (A0-4/A0-8 proofs; production defaults in brackets):
``--crash-after {intent,spawn,result}`` kills the process (``os._exit(17)``) exactly at
a §4.3 ledger boundary [none]; ``--timeout-stop-sec`` [10] and ``--runtime-max-sec``
[deadline_s + 60] shorten the unit's stop/deadline bounds; ``--socket-dir-mode`` [0750],
``--socket-dir-gid`` [64010] and ``--socket-mode`` [0660] let tests use their own
temporary group instead of the production one.
"""

from __future__ import annotations

import argparse
import errno
import hashlib
import json
import os
import shutil
import signal
import socket
import subprocess
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

RESULT_SCHEMA = "ai-route.result/3"
MAX_REQUEST_BYTES = 1 << 20  # 1 MiB of canonical request text
TERMINAL_STATES = ("DONE", "REFUSED", "CANCELLED", "UNKNOWN")
 #: reasons recorded on an invocation-level cancellation (evidence for the consumer)
DEFAULT_READWRITE_PATHS = (
    "/root/.claude",
    "/root/.claude.json",
    "/root/.cache/ai-route",
)
DEFAULT_INACCESSIBLE_PATHS = ("-/root/AIVORA", "-/root/.secrets", "-/data")
#: §3.2: a fixed minimal set. A variable is added only after a recorded probe shows
#: it is necessary; never bisect the full environment.
DEFAULT_SETENV = (
    "PATH=/usr/bin:/bin",
    "HOME=/root",
    "LANG=C.UTF-8",
    "TZ=UTC",
    "TERM=dumb",
)
TIMEOUT_STOP_SEC = 10
DEACTIVATING_BOUND_S = TIMEOUT_STOP_SEC + 5
CRASH_AFTER_CHOICES = ("intent", "spawn", "result")


def _maybe_crash(config: dict[str, Any], point: str) -> None:
    """Test seam (A0-8): die hard exactly at a §4.3 ledger boundary."""
    if config.get("crash_after") == point:
        os._exit(17)


def now_ms() -> int:
    return int(time.time() * 1000)


def canonical_json_bytes(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode(
        "utf-8"
    )


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _fsync_dir(path: Path) -> None:
    fd = os.open(path, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def atomic_write(path: Path, data: bytes, *, mode: int = 0o600) -> None:
    """tmp → fsync → rename → fsync directory: a reader sees old or new, never partial."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, mode)
    try:
        os.write(fd, data)
        os.fsync(fd)
    finally:
        os.close(fd)
    os.replace(tmp, path)
    _fsync_dir(path.parent)


class GatewayError(Exception):
    def __init__(self, status: int, code: str, detail: str = "") -> None:
        super().__init__(detail or code)
        self.status = status
        self.code = code
        self.detail = detail


# --- the durable ledger ---------------------------------------------------------------------


class Ledger:
    """One invocation's durable record: request, state.json and per-attempt results."""

    def __init__(self, root: Path, invocation_id: str) -> None:
        self.root = root
        self.dir = root / "invocations" / invocation_id
        self.id = invocation_id

    # -- paths -------------------------------------------------------------------------------

    @property
    def state_path(self) -> Path:
        return self.dir / "state.json"

    @property
    def request_path(self) -> Path:
        return self.dir / "request.json"

    def result_path(self, attempt: int) -> Path:
        return self.dir / f"result-{attempt}.json"

    def tombstone_path(self, root: Path | None = None) -> Path:
        return (root or self.root) / "tombstones" / f"{self.id}.json"

    # -- reads ------------------------------------------------------------------------------

    def exists(self) -> bool:
        return self.state_path.is_file()

    def read(self) -> dict[str, Any]:
        return json.loads(self.state_path.read_bytes())

    def read_request(self) -> dict[str, Any]:
        return json.loads(self.request_path.read_bytes())

    def read_result(self, attempt: int) -> dict[str, Any] | None:
        path = self.result_path(attempt)
        if not path.is_file():
            return None
        try:
            result = json.loads(path.read_bytes())
        except (ValueError, OSError):
            return None
        if not isinstance(result, dict) or result.get("schema") != RESULT_SCHEMA:
            return None
        if result.get("invocation_id") != self.id or result.get("attempt") != attempt:
            return None
        return result

    # -- writes -----------------------------------------------------------------------------

    def write_request(self, request_text: str, request_hash: str, record: dict) -> None:
        atomic_write(self.request_path, canonical_json_bytes(record))
        state = {
            "state": "ACCEPTED",
            "invocation_id": self.id,
            "request_hash": request_hash,
            "request_text": request_text,
            "created_at_ms": now_ms(),
            "updated_at_ms": now_ms(),
            # attempt 1 exists from acceptance: the queue (FIFO) and every later
            # boundary operate on concrete attempt records (§4.2/§4.3)
            "attempts": [{"attempt": 1, "created_at_ms": now_ms()}],
            "cancel_requested_at_ms": None,
        }
        self._write_state(state)

    def _write_state(self, state: dict[str, Any]) -> None:
        state["updated_at_ms"] = now_ms()
        atomic_write(self.state_path, canonical_json_bytes(state))

    def update(self, **changes: Any) -> dict[str, Any]:
        state = self.read()
        state.update(changes)
        self._write_state(state)
        return state

    def append_attempt(self, attempt: dict[str, Any]) -> dict[str, Any]:
        state = self.read()
        attempts = list(state.get("attempts", []))
        attempts.append(attempt)
        state["attempts"] = attempts
        self._write_state(state)
        return state

    def patch_attempt(self, number: int, **changes: Any) -> dict[str, Any]:
        state = self.read()
        attempts = list(state.get("attempts", []))
        for index, attempt in enumerate(attempts):
            if attempt.get("attempt") == number:
                attempts[index] = {**attempt, **changes}
        state["attempts"] = attempts
        self._write_state(state)
        return state


# --- systemd -------------------------------------------------------------------------------


def unit_active_state(unit: str) -> str | None:
    """ActiveState via systemctl show; None when the unit is not loaded at all."""
    try:
        proc = subprocess.run(
            ["/usr/bin/systemctl", "show", unit, "--property=ActiveState", "--value"],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    value = proc.stdout.strip()
    if not value or value in ("unknown",):
        return None
    return value


def systemctl(*args: str, timeout: float = 15.0) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["/usr/bin/systemctl", *args], capture_output=True, text=True, timeout=timeout, check=False
    )


# --- the gateway ---------------------------------------------------------------------------


class LlmGateway:
    def __init__(self, config: dict[str, Any]) -> None:
        self.config = config
        self.store = Path(config["store_dir"])
        self.store.mkdir(parents=True, exist_ok=True)
        os.chmod(self.store, 0o700)
        (self.store / "invocations").mkdir(exist_ok=True)
        (self.store / "tombstones").mkdir(exist_ok=True)
        self.prefix: str = config["unit_prefix"]
        self.lock = threading.Lock()
        self.stop_event = threading.Event()
        #: invocation ids that reached a terminal/unknown state under this process
        self.finished: set[str] = set()
        self.recovery_unresolved: set[str] = set()
        self.last_isolation_violation: dict[str, Any] | None = None

    # -- naming / paths ---------------------------------------------------------------------

    def unit_name(self, invocation_id: str, attempt: int) -> str:
        return f"{self.prefix}-{invocation_id}-{attempt}.service"

    def ledger(self, invocation_id: str) -> Ledger:
        return Ledger(self.store, invocation_id)

    def _load_ledger(self, invocation_id: str) -> dict[str, Any]:
        ledger = self.ledger(invocation_id)
        if not ledger.exists():
            raise GatewayError(404, "NOT_FOUND", f"invocation {invocation_id} was never accepted")
        return ledger.read()

    # -- API operations (each holds the gateway lock) ---------------------------------------

    def accept(self, invocation_id: str, request_text: str) -> dict[str, Any]:
        if not invocation_id or len(invocation_id) > 100:
            raise GatewayError(400, "BAD_INVOCATION_ID")
        request_hash = sha256_hex(request_text.encode("utf-8"))
        try:
            request = json.loads(request_text)
            if not isinstance(request, dict):
                raise ValueError("not an object")
        except ValueError as exc:
            raise GatewayError(400, "BAD_REQUEST_TEXT", str(exc)) from exc
        with self.lock:
            ledger = self.ledger(invocation_id)
            if ledger.tombstone_path().is_file():
                raise GatewayError(
                    409, "PRUNED_TOMBSTONE", "this invocation was pruned; start a new logical call"
                )
            if ledger.exists():
                state = ledger.read()
                if state["request_hash"] != request_hash:
                    raise GatewayError(
                        409,
                        "REQUEST_HASH_CONFLICT",
                        "the same invocation id was already accepted with a different request",
                    )
                # §4.2: the same ID + the same hash returns the current record
                current = self.status(invocation_id)
                return {"status": 202, "replayed": True, **current}
            record = {
                "invocation_id": invocation_id,
                "request_hash": request_hash,
                "request": request,
                "accepted_at_ms": now_ms(),
            }
            ledger.write_request(request_text, request_hash, record)
            return {"status": 202, "state": "ACCEPTED", "replayed": False}

    def readmit(self, invocation_id: str, expected_prior_attempt: int) -> dict[str, Any]:
        if not isinstance(expected_prior_attempt, int) or expected_prior_attempt < 1:
            raise GatewayError(400, "BAD_ATTEMPT", "expected_prior_attempt must be a positive int")
        with self.lock:
            state = self._load_ledger(invocation_id)
            attempts = state.get("attempts", [])
            if not attempts:
                raise GatewayError(409, "NO_REFUSED_ATTEMPT", "nothing to readmit")
            latest = attempts[-1]
            if latest.get("attempt") == expected_prior_attempt + 1:
                # a lost acknowledgement replays the readmit attempt it created (A0R-2),
                # whatever state that attempt has reached since
                return {
                    "status": 202,
                    "state": state["state"],
                    "attempt": latest["attempt"],
                    "replay": True,
                }
            if latest.get("attempt") != expected_prior_attempt or state["state"] != "REFUSED":
                raise GatewayError(
                    409,
                    "READMIT_MISMATCH",
                    f"latest attempt is {latest.get('attempt')} in state {state['state']}",
                )
            if latest.get("launched") is not False:
                raise GatewayError(
                    409, "NOT_ADMISSION_REFUSAL", "the latest attempt launched; no readmit"
                )
            number = expected_prior_attempt + 1
            ledger = self.ledger(invocation_id)
            ledger.append_attempt({"attempt": number, "created_at_ms": now_ms()})
            ledger.update(state="ACCEPTED", cancel_requested_at_ms=None)
            self.finished.discard(invocation_id)
            return {"status": 202, "state": "ACCEPTED", "attempt": number, "replay": False}

    def status(self, invocation_id: str) -> dict[str, Any]:
        ledger = self.ledger(invocation_id)
        if not ledger.exists():
            if ledger.tombstone_path().is_file():
                tomb = json.loads(ledger.tombstone_path().read_bytes())
                return {"state": tomb["final_state"], "attempts": tomb["attempts"], "pruned": True}
            raise GatewayError(404, "NOT_FOUND", f"invocation {invocation_id} was never accepted")
        state = ledger.read()
        attempts = list(state.get("attempts", []))
        result = None
        for attempt in reversed(attempts):
            result = ledger.read_result(attempt["attempt"])
            if result is not None:
                break
        body: dict[str, Any] = {
            "state": state["state"],
            "attempts": [
                {k: v for k, v in attempt.items() if k != "result"} for attempt in attempts
            ],
        }
        if result is not None:
            body["result"] = result
        return body

    def cancel(self, invocation_id: str) -> dict[str, Any]:
        with self.lock:
            state = self._load_ledger(invocation_id)
            if state["state"] in TERMINAL_STATES:
                return {"status": 202, "state": state["state"], "already": True}
            already = state.get("cancel_requested_at_ms") is not None
            ledger = self.ledger(invocation_id)
            # the intent is persisted before anything else, and the call is idempotent
            if state["state"] == "ACCEPTED":
                # queued, never launched (§4.2): CANCELLED with launched=false
                attempts = state.get("attempts", [])
                number = attempts[-1]["attempt"] if attempts else 1
                ledger.update(
                    state="CANCELLED",
                    cancel_requested_at_ms=state.get("cancel_requested_at_ms") or now_ms(),
                )
                ledger.patch_attempt(
                    number, outcome="CANCELLED", launched=False, ended_at_ms=now_ms()
                )
                self.finished.add(invocation_id)
                return {"status": 202, "state": "CANCELLED", "already": already}
            ledger.update(
                state="CANCEL_REQUESTED",
                cancel_requested_at_ms=state.get("cancel_requested_at_ms") or now_ms(),
            )
            unit = state.get("unit")
            if unit and not unit.endswith(".service"):
                unit = unit + ".service"
            if unit:
                active = unit_active_state(unit)
                if active in ("activating", "active", "reloading"):
                    systemctl("stop", unit)  # async; the watcher confirms the exit
                elif active in ("deactivating",):
                    pass  # the watcher is already waiting on it
                else:
                    self._settle_cancelled(ledger, state)
                    return {"status": 202, "state": "CANCELLED", "already": already}
            return {"status": 202, "state": "CANCEL_REQUESTED", "already": already}

    def _settle_cancelled(self, ledger: Ledger, state: dict[str, Any]) -> None:
        """CANCELLED only after the unit is confirmed not active (any result is kept
        for metering; its output is discarded)."""
        attempts = state.get("attempts", [])
        number = attempts[-1]["attempt"] if attempts else 1
        ledger.patch_attempt(number, outcome="CANCELLED", ended_at_ms=now_ms())
        ledger.update(state="CANCELLED")
        self.finished.add(state["invocation_id"])

    # -- health ------------------------------------------------------------------------------

    def health(self) -> dict[str, Any]:
        with self.lock:
            queue = self._queued()
            running = self._running()
            store_writable = False
            try:
                probe = self.store / ".health-probe"
                probe.write_bytes(b"ok")
                probe.unlink()
                store_writable = True
            except OSError:
                pass
            systemd_ok = Path("/run/systemd/system").is_dir()
            quota_readable: bool | None = None
            for ledger_id in sorted(self._all_invocations()):
                state = self.ledger(ledger_id).read()
                for attempt in reversed(state.get("attempts", [])):
                    result = self.ledger(ledger_id).read_result(attempt["attempt"])
                    if result is not None:
                        before = result.get("quota_before")
                        if isinstance(before, dict) and before.get("unreadable"):
                            quota_readable = False
                        elif isinstance(before, dict):
                            quota_readable = True
                        break
                if quota_readable is not None:
                    break
            return {
                "ok": store_writable
                and systemd_ok
                and not self.recovery_unresolved
                and self.last_isolation_violation is None,
                "self_check": {
                    "store_writable": store_writable,
                    "systemd_available": systemd_ok,
                    "pid": os.getpid(),
                },
                "policy_identity": {"expected": self.config.get("expected_policy_identity")},
                "quota_readable": quota_readable,
                "queue_depth": len(queue),
                "running": running,
                "recovery_unresolved": sorted(self.recovery_unresolved),
                "last_isolation_violation": self.last_isolation_violation,
            }

    # -- queue / supervision -----------------------------------------------------------------

    def _all_invocations(self) -> list[str]:
        root = self.store / "invocations"
        return sorted(p.name for p in root.iterdir() if (p / "state.json").is_file())

    def _queued(self) -> list[str]:
        """Queued attempts in FIFO order: by acceptance time, then id for determinism."""
        entries: list[tuple[int, str]] = []
        for invocation_id in self._all_invocations():
            state = self.ledger(invocation_id).read()
            if state["state"] == "ACCEPTED" and state.get("attempts"):
                entries.append((int(state.get("created_at_ms") or 0), invocation_id))
        return [invocation_id for _, invocation_id in sorted(entries)]

    def _running(self) -> dict[str, Any] | None:
        for invocation_id in self._all_invocations():
            state = self.ledger(invocation_id).read()
            if state["state"] in ("LAUNCH_INTENT", "RUNNING", "CANCEL_REQUESTED"):
                return {"invocation_id": invocation_id, "state": state["state"]}
        return None

    def pump(self) -> bool:
        """Launch the next queued attempt if nothing is in flight. FIFO, max 1."""
        with self.lock:
            if self._running() is not None:
                return False
            queue = self._queued()
            if not queue:
                return False
            invocation_id = queue[0]
            ledger = self.ledger(invocation_id)
            state = ledger.read()
            attempt = state["attempts"][-1]["attempt"]
            self.finished.discard(invocation_id)
            unit = self.unit_name(invocation_id, attempt)
            # 2. durable launch intent before the spawn (step 1, request.json, exists)
            ledger.update(state="LAUNCH_INTENT", unit=unit)
            _maybe_crash(self.config, "intent")
            try:
                argv = self._launch_argv(invocation_id, attempt)
                proc = subprocess.run(argv, capture_output=True, text=True, timeout=30)
                if proc.returncode != 0:
                    # systemd-run itself failed: nothing launched, the attempt is settled
                    ledger.patch_attempt(
                        attempt,
                        outcome="ISOLATION_UNAVAILABLE",
                        launched=False,
                        ended_at_ms=now_ms(),
                        detail=(proc.stderr or proc.stdout or "")[:500],
                    )
                    ledger.update(state="DONE", final_outcome="ISOLATION_UNAVAILABLE")
                    self.finished.add(invocation_id)
                    return True
            except (OSError, subprocess.TimeoutExpired) as exc:
                ledger.patch_attempt(
                    attempt, outcome="ISOLATION_UNAVAILABLE", launched=False,
                    ended_at_ms=now_ms(), detail=str(exc)[:500],
                )
                ledger.update(state="DONE", final_outcome="ISOLATION_UNAVAILABLE")
                self.finished.add(invocation_id)
                return True
            _maybe_crash(self.config, "spawn")
            # 4. RUNNING only after systemd-run accepted the unit
            ledger.update(state="RUNNING")
            return True

    def _launch_argv(self, invocation_id: str, attempt: int) -> list[str]:
        request = self.ledger(invocation_id).read_request()["request"]
        deadline_s = int(request.get("deadline_s", 600))
        runtime_max_sec = self.config.get("runtime_max_sec") or (deadline_s + 60)
        result_path = str(self.ledger(invocation_id).result_path(attempt).absolute())
        readwrite = list(dict.fromkeys(
            [*self.config["readwrite_paths"], str(self.store.absolute())]
        ))
        argv = [
            "/usr/bin/systemd-run",
            f"--unit={self.unit_name(invocation_id, attempt)}",
            "--quiet",
            "--property=KillMode=control-group",
            f"--property=RuntimeMaxSec={runtime_max_sec}",
            f"--property=TimeoutStopSec={self.config['timeout_stop_sec']}",
            "--property=ProtectSystem=strict",
            "--property=ReadWritePaths=" + " ".join(readwrite),
            "--property=InaccessiblePaths=" + " ".join(self.config["inaccessible_paths"]),
            "--property=PrivateTmp=yes",
            "--property=NoNewPrivileges=yes",
        ]
        for entry in self.config["setenv"]:
            argv.append(f"--setenv={entry}")
        argv.extend(self.config["ai_route_command"])
        argv.extend(
            [
                "--invocation-id",
                invocation_id,
                "--attempt",
                str(attempt),
                "--result-json",
                result_path,
            ]
        )
        return argv

    def supervise_once(self) -> None:
        """One supervision pass: settle the in-flight attempt when its unit exited."""
        with self.lock:
            running = self._running()
            if running is None:
                return
            invocation_id = running["invocation_id"]
            ledger = self.ledger(invocation_id)
            state = ledger.read()
            attempt = state["attempts"][-1]["attempt"]
            unit = state.get("unit") or self.unit_name(invocation_id, attempt)
            active = unit_active_state(unit)
            if active in ("activating", "active", "reloading", "deactivating"):
                if state["state"] == "CANCEL_REQUESTED" and active != "deactivating":
                    # recovery rule: re-issue the stop and verify (idempotent)
                    systemctl("stop", unit)
                return
            # absent / inactive / failed: the unit is gone — the result file decides
            result = ledger.read_result(attempt)
            _maybe_crash(self.config, "result")
            if state["state"] == "CANCEL_REQUESTED":
                if result is not None:
                    ledger.patch_attempt(
                        attempt,
                        outcome=result.get("outcome"),
                        launched=result.get("launched"),
                        refusal_reason=result.get("refusal_reason"),
                        retry_at_ms=result.get("retry_at_ms"),
                        ended_at_ms=result.get("ended_at_ms"),
                        result_sha256=sha256_hex(
                            (ledger.result_path(attempt)).read_bytes()
                        ),
                    )
                self._settle_cancelled(ledger, state)
                systemctl("reset-failed", unit, timeout=5)
                return
            if result is None:
                # no valid durable result: the launch outcome is ambiguous, never relaunch
                ledger.update(state="UNKNOWN", final_outcome="UNKNOWN")
                ledger.patch_attempt(attempt, outcome="UNKNOWN", ended_at_ms=now_ms())
                self.finished.add(invocation_id)
                systemctl("reset-failed", unit, timeout=5)
                return
            outcome = result.get("outcome")
            launched = result.get("launched")
            ledger.patch_attempt(
                attempt,
                outcome=outcome,
                launched=launched,
                refusal_reason=result.get("refusal_reason"),
                retry_at_ms=result.get("retry_at_ms"),
                ended_at_ms=result.get("ended_at_ms"),
                result_sha256=sha256_hex(ledger.result_path(attempt).read_bytes()),
            )
            if outcome == "REFUSED":
                ledger.update(state="REFUSED", final_outcome="REFUSED")
            else:
                ledger.update(state="DONE", final_outcome=outcome)
            if outcome == "ISOLATION_VIOLATION":
                self.last_isolation_violation = {
                    "invocation_id": invocation_id,
                    "attempt": attempt,
                    "ended_at_ms": result.get("ended_at_ms"),
                }
            self.finished.add(invocation_id)
            systemctl("reset-failed", unit, timeout=5)

    # -- restart recovery (§4.3) --------------------------------------------------------------

    def recover(self) -> None:
        with self.lock:
            for invocation_id in self._all_invocations():
                self._recover_one(invocation_id)

    def _recover_one(self, invocation_id: str) -> None:
        ledger = self.ledger(invocation_id)
        state = ledger.read()
        current = state["state"]
        if current in TERMINAL_STATES and current != "UNKNOWN":
            self.finished.add(invocation_id)
            return
        attempts = state.get("attempts", [])
        has_launched = bool(attempts) and current in (
            "LAUNCH_INTENT",
            "RUNNING",
            "CANCEL_REQUESTED",
        )
        if current == "ACCEPTED":
            if not attempts:  # accepted, no intent yet: re-queued FIFO (pump handles it)
                return
            return  # a readmitted/queued attempt: the pump will launch it
        if not has_launched:
            return
        attempt = attempts[-1]["attempt"]
        unit = state.get("unit") or self.unit_name(invocation_id, attempt)
        active = unit_active_state(unit)
        if active == "deactivating":
            # bounded wait, then the rows below; still stopping at the bound is
            # unresolved (health red) and never relaunches (A0S-5)
            deadline = time.monotonic() + (self.config["timeout_stop_sec"] + 5)
            while time.monotonic() < deadline:
                time.sleep(2)
                active = unit_active_state(unit)
                if active != "deactivating":
                    break
            if active == "deactivating":
                self.recovery_unresolved.add(invocation_id)
                return
        if active in ("activating", "active", "reloading"):
            if current == "CANCEL_REQUESTED":
                systemctl("stop", unit)  # re-issue the stop and verify (watcher confirms)
            elif current != "RUNNING":
                # re-attach; an identical observation is a no-op (never regress RUNNING)
                ledger.update(state="RUNNING")
            return
        # absent / inactive / failed
        result = ledger.read_result(attempt)
        if current == "CANCEL_REQUESTED":
            if result is not None:
                ledger.patch_attempt(
                    attempt,
                    outcome=result.get("outcome"),
                    launched=result.get("launched"),
                    ended_at_ms=result.get("ended_at_ms"),
                )
            self._settle_cancelled(ledger, state)
            systemctl("reset-failed", unit, timeout=5)
            return
        if result is not None:
            outcome = result.get("outcome")
            ledger.patch_attempt(
                attempt,
                outcome=outcome,
                launched=result.get("launched"),
                refusal_reason=result.get("refusal_reason"),
                retry_at_ms=result.get("retry_at_ms"),
                ended_at_ms=result.get("ended_at_ms"),
            )
            if outcome == "REFUSED":
                ledger.update(state="REFUSED", final_outcome="REFUSED")
            else:
                ledger.update(state="DONE", final_outcome=outcome)
            self.finished.add(invocation_id)
            systemctl("reset-failed", unit, timeout=5)
            return
        ledger.update(state="UNKNOWN", final_outcome="UNKNOWN")
        ledger.patch_attempt(attempt, outcome="UNKNOWN", ended_at_ms=now_ms())
        self.finished.add(invocation_id)
        systemctl("reset-failed", unit, timeout=5)

    # -- retention ---------------------------------------------------------------------------

    def prune(self, *, retention_days: int, tombstone_days: int) -> None:
        now = now_ms()
        with self.lock:
            root = self.store / "invocations"
            for entry in sorted(root.iterdir()):
                state_file = entry / "state.json"
                if not state_file.is_file():
                    continue
                state = json.loads(state_file.read_bytes())
                if state["state"] not in ("DONE", "REFUSED", "CANCELLED", "UNKNOWN"):
                    continue
                settled = max(
                    [state["updated_at_ms"]]
                    + [a.get("ended_at_ms") or 0 for a in state.get("attempts", [])]
                )
                if now - settled < retention_days * 86_400_000:
                    continue
                tombstone = {
                    "invocation_id": state["invocation_id"],
                    "request_hash": state["request_hash"],
                    "final_state": state["state"],
                    "attempts": state.get("attempts", []),
                    "pruned_at_ms": now,
                }
                atomic_write(
                    self.ledger(state["invocation_id"]).tombstone_path(),
                    canonical_json_bytes(tombstone),
                )
                shutil.rmtree(entry, ignore_errors=True)
            tombs = self.store / "tombstones"
            for tomb in sorted(tombs.iterdir()):
                try:
                    record = json.loads(tomb.read_bytes())
                except (ValueError, OSError):
                    continue
                if now - record.get("pruned_at_ms", now) > tombstone_days * 86_400_000:
                    tomb.unlink(missing_ok=True)

    # -- main loop ---------------------------------------------------------------------------

    def serve_forever(self) -> None:  # pragma: no cover - exercised via subprocesses
        self.recover()
        handler = _make_handler(self)
        socket_dir = Path(self.config["socket_dir"])
        socket_dir.mkdir(parents=True, exist_ok=True)
        try:  # §4.1: root:<llm gid>, 0750 (tests pass their own temporary group)
            os.chmod(socket_dir, int(str(self.config["socket_dir_mode"]), 8))
            if self.config.get("socket_dir_gid") is not None:
                os.chown(socket_dir, -1, int(self.config["socket_dir_gid"]))
        except OSError:
            pass
        socket_path = socket_dir / self.config["socket_name"]
        server = _UnixHTTPServer(str(socket_path), handler)
        os.chmod(socket_path, int(str(self.config["socket_mode"]), 8))
        try:  # the socket's group must be the client group: 0660 grants exactly it
            if self.config.get("socket_dir_gid") is not None:
                os.chown(socket_path, -1, int(self.config["socket_dir_gid"]))
        except OSError:
            pass

        def supervise() -> None:
            next_prune = time.monotonic() + 3600.0
            while not self.stop_event.is_set():
                try:
                    self.supervise_once()
                    self.pump()
                    if time.monotonic() >= next_prune:
                        self.prune(
                            retention_days=self.config["retention_days"],
                            tombstone_days=self.config["tombstone_days"],
                        )
                        next_prune = time.monotonic() + 3600.0
                except Exception:  # supervision never kills the service
                    pass
                self.stop_event.wait(self.config["poll_interval_ms"] / 1000)

        watcher = threading.Thread(target=supervise, daemon=True)
        watcher.start()

        def _terminate(*_: Any) -> None:
            # only flag + delegate: server.shutdown() blocks until the serve loop
            # exits, so it must not run inside the signal handler itself
            self.stop_event.set()
            threading.Thread(target=server.shutdown, daemon=True).start()

        signal.signal(signal.SIGTERM, _terminate)
        try:
            server.serve_forever(poll_interval=0.2)
        finally:
            server.server_close()
            socket_path.unlink(missing_ok=True)


class _UnixHTTPServer(ThreadingHTTPServer):
    address_family = socket.AF_UNIX
    daemon_threads = True

    def server_bind(self) -> None:  # pragma: no cover - stdlib plumbing
        self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            self.socket.bind(self.server_address)
        except OSError as exc:
            if exc.errno != errno.EADDRINUSE:
                raise
            # a socket file left by a crashed instance (SIGKILL tests, A0-4/A0-8):
            # probe it; a dead socket is unlinked and the bind retried once
            probe = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            try:
                probe.settimeout(0.5)
                probe.connect(self.server_address)
                alive = True
            except OSError:
                alive = False
            finally:
                probe.close()
            if alive:
                raise SystemExit(f"socket {self.server_address} already in use") from exc
            os.unlink(self.server_address)
            self.socket.bind(self.server_address)
        self.server_address = self.server_address  # no getsockname for AF_UNIX
        self.server_name = "dramabox-llm-gateway"
        self.server_port = 0


def _make_handler(gateway: LlmGateway) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"
        server_version = "dramabox-llm-gateway/1"

        def log_message(self, fmt: str, *args: Any) -> None:  # quiet by default
            if gateway.config.get("verbose"):
                super().log_message(fmt, *args)

        # -- plumbing ------------------------------------------------------------------

        def _body(self) -> bytes:
            length = int(self.headers.get("Content-Length") or 0)
            if length > MAX_REQUEST_BYTES:
                raise GatewayError(413, "TOO_LARGE")
            return self.rfile.read(length) if length else b""

        def _reply(self, status: int, payload: dict[str, Any]) -> None:
            body = canonical_json_bytes(payload)
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _guard(self, call) -> None:  # noqa: ANN001 - handler method
            try:
                response = call()
            except GatewayError as exc:
                self._reply(exc.status, {"error": exc.code, "detail": exc.detail})
                return
            except Exception as exc:  # a bug in one request never kills the service
                self._reply(500, {"error": "INTERNAL", "detail": str(exc)[:300]})
                return
            self._reply(response.pop("status", 200), response)

        # -- routes --------------------------------------------------------------------

        def do_POST(self) -> None:  # noqa: N802 - http.server naming
            parts = self.path.strip("/").split("/")
            try:
                if self.path == "/v1/invocations":
                    body = json.loads(self._body() or b"{}")
                    invocation_id = str(body.get("invocation_id", ""))
                    request_text = body.get("request_text")
                    if not isinstance(request_text, str):
                        raise GatewayError(400, "BAD_REQUEST_TEXT", "request_text is required")
                    self._guard(lambda: gateway.accept(invocation_id, request_text))
                    return
                if len(parts) == 4 and parts[0] == "v1" and parts[3] == "readmit":
                    body = json.loads(self._body() or b"{}")
                    self._guard(
                        lambda: gateway.readmit(parts[2], int(body.get("expected_prior_attempt")))
                    )
                    return
                if len(parts) == 4 and parts[0] == "v1" and parts[3] == "cancel":
                    self._guard(lambda: gateway.cancel(parts[2]))
                    return
            except (ValueError, TypeError) as exc:
                self._reply(400, {"error": "BAD_JSON", "detail": str(exc)[:200]})
                return
            self._reply(404, {"error": "NO_ROUTE", "detail": self.path})

        def do_GET(self) -> None:  # noqa: N802 - http.server naming
            parts = self.path.strip("/").split("/")
            if self.path == "/v1/health":
                self._guard(lambda: {**gateway.health(), "status": 200})
                return
            if len(parts) == 3 and parts[0] == "v1" and parts[1] == "invocations":
                self._guard(lambda: {**gateway.status(parts[2]), "status": 200})
                return
            self._reply(404, {"error": "NO_ROUTE", "detail": self.path})

    return Handler


# --- entry point ----------------------------------------------------------------------------


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="dramabox-llm-gateway (A0 §4)")
    parser.add_argument("--socket-dir", default="/run/dramabox-llm")
    parser.add_argument("--socket-name", default="gw.sock")
    parser.add_argument("--store-dir", default="/var/lib/dramabox-llm")
    parser.add_argument(
        "--unit-prefix", default="dramabox-llm", help="tests must use dramabox-llm-test"
    )
    parser.add_argument(
        "--ai-route-command",
        default="/usr/bin/python3 /root/.claude/scripts/ai_route.py dramabox-llm",
        help="the pinned interpreter + ai-route script + role (space separated)",
    )
    parser.add_argument("--readwrite-path", action="append", default=None)
    parser.add_argument("--inaccessible-path", action="append", default=None)
    parser.add_argument("--setenv", action="append", default=None)
    parser.add_argument("--expected-policy-identity", default=None)
    parser.add_argument("--poll-interval-ms", type=int, default=500)
    parser.add_argument("--retention-days", type=int, default=30)
    parser.add_argument("--tombstone-days", type=int, default=400)
    parser.add_argument("--verbose", action="store_true")
    parser.add_argument(
        "--timeout-stop-sec", type=int, default=TIMEOUT_STOP_SEC,
        help="unit TimeoutStopSec (test seam; production default 10)",
    )
    parser.add_argument(
        "--runtime-max-sec", type=int, default=None,
        help="override RuntimeMaxSec (test seam; production default is deadline_s + 60)",
    )
    parser.add_argument("--socket-dir-mode", default="0750")
    parser.add_argument("--socket-dir-gid", type=int, default=64010)
    parser.add_argument("--socket-mode", default="0660")
    parser.add_argument(
        "--crash-after", choices=CRASH_AFTER_CHOICES, default=None,
        help="die hard at a §4.3 ledger boundary (A0-8 crash proofs; tests only)",
    )
    parser.add_argument(
        "--once", action="store_true",
        help="one recover+pump+supervise pass, then exit (tests only)",
    )
    return parser.parse_args(argv)


def build_config(args: argparse.Namespace) -> dict[str, Any]:
    store = str(Path(args.store_dir).absolute())
    return {
        "socket_dir": args.socket_dir,
        "socket_name": args.socket_name,
        "store_dir": store,
        "unit_prefix": args.unit_prefix,
        "ai_route_command": args.ai_route_command.split(),
        "readwrite_paths": args.readwrite_path or list(DEFAULT_READWRITE_PATHS),
        "inaccessible_paths": args.inaccessible_path or list(DEFAULT_INACCESSIBLE_PATHS),
        "setenv": args.setenv or list(DEFAULT_SETENV),
        "expected_policy_identity": args.expected_policy_identity,
        "poll_interval_ms": args.poll_interval_ms,
        "retention_days": args.retention_days,
        "tombstone_days": args.tombstone_days,
        "verbose": args.verbose,
        "timeout_stop_sec": args.timeout_stop_sec,
        "runtime_max_sec": args.runtime_max_sec,
        "socket_dir_mode": args.socket_dir_mode,
        "socket_dir_gid": args.socket_dir_gid,
        "socket_mode": args.socket_mode,
        "crash_after": args.crash_after,
    }


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    config = build_config(args)
    gateway = LlmGateway(config)
    if args.once:
        gateway.recover()
        gateway.pump()
        gateway.supervise_once()
        gateway.prune(retention_days=args.retention_days, tombstone_days=args.tombstone_days)
        return 0
    gateway.serve_forever()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

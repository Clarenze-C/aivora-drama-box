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
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

RESULT_SCHEMA = "ai-route.result/3"
MAX_REQUEST_BYTES = 1 << 20  # 1 MiB of canonical request text
TERMINAL_STATES = ("DONE", "REFUSED", "CANCELLED", "UNKNOWN")
#: the §3.5 outcome vocabulary: anything else in a result is an invalid envelope
RESULT_OUTCOMES = frozenset(
    {
        "SUCCEEDED",
        "CLI_ERROR",
        "REFUSED",
        "DEADLINE",
        "CANCELLED",
        "CAP_EXCEEDED",
        "PARSE_ERROR",
        "ISOLATION_UNAVAILABLE",
        "ISOLATION_VIOLATION",
        "IN_PROGRESS",
    }
)
#: §3.1 budget bounds (the role's own maximum; the CLI re-validates)
MAX_BUDGET_MICROUSD = 3_000_000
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
#: AD5-10: the requalification probe is a real dramabox-llm call — a stopping
#: threshold estimate like any other (§3.1), sized for one structured line
REQUALIFY_PROBE_BUDGET_MICROUSD = 100_000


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


def frozen_schema_bytes(schema: dict[str, Any]) -> bytes:
    """The exact bytes a freeze writes for ``schema`` (canonical JSON + newline)
    — the single vocabulary for freezing AND for re-deriving whether the bytes
    on disk are the frozen ones (AD9-1)."""
    return canonical_json_bytes(schema) + b"\n"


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


# --- invocation identity (AD-2) ---------------------------------------------------------------


def canonical_invocation_id(invocation_id: str) -> str:
    """Only a canonical (lower-case, dashed) UUID names an invocation. Anything
    else — ``/etc``, ``../x``, a malformed or non-canonical UUID — is refused
    BEFORE any ledger lookup, so a client-supplied ID can never move the ledger
    directory outside the root-owned store."""
    try:
        parsed = uuid.UUID(str(invocation_id))
    except (ValueError, AttributeError, TypeError):
        raise GatewayError(400, "BAD_INVOCATION_ID", "the invocation id must be a UUID") from None
    if str(parsed) != str(invocation_id):
        raise GatewayError(
            400, "BAD_INVOCATION_ID", "the invocation id must be canonical (lower case, dashed)"
        )
    return str(parsed)


# --- systemd inspection (AD-8) -----------------------------------------------------------------


class SystemdInspectionError(Exception):
    """systemd could not be asked about a unit. Never mistakable for absence."""


def _systemd_run_spawn(argv: list[str], *, timeout_s: float) -> subprocess.CompletedProcess[str]:
    """Run ``systemd-run``. A completed process (any exit code) answered; a
    timeout/OSError is AMBIGUOUS — the unit may already have been created."""
    return subprocess.run(argv, capture_output=True, text=True, timeout=timeout_s)


def unit_active_state(unit: str, *, systemctl_bin: str = "/usr/bin/systemctl") -> str | None:
    """ActiveState via ``systemctl show``; None when the unit is authoritatively
    not loaded. A failed or timed-out query raises SystemdInspectionError: an
    inspection failure is never proof of absence (AD-8)."""
    try:
        proc = subprocess.run(
            [systemctl_bin, "show", unit, "--property=ActiveState", "--value"],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise SystemdInspectionError(f"systemctl show {unit}: {exc}") from exc
    if proc.returncode != 0:
        raise SystemdInspectionError(
            f"systemctl show {unit} exited {proc.returncode}: {(proc.stderr or '').strip()[:200]}"
        )
    value = proc.stdout.strip()
    if not value or value in ("unknown",):
        return None
    return value


def systemctl(
    *args: str, timeout: float = 15.0, systemctl_bin: str = "/usr/bin/systemctl"
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [systemctl_bin, *args], capture_output=True, text=True, timeout=timeout, check=False
    )


# --- frozen-result validation (AD-1 binding + the gateway half of AD-9) ------------------------
#
# The Drama Box side (step/reconciler) validates the same rules through
# ``microdrama.llm.result_validation``; this stdlib twin exists because the
# gateway runs under the pinned system interpreter with no package imports
# (§4.1). A corpus test cross-checks the two implementations agree.


#: AD5-3: the schema vocabulary the gateway ENFORCES (a verbatim twin of
#: ``microdrama.llm.result_validation``; the gateway cannot import the package
#: — §4.1). A frozen schema using any other constraint keyword is refused at
#: accept, and a result validated against one cannot pass settlement:
#: silently ignoring a constraint (``confidence: 2`` against ``maximum: 1``)
#: is not validation.
SUPPORTED_SCHEMA_KEYWORDS = frozenset(
    {
        "type",
        "properties",
        "required",
        "items",
        "enum",
        "const",
        "minimum",
        "maximum",
        "minLength",
        "maxLength",
        "minItems",
        "maxItems",
        "additionalProperties",
    }
)
#: annotations carry no constraint: read and ignored
ANNOTATION_SCHEMA_KEYWORDS = frozenset(
    {"title", "description", "default", "examples", "$schema", "$comment"}
)


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _json_equal(left: Any, right: Any) -> bool:
    """JSON equality: booleans are never numbers, at ANY depth — ``True`` is
    never ``1``, ``[True]`` never ``[1]``, ``{"v": True}`` never ``{"v": 1}``
    (AD6-3; Python's ``==`` equates them, so containers compare recursively)."""
    if isinstance(left, bool) != isinstance(right, bool):
        return False
    if isinstance(left, dict) and isinstance(right, dict):
        return left.keys() == right.keys() and all(
            _json_equal(v, right[k]) for k, v in left.items()
        )
    if isinstance(left, list) and isinstance(right, list):
        return len(left) == len(right) and all(
            _json_equal(a, b) for a, b in zip(left, right, strict=True)
        )
    if isinstance(left, (dict, list)) != isinstance(right, (dict, list)):
        return False
    return left == right


def schema_shape_violation(schema: dict[str, Any]) -> str | None:
    """The keyword/shape walk shared by both sides (AD5-3): every constraint
    keyword must be inside the enforced vocabulary and well-formed. None = the
    schema speaks the vocabulary."""
    for key in schema:
        if key not in SUPPORTED_SCHEMA_KEYWORDS and key not in ANNOTATION_SCHEMA_KEYWORDS:
            return f"unsupported schema keyword {key!r}"
    if "type" in schema and not isinstance(schema["type"], str):
        return "type must be a string"
    if "required" in schema and not isinstance(schema["required"], list):
        return "required must be an array"
    if "properties" in schema and not isinstance(schema["properties"], dict):
        return "properties must be an object"
    if "items" in schema and not isinstance(schema["items"], dict):
        return "items must be an object"
    if "enum" in schema and not isinstance(schema["enum"], list):
        return "enum must be an array"
    additional = schema.get("additionalProperties")
    if additional is not None and not isinstance(additional, bool):
        return "additionalProperties must be a boolean"
    for bound in ("minimum", "maximum"):
        if bound in schema and not _is_number(schema[bound]):
            return f"{bound} must be a number"
    for bound in ("minLength", "maxLength", "minItems", "maxItems"):
        if bound in schema and not _is_int(schema[bound]):
            return f"{bound} must be an integer"
    if isinstance(schema.get("properties"), dict):
        for name, subschema in schema["properties"].items():
            if not isinstance(subschema, dict):
                return f"{name}: a subschema must be an object"
            reason = schema_shape_violation(subschema)
            if reason is not None:
                return f"{name}: {reason}"
    if isinstance(schema.get("items"), dict):
        reason = schema_shape_violation(schema["items"])
        if reason is not None:
            return f"items: {reason}"
    return None


def subset_schema_violation(value: Any, schema: dict[str, Any]) -> str | None:
    """Validate ``value`` against the ENFORCED schema vocabulary (AD5-3):
    type, required, properties, items, enum, const, numeric bounds, length
    and item-count bounds, and ``additionalProperties: false``. A schema using
    an unsupported keyword cannot validate — an unenforced constraint is not
    a check (the CLI's full JSON Schema enforcement stays authoritative at
    execution time, above this belt-and-braces subset)."""
    if not isinstance(schema, dict):
        return None
    shape = schema_shape_violation(schema)
    if shape is not None:
        return shape
    expected = schema.get("type")
    if isinstance(expected, str):
        ok = {
            "object": isinstance(value, dict),
            "array": isinstance(value, list),
            "string": isinstance(value, str),
            "boolean": isinstance(value, bool),
            "null": value is None,
            "integer": isinstance(value, int) and not isinstance(value, bool),
            "number": _is_number(value),
        }.get(expected, True)
        if not ok:
            return f"type {expected} expected"
    enum = schema.get("enum")
    if isinstance(enum, list) and not any(_json_equal(value, item) for item in enum):
        return f"{value!r} is not one of the enum values"
    if "const" in schema and not _json_equal(value, schema["const"]):
        return f"{value!r} is not the const value"
    if _is_number(value):
        minimum, maximum = schema.get("minimum"), schema.get("maximum")
        if _is_number(minimum) and value < minimum:
            return f"{value} is below the minimum {minimum}"
        if _is_number(maximum) and value > maximum:
            return f"{value} is above the maximum {maximum}"
    if isinstance(value, str):
        min_length, max_length = schema.get("minLength"), schema.get("maxLength")
        if _is_int(min_length) and len(value) < min_length:
            return f"the string is shorter than minLength {min_length}"
        if _is_int(max_length) and len(value) > max_length:
            return f"the string is longer than maxLength {max_length}"
    if isinstance(value, list):
        min_items, max_items = schema.get("minItems"), schema.get("maxItems")
        if _is_int(min_items) and len(value) < min_items:
            return f"the array has fewer than minItems {min_items}"
        if _is_int(max_items) and len(value) > max_items:
            return f"the array has more than maxItems {max_items}"
        items = schema.get("items")
        if isinstance(items, dict):
            for index, element in enumerate(value):
                reason = subset_schema_violation(element, items)
                if reason is not None:
                    return f"items[{index}]: {reason}"
    for key in schema.get("required") or []:
        if not isinstance(value, dict) or key not in value:
            return f"required property {key!r} missing"
    properties = schema.get("properties")
    if isinstance(value, dict) and schema.get("additionalProperties") is False:
        # AD6-3: omitted ``properties`` defaults to {} — with no declared
        # property, EVERY property is additional
        allowed = properties if isinstance(properties, dict) else {}
        for key in value:
            if key not in allowed:
                return f"additional property {key!r} is not allowed"
    if isinstance(properties, dict) and isinstance(value, dict):
        for key, subschema in properties.items():
            if key in value:
                reason = subset_schema_violation(value[key], subschema)
                if reason is not None:
                    return f"{key}: {reason}"
    return None


def result_envelope_violation(
    result: dict[str, Any],
    *,
    invocation_id: str,
    attempt: int,
    request: dict[str, Any] | None = None,
) -> str | None:
    """The shared result-envelope, integrity, identity and frozen-schema rules
    (AD-1/AD-9/AD5-3). None = valid; a string = the violation. Envelope:
    schema marker, ids, a known outcome. Identity (outcome-aware, AD5-3):
    a result that claims a policy identity must be bound to the frozen
    request's expected identity, WHATEVER the outcome — the src twin's rule.
    Integrity: the structured output's SHA-256."""
    if result.get("schema") != RESULT_SCHEMA:
        return "not an ai-route.result/3 envelope"
    if result.get("invocation_id") != invocation_id or result.get("attempt") != attempt:
        return "the envelope names a different invocation or attempt"
    outcome = result.get("outcome")
    if not isinstance(outcome, str) or outcome not in RESULT_OUTCOMES:
        return f"unknown outcome {outcome!r}"
    claimed_identity = result.get("policy_identity")
    if isinstance(claimed_identity, str) and claimed_identity:
        expected = (request or {}).get("policy_identity")
        if isinstance(expected, str) and expected and claimed_identity != expected:
            return "the result's policy identity is not the frozen request's identity"
    if outcome != "SUCCEEDED":
        return None  # non-success outcomes carry no output to validate
    text = result.get("structured_output_text")
    if not isinstance(text, str) or not text:
        return "SUCCEEDED without structured_output_text"
    digest = result.get("structured_output_sha256")
    if not isinstance(digest, str) or hashlib.sha256(text.encode("utf-8")).hexdigest() != digest:
        return "structured_output_sha256 does not match structured_output_text"
    try:
        parsed = json.loads(text)
    except ValueError:
        return "structured_output_text is not JSON"
    if not isinstance(parsed, dict):
        return "the structured output is not an object"
    schema = (request or {}).get("schema")
    if isinstance(schema, dict) and schema:
        reason = subset_schema_violation(parsed, schema)
        if reason is not None:
            return f"the structured output violates the frozen schema: {reason}"
    return None


def _validate_frozen_request(request: dict[str, Any]) -> None:
    """AD-1: the frozen request must carry the complete call — model, profile,
    prompt, budget, deadline and the expected policy identity (schema optional)
    — because every one of them rides the A0-R1 interface at launch. Refusing
    an incomplete request at accept is far cheaper than a launch that the CLI
    must refuse (exit 2, no result, UNKNOWN).

    AD5-3: the frozen schema must speak the enforced vocabulary — an
    unsupported constraint keyword is refused at accept, before it is frozen,
    because the settlement reader will not enforce it."""
    for key in ("model", "profile", "prompt", "policy_identity"):
        value = request.get(key)
        if not isinstance(value, str) or not value:
            raise GatewayError(400, "BAD_REQUEST_TEXT", f"the request needs a non-empty {key}")
    budget = request.get("max_budget_microusd")
    if (
        not isinstance(budget, int)
        or isinstance(budget, bool)
        or not 0 < budget <= MAX_BUDGET_MICROUSD
    ):
        raise GatewayError(
            400,
            "BAD_REQUEST_TEXT",
            f"max_budget_microusd must be an integer in 1..{MAX_BUDGET_MICROUSD}",
        )
    deadline = request.get("deadline_s")
    if not isinstance(deadline, int) or isinstance(deadline, bool) or deadline <= 0:
        raise GatewayError(400, "BAD_REQUEST_TEXT", "deadline_s must be a positive integer")
    schema = request.get("schema")
    if schema is not None and not isinstance(schema, dict):
        raise GatewayError(400, "BAD_REQUEST_TEXT", "schema must be a JSON object when present")
    if isinstance(schema, dict) and schema:
        reason = schema_shape_violation(schema)
        if reason is not None:
            raise GatewayError(
                400,
                "BAD_REQUEST_TEXT",
                f"the frozen schema is outside the enforced vocabulary: {reason}",
            )


# --- the durable ledger ---------------------------------------------------------------------


class Ledger:
    """One invocation's durable record: request, state.json and per-attempt results."""

    def __init__(self, root: Path, invocation_id: str) -> None:
        self.root = root
        self.dir = root / "invocations" / invocation_id
        self.id = invocation_id
        # path containment (AD-2): whatever the caller passed, the ledger
        # directory must stay inside <root>/invocations — an absolute or
        # traversal ID can never move writes outside the root-owned store
        invocations_root = os.path.realpath(root / "invocations")
        ledger_real = os.path.realpath(self.dir)
        if ledger_real != invocations_root and not ledger_real.startswith(
            invocations_root + os.sep
        ):
            raise GatewayError(
                400,
                "BAD_INVOCATION_ID",
                f"invocation id {invocation_id!r} escapes the store",
            )

    # -- paths -------------------------------------------------------------------------------

    @property
    def state_path(self) -> Path:
        return self.dir / "state.json"

    @property
    def request_path(self) -> Path:
        return self.dir / "request.json"

    @property
    def prompt_path(self) -> Path:
        return self.dir / "prompt.txt"

    @property
    def schema_path(self) -> Path:
        return self.dir / "schema.json"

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

    def read_valid_result(
        self, attempt: int, request: dict[str, Any] | None = None
    ) -> dict[str, Any] | None:
        """The settlement reader (AD-1/AD-9): the envelope, integrity, policy
        identity binding and the frozen-schema subset must all hold. An invalid
        result is indistinguishable from an absent one — the invocation becomes
        UNKNOWN, never DONE on incomplete evidence."""
        result = self.read_result(attempt)
        if result is None:
            return None
        frozen = request if request is not None else self._frozen_request()
        violation = result_envelope_violation(
            result, invocation_id=self.id, attempt=attempt, request=frozen
        )
        if violation is not None:
            return None
        return result

    def _frozen_request(self) -> dict[str, Any] | None:
        try:
            return (self.read_request() or {}).get("request")
        except (ValueError, OSError):
            return None

    # -- writes -----------------------------------------------------------------------------

    def write_request(self, request_text: str, request_hash: str, record: dict) -> None:
        atomic_write(self.request_path, canonical_json_bytes(record))
        request = record.get("request") or {}
        # AD-1: the prompt and the schema ride the interface as files, frozen
        # at acceptance with the request (immutable on the first attempt)
        prompt = request.get("prompt")
        if isinstance(prompt, str):
            atomic_write(self.prompt_path, prompt.encode("utf-8"))
        schema = request.get("schema")
        if isinstance(schema, dict):
            atomic_write(self.schema_path, frozen_schema_bytes(schema))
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

    def _unit_active_state(self, unit: str) -> str | None:
        return unit_active_state(unit, systemctl_bin=self.config["systemctl_command"])

    def _systemctl(self, *args: str, timeout: float = 15.0):
        return systemctl(*args, timeout=timeout, systemctl_bin=self.config["systemctl_command"])

    def ledger(self, invocation_id: str) -> Ledger:
        # AD-2: every ledger lookup goes through canonical UUID validation and
        # the containment check inside Ledger — no client-supplied ID can name
        # a directory outside the root-owned store
        return Ledger(self.store, canonical_invocation_id(invocation_id))

    def _load_ledger(self, invocation_id: str) -> dict[str, Any]:
        ledger = self.ledger(invocation_id)
        if not ledger.exists():
            raise GatewayError(404, "NOT_FOUND", f"invocation {invocation_id} was never accepted")
        return ledger.read()

    # -- API operations (each holds the gateway lock) ---------------------------------------

    def accept(self, invocation_id: str, request_text: str) -> dict[str, Any]:
        canonical_invocation_id(invocation_id)
        request_hash = sha256_hex(request_text.encode("utf-8"))
        try:
            request = json.loads(request_text)
            if not isinstance(request, dict):
                raise ValueError("not an object")
        except ValueError as exc:
            raise GatewayError(400, "BAD_REQUEST_TEXT", str(exc)) from exc
        _validate_frozen_request(request)
        # AD6-8: the deterministic probe id is RESERVED for the gateway's own
        # requalification probe — an ordinary API request must never occupy it
        # (the quarantine exception would otherwise launch it while latched)
        probe_id = self._requalify_probe_id()
        if probe_id is not None and invocation_id == probe_id:
            raise GatewayError(
                409,
                "PROBE_ID_RESERVED",
                "the requalification probe id is reserved for the gateway's own probe",
            )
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
                return {
                    "state": tomb["final_state"],
                    "attempts": tomb["attempts"],
                    "results": tomb.get("results", {}),
                    "pruned": True,
                }
            raise GatewayError(404, "NOT_FOUND", f"invocation {invocation_id} was never accepted")
        state = ledger.read()
        attempts = list(state.get("attempts", []))
        result = None
        results: dict[str, Any] = {}
        for attempt in reversed(attempts):
            number = attempt.get("attempt")
            if not isinstance(number, int):
                continue
            payload = ledger.read_result(number)
            if payload is None:
                continue
            # AD5-7: expose EVERY attempt's result — a later settlement needs
            # the historical evidence to recover observations a missed poll
            # never saw
            results[str(number)] = payload
            if result is None:
                result = payload
        body: dict[str, Any] = {
            "state": state["state"],
            "attempts": [
                {k: v for k, v in attempt.items() if k != "result"} for attempt in attempts
            ],
            "results": results,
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
                # AD-8: an inspection failure is never proof the unit is gone —
                # the intent stays CANCEL_REQUESTED and supervision retries
                try:
                    active = self._unit_active_state(unit)
                except SystemdInspectionError:
                    return {
                        "status": 202,
                        "state": "CANCEL_REQUESTED",
                        "already": already,
                        "inspection": "unavailable",
                    }
                if active in ("activating", "active", "reloading"):
                    try:
                        self._systemctl("stop", unit)  # async; the watcher confirms
                    except (OSError, subprocess.TimeoutExpired):
                        pass  # the stop is retried by supervision (intent durable)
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
        """Launch the next queued attempt if nothing is in flight. FIFO, max 1.

        AD-8: a timed-out or failed ``systemd-run`` is reconciled by the
        deterministic unit name before anything is settled — the unit may
        already exist. An uninspectable launch stays blocking (LAUNCH_INTENT,
        queue slot held) until systemd answers.

        AD5-2: a not-live unit is NOT proof the attempt never launched —
        systemd GCs finished transient units back to inactive/not-found, which
        is byte-identical to a unit that was never created. The durable result
        file decides: a valid result settles from what actually ran; without
        one, a timed-out launcher leaves UNKNOWN (non-execution cannot be
        established). Only a COMPLETED systemd-run refusal (the start request
        itself failed, nothing was created) settles ISOLATION_UNAVAILABLE
        launched=false.

        AD-7: while the isolation latch is set, queued work is never launched —
        only the requalification probe (AD5-10) may run."""
        with self.lock:
            queue = self._queued()
            if not queue:
                return False
            if self.last_isolation_violation is not None:
                # quarantined until requalified (AD-7); the probe alone may
                # run — and only the INTERNALLY CREATED, hash-bound probe
                # (AD6-8: the predictable uuid5 id authorizes nothing by
                # itself; accept refuses it, and a ledger that merely squats
                # the id without the probe marker and the exact frozen probe
                # request hash never launches under the latch)
                probe_id = self._requalify_probe_id()
                if probe_id is None or probe_id not in queue:
                    return False
                if not self._is_authorized_probe(probe_id):
                    return False
                invocation_id = probe_id
            else:
                if self._running() is not None:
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
            argv = self._launch_argv(invocation_id, attempt)
            detail = ""
            completed_refusal = False
            try:
                proc = _systemd_run_spawn(argv, timeout_s=self.config["systemd_run_timeout_s"])
                if proc.returncode != 0:
                    # systemd-run itself reported failure: a completed refusal
                    # is authoritative absence — the start request never
                    # created a unit — but only once the unit is provably not
                    # live (a live unit means it HAD started before failing)
                    detail = (proc.stderr or proc.stdout or "")[:500]
                    completed_refusal = True
                    launch = self._reconcile_ambiguous_launch(unit)
                else:
                    launch = "launched"
            except (OSError, subprocess.TimeoutExpired) as exc:
                # ambiguous: the spawn may already have created its unit — and
                # that unit may have already finished (AD5-2)
                detail = str(exc)[:500]
                completed_refusal = False
                launch = self._reconcile_ambiguous_launch(unit)
            if launch == "inspection":
                # unresolved: keep LAUNCH_INTENT, never settle, never release
                # the queue slot; supervision retries the inspection
                return True
            if launch in ("exited", "never_created"):
                # AD5-2/AD6-2: the durable result is consulted for EVERY
                # non-live classification — a not-loaded unit name is
                # byte-identical to a GC'd finished one on this systemd
                # (LoadState is not durable), so absence alone can never
                # establish non-execution
                try:
                    request = ledger.read_request()["request"]
                except (ValueError, OSError, KeyError):
                    request = None
                result = ledger.read_valid_result(attempt, request)
                if result is not None:
                    self._settle_from_result(ledger, invocation_id, attempt, result, unit)
                    return True
                if completed_refusal:
                    # a completed systemd-run refusal: the start request
                    # itself failed — nothing was created by this launch
                    # attempt — the honest no-execution evidence
                    ledger.patch_attempt(
                        attempt,
                        outcome="ISOLATION_UNAVAILABLE",
                        launched=False,
                        ended_at_ms=now_ms(),
                        detail=detail,
                    )
                    ledger.update(state="DONE", final_outcome="ISOLATION_UNAVAILABLE")
                    self.finished.add(invocation_id)
                    return True
                # a timed-out launcher whose unit is not live without a valid
                # result: UNKNOWN, never relaunch, never false absence
                ledger.update(state="UNKNOWN", final_outcome="UNKNOWN")
                ledger.patch_attempt(
                    attempt, outcome="UNKNOWN", ended_at_ms=now_ms(), detail=detail
                )
                self.finished.add(invocation_id)
                return True
            _maybe_crash(self.config, "spawn")
            # 4. RUNNING only after the unit is provably launched
            ledger.update(state="RUNNING")
            return True

    def _reconcile_ambiguous_launch(self, unit: str) -> str:
        """Classify a failed/timed-out systemd-run by its deterministic unit
        name: 'launched' (live), 'exited' (not live — created-and-finished is
        indistinguishable from never-created on this systemd, so the caller
        must consult the durable result), 'never_created' (not loaded at all)
        or 'inspection' (systemd could not be asked — stay blocking)."""
        try:
            active = self._unit_active_state(unit)
        except SystemdInspectionError:
            return "inspection"
        if active in ("activating", "active", "reloading", "deactivating"):
            return "launched"
        if active is None:
            return "never_created"
        return "exited"  # inactive / failed: the unit name is loaded or was seen

    def _settle_from_result(
        self,
        ledger: Ledger,
        invocation_id: str,
        attempt: int,
        result: dict[str, Any],
        unit: str,
    ) -> None:
        """Settle a not-live unit from its valid durable result (§4.3 step 5:
        classify by the explicit outcome first). Shared by supervision,
        restart recovery and the pump's ambiguous-launch reconciliation."""
        outcome = result.get("outcome")
        ledger.patch_attempt(
            attempt,
            outcome=outcome,
            launched=result.get("launched"),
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
            self._latch_isolation(invocation_id, attempt, result)
        self.finished.add(invocation_id)
        self._maybe_complete_requalify(invocation_id, attempt, result)
        self._systemctl("reset-failed", unit, timeout=5)

    def _launch_argv(self, invocation_id: str, attempt: int) -> list[str]:
        ledger = self.ledger(invocation_id)
        request = ledger.read_request()["request"]
        deadline_s = int(request["deadline_s"])
        runtime_max_sec = self.config.get("runtime_max_sec") or (deadline_s + 60)
        result_path = str(ledger.result_path(attempt).absolute())
        readwrite = list(
            dict.fromkeys([*self.config["readwrite_paths"], str(self.store.absolute())])
        )
        argv = [
            self.config["systemd_run_command"],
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
        # the pinned interpreter + ai_route.py dramabox-llm, then the complete
        # frozen request through the machine-result interface (AD-1): the
        # positional prompt file and every flag the real CLI validates
        argv.extend(self.config["ai_route_command"])
        argv.append(str(ledger.prompt_path.absolute()))
        argv.extend(
            [
                "--model",
                str(request["model"]),
                "--max-budget-microusd",
                str(int(request["max_budget_microusd"])),
                "--deadline-s",
                str(deadline_s),
                "--invocation-id",
                invocation_id,
                "--attempt",
                str(attempt),
                "--result-json",
                result_path,
            ]
        )
        if isinstance(request.get("schema"), dict):
            argv.extend(["--schema-file", str(ledger.schema_path.absolute())])
        return argv

    def supervise_once(self) -> None:
        """One supervision pass: settle the in-flight attempt when its unit exited.

        AD-8: a failed unit inspection skips the pass (an inspection failure is
        never proof the unit is gone); AD-9: only a fully valid result settles
        DONE — an invalid envelope is indistinguishable from an absent one."""
        with self.lock:
            running = self._running()
            if running is None:
                return
            invocation_id = running["invocation_id"]
            ledger = self.ledger(invocation_id)
            state = ledger.read()
            attempt = state["attempts"][-1]["attempt"]
            unit = state.get("unit") or self.unit_name(invocation_id, attempt)
            try:
                active = self._unit_active_state(unit)
            except SystemdInspectionError:
                return  # unresolved: retry the next pass, settle nothing
            if active in ("activating", "active", "reloading", "deactivating"):
                if state["state"] == "CANCEL_REQUESTED" and active != "deactivating":
                    # recovery rule: re-issue the stop and verify (idempotent)
                    self._systemctl("stop", unit)
                return
            # absent / inactive / failed: the unit is gone — the result file decides
            try:
                request = ledger.read_request()["request"]
            except (ValueError, OSError, KeyError):
                request = None
            result = ledger.read_valid_result(attempt, request)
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
                        result_sha256=sha256_hex((ledger.result_path(attempt)).read_bytes()),
                    )
                self._settle_cancelled(ledger, state)
                self._systemctl("reset-failed", unit, timeout=5)
                return
            if result is None:
                # no valid durable result: the launch outcome is ambiguous, never relaunch
                ledger.update(state="UNKNOWN", final_outcome="UNKNOWN")
                ledger.patch_attempt(attempt, outcome="UNKNOWN", ended_at_ms=now_ms())
                self.finished.add(invocation_id)
                self._systemctl("reset-failed", unit, timeout=5)
                return
            self._settle_from_result(ledger, invocation_id, attempt, result, unit)

    # -- restart recovery (§4.3) + the isolation latch (AD-7) ---------------------------------

    @property
    def isolation_latch_path(self) -> Path:
        return self.store / "isolation_latch.json"

    def _latch_isolation(self, invocation_id: str, attempt: int, result: dict[str, Any]) -> None:
        """AD-7: a real ISOLATION_VIOLATION latches health red DURABLY, bound
        to the frozen request's qualification identity, until the role is
        requalified (POST /v1/requalify with the configured expected identity)."""
        try:
            request = self.ledger(invocation_id).read_request()["request"]
        except (ValueError, OSError, KeyError):
            request = {}
        self.last_isolation_violation = {
            "invocation_id": invocation_id,
            "attempt": attempt,
            "ended_at_ms": result.get("ended_at_ms"),
            "policy_identity": (request or {}).get("policy_identity"),
            "latched_at_ms": now_ms(),
        }
        try:
            atomic_write(
                self.isolation_latch_path, canonical_json_bytes(self.last_isolation_violation)
            )
        except OSError:
            pass  # the in-memory latch still holds for this process

    def _restore_isolation_latch(self) -> None:
        """Restore the persisted quarantine BEFORE serving (AD-7): a restart
        must not clear red health without requalification. Settled DONE records
        that carry an ISOLATION_VIOLATION latch too (the pre-latch crash case).

        AD5-10: a VERIFIED requalification receipt that covers a violation's
        epoch is honored — the restart does not relatch a violation
        requalification already proved away.

        AD6-9: EVERY applicable violation is inspected — the durable latch
        file AND every settled ledger — and the receipt must cover them ALL;
        recovery returns only when nothing uncovered remains, latching the
        NEWEST uncovered violation otherwise (round 2 stopped at the first
        violation it met, so a covered OLDER violation masked a newer one)."""
        candidates: list[dict[str, Any]] = []
        latch = self.isolation_latch_path
        if latch.is_file():
            try:
                record = json.loads(latch.read_bytes())
                if isinstance(record, dict) and record.get("invocation_id"):
                    candidates.append(record)
            except (ValueError, OSError):
                pass
        for invocation_id in self._all_invocations():
            state = self.ledger(invocation_id).read()
            for attempt in reversed(state.get("attempts", [])):
                if attempt.get("outcome") == "ISOLATION_VIOLATION":
                    candidates.append(
                        {
                            "invocation_id": invocation_id,
                            "attempt": attempt.get("attempt"),
                            "ended_at_ms": attempt.get("ended_at_ms"),
                            "policy_identity": None,
                            "latched_at_ms": now_ms(),
                            "recovered_from_ledger": True,
                        }
                    )
        if not candidates:
            return
        uncovered = [v for v in candidates if not self._receipt_covers(v)]
        if not uncovered:
            # every violation is receipt-covered: red health clears for this
            # process (the durable latch file stays until the next successful
            # probe rewrites it, and every restart re-verifies the same way)
            self.last_isolation_violation = None
            return
        self.last_isolation_violation = max(uncovered, key=self._violation_epoch)

    # -- verified requalification (AD5-10) --------------------------------------------------

    @property
    def qualification_receipt_path(self) -> Path:
        return self.store / "qualification_receipt.json"

    @staticmethod
    def _violation_epoch(latch: dict[str, Any]) -> int:
        """The violation's epoch: when the violating attempt ended (fallback:
        when it was latched). A receipt covers a violation iff it was verified
        at or after this moment."""
        for key in ("ended_at_ms", "latched_at_ms"):
            value = (latch or {}).get(key)
            if isinstance(value, int) and value > 0:
                return value
        return 0

    def _requalify_probe_id(self) -> str | None:
        """The deterministic requalification-probe invocation id for the
        configured identity (None when the gateway has no expected identity)."""
        expected = self.config.get("expected_policy_identity")
        if not expected:
            return None
        return str(uuid.uuid5(uuid.NAMESPACE_URL, f"dramabox-llm-gateway/requalify/{expected}"))

    def _probe_request(self) -> dict[str, Any]:
        """The frozen probe request: a real dramabox-llm call through the
        production launch path, bound to the expected identity."""
        expected = self.config["expected_policy_identity"]
        return {
            "model": self.config.get("requalify_model") or "sonnet",
            "profile": "dramabox-llm",
            "prompt": (
                "dramabox-llm requalification probe: reply with one short line "
                "of structured output proving the role is qualified"
            ),
            "schema": {
                "type": "object",
                "required": ["line"],
                "properties": {"line": {"type": "string"}},
                "additionalProperties": False,
            },
            "max_budget_microusd": REQUALIFY_PROBE_BUDGET_MICROUSD,
            "deadline_s": 60,
            "policy_identity": expected,
            # the shim's scenario field (the real CLI never sees request.json;
            # --requalify-scenario is a test seam with production default "ok")
            "scenario": self.config.get("requalify_scenario") or "ok",
        }

    @staticmethod
    def _request_artifacts_intact(ledger: Ledger, request: dict[str, Any]) -> bool:
        """AD9-1: the artifacts a launch actually consumes — prompt.txt and
        schema.json — carry exactly the bytes the freeze of ``request`` writes.
        A hash-perfect request.json beside foreign prompt bytes is NOT a
        complete freeze: the launch reads the files, not the record, so
        completeness is re-derived from the file bytes themselves (missing or
        unreadable files are incomplete evidence, never a pass)."""
        prompt = request.get("prompt")
        if isinstance(prompt, str):
            try:
                if ledger.prompt_path.read_bytes() != prompt.encode("utf-8"):
                    return False
            except OSError:
                return False
        schema = request.get("schema")
        if isinstance(schema, dict):
            try:
                if ledger.schema_path.read_bytes() != frozen_schema_bytes(schema):
                    return False
            except OSError:
                return False
        return True

    def _probe_freeze_intact(
        self, ledger: Ledger, probe_request: dict[str, Any], request_hash: str
    ) -> bool:
        """AD9-1: the probe's freeze is complete on disk iff request.json is
        the record of EXACTLY ``probe_request`` (hash-bound) and the artifact
        files match what that request freezes. Repair completeness is
        re-derived from the artifacts themselves on every re-arm — an
        interrupt between the replacement writes can never leave a restart
        binding and launching on partial evidence."""
        try:
            record = ledger.read_request()
        except (ValueError, OSError):
            return False
        if not isinstance(record, dict):
            return False
        if record.get("request") != probe_request or record.get("request_hash") != request_hash:
            return False
        return self._request_artifacts_intact(ledger, probe_request)

    def _is_authorized_probe(self, invocation_id: str) -> bool:
        """AD6-8/AD7-4: the quarantine exception is granted ONLY to the probe
        the gateway itself created: the internal ``requalify_probe`` marker AND
        the state-bound frozen request hash (``probe_request_hash``, a key only
        ``_ensure_requalify_probe`` writes at freeze/re-freeze) AND the request
        record hashing its own content AND (AD9-1) the prompt/schema files
        carrying exactly what that frozen request freezes — the launch consumes
        the FILES, so a hash-perfect record beside foreign file bytes
        authorizes nothing. Authorization binds to the FROZEN request, never
        the current configuration — a ``--requalify-model`` change while a
        genuine probe is queued leaves it launchable (AD7-4: round 3 compared
        against the current ``_probe_request()`` and stranded the queued probe
        ACCEPTED); the next re-arm re-freezes under the new configuration. A
        ledger that merely squats the predictable uuid5 id — or doctors its
        marker, or rewrites the request files — authorizes nothing."""
        try:
            ledger = self.ledger(invocation_id)
            state = ledger.read()
            if state.get("requalify_probe") is not True:
                return False
            if state.get("probe_request_hash") is None:
                return False
            record = ledger.read_request()
            request_hash = record.get("request_hash")
            if request_hash != state["probe_request_hash"]:
                return False
            if request_hash != sha256_hex(canonical_json_bytes(record.get("request"))):
                return False
            request = record.get("request")
            return isinstance(request, dict) and self._request_artifacts_intact(ledger, request)
        except (ValueError, OSError, KeyError):
            return False

    def _ensure_requalify_probe(self) -> dict[str, Any]:
        """Create (or extend) the probe invocation and queue it: a fresh probe
        on first use, a new attempt when the previous probe attempt settled.
        AD6-8: a re-arm RE-FREEZES the probe request when it changed (a
        ``--requalify-model``/``--requalify-scenario`` change between runs), so
        the hash-bound launch authorization always matches what would run.
        AD7-4: every freeze/re-freeze also binds the state's
        ``probe_request_hash`` (a key ONLY this internal path writes), so
        authorization survives a configuration change while the probe is
        queued — it binds to the frozen bytes, not the current configuration.
        AD8-2: a probe ledger queued by a pre-binding build (fix3) carries the
        marker but no state binding — HEAD refuses to launch it and, never
        settling, it was never re-armed: requalification stranded ACCEPTED with
        every pump returning false. A NEVER-LAUNCHED (ACCEPTED) probe ledger
        that fails authorization is repaired by cancel/rearm: the stranded
        attempt settles CANCELLED (ACCEPTED never entered LAUNCH_INTENT, so no
        unit exists for it) and the re-arm that follows re-freezes the request
        from the CURRENT configuration, so the armed attempt's bytes are
        internally written and bound by construction. Launched ledgers
        (LAUNCH_INTENT/RUNNING/CANCEL_REQUESTED) are never touched here —
        recovery settles them and the next re-arm binds. A ledger WITHOUT the
        internal marker is not a probe ledger: it is left exactly as it is
        (rejection preserved, never cancelled, never rearmed).
        AD9-1: the repair's completeness is DURABLE and re-derivable — the
        re-freeze runs unless the artifacts on disk are provably the freeze of
        the current probe request (record AND prompt.txt AND schema.json), so
        an interrupt between the replacement writes makes the restart RE-ENTER
        the re-freeze (all of it) instead of skipping the remaining
        replacements on a matching state hash; a partial freeze can never bind
        or launch."""
        invocation_id = self._requalify_probe_id()
        ledger = self.ledger(invocation_id)
        probe_request = self._probe_request()
        request_text = json.dumps(
            probe_request, ensure_ascii=False, sort_keys=True, separators=(",", ":")
        )
        request_hash = sha256_hex(request_text.encode("utf-8"))
        if not ledger.exists():
            record = {
                "invocation_id": invocation_id,
                "request_hash": request_hash,
                "request": probe_request,
                "accepted_at_ms": now_ms(),
            }
            ledger.write_request(request_text, request_hash, record)
            ledger.update(requalify_probe=True, probe_request_hash=request_hash)
            return {"invocation_id": invocation_id, "state": "ACCEPTED", "attempt": 1}
        state = ledger.read()
        # AD8-2: repair a stranded legacy probe — cancel its never-launched
        # attempt and let the re-arm below freeze FRESH, internally written
        # bytes (the unconditional re-freeze) with the binding
        repaired = False
        if (
            state["state"] == "ACCEPTED"
            and state.get("requalify_probe") is True
            and not self._is_authorized_probe(invocation_id)
        ):
            number = (state.get("attempts") or [{"attempt": 1}])[-1]["attempt"]
            ledger.patch_attempt(number, outcome="CANCELLED", ended_at_ms=now_ms())
            ledger.update(state="CANCELLED")
            self.finished.add(invocation_id)
            repaired = True
            state = ledger.read()
        if state["state"] in TERMINAL_STATES:
            if (
                repaired
                or state.get("request_hash") != request_hash
                or not self._probe_freeze_intact(ledger, probe_request, request_hash)
            ):
                # the probe configuration changed (AD6-8), or the repair needs
                # internally written bytes (AD8-2 — a tampered legacy request
                # file must never ride the repair into a launch), or the
                # freeze on disk is not PROVABLY complete (AD9-1 — the state
                # hash matching is not enough: an interrupted re-freeze leaves
                # request.json replaced but prompt.txt/schema.json stale, and
                # the restart must resume the replacement, never skip it):
                # re-freeze at RE-ARM time — the request files and the state's
                # hash — without resetting the attempt history; an in-flight
                # probe always keeps the request it was launched with
                record = {
                    "invocation_id": invocation_id,
                    "request_hash": request_hash,
                    "request": probe_request,
                    "accepted_at_ms": now_ms(),
                }
                atomic_write(ledger.request_path, canonical_json_bytes(record))
                prompt = probe_request.get("prompt")
                if isinstance(prompt, str):
                    atomic_write(ledger.prompt_path, prompt.encode("utf-8"))
                schema = probe_request.get("schema")
                if isinstance(schema, dict):
                    atomic_write(ledger.schema_path, frozen_schema_bytes(schema))
                ledger.update(
                    request_hash=request_hash,
                    requalify_probe=True,
                    probe_request_hash=request_hash,
                )
                state = ledger.read()
            number = (state.get("attempts") or [{"attempt": 1}])[-1]["attempt"] + 1
            ledger.append_attempt({"attempt": number, "created_at_ms": now_ms()})
            # AD7-4: (re)bind the state hash at every re-arm — identical when
            # the configuration never changed, the new freeze's hash after a
            # re-freeze, and a self-heal for a ledger frozen before the binding
            # existed (an in-flight probe is never touched here)
            ledger.update(
                state="ACCEPTED",
                cancel_requested_at_ms=None,
                requalify_probe=True,
                probe_request_hash=request_hash,
            )
            self.finished.discard(invocation_id)
            return {"invocation_id": invocation_id, "state": "ACCEPTED", "attempt": number}
        return {
            "invocation_id": invocation_id,
            "state": state["state"],
            "attempt": (state.get("attempts") or [{"attempt": 1}])[-1]["attempt"],
        }

    def _maybe_complete_requalify(
        self, invocation_id: str, attempt: int, result: dict[str, Any]
    ) -> None:
        """AD5-10: a probe attempt that settled SUCCEEDED — validated by the
        settlement reader, its identity bound to the frozen request's (both
        checked before any settlement) — writes the durable qualification
        receipt and clears a latch it covers. Any other outcome keeps the
        quarantine. AD6-10: a receipt that cannot be PERSISTED clears nothing
        — the durable write is a precondition of clearance, so the quarantine
        survives a failed write instead of being cleared on evidence that a
        restart cannot see."""
        if invocation_id != self._requalify_probe_id():
            return
        # AD7-3: the deterministic uuid5 authorizes nothing by itself — only
        # the internally created, hash-bound probe's pass writes a receipt. An
        # ordinary ledger squatting the probe id (a pre-reservation squatter,
        # however it got there) settles like any other invocation and NEVER
        # qualifies the identity — through every settlement path, recovery
        # included, which funnels through here.
        if not self._is_authorized_probe(invocation_id):
            return
        expected = self.config.get("expected_policy_identity")
        if not expected or result.get("outcome") != "SUCCEEDED":
            return
        if result.get("policy_identity") != expected:
            return  # not an identity-bound pass: never a qualification
        receipt = {
            "schema": "dramabox-llm.requalification/1",
            "policy_identity": expected,
            "verified_at_ms": now_ms(),
            "probe_invocation_id": invocation_id,
            "attempt": attempt,
            "outcome": "SUCCEEDED",
        }
        try:
            atomic_write(self.qualification_receipt_path, canonical_json_bytes(receipt))
        except OSError:
            # AD6-10: no durable receipt, no clearance — the quarantine RETAINS
            # (in memory and on disk) until a write succeeds; a clearance the
            # process cannot prove after a restart would be false evidence
            return
        if (
            self.last_isolation_violation is not None
            and self._violation_epoch(self.last_isolation_violation) <= receipt["verified_at_ms"]
        ):
            self.last_isolation_violation = None
            try:
                self.isolation_latch_path.unlink(missing_ok=True)
            except OSError:
                pass

    def _receipt_covers(self, violation: dict[str, Any]) -> bool:
        """A durable, verified, identity-bound receipt covers a violation iff
        it was verified at or after the violation's epoch (AD5-10/AD6-9)."""
        expected = self.config.get("expected_policy_identity")
        if not expected:
            return False
        try:
            receipt = json.loads(self.qualification_receipt_path.read_bytes())
        except (OSError, ValueError):
            return False
        if not isinstance(receipt, dict) or receipt.get("outcome") != "SUCCEEDED":
            return False
        if receipt.get("policy_identity") != expected:
            return False
        verified = receipt.get("verified_at_ms")
        return isinstance(verified, int) and verified >= self._violation_epoch(violation)

    def requalify(self, policy_identity: str) -> dict[str, Any]:
        """AD5-10: requalification requires a VERIFIED pass, not the configured
        identity (which health advertises). Only the configured expected
        identity may start a probe; the probe is a real invocation through the
        production launch path, and only its validated, identity-bound
        SUCCEEDED result writes the durable receipt that clears the latch —
        a receipt a restart honors instead of relatching."""
        expected = self.config.get("expected_policy_identity")
        if not expected or policy_identity != expected:
            raise GatewayError(
                409,
                "REQUALIFICATION_REFUSED",
                "requalification requires the service's expected policy identity",
            )
        with self.lock:
            if self.last_isolation_violation is None:
                return {"status": 202, "requalified": True, "already": True}
            probe_state = self._ensure_requalify_probe()
            return {
                "status": 202,
                "requalified": False,
                "probe": probe_state,
            }

    def recover(self) -> None:
        with self.lock:
            self._restore_isolation_latch()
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
        try:
            active = self._unit_active_state(unit)
        except SystemdInspectionError:
            # AD-8: unresolved — health red, never relaunch, retry next scan
            self.recovery_unresolved.add(invocation_id)
            return
        if active == "deactivating":
            # bounded wait, then the rows below; still stopping at the bound is
            # unresolved (health red) and never relaunches (A0S-5)
            deadline = time.monotonic() + (self.config["timeout_stop_sec"] + 5)
            while time.monotonic() < deadline:
                time.sleep(2)
                try:
                    active = self._unit_active_state(unit)
                except SystemdInspectionError:
                    self.recovery_unresolved.add(invocation_id)
                    return
                if active != "deactivating":
                    break
            if active == "deactivating":
                self.recovery_unresolved.add(invocation_id)
                return
        if active in ("activating", "active", "reloading"):
            if current == "CANCEL_REQUESTED":
                self._systemctl("stop", unit)  # re-issue; the watcher confirms
            elif current != "RUNNING":
                # re-attach; an identical observation is a no-op (never regress RUNNING)
                ledger.update(state="RUNNING")
            return
        # absent / inactive / failed
        try:
            request = ledger.read_request()["request"]
        except (ValueError, OSError, KeyError):
            request = None
        result = ledger.read_valid_result(attempt, request)
        if current == "CANCEL_REQUESTED":
            if result is not None:
                ledger.patch_attempt(
                    attempt,
                    outcome=result.get("outcome"),
                    launched=result.get("launched"),
                    ended_at_ms=result.get("ended_at_ms"),
                )
            self._settle_cancelled(ledger, state)
            self._systemctl("reset-failed", unit, timeout=5)
            return
        if result is not None:
            self._settle_from_result(ledger, invocation_id, attempt, result, unit)
            return
        ledger.update(state="UNKNOWN", final_outcome="UNKNOWN")
        ledger.patch_attempt(attempt, outcome="UNKNOWN", ended_at_ms=now_ms())
        self.finished.add(invocation_id)
        self._systemctl("reset-failed", unit, timeout=5)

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
                    # AD5-7: the historical results survive pruning (status
                    # exposes them from the tombstone)
                    "results": {
                        str(a.get("attempt")): payload
                        for a in reversed(state.get("attempts", []))
                        if isinstance(a.get("attempt"), int)
                        and (
                            payload := self.ledger(state["invocation_id"]).read_result(a["attempt"])
                        )
                        is not None
                    },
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
                if self.path == "/v1/requalify":
                    body = json.loads(self._body() or b"{}")
                    identity = body.get("policy_identity")
                    if not isinstance(identity, str) or not identity:
                        self._reply(
                            400, {"error": "BAD_IDENTITY", "detail": "policy_identity is required"}
                        )
                        return
                    self._guard(lambda: gateway.requalify(identity))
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
    parser.add_argument(
        "--requalify-model",
        default="sonnet",
        help="the model the AD5-10 requalification probe launches with",
    )
    parser.add_argument(
        "--requalify-scenario",
        default="ok",
        help="the probe request's scenario field (test seam; the real CLI never reads it)",
    )
    parser.add_argument("--poll-interval-ms", type=int, default=500)
    parser.add_argument("--retention-days", type=int, default=30)
    parser.add_argument("--tombstone-days", type=int, default=400)
    parser.add_argument("--verbose", action="store_true")
    parser.add_argument(
        "--timeout-stop-sec",
        type=int,
        default=TIMEOUT_STOP_SEC,
        help="unit TimeoutStopSec (test seam; production default 10)",
    )
    parser.add_argument(
        "--runtime-max-sec",
        type=int,
        default=None,
        help="override RuntimeMaxSec (test seam; production default is deadline_s + 60)",
    )
    parser.add_argument("--socket-dir-mode", default="0750")
    parser.add_argument("--socket-dir-gid", type=int, default=64010)
    parser.add_argument("--socket-mode", default="0660")
    parser.add_argument(
        "--systemd-run-command",
        default="/usr/bin/systemd-run",
        help="the systemd-run binary (test seam: a wrapper may slow or fail it; AD-8)",
    )
    parser.add_argument(
        "--systemctl-command",
        default="/usr/bin/systemctl",
        help="the systemctl binary (test seam: a wrapper may fail inspections; AD-8)",
    )
    parser.add_argument(
        "--systemd-run-timeout-s",
        type=float,
        default=30.0,
        help="how long to wait for systemd-run before treating the launch as ambiguous (AD-8)",
    )
    parser.add_argument(
        "--crash-after",
        choices=CRASH_AFTER_CHOICES,
        default=None,
        help="die hard at a §4.3 ledger boundary (A0-8 crash proofs; tests only)",
    )
    parser.add_argument(
        "--once",
        action="store_true",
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
        "requalify_model": args.requalify_model,
        "requalify_scenario": args.requalify_scenario,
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
        "systemd_run_command": args.systemd_run_command,
        "systemctl_command": args.systemctl_command,
        "systemd_run_timeout_s": args.systemd_run_timeout_s,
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

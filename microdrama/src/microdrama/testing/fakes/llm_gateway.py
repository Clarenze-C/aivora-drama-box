"""The fake LLM gateway client (A0 spec §5.8): an in-process, scriptable stand-in
for ``LlmGatewayClient`` used by the step/reconciler/cancellation tests. It never
opens a socket and never leaves the process.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any

from microdrama.llm.gateway_client import GatewayApiError, GatewayTransportError


@dataclass
class FakeGatewayRecord:
    """One scripted invocation: its current state and result payload.

    AD5-7: ``results`` mirrors the gateway's per-attempt result exposure (keyed
    by attempt number as strings); the mirror harvests quota observations from
    every entry a settlement did not itself carry."""

    invocation_id: str
    state: str = "ACCEPTED"
    result: dict[str, Any] = field(default_factory=dict)
    attempts: list[dict[str, Any]] = field(
        default_factory=lambda: [{"attempt": 1, "launched": False}]
    )
    request_text: str | None = None
    results: dict[str, dict[str, Any]] = field(default_factory=dict)


class FakeLlmGatewayClient:
    """Implements the ``LlmGatewayClient`` surface with scripted state.

    Scripting: ``client.script[invocation_id]`` holds the record; tests mutate it
    (``record.state = "DONE"; record.result = {...}``) between claims. Transport
    behaviour is scripted globally: set ``client.down = "connect"`` (connect-level
    failures, provably not sent), ``"after_send"`` (failures after the request may
    have been sent) or ``None`` (healthy, the default). ``calls`` records every
    call for assertions.
    """

    def __init__(self, *, policy_identity: str = "fake-identity") -> None:
        self.script: dict[str, FakeGatewayRecord] = {}
        self.down: str | None = None
        self.policy_identity = policy_identity
        self.calls: list[tuple[str, str]] = []
        self.cancels: list[str] = []
        self.health_ok: bool = True

    # -- helpers for tests ------------------------------------------------------------------

    def script_invocation(
        self, invocation_id: str, state: str = "ACCEPTED", result: dict[str, Any] | None = None
    ) -> FakeGatewayRecord:
        record = FakeGatewayRecord(invocation_id=invocation_id, state=state, result=result or {})
        self.script[invocation_id] = record
        self._fold_current_result(record)
        return record

    @staticmethod
    def _fold_current_result(record: FakeGatewayRecord) -> None:
        """Durable-result fidelity (AD7-2): the real gateway builds ``results``
        from the per-attempt result FILES on disk — once a result exists it is
        exposed under ``results`` in EVERY later status/accept body, and a
        rewritten file is exposed with its new content. A scripted
        ``record.result`` naming an attempt is that attempt's file, so it folds
        into ``record.results`` durably at every exposure; without the fold the
        fake's bodies lose per-attempt evidence the real gateway always
        carries."""
        result = record.result
        if not isinstance(result, dict) or not result:
            return
        attempt = result.get("attempt")
        if isinstance(attempt, int) and not isinstance(attempt, bool) and attempt >= 1:
            record.results[str(attempt)] = dict(result)
        return record

    @staticmethod
    def succeeded_result(
        invocation_id: str, output: dict[str, Any], *, attempt: int = 1
    ) -> dict[str, Any]:
        text = json.dumps(output, sort_keys=True, separators=(",", ":"))
        import hashlib

        return {
            "schema": "ai-route.result/3",
            "invocation_id": invocation_id,
            "attempt": attempt,
            "launched": True,
            "outcome": "SUCCEEDED",
            "structured_output_text": text,
            "structured_output_sha256": hashlib.sha256(text.encode()).hexdigest(),
            "model_usage": {"claude-sonnet": {"input": 100, "output": 50}},
            "cost_estimate_microusd": 1250,
            "policy_identity": "fake-identity",
            "cli_version": "2.1.322",
            "started_at_ms": 1,
            "ended_at_ms": 2,
        }

    def _transport(self, what: str) -> None:
        if self.down == "connect":
            raise GatewayTransportError(f"fake gateway down ({what})", not_sent=True)
        if self.down == "after_send":
            raise GatewayTransportError(f"fake gateway failed after send ({what})", not_sent=False)

    # -- LlmGatewayClient surface -----------------------------------------------------------

    def accept(self, invocation_id: str, request_text: str) -> dict[str, Any]:
        self.calls.append(("accept", invocation_id))
        self._transport("accept")
        record = self.script.get(invocation_id)
        if record is None:
            record = self.script_invocation(invocation_id)
        self._fold_current_result(record)
        if record.request_text is None:
            record.request_text = request_text
        elif record.request_text != request_text:
            raise GatewayApiError(409, "REQUEST_HASH_CONFLICT")
        # the real gateway's accept returns the full current record on a
        # replay (state/attempts/result/results) — the readmit path mirrors
        # the refusal settlement from it (AD5-7)
        body: dict[str, Any] = {
            "status": 202,
            "state": record.state,
            "attempts": list(record.attempts),
            "results": dict(record.results),
        }
        if record.result:
            body["result"] = dict(record.result)
        return body

    def readmit(self, invocation_id: str, expected_prior_attempt: int) -> dict[str, Any]:
        self.calls.append(("readmit", invocation_id))
        self._transport("readmit")
        record = self.script.get(invocation_id)
        if record is None:
            raise GatewayApiError(404, "NOT_FOUND")
        latest = record.attempts[-1]["attempt"] if record.attempts else 0
        if latest == expected_prior_attempt + 1:
            return {"status": 202, "state": record.state, "attempt": latest, "replay": True}
        if latest != expected_prior_attempt:
            raise GatewayApiError(409, "READMIT_MISMATCH")
        number = expected_prior_attempt + 1
        record.attempts.append({"attempt": number, "launched": True})
        record.state = "ACCEPTED"
        return {"status": 202, "state": "ACCEPTED", "attempt": number, "replay": False}

    def get_status(self, invocation_id: str) -> dict[str, Any] | None:
        self.calls.append(("get", invocation_id))
        self._transport("get")
        record = self.script.get(invocation_id)
        if record is None:
            return None
        self._fold_current_result(record)
        body: dict[str, Any] = {
            "state": record.state,
            "attempts": list(record.attempts),
            "results": dict(record.results),
        }
        if record.result:
            body["result"] = dict(record.result)
        return body

    def cancel(self, invocation_id: str) -> dict[str, Any]:
        self.calls.append(("cancel", invocation_id))
        self._transport("cancel")
        self.cancels.append(invocation_id)
        record = self.script.get(invocation_id)
        if record is None:
            raise GatewayApiError(404, "NOT_FOUND")
        if record.state in ("DONE", "REFUSED", "CANCELLED", "UNKNOWN"):
            return {"status": 202, "state": record.state, "already": True}
        record.state = "CANCELLED"
        return {"status": 202, "state": "CANCELLED", "already": False}

    def health(self) -> dict[str, Any]:
        self.calls.append(("health", ""))
        self._transport("health")
        return {
            "ok": self.health_ok and self.down is None,
            "self_check": {"store_writable": True, "systemd_available": True},
            "policy_identity": {"expected": self.policy_identity},
            "quota_readable": True,
            "queue_depth": 0,
            "running": None,
            "recovery_unresolved": [],
            "last_isolation_violation": None,
        }


class StaticLlmGatewayHealth:
    """A health-only fake for the composition-gate tests (§5.7)."""

    def __init__(self, *, ok: bool = True, policy_identity: str = "fake-identity") -> None:
        self.ok = ok
        self.policy_identity = policy_identity

    def health(self) -> dict[str, Any]:
        if not self.ok:
            raise GatewayTransportError("static fake down", not_sent=True)
        return {"ok": True, "policy_identity": {"expected": self.policy_identity}}


__all__ = ["FakeGatewayRecord", "FakeLlmGatewayClient", "StaticLlmGatewayHealth"]

"""The shared frozen-result validation (A0-D fix1 AD-9).

One implementation of the result-envelope, integrity and frozen-schema rules
for the Drama Box side — used by normal adoption (``LlmStep``), recovery (the
auto-reconciler) and cancellation adoption (``cancel_outbox``). The host
gateway enforces the same rules through its stdlib twin
(``deployment/llm-gateway/gateway.py:result_envelope_violation``) because it
runs under the pinned system interpreter with no package imports (§4.1);
``tests/unit/llm/test_llm_result_validation.py`` cross-checks that the two
agree verdict-for-verdict on a shared corpus.

Rules (mirror of §3.5 and the gateway's reader):

- envelope: the ``ai-route.result/3`` marker, the invocation id and attempt
  this result claims, and a known outcome;
- integrity (SUCCEEDED): ``structured_output_sha256`` must cover
  ``structured_output_text`` byte-exactly, and the text must be a JSON object;
- identity (AD-1): a result that claims a policy identity is bound to the
  frozen request's expected identity;
- frozen schema (SUCCEEDED): the parsed output validates against the frozen
  call's JSON schema — the structural subset (``type``/``required``/
  ``properties``) that both sides implement; the CLI's full JSON Schema
  enforcement stays authoritative at execution time.
"""

from __future__ import annotations

import hashlib
import json
from typing import Any

RESULT_SCHEMA = "ai-route.result/3"

#: §3.5 outcome vocabulary; anything else is an invalid envelope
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


def subset_schema_violation(value: Any, schema: dict[str, Any]) -> str | None:
    """The structural subset both sides implement (type/required/properties).
    Unsupported keywords are ignored; the CLI's full JSON Schema enforcement
    stays authoritative at execution time."""
    if not isinstance(schema, dict):
        return None
    expected = schema.get("type")
    if isinstance(expected, str):
        ok = {
            "object": isinstance(value, dict),
            "array": isinstance(value, list),
            "string": isinstance(value, str),
            "boolean": isinstance(value, bool),
            "null": value is None,
            "integer": isinstance(value, int) and not isinstance(value, bool),
            "number": isinstance(value, (int, float)) and not isinstance(value, bool),
        }.get(expected, True)
        if not ok:
            return f"type {expected} expected"
    for key in schema.get("required") or []:
        if not isinstance(value, dict) or key not in value:
            return f"required property {key!r} missing"
    properties = schema.get("properties")
    if isinstance(properties, dict) and isinstance(value, dict):
        for key, subschema in properties.items():
            if key in value:
                reason = subset_schema_violation(value[key], subschema)
                if reason is not None:
                    return f"{key}: {reason}"
    return None


def validate_gateway_result(
    result: Any,
    *,
    invocation_id: str,
    attempt: int,
    schema_text: str | None = None,
    expected_policy_identity: str | None = None,
) -> str | None:
    """None when the result is adoptable; a reason string when it is not."""
    if not isinstance(result, dict):
        return "the result is not an object"
    if result.get("schema") != RESULT_SCHEMA:
        return "not an ai-route.result/3 envelope"
    if result.get("invocation_id") != invocation_id or result.get("attempt") != attempt:
        return "the envelope names a different invocation or attempt"
    outcome = result.get("outcome")
    if not isinstance(outcome, str) or outcome not in RESULT_OUTCOMES:
        return f"unknown outcome {outcome!r}"
    claimed_identity = result.get("policy_identity")
    if (
        isinstance(expected_policy_identity, str)
        and expected_policy_identity
        and isinstance(claimed_identity, str)
        and claimed_identity
        and claimed_identity != expected_policy_identity
    ):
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
    if schema_text:
        try:
            schema = json.loads(schema_text)
        except ValueError:
            return "the frozen schema text is not JSON"
        reason = subset_schema_violation(parsed, schema)
        if reason is not None:
            return f"the structured output violates the frozen schema: {reason}"
    return None


__all__ = ["RESULT_OUTCOMES", "RESULT_SCHEMA", "subset_schema_violation", "validate_gateway_result"]

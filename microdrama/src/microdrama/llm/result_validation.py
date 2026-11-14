"""The shared frozen-result validation (A0-D fix1 AD-9, fix2 AD5-3).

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
- identity (AD-1, outcome-aware): a result that claims a policy identity is
  bound to the frozen request's expected identity, whatever the outcome;
- frozen schema (SUCCEEDED): the parsed output validates against the frozen
  call's JSON schema — the ENFORCED vocabulary below. A schema using any
  constraint keyword outside the vocabulary cannot validate (the gateway
  refuses it at accept); an unenforced constraint is not a check (AD5-3).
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

#: AD5-3: the schema vocabulary both sides ENFORCE. The gateway refuses a
#: frozen schema using any other constraint keyword at accept, and both
#: readers refuse to validate against one: silently ignoring a constraint
#: (round 1's ``confidence: 2`` against ``maximum: 1``) is not validation.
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


__all__ = [
    "ANNOTATION_SCHEMA_KEYWORDS",
    "RESULT_OUTCOMES",
    "RESULT_SCHEMA",
    "SUPPORTED_SCHEMA_KEYWORDS",
    "schema_shape_violation",
    "subset_schema_violation",
    "validate_gateway_result",
]

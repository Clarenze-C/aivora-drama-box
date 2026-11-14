"""A0-D fix1 AD-9: the shared result-envelope, integrity and frozen-schema
validation used by normal adoption, recovery and the gateway result reader.

The Drama Box implementation (``microdrama.llm.result_validation``) and the
gateway's stdlib twin (``deployment/llm-gateway/gateway.py``) enforce the same
rules on both sides of the socket; the corpus test cross-checks that they
agree verdict-for-verdict. The gateway cannot import the package (§4.1: pinned
system interpreter, no package imports), so the twin implementations are bound
by this test instead of a shared module — a documented deviation, not a
divergence of rules.
"""

from __future__ import annotations

import hashlib
import json
import sys
import uuid
from pathlib import Path

import pytest

from microdrama.llm.result_validation import validate_gateway_result

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT / "deployment" / "llm-gateway"))

from gateway import result_envelope_violation  # noqa: E402

SCHEMA_TEXT = json.dumps(
    {
        "type": "object",
        "required": ["line"],
        "properties": {"line": {"type": "string"}, "confidence": {"type": "number"}},
    }
)

#: A0-D fix2 AD5-3: schemas from the enforced vocabulary (both twins)
BOUNDS_SCHEMA_TEXT = json.dumps(
    {
        "type": "object",
        "required": ["line"],
        "properties": {
            "line": {"type": "string"},
            "confidence": {"type": "number", "minimum": 0, "maximum": 1},
        },
    }
)
ENUM_SCHEMA_TEXT = json.dumps(
    {"type": "object", "properties": {"line": {"enum": ["a", "b"]}}, "required": ["line"]}
)
LENGTH_SCHEMA_TEXT = json.dumps(
    {"type": "object", "properties": {"line": {"type": "string", "minLength": 2, "maxLength": 4}}}
)
ITEMS_SCHEMA_TEXT = json.dumps(
    {
        "type": "object",
        "properties": {
            "lines": {"type": "array", "items": {"type": "integer"}, "minItems": 1, "maxItems": 3}
        },
        "required": ["lines"],
    }
)
EXTRA_PROPS_SCHEMA_TEXT = json.dumps(
    {
        "type": "object",
        "properties": {"line": {"type": "string"}},
        "additionalProperties": False,
    }
)
CONST_SCHEMA_TEXT = json.dumps({"type": "object", "properties": {"line": {"const": "exactly"}}})
#: A0-D fix3 AD6-3: additionalProperties:false with NO properties (every
#: property is additional), and container const/enum values whose nested
#: booleans must never equal numbers
ADD_PROPS_NO_PROPERTIES_SCHEMA_TEXT = json.dumps({"type": "object", "additionalProperties": False})
NESTED_CONST_SCHEMA_TEXT = json.dumps({"type": "object", "properties": {"flag": {"const": True}}})
CONST_LIST_SCHEMA_TEXT = json.dumps({"type": "object", "properties": {"flags": {"const": [True]}}})
ENUM_NESTED_SCHEMA_TEXT = json.dumps(
    {"type": "object", "properties": {"choice": {"enum": [{"v": True}]}}}
)
UNSUPPORTED_SCHEMA_TEXT = json.dumps(
    {"type": "object", "properties": {"line": {"type": "string", "pattern": "^x"}}}
)
ANNOTATIONS_SCHEMA_TEXT = json.dumps(
    {
        "type": "object",
        "title": "a line",
        "description": "annotations are ignored",
        "properties": {"line": {"type": "string", "description": "the line"}},
        "required": ["line"],
    }
)


def _succeeded(output: dict, *, attempt: int = 1) -> dict:
    text = json.dumps(output, sort_keys=True, separators=(",", ":"))
    return {
        "schema": "ai-route.result/3",
        "invocation_id": "3f2a8f6e-1111-4000-8000-000000000001",
        "attempt": attempt,
        "outcome": "SUCCEEDED",
        "launched": True,
        "structured_output_text": text,
        "structured_output_sha256": hashlib.sha256(text.encode()).hexdigest(),
        "policy_identity": "sha256:qualification-1",
    }


def _request(schema_text: str | None = None) -> dict:
    return {
        "model": "sonnet",
        "profile": "dramabox-llm",
        "prompt": "p",
        "schema": json.loads(schema_text or SCHEMA_TEXT),
        "max_budget_microusd": 1_000_000,
        "deadline_s": 60,
        "policy_identity": "sha256:qualification-1",
    }


def _raw_text_result(text: str) -> dict:
    return {
        **_succeeded({"line": "ok"}),
        "structured_output_text": text,
        "structured_output_sha256": hashlib.sha256(text.encode()).hexdigest(),
    }


CORPUS: list[tuple[str, dict, bool, str | None]] = [
    ("a valid success", _succeeded({"line": "ok"}), True, None),
    ("an empty object against a required line", _succeeded({}), False, None),
    ("a missing required property", _succeeded({"confidence": 0.5}), False, None),
    ("a wrong property type", _succeeded({"line": 7}), False, None),
    (
        "a tampered sha",
        {**_succeeded({"line": "ok"}), "structured_output_sha256": "0" * 64},
        False,
        None,
    ),
    (
        "non-json output text",
        {**_succeeded({"line": "ok"}), "structured_output_text": "[1,2]"},
        False,
        None,
    ),
    ("a non-object output with an honest sha", _raw_text_result("42"), False, None),
    (
        "an unbound policy identity",
        {**_succeeded({"line": "ok"}), "policy_identity": "other"},
        False,
        None,
    ),
    (
        "a refused result carries no output to validate",
        {
            k: v
            for k, v in {
                **_succeeded({"line": "ok"}),
                "outcome": "REFUSED",
                "launched": False,
            }.items()
            if not k.startswith("structured_output")
        },
        True,
        None,
    ),
    (
        "AD5-3: a refused result with an unbound identity is invalid for BOTH twins",
        {
            k: v
            for k, v in {
                **_succeeded({"line": "ok"}),
                "outcome": "REFUSED",
                "launched": False,
                "policy_identity": "other",
            }.items()
            if not k.startswith("structured_output")
        },
        False,
        None,
    ),
    (
        "AD5-3: a cancelled result with an unbound identity is invalid for BOTH twins",
        {
            k: v
            for k, v in {
                **_succeeded({"line": "ok"}),
                "outcome": "CANCELLED",
                "policy_identity": "other",
            }.items()
            if not k.startswith("structured_output")
        },
        False,
        None,
    ),
    ("an unknown outcome", {**_succeeded({"line": "ok"}), "outcome": "MYSTERY"}, False, None),
    (
        "an envelope naming another invocation",
        {**_succeeded({"line": "ok"}), "invocation_id": str(uuid.uuid4())},
        False,
        None,
    ),
    (
        "an envelope naming another attempt",
        {**_succeeded({"line": "ok"}), "attempt": 2},
        False,
        None,
    ),
    (
        "the wrong schema marker",
        {**_succeeded({"line": "ok"}), "schema": "ai-route.result/2"},
        False,
        None,
    ),
    # --- A0-D fix2 AD5-3: the enforced schema vocabulary -----------------------------------
    (
        "AD5-3: a numeric bound violation (maximum)",
        _succeeded({"line": "ok", "confidence": 2}),
        False,
        BOUNDS_SCHEMA_TEXT,
    ),
    (
        "AD5-3: a numeric bound violation (minimum)",
        _succeeded({"line": "ok", "confidence": -1}),
        False,
        BOUNDS_SCHEMA_TEXT,
    ),
    (
        "AD5-3: a bound-conforming number passes",
        _succeeded({"line": "ok", "confidence": 1}),
        True,
        BOUNDS_SCHEMA_TEXT,
    ),
    (
        "AD5-3: an enum violation",
        _succeeded({"line": "c"}),
        False,
        ENUM_SCHEMA_TEXT,
    ),
    (
        "AD5-3: a minLength violation",
        _succeeded({"line": "x"}),
        False,
        LENGTH_SCHEMA_TEXT,
    ),
    (
        "AD5-3: a maxLength violation",
        _succeeded({"line": "xxxxx"}),
        False,
        LENGTH_SCHEMA_TEXT,
    ),
    (
        "AD5-3: an array item type violation",
        _succeeded({"lines": ["two"]}),
        False,
        ITEMS_SCHEMA_TEXT,
    ),
    (
        "AD5-3: a minItems violation",
        _succeeded({"lines": []}),
        False,
        ITEMS_SCHEMA_TEXT,
    ),
    (
        "AD5-3: a maxItems violation",
        _succeeded({"lines": [1, 2, 3, 4]}),
        False,
        ITEMS_SCHEMA_TEXT,
    ),
    (
        "AD5-3: a conforming array passes",
        _succeeded({"lines": [1, 2]}),
        True,
        ITEMS_SCHEMA_TEXT,
    ),
    (
        "AD5-3: an additionalProperties violation",
        _succeeded({"line": "ok", "extra": 1}),
        False,
        EXTRA_PROPS_SCHEMA_TEXT,
    ),
    (
        "AD5-3: a const violation",
        _succeeded({"line": "not exactly"}),
        False,
        CONST_SCHEMA_TEXT,
    ),
    (
        "AD5-3: a schema using an unsupported keyword cannot validate",
        _succeeded({"line": "x"}),
        False,
        UNSUPPORTED_SCHEMA_TEXT,
    ),
    (
        "AD5-3: annotation keywords are ignored",
        _succeeded({"line": "ok"}),
        True,
        ANNOTATIONS_SCHEMA_TEXT,
    ),
    # --- A0-D fix3 AD6-3: additionalProperties defaults to {} and const compares recursively ----
    (
        "AD6-3: additionalProperties:false with no properties rejects every property",
        _succeeded({"line": "ok"}),
        False,
        ADD_PROPS_NO_PROPERTIES_SCHEMA_TEXT,
    ),
    (
        "AD6-3: additionalProperties:false with no properties accepts the empty object",
        _succeeded({}),
        True,
        ADD_PROPS_NO_PROPERTIES_SCHEMA_TEXT,
    ),
    (
        "AD6-3: a nested const boolean is not the number 1",
        _succeeded({"flag": 1}),
        False,
        NESTED_CONST_SCHEMA_TEXT,
    ),
    (
        "AD6-3: a nested const boolean accepts true",
        _succeeded({"flag": True}),
        True,
        NESTED_CONST_SCHEMA_TEXT,
    ),
    (
        "AD6-3: a const list of booleans is not the list of ones",
        _succeeded({"flags": [1]}),
        False,
        CONST_LIST_SCHEMA_TEXT,
    ),
    (
        "AD6-3: an enum of nested objects distinguishes booleans from numbers",
        _succeeded({"choice": {"v": 1}}),
        False,
        ENUM_NESTED_SCHEMA_TEXT,
    ),
]


@pytest.mark.parametrize("name,result,valid,schema_text", CORPUS, ids=[c[0] for c in CORPUS])
def test_ad9_both_validators_agree_on_the_corpus(
    name: str, result: dict, valid: bool, schema_text: str | None
) -> None:
    invocation_id = "3f2a8f6e-1111-4000-8000-000000000001"
    attempt = 1
    src_violation = validate_gateway_result(
        result,
        invocation_id=invocation_id,
        attempt=attempt,
        schema_text=schema_text or SCHEMA_TEXT,
        expected_policy_identity="sha256:qualification-1",
    )
    gateway_violation = result_envelope_violation(
        result, invocation_id=invocation_id, attempt=attempt, request=_request(schema_text)
    )
    assert (src_violation is None) == valid, f"src validator: {src_violation}"
    assert (gateway_violation is None) == valid, f"gateway validator: {gateway_violation}"
    assert (src_violation is None) == (gateway_violation is None), "the twins diverge"


def test_ad9_validate_gateway_result_reasons_are_strings() -> None:
    result = _succeeded({})
    reason = validate_gateway_result(
        result,
        invocation_id=result["invocation_id"],
        attempt=1,
        schema_text=SCHEMA_TEXT,
        expected_policy_identity=None,
    )
    assert isinstance(reason, str) and "line" in reason
    assert (
        validate_gateway_result(
            _succeeded({"line": "ok"}),
            invocation_id=result["invocation_id"],
            attempt=1,
            schema_text=None,
        )
        is None
    )

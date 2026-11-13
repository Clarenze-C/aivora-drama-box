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


def _request() -> dict:
    return {
        "model": "sonnet",
        "profile": "dramabox-llm",
        "prompt": "p",
        "schema": json.loads(SCHEMA_TEXT),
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


CORPUS: list[tuple[str, dict, bool]] = [
    ("a valid success", _succeeded({"line": "ok"}), True),
    ("an empty object against a required line", _succeeded({}), False),
    ("a missing required property", _succeeded({"confidence": 0.5}), False),
    ("a wrong property type", _succeeded({"line": 7}), False),
    ("a tampered sha", {**_succeeded({"line": "ok"}), "structured_output_sha256": "0" * 64}, False),
    (
        "non-json output text",
        {**_succeeded({"line": "ok"}), "structured_output_text": "[1,2]"},
        False,
    ),
    ("a non-object output with an honest sha", _raw_text_result("42"), False),
    (
        "an unbound policy identity",
        {**_succeeded({"line": "ok"}), "policy_identity": "other"},
        False,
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
    ),
    ("an unknown outcome", {**_succeeded({"line": "ok"}), "outcome": "MYSTERY"}, False),
    (
        "an envelope naming another invocation",
        {**_succeeded({"line": "ok"}), "invocation_id": str(uuid.uuid4())},
        False,
    ),
    ("an envelope naming another attempt", {**_succeeded({"line": "ok"}), "attempt": 2}, False),
    (
        "the wrong schema marker",
        {**_succeeded({"line": "ok"}), "schema": "ai-route.result/2"},
        False,
    ),
]


@pytest.mark.parametrize("name,result,valid", CORPUS, ids=[c[0] for c in CORPUS])
def test_ad9_both_validators_agree_on_the_corpus(name: str, result: dict, valid: bool) -> None:
    invocation_id = "3f2a8f6e-1111-4000-8000-000000000001"
    attempt = 1
    src_violation = validate_gateway_result(
        result,
        invocation_id=invocation_id,
        attempt=attempt,
        schema_text=SCHEMA_TEXT,
        expected_policy_identity="sha256:qualification-1",
    )
    gateway_violation = result_envelope_violation(
        result, invocation_id=invocation_id, attempt=attempt, request=_request()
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

"""A0-D fix2 AD5-1/AD5-3/AD5-5: the real frozen-call producer against the real
gateway admission, the frozen-schema vocabulary at accept and at settlement,
and the A0-R1 quota field names end to end.

AD5-1 regression: round 1's gateway admission began requiring
``policy_identity`` in the frozen request while ``FrozenLlmCall.request_text``
(the actual producer Drama Box freezes and POSTs) never included it — every
normal frozen call would fail admission with ``400 BAD_REQUEST_TEXT``. The
unit-level fake echoed the identity, masking the mismatch; these tests run the
REAL producer (``FrozenLlmCall.request_text``) against the REAL gateway
process, exactly as production would.
"""

from __future__ import annotations

import json
import uuid

from gw_helpers import accept_invocation, requires_systemd, wait_for_state

from microdrama.llm.gateway_client import GatewayApiError, LlmGatewayClient
from microdrama.llm.step import FrozenLlmCall

#: the identity the gateway is configured with in these tests
EXPECTED_IDENTITY = "sha256:ad5-1-qualification"

#: a schema from the pipeline's real vocabulary (bounds included: AD5-3)
PRODUCER_SCHEMA_TEXT = (
    '{"properties": {"confidence": {"maximum": 0.75, "minimum": 0.25, "type": "number"},'
    ' "line": {"type": "string"}}, "required": ["line"], "type": "object"}'
)


def producer_call() -> FrozenLlmCall:
    """The REAL frozen-call producer: exactly what a production handler
    freezes (identity included, bound to the qualification the gate checks)."""
    return FrozenLlmCall(
        logical_call_id="ad5-1:producer-admission",
        profile="dramabox-llm",
        model="sonnet",
        prompt_text="write one thai micro-drama log line",
        schema_text=PRODUCER_SCHEMA_TEXT,
        max_budget_microusd=1_000_000,
        deadline_s=60,
        policy_identity=EXPECTED_IDENTITY,
    )


@requires_systemd
def test_ad5_1_the_real_frozen_call_producer_passes_gateway_admission(gateway_factory):
    gateway = gateway_factory("--expected-policy-identity", EXPECTED_IDENTITY)
    client = LlmGatewayClient(gateway.socket_path)
    call = producer_call()

    # the producer's own request_text against real admission: a 2xx (a 400
    # raises GatewayApiError), not the round-2 regression
    accepted = client.accept(call.invocation_id, call.request_text)
    assert accepted.get("state") == "ACCEPTED", accepted

    # an idempotent replay of the same producer text is the current record
    replayed = client.accept(call.invocation_id, call.request_text)
    assert replayed.get("replayed") is True, replayed

    # the whole chain through the shim: launch, settlement, identity binding
    final = wait_for_state(gateway.client, call.invocation_id, ("DONE",), timeout=60)
    assert final["state"] == "DONE"
    assert final["result"]["policy_identity"] == EXPECTED_IDENTITY
    assert final["result"]["outcome"] == "SUCCEEDED"


@requires_systemd
def test_ad5_1_a_call_frozen_without_an_identity_cannot_be_admitted(gateway_factory):
    """A producer that forgot the identity fails admission loudly (400), the
    same contract violation class as any other incomplete frozen request."""
    gateway = gateway_factory()
    client = LlmGatewayClient(gateway.socket_path)
    call = FrozenLlmCall(
        logical_call_id="ad5-1:no-identity",
        profile="dramabox-llm",
        model="sonnet",
        prompt_text="p",
        schema_text=PRODUCER_SCHEMA_TEXT,
        max_budget_microusd=1_000_000,
        deadline_s=60,
    )
    try:
        client.accept(call.invocation_id, call.request_text)
    except GatewayApiError as exc:
        assert exc.status == 400 and exc.code == "BAD_REQUEST_TEXT", exc
    else:  # pragma: no cover - the assertion failure path
        raise AssertionError("an identity-less frozen request must not be admitted")


@requires_systemd
def test_ad5_3_unsupported_schema_keywords_are_refused_at_accept(gateway_factory):
    gateway = gateway_factory()
    for keyword, schema in (
        ("pattern", {"type": "object", "pattern": "^x"}),
        ("patternProperties", {"type": "object", "patternProperties": {"^a": {}}}),
        ("anyOf", {"anyOf": [{"type": "string"}, {"type": "integer"}]}),
        ("$ref", {"$ref": "#/$defs/line"}),
        ("exclusiveMinimum", {"type": "number", "minimum": 0, "exclusiveMinimum": True}),
    ):
        status, body = gateway.client.post(
            "/v1/invocations",
            {
                "invocation_id": str(uuid.uuid4()),
                "request_text": json.dumps(
                    {
                        "model": "sonnet",
                        "profile": "dramabox-llm",
                        "prompt": "p",
                        "schema": schema,
                        "max_budget_microusd": 1_000_000,
                        "deadline_s": 60,
                        "policy_identity": "test-identity",
                    },
                    sort_keys=True,
                    separators=(",", ":"),
                ),
            },
        )
        assert status == 400, f"{keyword} must be refused at accept: {status} {body}"
        assert body["error"] == "BAD_REQUEST_TEXT"


@requires_systemd
def test_ad5_3_the_supported_vocabulary_is_accepted_and_enforced(gateway_factory):
    """Bounds are enforced at settlement: the shim's ``line`` is long, so a
    ``maxLength`` the output violates must settle UNKNOWN (an invalid result is
    indistinguishable from an absent one), never DONE."""
    gateway = gateway_factory()
    invocation_id = accept_invocation(
        gateway.client,
        scenario="ok",
        schema={
            "type": "object",
            "required": ["line"],
            "properties": {"line": {"type": "string", "maxLength": 3}},
        },
    )
    final = wait_for_state(gateway.client, invocation_id, ("DONE", "UNKNOWN"), timeout=60)
    assert final["state"] == "UNKNOWN", "a maxLength violation must not settle DONE"


@requires_systemd
def test_ad5_5_the_shim_emits_the_a0_r1_quota_field_names(gateway_factory):
    """The shim must speak the quota vocabulary the real A0-R1 CLI emits
    (``5h_bp``/``5h_reset_ms``/``week_bp``/``week_reset_ms``) so the Drama Box
    mapper is exercised against the real field names end to end."""
    gateway = gateway_factory()
    invocation_id = accept_invocation(gateway.client, scenario="ok")
    final = wait_for_state(gateway.client, invocation_id, ("DONE",), timeout=60)
    result = final["result"]
    for reading in ("quota_before", "quota_after"):
        assert set(result[reading]) == {"5h_bp", "5h_reset_ms", "week_bp", "week_reset_ms"}, (
            reading,
            result[reading],
        )


@requires_systemd
def test_ad5_7_status_exposes_every_attempts_result(gateway_factory):
    """AD5-7: the status body must expose EVERY attempt's result — a later
    settlement needs the historical evidence to recover quota observations a
    missed poll never saw (round 1 exposed only the latest result)."""
    gateway = gateway_factory()
    invocation_id = accept_invocation(gateway.client, scenario="refused_quota_5h")
    final = wait_for_state(gateway.client, invocation_id, ("REFUSED",), timeout=60)
    assert final["state"] == "REFUSED"
    # readmit to a second attempt that succeeds
    status, body = gateway.client.post(
        f"/v1/invocations/{invocation_id}/readmit", {"expected_prior_attempt": 1}
    )
    assert status == 202, body
    final = wait_for_state(gateway.client, invocation_id, ("DONE",), timeout=60)
    assert final["state"] == "DONE"
    results = final.get("results") or {}
    assert set(results) == {"1", "2"}, results
    assert results["1"]["outcome"] == "REFUSED"
    assert results["1"]["refusal_reason"] == "quota_5h"  # the scenario suffix
    assert results["2"]["outcome"] == "SUCCEEDED"

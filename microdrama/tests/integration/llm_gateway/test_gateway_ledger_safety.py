"""AD-2: client-supplied invocation IDs cannot escape the root-owned store.

A canonical UUID is required before every ledger lookup, and the ledger
directory must stay contained under ``<store>/invocations``. An ID like
``/etc`` (or any absolute path, or a ``..`` traversal) must be refused before
anything is written — through the POST body (accept) exactly as through the
URL paths (status/cancel/readmit).
"""

from __future__ import annotations

import uuid

import pytest
from gw_helpers import canonical_request, requires_systemd

pytestmark = requires_systemd


def _post_accept(client, invocation_id: str):
    payload = {
        "model": "sonnet",
        "profile": "dramabox-llm",
        "prompt": "test prompt",
        "schema": {"type": "object"},
        "max_budget_microusd": 1_000_000,
        "deadline_s": 60,
        "policy_identity": "test-identity",
        "scenario": "ok",
    }
    return client.post(
        "/v1/invocations",
        {"invocation_id": invocation_id, "request_text": canonical_request(payload)},
    )


@pytest.mark.parametrize(
    "invocation_id",
    [
        "",  # empty
        "not-a-uuid",
        "3f2a8f6e-1111-4000-8000-00000000000",  # malformed
        "3F2A8F6E-1111-4000-8000-000000000001",  # non-canonical upper case
        "3f2a8f6e111140008000000000000001",  # no dashes
    ],
)
def test_ad2_non_canonical_ids_are_refused_everywhere(gateway_factory, invocation_id):
    gateway = gateway_factory()
    status, body = _post_accept(gateway.client, invocation_id)
    assert status == 400, body
    assert body["error"] == "BAD_INVOCATION_ID"
    # the same validation guards the URL paths
    status, _ = gateway.client.get(f"/v1/invocations/{invocation_id or 'x'}")
    assert status in (400, 404)
    status, _ = gateway.client.post(f"/v1/invocations/{invocation_id or 'x'}/cancel", {})
    assert status in (400, 404)


def test_ad2_an_absolute_path_id_cannot_escape_the_store(gateway_factory, tmp_path):
    """The review's escape class: ``Ledger.dir`` joins the ID, and an absolute
    component discards everything before it. The red behaviour wrote
    request.json/state.json at the absolute target; the fix must refuse the ID
    before any write."""
    gateway = gateway_factory("--poll-interval-ms", "600000")  # the pump never fires
    escape_target = tmp_path / "escape-target"
    invocation_id = str(escape_target)  # an ABSOLUTE path as the invocation id
    status, body = _post_accept(gateway.client, invocation_id)
    assert status == 400, body
    assert body["error"] == "BAD_INVOCATION_ID"
    assert not escape_target.exists(), "nothing may be written outside the store"
    assert not (gateway.store / "invocations").joinpath(escape_target.name).exists()


def test_ad2_a_relative_traversal_id_is_refused(gateway_factory, tmp_path):
    gateway = gateway_factory("--poll-interval-ms", "600000")
    status, body = _post_accept(gateway.client, "../escape")
    assert status == 400, body
    assert not (tmp_path / "escape").exists()
    assert not (gateway.store / "escape").exists()


def test_ad2_host_paths_are_refused(gateway_factory):
    """``/etc`` from the review: refused, never written. (Not part of the red
    run: the pre-fix gateway would actually create files under /etc.)"""
    gateway = gateway_factory("--poll-interval-ms", "600000")
    status, body = _post_accept(gateway.client, "/etc")
    assert status == 400, body
    assert not (gateway.store.parent / "etc" / "request.json").exists()


def test_ad2_a_canonical_uuid_still_works(gateway_factory):
    gateway = gateway_factory()
    invocation_id = str(uuid.uuid4())
    status, body = _post_accept(gateway.client, invocation_id)
    assert status == 202 and body["state"] == "ACCEPTED"
    status, _ = gateway.client.get(f"/v1/invocations/{invocation_id}")
    assert status == 200

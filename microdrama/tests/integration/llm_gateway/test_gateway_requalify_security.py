"""A0-D fix3 AD6-8/AD6-9/AD6-10: the quarantine exception and its clearance.

AD6-8 — the requalification probe id is a deterministic uuid5, so an ordinary
API request could squat it and be launched while latched (the round-2 pump
granted the exception on the id alone). The id is RESERVED at accept, and the
pump grants the exception only to the internally created, hash-bound probe.

AD6-9 — restart recovery stopped at the FIRST violation it met, so a receipt
covering an older violation masked a newer one. Every applicable violation
(the latch file and every settled ledger) must be covered.

AD6-10 — a receipt write that fails clears nothing: durable persistence is a
precondition of clearance, so the quarantine survives instead of being cleared
on evidence a restart cannot see.
"""

from __future__ import annotations

import json
import sys
import types
import uuid
from pathlib import Path

from gw_helpers import REPO, TEST_UNIT_PREFIX, canonical_request, requires_systemd

pytestmark = requires_systemd

sys.path.insert(0, str(REPO / "deployment" / "llm-gateway"))

import gateway as gateway_module  # noqa: E402

EXPECTED = "sha256:qualification-ad6"


def _process_gateway(tmp_path: Path, *extra: str) -> gateway_module.LlmGateway:
    config = dict(
        gateway_module.build_config(
            gateway_module.parse_args(
                [
                    "--store-dir",
                    str(tmp_path / "store"),
                    "--socket-dir",
                    str(tmp_path / "run"),
                    "--unit-prefix",
                    TEST_UNIT_PREFIX,
                    "--expected-policy-identity",
                    EXPECTED,
                    *extra,
                ]
            )
        )
    )
    return gateway_module.LlmGateway(config)


def _probe_id(gateway: gateway_module.LlmGateway) -> str:
    probe = gateway._requalify_probe_id()
    assert probe is not None, "the expected identity configures a probe id"
    return probe


def _seed_invocation(gateway: gateway_module.LlmGateway, invocation_id: str) -> str:
    payload = {
        "model": "sonnet",
        "profile": "dramabox-llm",
        "prompt": "p",
        "schema": {
            "type": "object",
            "required": ["line"],
            "properties": {"line": {"type": "string"}},
        },
        "max_budget_microusd": 1_000_000,
        "deadline_s": 60,
        "policy_identity": "test-identity",
        "scenario": "ok",
    }
    gateway.accept(
        invocation_id,
        json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")),
    )
    return invocation_id


def _seed_ledger_directly(gateway: gateway_module.LlmGateway, invocation_id: str) -> None:
    """Write an invocation ledger WITHOUT accept — the shape a squatting or
    pre-reservation ledger has, however it came to exist (accept refuses the
    probe id now, so the direct write is the only way it could be there)."""
    payload = {
        "model": "sonnet",
        "profile": "dramabox-llm",
        "prompt": "p",
        "schema": {
            "type": "object",
            "required": ["line"],
            "properties": {"line": {"type": "string"}},
        },
        "max_budget_microusd": 1_000_000,
        "deadline_s": 60,
        "policy_identity": "test-identity",
        "scenario": "ok",
    }
    request_text = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    ledger = gateway.ledger(invocation_id)
    ledger.write_request(
        request_text,
        gateway_module.sha256_hex(request_text.encode("utf-8")),
        {
            "invocation_id": invocation_id,
            "request_hash": gateway_module.sha256_hex(request_text.encode("utf-8")),
            "request": payload,
            "accepted_at_ms": gateway_module.now_ms(),
        },
    )


def _latch(gateway: gateway_module.LlmGateway, *, ended_at_ms: int = 1_000) -> None:
    violation = {
        "invocation_id": "latched-from-test",
        "attempt": 1,
        "ended_at_ms": ended_at_ms,
        "policy_identity": EXPECTED,
        "latched_at_ms": ended_at_ms,
    }
    gateway.last_isolation_violation = violation
    gateway_module.atomic_write(
        gateway.isolation_latch_path, gateway_module.canonical_json_bytes(violation)
    )


def _write_receipt(gateway: gateway_module.LlmGateway, *, verified_at_ms: int) -> None:
    receipt = {
        "schema": "dramabox-llm.requalification/1",
        "policy_identity": EXPECTED,
        "verified_at_ms": verified_at_ms,
        "probe_invocation_id": "x",
        "attempt": 1,
        "outcome": "SUCCEEDED",
    }
    gateway_module.atomic_write(
        gateway.qualification_receipt_path, gateway_module.canonical_json_bytes(receipt)
    )


def _settle_violation_in_ledger(
    gateway: gateway_module.LlmGateway, invocation_id: str, *, ended_at_ms: int
) -> None:
    """A settled attempt carrying ISOLATION_VIOLATION (the pre-latch crash
    shape recovery rediscovers from the ledger)."""
    ledger = gateway.ledger(invocation_id)
    state = ledger.read()
    attempts = list(state.get("attempts", []))
    attempts[-1] = {
        **attempts[-1],
        "outcome": "ISOLATION_VIOLATION",
        "launched": True,
        "ended_at_ms": ended_at_ms,
    }
    ledger.update(attempts=attempts, state="DONE", final_outcome="ISOLATION_VIOLATION")


# --- AD6-8: the probe id is reserved and the exception is hash-bound --------------------------


def test_ad6_8_a_the_probe_id_is_reserved_at_accept(gateway_factory):
    gateway = gateway_factory("--expected-policy-identity", EXPECTED)
    probe_id = str(uuid.uuid5(uuid.NAMESPACE_URL, f"dramabox-llm-gateway/requalify/{EXPECTED}"))
    payload = {
        "model": "sonnet",
        "profile": "dramabox-llm",
        "prompt": "test prompt",
        "schema": {"type": "object"},
        "max_budget_microusd": 1_000_000,
        "deadline_s": 60,
        "policy_identity": EXPECTED,
        "scenario": "ok",
    }
    status, body = gateway.client.post(
        "/v1/invocations",
        {"invocation_id": probe_id, "request_text": canonical_request(payload)},
    )
    assert status == 409, body
    assert body["error"] == "PROBE_ID_RESERVED"
    # and the reserved id never became a ledger
    assert not (gateway.store / "invocations" / probe_id / "state.json").is_file()


def test_ad6_8_b_an_unmarked_ledger_squatting_the_probe_id_never_launches_under_the_latch(
    tmp_path, monkeypatch
):
    gateway = _process_gateway(tmp_path)
    _latch(gateway)
    probe_id = _probe_id(gateway)
    # an ordinary invocation squatting the probe id (however such a ledger came
    # to exist — accept refuses it now): NO internal marker
    _seed_ledger_directly(gateway, probe_id)
    spawned: list = []

    def recorded_spawn(argv, **kwargs):
        spawned.append(argv)
        return types.SimpleNamespace(returncode=0, stdout="", stderr="")

    monkeypatch.setattr(gateway_module, "_systemd_run_spawn", recorded_spawn)
    monkeypatch.setattr(
        gateway_module,
        "unit_active_state",
        lambda unit, systemctl_bin="/usr/bin/systemctl": "active",
    )
    assert gateway.pump() is False, "an unmarked ledger must not be granted the probe exception"
    assert spawned == []


def test_ad6_8_c_a_doctored_marker_with_a_foreign_request_hash_never_launches(
    tmp_path, monkeypatch
):
    gateway = _process_gateway(tmp_path)
    _latch(gateway)
    probe_id = _probe_id(gateway)
    # the marker is present, but the frozen request is NOT the probe's (a
    # foreign request under the probe's name): hash-binding refuses it
    _seed_ledger_directly(gateway, probe_id)
    ledger = gateway.ledger(probe_id)
    ledger.update(requalify_probe=True)
    spawned: list = []

    def recorded_spawn(argv, **kwargs):
        spawned.append(argv)
        return types.SimpleNamespace(returncode=0, stdout="", stderr="")

    monkeypatch.setattr(gateway_module, "_systemd_run_spawn", recorded_spawn)
    monkeypatch.setattr(
        gateway_module,
        "unit_active_state",
        lambda unit, systemctl_bin="/usr/bin/systemctl": "active",
    )
    assert gateway.pump() is False, "a marker without the probe request hash authorizes nothing"
    assert spawned == []


def test_ad6_8_d_the_internally_created_probe_still_launches_under_the_latch(tmp_path, monkeypatch):
    gateway = _process_gateway(tmp_path)
    _latch(gateway)
    gateway._ensure_requalify_probe()
    probe_id = _probe_id(gateway)
    monkeypatch.setattr(
        gateway_module,
        "_systemd_run_spawn",
        lambda argv, **kwargs: types.SimpleNamespace(returncode=0, stdout="", stderr=""),
    )
    monkeypatch.setattr(
        gateway_module,
        "unit_active_state",
        lambda unit, systemctl_bin="/usr/bin/systemctl": "active",
    )
    assert gateway.pump() is True
    state = gateway.ledger(probe_id).read()
    assert state["state"] == "RUNNING", "the authorized probe alone runs while latched"


# --- AD6-9: recovery requires a receipt covering EVERY violation ------------------------------


def test_ad6_9_recovery_latches_the_newest_uncovered_violation(tmp_path):
    """A receipt covering the OLD latched violation (verified after it) must
    not clear the quarantine while a NEWER violation sits in another ledger:
    round 2 returned after the first (covered) violation and served green."""
    store_root = tmp_path / "shared"
    first = _process_gateway(store_root)
    old_id = _seed_invocation(first, str(uuid.uuid4()))
    _settle_violation_in_ledger(first, old_id, ended_at_ms=1_000)
    # the durable latch names the OLD violation; the receipt covers only it
    _latch(first, ended_at_ms=1_000)
    _write_receipt(first, verified_at_ms=1_500)
    # a NEWER violation persisted in a second ledger before the crash
    new_id = _seed_invocation(first, str(uuid.uuid4()))
    _settle_violation_in_ledger(first, new_id, ended_at_ms=2_000)

    restarted = _process_gateway(store_root)
    restarted._restore_isolation_latch()
    violation = restarted.last_isolation_violation
    assert violation is not None, "the newer violation must keep health red"
    assert violation["invocation_id"] == new_id, "the NEWEST uncovered violation is latched"


def test_ad6_9_recovery_clears_only_when_every_violation_is_covered(tmp_path):
    store_root = tmp_path / "shared"
    first = _process_gateway(store_root)
    old_id = _seed_invocation(first, str(uuid.uuid4()))
    _settle_violation_in_ledger(first, old_id, ended_at_ms=1_000)
    new_id = _seed_invocation(first, str(uuid.uuid4()))
    _settle_violation_in_ledger(first, new_id, ended_at_ms=2_000)
    _latch(first, ended_at_ms=1_000)
    _write_receipt(first, verified_at_ms=2_500)  # covers BOTH epochs

    restarted = _process_gateway(store_root)
    restarted._restore_isolation_latch()
    assert restarted.last_isolation_violation is None, "every epoch covered: green on restart"


# --- AD6-10: a receipt that cannot persist clears nothing ------------------------------------


def test_ad6_10_a_failed_receipt_write_retains_the_quarantine(tmp_path, monkeypatch):
    gateway = _process_gateway(tmp_path)
    _latch(gateway)
    gateway._ensure_requalify_probe()
    probe_id = _probe_id(gateway)
    result = {
        "schema": "ai-route.result/3",
        "invocation_id": probe_id,
        "attempt": 1,
        "outcome": "SUCCEEDED",
        "policy_identity": EXPECTED,
        "structured_output_text": json.dumps({"line": "probe ok"}),
    }
    real_atomic_write = gateway_module.atomic_write

    def failing_receipt_write(path, data):
        if str(path).endswith("qualification_receipt.json"):
            raise OSError("disk full")
        return real_atomic_write(path, data)

    monkeypatch.setattr(gateway_module, "atomic_write", failing_receipt_write)
    gateway._maybe_complete_requalify(probe_id, 1, result)
    assert gateway.last_isolation_violation is not None, "no durable receipt: no clearance"
    assert gateway.isolation_latch_path.is_file(), "the latch file survives the failed write"
    assert not gateway.qualification_receipt_path.exists()
    # and once the write CAN succeed, the same pass clears
    monkeypatch.setattr(gateway_module, "atomic_write", real_atomic_write)
    gateway._maybe_complete_requalify(probe_id, 1, result)
    assert gateway.last_isolation_violation is None
    assert gateway.qualification_receipt_path.is_file()
    assert not gateway.isolation_latch_path.exists()


def test_ad6_10_a_failed_receipt_write_survives_a_restart(tmp_path, monkeypatch):
    """End to end for the retention: the probe passes but the receipt never
    persisted — a restart rediscovers the violation and stays red (round 2
    cleared the latch file and served green on the in-memory clearance)."""
    store_root = tmp_path / "shared"
    first = _process_gateway(store_root)
    _latch(first)
    gateway = _process_gateway(store_root)
    gateway._restore_isolation_latch()
    assert gateway.last_isolation_violation is not None

    restarted = _process_gateway(store_root)
    # no receipt file was ever written (the write failed): the latch file
    # must still name the violation, and recovery relatches it
    assert restarted.isolation_latch_path.is_file()
    restarted._restore_isolation_latch()
    assert restarted.last_isolation_violation is not None


# --- A0-D fix4 AD7-3: the receipt requires internal authorization, recovery included ------------


def _succeeded_result(gateway: gateway_module.LlmGateway, invocation_id: str) -> dict:
    """A SUCCEEDED result claiming the service's expected identity (the shape
    that reaches the receipt write once the envelope accepts it)."""
    import hashlib

    text = json.dumps({"line": "ok"}, sort_keys=True, separators=(",", ":"))
    return {
        "schema": "ai-route.result/3",
        "invocation_id": invocation_id,
        "attempt": 1,
        "outcome": "SUCCEEDED",
        "launched": True,
        "policy_identity": EXPECTED,
        "structured_output_text": text,
        "structured_output_sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
    }


def test_ad7_3_an_ordinary_ledger_at_the_probe_id_never_writes_a_receipt(tmp_path):
    """AD7-3: receipt generation trusted the probe UUID alone — a ledger at the
    deterministic id that is NOT the internally created probe (no marker, no
    hash binding) settled SUCCEEDED claiming the expected identity and the
    round-3 code wrote the receipt and cleared the quarantine. The uuid5 id
    authorizes nothing: only the internally created, hash-bound probe's pass
    qualifies the identity."""
    gateway = _process_gateway(tmp_path)
    _latch(gateway)
    probe_id = _probe_id(gateway)
    _seed_ledger_directly(gateway, probe_id)  # an ordinary squatter, however it got there
    assert gateway._is_authorized_probe(probe_id) is False
    gateway._maybe_complete_requalify(probe_id, 1, _succeeded_result(gateway, probe_id))
    assert not gateway.qualification_receipt_path.exists(), "no authorization, no receipt"
    assert gateway.last_isolation_violation is not None, "the quarantine survives"
    assert gateway.isolation_latch_path.is_file()


def test_ad7_3_recovery_of_an_ordinary_running_ledger_at_the_probe_id_writes_no_receipt(
    tmp_path,
):
    """AD7-3 end to end through RECOVERY (the review's repro): a pre-reservation
    ordinary ledger at the probe id sits RUNNING with a dead unit and a valid
    SUCCEEDED result claiming the expected identity — restart recovery settles
    it from the result, and the settlement must not write a qualification
    receipt or clear the latch."""
    gateway = _process_gateway(tmp_path)
    _latch(gateway)
    probe_id = _probe_id(gateway)
    # the squatter's request carries the SERVICE identity so its result can be
    # envelope-valid AND claim the expected identity (otherwise the receipt
    # path would bail on the identity check before authorization mattered)
    payload = {
        "model": "sonnet",
        "profile": "dramabox-llm",
        "prompt": "p",
        "schema": {
            "type": "object",
            "required": ["line"],
            "properties": {"line": {"type": "string"}},
        },
        "max_budget_microusd": 1_000_000,
        "deadline_s": 60,
        "policy_identity": EXPECTED,
        "scenario": "ok",
    }
    request_text = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    ledger = gateway.ledger(probe_id)
    ledger.write_request(
        request_text,
        gateway_module.sha256_hex(request_text.encode("utf-8")),
        {
            "invocation_id": probe_id,
            "request_hash": gateway_module.sha256_hex(request_text.encode("utf-8")),
            "request": payload,
            "accepted_at_ms": gateway_module.now_ms(),
        },
    )
    unit = gateway.unit_name(probe_id, 1)
    ledger.update(state="RUNNING", unit=unit)
    ledger.patch_attempt(1, launched=True)
    gateway_module.atomic_write(
        ledger.result_path(1),
        gateway_module.canonical_json_bytes(_succeeded_result(gateway, probe_id)),
    )
    assert gateway._is_authorized_probe(probe_id) is False

    gateway.recover()

    state = ledger.read()
    assert state["state"] == "DONE", "the ordinary invocation still settles from its result"
    assert not gateway.qualification_receipt_path.exists(), "a squatter's pass qualifies nothing"
    assert gateway.last_isolation_violation is not None, "the quarantine survives recovery"
    assert gateway.isolation_latch_path.is_file()


# --- A0-D fix4 AD7-4: authorization binds to the probe's FROZEN request -------------------------


def test_ad7_4_a_a_config_change_does_not_strand_the_queued_probe(tmp_path, monkeypatch):
    """AD7-4 (a regression fix3 introduced): changing ``--requalify-model``
    while a genuine probe is queued invalidated its authorization —
    ``_is_authorized_probe`` compared the frozen request against the CURRENT
    configuration, so requalification left the probe ACCEPTED while every pump
    returned false. Authorization is now preserved for the probe's frozen
    request: the STATE binds the hash the gateway itself froze (a key only the
    internal freeze path writes), so the queued probe still launches, and the
    next re-arm re-freezes under the new configuration."""
    store_root = tmp_path / "shared"
    first = _process_gateway(store_root)
    _latch(first)
    probe_state = first._ensure_requalify_probe()
    probe_id = probe_state["invocation_id"]
    assert probe_state["state"] == "ACCEPTED", "the genuine probe is queued, never launched"

    # the gateway comes back on the same store with a DIFFERENT probe model
    restarted = _process_gateway(store_root, "--requalify-model", "opus")
    assert restarted._requalify_probe_id() == probe_id
    restarted._restore_isolation_latch()  # still quarantined: only the probe may run
    monkeypatch.setattr(
        gateway_module,
        "_systemd_run_spawn",
        lambda argv, **kwargs: types.SimpleNamespace(returncode=0, stdout="", stderr=""),
    )
    monkeypatch.setattr(
        gateway_module,
        "unit_active_state",
        lambda unit, systemctl_bin="/usr/bin/systemctl": "active",
    )
    assert restarted._is_authorized_probe(probe_id) is True, (
        "the frozen request stays authorized across the configuration change"
    )
    assert restarted.pump() is True, "the queued probe must not be stranded ACCEPTED"
    assert restarted.ledger(probe_id).read()["state"] == "RUNNING"


def test_ad7_4_b_a_settled_probe_rearms_with_the_new_configuration(tmp_path):
    """AD7-4 companion: once the queued probe settles, the next requalify
    re-arms under the CURRENT configuration — the re-freeze fix3 built keeps
    working with the state-bound authorization (the new freeze rebinds the
    state hash to the new request)."""
    store_root = tmp_path / "shared"
    first = _process_gateway(store_root)
    _latch(first)
    first._ensure_requalify_probe()
    probe_id = _probe_id(first)
    ledger = first.ledger(probe_id)
    # the probe attempt settles (terminal) — then the configuration changes
    ledger.patch_attempt(1, outcome="SUCCEEDED", launched=True, ended_at_ms=1)
    ledger.update(state="DONE", final_outcome="SUCCEEDED")

    restarted = _process_gateway(store_root, "--requalify-model", "opus")
    rearmed = restarted._ensure_requalify_probe()
    assert rearmed["attempt"] == 2, "a re-arm opens the next attempt"
    probe_request = restarted._probe_request()
    request_text = json.dumps(
        probe_request, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    )
    state = restarted.ledger(probe_id).read()
    assert state["request_hash"] == gateway_module.sha256_hex(request_text.encode("utf-8"))
    record = restarted.ledger(probe_id).read_request()
    assert record["request"]["model"] == "opus", "the re-arm re-froze the NEW request"
    assert restarted._is_authorized_probe(probe_id) is True, "the new freeze rebinds authorization"


def test_ad7_4_c_a_tampered_probe_request_file_stays_unauthorized(tmp_path):
    """AD7-4 hardening (AD6-8c must stay shut): the state-bound hash authorizes
    the FROZEN bytes, not whatever the request files currently say — rewriting
    the request content with a self-consistent hash (a foreign model under the
    probe's name) invalidates authorization until the next internal re-freeze."""
    gateway = _process_gateway(tmp_path)
    _latch(gateway)
    gateway._ensure_requalify_probe()
    probe_id = _probe_id(gateway)
    assert gateway._is_authorized_probe(probe_id) is True
    ledger = gateway.ledger(probe_id)
    record = ledger.read_request()
    doctored_request = {**record["request"], "model": "opus-cur"}
    doctored_text = json.dumps(
        doctored_request, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    )
    gateway_module.atomic_write(
        ledger.request_path,
        gateway_module.canonical_json_bytes(
            {
                **record,
                "request": doctored_request,
                "request_hash": gateway_module.sha256_hex(doctored_text.encode("utf-8")),
            }
        ),
    )
    assert gateway._is_authorized_probe(probe_id) is False, (
        "the state binding must refuse content the gateway never froze"
    )


# --- A0-D fix5 AD8-2: a legacy queued probe is cancelled and rearmed, never stranded ------------


def _seed_legacy_probe(gateway: gateway_module.LlmGateway) -> str:
    """A genuine probe ledger exactly as the fix3 build (a4e9913) froze it:
    the internal marker, a self-consistent request record and a queued attempt
    — but NO ``probe_request_hash`` state binding (that key arrived with
    fix4), which is why HEAD neither launches it nor re-arms it."""
    probe_id = _probe_id(gateway)
    probe_request = gateway._probe_request()
    request_text = json.dumps(
        probe_request, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    )
    request_hash = gateway_module.sha256_hex(request_text.encode("utf-8"))
    ledger = gateway.ledger(probe_id)
    ledger.write_request(
        request_text,
        request_hash,
        {
            "invocation_id": probe_id,
            "request_hash": request_hash,
            "request": probe_request,
            "accepted_at_ms": gateway_module.now_ms(),
        },
    )
    ledger.update(requalify_probe=True)  # the fix3 shape: the marker, no binding
    return probe_id


def _launchable(gateway_module, monkeypatch) -> None:
    monkeypatch.setattr(
        gateway_module,
        "_systemd_run_spawn",
        lambda argv, **kwargs: types.SimpleNamespace(returncode=0, stdout="", stderr=""),
    )
    monkeypatch.setattr(
        gateway_module,
        "unit_active_state",
        lambda unit, systemctl_bin="/usr/bin/systemctl": "active",
    )


def test_ad8_2_a_a_legacy_queued_probe_is_cancelled_and_rearmed(tmp_path, monkeypatch):
    """AD8-2 (a fix4 regression): a genuine probe queued by the fix3 build
    carries the marker but no state binding — HEAD refused to launch it,
    requalification returned it unchanged and every pump returned false, so
    requalification stranded ACCEPTED forever (the fix4 report's acknowledged
    deviation). A NEVER-LAUNCHED probe ledger that fails authorization is
    repaired by cancel/rearm: the stranded attempt settles CANCELLED, a fresh
    attempt is armed with the request re-frozen from the current
    configuration and the binding written — and only the rearmed probe
    launches."""
    store_root = tmp_path / "shared"
    first = _process_gateway(store_root)
    _latch(first)
    probe_id = _seed_legacy_probe(first)

    # HEAD comes back on the same store with the configuration UNCHANGED
    restarted = _process_gateway(store_root)
    restarted._restore_isolation_latch()
    assert restarted._is_authorized_probe(probe_id) is False, (
        "the binding-less legacy ledger still authorizes nothing"
    )
    _launchable(gateway_module, monkeypatch)
    assert restarted.pump() is False, "the stranded ledger must not launch as it stands"

    # requalification repairs instead of stranding: cancel the never-launched
    # attempt, arm a fresh bound one
    probe = restarted.requalify(EXPECTED)["probe"]
    assert probe["state"] == "ACCEPTED" and probe["attempt"] == 2, (
        "the repair re-arms a fresh attempt instead of returning the stranded one"
    )
    ledger = restarted.ledger(probe_id)
    state = ledger.read()
    assert state["attempts"][0]["outcome"] == "CANCELLED", (
        "the legacy attempt never ran: it settles CANCELLED, evidence kept"
    )
    assert state["attempts"][-1]["attempt"] == 2
    assert restarted._is_authorized_probe(probe_id) is True, "the rearmed probe is bound"
    assert restarted.pump() is True, "the repaired probe launches under the latch"
    assert ledger.read()["state"] == "RUNNING"


def test_ad8_2_b_the_repair_refreezes_under_the_changed_configuration(tmp_path, monkeypatch):
    """AD8-2 companion: the repair re-freezes from the CURRENT configuration —
    a legacy probe frozen for one model is rearmed (not resurrected) under the
    model the gateway now runs, and the binding matches the new bytes."""
    store_root = tmp_path / "shared"
    first = _process_gateway(store_root)
    _latch(first)
    probe_id = _seed_legacy_probe(first)  # frozen for the default model

    restarted = _process_gateway(store_root, "--requalify-model", "opus")
    restarted._restore_isolation_latch()
    probe = restarted.requalify(EXPECTED)["probe"]
    assert probe["attempt"] == 2
    ledger = restarted.ledger(probe_id)
    record = ledger.read_request()
    assert record["request"]["model"] == "opus", "the repair froze the CURRENT request"
    state = ledger.read()
    assert state["probe_request_hash"] == record["request_hash"]
    assert restarted._is_authorized_probe(probe_id) is True
    _launchable(gateway_module, monkeypatch)
    assert restarted.pump() is True
    assert ledger.read()["state"] == "RUNNING"


def test_ad8_2_c_a_markerless_ledger_at_the_probe_id_is_never_adopted(tmp_path, monkeypatch):
    """AD8-2 scope guard: the repair is for the gateway's OWN stranded probes —
    a ledger WITHOUT the internal marker (an ordinary squatter, however it got
    there) is neither cancelled nor rearmed by the probe path; its rejection
    is preserved exactly as AD6-8/AD7-3 left it."""
    gateway = _process_gateway(tmp_path)
    _latch(gateway)
    probe_id = _probe_id(gateway)
    _seed_ledger_directly(gateway, probe_id)  # an ordinary squatter: no marker
    spawned: list = []

    def recorded_spawn(argv, **kwargs):
        spawned.append(argv)
        return types.SimpleNamespace(returncode=0, stdout="", stderr="")

    monkeypatch.setattr(gateway_module, "_systemd_run_spawn", recorded_spawn)
    monkeypatch.setattr(
        gateway_module,
        "unit_active_state",
        lambda unit, systemctl_bin="/usr/bin/systemctl": "active",
    )
    probe = gateway.requalify(EXPECTED)["probe"]
    assert probe == {
        "invocation_id": probe_id,
        "state": "ACCEPTED",
        "attempt": 1,
    }, "the squatter's ledger is returned unchanged"
    state = gateway.ledger(probe_id).read()
    assert state["state"] == "ACCEPTED" and state["attempts"][-1].get("outcome") is None, (
        "nothing is cancelled on the squatter's behalf"
    )
    assert gateway.pump() is False, "an unauthorized ledger never launches"
    assert spawned == []
    assert not gateway.qualification_receipt_path.exists()


def test_ad8_2_d_a_launched_legacy_probe_is_left_to_recovery_not_cancelled(tmp_path):
    """AD8-2 scope guard: the repair touches ONLY never-launched (ACCEPTED)
    probes. A legacy probe that DID launch under the old build is left to
    recovery — it settles from its own result (no receipt: the binding-less
    ledger authorizes nothing), and only the NEXT re-arm binds."""
    store_root = tmp_path / "shared"
    first = _process_gateway(store_root)
    _latch(first)
    probe_id = _seed_legacy_probe(first)
    # it launched under the old build and wrote a valid result
    ledger = first.ledger(probe_id)
    ledger.update(state="RUNNING", unit=first.unit_name(probe_id, 1))
    ledger.patch_attempt(1, launched=True)
    gateway_module.atomic_write(
        ledger.result_path(1),
        gateway_module.canonical_json_bytes(_succeeded_result(first, probe_id)),
    )

    restarted = _process_gateway(store_root)
    restarted._restore_isolation_latch()
    probe = restarted._ensure_requalify_probe()
    assert probe["state"] == "RUNNING", "a launched ledger is never cancelled by the repair"
    assert restarted.ledger(probe_id).read()["attempts"][-1].get("outcome") is None

    # recovery settles it from its result — the legacy pass earns nothing
    restarted.recover()
    state = restarted.ledger(probe_id).read()
    assert state["state"] == "DONE", "recovery settles the launched probe from its result"
    assert not restarted.qualification_receipt_path.exists(), "no binding: no receipt"

    # and the NEXT requalify re-arms WITH the binding (the fix4 self-heal)
    probe = restarted.requalify(EXPECTED)["probe"]
    assert probe["attempt"] == 2
    assert restarted._is_authorized_probe(probe_id) is True

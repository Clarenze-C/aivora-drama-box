"""A-T1 (contract side): the V3 gate/action vocabulary beside the frozen V1 one (A1 §4).

``GateType`` carries all six values at runtime, but the V1 ``GATE_ACTIONS`` table, the
published v1 ``ApprovalCommand`` schema bytes (two-value ``$defs.GateType``, ``$ref``
field) and the generated-example tree stay exactly as they were (N1-3/N1R-2). A V3
gate named on the V1 command is rejected typed (``ValueError``), never a ``KeyError``.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from microdrama.contracts.enums import ApprovalAction, GateType
from microdrama.contracts.season import ApprovalCommand
from microdrama.contracts.states import GATE_ACTIONS, V3_GATE_ACTIONS

ROOT = Path(__file__).resolve().parents[3] / "contracts"

ALL_GATES = set(GateType)
V3_ONLY = {
    GateType.STORY_LOCK,
    GateType.CAST_LOCK,
    GateType.TEASER_FINAL,
    GateType.LAUNCH,
}
ALL_ACTIONS = {ApprovalAction.APPROVE, ApprovalAction.REVISE, ApprovalAction.REJECT}


def test_v3_gate_actions_exact() -> None:
    assert set(V3_GATE_ACTIONS) == ALL_GATES
    for gate, actions in V3_GATE_ACTIONS.items():
        assert actions == ALL_ACTIONS, gate


def test_gate_actions_v1_unchanged() -> None:
    assert set(GATE_ACTIONS) == {GateType.SEASON_CONCEPT, GateType.EPISODE_FINAL}
    assert GATE_ACTIONS[GateType.SEASON_CONCEPT] == {
        ApprovalAction.APPROVE,
        ApprovalAction.REJECT,
    }
    assert GATE_ACTIONS[GateType.EPISODE_FINAL] == ALL_ACTIONS


def test_v1_command_rejects_v3_gates_typed() -> None:
    # ValueError (never KeyError): the membership guard fires before the
    # GATE_ACTIONS lookup.
    for gate in sorted(V3_ONLY, key=lambda g: g.value):
        with pytest.raises(ValueError, match="gate"):
            ApprovalCommand(
                gate=gate,
                action=ApprovalAction.APPROVE,
                entity_id="9f0d0e6e-4b0a-4c1e-9d6f-3a1b2c3d4e5f",
                expected_revision=0,
                package_hash="a" * 64,
                idempotency_key="v3-gate-on-v1-command",
            )


def test_frozen_v1_approval_command_schema_bytes() -> None:
    schema = json.loads((ROOT / "schemas/v1/ApprovalCommand.schema.json").read_text())
    # The published v1 GateType keeps exactly its original two values and the field
    # keeps its original $ref shape (N1R-2) -- the adapter pins the runtime enum.
    assert schema["$defs"]["GateType"]["enum"] == ["SEASON_CONCEPT", "EPISODE_FINAL"]
    assert schema["properties"]["gate"] == {"$ref": "#/$defs/GateType"}


def test_v1_rejection_probes_stay_outside_generated_examples() -> None:
    manifest = json.loads((ROOT / "examples/v1/manifest.json").read_text())
    offenders = [p for p in manifest if "/ApprovalCommand__v3" in p]
    assert offenders == []

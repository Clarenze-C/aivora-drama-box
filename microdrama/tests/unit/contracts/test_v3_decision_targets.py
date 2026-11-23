"""B1 §5 D2 (B1-7): the decision-target contract delta.

`RevisionTargetKind`'s five B values with explicit wire values; the optional
typed `V3DecisionCommand.target`; the validator rules — the proposal target is
REQUIRED on a LOCK Approve (the `SEASON_CONCEPT` gate, phase-B §3.3) and a
non-null target is rejected on every gate/action combination that defines none
(STORY LOCK's Approve defines no decision target, phase-B §5.3 — its Revise
targets ride notes); the target-ID uuid5 derivations (§2.1's namespace). Pure
contract validation — no database.
"""

from __future__ import annotations

import uuid
from uuid import uuid5

import pytest
from pydantic import ValidationError

from microdrama.contracts.enums import ApprovalAction, GateType
from microdrama.contracts.v3 import RevisionNoteTarget, RevisionTargetKind, V3DecisionCommand
from microdrama.contracts.v3_story import STORY_V3_NS, v3_story_record_id

SCOPE = uuid.uuid4()
BINDING = "ab" * 32


def _command(
    *,
    gate: GateType,
    action: ApprovalAction,
    target: RevisionNoteTarget | None = None,
    **overrides,
) -> V3DecisionCommand:
    payload: dict = {
        "gate": gate.value,
        "action": action.value,
        "season_id": str(SCOPE),
        "activation_id": str(uuid.uuid4()),
        "expected_revision": 1,
        "expected_content_revision": 0,
        "binding_sha256": BINDING,
        "idempotency_key": f"b1-d2-{uuid.uuid4().hex[:12]}",
    }
    if gate is GateType.EPISODE_FINAL:
        payload["episode_id"] = str(uuid.uuid4())
    if action is ApprovalAction.REVISE:
        if gate is GateType.EPISODE_FINAL:
            payload["feedback"] = [
                {
                    "category": "thai_dialogue",
                    "start_ms": 0,
                    "end_ms": 100,
                    "comment": "tighten the reveal",
                }
            ]
        else:
            payload["notes"] = [
                {"note_key": "reversal", "body": "Land the reversal.", "targets": []}
            ]
    if target is not None:
        payload["target"] = {"kind": target.kind.value, "id": str(target.id)}
    payload.update(overrides)
    return V3DecisionCommand.model_validate(payload)


def _target(kind: RevisionTargetKind) -> RevisionNoteTarget:
    return RevisionNoteTarget(kind=kind, id=uuid.uuid4())


# --- the vocabulary ------------------------------------------------------------------------------


def test_the_five_d2_kinds_carry_explicit_wire_values() -> None:
    assert RevisionTargetKind.PROPOSAL.value == "proposal"
    assert RevisionTargetKind.EPISODE_PLAN.value == "episode_plan"
    assert RevisionTargetKind.BIBLE_SECTION.value == "bible_section"
    assert RevisionTargetKind.SEAM.value == "seam"
    assert RevisionTargetKind.TIER.value == "tier"


def test_a1s_six_kinds_keep_their_wire_values() -> None:
    assert {kind.value for kind in RevisionTargetKind} == {
        "episode",
        "character",
        "voice",
        "reference",
        "story_unit",
        "note",
        "proposal",
        "episode_plan",
        "bible_section",
        "seam",
        "tier",
    }
    # StrEnum serialization: the wire value is the lowercase string
    assert RevisionTargetKind("proposal") is RevisionTargetKind.PROPOSAL
    assert isinstance(RevisionTargetKind.BIBLE_SECTION, str)
    assert RevisionTargetKind.BIBLE_SECTION == "bible_section"


# --- the LOCK Approve requirement ----------------------------------------------------------------


def test_a_lock_approve_requires_the_proposal_target() -> None:
    # phase-B §3.3: the LOCK decision is the V3 SEASON_CONCEPT gate — its Approve
    # names the proposal it approves
    with pytest.raises(ValidationError, match="(?s)target"):
        _command(gate=GateType.SEASON_CONCEPT, action=ApprovalAction.APPROVE)
    with pytest.raises(ValidationError, match="(?s)target"):
        _command(
            gate=GateType.SEASON_CONCEPT,
            action=ApprovalAction.APPROVE,
            target=_target(RevisionTargetKind.CHARACTER),
        )
    command = _command(
        gate=GateType.SEASON_CONCEPT,
        action=ApprovalAction.APPROVE,
        target=_target(RevisionTargetKind.PROPOSAL),
    )
    assert command.target is not None
    assert command.target.kind is RevisionTargetKind.PROPOSAL


# --- non-null refused wherever undefined -----------------------------------------------------------


@pytest.mark.parametrize(
    "gate",
    [
        GateType.STORY_LOCK,
        GateType.CAST_LOCK,
        GateType.TEASER_FINAL,
        GateType.LAUNCH,
        GateType.EPISODE_FINAL,
    ],
)
def test_a_non_null_target_is_refused_on_gates_that_define_none(gate: GateType) -> None:
    for action in (ApprovalAction.APPROVE, ApprovalAction.REVISE, ApprovalAction.REJECT):
        with pytest.raises(ValidationError, match="(?s)target"):
            _command(gate=gate, action=action, target=_target(RevisionTargetKind.PROPOSAL))
        # and the same combination stays valid without one (A1's behaviour)
        _command(gate=gate, action=action)


@pytest.mark.parametrize(
    "action", [ApprovalAction.APPROVE, ApprovalAction.REVISE, ApprovalAction.REJECT]
)
def test_story_lock_actions_admit_only_a_null_target(
    action: ApprovalAction,
) -> None:
    # phase-B §5.3: the STORY LOCK Approve defines no decision target (its Revise
    # targets ride notes) — every STORY_LOCK action admits only None
    with pytest.raises(ValidationError, match="(?s)target"):
        _command(gate=GateType.STORY_LOCK, action=action, target=_target(RevisionTargetKind.TIER))
    _command(gate=GateType.STORY_LOCK, action=action)


@pytest.mark.parametrize("action", [ApprovalAction.REVISE, ApprovalAction.REJECT])
def test_season_concept_revise_and_reject_admit_only_a_null_target(
    action: ApprovalAction,
) -> None:
    with pytest.raises(ValidationError, match="(?s)target"):
        _command(
            gate=GateType.SEASON_CONCEPT, action=action, target=_target(RevisionTargetKind.TIER)
        )
    _command(gate=GateType.SEASON_CONCEPT, action=action)


def test_a1_commands_without_a_target_stay_valid() -> None:
    """The A1 surface: a command that never sets target validates exactly as before
    on every gate/action combination that defines no decision target."""
    command = _command(gate=GateType.STORY_LOCK, action=ApprovalAction.APPROVE)
    assert command.target is None
    assert command.model_dump()["target"] is None


# --- note targets ride D2 ------------------------------------------------------------------------


@pytest.mark.parametrize(
    "kind",
    [
        RevisionTargetKind.PROPOSAL,
        RevisionTargetKind.EPISODE_PLAN,
        RevisionTargetKind.BIBLE_SECTION,
        RevisionTargetKind.SEAM,
        RevisionTargetKind.TIER,
    ],
)
def test_revise_note_targets_accept_the_five_kinds(kind: RevisionTargetKind) -> None:
    """Phase-B §3.3: Revise note targets ride D2 (A1's note shape, the new kinds)."""
    command = _command(
        gate=GateType.STORY_LOCK,
        action=ApprovalAction.REVISE,
        notes=[
            {
                "note_key": "regen",
                "body": "Regenerate the noted unit.",
                "targets": [{"kind": kind.value, "id": str(uuid.uuid4())}],
            }
        ],
    )
    assert command.notes[0].targets[0].kind is kind


# --- the target-ID uuid5 derivations (registered formulas, §2.1's namespace) ------------------------


def test_the_target_id_derivations() -> None:
    n, section, character = 7, "characters", "fon"
    # EPISODE_PLAN → the pack record uuid5(STORY_V3_NS, "episode:<scope>:<n>")
    assert v3_story_record_id("episode", SCOPE, str(n)) == uuid5(
        STORY_V3_NS, f"episode:{SCOPE}:{n}"
    )
    # SEAM → uuid5(STORY_V3_NS, "seam:<scope>")
    assert v3_story_record_id("seam", SCOPE) == uuid5(STORY_V3_NS, f"seam:{SCOPE}")
    # BIBLE_SECTION → uuid5(STORY_V3_NS, "bible-section:<scope>:<section_path>")
    assert v3_story_record_id("bible-section", SCOPE, section) == uuid5(
        STORY_V3_NS, f"bible-section:{SCOPE}:{section}"
    )
    # TIER → uuid5(STORY_V3_NS, "tier:<scope>:<character_key>")
    assert v3_story_record_id("tier", SCOPE, character) == uuid5(
        STORY_V3_NS, f"tier:{SCOPE}:{character}"
    )
    # PROPOSAL → the slot's own §2.1 id (pass-through — D2 adds no derivation);
    # it names the generation round and slot, so ids never repeat across retries
    slot, generation_round = 2, 1
    proposal_id = uuid5(STORY_V3_NS, f"proposal:{SCOPE}:{generation_round}:{slot}")
    assert proposal_id != uuid5(STORY_V3_NS, f"proposal:{SCOPE}:{generation_round + 1}:{slot}")
    assert proposal_id != uuid5(STORY_V3_NS, f"proposal:{SCOPE}:{generation_round}:{slot + 1}")

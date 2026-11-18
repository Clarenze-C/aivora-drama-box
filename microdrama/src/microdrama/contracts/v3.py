"""V3 command contracts (A1 §4): the decision command and its revision notes.

Only V3 surfaces import this module — ``contracts/season.py`` stays V1-clean. The
runtime ``GateType`` enum carries all six values; the V3 command validates its
action set against ``V3_GATE_ACTIONS`` and its shape per gate (episode identity iff
Gate 2, extension identity only with season gates, feedback/note polarity per gate,
Reject records its explanation in ``reason`` — N1R-7).
"""

from __future__ import annotations

from enum import StrEnum
from typing import Literal
from uuid import UUID

from pydantic import Field, model_validator

from microdrama.contracts.enums import ApprovalAction, GateType
from microdrama.contracts.primitives import (
    ContractModel,
    IdempotencyKey,
    Revision,
    Sha256Hex,
    VersionedPayload,
)
from microdrama.contracts.season import TimecodedFeedback
from microdrama.contracts.states import V3_GATE_ACTIONS


class RevisionTargetKind(StrEnum):
    EPISODE = "episode"
    CHARACTER = "character"
    VOICE = "voice"
    REFERENCE = "reference"
    STORY_UNIT = "story_unit"
    NOTE = "note"


class RevisionNoteTarget(ContractModel):
    kind: RevisionTargetKind
    id: UUID


class SeasonRevisionNote(ContractModel):
    note_key: str = Field(min_length=1, max_length=80)
    body: str = Field(min_length=1, max_length=2000)
    targets: list[RevisionNoteTarget] = Field(default_factory=list)  # empty = free-text note


class V3DecisionCommand(VersionedPayload):
    """One V3 gate decision naming its exact activation (N1R-4)."""

    gate: GateType
    action: ApprovalAction
    season_id: UUID
    episode_id: UUID | None = None  # required iff gate is EPISODE_FINAL
    extension_id: UUID | None = None  # N1-16: extension-scope decisions name it
    activation_id: UUID  # the exact activation this decision closes (N1R-4)
    expected_revision: Revision  # season_tracks/episode_tracks/season_extensions .revision
    expected_content_revision: Revision  # the scope's content_revision (fence display)
    binding_sha256: Sha256Hex
    idempotency_key: IdempotencyKey
    notes: list[SeasonRevisionNote] = Field(default_factory=list)
    feedback: list[TimecodedFeedback] = Field(default_factory=list)  # EPISODE_FINAL only (N1-2)
    reason: str | None = Field(default=None, max_length=2000)

    @model_validator(mode="after")
    def _decision_rules(self) -> V3DecisionCommand:
        if self.action not in V3_GATE_ACTIONS[self.gate]:
            raise ValueError(f"{self.action.value} is not a valid action for {self.gate.value}")
        if (self.gate is GateType.EPISODE_FINAL) != (self.episode_id is not None):
            raise ValueError("an episode id is given exactly when the gate is EPISODE_FINAL")
        if self.extension_id is not None and self.gate is GateType.EPISODE_FINAL:
            raise ValueError("extension identity belongs to season-scope gates only")
        if self.gate is GateType.EPISODE_FINAL:
            # Gate 2 keeps the timecoded-feedback polarity in both versions:
            # REVISE <=> nonempty feedback; notes never ride a Gate 2 command.
            if (self.action is ApprovalAction.REVISE) != (len(self.feedback) > 0):
                raise ValueError(
                    "episode-final revise requires timecoded feedback; other actions carry none"
                )
            if self.notes:
                raise ValueError("episode-final decisions carry feedback, not notes")
        else:
            # Season gates: REVISE <=> nonempty notes and empty feedback; Reject
            # records its explanation in reason (N1R-7).
            if (self.action is ApprovalAction.REVISE) != (len(self.notes) > 0):
                raise ValueError(
                    "a season-gate revise requires revision notes; other actions carry none"
                )
            if self.feedback:
                raise ValueError("season-gate decisions carry notes, never feedback")
        return self


__all__ = [
    "RevisionNoteTarget",
    "RevisionTargetKind",
    "SeasonRevisionNote",
    "TrackCancelledPayload",
    "TrackRewoundPayload",
    "V3DecisionCommand",
    "V3ScopedStepInput",
]


# --- A3 §2.2: the shared V3 step input and the track event payloads ------------------------------


class V3ScopedStepInput(VersionedPayload):
    """The shared V3 input base (A3 §2.2): every later phase's job input carries
    the content fence uniformly through this shape. The 0035 ``jobs_v3_fence_input``
    CHECK is its SQL backstop."""

    season_id: UUID
    episode_id: UUID | None = None
    extension_id: UUID | None = None
    track: Literal["planning", "production", "release"]
    expected_content_revision: int = Field(ge=0)


class TrackCancelledPayload(VersionedPayload):
    """The ``track.cancelled`` event payload (A3 §6): emitted once for the cancelled
    scope and once per episode marked under a season cancellation."""

    season_id: UUID
    episode_id: UUID | None = None
    extension_id: UUID | None = None
    track: Literal["planning", "production", "release"]
    actor_owner_id: UUID
    reason: str = Field(min_length=1, max_length=2000)
    revision: int = Field(ge=0)


class TrackRewoundPayload(VersionedPayload):
    """The ``track.rewound`` event payload (A3 §6.1): one backward edge, the fence
    values either side of it, and the amendment reference (semantic replay identity
    with ``(scope, from, to, content_revision)``)."""

    model_config = {
        **VersionedPayload.model_config,
        "populate_by_name": True,
        "serialize_by_alias": True,
    }

    scope: Literal["season", "episode", "extension"]
    from_state: str = Field(min_length=1, max_length=40, alias="from")
    to: str = Field(min_length=1, max_length=40)
    content_revision_before: int = Field(ge=0)
    content_revision_after: int = Field(ge=0)
    amendment_ref: str = Field(min_length=1, max_length=200)

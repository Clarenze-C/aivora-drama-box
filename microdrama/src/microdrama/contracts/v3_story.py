"""V3 story records (phase-B §2/§2.1-§2.2; B1 note §2.1-§2.3).

Append-only documents under the same sealing and verification rules as
``V2Record`` — one namespace (``STORY_V3_NS``, the script-maker convention), one
slug vocabulary that serves the ``v3_story_documents.contract_type`` CHECK, the
uuid5 derivations and the store's model registry, and ``V3ProductionLimits``
(V3 records only; the V1 ``ProductionLimits`` is never touched — AT-19/V3C-5).

Reused V2 shapes embed with their validators unchanged: ``SecretEntry``,
``PayoffDebt`` (the stable ``debt_id`` is the ledger sibling's identity — PB5-5;
nothing is added to it), ``SeasonEscalation`` and ``CriticalTerm`` are imported,
and ``StoryTime``'s content fields carry over as ``StoryTimeV3`` (the V2 class is
a full ``V2Record`` document; an embedded V3 scene time needs the content, not a
second envelope).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Annotated, Literal
from uuid import NAMESPACE_URL, UUID, uuid5

from pydantic import Field, ValidationInfo, field_validator, model_validator

from microdrama.contracts.hashing import canonical_hash
from microdrama.contracts.primitives import (
    ContractModel,
    Identifier,
    LongText,
    PositiveInt,
    PositiveMs,
    Sha256Hex,
    ShortText,
    UtcDateTime,
)
from microdrama.contracts.season import CriticalTerm
from microdrama.contracts.v2 import PayoffDebt, SeasonEscalation, SecretEntry
from microdrama.contracts.v3 import V3ScopedStepInput

# --- the namespace and the identity convention (B1 §2.1) ---------------------------------------

STORY_V3_NS = uuid5(NAMESPACE_URL, "https://microdrama.invalid/story/v3")

#: The enforced ``contract_type`` CHECK vocabulary — one list serves the DDL
#: (M/0080), the uuid5 derivations and ``StoryV3Store``'s model registry (D6).
STORY_V3_SLUGS = (
    "intake",
    "proposals",
    "bible",
    "character",
    "episode",
    "continuity",
    "critic",
    "demands",
    "seam",
    "story-lock",
)


def v3_story_record_id(slug: str, planning_scope_id: UUID, *key: str) -> UUID:
    """``record_id = uuid5(STORY_V3_NS, "<type>:<scope>[:<key>]")`` — the V2
    convention: regeneration advances the version and keeps the ID."""
    name = ":".join((slug, str(planning_scope_id), *key))
    return uuid5(STORY_V3_NS, name)


def v3_demand_id(planning_scope_id: UUID, kind: str, logical_key: str) -> UUID:
    """``demand_id = uuid5(STORY_V3_NS, "demand:<scope>:<kind>:<logical key>")``
    (phase-B §4.3) — stable across revisions, so a Revise that keeps an item
    keeps its ID."""
    return uuid5(STORY_V3_NS, f"demand:{planning_scope_id}:{kind}:{logical_key}")


# --- V3ProductionLimits (phase-B §2.2; V3 records only) -----------------------------------------


@dataclass(frozen=True)
class V3ProductionLimits:
    """The frozen V3 production limits (phase-B §2.2). V1/V2 validators are
    untouched: a V2 pack keeps its 180-300 s band and a V1 scope its 1-10
    episode rule; these values govern V3 records only (AT-19/V3C-5)."""

    episode_count_min: int = 20
    episode_count_max: int = 30
    default_requested_episode_count: int = 24
    runtime_target_ms: int = 120_000
    runtime_min_ms: int = 105_000
    runtime_max_ms: int = 135_000
    recap_max_ms: int = 10_000
    cta_max_ms: int = 5_000
    speakers_per_episode_max: int = 5
    speakers_per_beat_max: int = 2
    cast_briefs_min: int = 3
    cast_briefs_max: int = 6
    locations_per_episode_max: int = 3
    #: episode numbers 1-8999; >= 9000 is the extension/carrier range (OF-3) and
    #: the builder refuses it — B7's extension numbering keeps the refusal.
    episode_number_min: int = 1
    episode_number_max: int = 8_999


V3_LIMITS = V3ProductionLimits()

#: The closed emotion vocabulary (O-B3; DECISIONS "D2 revised again"): each line
#: carries exactly one; out-of-enum values are rejected (B-T7).
V3_EMOTIONS = ("NEUTRAL", "HAPPY", "SAD", "ANGRY", "FEARFUL", "SURPRISED")
Emotion = Literal["NEUTRAL", "HAPPY", "SAD", "ANGRY", "FEARFUL", "SURPRISED"]

#: The framing vocabulary for visible-cast entries (C-M13b/C-M13c).
Framing = Literal["RECOGNISABLE", "BACKGROUND"]

#: The character tiers (phase-B §4.2).
Tier = Literal["PRINCIPAL", "SUPPORTING", "EXTRA"]

#: The demand kinds (phase-B §4.3).
DemandKind = Literal[
    "CHARACTER",
    "OUTFIT",
    "APPEARANCE_STATE",
    "PROP",
    "LOCATION",
    "EXTRAS_ROLE",
    "VOICE",
]


# --- the record envelope (mirrors V2Record; B1-9 keeps the validity window) ---------------------

_V3_HASH_SEAL_TOKEN = object()


class V3StoryPayload(ContractModel):
    """The V3 story schema tag: 3.0, and only 3.0."""

    schema_version: Literal["3.0"] = Field(
        default="3.0", description="V3 story payload; V1/V2 consumers must refuse it"
    )


class V3StoryRecord(V3StoryPayload):
    """The append-only V3 story document envelope — the ``V2Record`` rules with
    the V3 schema tag. ``planning_scope_id`` rides the envelope (the payload
    twin of the M/0080 column): scope-keyed reads never parse it out of the
    record id, and the store writes it straight from the record (B1 §2.2)."""

    record_id: UUID
    planning_scope_id: UUID
    version: PositiveInt
    content_sha256: Sha256Hex
    created_at: UtcDateTime
    updated_at: UtcDateTime
    valid_from: UtcDateTime
    valid_until: UtcDateTime | None = None

    @model_validator(mode="after")
    def _interval(self, info: ValidationInfo):
        if self.valid_until is not None and self.valid_until <= self.valid_from:
            raise ValueError("valid_until must be later than valid_from")
        if self.updated_at < self.created_at:
            raise ValueError("updated_at must not precede created_at")
        if (info.context or {}).get("v3_hash_seal") is not _V3_HASH_SEAL_TOKEN and (
            not self.content_hash_matches()
        ):
            raise ValueError("V3 content_sha256 does not match canonical record content")
        return self

    def calculated_content_sha256(self) -> str:
        """Canonical hash of this payload excluding its declared source hash."""
        return canonical_hash(self.model_dump(mode="python", exclude={"content_sha256"}))

    def content_hash_matches(self) -> bool:
        return self.content_sha256 == self.calculated_content_sha256()

    @classmethod
    def seal(cls, **fields: object):
        """Compute the canonical content hash and return a fully validated record."""
        fields.pop("content_sha256", None)
        draft = cls.model_validate(
            {**fields, "content_sha256": "0" * 64},
            context={"v3_hash_seal": _V3_HASH_SEAL_TOKEN},
        )
        fields["content_sha256"] = draft.calculated_content_sha256()
        return cls(**fields)


def verify_v3_record_hash(record: V3StoryRecord) -> None:
    """Fail a write/readback when a record's declared canonical hash is stale."""
    if not record.content_hash_matches():
        raise ValueError("V3 content_sha256 does not match canonical record content")


class RecordRef(ContractModel):
    """A member of a hashed set: identity triple ``(record_id, version, sha)``."""

    record_id: UUID
    version: PositiveInt
    content_sha256: Sha256Hex


class LockAuthorityV3(ContractModel):
    """The LOCK authority (V3C-4): the approved proposal's hash + the event."""

    proposal_content_sha256: Sha256Hex
    approval_event_id: UUID


class StoryTimeV3(ContractModel):
    """The V2 ``StoryTime`` content (C-N10): story day, local time, setting."""

    story_day: PositiveInt
    local_time: str = Field(pattern=r"^(?:[01]\d|2[0-3]):[0-5]\d$")
    setting: ShortText
    timezone: str = "Asia/Bangkok"


# --- intake (slug: intake) ----------------------------------------------------------------------

IntakeMode = Literal["TITLE"]  # TREND is refused (MODE_UNAVAILABLE before any write, C-N12)


class ConceptIntakeV3(V3StoryRecord):
    mode: IntakeMode = "TITLE"
    idea_line: str = Field(min_length=1, max_length=300)
    genre_hints: list[ShortText] = Field(default_factory=list, max_length=8)
    tone_hints: list[ShortText] = Field(default_factory=list, max_length=8)
    requested_episode_count: int = Field(
        default=V3_LIMITS.default_requested_episode_count,
        ge=V3_LIMITS.episode_count_min,
        le=V3_LIMITS.episode_count_max,
    )
    language: Literal["th"] = "th"
    original_fiction: Literal[True] = True


# --- proposals (slug: proposals) -----------------------------------------------------------------


class ProposalCastBrief(ContractModel):
    character_key: Identifier
    name_th: ShortText
    name_en: ShortText
    role: ShortText
    description: LongText


class SeasonProposalV3(ContractModel):
    """One materially distinct interpretation of the intake (master §4.1 fields).

    ``proposal_id`` includes the generation-round identity (PB-2), so proposal
    IDs never repeat across rounds or retries."""

    proposal_id: UUID
    title_th: ShortText
    title_en: ShortText
    logline: ShortText
    premise: LongText
    thesis_question: LongText
    genre_tags: list[ShortText] = Field(min_length=1, max_length=6)
    tone_tags: list[ShortText] = Field(min_length=1, max_length=6)
    episode_count: int = Field(ge=V3_LIMITS.episode_count_min, le=V3_LIMITS.episode_count_max)
    target_length_ms: Literal[120_000] = 120_000
    cast_briefs: list[ProposalCastBrief] = Field(
        min_length=V3_LIMITS.cast_briefs_min, max_length=V3_LIMITS.cast_briefs_max
    )
    season_promise: LongText
    escalation_shape: LongText
    ending: LongText
    extension_seam_sketch: LongText
    why_trend: LongText
    originality_notes: LongText
    rights_notes: LongText


class ProposalRoundV3(V3StoryRecord):
    """All rounds ever written for the scope, as consecutive versions on one
    record (C-N7). The durable generation linkage (B1-6): the frozen intake
    reference and the generation-round identity that produced this round."""

    round: PositiveInt
    generation_round: PositiveInt
    intake_record_id: UUID
    intake_version: PositiveInt
    intake_content_sha256: Sha256Hex
    proposals: list[SeasonProposalV3] = Field(min_length=2, max_length=3)
    revision_note_refs: list[Identifier] = Field(default_factory=list, max_length=16)

    @model_validator(mode="after")
    def _round_shape(self):
        ids = [proposal.proposal_id for proposal in self.proposals]
        if len(set(ids)) != len(ids):
            raise ValueError("proposal ids must be unique within the round")
        if self.round == 1 and self.revision_note_refs:
            raise ValueError("round 1 carries no revision notes")
        if self.round > 1 and not self.revision_note_refs:
            raise ValueError("a later round names the revision notes that produced it")
        return self


# --- continuity content (shared by the records and the bible's seed) -----------------------------


class ContinuityCharacterV3(ContractModel):
    character_demand_id: UUID
    outfit_demand_id: UUID | None = None
    appearance_state_demand_ids: list[UUID] = Field(default_factory=list)
    location_demand_id: UUID | None = None
    known_secret_ids: list[Identifier] = Field(default_factory=list)
    end_psychology: LongText


class ContinuityPropV3(ContractModel):
    prop_demand_id: UUID
    holder_character_demand_id: UUID | None = None
    state_key: Identifier


class WardrobeHistoryEntryV3(ContractModel):
    story_day: PositiveInt
    character_demand_id: UUID
    outfit_demand_id: UUID


class ContinuityStateFields(ContractModel):
    """The state after an episode (phase-B §2) — shared by the standalone
    records (slug ``continuity``) and the bible's ``initial_continuity`` seed."""

    episode_number: int = Field(ge=V3_LIMITS.episode_number_min, le=V3_LIMITS.episode_number_max)
    characters: list[ContinuityCharacterV3] = Field(min_length=1)
    props: list[ContinuityPropV3] = Field(default_factory=list)
    story_clock: StoryTimeV3
    wardrobe_history: list[WardrobeHistoryEntryV3] = Field(default_factory=list)


class ContinuityStateV3(ContinuityStateFields, V3StoryRecord):
    """The standalone continuity record (slug ``continuity``). PB-9: the state
    names the pack version that produced it, so a later re-write visibly breaks
    a lock's binding instead of silently changing what it bound."""

    source_pack_version: PositiveInt
    source_pack_sha256: Sha256Hex


class InitialContinuity(ContinuityStateFields):
    """The bible's seed state for episode 1 (C-N1) — no pack produced it, so it
    carries no source-pack pins."""


# --- the bible (slug: bible) ---------------------------------------------------------------------

#: The Joey-order section paths (master §4.2) plus the V3 sections — D2's
#: ``BIBLE_SECTION`` derivation domain. The structured sections (locations,
#: characters, relationships via characters, ledgers, initial_continuity) are
#: fields; the free-text sections ride ``SeasonBibleV3.sections`` in this order.
BIBLE_SECTION_PATHS = (
    "premise",
    "thesis",
    "timeline",
    "era_aesthetics",
    "world_rules",
    "locations",
    "factions",
    "characters",
    "relationships",
    "story_engines",
    "production_rules",
    "camera_package",
    "palette",
    "lighting_language",
    "pacing_rule",
    "ledgers",
    "initial_continuity",
)

#: The sections carried as free text (the rest are structured fields).
BIBLE_FREE_TEXT_SECTIONS = (
    "premise",
    "thesis",
    "timeline",
    "era_aesthetics",
    "world_rules",
    "factions",
    "relationships",
    "story_engines",
    "production_rules",
    "camera_package",
    "palette",
    "lighting_language",
    "pacing_rule",
)


class BibleSection(ContractModel):
    section_path: Identifier
    body: LongText

    @model_validator(mode="after")
    def _known_path(self):
        if self.section_path not in BIBLE_FREE_TEXT_SECTIONS:
            raise ValueError(f"unknown bible section path: {self.section_path}")
        return self


class BibleLocation(ContractModel):
    location_key: Identifier
    description: LongText
    light_language: LongText  # render-required: a [TBD] here is CRITICAL (§6.1)


class ExtrasRole(ContractModel):
    role_key: Identifier
    description: LongText
    framing: Framing


class VoiceDescriptor(ContractModel):
    """Required when the character speaks (§2): gender, age band, pitch, timbre,
    pace, accent/dialect, emotional baseline."""

    gender: ShortText
    age_band: ShortText
    pitch: ShortText
    timbre: ShortText
    pace: ShortText
    accent_dialect: ShortText
    emotional_baseline: ShortText


class PsychologyByState(ContractModel):
    state_name: ShortText
    psychology: LongText


class CharacterProfileFields(ContractModel):
    """The profile content (phase-B §2) — shared by the bible's embedded copies
    and the standalone promoted records (embedded copies are not rows, §2.1)."""

    character_key: Identifier
    tier: Tier
    speaks: bool = True
    voice_descriptor: VoiceDescriptor | None = None
    narrative_function: LongText
    visual_lock: LongText  # render-required for speaking characters (§6.1)
    backstory: LongText
    psychology_by_story_state: list[PsychologyByState] = Field(default_factory=list)
    speech: LongText
    movement: LongText
    stillness: LongText
    drift_exclusions: list[ShortText] = Field(default_factory=list)
    goal: LongText
    strategy: LongText
    flaw: LongText
    secret_ids: list[Identifier] = Field(default_factory=list)

    @model_validator(mode="after")
    def _voice_required_when_speaking(self):
        if self.speaks and self.voice_descriptor is None:
            raise ValueError("a speaking character requires a voice descriptor")
        return self


class CharacterProfile(CharacterProfileFields, V3StoryRecord):
    """The standalone record for a promoted profile (slug ``character``)."""


class SecretLedgerV3(ContractModel):
    secrets: list[SecretEntry] = Field(min_length=1)


class SeasonStoryLedgerV3(ContractModel):
    """The ledger sibling: the V2 ``SeasonStoryLedger`` content (same
    validators) keyed to character keys — profiles are embedded in the bible."""

    approved_scope_hash: Sha256Hex
    promise: LongText
    payoff_debts: list[PayoffDebt] = Field(min_length=1)
    escalations: list[SeasonEscalation] = Field(min_length=1)
    character_keys: list[Identifier] = Field(min_length=1)

    @model_validator(mode="after")
    def _ordered_episode_entries(self):
        if len({debt.debt_id for debt in self.payoff_debts}) != len(self.payoff_debts):
            raise ValueError("duplicate payoff debt id")
        due_episodes = [debt.due_episode for debt in self.payoff_debts]
        if due_episodes != sorted(due_episodes):
            raise ValueError("payoff debts must be ordered by due episode")
        escalation_episodes = [item.episode_number for item in self.escalations]
        if escalation_episodes != sorted(set(escalation_episodes)):
            raise ValueError("escalations must have unique ascending episode numbers")
        if len(set(self.character_keys)) != len(self.character_keys):
            raise ValueError("duplicate character key")
        return self


class TbdEntry(ContractModel):
    """The declared TBD form (C-N11): a field path plus the reason."""

    field_path: Identifier
    reason: LongText


class SeasonBibleV3(V3StoryRecord):
    lock_authority: LockAuthorityV3
    title_th: ShortText
    title_en: ShortText
    logline: ShortText
    sections: list[BibleSection] = Field(min_length=1)
    locations: list[BibleLocation] = Field(min_length=1)
    characters: list[CharacterProfileFields] = Field(min_length=1)
    extras_roles: list[ExtrasRole] = Field(default_factory=list)
    secret_ledger: SecretLedgerV3
    story_ledger: SeasonStoryLedgerV3
    initial_continuity: InitialContinuity
    tbd: list[TbdEntry] = Field(default_factory=list)

    @model_validator(mode="after")
    def _joey_order(self):
        order = {path: index for index, path in enumerate(BIBLE_FREE_TEXT_SECTIONS)}
        paths = [section.section_path for section in self.sections]
        if len(set(paths)) != len(paths):
            raise ValueError("duplicate bible section")
        ranks = [order[path] for path in paths]
        if ranks != sorted(ranks):
            raise ValueError("bible sections must follow the Joey order")
        if any("[TBD]" in section.body for section in self.sections):
            raise ValueError("a literal [TBD] belongs in tbd[], not a section body")
        return self


# --- episode packs (slug: episode; phase-B §2.1) --------------------------------------------------


class LocationRefV3(ContractModel):
    """A scene's location: the logical demand + the light state (OB-4)."""

    demand_id: UUID
    light_state: Identifier


class VisibleCastEntry(ContractModel):
    demand_id: UUID  # a character demand or an extras-role demand (C-M13b)
    framing: Framing


class PropRefV3(ContractModel):
    demand_id: UUID
    holder_character_demand_id: UUID | None = None
    state_key: Identifier


class WardrobeRefV3(ContractModel):
    character_demand_id: UUID
    outfit_demand_id: UUID
    appearance_state_demand_ids: list[UUID] = Field(min_length=1)


class WardrobeChangeEffect(ContractModel):
    effect: Literal["WARDROBE_CHANGE"]
    subject_character_demand_id: UUID
    target_outfit_demand_id: UUID


class PayoffSettlementEffect(ContractModel):
    """Settles a ledger debt by its stable ``debt_id`` (PB-12/PB5-5): the
    ledger's ``PayoffDebt.debt_id`` is reused unchanged — nothing is added to
    it, and an unknown reference is CRITICAL (§6.2)."""

    effect: Literal["PAYOFF_SETTLEMENT"]
    debt_id: Identifier
    resolving_action: LongText


BeatEffect = Annotated[WardrobeChangeEffect | PayoffSettlementEffect, Field(discriminator="effect")]


class PackBeatV3(ContractModel):
    beat_id: Identifier
    text: LongText
    planned_hold_ms: PositiveMs
    line_ids: list[Identifier] = Field(default_factory=list)
    reveals: list[Identifier] = Field(default_factory=list)
    effects: list[BeatEffect] = Field(default_factory=list)


class DialogueLineV3(ContractModel):
    line_id: Identifier
    beat_id: Identifier
    speaker: UUID  # a character or an extras-role demand id (C-M13b)
    off_screen: bool = False
    text_th: str = Field(min_length=1, max_length=1000)
    text_en: str = Field(min_length=1, max_length=1000)
    text_zh: str = Field(min_length=1, max_length=1000)
    emotion: Emotion
    delivery_note: str = Field(default="", max_length=200)
    estimated_ms: PositiveMs
    critical_terms: list[CriticalTerm] = Field(default_factory=list)


class EpisodeSceneV3(ContractModel):
    scene_id: Identifier
    story_time: StoryTimeV3
    location: LocationRefV3
    visible_cast: list[VisibleCastEntry] = Field(default_factory=list)
    props: list[PropRefV3] = Field(default_factory=list)
    wardrobe: list[WardrobeRefV3] = Field(default_factory=list)
    beats: list[PackBeatV3] = Field(min_length=1)


class PsychologyEntryV3(ContractModel):
    """Start/end states for each appearing principal or supporting character
    (C-M13a: "appears" = at least one line or one visible-cast entry)."""

    character_demand_id: UUID
    start_state: LongText
    end_state: LongText


class CallToActionV3(ContractModel):
    """An intent line, <= 5 s. No template_id (C-N1): the copy resolves in E/F."""

    intent_line: LongText
    estimated_ms: int = Field(ge=0, le=V3_LIMITS.cta_max_ms)


class RecapEntry(ContractModel):
    """A recap beat of episode n-1's pack and its lines (OB-17)."""

    beat_id: Identifier
    line_ids: list[Identifier] = Field(min_length=1)


class RecapPlan(ContractModel):
    """Beats and lines of episode n-1's pack (the version this pack was planned
    against), with the Σ estimate <= 10 s. Empty for episode 1."""

    recap_source: RecordRef
    entries: list[RecapEntry] = Field(min_length=1)
    estimated_ms: int = Field(ge=0, le=V3_LIMITS.recap_max_ms)


class EpisodePackV3(V3StoryRecord):
    episode_number: int = Field(ge=V3_LIMITS.episode_number_min, le=V3_LIMITS.episode_number_max)
    lock_authority: LockAuthorityV3
    title_th: ShortText
    title_en: ShortText
    synopsis: LongText
    recap_plan: RecapPlan | None = None
    scenes: list[EpisodeSceneV3] = Field(min_length=1)
    cliffhanger_beat_id: Identifier
    lines: list[DialogueLineV3] = Field(min_length=1)
    cta: CallToActionV3
    psychology: list[PsychologyEntryV3] = Field(min_length=1)
    promise: LongText
    payoff_debt: list[LongText] = Field(default_factory=list)  # display-only (PB5-5)
    escalation: LongText
    duration_target_ms: Literal[120_000] = 120_000
    estimated_runtime_ms: int = Field(ge=1)

    @model_validator(mode="after")
    def _pack_rules(self):
        limits = V3_LIMITS
        # cliffhanger is a beat of the last scene
        last_scene = self.scenes[-1]
        if self.cliffhanger_beat_id not in {beat.beat_id for beat in last_scene.beats}:
            raise ValueError("cliffhanger_beat_id must be a beat of the last scene")
        # recap: empty for episode 1, required after it
        if self.episode_number == 1 and self.recap_plan is not None:
            raise ValueError("episode 1 carries no recap")
        if self.episode_number > 1 and self.recap_plan is None:
            raise ValueError(f"episode {self.episode_number} requires a recap plan")
        # lines are beat-linked both ways
        beat_ids = {beat.beat_id for scene in self.scenes for beat in scene.beats}
        line_ids = {line.line_id for line in self.lines}
        if any(line.beat_id not in beat_ids for line in self.lines):
            raise ValueError("a line names a beat outside the episode")
        for scene in self.scenes:
            for beat in scene.beats:
                unknown = [lid for lid in beat.line_ids if lid not in line_ids]
                if unknown:
                    raise ValueError(f"beat names unknown line ids: {unknown}")
        # <=2 distinct speakers per beat (phase-B §1.6)
        speakers_by_beat: dict[str, set[UUID]] = {}
        for line in self.lines:
            speakers_by_beat.setdefault(line.beat_id, set()).add(line.speaker)
        for beat_id, speakers in speakers_by_beat.items():
            if len(speakers) > limits.speakers_per_beat_max:
                raise ValueError(f"beat {beat_id} has more than 2 distinct speakers")
        # <=5 distinct speakers per episode, counting off-screen (MA19, O-12)
        episode_speakers = {line.speaker for line in self.lines}
        if len(episode_speakers) > limits.speakers_per_episode_max:
            raise ValueError("more than 5 distinct speakers in the episode")
        # active locations: distinct location demands in scenes[] (one demand per
        # location_key, phase-B §4.3), recap excluded (O-B1, C-M13c)
        locations = {scene.location.demand_id for scene in self.scenes}
        if len(locations) > limits.locations_per_episode_max:
            raise ValueError("more than 3 distinct locations in the episode")
        # runtime: the deterministic sum, inside the 105-135 s band
        runtime = (
            sum(line.estimated_ms for line in self.lines)
            + sum(beat.planned_hold_ms for scene in self.scenes for beat in scene.beats)
            + (self.recap_plan.estimated_ms if self.recap_plan else 0)
            + self.cta.estimated_ms
        )
        if runtime != self.estimated_runtime_ms:
            raise ValueError(
                f"estimated_runtime_ms {self.estimated_runtime_ms} != the "
                f"deterministic sum {runtime}"
            )
        if not limits.runtime_min_ms <= runtime <= limits.runtime_max_ms:
            raise ValueError(f"estimated_runtime_ms {runtime} outside the 105-135 s band")
        return self


# --- critic reports (slug: critic) ----------------------------------------------------------------


class CriticTargetV3(ContractModel):
    kind: Literal["pack", "scene", "beat", "line", "season"]
    ref: Identifier


class CriticFindingV3(ContractModel):
    severity: Literal["CRITICAL", "MAJOR", "MINOR"]
    rule_id: Identifier
    target: CriticTargetV3
    evidence: LongText


class CriticReportV3(V3StoryRecord):
    scope: Literal["episode", "season"]
    episode_number: PositiveInt | None = None
    # a clean round is representable: a critic that found nothing persists an
    # honest empty report (a CRITICAL finding blocks a STORY LOCK Approve —
    # phase-B §5.5 — but zero findings is the passing case, never a fabricated one)
    findings: list[CriticFindingV3] = Field(default_factory=list)

    @model_validator(mode="after")
    def _scope_shape(self):
        if self.scope == "episode":
            if self.episode_number is None:
                raise ValueError("an episode report names its episode")
            if self.episode_number > V3_LIMITS.episode_number_max:
                raise ValueError("episode numbers >= 9000 are refused (OF-3)")
        elif self.episode_number is not None:
            raise ValueError("a season report names no episode")
        return self


# --- the demand list (slug: demands; phase-B §4.3) ------------------------------------------------


class DemandUsageV3(ContractModel):
    episode_number: int = Field(ge=V3_LIMITS.episode_number_min)
    scene_ids: list[Identifier] = Field(min_length=1)


class LocationLightStateV3(ContractModel):
    light_state: Identifier
    local_times: list[str] = Field(min_length=1, max_length=64)  # HH:MM each
    usage: list[DemandUsageV3] = Field(min_length=1)


class LogicalDemandV3(ContractModel):
    kind: DemandKind
    logical_key: str = Field(min_length=1, max_length=200)
    demand_id: UUID
    tier: Tier | None = None  # CHARACTER
    identity_coverage_required: bool = False  # CHARACTER: PRINCIPAL/SUPPORTING or RECOGNISABLE
    story_days_worn: list[int] = Field(default_factory=list)  # OUTFIT
    proof_prop: bool = False  # PROP (C-N2): never droppable
    framing: Framing | None = None  # EXTRAS_ROLE
    light_states: list[LocationLightStateV3] = Field(default_factory=list)  # LOCATION
    emotions: list[Emotion] = Field(default_factory=list)  # VOICE: informational
    merged_from_role_key: Identifier | None = None  # promotion lineage (C-M7)
    usage: list[DemandUsageV3] = Field(min_length=1)

    @model_validator(mode="after")
    def _kind_fields(self):
        kind, has = (
            self.kind,
            {
                "tier": self.tier is not None,
                "story_days_worn": bool(self.story_days_worn),
                "proof_prop": self.proof_prop,
                "framing": self.framing is not None,
                "light_states": bool(self.light_states),
            },
        )
        if kind == "CHARACTER" and not has["tier"]:
            raise ValueError("a CHARACTER demand carries its tier")
        if kind != "CHARACTER" and has["tier"]:
            raise ValueError("only a CHARACTER demand carries a tier")
        if kind == "OUTFIT" and not has["story_days_worn"]:
            raise ValueError("an OUTFIT demand carries the story days worn")
        if kind != "OUTFIT" and has["story_days_worn"]:
            raise ValueError("only an OUTFIT demand carries story days")
        if kind != "PROP" and has["proof_prop"]:
            raise ValueError("only a PROP demand carries the proof flag")
        if kind == "EXTRAS_ROLE" and not has["framing"]:
            raise ValueError("an EXTRAS_ROLE demand carries its framing")
        if kind != "EXTRAS_ROLE" and has["framing"]:
            raise ValueError("only an EXTRAS_ROLE demand carries a framing")
        if kind == "LOCATION" and not has["light_states"]:
            raise ValueError("a LOCATION demand lists its light states")
        if kind != "LOCATION" and has["light_states"]:
            raise ValueError("only a LOCATION demand lists light states")
        return self


class SeasonDemandListV3(V3StoryRecord):
    demands: list[LogicalDemandV3] = Field(min_length=1)

    @model_validator(mode="after")
    def _unique_demands(self):
        if len({demand.demand_id for demand in self.demands}) != len(self.demands):
            raise ValueError("duplicate demand id")
        if len({(demand.kind, demand.logical_key) for demand in self.demands}) != len(self.demands):
            raise ValueError("duplicate (kind, logical key)")
        return self


# --- the extension seam (slug: seam) --------------------------------------------------------------


class SeamThreadV3(ContractModel):
    thread_id: Identifier
    description: LongText
    open_payoff_debt_ids: list[Identifier] = Field(default_factory=list)
    constraints: list[LongText] = Field(default_factory=list)
    #: explicit (PB-12): resolving a reserves-growth thread in a finale is the
    #: CRITICAL case; a non-growth thread may legitimately end (B7's reading).
    reserves_growth: bool
    #: DERIVED from typed PAYOFF_SETTLEMENT effects (C-M9, PB-12) — never a
    #: hand-set label: a thread becomes RESOLVED when a settlement effect
    #: resolves its last open payoff.
    status: Literal["OPEN", "RESOLVED"]


class ExtensionSeamV3(V3StoryRecord):
    threads: list[SeamThreadV3] = Field(min_length=1)

    @model_validator(mode="after")
    def _unique_threads(self):
        if len({thread.thread_id for thread in self.threads}) != len(self.threads):
            raise ValueError("duplicate seam thread id")
        return self


# --- the STORY LOCK binding (slug: story-lock; §5.4) ----------------------------------------------


class TierTableEntryV3(ContractModel):
    character_key: Identifier
    tier: Tier


class StoryLockBindingV3(V3StoryRecord):
    """The hashed set STORY LOCK approves (§5.4). Every member rides as its
    identity triple; ``content_sha256`` seals the whole set. PB-9: the
    continuity members name the pack version that produced them — checked at
    binding time by :func:`verify_binding_continuity`."""

    bible: RecordRef
    packs: list[RecordRef] = Field(min_length=1)  # episode order
    continuity: list[RecordRef] = Field(min_length=1)
    demand_list: RecordRef
    seam: RecordRef
    tier_table: list[TierTableEntryV3] = Field(min_length=1)
    promoted_profiles: list[RecordRef] = Field(default_factory=list)
    critic_reports: list[RecordRef] = Field(min_length=1)

    @model_validator(mode="after")
    def _binding_shape(self):
        if len(self.continuity) != len(self.packs):
            raise ValueError("one continuity record per bound pack, in episode order")
        if len({ref.record_id for ref in self.packs}) != len(self.packs):
            raise ValueError("duplicate pack in the binding")
        if len({entry.character_key for entry in self.tier_table}) != len(self.tier_table):
            raise ValueError("duplicate character key in the tier table")
        return self


def verify_binding_continuity(
    binding: StoryLockBindingV3,
    packs: list[EpisodePackV3],
    continuity: list[ContinuityStateV3],
) -> None:
    """PB-9 binding-time verification: the binding's members are exactly the
    given packs/continuity records (by identity triple, episode order), and
    ``continuity(n).source_pack_version == pack(n).version`` for every n — a
    standalone continuity record can never sit outside the hash as an
    unqualified "last stored" authority."""

    def _triple(record: V3StoryRecord) -> tuple[UUID, int, str]:
        return (record.record_id, record.version, record.content_sha256)

    if [_triple(pack) for pack in packs] != [
        (ref.record_id, ref.version, ref.content_sha256) for ref in binding.packs
    ]:
        raise ValueError("the bound packs are not exactly the binding's pack members")
    if [_triple(state) for state in continuity] != [
        (ref.record_id, ref.version, ref.content_sha256) for ref in binding.continuity
    ]:
        raise ValueError("the continuity records are not exactly the binding's continuity members")
    for pack, state in zip(packs, continuity, strict=True):
        if state.episode_number != pack.episode_number:
            raise ValueError("continuity episode order does not match the packs")
        if state.source_pack_version != pack.version or (
            state.source_pack_sha256 != pack.content_sha256
        ):
            raise ValueError(
                f"continuity({pack.episode_number}) was not produced by the bound "
                "pack version (PB-9)"
            )


# --- the ledger validator sibling (PB-13's population rule) ---------------------------------------


def validate_v3_season_story_ledger(
    ledger: SeasonStoryLedgerV3,
    *,
    approved_scope_hash: str,
    episode_count: int,
    packs: list[EpisodePackV3] = (),
) -> None:
    """Bind the ledger to the LOCK authority at bible time and to the packs once
    they exist (PB-13: each check runs against the population that exists when
    it runs). At bible time (no packs yet) the ledger must bind to the approved
    scope; once packs exist, every pack settlement must resolve to a known
    ``debt_id`` in the bound ledger (PB5-5)."""

    if type(episode_count) is not int or episode_count < 1:
        raise ValueError("approved episode count must be a positive integer")
    if ledger.approved_scope_hash != approved_scope_hash:
        raise ValueError("the ledger is bound to a different LOCK authority")
    if not V3_LIMITS.episode_count_min <= episode_count <= V3_LIMITS.episode_count_max:
        raise ValueError("episode count outside the 20-30 band")
    if any(debt.due_episode > episode_count for debt in ledger.payoff_debts):
        raise ValueError("payoff debt due episode exceeds the approved episode count")
    if any(item.episode_number > episode_count for item in ledger.escalations):
        raise ValueError("escalation episode exceeds the approved episode count")
    if packs:
        known = {debt.debt_id for debt in ledger.payoff_debts}
        for pack in packs:
            for scene in pack.scenes:
                for beat in scene.beats:
                    for effect in beat.effects:
                        if effect.effect == "PAYOFF_SETTLEMENT" and effect.debt_id not in known:
                            raise ValueError(
                                f"pack {pack.episode_number} settles unknown debt "
                                f"{effect.debt_id} (absent from the bound ledger)"
                            )


# --- the slug registry (D6) ------------------------------------------------------------------------

#: slug -> the record model whose ``contract_type`` it is. One vocabulary with
#: the M/0080 CHECK and the uuid5 derivations; ``StoryV3Store`` translates here.
STORY_V3_RECORD_MODELS: dict[str, type[V3StoryRecord]] = {
    "intake": ConceptIntakeV3,
    "proposals": ProposalRoundV3,
    "bible": SeasonBibleV3,
    "character": CharacterProfile,
    "episode": EpisodePackV3,
    "continuity": ContinuityStateV3,
    "critic": CriticReportV3,
    "demands": SeasonDemandListV3,
    "seam": ExtensionSeamV3,
    "story-lock": StoryLockBindingV3,
}


def story_v3_slug(record: V3StoryRecord) -> str:
    """The record's slug (the CHECK vocabulary) — refused when unknown."""
    for slug, model in STORY_V3_RECORD_MODELS.items():
        if type(record) is model:
            return slug
    raise ValueError(f"{type(record).__name__} is not a registered V3 story record model")


# --- the story_v3.* job step inputs and work identity (§6, C-M20/B1-6/B1-11) ------------------------

CriticRepairOrigin = Literal["automatic", "human-revise"]


class _StoryV3StepFields(ContractModel):
    """The fields every ``story_v3.*`` step input carries beside the V3 fence
    base (A3 §2.2): the round (B1-6 — every key formula needs one), the
    generation-round identity (PB-2) and the frozen intake reference."""

    round: PositiveInt
    generation_round: PositiveInt
    intake_ref: RecordRef


class ProposeStepInput(V3ScopedStepInput, _StoryV3StepFields):
    """``story_v3.propose`` (B2's handler): the scope's proposal round — the
    round never resets (OB-14)."""


class BibleStepInput(V3ScopedStepInput, _StoryV3StepFields):
    """``story_v3.bible`` (B3's handler): the scoped bible generation round."""

    lock_authority: LockAuthorityV3


class PromoteProfileStepInput(V3ScopedStepInput, _StoryV3StepFields):
    """``story_v3.promote_profile`` (B3's handler): carries its own round (B1-6
    — the key formula needs one; the round of the bible generation whose
    finalization promoted the role)."""

    character_key: Identifier


class PlanEpisodeStepInput(V3ScopedStepInput, _StoryV3StepFields):
    """``story_v3.plan_episode`` (B4's handler): the episode's planning round."""

    episode_number: int = Field(ge=V3_LIMITS.episode_number_min, le=V3_LIMITS.episode_number_max)
    lock_authority: LockAuthorityV3
    bible_version: PositiveInt


class SeasonCriticStepInput(V3ScopedStepInput, _StoryV3StepFields):
    """``story_v3.season_critic`` (B5's handler): the season-critic round. A
    repair round persists its origin and its authorized episode set (PB-4); the
    initial pass carries neither (``repair_origin`` None)."""

    repair_origin: CriticRepairOrigin | None = None
    authorized_episode_numbers: tuple[int, ...] = ()

    @field_validator("authorized_episode_numbers")
    @classmethod
    def _bound_episode_numbers(cls, value: tuple[int, ...]) -> tuple[int, ...]:
        for n in value:
            if not V3_LIMITS.episode_number_min <= n <= V3_LIMITS.episode_number_max:
                raise ValueError(f"episode number {n} outside 1-8999 (OF-3)")
        if len(set(value)) != len(value):
            raise ValueError("authorized episode numbers must be distinct")
        return value


#: the five registered ``story_v3.*`` job types (D6; handlers land B2-B5).
STORY_V3_JOB_TYPES: tuple[str, ...] = (
    "story_v3.propose",
    "story_v3.bible",
    "story_v3.promote_profile",
    "story_v3.plan_episode",
    "story_v3.season_critic",
)


def story_v3_logical_work_id(
    kind: Literal["propose", "bible", "plan", "profile", "season-critic"],
    scope: UUID,
    *,
    n: int | None = None,
    character_key: str | None = None,
) -> str:
    """The stable work identity (phase-B §7.1): ``propose:<scope>``,
    ``bible:<scope>``, ``plan:<scope>:<n>``, ``profile:<scope>:<character_key>``,
    ``season-critic:<scope>`` — rounds never enter the work ID."""
    text = str(scope)
    if kind == "propose":
        return f"propose:{text}"
    if kind == "bible":
        return f"bible:{text}"
    if kind == "plan":
        if n is None:
            raise ValueError("plan work needs the episode number n")
        return f"plan:{text}:{n}"
    if kind == "profile":
        if character_key is None:
            raise ValueError("profile work needs the character_key")
        return f"profile:{text}:{character_key}"
    if kind == "season-critic":
        return f"season-critic:{text}"
    raise ValueError(f"unknown story_v3 work kind {kind!r}")


def story_v3_semantic_key(
    job_type: str,
    scope: UUID,
    *,
    round: int,
    generation_round: int,
    n: int | None = None,
    lock_authority: LockAuthorityV3 | Mapping[str, object] | None = None,
    bible_version: int | None = None,
    character_key: str | None = None,
) -> str:
    """The ``jobs.semantic_key`` formula (§6): work identity + round +
    generation-round identity — ``plan`` adds ``(scope, n, LOCK authority, bible
    version, round, generation_round)``. A Revise's round *k+1* and a
    terminal-retry's advanced generation round never collide with the failed
    attempt's key (C-M1; keys are UNIQUE, M/0001:78)."""
    if job_type not in STORY_V3_JOB_TYPES:
        raise ValueError(f"unknown story_v3 job type {job_type!r}")
    for name, value in (("round", round), ("generation_round", generation_round)):
        if type(value) is not int or value < 1:
            raise ValueError(f"{name} must be a positive integer")
    if job_type == "story_v3.plan_episode":
        if n is None or lock_authority is None or bible_version is None:
            raise ValueError("plan keys need n, lock_authority and bible_version")
        if not isinstance(lock_authority, LockAuthorityV3):
            lock_authority = LockAuthorityV3.model_validate(lock_authority)
        return (
            f"{job_type}:{scope}:{n}:{lock_authority.proposal_content_sha256}"
            f":{lock_authority.approval_event_id}:b{bible_version}"
            f":r{round}:g{generation_round}"
        )
    if job_type == "story_v3.promote_profile":
        if character_key is None:
            raise ValueError("promote_profile keys need the character_key")
        return f"{job_type}:{scope}:{character_key}:r{round}:g{generation_round}"
    return f"{job_type}:{scope}:r{round}:g{generation_round}"


__all__ = [
    "BibleStepInput",
    "CriticRepairOrigin",
    "PlanEpisodeStepInput",
    "PromoteProfileStepInput",
    "ProposeStepInput",
    "SeasonCriticStepInput",
    "STORY_V3_JOB_TYPES",
    "BIBLE_FREE_TEXT_SECTIONS",
    "BIBLE_SECTION_PATHS",
    "BeatEffect",
    "BibleLocation",
    "BibleSection",
    "CallToActionV3",
    "CharacterProfile",
    "CharacterProfileFields",
    "ConceptIntakeV3",
    "ContinuityCharacterV3",
    "ContinuityPropV3",
    "ContinuityStateFields",
    "ContinuityStateV3",
    "CriticFindingV3",
    "CriticReportV3",
    "CriticTargetV3",
    "DialogueLineV3",
    "DemandKind",
    "DemandUsageV3",
    "Emotion",
    "EpisodePackV3",
    "EpisodeSceneV3",
    "ExtensionSeamV3",
    "ExtrasRole",
    "Framing",
    "InitialContinuity",
    "IntakeMode",
    "LockAuthorityV3",
    "LocationLightStateV3",
    "LocationRefV3",
    "LogicalDemandV3",
    "PackBeatV3",
    "PayoffSettlementEffect",
    "PsychologyByState",
    "PsychologyEntryV3",
    "ProposalCastBrief",
    "ProposalRoundV3",
    "RecapEntry",
    "RecapPlan",
    "RecordRef",
    "SeamThreadV3",
    "SeasonBibleV3",
    "SeasonDemandListV3",
    "SeasonProposalV3",
    "SeasonStoryLedgerV3",
    "SecretLedgerV3",
    "StoryLockBindingV3",
    "StoryTimeV3",
    "STORY_V3_NS",
    "STORY_V3_RECORD_MODELS",
    "STORY_V3_SLUGS",
    "TbdEntry",
    "Tier",
    "TierTableEntryV3",
    "V3_EMOTIONS",
    "V3_LIMITS",
    "V3ProductionLimits",
    "V3StoryPayload",
    "V3StoryRecord",
    "VisibleCastEntry",
    "WardrobeChangeEffect",
    "WardrobeHistoryEntryV3",
    "WardrobeRefV3",
    "story_v3_slug",
    "story_v3_logical_work_id",
    "story_v3_semantic_key",
    "v3_demand_id",
    "v3_story_record_id",
    "validate_v3_season_story_ledger",
    "verify_binding_continuity",
    "verify_v3_record_hash",
]

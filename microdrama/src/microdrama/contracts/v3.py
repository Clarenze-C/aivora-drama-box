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

from pydantic import Field, field_validator, model_validator

from microdrama.contracts.enums import ApprovalAction, DeferReason, GateType
from microdrama.contracts.primitives import (
    ContractModel,
    IdempotencyKey,
    Revision,
    Sha256Hex,
    UtcDateTime,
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
    # B1 §5 D2 (B1-7): the five phase-B decision-target kinds, serialized with
    # their own explicit lowercase wire values beside A1's unchanged six.
    PROPOSAL = "proposal"
    EPISODE_PLAN = "episode_plan"
    BIBLE_SECTION = "bible_section"
    SEAM = "seam"
    TIER = "tier"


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
    # B1 §5 D2 (B1-7): the decision target. Absent for A1's existing gates by
    # enforcement, not convention — the validator requires the proposal target on
    # a LOCK Approve (the SEASON_CONCEPT gate, phase-B §3.3) and rejects a
    # non-null target on every gate/action combination that defines none.
    target: RevisionNoteTarget | None = None

    @model_validator(mode="after")
    def _decision_rules(self) -> V3DecisionCommand:
        if self.action not in V3_GATE_ACTIONS[self.gate]:
            raise ValueError(f"{self.action.value} is not a valid action for {self.gate.value}")
        if (self.gate is GateType.EPISODE_FINAL) != (self.episode_id is not None):
            raise ValueError("an episode id is given exactly when the gate is EPISODE_FINAL")
        if self.extension_id is not None and self.gate is GateType.EPISODE_FINAL:
            raise ValueError("extension identity belongs to season-scope gates only")
        # D2 target rules (phase-B §3.3): the LOCK decision is the V3
        # SEASON_CONCEPT gate — its Approve names the proposal it approves,
        # {kind: PROPOSAL, id: proposal_id}, validated against the bound round's
        # slots by the B2 Approve callback. No other gate/action combination
        # defines a decision target (a STORY LOCK Approve carries none,
        # phase-B §5.3 — its Revise targets ride notes), so a non-null target is
        # refused there.
        if self.gate is GateType.SEASON_CONCEPT and self.action is ApprovalAction.APPROVE:
            if self.target is None or self.target.kind is not RevisionTargetKind.PROPOSAL:
                raise ValueError(
                    "a LOCK approve (SEASON_CONCEPT) carries its decision target "
                    "{kind: PROPOSAL, id: proposal_id}"
                )
        elif self.target is not None:
            raise ValueError(
                "a decision target rides a LOCK approve (SEASON_CONCEPT) only; "
                "Revise targets belong to its notes"
            )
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
    "BOT_EVENT_TYPES",
    "NOTIFICATION_EVENT_SCHEMAS",
    "OPS_EDGE_EVENT_TYPES",
    "AffectedScopeModel",
    "AmendmentAppliedPayload",
    "AmendmentClosure",
    "AmendmentCostEstimate",
    "AmendmentImpact",
    "AmendmentRoot",
    "AmendmentTriggerKind",
    "BudgetStateV3",
    "BudgetThresholdPayload",
    "BufferBlock",
    "BufferLowPayload",
    "EpisodeBoardRow",
    "GateWaitingPayload",
    "InvalidationUnitModel",
    "LlmRouteEdgePayload",
    "LlmRouteProbeBlock",
    "PicksWaitingPayload",
    "ReleaseFailedPayload",
    "ReleasePartialPayload",
    "ReleasePublishedPayload",
    "ReleaseTodayRow",
    "ReviewReadyPayload",
    "RevisionNoteTarget",
    "RevisionTargetKind",
    "SchedulerHealthBlock",
    "SeasonRevisionNote",
    "SloBelowPayload",
    "SloBlock",
    "SummaryDailyPayload",
    "TabPrimaryAction",
    "TabProgress",
    "TabStatus",
    "TabVector",
    "TrackBlockedPayload",
    "TrackCancelledPayload",
    "TrackRewoundPayload",
    "TrackWaitStartedPayload",
    "V3AmendmentConfirmCommand",
    "V3AmendmentPlanRequest",
    "V3DecisionCommand",
    "V3SeasonProgress",
    "V3ScopedStepInput",
    "WaitingItem",
    "WaitRow",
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


# --- A4 (§3.5): the amendment coordinator's contracts --------------------------------------------
#
# Plan is a pure computation (no writes): it returns the exact impact the operator
# sees — ``impact_sha256`` over the canonical bytes of A4 note §3.4. Confirm repeats
# the shown hash and the scope's display revision; the apply recomputes the impact
# under its FOR UPDATE locks and refuses a stale one (spec §7.3).


class AmendmentTriggerKind(StrEnum):
    OPERATOR = "OPERATOR"  # phase A's only writer: a human-confirmed amendment
    GATE_REVISION = "GATE_REVISION"  # F's Revise-driven trigger, reserved now


class AmendmentRoot(ContractModel):
    """One changed root, typed like a revision-note target (§3.1)."""

    kind: RevisionTargetKind
    id: UUID


class InvalidationUnitModel(VersionedPayload):
    """One invalidated dependent, attributed to its episode (None = season-level)."""

    provider: str = Field(min_length=1, max_length=40)
    unit_kind: str = Field(min_length=1, max_length=40)
    unit_id: str = Field(min_length=1, max_length=200)
    episode_id: UUID | None = None


class AffectedScopeModel(VersionedPayload):
    kind: Literal["season", "episode", "extension"]
    id: UUID


class AmendmentClosure(VersionedPayload):
    invalidated: list[InvalidationUnitModel] = Field(default_factory=list)
    affected_scopes: list[AffectedScopeModel] = Field(min_length=1)
    superseded_approvals: list[UUID] = Field(default_factory=list)


class AmendmentCostEstimate(VersionedPayload):
    """A deterministic estimate from the closure — recorded for the impact screen;
    no budget row is read or written (A2's cap amendments are a different thing)."""

    units: dict[str, int] = Field(default_factory=dict)
    affected_scopes: int = Field(ge=0)
    superseded_approvals: int = Field(ge=0)
    unit_price_micro_usd: dict[str, int] = Field(default_factory=dict)
    estimated_micro_usd: int = Field(ge=0)


class V3AmendmentPlanRequest(VersionedPayload):
    season_id: UUID
    episode_id: UUID | None = None
    extension_id: UUID | None = None
    trigger_kind: AmendmentTriggerKind = AmendmentTriggerKind.OPERATOR
    trigger_ref: str | None = Field(default=None, max_length=200)
    changed_roots: list[AmendmentRoot] = Field(min_length=1)
    rewind_to: str | None = Field(default=None, max_length=40)
    reason: str = Field(min_length=1, max_length=2000)

    @model_validator(mode="after")
    def _scope_rules(self) -> V3AmendmentPlanRequest:
        if self.episode_id is not None and self.extension_id is not None:
            raise ValueError("an amendment names one scope: episode or extension, not both")
        if self.trigger_kind is AmendmentTriggerKind.GATE_REVISION and not self.trigger_ref:
            raise ValueError("a gate-revision amendment cites its triggering decision")
        return self


class V3AmendmentConfirmCommand(V3AmendmentPlanRequest):
    """Confirm = the plan's content + what the operator saw and must repeat."""

    expected_revision: Revision  # the scope's display revision on the shown impact
    impact_sha256: Sha256Hex
    idempotency_key: IdempotencyKey


class AmendmentImpact(VersionedPayload):
    """The plan response: exactly the fields ``impact_sha256`` covers (§3.4), the
    hash itself, and the scope identities for display."""

    season_id: UUID
    episode_id: UUID | None = None
    extension_id: UUID | None = None
    scope_revision: Revision
    scope_content_revision: Revision
    trigger_kind: AmendmentTriggerKind
    trigger_ref: str | None = None
    rewind_to: str | None = None
    changed_roots: list[AmendmentRoot]
    prior_amendments: Revision
    closure: AmendmentClosure
    cost_estimate: AmendmentCostEstimate
    impact_sha256: Sha256Hex


class AmendmentAppliedPayload(VersionedPayload):
    """The ``amendment.applied`` event payload (§5 step 4): what changed, what was
    superseded, what was fenced — published media is never in this list."""

    amendment_id: UUID
    season_id: UUID
    episode_id: UUID | None = None
    extension_id: UUID | None = None
    scope: Literal["season", "episode", "extension"]
    rewind_to: str | None = None
    impact_sha256: Sha256Hex
    affected_scopes: list[AffectedScopeModel]
    superseded_approvals: list[UUID]
    cancelled_jobs: list[UUID]
    invalidated_posts: list[UUID]
    confirmed_by_owner_id: UUID


# --- A5 (§1 of the design note): the UI shell's typed progress surfaces ---------------------------
#
# The TabVector is the ONE read model every V3 screen renders: per tab — the status
# (exactly SPEC §3.2's seven), the progress denominator with its basis, the single
# primary-action descriptor (N18: at most one, enabled or disabled-with-reason) and
# the unavailable-phase marker. Statuses resolve through the note §2 rule order;
# waits and non-terminal jobs attach to the track's current tab, an open gate
# activation to its own gate's tab (open vs unopened, §2.5).


class TabStatus(StrEnum):
    """SPEC §3.2's seven tab statuses, exactly."""

    NOT_STARTED = "not_started"
    RUNNING = "running"
    WAITING_FOR_YOU = "waiting_for_you"
    DONE = "done"
    LOCKED = "locked"
    WAITING_FOR_QUOTA = "waiting_for_quota"
    BLOCKED = "blocked"


class TabProgress(ContractModel):
    """The tab's denominator, always explained; indeterminate is never fabricated."""

    required: int = Field(default=0, ge=0)
    accepted: int = Field(default=0, ge=0)
    progress_bp: int | None = Field(default=None, ge=0, le=10_000)
    basis: str = ""


class TabPrimaryAction(ContractModel):
    """N18: exactly one primary action per tab. ``Next`` only navigates past a
    completed automatic stage and never approves; only gate buttons advance gates."""

    label: str = Field(min_length=1, max_length=80)
    route: str = Field(min_length=1, max_length=300)
    enabled: bool
    disabled_reason: str | None = Field(default=None, max_length=300)


class TabVector(VersionedPayload):
    tab: str = Field(min_length=1, max_length=8)  # "1".."10" | "launch"
    label: str = Field(min_length=1, max_length=80)  # the operator's names (N19)
    scope: Literal["season", "episode"]
    status: TabStatus
    status_reason: str | None = Field(default=None, max_length=300)
    progress: TabProgress = Field(default_factory=TabProgress)
    primary_action: TabPrimaryAction
    gate: GateType | None = None
    unavailable_reason: str | None = Field(default=None, max_length=300)
    waiting_for_you: bool = False  # the badge (R-11.4); True iff rule 2 fired


class WaitingItem(VersionedPayload):
    """One open gate activation: the Home list and the badge's shared source."""

    gate: GateType
    season_id: UUID
    episode_id: UUID | None = None
    extension_id: UUID | None = None
    activation_id: UUID
    binding_sha256: str
    opened_at: UtcDateTime
    decide_route: str  # A1's decision screen for this activation


class WaitRow(VersionedPayload):
    """One track_waits row as displayed (several show together, §3)."""

    track: str
    wait_kind: str
    effective_at: UtcDateTime | None = None  # retry_at for WAITING_* kinds
    job_id: UUID | None = None
    operation_id: UUID | None = None
    cause: str | None = None
    episode_id: UUID | None = None
    extension_id: UUID | None = None
    dismissed: bool = False


class BudgetStateV3(VersionedPayload):
    """Home's budget state + the season total vs budget (R-11.5) — never a sum
    across SPEC §11's families; the Costs screen carries the full panels."""

    phase: str
    committed_micro_usd: int = Field(ge=0)
    setup_committed_micro_usd: int = Field(ge=0)
    effective_cap_micro_usd: int = Field(ge=0)
    forecast_micro_usd: int = Field(ge=0)
    capacity_micro_usd: int = Field(ge=0)
    paid_dispatch_blocked: bool = False


class ReleaseTodayRow(VersionedPayload):
    """One platform post of the season scheduled today (OQ-A1: UTC date)."""

    post_id: UUID
    episode_id: UUID
    platform: str
    release_slot: str
    state: str
    local_time: str
    iana_zone: str
    scheduled_utc: UtcDateTime


class EpisodeBoardRow(VersionedPayload):
    """One episode of the board: the mini-stepper for tabs 5–9 (the same rule
    order, computed for THIS episode) plus its own status text."""

    episode_id: UUID
    episode_number: int
    production_state: str
    release_state: str
    cancelled: bool
    revision: int = Field(ge=0)
    mini: list[TabStatus] = Field(min_length=5, max_length=5)  # tabs 5..9


class V3SeasonProgress(VersionedPayload):
    """``GET /ui/v3/seasons/{id}/progress.json`` — the poll payload. Plain reads
    (A4's plan precedent: no locks); the mutation fence is the staleness backstop."""

    season_id: UUID
    scope_revision: Revision
    content_revision: Revision
    planning_state: str
    release_state: str
    tabs: list[TabVector] = Field(min_length=11, max_length=11)
    waiting_for_you: list[WaitingItem]
    waits: list[WaitRow]
    budget: BudgetStateV3
    today_releases: list[ReleaseTodayRow]
    episodes: list[EpisodeBoardRow]
    selected_episode_id: UUID | None = None


# --- A6a (§8.4): the notification event registry's payload schemas --------------------------------
#
# One payload model per registered event name (plus GD3's two ops edge records, which
# share LlmRouteEdgePayload). Blocks (health/buffer/slo/probe) stay nested: they are
# parts of their payload, not independently published contracts. Every number is an
# integer (N6-5) — canonical JSON and the persistence guards reject anything else.


def _bangkok_date(value: str) -> str:
    from datetime import date

    try:
        parsed = date.fromisoformat(value)
    except ValueError as exc:
        raise ValueError(f"not an ISO calendar date: {value!r}") from exc
    if parsed.isoformat() != value:
        raise ValueError(f"not a normalised ISO date: {value!r}")
    return value


class GateWaitingPayload(VersionedPayload):
    """``gate.waiting``: a gate activation is open and waiting for a human decision."""

    season_id: UUID
    episode_id: UUID | None = None
    extension_id: UUID | None = None
    gate: GateType
    activation_id: UUID
    opened_at: UtcDateTime
    revision: int = Field(ge=0)


class PicksWaitingPayload(VersionedPayload):
    """``picks.waiting``: picks or voice uploads are needed before work can continue."""

    season_id: UUID
    episode_id: UUID | None = None
    need: Literal["picks", "voice_uploads"]
    pending_count: int = Field(ge=0)
    due_at: UtcDateTime | None = None
    detail: str = Field(default="", max_length=500)


class ReviewReadyPayload(VersionedPayload):
    """``review.ready``: an episode is ready for its review decision."""

    season_id: UUID
    episode_id: UUID
    gate: GateType
    ready_at: UtcDateTime


class ReleasePublishedPayload(VersionedPayload):
    """``release.published``: every platform of the episode's release went out."""

    season_id: UUID
    episode_id: UUID
    platforms: list[str] = Field(min_length=1)
    post_ids: list[UUID] = Field(min_length=1)
    published_at: UtcDateTime


class ReleaseFailedPayload(VersionedPayload):
    """``release.failed``: the release (or one of its platforms) failed."""

    season_id: UUID
    episode_id: UUID | None = None
    platform: str | None = None
    reason: str = Field(min_length=1, max_length=2000)
    job_id: UUID | None = None
    failed_at: UtcDateTime


class ReleasePartialPayload(VersionedPayload):
    """``release.partial``: some platforms published, at least one failed."""

    season_id: UUID
    episode_id: UUID
    succeeded_platforms: list[str] = Field(min_length=1)
    failed_platforms: list[str] = Field(min_length=1)
    post_ids: list[UUID] = Field(min_length=1)
    partial_at: UtcDateTime

    @model_validator(mode="after")
    def _partial_rules(self) -> ReleasePartialPayload:
        if set(self.succeeded_platforms) & set(self.failed_platforms):
            raise ValueError("a platform cannot be both succeeded and failed")
        return self


class TrackWaitStartedPayload(VersionedPayload):
    """``track.wait_started`` — one name, two closed shapes (GD2).

    Per-job (A's own shape): ``season_id`` + ``track`` required, cause in the runtime
    ``DeferReason`` vocabulary, no ``edges``. Scope-level jobless variant (GD2):
    ``scope='route:dramabox-llm'``, cause ``QUOTA_UNREADABLE``/``PACE_WEEK``, optional
    ``retry_at``, ``edges='rising'`` and no season/episode/track/job at all — exactly
    one event per route pause episode (the emitter's duty).
    """

    scope: Literal["route:dramabox-llm"] | None = None
    season_id: UUID | None = None
    episode_id: UUID | None = None
    extension_id: UUID | None = None
    track: Literal["planning", "production", "release"] | None = None
    cause: str = Field(min_length=1, max_length=60)
    retry_at: UtcDateTime | None = None
    edges: Literal["rising"] | None = None
    job_id: UUID | None = None
    revision: int | None = Field(default=None, ge=0)

    @model_validator(mode="after")
    def _one_shape(self) -> TrackWaitStartedPayload:
        route_causes = {"QUOTA_UNREADABLE", "PACE_WEEK"}
        job_causes = {reason.value for reason in DeferReason}
        if self.scope is not None:
            if any(
                value is not None
                for value in (
                    self.season_id,
                    self.episode_id,
                    self.extension_id,
                    self.track,
                    self.job_id,
                )
            ):
                raise ValueError("the route variant names the route only — no season, track or job")
            if self.cause not in route_causes:
                raise ValueError("the route variant's cause is QUOTA_UNREADABLE or PACE_WEEK")
            if self.edges != "rising":
                raise ValueError("the route variant carries its rising edge")
        else:
            if self.season_id is None or self.track is None:
                raise ValueError("the per-job shape names its season and track")
            if self.edges is not None:
                raise ValueError("edges belong to the route variant only")
            if self.cause not in job_causes:
                raise ValueError("the per-job cause is a runtime DeferReason value")
        return self


class TrackBlockedPayload(VersionedPayload):
    """``track.blocked``: the scope's track is blocked (overrun, reconcile, fence…)."""

    season_id: UUID
    episode_id: UUID | None = None
    extension_id: UUID | None = None
    track: Literal["planning", "production", "release"]
    blocked_kind: str = Field(min_length=1, max_length=60)
    detail: str = Field(min_length=1, max_length=2000)
    job_id: UUID | None = None
    blocked_at: UtcDateTime


class BudgetThresholdPayload(VersionedPayload):
    """``budget.threshold_reached`` (integer ``threshold_pct``, scope, revision;
    deduped per crossing — the emitter's unique-event-identity duty)."""

    threshold_pct: int = Field(ge=1, le=100)
    season_id: UUID
    episode_id: UUID | None = None
    revision: int = Field(ge=0)
    committed_micro_usd: int = Field(ge=0)
    cap_micro_usd: int = Field(ge=0)
    crossed_at: UtcDateTime


# --- the A6b trio (OQ-5, N6R2-4): summary.daily / buffer.low / slo.below --------------------------
#
# The accepted contract the scheduler emits against: unavailable-metric representation
# (available iff value, reason iff not), reporting scope and claimed summary date,
# execution timestamps, aggregate/correlation identity (firing_id), deep-link inputs
# (link_path prefixed by the configurable base URL). Integer-only (N6-5).


class SchedulerHealthBlock(ContractModel):
    last_success_age_s: int | None = Field(default=None, ge=0)  # None = never succeeded
    interval_s: int = Field(ge=1)
    healthy: bool
    errors_24h: int = Field(ge=0)


class BufferBlock(ContractModel):
    available: bool
    days_ahead: int | None = Field(default=None, ge=0)
    target_days: int = Field(default=3, ge=1)
    alert_below_days: int = Field(default=2, ge=0)
    reason: Literal["GATE_INACTIVE"] | None = None

    @model_validator(mode="after")
    def _availability(self) -> BufferBlock:
        if self.available != (self.days_ahead is not None):
            raise ValueError("days_ahead is present exactly when the metric is available")
        if self.available == (self.reason is not None):
            raise ValueError("an unavailable metric carries its reason; an available one does not")
        return self


class SloBlock(ContractModel):
    available: bool
    approved_count: int | None = Field(default=None, ge=0)
    window_days: int | None = Field(default=None, ge=1)
    required_numerator: int = Field(default=5, ge=1)
    required_denominator: int = Field(default=4, ge=1)
    catchup_count: int | None = Field(default=None, ge=0)
    catchup_window_days: int = Field(default=2, ge=1)
    reason: Literal["GATE_INACTIVE"] | None = None

    @model_validator(mode="after")
    def _availability(self) -> SloBlock:
        values = (self.approved_count, self.window_days, self.catchup_count)
        present = [value is not None for value in values]
        # C8 (#476b): all-or-none — a PARTIALLY populated unavailable metric (only
        # approved_count) fails exactly like a value without availability
        if any(present) != all(present) or self.available != all(present):
            raise ValueError("the SLO values are all present exactly when the metric is available")
        if self.available == (self.reason is not None):
            raise ValueError("an unavailable metric carries its reason; an available one does not")
        return self


class SummaryDailyPayload(VersionedPayload):
    """``summary.daily`` (the 09:00 Bangkok calendar summary): health plus both metrics,
    each carrying its own availability."""

    summary_date: str
    evaluated_at: UtcDateTime
    season_ids: list[UUID] = Field(min_length=1)
    firing_id: UUID
    link_path: str = Field(min_length=1, max_length=200)
    health: SchedulerHealthBlock
    buffer: BufferBlock
    slo: SloBlock

    @field_validator("summary_date")
    @classmethod
    def _real_date(cls, value: str) -> str:
        return _bangkok_date(value)


class BufferLowPayload(VersionedPayload):
    """``buffer.low``: the approved-ahead buffer fell below the alert line."""

    summary_date: str
    evaluated_at: UtcDateTime
    season_ids: list[UUID] = Field(min_length=1)
    firing_id: UUID
    link_path: str = Field(min_length=1, max_length=200)
    days_ahead: int = Field(ge=0)
    target_days: int = Field(default=3, ge=1)
    alert_below_days: int = Field(default=2, ge=0)

    @field_validator("summary_date")
    @classmethod
    def _real_date(cls, value: str) -> str:
        return _bangkok_date(value)


class SloBelowPayload(VersionedPayload):
    """``slo.below``: rolling-window throughput under the 1.25/day line, cross-multiplied
    (``required_denominator × approved_count < required_numerator × window_days`` — no
    division anywhere; the validator asserts the event fires only when actually below)."""

    summary_date: str
    evaluated_at: UtcDateTime
    season_ids: list[UUID] = Field(min_length=1)
    firing_id: UUID
    link_path: str = Field(min_length=1, max_length=200)
    approved_count: int = Field(ge=0)
    window_days: int = Field(ge=1)
    required_numerator: int = Field(default=5, ge=1)
    required_denominator: int = Field(default=4, ge=1)
    catchup_count: int = Field(default=0, ge=0)
    catchup_window_days: int = Field(default=2, ge=1)

    @field_validator("summary_date")
    @classmethod
    def _real_date(cls, value: str) -> str:
        return _bangkok_date(value)

    @model_validator(mode="after")
    def _actually_below(self) -> SloBelowPayload:
        if (
            self.required_denominator * self.approved_count
            >= self.required_numerator * self.window_days
        ):
            raise ValueError("slo.below fires only when the cross-multiplied boundary is breached")
        return self


class LlmRouteProbeBlock(ContractModel):
    readable: bool
    read_at: UtcDateTime
    week_bp_per_day_left: int | None = Field(default=None, ge=0)
    error: str | None = Field(default=None, max_length=500)


class LlmRouteEdgePayload(VersionedPayload):
    """GD3's ops edge records ``ops.llm_route_paused`` / ``ops.llm_route_resumed``:
    registered here, command-audit appends on the transactional event log — **never bot
    events** (the resumed edge is never a notification)."""

    route: str = Field(min_length=1, max_length=60)
    cause: Literal["QUOTA_UNREADABLE", "PACE_WEEK"] | None = None
    retry_at: UtcDateTime | None = None
    probe: LlmRouteProbeBlock


#: The A6a event registry (spec §8.4 + GD2's variant + GD3's edges + the A6b trio):
#: event name -> payload schema. Delivery (the bot handler) consults BOT_EVENT_TYPES.
NOTIFICATION_EVENT_SCHEMAS: dict[str, type[VersionedPayload]] = {
    "gate.waiting": GateWaitingPayload,
    "picks.waiting": PicksWaitingPayload,
    "review.ready": ReviewReadyPayload,
    "release.published": ReleasePublishedPayload,
    "release.failed": ReleaseFailedPayload,
    "release.partial": ReleasePartialPayload,
    "track.wait_started": TrackWaitStartedPayload,
    "track.blocked": TrackBlockedPayload,
    "budget.threshold_reached": BudgetThresholdPayload,
    "buffer.low": BufferLowPayload,
    "slo.below": SloBelowPayload,
    "summary.daily": SummaryDailyPayload,
    "ops.llm_route_paused": LlmRouteEdgePayload,
    "ops.llm_route_resumed": LlmRouteEdgePayload,
}

#: The names the Dramabox Bot handler delivers (spec §8.4's list).
BOT_EVENT_TYPES: frozenset[str] = frozenset(
    {
        "gate.waiting",
        "picks.waiting",
        "review.ready",
        "release.published",
        "release.failed",
        "release.partial",
        "track.wait_started",
        "track.blocked",
        "budget.threshold_reached",
        "buffer.low",
        "slo.below",
        "summary.daily",
    }
)

#: GD3's ops edge records: registered with schemas, never notified.
OPS_EDGE_EVENT_TYPES: frozenset[str] = frozenset({"ops.llm_route_paused", "ops.llm_route_resumed"})

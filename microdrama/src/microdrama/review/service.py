"""Gate 1 (season concept) and Gate 2 (episode final) decisions and the review views.

Only an authenticated human owner can decide (``require_human_owner``). Every decision runs inside
``IdempotencyService.execute``: the idempotency record, the approval row, the state changes and the
enqueued job commit or roll back together. Nothing here approves on a timer; a non-human principal
is refused before anything is read or written.

Gate 2 APPROVE order (contract of T008):
  record approval -> package APPROVED (DB checks the binding) -> identity-lock hook (episode one,
  same transaction) -> episode RELEASE_APPROVED (DB needs the APPROVED package) -> enqueue
  ``publish.schedule_release``.
Gate 2 REVISE: record -> episode to the repair stage implied by the most upstream feedback category
  -> qa_cycle + 1 -> package REVISED -> enqueue ``qa.plan_repairs``. The revised episode returns to
  this same gate with a new package version.
Gate 2 REJECT: record -> package REJECTED -> episode outcome REJECTED.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any
from uuid import UUID

from pydantic import BaseModel, ValidationError

from microdrama.budget import BudgetService
from microdrama.contracts.enums import (
    ApprovalAction,
    EpisodeOutcome,
    EpisodeState,
    FeedbackCategory,
    GateType,
    ManagementActionKind,
    RightsSubjectKind,
    SeasonState,
)
from microdrama.contracts.errors import (
    GateNotReady,
    InvalidTransition,
    NotFound,
    SchemaInvalid,
    StaleRevision,
)
from microdrama.contracts.hashing import canonical_hash
from microdrama.contracts.infra import Clock, IdGenerator, ObjectStore
from microdrama.contracts.jobs import EpisodeStepInput, SeasonStepInput
from microdrama.contracts.media import CaptionTrack, HookExperiment
from microdrama.contracts.principals import Principal
from microdrama.contracts.qa import CoverageWindow, ObservationReport, QAFinding
from microdrama.contracts.release import CostSummary, ReleasePackage
from microdrama.contracts.routes import (
    CommandAccepted,
    EpisodeReviewView,
    ReviewMediaLink,
    SeasonProposalSummary,
    SeasonView,
)
from microdrama.contracts.season import ApprovalCommand, ManagementPolicy, SeasonScope
from microdrama.contracts.v2 import (
    ApprovedMetadataPolicy,
    ApprovedSlotMetadata,
    ReleaseApprovalManifest,
    RightsGrant,
    RightsStatus,
)
from microdrama.core.approvals import record_approval_event
from microdrama.core.auth import require_human_owner
from microdrama.core.hooks import ApprovalHook
from microdrama.core.idempotency import CommandResult, IdempotencyService
from microdrama.core.jobs import JobService
from microdrama.core.state_machine import (
    set_episode_outcome,
    transition_episode,
    transition_season,
)
from microdrama.core.workflow import require_workflow
from microdrama.persistence.db import Database, Tx, update_with_revision
from microdrama.review.gate_conditions import (
    ReleaseConditionsFn,
    approved_scope,
    episode_findings,
    finding_blocks,
    gate2_blockers,
)
from microdrama.review.packages import (
    PackageStatus,
    StoredPackage,
    current_package,
    current_release_approval_manifest,
    record_package_decision,
    store_approved_slot_metadata,
    store_release_approval_manifest,
)
from microdrama.review.progress import (
    EpisodeProgressView,
    ProgressProjection,
    SeasonProgressView,
)
from microdrama.review.scope import (
    owner_season_rows,
    require_asset_access,
    require_episode_access,
    require_season_access,
    scoped_owner_id,
    season_is_owned_by,
)
from microdrama.review.signin import SIGNIN_TOKEN_TTL_SECONDS, SignInTokens

if TYPE_CHECKING:  # pragma: no cover - typing only; forms imports this module at runtime
    from microdrama.review.forms import Gate2CoverChoice, Gate2MetadataForm, Gate2SlotForm

# Repair stages in pipeline order; the smallest affected stage is the one a revision returns to.
_STAGE_RANK: tuple[EpisodeState, ...] = (
    EpisodeState.SCRIPTING,
    EpisodeState.REFERENCES,
    EpisodeState.RENDERING,
    EpisodeState.ASSEMBLING,
)
_STAGE_BY_CATEGORY: dict[FeedbackCategory, EpisodeState] = {
    FeedbackCategory.MOTIVATION: EpisodeState.SCRIPTING,
    FeedbackCategory.THAI_DIALOGUE: EpisodeState.REFERENCES,
    FeedbackCategory.IDENTITY_VOICE: EpisodeState.REFERENCES,
    FeedbackCategory.CONTINUITY_PROPS: EpisodeState.RENDERING,
    FeedbackCategory.SUBTITLES: EpisodeState.ASSEMBLING,
    FeedbackCategory.PACING: EpisodeState.ASSEMBLING,
    FeedbackCategory.SOUND: EpisodeState.ASSEMBLING,
    FeedbackCategory.OTHER: EpisodeState.ASSEMBLING,
}
# Management actions whose bounded metadata edits need no new human approval (SPEC §5 rule 4).
_WITHIN_POLICY_KINDS = frozenset(
    {
        ManagementActionKind.TITLE_EDIT,
        ManagementActionKind.CAPTION_EDIT,
        ManagementActionKind.DESCRIPTION_EDIT,
        ManagementActionKind.HASHTAG_EDIT,
        ManagementActionKind.PUBLIC_REPLY,
    }
)
_ACTUAL_AUDIO = "ACTUAL_AUDIO_ALIGNMENT"
_TIMECODE = re.compile(r"^(?:(\d{1,2}):)?(\d{1,3}):(\d{2})(?:\.(\d{1,3}))?$")


class QaFindingRow(BaseModel):
    """One QA finding with the QA cycle it was raised in and whether it blocks Gate 2 (V-26).

    The page and the JSON route both come from ``ReviewService.qa_finding_rows``; the episode JSON
    ``findings`` are the same rows' ``finding`` values, so the sets always agree.
    """

    finding_id: UUID
    qa_cycle: int
    resolution: str
    blocks_gate: bool
    finding: QAFinding


@dataclass(frozen=True)
class CaptionPreview:
    track_id: UUID
    locale: str
    timing_source: str
    state: str
    releasable: bool
    readable: bool
    cues: tuple[tuple[int, int, str], ...]


@dataclass(frozen=True)
class MediaFile:
    path: Path
    media_type: str
    sha256: str


@dataclass(frozen=True)
class EpisodePage:
    """Everything the episode review page shows beyond the JSON view (module-internal).

    ``can_decide`` is true when Revise and Reject are decidable (AWAITING_FINAL_REVIEW, no outcome,
    current package READY or BLOCKED); Approve additionally needs ``view.gate_enabled``.
    """

    view: EpisodeReviewView
    captions: tuple[CaptionPreview, ...]
    media_types: dict[str, str]
    hook_candidates: tuple[dict[str, Any], ...]
    can_decide: bool
    finding_rows: tuple[QaFindingRow, ...]


def parse_timecode(text: str) -> int:
    """Milliseconds from ``123456`` (ms), ``mm:ss``, ``mm:ss.mmm`` or ``h:mm:ss.mmm``."""
    if not isinstance(text, str):
        raise SchemaInvalid("timecode must be text")
    value = text.strip()
    if value.isdigit():
        return int(value)
    match = _TIMECODE.fullmatch(value)
    if match is None:
        raise SchemaInvalid(f"timecode {text!r} must be ms or [h:]mm:ss[.mmm]")
    hours, minutes, seconds, fraction = match.groups()
    if int(seconds) > 59 or (hours is not None and int(minutes) > 59):
        raise SchemaInvalid(f"timecode {text!r} has out-of-range minutes or seconds")
    millis = int((fraction or "0").ljust(3, "0"))
    total = (int(hours or 0) * 3600 + int(minutes) * 60 + int(seconds)) * 1000
    return total + millis


def repair_stage_for(feedback: Sequence[Any]) -> EpisodeState:
    """The most upstream stage any feedback category implies (the smallest affected stage)."""
    if not feedback:
        raise SchemaInvalid("a revision needs feedback")
    stages = [_STAGE_BY_CATEGORY[FeedbackCategory(item.category)] for item in feedback]
    return min(stages, key=_STAGE_RANK.index)


def is_material_change(old: ReleasePackage, new: ReleasePackage) -> bool:
    """True when the change needs a new Gate 2 decision (media, captions, scope or policy)."""

    def media(p: ReleasePackage) -> list[tuple[str, str, str]]:
        return sorted((m.role, str(m.asset_id), m.sha256) for m in p.media)

    return (
        media(old) != media(new)
        or sorted(map(str, old.caption_track_ids)) != sorted(map(str, new.caption_track_ids))
        or sorted(map(str, old.cast_package_asset_ids))
        != sorted(map(str, new.cast_package_asset_ids))
        or old.hook_experiment_id != new.hook_experiment_id
        or old.release_scope_hash != new.release_scope_hash
        or old.management_policy_hash != new.management_policy_hash
    )


def metadata_within_policy(policy: ManagementPolicy, change_kind: ManagementActionKind) -> bool:
    """True for a bounded metadata/reply change the approved policy already allows.

    Covers and links, media-bearing or factual changes, DMs, moderation and anything the policy
    does not list stay outside this rule and are therefore material or human-only.
    """
    kind = ManagementActionKind(change_kind)
    return kind in _WITHIN_POLICY_KINDS and kind in policy.allowed_actions


def _check_gate_fields(gate: GateType, route_entity_id: UUID, command: ApprovalCommand) -> None:
    if not isinstance(command, ApprovalCommand):
        raise SchemaInvalid("an ApprovalCommand is required")
    if command.gate is not gate:
        raise SchemaInvalid(f"this route decides {gate.value}, not {command.gate.value}")
    if command.entity_id != route_entity_id:
        raise SchemaInvalid("command entity_id does not match the route's entity")


class ReviewService:
    """Owner-scoped review reads, the two gate decisions and progress projections.

    Every read and decision is limited to the seasons the acting owner is linked
    to through ``season_owners`` (T044a): another owner's — or an unassigned
    legacy — season answers exactly like a missing one (``NotFound``), and a
    service credential is refused by the route guard before anything is read.
    """

    def __init__(
        self,
        db: Database,
        clock: Clock,
        ids: IdGenerator,
        *,
        jobs: JobService,
        idempotency: IdempotencyService,
        budget: BudgetService,
        store: ObjectStore,
        release_conditions_fn: ReleaseConditionsFn,
        approval_hooks: Sequence[ApprovalHook],
        identity_lock_hook: ApprovalHook | None = None,
    ) -> None:
        self._db = db
        self._clock = clock
        self._ids = ids
        self._jobs = jobs
        self._idempotency = idempotency
        self._budget = budget
        self._store = store
        self._release_conditions_fn = release_conditions_fn
        self._approval_hooks = tuple(approval_hooks)
        self._identity_lock_hook = identity_lock_hook
        self._progress = ProgressProjection(db, budget)

    # --- helpers -------------------------------------------------------------------

    @property
    def store(self) -> ObjectStore:
        return self._store

    @property
    def signin_tokens(self) -> SignInTokens:
        """The pre-session sign-in token store (V-38): this service's database and clock."""
        return SignInTokens(self._db, self._clock, self._ids, ttl_seconds=SIGNIN_TOKEN_TTL_SECONDS)

    @staticmethod
    def is_material_change(old: ReleasePackage, new: ReleasePackage) -> bool:
        return is_material_change(old, new)

    @staticmethod
    def metadata_within_policy(policy: ManagementPolicy, change_kind: ManagementActionKind) -> bool:
        return metadata_within_policy(policy, change_kind)

    def _now(self) -> datetime:
        return self._clock.now()

    @staticmethod
    def _current_proposal(tx: Tx, season_id: UUID, *, lock: bool = False) -> dict[str, Any] | None:
        sql = (
            "SELECT * FROM season_proposals WHERE season_id = %s "
            "ORDER BY scope_version DESC LIMIT 1" + (" FOR UPDATE" if lock else "")
        )
        return tx.fetchone(sql, (season_id,))

    @staticmethod
    def _research_spend(tx: Tx, season_id: UUID) -> int:
        value = tx.fetchval(
            "SELECT COALESCE(SUM(settled_micro_usd + accrued_micro_usd), 0)::bigint "
            "FROM budget_accounts WHERE scope_kind = 'SEASON_RESEARCH' AND season_id = %s",
            (season_id,),
        )
        return int(value or 0)

    def _summary(self, tx: Tx, season: dict[str, Any], proposal: dict[str, Any]):
        scope = SeasonScope.model_validate(proposal["scope"])
        return SeasonProposalSummary(
            season_id=season["id"],
            proposal_id=proposal["id"],
            state=SeasonState(season["state"]),
            revision=season["revision"],
            scope_version=proposal["scope_version"],
            scope_hash=proposal["scope_hash"],
            title_th=scope.title_th,
            title_en=scope.title_en,
            logline=scope.logline,
            research_spend_micro_usd=self._research_spend(tx, season["id"]),
            uncertainty_notes=list(scope.uncertainty_notes),
        )

    # --- season reads (owner-scoped) -------------------------------------------------

    def season_proposals(self, principal: Principal) -> list[SeasonProposalSummary]:
        """The owner's seasons with their newest proposal (scope text only, no secrets).

        Seasons linked to another owner — or legacy seasons with no verified owner
        link at all — are absent from the enumeration.
        """
        require_human_owner(principal)
        with self._db.transaction(readonly=True) as tx:
            out: list[SeasonProposalSummary] = []
            for season in owner_season_rows(tx, principal):
                # A1 §7: enumeration filter — a V3 season never surfaces in the
                # V1 listing (the shared owner-access helper stays untouched).
                if season.get("workflow_version", "v1") != "v1":
                    continue
                proposal = self._current_proposal(tx, season["id"])
                if proposal is not None:
                    out.append(self._summary(tx, season, proposal))
        return out

    def season_view(self, principal: Principal, season_id: UUID) -> SeasonView:
        require_human_owner(principal)
        with self._db.transaction(readonly=True) as tx:
            require_season_access(tx, principal, season_id)
            require_workflow(tx, season_id=season_id, expected="v1")  # A1 §7 (N1R-10)
            season = tx.fetchone("SELECT * FROM seasons WHERE id = %s", (season_id,))
            if season is None:  # pragma: no cover - require_season_access raised already
                raise NotFound(f"season {season_id} not found")
            proposal = self._current_proposal(tx, season_id)
            if proposal is None:
                raise NotFound(f"season {season_id} has no proposal")
            summary = self._summary(tx, season, proposal)
            scope = SeasonScope.model_validate(proposal["scope"])
        return SeasonView(
            summary=summary, scope=scope, evidence_refs=list(scope.research_evidence_refs)
        )

    # --- gate 1 --------------------------------------------------------------------

    def decide_season(
        self, principal: Principal, season_id: UUID, command: ApprovalCommand
    ) -> CommandResult:
        require_human_owner(principal)
        _check_gate_fields(GateType.SEASON_CONCEPT, season_id, command)
        if command.action not in (ApprovalAction.APPROVE, ApprovalAction.REJECT):
            raise SchemaInvalid("Gate 1 accepts APPROVE or REJECT only")
        return self._idempotency.execute(
            scope=f"POST /seasons/{season_id}/approval",
            key=command.idempotency_key,
            principal_id=principal.principal_id,
            request_hash=canonical_hash(command),
            action=lambda tx: self._gate1_action(tx, principal, season_id, command),
        )

    def _gate1_action(
        self, tx: Tx, principal: Principal, season_id: UUID, command: ApprovalCommand
    ) -> tuple[int, dict[str, Any]]:
        now = self._now()
        correlation = self._ids.new_id()
        season = tx.fetchone("SELECT * FROM seasons WHERE id = %s FOR UPDATE", (season_id,))
        if season is None or not season_is_owned_by(tx, season_id, scoped_owner_id(tx, principal)):
            # Another owner's (or an unassigned legacy) season answers exactly
            # like a missing one: no private bytes, no existence signal.
            raise NotFound(f"season {season_id} not found")
        require_workflow(tx, season_id=season_id, expected="v1")  # A1 §7 decidability
        if season["state"] != SeasonState.PROPOSED.value:
            raise InvalidTransition(
                f"season is {season['state']}; only a PROPOSED season takes a Gate 1 decision",
                state=season["state"],
            )
        proposal = self._current_proposal(tx, season_id, lock=True)
        if proposal is None or proposal["status"] != "PROPOSED":
            raise GateNotReady("season has no open proposal to decide")
        if command.package_hash != proposal["scope_hash"]:
            raise StaleRevision(
                "the season proposal changed since this decision was prepared",
                current_scope_hash=proposal["scope_hash"],
            )
        if command.expected_revision != season["revision"]:
            raise StaleRevision(
                f"season is at revision {season['revision']}, decision was made at "
                f"{command.expected_revision}",
                current_revision=season["revision"],
            )

        approval_id = record_approval_event(
            tx, principal=principal, command=command, now=now, correlation_id=correlation
        )
        if command.action is ApprovalAction.REJECT:
            revision = transition_season(
                tx,
                season_id=season_id,
                to=SeasonState.REJECTED,
                expected_revision=season["revision"],
                actor=principal,
                now=now,
                correlation_id=correlation,
                approval_event_id=approval_id,
                reason=command.reason,
            )
            self._set_proposal_status(tx, proposal, "REJECTED", now)
            body = CommandAccepted(
                status="RECORDED", entity_id=season_id, event_id=approval_id, revision=revision
            )
            return 202, body.model_dump(mode="json")

        revision = transition_season(
            tx,
            season_id=season_id,
            to=SeasonState.SEASON_APPROVED,
            expected_revision=season["revision"],
            actor=principal,
            now=now,
            correlation_id=correlation,
            approval_event_id=approval_id,
            scope_version=proposal["scope_version"],
        )
        self._set_proposal_status(tx, proposal, "APPROVED", now)
        tx.execute(
            "UPDATE season_proposals SET status = 'SUPERSEDED', revision = revision + 1, "
            "updated_at = %s WHERE season_id = %s AND status = 'PROPOSED' AND id <> %s",
            (now, season_id, proposal["id"]),
        )
        job = self._jobs.enqueue(
            tx,
            job_type="story.compile_season",
            semantic_key=f"story.compile_season:{season_id}:{proposal['scope_version']}",
            payload=SeasonStepInput(
                season_id=season_id,
                scope_version=proposal["scope_version"],
                trigger="gate1_approved",
            ),
            season_id=season_id,
            correlation_id=correlation,
            causation_id=approval_id,
        )
        body = CommandAccepted(
            status="QUEUED",
            entity_id=season_id,
            job_id=job.job_id,
            event_id=approval_id,
            revision=revision,
        )
        return 202, body.model_dump(mode="json")

    @staticmethod
    def _set_proposal_status(tx: Tx, proposal: dict[str, Any], status: str, now: datetime) -> None:
        update_with_revision(
            tx,
            "season_proposals",
            proposal["id"],
            proposal["revision"],
            {"status": status},
            now=now,
        )

    # --- gate 2 reads --------------------------------------------------------------

    def _media_links(
        self, tx: Tx, package: ReleasePackage | None
    ) -> tuple[list[ReviewMediaLink], dict[str, str]]:
        if package is None:
            return [], {}
        entries: dict[UUID, tuple[str, str | None]] = {}
        for media in package.media:
            entries.setdefault(media.asset_id, (media.role, media.sha256))
        for asset_id in package.cast_package_asset_ids:
            entries.setdefault(asset_id, ("cast_package", None))
        for track_id in package.caption_track_ids:
            row = tx.fetchone("SELECT asset_id FROM caption_tracks WHERE id = %s", (track_id,))
            if row is not None and row["asset_id"] is not None:
                entries.setdefault(row["asset_id"], ("caption", None))
        links: list[ReviewMediaLink] = []
        media_types: dict[str, str] = {}
        for asset_id, (role, _sha) in entries.items():
            asset = tx.fetchone("SELECT sha256, media_type FROM assets WHERE id = %s", (asset_id,))
            if asset is None:
                continue
            media_types[str(asset_id)] = asset["media_type"]
            links.append(
                ReviewMediaLink(
                    asset_id=asset_id,
                    role=role,
                    sha256=asset["sha256"],
                    review_path=f"/ui/media/{asset_id}",
                )
            )
        return links, media_types

    @staticmethod
    def _coverage(tx: Tx, episode_id: UUID) -> list[CoverageWindow]:
        row = tx.fetchone(
            "SELECT report FROM qa_observations WHERE episode_id = %s "
            "ORDER BY frozen_at DESC, created_at DESC LIMIT 1",
            (episode_id,),
        )
        if row is None:
            return []
        return list(ObservationReport.model_validate(row["report"]).coverage)

    def _cost(self, episode_id: UUID) -> CostSummary | None:
        try:
            return self._budget.summary(episode_id)
        except NotFound:
            return None

    def _review_state(self, tx: Tx, episode_id: UUID):
        episode = tx.fetchone("SELECT * FROM episodes WHERE id = %s", (episode_id,))
        if episode is None:
            raise NotFound(f"episode {episode_id} not found")
        stored = current_package(tx, episode_id)
        blockers = gate2_blockers(
            tx,
            episode_row=episode,
            package=stored,
            store=self._store,
            release_conditions_fn=self._release_conditions_fn,
            clock=self._clock,
        )
        return episode, stored, blockers

    @staticmethod
    def _finding_rows(tx: Tx, episode_id: UUID) -> list[QaFindingRow]:
        return [
            QaFindingRow(
                finding_id=row["id"],
                qa_cycle=row["qa_cycle"],
                resolution=row["resolution"],
                blocks_gate=finding_blocks(row["severity"], row["outcome"], row["resolution"]),
                finding=QAFinding.model_validate(row["body"]),
            )
            for row in episode_findings(tx, episode_id)
        ]

    def qa_finding_rows(self, principal: Principal, episode_id: UUID) -> list[QaFindingRow]:
        """Every QA finding of the episode, all cycles, with its cycle and gate effect."""
        require_human_owner(principal)
        with self._db.transaction(readonly=True) as tx:
            require_episode_access(tx, principal, episode_id)
            require_workflow(tx, episode_id=episode_id, expected="v1")  # A1 §7 (N1R-10)
            return self._finding_rows(tx, episode_id)

    def episode_review(self, principal: Principal, episode_id: UUID) -> EpisodeReviewView:
        """The Gate 2 review: package, media, QA with every unknown, cost, policy and blockers."""
        require_human_owner(principal)
        with self._db.transaction() as tx:
            require_episode_access(tx, principal, episode_id)
            require_workflow(tx, episode_id=episode_id, expected="v1")  # A1 §7 (N1R-10)
            episode, stored, blockers = self._review_state(tx, episode_id)
            package = stored.package if stored is not None else None
            manifest = (
                current_release_approval_manifest(
                    tx, package_id=stored.row_id, package_hash=stored.package_hash
                )
                if stored is not None
                else None
            )
            mode = tx.fetchval("SELECT execution_mode FROM md_runtime_mode WHERE singleton = true")
            view_blockers = list(blockers)
            if mode != "OFFLINE_MOCK" and manifest is None:
                view_blockers.append("current V2 Gate 2 release manifest is missing or stale")
            media, _types = self._media_links(tx, package)
            finding_rows = self._finding_rows(tx, episode_id)
            coverage = self._coverage(tx, episode_id)
            approved = approved_scope(tx, episode["season_id"])
        return EpisodeReviewView(
            episode_id=episode_id,
            episode_number=episode["episode_number"],
            state=EpisodeState(episode["state"]),
            outcome=EpisodeOutcome(episode["outcome"]) if episode["outcome"] else None,
            revision=episode["revision"],
            package=package,
            release_approval_manifest=manifest,
            gate_enabled=not view_blockers,
            gate_blockers=view_blockers,
            media=media,
            findings=[row.finding for row in finding_rows],
            coverage=coverage,
            cost=self._cost(episode_id),
            management_policy=approved.management_policy if approved is not None else None,
        )

    def episode_page(self, principal: Principal, episode_id: UUID) -> EpisodePage:
        view = self.episode_review(principal, episode_id)
        with self._db.transaction(readonly=True) as tx:
            stored = current_package(tx, episode_id)
            _media, media_types = self._media_links(tx, view.package)
            captions: list[CaptionPreview] = []
            track_ids = list(view.package.caption_track_ids) if view.package else []
            for row in tx.fetchall(
                "SELECT id FROM caption_tracks WHERE episode_id = %s AND state = 'CURRENT' "
                "ORDER BY locale, id",
                (episode_id,),
            ):
                if row["id"] not in track_ids:
                    track_ids.append(row["id"])
            for track_id in track_ids:
                row = tx.fetchone("SELECT * FROM caption_tracks WHERE id = %s", (track_id,))
                if row is None:
                    continue
                try:
                    body = CaptionTrack.model_validate(row["body"])
                    cues = tuple((c.start_ms, c.end_ms, c.text) for c in body.cues)
                    readable = True
                except ValidationError:
                    # A stored track that does not parse is shown as unreadable, never as cues.
                    cues, readable = (), False
                captions.append(
                    CaptionPreview(
                        track_id=track_id,
                        locale=row["locale"],
                        timing_source=row["timing_source"],
                        state=row["state"],
                        releasable=row["state"] == "CURRENT"
                        and row["timing_source"] == _ACTUAL_AUDIO,
                        readable=readable,
                        cues=cues,
                    )
                )
            hooks: list[dict[str, Any]] = []
            if view.package is not None and view.package.hook_experiment_id is not None:
                row = tx.fetchone(
                    "SELECT body FROM hook_experiments WHERE id = %s",
                    (view.package.hook_experiment_id,),
                )
                if row is not None:
                    experiment = HookExperiment.model_validate(row["body"])
                    hooks = [
                        {
                            "candidate_id": c.candidate_id,
                            "duration_ms": c.duration_ms,
                            "treatment": c.treatment,
                        }
                        for c in experiment.candidates
                    ]
            finding_rows = tuple(self._finding_rows(tx, episode_id))
        can_decide = (
            view.state is EpisodeState.AWAITING_FINAL_REVIEW
            and view.outcome is None
            and stored is not None
            and stored.status in (PackageStatus.READY, PackageStatus.BLOCKED)
        )
        return EpisodePage(
            view=view,
            captions=tuple(captions),
            media_types=media_types,
            hook_candidates=tuple(hooks),
            can_decide=can_decide,
            finding_rows=finding_rows,
        )

    def media_file(self, principal: Principal, asset_id: UUID) -> MediaFile:
        """Private object for an owner-authenticated stream of the owner's own asset.

        Scope follows the linked episode when the asset carries one (render
        outputs have no asset season of their own); a season-level asset
        without an episode follows its own season. Assets with no scope at
        all — or an inconsistent season/episode pair — answer like missing
        ones, as does anything outside the owner's seasons.
        """
        require_human_owner(principal)
        with self._db.transaction(readonly=True) as tx:
            row = require_asset_access(tx, principal, asset_id)
        return MediaFile(
            path=self._store.local_path(row["object_key"]),
            media_type=row["media_type"],
            sha256=row["sha256"],
        )

    # --- owner progress projection (T044a) ------------------------------------------

    def episode_progress(self, principal: Principal, episode_id: UUID) -> EpisodeProgressView:
        """The read-only progress projection for one of the owner's episodes."""
        require_human_owner(principal)
        with self._db.transaction(readonly=True) as tx:
            episode = require_episode_access(tx, principal, episode_id)
            require_workflow(tx, episode_id=episode_id, expected="v1")  # A1 §7 (N1R-10)
            return self._progress.episode_view(dict(episode))

    def season_progress(self, principal: Principal, season_id: UUID) -> SeasonProgressView:
        """The read-only progress projection for the owner's season and its episodes."""
        require_human_owner(principal)
        with self._db.transaction(readonly=True) as tx:
            require_season_access(tx, principal, season_id)
            require_workflow(tx, season_id=season_id, expected="v1")  # A1 §7 (N1R-10)
            season = tx.fetchone("SELECT * FROM seasons WHERE id = %s", (season_id,))
            episodes = tx.fetchall(
                "SELECT * FROM episodes WHERE season_id = %s ORDER BY episode_number, id",
                (season_id,),
            )
            return self._progress.season_view(dict(season), [dict(row) for row in episodes])

    # --- gate 2 owner metadata form (T044b) ------------------------------------------

    def gate2_metadata_form(self, principal: Principal, episode_id: UUID) -> Gate2MetadataForm:
        """The owner Gate 2 metadata form, loaded server-side from current rows.

        Every identity the owner must not choose is bound here: the package row
        id/hash, the exact current slots (``slot-<dedupe_key>``), each slot's
        declared disclosures, the cover assets with their versions/hashes and the
        rights that back them, the episode's current catalog version/URLs, and
        the next metadata-policy version. The POST path re-loads this context —
        under the episode row lock, so no concurrent submission can move these
        rows between the load and the sealed manifest — and rejects anything a
        submitted form asserts that these rows do not back.
        """
        require_human_owner(principal)
        with self._db.transaction(readonly=True) as tx:
            episode = require_episode_access(tx, principal, episode_id)
            require_workflow(tx, episode_id=episode_id, expected="v1")  # A1 §7
            return self._gate2_metadata_context(tx, dict(episode))

    def _gate2_metadata_context(self, tx: Tx, episode: dict[str, Any]) -> Gate2MetadataForm:
        """The form context for one episode row, inside the caller's transaction.

        The caller has already verified owner scope; on the submit path it also
        holds the episode row lock, which is what makes the next metadata and
        policy versions this context derives race-free.
        """
        from microdrama.review.forms import Gate2MetadataForm

        episode_id = episode["id"]
        stored = current_package(tx, episode_id)
        blockers: list[str] = []
        if stored is None:
            blockers.append("no current release package is prepared")
            slots: tuple[Gate2SlotForm, ...] = ()
            package_hash = "0" * 64
            package_version = 0
            policy_id = "gate2-metadata-unbound"
            next_policy_version = 1
        else:
            at_gate = episode["state"] == EpisodeState.AWAITING_FINAL_REVIEW.value and (
                episode["outcome"] is None
            )
            if not at_gate:
                blockers.append(f"episode is {episode['state']}, not at Gate 2")
            if stored.status not in (PackageStatus.READY, PackageStatus.BLOCKED):
                blockers.append(
                    f"package v{stored.version} is {stored.status.value}, not an undecided package"
                )
            slots = tuple(self._slot_forms(tx, stored))
            package_hash = stored.package_hash
            package_version = stored.version
            policy_id = f"gate2-metadata-{stored.row_id.hex[:24]}"
            latest = tx.fetchone(
                "SELECT max(version) AS version FROM release_approval_manifests "
                "WHERE release_package_id = %s",
                (stored.row_id,),
            )
            next_policy_version = (int(latest["version"]) if latest["version"] else 0) + 1
        catalog = tx.fetchone(
            "SELECT catalog_version, public_url, member_url FROM membership_catalog "
            "WHERE episode_id = %s AND current",
            (episode_id,),
        )
        catalog_version = int(catalog["catalog_version"]) if catalog else None
        catalog_links = tuple(
            sorted(
                {catalog[key] for key in ("public_url", "member_url") if catalog and catalog[key]}
            )
        )
        return Gate2MetadataForm(
            episode_id=episode_id,
            release_package_id=stored.row_id if stored is not None else UUID(int=0),
            package_hash=package_hash,
            package_version=package_version,
            slots=slots,
            catalog_version=catalog_version,
            catalog_links=catalog_links,
            policy_id=policy_id,
            next_policy_version=next_policy_version,
            open=not blockers,
            blockers=tuple(blockers),
        )

    def _slot_forms(self, tx: Tx, stored: StoredPackage) -> list[Gate2SlotForm]:
        from microdrama.review.forms import Gate2SlotForm

        covers = self._cover_choices(tx, stored)
        forms: list[Gate2SlotForm] = []
        for plan in stored.package.release_scope:
            slot_id = f"slot-{plan.slot.dedupe_key}"
            counted = tx.fetchone(
                "SELECT count(*) AS n FROM approved_slot_metadata "
                "WHERE release_package_id = %s AND slot_id = %s",
                (stored.row_id, slot_id),
            )
            forms.append(
                Gate2SlotForm(
                    slot_id=slot_id,
                    platform=plan.slot.platform.value,
                    account_ref=plan.slot.account_ref,
                    slot_kind=plan.slot_kind.value,
                    locale=plan.slot.locale,
                    disclosures=tuple(kind.value for kind in plan.disclosures),
                    covers=covers,
                    next_metadata_version=int(counted["n"]) + 1,
                    capability_blockers=self._capability_blockers(tx, plan),
                )
            )
        return forms

    def _capability_blockers(self, tx: Tx, plan: Any) -> tuple[str, ...]:
        """Why the slot's pinned capability binding cannot carry a metadata preparation.

        The exact (capability_id, version) row the plan pins must exist AND be
        usable as this slot's binding: still the current record for its route,
        enabled with verified evidence, and registered for the slot's own
        platform and account — a row that merely shares the pinned identity is
        never enough, and the slot's destination is never inferred from the
        capability id alone. Whether a destination currently supports each
        declared disclosure stays a live submit condition the publishing lane
        re-verifies (and HELDs) at transport time; it is not fixed by this form
        and is not re-decided here.
        """
        where = f"{plan.slot.platform.value}/{plan.slot.account_ref}"
        pin = f"capability {plan.capability_id} v{plan.capability_version} for {where}"
        row = tx.fetchone(
            "SELECT platform, account_ref, enabled, current, verified_at, "
            "jsonb_array_length(evidence_sources) AS evidence_count "
            "FROM capability_registry WHERE capability_id = %s AND version = %s",
            (plan.capability_id, plan.capability_version),
        )
        if row is None:
            return (f"{pin} is not registered",)
        blockers: list[str] = []
        if (
            row["platform"] != plan.slot.platform.value
            or row["account_ref"] != plan.slot.account_ref
        ):
            blockers.append(
                f"{pin} is registered for {row['platform']}/{row['account_ref']}, "
                "not the platform/account this slot publishes to"
            )
        if not row["current"]:
            blockers.append(f"{pin} is superseded (not the current record for its route)")
        if not row["enabled"] or not row["verified_at"] or int(row["evidence_count"] or 0) < 1:
            blockers.append(f"{pin} is not enabled with verified evidence")
        return tuple(blockers)

    def _cover_choices(self, tx: Tx, stored: StoredPackage) -> tuple[Gate2CoverChoice, ...]:
        from microdrama.review.forms import Gate2CoverChoice

        choices: list[Gate2CoverChoice] = []
        for media in stored.package.media:
            if media.role != "cover":
                continue
            asset = tx.fetchone(
                "SELECT version, sha256, state, license_refs FROM assets WHERE id = %s",
                (media.asset_id,),
            )
            rights: RightsGrant | None = None
            reason: str | None = None
            if asset is None or asset["state"] != "ACCEPTED" or asset["sha256"] != media.sha256:
                reason = "cover asset is missing, stale, or not accepted"
            else:
                rights, reason = self._output_rights(tx, asset)
            choices.append(
                Gate2CoverChoice(
                    asset_id=media.asset_id,
                    version=int(asset["version"]) if asset is not None else 0,
                    sha256=media.sha256,
                    rights=rights,
                    blocked_reason=reason,
                )
            )
        return tuple(choices)

    def _output_rights(
        self, tx: Tx, asset: dict[str, Any]
    ) -> tuple[RightsGrant | None, str | None]:
        """The ELIGIBLE MODEL_OUTPUT grant for the asset's single recorded license route.

        A cover asset names its governing license route(s) in ``license_refs``
        (the way creative derivatives record their sources' routes). Exactly one
        route with one current ELIGIBLE ``MODEL_OUTPUT`` record that allows
        commercial output release and has not expired binds a grant; anything
        else — no route, several routes, no record, ineligible or expired rights —
        leaves the cover unselectable, exactly what the live submit path would
        refuse later. No rights are ever inferred from a title or a worker path.
        """
        routes = [str(route) for route in (asset["license_refs"] or [])]
        if not routes:
            return None, "the cover asset records no license route"
        if len(set(routes)) != 1:
            return None, "the cover asset records more than one license route; it is ambiguous"
        row = tx.fetchone(
            "SELECT rights_route_id, version, subject_ref, territories, commercial_use, "
            "output_release_allowed, expires_at, evidence, status FROM rights_registry "
            "WHERE rights_route_id = %s AND subject_kind = 'MODEL_OUTPUT' AND current",
            (routes[0],),
        )
        if row is None:
            return None, "no current MODEL_OUTPUT rights record for the cover's license route"
        if row["status"] != RightsStatus.ELIGIBLE.value:
            return None, f"cover rights are {row['status']}, not eligible"
        if not row["commercial_use"] or not row["output_release_allowed"]:
            return None, "cover rights do not permit commercial output release"
        if row["expires_at"] is not None and self._now() >= row["expires_at"]:
            return None, "cover rights have expired"
        evidence = list(row["evidence"] or [])
        hashes = [
            item["sha256"] for item in evidence if isinstance(item, dict) and item.get("sha256")
        ]
        grant = RightsGrant(
            rights_route_id=row["rights_route_id"],
            subject_kind=RightsSubjectKind.MODEL_OUTPUT,
            subject_ref=row["subject_ref"],
            rights_version=int(row["version"]),
            status=RightsStatus.ELIGIBLE,
            territories=list(row["territories"] or []),
            commercial_use=True,
            output_release_allowed=True,
            expires_at=row["expires_at"],
            evidence_sha256=hashes or [canonical_hash(evidence)],
        )
        return grant, None

    def submit_gate2_metadata(
        self, principal: Principal, episode_id: UUID, form: Any
    ) -> ReleaseApprovalManifest:
        """Validate an owner's submitted Gate 2 metadata form and seal its manifest.

        The whole preparation is one transaction under the episode row lock: the
        form context (package, slots, covers, capability bindings, catalog, next
        metadata/policy versions) is loaded after the lock, the posted form is
        converted against that locked context, and the slot metadata and manifest
        are stored in the same transaction. Two concurrent submissions of one
        form therefore cannot race on a version — each derives the next versions
        under the lock — and a submission whose binding has gone stale fails
        typed (``StaleRevision``/``GateNotReady``) leaving no partial rows.
        Records no ``ApprovalEvent`` and does not move the Gate 2 decision: the
        exact owner metadata and policy are persisted as the manifest the same
        gate's Approve & schedule then binds by hash. A stale package, a
        missing, duplicate or foreign slot, an unbacked cover/rights/link/
        disclosure/capability binding, or a malformed policy is rejected before
        anything is stored.
        """
        from microdrama.review.forms import owner_metadata_from_form

        require_human_owner(principal)
        with self._db.transaction() as tx:
            episode = tx.fetchone("SELECT * FROM episodes WHERE id = %s FOR UPDATE", (episode_id,))
            if episode is None or not season_is_owned_by(
                tx, episode["season_id"], scoped_owner_id(tx, principal)
            ):
                raise NotFound(f"episode {episode_id} not found")
            require_workflow(tx, episode_id=episode_id, expected="v1")  # A1 §7
            meta = self._gate2_metadata_context(tx, episode)
            policy, slots = owner_metadata_from_form(
                form, meta, new_id=self._ids.new_id, now=self._now()
            )
            return self._prepare_locked_manifest(tx, episode, metadata_policy=policy, slots=slots)

    # --- gate 2 decisions ----------------------------------------------------------

    def prepare_release_approval_manifest(
        self,
        principal: Principal,
        episode_id: UUID,
        *,
        metadata_policy: ApprovedMetadataPolicy,
        slots: list[ApprovedSlotMetadata],
    ) -> ReleaseApprovalManifest:
        """Persist owner-supplied immutable metadata and its exact Gate 2 manifest."""
        require_human_owner(principal)
        if not isinstance(metadata_policy, ApprovedMetadataPolicy) or not slots:
            raise SchemaInvalid("approved metadata policy and at least one slot are required")
        with self._db.transaction() as tx:
            episode = tx.fetchone("SELECT * FROM episodes WHERE id = %s FOR UPDATE", (episode_id,))
            if episode is None or not season_is_owned_by(
                tx, episode["season_id"], scoped_owner_id(tx, principal)
            ):
                raise NotFound(f"episode {episode_id} not found")
            require_workflow(tx, episode_id=episode_id, expected="v1")  # A1 §7
            return self._prepare_locked_manifest(
                tx, episode, metadata_policy=metadata_policy, slots=slots
            )

    def _prepare_locked_manifest(
        self,
        tx: Tx,
        episode: dict[str, Any],
        *,
        metadata_policy: ApprovedMetadataPolicy,
        slots: list[ApprovedSlotMetadata],
    ) -> ReleaseApprovalManifest:
        """Store slot metadata and the sealed manifest inside the caller's locked tx.

        The caller holds the episode row lock and has verified owner scope, so
        the version numbers derived here (each slot's metadata version comes
        from the rows just read, the manifest version from ``max(version) + 1``)
        cannot interleave with another preparation for the same episode.
        """
        episode_id = episode["id"]
        now = self._now()
        stored = current_package(tx, episode_id)
        if stored is None or stored.status not in (PackageStatus.READY, PackageStatus.BLOCKED):
            raise GateNotReady("metadata can only be prepared for the current undecided package")
        if episode["state"] != EpisodeState.AWAITING_FINAL_REVIEW.value:
            raise GateNotReady("metadata can only be prepared while the episode is at Gate 2")
        expected = {f"slot-{plan.slot.dedupe_key}" for plan in stored.package.release_scope}
        supplied = {slot.slot_id for slot in slots}
        if supplied != expected or len(supplied) != len(slots):
            raise SchemaInvalid("owner metadata must identify every exact release slot once")
        for slot in slots:
            if (
                slot.release_package_id != stored.row_id
                or slot.release_package_hash != stored.package_hash
                or slot.source != "OWNER_APPROVED"
                or (
                    slot.metadata_policy_id,
                    slot.metadata_policy_version,
                    slot.metadata_policy_sha256,
                )
                != (
                    metadata_policy.policy_id,
                    metadata_policy.version,
                    metadata_policy.policy_sha256,
                )
            ):
                raise SchemaInvalid(
                    "slot metadata must be owner supplied and bind this package and policy"
                )
            store_approved_slot_metadata(tx, slot)
        latest = tx.fetchone(
            "SELECT max(version) AS version FROM release_approval_manifests "
            "WHERE release_package_id = %s",
            (stored.row_id,),
        )
        manifest = ReleaseApprovalManifest.seal(
            schema_version="2.0",
            manifest_id=self._ids.new_id(),
            version=(int(latest["version"]) if latest and latest["version"] else 0) + 1,
            created_at=now,
            release_package_id=stored.row_id,
            release_package_hash=stored.package_hash,
            metadata_policy=metadata_policy,
            slots=slots,
        )
        store_release_approval_manifest(tx, manifest)
        return manifest

    def decide_episode(
        self, principal: Principal, episode_id: UUID, command: ApprovalCommand
    ) -> CommandResult:
        require_human_owner(principal)
        _check_gate_fields(GateType.EPISODE_FINAL, episode_id, command)
        return self._idempotency.execute(
            scope=f"POST /episodes/{episode_id}/review",
            key=command.idempotency_key,
            principal_id=principal.principal_id,
            request_hash=canonical_hash(command),
            action=lambda tx: self._gate2_action(tx, principal, episode_id, command),
        )

    @staticmethod
    def _check_binding(command: ApprovalCommand, stored: StoredPackage) -> None:
        """Every hash the reviewer saw must still be the current package's (else 409)."""
        if command.package_hash != stored.package_hash:
            raise StaleRevision(
                "the release package this decision names is not the current package",
                current_package_hash=stored.package_hash,
            )
        if command.action is ApprovalAction.APPROVE:
            media_ok = sorted(command.media_hashes) == stored.media_hashes
            policy_ok = command.management_policy_hash == stored.management_policy_hash
            scope_ok = command.release_scope_hash == stored.release_scope_hash
        else:
            media_ok = (
                not command.media_hashes or sorted(command.media_hashes) == stored.media_hashes
            )
            policy_ok = (
                command.management_policy_hash is None
                or command.management_policy_hash == stored.management_policy_hash
            )
            scope_ok = (
                command.release_scope_hash is None
                or command.release_scope_hash == stored.release_scope_hash
            )
        if not (media_ok and policy_ok and scope_ok):
            raise StaleRevision(
                "the decision's media, management-policy or release-scope hashes do not match "
                "the current package",
                media_matches=media_ok,
                policy_matches=policy_ok,
                scope_matches=scope_ok,
            )

    def _gate2_action(
        self, tx: Tx, principal: Principal, episode_id: UUID, command: ApprovalCommand
    ) -> tuple[int, dict[str, Any]]:
        now = self._now()
        correlation = self._ids.new_id()
        # K1 (LOCK-ORDER v1.3 §5): the review caller's first episode lock also
        # follows season-before-episode. The Gate 2 approval reaches
        # IdentityLocks.create_lock (season → episode → later episodes) inside
        # this transaction, so an episode-first lock here would invert against
        # every season-first writer on the same season. episode.season_id is
        # immutable: resolve it with a plain read, lock the season, then the row.
        seed = tx.fetchone("SELECT season_id FROM episodes WHERE id = %s", (episode_id,))
        if seed is None:
            raise NotFound(f"episode {episode_id} not found")
        season = tx.fetchone("SELECT * FROM seasons WHERE id = %s FOR UPDATE", (seed["season_id"],))
        if season is None:
            raise NotFound(f"season of episode {episode_id} not found")
        episode = tx.fetchone("SELECT * FROM episodes WHERE id = %s FOR UPDATE", (episode_id,))
        if episode is None or not season_is_owned_by(
            tx, episode["season_id"], scoped_owner_id(tx, principal)
        ):
            raise NotFound(f"episode {episode_id} not found")
        require_workflow(tx, episode_id=episode_id, expected="v1")  # A1 §7 decidability
        if command.expected_revision != episode["revision"]:
            raise StaleRevision(
                f"episode is at revision {episode['revision']}, decision was made at "
                f"{command.expected_revision}",
                current_revision=episode["revision"],
            )
        stored = current_package(tx, episode_id)
        if stored is None:
            raise StaleRevision("no current release package to bind this decision to")
        self._check_binding(command, stored)

        if command.action is ApprovalAction.APPROVE and command.release_manifest_hash is None:
            mode = tx.fetchval("SELECT execution_mode FROM md_runtime_mode WHERE singleton = true")
            if mode != "OFFLINE_MOCK":
                raise GateNotReady("live Gate 2 approval requires a V2 release manifest")

        if command.release_manifest_hash is not None:
            current_manifest = current_release_approval_manifest(
                tx, package_id=stored.row_id, package_hash=stored.package_hash
            )
            if current_manifest is None or (
                current_manifest.approval_manifest_sha256 != command.release_manifest_hash
            ):
                raise StaleRevision("Gate 2 command does not name the current displayable manifest")
            manifest_row = tx.fetchone(
                "SELECT payload FROM release_approval_manifests WHERE manifest_hash = %s "
                "AND release_package_id = %s AND release_package_hash = %s",
                (command.release_manifest_hash, stored.row_id, stored.package_hash),
            )
            if manifest_row is None:
                raise StaleRevision(
                    "Gate 2 release manifest is missing or belongs to another package"
                )
            from microdrama.contracts.v2 import ReleaseApprovalManifest

            manifest = ReleaseApprovalManifest.model_validate(manifest_row["payload"])
            rows = tx.fetchall(
                "SELECT slot_id, metadata_id, metadata_version, content_sha256, payload "
                "FROM approved_slot_metadata WHERE release_package_id = %s AND is_current",
                (stored.row_id,),
            )
            current = {row["slot_id"]: row for row in rows}
            for slot in manifest.slots:
                row = current.get(slot.slot_id)
                if row is None or (
                    row["metadata_id"],
                    row["metadata_version"],
                    row["content_sha256"],
                ) != (slot.metadata_id, slot.metadata_version, slot.content_sha256):
                    raise StaleRevision(
                        "Gate 2 manifest contains stale approved slot metadata",
                        slot_id=slot.slot_id,
                    )
            if len(current) != len(manifest.slots):
                raise StaleRevision("Gate 2 manifest does not cover every current release slot")

        if command.action is ApprovalAction.APPROVE:
            blockers = gate2_blockers(
                tx,
                episode_row=episode,
                package=stored,
                store=self._store,
                release_conditions_fn=self._release_conditions_fn,
                clock=self._clock,
            )
            if blockers:
                raise GateNotReady(
                    "Gate 2 approval is not enabled: " + "; ".join(blockers[:3]),
                    blockers=blockers,
                )
            if episode["episode_number"] == 1 and self._identity_lock_hook is None:
                raise GateNotReady("identity lock service not configured")
        else:
            self._require_decidable(episode, stored)

        approval_id = record_approval_event(
            tx,
            principal=principal,
            command=command,
            now=now,
            correlation_id=correlation,
            hooks=self._approval_hooks,
        )
        if command.action is ApprovalAction.APPROVE:
            return self._approve(
                tx, principal, episode, stored, command, approval_id, now, correlation
            )
        if command.action is ApprovalAction.REVISE:
            return self._revise(
                tx, principal, episode, stored, command, approval_id, now, correlation
            )
        return self._reject(tx, principal, episode, stored, command, approval_id, now, correlation)

    @staticmethod
    def _require_decidable(episode: dict[str, Any], stored: StoredPackage) -> None:
        if episode["state"] != EpisodeState.AWAITING_FINAL_REVIEW.value or episode["outcome"]:
            raise GateNotReady(
                f"episode is {episode['state']} (outcome {episode['outcome']}); "
                "Revise and Reject need AWAITING_FINAL_REVIEW",
            )
        if stored.status not in (PackageStatus.READY, PackageStatus.BLOCKED):
            raise GateNotReady(f"package v{stored.version} is {stored.status.value}, not decidable")

    def _approve(
        self,
        tx: Tx,
        principal: Principal,
        episode: dict[str, Any],
        stored: StoredPackage,
        command: ApprovalCommand,
        approval_id: UUID,
        now: datetime,
        correlation: UUID,
    ) -> tuple[int, dict[str, Any]]:
        episode_id = episode["id"]
        record_package_decision(
            tx, stored, status=PackageStatus.APPROVED, approval_event_id=approval_id, now=now
        )
        if episode["episode_number"] == 1:
            assert self._identity_lock_hook is not None  # checked before the approval was recorded
            self._identity_lock_hook.on_recorded(
                tx, approval_event_id=approval_id, command=command, principal=principal
            )
        revision = transition_episode(
            tx,
            episode_id=episode_id,
            to=EpisodeState.RELEASE_APPROVED,
            expected_revision=episode["revision"],
            actor=principal,
            now=now,
            correlation_id=correlation,
            approval_event_id=approval_id,
        )
        job = self._jobs.enqueue(
            tx,
            job_type="publish.schedule_release",
            semantic_key=f"publish.schedule_release:{episode_id}:{stored.package_hash}",
            payload=EpisodeStepInput(
                episode_id=episode_id, expected_revision=revision, trigger="gate2_approved"
            ),
            episode_id=episode_id,
            correlation_id=correlation,
            causation_id=approval_id,
        )
        body = CommandAccepted(
            status="QUEUED",
            entity_id=episode_id,
            job_id=job.job_id,
            event_id=approval_id,
            revision=revision,
        )
        return 202, body.model_dump(mode="json")

    def _revise(
        self,
        tx: Tx,
        principal: Principal,
        episode: dict[str, Any],
        stored: StoredPackage,
        command: ApprovalCommand,
        approval_id: UUID,
        now: datetime,
        correlation: UUID,
    ) -> tuple[int, dict[str, Any]]:
        episode_id = episode["id"]
        revision = transition_episode(
            tx,
            episode_id=episode_id,
            to=repair_stage_for(command.feedback),
            expected_revision=episode["revision"],
            actor=principal,
            now=now,
            correlation_id=correlation,
            approval_event_id=approval_id,
        )
        revised = update_with_revision(
            tx,
            "episodes",
            episode_id,
            revision,
            {"qa_cycle": episode["qa_cycle"] + 1},
            now=now,
        )
        revision = revised["revision"]
        record_package_decision(
            tx, stored, status=PackageStatus.REVISED, approval_event_id=approval_id, now=now
        )
        job = self._jobs.enqueue(
            tx,
            job_type="qa.plan_repairs",
            semantic_key=f"qa.plan_repairs:{episode_id}:{approval_id}",
            payload=EpisodeStepInput(
                episode_id=episode_id, expected_revision=revision, trigger="human_feedback"
            ),
            episode_id=episode_id,
            correlation_id=correlation,
            causation_id=approval_id,
        )
        body = CommandAccepted(
            status="QUEUED",
            entity_id=episode_id,
            job_id=job.job_id,
            event_id=approval_id,
            revision=revision,
        )
        return 202, body.model_dump(mode="json")

    def _reject(
        self,
        tx: Tx,
        principal: Principal,
        episode: dict[str, Any],
        stored: StoredPackage,
        command: ApprovalCommand,
        approval_id: UUID,
        now: datetime,
        correlation: UUID,
    ) -> tuple[int, dict[str, Any]]:
        episode_id = episode["id"]
        record_package_decision(
            tx, stored, status=PackageStatus.REJECTED, approval_event_id=approval_id, now=now
        )
        revision = set_episode_outcome(
            tx,
            episode_id=episode_id,
            outcome=EpisodeOutcome.REJECTED,
            expected_revision=episode["revision"],
            actor=principal,
            now=now,
            correlation_id=correlation,
            detail=(command.reason or "rejected at Gate 2"),
            approval_event_id=approval_id,
        )
        body = CommandAccepted(
            status="RECORDED", entity_id=episode_id, event_id=approval_id, revision=revision
        )
        return 202, body.model_dump(mode="json")


__all__ = [
    "CaptionPreview",
    "EpisodePage",
    "MediaFile",
    "ReviewService",
    "is_material_change",
    "metadata_within_policy",
    "parse_timecode",
    "repair_stage_for",
]

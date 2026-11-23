"""Registry of every published contract model (drives ``make contracts``)."""

from __future__ import annotations

from pydantic import BaseModel

from microdrama.contracts import (
    catalog,
    cost,
    events,
    jobs,
    media,
    providers,
    qa,
    release,
    routes,
    season,
)
from microdrama.contracts.principals import Principal
from microdrama.contracts.registries import PresetMeasurements, PresetRecord, RightsRecord
from microdrama.contracts.v2 import V2_CORE_PAYLOADS, V2_SUPPORTING_PAYLOADS

# SPEC §4.2 cross-module payloads (each has valid and invalid examples).
CORE_PAYLOADS: dict[str, type[BaseModel]] = {
    "SeasonScope": season.SeasonScope,
    "ApprovalCommand": season.ApprovalCommand,
    "EpisodePlan": season.EpisodePlan,
    "Script": season.Script,
    "ShotManifest": season.ShotManifest,
    "IdentityLock": season.IdentityLock,
    "BudgetReservationRequest": cost.BudgetReservationRequest,
    "UsageReceipt": cost.UsageReceipt,
    "RunpodBillingQueryObservation": cost.RunpodBillingQueryObservation,
    "RunpodBillingBucketObservation": cost.RunpodBillingBucketObservation,
    "RunpodBillingAllocation": cost.RunpodBillingAllocation,
    "BillingInvoiceVerification": cost.BillingInvoiceVerification,
    "PodLease": cost.PodLease,
    "SeasonCostsV3": cost.SeasonCostsV3,
    "RenderRequest": cost.RenderRequest,
    "ProviderOperation": cost.ProviderOperation,
    "ProviderOperationResult": cost.ProviderOperationResult,
    "AssetDescriptor": media.AssetDescriptor,
    "EditDecisionList": media.EditDecisionList,
    "CaptionTrack": media.CaptionTrack,
    "HookExperiment": media.HookExperiment,
    "ObservationRequest": qa.ObservationRequest,
    "ObservationReport": qa.ObservationReport,
    "ComparisonRequest": qa.ComparisonRequest,
    "QAFinding": qa.QAFinding,
    "RepairPlan": qa.RepairPlan,
    "ReleasePackage": release.ReleasePackage,
    "PublicationCommand": release.PublicationCommand,
    "CapabilityRecord": release.CapabilityRecord,
    "ManagementAction": release.ManagementAction,
    "MembershipCatalogEntry": catalog.MembershipCatalogEntry,
    "MetricSnapshot": catalog.MetricSnapshot,
    "QualificationResult": catalog.QualificationResult,
    "DomainEvent": events.DomainEvent,
}

# Supporting payloads: provider boundaries, job inputs and API views.
SUPPORTING_PAYLOADS: dict[str, type[BaseModel]] = {
    "Principal": Principal,
    "RightsRecord": RightsRecord,
    "PresetRecord": PresetRecord,
    "PresetMeasurements": PresetMeasurements,
    "PublishResult": release.PublishResult,
    "PostMetadata": release.PostMetadata,
    "CreativeDerivativeRef": release.CreativeDerivativeRef,
    "SourceQuery": providers.SourceQuery,
    "SourceSearchResult": providers.SourceSearchResult,
    "LLMRequest": providers.LLMRequest,
    "LLMResponse": providers.LLMResponse,
    "ImageRequest": providers.ImageRequest,
    "VoiceRequest": providers.VoiceRequest,
    "PodCreateRequest": providers.PodCreateRequest,
    "ASRRequest": providers.ASRRequest,
    "ASRResult": providers.ASRResult,
    "ObservationResult": providers.ObservationResult,
    "ComparisonResult": providers.ComparisonResult,
    "PostReadback": providers.PostReadback,
    "ReconcileResult": providers.ReconcileResult,
    "CommunityEventIn": providers.CommunityEventIn,
    "ActionResult": providers.ActionResult,
    "WebhookVerification": providers.WebhookVerification,
    "MemberPostResult": providers.MemberPostResult,
    "EntitlementCheck": providers.EntitlementCheck,
    "SeasonStepInput": jobs.SeasonStepInput,
    "EpisodeStepInput": jobs.EpisodeStepInput,
    "PlatformPostRef": jobs.PlatformPostRef,
    "CommunityEventRef": jobs.CommunityEventRef,
    "MetricWindowInput": jobs.MetricWindowInput,
    "CommandAccepted": routes.CommandAccepted,
    "ErrorBody": routes.ErrorBody,
    "HealthView": routes.HealthView,
    "ReadinessView": routes.ReadinessView,
    "SeasonProposalSummary": routes.SeasonProposalSummary,
    "SeasonView": routes.SeasonView,
    "EpisodeReviewView": routes.EpisodeReviewView,
    "EventsView": routes.EventsView,
    "CostView": routes.CostView,
    "ReleasesView": routes.ReleasesView,
    "JobEnqueueRequest": routes.JobEnqueueRequest,
    "JobStatusView": routes.JobStatusView,
}

CORE_PAYLOADS.update(V2_CORE_PAYLOADS)
SUPPORTING_PAYLOADS.update(V2_SUPPORTING_PAYLOADS)

# A1 §4: the V3 command contracts publish under schemas/v3 with their own examples.
from microdrama.contracts import v3 as v3_contracts  # noqa: E402

V3_CORE_PAYLOADS: dict[str, type[BaseModel]] = {
    "V3DecisionCommand": v3_contracts.V3DecisionCommand,
    "SeasonRevisionNote": v3_contracts.SeasonRevisionNote,
    # A3 §2.2
    "V3ScopedStepInput": v3_contracts.V3ScopedStepInput,
    "TrackCancelledPayload": v3_contracts.TrackCancelledPayload,
    "TrackRewoundPayload": v3_contracts.TrackRewoundPayload,
    # A4 §3.5
    "V3AmendmentPlanRequest": v3_contracts.V3AmendmentPlanRequest,
    "V3AmendmentConfirmCommand": v3_contracts.V3AmendmentConfirmCommand,
    "AmendmentImpact": v3_contracts.AmendmentImpact,
    "AmendmentAppliedPayload": v3_contracts.AmendmentAppliedPayload,
    # A6a §8.4 (one payload per registered notification event name; GD3's two ops
    # edge records share LlmRouteEdgePayload)
    "GateWaitingPayload": v3_contracts.GateWaitingPayload,
    "PicksWaitingPayload": v3_contracts.PicksWaitingPayload,
    "ReviewReadyPayload": v3_contracts.ReviewReadyPayload,
    "ReleasePublishedPayload": v3_contracts.ReleasePublishedPayload,
    "ReleaseFailedPayload": v3_contracts.ReleaseFailedPayload,
    "ReleasePartialPayload": v3_contracts.ReleasePartialPayload,
    "TrackWaitStartedPayload": v3_contracts.TrackWaitStartedPayload,
    "TrackBlockedPayload": v3_contracts.TrackBlockedPayload,
    "BudgetThresholdPayload": v3_contracts.BudgetThresholdPayload,
    "BufferLowPayload": v3_contracts.BufferLowPayload,
    "SloBelowPayload": v3_contracts.SloBelowPayload,
    "SummaryDailyPayload": v3_contracts.SummaryDailyPayload,
    "LlmRouteEdgePayload": v3_contracts.LlmRouteEdgePayload,
    # A5: the progress contracts — the poll payload and its parts (C6/#474)
    "TabProgress": v3_contracts.TabProgress,
    "TabPrimaryAction": v3_contracts.TabPrimaryAction,
    "TabVector": v3_contracts.TabVector,
    "WaitingItem": v3_contracts.WaitingItem,
    "WaitRow": v3_contracts.WaitRow,
    "BudgetStateV3": v3_contracts.BudgetStateV3,
    "ReleaseTodayRow": v3_contracts.ReleaseTodayRow,
    "EpisodeBoardRow": v3_contracts.EpisodeBoardRow,
    "V3SeasonProgress": v3_contracts.V3SeasonProgress,
}
CORE_PAYLOADS.update(V3_CORE_PAYLOADS)

# B1 §2.3 (B1-2): the V3 story records publish under schemas/v3_story with their
# own examples and manifest — classified by module, never as V1.
from microdrama.contracts import v3_story as v3_story_contracts  # noqa: E402

V3_STORY_CORE_PAYLOADS: dict[str, type[BaseModel]] = {
    "ConceptIntakeV3": v3_story_contracts.ConceptIntakeV3,
    "ProposalRoundV3": v3_story_contracts.ProposalRoundV3,
    "SeasonBibleV3": v3_story_contracts.SeasonBibleV3,
    "CharacterProfile": v3_story_contracts.CharacterProfile,
    "EpisodePackV3": v3_story_contracts.EpisodePackV3,
    "ContinuityStateV3": v3_story_contracts.ContinuityStateV3,
    "CriticReportV3": v3_story_contracts.CriticReportV3,
    "SeasonDemandListV3": v3_story_contracts.SeasonDemandListV3,
    "ExtensionSeamV3": v3_story_contracts.ExtensionSeamV3,
    "StoryLockBindingV3": v3_story_contracts.StoryLockBindingV3,
}
CORE_PAYLOADS.update(V3_STORY_CORE_PAYLOADS)
ALL_MODELS: dict[str, type[BaseModel]] = {**CORE_PAYLOADS, **SUPPORTING_PAYLOADS}

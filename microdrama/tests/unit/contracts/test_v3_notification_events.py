"""A6a P1: the notification event registry and payload schemas (spec §8.4; GD2; GD3; OQ-5).

The registry maps every §8.4 event name (plus G's GD2 route variant inside
``track.wait_started`` and GD3's two ops edge records) to one payload model.
Bot events are the names the Dramabox Bot handler delivers; the ops edge events
are registered but never notified. The A6b trio (``summary.daily``, ``buffer.low``,
``slo.below``) carries the OQ-5 contract: unavailable-metric representation,
reporting scope and claimed summary date, execution timestamps, aggregate/
correlation identity and deep-link inputs — integer-only (N6-5).
"""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import NAMESPACE_URL, uuid5

import pytest
from pydantic import ValidationError

from microdrama.contracts.examples import V3_VALID_BUILDERS, invalid_cases
from microdrama.contracts.primitives import VersionedPayload
from microdrama.contracts.registry import CORE_PAYLOADS
from microdrama.contracts.v3 import (
    BOT_EVENT_TYPES,
    NOTIFICATION_EVENT_SCHEMAS,
    OPS_EDGE_EVENT_TYPES,
)

NOW = datetime(2026, 11, 19, 2, 0, tzinfo=UTC)
LATER = datetime(2026, 11, 19, 3, 30, tzinfo=UTC)


def uid(name: str):
    return uuid5(NAMESPACE_URL, f"https://microdrama.invalid/a6a/{name}")


SPEC_BOT_NAMES = frozenset(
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
OPS_NAMES = frozenset({"ops.llm_route_paused", "ops.llm_route_resumed"})

NEW_PAYLOAD_MODELS = (
    "GateWaitingPayload",
    "PicksWaitingPayload",
    "ReviewReadyPayload",
    "ReleasePublishedPayload",
    "ReleaseFailedPayload",
    "ReleasePartialPayload",
    "TrackWaitStartedPayload",
    "TrackBlockedPayload",
    "BudgetThresholdPayload",
    "BufferLowPayload",
    "SloBelowPayload",
    "SummaryDailyPayload",
    "LlmRouteEdgePayload",
)


# --- the registry itself ------------------------------------------------------------------------


def test_registry_covers_every_specified_name() -> None:
    assert set(NOTIFICATION_EVENT_SCHEMAS) == SPEC_BOT_NAMES | OPS_NAMES
    assert set(BOT_EVENT_TYPES) == SPEC_BOT_NAMES
    assert set(OPS_EDGE_EVENT_TYPES) == OPS_NAMES
    assert not BOT_EVENT_TYPES & OPS_EDGE_EVENT_TYPES
    # ops edge records are never bot events (GD3); the resumed edge is never a notification
    assert "ops.llm_route_resumed" not in BOT_EVENT_TYPES


def test_every_registered_name_resolves_to_a_versioned_schema() -> None:
    from microdrama.contracts.v3 import NOTIFICATION_EVENT_SCHEMAS as schemas

    for name, model in schemas.items():
        assert issubclass(model, VersionedPayload), name
    # a non-registered name does not resolve
    assert "track.cancelled" not in schemas
    assert "llm.cancel_requested" not in schemas
    assert "amendment.applied" not in schemas


def test_every_new_payload_model_is_registered_and_has_examples() -> None:
    for name in NEW_PAYLOAD_MODELS:
        assert name in CORE_PAYLOADS, name
        assert name in V3_VALID_BUILDERS, name
    invalid_names = {case[0] for case in invalid_cases()}
    for name in NEW_PAYLOAD_MODELS:
        assert name in invalid_names, name


def test_example_builders_validate_against_the_registered_schema() -> None:
    for event_name, model in NOTIFICATION_EVENT_SCHEMAS.items():
        builder = V3_VALID_BUILDERS.get(model.__name__)
        assert builder is not None, event_name
        instance = model.model_validate(builder().model_dump(mode="json"))
        assert instance.schema_version == "1.0"


# --- gate / picks / review ----------------------------------------------------------------------


def test_gate_waiting_roundtrip_and_negatives() -> None:
    from microdrama.contracts.v3 import GateWaitingPayload

    payload = GateWaitingPayload(
        season_id=uid("season"),
        gate="STORY_LOCK",
        activation_id=uid("activation"),
        opened_at=NOW,
        revision=3,
    )
    assert payload.gate == "STORY_LOCK"
    with pytest.raises(ValidationError):
        GateWaitingPayload(
            season_id=uid("season"),
            gate="STORY_LOCK",
            opened_at=NOW,  # activation_id missing
            revision=3,
        )
    with pytest.raises(ValidationError):
        GateWaitingPayload(
            season_id=uid("season"),
            gate="NOT_A_GATE",
            activation_id=uid("activation"),
            opened_at=NOW,
            revision=3,
        )


def test_picks_waiting_need_vocabulary() -> None:
    from microdrama.contracts.v3 import PicksWaitingPayload

    payload = PicksWaitingPayload(
        season_id=uid("season"), episode_id=uid("episode"), need="voice_uploads", pending_count=2
    )
    assert payload.need == "voice_uploads"
    assert payload.due_at is None
    with pytest.raises(ValidationError):
        PicksWaitingPayload(season_id=uid("season"), need="lunch", pending_count=0)
    with pytest.raises(ValidationError):
        PicksWaitingPayload(season_id=uid("season"), need="picks", pending_count=-1)


def test_review_ready_requires_episode() -> None:
    from microdrama.contracts.v3 import ReviewReadyPayload

    payload = ReviewReadyPayload(
        season_id=uid("season"), episode_id=uid("episode"), gate="EPISODE_FINAL", ready_at=NOW
    )
    assert payload.episode_id is not None
    with pytest.raises(ValidationError):
        ReviewReadyPayload(season_id=uid("season"), gate="EPISODE_FINAL", ready_at=NOW)


# --- release family -----------------------------------------------------------------------------


def test_release_published_requires_platforms_and_posts() -> None:
    from microdrama.contracts.v3 import ReleasePublishedPayload

    payload = ReleasePublishedPayload(
        season_id=uid("season"),
        episode_id=uid("episode"),
        platforms=["tiktok", "youtube"],
        post_ids=[uid("post-1"), uid("post-2")],
        published_at=NOW,
    )
    assert len(payload.platforms) == 2
    with pytest.raises(ValidationError):
        ReleasePublishedPayload(
            season_id=uid("season"),
            episode_id=uid("episode"),
            platforms=[],
            post_ids=[],
            published_at=NOW,
        )


def test_release_partial_requires_both_sides_nonempty_and_disjoint() -> None:
    from microdrama.contracts.v3 import ReleasePartialPayload

    ok = ReleasePartialPayload(
        season_id=uid("season"),
        episode_id=uid("episode"),
        succeeded_platforms=["tiktok"],
        failed_platforms=["youtube"],
        post_ids=[uid("post-1")],
        partial_at=NOW,
    )
    assert ok.failed_platforms == ["youtube"]
    overlap = dict(
        season_id=uid("season"),
        episode_id=uid("episode"),
        succeeded_platforms=["tiktok", "youtube"],
        failed_platforms=["youtube"],
        post_ids=[uid("post-1")],
        partial_at=NOW,
    )
    with pytest.raises(ValidationError):
        ReleasePartialPayload(**overlap)
    with pytest.raises(ValidationError):
        ReleasePartialPayload(
            season_id=uid("season"),
            episode_id=uid("episode"),
            succeeded_platforms=["tiktok"],
            failed_platforms=[],  # partial means both sides happened
            post_ids=[uid("post-1")],
            partial_at=NOW,
        )


def test_release_failed_reason_is_bounded_prose() -> None:
    from microdrama.contracts.v3 import ReleaseFailedPayload

    payload = ReleaseFailedPayload(
        season_id=uid("season"),
        episode_id=None,
        platform="tiktok",
        reason="upload rejected",
        job_id=uid("job"),
        failed_at=NOW,
    )
    assert payload.platform == "tiktok"
    with pytest.raises(ValidationError):
        ReleaseFailedPayload(season_id=uid("season"), reason="", failed_at=NOW)


# --- track.wait_started: GD2's dual shape --------------------------------------------------------


def _route_variant() -> dict:
    return dict(
        scope="route:dramabox-llm",
        cause="QUOTA_UNREADABLE",
        retry_at=LATER,
        edges="rising",
    )


def _per_job_variant() -> dict:
    return dict(
        season_id=uid("season"),
        track="production",
        cause="QUOTA_5H",
        job_id=uid("job"),
        revision=7,
    )


def test_track_wait_started_accepts_both_shapes() -> None:
    from microdrama.contracts.v3 import TrackWaitStartedPayload

    route = TrackWaitStartedPayload.model_validate(_route_variant())
    assert route.scope == "route:dramabox-llm"
    assert route.edges == "rising"
    assert route.season_id is None and route.track is None
    per_job = TrackWaitStartedPayload.model_validate(_per_job_variant())
    assert per_job.cause == "QUOTA_5H"
    assert per_job.scope is None and per_job.edges is None
    # per-job accepts every DeferReason value the runtime persists
    for cause in ("PACE_WEEK", "BUDGET", "CONCURRENCY", "GATEWAY_UNAVAILABLE"):
        body = _per_job_variant() | {"cause": cause}
        assert TrackWaitStartedPayload.model_validate(body).cause == cause


def test_track_wait_started_refuses_wrong_scope_mashups() -> None:
    from microdrama.contracts.v3 import TrackWaitStartedPayload

    with pytest.raises(ValidationError):  # route scope with a season smuggled in
        TrackWaitStartedPayload.model_validate(_route_variant() | {"season_id": uid("season")})
    with pytest.raises(ValidationError):  # route scope with a track smuggled in
        TrackWaitStartedPayload.model_validate(_route_variant() | {"track": "production"})
    with pytest.raises(ValidationError):  # per-job cause vocabulary inside the route variant
        TrackWaitStartedPayload.model_validate(_route_variant() | {"cause": "CONCURRENCY"})
    with pytest.raises(ValidationError):  # route variant without its rising edge
        TrackWaitStartedPayload.model_validate(
            {k: v for k, v in _route_variant().items() if k != "edges"}
        )
    with pytest.raises(ValidationError):  # per-job shape with the route's edges field
        TrackWaitStartedPayload.model_validate(_per_job_variant() | {"edges": "rising"})
    with pytest.raises(ValidationError):  # per-job shape missing its track
        TrackWaitStartedPayload.model_validate(
            {k: v for k, v in _per_job_variant().items() if k != "track"}
        )
    with pytest.raises(ValidationError):  # unknown scope token
        TrackWaitStartedPayload.model_validate(_route_variant() | {"scope": "route:other"})


def test_track_blocked_shape() -> None:
    from microdrama.contracts.v3 import TrackBlockedPayload

    payload = TrackBlockedPayload(
        season_id=uid("season"),
        track="production",
        blocked_kind="OVERRUN",
        detail="billing beyond the cap",
        blocked_at=NOW,
    )
    assert payload.job_id is None
    with pytest.raises(ValidationError):
        TrackBlockedPayload(
            season_id=uid("season"), track="production", blocked_kind="", detail="x", blocked_at=NOW
        )
    with pytest.raises(ValidationError):
        TrackBlockedPayload(
            season_id=uid("season"), track="qa", blocked_kind="OVERRUN", detail="x", blocked_at=NOW
        )


# --- budget.threshold_reached --------------------------------------------------------------------


def test_budget_threshold_is_an_integer_percentage() -> None:
    from microdrama.contracts.v3 import BudgetThresholdPayload

    payload = BudgetThresholdPayload(
        threshold_pct=80,
        season_id=uid("season"),
        episode_id=uid("episode"),
        revision=12,
        committed_micro_usd=8_000_000,
        cap_micro_usd=10_000_000,
        crossed_at=NOW,
    )
    assert payload.threshold_pct == 80
    body = dict(
        threshold_pct=101,
        season_id=uid("season"),
        revision=1,
        committed_micro_usd=1,
        cap_micro_usd=2,
        crossed_at=NOW,
    )
    with pytest.raises(ValidationError):
        BudgetThresholdPayload(**body)
    body["threshold_pct"] = 0
    with pytest.raises(ValidationError):
        BudgetThresholdPayload(**body)
    body["threshold_pct"] = 80.5  # floats are never integers here
    with pytest.raises(ValidationError):
        BudgetThresholdPayload(**body)


# --- GD3's ops edge payload ----------------------------------------------------------------------


def test_llm_route_edge_payload_optional_fields() -> None:
    from microdrama.contracts.v3 import LlmRouteEdgePayload

    minimal = LlmRouteEdgePayload.model_validate(
        {"route": "dramabox-llm", "probe": {"readable": True, "read_at": NOW}}
    )
    assert minimal.cause is None and minimal.retry_at is None
    assert minimal.probe.week_bp_per_day_left is None and minimal.probe.error is None
    full = LlmRouteEdgePayload.model_validate(
        {
            "route": "dramabox-llm",
            "cause": "PACE_WEEK",
            "retry_at": LATER,
            "probe": {
                "readable": False,
                "read_at": NOW,
                "week_bp_per_day_left": 120,
                "error": "quota page returned 503",
            },
        }
    )
    assert full.probe.error is not None
    with pytest.raises(ValidationError):  # probe without its read timestamp
        LlmRouteEdgePayload.model_validate({"route": "dramabox-llm", "probe": {"readable": True}})
    with pytest.raises(ValidationError):  # cause vocabulary is closed
        LlmRouteEdgePayload.model_validate(
            {"route": "dramabox-llm", "cause": "BORED", "probe": {"readable": True, "read_at": NOW}}
        )


# --- the A6b trio (OQ-5) -------------------------------------------------------------------------


def _trio_common() -> dict:
    return dict(
        summary_date="2026-11-19",
        evaluated_at=NOW,
        season_ids=[uid("season-1"), uid("season-2")],
        firing_id=uid("firing"),
        link_path="/summary?date=2026-11-19",
    )


def test_buffer_low_contract() -> None:
    from microdrama.contracts.v3 import BufferLowPayload

    payload = BufferLowPayload(**_trio_common(), days_ahead=1, target_days=3, alert_below_days=2)
    assert payload.link_path.startswith("/summary")
    with pytest.raises(ValidationError):  # claimed summary date is a Bangkok local date
        BufferLowPayload(**(_trio_common() | {"summary_date": "19-11-2026"}), days_ahead=1)
    with pytest.raises(ValidationError):  # reporting scope is never empty
        BufferLowPayload(**(_trio_common() | {"season_ids": []}), days_ahead=1)
    with pytest.raises(ValidationError):  # firing identity is required (correlation)
        BufferLowPayload(
            **{k: v for k, v in _trio_common().items() if k != "firing_id"}, days_ahead=1
        )
    with pytest.raises(ValidationError):  # integers only (N6-5)
        BufferLowPayload(**_trio_common(), days_ahead=1.5)


def test_slo_below_cross_multiplied_boundary() -> None:
    from microdrama.contracts.v3 import SloBelowPayload

    below = SloBelowPayload(
        **_trio_common(),
        approved_count=3,
        window_days=7,
        required_numerator=5,
        required_denominator=4,
        catchup_count=1,
        catchup_window_days=2,
    )
    assert below.required_numerator == 5
    # exactly at the 1.25/day boundary (4*7 == 5*7 -> not below) is refused
    with pytest.raises(ValidationError):
        SloBelowPayload(
            **_trio_common(),
            approved_count=35,
            window_days=28,
            required_numerator=5,
            required_denominator=4,
            catchup_count=0,
            catchup_window_days=2,
        )
    with pytest.raises(ValidationError):
        SloBelowPayload(**_trio_common(), approved_count=-1, window_days=7)


def test_summary_daily_unavailable_metric_representation() -> None:
    from microdrama.contracts.v3 import SummaryDailyPayload

    gated = SummaryDailyPayload.model_validate(
        _trio_common()
        | {
            "health": {
                "last_success_age_s": 12,
                "interval_s": 60,
                "healthy": True,
                "errors_24h": 0,
            },
            "buffer": {"available": False, "reason": "GATE_INACTIVE"},
            "slo": {"available": False, "reason": "GATE_INACTIVE"},
        }
    )
    assert gated.buffer.reason == "GATE_INACTIVE" and gated.buffer.days_ahead is None
    assert gated.slo.approved_count is None
    available = SummaryDailyPayload.model_validate(
        _trio_common()
        | {
            "health": {
                "last_success_age_s": None,
                "interval_s": 60,
                "healthy": False,
                "errors_24h": 3,
            },
            "buffer": {"available": True, "days_ahead": 4, "target_days": 3, "alert_below_days": 2},
            "slo": {
                "available": True,
                "approved_count": 12,
                "window_days": 7,
                "required_numerator": 5,
                "required_denominator": 4,
                "catchup_count": 2,
                "catchup_window_days": 2,
            },
        }
    )
    assert available.health.last_success_age_s is None and not available.health.healthy
    assert available.buffer.days_ahead == 4
    # an unavailable metric carries its reason and never its value; an available one the reverse
    with pytest.raises(ValidationError):
        SummaryDailyPayload.model_validate(
            _trio_common()
            | {
                "health": {
                    "last_success_age_s": 5,
                    "interval_s": 60,
                    "healthy": True,
                    "errors_24h": 0,
                },
                "buffer": {"available": False, "days_ahead": 4, "reason": "GATE_INACTIVE"},
                "slo": {"available": False, "reason": "GATE_INACTIVE"},
            }
        )
    with pytest.raises(ValidationError):
        SummaryDailyPayload.model_validate(
            _trio_common()
            | {
                "health": {
                    "last_success_age_s": 5,
                    "interval_s": 60,
                    "healthy": True,
                    "errors_24h": 0,
                },
                "buffer": {"available": True, "reason": "GATE_INACTIVE"},
                "slo": {"available": True, "approved_count": 1, "window_days": 7},
            }
        )


def test_summary_date_is_a_real_calendar_date() -> None:
    from microdrama.contracts.v3 import BufferLowPayload

    with pytest.raises(ValidationError):
        BufferLowPayload(**(_trio_common() | {"summary_date": "2026-02-30"}), days_ahead=1)


def test_an_unavailable_slo_metric_carries_none_of_its_values() -> None:
    """C8/#476b: the unavailable-metric contract is all-or-none — available=False
    with PARTIAL values (only approved_count=9) fails, exactly as a value with
    no availability does. An unavailable SLO block names its reason and carries
    none of approved_count/window_days/catchup_count."""
    from microdrama.contracts.v3 import SummaryDailyPayload

    health = {
        "last_success_age_s": 12,
        "interval_s": 60,
        "healthy": True,
        "errors_24h": 0,
    }
    with pytest.raises(ValidationError):
        SummaryDailyPayload.model_validate(
            _trio_common()
            | {
                "health": health,
                "buffer": {"available": True, "days_ahead": 4},
                "slo": {
                    "available": False,
                    "approved_count": 9,  # partial: the other values absent
                    "reason": "GATE_INACTIVE",
                },
            }
        )
    with pytest.raises(ValidationError):
        SummaryDailyPayload.model_validate(
            _trio_common()
            | {
                "health": health,
                "buffer": {"available": True, "days_ahead": 4},
                "slo": {"available": False, "window_days": 7, "reason": "GATE_INACTIVE"},
            }
        )
    # the clean unavailable form still validates
    gated = SummaryDailyPayload.model_validate(
        _trio_common()
        | {
            "health": health,
            "buffer": {"available": True, "days_ahead": 4},
            "slo": {"available": False, "reason": "GATE_INACTIVE"},
        }
    )
    assert (gated.slo.approved_count, gated.slo.window_days, gated.slo.catchup_count) == (
        None,
        None,
        None,
    )

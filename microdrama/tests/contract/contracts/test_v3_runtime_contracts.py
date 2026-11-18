"""A3 §2.2 contract rows: the shared V3 step input and the track event payloads.

`V3ScopedStepInput` is the shared base every later phase's job input carries the
fence through; `track.cancelled` / `track.rewound` are registered with payload
schemas (AC-19 naming: dotted event-type segments start with a letter, checked by
`DomainEvent.event_type`'s pattern). The generated-contract drift check stays green.
"""

from __future__ import annotations

import json
from pathlib import Path

from pydantic import ValidationError

from microdrama.contracts import build
from microdrama.contracts.events import DomainEvent
from microdrama.contracts.examples import V3_VALID_BUILDERS
from microdrama.contracts.registry import ALL_MODELS, V3_CORE_PAYLOADS
from microdrama.contracts.v3 import TrackCancelledPayload, TrackRewoundPayload, V3ScopedStepInput

MODULE_ROOT = Path(__file__).resolve().parents[3]


def test_v3_scoped_step_input_is_registered_and_generated() -> None:
    assert V3_CORE_PAYLOADS["V3ScopedStepInput"] is V3ScopedStepInput
    assert "V3ScopedStepInput" in V3_VALID_BUILDERS
    example = V3_VALID_BUILDERS["V3ScopedStepInput"]()
    assert example.expected_content_revision >= 0
    schema = json.loads(
        (MODULE_ROOT / "contracts" / "schemas" / "v3" / "V3ScopedStepInput.schema.json").read_text()
    )
    assert schema["additionalProperties"] is False
    # the fence is a required, bounded integer on every scoped step input
    props = schema["properties"]
    assert props["expected_content_revision"]["minimum"] == 0
    assert "expected_content_revision" in schema["required"]
    assert schema["properties"]["track"]["enum"] == ["planning", "production", "release"]


def test_v3_scoped_step_input_rejects_negative_and_foreign_fences() -> None:
    import pytest

    base = V3_VALID_BUILDERS["V3ScopedStepInput"]().model_dump(mode="json")
    with pytest.raises(ValidationError):
        V3ScopedStepInput.model_validate({**base, "expected_content_revision": -1})
    with pytest.raises(ValidationError):
        V3ScopedStepInput.model_validate({**base, "track": "sideways"})
    with pytest.raises(ValidationError):
        V3ScopedStepInput.model_validate({**base, "expected_content_revision": None})


def test_track_event_payloads_registered_and_valid() -> None:
    for name in ("TrackCancelledPayload", "TrackRewoundPayload"):
        assert name in V3_CORE_PAYLOADS
        assert name in V3_VALID_BUILDERS
        assert name in ALL_MODELS
        schema = json.loads(
            (MODULE_ROOT / "contracts" / "schemas" / "v3" / f"{name}.schema.json").read_text()
        )
        assert schema["additionalProperties"] is False
    cancelled = V3_VALID_BUILDERS["TrackCancelledPayload"]()
    assert isinstance(cancelled, TrackCancelledPayload)
    rewound = V3_VALID_BUILDERS["TrackRewoundPayload"]()
    assert isinstance(rewound, TrackRewoundPayload)
    # the emitted event validates as a DomainEvent with the AC-19 event-type pattern
    event = DomainEvent.model_validate(
        {
            "event_id": "00000000-0000-0000-0000-000000000001",
            "event_type": "track.cancelled",
            "aggregate_type": "season",
            "aggregate_id": str(cancelled.season_id),
            "sequence": 1,
            "correlation_id": "00000000-0000-0000-0000-000000000002",
            "occurred_at": "2026-11-18T00:00:00Z",
            "payload": cancelled.model_dump(mode="json"),
        }
    )
    assert event.event_type == "track.cancelled"
    rewound_event = DomainEvent.model_validate(
        {
            "event_id": "00000000-0000-0000-0000-000000000003",
            "event_type": "track.rewound",
            "aggregate_type": "season",
            "aggregate_id": "00000000-0000-0000-0000-000000000004",
            "sequence": 1,
            "correlation_id": "00000000-0000-0000-0000-000000000005",
            "occurred_at": "2026-11-18T00:00:00Z",
            "payload": rewound.model_dump(mode="json", by_alias=True),
        }
    )
    assert rewound_event.event_type == "track.rewound"
    assert "from" in rewound_event.payload and "to" in rewound_event.payload


def test_generated_contracts_still_drift_free() -> None:
    assert build.main(["--check"]) == 0


def test_amendment_contracts_registered_and_valid() -> None:
    """A4 §3.5: the amendment command/impact/payload schemas publish under
    schemas/v3, the builders build, and `amendment.applied` validates as a
    DomainEvent with the AC-19 event-type pattern."""
    from microdrama.contracts.v3 import (
        AmendmentAppliedPayload,
        AmendmentImpact,
        V3AmendmentConfirmCommand,
        V3AmendmentPlanRequest,
    )

    for name in (
        "V3AmendmentPlanRequest",
        "V3AmendmentConfirmCommand",
        "AmendmentImpact",
        "AmendmentAppliedPayload",
    ):
        assert name in V3_CORE_PAYLOADS
        assert name in V3_VALID_BUILDERS
        assert name in ALL_MODELS
        schema = json.loads(
            (MODULE_ROOT / "contracts" / "schemas" / "v3" / f"{name}.schema.json").read_text()
        )
        assert schema["additionalProperties"] is False
    plan = V3_VALID_BUILDERS["V3AmendmentPlanRequest"]()
    assert isinstance(plan, V3AmendmentPlanRequest)
    confirm = V3_VALID_BUILDERS["V3AmendmentConfirmCommand"]()
    assert isinstance(confirm, V3AmendmentConfirmCommand)
    impact = V3_VALID_BUILDERS["AmendmentImpact"]()
    assert isinstance(impact, AmendmentImpact)
    applied = V3_VALID_BUILDERS["AmendmentAppliedPayload"]()
    assert isinstance(applied, AmendmentAppliedPayload)
    event = DomainEvent.model_validate(
        {
            "event_id": "00000000-0000-0000-0000-000000000002",
            "event_type": "amendment.applied",
            "aggregate_type": "season",
            "aggregate_id": "00000000-0000-0000-0000-000000000003",
            "sequence": 1,
            "correlation_id": "00000000-0000-0000-0000-000000000004",
            "occurred_at": "2026-11-18T12:00:00Z",
            "payload": applied.model_dump(mode="json"),
        }
    )
    assert event.event_type == "amendment.applied"

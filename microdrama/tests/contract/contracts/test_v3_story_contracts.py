"""B1 §2.3 (B-T2's validator clauses): the V3 story records and V3ProductionLimits.

V3 validators reject the shapes the V1/V2 generations admitted (a 180 s episode
at the V2 band, a 10-episode count at the V1 rule) and the shapes no generation
admits (episode numbers >= 9000, out-of-enum emotions, speaker/location/brief
limit breaches); the seal/hash machinery round-trips; the namespace and one
derived ID are stable (OQ-4); the committed examples validate and the negatives
are refused.
"""

from __future__ import annotations

import uuid

import pytest
from pydantic import ValidationError

from microdrama.contracts.examples import (
    V3_STORY_VALID_BUILDERS,
    invalid_cases,
    v3_character_profile,
    v3_concept_intake,
    v3_continuity_state,
    v3_critic_report,
    v3_episode_pack,
    v3_proposal,
    v3_proposal_round,
    v3_season_bible,
)
from microdrama.contracts.hashing import canonical_hash
from microdrama.contracts.v3_story import (
    BIBLE_FREE_TEXT_SECTIONS,
    STORY_V3_NS,
    V3_LIMITS,
    RecapEntry,
    RecapPlan,
    RecordRef,
    v3_demand_id,
    v3_story_record_id,
    verify_v3_record_hash,
)


def _patched(builder, **changes):
    """Rebuild a sealed example with field changes (the seal is recomputed)."""
    record = builder()
    fields = record.model_dump(mode="python", exclude={"content_sha256"})
    fields.update(changes)
    return type(record).seal(**fields)


# --- the namespace (OQ-4) ------------------------------------------------------------------------


def test_story_v3_ns_is_the_script_maker_convention_and_one_derived_id_is_stable() -> None:
    from uuid import NAMESPACE_URL, uuid5

    assert STORY_V3_NS == uuid5(NAMESPACE_URL, "https://microdrama.invalid/story/v3")
    scope = uuid.UUID("00000000-0000-5000-8000-000000000001")
    assert v3_story_record_id("intake", scope) == uuid5(STORY_V3_NS, f"intake:{scope}")
    assert v3_story_record_id("episode", scope, "7") == uuid5(STORY_V3_NS, f"episode:{scope}:7")
    assert v3_demand_id(scope, "CHARACTER", "fon") == uuid5(
        STORY_V3_NS, f"demand:{scope}:CHARACTER:fon"
    )


# --- V3ProductionLimits: the frozen values (phase-B §2.2) -----------------------------------------


def test_v3_production_limits_values() -> None:
    assert (V3_LIMITS.episode_count_min, V3_LIMITS.episode_count_max) == (20, 30)
    assert V3_LIMITS.default_requested_episode_count == 24
    assert (V3_LIMITS.runtime_min_ms, V3_LIMITS.runtime_max_ms) == (105_000, 135_000)
    assert V3_LIMITS.runtime_target_ms == 120_000
    assert V3_LIMITS.recap_max_ms == 10_000
    assert V3_LIMITS.cta_max_ms == 5_000
    assert V3_LIMITS.speakers_per_episode_max == 5
    assert V3_LIMITS.speakers_per_beat_max == 2
    assert (V3_LIMITS.cast_briefs_min, V3_LIMITS.cast_briefs_max) == (3, 6)
    assert V3_LIMITS.locations_per_episode_max == 3
    assert (V3_LIMITS.episode_number_min, V3_LIMITS.episode_number_max) == (1, 8_999)


# --- the B-T2 validator clauses --------------------------------------------------------------------


def test_v3_intake_refuses_counts_outside_the_20_30_band() -> None:
    with pytest.raises(ValidationError):
        _patched(v3_concept_intake, requested_episode_count=10)  # the V1 rule
    with pytest.raises(ValidationError):
        _patched(v3_concept_intake, requested_episode_count=19)
    with pytest.raises(ValidationError):
        _patched(v3_concept_intake, requested_episode_count=31)
    assert _patched(v3_concept_intake, requested_episode_count=20).requested_episode_count == 20
    assert _patched(v3_concept_intake, requested_episode_count=30).requested_episode_count == 30


def test_v3_intake_refuses_trend_mode() -> None:
    with pytest.raises(ValidationError):
        _patched(v3_concept_intake, mode="TREND")


def test_v3_pack_refuses_the_v2_duration_generation() -> None:
    # a 180_000 ms V2-band runtime is refused: the deterministic sum must equal
    # estimated_runtime_ms AND lie in the 105-135 s band
    with pytest.raises(ValidationError):
        _patched(v3_episode_pack, estimated_runtime_ms=180_000)
    with pytest.raises(ValidationError):
        _patched(v3_episode_pack, estimated_runtime_ms=100_000)


def test_v3_pack_refuses_episode_numbers_in_the_extension_range() -> None:
    pack = v3_episode_pack()
    recap = RecapPlan(
        recap_source=RecordRef(
            record_id=pack.record_id, version=1, content_sha256=pack.content_sha256
        ),
        entries=[RecapEntry(beat_id="beat-2", line_ids=["line-3"])],
        estimated_ms=5_000,
    )
    with pytest.raises(ValidationError):
        _patched(v3_episode_pack, episode_number=9_000)  # OF-3: >= 9000 refused
    with pytest.raises(ValidationError):
        _patched(v3_episode_pack, episode_number=0)
    at_boundary = _patched(
        v3_episode_pack,
        episode_number=8_999,
        recap_plan=recap,
        estimated_runtime_ms=119_000,  # + the recap's 5 s
    )
    assert at_boundary.episode_number == 8_999


def test_v3_pack_refuses_out_of_enum_emotion() -> None:
    pack = v3_episode_pack()
    lines = [line.model_dump(mode="python") for line in pack.lines]
    lines[0]["emotion"] = "MELANCHOLY"
    with pytest.raises(ValidationError):
        _patched(v3_episode_pack, lines=lines)


def test_v3_pack_speaker_limits() -> None:
    pack = v3_episode_pack()
    # > 2 distinct speakers in one beat
    base_lines = [line.model_dump(mode="python") for line in pack.lines]
    crowded = [dict(line) for line in base_lines]
    for index in (0, 1, 2):
        crowded[index]["speaker"] = str(
            v3_demand_id(pack.planning_scope_id, "CHARACTER", f"s{index}")
        )
        crowded[index]["beat_id"] = pack.scenes[0].beats[0].beat_id
    with pytest.raises(ValidationError, match="speakers"):
        _patched(v3_episode_pack, lines=crowded)
    # > 5 distinct speakers in the episode (one per line, distinct beats)
    many = [dict(line) for line in base_lines]
    beats = [beat.beat_id for scene in pack.scenes for beat in scene.beats]
    for index in range(5):
        many.append(
            {
                **base_lines[0],
                "line_id": f"line-x-{index}",
                "beat_id": beats[index % len(beats)],
                "speaker": str(v3_demand_id(pack.planning_scope_id, "CHARACTER", f"crowd-{index}")),
            }
        )
    with pytest.raises(ValidationError, match="speakers"):
        _patched(v3_episode_pack, lines=many)


def test_v3_pack_location_limit_counts_distinct_location_demands() -> None:
    pack = v3_episode_pack()
    template = pack.scenes[0].model_dump(mode="python")
    scenes = []
    for index in range(4):  # four scenes, four distinct location demands
        scene = dict(template)
        scene["scene_id"] = f"scene-{index + 1}"
        scene["location"] = {
            **template["location"],
            "demand_id": str(v3_demand_id(pack.planning_scope_id, "LOCATION", f"loc-{index + 1}")),
        }
        scenes.append(scene)
    with pytest.raises(ValidationError, match="locations"):
        _patched(v3_episode_pack, scenes=scenes)


def test_v3_proposal_brief_limits() -> None:
    one = v3_proposal(1).model_dump(mode="python")
    two = v3_proposal(2).model_dump(mode="python")
    too_few = dict(one)
    too_few["cast_briefs"] = too_few["cast_briefs"][:2]  # < 3
    with pytest.raises(ValidationError):
        _patched(v3_proposal_round, proposals=[too_few, two])
    too_many = dict(one)
    brief = one["cast_briefs"][0]
    too_many["cast_briefs"] = [dict(brief, character_key=f"c{i}") for i in range(7)]  # > 6
    with pytest.raises(ValidationError):
        _patched(v3_proposal_round, proposals=[too_many, two])


def test_v3_continuity_packs_the_pb9_source_pins() -> None:
    state = v3_continuity_state()
    pack = v3_episode_pack()
    assert state.source_pack_version == pack.version
    assert state.source_pack_sha256 == pack.content_sha256


def test_v3_bible_refuses_broken_joey_order_and_tbd_in_sections() -> None:
    bible = v3_season_bible()
    sections = [section.model_dump(mode="python") for section in bible.sections]
    swapped = list(sections)
    swapped[0], swapped[1] = swapped[1], swapped[0]
    with pytest.raises(ValidationError, match="Joey"):
        _patched(v3_season_bible, sections=swapped)
    tbd_body = [dict(section) for section in sections]
    tbd_body[0]["body"] = "series bible [TBD] section"
    with pytest.raises(ValidationError, match="TBD"):
        _patched(v3_season_bible, sections=tbd_body)


def test_v3_profile_requires_a_voice_descriptor_when_the_character_speaks() -> None:
    profile = v3_character_profile()
    fields = profile.model_dump(mode="python", exclude={"content_sha256"})
    with pytest.raises(ValidationError, match="voice"):
        type(profile).seal(**{**fields, "voice_descriptor": None})  # speaks stays True
    silent = _patched(v3_character_profile, speaks=False, voice_descriptor=None)
    assert silent.speaks is False and silent.voice_descriptor is None


# --- the seal/hash round-trip -----------------------------------------------------------------------


def test_v3_records_seal_and_round_trip_through_json() -> None:
    for name, builder in V3_STORY_VALID_BUILDERS.items():
        record = builder()
        verify_v3_record_hash(record)
        dumped = record.model_dump(mode="json")
        revived = type(record).model_validate(dumped)
        assert revived == record, name
        assert canonical_hash(revived) == canonical_hash(record)
        with pytest.raises(ValidationError):
            type(record).model_validate(
                {**dumped, "content_sha256": "0" * 64}
            )  # a stale hash never validates


# --- the critic report: a clean round is representable -----------------------------------------------


def test_a_clean_critic_report_seals_with_zero_findings() -> None:
    """A critic round that found nothing persists honestly: both the episode and
    the season report validate with an empty findings list — no fabricated
    finding is needed to seal or store a clean report."""
    episode_report = _patched(v3_critic_report, findings=[])
    assert episode_report.findings == []
    assert episode_report.content_hash_matches()
    season_report = _patched(
        v3_critic_report, scope="season", episode_number=None, findings=[]
    )
    assert season_report.findings == []
    assert season_report.scope == "season"
    assert season_report.content_hash_matches()


# --- the committed examples and the negatives --------------------------------------------------------


def test_v3_story_invalid_cases_are_refused() -> None:
    cases = [case for case in invalid_cases() if case[0] in set(V3_STORY_VALID_BUILDERS)]
    assert len(cases) >= 10
    for model_name, _case_id, _reason, payload in cases:
        model = type(V3_STORY_VALID_BUILDERS[model_name]())
        with pytest.raises(ValidationError):
            model.model_validate(payload)


def test_bible_free_text_sections_follow_the_joey_order() -> None:
    assert BIBLE_FREE_TEXT_SECTIONS == tuple(
        sorted(
            BIBLE_FREE_TEXT_SECTIONS,
            key=BIBLE_FREE_TEXT_SECTIONS.index,
        )
    )
    assert "premise" == BIBLE_FREE_TEXT_SECTIONS[0]
    assert "pacing_rule" == BIBLE_FREE_TEXT_SECTIONS[-1]

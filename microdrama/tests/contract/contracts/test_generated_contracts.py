"""`make contracts` outputs are complete, valid, deterministic and committed."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

from microdrama.contracts import CONTRACT_VERSION, build
from microdrama.contracts.examples import (
    V2_VALID_BUILDERS,
    V3_STORY_VALID_BUILDERS,
    V3_VALID_BUILDERS,
    VALID_BUILDERS,
    episode_review_view,
    invalid_cases,
)
from microdrama.contracts.registry import ALL_MODELS, CORE_PAYLOADS
from microdrama.contracts.routes import EpisodeReviewView

MODULE_ROOT = Path(__file__).resolve().parents[3]
#: B1's base commit — the frozen-baseline oracle for the V1/V2 artifact trees
#: (the three contract modules are compared against the Phase A baseline
#: `9757d42` itself; the artifacts against B1's base, because T031 R5's
#: `PodCreateRequest.provision_models` / `ProviderOperationResult.sampler_ms`
#: regen landed between the two — operator-approved, pre-B1).
B1_BASE = "c52c9e9d9bb6faac31c73aab7430fe5367900da3"


def test_every_spec_payload_has_valid_and_invalid_examples() -> None:
    assert set(VALID_BUILDERS) | (set(V2_VALID_BUILDERS) - {"V1ManifestReadback"}) == (
        set(CORE_PAYLOADS) - set(V3_VALID_BUILDERS) - set(V3_STORY_VALID_BUILDERS)
    )
    assert {case[0] for case in invalid_cases()} >= set(CORE_PAYLOADS)
    assert (
        len(CORE_PAYLOADS) == 94
    )  # A1 §4: +V3DecisionCommand, +SeasonRevisionNote; A2 §6: +SeasonCostsV3; A3 §2.2: +V3ScopedStepInput, +TrackCancelledPayload, +TrackRewoundPayload; A4 §3.5: +V3AmendmentPlanRequest, +V3AmendmentConfirmCommand, +AmendmentImpact, +AmendmentAppliedPayload; A6a §8.4: +12 bot event payloads, +LlmRouteEdgePayload; A5 (C6/#474): +9 progress contracts (TabProgress, TabPrimaryAction, TabVector, WaitingItem, WaitRow, BudgetStateV3, ReleaseTodayRow, EpisodeBoardRow, V3SeasonProgress); B1 §2.3: +10 V3 story records (ConceptIntakeV3, ProposalRoundV3, SeasonBibleV3, CharacterProfile, EpisodePackV3, ContinuityStateV3, CriticReportV3, SeasonDemandListV3, ExtensionSeamV3, StoryLockBindingV3)


def test_generated_files_validate() -> None:
    assert build.validate(build.render()) == []


def test_committed_contracts_match_source() -> None:
    assert build.main(["--check"]) == 0


def test_version_file() -> None:
    assert (
        (MODULE_ROOT / "contracts" / "VERSION").read_text().strip() == CONTRACT_VERSION == "2.19.0"
    )


def test_episode_review_view_exposes_typed_manifest_and_keeps_legacy_v1_readback() -> None:
    current = episode_review_view()
    assert current.release_approval_manifest is not None
    assert current.release_approval_manifest.schema_version == "2.0"
    legacy_payload = current.model_dump(mode="json")
    legacy_payload.pop("release_approval_manifest")
    legacy = EpisodeReviewView.model_validate(legacy_payload)
    assert legacy.schema_version == "1.0"
    assert legacy.release_approval_manifest is None


def test_generation_is_deterministic_across_hash_seeds() -> None:
    code = (
        "from microdrama.contracts import build; import hashlib, json;"
        "f = build.render();"
        "print(hashlib.sha256(json.dumps(f, sort_keys=True).encode()).hexdigest())"
    )
    digests = set()
    for seed in ("0", "1", "12345"):
        env = {**os.environ, "PYTHONHASHSEED": seed, "PYTHONPATH": str(MODULE_ROOT / "src")}
        out = subprocess.run(
            [sys.executable, "-c", code], env=env, capture_output=True, text=True, check=True
        )
        digests.add(out.stdout.strip())
    assert len(digests) == 1


def test_schemas_are_closed_objects() -> None:
    for name in ALL_MODELS:
        schema = json.loads(
            (
                MODULE_ROOT
                / "contracts"
                / "schemas"
                / build._schema_generation(ALL_MODELS[name])[0]
                / f"{name}.schema.json"
            ).read_text()
        )
        assert schema.get("additionalProperties") is False, (
            f"{name} schema must reject unknown fields"
        )


def test_structural_defects_are_rejected_by_the_published_schemas() -> None:
    for name in build.SCHEMA_MUST_REJECT:
        model_name = name.split("__", 1)[0]
        version_dir = build._schema_generation(ALL_MODELS[model_name])[0]
        manifest = json.loads(
            (MODULE_ROOT / "contracts" / "examples" / version_dir / "manifest.json").read_text()
        )
        entry = manifest[f"examples/{version_dir}/invalid/{name}.json"]
        assert entry["json_schema_rejects"] is True, name


# --- B1 (B1-2, OB-10): the no-drift oracle and the v3_story disjointness -------------------------


def _git(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", MODULE_ROOT, *args], capture_output=True, text=True, check=False
    )


def test_b1_v1_v2_contract_modules_are_byte_identical_to_the_phase_a_baseline() -> None:
    """B-T1/B-T2 (OB-10): the three V1/V2 contract modules are byte-identical to
    the accepted Phase A baseline `9757d42` — B1's contract bump classifies and
    registers without touching them."""
    result = _git(
        "diff",
        "--exit-code",
        "9757d42",
        "--",
        "src/microdrama/contracts/season.py",
        "src/microdrama/contracts/v2.py",
        "src/microdrama/contracts/primitives.py",
    )
    assert result.returncode == 0, result.stdout + result.stderr


def test_b1_regenerated_v1_v2_artifacts_are_byte_identical_across_the_b1_diff() -> None:
    """B-T1/B-T2 (OB-10): the committed V1/V2 schema/example trees are
    byte-identical across the B1 diff — `build.main(["--check"])` proves the
    committed artifacts equal the regenerated ones, so an empty B1 diff over the
    trees proves the regenerated artifacts are byte-identical. Only the new
    `v3_story` trees appear (the v3 trees carry D2's regeneration — see below)."""
    result = _git(
        "diff",
        "--exit-code",
        B1_BASE,
        "--",
        "contracts/schemas/v1",
        "contracts/schemas/v2",
        "contracts/examples/v1",
        "contracts/examples/v2",
        "contracts/VERSION",
        "contracts/COMPATIBILITY.md",
    )
    assert result.returncode == 0, result.stdout + result.stderr


#: B1 §5 D2 (P7): the only v3 artifacts the decision-target delta regenerates —
#: `V3DecisionCommand`'s schema/examples, the models whose schemas embed
#: `RevisionNoteTarget`, and the examples manifest that hashes them.
_D2_V3_REGENERATED = {
    "contracts/schemas/v3/AmendmentImpact.schema.json",
    "contracts/schemas/v3/SeasonRevisionNote.schema.json",
    "contracts/schemas/v3/V3AmendmentConfirmCommand.schema.json",
    "contracts/schemas/v3/V3AmendmentPlanRequest.schema.json",
    "contracts/schemas/v3/V3DecisionCommand.schema.json",
    "contracts/examples/v3/invalid/V3DecisionCommand__v3_revise_without_notes.json",
    "contracts/examples/v3/invalid/V3DecisionCommand__v3_season_revise_with_feedback.json",
    "contracts/examples/v3/valid/V3DecisionCommand.json",
    "contracts/examples/v3/valid/V3DecisionCommand__approve.json",
    "contracts/examples/v3/manifest.json",
}


def test_b1_d2_changes_exactly_the_d2_v3_regeneration_surface() -> None:
    """B1 §5 D2 (P7): the v3 trees change across the B1 diff by exactly the D2
    regeneration — the decision-target delta touches the command's schema,
    examples and the models embedding `RevisionNoteTarget`, nothing else."""
    result = _git(
        "diff", "--name-only", B1_BASE, "--", "contracts/schemas/v3", "contracts/examples/v3"
    )
    changed = {
        line.removeprefix("microdrama/") for line in result.stdout.splitlines() if line.strip()
    }
    assert changed == _D2_V3_REGENERATED, f"unexpected v3 drift: {changed ^ _D2_V3_REGENERATED}"


def test_b1_no_v3_story_model_or_example_under_v1_or_v2() -> None:
    """B-T2 (B1-2): the v1/v2 schema sets, example trees and manifests are
    disjoint from `v3_story`'s — no B1 model or example appears under V1/V2."""
    v3_story_models = set(V3_STORY_VALID_BUILDERS)
    for version_dir in ("v1", "v2"):
        schemas = {
            path.name.removesuffix(".schema.json")
            for path in (MODULE_ROOT / "contracts" / "schemas" / version_dir).glob("*.schema.json")
        }
        assert schemas.isdisjoint(v3_story_models)
        examples = {
            path.name.removesuffix(".json")
            for path in (MODULE_ROOT / "contracts" / "examples" / version_dir).rglob("*.json")
            if path.name != "manifest.json"
        }
        assert examples.isdisjoint(v3_story_models), version_dir
        manifest = json.loads(
            (MODULE_ROOT / "contracts" / "examples" / version_dir / "manifest.json").read_text()
        )
        assert all(entry["model"] not in v3_story_models for entry in manifest.values())
    # and the classification agrees: every v3_story model generates as v3_story
    for name in v3_story_models:
        assert build._schema_generation(ALL_MODELS[name])[0] == "v3_story", name


def test_b1_v3_story_examples_validate_under_their_own_manifest() -> None:
    """B-T2 (B1-2): validation manifest discovery learned the v3_story family —
    every valid example parses, hash-verifies, satisfies its generated schema
    and reproduces its canonical hash (build.validate covers the merge)."""
    files = build.render()
    problems = build.validate(files)
    assert problems == []
    manifest = json.loads(files["examples/v3_story/manifest.json"])
    assert sum(1 for entry in manifest.values() if entry["expect"] == "valid") == len(
        V3_STORY_VALID_BUILDERS
    )
    invalid_models = {
        case[0] for case in invalid_cases() if case[0] in set(V3_STORY_VALID_BUILDERS)
    }
    assert invalid_models == set(V3_STORY_VALID_BUILDERS), (
        "every v3_story record needs at least one invalid example"
    )

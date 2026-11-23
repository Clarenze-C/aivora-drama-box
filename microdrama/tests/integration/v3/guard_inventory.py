"""B1 §4 (B-T2, B1-3): the shared guard inventory — imported, never a re-edited copy.

Two enumerations live here:

``ENTRY_TABLE`` — every guarded entry point: A1's A-T5 rows (mirrored as data;
``tests/integration/v3/test_discriminator.py`` keeps testing its own rows its own
way and is NOT edited) plus the B1 module guards. Each row names the consumer
module, the exact callable, and the driver kind ``test_guard_sites.py`` uses to
invoke it directly on a V3 episode that has **no** V1/V2 documents — the refusal
must come from the guard, never from document absence (B1R2-1).

``BINDING_DISPATCH_MODULES`` — the binding/dispatch modules that carry no module
guard of their own: each is reachable only through a guarded entry, asserted by
the same test.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class GuardSite:
    module: str
    entry: str
    #: how test_guard_sites.py drives the direct call (see its _DRIVERS)
    driver: str
    origin: str  # "a1_row" (A-T5) or "b1_module" (B1 §4)
    note: str = ""


ENTRY_TABLE: tuple[GuardSite, ...] = (
    # --- A1's A-T5 rows (data mirror; the assertions live in test_discriminator.py) ---
    GuardSite(
        "story.service",
        "compile_season / _claim_episode / _persist_success",
        "a1_boundary",
        "a1_row",
        "the guarded story-service compile boundary; the pure directing compiler stays "
        "behind it (D's single-shot compiler entry takes its own guard in D's note)",
    ),
    GuardSite(
        "editing.service",
        "_claim / _persist / rebuild_caption_outputs",
        "a1_boundary",
        "a1_row",
        "A1 §7 refusal guards — B1 adds nothing",
    ),
    GuardSite(
        "review.packages", "store_release_package", "a1_boundary", "a1_row", "A1 §7 boundary table"
    ),
    GuardSite(
        "review.intake",
        "_status / _phase / _workbench",
        "a1_boundary",
        "a1_row",
        "the progress views' A1 refusal guards",
    ),
    # --- B1 module guards (this build) ---
    GuardSite(
        "references.v2_planning",
        "V2ReferenceRepository.prepare_demands",
        "planning_entry",
        "b1_module",
        "transaction-bearing planning entry; explicit workflow-check transaction at entry",
    ),
    GuardSite(
        "references.v2_planning",
        "V2ReferenceRepository.persist_generated",
        "planning_entry",
        "b1_module",
        "guard before any interpretation or effect",
    ),
    GuardSite(
        "references.v2_planning",
        "V2ReferenceRepository.persist_document",
        "persist_document",
        "b1_module",
        "generic persistence entry: the caller names the scope; the guard validates the "
        "workflow and the record's season ancestry against it (B1R2-1)",
    ),
    GuardSite(
        "references.v2_dispatch_context",
        "load_reference_context",
        "dispatch_context",
        "b1_module",
        "owns a transaction and directly interprets episode records — the guard runs "
        "inside that entry transaction, before any legacy-document read",
    ),
    GuardSite(
        "rendering.routing",
        "ShotRouter.route_shot",
        "route_shot",
        "b1_module",
        "no caller transaction — an explicit workflow-check transaction opens before "
        "interpretation/effects (B1R2-1); RoutingPolicy is configuration, not an entry",
    ),
    GuardSite(
        "qa.continuity_sources",
        "V2RecordContinuityExpectations.continuity_expectations",
        "continuity",
        "b1_module",
        "the guard runs inside the entry transaction before the manifest-state early "
        "return and either helper read (B1R2-1)",
    ),
    GuardSite(
        "editing.service",
        "EditingService.assemble_episode",
        "editing_assemble",
        "b1_module",
        "the pure build_edl's transaction-bearing caller — module guard at the service "
        "entry, before the script/manifest reads",
    ),
    GuardSite(
        "editing.service",
        "EditingService._execute",
        "editing_execute",
        "b1_module",
        "the pure spot_caption_track's caller entry (the variants path is enumerated "
        "below in the dispatch list)",
    ),
    GuardSite(
        "editing.variants_service",
        "VariantsService.generate_hook_candidates",
        "hooks_entry",
        "b1_module",
        "the public hook-candidate entry — a tx-less service method that reads legacy "
        "documents (_require_main_edl first); the explicit workflow-check transaction "
        "opens before any of those reads (B1R2-1)",
    ),
    GuardSite(
        "community.grounding",
        "load_facts",
        "grounding",
        "b1_module",
        "takes tx — the transaction entry; validate_claims is pure and stays behind",
    ),
    GuardSite(
        "qa.observation",
        "ObservationService.observe_media",
        "observation",
        "b1_module",
        "a direct database-reading, reserving service entry — covered as well as "
        "worker dispatch, not only behind it",
    ),
    GuardSite(
        "qa.comparison",
        "ComparisonService.compare",
        "comparison",
        "b1_module",
        "likewise a direct database-reading, reserving service entry",
    ),
)


@dataclass(frozen=True)
class GuardedOnlyModule:
    module: str
    reached_through: str


#: No module guard of their own (B1-3's second enumeration): each is reachable
#: only through a guarded entry — asserted by test_guard_sites.py's import graph.
BINDING_DISPATCH_MODULES: tuple[GuardedOnlyModule, ...] = (
    GuardedOnlyModule("references.v2_binding", "the guarded planning entries and dispatch context"),
    GuardedOnlyModule(
        "editing.variants_service._export_hooks",
        "VariantsService.generate_hook_candidates (guarded) — the hooks entry",
    ),
    GuardedOnlyModule("workers.runtime dispatch", "the A1 replay guard (workers dispatch)"),
)

#: qa.coverage qualifies for the pure-helper treatment (B1-3): pure functions
#: over records already loaded behind A1's replay guard — no module guard.
PURE_HELPER_MODULES: tuple[str, ...] = ("qa.coverage",)

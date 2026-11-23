# B1 build report — V3 story records, stores, prompt registry, B contract base

B1: ALL PACKAGES DONE

Builder: GLM (this file is the resume point; update before every commit).

**Base SHA (Step 0, `git rev-parse HEAD` at start): `c52c9e9d9bb6faac31c73aab7430fe5367900da3`**
(launcher head; one commit past the `48b825e` merge named in the brief — the launcher's head wins.)
Worktree `/root/AIVORA/drama-box/.scratch/b1-records`, branch `feat/b1-records`. Never rebased/merged.

## Status

| Package | What | Commit | State |
|---------|------|--------|-------|
| P1 | migrations B-1..B-4 + catalog + tracer rows + populated upgrade | red `eaedfc5` → green `099d761` | green |
| P2 | `S/contracts/v3_story.py` + `V3ProductionLimits` + contract bump | red `e01be75` → green `f500003` | green |
| P3 | `StoryV3Store` + generation-round store | red `332b039` (P3/P4) → green `a3165bc` | green |
| P4 | prompt registry mechanics | red `332b039` (P3/P4) → green `2f0a722` | green |
| P5 | `read_episode_story` | red `7b813ce` → green `e425dd8` | green |
| P6 | module guards + `guard_inventory.py` | red `7981ec6` → green `af00702` | green |
| P7 | D2 contract delta | red (`wip/b1-p7-red`) → green `4ccfc28` | green |
| P8 | job registrations + claim-boundary skip | red `68c7eb6` → green `9cc9a8e` + style `ed00f99` | green |
| P9 | B-T1/B-T2 end-to-end + V1-unchanged sweep | `098fcb3` (the invariant adaptation) | green |

## Resume here

**B1: ALL PACKAGES DONE.** All nine packages are committed on `feat/b1-records`
(HEAD after the P9 commit); the full sweep is green; the report is complete.
Nothing pending. If a chain verify re-runs anything, the invocation line is in
"Test invocation" below.

**P9** — no code beyond the invariant adaptation below. The no-drift oracle re-run
on the final tree: `git diff --exit-code 9757d42 -- <season.py v2.py primitives.py>`
**empty**; the artifact diff vs base `c52c9e9`: v1/v2/VERSION/COMPATIBILITY **empty**,
v3 = exactly the 10-file D2 allowlist, v3_story = the new trees.
`make lint` exit 0; `make contracts-check` OK (146 schemas, 118 valid, 190 invalid).
The full suites ONCE (each command under 10 minutes except the named slow
directories, run under the 45% CPU quota with longer budgets):

- `tests/unit` (9 batches): analytics+api+budget+community **405**, contracts+core
  **502**, editing **106** (16:08), llm+memberships **192**, qa **186**,
  pipeline+publishing **406** (1 failure → the invariant adaptation, re-green
  `test_pipeline_world.py` **5**), references+registry+research+scaffold+story
  **510**, rendering **562** (17:55), review+testing_harness+workers+lock_tracer
  **585** — **3,454 passed**
- `tests/integration/pipeline` **53 passed** (14:11)
- `tests/integration/v3` (2 halves) **354 + 274 = 628 passed**
- `tests/contract` **505 passed**

**Total: 4,640 tests green, 0 failures.**

## Migration tail re-audit (Step 0)

`git ls-files microdrama | grep -E 'migrations/[0-9]' | sort | tail -3` at `c52c9e9`:
`0050_v3_scheduler_periods.sql`, `0060_v3_provider_qualifications.sql`,
`0070_v3_cards_duplicate_flag.sql`. **0080 is free** — B-1..B-4 take 0080–0083 as
expected. D2 needs no SQL file (OQ-1 ruling). No NEEDS-RULING condition met.

## Anchor drift (Step 0 sweep at `c52c9e9`; note verified at `a34a9ff`/`9757d42`)

All symbols present; line drift only (the m0-m4 merge moved several). Format: brief/note
line → actual line.

- `S/contracts/v2.py`: `:773` PromptManifest → **`:774`**; `:1041` read_v1_manifest →
  **`:1044`**. `:45-85/:87/:206/:213/:276/:284/:353/:361` all exact.
- `S/contracts/season.py`: `EpisodePlan :313` → **`:317`**; validator `:333` → **`:335`**;
  CriticalTerm `:339` → **`:344`**; DialogueLine `:346` → **`:350`**; Scene `:358` →
  **`:363`**; Script `:366` → **`:370`**; `:213` exact.
- `S/contracts/build.py`: `_schema_generation :41-44` → **`:64-69`** (and it already
  classifies `contracts.v3`; `contracts.v3_story` falls to v1 — B1-2 confirmed live);
  manifest loop `:139` → **`:140-160`** (already merges `V3_VALID_BUILDERS`).
- `S/contracts/examples.py`: `V2_VALID_BUILDERS :694` → **`:893`**.
- `S/contracts/enums.py`: `QueueName.PRODUCTION :242` → **`:276`** (value `production`).
- `S/workers/runtime.py`: NO_HANDLER `:237-241` → **`:335-339`** (with A3's
  `v3_job_types` WORKFLOW_MISMATCH branch above it at `:325-333`); handler call +
  `_finish` `:412` exact. `claim` call site `:245` exact.
- `S/core/jobs.py`: `claim :478` → **`:834`**; enqueue semantic-key/`IdempotencyConflict`
  `:429-438` → **`:482-534`** (raise at `:528-534`); `finish :1066` exact (`_lock :409`,
  `_holds_lease :1022`, `_apply_finish :1100`, `finish_with_operation :1133` — D5's
  anchors all exact).
- `M/0001…sql` = `0001_foundation.sql`; `:78` `semantic_key UNIQUE` exact.
- `S/core/v3_tracks.py`: `AVAILABLE_PLANNING_EDGES :84` exact (currently `{}`);
  `advance_planning_for_decision :852` exact; `create_v3_season` inner action
  `:1046-1084` exact (`def create_v3_season :1024`).
- `S/scheduling/service.py`: `_w03_episode_cadence :199` → **`:669`** (spec §5.4's
  `:199` is stale the same way; the A1 guards on it are what matter — untouched by B1).
- `S/references/v2_dispatch_context.py`: `load_reference_context :186` → **`:187`**;
  episode read `:204` → **`:205`**.
- `S/rendering/routing.py`: `ShotRouter :262` → **`:258`**; `route_shot :279`, RoutingPolicy
  `:146` exact.
- `S/qa/continuity_sources.py`: `continuity_expectations :112` → **`:113`**; the
  manifest-state early return `:127` — verified inside `:113-127` region; `_verified_doc
  :38`, `_current_script :76` exact.
- `S/story/service.py`: `compile_season :473` → **`:474`**; `_claim_episode :733` →
  **`:735`**; `_persist_success :1321` → **`:1332`**.
- `S/editing/service.py`: `_claim :638` → **`:640`**; `_persist :994` → **`:997`**;
  `rebuild_caption_outputs :226` → **`:227`**; `assemble_episode :605` → **`:585`**;
  `_execute :791` → **`:771`**.
- `S/editing/variants_service.py`: `_export_hooks` call site `:1845` → **`:1684`**
  (def `:1809`).
- `S/review/packages.py`: `store_release_package :216` → **`:220`**.
- `S/qa/comparison.py`: `ComparisonService.compare :642` → the service class is at
  **`:527`** (its `compare` method inside; the `:206`/`:231` defs are the comparator
  protocol/offline impl).
- Exact (no drift): `S/story/v2_store.py:17/:50-56(read :34)/:65/:70`,
  `S/contracts/primitives.py:54`, `S/contracts/jobs.py:69`, `S/story/directing.py:101/:418`,
  `S/references/v2_planning.py:174/:239/:295/:366/:550`, `S/editing/edl.py:102`,
  `S/editing/captions.py:49`, `S/community/grounding.py:179`, `S/qa/observation.py:366`,
  `S/testing/seed.py`, `S/persistence/migrate.py` (checksum discipline at `:51/:95`).
- Tests: `EXPECTED_TABLES :32` → **`:35`** (set literal starts `:35`). A1's frozen-baseline
  does not exist as a test today — B1 creates it (see Design-note edits).
- **V1/V2 artifact state**: `git diff 9757d42 -- season.py v2.py primitives.py` is EMPTY
  (oracle satisfiable), but `contracts/schemas/v1` + `examples/v1` already differ from
  `9757d42` (T031 R5's `PodCreateRequest.provision_models`,
  `ProviderOperationResult.sampler_ms`, at `2e42540`/`c02e918` — operator-approved,
  pre-B1). So "regenerated V1/V2 artifacts byte-identical" is pinned as **byte-identical
  across the B1 diff** (vs base `c52c9e9`), not vs `9757d42`. Recorded as a Design-note
  edit.

## Design-note edits

(each edit also applied to `B1-design-note.md` itself before the commit that realizes it)

1. (applied) P1 §1/§2: B-1's DDL pins `md_forbid_non_integer_numbers` trigger name
   `v3_story_documents_integer_numbers` etc. via the 0031-style DO loop; the DO loop also
   carries the no-TRUNCATE triggers for all four tables.
2. (applied) P2 §2.3 contract bump: "under `schemas/v3` + `examples/v3` with their own
   manifest" is implemented as a distinct generation dir `v3_story`
   (`schemas/v3_story/`, `examples/v3_story/`, its own `manifest.json`) — the render loop
   writes one manifest per directory, so "its own manifest" requires its own directory;
   disjointness (nothing under v1/v2) unaffected.
3. (applied) B-T1/B-T2 no-drift oracle: the regenerated-artifact half compares the B1
   diff against base `c52c9e9` (V1 artifacts already drifted from `9757d42` by T031 R5
   before B1); the `git diff --exit-code 9757d42` command covers exactly the three
   contract modules, as OB-10/B-T1 word it.
4. (applied) §2.2 store: duplicate `(type, id, version)` is refused with `Conflict`
   unconditionally (no V2-style identical-replay tolerance — idempotent replays never
   reach the store; they return the stored command/job response earlier).
5. (applied, P6) §4: the tx-less entries share one helper
   `require_episode_workflow(db, episode_id, expected="v1")` added to A1's
   `S/core/workflow.py` (readonly transaction = §8's read row); the named scope is a
   **keyword-only** `season_id` on `persist_document`/`persist_companion_records`, and
   the ancestry check applies to the record's own `season_id` field when the model
   carries one (`ShotReferenceBinding`/`PropSheet`/`LocationLayout` carry none).
6. (applied, P6) §4 legacy callers: the two in-`src/` callers of
   `persist_companion_records` (`RouterShotDispatch`, `MockPipelineRunner`) name the
   scope through the episode's own season row read in a short readonly transaction
   (a scope never guessed or hard-coded).
7. (applied, P7) §5 D2: the requirement sits on the command model (validator
   branches in `_decision_rules`); the `V3DecisionCommand__approve` example + the
   offline pilot's Approve carry a stable synthetic proposal target; the HTML
   decision form gains `target_kind`/`target_id` fields (A1V-6 both-surfaces rule);
   A1 test helpers use a **stable** target id (same-key replay = byte-identical
   content); the regenerated v3 surface is the 10-file allowlist the
   generated-contracts test asserts (v1/v2 stay frozen across the B1 diff).
8. (applied, P8) §6: the five step inputs live in `S/contracts/v3_story.py`
   (shared `_StoryV3StepFields` base; not generated-contract schemas, like A1/A3's
   job inputs); `SeasonCriticStepInput.repair_origin` is
   `Literal["automatic","human-revise"] | None` (None = the initial pass, PB-4) +
   `authorized_episode_numbers` distinct, each 1–8999; the semantic-key string
   format pinned by the tests; `claim`'s parameter `handler_job_types:
   frozenset[str] | None = None` (None = nothing filtered — the legacy path
   byte-identical), the exclusion in the candidate WHERE before the row lock;
   `WorkerRuntime.__init__` freezes `frozenset(deployment.handlers)` and passes it
   on every `run_cycle` claim.

## LOCK-ORDER proposals

None expected. (If a B1 transaction cannot be expressed in v1.4.1's ranks/guards: red
test + finding here.)

## Shared-registry edits

(planned; each lands with its package)

- `X/integration/persistence/test_migrations.py`: `EXPECTED_TABLES` + the to-head
  `"0070"` assertion lists (13 sites in this file) + `tests/integration/persistence/
  test_season_owner_migration.py` (1 site) + `test_t045_finality_migration.py` (2 sites)
  must gain `"0080".."0083"` — the T045 lesson (commit `c52c9e9`) applied forward.
- `tests/lock_tracer.py`: the L27-guard family gains the three B1 tables.
- `X/contract/contracts/test_generated_contracts.py`: the ratchet count and the
  valid/invalid equation gain the v3_story builders; + the new frozen-baseline cases.
- `S/contracts/v3.py`: D2 (five `RevisionTargetKind` values + `V3DecisionCommand.target`).
- `S/contracts/build.py` + `examples.py` + `registry.py`: the v3_story classification,
  builders and payload registry.
- `S/review/v3_api.py` (P7, D2 consequence): `decide_form` gains `target_kind`/`target_id`
  form fields — the HTML surface must still build every gate×action (A1V-6).
- A1 test helpers that build STORY LOCK Approves gained a stable synthetic proposal
  target (P7): `test_decision.py`, `test_commands.py` (3 sites), `test_story_lock_attach.py`,
  `test_lock_order.py` (stable module constant), `test_amendments_at12b.py` (1 literal),
  `test_handler_availability.py` (`_payload` + 2 form posts). No assertion weakened; the
  added field is required by the D2 validator.
- `S/pipeline/v3_pilot.py` (P7): the pilot's STORY LOCK Approve names a synthetic proposal
  target (uuid5 over the season id).
- `tests/unit/pipeline/test_pipeline_world.py` (P9 sweep): the T029 invariant
  "every frozen job type has exactly one handler" now subtracts exactly
  `STORY_V3_JOB_TYPES` — B1's five are registered enqueue-allowed with handlers landing
  per package (B2–B5), kept unclaimable by the B1-11 availability set. A named-set
  exclusion, not a blanket ignore; every other type must still have its handler.
- `X/integration/v3/test_discriminator.py`: **stays unedited** (the brief's shared-registry
  section is decisive). The note's "both import it" is satisfied on B1's side:
  `guard_inventory.py` mirrors A1's A-T5 rows as data and `test_guard_sites.py` imports
  it; A1's own file keeps testing its rows its own way. Listed as a finding for the
  orchestrator.

## Red/green lines

**P1** — red at `wip/b1-p1-red` (`04d8bc8`, cherry-picked as `eaedfc5`), migrations moved
aside for the red run:

- `tests/integration/persistence/test_migrations.py::test_b1_populated_v1_v2_upgrade_through_b1` — FAILED (migrate list)
- `…::test_b1_v3_story_documents_ddl_guards` — FAILED (relation absent)
- `…::test_b1_counter_registry_and_bindings_ddl` — FAILED (relation absent)
- `tests/integration/v3/test_lock_order.py::test_b1_generation_round_row_requires_the_scope_track_lock` — FAILED (relation absent)
- `…::test_b1_tables_are_l27_guarded_not_leaf` — PASSED at red by design (the tracer
  module is itself the test-side registration; the functional probe is the red/green pair)

Green (migrations restored): all 5 above; suites:
`test_migrations.py` **22 passed**, `test_lock_order.py` **32 passed**,
`test_schema_catalog.py` + `test_season_owner_migration.py` +
`test_t045_finality_migration.py` **16 passed**; `make lint` exit 0.

**P2** — red at `wip/b1-p2-red` (`0dbb269`-lineage; cherry-picked as `e01be75`), proven in a
throwaway worktree at the P1 head with the test file staged in (collection error:
`microdrama.contracts.v3_story` absent — the whole file is the red line):

- `tests/contract/contracts/test_v3_story_contracts.py` — 18 tests, ERROR at red
- `tests/contract/contracts/test_generated_contracts.py` (B1 cases) — covered by the same
  module absence

Green: `test_v3_story_contracts.py` + `test_generated_contracts.py` **28 passed**
(+ `test_conventions.py` in an earlier run, 48 passed total);
`make contracts-check` OK (146 schemas, 118 valid, 190 invalid examples); `make lint` exit 0;
the B1 diff over `contracts/schemas/{v1,v2,v3}` + `contracts/examples/{v1,v2,v3}` + VERSION +
COMPATIBILITY is empty (only the new `v3_story` trees appear); the three contract modules are
byte-identical to `9757d42`.

**P6** — red at `wip/b1-p6-red` (`7981ec6`), proven in the throwaway worktree
`/tmp/b1-p6-red-proof` at that commit:

- `tests/integration/v3/test_guard_sites.py::test_every_b1_guard_site_refuses_a_v3_episode_directly[...]`
  — **all 11 parametrized cases FAILED** (guards absent: downstream NotFound/AttributeError
  instead of `WorkflowMismatch`; the 13 v1-twin/enumeration cases pass at red by design)
- `tests/unit/rendering/test_v2_keyframe_preflight.py` — 10 FAILED (seed_world TypeError on
  the new keyword-only scope)
- `tests/unit/references/test_v2_planning.py::test_asset_sheet_and_bytes_survive_repository_restart`
  + `tests/integration/pipeline/test_repair_media_chain.py::test_w05_and_repair_dispatch_use_current_typed_prop_packet`
  — FAILED (same TypeError)

Green: `test_guard_sites.py` **24 passed**; `test_discriminator.py` + `test_lock_order.py` +
`test_repair_media_chain.py` **77 passed**; `test_repair_media_chain.py` +
`tests/unit/references/test_v2_planning.py` **16 passed**;
`test_v2_keyframe_preflight.py` **23 passed**; routing unit **40 passed** +
`tests/contract/rendering/test_routing_contract.py` **4 passed**; `make lint` exit 0.
Commits: red `7981ec6`, green `af00702`. `test_discriminator.py` byte-identical to A1's.
Two legacy tests now build honest records (repair chain wardrobe re-sealed to the real
season; keyframe-preflight seeds the example pack's season as a real v1 row) — required by
the ancestry validation, recorded as design-note edit #6.

**P7** — red: `tests/unit/contracts/test_v3_decision_targets.py` ERROR at collection at the
P6 head (`RevisionTargetKind has no attribute 'PROPOSAL'` — the whole file is the red line);
committed red-first, branch `wip/b1-p7-red`. Green: **17 passed**;
`test_generated_contracts.py` **13 passed** (frozen v1/v2 + the new 10-file D2 allowlist);
`make contracts` + `make contracts-check` OK (146 schemas, 118 valid, 190 invalid);
A1 decision surface re-green after mechanical target additions: `test_decision.py` +
`test_story_lock_attach.py` + `test_handler_availability.py` **33 passed**,
`test_lock_order.py` **32**, `test_amendments_at12b` + `test_cost_ledger` +
`test_budget_hierarchy` **46**, `test_commands.py` + `test_amendments_coordinator` +
`test_amendments_apply` **74**, `test_v3_pilot.py` **2**, `test_v3_gate_actions.py` green.
Commits: red `b1-p7-red` (test file), green `4ccfc28`.

**P8** — red: `tests/integration/v3/test_story_v3_claim_availability.py` ERROR at collection
(`ImportError: cannot import name 'BibleStepInput'`), branch `wip/b1-p8-red`. Green:
**12 passed** (the five registrations' shape, the field/bounds/vocabulary cases, the
work-identity formulas, B1-11's (a) skip-to-runnable, (b) untouched attempts/events/
run_after, (c) claims-after-install, and the unfiltered legacy path);
`tests/contract/contracts/test_states_routes_jobs.py` **13 passed** (the JOB_SPECS
count/queue assertions hold without a bump — `len(JOB_SPECS_BY_TYPE) == len(JOB_SPECS)`);
`test_runtime_lanes.py` + `test_handler_availability.py` **21 passed**;
`tests/unit/workers/` **46 passed** (the runtime wiring); `make contracts` no drift
(the step inputs are job-input shapes, not generated schemas).

**P3/P4** — red at `wip/b1-p34-red` (cherry-picked as `332b039`), proven with
`src/microdrama/story_v3/` moved aside (both test files ERROR at collection — module
absent). Green: `test_story_v3_store.py` + `test_v3_llm_prompts.py` **9 passed**;
`make lint` exit 0. Design-note edit #4 applied (strict duplicate refusal).

## B-T1/B-T2 clause → test mapping

**B-T1 (V3-AT-19) — migration upgrade on a populated V1+V2 database:**

| Clause | Test (file :: case) |
|--------|---------------------|
| populated V1+V2 upgrade through B-1..B-4; every V1/V2 record still validates under its own schema (C-N15 fixtures: V1 seasons/episodes/approvals, V2 packs incl. historical `duration_target_ms = 240_000`, a V1 season with `expected_episode_count = 6`) | `tests/integration/persistence/test_migrations.py::test_b1_populated_v1_v2_upgrade_through_b1` |
| recomputed hashes byte-identical; no row deleted or rewritten; applied-migration checksums unchanged | same case (asserts inside) |
| the V1/V2 contract modules byte-identical to `9757d42` | `tests/contract/contracts/test_generated_contracts.py::test_b1_v1_v2_contract_modules_are_byte_identical_to_the_phase_a_baseline` (+ the P9 oracle re-run below) |
| the regenerated V1/V2 schema artifacts byte-identical (across the B1 diff, vs base `c52c9e9`) | `…::test_b1_regenerated_v1_v2_artifacts_are_byte_identical_across_the_b1_diff` |
| B-1 DDL: `v3_story_documents` immutability (frozen-column UPDATE refuses, the `current` flip succeeds, `schema_version` missing/null/non-string INSERTs refuse — B1-1) | `test_migrations.py::test_b1_v3_story_documents_ddl_guards` |
| B-2/B-3/B-4 DDL: the counter registry + prompt registry + bindings (both fence columns, PB-10) | `test_migrations.py::test_b1_counter_registry_and_bindings_ddl` |
| the L27 tracer classifications (guard rows, not LEAF, not unregistered) | `tests/integration/v3/test_lock_order.py::test_b1_tables_are_l27_guarded_not_leaf` + `…::test_b1_generation_round_row_requires_the_scope_track_lock` |

**B-T2 — version selection + the guard enumeration:**

| Clause | Test (file :: case) |
|--------|---------------------|
| V3 validators reject the 180 s / 300 s V2 duration generation | `tests/contract/contracts/test_v3_story_contracts.py::test_v3_pack_refuses_the_v2_duration_generation` |
| V3 validators reject 10-episode records (the 20–30 band) | `…::test_v3_intake_refuses_counts_outside_the_20_30_band` |
| episode numbers 1–8999, ≥ 9000 refused (OF-3) | `…::test_v3_pack_refuses_episode_numbers_in_the_extension_range` |
| the closed emotion enum; speaker/location/brief limits | `…::test_v3_pack_refuses_out_of_enum_emotion`, `…::test_v3_pack_speaker_limits`, `…::test_v3_pack_location_limit_counts_distinct_location_demands`, `…::test_v3_proposal_brief_limits` |
| V1/V2 validators unchanged (as B-T1) | the two frozen-baseline cases above |
| `contracts.v3_story` classification + builders + disjointness | `test_generated_contracts.py::test_b1_no_v3_story_model_or_example_under_v1_or_v2` + the ratchet/equation cases in the same file |
| every §2.3 guarded entry point, enumerated through the shared fixture, refuses a V3 episode `WORKFLOW_MISMATCH` (C-M10, direct calls, no legacy documents — B1R2-1) | `tests/integration/v3/guard_inventory.py` (the two enumerations) + `tests/integration/v3/test_guard_sites.py::test_every_b1_guard_site_refuses_a_v3_episode_directly` (11 parametrized sites) + `…::test_the_inventory_covers_the_b1_module_guards` |
| V1 rows pass unchanged | `…::test_every_b1_guard_lets_v1_rows_pass` (11 sites) |
| the binding/dispatch modules reachable only through guarded entries | `…::test_binding_and_dispatch_modules_are_reachable_only_through_guarded_entries` |
| reader version selection: `v3` through the current-`content_revision` binding, season + extension (B1R2-2), exact pack ID/version/seal, scope derived through the STORY LOCK approval | `tests/integration/v3/test_episode_story_reader.py::test_v3_resolves_through_the_current_revision_binding`, `…::test_v3_extension_binding_resolves_the_scope_through_the_approval`, `…::test_v3_extension_range_mismatch_refuses` |
| no fallback on a corrupt selected record (Conflict) | `…::test_v3_scope_mismatch_and_hash_mismatch_refuse_without_fallback` |
| `v1` prefers a qualifying V2 pack; corrupt → Conflict, never fallback; the V1 pair otherwise | `…::test_v1_prefers_a_qualifying_v2_pack`, `…::test_v1_corrupt_selected_v2_pack_refuses_never_falls_back`, `…::test_v1_returns_the_plan_and_current_script_pair`, `…::test_v1_with_no_story_at_all_is_not_found` |
| D2: the LOCK Approve target + the refusal on combinations that define none (A1 unchanged) | `tests/unit/contracts/test_v3_decision_targets.py` (all 8 cases) + the regenerated-schemas green (`make contracts-check`) and `test_generated_contracts.py::test_b1_d2_changes_exactly_the_d2_v3_regeneration_surface` |
| claim availability (B1-11): (a) skip-to-runnable, (b) untouched attempts/events, (c) claims after install; V1 `NO_HANDLER` byte-identical | `tests/integration/v3/test_story_v3_claim_availability.py::test_an_unavailable_head_candidate_is_skipped_to_runnable_work`, `…::test_the_skipped_job_stays_queued_untouched`, `…::test_after_the_handler_is_installed_the_job_claims`, `…::test_without_the_availability_set_nothing_is_filtered` |

**The P9 no-drift oracle re-run (final tree):**
`git diff --exit-code 9757d42 -- <season.py v2.py primitives.py>` → **empty**; the artifact diff vs base
`c52c9e9` → v1/v2/VERSION/COMPATIBILITY **empty**, `v3` = exactly the 10-file D2 allowlist,
`v3_story` = the new trees. `make contracts-check` OK (146 schemas, 118 valid, 190 invalid).

## Deviations

None in the brief's own terms — no package split or renamed test file, no migration renumbering
(0080–0083 as allocated), no weakened acceptance test, no `LOCK-ORDER.md` edit, no edit to any
applied migration byte or to `v2_contract_documents`, and `test_discriminator.py` stayed
byte-identical. The consequences B1's rules forced on neighbouring files (the D2 validator's
requirement reaching A1's command-building test helpers, the HTML form surface, the T029 handler
invariant, and the P6 scope-kwarg reaching three legacy test callers) are each recorded under
"Shared-registry edits" and pinned in the note, not silently absorbed.

## Findings

1. (resolved at P8) `contract::test_job_specs` asserts `len(JOB_SPECS_BY_TYPE) == len(JOB_SPECS)`
   and `{s.queue for s in JOB_SPECS} == set(QueueName)` — both hold with the five registrations
   (JOB_SPECS_BY_TYPE derives from JOB_SPECS; PRODUCTION was already represented). The
   conftest's "len == 30 vs 23" comment describes a historical leak, not a live count. No
   bump needed.
2. (info, P7) A1's test helpers that build STORY LOCK Approves needed a **stable** synthetic
   proposal target — a fresh uuid per build broke `test_lock_order`'s same-key concurrent
   replay (`IdempotencyConflict: reused with different request content`). Same-key replay
   identity now pinned in the note (byte-identical command content).
3. (info, P6) Two legacy tests built records whose `season_id` fields pointed at example
   seasons that do not exist in `seasons` — honest-data fixes (re-seal to the real season;
   seed the example pack's season as a real v1 row), not guard weakening: the deeper
   behaviour of both tests is unchanged.

## Pending-ruling items

None yet.

## Test invocation

```
cd /root/AIVORA/drama-box/.scratch/b1-records/microdrama
env MICRODRAMA_EXECUTION_MODE=OFFLINE_MOCK MICRODRAMA_PAID_REQUESTS_ENABLED=false \
    MICRODRAMA_CLOUD_RESOURCES_ENABLED=false MICRODRAMA_PUBLIC_ACTIONS_ENABLED=false \
    PATH="/usr/sbin:$PATH" \
    systemd-run --scope -p CPUQuota=45% --quiet \
    .venv/bin/python -m pytest tests/<target> -p no:cacheprovider \
    --basetemp=/tmp/claude-0/b1-basetemp/<run-name> -x -q
```

(The P9 full-sweep batches over 10 minutes ran under this line detached with longer
budgets — editing 16:08, rendering 17:55, pipeline 14:11 — piping through `tee` to a
log file so a failure's name survives; `-x` omitted for the sweep batches.)

## Fix round 1 (23 Nov, post-review) — the six BLOCKING findings

One round, per the round budget. Red commit `2893767` (tests only, all six failing at
`098fcb3`), green commit on top (src + the fallout test corrections the corrected D2
reading forces). Files: `S/contracts/v3.py`, `S/contracts/examples.py` (+ regenerated
`contracts/examples/v3/valid/V3DecisionCommand__approve.json`, `manifest.json`,
`contracts/schemas/v3_story/CriticReportV3.schema.json`), `S/pipeline/v3_pilot.py`,
`S/review/v3_api.py` (comment), `S/story_v3/reader.py`, `S/references/v2_planning.py`,
`S/contracts/v3_story.py`, `S/editing/variants_service.py`; tests:
`X/unit/contracts/test_v3_decision_targets.py`, `X/integration/v3/test_episode_story_reader.py`,
`X/integration/v3/test_guard_sites.py` + `guard_inventory.py`,
`X/contract/contracts/test_v3_story_contracts.py`, and the D2-gate fallout in
`test_decision.py` / `test_commands.py` / `test_handler_availability.py` /
`test_lock_order.py` / `test_story_lock_attach.py` / `test_amendments_at12b.py`.

1. **D2 gate (v3.py:94)** — the LOCK Approve is `SEASON_CONCEPT` (phase-B §3.3): the
   validator now requires the PROPOSAL target there and refuses a non-null target on
   every other combination (STORY_LOCK Approve carries none, §5.3). Example, pilot and
   helpers follow; design-note P7 pin corrected.
2. **Reader season (reader.py:52)** — `_read_v3` takes the episode's season and refuses
   a binding whose `season_id` differs (`Conflict`).
3. **Approval authority (reader.py:111)** — the approval event must be
   `gate_type='STORY_LOCK'` + `action='APPROVE'`; anything else is `Conflict`.
4. **Episode-bound ancestry (v2_planning.py:388)** — `persist_document` resolves an
   episode-bound record's ancestry through `episodes.season_id` and refuses a mismatch
   (records carrying neither field keep the scope-check-only behaviour).
5. **Clean critic reports (v3_story.py:732)** — `findings` defaults to an empty list;
   episode and season reports seal with zero findings.
6. **Hooks guard (variants_service.py:1658)** — `generate_hook_candidates` opens the
   workflow-check transaction before `_require_main_edl`; a V3 episode refuses
   `WORKFLOW_MISMATCH`, never `NotFound`. Guard inventory + drivers extended.

Red → green node ids: `test_a_lock_approve_requires_the_proposal_target`,
`test_a_non_null_target_is_refused_on_gates_that_define_none[STORY_LOCK]`,
`test_story_lock_actions_admit_only_a_null_target[APPROVE]`,
`test_a1_commands_without_a_target_stay_valid`,
`test_a_clean_critic_report_seals_with_zero_findings`,
`test_v3_binding_of_a_foreign_season_refuses`,
`test_v3_approval_must_be_a_story_lock_approve[SEASON_CONCEPT-APPROVE]`,
`test_v3_approval_must_be_a_story_lock_approve[STORY_LOCK-REJECT]`,
`test_persist_document_refuses_an_episode_bound_record_of_a_foreign_scope`,
`test_every_b1_guard_site_refuses_a_v3_episode_directly[VariantsService.generate_hook_candidates]`.

While fixing: the changed files' suites (decision, commands, handler availability, lock
order, attach, amendments, reader, guard sites, v3 pilot, v2 planning, variants/hooks
ffmpeg suites, generated contracts) — all green. Full suite once at the end (below).

Fix-round final sweep (once, at the end): every batch green, zero failures —
`tests/unit` by directory (incl. `test_lock_tracer.py`, rendering split in two) +
`tests/integration/pipeline` + `tests/integration/v3` + `tests/contract`:
**4651 passed, 0 failed, 0 errors**; `make lint` + `make contracts-check` green;
no-drift oracle (`git diff --exit-code 9757d42` over the three V1/V2 contract
modules) clean. Commits: red `2893767`, green `5efe389`.

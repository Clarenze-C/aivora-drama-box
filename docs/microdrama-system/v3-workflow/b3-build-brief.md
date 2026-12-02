# B3 build (GLM): the bible (`story_v3.bible`) + the bible critic, tiers + promotion, and `story_v3.promote_profile`

Orchestrator: Opus, 24 Nov 2026.
- **Base:** the **shipped `feat/b2-intake` head**, in a fresh worktree the launcher created for you. **HEAD is the
  head the launcher recorded; read it with `git rev-parse HEAD`** and put that SHA on the report's first content
  line. (At brief time that head was `c93e464` — B2's fix-round commit, still in its post-fix verify; if your
  `git rev-parse HEAD` differs, the launcher's head wins — record it, do not "fix" it.) The migration tail there
  ends at B1's `0083_v3_episode_story_bindings.sql` — **B3 owns no migration** (below).
- **The design note does not exist yet; P0 writes it.** §11 gives B3 its note **"with the diff"**: package P0 writes
  `/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/B3-design-note.md` (main checkout, absolute path —
  like the report; **not committed**) **before any code**. It pins, at minimum: the bible document shape (one call
  writes one `SeasonBibleV3` + one `ExtensionSeamV3`; what the handler stamps and never takes from the model) and the
  Joey section order; the three prompts, their renders, and where the Joey digest lives; the step-input prompt pins;
  the deterministic bible critic's rules and the LLM critic pass; the repair loop (C-N9: 1 initial + 2 repair rounds
  → `BLOCKED (failed)`); the tier promotion rules and the promotion plan's shape; how the bible completion plus its
  continuation run through the D5 seam; the `promote_profile` completion; the fault-injection mechanism for the
  commit-boundary crash case; every handler, composition and mock surface (B3 adds no route); every test home.
  **No separate critique step.** The note is the build's authority: keep it current as the build proceeds (update
  before every commit), and list **each such edit** in the report under "Design-note edits". If anything proves
  impossible against the code, stop at a red test and record a finding — never redesign phase B, never weaken an
  acceptance test, never reopen A1's, A2's, B1's or B2's notes or builds.
- **Risk:** B3 touches four surfaces that must not move for V1/A1/A2/B2: (a) the D5 seam — B3 only **calls**
  `JobService.finish_in` and returns `CompletedInTransaction`; `S/core/jobs.py` and `S/workers/runtime.py` are not
  edited; (b) B2's LOCK Approve (`S/story_v3/lock_gate.py::_approve`) — the bible job's input gains two prompt pins,
  additive, nothing else; (c) A1's `AVAILABLE_PLANNING_EDGES` — exactly one edge; (d) B1's record models — only
  optional step-input fields; no generated schema changes (`make contracts-check` stays 146 schemas / 118 valid /
  190 invalid).
- **Scope: B3 only.** B4 owns episode planning, B5 the season critic, finalization and STORY LOCK, B6 the tabs. See
  "Not in B3".

## Step 0 (before any code)

1. Read the requirement list below fully.
2. **Write the design note (P0)** — see above; no code before it exists.
3. **Re-verify the code anchors at YOUR base** (readiness (10), OB-9). The anchor table below was verified by
   reading the code at B2's head `c93e464` (brief-time facts — re-verify, don't trust): sweep each symbol (grep,
   then Read the lines — never bulk-read), and record every drift line in the report's "Anchor drift" section.
   Known drift against the B2 brief/note at `c93e464` (B2's own edits moved them): `runtime.py` handler call
   `:349` → **`:350`**, `self._finish(...)` `:418` → **`:426`** (the seam branch at `:407`); `jobs.py` —
   `_lock :409` → **`:456`**, `enqueue :463` → **`:510`**, `claim :834` → **`:881`**, `_holds_lease :1043` →
   **`:1090`**, `finish :1087` → **`:1134`**, `_apply_finish :1121` → **`:1210`**, `finish_with_operation :1154` →
   **`:1243`**, `context :1862` → **`:1963`**; `v3_tracks.py` — `AVAILABLE_PLANNING_EDGES :84` → **`:87`**
   (`{"IDEA": "PROPOSED"}`), gate map `:87` → **`:89`**, `open_gate :570` → **`:573`**, `advance_planning :754` →
   **`:757`** (plain-edge consult `:792`), `advance_planning_for_decision :852` → **`:855`**,
   `create_v3_season :1024` → **`:1027`** (`create_v3_season_in :1063`), `fence :288` → **`:291`**;
   `contracts/v3_story.py` — everything after B2's `PromptRef :997` moved: `STORY_V3_JOB_TYPES :1044` →
   **`:1060`**, `story_v3_logical_work_id :1053` → **`:1069`**, `story_v3_semantic_key :1081` → **`:1097`**;
   `api/compose.py` `build_services :73` → **`:80`**, `build_routers :182` → **`:225`**;
   `review/v3_api.py` `build_v3_router :72` → **`:97`**. B2's report "Anchor drift" has the fuller table — read it.
4. **Confirm the migration tail** (below, "Migrations"): `git ls-files microdrama | grep -E 'migrations/[0-9]' |
   sort | tail -3` must end `0081..0083` (B1's; 0080 precedes them). **B3 adds nothing there.**
5. Write `b3-build-REPORT.md` (see "Report") with a "Resume here" section before your first commit; update it
   before every commit.
6. **Read "Facts at the base that shape B3" below** — thirteen verified traps, each with its required handling.

## The requirement (read fully, in this order)

All in `/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/` unless named otherwise.
`S/` = `microdrama/src/microdrama/`, `M/` = `microdrama/migrations/`, `X/` = `microdrama/tests/`
(read code by range: grep the symbol, then Read the lines).

1. **`phase-B-spec.md` v0.7 (ACCEPTED)**: §11's **B3 row**; §2 (records — `SeasonBibleV3`, `CharacterProfile`,
   `ExtensionSeamV3`, `CriticReportV3`; identity); §2.1 (only the pack fields the promotion triggers read:
   `scenes[].visible_cast[]`, `lines[].speaker`, `lines[].off_screen`); §2.4 **D1–D5 as pinned** (D5's mechanism is
   B2's, shipped — B3 **uses** it; D6's enforced vocabularies a B3 identifier is checked against); §4.1 (the bible
   job); §4.2 (initial tiers; the promotion triggers; `promote_profile` C-M12 — the `TIER`-targeted Revise is
   B5's); §4.3 only the two "promotion merges demands" sentences (C-M7 — B5 builds them); §5.2 step 4 (who calls
   promotion and runs finalization — B5); §6 (the preamble and §6.1 bible rules); §7.1 (the continuation idiom —
   the shipping schedule pins **B3: bible completion plus continuation**); §7.2 (the job table's
   `story_v3.bible` and `story_v3.promote_profile` rows); §7.3 (**three prompts are B3's**; the registry acceptance
   OB-3); §7.4 (calls, fence, waits, offline); §9 (**no B3 command row** — `edit_tier` is cut); §12 **B-T4** (B3's
   only gate); §13 O-B4/O-B5 (the bible critic pass is unconditional — the switch is the episode critic's); §15
   row 1 (bible truncation — "the B3 note considers section-splitting"); §16 (one call writes the bible — the
   decomposed alternative is rejected); §20 (finding map + "Deferred after the pilot").
2. **`B1-design-note.md` v0.4** — what B3 builds on: §2.1 (identity — `bible:<scope>`, `seam:<scope>`,
   `character:<scope>:<key>`; `v3_demand_id`), §2.3 (the record models' build pins — `BIBLE_SECTION_PATHS`,
   `BIBLE_FREE_TEXT_SECTIONS`, `CharacterProfileFields`, the voice-when-speaking rule), §2.4 (the generation-round
   identity: **advanced on a terminal-failure retry, never on a Revise, a repair round or transport recovery**),
   §2.5 (the prompt registry B3 registers into — `owner_package='B3'`), §5 (the D5 register row; D6), §6 (the two
   step inputs' fields, work ids, semantic keys, **round allocation**), §8 (the store's L27 guard row; the D5 row),
   §9 (the B-T4 preparation row).
3. **`B2-design-note.md` v0.2** — what B3 builds on: §0 (anchors), §2 (the seam **as B2 built it**:
   `CompletedInTransaction`, `finish_in`, the completing transaction's chain, the fault-injection mechanism), §5
   (the prompt pin: `prompt_ref` on the step input, optional field, the handler refuses a missing pin and resolves
   the **pinned** version), §6 (the handler's flow — attempts, a fresh `logical_call_id` per attempt, the
   `LlmCallFailed` ladder; the replacement retry and `bind_proposal_replacement`), §8 (the LOCK Approve's bible
   enqueue — **B3's input**), §10 (composition wiring and its three build pins), §13 (the twelve fix-round pins —
   B3 mirrors each on its own surfaces).
4. **`b2-build-REPORT.md`** — what actually shipped: the package table, "Anchor drift", "Design-note edits"
   (B3 respects each as pinned), "Shared-registry edits", findings (especially #1: the crash probe's honest shape;
   #5: a runtime declares only the V3 types its own handler set serves), and the fix-round section.
5. **`chains/b2/REVIEW.md` + `chains/b2/FIX1_FINAL.md`** — Codex's twelve BLOCKING findings on B2 and how each was
   fixed: the source of "Lessons from B2's review" below.
6. **`phase-b-v07-REPORT.md` "Build readiness" (1)–(10)** — binding. Points **(1), (2), (3), (4)'s B3 edge, (7),
   (8), (10)** are B3 steps (below); (5) shipped with B2; (6) and (9) are NOT in B3.
7. **`LOCK-ORDER.md` v1.4.1**: LO-1..LO-8, §2 ranks (#2a, #4, #5; L2 leaf last), **§3's (v1.4, B) guard row**
   (`v3_story_documents`, the B-2 generation-round rows — guarded by the owning season's L27; `v3_llm_prompts`
   unguarded), the 1.4.1 change-log row (OB-1/OB-2), §4, §7 (the tracer). Cite ranks; never edit the file (below).
8. **`DECISIONS.md` §"Phase B: Opus review rulings (operator, 22 Nov)"** — OB-1 (the pinned D5 mechanism B3 uses),
   OB-7 (`LOCKED → BIBLE` is B3's edge), OB-12/13/14 (cut: no extension flow, no `edit_tier`, no intake
   replacement), OB-15 (kept — B4's episode critic), OB-16 (the restricted role — B4's).
9. **`B5-design-note.md` v0.4 — only the hand-off**: §0 ("B5 does not build: any promotion job handler (B3)"), §1.4
   step 5 (B5 enqueues the `promote_profile` jobs and the last completion runs finalization), §2 (finalization), §6
   (`apply_tier_update` lives beside B3's promotion code in `S/story_v3/tiers.py` — **B5's to write**).
10. **The code surface at YOUR base** (anchors verified at `c93e464`; re-verify per Step 0):

| Surface | Anchors |
|---|---|
| The seam (B2's — call, never edit) | `S/core/jobs.py`: `CompletedInTransaction :115`, `JobOutcome :131`, `_replacement_factories :419`, `bind_replacement_factory :431`, `_check_ownership :446`, `_lock :456`, `enqueue :510`, `claim :881`, `_holds_lease :1090`, `lease_guard :1098`, `finish :1134`, `finish_in :1168`, `_apply_finish :1210`, `finish_with_operation :1243`, `retry_failed :1533` (the factory route `:1583`; the generic re-enqueue `:1601-1609`), `context :1963`. `S/workers/runtime.py`: `v3_job_types :146`, `RunReport :172`, the exception→`Failed` translation `:404-406`, the seam branch `:407`, `self._finish` `:426` |
| Tracks and gates (A1's) | `S/core/v3_tracks.py`: `PLANNING_EDGES :75`, `AVAILABLE_PLANNING_EDGES :87`, `PLANNING_GATE_EDGES :89`, `_GATE_EDGE_SOURCES :95`, `FenceScope :185`, `fence :291`, `open_gate :573` (`opened_by_job :583`), `advance_planning :757`, `advance_planning_for_decision :855`, `create_v3_season_in :1063`. `S/core/v3_gates.py`: `LOCK_FENCE_GATES :232`, `decide :364`, `_preflight :379`, the missing-handler `NOT_AVAILABLE` branch `:383-385`, `build_v3_decision_service :747` (unchanged by B2) |
| Records and step inputs (B1's) | `S/contracts/v3_story.py`: `v3_story_record_id :61`, `v3_demand_id :68`, `Tier :114`, `Framing :111`, `RecordRef :193`, `LockAuthorityV3 :201`, `SeasonProposalV3 :247`, `BIBLE_SECTION_PATHS :355`, `BIBLE_FREE_TEXT_SECTIONS :376`, `BibleSection :393`, `BibleLocation :404`, `ExtrasRole :410`, `VoiceDescriptor :416`, `CharacterProfileFields :434`, `CharacterProfile :462`, `SeasonStoryLedgerV3 :470`, `TbdEntry :495`, `SeasonBibleV3 :502` (`_joey_order :516-527`), `VisibleCastEntry :540`, `DialogueLineV3 :585`, `EpisodePackV3 :641`, `CriticTargetV3 :717`, `CriticReportV3 :729`, `SeamThreadV3 :825`, `ExtensionSeamV3 :839`, `validate_v3_season_story_ledger :920`, `STORY_V3_RECORD_MODELS :960`, `PromptRef :997`, `ProposeStepInput :1006`, `BibleStepInput :1018`, `PromoteProfileStepInput :1024`, `PlanEpisodeStepInput :1032`, `STORY_V3_JOB_TYPES :1060`, `story_v3_logical_work_id :1069`, `story_v3_semantic_key :1097`. Valid example builders: `S/contracts/examples.py` `v3_profile_fields :1499`, `v3_season_bible :1655`, `v3_character_profile :1717`, `v3_episode_pack :1728`, `v3_extension_seam :1952` |
| B2's story code | `S/story_v3/lock_gate.py`: `SeasonConceptLockHandler :43`, `_approve :124` (**the bible enqueue `:185-211` — no prompt pins**), `_revise :215`, `_prompt_ref :264`, `build_b2_gate_registry :279`, `build_b2_decision_service :289`. `S/story_v3/propose.py`: `MAX_CONTENT_ATTEMPTS :64`, `FaultInjected :78`, `build_propose_handler :260`, `_frozen_call :367`, `complete_proposal :387` (fault hook `:482-483`), `enqueue_proposal_replacement :491`, `retry_failed_proposal :577`, `bind_proposal_replacement :600`. `S/story_v3/prompts.py`: `canonical_prompt_text :26`, `prompt_text_sha256 :31`, `register_prompt :36`, `resolve_prompt :86`. `S/story_v3/prompts_b2.py`: `PROPOSAL_PROMPT_ID :28`, `render_proposal_prompt :176`, `register_b2_prompts :199`. `S/story_v3/store.py`: `StoryV3Store.save_bundle :38`, `read :54`; `GenerationRoundStore.ensure :157`, `current :171`, `advance :178` |
| Composition | `S/pipeline/handlers.py`: `build_handlers :101`, **the story lane `:625-690`** (`story_admission :648`, `story_gateway :663`, `story_step :664-674`, `story_handler :675-686`, `.gateway :689`). `S/pipeline/world.py`: `v3_decision :166`, `story_v3 :171`, `runtime :224` (**the `v3_job_types` literal `:271`**), `build_pipeline_world :403` (B2's block `:621-640`, `:678-688`). `S/api/compose.py`: `build_services :80` (B2's block `:125-171`), `build_routers :225`. `S/api/serve.py`: `_build_app :60` (B2's pass-through `:78-83`). `S/api/worker.py`: `_world :46`, the staging path `:270-287`. `S/review/v3_api.py`: `build_v3_router :97`, `build_v3_story_router :212`. `S/pipeline/mocks.py`: `mock_comparator_corpus :67`, `mock_proposal_output :124`. `S/testing/fakes/llm_gateway.py`: `FakeLlmGatewayClient :34`, `AutoSettlingFakeGateway :195` |
| LLM step (A0's) | `S/llm/step.py`: `LlmCallFailed :97`, `LlmDone :106`, `FrozenLlmCall :118` (`invocation_id :144` = `uuid5(LLM_NS, logical_call_id)`), `LlmStep :671` (`admission :688`), `ensure :742`, the gateway `accept` `:980` |
| Tests | `X/integration/v3/`: `test_commands.py` (**the A1V10 pins `:186`, `:229`, `:234`**), `test_story_v3_claim_availability.py` (`:43-44`), `test_v3_lock_decisions.py` (`:231`), `test_lock_order.py` (B2's seam cases `:2972`, `:3026`), `test_completion_seam.py`, `test_story_v3_propose.py` (helpers `_handler_world :111`, `_drive_settled :141`, `_frozen_prompt :180`), `test_b2_end_to_end.py`, `test_v3_llm_prompts.py`, `test_v3_pilot.py`, `test_runtime_lanes.py` (`:741`). `X/unit/pipeline/test_pipeline_world.py` (**the T029 invariant `:17-39`**), `X/unit/pipeline/test_repair_handler.py`, `X/unit/api/test_serve_entries.py` (`:270`), `X/unit/workers/`, `X/unit/research/test_injection_resistance.py`, `tests/lock_tracer.py` (`L27_GUARDED_TABLES :88`), `X/conftest.py` |

If anything is impossible against the code, stop at a red test and explain it in the report. Do
not redesign phase B.

## Facts at the base that shape B3 (verified at `c93e464`; re-verify — each has a required handling)

1. **B2's LOCK Approve enqueues the bible job with no prompt pins** (`lock_gate.py:185-211`; `BibleStepInput` has
   no `prompt_ref` at `:1018-1021`). OB-3 pins a prompt on the **persisted step input**, so B3 adds the pins to the
   step input **and** sets them at that enqueue site — the only production enqueue of the bible job.
2. **The story lane's gateway answers every unscripted invocation with a proposal** (`AutoSettlingFakeGateway(
   output_for=mock_proposal_output)`, `handlers.py:663`). Left alone, a bible job in the composed worker fails
   schema validation three times and blocks. The lane gateway must answer **per call kind**; `output_for` receives
   only the frozen `request_text`, so the note pins a dispatch key (a marker, not prose a model could echo).
3. **B1's model validator already refuses some of what B-T4 names.** `SeasonBibleV3._joey_order` (`:516-527`)
   refuses duplicate sections, a wrong order and a literal `[TBD]` in a section body — but `sections` needs only
   **one** entry (`:507`) and the structured fields are unchecked. So the critic's tests must drive the **critic**
   with a bible that passes the model (a missing section; a `[TBD]` in `locations[].light_language`,
   `characters[].visual_lock` or the voice descriptor; a declared `tbd[]` entry), not merely the model validator.
4. **No bible critic report can be persisted.** `CriticReportV3.scope` is `episode | season` only (`:729-730`) and
   `CriticTargetV3.kind` has no bible-field kind (`:717`); B5 binds only episode and season reports (its note §2.1).
   B3 writes no critic document for the bible (below).
5. **`retry_failed` without a bound factory re-enqueues the failed input** under the same generation identity
   (`jobs.py:1601-1609`) — the failed generation's `logical_call_id`s, hence its stored LLM output, replay (Codex's
   BLOCKING finding 3 on B2). Both B3 job types bind replacement factories, in **both** compositions.
6. **The runtime turns every handler exception into `Failed`** (`runtime.py:404-406`), so the commit-boundary crash
   probe never runs through `run_cycle` — the direct call on a claimed context (B2's note §2, report finding #1).
7. **`world.runtime`'s `v3_job_types` is the literal `{"story_v3.propose"}`** (`world.py:271`) and the T029
   invariant a literal subtraction (`test_pipeline_world.py:27-39`). Both move with each B3 handler that registers,
   or A3's AT-8/D7 check and T029 go red — listed rows, never silent.
8. **The A1V10 pins flip with OB-7** (`test_commands.py:229` asserts `{"IDEA": "PROPOSED"}`; `:234` lists
   `LOCKED → BIBLE` as unshipped). A listed row that gets **stronger** (B2's precedent at P4).
9. **`story_admission` is typed on `ProposeStepInput`** (`handlers.py:648-657`) but reads only `season_id` and
   `expected_content_revision` — it fences B3's handlers unchanged; the note pins the annotation.
10. **The deployed image copies only `src/` and `migrations/`** (`microdrama/Dockerfile:16-17`): `docs/…/joey-digest.md`
    is not readable at runtime there. The digest reaches the prompt through the package (below).
11. **`PlanEpisodeStepInput` carries no prompt pins and B4 owns its prompts** (`:1032`). B3 enqueues the
    continuation **unpinned** and does not edit that model; the note records the enqueue site B4 extends.
12. **`PromoteProfileStepInput` carries no LOCK authority, bible version or speaks flag** (B1 §6). The handler
    reads the current bible and the persisted packs under the planning track and derives what it needs; an input
    field that proves necessary is an additive optional field (the B2 P1 pin pattern), a listed row.
13. **No test hand-builds the LOCK registry** (grep `build_b2_gate_registry` / `SeasonConceptLockHandler` in `X/`:
    none) — every Approve runs on the composed world, which therefore must register B3's prompts at build before
    any Approve can pin them (`resolve_prompt` answers `NotFound` otherwise — fail loudly is correct).

## Build readiness → B3's steps

| `phase-b-v07-REPORT.md` point | B3's step |
|---|---|
| (1) the D5 completion mechanism | B2 shipped it. B3's step is to **use** it: `complete_bible` and `complete_promoted_profile` call the shipped `finish_in` and return `CompletedInTransaction` (P2, P5) |
| (2) the store's no-lock L27 discipline | B1 shipped it. B3's step: every B3 document write (bible, seam, profile) goes through `StoryV3Store.save_bundle` under the scope track FOR UPDATE the completion already holds — no advisory lock, no document-row lock; the tracer conformance cases prove it (P2, P5) |
| (3) the prompt pin on the step input | Three pins on two step inputs, set at every enqueue, resolved by the pinned version, the OB-3 oracle over every frozen call (P1, P2, P3, P5) |
| (4) the plain planning edges | `LOCKED → BIBLE` in `AVAILABLE_PLANNING_EDGES` — the only edge (P2) |
| (7) `episode_number ≥ 9000` refused | B3's only numbered record input is the continuation's `episode_number` (model-bounded 1–8999) — no new check |
| (8) the B-T1/B-T2 no-drift oracle | B1's gate. B3's step: do not regress it — no V1/V2 contract-module edit, no generated-schema change, no migration byte |
| (10) the anchor re-verification | Step 0 |

## What B3 is (and is not)

Names below (modules, functions, prompt ids, mock outputs) are **defaults**; the note's names are authority once
pinned, and a rename from these is a recorded deviation.

- **The step-input prompt pins (readiness (3), OB-3).** `BibleStepInput` gains two optional pins — `prompt_ref` (the
  generation call) and `critic_prompt_ref` (the critic call); `PromoteProfileStepInput` gains `prompt_ref`. Additive
  and optional for the reason B2 pinned for `ProposeStepInput.prompt_ref` (required-ness breaks the suites that
  build the inputs without them); **B3's own enqueues always set them, and B3's handlers refuse a missing one** —
  never render an unpinned prompt. B2's LOCK Approve pins both bible refs at its enqueue (mirroring `_prompt_ref`).
  Step inputs are not generated schemas: `make contracts-check` is unchanged.
- **The three prompts (§7.3, PB-6)** — the bible, the bible critic and the promoted-profile prompts — are **B3's**:
  module constants in a new `S/story_v3/prompts_b3.py`, registered at composition build by `register_b3_prompts(db)`
  with `owner_package='B3'` in **both** compositions (beside `register_b2_prompts`); each a deterministic
  **single-pass** render over untrusted-document inputs in delimited blocks (the approved proposal, the intake, the
  LOCK authority, the candidate bible, the previous findings, the role's evidence), each with its output schema text.
- **The Joey digest.** §4.1 gives the bible call the Joey method digest
  (`docs/microdrama-system/v3-workflow/joey-digest.md`; internal method only, no redistribution: master §18). The
  frozen bible prompt carries it **byte-identical** to that file (canonical form: NFC, `\n`) and the prompt pin
  **covers it** (inside the registered canonical text, or a render input the registry row pins), so the OB-3
  re-render oracle reproduces it and a digest edit is a prompt `version + 1`. The prompt **credits** the method
  source in a fixed line (master §12.1: "internal method only, credited"). Default mechanism: one module constant
  holding the digest, embedded in the registered canonical bible text, with a test that it equals the repo file —
  the image has no `docs/` (fact 10). The note may pin a different mechanism; it then pins how a deployed
  composition finds the file and how a missing file fails loudly. The digest never enters any `v3_story_documents`
  record and nothing of it is exported. **Record the rights reading in the report under "Pending-ruling items"**
  (master §12.1 "full text never embedded" and §18 "no redistribution or embedding", against phase-B §4.1's "given …
  the Joey method digest").
- **`LOCKED → BIBLE` activated (OB-7, readiness (4))** — the **only** edge B3 touches in `AVAILABLE_PLANNING_EDGES`.
  `BIBLE → PLANNED` is B5's.
- **The `story_v3.bible` handler (§4.1, §7.2)** — `S/story_v3/bible.py`, registered under the job type in the
  composed story lane. One `LlmStep` (Opus) per content attempt writes the bible and the seam in one output. The
  handler **stamps what the model never supplies**: the LOCK authority (from the step input), record ids and
  versions, the ledger's `approved_scope_hash` (= the LOCK authority hash — the V2 convention:
  `S/story/script_maker.py:751` validates the same binding), every seam thread's `status = OPEN` at
  bible time (no pack exists to settle a payoff), and — default — the title and logline from the approved proposal.
  It resolves the **approved proposal** as the one whose canonical hash equals
  `lock_authority.proposal_content_sha256` and confirms the `approval_event_id` is this scope's `SEASON_CONCEPT`
  Approve; a mismatch is refused, never guessed. Then the deterministic bible critic (§6.1); then **one LLM critic
  pass (Opus; unconditional — O-B5's switch is the episode critic's, OB-15)** for drift, thesis coherence and
  density. **The repair loop (C-N9): 1 initial + 2 repair rounds = 3 content attempts**, each a generation call plus
  its critic call, each carrying the previous findings; a fresh `logical_call_id` per attempt and per call kind
  (`story-v3-bible:<scope>:r<round>:g<gen>:a<attempt>`, `story-v3-bible-critic:<scope>:r<round>:g<gen>:a<attempt>`).
  A gateway-invalid output (`LlmCallFailed` — a truncated document, §15 row 1) is an invalid content attempt in the
  same ladder (B2's design-note edit #2). After attempt 3: `Failed` → the track projects `BLOCKED (failed)`. Success
  = no open CRITICAL from either critic; MAJOR and MINOR never block (the bible is reviewed at STORY LOCK, not at its
  own gate). The note pins whether the LLM critic runs after a deterministic CRITICAL (default: no — the repair
  carries the deterministic findings).
- **The deterministic bible critic (§6.1)** — `S/story_v3/bible_critic.py`, pure. (a) Schema. (b) **The Joey
  section order**: every free-text section of `BIBLE_FREE_TEXT_SECTIONS` present, in order (fact 3). (c) **The
  ledgers bind** to the bible and the LOCK authority at bible time: the V3 `validate_v3_season_story_ledger` sibling
  with the LOCK authority hash and the approved proposal's `episode_count` — a ledger naming another authority, or a
  debt or escalation past the approved count, is CRITICAL (proved by direct call: the handler stamps the hash) — plus
  the cross-references the note pins (default: the story ledger's `character_keys` resolve to bible profiles).
  (d) **The TBD rule (C-N11)**: a declared
  `tbd[]` entry **or** a literal `[TBD]` in a render-required field is CRITICAL; render-required is exactly §6.1's
  list — the camera package, a speaking character's visual lock and voice descriptor, the locations' light language.
  A declared TBD elsewhere is not CRITICAL. The note pins the `field_path` grammar that matches a declared entry to
  that list, and which other cross-references the critic resolves (seam debt ids, the continuity seed) — each pinned
  check has a test; nothing is silently assumed. Every finding carries severity, a rule id, the target and evidence,
  in a deterministic order.
- **No persisted bible critic report** (fact 4). Findings ride the repair prompt; on success the job's
  `Succeeded.result` carries the final attempt's finding summary (rule ids and severities — the note pins the shape).
  If a persisted bible report proves necessary: **stop with NEEDS RULING** — a B1 contract-model change is not B3's
  to make.
- **Bible completion through the D5 seam (§7.1, D5, readiness (1) + (2); PB5-2)** — `complete_bible(...)`: ONE
  transaction, in the pinned v1.4 order: **#2a** the scope's `season_tracks` FOR UPDATE → `fence` on the held row
  (re-entrant) → **#4** `seasons` FOR UPDATE (this completion advances planning) → **#5** its own job row via the
  shipped `finish_in` (FOR UPDATE first; `_check_ownership()` first) → the `v3_story_documents` writes through
  `StoryV3Store.save_bundle` (`SeasonBibleV3` at `bible:<scope>`, `ExtensionSeamV3` at `seam:<scope>`; L27-guarded —
  no advisory lock, no document-row lock) → the join read over persisted members (plain reads: both documents read
  back) → `advance_planning(LOCKED → BIBLE)` **only when the held track row still reads `LOCKED`** (the PB5-3
  analogue: a later bible round's completion advances nothing) → the continuation `enqueue` of
  `story_v3.plan_episode(1)` — a `PlanEpisodeStepInput` at round 1, the completing job's generation-round identity,
  the LOCK authority, `bible_version` = the version just written, the held row's `content_revision`;
  `logical_work_id = plan:<scope>:1`; **B4's handler — the job stays QUEUED** (B1 registered the type
  enqueue-allowed; the B1-11 claim skip keeps it) → the L2 outbox leaf last. **No gate opens.** A handler that cannot
  complete (stale fence, cancelled, lease or name lock lost, a missing pin) returns an ordinary outcome and the
  runtime finishes as today; the `CompletedInTransaction(job_id)` return happens only after the transaction
  committed. The §5.2 signals (`LlmWait`/`LlmDeferred`/`LlmBlocked`/`LlmLeaseLost`/`LlmCancelled`/
  `LlmNeedsReconciliation`) propagate to the runtime untranslated — a deferred call parks the job and writes nothing.
- **The commit-boundary crash case (PB5-2)** — the honest probe B2 pinned: `complete_bible(…, fault="before-commit")`
  raises `FaultInjected` as the last statement inside the transaction block (test-only; production compositions
  never pass it). B3's test closes the hole Codex flagged in B2's: the LLM result is **persisted and settled before
  the fault** and the recovery **replays it** (lesson L10).
- **The replacement retry (PB-2)** — `story_v3.bible` and `story_v3.promote_profile` each bind a replacement
  factory on the `JobService` through B2's `bind_replacement_factory(job_type, factory)` (both compositions), so the
  operator's existing Retry (`JobService.retry_failed`, the recovery route — **no new route**) yields a **fresh
  generation-round identity → fresh `logical_call_id`s**, with an unchanged `logical_work_id`, `replaces_job_id` set,
  `causation_id` preserved, the same frozen inputs and prompt pins, and the fence re-stamped at the current
  `content_revision`. Idempotent per (failed job, current content revision): a double-click creates one replacement.
  **No edit to `S/core/jobs.py`.**
- **Tiers + promotion (§4.2)** — `S/story_v3/tiers.py`, deterministic and pure. The **initial tier table** from the
  bible: `characters[]` as declared (`PRINCIPAL` or `SUPPORTING`), every `extras_roles[]` role `EXTRA` — master §4.2:
  `EXTRA` is `ExtrasRole` only, so a `characters[]` profile declaring `EXTRA` is a named validation error (the note
  places the check once). The **promotion triggers** over the packs for each non-principal, referenced by **logical
  demand id** (`v3_demand_id(scope, "CHARACTER" | "EXTRAS_ROLE", key)`): appears in **≥2 episodes**, or **has any
  line** (on- or off-screen), or is framed `RECOGNISABLE` in **≥2 scenes**. An off-screen speaker is always at least
  `SUPPORTING` (N22). An extras-role id is a legal speaker (C-M13b), so a role with a line promotes and needs a
  profile. The **promotion plan** lists each newly promoted role once, in a deterministic order, with its triggers
  and the bible round (B1 §6's round allocation) — B5 enqueues one `story_v3.promote_profile` job per entry
  (B-T8's "exactly one call" is B5's gate). Principals never change; a named `SUPPORTING` character that meets a
  trigger stays `SUPPORTING` with no profile job; a role already promoted (a standalone `CharacterProfile` exists)
  is not planned again. Demotion, tier edits, `apply_tier_update`, the demand merge (C-M7) and revalidation are
  **B5's**.
- **The `story_v3.promote_profile` handler (C-M12)** — `S/story_v3/promote_profile.py`, registered in the composed
  story lane: one `LlmStep` (Opus) per content attempt writes the promoted role's `CharacterProfile`; **1 initial +
  1 repair = 2 content attempts**, then `Failed` → `BLOCKED (failed)`. The handler forces `tier = SUPPORTING` and
  `character_key = payload.character_key`, and derives `speaks` from the packs (the role has a line) — never from the
  model. Validation: schema; identity and tier as forced; the voice descriptor present when `speaks` (the model's
  own rule) and absent otherwise; no TBD in a render-required field (the visual lock; the voice descriptor when
  speaking). Psychology and profile completeness are **not** this handler's gate — PB-13 puts that in B5's
  post-promotion re-validation. **Completion through the seam**: ONE transaction — #2a the scope track FOR UPDATE →
  the fence → **no #4** (this completion advances nothing and opens nothing) → #5 `finish_in` → the
  `CharacterProfile` document at `character:<scope>:<key>` (a standalone record; **the bible record's version never
  moves** — §1.7) → the read-back → `CompletedInTransaction`. **No continuation in B3**: the finalization join ("the
  last `promote_profile` runs finalization inline", §7.1) is B5's — leave one named seam point in the completion and
  record it in the note; no stub code, no TODO. **B3 owns the prompt, B5 the enqueue** (fact 1 mirrored): expose the
  pin resolver B5's enqueue will call (default `promoted_profile_prompt_ref(tx) -> PromptRef`, beside B2's
  `_prompt_ref`), so B5 cannot ship an unpinned profile job. B3's own tests enqueue the job directly — no producer
  exists before B5.
- **Composition (where B3 has shipped).** `build_handlers` registers both handlers in the story lane over the
  composed `LlmStep` (the V3 fence as its `admission` — B2's F10); `world.runtime`'s `v3_job_types` declares the V3
  types its **own handler set** serves (fact 7); the lane's auto-settling gateway answers **each** call kind with a
  valid mock output for that kind (`mock_bible_output`, `mock_bible_critic_output`, `mock_promoted_profile_output` in
  `S/pipeline/mocks.py`); `register_b3_prompts` and the replacement bindings run at build in both compositions;
  B2's three composition pins hold (the lane guards on the composed world's attributes; prompt registration guards
  on a real database; a handler-less runtime declares no V3 type). **B3 adds no route, no command, no UI** (§9 has
  no B3 row; `edit_tier` is cut — OB-13).
- B3 is **not**: anything in "Not in B3" below.

## Packages (one commit each on the build branch; never amend)

B-T4's clauses map to packages as marked; the report carries the full clause → test mapping. Test files are named
here; any split or rename is a recorded deviation pinned in the note first. **Targeted tests only while working; the
full suites run ONCE, at the end** ("Test rules").

- **P0: the design note.** Write `/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/B3-design-note.md`
  (main checkout; not committed) per the header bullet, before any code. Pin everything the build leaves open, cite
  `file:line` at your base, and record in it the anchors swept in Step 0 and the handling of each of the thirteen
  facts above. No commit; no critique step.
- **P1: the step-input pins + the three prompts + the Joey digest + the mock outputs.** The three optional pins; the
  two set at B2's LOCK Approve enqueue; `S/story_v3/prompts_b3.py` (prompts, renders, schema texts,
  `register_b3_prompts`) called from both compositions; the digest (constant, credit line, embedded in the canonical
  bible text); the three mock outputs and the lane gateway's per-kind dispatch. B2's propose lane behaves exactly as
  before (its tests re-green unedited). Tests: new `X/integration/v3/test_v3_bible_prompts.py` — registration
  idempotent, `owner_package='B3'`, called twice without conflict; each render's OB-3 byte-for-byte oracle; the
  delimited untrusted framing (a marker string or an instruction-like sentence in an input reaches the model
  verbatim — lesson L9); the digest byte-identity and the credit line; the Approve's two pins; a step input without
  a pin still validates. Re-run: `X/integration/v3/test_v3_llm_prompts.py`, `test_v3_lock_decisions.py`,
  `test_v3_pilot.py`, `test_story_v3_propose.py`, `X/unit/pipeline/test_pipeline_world.py`. **No B-T4 clause —
  this is the base the clauses are proved on. Lessons L2 (mocks), L7 (pins), L8, L9.**
- **P2: `LOCKED → BIBLE` + the `story_v3.bible` handler + completion through the seam + the replacement retry +
  lane registration.** The edge (the only one B3 touches) and the A1V10 pins; the handler's read phase (intake,
  approved proposal by LOCK authority hash, approval event, the pinned prompts) and its attempt loop with schema
  validation (P3 adds the critics into the same loop); `complete_bible` with the pinned chain and the fault hook;
  the `story_v3.plan_episode(1)` continuation, queued; the bound replacement factory in both compositions; the lane
  registration (`build_handlers`, `v3_job_types`, the T029 narrowing to three). Tests: new
  `X/integration/v3/test_story_v3_bible.py` — the happy path (one bible version, one seam version, planning `BIBLE`,
  exactly one `plan_episode(1)` QUEUED, exactly one `job.succeeded`, the runtime never finishes again, no gate
  opened); **the crash case with settled-output replay (L10 — the generation call here; P3 extends it to the critic
  call)**; the stale-fence refusal and the composed-step fence on a repair attempt (L6); the name-lock loss (L5); the missing-pin and tampered-pin refusals and the
  pinned-version render (L7); the operator's Retry through `retry_failed` with fresh call ids and its double-click
  (L3, L4); a deferred call parks the job and writes nothing; a round > 1 completion, driven directly, advances
  nothing and enqueues nothing from B3; the claim-availability flip; the truncation scenario (a truncated
  generation output is an invalid attempt). Plus `X/integration/v3/test_lock_order.py` extended with the bible
  completion chain's conformance (no LO-1/LO-5 event, with its negative control — prepares B-T6, not gated here);
  `X/integration/v3/test_commands.py` (the A1V10 pins — a listed row). Re-run: `test_story_v3_claim_availability.py`,
  `test_completion_seam.py`, `test_story_v3_propose.py`, `test_v3_lock_decisions.py`, `test_v3_reopen_gate.py`,
  `test_b2_end_to_end.py`, `test_runtime_lanes.py`, `X/unit/pipeline/` (`test_pipeline_world.py`,
  `test_repair_handler.py`), `X/unit/workers/`. **B-T4's seam half (§11: "bible completion plus continuation run
  through the D5 seam"); lessons L1, L3–L7, L10.**
- **P3: the deterministic bible critic + the LLM critic pass + the repair loop.** `S/story_v3/bible_critic.py`
  (the four rule families, the finding shape, the render-required list and the `field_path` grammar) wired into the
  handler's loop; the critic call with its pinned prompt and fresh `logical_call_id`; the finding summary in the job
  result; the one-call decision on section-splitting recorded in the note (§15 row 1, §16). Tests: new
  `X/integration/v3/test_v3_bible_critic.py` — pure rules over real `SeasonBibleV3`/`ExtensionSeamV3` models
  (mutation sensitivity: each injected defect flips the verdict — lesson L8): a clean bible; a missing section;
  a ledger naming another authority (by direct call — the handler stamps the hash); a debt or escalation past
  the approved count; a declared TBD in a
  render-required field and a literal one in each structured render-required field; a declared TBD elsewhere passes;
  a `characters[]` profile declaring `EXTRA` (the tier-consistency check, wherever the note places it). And
  `X/integration/v3/test_story_v3_bible.py` extended —
  the repair ladder: three attempts, each a new generation and critic `logical_call_id`, each repair prompt carrying
  the previous findings; CRITICAL from either critic repairs; MAJOR/MINOR passes; **after 1 initial + 2 repair
  rounds the job is FAILED, no document written, planning `LOCKED`, nothing enqueued**; the frozen critic prompt
  carries the candidate bible and the approved proposal (L8); the crash case re-run with **both** calls settled
  (L10). Re-run: `test_v3_bible_prompts.py`,
  `test_v3_llm_prompts.py`. **B-T4 (the bible half, both clauses).**
- **P4: tiers + promotion.** `S/story_v3/tiers.py` — the initial tier table, the triggers, the promotion plan, the
  effective view over already-promoted roles. Tests: new `X/integration/v3/test_v3_tiers.py` over real
  `EpisodePackV3` records built through the models (`v3_episode_pack()` is the starting point; never a fake pack
  type, never row edits into the store — C-N17), at least one case reading the packs back from the store: the
  initial table (declared `PRINCIPAL`/`SUPPORTING`; every extras role `EXTRA`);
  **appears in exactly one episode → stays `EXTRA`, in two → `SUPPORTING`**; **one line, on- or
  off-screen → `SUPPORTING`**; **`RECOGNISABLE` in one scene → stays, in two scenes (one episode or two) →
  `SUPPORTING`; `BACKGROUND` in five scenes → stays `EXTRA`**; **an off-screen-only speaker → at least `SUPPORTING`
  (N22)**; **an extras-role id as `speaker` (C-M13b) → promoted, with a profile to generate**; a principal never
  changes; a named `SUPPORTING` character meeting a trigger gets no profile job; one plan entry per promoted role in
  a deterministic order; a second run over the same inputs plans nothing already promoted. **B-T4 (the
  tier-promotion half, every clause).**
- **P5: the `story_v3.promote_profile` handler.** The handler (2 content attempts), its validation, its completion
  through the seam (no #4, no advance, no continuation — the named seam point for B5), the bound replacement factory
  in both compositions, the lane registration (`v3_job_types`, the T029 narrowing to the still-handlerless two).
  Tests: new `X/integration/v3/test_story_v3_promote_profile.py` — the happy path (the profile document at
  `character:<scope>:<key>`, tier `SUPPORTING`, the bible record's version unchanged, one `job.succeeded`, nothing
  enqueued); an invalid attempt repairs, **two invalid attempts → FAILED, no document**; `speaks` derived from the
  packs both ways; a TBD in the visual lock or the speaking voice descriptor repairs; a tampered pin refused (L7);
  the Retry with fresh call ids and its double-click (L3, L4); the name-lock loss (L5); the stale fence (L6). Plus
  `X/integration/v3/test_lock_order.py` extended with this completion chain's conformance. Re-run:
  `test_story_v3_claim_availability.py`, `test_runtime_lanes.py`, `X/unit/pipeline/`. **No B-T4 clause (B-T8's
  "one promotion → one call" is B5's gate); lessons L1, L3–L7.**
- **P6: B-T4 end to end + the composed staging path + the V1-unchanged sweep.** The end-to-end through the REAL
  surfaces with **no scripting** — intake → propose → LOCK Approve (the real decision route) → the composed worker
  claims the bible job → planning `BIBLE` → `story_v3.plan_episode(1)` QUEUED and still QUEUED after further cycles
  (lesson L2: every new step settles); a failed bible job retried through `retry_failed` completes; the staging app
  adds no route (lesson L1). Tests: new `X/integration/v3/test_b3_end_to_end.py`; `X/unit/api/test_serve_entries.py`
  extended with one case (the staging app's V3 route set is exactly B2's). One named test per B-T4 clause not
  already covered; the V1-unchanged sweep (A1/A2/A3/B1/B2 suites re-green; `make lint` + `make contracts-check`);
  the report's clause → test mapping complete. **B-T4, every clause named.**

## B-T4 clause → package map (the report restates this with file :: case)

| B-T4 clause | Package |
|-------------|---------|
| Bible sections in Joey order | P3 (the critic's presence rule over B1's own order validator) |
| a `[TBD]` in a render-required field → CRITICAL → repair → `BLOCKED (failed)` after 1 initial + 2 repair rounds (C-N9) | P3 (rule + ladder) on P2's handler |
| tier promotion: appears in ≥2 episodes | P4 |
| tier promotion: has any line | P4 |
| tier promotion: framed `RECOGNISABLE` in ≥2 scenes | P4 |
| an off-screen speaker is always at least `SUPPORTING` (N22) | P4 |
| an extras-role speaker (C-M13b) — promoted, one profile to generate | P4 (the plan) + P5 (the profile) |
| every clause end to end, the mapping complete | P6 |

Beside B-T4, §11's B3 row is gated by the same packages: the three prompts (P1), `LOCKED → BIBLE` and bible
completion plus continuation through the seam (P2), the bible critic (P3), tiers + promotion (P4).

## Lessons from B2's review — explicit checks for B3's own surfaces

Codex found these in B2 (`chains/b2/REVIEW.md`, fixes in `FIX1_FINAL.md`). Each is a **requirement** on B3's own
surfaces with the test that proves it. B2's own code paths are not fixed here — B2's open items are cards.

| # | What Codex found in B2 | B3's requirement | Proof → package |
|---|------------------------|------------------|-----------------|
| L1 | `api/serve.py:65` — the staging app dropped the composed services | B3 adds **no route and no command**. Its handlers are served where the staging worker composes them: `build_handlers(world)` registers `story_v3.bible` and `story_v3.promote_profile`, and `world.runtime`'s `v3_job_types` declares exactly those. The staging app's V3 route set is unchanged | `X/unit/api/test_serve_entries.py` (no new route); `test_pipeline_world.py` T029; `test_b3_end_to_end.py` (the composed runtime claims the Approve's queued bible job) → P2, P5, P6 |
| L2 | `pipeline/handlers.py:648` — a private, unscripted fake; calls never settled | The lane gateway settles **every** B3 step kind — generation, critic, profile — each with a valid mock output for that kind; a proposal output never answers a bible call; scripted records keep control | `test_v3_bible_prompts.py::test_the_lane_output_dispatch_answers_each_call_kind` (pure, over the four rendered prompts); `test_b3_end_to_end.py::test_the_composed_worker_completes_the_bible_and_queues_episode_one` (no scripting) → P1, P6 |
| L3 | `commands.py:281`, `v3_api.py:264`, `jobs.py:1552` — resubmission created twice; a repeated retry could create two live replacements | Every B3 write path is idempotent under resubmission: a Retry double-click creates **one** replacement (the generation identity advances once); a recovered completion writes **one** bible version and **one** continuation; `register_b3_prompts` called twice conflicts nothing | `test_story_v3_bible.py::test_a_repeated_retry_creates_one_replacement`; `test_story_v3_promote_profile.py` (the twin); `test_v3_bible_prompts.py` (registration twice); the crash test's "exactly one" counts → P1, P2, P5 |
| L4 | `core/jobs.py:1552` — Retry reused the failed generation's LLM call ids | Both B3 job types bind replacement factories in **both** compositions; the real `retry_failed` route yields fresh `logical_call_id`s, an unchanged `logical_work_id`, `replaces_job_id`, a preserved `causation_id`, the same pins | `test_story_v3_bible.py::test_the_operators_retry_routes_through_the_bible_replacement_with_fresh_call_ids`; the `promote_profile` twin → P2, P5 |
| L5 | `core/jobs.py:1174` — `finish_in` bypassed the name-ownership check | B3's completions call the shipped `finish_in` — never a copy, never `finish_with_operation`, never a direct status write — and the seam code is not edited | `test_story_v3_bible.py::test_the_bible_completion_refuses_a_worker_that_lost_its_name_lock` (nothing written, planning `LOCKED`, nothing enqueued); the `promote_profile` twin → P2, P5 |
| L6 | `pipeline/handlers.py:645` — no admission fence; a late stale result started another attempt | The completion fence refuses a stale bible/profile result (nothing written, no advance, no continuation), and B3's handlers ride the composed `LlmStep` with `admission=story_admission`, so a repair attempt on content that moved during an external wait never starts | `test_story_v3_bible.py::test_a_stale_bible_result_is_never_written_as_current`, `::test_the_composed_story_step_fences_a_bible_repair_attempt_on_stale_content`; the `promote_profile` stale case → P2, P5 |
| L7 | `story_v3/propose.py:197` — the code's prompt version rendered; the hash discarded | Each handler resolves the step input's **pinned** version for **each** of its calls (generation and critic; profile), never the code's current constant; a hash mismatch is `Conflict`; a missing pin is refused; **every** `FrozenLlmCall` in B3's tests passes the OB-3 oracle | `test_story_v3_bible.py::test_the_handler_renders_the_pinned_prompt_refs_and_refuses_a_tampered_pin` (two registered versions; the job pinned to v1 renders v1); the shared oracle helper in `test_v3_bible_prompts.py` → P1, P2, P3, P5 |
| L8 | `pipeline/handlers.py:661` — the critic's corpus was always `None` | B3 has no comparator corpus; its analogue: **every critic input is the real record**. The deterministic critic reads the candidate bible, the approved proposal, the intake and the ledgers; the frozen critic prompt carries the candidate bible's text and the approved proposal's premise, thesis and cast briefs; the profile prompt carries the role's real lines and scenes; the digest is the real non-empty text. A missing or unresolvable input is refused, never rendered as an empty block | `test_v3_bible_critic.py` (mutation sensitivity); `test_story_v3_bible.py::test_the_frozen_critic_prompt_carries_the_candidate_bible_and_the_approved_proposal`; `test_v3_bible_prompts.py` (the digest) → P1, P3, P5 |
| L9 | `prompts_b2.py:183` (SHOULD-FIX, open as a card) — chained substitutions rewrote markers inside inserted text | B3's renders substitute in **one** pass: an input value containing `{{…}}` markers reaches the model verbatim | `test_v3_bible_prompts.py::test_render_never_rewrites_markers_inside_inserted_text` → P1 |
| L10 | `test_story_v3_propose.py:489` (BLOCKING[test], open as a card) — the crash test had no settled LLM result; recovery submitted the call for the first time | B3's crash test drives the **real handler** until the generation and critic results are persisted and settled, **then** dies at the commit boundary (the fault-enabled handler called directly on the claimed context — the test plays the dead worker; the job stays RUNNING, no document written). Recovery = lease expiry → requeue → a fresh claim by a healthy runtime, which **replays the settled output with no second model call** (no new gateway `accept`; the stored invocation's attempts unchanged) and completes exactly once | `test_story_v3_bible.py::test_death_at_the_commit_boundary_replays_the_settled_output_exactly_once` (one bible version, one seam version, one `job.succeeded`, one `track.advanced`, one `plan_episode(1)`) → P2 |
| L11 | `review/v3_api.py:239` (SHOULD-FIX, open as a card) — manual JSON coercion in a route | Does not apply: B3 adds no route. Do not fix B2's here | — (say so in the report) |

A finding to **record, not fix**: a bible job CANCELLED for stale content (not FAILED) leaves the scope at `LOCKED`
with no Retry path (`retry_failed` requires FAILED) — the same class as B2's report finding #7. Write it under
"Findings" for the orchestrator's card.

## Not in B3 (do not start these)

Build-readiness points owned by B4–B6 or already shipped, and the spec's cuts:

- **(5) `create_v3_season_in`** — B2 shipped it; B3 touches nothing there.
- **(4)'s other edge**: `BIBLE → PLANNED` is **B5's**. B3 activates `LOCKED → BIBLE` only.
- **(6) The CD7 `cast_v3.enter_casting` enqueue** at STORY LOCK Approve — **B5**.
- **(8) The B-T1/B-T2 no-drift oracle** — B1's gate; B3 must simply not regress it (the chain's verify runs
  `make contracts-check`; do not touch the V1/V2 contract modules, any B1 record model beyond the optional
  step-input pins, or any applied migration byte).
- **(9) B-T5's restricted-role mechanism** (OB-16(a)) — **B4**.
- **B4's packages**: `plan_episode` + continuity state + the episode critic + translation; the architect,
  translation and episode-critic prompts (and `PlanEpisodeStepInput`'s prompt pins — added at B3's continuation
  enqueue site by B4); the seam's episode-continuation joins; the B-T5 DB-role mechanism. Gates B-T5, B-T6.
- **B5's packages**: the season critic + repair + closure revalidation; the demand list (including the
  `EXTRAS_ROLE → CHARACTER` merge, C-M7); `StoryLockBindingV3`; the STORY LOCK handler + episode rows + bindings;
  the `TIER`-targeted Revise and `apply_tier_update` (in `tiers.py` — B5's code); demotion and tier revalidation;
  **the promotion caller** (who enqueues the `promote_profile` jobs), **the finalization join**, the post-promotion
  re-validation (PB-13); a `story_v3.bible` round *k+1* (a `BIBLE_SECTION` Revise's scoped regeneration and its
  continuation); the `BIBLE → PLANNED` edge; the season-critic prompt; `reopen_v3_gate` at the STORY LOCK gate;
  migration B-6 (**0084** — B5's). Gates B-T7..B-T10.
- **B6**: tabs 1–3 (B-T12), including tab 2's progress denominator and the Bible tab.
- **Post-pilot B7** (§20 "Deferred after the pilot"): the extension flow (`create_extension`, PB-8/PB5-4/PB-9/PB-7,
  migration B-5, B-T11), `replace_v3_intake`, the standalone `edit_tier`, `reopen_v3_gate`'s extension scope.
- Also not B3's: B2's three open card items (L9's and L11's B2 sites, and B2's crash test); any consumer migration
  (D/E/F own their moves to the V3 reader); any edit to `LOCK-ORDER.md`, `v2_contract_documents`, the V1/V2 contract
  modules, A1/A2/A3 behaviour, the D5 seam code, or any applied migration byte; the UI.

## Migrations

**B3 owns none.** §2.4 allocates 0080–0083 to B1 (shipped) and 0084 to B5 (B-6); B-5 is cut with the extension
branch (B7's). Everything B3 persists into already exists (B1's four tables: the bible, seam and character
documents in `v3_story_documents`; the prompt rows in `v3_llm_prompts`; the generation rounds). Re-audit the tail at
your base and record it in the report. **If B3 seems to need a migration — or any change to a generated contract
(`make contracts-check` no longer 146 / 118 / 190) — stop with NEEDS RULING**: report it, say it in the final
message, build nothing. Do not renumber, do not allocate, do not edit any applied migration byte.

## Lock rows and shared registries

- **No `LOCK-ORDER.md` edits.** v1.4.1 already carries the (v1.4, B) guard row for B3's document writes, and OB-1's
  completion chain uses existing §2 ranks only. B3's transactions, each citeable in v1.4.1's vocabulary: the bible
  completion = B2's chain with `advance_planning` and the continuation `enqueue` in place of `open_gate` (#2a →
  fence → #4 → #5 via `finish_in` → documents → reads → advance → enqueue → L2 leaf last); the `promote_profile`
  completion = #2a → fence → #5 → document → read (no #4); each replacement factory = inside `retry_failed`'s own
  transaction under the scope track it locks (B2's F3 shape); prompt registration = its own short transaction
  (unguarded). If any B3 transaction cannot be expressed in v1.4.1's ranks/guards, that is a red test + finding;
  **propose the row in the report** under "LOCK-ORDER proposals" (expected: none — say so explicitly).
- **Shared surfaces** (every edit listed in the report under "Shared-registry edits"; each strictly additive):
  `S/contracts/v3_story.py` (the three optional step-input pins only), `S/core/v3_tracks.py` (the one edge + its
  comment), `S/story_v3/lock_gate.py` (`_approve`'s two pins), `S/pipeline/world.py`, `S/pipeline/handlers.py`,
  `S/pipeline/mocks.py`, `S/api/compose.py` (registration, bindings, the declared types), and — only if the
  per-kind dispatch needs it — an additive change to `S/testing/fakes/llm_gateway.py`. **Expected untouched**:
  `S/core/jobs.py`, `S/workers/runtime.py`, `S/api/serve.py`, `S/review/v3_api.py`, `S/contracts/v3.py`,
  `S/contracts/jobs.py`, the record models beyond the pins, `tests/lock_tracer.py` (only if the note pins a
  registration change — expected none). If one of these needs an edit, it is a listed row with the reason.
- **Shared test files** (additions beside existing cases — never a weakening):
  `X/integration/v3/test_commands.py` (the A1V10 pins: `:229` asserts `{"IDEA": "PROPOSED", "LOCKED": "BIBLE"}`;
  `:234` drops the now-shipped `LOCKED → BIBLE` and keeps its zero-writes oracle for `BIBLE → PLANNED` and
  `STORY_LOCKED → CASTING`; `:186`'s machinery parametrization stays),
  `X/unit/pipeline/test_pipeline_world.py` (the T029 subtraction narrows to the still-handlerless set — three after
  P2, two after P5), `X/integration/v3/test_lock_order.py` (the two completion chains' conformance),
  `X/integration/v3/test_v3_lock_decisions.py` (the Approve's pins asserted; its QUEUED assertion stays — that
  test's deployment carries no bible handler), `X/unit/api/test_serve_entries.py` (one case).
  `X/integration/v3/test_discriminator.py` stays unedited.

## Where you work

Worktree `/root/AIVORA/drama-box/.scratch/b3-bible`, branch `feat/b3-bible`, created by the launcher from the
shipped `feat/b2-intake` head. HEAD is that head; do not rebase, merge or move the branch.
- Commit on top. Never amend. The launcher symlinks `microdrama/.venv` (→
  `/root/AIVORA/drama-box/microdrama/.venv`); if it is missing, create that symlink and never stage it.
- **No stash** (shared stacks across worktrees); WIP goes in scratch-branch commits
  (`wip/b3-p<N>-red`), restored onto the build branch.
- **Resume:** write `b3-build-REPORT.md` first, with a "Resume here" section, and update it
  before every commit. If it exists, resume from it. The report lives in the main checkout's
  `v3-workflow/` (`/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/b3-build-REPORT.md`); you do not
  commit it, and you do not commit `B3-design-note.md` or any other doc.

## Test rules

- **Tests first.** Before each implementation, record a red line per test, using a WIP commit
  on a scratch branch, **never a stash**. Record the exact node ids. A test added after its fix is
  already in the tree is proved red against a pristine export, not by reverting files:
  `mkdir -p /tmp/claude-0/b3-basetemp/head && git archive HEAD microdrama/src microdrama/migrations
  microdrama/contracts microdrama/deployment microdrama/evidence | tar -x -C /tmp/claude-0/b3-basetemp/head`,
  then pytest with
  `-o pythonpath=/tmp/claude-0/b3-basetemp/head/microdrama/src`.
- **While working:** only the targeted tests — the new tests named above plus the test files of
  the code you touched (each package's re-run list). After a fix, re-run the failing tests, not the suite.
- **Once, at the end:** `tests/unit` **split by directory** (under load a whole directory can
  run ~an hour; keep each command under 10 minutes; split by file if one directory still
  exceeds it), then `tests/integration/pipeline`, then `tests/integration/v3`, then
  `tests/contract`, then `make lint` + `make contracts-check`. Each command under 10 minutes
  (split further if needed). Do not run the full `make check` or V1 `make pilot` — the chain's
  verify runs them (the spec's "V1 pilot green at every B gate" is the orchestrator's gate); you
  prove the suites.
- Real PostgreSQL (ephemeral, the standard `X/conftest.py` fixtures; loopback stays open under
  the network guard). The offline env vars (`MICRODRAMA_EXECUTION_MODE=OFFLINE_MOCK
  MICRODRAMA_PAID_REQUESTS_ENABLED=false MICRODRAMA_CLOUD_RESOURCES_ENABLED=false
  MICRODRAMA_PUBLIC_ACTIONS_ENABLED=false`), `env PATH="/usr/sbin:$PATH"`,
  `systemd-run --scope -p CPUQuota=45% --quiet`, and
  `--basetemp=/tmp/claude-0/b3-basetemp` (an absolute path). No interactive pytest flags.
  `make lint` before every commit (unmasked — never `make lint | tail`). `make contracts-check`
  after every contract-touching commit.
- **Gates through `make`, never through a pipe.** `microdrama` is imported from `src` through pytest's
  `pythonpath` and the Makefile's `PYTHONPATH := src` — a bare `.venv/bin/python -m
  microdrama.contracts.build --check` fails with `ModuleNotFoundError` while every test is green. Run
  `make contracts-check` / `make lint` as the Makefile defines them, redirect to a file, and state a
  gate passed only from its own output line ("…; OK", "All checks passed!") — never from `$?` after a
  pipe (that is `tail`'s status).
- **Host lessons from the B2 build and fix round (24 Nov), all measured on this host:** chain at most ~45
  minutes of batches per background command, each batch its own log and a one-line summary (`rc`,
  seconds, pytest's last line). A background batch in a headless build cannot be awaited by ending the
  turn — block on its process (`tail --pid=<pid> -f /dev/null` under a `timeout`, repeated while it
  returns 124); no sleep or until loops. Give each `systemd-run` unit a recognisable `--unit=b3-*`
  prefix and start no batch while one of yours is still active (a stray unit trips the next batch's
  test database, and a stray cannot be stopped from inside the build). Pass targeted test files to
  pytest in the suite's own alphabetical order (a hand-ordered list hit an order-dependent leak on
  24 Nov). A 300 s per-test timeout under host load is a load flake until the same file passes solo.
- **Offline only. No paid call, no cloud resource, no public action — in code and tests
  alike.** Every B3 test uses A0's fake gateway / fake `LlmStep` adapter with scenario scripts
  (valid, invalid, refused, deferred, crash mid-call). No B3 test calls `claude`, ai-route or the
  network. No pushes, merges, service restarts or deletions (`rm`). Never print environment
  variables, keys or tokens. No domain or deployment actions. `rm` is refused by the chain's
  safety path.
- At the z.ai limit or a 429: stop clean, commit green work, and update "Resume here".

## Report

`/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/b3-build-REPORT.md`, containing:
- the base SHA (`git rev-parse HEAD` at start) and a status table per package (commit);
- red and green lines with exact node ids;
- **the B-T4 clause → test mapping** — every clause, each naming its file and cases;
- **the lessons table L1–L11** — each check's test (or its "does not apply");
- **the migration tail re-audit** (expected: unchanged, 0080–0083, none added) and the contracts line
  (expected: 146 / 118 / 190, unchanged);
- **Design-note edits** — every place the build pinned something `B3-design-note.md` left open;
- **Hand-off seam points** for the next briefs, each with `file:line`: the continuation enqueue site B4 pins its
  prompt pins at; the finalization point B5's join extends in the `promote_profile` completion; the profile-pin
  resolver B5's enqueue calls; the `round > 1` bible continuation B5 owns;
- **LOCK-ORDER proposals** (expected "none" — say so explicitly, or the rows);
- **Shared-registry edits** (every file + row);
- the anchor drift found re-verifying this brief's line refs (Step 0), and the handling of each of the
  thirteen facts;
- deviations; findings (anything B3 needs from the spec, the notes or B1's/B2's builds that they lack —
  including the stale-cancelled finding above);
- **Pending-ruling items** (expected: the Joey digest's rights reading; none other unless a stop was hit);
  "Resume here".

Top marker when done (its own line within the report's first 12): `B3: ALL PACKAGES DONE`.
Final message: one line per package (commit and what it proved), then the final test counts.

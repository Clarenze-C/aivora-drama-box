# B5 build (GLM): the season critic, the demand list, `StoryLockBindingV3`, finalization, the STORY LOCK handler and `reopen_v3_gate`

Orchestrator: Opus (task of 25 Nov 2026; this brief drafted 25 Nov 2026, before B4 started — B3's fix round was in its
second verify at brief time. **Revised 25 Nov 2026 under the Opus standing ruling: the Codex critique of this brief
(`codex-b5-brief-critique.md` — 10 BLOCKING, 5 SHOULD-FIX) is applied to this file and to the note; where this brief
disagrees with its first draft, this text wins.**)
- **Base:** the **shipped `feat/b4-episode` head**, in a fresh worktree the launcher created for you. **HEAD is the head the
  launcher recorded; read it with `git rev-parse HEAD`** and put that SHA on the report's first content line. (At brief time
  the newest code was `46637e0`, B3's fix-round commit; every anchor below was read there. B4 lands after this brief —
  **your head differs: record it, do not "fix" it.** The migration tail there should end at B1's
  `0083_v3_episode_story_bindings.sql`; B4 owns no migration.)
- **The design note exists and is the critiqued design: `B5-design-note.md` v0.5** (three Codex rounds, the Opus Phase B
  rulings, and the Codex critique of this brief — applied to both files; the note's change log carries a
  `v0.5 critique applied` paragraph, and its tags `[c1]`… mark where it landed). It lives in the main checkout
  (`/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/B5-design-note.md`) and is **not committed**. You build what
  it says; you do not redesign it. Keep it current as the build proceeds (update it before every commit) and list **each
  such edit** in the report under "Design-note edits".
  - **You may fix anchor drift in it** (a `file:line` or a symbol name that moved at your base) and must list each such edit.
  - **A design change is `NEEDS RULING`.** Stop the package that needs it, write the red test and the finding in the
    report, and continue with the packages that do not depend on it. Never redesign phase B, never weaken an acceptance
    test, never reopen A1's, A2's, A3's, B1's, B2's, B3's or B4's notes or builds.
  - **Five items are under ruling at brief time — the note's `## v0.5 open rulings` (OR-1..OR-5).** Read their status at
    Step 0: if `DECISIONS.md` or the note records a ruling, build the ruled option; if an item is still open, build the
    option this brief names for it (its fallback) and say so in the report. **For two items the fallback builds nothing:
    while OR-1 or OR-3 is open, P9 (OR-1) and the scoped bible and seam prompt path of P2 and P11 (OR-3) stop at
    NEEDS RULING** — record their red tests and the finding in the report and continue with the independent work. None
    of the fallbacks edits anything outside
    `S/story_v3/` beyond the listed rows in "Lock rows and shared registries".
- **Risk:** B5 is the package that **creates rows in A2's tables inside a human decision** and the first production caller
  of three things B1–B3 built for it. Surfaces that must not move for V1/A1/A2/A3/B1/B2/B3/B4: (a) the D5 seam — B5 only
  **calls** `JobService.finish_in` and returns `CompletedInTransaction`; `S/core/jobs.py` and `S/workers/runtime.py` are
  not edited (the one exception is OR-1's option A, and only when it is ruled); (b) A1's decision transaction — B5
  implements `GateHandler` and never edits `S/core/v3_gates.py` or `S/core/v3_approvals.py`; the handler never writes a
  revision (`finalize_scope_revision` is the decision's single revision writer); (c) B1's record models — B5 adds **no**
  field to any record; the only contract edits are additive optional fields on **step inputs** (not generated schemas:
  `make contracts-check` stays 146 schemas / 118 valid / 190 invalid); (d) the registered prompt texts of B2, B3 and B4 —
  `prompts_b2.py`, `prompts_b3.py`, `prompts_b4.py` stay byte-identical; (e) A1's `AVAILABLE_PLANNING_EDGES` — B5 adds
  exactly `"BIBLE": "PLANNED"` (OB-7) and nothing else in `S/core/`.
- **Scope: B5 only.** B6 builds the tabs; B7 the extension flow. See "Not in B5".

## Step 0 (before any code)

1. Read the requirement list below fully.
2. **Read the note's `## v0.5 open rulings` and `DECISIONS.md`'s latest entries** and record in the report, per item
   (OR-1..OR-5): ruled (which option, citing the line) or open (the fallback you build — **for OR-1 and OR-3, open means
   no fallback: P9 and the scoped bible/seam prompt path stop at NEEDS RULING**).
3. **Re-verify every anchor in this brief and in the note at YOUR base** (readiness (10), OB-9). The anchor table below was
   verified by a scripted line check at `46637e0` (brief-time facts — re-verify, don't trust): sweep each symbol (grep,
   then Read the lines — never bulk-read), and record every drift line in the report's "Anchor drift" section. **Known
   drift to expect at your base** (B4's accepted brief says where it edits):

   | Anchors as written (at `46637e0`) | B4 moves them because | What to do |
   |---|---|---|
   | `handlers.py` story lane `:659-756`, `mocks.py` `_DISPATCH :490`, `mock_story_output :497` | B4 registers `story_v3.plan_episode` and adds three mock kinds and dispatch entries | re-read; B5's entries go beside B4's |
   | `world.py` `v3_job_types :273-275`, the B2/B3 block `:633-655`; `compose.py :125-155`; `production.py :530-561` | B4 adds `register_b4_prompts`, its replacement binding, its declared type | re-read; B5 wires beside them |
   | `bible.py` `_enqueue_episode_one :662-704` | B4 stamps its three pins there | not B5's site; re-read only |
   | `v3_story.py` `PlanEpisodeStepInput :1045-1050`, `SeasonCriticStepInput :1053-1069` (lines below both) | B4 adds three pins and the round carrier to `PlanEpisodeStepInput` | B5's fields go on the models as B4 left them |
   | `step.py` `_begin_under_lease :891-914`, `propose.py`, `lock_gate.py :223-283` | B4's P0.5 (the admission seam's replay condition; the distinctness rule; the duplicate-note-key subclass) | read B4's P0.5 as built — "Lessons" L12 and L25 depend on it |
   | `test_pipeline_world.py :17-40`, `test_story_v3_bible.py:197`, `test_b3_end_to_end.py`, `test_lock_order.py` | B4's listed rows | grep each pin at your base ("Shared test files") |
   | The B5 note's anchors (`B5-design-note.md` Facts and `[v0.5-n]` edits) | any of the above | fix the note and list the edit |

   Read `b4-build-REPORT.md`'s "Anchor drift", "Hand-off seam points" and "Shared-registry edits" beside your own sweep.
4. **Confirm the migration tail** (below, "Migrations"): `git ls-files microdrama | grep -E 'migrations/[0-9]' | sort |
   tail -4` must end `0080..0083`. **If 0084 is taken, stop with NEEDS RULING** (below).
5. **Read B4's review files** — `chains/b4/REVIEW.md`, plus `FIX1_FINAL.md` and `CHECK.md` if they exist — and mirror
   their findings as lessons (L29 onward; "Lessons").
6. Write `b5-build-REPORT.md` (see "Report") with a "Resume here" section before your first commit; update it before
   every commit.
7. **Read "Facts at the base that shape B5" below** — twenty-six traps, each with its required handling.

## The requirement (read fully, in this order)

All in `/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/` unless named otherwise.
`S/` = `microdrama/src/microdrama/`, `M/` = `microdrama/migrations/`, `X/` = `microdrama/tests/`
(read code by range: grep the symbol, then Read the lines).

1. **`B5-design-note.md` v0.5 — your main input, in full**: §0 (scope, the B-6 row), §1 (the season critic; §1.5 the
   prompt), §2 (finalization; §2.1 the binding and the lock-approval provenance; §2.2 the demand list), §3 (the STORY LOCK
   handler: Approve, Revise, Reject), §4 (closure revalidation), §5 (what moved to B7 — read, do not build), §6 (tier
   revalidation), §7 (`reopen_v3_gate`), §8 (the command and entry rows), §9 (the lock audit), §10 (the acceptance
   mapping), §11–§12, §13, `## v0.5 open rulings`, §14.
2. **`phase-B-spec.md` v0.7 (ACCEPTED)**: §11's **B5 row**; §1 (binding decisions 3, 4, 6 and 7); §2 (the record rows
   `CriticReportV3`, `SeasonDemandListV3`, `ExtensionSeamV3`, `StoryLockBindingV3`), **§2.1** (the pack table — what the
   §6.2 rules read), §2.2, §2.3 (the readers are B1's), §2.4 **D2–D6 as pinned**; **§4.2** (tiers — the operator tier
   edits and tier revalidation), **§4.3** (the demand list); **§5.2** (the season critic, repair, the resume rule),
   **§5.3** (STORY LOCK decisions and the STORY LOCK screen), **§5.4** (the binding, `v3_episode_story_bindings`, PB-10),
   **§5.5** (closure revalidation); **§6.2** (the season rules; §6.1 as the re-check); **§7.1** (the continuation idiom —
   B5 adds the joins), §7.2, **§7.3** (the season critic prompt), §7.4; §8 (the seam stays in B); §9 (the
   `reopen_v3_gate` row); §10 (tab 3 — what B6 renders from B5's read model); **§12 B-T7..B-T10** and B-T6's three join
   clauses (i, j, k); §13 O-B5; §15 rows 1 and 3; §16; §20 ("Deferred after the pilot").
3. **`B1-design-note.md` v0.4** — what B5 builds on: §2.1 (identity — `episode:<scope>:<n>`, `continuity:<scope>:<n>`,
   `critic:<scope>:<n>` / `critic:<scope>:season`, `demands:<scope>`, `seam:<scope>`,
   `story-lock:<scope>:<content_revision>`, `character:<scope>:<key>`), §2.3 (the record models B5 writes; PB-9's
   `source_pack_version`), §2.5 (the registry B5 registers into — `owner_package='B5'`), §2.6 (the bindings table), §5
   (**D2's target-id derivations**, D5, D6), §6 (the step inputs; semantic keys; **round allocation**), §7, §8.
4. **`B2-design-note.md` v0.2** — what B5 builds on: §2 (the seam **as B2 built it**), §8 (the LOCK handler — the shape
   B5's mirrors), **§9** (`reopen_v3_gate`'s guards as B2 shipped them), §10 (composition), §13–§14.
5. **`B3-design-note.md` v0.7 and `b3-build-REPORT.md`** — what B5 builds on, as built: the note's §2 (the render rule), §3
   (the mocks and the per-kind dispatch), §4.5 (the bible completion — its `round > 1` branch is B5's to extend), §7
   (tiers + promotion — `apply_tier_update` lives beside them), §8 (the replacement shape), §9.3–§9.4 (the named
   finalization seam point), §10 (three compositions), §11 (lock rows), §15 (the hand-off seam points); the report's
   **"Hand-off seam points"** (every B5 row), "Findings" (#5, #6, #9) and "Fix round".
6. **`chains/b3/REVIEW.md` + `chains/b3/FIX1_FINAL.md`** — the four BLOCKING findings on B3 and how each was fixed (the
   source of "Lessons" L23–L28). `chains/b3/CHECK.md` did not exist at brief time; read it at your base if it does.
7. **B4 as built, at your base**: `B4-design-note.md` (the builder wrote it), `b4-build-REPORT.md` (its "Hand-off seam
   points" name the `story_v3.season_critic` enqueue site B5 pins its prompt at, the round carrier and the cause rule
   every later-round producer follows, the next-critic-round resolver, the continuity derivation and the per-episode
   critic function B5's rules import), `chains/b4/REVIEW.md` (+ `FIX1_FINAL.md`, `CHECK.md` if they exist).
8. **`phase-b-v07-REPORT.md` "Build readiness" (1)–(10)** — binding. Points **(1)'s remaining joins, (4)'s `BIBLE →
   PLANNED`, (6) and (10)** are B5 steps, and **(2), (8)** are B5's no-regression steps (below); (3), (5), (7), (9) are
   NOT in B5.
9. **`LOCK-ORDER.md` v1.4.1**: LO-1..LO-8, §2 ranks (#2a, #4, #5, #7a, #7b; L2 leaf last), §3's (v1.4, B) guard row, §4,
   **§5's W3** (the STORY LOCK decision's own-row `episode_tracks` inserts after rank 4), §7 (the tracer). Cite ranks;
   never edit the file (below).
10. **`DECISIONS.md`**: §"Phase B: Opus review rulings (operator, 22 Nov)" — **OB-1** (the pinned D5 mechanism), **OB-3**
    (the prompt pinned beside the frozen call), **OB-4** (the `LOCATION` demand and its light states), **OB-5** (0084 is
    B5's), **OB-7** (`BIBLE → PLANNED`), **OB-8** (the CD7 enqueue), **OB-9** (the anchors), OB-11 (B-T9's fault points),
    **OB-12** (the extension branch is B7's), **OB-13** (`edit_tier` is cut), OB-16 (a) (B4's), OB-17 (the recap rule); the
    24 Nov entries — **16:20Z** (the autonomy rule: after the round budget, ship and card unless a data-loss path),
    20:55Z (the F5 ruling: no note is dropped silently); the 25 Nov entries — **11:00Z** (B4's drafter's defaults stand
    unless its note overrules them), **17:10Z** (this package's critique pipeline; **B6 adds no backend transaction or
    migration** — which is why B5 exposes the read model B6 needs).
11. **`phase-C-spec.md` v0.5** — read-only context: §1 item 2 and §2.2's CD7 row (the consumer of the CD7 seam),
    `:671-672` (the `cast_lock_hash` preimage reads `story-lock:<content_revision>`). C is not built; B5 names its seam
    and nothing more.
12. **`A1-design-note.md`** §4–§6 and §9, **`A2-design-note.md`** §4 and §7 — as built: `S/core/v3_gates.py` (the decision
    transaction), `S/core/v3_tracks.py` (`create_v3_episodes_in`, `open_gate`, `advance_planning`).
13. **The code surface at YOUR base** (anchors verified at `46637e0`; re-verify per Step 0):

| Surface | Anchors |
|---|---|
| The seam (B2's — call, never edit) | `S/core/jobs.py`: `CompletedInTransaction :115`, `bind_replacement_factory :431`, `_check_ownership :446`, `_lock :456`, `enqueue :510` (the V1 replay lookup `:574-583`; `seasons` is a plain read, `:566`; the `replaces_job_id` rule `:628-658`; **the admission fence `:663-689`**; `ON CONFLICT (semantic_key) DO NOTHING` `:699`), `claim :881`, `_holds_lease :1090`, `lease_guard :1098`, `finish :1134`, `finish_in :1168`, `_apply_finish :1210`, `finish_with_operation :1243`, `requeue_expired :1287`, `retry_failed :1533` (the factory route `:1583`; the generic re-enqueue `:1601-1615`), `context :1963`. `S/workers/runtime.py`: `v3_job_types :146`, `RunReport :172`, `_execute :280`, the handler call `:350`, `StaleContentRevision`/`ScopeCancelled` → `finish_admission_cancelled` `:385-402`, the exception → `Failed` `:403-406`, the seam branch `:407-413`, `self._finish` `:426` |
| The LLM step (A0's) | `S/llm/step.py`: the refusal-reason map `:70-76`, `LlmCallFailed :97`, `LlmDone :106`, `FrozenLlmCall :118` (`invocation_id :144`, `request_text :148`), `LlmStep :708` (`admission :725`; the seam's contract `:737-748`), `ensure :785`, `_begin_under_lease :891-914` (the seam condition `:898-899`), the different-content refusal `:957-962`, `_submit :1030`, `_terminal_replay :1244` |
| A1's decision transaction (implement `GateHandler`; never edit) | `S/core/v3_gates.py`: `GateBinding :47`, `resolve_binding :81`, `GateHandler :154-181`, `GateHandlerRegistry :184`, `LOCK_FENCE_GATES :232`, `lock_scope_track :242`, **`finalize_scope_revision :279`** (the lock-approve bump `:300-301`), `V3DecisionService :346`, `decide :364`, `_preflight :379`, `_decide_action :388` (the owner probe `:404-406`; the track lock `:409`; `seasons` FOR UPDATE `:414`; the resolver `:422`; the three-way comparison `:434-459`; `conditions` `:461-464`; the recorder `:468`; **the callback `:479`**; **the single advance `:492`**; the body `:497-510`), `open_activation_exists :516`. `S/core/v3_approvals.py`: `record_v3_decision :39` (the target check against `binding_units` `:54-61`; the notes INSERT `:131-143`; the DECIDED event `:147-155`). `S/contracts/v3.py`: `RevisionTargetKind :31-44`, `RevisionNoteTarget :47`, `SeasonRevisionNote :52`, `V3DecisionCommand :58` (the target rule `:88-105`; the notes polarity `:115-123`), `V3ScopedStepInput :181` |
| Tracks and gates (A1's — one listed edit) | `S/core/v3_tracks.py`: `PLANNING_STATES :43`, `PLANNING_EDGES :75`, **`AVAILABLE_PLANNING_EDGES :89`** (B5 adds `"BIBLE": "PLANNED"`), `PLANNING_GATE_EDGES :91`, `_GATE_EDGE_SOURCES :97`, `StaleContentRevision :173`, `FenceScope :187`, `_classify_locked :270`, `fence :293`, `job_admission :428`, `TrackService :553`, `open_gate :575` (idempotent `:621-630`; the live-lease admission `:632-641`; the revision stamps `:654-655`), `supersede_gate :679`, `advance_planning :759` (the not-available refusal `:794-802`; it bumps `revision` itself, `:817-855`), `advance_planning_for_decision :857`, `create_v3_season_in :1065`, `create_v3_episodes :1123`, **`create_v3_episodes_in :1160-1254`** (`count != binding_count` `:1193`; `approved_scope_hash` `:1229`), `_attach_budget_at_story_lock :1256` (the committed-setup bound `:1287-1293`) |
| Records and step inputs (B1's — additive optional step-input fields only) | `S/contracts/v3_story.py`: `v3_story_record_id :61`, `v3_demand_id :68`, `V3ProductionLimits :79`, `RecordRef :193`, `LockAuthorityV3 :201`, `ContinuityStateV3 :335`, `CharacterProfile :462`, `SeasonStoryLedgerV3 :470`, `SeasonBibleV3 :502`, `WardrobeChangeEffect :557`, `PayoffSettlementEffect :563`, `EpisodePackV3 :641`, `CriticTargetV3 :717`, `CriticFindingV3 :722`, **`CriticReportV3 :729-746`**, `DemandUsageV3 :752`, `LocationLightStateV3 :757`, `LogicalDemandV3 :763`, `SeasonDemandListV3 :810`, `SeamThreadV3 :825` (the derived `status` `:836`), `ExtensionSeamV3 :839`, `TierTableEntryV3 :852`, **`StoryLockBindingV3 :857`**, `verify_binding_continuity :883`, `validate_v3_season_story_ledger :920`, `STORY_V3_RECORD_MODELS :960`, `PromptRef :997`, `BibleStepInput :1018`, `PlanEpisodeStepInput :1045`, **`SeasonCriticStepInput :1053-1069`**, `STORY_V3_JOB_TYPES :1073`, `story_v3_logical_work_id :1082`, `story_v3_semantic_key :1110` (the plan key `:1131-1140`). `S/story_v3/store.py`: `StoryV3Store :32`, `save_bundle :38`, `read :54`, `GenerationRoundStore :148` (`ensure :157`, `current :171`, `advance :178`). `S/story_v3/reader.py`: `read_episode_story :42`, `_read_v3 :61` |
| B2's story code | `S/story_v3/lock_gate.py`: `SeasonConceptLockHandler :44` (`binding :58`, `conditions :91`, `on_decision :100`, `_approve :125`, the bible enqueue `:186-219`, `_revise :223`, the note cap `:239-246`, `_prompt_ref :286`), `build_b2_gate_registry :301`, `build_b2_decision_service :311-329`. `S/story_v3/commands.py`: `StoryV3Service :67`, `submit_v3_intake :95`, `reopen_v3_gate :206`, **`_reopen_action :237-367`** (guard (a) `:253-257`; guard (g) `:259-260`; the track lock `:262-264`; the owner probe `:268-270`; guard (b) `:274-280`; guard (c) `:288-304`; guard (d) `:306-310`; guard (e) `:316-337`; guard (f) `:339-344`; guard (h) `:346-347`; the effect `:352-367`) |
| B3's story code | `S/story_v3/bible.py`: `MAX_CONTENT_ATTEMPTS :114`, `approved_proposal :161`, `require_lock_approval :190`, `load_bible_job_inputs :210`, `_pinned_text :239`, `resolve_bible_prompts :259`, `named_error :297`, `history_lines :495`, `_judged :507`, `build_bible_handler :555`, `resealed :654`, `_enqueue_episode_one :662`, **`complete_bible :707`** (the advance `:805`; the round-1 branch `:814-826`), `enqueue_bible_replacement :839`, `bind_bible_replacement :910`. `S/story_v3/bible_critic.py`: `RULE_CAST_KEY_COLLISION :89`, `finding_summary :162`, `has_blocking :178`, `critique_bible :523`. `S/story_v3/tiers.py`: `TRIGGERS :73`, `TierEntry :80`, `initial_tier_table :129`, `count_appearances :173`, `meets_triggers :202`, `build_promotion_plan :217`, `effective_tier_table :262`, `read_promoted_profiles :283`. `S/story_v3/promote_profile.py`: `load_profile_job_inputs :118`, `role_evidence :151`, `build_profile_handler :322`, **`complete_promoted_profile :394`** ("NO #4" `:433`; the read-back `:454-455`; **B5's join point `:456-458`**; the fault hook `:459-460`), `enqueue_profile_replacement :467`, `bind_profile_replacement :545`. `S/story_v3/demands.py:24-59` (the one demand-id minter). `S/story_v3/prompts_b3.py`: `BIBLE_PROMPT_TEXT :379`, `render_bible_prompt :441`, the call markers `:351`/`:501`/`:585`, `register_b3_prompts :1047`, the pin resolvers `:1072`/`:1077`/`:1082` |
| B4's story code (as built — read at your base) | `S/story_v3/plan_episode.py` (the handler; `complete_episode`; the terminal `story_v3.season_critic` enqueue — **B5's pin site**; the member ledger and the join; the next-critic-round resolver), `S/story_v3/episode_critic.py` (the pure §6.1 rules — **import, never copy**), `derive_continuity` (wherever B4's note pins it), `S/story_v3/prompts_b4.py` (B4's registered literals — byte-identical) |
| The registry | `S/story_v3/prompts.py`: `_OWNER_PACKAGES :23`, `register_prompt :36`, `resolve_prompt :86`. `M/0082_v3_llm_prompts.sql:16` (`owner_package IN ('B2','B3','B4','B5')`) |
| Composition — **three**, not two | `S/pipeline/handlers.py`: `build_story_gateway :101` (the one gateway builder), `build_handlers :135`, the story lane `:659-756` (`story_admission :684`, `story_gateway :704`, `story_step :705`, the registrations `:731`/`:743`/`:756`). `S/pipeline/mocks.py`: `_prompt_text :208`, `mock_bible_output :364`, `mock_bible_critic_output :463`, `mock_promoted_profile_output :470`, `_DISPATCH :490`, `mock_story_output :497-504`. `S/pipeline/world.py`: `runtime :224` (the `v3_job_types` literal `:273-275`), `_build_llm_reconciler :393` (over `build_story_gateway(db)`, `:410`), the B2/B3 block `:633-655` (`register_b2_prompts :641`, `register_b3_prompts :644`, the gate registry `:645`, the bindings `:649-655`), `v3_decision :702`, `story_v3 :712`. `S/api/compose.py`: the `Services` fields `:72-77`, the registration `:133-138` (under the `_NullDb` guard), the gate registry `:138`, the bindings `:142-147`, `StoryV3Service :148`, `v3_decision :172`, `build_routers :236` (the decision router `:258`; the story router `:272-279`). `S/pipeline/production.py`: `build_b2_decision_service :530`, the gate registry `:537`, `register_b3_prompts :561`; its `Services` property sets `v3_decision` and **no `story_v3`**. `S/api/serve.py`: `_build_app :60`, `Services( … ) :65-84` (`v3_decision :81`, `story_v3 :83`). `S/review/v3_api.py`: `build_v3_router :97` (the JSON decision route `:111`; the form route `:142`, which carries **one target-less note**, `:182-183`), `build_v3_story_router :212` (the intake `:229`; the reopen `:292`). `S/review/v3_progress.py`: `_TAB_GATE :122`, **`_TAB_STAGE_JOBS :171`** (A5's — names V1/V2 job types only). `S/review/v3_ui.py`: `progress.json :277`, the home `:291`, the episodes board `:304` |
| Rules the tests read | `S/contracts/v2.py`: `calculated_content_sha256 :66-68`, `PayoffDebt :206` (`debt_id :207`). `S/story/script_maker.py`: `_NS :65`, the V2 leak check `:540-545`. `S/scheduling/service.py`: `_w03_episode_cadence :669` (V1-only, `:689`). `S/config.py`: `ENV_PREFIX :25`, `Settings :43-46`, `from_env :135` |
| Migrations | `M/0001_foundation.sql:78` (`semantic_key … UNIQUE`), `M/0002_story_and_approvals.sql:181` (`approval_events`), `M/0030_v3_tracks_and_gates.sql:68` (`gate_activations`), `:100` (`gate_activation_events`), `:172` (`season_revision_notes`), `:183` (`UNIQUE (approval_event_id, note_key)`), `M/0080_v3_story_documents.sql:19-21` (the slug CHECK), `:50-55` (the DO loop), **`M/0083_v3_episode_story_bindings.sql`** (the pattern B-6 follows: `CREATE TABLE :11`, `UNIQUE :22`, the append-only trigger `:24`, the DO loop `:26-31`) |
| Tests | `X/integration/v3/b3_support.py` (B3's helper module — **import it, never copy it**; B4's helper module beside it as its report names it): `assert_every_story_v3_frozen_call_passes_ob3 :80`, `gateway_request :147`, `job_row :163`, `documents :180`, `jobs_in_enqueue_order :212`, `BLOCKED_FAILED :235`, `planning_waits :238`, `bump_content_revision :250`, `submit_intake :315`, `run_cycles :329`, `lock_approve_command :340`, `approve_lock :380`, `staging_app :396`, `lock_scope :421`, `bible_world :483`, `build_pack :653`, `promoted_profile :825`, `save_records :854`, `new_scope :865`, `promotable_scope :894`, **`enqueue_profile :936`** (the reference shape of B5's promotion enqueue), `profile_world :985`. `X/integration/v3/test_story_lock_attach.py`: A2's test handler `:44-109` (the shape B5's Approve callback mirrors), `test_story_lock_decision_attaches_the_budget :179`. `X/integration/v3/test_handler_availability.py`: `GATES :23-29`, `test_html_form_route_answers_not_available :207-224`. `X/integration/v3/test_v3_reopen_gate.py`: `:240-254`, `:256`. `X/integration/v3/test_commands.py`: the A1V10 pins `:222-233`, `:235-262`. `X/integration/v3/test_lock_order.py`: `:2972`, `:3026` (the LO-1 negative control), `:3116`, `:3260`, **`:3312`** (`test_b3_profile_completion_never_takes_the_season_row`). `X/integration/v3/test_story_v3_bible.py:933`. `X/integration/v3/test_story_v3_promote_profile.py`: `:145`, `:737`. `X/integration/v3/test_b3_end_to_end.py`: `_composed :74`, `_production_app :357` (`base_url="https://testserver"`, `:378`), `:391`, `:463`. `X/unit/pipeline/test_pipeline_world.py:17-40` (the T029 invariant). `X/unit/api/test_serve_entries.py`: `B2_HEAD_ROUTES :309`, the route-set test `:369`, the V3 count `:392`. `X/lock_tracer.py`: `L27_GUARDED_TABLES :88-96`, `TABLE_RANKS :154`. `X/integration/persistence/test_migrations.py`: `EXPECTED_TABLES :35` (B1's four `:138-142`), the applied-version lists `:218`, `:313`, `:396`, `:557`, `:732`, `:928`, `:1140`, `:1328`, `:1597`, the head asserts `:1755`, `:1884`, `:2101`, the checksum filters `:2115`, `:2301`, `test_b1_populated_v1_v2_upgrade_through_b1 :2205` (its own head assert `:2287`), `test_b1_v3_story_documents_ddl_guards :2370`, `test_b1_counter_registry_and_bindings_ddl :2479`; `…/test_season_owner_migration.py:134`; `…/test_t045_finality_migration.py:99`, `:347`; `…/test_schema_catalog.py:51`, `:57`, `:65`, `:79`. `X/conftest.py`: `db_dsn`, `db` |

If anything is impossible against the code, stop at a red test and explain it in the report. Do
not redesign phase B.

## Facts at the base that shape B5 (verified at `46637e0` unless named; re-verify — each has a required handling)

1. **B4 enqueues `story_v3.season_critic` UNPINNED** at its terminal continuation, and `SeasonCriticStepInput` carries no
   pin (`v3_story.py:1053-1069`; B4's brief, fact 6). B5 adds **one optional pin** (`prompt_ref`) to that step input and
   stamps it at that one site; B5's handler refuses a missing pin before any model call. B4's tests pin the absence and the
   QUEUED state — both are **listed rows** ("Shared test files").
2. **`CriticReportV3` has no round fields** — `scope`, `episode_number`, `findings` (`:729-746`); a finding is
   `severity`, `rule_id`, `target{kind, ref}`, `evidence` (`:717-725`). The note's "the round's origin and authorized set
   persist with the findings version" is OR-2. Default: the round facts persist in the **job rows** of the same completion
   transaction (the critic's own input; each re-plan's carrier); the impact preview is one CRITICAL finding whose
   `evidence` follows a pinned grammar and a typed field of the job's `Succeeded.result`.
3. **Four of B-T7's nine defects can never reach the store**: B1's `_pack_rules` already refuses more than 2 speakers in a
   beat, more than 5 in an episode, a 4th distinct `location_key`, and `emotion` is a closed enum (B4's brief, fact 20).
   **The store is no oracle for them:** `StoryV3Store.save_bundle` verifies the seal and the version sequence and does
   **not** re-run the pack model validator (`store.py:38-51`), so a correctly sealed `model_construct`ed record is
   written — and adding validation to B1's shared store would be an out-of-scope B1 fix. **Keep the shared store
   unchanged.** For these four, inject the **raw candidate output through the validated planning boundary** — B4's
   architect-output validation, where the `EpisodePackV3` is built through pydantic and B1's `_pack_rules`
   (`v3_story.py:659-711`) runs; its name is in `b4-build-REPORT.md`'s "Hand-off seam points" — and assert the **named
   refusal and the absence of a new pack row**. Separately, use `model_construct` **only** to exercise the pure critic's
   rule on these four (B3's precedent, narrowed). The other five — a premature secret, an impossible wardrobe day (both
   halves), an unpaid debt, a
   seam thread `RESOLVED` in the finale, a `PAYOFF_SETTLEMENT` naming an unknown `debt_id` — are model-VALID: inject them
   through scenario-built **pack versions** and never row edits (C-N17).
4. **A1's recorder validates note targets before the callback runs** — every `{kind, id}` must be one of the activation's
   `binding_units` (`v3_approvals.py:54-61`). So B5's `binding()` returns one unit per target a Revise may name (every
   pack, every free-text bible section, the seam, every tier key), or A1 refuses the note. A STORY LOCK **Approve carries
   no decision target** (`v3.py:88-105`).
5. **The handler callback runs BEFORE the revision bump** (step 8 at `v3_gates.py:479`; step 9 at `:492`), and every
   tracked enqueue runs the admission fence at equality (`jobs.py:663-689`). This is OR-1. The only B5 enqueue it touches
   is the CD7 job — **which B5 therefore does not build until OR-1 is ruled**: a job fenced at the pre-bump value is
   cancelled at its first claim, before any handler runs (P9 stops at NEEDS RULING); everything else B5 enqueues rides a
   `revision`-only advance.
6. **`create_v3_episodes_in` has no production caller** — only A2's test handler and test builders. As built:
   `TrackService.create_v3_episodes_in(tx, *, season_id, count, binding_count, binding_hash, now=None,
   correlation_id=None, per_episode_base_cap_micro_usd=10_000_000, production_step_cap_micro_usd=2_000_000,
   cost_policy=None)`. Its guard is real only if its two inputs are **derived independently**: `binding_count` is "the
   episode count recomputed from the binding inputs behind `binding_sha256` by the LOCK handler" (its docstring,
   `:1176-1180`), and `count != binding_count` refuses at `:1193` (N2-10). B5's callback passes **`count` = the LOCK
   authority's episode count** (the approved proposal's `episode_count`, N) and **`binding_count` = the size of the exact
   bound pack set**, recomputed in the callback — never one variable twice (this brief's first draft passed `N` for both,
   which makes A2's guard vacuous). **Before creating any episode the callback verifies the bound packs' episode numbers
   are exactly `1..count`**; a mismatch refuses inside the transaction. It also passes `binding_hash =
   binding.binding_sha256`, `now`, `correlation_id`, and the helper's **default caps** (recorded under "Pending-ruling
   items"). A committed setup above the envelope refuses inside the transaction — every refusal rolls the whole decision
   back.
7. **The `promote_profile` completion takes no `#4` today and B3 proved it** (`promote_profile.py:433`;
   `test_lock_order.py:3312`). The completion that may finalize must take `#4` `seasons` FOR UPDATE **before `#5`** (D5's
   "only if"; LO-1 forbids rank 4 after rank 5). Default: a plain read of the round's other members under the already-held
   `#2a` row decides "may finalize" before any job lock; the authoritative join read after `finish_in` re-evaluates. A
   completion that is not the last member keeps B3's shape — B3's test is re-pinned, not deleted.
8. **A later `story_v3.bible` round carries no note as built**: round > 1 writes both documents and continues nothing
   (`bible.py:814-826`); `BibleStepInput` has no notes field (`v3_story.py:1018-1029`); the registered `story_v3.bible`
   v1 text has no revision block (`prompts_b3.py:379`); `_pinned_text` refuses a pin naming another prompt
   (`bible.py:239-256`). B4's `PlanEpisodeStepInput` has no note input either (B4's brief, L15). Both are OR-3 and OR-5;
   P11 builds the ruled option or, for OR-5, the fallback — while OR-3 is open its scoped bible and seam prompt path
   stops at NEEDS RULING.
9. **A plan round is per episode, and the plan key carries the bible version** (`story_v3_semantic_key`,
   `v3_story.py:1131-1140`; B1 §6). After a bible/seam Revise every later re-plan carries the **new** `bible_version`; an
   episode's planning round is its persisted round + 1. Mirror B4's as-built producer helper for the round, the key and
   the carrier — never a second formula.
10. **B2's reopen is LOCK-specific at three lines** (`commands.py:253-257`, `:306-310`, `:316-337`), builds a
    `SeasonConceptLockHandler` directly for the effect (`:352-355`), and takes the `#2` track lock (`:262-264`) before its
    owner probe (`:268-270`) — the reverse of A1's `decide` (`v3_gates.py:404-409`). B5 makes the guards gate-aware, asks
    the registry for the gate's handler, and moves the plain-read owner probe above the track lock (a listed row in B2's
    file; B2's reopen tests stay green).
11. **There are three compositions, not two.** `build_services` (`compose.py:133-179`), the staging world (`world.py:641-712`,
    threaded into the staging app by `serve.py:65-84`) and `build_production_world` (`production.py:530-561`). The
    production composition registers the same LOCK handler — B3 shipped a LOCK Approve that raised `NotFound` there until
    its fix round. B5 wires its **handler registration** and its **prompt registration** into all three. It composes no
    `StoryV3Service`, so the production app serves no intake and no reopen route — B2's gap: **record it, do not fix it**
    (a card); B5's read route therefore rides the story router (two compositions) and the report says so.
12. **A5's `_TAB_STAGE_JOBS` names V1/V2 job types only** (`v3_progress.py:171`: `research.collect_and_propose`,
    `story.compile_season`, `story.write_episode`) — no `story_v3.*` type, so tabs 1–3's denominators are indeterminate
    for a V3 season today. That is **B6's row** (the B4 brief gives B6 "the episode progress denominator"); B5's read model
    carries `episode_count` and each episode's status so B6 needs no B5 code.
13. **The lane gateway answers by line 1 of the frozen prompt** (`mocks.py:490-504`), and `handlers.build_story_gateway(db)`
    is the one builder — the story step and the composed reconciler share it (`world.py:393-410`, B3's fix). Each B5 prompt
    opens with its own call marker; `_DISPATCH` gains B5's entries; B2's, B3's and B4's kinds behave exactly as before.
14. **`retry_failed` without a bound factory re-enqueues the failed input** under the same generation identity
    (`jobs.py:1601-1615`). `story_v3.season_critic` binds a replacement factory in the two compositions that bind story
    factories. A retry never resets the repair counters: derive them from the scope's persisted `story_v3.season_critic`
    job rows **by round**, never from an in-memory count.
15. **The runtime turns every handler exception into `Failed`** (`runtime.py:403-406`) and a stale fence into a CANCELLED
    finish (`:385-402`). The commit-boundary probes never run through `run_cycle`: the direct call of the fault-enabled
    real handler on a claimed context (B2's note §2, B3 note §4.6).
16. **`open_gate` is idempotent under the track lock and stamps the track's current revisions** (`v3_tracks.py:621-630`,
    `:654-655`); **`advance_planning` bumps `revision` itself** (`:817-855`). At finalization call the advance **first**,
    then `open_gate` — the activation then carries the post-transition revisions (PB-3) with no extra write.
17. **`open_gate`'s admission** requires the scope's leases resolved and zero live GPU exposure for a season gate
    (`v3_tracks.py:617-641`) — true in the offline world; any other outcome is `GateNotReady` and the completion fails
    loudly.
18. **A frozen `logical_call_id` re-frozen with different bytes is refused** (`step.py:957-962`) — B3's F-a. No clock-,
    version- or record-id-derived value enters any B5 prompt: the critic prompt renders content keyed by **episode
    number**, never a version, a hash or a record id.
19. **A FAILED job projects `BLOCKED (failed)` only with a `logical_work_id`** (A1's `track_waits` view,
    `M/0031_v3_job_workscope.sql:130-143`; `b3_support.planning_waits :238`); a CANCELLED job projects none. Every B5
    enqueue carries its work id (`season-critic:<scope>`, `profile:<scope>:<key>`, `plan:<scope>:<n>`, `bible:<scope>`,
    and the CD7 job's `enter-casting:<scope>`); tests assert the projection through `planning_waits`.
20. **Jobs enqueued without a clock advance share `created_at`** — order jobs through `b3_support.jobs_in_enqueue_order`,
    never by `(created_at, id)`.
21. **A1's pins name STORY_LOCK as handlerless and `BIBLE → PLANNED` as unavailable**: `test_handler_availability.py`
    (`GATES :23-29`, `:207-224`) and `test_commands.py` (`:222-262`). Each is a listed row that gets **narrower, never
    weaker**.
22. **The route-set pins flip once**: `test_serve_entries.py` pins the staging app's routes exactly (`B2_HEAD_ROUTES
    :309`, the test `:369`, "22 V3" `:392`). B5 adds **one** read route; the set grows to 54 routes, 23 V3 — a listed
    row, updated deliberately.
23. **The migration tests live in `tests/integration/persistence`** — one of the seven `tests/integration` directories
    (`llm_gateway`, `persistence`, `pipeline`, `scaffold`, `script_maker`, `v3`, `validation`) that `make check`'s
    `test-integration` runs. B5 owns a migration: **the chain's verify runs that directory itself** (its list is every
    `make check` target, split — "Test rules"), and you run it in your own end-of-build sweep too.
24. **The lock tracer ranks explicit `FOR …` statements only**, and the provenance table takes only two kinds of
    statement — the Approve callback's INSERT and the approved-binding resolver's plain SELECT — so it emits no tracer
    event. Do not add it to `L27_GUARDED_TABLES` on your own: LOCK-ORDER v1.4.1's §3 (v1.4, B) row does not name
    it. Propose the row in the report ("LOCK-ORDER proposals").
25. **B1's models already refuse the duplicate keys B5 could create**: a duplicate `demand_id` or `(kind, logical key)`
    (`SeasonDemandListV3`, `v3_story.py:813-819`) and a duplicate tier key (`StoryLockBindingV3`, `:878-879`). The
    derivation must name the collision **before** the model does (L25) — a model error is a bug in B5's code, not a
    finding.
26. **The season critic sees a whole season in one prompt.** The note pins what it carries per pack — default: the
    outline (titles, synopsis, the scenes' story times, locations and cast, `psychology[]`, `reveals[]`, the
    promise/payoff/escalation prose, the cliffhanger beat's text), the bible's characters with their drift exclusions and
    psychology, the seam and the ledger — **not every line**, and a size bound. A frozen schema validates the output; an
    LLM finding whose target names an episode, a debt, a character key or a section the scope does not have is an
    **invalid content attempt** (a named error), never a guessed target.

## Build readiness → B5's steps

| `phase-b-v07-REPORT.md` point | B5's step |
|---|---|
| (1) the D5 completion mechanism | B2 shipped it; B3 and B4 used it. B5's step: **the remaining joins**, each decided over persisted members under the held `#2a` row — the `promote_profile` fan-in whose last member runs finalization inline (P7), the automatic repair chain (P7), the Revise-round chain (P11) |
| (2) the store's no-lock L27 discipline | every B5 document write (the season critic report, the demand list, the binding, the bible and profile versions a tier edit writes) goes through `StoryV3Store.save_bundle` under the scope track FOR UPDATE the transaction already holds — no advisory lock, no document-row lock; the tracer conformance cases prove it |
| (4) the plain planning edges | **`BIBLE → PLANNED` activates here (OB-7)**: `AVAILABLE_PLANNING_EDGES` gains exactly `"BIBLE": "PLANNED"` (P5); the A1V10 pins are listed rows |
| (6) the CD7 `cast_v3.enter_casting` enqueue at STORY LOCK Approve | P9 — **after the OR-1 ruling**; P9 stops at NEEDS RULING while OR-1 is open |
| (8) the B-T1/B-T2 no-drift oracle | B1's gate. B5's step: do not regress it — no V1/V2 contract-module edit, no generated-schema change (`make contracts-check` stays 146 / 118 / 190), no applied migration byte |
| (10) the anchor re-verification | Step 0 |

## What B5 is (and is not)

Names below (modules, functions, prompt ids, call ids, mock outputs, fixtures, the read route and its fields) are
**defaults**; the note's names are authority once it pins them, and a rename from these is a recorded deviation.

- **The season-critic prompt pin (readiness (3), OB-3).** `SeasonCriticStepInput` gains one optional `prompt_ref`. B5's
  own enqueues and B4's terminal continuation always set it, and B5's handler refuses a missing one before any model
  call. Step inputs are not generated schemas: `make contracts-check` is unchanged.
- **The prompts are B5's**: module constants in a new `S/story_v3/prompts_b5.py`, registered at composition build by
  `register_b5_prompts(db)` with `owner_package='B5'` in **all three compositions** (fact 11). (1) **The season critic
  prompt** `story_v3.season_critic`, `version = 1`, Opus (phase-B §5.2 step 2) — **the one prompt B5 builds while OR-3 is
  open**: a deterministic single-pass render over
  untrusted-document inputs in `> `-prefixed value lines (B3 note §2.2: no untrusted value can forge a label, a marker or
  line 1), opening with its line-1 call marker and closing with its output schema; its `text_sha256` is the **calculated**
  hash (B1-12). (2) **The scoped bible revision prompt** `story_v3.bible_revision`, `version = 1`, Opus — **NEEDS RULING
  while OR-3 is open.** Phase-B §7.3 lists only the season critic prompt for B5 and the note's §1.5 specifies one, so B5
  registers no second prompt before the ruling (this brief's first draft built OR-3's option A as its fallback; that is
  withdrawn). **After the ruling, implement the prompt it authorizes, register it and test its pin under OB-3, without
  editing an existing registered prompt version.** Under option A it is rendered over the current bible's noted sections
  (or the seam) and the notes, returning only the revised
  parts. Budgets, deadlines and the `dramabox-llm` profile mirror B3's constants (`bible.py:114-125`). Call ids by
  default: `story-v3-season-critic:<scope>:r<round>:g<gen>:a<attempt>` and
  `story-v3-bible-revision:<scope>:r<round>:g<gen>:a<attempt>`; a fresh id per content attempt and per call kind.
- **The mocks.** `mock_season_critic_output` returns `{"findings": []}` — the deterministic rules supply the defects; a
  test that needs an LLM finding scripts the gateway record (`scripted records keep control`). `mock_bible_revision_output`
  (built with the ruled prompt — NEEDS RULING while OR-3 is open) returns, for each section path the request lists, a
  body derived from the request's own value lines, and the unchanged
  threads for the seam. Both are pure functions of the frozen request and satisfy their frozen schema; neither reads a
  free-text field (L13).
- **The `story_v3.season_critic` handler** — `S/story_v3/season_critic.py`, registered under the job type in the composed
  story lane over the composed `story_step` (`admission=story_admission`). Its **read phase** (own readonly transaction,
  B3's shape): the pin, resolved by its pinned version; the intake (hash-pinned); the approved proposal **by LOCK hash**
  and its approval event — B3's `approved_proposal` and `require_lock_approval`, reused, never copied; the current bible
  and seam; the current packs and continuity records 1..N (**N = the approved proposal's `episode_count`**); the episode
  critic reports; the already-promoted profiles (B3's `read_promoted_profiles`); the scope's persisted
  `story_v3.season_critic` jobs (the round facts). **Phase 1** — one `LlmStep.ensure` outside any completion transaction,
  its step input carrying the pinned `prompt_ref`, the request persisted before any POST; A0's outcome mappings verbatim
  (`LlmWait → WaitExternal`, `LlmDeferred → Deferred`, `LlmBlocked → Failed("LLM_BLOCKED")`, `LlmLeaseLost → no finish`).
  **Phase 2** — the D5 completion transaction in the pinned v1.4 order (the note's §9 row): `#2a` the scope track FOR
  UPDATE → the fence → `#4` `seasons` FOR UPDATE (this completion may advance planning or open a gate) → `#5` its own job
  row via `finish_in` → the documents → the join read → the continuation `enqueue` → the L2 outbox leaf last.
- **The deterministic season rules (§6.2)** — `S/story_v3/season_rules.py`, pure, over the scope's current documents:
  the impossible wardrobe day (within a scene only through a `WARDROBE_CHANGE` effect; across a scene break always
  allowed, subject to the story-day rule against the wardrobe history — C-M19, both halves); debts matched by stable
  `debt_id` through `PAYOFF_SETTLEMENT` effects; an unknown `debt_id` CRITICAL (PB5-5) — also through B1's
  `validate_v3_season_story_ledger`; the seam thread `status` **derived** from settlement effects (never a stored label
  — a thread whose stored label disagrees with its derivable status is itself a CRITICAL, C-M9/PB-12); a thread
  `RESOLVED` in the finale CRITICAL; the episode count against the LOCK authority; an escalation step that regresses
  MAJOR; **every pack re-checked against §6.1 by calling B4's `episode_critic`** (imported, with an optional effective-tier
  mapping so a newly promoted character is subject to the psychology rule — an additive, defaulted parameter on B4's
  function; a listed row). Findings carry severity, a rule id, the target and evidence in a deterministic order — the
  shape of `CriticFindingV3`.
- **Closure revalidation (§5.5)** — `revalidate_forward(...)` in the same module, pure: from the earliest regenerated
  episode, re-run the continuity-dependent §6.1 rules of each stored later pack against the **new** continuity of its
  predecessor; a pack that no longer satisfies its input is an **invalid dependent** — a CRITICAL `continuity-dependent`
  naming the episode. A bible-section or seam Revise runs the same function and invalidates nothing by itself
  (C-M18): non-invalidated packs survive.
- **The repair policy (C-M2, PB-4).** At most 2 automatic rounds, each at most 6 episodes. **OR-4's fallback:** the
  automatic round's authorized set is the cap-bounded range from the earliest named episode, `e..min(e+5, N)`, persisted
  (in the job rows, fact 2) before any re-plan. **That persisted range is a ceiling, not the required set.** B4's join,
  as briefed, treats every episode of the round's set as a required member and enqueues the lowest outstanding one — left
  alone it would re-plan a survivor. B5's ONE join (below) therefore owns the stopping decision for an `automatic` round:
  at each member's completion, under the held scope lock, it runs closure revalidation on the next eligible episode and
  treats it as required **only if it is an invalidated dependent**; the chain advances while that holds and
  stops at the first survivor, the finale or the cap, and **the stopping decision and any over-cap impact preview are
  persisted with that completion** (OR-2's mechanism — the completing job's typed result and the terminal critic's
  carrier). The seventh would-be member is recorded as a CRITICAL with the
  impact preview, and the flow continues to finalization. A `human-revise` round regenerates exactly the noted units and
  only reports invalid dependents. While a repair round runs the read model shows the blast radius (re-planning now vs
  deferred). **Invalid LLM output is a content attempt, never a repair round**: 1 initial + 2 repair = 3 content attempts
  (C-N9), then `Failed → BLOCKED (failed)`.
- **The demand list (phase-B §4.3; the note's §2.2)** — `S/story_v3/demand_list.py`, `derive_demand_list(...)`, pure,
  derived only after the post-promotion re-validation. One `LogicalDemand` per item; every id minted through
  `S/story_v3/demands.py` (the one minter — a seed's id and a pack's id for one outfit are equal). The seven kinds and
  logical keys are §4.3's table. Enforced at derivation: the two-way reference completeness (every pack reference resolves
  to a demand, every demand is used at least once — AT-4); **the promotion merge** (a promoted role's `EXTRAS_ROLE`
  demand becomes one `CHARACTER` demand with `merged_from_role_key`, the role's usage and lineage; no second identity
  demand — C-M7); one neutral voice demand per speaker; identity coverage for `PRINCIPAL`/`SUPPORTING` or any
  `RECOGNISABLE` framing (V3R-4); the proof-prop flag on a prop a beat depends on (C-N2); **(OB-4)** one `LOCATION` demand
  per `location_key` listing its light states, and a scene's `{demand_id, light_state}` reference naming a listed light
  state — the two-way check is per (demand, light state). The counts by kind and tier are the read model's (B6's screen);
  the cost forecast and the image-volume projection are C's and read `NOT_AVAILABLE`.
- **The binding and finalization** — `S/story_v3/finalization.py`. `build_binding(...)` writes `StoryLockBindingV3` at
  `story-lock:<scope>:<content_revision>` (B1 §2.1; OQ-7): every member as its identity triple in the note's §2.1 order
  — the bible; the packs ascending; one continuity triple per pack, **verified** through B1's `verify_binding_continuity`
  (PB-9: a mismatch refuses finalization); the demand list; the seam; **the tier table as the derived canonical
  `[character_key, tier]` over the effective profiles (B3's `effective_tier_table`), sorted by key**; the promoted
  profiles; the critic reports (episodes ascending, then the season). `binding_sha256` — a separate, explicitly typed
  value in B5's code, never a field B5 adds to B1's record — is the sha256 of the canonical-JSON member preimage with a
  leading `"planning_scope_id"`; the record's own `content_sha256` stays B1's whole-record seal. `finalize(...)` — inline
  in the completing handler's transaction, deterministic, no external call: (1) re-run the deterministic checks against
  the **effective** profiles and tiers (PB-13), and **finalize against those post-promotion checks**: persist any changed
  findings in a **new version of the season report** (`critic:<scope>:season`) in the finalization transaction, carrying
  forward the LLM findings, the closure (`continuity-dependent`) findings and the over-cap impact-preview CRITICAL that
  still apply, and **bind that report** —
  so what Tab 3 shows and what Approve's blocker (a) re-reads are the post-promotion findings, never the pre-promotion
  report (a finding first discovered after promotion must not vanish from the binding, the screen and the Approve check);
  (2) derive the demand list; (3) write the demand list and the binding;
  (4) **on the scope's initial finalization only** — no `story-lock` document exists and the track reads `BIBLE` —
  `advance_planning(BIBLE → PLANNED)` (PB-3); a re-finalization after a Revise retains `PLANNED` and advances nothing
  whatever the track reads (B3's finding 4, on B5's surface); (5) `open_gate(STORY_LOCK, season, binding_sha256 = the
  binding's)` — stamped with the final revisions because the advance ran first (fact 16). If CRITICAL findings remain the
  gate **still opens**; Approve's callback refuses. A binding whose derivation or continuity verification failed never
  finalizes — the completion fails loudly and nothing is written.
- **The promotion caller and the promote join** (phase-B §7.1). When the critic round ends with no repair to start, the
  critic's completion builds the promotion plan over the current packs and the already-promoted keys (B3's
  `build_promotion_plan`, `effective_tier_table`, `read_promoted_profiles`) and enqueues **one `story_v3.promote_profile`
  job per entry** — B3's reference shape (`b3_support.enqueue_profile :936`): `track="planning"`, the held row's content
  revision, `round` = the current bible's producing round, **resolved through its durable provenance**: a version that a
  SUCCEEDED `story_v3.bible` job names (`Succeeded.result.version`, `bible.py:776-780` — B3 note §4.5) takes that job's
  round; a **tier-only** bible version — one a `TIER`-targeted Revise wrote for an embedded character, which no bible job
  names (P10) — **inherits the producing round of its predecessor, and the decision transaction records that
  association** (pin the record's locus in the note: no new table and no record-model field — an additive optional
  step-input carrier or the decision's own durable rows; if neither can carry it, stop with NEEDS RULING). Looking only
  for a job that names the current version would leave that mixed Revise at a named error here, with STORY LOCK never
  reopened. A round read from a job that names another version, or a version with no producing round at all, is a named
  error, never a guess. Then the scope's current
  generation round, the scope's real intake ref, `character_key` (keyword-only), the pin
  `prompts_b3.promoted_profile_prompt_ref(tx)`, `logical_work_id = profile:<scope>:<key>`, the semantic key
  `story_v3_semantic_key("story_v3.promote_profile", …, character_key=key)` — and **`causation_id = the critic job's
  id`**: the round's identity, the same cause rule B4's plan rounds follow. **The join**, at B3's named seam point
  (`promote_profile.py:456-458`, after the read-back, before the fault hook): the members are the `story_v3.promote_profile`
  jobs sharing the completing job's `causation_id`, grouped by `logical_work_id` — any SUCCEEDED → done; else any FAILED or
  CANCELLED → blocked (finalize nothing); else any live → pending (finalize nothing); every member done → **finalization
  inline**. A profile job whose cause is not a season-critic job belongs to no B5 round: it completes as B3 built it and
  finalizes nothing (the result names the reason) — fail closed, as B4's carrier-less round does, which keeps B3's own
  profile tests green unedited. When the plan is empty the season critic's completion finalizes inline itself.
- **The commit-boundary crash cases (PB5-2)** — B3's honest probe: `fault="before-commit"` raises B2's `FaultInjected`
  as the last statement inside the transaction block (test-only) — on the season critic's completion and on the profile
  completion **after** the join (B5 moves B3's hook below its join). The LLM results are persisted and settled before the
  fault; recovery replays them with no second model call.
- **The STORY LOCK handler** — `S/story_v3/story_lock.py`, `StoryLockHandler(tracks, jobs, store, …)`: A1's protocol
  exactly, B2's `SeasonConceptLockHandler` as the model. **`binding()` refuses a non-null `extension_id`, with a named
  refusal, before resolving any season document**: A1's resolver accepts an extension-scoped activation and calls the same
  registered handler with it (`resolve_binding` — the scope check `v3_gates.py:98`, the call `:133`), and this handler is
  the season branch only (OB-12 — the extension branch is B7's), so it must never bind season documents for an extension
  scope. `binding()` recomputes the §2.1 hash from current content and
  returns the units (one `EPISODE_PLAN` per pack record id, one `BIBLE_SECTION` per free-text section present in the
  current bible, the `SEAM`, one `TIER` per effective-table key — ids by `v3_story_record_id`, fact 4). `conditions()`
  returns `[]` — the resolver has proved the activation open, and a blocker there would disable Revise and Reject (PB-11).
  - **Approve** — at the start of the callback, inside the same rollback transaction: (a) **no open CRITICAL** (the
    current season critic report re-read under the held locks; an invalid dependent or an impact-previewed CRITICAL
    counts); (b) **the binding is current** (the recomputed `binding_sha256` equals the activation's); (c) **the tier
    revalidation passed** (the binding's tier table is the revalidated one — re-asserted, not re-derived); (d) **the
    STORY LOCK budget attach succeeds** — run, not pre-checked (fact 6). Then, in order: **the bound packs' episode numbers
    are exactly `1..N`**, verified in the callback, and `create_v3_episodes_in(count=N, binding_count=<the size of the
    exact bound pack set>, …)` — two independently derived values, never one variable twice (fact 6; all N
    rows, `episode_tracks`, the A2 §4 attach); one `v3_episode_story_bindings` row per episode — `pack_*` from the bound
    pack, `story_lock_approval_event_id` = this decision, `content_revision` = the new episode track's fence (zero),
    `story_lock_scope_revision` = the deciding transaction's revision `r` = `binding.decision_revision` (PB-10's two
    fences); **the pack is never resealed or modified**; **every new episode is read back through the compatibility
    reader in the same transaction** (`read_episode_story` → a `V3` view); `advance_planning_for_decision(PLANNED →
    STORY_LOCKED)`; **the lock-approval provenance row** (B5R2-4 — the approved `activation_id`, the
    `approval_event_id`, the binding document's `(record_id, version, content_sha256)` and its `binding_sha256`, written
    before the bump); then the CD7 enqueue (P9 — built only after the OR-1 ruling). A1's step 9 closes the transaction
    with the single revision advance
    and the `content_revision` bump.
  - **Revise** — the notes' targets were validated by A1's recorder, which does not require any: a note's empty
    `targets` list is legal (`v3.py:55`). In the callback: **every note carries at least one valid target — a Revise that
    names no target at all, and a Revise with any note that has none, is refused whole** (`SchemaInvalid`, nothing
    commits, the activation stays open). A free-text-only Revise has nothing
    to regenerate and its note would be recorded and dropped (B2's F5); the same holds for the untargeted note of a mixed
    command — one targeted note beside one untargeted note passes the command-wide check, and the untargeted note would
    silently drop out of regeneration. **The requested tier's wire form:** a `TIER` target identifies only the character,
    so **the body of a `TIER`-targeted note is the requested tier as the bare value `PRINCIPAL`, `SUPPORTING` or
    `EXTRA`** (whitespace-trimmed; the `Tier` vocabulary, `v3_story.py:114`); an absent, unknown or conflicting value (two
    `TIER` notes on one key asking different tiers) refuses the whole decision the same way. This encoding is documented
    for B6 ("What B6
    needs from B5"). Then: **a `TIER` target applies its update
    synchronously through `apply_tier_update` (below)**; **the asynchronous members are chained serially** — the scoped
    `story_v3.bible` job first when a `BIBLE_SECTION` or the `SEAM` is targeted, then the noted packs in ascending episode
    order (order is the continuity mechanism, phase-B §16) — and **the decision transaction enqueues only the round's
    first member**, with `causation_id = approval_event_id`; each member's completion enqueues the next through the ONE
    join (below), and the last member's completion enqueues the `human-revise` season-critic round. A tier-only Revise
    enqueues that critic job directly in the decision transaction (B5R2-5). The successor activation opens at the later
    finalization, after the decision commits. "In-flight regeneration" (a live member of an earlier round) refuses.
  - **Reject** — nothing beyond A1's row: no episode-creation authority, planning stays `PLANNED`, the scope revision
    advances once, the season is never cancelled.
- **The ONE join.** B4 builds the plan-round member ledger and the terminal continuation (the note's §1 v0.5 paragraph).
  Its rule as briefed: per episode of the round's set, every member done → the terminal continuation; otherwise enqueue
  the lowest member not yet enqueued (B4's brief, "The rule"). B5 **extends that one function additively** (listed rows
  in B4's `plan_episode.py`) — never a second join — in three ways: (a) a
  round's members may include the scope's `story_v3.bible` job (`bible:<scope>`, always the round's first member when
  present) beside the `plan:<scope>:<n>` members; (b) **the automatic-repair stopping decision** — for an `automatic`
  round the persisted authorized range is a **ceiling**: under the held scope lock the join runs closure revalidation
  (`revalidate_forward`) on the next eligible episode and decides **whether it is required** — it is, only as an
  invalidated dependent — so a survivor ends the chain with exactly one critic continuation; **failed and cancelled
  required members block the join** (they never satisfy it); for the initial round and a `human-revise` round every
  member of the set is required, as B4 built it; (c)
  the terminal continuation is B5's `enqueue_season_critic_round(…)`:
  `logical_work_id = season-critic:<scope>`, the semantic key at the **next** critic round (B4's resolver, replaced only
  if the note says so), the round's origin and authorized set on the carrier, the critic's pin, `causation_id = the
  round's cause`. The round's identity is the cause (a Revise's approval event; a season-critic job for an automatic
  repair; B3's bible job for the initial round).
- **The Revise-round producers (P11).** `PlanEpisodeStepInput` and `BibleStepInput` gain the same additive optional
  carrier fields: `revision_approval_event_id` (the notes' approval event) and, on the bible input only, B4's pair
  (`repair_origin`, `authorized_episode_numbers`) so the bible job can carry the round to the join. A later-round
  `plan_episode` job **renders the notes whose targets name its episode** into the architect prompt (OR-5's fallback: B4's
  previous-findings block, as value lines); the scoped bible round **is NEEDS RULING while OR-3 is open** — built only
  after the ruling, with the prompt the ruling authorizes (option A: the revision prompt): a `story_v3.bible` job at round
  k+1 whose generation call is that prompt, merged into the current bible (noted bodies replaced, the path set and
  Joey order unchanged, the seam replaced when targeted, everything else carried byte-identical), then B3's two critics
  unchanged, then `complete_bible`'s extended round > 1 branch: documents written, no advance, **the join**. A job that
  carries no revision carrier keeps today's behaviour exactly (documents, nothing else) — B3's `:933` test stays green
  unedited.
- **Tier revalidation (C-M3, PB-5; OB-13)** — `apply_tier_update(tx, scope, character_key, tier, …)` in
  `S/story_v3/tiers.py`, beside B3's promotion functions: **one** internal operation with **one** pilot entry, the
  `TIER`-targeted STORY LOCK Revise. Under the decision context it applies its update synchronously and **persists only**
  — no fence bump, no supersede, no successor open (the activation the decision closed is already closed at A1's step 7,
  and no post-advance callback exists). Defaults, each recorded in the note: the override's persistence locus is a **new
  version of the document that already carries the key's tier** — the bible (that character's `tier`) for a bible
    character, the standalone `CharacterProfile` for a promoted one (**a tier-only bible version inherits the producing
    round of its predecessor, and the decision transaction records that association** — "The promotion caller and the
    promote join"); an unpromoted extras role is refused with a named
    reason (it becomes a character through promotion, C-M12); the update re-runs the promotion validation, the demand
    derivation's requirements and the season critic's deterministic checks **before** anything is written, and **a demotion
    that would leave a speaker without a voice demand or a recognisable character without an identity demand is refused
    and the whole decision rolls back** (V3R-4). The successor activation opens at the finalization after the round.
- **`reopen_v3_gate` at the STORY LOCK gate (PB-14)** — B2's command, made gate-aware (fact 10): guard (a) admits
  `STORY_LOCK` **only when the composition registers a handler for it** (guard (g) already asks the registry); guard (d)
  requires `PLANNED` at STORY LOCK; guard (e) refuses while any `story_v3.plan_episode`, `story_v3.bible`,
  `story_v3.season_critic` or `story_v3.promote_profile` job of the scope is live; the effect asks the registry for the
  gate's handler and opens a fresh activation over its recomputed binding. Owner scope: the plain-read owner probe moves
  **above** the track lock, as A1's `decide` orders it — a foreign season answers `404` and takes no track lock. The
  extension-scope entry is B7's.
- **The Tab 3 read model (for B6)** — "What B6 needs from B5" below. **B5 builds no template, no script, no page.**
- **Composition (where B5 has shipped).** `build_handlers` registers `story_v3.season_critic` over the composed
  `story_step`; `world.runtime`'s `v3_job_types` declares it; `register_b5_prompts(db)`, the critic's replacement binding
  and the `StoryLockHandler` (in the same production registry B2's LOCK handler lives in, at each of the three
  `build_b2_gate_registry` call sites) run at build; B2's, B3's and B4's composition pins hold. **B5 adds exactly one
  route** (the read model) and one command surface (the reopen at a second gate).
- B5 is **not**: anything in "Not in B5" below.

## Packages (one commit each on the build branch; never amend)

Test files are named here; any split or rename is a recorded deviation pinned in the note first. **Targeted tests
only while working; the full suites run ONCE, at the end** ("Test rules"). Tests first: each package records its red
lines on a scratch branch before its implementation commit.

- **P1: migration 0084 (B-6) — the lock-approval provenance table.** `M/0084_v3_lock_approval_provenance.sql` with the
  note's §2.1 DDL in **0083's as-shipped shape** (header comment naming the package and purpose; `CREATE TABLE` with its
  CHECKs; `v3_lock_approval_provenance_append_only BEFORE UPDATE OR DELETE … md_forbid_mutation()`; the DO loop's TRUNCATE
  refusal and `md_forbid_non_integer_numbers`). `X/integration/persistence/test_migrations.py`: `EXPECTED_TABLES` gains the
  table (`# B5 (0084)`); **every applied-version site gains `"0084"`** — the nine lists (`:218`, `:313`, `:396`, `:557`,
  `:732`, `:928`, `:1140`, `:1328`, `:1597`), the head asserts (`:1755`, `:1884`, `:2101`), the checksum filters (`:2115`,
  `:2301`) and B1's populated-upgrade head assert (`:2287`) — fifteen sites, plus `test_season_owner_migration.py:134` and
  `test_t045_finality_migration.py:99`, `:347` (B1's "T045 lesson" applied forward); a new `# --- B5 (0084)` section:
  `test_b5_populated_v1_v2_upgrade_through_0084` — **run the populated upgrade from an already populated 0083 database**,
  B1's recipe (`test_b1_populated_v1_v2_upgrade_through_b1`, `:2205`): seed the V1+V2 rows as B1's case does, migrate to
  `0083`, snapshot **every pre-existing table's rows** and the `schema_migrations` checksums, migrate to head and
  **assert that only 0084 applies** (`migrate(dsn) == ["0084"]`), then **compare all pre-existing rows and the 0001–0083
  checksums** — byte-identical, no row deleted or rewritten; every V1/V2 record still validates under its own schema and
  its recomputed hash is byte-identical; the table is present and guarded — and
  `test_b5_lock_approval_provenance_ddl_guards` (direct SQL: the positive insert; **the catalog facts — `version` is an
  `integer` column and the integer-number trigger exists and is enabled**; the version floor, `version < 1`, refused; a
  malformed `content_sha256` or `binding_sha256` refused; each FK to a missing parent refused; a second row for
  one `activation_id` refused; the prohibited mutations — UPDATE, DELETE and TRUNCATE — each refused. **No
  fractional-`version` case:** a fractional numeric SQL value is coerced to `integer` before the row trigger sees it, so
  migration 0083's trigger pattern cannot prove that refusal; the column type is the guarantee and the catalog check
  proves the type). `test_schema_catalog.py` **discovers the public tables from the catalog itself** (`_catalog`,
  `test_schema_catalog.py:22-27`), independently of `EXPECTED_TABLES`: it covers the new table and verifies its guards
  on its own, with no edit; `EXPECTED_TABLES` is the migration tests' list, and the table is added to it for them. **No
  contract
  change**: `make contracts-check` stays 146 / 118 / 190. **You run `tests/integration/persistence` yourself in the
  end-of-build sweep** (fact 23); the chain's verify runs it again. Re-run: the whole `tests/integration/persistence` directory.
- **P2: the prompts, the pin, the mocks, the dispatch and the registration.** `SeasonCriticStepInput.prompt_ref` (optional);
  the pin stamped at B4's terminal-continuation site; `S/story_v3/prompts_b5.py` — **the season critic prompt is built in
  this package** (its render, schema text, pin resolver and `register_b5_prompts`) — called from **all three
  compositions** (enumerate the `register_b3_prompts` call sites by grep at your base — L17, L23); `mock_season_critic_output`
  with its `_DISPATCH` entry. **The scoped bible and seam prompt path — the revision prompt, its pin resolver, its mock
  (`mock_bible_revision_output`) and its `_DISPATCH` entry — is NEEDS RULING while OR-3 is open: P2 ships without it.**
  After the ruling, implement the authorized prompt, register it, add its mock and dispatch entry, and test its pin under
  OB-3 **without editing an existing registered prompt version**. Tests: new `X/integration/v3/test_v3_season_critic_prompts.py`
  — registration idempotent (`owner_package='B5'`, called twice without conflict); the critic render's OB-3 byte-for-byte
  oracle; the delimited untrusted framing (a marker string or an instruction-like sentence in an input reaches the model
  verbatim and forges no line); one-pass substitution; the critic's mock output satisfies its frozen schema; the dispatch
  answers the critic kind and an echoed marker never changes it; **the critic prompt carries every episode's outline and
  never a version, a
  hash or a record id** (fact 18; its size under the bound the note pins); the pin on B4's continuation (B4's "no pin" pin
  flips — a listed row); a step input without a pin still validates; a world built from nothing resolves the critic's pin in
  each composition. *(After the OR-3 ruling, in the same file: the revision prompt's OB-3 oracle, delimited framing and
  one-pass substitution; its mock satisfies its frozen schema and the dispatch answers its kind; it carries exactly the
  noted sections and the notes; a world built from nothing resolves its pin in each composition.)* Re-run: B4's
  `test_v3_episode_prompts.py`, `test_v3_bible_prompts.py`, `test_v3_llm_prompts.py`,
  `X/unit/pipeline/test_pipeline_world.py`, `test_production_composition.py`. **No B-T clause — the base they are proved
  on. Lessons L1, L2, L7, L8, L9, L13, L16, L17, L23.**
- **P3: the deterministic season rules and closure revalidation (pure).** `S/story_v3/season_rules.py`. Tests: new
  `X/integration/v3/test_v3_season_rules.py` over model-VALID packs, each injected defect flipping the verdict and each twin
  passing: a clean season; a premature secret; **an impossible wardrobe day, both halves** — an outfit change within a
  scene with no `WARDROBE_CHANGE` effect (and its control with the effect), and across a scene break on one story day
  against the wardrobe history (and its control); **a seam thread `RESOLVED` in the finale through typed-effect derivation**
  — a `PAYOFF_SETTLEMENT` resolving its last debt (and its control with a debt still open), and a thread whose stored
  `status` disagrees with its derivable one (the label is ignored both ways); an unpaid debt at the finale; a
  `PAYOFF_SETTLEMENT` naming an unknown `debt_id`; the episode count against the LOCK authority (a missing pack); an
  escalation step regressing (MAJOR); **the §6.1 re-check through B4's critic with the effective tiers** — a newly promoted
  speaker with no psychology entry is caught **here** (PB-13; it is **first reported during finalization** — P5);
  **the four model-refused defects** (>2 speakers in a beat, >5 in an episode, a 4th distinct `location_key`, an
  out-of-enum emotion): each fires in the **pure critic** on a `model_construct`ed pack — the only use of
  `model_construct`, B3's precedent narrowed — **and** each one's raw candidate output is refused **by name at B4's
  validated planning boundary, with no new pack row** (fact 3; the shared store is unchanged and is no oracle); a recap
  naming a beat absent from episode n−1
  fires in the re-check (OB-17); deterministic order; **`revalidate_forward`** flags exactly the later packs that fail
  against the new continuity and no other; **the repair membership** (OR-4's fallback, pure half): the cap-bounded range
  — the **ceiling** — and, given `revalidate_forward`'s verdict on the next eligible episode, whether that episode is
  **required** (it is, only as an invalidated dependent); the stop at a survivor, the finale or the cap; the seventh → the
  impact preview. Re-run: B4's
  `test_v3_episode_critic.py`. **B-T7 c, d, e (the rule), f; B-T8 e (the rule); lessons L8, L14, L25.**
- **P4: the demand list.** `S/story_v3/demand_list.py`. Tests: new `X/integration/v3/test_v3_demand_list.py` —
  completeness both ways (every character, outfit, appearance state, prop + state, location + light state under its
  location demand, extras role and voice with its emotions used by any scene is listed with exactly its episodes and
  scenes; an unresolved reference and an unused demand are each a named error); every id equals the minter's and is stable
  across a derivation that keeps the item (a re-plan of one episode leaves every other id byte-identical); **the promotion
  merge** (a promoted role's `EXTRAS_ROLE` demand becomes one `CHARACTER` demand with lineage and the role's usage; pack
  references to the role resolve to it; no duplicate identity demand); one voice demand per speaker with the emotions its
  lines use; identity coverage; the proof-prop flag; **OB-4's per-(demand, light state) check** (a scene naming an unlisted
  light state is a named error); a colliding key is a named error before the model's. Re-run: `test_v3_tiers.py`. **B-T8 a,
  b, d (the pure half); lessons L14, L25.**
- **P5: the binding, finalization and the provenance resolver.** `S/story_v3/finalization.py`;
  `AVAILABLE_PLANNING_EDGES` gains `"BIBLE": "PLANNED"` (the one `S/core/` edit, OB-7). Tests: new
  `X/integration/v3/test_v3_story_lock_binding.py` — the members in the note's §2.1 order; `binding_sha256` is sensitive to
  each member and to nothing else (mutation sensitivity; the same members derived twice give the same hash); the continuity
  verification refuses a mismatch (PB-9); the tier table is the derived projection (one entry per key; a promoted role reads
  its profile's tier); the key `story-lock:<scope>:<content_revision>` and the version advancing on re-finalization under an
  unchanged `content_revision`; **finalization, initial**: `demands` v1 and `story-lock` v1 written, `BIBLE → PLANNED`
  exactly once, one STORY LOCK activation stamped with the post-transition revisions, one `gate.opened`; **re-**: new
  versions, `PLANNED` retained whatever the track reads, no repeated edge, a fresh activation; **L26's matrix** (a
  later-round completion on a still-`BIBLE` track finalizes; an initial finalization on a scope that already has a
  `story-lock` document never advances; a track that reads neither fails loudly); **finalization persists the
  post-promotion findings**: a finding that changes under the effective profiles and tiers is written in a **new season
  report version** (`critic:<scope>:season`) **in the finalization transaction**, and **that report is the bound one** (the
  binding's `critic_reports` names it, not the pre-promotion version), while the LLM findings, the closure findings and
  the over-cap impact-preview CRITICAL that still apply are carried forward (an impact preview must survive to the bound
  report — Approve's blocker (a) counts it) — **missing psychology for a newly promoted speaker is first reported during
  finalization**, not by the pre-promotion critic pass (B-T8 e); a derivation failure writes nothing and
  opens nothing; CRITICAL findings do not stop the gate opening; **the resolver** (`resolve_approved_story_lock`): after an
  Approve it returns the exact document triple and `binding_sha256` of the approved binding — including after several
  same-fence binding versions (a tier-only Revise between finalizations, then Approve on the successor activation) — and it
  never builds the address from the track's current `content_revision`; the A1V10 pins flip (listed rows). Re-run:
  `test_commands.py`, `test_gate_rules.py`, `test_story_v3_store.py`, `test_v3_tiers.py`. **B-T8 e (the wiring); B-T9 d's
  counterpart (the approved binding's address survives the bump); lessons L20, L26.**
- **P6: the `story_v3.season_critic` handler — phase 1, phase 2, the content-attempt ladder.** Tests: new
  `X/integration/v3/test_story_v3_season_critic.py` — the happy path (one season `CriticReportV3` at
  `critic:<scope>:season`; `COMPLETED_IN_TX` so the runtime never finishes the job again); **the B5-5 boundary**: a wait,
  a defer and a lease loss during phase 1 leave **no completion-transaction write** (no findings version, no
  `track.advanced`, no `gate.opened`, no enqueue), and phase 2 runs only on a valid completion; an invalid critic output is
  a new `logical_call_id` and **never a repair round** (the episode-repair budget untouched); three invalid attempts →
  FAILED, `BLOCKED (failed)` through `planning_waits`, nothing written; an LLM finding naming an unknown target is an
  invalid attempt; `QUOTA_5H` → the job parked, `WAITING_QUOTA` with `retry_at`; a provider refusal → `WAITING_PROVIDER`; the
  stale-fence refusal (nothing written, no continuation); the name-lock loss; the missing-pin and tampered-pin refusals and
  the pinned-version render; **the in-flight call settled before the fence refuses** (L12); a mid-call crash resumed by
  `logical_call_id` with one `accept`; a replayed completion never rewrites the findings version; **the crash case with
  settled-output replay** (L10); the operator's Retry through `retry_failed` — a fresh generation identity, an unchanged
  `logical_work_id`, `replaces_job_id`, the preserved `causation_id`, the same pin, and **the repair counters unchanged**;
  both compositions that bind story factories bind the critic's; the OB-3 oracle over every frozen call (autouse). Plus
  `test_lock_order.py` extended with the critic completion chain's conformance (no LO-1/LO-5 event, its negative control).
  Re-run: `test_completion_seam.py`, `test_story_v3_bible.py`, `test_runtime_lanes.py`, `X/unit/pipeline/`,
  `X/unit/workers/`, `X/unit/llm/`. **B-T7 (the B5-5 boundary); B-T6 a–e, h, l, m on B5's call; lessons L2–L12, L14, L16,
  L21, L24.**
- **P7: the continuation joins — the promotion caller, the promote fan-in, the automatic repair chain.** Edits: B3's
  `complete_promoted_profile` (the `#4` predicate, the join, the finalization call, the fault hook moved below the join);
  the critic's completion (the repair decision, the promotion caller, the terminal continuation); B4's join (the additive
  generalization — the bible member; **the automatic-repair stopping decision**; B5's terminal continuation). Tests: new
  `X/integration/v3/test_v3_season_join.py` —
  **one promotion → exactly one `promote_profile` job** (pinned, its work id, the critic job as its cause), and a
  re-finalization enqueues no second for a role already promoted (B-T8 c); **two concurrent last-promote completions →
  exactly one finalization** (one `story-lock` v1, one `demands` v1, one `gate.opened`, one activation) (B-T6 i); **death at
  the commit boundary after the join → recovery re-evaluates over persisted members and finalizes exactly once** (B-T6 j); a
  failed, or a stale-cancelled, profile sibling never satisfies the join, and the failed one's Retry completing → exactly
  one finalization (B-T6 k); a profile job with no B5 cause finalizes nothing and says why; a profile completion that is
  not the last member takes no `seasons` row and one that may finalize takes it (`test_lock_order.py:3312` re-pinned);
  **the promotion caller resolves the current bible's producing round through provenance** — a bible version a
  SUCCEEDED `story_v3.bible` job names takes that job's round, and a scenario-built later bible version that no bible job
  names inherits its predecessor's ("The promotion caller and the promote join"; the decision-recorded association is
  exercised end to end by P10's mixed embedded-tier round);
  **the automatic repair chain — B5's extension of B4's single join ("The ONE join", (b))**: the persisted authorized
  range is a **ceiling**; a finding naming episode *e* re-plans *e*, then each invalidated dependent in order — **at each
  member's completion the join, under the held scope lock, runs closure revalidation and decides whether the next eligible
  episode is required** — and
  the last member enqueues exactly one `story_v3.season_critic` at the next round with `repair_origin="automatic"` and the
  persisted set; **a survivor ends the chain with exactly one critic continuation** — the episode after it is never
  enqueued, though it lies inside the persisted range; **six affected episodes re-plan; seven → six re-plan and the seventh
  is previewed with a CRITICAL that remains previewed, blocks Approve and is never enqueued** (B-T7 e); **the stopping
  decision and any over-cap impact preview are persisted with the completing member's completion**; a `human-revise` round
  never expands; **failed and cancelled required members block the join** — a FAILED re-plan blocks the
  round and its Retry resumes it from that member, the counters unchanged; a CANCELLED re-plan blocks it too, and **Retry is
  exercised for the FAILED member only** (a job cancelled for stale content has no Retry path); two concurrent completions
  of the last two
  members → exactly one critic job; a completed pack is never re-planned by replay; the blast radius is on the read model
  while a round runs. Plus `test_lock_order.py` extended with the finalizing profile chain's conformance. Re-run:
  `test_story_v3_season_critic.py`, `test_story_v3_promote_profile.py`, `test_b3_end_to_end.py`,
  `test_completion_seam.py`, B4's `test_v3_episode_join.py`, `test_story_v3_plan_episode.py`. **B-T7 e; B-T8 c and the join
  clauses; B-T6 i, j, k, m on B5's joins; lessons L3, L10, L20, L21, L26.**
- **P8: the STORY LOCK handler — Approve, Reject, `reopen_v3_gate` at STORY LOCK, registration.** Tests: new
  `X/integration/v3/test_v3_story_lock_decisions.py`, every decision through the **real decision transaction**
  (`world.v3_decision.decide` or the staging app's route). **Approve**: all N episode rows + `episode_tracks` + the child
  `budget_accounts` + one binding row per episode in one transaction; `PLANNED → STORY_LOCKED`; `revision` +1 and
  `content_revision` +1, exactly; the episodes carry the activation's `binding_sha256`; the binding rows' two fences
  (`content_revision` 0, `story_lock_scope_revision` = r); **the approved pack byte-unchanged** and **every new episode
  reads as a `V3` view through the compatibility reader inside the same transaction** (PB-10); the provenance row with the
  exact document triple; **`count` and `binding_count` reach `create_v3_episodes_in` as two independently derived values**
  (fact 6). **S1 — all-or-nothing**: the fault points "after the `episodes` INSERTs", "after the budget
  attach" and "after the `v3_episode_story_bindings` INSERTs" each roll back with the counts of `episodes`,
  `episode_tracks`, child `budget_accounts`, `v3_episode_story_bindings` and `jobs` unchanged, **the approvals unchanged
  (`approval_events`, `season_revision_notes`), the activation events unchanged (`gate_activation_events`) and the
  lock-approval provenance table unchanged**, the activation still OPEN and
  both revisions unchanged; a refused budget attach (the committed-setup bound) rolls the
  whole decision back with nothing written; **a count-vs-binding mismatch is exercised through the real decision service**:
  a scope whose bound pack set's episode numbers are not exactly `1..N` (default: a scenario-built extra pack version saved
  through the store behind a clean stored critic report, so no earlier blocker fires) is refused at the callback's own
  check — no approval, no episode, no binding row, no job, the activation still OPEN.
  **S2 — idempotent**: the same command replayed returns the stored response and
  writes nothing — **a repeated Revise with the same idempotency key included**; the same key with different parameters →
  `IdempotencyConflict`; a second Approve with a new key →
  `GateNotReady` (the activation is closed); two concurrent Approves → exactly one records. **S4 — stale refusal**: a
  command prepared at an older `revision`, an older `content_revision` or an older binding → `StaleRevision`; on a closed or
  changed activation → `GateNotReady`; nothing written in each case. **S3 — the PB-11 split**: with an open CRITICAL
  (deterministic, `continuity-dependent`, or an impact preview — **including a CRITICAL first reported by finalization's
  post-promotion re-validation, B-T8 e**) Approve is refused with the blockers named while **Revise
  and Reject both succeed on the same activation**; a binding that is not current → refused; a failed tier revalidation →
  refused. **Every note carries a target**: through the real decision route, a Revise mixing one targeted note and one
  untargeted note is **refused whole** — nothing commits (no approval, no note, no job), the activation stays open; and a
  `TIER`-targeted Revise whose note body carries no exact tier value, an unknown one, or two conflicting values for one
  key is refused the same way (P10 submits the valid form). **The extension scope is refused**: in an offline fixture with
  a valid extension-scoped activation, the real decision service refuses it **without recording a decision or writing
  episodes, bindings or jobs** — `binding()` refuses the non-null `extension_id` before resolving any season document.
  A foreign owner → `404`, nothing written. `CAST_LOCK` still answers `NOT_AVAILABLE` and no CAST activation is
  ever opened. **Reject**: planning stays `PLANNED`, no episode row, one `track.advanced`, the season not cancelled, the
  activation closed. **Reopen**: Reject → `reopen_v3_gate(STORY_LOCK)` → a fresh activation over the recomputed binding with
  every prior decision preserved (`202 REOPENED`); refused after an Approve, during a live Revise regeneration, at a stale
  `expected_revision`, when an activation is already open, when the scope was not rejected as its latest decision, at a
  wrong planning state, and `NOT_AVAILABLE` in a composition without the handler (the flipped B2 pin). **S5 — owner scope**:
  a second owner's reopen answers `404` and takes no track lock; the same owner's succeeds. Plus `test_lock_order.py`
  extended with the Approve chain's conformance (no LO-1/LO-5 event; W3's own-row `episode_tracks` inserts; its negative
  control). `X/integration/v3/test_v3_reopen_gate.py` extended with the STORY LOCK cases. Re-run:
  `test_story_lock_attach.py`, `test_decision.py`, `test_v3_lock_decisions.py`, `test_v3_reopen_gate.py`,
  `test_gate_rules.py`, `test_commands.py`, `test_episode_story_reader.py`, `test_handler_availability.py`,
  `test_budget_hierarchy.py`, `test_cost_ledger.py`, `test_b2_end_to_end.py`, `test_b3_end_to_end.py`,
  `test_b4_end_to_end.py`. **B-T9 a, b (three points), c, d, g; B-T10 f and g's first two steps; B-T8 e (the Approve
  refusal); B-T6 m; S1–S5; lessons L1, L3, L5, L6, L15, L23.**
- **P9: the CD7 seam (OR-1).** Build per the ruling's status at Step 0. **While OR-1 is open, P9 is NEEDS RULING — build
  nothing of it.** The pre-bump fallback of this brief's first draft (OR-1's option C) inserted the job fenced at the
  pre-Approve value; A1 bumps that fence before commit (`v3_gates.py:479`, `:492`, `:300-301`), so worker admission
  cancels the job before its handler runs — a row-count test passes while STORY LOCK cannot trigger casting after setup
  approval. Record the red tests and the finding in the report and continue with the independent packages. **The ruled
  implementation must preserve OB-8's single in-transaction enqueue and OB-11's fault points**: one `jobs.enqueue` of
  `cast_v3.enter_casting`, inside the Approve
  callback after the bindings write and the provenance row, **when `JOB_SPECS_BY_TYPE` registers the type** — queue
  `production`, track `planning`, `logical_work_id = enter-casting:<scope>`, semantic key
  `enter-casting:<scope>:<content_revision>` (the key and the fence carry the same revision value), its payload built from
  the registered spec's own input model; without C nothing is enqueued and C's own route is
  the trigger. Build exactly what the ruling lists; do not invent rows. *(If it is option A: the one listed `enqueue`
  keyword with A1's and A3's suites re-green. If it is option B: as the ruling lists.)*
  Tests (in `test_v3_story_lock_decisions.py`), with a registered stub (a test-only `JobSpec` and a stub handler,
  registered through `monkeypatch`): **exactly one such job exists after Approve and none after a rolled-back Approve**;
  **the committed job carries the post-Approve fence** — its `expected_content_revision` equals the scope's new
  `content_revision` — **and reaches its handler through normal worker admission** (a claim admits it and the stub
  handler runs; never a row count alone); the fourth fault point, "after the CD7 enqueue", rolls back with the B-T9 counts
  and revisions **and the approvals, activation events and provenance** unchanged and the activation
  OPEN; without the stub no `cast_v3.*` job exists after Approve; the job carries its work id. Re-run:
  `test_v3_story_lock_decisions.py`, `X/unit/workers/`, `test_fence.py` (under
  ruling A). **B-T9 b (the fourth point), c, f — proved only once this package lands; lesson L3.**
- **P10: tier revalidation — `apply_tier_update`, the `TIER`-targeted Revise, the mixed round.** Tests: new
  `X/integration/v3/test_v3_tier_revalidation.py`, through the real decision transaction — **the tier Revise is submitted
  using the documented encoding**: a real JSON `V3DecisionCommand` whose `TIER` note's body is the requested tier as
  the bare value `PRINCIPAL`, `SUPPORTING` or `EXTRA`. A tier-only Revise applies its
  update synchronously in the decision transaction (the new document version is visible after the commit, and the
  transaction itself has **no fence bump, no supersede, no open** — `content_revision` unchanged, no `gate.superseded`, no
  new activation); exactly one `story_v3.season_critic` job with origin `human-revise` and `causation_id` = the approval
  event; the successor activation opens only at the finalization after the round; **closure revalidation is exercised
  through finalization in this tier-only case too — every non-invalidated pack retains its exact identity triple
  `(record_id, version, content_sha256)` across the round** (B-T10 c); **the tier-only bible version's provenance**: the
  embedded-character update writes a new bible version that no `story_v3.bible` job names, and the decision transaction
  records the association to its predecessor's producing round ("The promotion caller and the promote join"); **the
  refused demotion** — one that would
  drop a voice or an identity demand is refused and the decision rolls back (no approval, no note, no new document version,
  no job, the activation still open) — and its control, a demotion that drops neither, succeeds; an unpromoted extras role
  is refused; a key that is both a character and an extras role is refused; **the mixed tier-plus-pack round**: the tier
  update lands synchronously, the pack re-plans asynchronously, and the critic starts **only** at the last member's
  completion — never before; after the round the demand list and the binding carry the new tier, and the read model's tier
  table and demand counts changed; **a mixed embedded-tier and episode Revise that makes a previously unpromoted extras
  role eligible** (its re-planned pack gives the role its first qualifying appearance): the promotion caller resolves the
  current bible's producing round through the tier-only version's provenance, the round enqueues **exactly one** promotion
  and **STORY LOCK reopens** at the round's finalization — no named error, no stalled gate (B-T8 c). Re-run:
  `test_v3_tiers.py`, `test_story_v3_promote_profile.py`,
  `test_v3_demand_list.py`. **B-T10 c (the tier Revise), d, e and the mixed round (B5R2-5); B-T8 c (the provenance case);
  lessons L20, L25.**
- **P11: the Revise-round chain — noted packs, the scoped bible round, the seam; closure revalidation wired.** **While
  OR-3 is open, the scoped bible and seam path is NEEDS RULING and is not built** — the revision call, the scoped
  `story_v3.bible` round, the seam Revise and every case below that needs them: record their red tests and the finding in
  the report and continue with the rest of this package (the noted-pack chain, closure revalidation, the join's bible
  member and the carrier — none depends on the prompt). After the ruling, implement the authorized prompt path and test
  its pin under OB-3 **without editing an existing registered prompt version**. Tests: new
  `X/integration/v3/test_v3_revise_round.py` — **a Revise on episode *k* regenerates only *k*** (exactly one
  `plan_episode(k)` job; no job for any other episode; every other pack's current version unchanged after the round); the
  note reaches *k*'s re-plan prompt (the frozen architect request carries the note body; it never rides another episode's
  prompt); **demand IDs are stable across the command** — after an episode Revise through the decision route, the demand
  list's ids before and after are compared for every retained item and are byte-identical (B-T8 b); a later pack that
  *k*'s new continuity invalidates appears as a CRITICAL `continuity-dependent` naming the
  episode, **is not regenerated**, and blocks Approve until a second Revise targets it ("Revise these too") — after which
  Approve succeeds (B-T10 b); a non-invalidated later pack survives; adjacent noted episodes re-plan in order (the second
  consumes the first's new continuity); the decision enqueues only the round's first member; each member's completion
  enqueues exactly one next member and the last exactly one critic job; a failed member blocks the chain and its Retry
  resumes it; a Revise with no targeted note, and one with an untargeted note beside a targeted one, is refused with
  nothing committed; a later-round job without its revision carrier keeps B3's and B4's
  fail-closed behaviour (B3's `:933` test green unedited). *(After the OR-3 ruling:)* **one bible-section Revise** (one
  scoped `story_v3.bible` job; the noted body replaced; every other section and every structured field byte-identical in
  the new
  bible version; closure revalidation runs; the round ends in one critic job) **and one seam Revise** (the seam
  regenerated the same way; the bible's content unchanged); **the revision call's B-T6 clauses** — scoped-bible replay (a
  crash mid-call resumes by `logical_call_id` with no second model call), invalid output → a new attempt, `QUOTA_5H` →
  `WAITING_QUOTA` with `retry_at`, provider-reason refusals → `WAITING_PROVIDER`, a stale-fence result refused with
  nothing written and no continuation, the frozen request re-rendered byte-for-byte through the OB-3 oracle, and a
  completed scoped-bible job never finished twice. Re-run: `test_story_v3_bible.py`, `test_v3_bible_critic.py`,
  `test_story_v3_season_critic.py`, `test_v3_season_join.py`, B4's `test_story_v3_plan_episode.py`,
  `test_v3_episode_join.py`, `test_v3_episode_prompts.py`. **B-T10 a, b, c (the bible-section and seam halves — after the
  OR-3 ruling); B-T8 b; B-T7 f; B-T6 a–e, h, l on the revision call (after the ruling) and i, j, k on the Revise join;
  lessons L12, L15, L16, L20, L24.**
- **P12: the Tab 3 read model (for B6).** `S/story_v3/story_lock_view.py` and its route ("What B6 needs from B5"). Tests:
  new `X/integration/v3/test_v3_story_lock_view.py` — the route answers for the season's owner and `404` for a stranger;
  at each §10 state the payload says what B6 renders (before planning completes: no activation, the episodes so far with
  their version status; waiting for you: the open activation and the prepared decision fields; during a repair round: the
  blast radius; blocked: an open CRITICAL with `approve_blockers` — **including a CRITICAL first reported by
  finalization's post-promotion re-validation, which the read model shows** (B-T8 e); done: `STORY_LOCKED`); **the
  displayable content §5.3 requires — the bible's sections and each episode's ordered scene outline, each beside its
  version reference**; a golden-shape test pins every
  field (no `None` where a list is meant) so B6 can build against it; **a real JSON Revise assembled from the payload** —
  B6 copies the `decision` block's concurrency fields into a complete `V3DecisionCommand` (`season_id`, `action`,
  `idempotency_key` and the action's notes or `reason`) — and the decision succeeds; `binding_units` contains exactly the
  targets a Revise may name (a note naming anything else is
  refused by A1's recorder), **each `tier` unit beside the three values its note body may carry**; `invalid_dependents`
  names the episodes of "Revise these too"; the demand counts by kind and
  tier equal the demand list's; `cost_forecast` and `image_volume_projection` read `NOT_AVAILABLE`;
  `handler_available` is false in a composition without the handler. Plus the listed rows in `X/unit/api/test_serve_entries.py`.
  Re-run: `test_b3_end_to_end.py`, `test_b4_end_to_end.py`, `X/unit/api/`, `test_v3_story_lock_decisions.py`.
  **Lessons L1, L11; the B6 hand-off.**
- **P13: B-T7..B-T10 end to end + the V1-unchanged sweep.** Tests: new `X/integration/v3/test_b5_end_to_end.py` — intake →
  propose → LOCK Approve → bible → **all 24 episodes** → the season critic → promotion → finalization → `PLANNED` with a
  STORY LOCK activation open, through the staging worker's own two calls (`build_handlers(world)`,
  `world.runtime(handlers)`) with **no scripting**; **all 24 packs fully renderable** (every scene has location + light,
  wardrobe for every visible character, props with holder and state; every line has TH/EN/ZH + emotion + an estimate)
  (B-T7 a); STORY LOCK Approve through the staging **app's own route** → N episode rows and `STORY_LOCKED`; the staging
  app's route set is the B4 head's plus exactly B5's one read route; **the cadence selector never creates V3 episodes**
  (drive the w03 tick on a `STORY_LOCKED` V3 season: exactly N episode rows remain — A6b's guard at
  `scheduling/service.py:689`; find A6b's existing case at your base and add the B-T9 twin if none covers a
  STORY_LOCK-approved V3 season); Reject → reopen → Revise → Approve on a fresh activation with prior decisions preserved
  (B-T10 g, complete); **the production app**: a STORY LOCK Revise through `serve --production`'s composition pins prompts
  that are registered there (B3's recipe: an https `TestClient`, the season's own owner — L28); a worker restart mid-repair
  continues to finalization; `B_T7_CLAUSES` … `B_T10_CLAUSES` and `B_T6_JOIN_CLAUSES` pin the maps in code (every clause has
  a case, every named test exists in its module — **a clause whose package waits on an open ruling (B-T9 f; B-T10 c's
  bible-section and seam halves) is mapped only once that package lands; until then the report names it as waiting, never
  as proved**); the V1-unchanged sweep (the A1/A2/A3/B1/B2/B3/B4 suites re-green; `make
  lint` + `make contracts-check`); the report's clause → test mappings complete. Re-run: the full sweep ("Test rules").
  **B-T7, B-T8, B-T9, B-T10 — every clause named; lessons L1, L2, L18, L23.**

## B-T7..B-T10 clause → package maps (the report restates each with file :: case)

Clause letters below are this brief's labels (the spec writes each row as one cell); the report's maps use them.

### B-T7 (V3-AT-3)

| Clause | Package |
|---|---|
| a. all 24 packs fully renderable (location + light, wardrobe, props with holder and state, TH/EN/ZH + emotion + an estimate) | P13 (on B4's planning); P12 (the per-episode fields B6 renders) |
| b. defects come from fake-LLM scenario scripts or new pack versions, never row edits (C-N17) | P3, P7, P11, P13 — every defect is a scenario-built pack version |
| c. the season critic catches each injected defect — a premature secret; an impossible wardrobe day (both halves, C-M19); >2 speakers in a beat; >5 speakers in an episode; a 4th distinct `location_key` (C-M13c); an out-of-enum emotion (C-M17); an unpaid debt; a seam thread `RESOLVED` in the finale (C-M9); a `PAYOFF_SETTLEMENT` naming an unknown `debt_id` (PB5-5) | P3 (every one; **the four model-refused ones**: the pure critic's rule on a `model_construct`ed record, plus the raw candidate's named refusal at B4's validated planning boundary with no new pack row — fact 3; the shared store is unchanged); P6 (the handler persists the findings through the completion); P7 (a pack-naming finding starts a repair round); P13 |
| d. the wardrobe-day and RESOLVED findings fire through typed-effect derivation, never a pre-labelled status (PB-12) | P3 |
| e. a repair round's membership: six affected episodes re-plan, seven stops with an impact preview (PB-4) | P3 (the rule, under OR-4's status), P7 (the chain — the ONE join's stopping decision: a survivor ends it with exactly one critic continuation; the seventh stays previewed, blocks Approve and is never enqueued) |
| f. a recap entry naming a beat absent from episode n−1 is CRITICAL (OB-17) | P3 (the §6.1 re-check against the final set), P11 |
| the B5-5 boundary: waits, defers and lease-loss in the critic's phase 1 leave no completion-transaction write; malformed output never consumes the episode-repair budget | P6 |

### B-T8 (V3-AT-4)

| Clause | Package |
|---|---|
| a. demand-list completeness — every character, outfit, appearance state, prop + state, location + light state (under its location demand), extras role and voice (with its emotions) used by any scene, with exactly its episodes and scenes; no orphan demand | P4 (derived), P5 (written at finalization), P12 (the counts) |
| b. IDs stable across a Revise that keeps the item | P4 (a derivation over one changed pack), P11 (**after an episode Revise through the decision route**: ids compared before and after for every retained item) |
| c. one promotion → exactly one `promote_profile` call (C-M12) | P7 (the caller and the fan-in), P10 (the caller after a tier-only bible version: the mixed embedded-tier round enqueues exactly one promotion and STORY LOCK reopens) |
| d. the `EXTRAS_ROLE` demand merges into the `CHARACTER` demand and pack references resolve to it — no duplicate identity demand (C-M7) | P4 (the rule), P7 (through a real promotion) |
| e. a newly promoted speaker with missing psychology/profile data is caught by finalization's post-promotion re-validation, not by the pre-promotion checks (PB-13) | P3 (the rule over the effective tiers), P5 (**finalization persists it in a new season-report version and binds that report**), P7 (the promotion join), P8 (that CRITICAL refuses Approve while Revise and Reject stay usable), P12 (Tab 3 shows it) |
| the D5 join clauses on B5's joins: two concurrent last-promote completions → exactly one finalization; commit-boundary death → recovery re-evaluates over persisted members | P7 (B-T6 i, j on the promote join) |

### B-T9

| Clause | Package |
|---|---|
| a. all N episode rows + `episode_tracks` + accounts + bindings in one transaction | P8 |
| b. fault injection at: after the `episodes` INSERTs; after the budget attach (`create_v3_episodes_in`); after the `v3_episode_story_bindings` INSERTs; after the CD7 enqueue (OB-8) | P8 (the first three), P9 (the fourth — after the OR-1 ruling) |
| c. after each: the counts of `episodes`, `episode_tracks`, child `budget_accounts`, `v3_episode_story_bindings` and `jobs` unchanged; the activation still OPEN; `season_tracks.revision`/`content_revision` unchanged | P8, P9 — **at every injected fault point also the approvals (`approval_events`, `season_revision_notes`), the activation events and the lock-approval provenance are unchanged** |
| d. `content_revision` bumps | P8 |
| e. the cadence selector never creates V3 episodes | P13 |
| f. with a registered `cast_v3.enter_casting` stub, exactly one such job exists after Approve, and none after a rolled-back Approve (OB-8/CD7) | P9 — **after the OR-1 ruling** (NEEDS RULING while it is open): the committed job carries the post-Approve fence and reaches its handler through normal worker admission |
| g. every newly created episode is immediately read through the compatibility reader (§2.3); the approved pack is byte-unchanged — the episode ID lives only in the binding row (PB-10) | P8 |
| step 4 starts only when C's handler registers — B5 asserts `NOT_AVAILABLE` for `CAST_LOCK`, never opens it (the note's §10 row) | P8, P13 |

### B-T10

| Clause | Package |
|---|---|
| a. a Revise on episode *k*: only *k* regenerates | P11 |
| b. a later pack invalidated by *k*'s new continuity appears as `continuity-dependent` and blocks Approve until "Revise these too" — after the human Revise the critic reports newly invalid dependents without regenerating them (PB-4) | P3 (`revalidate_forward`), P11 (the round and the block), P12 (the list B6 renders) |
| c. one bible-section Revise, one seam Revise and one tier Revise: non-invalidated packs survive, closure revalidation runs (C-M18) | P11 (the bible section and the seam — **after the OR-3 ruling**), P10 (the tier: closure revalidation exercised through finalization, every non-invalidated pack keeps its exact identity triple) |
| d. the tier Revise goes through the real decision route — the shared internal operation under the decision context, no activation superseded, the successor activation opened after the revision advance (PB-5) | P10 (a real JSON command using the documented tier encoding) |
| e. a tier Revise whose demotion would drop a voice or identity demand is refused and the decision rolls back (OB-13) | P10 |
| f. an open CRITICAL disables Approve while Revise and Reject remain usable (PB-11) | P8 |
| g. Reject → `reopen_v3_gate` → Revise on a fresh activation, prior decisions preserved (PB-14) | P8 (Reject and reopen), P11 (the Revise), P13 (the whole path) |
| the mixed tier-plus-pack round through the same route (B5R2-5) | P10 |
| the lock-approval provenance chain (B5R2-4): approval → provenance → reader resolution, including after several same-fence binding versions | P5 (the resolver), P8 (the write) |

### B-T6 on B5's calls and joins (B4's gate; B5 re-proves its half)

| B-T6 clause | Already tested by | B5's step → package |
|---|---|---|
| a. a crash mid-call resumes by `logical_call_id`, no second model call | B2 fix2; B3; B4 (its three calls) | B5: the critic call → P6; the revision call → P11 (after the OR-3 ruling: the scoped-bible replay case) |
| b. invalid output → a new attempt | B3, B4 | B5: the critic call (an unknown target is invalid output) → P6; the revision call → P11 (after the ruling) |
| c. `QUOTA_5H` → `WAITING_QUOTA` with `retry_at` | A1's view; B3's handler-level park; B4 | B5: the critic call → P6; the revision call → P11 (after the ruling) |
| d. provider-reason refusals → `WAITING_PROVIDER` (C-N16) | A1's view only; B4 | B5: the critic call → P6; the revision call → P11 (after the ruling) |
| e. a stale fence result is quarantined | B2, B3, B4 | B5: the critic's stale result is never written as the current findings and enqueues nothing → P6; the scoped bible completion's → P11 (after the ruling) |
| f. runtime band, recap and CTA limits | B1's constants and `_pack_rules`; B4 at each boundary | **B4 owns this clause — B4's episode limits; not re-proved in B5**; say so in the report |
| g. the episode critic default-off (C-M14) | **B4 only** | **B4 owns this clause — the episode critic switch; not B5's** |
| h. every `FrozenLlmCall` carries a `prompt_ref` in `v3_llm_prompts` and re-renders byte-for-byte (OB-3) | B2, B3, B4 (each with its own oracle) | B5: an oracle over **every** `story-v3-*` call kind of B2–B5 that skips none, autouse in B5's files → P2, P6, P13; the revision call's re-render → P11 (after the ruling) |
| i. two concurrent completions of the last members → exactly one continuation | B4 (the plan join) | B5: the promote fan-in, the repair chain, the Revise chain → P7, P11 |
| j. process death at the commit boundary leaves no half-finished join | B2 (`test_completion_seam.py`), B3, B4 | B5: the critic completion, the finalizing profile completion, mid-chain → P6, P7, P11 |
| k. a failed or cancelled sibling never satisfies the join | B4 (the plan join) | B5: a profile, a re-plan, the scoped bible job → P7, P11 |
| l. a handler returning `CompletedInTransaction` is never finished twice | B2 (`test_completion_seam.py`), B3, B4 | B5: its handler through the real runtime → P6; the scoped bible completion → P11 (after the ruling) |
| m. the lock tracer records the §7.1 chain with no LO-1/LO-5 event (OB-1) | B2 (`test_lock_order.py:2972`), B3 (`:3116`, `:3260`), B4 | B5: the critic completion, the finalizing profile completion, the scoped bible completion, the Approve and Revise decisions → P6, P7, P8, P11 |

**B-T6 (f) and (g) are B4's clauses — B4 owns them.** B5 re-proves (a)–(e), (h), (l) and (m) on its new call paths and
(i)–(k) on its joins (the note's §10, [15] as corrected by [c4]).

## Lessons from B2's, B3's and B4's reviews — explicit checks for B5's own surfaces

Each is a **requirement** on B5's own surfaces with the test that proves it. L1–L22 carry B4's list forward, re-stated for
B5; L23–L28 are B3's review and fix round (`chains/b3/REVIEW.md`, `FIX1_FINAL.md`); L29 onward are B4's, read at Step 0.
B2's, B3's and B4's own code paths are not fixed here — their open items are cards.

| # | Source — what was found | B5's requirement | Proof → package |
|---|---|---|---|
| L1 | B2 review `api/serve.py:65` — the staging app dropped composed services | B5 adds **one route** (the read model) and one command surface. The route rides `build_v3_story_router`, so it is served wherever `services.story_v3` is — `build_services` and the staging app (`serve.py:65-84`); the route-set pins are updated deliberately | `X/unit/api/test_serve_entries.py` (the listed rows: 54 routes, 23 V3); `test_v3_story_lock_view.py`; `test_b5_end_to_end.py` → P12, P13 |
| L2 | B2 review `handlers.py:648`; fix2 F1; B3 review `handlers.py:681` — calls never settled; a restarted worker could not poll; the reconciler's empty gateway | The lane gateway settles **every** B5 call kind with a valid mock for that kind — a proposal, bible or pack output never answers a season-critic call; `handlers.build_story_gateway(db)` stays the one builder and the composed reconciler shares it; the result is a pure function of the persisted frozen request, so **a worker built from nothing polls a call an earlier worker submitted, and a restart mid-repair continues to finalization** | `test_v3_season_critic_prompts.py::test_the_lane_output_dispatch_answers_each_call_kind`; `test_story_v3_season_critic.py::test_an_unscripted_call_completes_for_each_b5_kind`, `::test_a_fresh_worker_polls_a_call_an_earlier_worker_submitted`; `test_b5_end_to_end.py::test_a_restarted_worker_continues_to_finalization` → P2, P6, P13 |
| L3 | B2 review `commands.py:281`, `v3_api.py:264`, `jobs.py:1552` — resubmission created twice | Every B5 write path is idempotent under resubmission: an Approve or Revise replayed with the same key writes nothing; a Retry double-click creates **one** replacement critic job; a recovered completion writes **one** findings version, **one** demand list, **one** binding, **one** activation and **one** continuation; a round produces one terminal job; `register_b5_prompts` twice conflicts nothing | `test_v3_story_lock_decisions.py::test_a_replayed_approve_writes_nothing`, `::test_a_replayed_revise_writes_nothing`; `test_story_v3_season_critic.py::test_a_repeated_retry_creates_one_replacement`; the crash tests' "exactly one" counts; `test_v3_season_join.py`; `test_v3_season_critic_prompts.py` → P2, P6, P7, P8, P9 |
| L4 | B2 review `core/jobs.py:1552` — Retry reused the failed generation's call ids | `story_v3.season_critic` binds a replacement factory in **both compositions that bind story factories**; the real `retry_failed` yields fresh `logical_call_id`s, an unchanged `logical_work_id`, `replaces_job_id`, a preserved `causation_id`, the same pin — and **the repair counters do not move** | `test_story_v3_season_critic.py::test_the_operators_retry_routes_through_the_critic_replacement_with_fresh_call_ids`, `::test_both_compositions_bind_the_critic_replacement`, `::test_a_retry_never_resets_the_repair_counters` → P6 |
| L5 | B2 review `core/jobs.py:1174` — `finish_in` bypassed the name-ownership check | B5's completions — the critic's, and the profile and bible completions B5 edits — call the shipped `finish_in`, never a copy, never `finish_with_operation`, never a direct status write; the seam code is not edited (OR-1's option A, only if ruled, is the one listed exception) | `test_story_v3_season_critic.py::test_the_critic_completion_refuses_a_worker_that_lost_its_name_lock`; B3's `:659` twin stays green → P6, P7 |
| L6 | B2 review `handlers.py:645` — no admission fence; a late stale result started another attempt | The completion fence refuses a stale critic, profile or scoped-bible result (nothing written, no continuation, no finalization), and B5's handler rides the composed `story_step` with `admission=story_admission` | `test_story_v3_season_critic.py::test_a_stale_critic_result_is_never_written_as_current`, `::test_the_composed_story_step_fences_a_critic_repair_attempt_on_stale_content` → P6 |
| L7 | B2 review `story_v3/propose.py:197` — the code's prompt version rendered | The critic resolves the step input's **pinned** version, never the code's current constant; a hash mismatch is `Conflict`; a missing pin is refused before any model call; **every** `FrozenLlmCall` in B5's tests passes the OB-3 oracle | `test_story_v3_season_critic.py::test_the_handler_renders_the_pinned_prompt_and_refuses_a_tampered_pin`; the autouse oracle → P2, P6 |
| L8 | B2 review `handlers.py:661` — the critic's corpus was always `None`; B3 L8 | **Every critic input is the real record.** The frozen critic prompt carries each pack's outline from the sealed store, the current bible, the seam and the ledger; nothing renders as an empty block; an unresolvable input is refused, never guessed | `test_v3_season_critic_prompts.py::test_the_critic_prompt_carries_every_episode` (a store with 24 packs renders 24); `test_v3_season_rules.py` (mutation sensitivity) → P2, P3 |
| L9 | B2 review `prompts_b2.py:183` (a card) — chained substitutions rewrote markers inside inserted text | B5's renders substitute in **one** pass: an input containing `{{…}}` markers reaches the model verbatim | `test_v3_season_critic_prompts.py::test_render_never_rewrites_markers_inside_inserted_text` → P2 |
| L10 | B2 review `test_story_v3_propose.py:489` (BLOCKING[test], a card) — the crash test had no settled LLM result | B5's crash tests drive the **real handler** until the model results are persisted and settled, **then** die at the boundary; recovery = lease expiry → requeue → a fresh claim by a healthy runtime, which replays the settled output with **no second model call** and completes exactly once | `test_story_v3_season_critic.py::test_death_at_the_commit_boundary_replays_the_settled_output_exactly_once`; `test_v3_season_join.py::test_death_after_the_join_replays_and_finalizes_exactly_once`; `test_v3_revise_round.py::test_death_mid_chain_resumes_the_round` → P6, P7, P11 |
| L11 | B2 review `review/v3_api.py:239` (a card) — manual JSON coercion in a route | **Applies to B5**: the read route returns a typed model's dump (never hand-coerced JSON), and B5's decisions and reopens go through the typed command models. Do not fix B2's `:239` site here | `test_v3_story_lock_view.py::test_the_read_route_returns_the_typed_model` — say in the report that B2's site is a card → P12 |
| L12 | B2 fix2 F2; fix2 review `handlers.py:673` | A late result for superseded content is refused **only after** its call is polled and settled — on the critic call and the revision call (B4's P0.5 seam, as built at your base) | `test_story_v3_season_critic.py::test_a_stale_job_settles_its_in_flight_call_before_the_fence_refuses` → P6; the revision call's twin → P11 (after the OR-3 ruling) |
| L13 | B2 fix2 F3; fix2 review `mocks.py:131` | A mock reads **structured fields, never the operator's free text**. B5's mocks read only template-owned structure (`> ` value lines and their labels); a forged marker — a call marker, a label, `=== END … ===` — inside any note or pack text changes neither the dispatch nor a mock's reading | `test_v3_season_critic_prompts.py::test_a_forged_marker_in_an_input_changes_no_dispatch_or_reading` → P2 |
| L14 | B2 fix2 F4; fix2 review `mocks.py:134`, `propose.py:159` | Validation compares **substance**, not ids or labels. On B5's surfaces: the handler mints every demand id from keys and trusts no model-supplied id; an LLM finding's target must name a real episode, debt, character key or section; the impact preview lists episode numbers that exist | `test_v3_demand_list.py`; `test_story_v3_season_critic.py::test_an_llm_finding_naming_an_unknown_target_is_an_invalid_attempt` → P4, P6 |
| L15 | B2 fix2 F5; fix2 review `propose.py:198` | **No operator note or input is ever dropped silently.** Every Revise note reaches the prompt of the unit it targets; **a Revise with any note that names no target is refused whole** (the untargeted note of a mixed command included); an output field the handler would drop is refused; the impact preview is persisted, not logged | `test_v3_revise_round.py::test_the_note_reaches_only_its_episodes_prompt`, `::test_a_target_less_revise_is_refused`; `test_v3_story_lock_decisions.py::test_a_revise_with_an_untargeted_note_is_refused_whole`; `test_v3_season_join.py::test_the_impact_preview_is_persisted` → P8, P11 |
| L16 | B2 fix2 F6 | **One prompt pin plus one logical call id always renders the same bytes.** B5's renders are pure functions of stored content: no clock-, version- or record-id-derived value enters a prompt; the oracle re-renders every frozen call | `test_v3_season_critic_prompts.py::test_each_render_reproduces_the_registered_prompt_byte_for_byte`; `test_story_v3_season_critic.py::test_a_recovered_handler_re_renders_the_frozen_bytes` → P2, P6 |
| L17 | B3 review `lock_gate.py:212` — a pin resolved against a registry the production app never seeded | B5's prompts are registered at **every** composition that can reach a B5 pin resolver — **all three** (fact 11): beside each `register_b3_prompts(db)` call site the B3 fix left, so a world built from nothing resolves them before any enqueue pins them | `test_v3_season_critic_prompts.py::test_each_composition_registers_the_b5_prompts` (enumerate the call sites by grep at your base) → P2 |
| L18 | B3 review `handlers.py:681` — the reconciler could not reconstruct accepted calls | B5's call kinds are covered by the reconciler test the B3 fix round added (`test_b3_end_to_end.py::test_death_after_submit_before_parking_recovers_through_the_composed_reconciler`): extend its parametrization or add the B5 twins | `test_b5_end_to_end.py::test_the_reconciler_reconstructs_b5_calls` → P13 |
| L19 | B3 review `tiers.py:222` — duplicate keys, a key shared by an extra and a principal | B5's key → demand, tier and target resolution refuses an ambiguous key with a named error **before** any critic passes or any document is written; it never resolves by position | `test_v3_demand_list.py::test_a_colliding_key_is_refused`; `test_v3_tier_revalidation.py::test_a_key_that_is_both_a_character_and_an_extras_role_is_refused` → P4, P10 |
| L20 | B3 review `bible.py:799` — a decision keyed on the track state alone | B5's joins key on the **persisted round** — the cause and the member ledger — never on the planning state; the finalization advance keys on "no `story-lock` document yet" **and** the state; the repair counters key on persisted rounds | `test_v3_season_join.py::test_a_scoped_round_stops_at_its_last_member`; `test_v3_story_lock_binding.py::test_the_advance_matrix` → P5, P7 |
| L21 | B3 report findings 5 and 9 — random job order under the fake clock; `BLOCKED (failed)` needs a logical work id | B5's tests order jobs through `b3_support.jobs_in_enqueue_order`; every B5 enqueue carries its `logical_work_id`, so a failed critic shows `BLOCKED (failed)` | `test_story_v3_season_critic.py::test_a_failed_critic_shows_blocked_failed`; `test_v3_story_lock_decisions.py::test_the_cd7_job_carries_its_work_id` → P6, P9 (after the OR-1 ruling) |
| L22 | B4's brief, L22 — B3's fix round and check | At Step 0 read `chains/b3/FIX1_FINAL.md` (and `CHECK.md` if it exists): L23–L28 below are its lessons, already mirrored | — (say so in the report) |
| L23 | B3 review `lock_gate.py:212` (fix 1) — prompts registered wherever the production app serves a route that renders them | **`build_production_world` registers every prompt a STORY LOCK decision or its enqueues pin** — B3's two (already there, `production.py:561`), **B4's three** (verify at your base: B4's brief named two compositions; if B4 did not wire production, B5 adds `register_b4_prompts(db)` there as a listed row with this reason — B5's Revise pins them) and B5's. The `StoryLockHandler` is registered in production's gate registry (`production.py:537`) | `test_b5_end_to_end.py::test_the_production_apps_story_lock_revise_pins_registered_prompts` (B3's recipe — L28) → P2, P8, P13 |
| L24 | B3 review `handlers.py:681` (fix 2) — the scheduler's reconciler could not settle a call a dead worker left `SUBMITTED` | **The composed reconciler can settle every B5 LLM step from its frozen request** — no empty fake gateway anywhere a B5 call can reach: death after submit and before parking the critic job recovers as `DONE_SETTLED`, never `VANISHED_UNKNOWN` | `test_story_v3_season_critic.py::test_death_after_submit_before_parking_recovers_through_the_composed_reconciler` → P6 |
| L25 | B3 review `tiers.py:222` (fix 3) — duplicate keys rejected before a critic passes | On B5's surfaces, in order: (a) the demand derivation names a duplicate `demand_id` or `(kind, logical key)` before B1's model does; (b) the binding's tier table holds each key once (B3's fixed `effective_tier_table`); (c) `apply_tier_update` refuses a key that is both a character and an extras role; (d) a Revise's notes — **duplicate `note_key`s are refused before A1's recorder inserts** (B4's P0.5 subclass: prove it for `STORY_LOCK`, and widen it additively if B4 scoped it to `SEASON_CONCEPT` — a listed row in B2's `lock_gate.py`), and the same unit named by two notes produces **one** regeneration | `test_v3_demand_list.py`; `test_v3_tier_revalidation.py`; `test_v3_story_lock_decisions.py::test_duplicate_note_keys_are_refused_before_anything_commits`, `::test_two_notes_on_one_episode_replan_once` → P4, P8, P10 |
| L26 | B3 review `bible.py:799` (fix 4) — an advance keyed on the track state alone | **Every B5 advance checks the round as well as the track state.** Finalization: `BIBLE → PLANNED` only when no `story-lock` document exists **and** the track reads `BIBLE`; a re-finalization never advances whatever the track reads; a later-round completion on a still-`BIBLE` track still finalizes; a scope that already has a binding never advances again | `test_v3_story_lock_binding.py::test_the_advance_matrix` (four cases) → P5 |
| L27 | B3 fix round — the mutation-check discipline | Each guard B5 adds is reverted **alone** on a copy of a pristine export and its test must go red (B3's "Mutation checks") — at least for: the CRITICAL blocker, the stale-revision refusal, the `#4` predicate, the demotion refusal, the owner probe | the report's "Mutation checks" table → P5, P7, P8, P10 |
| L28 | B3 fix round — three test-authoring traps on the production app | `production_components` sets Secure cookies: the client is built with `base_url="https://testserver"`. A season is its owner's: sign in the **same** owner who submitted the intake (a second owner's `404` proves nothing). `v3_llm_prompts` is append-only: an unseeded registry is shaped inside `pytest.MonkeyPatch.context()` that no-ops the registration, closed before the composition under test is built | mirror `test_b3_end_to_end.py::_production_app` (`:357-378`) → P13 |
| L29+ | B4's review, fix round and check — `chains/b4/REVIEW.md`, `FIX1_FINAL.md`, `CHECK.md` | At Step 0 read them. **Mirror every lesson they add on B5's own surfaces as a requirement with a test**, and list each in the report's lessons table as L29 onward. If a file does not exist at your base, say so in the report | → the packages they touch |

The anchors in the **Source** column are the reviews' own, at the heads they reviewed (`5986b2e` for B2's review,
`888e25c` for B3's; B4's at the head it reviewed) — they locate the finding, not your base.

**The STORY LOCK transaction — five explicit checks** (the critique brief's "ship a wrong STORY LOCK transaction" list;
each is also a package test above):

| # | Check | Proof → package |
|---|---|---|
| S1 | **All-or-nothing on any failure.** Episode rows, `episode_tracks`, the accounts, the binding rows, the planning edge, the provenance row and the job enqueue commit **together or not at all** — at each enumerated fault point and on each named refusal (the approvals, the activation events and the provenance table are asserted unchanged at every point) | `test_v3_story_lock_decisions.py::test_each_fault_point_rolls_back_everything[episodes\|attach\|bindings]`, `::test_a_refused_attach_rolls_the_decision_back`, `::test_a_count_vs_binding_mismatch_is_refused_through_the_decision_service`, `::test_a_revise_with_an_untargeted_note_is_refused_whole`, `::test_an_extension_scoped_activation_is_refused_before_any_write`; `::test_each_fault_point_rolls_back_everything[cd7]` (after the OR-1 ruling) → P8, P9 |
| S2 | **Idempotent Approve and Revise.** A replay returns the stored response and writes nothing; a reused key with different parameters is `IdempotencyConflict`; a second decision on the closed activation is `GateNotReady` | `::test_a_replayed_approve_writes_nothing`, `::test_a_replayed_revise_writes_nothing`, `::test_a_reused_key_with_other_parameters_conflicts`, `::test_a_second_approve_is_refused` → P8 |
| S3 | **An open CRITICAL disables Approve while Revise and Reject stay usable.** The blockers live at the start of the Approve callback; `conditions` returns nothing | `::test_an_open_critical_disables_approve_only` → P8 |
| S4 | **Stale-revision refusal.** An older `revision`, an older `content_revision` or an older binding is refused with nothing written | `::test_a_stale_decision_is_refused[revision\|content_revision\|binding]` → P8 |
| S5 | **Owner scope on `reopen_v3_gate`.** A foreign season answers `404` like a missing one, before any track lock; a stranger's Approve or Revise likewise | `test_v3_reopen_gate.py::test_reopen_at_story_lock_refuses_a_foreign_owner_before_any_track_lock`; `test_v3_story_lock_decisions.py::test_a_foreign_owner_is_answered_not_found` → P8 |

Findings to **record, not fix**, under "Findings" for the orchestrator's cards: a job CANCELLED for stale content has no
Retry path and projects no wait (B2's finding 7's and B3's finding 1's class — now also a critic or profile job); the
production composition composes no `StoryV3Service` (no intake or reopen route there — B2's); the production composition
binds no story replacement factory (B2's and B3's); A5's `_TAB_STAGE_JOBS` names no `story_v3.*` type (B6's row); a job
enqueued by a pre-B5 deployment carries no critic pin and can never succeed (B3's finding 2's class).

## What B6 needs from B5 (Tab 3; spec §10 — B6 builds no backend transaction and no migration)

Tab 3 carries the STORY LOCK gate buttons and the `TIER`-targeted Revise. These are the surfaces B5 exposes so B6 builds
the tab **without touching B5's code**. Names are defaults; the note's are authority once pinned, and the report's
"Hand-off seam points for B6" restates each with `file:line`.

**Routes.**

| Route | State at B5's head | What B6 does with it |
|---|---|---|
| `GET /v3/seasons/{season_id}/story-lock` — **new in B5** (JSON; human session; owner-scoped) | served wherever the story router is served: `build_services` and the staging app | the tab's data: one request per render and per poll beside A5's `progress.json` |
| `POST /v3/seasons/{season_id}/gates/{gate}/decision` (`review/v3_api.py:111`) | exists; gate-generic; **now answers for `STORY_LOCK`** in all three compositions | Approve, Reject and Revise. **B6 posts the typed `V3DecisionCommand` here**: its `notes[]` carry `targets: [{kind, id}]` — the only way a STORY LOCK Revise names its units. **Every note must carry at least one target**: a command with an untargeted note is refused whole. **The requested tier's encoding:** the `body` of a `TIER`-targeted note is the requested tier as the bare value `PRINCIPAL`, `SUPPORTING` or `EXTRA`; any other body, or two `TIER` notes asking different tiers for one key, is refused whole |
| `POST /ui/v3/seasons/{season_id}/gates/{gate}/decision` (`:142`) — A1's minimal HTML form | exists; carries **one note and no targets** (`:182-183`) | **cannot express a STORY LOCK Revise** (fact: a Revise with an untargeted note is refused). B5 does not edit it; if B6 wants a form endpoint that carries targets, that is B6's route or a ruling — never a change to A1's |
| `POST /v3/seasons/{season_id}/gates/{gate}/reopen` (`:292`) | exists; gate-generic; **now admits `STORY_LOCK`** (B5, P8) | the "Revise later" re-entry after a Reject |
| `POST /ui/v3/seasons/{season_id}/recovery/retry` (A5's, `review/v3_ui.py:506`) | exists; unchanged | the Retry action for `BLOCKED (failed)` — the critic's replacement is bound (P6) |
| `GET /ui/v3/seasons/{season_id}/progress.json` (A5's) | exists; unchanged by B5 | the tab's status and waits. **Its tab-1–3 denominators are indeterminate for a V3 season** (fact 12) — B6's row in A5's `_TAB_STAGE_JOBS`; the work ids are `propose:<scope>`, `bible:<scope>`, `plan:<scope>:<n>` (N units), `season-critic:<scope>`, `profile:<scope>:<key>` |

**Handlers.** `StoryLockHandler` on `GateType.STORY_LOCK` (A1's `GateHandler` protocol), in the same production registry as
B2's LOCK handler at each `build_b2_gate_registry` call site; `StoryV3Service.reopen_v3_gate` gate-aware. Before B5's handler
is registered a composition answers `NOT_AVAILABLE` for the gate, and the read model says so (`handler_available`).

**The read model** — `S/story_v3/story_lock_view.py`; a pydantic model **outside `S/contracts/`** (so it is not a generated
schema and `make contracts-check` does not move — a Pending-ruling item: whether it should become a contract); plain
reads, no locks (A5's `V3SeasonProgress` precedent). Default fields:

- `season_id`, `planning_state`, `revision`, `content_revision`, `episode_count` (N — the LOCK authority's), `handler_available`.
- `activation`: the open STORY LOCK activation (`activation_id`, `binding_sha256`, `decision_revision`, `content_revision`,
  `opened_at`) or `null`.
- `decision`: **the concurrency fields B6 copies into its command** when an activation is open — `gate`, `activation_id`,
  `expected_revision`, `expected_content_revision`, `binding_sha256` — or `null`. **They are not a complete
  `V3DecisionCommand`** (`v3.py:58-70` also requires `season_id`, `action` and `idempotency_key`, and the action's notes
  or `reason`): B6 assembles the full command — these fields plus `season_id`, the `action` it posts, a fresh
  `idempotency_key`, and the action's `notes` (a Revise) or `reason` (a Reject) — and posts that. P12 proves it with a real
  JSON Revise assembled from the payload.
- `binding_units`: the targets a Revise may name — `episode_plan` (id, episode number), `bible_section` (id, section
  path), `seam` (id), `tier` (id, character key, current tier, **and the three values its note body may carry**).
- `bible`: its identity triple **and its displayable sections**; `seam`: its identity triple and its threads. (§5.3's
  STORY LOCK screen shows the bible, and no B package ships another route for it.)
- `episodes[]`: per episode — number, identity triple, titles, synopsis, the cliffhanger beat, `reveals[]`, **the ordered
  scene outline** (each scene's story time, location and cast — what §5.3's "every episode's outline (synopsis, scenes,
  cliffhanger, reveals)" renders; B4 ships no read route for it), scene count,
  estimated runtime, and `version_status` (`current` / `superseded` / `re_planning` / `missing`) (C-M5).
- `critic`: the current season report and each episode report with their findings (severity, rule id, target, evidence).
- `invalid_dependents[]`: the episodes of "Revise these too" (B6 renders that action as a Revise whose notes target them).
- `impact_preview[]`: the episodes a stopped repair round did not re-plan.
- `demands`: counts by kind and tier (the STORY LOCK screen's), and the total.
- `tiers[]`: the effective tier table (key, tier, role kind, source) — the tier controls' values.
- `approve_blockers[]`: the Approve blockers as they read **now** — a preview only; the callback stays the authority, and
  the budget attach is never pre-checked.
- `round`: `idle` / `repair` / `revise`, its origin, each member's status, and the blast radius (re-planning now vs
  deferred) (phase-B §5.2).
- `cost_forecast` and `image_volume_projection`: `{"status": "NOT_AVAILABLE"}` — C's until C ships.

**B5 builds no UI**: no template, no script, no page, no edit to `review/v3_ui.py` or `review/v3_progress.py`.

## Not in B5 (do not start these)

- **Post-pilot B7** (§20 "Deferred after the pilot", OB-12): the extension branch of the STORY LOCK handler, `create_extension`,
  migration B-5, B-T11, `reopen_v3_gate`'s extension-scope entry, the §6.2 extension reinterpretations. The note's §5 and
  its "(B7, post-pilot)" tags are read, not built.
- **The standalone `edit_tier`** (OB-13): its supersede/reopen sequence returns with B7. Tiers change only through the
  `TIER`-targeted Revise. `replace_v3_intake` (OB-14).
- **B6**: tabs 1–3 (B-T12) — templates, scripts, pages, the "Revise these too" button, the episode progress denominator
  (A5's `_TAB_STAGE_JOBS`).
- **B4's own packages**: the `plan_episode` handler, the continuity derivation, the episode critic, its three prompts, its
  P0.5 fixes. B5 adds to them only the listed rows (the pin site, the note carrier, the join's bible member and its
  automatic-repair stopping decision, the critic's defaulted parameter); B1's shared store is not edited (fact 3).
- **B2's and B3's own code beyond the listed rows**; their open card items (the moot pair `story_v3/propose.py:309` and
  `:218`, card #517; B2's `v3_api.py:239` and `prompts_b2.py:183` sites; the production composition's missing
  `StoryV3Service` and story replacement bindings).
- **C**: the `cast_v3.enter_casting` job type, its handler and its route trigger, the `CastBinding`, the cost forecast, the
  image-volume projection, `CAST_LOCK`. B5 names the CD7 seam (P9) and the binding resolver (P5) and nothing more.
- **D/E/F consumers** and any consumer migration to the V3 reader.
- **A second B5 prompt before OR-3 is ruled**: neither of OR-3's options is built while it is open — phase-B §7.3 lists
  only the season critic prompt for B5. The scoped bible and seam prompt path (P2's revision prompt half, P11's scoped
  round and seam cases) stops at NEEDS RULING, as P9 does while OR-1 is open.
- **OR-2's option B** (a `CriticReportV3` change), **OR-3's option B** and **OR-5's option B** unless ruled: no edit to B1's
  record models, no registered text of another package.
- Also not B5's: any edit to `LOCK-ORDER.md`, the V1/V2 contract modules, A1/A2/A3 behaviour beyond the one
  `AVAILABLE_PLANNING_EDGES` entry, the D5 seam code, any applied migration byte; the UI; a production planning role
  (B4's pending ruling).

## Migrations

**0084 only — B-6, the lock-approval provenance table** (spec §2.4: "B-6 = 0084 (B5)"; the note's §0 and §2.1; OB-5). B1's
0080–0083 are shipped; B-5 is cut with the extension branch (B7's). Follow B1's pattern exactly as P1 describes: 0083's
as-shaped DDL and guards, the persistence-test sites that name the applied head, the populated-upgrade case (from an
already populated 0083 database) and the
direct-SQL DDL cases. **The DDL is the note's §2.1 as it stands** — `version integer NOT NULL CHECK (version >= 1)`, the
append-only trigger, the statement TRUNCATE refusal and the standard integer-number trigger. **No fractional-input refusal
is proved for this table:** a fractional numeric SQL value is coerced to `integer` before the row trigger sees it, so
0083's trigger pattern cannot show one; the column type is the guarantee, and the catalog check proves the type and the
enabled trigger.

Re-audit the tail at your base and record it in the report. **If 0084 is taken, or B5 seems to need another migration, or a
generated contract changes (`make contracts-check` no longer 146 / 118 / 190), stop with NEEDS RULING**: report it, say it
in the final message, build nothing further on it. Do not renumber, do not allocate, do not edit any applied migration
byte. `v3_lock_approval_provenance` is written by exactly one path — the STORY LOCK Approve callback — and only by INSERT;
the approved-binding resolver reads its row with a plain SELECT (no lock, no tracer event — fact 24).

## Lock rows and shared registries

- **No `LOCK-ORDER.md` edits.** v1.4.1 already carries what B5's transactions need, each citable in its vocabulary: the
  season-critic completion = **#2a** the scope track FOR UPDATE → the fence (SHARE, re-entrant) → **#4** `seasons` FOR
  UPDATE (this completion may advance planning or open a gate) → **#5** its own job row via `finish_in` (FOR UPDATE
  first; never `lease_guard` SHARE first, LO-5) → the L27-guarded documents → the join's plain reads → `advance_planning`
  / `open_gate` (re-entrant; the activation INSERT is LO-6) → the continuation `enqueue` (INSERT; its fence SHARE
  re-entrant) → the L2 outbox leaf last; the finalizing profile completion = the same chain with **#4 only when it may
  finalize** (otherwise B3's no-#4 shape); the STORY LOCK Approve = A2 §8.2's row and B1 §8's binding row, composed —
  **#1** idempotency → **#2a** → **#4** seasons/approvals/notes → the episode rows and **#3** `episode_tracks` inserts
  (**W3**: own rows only) → **#7a** the mutex → **#7b** the attach → the binding INSERTs and the provenance INSERT
  (own rows; LO-6) → the planning state → **#5** the CD7 INSERT when registered (P9, after the OR-1 ruling) → A1's single
  revision advance; the Revise
  decisions = **#1** → **#2a** → **#4** the notes and the synchronous tier change → **#5** the round's first-member enqueue
  (or the critic's, in a tier-only round); `reopen_v3_gate` = **#1** → the owner probe (plain read) → **#2a** → the
  admission checks → the activation INSERT. If any B5 transaction cannot be expressed in v1.4.1's ranks and guards, that
  is a red test + finding; **propose the row in the report** under "LOCK-ORDER proposals". **Expected: one proposal** —
  that §3's (v1.4, B) guard row name `v3_lock_approval_provenance` beside B1's tables (fact 24); no rank row.
- **Shared surfaces** (every edit listed in the report under "Shared-registry edits"; each strictly additive):
  - `S/contracts/v3_story.py` — **step inputs only**: `SeasonCriticStepInput.prompt_ref`; on `BibleStepInput` and
    `PlanEpisodeStepInput`, `revision_approval_event_id` (and B4's carrier pair on the bible input). No record model changes.
  - `S/core/v3_tracks.py` — the one `AVAILABLE_PLANNING_EDGES` entry and its comment (OB-7). Nothing else in `S/core/`.
  - `S/story_v3/bible.py` (B3's) — `complete_bible`'s round > 1 branch (the join), the scoped round's generation pin in
    `resolve_bible_prompts`/`_pinned_text`, and the handler's scoped path. `prompts_b3.py` stays byte-identical.
  - `S/story_v3/promote_profile.py` (B3's) — `complete_promoted_profile`: the `#4` predicate, the join, the finalization
    call, the fault hook below the join.
  - `S/story_v3/commands.py` (B2's) — `_reopen_action`'s guards (a), (d), (e), the registry's handler in the effect, the
    probe order.
  - `S/story_v3/lock_gate.py` (B2's) — only if B4's duplicate-note-key subclass needs widening to `STORY_LOCK` (L25).
  - `S/story_v3/plan_episode.py`, `episode_critic.py` (B4's) — the pin at the terminal continuation (P2); the note carrier
    read and its render; the join's bible member, its automatic-repair stopping decision and B5's terminal continuation;
    the critic's defaulted effective-tiers
    parameter.
  - `S/story_v3/tiers.py` (B3's) — `apply_tier_update` beside the promotion functions; nothing of B3's changes.
  - `S/pipeline/handlers.py`, `mocks.py`, `world.py`, `S/api/compose.py`, `S/pipeline/production.py`,
    `S/review/v3_api.py` — the lane registration, the mocks and dispatch, the three compositions' registrations and the
    gate registries, the read route. `S/api/serve.py` — expected **unedited** (the read route rides `story_v3`, already
    threaded at `:83`); if it needs an edit, it is a listed row with the reason.
  - **Expected untouched:** `S/core/jobs.py`, `S/workers/runtime.py` (OR-1's option A, only if ruled, is the one listed
    exception), `S/core/v3_gates.py`, `S/core/v3_approvals.py`, `S/llm/step.py`, `S/story/` (import only),
    `S/story_v3/prompts_b2.py`, `prompts_b3.py`, `prompts_b4.py` (registered literals), `bible_critic.py` (import only),
    `S/story_v3/demands.py` (import only — the one minter), **`S/story_v3/store.py`** (B1's shared store — import only;
    fact 3), `S/review/v3_ui.py`, `S/review/v3_progress.py`,
    `tests/lock_tracer.py`, `LOCK-ORDER.md`. If one of these needs an edit, it is a listed row with the reason.
- **Shared test files** (additions beside existing cases — never a weakening; each a listed row):
  - `X/unit/pipeline/test_pipeline_world.py` — the T029 subtraction becomes empty and its positive set gains
    `story_v3.season_critic` (every job type has exactly one handler).
  - `X/unit/api/test_serve_entries.py` — `B2_HEAD_ROUTES` gains the read route; the count becomes 23 V3 of 54.
  - `X/integration/v3/test_handler_availability.py` — A1's A-T3: `GATES` loses `STORY_LOCK` (it is handled now) and
    `test_html_form_route_answers_not_available` uses a still-handlerless gate (`CAST_LOCK`). The test still proves every
    unhandled gate answers `NOT_AVAILABLE`.
  - `X/integration/v3/test_commands.py` — the A1V10 pins: `:222-233` gains `"BIBLE": "PLANNED"`; `:235-262` drops the
    `("BIBLE", "PLANNED")` parameter and keeps `("STORY_LOCKED", "CASTING")`.
  - `X/integration/v3/test_v3_reopen_gate.py` — `test_reopen_refuses_a_gate_whose_phase_has_not_shipped` (`:240-254`):
    its `STORY_LOCK` case moves to a gate whose phase has not shipped (`CAST_LOCK`); the STORY LOCK cases are added
    beside it. **Never a deletion, a skip or a weakened assertion.**
  - `X/integration/v3/test_lock_order.py` — B5's chains appended; `test_b3_profile_completion_never_takes_the_season_row`
    (`:3312`) re-pinned as "no `#4` unless it may finalize".
  - `X/integration/persistence/test_migrations.py`, `test_season_owner_migration.py`, `test_t045_finality_migration.py`
    — the fifteen and three sites that name the applied head (P1).
  - **B4's tests — grep each at your base**: the pin "the critic job carries `logical_work_id` and no pin"
    (`test_v3_episode_join.py`) flips to a presence pin; the end-to-end pins "exactly one `story_v3.season_critic` QUEUED
    and still QUEUED after further cycles" (`test_b4_end_to_end.py`) and "exactly one `story_v3.season_critic` job, QUEUED"
    (`test_b_t5_planning_role.py`) keep their words by composing the handler set **without** the critic (one line each, as
    B3's `_composed` does) — the test predates B5's handler and the full composed chain is B5's own proof.
  - **B3's tests stay green unedited**: `test_story_v3_bible.py:933` (a later bible round without a carrier continues
    nothing) and `test_story_v3_promote_profile.py` (profile jobs with no B5 cause finalize nothing). If one flips, it is a
    listed row with the reason — first check that your fail-closed rule is right.
  - `X/integration/v3/test_commands.py`'s other cases, `X/integration/v3/test_discriminator.py` and
  `X/integration/v3/test_v3_pilot.py` stay unedited (`make v3-pilot` composes its own test handler for STORY LOCK,
  `S/pipeline/v3_pilot.py:175-194` — B5's registration does not reach it).

## Where you work

Worktree `/root/AIVORA/drama-box/.scratch/b5-lock`, branch `feat/b5-lock`, created by the launcher from the shipped
`feat/b4-episode` head. HEAD is that head; do not rebase, merge or move the branch.
- Commit on top. Never amend. The launcher symlinks `microdrama/.venv` (→
  `/root/AIVORA/drama-box/microdrama/.venv`); if it is missing, create that symlink and never stage it.
- **No stash** (shared stacks across worktrees); WIP goes in scratch-branch commits (`wip/b5-p<N>-red`), recorded
  without moving HEAD (B3's form: a temporary index built from HEAD plus the test files, committed with `git commit-tree`
  onto the scratch branch and `git update-ref`) or on the scratch branch itself.
- **Change only files under `microdrama/`.** The note and the report live in the main checkout and are not committed.
- **Resume:** write `b5-build-REPORT.md` first, with a "Resume here" section, and update it before every commit. If it
  exists, resume from it. The report is `/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/b5-build-REPORT.md`
  (the main checkout's `v3-workflow/`); you do not commit it, the note or any other doc.

## Test rules

- **Tests first.** Before each implementation, record a red line per test, using a WIP commit on a scratch branch, **never a
  stash**. Record the exact node ids. A test added after its fix is already in the tree is proved red against a pristine
  export, not by reverting files: `mkdir -p /tmp/claude-0/b5-basetemp/head && git archive HEAD microdrama/src
  microdrama/migrations microdrama/contracts microdrama/deployment microdrama/evidence | tar -x -C
  /tmp/claude-0/b5-basetemp/head`, copy the final test files in, then pytest with
  `-o pythonpath=/tmp/claude-0/b5-basetemp/head/microdrama/src`. **A red line is behavioural** — a failing assertion or a
  wrong outcome — never an `ImportError` or an `AttributeError` for a symbol the base lacks; where the base has no entry
  point at all, say so beside the red line.
- **While working:** only the targeted tests — the new tests named above plus the test files of the code you touched (each
  package's re-run list). After a fix, re-run the failing tests, not the suite.
- **Once, at the end:** `tests/unit` **split by directory** (under load a whole directory can run ~an hour; keep each
  command under 10 minutes; split by file if one directory still exceeds it), then `tests/integration/pipeline`, then
  `tests/integration/v3`, then **`tests/integration/persistence`** (B5 owns a migration — fact 23; your own 0084 persistence
  run), then `tests/contract`,
  then `make lint` + `make contracts-check`. Each command under 10 minutes (split further if needed). Do not run the full
  `make check` or V1 `make pilot` — **the chain's verify runs them for you**: its list is every offline `make check` target,
  split by directory — `make lint`, `make contracts-check`, `tests/unit`, the **complete** `tests/integration`
  (`llm_gateway`, `persistence`, `pipeline`, `scaffold`, `script_maker`, `v3`, `validation`) and `tests/contract` — plus
  `make v3-pilot` and V1 `make pilot` (phase-B §11: "`make check` + V1 `make pilot` green at every gate"; the spec's "V1
  pilot green at every B gate" is the
  orchestrator's gate); you prove the suites with your targeted tests and this end-of-build sweep.
- Real PostgreSQL (ephemeral, the standard `X/conftest.py` fixtures; loopback stays open under the network guard). The
  offline env vars (`MICRODRAMA_EXECUTION_MODE=OFFLINE_MOCK MICRODRAMA_PAID_REQUESTS_ENABLED=false
  MICRODRAMA_CLOUD_RESOURCES_ENABLED=false MICRODRAMA_PUBLIC_ACTIONS_ENABLED=false`), `env PATH="/usr/sbin:$PATH"`,
  `systemd-run --scope -p CPUQuota=45% --quiet`, and `--basetemp=/tmp/claude-0/b5-basetemp` (an absolute path). No
  interactive pytest flags. `make lint` before every commit (unmasked — never `make lint | tail`). `make contracts-check`
  after every contract-touching commit and after P1.
- **Gates through `make`, never through a pipe.** `microdrama` is imported from `src` through pytest's `pythonpath` and the
  Makefile's `PYTHONPATH := src` — a bare `.venv/bin/python -m microdrama.contracts.build --check` fails with
  `ModuleNotFoundError` while every test is green. Run `make contracts-check` / `make lint` as the Makefile defines them,
  redirect to a file, and state a gate passed only from its own output line ("…; OK", "All checks passed!") — never from
  `$?` after a pipe (that is `tail`'s status).
- **Host lessons from the B2, B3 and B4 builds and fix rounds (24–25 Nov), all measured on this host:** chain at most ~45
  minutes of batches per background command, each batch its own log and a one-line summary (`rc`, seconds, pytest's last
  line). A background batch in a headless build cannot be awaited by ending the turn — block on its process (`tail
  --pid=<pid> -f /dev/null` under a `timeout`, repeated while it returns 124); no sleep or until loops. Give each
  `systemd-run` unit a recognisable `--unit=b5-*` prefix and start no batch while one of yours is still active (a stray
  unit trips the next batch's test database, and a stray cannot be stopped from inside the build). Pass targeted test files
  to pytest in the suite's own alphabetical order. A 300 s per-test timeout under host load is a load flake until the same
  file passes solo. `tests/unit/editing` is the slow directory (four ~110 s cases): split it most. B3's 24-episode-scale
  runs took minutes each under the quota — plan the end-to-end file's batches by file, and never loop a claim.
- **Offline only. No paid call, no cloud resource, no public action — in code and tests alike.** Every B5 test uses A0's
  fake gateway / fake `LlmStep` adapter with scenario scripts (valid, invalid, refused, deferred, crash mid-call). No B5
  test calls `claude`, ai-route or the network. No pushes, merges, service restarts or deletions (`rm`). Never print
  environment variables, keys or tokens. No domain or deployment actions. `rm` is refused by the chain's safety path.
- At the z.ai limit or a 429: stop clean, commit green work, and update "Resume here".

## Report

`/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/b5-build-REPORT.md`, containing:
- the base SHA (`git rev-parse HEAD` at start) and a status table per package (commit);
- **the ruling status of OR-1..OR-5** at Step 0 (ruled, citing the line, or open and the fallback built — OR-1 and OR-3
  open means **no fallback**: P9 and the scoped bible/seam prompt path stopped) and of every
  fallback this brief names;
- red and green lines with exact node ids;
- **the B-T7, B-T8, B-T9 and B-T10 clause → test mappings** — every clause, each naming its file and cases (**a clause
  whose package waits on an open ruling is named as waiting, never mapped to a missing test**) — and the
  B-T6 re-proof map (a–e, h, l, m on B5's calls; i, j, k on B5's joins; f and g marked B4's);
- **the STORY LOCK transaction table** — S1–S5, each with its tests and its mutation check (L27);
- **the B5-5 boundary cases** (phase 1 versus phase 2) and the repair-membership cases as built;
- **migration 0084 as built** — the DDL, its guards, every persistence-test site edited, the populated-upgrade result;
- **the lessons table L1–L29+** — each check's test (or its "does not apply");
- **the lock-approval provenance chain** — the write, the resolver, and the same-fence case;
- **the Tab 3 read model as built** — the route, where it is served, every field;
- **the migration tail re-audit** (expected: 0080–0084, one added) and the contracts line (expected: 146 / 118 / 190,
  unchanged);
- **Design-note edits** — every place the build pinned something the note left open, each ruling-dependent default, and
  every anchor you fixed in the note;
- **Hand-off seam points for B6 and C**, each with `file:line`: the read route and model; the decision and reopen routes;
  `resolve_approved_story_lock`; the CD7 call site and its status under OR-1; the work ids and job types of the planning
  units;
- **LOCK-ORDER proposals** (expected: the §3 guard-row extension for the provenance table — say so explicitly, or the rows);
- **Shared-registry edits** (every file + row);
- the anchor drift found re-verifying this brief's and the note's line refs (Step 0), and the handling of each of the
  twenty-six facts;
- deviations; findings (anything B5 needs from the spec, the notes or B1's–B4's builds that they lack);
- **Pending-ruling items** (expected: OR-1..OR-5 while open; the caps `create_v3_episodes_in` runs at; what the season
  critic prompt carries per pack and its size bound; where a tier override persists and which keys the tier controls may
  edit; **where a tier-only bible version's producing-round association is recorded**; whether the read model should be a
  generated contract — none other unless a stop was hit);
- "Resume here".

Top marker when done (its own line within the report's first 12): `B5: ALL PACKAGES DONE`. Write it only when every package
is done; with a package stopped under NEEDS RULING the first line names the package and the ruling instead. **The chain's
verify holds at its first command (the marker grep) while any package is stopped** — it proceeds only when the ruling is
recorded in `DECISIONS.md` or the note and the stopped package has landed.
Final message: one line per package (commit and what it proved), then the final test counts.

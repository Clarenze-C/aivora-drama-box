# B4 build (GLM): episodes (`story_v3.plan_episode`), continuity state, the episode critic, translation — and B-T5's restricted DB role

Orchestrator: Opus (task of 24 Nov 2026; this brief drafted 25 Nov 2026, before B3 shipped).
- **Base:** the **shipped `feat/b3-bible` head**, in a fresh worktree the launcher created for you. **HEAD is the
  head the launcher recorded; read it with `git rev-parse HEAD`** and put that SHA on the report's first content
  line. (At brief time that head was `888e25c` — B3's P6 commit — while B3's fix round was still running in chain
  `dramabox-b3`. Your head will differ: the fix round and its check land first. The launcher's head wins — record
  it, do not "fix" it.) The migration tail there ends at B1's `0083_v3_episode_story_bindings.sql` — **B4 owns
  no migration** (below).
- **The design note does not exist yet; P0 writes it.** §11 gives B4 its note **"with the diff"**: package P0 writes
  `/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/B4-design-note.md` (main checkout, absolute path —
  like the report; **not committed**) **before any code**. It pins, at minimum: the `plan_episode` input/output
  shapes; the continuity-state model and how it chains episode to episode; the episode critic (default off, on when
  `MICRODRAMA_V3_EPISODE_CRITIC` is set — C-M14); translation; how the episode-continuation joins use the D5
  seam; **the B-T5 DB-role mechanism (C-M16, OB-16 (a)): the restricted role's name and how tests create it
  without a migration, which planning connections run under it, the exact forbidden tables, the negative
  controls**; the three prompts, their renders and where their pins are stamped; the repair loop (C-N9: 1 initial +
  2 repair rounds → `BLOCKED (failed)`); the fault-injection mechanism for the commit-boundary crash case; the
  five P0.5 fix sites; every handler, composition and mock surface (B4 adds no route); every test home.
  **No separate critique step.** The note is the build's authority: keep it current as the build proceeds (update
  before every commit), and list **each such edit** in the report under "Design-note edits". If anything proves
  impossible against the code, stop at a red test and record a finding — never redesign phase B, never weaken an
  acceptance test, never reopen A1's, A2's, A3's, B1's, B2's or B3's notes or builds.
- **Risk:** B4 touches surfaces that must not move for V1/A1/A2/A3/B1/B2/B3: (a) the D5 seam — B4 only **calls**
  `JobService.finish_in` and returns `CompletedInTransaction`; `S/core/jobs.py` and `S/workers/runtime.py` are not
  edited; (b) B3's continuation site (`S/story_v3/bible.py::_enqueue_episode_one`) — three prompt pins, additive,
  nothing else; (c) A1's `AVAILABLE_PLANNING_EDGES` — **B4 activates no edge**; (d) B1's record models — only
  additive optional fields on `PlanEpisodeStepInput` (the three pins and the round carrier); no generated schema
  changes (`make contracts-check` stays 146 schemas / 118 valid / 190 invalid); (e) A0's `S/llm/step.py` — edited
  **once**, in P0.5, at the admission seam's replay condition, a listed row with A0's and A3's suites re-green;
  (f) B2's and B3's registered prompt texts — `S/story_v3/prompts_b2.py` and `prompts_b3.py` stay byte-identical.
- **Scope: B4 only.** B5 owns the season critic, finalization and STORY LOCK; B6 the tabs. See "Not in B4".

## Step 0 (before any code)

1. Read the requirement list below fully.
2. **Write the design note (P0)** — see above; no code before it exists.
3. **Re-verify the code anchors at YOUR base** (readiness (10), OB-9). The anchor table below was verified by a
   scripted check at `888e25c` (brief-time facts — re-verify, don't trust): sweep each symbol (grep, then Read the
   lines — never bulk-read), and record every drift line in the report's "Anchor drift" section. **Known drift at
   `888e25c` against the anchors the task statement and the review files name** (verified with `git show` at each
   head):

   | Anchor as written | Where it was read | At `888e25c` | Why |
   |---|---|---|---|
   | `pipeline/handlers.py:673` (the B2 check and the fix2 REVIEW; B3 note §17 finding 2) | `c93e464`: the `admission=` line; `b5f15a4`: the gateway's `request_for=` line | `handlers.py:694` is the wiring (`admission=story_admission`); `:673` is a comment line | B2's fix2 and B3's lane both moved it |
   | `pipeline/mocks.py:131` (the fix2 REVIEW — the count read) | `c93e464` | `mocks.py:230` (was `:224` at `b5f15a4`) | B2's fix2 rewrote the count parser and added the two default stories above it; B3's P1 added six lines |
   | `pipeline/mocks.py:134` (the fix2 REVIEW — `Proposal I` / `Proposal II`) | `c93e464` | the validator is `story_v3/propose.py:155-162` and `:214-223`; `mocks.py:232` is the count read | the fix2 review repeats the check's lines |
   | `story_v3/propose.py:159`, `:198`, `:218`, `:309` | `b5f15a4` | unchanged | B3 never edited `propose.py` |
   | `chains/b3/REVIEW.md`: `lock_gate.py:212`, `handlers.py:681`, `tiers.py:222`, `bible.py:799` | `888e25c` | exact there; **expect drift** — B3's fix round edits these four files | the fix round was running at brief time |
   | B3's brief: `compose.py build_routers :225`, `v3_tracks.py fence :291`, `FenceScope :185` | `c93e464` | `:236`, `:293`, `:187` | B3's own edits |
   | spec §5.1: `S/config.py:43`, the prefix `:24` | `9757d42` | `Settings` at `config.py:43` (exact); `ENV_PREFIX` at `:25` | the spec's `:24` is the blank line above the prefix, at both heads |

   Read `b3-build-REPORT.md`'s "Anchor drift" and `B3-design-note.md` §0 beside your own sweep.
4. **Confirm the migration tail** (below, "Migrations"): `git ls-files microdrama | grep -E 'migrations/[0-9]' |
   sort | tail -4` must end `0081..0083` (B1's; 0080 precedes them). **B4 adds nothing there.**
5. Write `b4-build-REPORT.md` (see "Report") with a "Resume here" section before your first commit; update it
   before every commit.
6. **Read "Facts at the base that shape B4" below** — twenty-two verified traps, each with its required handling.

## The requirement (read fully, in this order)

All in `/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/` unless named otherwise.
`S/` = `microdrama/src/microdrama/`, `M/` = `microdrama/migrations/`, `X/` = `microdrama/tests/`
(read code by range: grep the symbol, then Read the lines).

1. **`phase-B-spec.md` v0.7 (ACCEPTED)**: §11's **B4 row**; §1 (binding decisions 2 — import pure functions only;
   3 — every call an `LlmStep`; 4 — the writer reads no asset, wardrobe-assignment, identity-lock or voice table;
   5; 6); §2 (records — `EpisodePackV3`, `ContinuityStateV3`, `CriticReportV3`; identity); **§2.1 (the whole
   pack table)**; §2.2 (limits and vocabularies); §2.3 (mapping — the readers are B1's); §2.4 **D1–D5 as pinned**
   (D5's mechanism is B2's, shipped — B4 **uses** it; D6's enforced vocabularies a B4 identifier is checked
   against); §5.1 (the episode job — B4's section); §5.2 only step 4's first sentence and §7.1's join list (who
   runs after the last episode — B5); §5.4 only the binding's continuity members (PB-9); §5.5 only what B5's
   closure revalidation will read from B4's continuity records; §6 (the preamble and **§6.1 episode rules**; §6.2
   is B5's); §7.1 (the continuation idiom — the shipping schedule pins **B4: the episode-continuation joins**);
   §7.2 (the job table's `story_v3.plan_episode` row); §7.3 (**three prompts are B4's**; the registry acceptance
   OB-3); §7.4 (calls, fence, waits, offline); §9 (**no B4 command row**); §12 **B-T5 and B-T6** (B4's only
   gates); §13 O-B5; §15 rows 2, 3 and 5; §16 (episodes strictly in order — order **is** the continuity mechanism);
   §20 (finding map + "Deferred after the pilot").
2. **`B1-design-note.md` v0.4** — what B4 builds on: §2.1 (identity — `episode:<scope>:<n>`, `continuity:<scope>:<n>`,
   `critic:<scope>:<n>` / `critic:<scope>:season`), §2.3 build pins (d) and (e) (`StoryTimeV3`; `ContinuityStateFields`
   shared with the seed) and **PB-9's `source_pack_version` + `source_pack_sha256`**, §2.4 (the generation-round
   identity: **advanced on a terminal-failure retry only**), §2.5 (the registry B4 registers into —
   `owner_package='B4'`), §5 (D1, the D5 register row, D6), §6 (the five step inputs — `PlanEpisodeStepInput` and
   `SeasonCriticStepInput`; work ids; semantic keys; **round allocation — a plan round is PER EPISODE**), §8, §9
   (the B-T5/B-T6 preparation row).
3. **`B2-design-note.md` v0.2** — what B4 builds on: §0 (anchors), §2 (the seam **as B2 built it**:
   `CompletedInTransaction`, `finish_in`, the completing transaction's chain, the fault-injection mechanism), §5
   (the prompt pin on the step input), §6 (the handler's flow — attempts, a fresh `logical_call_id` per attempt),
   §10 (composition wiring and its build pins), §13 and §14 (the fix-round pins B4 mirrors; §14's F2 is the seam
   P0.5 completes).
4. **`B3-design-note.md` v0.6 and `b3-build-REPORT.md`** — what B4 builds on, as built: the note's §2 (the render
   rule — no untrusted value can forge a line; one-pass substitution; line-1 call markers), §3 (the mock outputs
   and the lane's per-kind dispatch), §4.5 (the completion chain B4's mirrors, and the continuation enqueue B4
   pins), §8 (the replacement shape), §10 (composition), §11 (lock rows), §15 (hand-off seam points); the report's
   "Hand-off seam points" (every B4 row), "Findings" (#3, #4, #5, #9), "Shared-registry edits".
5. **`chains/b3/REVIEW.md`**, plus **`chains/b3/FIX1_FINAL.md` and `chains/b3/CHECK.md`** (they did not exist at
   brief time; read them at your base if they do — see "Lessons", L22).
6. **`chains/b2/REVIEW.md` + `chains/b2/FIX1_FINAL.md` + `chains/b2/CHECK.md`** — the twelve BLOCKING findings on
   B2, how each was fixed, and the six the check left open; **`chains/b2fix2/REVIEW.md` + `b2-fix2-REPORT.md`** —
   the scoped check's seven BLOCKING findings (five are P0.5 here, two are moot) and the fix2 pins F1–F6: the
   source of "Lessons" below.
7. **`phase-b-v07-REPORT.md` "Build readiness" (1)–(10)** — binding. Points **(1)'s B4 joins, (3), (7), (9), (10)**
   are B4 steps, and **(2), (8)** are B4's no-regression steps (below); **(4)'s edges, (5), (6)** are NOT in B4.
8. **`LOCK-ORDER.md` v1.4.1**: LO-1..LO-8, §2 ranks (#2a, #4, #5; L2 leaf last), **§3's (v1.4, B) guard row**
   (`v3_story_documents`, `v3_episode_story_bindings`, the B-2 generation-round rows — guarded by the owning
   season's L27 row; `v3_llm_prompts` unguarded), §4, §7 (the tracer). Cite ranks; never edit the file (below).
9. **`DECISIONS.md`**: §"Phase B: Opus review rulings (operator, 22 Nov)" — **OB-1** (the pinned D5 mechanism B4
   uses), **OB-3** (the prompt pinned beside the frozen call), **OB-15 (b) KEEP** (the switchable episode critic),
   **OB-16 (a)** (restricted role + negative controls + emptiness through the fixture connection; **no statement
   capture**), OB-7 (B4 activates no edge), OB-17 (the recap rule); and the 24 Nov entries — 16:20Z (the autonomy
   rule: after the round budget, ship and card unless a data-loss path), 17:58Z (the F5 ruling: no note is dropped
   silently), **20:55Z** (B2 ships as is; the five fixes go to **B4 P0.5**, cards #514–#516; the moot pair, #517).
10. **`B5-design-note.md` v0.4 — only the hand-off**: §0 ("B5 does not build: any episode planning handler"), §1
    call sites 1–3 and step 5 (the continuation join B4's join feeds), §2.1 (the binding's continuity members),
    §3.2 (a Revise round's last asynchronous member enqueues the critic), §4 (closure revalidation reads B4's
    continuity records).
11. **The code surface at YOUR base** (anchors verified at `888e25c`; re-verify per Step 0):

| Surface | Anchors |
|---|---|
| The seam (B2's — call, never edit) | `S/core/jobs.py`: `CompletedInTransaction :115`, `bind_replacement_factory :431`, `_check_ownership :446`, `_lock :456`, `enqueue :510` (its fence at `:680`; `seasons` is a plain read, `:566`), `claim :881`, `_holds_lease :1090`, `lease_guard :1098`, `finish :1134`, `finish_in :1168`, `_apply_finish :1210`, `finish_with_operation :1243`, `requeue_expired :1287`, `retry_failed :1533` (the factory route `:1583`; the generic re-enqueue `:1601-1615`), `context :1963`. `S/workers/runtime.py`: `v3_job_types :146`, `RunReport :172`, `_execute :280`, the handler call `:350`, `StaleContentRevision`/`ScopeCancelled` → `finish_admission_cancelled` `:385-402`, the seam branch `:407-413`, `self._finish` `:426` |
| The LLM step (A0's) | `S/llm/step.py`: the refusal-reason map `:70-76`, `LlmCallFailed :97`, `LlmDone :106`, `FrozenLlmCall :118` (`invocation_id :144`, `request_text :148`), `frozen_request_text :600`, `LlmStep :708` (`admission :725`; the seam's contract `:737-748`), `ensure :785`, `_replays_in_flight :878-889`, `_begin_under_lease :891-914` (**the seam condition `:898-899`**), `_rearm_under_lease :916-927`, the different-content refusal `:957-962`, `_submit :1030`, `_terminal_replay :1244`. `S/contracts/enums.py`: `DeferReason :140` |
| Tracks and gates (A1's) | `S/core/v3_tracks.py`: `PLANNING_EDGES :75`, `AVAILABLE_PLANNING_EDGES :89` (B3's `{"IDEA": "PROPOSED", "LOCKED": "BIBLE"}` — B4 touches neither), `PLANNING_GATE_EDGES :91`, `FenceScope :187`, `fence :293`. `S/core/v3_gates.py`: `decide :364`, `_preflight :379`, `conditions :462`, `record_v3_decision :468`, `handler.on_decision :479`. `S/core/v3_approvals.py`: the notes INSERT `:131-143` |
| Records and step inputs (B1's) | `S/contracts/v3_story.py`: `V3_LIMITS :79-103`, `V3_EMOTIONS :107`, `ContinuityStateFields :324-332`, `ContinuityStateV3 :335-341`, `InitialContinuity :344-346`, `RecapPlan :632-638`, `EpisodePackV3 :641-657` (`_pack_rules :659-711`), `CriticTargetV3 :717`, `CriticFindingV3 :722`, `CriticReportV3 :729-746`, `verify_binding_continuity :883-914`, `STORY_V3_RECORD_MODELS :960-971`, `PromptRef :997-1003`, **`PlanEpisodeStepInput :1045-1050`**, `SeasonCriticStepInput :1053-1069`, `STORY_V3_JOB_TYPES :1073-1079`, `story_v3_logical_work_id :1082-1107`, `story_v3_semantic_key :1110-1145` |
| V2 pure functions B4 imports (never edits) | `S/story/prompts.py`: `estimate_line_ms :367-377` (`800 + 300 × len(text_th)`, clamped 1–14 s). `S/story/script_maker.py`: the V2 leak check `:540-545` |
| B3's story code | `S/story_v3/bible.py`: `MAX_CONTENT_ATTEMPTS :114`, `CANDIDATE_T0 :134`, `approved_proposal :161`, `require_lock_approval :190`, `load_bible_job_inputs :210`, `resolve_bible_prompts :259`, `named_error :297`, `history_lines :495`, `_judged :507`, `build_bible_handler :555`, `resealed :654`, **`_enqueue_episode_one :662-704`** (the `PlanEpisodeStepInput(...)` it builds `:689-699` — **B4's pin site**), `complete_bible :707-827` (the advance `:799`, the round-1 branch `:812`, the continuation call `:813-820`, the fault hook `:821-822`), `enqueue_bible_replacement :833`, `bind_bible_replacement :904`. `S/story_v3/demands.py:24-59` (the one demand-id minter). `S/story_v3/prompts_b3.py`: `VALUE_LINE_PREFIX :276`, `_block :294`, `_substitute :310`, the call markers `:351`/`:501`/`:585`, `register_b3_prompts :1047`, `_pin :1064`, the pin resolvers `:1072`/`:1077`/`:1082`. `S/story_v3/bible_critic.py`: `finding_summary :156`, `has_blocking :172`, `critique_bible :479`. `S/story_v3/tiers.py:222`. `S/story_v3/promote_profile.py`: `load_profile_job_inputs :118`, `complete_promoted_profile :394` (its "no #4" shape), `bind_profile_replacement :545`. `S/story_v3/propose.py`: `FaultInjected :99`, the distinctness code `_SLOT_NUMBER :149`, `_LETTER_LABEL :151`, `_substance :155-162`, `_validate_round :187-234`, `note_refs :237`, `resolve_note_refs :302`, `round_notes :320`. `S/story_v3/lock_gate.py`: `_approve :125` (the pins `:212-213`), `_revise :223-283` (the note cap `:239-246`), `build_b2_decision_service :311-325`. `S/story_v3/store.py`: `save_bundle :38`, `read :54`, `GenerationRoundStore :148`. `S/story_v3/prompts.py`: `_OWNER_PACKAGES :23`, `register_prompt :36`, `resolve_prompt :86` |
| Composition | `S/pipeline/handlers.py`: `build_handlers :101`, **the story lane `:625-736`** (`story_admission :651-666`, `story_gateway :681-684`, `story_step :685-695`, the three handlers `:696-736`). `S/pipeline/world.py`: `runtime :224` (**the `v3_job_types` literal `:274`**), `_build_llm_reconciler :393` (a bare `FakeLlmGatewayClient()`, `:404`), `build_pipeline_world :409`, B3's block `:627-650`. `S/pipeline/mocks.py`: `_requested_episode_count :219-233`, `mock_proposal_output :236`, `mock_bible_output :364`, `mock_bible_critic_output :463`, `mock_promoted_profile_output :470`, **`_DISPATCH :490-494`**, `mock_story_output :497-504`. `S/api/compose.py`: `build_services :80` (the registration `:132-138`, the bindings `:142`/`:145`/`:147`), `build_routers :236`. `S/api/serve.py`: `_build_app :60`. `S/api/worker.py`: `_world :46`, the staging path `:270-287`. `S/review/v3_api.py`: `build_v3_router :97`, `build_v3_story_router :212`. `S/testing/fakes/llm_gateway.py`: `AutoSettlingFakeGateway :195-241`. `S/config.py`: `ENV_PREFIX :25`, `Settings :43-46` (`frozen=True, extra="forbid"` at `:46`), `from_env :134` (`flag :138`) |
| The B-T5 tables (verified) | `M/0004_media_and_qa.sql:4` (`assets`), `:41` (`asset_lineage`); `M/0002_story_and_approvals.sql:134` (`voices`), `:154` (`reference_versions`), `:254` (`identity_locks`), `:270` (`identity_lock_assets`); `M/0019_v2_contract_documents.sql:4` (`v2_contract_documents`; `SceneWardrobeAssignment` in its CHECK, `:7`). Precedent for a DB-role boundary: `M/0034_v3_cap_amendments.sql:494-509` (`md_runtime`) and `X/conftest.py:122-144` (`runtime_login :127-139`, `runtime_dsn :141-144`), used by `X/integration/v3/test_budget_hierarchy.py:1083`, `:1140`. The schema's only view is `track_waits` (`M/0031_v3_job_workscope.sql:78`, over `jobs`) and its only `SECURITY DEFINER` function is `md_apply_cap_amendment` (`M/0034…sql:366`, over budget tables) — neither reads a forbidden table |
| Tests | `X/conftest.py`: `db_dsn :103`, `db :114`. `X/lock_tracer.py`: `L27_GUARDED_TABLES :88-96`. `X/integration/v3/b3_support.py` (B3's helper module — **import it, never copy it**): `assert_every_story_v3_frozen_call_passes_ob3 :80`, `jobs_in_enqueue_order :212`, `BLOCKED_FAILED :235`, `planning_waits :238`, `bump_content_revision :250`, `submit_intake :315`, `run_cycles :329`, `approve_lock :380`, `staging_app :396`, `lock_scope :421`, `bible_world :483`, `build_pack :653`, `save_records :854`. `X/integration/v3/test_story_v3_propose.py`: `test_a_fresh_worker_polls_a_call_an_earlier_worker_submitted :1424`, `test_a_stale_job_settles_its_in_flight_call_before_the_fence_refuses :1452`, `test_the_mock_reads_the_selected_count_from_the_prompt_field_not_the_idea :1526`, `_decorated_twin :1578`, the twins `:1627-1655`. `test_story_v3_bible.py`: the continuation pins `:175-197`, `:313`, `:428`, `:447`, `:855`, `:1012`. `test_b3_end_to_end.py`: `_composed :74-80`. `test_completion_seam.py:76`, `:186`. `test_lock_order.py:2972`, `:3116`, `:3260`, `:3312`. `test_track_waits.py:162-172`. `test_commands.py:230`, `:238`. `test_runtime_lanes.py:741`. `X/unit/pipeline/test_pipeline_world.py:29-40` (the T029 invariant). `X/unit/api/test_serve_entries.py:309`, `:369`. `X/contract/contracts/test_v3_story_contracts.py:70-76`, `:103`, `:112` |

If anything is impossible against the code, stop at a red test and explain it in the report. Do
not redesign phase B.

## Facts at the base that shape B4 (verified at `888e25c`; re-verify — each has a required handling)

1. **B3 enqueues `story_v3.plan_episode(1)` UNPINNED** (`bible.py:662-704`; `PlanEpisodeStepInput` carries no
   pin, `v3_story.py:1045-1050`). OB-3 pins a prompt on the **persisted step input**, so B4 adds the pins to the
   step input **and** stamps them at that one production enqueue site — the only producer of the job before B5.
2. **B3's own tests pin that absence and that QUEUED state.** `test_story_v3_bible.py:197` asserts
   `"prompt_ref" not in PlanEpisodeStepInput.model_fields`; `test_b3_end_to_end.py` composes the FULL handler set
   (`_composed`, `:74-80`) and pins `plan_episode(1)` QUEUED at `:261`, `:269`, `:349`, `:439`, `:560`, its call
   kinds at `:239` and its documents at `:252`. Once B4's handler registers, the composed worker claims that job.
   Both are **listed rows** (below, "Shared test files").
3. **The lane gateway answers by call kind, read from exactly line 1 of the frozen prompt** (`mocks.py:490-504`;
   markers `prompts_b3.py:351/:501/:585`). B4's three prompts each open with their own marker and `_DISPATCH`
   gains three entries; B2's and B3's kinds behave exactly as before.
4. **B4's mock architect output is the hardest mock in the family.** It must satisfy B1's `_pack_rules`
   (`v3_story.py:659-711`), the deterministic critic (P3) and a 30-episode chain, with a runtime inside
   105–135 s under `estimate_line_ms` (`S/story/prompts.py:367-377`: `800 + 300 × len(text_th)`, clamped at
   1–14 s a line) — as a pure function of the frozen request. Its episode *n* must name real beat and line ids of
   the episode *n−1* output the same function produced. The note pins its arithmetic (lines, holds, recap, CTA)
   and a test proves the band for n = 1 and n > 1.
5. **A plan round is PER EPISODE** (B1 §6: "the episode's planning round: 1 on the initial plan; k+1 on each
   re-plan"). One logical round — a Revise noting episodes 3 and 7, a repair round — has members whose
   `payload.round` values differ. **A join keyed on `payload.round` equality is wrong.** And `PlanEpisodeStepInput`
   carries neither a round membership nor a repair origin (only `SeasonCriticStepInput` does, `:1053-1069`). See
   "The episode-continuation join".
6. **`story_v3.season_critic` is handlerless and its input carries no prompt pin** (`v3_story.py:1053-1069`; the
   prompt is B5's). B4's terminal continuation enqueues it **unpinned** and leaves the hand-off site — fact 1
   mirrored, for B5. It stays QUEUED in every composition (the B1-11 claim skip).
7. **`retry_failed` without a bound factory re-enqueues the failed input** under the same generation identity
   (`jobs.py:1601-1615`) — the failed generation's `logical_call_id`s, hence its stored output, replay (Codex's
   finding on B2). `story_v3.plan_episode` binds a replacement factory in **both** compositions.
8. **The runtime turns every handler exception into `Failed` and `StaleContentRevision`/`ScopeCancelled` into a
   CANCELLED finish** (`runtime.py:385-406`). The commit-boundary crash probe never runs through `run_cycle`: it
   is the direct call of the fault-enabled real handler on a claimed context (B2's note §2, B3 note §4.6).
9. **The admission seam still runs before a TERMINAL replay** (`step.py:898-899` skips the seam only for an
   in-flight replay). A recovered handler re-renders every earlier attempt before the one in flight, so content
   that moves mid-repair cancels the job with attempt 2's call still `SUBMITTED` — B2 fix2's open finding
   (`chains/b2fix2/REVIEW.md`, `handlers.py:673`), which B3's handlers inherit (B3 note §17 finding 2). **P0.5
   fixes it in the shared step**, before B4's handler is built on it.
10. **The scheduler's reconciler uses a bare `FakeLlmGatewayClient()`** (`world.py:393-404`) — B3's REVIEW finding
    2 (`handlers.py:681` at `888e25c`). B3's fix round repairs it; **read that fix at your base**: B4's three call
    kinds must ride whatever gateway the reconciler ends up with, and B4's tests extend the fix's test to them.
11. **`world.runtime`'s `v3_job_types` is a literal** (`world.py:274`) and the T029 invariant a literal subtraction
    (`test_pipeline_world.py:29-40`, the still-handlerless `{plan_episode, season_critic}`). Both move when B4's
    handler registers, or A3's AT-8/D7 check and T029 go red — listed rows, never silent.
12. **`story_admission` is annotated `V3ScopedStepInput`** (`handlers.py:661`) and reads only the scope and the
    content revision — it fences B4's handler unchanged.
13. **`CriticReportV3` can represent an episode report** (`v3_story.py:717-746`: scope `episode`, targets
    pack/scene/beat/line) — unlike the bible (B3 fact 4). B4 persists `critic:<scope>:<n>`; a clean episode
    persists an honest empty report (B1's fix-round rule).
14. **`ContinuityStateV3` names the pack version that produced it** (PB-9, `:335-341`) and
    `verify_binding_continuity` (`:883-914`) requires `continuity(n)` to come from the **bound** `pack(n)` version.
    So every pack version has exactly one continuity version, written in the same completion; a pack's recap and
    its continuity input must name the **same** predecessor pack version.
15. **No planning DB role exists.** The precedent is A2's `md_runtime` (`M/0034:494-509`) with the fixtures
    `runtime_login`/`runtime_dsn` (`X/conftest.py:122-144`): the ephemeral server runs trust auth, so "the DSN's
    user IS the boundary". B-T5's fixtures follow it; **no migration**.
16. **The seven forbidden tables exist and nothing bypasses them** (anchors in the table above): one view in the
    schema, one `SECURITY DEFINER` function, neither over a forbidden table.
17. **`Settings` is `frozen=True, extra="forbid"`** and `from_env` reads booleans through `flag()`
    (`config.py:43-46`, `:134-142`). The switch is one field and one line.
18. **A frozen `logical_call_id` re-frozen with different bytes is refused** (`step.py:957-962`) — B3's F-a. No
    clock-, version- or record-id-derived value may enter any B4 prompt. **The frozen schema's supported
    keywords** are B3's F-b list (`type, properties, required, items, enum, const, minimum, maximum, minLength,
    maxLength, minItems, maxItems, additionalProperties`); a settled result is validated against them.
19. **A FAILED job projects `BLOCKED (failed)` only with a `logical_work_id`** (B3 report finding 9), and jobs
    enqueued without a clock advance share `created_at` (finding 5). Every B4 enqueue carries its logical work
    id; tests order jobs through `b3_support.jobs_in_enqueue_order`.
20. **B1's model already enforces much of B-T6-f and B-T7's per-episode limits** (`_pack_rules`: recap empty for
    episode 1 and required after; lines beat-linked both ways; ≤2 speakers a beat; ≤5 an episode; ≤3 locations;
    the runtime equals its deterministic sum and lies in the band). B4's critic tests must therefore drive the
    **critic and the handler** with packs that pass the model, not merely the model validator.
21. **The V2 leak check is inline code, not a function** (`script_maker.py:540-545`: for a secret whose
    `planned_reveal_episode > n`, a normalized fact of ≥20 characters found in the pack's text). B4 imports the
    pure `_normalized_text` and re-states the loop over the V3 pack's own text fields; `S/story/` is not edited.
22. **B3's fix round lands between this brief and your base.** Expect drift in `bible.py`, `lock_gate.py`,
    `handlers.py` and `tiers.py`; read `chains/b3/FIX1_FINAL.md` and `CHECK.md` before P0.

## Build readiness → B4's steps

| `phase-b-v07-REPORT.md` point | B4's step |
|---|---|
| (1) the D5 completion mechanism | B2 shipped it, B3 used it. B4's step: **the episode-continuation joins** — `complete_episode` calls the shipped `finish_in`, returns `CompletedInTransaction`, and its one continuation (`plan_episode(n+1)` or `story_v3.season_critic`) is decided over persisted members (P4, P5) |
| (2) the store's no-lock L27 discipline | B1 shipped it. B4's step: every B4 document write (pack, continuity, critic report) goes through `StoryV3Store.save_bundle` under the scope track FOR UPDATE the completion already holds — no advisory lock, no document-row lock; the tracer conformance case proves it (P4) |
| (3) the prompt pin on the step input | Three pins on one step input, set at B3's enqueue site and at every continuation, resolved by the pinned version, the OB-3 oracle over every frozen call (P1, P4, P5, P6) |
| (4) the plain planning edges | **B4 activates none.** Planning stays `BIBLE` from episode 1 to the last; `BIBLE → PLANNED` is B5's finalization |
| (7) `episode_number ≥ 9000` refused | B1's model bound (`PlanEpisodeStepInput.episode_number`, `V3_LIMITS.episode_number_max = 8_999`) covers B4's only numbered inputs — its continuation and its carrier. B4's step: prove the chain stops at the LOCK authority's `episode_count` and never reaches the bound (P4, P5) |
| (8) the B-T1/B-T2 no-drift oracle | B1's gate. B4's step: do not regress it — no V1/V2 contract-module edit, no generated-schema change, no migration byte |
| (9) B-T5's restricted-role mechanism (OB-16 (a)) | **B4's**: the note pins it (P0), P7 builds and proves it |
| (10) the anchor re-verification | Step 0 |

## What B4 is (and is not)

Names below (modules, functions, prompt ids, call ids, mock outputs, fixtures) are **defaults**; the note's names
are authority once pinned, and a rename from these is a recorded deviation.

- **The step-input prompt pins (readiness (3), OB-3).** `PlanEpisodeStepInput` gains three optional pins —
  `prompt_ref` (the architect call), `translation_prompt_ref`, `critic_prompt_ref`. Additive and optional for the
  reason B2 and B3 pinned (required-ness breaks the suites that build the inputs without them); **B4's own
  enqueues always set all three, and B4's handler refuses a missing one before any model call** — never render an
  unpinned prompt (the critic pin is required even when the switch is off, so switching it on later never finds
  an unpinned job). B3's `_enqueue_episode_one` stamps all three (mirroring `lock_gate.py::_prompt_ref`).
  Step inputs are not generated schemas: `make contracts-check` is unchanged.
- **The three prompts (§7.3, PB-6)** — the architect, the translation and the episode-critic prompts — are
  **B4's**: module constants in a new `S/story_v3/prompts_b4.py`, registered at composition build by
  `register_b4_prompts(db)` with `owner_package='B4'` in **both** compositions, wherever the B3 fix round put
  `register_b3_prompts(db)` (fact 10). Each is a deterministic **single-pass** render over untrusted-document
  inputs in `> `-prefixed value lines (B3 note §2.2: no untrusted value can forge a label, a marker or line 1),
  opening with its line-1 call marker and closing with its output schema. Roles per master §10.1: the architect
  **Opus** (the episode builder), the translation **Sonnet**, the episode critic **Opus** by default (the master
  lists no role for it — the note records the reading). Budgets, deadlines and the `dramabox-llm` profile mirror
  B3's constants. Call ids by default: `story-v3-plan-episode:<scope>:e<n>:r<round>:g<gen>:a<attempt>`,
  `story-v3-translation:<scope>:e<n>:r<round>:g<gen>:a<attempt>:t<try>`,
  `story-v3-episode-critic:<scope>:e<n>:r<round>:g<gen>:a<attempt>`.
- **The `story_v3.plan_episode` handler (§5.1, §7.2)** — `S/story_v3/plan_episode.py`, registered under the job
  type in the composed story lane over the composed `story_step` (the V3 fence as its `admission`). Its **read
  phase** (own readonly transaction, B3's shape): the three pins, each resolved by its **pinned** version; the
  intake (hash-pinned); the approved proposal **by LOCK hash** and the approval event — B3's `approved_proposal`
  and `require_lock_approval`, reused, never copied; the bible **at `payload.bible_version`** and its seam; the
  season plan (C-N2) = the approved proposal's `season_promise`, `escalation_shape` and `ending`, plus the seam;
  the previous state — for episode 1 the bible's `initial_continuity` (C-N1), for *n* > 1 the current
  `ContinuityStateV3(n−1)`; and the predecessor pack at the version that state names (fact 14). **N = the approved
  proposal's `episode_count`.**
- **The pack assembly (pure).** The architect supplies content **by key**; the handler stamps what the model never
  supplies: the LOCK authority, record ids and versions, **every demand id — minted through
  `S/story_v3/demands.py`** (the one minter: a seed's id and a pack's id for one outfit must be equal), every
  `estimated_ms` (`estimate_line_ms` over `text_th`), `estimated_runtime_ms` (the deterministic sum) and
  `recap_source`. Unknown or ambiguous keys are named errors: an extras key that collides with another extras key
  or a character key is refused, never resolved by position (B3's REVIEW finding 3 on B4's surface). The note pins
  the wire shape field by field.
- **Translation (§5.1 step 2).** The translation call receives the architect's stored lines (`line_id`, `text_th`,
  `text_en`) and returns, per `line_id`, `text_zh` and the **checked** `text_en`. It must cover **every** line of
  the architect's stored output — a same-count output naming other ids is refused. Default for "checks EN": the
  translator may return a corrected `text_en`, the handler adopts it and records the count in the job result;
  the critic runs on the merged pack. The note pins it; the report lists it under "Pending-ruling items".
- **The continuity state (pure, deterministic).** Default: **the wire carries no continuity.**
  `ContinuityStateV3(n)` is derived — `derive_continuity(previous, pack, bible)` — so no model can write a state
  inconsistent with its own pack (PB-9's "deterministic derivation"): per character, the outfit and appearance
  states of its last wardrobe entry in the pack (else the previous ones), the location of its last scene, the
  secrets revealed in scenes it appears in, and its `psychology[]` end state; per prop, the holder and state of
  its last entry; the story clock of the last scene; the wardrobe history of the previous state plus this pack's
  (story day, character, outfit) entries; `source_pack_version` and `source_pack_sha256` = the pack just
  written. Episode *n* > 1 starts from `ContinuityStateV3(n−1)`. The note pins each rule; each has a test.
- **The deterministic episode critic (§6.1)** — `S/story_v3/episode_critic.py`, pure, over the sealed candidate,
  the real previous state, the real predecessor pack and the bible. CRITICAL: the §6.1 schema-and-limits rule (a
  candidate that fails the model never reaches it — the handler's named error is the finding); a visible
  character without wardrobe in its scene; an unknown speaker (not a bible profile, a bible extras role, or an
  extras role already seen in an earlier pack — C-M13b); a missing TH/EN/ZH text or an out-of-enum emotion; a
  secret revealed or leaked before its `planned_reveal_episode` (the V2 check, fact 21); a literal `[TBD]` in a
  render-required field (the note pins the pack's render-required list); a recap entry naming a beat or a line
  absent from the predecessor pack at `recap_source`'s version (OB-17). MAJOR: prop continuity (a prop's first
  entry in the episode must equal the previous state's holder and state); a light state implausible for its local
  time (the note pins the light-state table — the spec gives none); a missing cliffhanger; a missing psychology
  entry for an appearing principal or supporting character ("appears" = one line or one visible-cast entry,
  C-M13a). Every finding carries severity, a rule id, the target and evidence, in a deterministic order — the shape
  of `CriticFindingV3`. §6.2's season rules are **B5's**; B4 builds none of them.
- **The LLM episode critic — default off (O-B5, C-M14, OB-15 (b)).** A new `Settings` field
  `v3_episode_critic: bool = False`, read by `from_env` from `MICRODRAMA_V3_EPISODE_CRITIC` through the existing
  `flag()`; **global, read at `plan_episode` dispatch** (step 4 of each content attempt). Off: no critic call is
  frozen at all. On: one critic call per content attempt over its pinned prompt, adding findings at any severity
  that never waive a deterministic one; its CRITICAL repairs, its MAJOR and MINOR pass. The note pins what it
  looks for (default: within-episode story logic the rules cannot see — behaviour against the bible's psychology
  and drift exclusions, the recap's faithfulness, escalation against the season plan).
- **The repair loop (C-N9).** **1 initial + 2 repair rounds = 3 content attempts.** An attempt = the architect
  call, the translation call, the deterministic critic, the LLM critic when on. A fresh `logical_call_id` per
  attempt and per call kind. A gateway-invalid output (`LlmCallFailed` — a truncated document) and a candidate
  refused by the critic are both invalid attempts in the same ladder (B2's design-note edit #2); the previous
  findings ride each repair prompt as value lines (B3 note §4.4's bounds). Default: a **translation-only**
  failure is repaired on the same architect result — the settled architect call is replayed, only the translation
  call gets a fresh id — and consumes one of the two repair rounds. After attempt 3: `Failed` → the track projects
  `BLOCKED (failed)`. Success = no CRITICAL.
- **Episode completion through the D5 seam (§7.1, D5, PB5-2)** — `complete_episode(...)`: ONE transaction, in the
  pinned v1.4 order: **#2a** the scope's `season_tracks` FOR UPDATE → `fence` on the held row (re-entrant) →
  **no #4** (this completion advances no planning state and opens no gate — B3's profile-completion shape,
  `promote_profile.py:394`; the tracer conformance test is the arbiter) → **#5** its own job row via the shipped
  `finish_in` (FOR UPDATE first; `_check_ownership()` first) → the documents through `StoryV3Store.save_bundle`
  (`EpisodePackV3` at `episode:<scope>:<n>`, `ContinuityStateV3` at `continuity:<scope>:<n>`, `CriticReportV3`
  at `critic:<scope>:<n>`, each at current + 1 read under the held lock; L27-guarded) → the join read over
  persisted members (plain reads) → **the continuation `enqueue`** → the L2 outbox leaf last. **No gate opens, no
  edge advances.** A handler that cannot complete (stale fence, cancelled, lease or name lock lost, a missing
  pin) returns an ordinary outcome and the runtime finishes as today; `CompletedInTransaction(job_id)` is
  returned only after the transaction committed. The §5.2 signals propagate untranslated — a deferred call parks
  the job and writes nothing.
- **The commit-boundary crash case (PB5-2)** — B3's honest probe: `complete_episode(…, fault="before-commit")`
  raises B2's `FaultInjected` as the last statement inside the transaction block (test-only). The LLM results are
  **persisted and settled before the fault**; recovery replays them.
- **The episode-continuation join (§7.1 — B4's half of "B4/B5 add the joins").** One pure decision over
  persisted facts, made under the held #2a row. Default mechanism — the note pins it:
  - **The round carrier.** `PlanEpisodeStepInput` gains two additive optional fields mirroring B1's own
    `SeasonCriticStepInput` pair: `repair_origin` (`"automatic" | "human-revise" | None`) and
    `authorized_episode_numbers` (distinct, each 1–8999, validated like `:1061-1069`). **Both or neither.** Neither
    = the initial round, whose membership is 1..N by the LOCK authority.
  - **The round identity is not `payload.round`** (fact 5). Default: the members of a round are the scope's
    `plan_episode` jobs that share the completing job's `causation_id` — the round's origin (B3's bible job for
    the initial round; a Revise's approval event or a season-critic job for B5's rounds). The join **propagates
    that cause** to every member it enqueues, so a serially produced round still shares one identity. B3's pin
    (`plan(1).causation_id == the bible job`) is untouched.
  - **The rule.** The member ledger reads, per episode of the round's set, the persisted jobs (any SUCCEEDED →
    done; else any FAILED or CANCELLED → blocked; else any live → pending; else not yet enqueued) and the
    persisted documents. **Every member done → the terminal continuation.** Otherwise: if no member is pending or
    blocked, enqueue the lowest member not yet enqueued (so a serial producer gets its next member and a fan-out
    producer, whose members all exist, gets nothing); if any member is pending or blocked, enqueue nothing.
  - **Fail closed (PB-4).** "Episode continuation never unconditionally proceeds to *n+1* outside the persisted
    membership — a scoped repair's stopping point is authoritative." A later round whose carrier is absent
    writes its documents, finishes the job and **enqueues nothing**; the result names the reason.
  - **The terminal continuation** enqueues `story_v3.season_critic` — `logical_work_id = season-critic:<scope>`,
    semantic key `story_v3.season_critic:<scope>:r<round>:g<gen>`, the scope's real intake ref, the held row's
    content revision, **unpinned** (fact 6) — at critic round 1 for the initial round, with `repair_origin=None`
    and an empty set. For a later round it carries the round's own origin and authorized set (PB-4: "every round
    persists its origin and its authorized episode set") at the **next** critic round, resolved by ONE named
    function (default: one past the scope's highest existing critic round) that B5 may replace.
  - **B5 owns every producer of a later round** (a Revise's noted packs, a repair round's re-plans) and their
    tests (B-T7's six/seven boundary, B-T10). B4 proves the join itself by enqueueing a two-member round the way
    B5 will (P5) and names the seam points in the report.
- **The replacement retry (PB-2)** — `story_v3.plan_episode` binds a replacement factory through B2's
  `bind_replacement_factory` in both compositions, so the operator's existing Retry (`JobService.retry_failed` —
  **no new route**) yields a fresh generation-round identity → fresh `logical_call_id`s, with an unchanged
  `logical_work_id`, `replaces_job_id` set, `causation_id` preserved, the same frozen inputs and pins, and the
  fence re-stamped at the current `content_revision`. Idempotent per (failed job, current content revision).
  **No edit to `S/core/jobs.py`.**
- **The B-T5 DB-role mechanism (C-M16, OB-16 (a)) — the note pins it; defaults:**
  - **No statement capture.** Do not wrap the driver and do not collect SQL. The oracle is two facts: the run
    succeeds under the role, and the role provably cannot read the forbidden tables.
  - **The role.** A per-session LOGIN role `md_plan_<pid>_<hex6>` (`NOSUPERUSER NOCREATEDB NOCREATEROLE
    NOINHERIT`), created by a fixture over the superuser connection and dropped with it — the `runtime_login`
    shape, `X/conftest.py:127-139`. **No migration creates it.** The name a production role would take
    (`md_planning`, a NOLOGIN group role like `md_runtime`) goes in the report under "Pending-ruling items",
    with proposed DDL: B4 owns no migration.
  - **The privileges, per test database.** `GRANT USAGE ON SCHEMA public`; `GRANT SELECT, INSERT, UPDATE ON ALL
    TABLES IN SCHEMA public`; `GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public`; then **`REVOKE ALL` on
    exactly the seven tables**. No DELETE, no TRUNCATE. A test pins the revoked set to exactly those seven.
  - **Which connections.** **Every planning connection**: ONE `Database` opened on the role's DSN feeds the whole
    composed planning world — intake → propose → LOCK Approve → bible → `plan_episode(1..N)`, the `LlmStep` rows,
    the completions and the joins. `build_pipeline_world` takes that one `Database` (`world.py:409-419`) and every
    service in it shares the pool. The superuser (fixture) connection does exactly four things: create the role
    and grants, assert emptiness, run the negative controls, run the probe's positive control. It never does
    planning work.
  - **The exact forbidden tables** (B-T5): `assets`, `asset_lineage`, `voices`, `identity_locks`,
    `identity_lock_assets`, `reference_versions`, `v2_contract_documents` (wardrobe assignments are its
    `SceneWardrobeAssignment` rows).
  - **The negative controls.** For each of the seven: `has_table_privilege` is false for SELECT, INSERT, UPDATE
    and DELETE; an actual `SELECT … LIMIT 1` on a connection logged in as the role raises `InsufficientPrivilege`
    (SQLSTATE 42501); and the **positive controls** — the same statement succeeds on the fixture connection (the
    table exists), and the role reads a table planning needs (`jobs`). Plus a guard that no view in `public`
    exposes a forbidden table to the role.
  - **The probe.** One `plan_episode` job is served by a test-only wrapper that first issues, on the job's own
    connection, `SELECT 1 FROM assets LIMIT 1`, then calls the real handler: the privilege error **fails the
    job**, nothing is written and nothing continues — the oracle detects a forbidden read. And a source scan: no
    module under `S/story_v3/` names one of the seven in SQL (`FROM|JOIN|INTO|UPDATE`).
  - **The runs.** **20 episodes and 30 episodes** — the band's ends — each planned end to end through the composed
    staging worker under the role with no scripting, the switch at its default. "Complete" = for every n: a
    current `EpisodePackV3`, the `ContinuityStateV3(n)` it produced, and an episode `CriticReportV3` with no
    CRITICAL; then exactly one `story_v3.season_critic` job, QUEUED. **The seven tables are asserted empty
    through the fixture connection, before and after each run.** Each run stays under about 10 minutes under the
    quota; if one does not, the note pins a faster drive that still uses the real `JobService.claim`, the real
    handler, the real step and the real completion — never a loop that bypasses claim or completion.
- **Composition (where B4 has shipped).** `build_handlers` registers `story_v3.plan_episode` over the composed
  `story_step`; the lane's auto-settling gateway answers each new call kind with a valid mock for that kind
  (`mock_architect_output`, `mock_translation_output`, `mock_episode_critic_output` in `S/pipeline/mocks.py`);
  `world.runtime`'s `v3_job_types` declares the type its own handler set serves (fact 11); `register_b4_prompts`
  and the replacement binding run at build in both compositions; B2's and B3's composition pins hold.
  **B4 adds no route, no command, no UI.**
- B4 is **not**: anything in "Not in B4" below.

## Packages (one commit each on the build branch; never amend)

Test files are named here; any split or rename is a recorded deviation pinned in the note first. **Targeted tests
only while working; the full suites run ONCE, at the end** ("Test rules").

- **P0: the design note.** Write `/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/B4-design-note.md`
  (main checkout; not committed) per the header bullet, before any code. Pin everything the build leaves open, cite
  `file:line` at your base, and record in it the anchors swept in Step 0, the handling of each of the twenty-two
  facts above, and the five P0.5 fix sites. No commit; no critique step.
- **P0.5: B2 carry-over** — one commit, `fix(microdrama): b4 p0.5 - b2 carry-over findings`. See "P0.5" below.
- **P0.6: B3 carry-over** (added by Opus 25 Nov 19:50Z) — one commit, `fix(microdrama): b4 p0.6 - b3 carry-over findings`. See "P0.6" below.
- **P1: the step-input pins + the three prompts + the mock outputs.** The three optional pins; all three stamped
  at B3's `_enqueue_episode_one`; `S/story_v3/prompts_b4.py` (prompts, renders, schema texts, the pin resolvers,
  `register_b4_prompts`) called from both compositions; the three mock outputs and the lane gateway's three
  dispatch entries. B2's and B3's lanes behave exactly as before (their tests re-green; fact 2's two listed rows
  flip with the change that flips them — `test_story_v3_bible.py:197` here, `_composed` in P4). Tests: new
  `X/integration/v3/test_v3_episode_prompts.py` — registration idempotent,
  `owner_package='B4'`, called twice without conflict; each render's OB-3 byte-for-byte oracle; the delimited
  untrusted framing (a marker string or an instruction-like sentence in an input reaches the model verbatim and
  forges no line); one-pass substitution; each mock output satisfies its frozen schema; the dispatch answers each
  of B4's kinds and an echoed marker never changes it; the mock architect output's runtime lies in the band at
  n = 1 and n > 1; the three pins on B3's continuation; a step input without a pin still validates;
  `test_story_v3_bible.py:197` flipped to a presence pin (a listed row). Re-run: `test_v3_bible_prompts.py`,
  `test_v3_llm_prompts.py`, `test_story_v3_bible.py`, `test_v3_lock_decisions.py`, `test_v3_pilot.py`,
  `test_story_v3_propose.py`, `X/unit/pipeline/test_pipeline_world.py`. **No B-T clause — the base they are proved
  on. Lessons L2, L7, L8, L9, L13, L17.**
- **P2: the read phase + the pack assembly + the continuity state (pure).** The handler's input loader (fact 14's
  same-version rule refused by a named error when broken); the wire → pack builder with demand ids minted through
  `demands.py`; `derive_continuity`. Tests: new `X/integration/v3/test_v3_episode_assembly.py` over real
  `EpisodePackV3`/`ContinuityStateV3` models (`b3_support.build_pack` is the starting point; never a fake pack
  type, never row edits into the store — C-N17): the wire's keys become exactly the seed's demand ids; the model
  never supplies an id, an estimate or a version; **B-T6-f at the model's boundaries** — the runtime at 105_000
  and 135_000 accepted and one millisecond beyond each refused; the recap at 10_000 and 10_001; the CTA at 5_000
  and 5_001; continuity per field (mutation sensitivity: each changed input flips its field and no other);
  chaining 1..k equals the fold; the state read back from the store equals the derived one; a colliding key
  refused. Re-run: `test_v3_tiers.py`. **B-T6-f (the limits); lessons L8, L14, L19.**
- **P3: the deterministic episode critic.** `S/story_v3/episode_critic.py`: the rule families, the finding shape,
  the render-required list and the light-state table, wired into the handler's loop. Tests: new
  `X/integration/v3/test_v3_episode_critic.py` over model-VALID packs (fact 20), each injected defect flipping
  the verdict and each twin passing: a clean pack; a visible character without wardrobe; an unknown speaker, an
  extras key that is neither declared nor already seen; a missing ZH text; a premature reveal; a leaked fact of
  ≥20 normalized characters; a `[TBD]` in each render-required field and one elsewhere (passes); a recap beat and
  a recap line absent from the predecessor pack (CRITICAL); a prop whose first entry contradicts the previous
  state; a `night` scene at 14:00; a missing psychology entry for a speaking supporting character; deterministic
  order. Re-run: `test_v3_episode_assembly.py`. **Lessons L8, L14; OB-17's rule (B-T7 gates it again at B5).**
- **P4: the `story_v3.plan_episode` handler + completion through the seam + the round-1 continuation + the
  replacement retry + lane registration.** The attempt loop with the architect and translation calls and the
  critic from P3; `complete_episode` with the pinned chain (no #4) and the fault hook; the round-1 continuation
  (`plan_episode(n+1)` with its three pins for n < N; `story_v3.season_critic` at round 1 after the last episode);
  the `CriticReportV3` document; the bound replacement factory in both compositions; the lane registration
  (`build_handlers`, `v3_job_types`, the T029 narrowing to one); the listed rows of fact 2. Tests: new
  `X/integration/v3/test_story_v3_plan_episode.py` — the happy path for episode 1
  (one pack version, one continuity version, one critic report, planning still `BIBLE`, exactly one
  `plan_episode(2)` QUEUED with its pins, exactly one `job.succeeded`, `COMPLETED_IN_TX` so the runtime never
  finishes again, no gate, no edge); the last episode's completion → exactly one `story_v3.season_critic` QUEUED;
  **the crash case with settled-output replay (L10)**; the stale-fence refusal
  and the composed step's fence on a repair attempt; the name-lock loss; the missing-pin and tampered-pin refusals
  and the pinned-version render; the Retry through `retry_failed` with fresh call ids and its double-click; a
  `QUOTA_5H` refusal on each call → the job parked, the scope's wait `WAITING_QUOTA` with a `retry_at`, nothing
  written, and the job completes after it; a `PROVIDER_RATE_LIMITED` refusal → `WAITING_PROVIDER`; an invalid
  architect output, an invalid translation output and a translation-only repair; three invalid attempts → FAILED,
  `BLOCKED (failed)`, nothing written; **the in-flight call settled before the fence refuses (L12)**; a mid-call
  crash resumed by `logical_call_id` with one `accept`; a completed episode never re-planned by replay (the same
  semantic key returns the SUCCEEDED job); the claim-availability flip; a worker built from nothing polls a call
  an earlier worker submitted, for each B4 kind. Plus `X/integration/v3/test_lock_order.py` extended with this
  completion chain's conformance (no LO-1/LO-5 event, with its negative control, and "no #4" proved with the bible
  completion as the positive control). Re-run: `test_story_v3_claim_availability.py`, `test_completion_seam.py`,
  `test_story_v3_bible.py`, `test_b3_end_to_end.py`, `test_b2_end_to_end.py`, `test_runtime_lanes.py`,
  `X/unit/pipeline/`, `X/unit/workers/`. **Lessons L1–L8, L10, L12, L14–L16, L21.**
- **P5: the episode-continuation join.** The round carrier on `PlanEpisodeStepInput`; the member ledger; the rule
  and its fail-closed branch; the general terminal `story_v3.season_critic` enqueue for a later round and the
  next-critic-round resolver; the cause propagation. Tests: new `X/integration/v3/test_v3_episode_join.py` — the
  whole initial chain 1..N through the real handler under the general rule, ending in exactly one
  `story_v3.season_critic` QUEUED at round 1 with `repair_origin` None; a two-member round enqueued the way B5
  will: both complete **concurrently** → exactly one critic job
  (B-T6-i); one member FAILED, or CANCELLED stale → the other's completion enqueues nothing, and the failed
  member's Retry completing → exactly one critic job (B-T6-k); death at the boundary mid-chain → recovery replays
  and exactly one `plan_episode(k+1)` (B-T6-j); two concurrent completions of one member → one continuation;
  a scoped round stops at its last member and never reaches *n+1* outside its set (PB-4); a later round without
  its carrier enqueues nothing and says why; a carrier with one field set is refused by the model; the critic
  job carries `logical_work_id` and no pin. Plus `test_lock_order.py` extended with the chain's conformance.
  Re-run: `test_story_v3_plan_episode.py`, `test_completion_seam.py`. **B-T6 i, j, k, m (the join's half);
  lessons L3, L10, L20, L21.**
- **P6: the LLM episode critic behind the switch.** `Settings.v3_episode_critic` and its `from_env` line; the
  critic call as step (4), its CRITICAL repairing, its findings merged into the persisted report. Tests: new
  `X/integration/v3/test_v3_episode_critic_switch.py` — `from_env({})` is False and the env value `true` is True
  (an invalid value is refused as `flag()` refuses the others); **default off: no critic invocation is frozen and
  the frozen calls are exactly the architect's and the translation's**; **on: one critic call per content attempt
  with its pinned prompt, a fresh id per attempt**; a CRITICAL from it repairs and a MAJOR passes; its call
  deferred → the job parks; its call invalid → an invalid attempt; its input is the real candidate pack. Re-run:
  `test_v3_episode_prompts.py`, `test_story_v3_plan_episode.py`, `X/unit/llm/`. **B-T6-g; lessons L7, L8, L16.**
- **P7: B-T5 — the restricted planning role.** The fixtures (`planning_login`, `planning_dsn` — default in the
  test module; a shared-conftest edit is a listed row), the grants and revokes, the negative and positive
  controls, the view guard, the probe, the source scan, and the two runs. Tests: new
  `X/integration/v3/test_b_t5_planning_role.py`. **B-T5, every clause.**
- **P8: B-T6 end to end + the composed staging path + the V1-unchanged sweep.** Tests: new
  `X/integration/v3/test_b4_end_to_end.py` — intake → propose → LOCK Approve (the real decision route) → bible →
  episodes 1..N through the staging worker's own two calls with **no scripting** → exactly one `story_v3.season_critic`
  QUEUED and still QUEUED after further cycles; the switch off and on end to end; a worker restart mid-chain: a
  fresh composition continues the chain to N; the staging app's own routes carry the path and add no route;
  `B_T5_CLAUSES` and `B_T6_CLAUSES` pin both maps in code (every clause has a case, every named test exists in its
  module); the V1-unchanged sweep (A1/A2/A3/B1/B2/B3 suites re-green; `make lint` + `make contracts-check`);
  the report's two clause → test mappings complete. `X/unit/api/test_serve_entries.py` stays **unedited** and
  green (53 routes, 22 V3). **B-T5 and B-T6, every clause named; lessons L1, L2, L18.**

## P0.5 — B2 carry-over (one commit, before P1)

B2 shipped under "ship and card" with seven BLOCKING findings open (`chains/b2fix2/REVIEW.md`; DECISIONS, 24 Nov
20:55Z). B4 runs on the same gateway and proposal code, so P0.5 fixes five (Opus ruling, 24 Nov 20:55Z; cards
#514–#516 track the five, #517 the moot pair). **Each gets a red-then-green test and
the smallest diff.** Tests: new `X/integration/v3/test_b2_carry_over.py` (through the real surfaces) and
`X/unit/pipeline/test_b2_carry_over_pure.py` (pure functions). Re-run after: `test_story_v3_propose.py`,
`test_v3_lock_decisions.py`, `test_v3_reopen_gate.py`, `test_b2_end_to_end.py`, `test_b3_end_to_end.py`,
`test_completion_seam.py`, `test_fence.py`, `test_runtime_lanes.py`, `X/unit/llm/`, `X/unit/pipeline/`.

1. **A terminal replay must not cancel a job whose later attempt is in flight** (fix2 REVIEW
   `handlers.py:673` → `handlers.py:694` at base; the seam `step.py:898-899`). Today the seam skips admission
   only for an in-flight replay, so a settled attempt 1 replayed while attempt 2 is `SUBMITTED` is fenced and the
   job cancelled with attempt 2 unsettled. **Requirement: attempt 2 is polled and settled before any admission
   fence refuses it.** Default fix: in `_begin_under_lease`, a begin that replays **any** operation the gateway
   already holds (every state but the two that rearm) is observation and skips the seam; the fence still runs
   before every begin or rearm that **starts** an operation. `S/llm/step.py` is A0's module: a listed row, with
   the seam's contract comment (`:737-748`) updated and A0's and A3's suites re-green. **If an A0 or A3 test pins
   the seam running on a terminal replay, do not weaken it — stop at that red test with NEEDS RULING.** Red:
   attempt 1 settled, attempt 2 in flight, the content revision moves; today the job is CANCELLED with attempt 2
   `SUBMITTED`; green: attempt 2's operation is `SUCCEEDED` and the job CANCELLED `STALE_CONTENT` with nothing
   written. B2's `test_a_stale_job_settles_its_in_flight_call_before_the_fence_refuses` stays green unedited.
2. **Normalization must keep the digits that carry meaning** (`story_v3/propose.py:159`: `_SLOT_NUMBER` strips
   every digit, ASCII and Thai). `0 survivors` and `10 survivors` are different stories. **The trap:** B2's pinned
   twin case `[slot-number]` (`test_story_v3_propose.py:1578-1655`: the same body with 1 against 2 in several
   fields) must stay green **unedited**. Default rule: digits are kept; two bodies that differ only in digit runs
   are one story indexed twice only when the differing runs are a **slot index** — within each body the same value,
   the two values distinct small ordinals 1–3 (a round has 2–3 proposals; Thai digits compared by value). Red:
   the meaning twins are refused today. Green adds the cases `0`/`10 survivors`, `3`/`30 days`, `1997`/`2003`
   (and the Thai-digit twin) as distinct.
3. **The validator rejects identical bodies however they are titled** (fix2 REVIEW `mocks.py:134`; the validator
   is `propose.py:155-162`, `:214-223`). `Proposal I` and `Proposal II` are not two options. Default: a standalone
   Roman-numeral token is slot decoration, like the single-letter label B2 already sets aside. Red: the titled
   twins land today; green: refused as "not materially distinct"; the control — two proposals whose titles differ
   by a word stay distinct.
4. **The Revise command refuses duplicate note keys within one command** (fix2 REVIEW `propose.py:198`; the
   mechanism is `UNIQUE (approval_event_id, note_key)`, `M/0030_v3_tracks_and_gates.sql:183`). **The trap:** in
   A1's decide flow the recorder inserts the notes at step 7 (`v3_gates.py:468`) **before** the handler callback
   at step 8 (`:479`) — a check in B2's `_revise` (`lock_gate.py:223-283`, where the note cap lives) would never
   run. The refusal must sit **before** `record_v3_decision`: default — `build_b2_decision_service`
   (`lock_gate.py:311-325`) returns a B2 subclass of `V3DecisionService` whose `decide` refuses exact duplicate
   `note_key`s with `SchemaInvalid` naming them, then delegates. Keys that differ and only normalise alike stay
   allowed (B2's `test_suffixed_duplicates_and_repeated_keys_resolve_to_their_own_notes`, unedited). Red: the
   decision fails on the database constraint today; green: `SchemaInvalid`, no approval, no note, no job, the
   activation still open. **No edit to A1's `S/core/`, and no database uniqueness error.**
5. **The mock reads the selected count from the structured field** (fix2 REVIEW `mocks.py:131` → `mocks.py:230`;
   the read at `:232`). An idea containing `=== END INTAKE ===` cuts the block before the template's count line.
   Default: the count is read from the template's own three-line tail — the count line, `=== END INTAKE ===`, the
   blank line, the REVISION NOTES header (`prompts_b2.py:74-77`) — matched as **one** unit that must occur
   **exactly once** (the template always renders it once; a forged copy inside untrusted text makes two, and an
   ambiguous prompt is never guessed: no count, so C-M15 fails loudly if the selected count differs). Red: 20
   selected and the marker in the idea → three 24-episode proposals and LOCK closed today; green: proposals of 20
   and LOCK open. B2's `test_the_mock_reads_the_selected_count_from_the_prompt_field_not_the_idea` stays green
   unedited.

**Moot, not fixed:** `propose.py:309` and `propose.py:218` — replay hash conflicts for prompts frozen under
unreleased B2 commits. Ruling (24 Nov 20:55Z): prompt-pin replay compatibility starts at the first release, so no
pre-release frozen request must replay. **Do not rebuild, special-case or "fix" either.** They are in "Not in B4".

## P0.6 — B3 carry-over (one commit, after P0.5, before P1)

B3 shipped under "ship and card" with three BLOCKING findings still open after its one fix round and check
(`chains/b3/CHECK.md`; DECISIONS, 25 Nov 19:50Z). B4 runs on the same scheduler, reconciler and bible code, so P0.6 fixes
all three. **Each gets a red-then-green test and the smallest diff.** Re-verify each anchor at the base first (they are
at B3's shipped head, which is B4's base). Tests: add them to `X/integration/v3/test_b3_carry_over.py` and, where the
logic is pure, `X/unit/pipeline/test_b3_carry_over_pure.py`. Re-run after: `test_b3_end_to_end.py`,
`test_b2_end_to_end.py`, `X/unit/pipeline/`, `X/unit/llm/`, and B3's bible/critic/tier test files.

1. **Recovered results keep their real provenance** (CHECK `pipeline/world.py:407`). The scheduler records a
   recovered mock result as `LIVE_PROVIDER`, while the worker records the same B3 call as `FAKE_SYNTHETIC`, so a
   restart changes the persisted provenance. **Requirement:** the provenance written on recovery equals what the worker
   would write for the same call: it comes from the frozen request or the gateway that produced the result, never a
   constant. Red: a B3 call settled by the scheduler's recovery after a worker restart is `LIVE_PROVIDER` in
   offline/mock mode. Green: it is `FAKE_SYNTHETIC`, the same as the worker path. A live-mode control stays
   `LIVE_PROVIDER`.
2. **A frozen request is not proof of submission** (CHECK `pipeline/handlers.py:131`). If the worker dies after
   persisting the request but before the gateway's `accept`, reconciliation today records `SUBMITTED`, and the
   replacement worker can consume a fabricated `DONE` result. **Requirement:** a call is `SUBMITTED` only when the
   gateway's accept is recorded. With a frozen request and no accept record, the call is re-admitted as not yet
   submitted: it goes through the admission fence and is submitted once. It is never settled from a result the
   provider never produced. Red: kill between persist and accept → today the call is `SUBMITTED` and a `DONE` result is
   consumed. Green: the call is submitted exactly once, then settled; there is no `DONE` without an accepted
   submission. Keep the at-most-once guarantees of B2 fix2 F1/F2 green, unedited.
3. **A valid approved proposal never collides with the offline generator's fixed extra key** (CHECK
   `story_v3/bible_critic.py:539`). An approved proposal may name a character `market-crowd`, which equals the offline
   generator's fixed extra key. The generator repeats the collision on all three attempts, so the critic blocks the
   bible after a valid LOCK approval. **Requirement:** the offline generator derives extra keys that cannot equal any
   principal key in the approved proposal (e.g. it skips or suffixes a taken key), and the critic still rejects a real
   duplicate (the B3 tiers.py:222 lesson stays). Red: a proposal with a `market-crowd` principal → the bible is
   blocked today. Green: the bible passes with distinct keys, and the duplicate-key negative control is still refused.

Commit: `fix(microdrama): b4 p0.6 - b3 carry-over findings`. Cards track them for the record (filed by the
orchestrator); the build fixes them here.

## B-T5 clause → package map (the report restates this with file :: case)

| B-T5 clause | Package |
|---|---|
| 20 and 30 complete episodes planned | P7 (on P1's mocks, P4's handler, P5's join) |
| … with no asset, wardrobe-assignment, identity-lock or voice rows in the database | P7 (the seven tables asserted empty through the fixture connection, before and after each run) |
| every planning connection runs under the restricted DB role | P7 (one `Database` on the role's DSN feeds the whole composed planning world) |
| … with no privilege on the exact tables (the seven) | P7 (`REVOKE ALL` on exactly those; `has_table_privilege` false) |
| denial is verified with negative controls | P7 (an actual SELECT raises 42501; positive controls; the view guard) |
| a forbidden read under the role raises and fails the planning job | P7 (the probe: a wrapper's forbidden read fails the job, nothing written or continued) — which the two runs observe as "planned" |
| the statement-capture clause is dropped (OB-16 (a)) | — no driver wrapper, no SQL capture (the note says so) |
| the V3 writer opens no such table | P7 (the runs succeed under the role; the source scan over `S/story_v3/`) |

## B-T6 clause → package map, with the split

Clauses B2's and B3's builds already test on **their** surfaces stay theirs; B4 re-proves each on **its own**
three calls, and owns outright the clauses nothing has tested yet.

| B-T6 clause | Already tested by | B4's step → package |
|---|---|---|
| a crash mid-call resumes by `logical_call_id`, no second model call | B2 fix2 (`test_story_v3_propose.py:1424`: a fresh worker polls an earlier worker's submitted call); B3 (`test_story_v3_bible.py:313`, `test_story_v3_promote_profile.py:737`: the commit-boundary replay); B2's own crash test is an open card | B4: mid-call resume and the boundary replay on the architect, translation and critic calls → P4, P5 |
| invalid output → a new attempt | B3 (`test_story_v3_bible.py:1012`) | B4: each of its three calls → P4, P6 |
| `QUOTA_5H` → `WAITING_QUOTA` with `retry_at` | A1's view (`test_track_waits.py:162-172`); B3's handler-level park (`test_story_v3_bible.py:855`) | B4: through `plan_episode` on each call → P4, P6 |
| provider-reason refusals → `WAITING_PROVIDER` (C-N16) | A1's view only | B4: through `plan_episode` → P4 |
| a stale fence result is quarantined | B2 (`test_story_v3_propose.py:721`), B3 (`:428`) | B4: never written as the current pack, no continuation, the evidence kept; the call settled first → P0.5, P4 |
| runtime band, recap and CTA limits | B1's constants (`test_v3_story_contracts.py:70-76`) and `_pack_rules` | B4: each limit at its boundary, and an out-of-band output as an invalid attempt → P2, P4 |
| the episode critic default-off, on when `MICRODRAMA_V3_EPISODE_CRITIC` is set (C-M14) | nothing | **B4 only** → P6, end to end P8 |
| every `FrozenLlmCall` carries a `prompt_ref` in `v3_llm_prompts` and re-renders byte-for-byte (OB-3) | B2's and B3's own oracles (B3's helper skips B2's calls, `b3_support.py:80-112`) | B4: its three calls (P1, P4, P6); a B4 oracle that maps **every** `story-v3-*` call kind of B2–B4 and skips none, autouse in B4's files → P4, P8 |
| two concurrent completions of the last members → exactly one continuation | **nothing** (B2's and B3's joins are single-member) | **B4** → P5 |
| process death at the commit boundary leaves no half-finished join | B2 (`test_completion_seam.py:186`), B3 | B4: its own completion, and mid-chain → P4, P5 |
| a failed or cancelled sibling never satisfies the join | **nothing** | **B4** → P5 |
| a handler returning `CompletedInTransaction` is never finished twice | B2 (`test_completion_seam.py:76`) | B4: its handler through the real runtime → P4 |
| the lock tracer records the §7.1 chain with no LO-1/LO-5 event (OB-1) | B2 (`test_lock_order.py:2972`), B3 (`:3116`, `:3260`) | B4: its chain → P4, P5 |

B5 keeps the three join clauses (concurrent completions, death at the boundary, failed or cancelled siblings)
green on its own fan-in joins (the `promote_profile` join, the repair-round join); they stay B-T6's clauses,
gated here.

## Lessons from B2's and B3's reviews — explicit checks for B4's own surfaces

Each is a **requirement** on B4's own surfaces with the test that proves it. B2's and B3's own code paths are
not fixed here beyond P0.5 — their open items are cards.

| # | Source — what was found | B4's requirement | Proof → package |
|---|---|---|---|
| L1 | B2 review `api/serve.py:65` — the staging app dropped composed services | B4 adds **no route and no command**. Its handler is served where the staging worker composes it: `build_handlers(world)` registers `story_v3.plan_episode` and `world.runtime`'s `v3_job_types` declares it | `X/unit/api/test_serve_entries.py` (unedited, green — 53 routes, 22 V3); T029; `test_story_v3_plan_episode.py::test_the_plan_job_becomes_claimable_once_its_handler_is_registered`; `test_b4_end_to_end.py` → P4, P8 |
| L2 | B2 review `handlers.py:648`; fix2 F1; B3 review `handlers.py:681` — calls never settled; a restarted worker could not poll; the reconciler's empty gateway | The lane gateway settles **every** B4 call kind with a valid mock for that kind — a proposal, bible or profile output never answers an architect call; scripted records keep control; the result is a pure function of the persisted frozen request, so **a worker built from nothing polls a call an earlier worker submitted, and a restart mid-chain continues the chain to N**; B4's kinds ride the reconciler gateway the B3 fix establishes | `test_v3_episode_prompts.py::test_the_lane_output_dispatch_answers_each_call_kind`; `test_story_v3_plan_episode.py::test_an_unscripted_call_completes_for_each_b4_kind`, `::test_a_fresh_worker_polls_a_call_an_earlier_worker_submitted`; `test_b4_end_to_end.py::test_a_restarted_worker_continues_the_chain` → P1, P4, P8 |
| L3 | B2 review `commands.py:281`, `v3_api.py:264`, `jobs.py:1552` — resubmission created twice | Every B4 write path is idempotent under resubmission: a Retry double-click creates **one** replacement; a recovered completion writes **one** pack version, **one** continuity version, **one** critic report and **one** continuation; a round produces one terminal job; `register_b4_prompts` twice conflicts nothing | `test_story_v3_plan_episode.py::test_a_repeated_retry_creates_one_replacement`; the crash tests' "exactly one" counts; `test_v3_episode_join.py`; `test_v3_episode_prompts.py` → P1, P4, P5 |
| L4 | B2 review `core/jobs.py:1552` — Retry reused the failed generation's call ids | `story_v3.plan_episode` binds its replacement factory in **both** compositions; the real `retry_failed` yields fresh `logical_call_id`s, an unchanged `logical_work_id`, `replaces_job_id`, a preserved `causation_id`, the same pins | `test_story_v3_plan_episode.py::test_the_operators_retry_routes_through_the_plan_replacement_with_fresh_call_ids`, `::test_both_compositions_bind_the_plan_replacement` → P4 |
| L5 | B2 review `core/jobs.py:1174` — `finish_in` bypassed the name-ownership check | B4's completion calls the shipped `finish_in` — never a copy, never `finish_with_operation`, never a direct status write — and the seam code is not edited | `test_story_v3_plan_episode.py::test_the_episode_completion_refuses_a_worker_that_lost_its_name_lock` → P4 |
| L6 | B2 review `handlers.py:645` — no admission fence; a late stale result started another attempt | The completion fence refuses a stale episode result (nothing written, no continuation), and B4's handler rides the composed `story_step` with `admission=story_admission`, so a repair attempt on content that moved during an external wait never starts | `test_story_v3_plan_episode.py::test_a_stale_episode_result_is_never_written_as_current`, `::test_the_composed_story_step_fences_a_plan_repair_attempt_on_stale_content` → P4 |
| L7 | B2 review `story_v3/propose.py:197` — the code's prompt version rendered | Each of B4's calls resolves the step input's **pinned** version, never the code's current constant; a hash mismatch is `Conflict`; a missing pin is refused before any model call; **every** `FrozenLlmCall` in B4's tests passes the OB-3 oracle | `test_story_v3_plan_episode.py::test_the_handler_renders_the_pinned_prompt_refs_and_refuses_a_tampered_pin` (three registered versions; the job pinned to v1 renders v1 for each call); the autouse oracle → P1, P4, P6 |
| L8 | B2 review `handlers.py:661` — the critic's corpus was always `None`; B3 L8 | **Every critic and prompt input is the real record.** The critic reads the sealed candidate, the real previous state, the real predecessor pack at `recap_source`'s version and the bible at the job's `bible_version`; the frozen critic prompt carries the candidate pack's text; the architect prompt carries the real previous state and the predecessor's beats; nothing renders as an empty block; an unresolvable input is refused, never guessed | `test_v3_episode_critic.py` (mutation sensitivity); `test_story_v3_plan_episode.py::test_the_frozen_architect_prompt_carries_the_previous_state_and_the_season_plan`; `test_v3_episode_critic_switch.py::test_the_frozen_critic_prompt_carries_the_candidate_pack` → P2, P3, P4, P6 |
| L9 | B2 review `prompts_b2.py:183` (a card) — chained substitutions rewrote markers inside inserted text | B4's renders substitute in **one** pass: an input containing `{{…}}` markers reaches the model verbatim | `test_v3_episode_prompts.py::test_render_never_rewrites_markers_inside_inserted_text` → P1 |
| L10 | B2 review `test_story_v3_propose.py:489` (BLOCKING[test], a card) — the crash test had no settled LLM result | B4's crash tests drive the **real handler** until the model results are persisted and settled, **then** die at the boundary; recovery = lease expiry → requeue → a fresh claim by a healthy runtime, which replays the settled output with **no second model call** and completes exactly once | `test_story_v3_plan_episode.py::test_death_at_the_commit_boundary_replays_the_settled_output_exactly_once`; `test_v3_episode_join.py::test_death_mid_chain_replays_and_continues_exactly_once` → P4, P5 |
| L11 | B2 review `review/v3_api.py:239` (a card) — manual JSON coercion in a route | **Does not apply:** B4 adds no route. Do not fix B2's site here | — (say so in the report) |
| L12 | B2 fix2 F2; fix2 review `handlers.py:673` | A late result for superseded content is refused **only after** its call is polled and settled — on the architect, the translation and the critic call | P0.5 item 1 (the shared seam); `test_story_v3_plan_episode.py::test_a_stale_job_settles_its_in_flight_call_before_the_fence_refuses` → P0.5, P4 |
| L13 | B2 fix2 F3; fix2 review `mocks.py:131` | A mock reads **structured fields, never the operator's free text**. B4's mocks read only template-owned structure (`> ` value lines and their labels); a forged marker — `=== END INTAKE ===`, a call marker, a label — inside any input changes neither the dispatch nor a mock's reading | `test_v3_episode_prompts.py::test_a_forged_marker_in_an_input_changes_no_dispatch_or_reading`; P0.5 item 5 → P0.5, P1 |
| L14 | B2 fix2 F4; fix2 review `mocks.py:134`, `propose.py:159` | Distinctness and validation compare **substance**, not ids or slot labels. On B4's surfaces: the handler mints every demand id from keys and trusts no model-supplied id; distinct speakers are counted by demand id; the translation must cover every architect `line_id`; a colliding key is refused by a named error | `test_v3_episode_assembly.py`, `test_story_v3_plan_episode.py::test_a_translation_naming_other_line_ids_is_refused`; P0.5 items 2 and 3 → P0.5, P2 |
| L15 | B2 fix2 F5; fix2 review `propose.py:198` | **No operator note or input is ever dropped silently.** B4 has no note input; its analogue: an output field the handler would drop is refused (`additionalProperties: false` and named errors), and the chain plans **exactly N** episodes — N from the approved proposal, which C-M15 made equal to the operator's selected count | `test_story_v3_plan_episode.py::test_an_unknown_output_field_is_refused_never_dropped`; `test_v3_episode_join.py` (the chain's length at N = 20 and N = 30); P0.5 item 4 → P0.5, P1, P4 |
| L16 | B2 fix2 F6 | **One prompt pin plus one logical call id always renders the same bytes.** B4's renders are pure functions of stored content: no clock-, version- or record-id-derived value enters a prompt; the oracle re-renders every frozen call; the moot pair is not rebuilt | `test_v3_episode_prompts.py::test_each_render_reproduces_the_registered_prompt_byte_for_byte`; `test_story_v3_plan_episode.py::test_a_recovered_handler_re_renders_the_frozen_bytes` → P1, P4, P6 |
| L17 | B3 review `lock_gate.py:212` — a pin resolved against a registry the production app never seeded | B4's prompts are registered at **every** composition that can reach a B4 pin resolver — beside each `register_b3_prompts(db)` call site the B3 fix leaves — so a world built from nothing resolves them before any enqueue pins them | `test_v3_episode_prompts.py::test_each_composition_registers_the_b4_prompts` (enumerate the call sites by grep at your base) → P1 |
| L18 | B3 review `handlers.py:681` — the reconciler could not reconstruct accepted calls | B4's three call kinds are covered by the reconciler test the B3 fix round adds (read it at your base; extend its parametrization or add the B4 twin) | `test_b4_end_to_end.py::test_the_reconciler_reconstructs_b4_calls` → P8 |
| L19 | B3 review `tiers.py:222` — duplicate keys, a key shared by an extra and a principal | B4's key → demand resolution refuses an ambiguous key with a named error before any model call; it never resolves by position | `test_v3_episode_assembly.py::test_a_colliding_key_is_refused[extra-extra\|extra-principal]` → P2 |
| L20 | B3 review `bible.py:799` — a decision keyed on the track state alone | B4's join keys on the **persisted round** — the carrier and the member ledger — never on the planning state or on `episode_count` alone for a scoped round | `test_v3_episode_join.py::test_a_scoped_round_stops_at_its_last_member` → P5 |
| L21 | B3 report findings 5 and 9 — random job order under the fake clock; `BLOCKED (failed)` needs a logical work id | B4's tests order jobs through `b3_support.jobs_in_enqueue_order`; every B4 enqueue carries its `logical_work_id`, so a failed episode shows `BLOCKED (failed)` | `test_story_v3_plan_episode.py::test_a_failed_episode_shows_blocked_failed` → P4, P5 |
| L22 | B3's fix round and check — `chains/b3/FIX1_FINAL.md`, `CHECK.md` | At Step 0 read both. **Mirror every lesson they add on B4's own surfaces as a requirement with a test**, and list each in the report's lessons table as L23 onward. If a file does not exist at your base, say so in the report | → the packages they touch |

The anchors in the **Source** column are the reviews' own, at the heads they reviewed (`5986b2e` for B2's review,
`888e25c` for B3's review, each check at the head it checked) — they locate the finding, not your base; Step 0's
drift table maps the ones P0.5 acts on.

Findings to **record, not fix**, under "Findings" for the orchestrator's cards: an episode job CANCELLED for stale
content (not FAILED) has no Retry path and projects no wait (the class of B2's report finding 7 and B3's finding
1); a `plan_episode` job with a missing or tampered pin can never succeed and its Retry repeats the failure (B3
finding 2's class).

## Not in B4 (do not start these)

Build-readiness points owned by B5–B6 or already shipped, the spec's cuts, and the rulings:

- **(4)'s edges**: `IDEA → PROPOSED` and `LOCKED → BIBLE` shipped (B2, B3); **`BIBLE → PLANNED` is B5's**. B4
  activates none.
- **(5) `create_v3_season_in`** — B2 shipped it. **(6) The CD7 `cast_v3.enter_casting` enqueue** at STORY LOCK
  Approve — **B5**.
- **(8) The B-T1/B-T2 no-drift oracle** — B1's gate; B4 must simply not regress it (the chain's verify runs
  `make contracts-check`; do not touch the V1/V2 contract modules, any B1 record model beyond the additive
  optional step-input fields, or any applied migration byte).
- **B5's packages** (gates B-T7..B-T10): the season critic and **its handler and prompt** (B4 enqueues the job
  and leaves it QUEUED, unpinned); repair rounds and the six/seven-episode boundary; **closure revalidation**
  (§5.5); the demand list (including the `EXTRAS_ROLE → CHARACTER` merge, C-M7); `StoryLockBindingV3`; the STORY
  LOCK handler, episode rows and `v3_episode_story_bindings`; tier revalidation through the `TIER`-targeted
  Revise and `apply_tier_update`; the promotion caller, the `promote_profile` fan-in join and finalization
  (PB-13); a `story_v3.bible` round *k+1`; §6.2's season rules; **every producer of a later `plan_episode`
  round** (a Revise's noted packs, a repair round's re-plans) and their tests; `reopen_v3_gate` at the STORY LOCK
  gate; migration B-6 (**0084** — B5's). B4's critic implements §6.1 only; B5 re-runs it against the final set.
- **B6**: tabs 1–3 (B-T12), including the episode progress denominator (R-3.6's UI).
- **Post-pilot B7** (§20 "Deferred after the pilot"): the extension flow (`create_extension`, PB-8/PB5-4/PB-9/PB-7,
  migration B-5, B-T11), `replace_v3_intake`, the standalone `edit_tier`, `reopen_v3_gate`'s extension scope.
- **The moot pair (ruling, 24 Nov 20:55Z; card #517):** `story_v3/propose.py:309` and `:218` — replay hash
  conflicts for prompts frozen under unreleased B2 commits. Prompt-pin replay compatibility starts at the first
  release. Not fixed, not worked around.
- **A production DB role for planning.** B4 owns no migration: the test fixtures create the role; the production
  role is a report proposal under "Pending-ruling items", never a migration, a deployment change or a DSN edit.
- Also not B4's: B2's remaining open card items (its crash test, the `v3_api.py:239` and `prompts_b2.py:183`
  sites); B3's own recorded findings (the stale-cancelled job, the pinless Retry, the bible critic's MAJOR and
  MINOR evidence, the `BACKGROUND` reading, the Joey digest's rights reading — still open from B3); any consumer
  migration (D/E/F own their moves to the V3 reader); any edit to `LOCK-ORDER.md`, `v2_contract_documents`, the
  V1/V2 contract modules, A1/A2/A3 behaviour, the D5 seam code (`S/core/jobs.py`, `S/workers/runtime.py`), any
  applied migration byte; the UI.

## Migrations

**B4 owns none.** §2.4 allocates 0080–0083 to B1 (shipped) and 0084 to B5 (B-6); B-5 is cut with the extension
branch (B7's). Everything B4 persists into already exists (B1's `v3_story_documents`, `v3_llm_prompts`, the
generation rounds). **The restricted role comes from test fixtures only** — precedent `X/conftest.py:127-144`; no
migration, no role in any `M/` file. Re-audit the tail at your base and record it in the report. **If B4 seems to
need a migration — or any change to a generated contract (`make contracts-check` no longer 146 / 118 / 190) —
stop with NEEDS RULING**: report it, say it in the final message, build nothing. Do not renumber, do not allocate,
do not edit any applied migration byte.

## Lock rows and shared registries

- **No `LOCK-ORDER.md` edits.** v1.4.1 already carries the (v1.4, B) guard row for B4's document writes, and OB-1's
  completion chain uses existing §2 ranks only. B4's transactions, each citeable in v1.4.1's vocabulary: the
  episode completion = **#2a** the scope track FOR UPDATE → the fence (SHARE, re-entrant) → **no #4** (nothing
  advances, no gate opens) → **#5** its own job row via `finish_in` (FOR UPDATE first; never `lease_guard` SHARE
  first, LO-5) → the L27-guarded documents → the join's plain reads → the continuation `enqueue` (INSERT; its fence
  SHARE re-entrant; `seasons` is a plain read there, `jobs.py:566`) → the L2 outbox leaf last; each replacement
  factory = inside `retry_failed`'s own transaction under the scope track it locks (B2's F3 shape); prompt
  registration = its own short transaction (unguarded). If any B4 transaction cannot be expressed in v1.4.1's
  ranks and guards, that is a red test + finding; **propose the row in the report** under "LOCK-ORDER proposals"
  (expected: none — say so explicitly).
- **Shared surfaces** (every edit listed in the report under "Shared-registry edits"; each strictly additive):
  `S/contracts/v3_story.py` (the three optional pins and the two carrier fields on `PlanEpisodeStepInput` only),
  `S/story_v3/bible.py` (`_enqueue_episode_one`'s three pins — B3's file, nothing else), `S/config.py` (the one
  field and its `from_env` line), `S/pipeline/world.py`, `S/pipeline/handlers.py`, `S/pipeline/mocks.py`,
  `S/api/compose.py` (registration, the binding, the declared types) and — only if the per-kind dispatch needs it —
  an additive change to `S/testing/fakes/llm_gateway.py`. **P0.5's rows, each with its reason:** `S/llm/step.py`
  (the seam's replay condition), `S/story_v3/propose.py` (the distinctness rule), `S/story_v3/lock_gate.py` (the
  duplicate-key refusal). **Expected untouched:** `S/core/jobs.py`, `S/workers/runtime.py`, `S/api/serve.py`,
  `S/review/v3_api.py`, `S/contracts/v3.py`, `S/contracts/jobs.py`, `S/core/` (every module), `S/story/` (import
  only), `S/story_v3/prompts_b2.py` and `prompts_b3.py` (B2's and B3's registered literals), `bible_critic.py`,
  `tiers.py`, `promote_profile.py`, `demands.py`, `S/core/v3_tracks.py` (no edge), the record models beyond the
  step-input additions, `tests/lock_tracer.py` (only if the note pins a registration change — expected none). If
  one of these needs an edit, it is a listed row with the reason.
- **Shared test files** (additions beside existing cases — never a weakening; each a listed row):
  - `X/unit/pipeline/test_pipeline_world.py` — the T029 subtraction narrows to the still-handlerless one
    (`{"story_v3.season_critic"}`); its positive set gains `story_v3.plan_episode`.
  - `X/integration/v3/test_story_v3_bible.py:197` — the absence pin `"prompt_ref" not in
    PlanEpisodeStepInput.model_fields` **flips to a presence pin** (the three pins, stamped at that enqueue).
  - `X/integration/v3/test_b3_end_to_end.py` — its `_composed` (`:74-80`) composes the handler set **without**
    `story_v3.plan_episode` (one line, with a comment), so its five QUEUED pins, its call kinds and its documents
    stay exactly as written: the test predates B4's handler, and the full composed chain is B4's own end-to-end
    proof. **Never a deletion, a skip or a weakened assertion.** (A stronger form — letting that file run the
    chain — is the note's to pin; either way it is listed.)
  - `X/integration/v3/test_lock_order.py` — the episode completion chain's conformance, its LO-3 negative control
    and its "no #4" probe, appended.
  - `X/integration/v3/test_commands.py` and `X/unit/api/test_serve_entries.py` stay **unedited** (B4 activates no
    edge and adds no route); `X/integration/v3/test_discriminator.py` stays unedited.

## Where you work

Worktree `/root/AIVORA/drama-box/.scratch/b4-episode`, branch `feat/b4-episode`, created by the launcher from the
shipped `feat/b3-bible` head. HEAD is that head; do not rebase, merge or move the branch.
- Commit on top. Never amend. The launcher symlinks `microdrama/.venv` (→
  `/root/AIVORA/drama-box/microdrama/.venv`); if it is missing, create that symlink and never stage it.
- **No stash** (shared stacks across worktrees); WIP goes in scratch-branch commits (`wip/b4-p<N>-red`),
  recorded without moving HEAD (B3's form: a temporary index built from HEAD plus the test files, committed with
  `git commit-tree` onto the scratch branch and `git update-ref`) or on the scratch branch itself.
- **Resume:** write `b4-build-REPORT.md` first, with a "Resume here" section, and update it
  before every commit. If it exists, resume from it. The report lives in the main checkout's
  `v3-workflow/` (`/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/b4-build-REPORT.md`); you do not
  commit it, and you do not commit `B4-design-note.md` or any other doc.

## Test rules

- **Tests first.** Before each implementation, record a red line per test, using a WIP commit
  on a scratch branch, **never a stash**. Record the exact node ids. A test added after its fix is
  already in the tree is proved red against a pristine export, not by reverting files:
  `mkdir -p /tmp/claude-0/b4-basetemp/head && git archive HEAD microdrama/src microdrama/migrations
  microdrama/contracts microdrama/deployment microdrama/evidence | tar -x -C /tmp/claude-0/b4-basetemp/head`,
  copy the final test files in, then pytest with
  `-o pythonpath=/tmp/claude-0/b4-basetemp/head/microdrama/src`. **A red line is behavioural** — a failing
  assertion or a wrong outcome — never an `ImportError` or `AttributeError` for a symbol the base lacks; where the
  base has no entry point at all, say so beside the red line.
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
  `--basetemp=/tmp/claude-0/b4-basetemp` (an absolute path). No interactive pytest flags.
  `make lint` before every commit (unmasked — never `make lint | tail`). `make contracts-check`
  after every contract-touching commit.
- **Gates through `make`, never through a pipe.** `microdrama` is imported from `src` through pytest's
  `pythonpath` and the Makefile's `PYTHONPATH := src` — a bare `.venv/bin/python -m
  microdrama.contracts.build --check` fails with `ModuleNotFoundError` while every test is green. Run
  `make contracts-check` / `make lint` as the Makefile defines them, redirect to a file, and state a
  gate passed only from its own output line ("…; OK", "All checks passed!") — never from `$?` after a
  pipe (that is `tail`'s status).
- **Host lessons from the B2 and B3 builds and fix rounds (24–25 Nov), all measured on this host:** chain at most ~45
  minutes of batches per background command, each batch its own log and a one-line summary (`rc`,
  seconds, pytest's last line). A background batch in a headless build cannot be awaited by ending the
  turn — block on its process (`tail --pid=<pid> -f /dev/null` under a `timeout`, repeated while it
  returns 124); no sleep or until loops. Give each `systemd-run` unit a recognisable `--unit=b4-*`
  prefix and start no batch while one of yours is still active (a stray unit trips the next batch's
  test database, and a stray cannot be stopped from inside the build). Pass targeted test files to
  pytest in the suite's own alphabetical order (a hand-ordered list hit an order-dependent leak on
  24 Nov). A 300 s per-test timeout under host load is a load flake until the same file passes solo.
  `tests/unit/editing` is the slow directory (four ~110 s cases): split it most.
- **Offline only. No paid call, no cloud resource, no public action — in code and tests
  alike.** Every B4 test uses A0's fake gateway / fake `LlmStep` adapter with scenario scripts
  (valid, invalid, refused, deferred, crash mid-call). No B4 test calls `claude`, ai-route or the
  network. No pushes, merges, service restarts or deletions (`rm`). Never print environment
  variables, keys or tokens. No domain or deployment actions. `rm` is refused by the chain's
  safety path.
- At the z.ai limit or a 429: stop clean, commit green work, and update "Resume here".

## Report

`/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/b4-build-REPORT.md`, containing:
- the base SHA (`git rev-parse HEAD` at start) and a status table per package (commit);
- red and green lines with exact node ids;
- **the P0.5 table** — each of the five findings: its red line on the base, its fix, its green test, and the
  B2 tests that stayed green unedited;
- **the B-T5 clause → test mapping and the B-T6 clause → test mapping** — every clause, each naming its file and
  cases, and the split restated (which clause B2's and B3's builds already test, where);
- **the B-T5 DB-role mechanism as built** — the role, the fixtures, the exact grants and revokes, the connections
  that ran under it, the controls, the probe, and each run's measured duration;
- **the lessons table L1–L22** — each check's test (or its "does not apply"), plus L23 onward from B3's fix and
  check;
- **the migration tail re-audit** (expected: unchanged, 0080–0083, none added) and the contracts line
  (expected: 146 / 118 / 190, unchanged);
- **Design-note edits** — every place the build pinned something `B4-design-note.md` left open;
- **Hand-off seam points for the next briefs**, each with `file:line`: the `story_v3.season_critic` enqueue site
  B5 pins its prompt at; the round carrier and the cause rule every later-round producer must follow; the
  next-critic-round resolver; the continuity derivation and the per-episode critic function B5's season critic
  and closure revalidation read; the episode critic reports' shape;
- **LOCK-ORDER proposals** (expected "none" — say so explicitly, or the rows);
- **Shared-registry edits** (every file + row);
- the anchor drift found re-verifying this brief's line refs (Step 0), and the handling of each of the
  twenty-two facts;
- deviations; findings (anything B4 needs from the spec, the notes or B1's, B2's and B3's builds that they lack);
- **Pending-ruling items** (expected: the production planning role; what "checks EN" does with a mismatch; the
  episode critic's model role; the light-state table — none other unless a stop was hit);
- "Resume here".

Top marker when done (its own line within the report's first 12): `B4: ALL PACKAGES DONE`.
Final message: one line per package (commit and what it proved), then the final test counts.

# B2 build report — intake, `story_v3.propose`, the LOCK handler, the D5 seam

B2: ALL PACKAGES DONE

B2 FIX ROUND (24 Nov 2026): DONE — commit `c93e464` on `feat/b2-intake`, twelve findings,
twelve tests, full sweep green. See "Fix round" at the end of this file.

Builder: GLM (this file is the resume point; update before every commit).

**Base SHA (Step 0, `git rev-parse HEAD` at start): `3a15518c4a1f799387f120d03fc45a8a922dd8c1`**
(launcher head; matches the brief's `3a15518`). Worktree
`/root/AIVORA/drama-box/.scratch/b2-intake`, branch `feat/b2-intake`. Never rebased/merged.

## Status

| Package | What | Commit | State |
|---------|------|--------|-------|
| P0 | design note (`B2-design-note.md`, not committed) + Step 0 anchors + tail re-audit | — | done |
| P1 | `create_v3_season_in` + `submit_v3_intake` + Mode A refusal | red `064d466` → green (below) | green |
| P2 | D5 seam primitives (`CompletedInTransaction` + `finish_in`) | red `414d211` → green `1f5d637` + style `a575676` | green |
| P3 | proposal prompt + `story_v3.propose` + screening + edge + completion | red `1d775af` → green `d693064` | green |
| P4 | the LOCK handler | red `51f986f` → green `c0cb7ea` | green |
| P5 | `reopen_v3_gate` at the LOCK gate | red `58686c2` → green `8a670e7` + style `462e936` | green |
| P6 | B-T3 end to end + V1-unchanged sweep | e2e `35a4978`; fixes `ecb423c`/`89b70f6`/`5986b2e` | green |
| Fix round (24 Nov) | the review's twelve BLOCKING findings at `5986b2e`, one test each | `c93e464` (tests and fixes in one commit) | green |

## Resume here

**FIX ROUND (24 Nov 2026): DONE.** Commit `c93e464` (`fix(microdrama): b2 fix round - the
review's twelve BLOCKING findings`) sits on `feat/b2-intake` on top of `5986b2e`; the tree
is clean; nothing was pushed, merged or rebased. The twelve tests are red on a pristine
`5986b2e` export and green on the commit; the full sweep ran once on it (5,051 passed, 0
failed — "Final sweep" below) and `make lint` + `make contracts-check` are green. Nothing is
pending from the builder. The next step is the chain's: the Codex check of these twelve
findings only, then ship or stop for the operator. The chain's verify (`make check` + V1
`make pilot`) has not been run here, per the brief.

**One card for the orchestrator to file:** "Findings" 7 below — an UNVERIFIED follow-up the
fix round raised and did not work (the memory service was at its connection limit, so
`save_task` could not file it).

**Build (23 Nov): B2: ALL PACKAGES DONE.** All packages were committed on `feat/b2-intake` (then HEAD `5986b2e`);
the full sweep is green; the report is complete. Nothing pending. The chain's verify
(`make check` + V1 `make pilot`) is the orchestrator's gate — not run here, per the brief.

**Final sweep counts** (each batch complete on the final tree):

- `tests/unit` by directory: analytics+api+budget+community **405**, contracts+core
  **505**, editing **106**, llm+memberships **192**, qa **186**, pipeline+publishing
  **407** (post-fix: pipeline 136 + publishing 271), references+registry+research+
  scaffold+story **510**, rendering **562**, review+testing_harness+workers+lock_tracer
  **585** — **3,458 passed**
- `tests/integration/pipeline` **53 green** (52 in the batch + `test_full_mock_path`
  re-run green in isolation after a psycopg "another command is already in progress"
  race under load 25–28 — the same load-flake class the operator waived 23 Nov for the
  v3-m0m4 verify; nothing in B2 touches the mock path)
- `tests/integration/v3` **686 passed** (B2's six new files + every A1/A2/A3 suite)
- `tests/contract` **506 passed**

**Total: 4,703 tests green, 0 failures outstanding** (B1's baseline was 4,651; B2's net
+52 = the six new test files' 51 cases + the two lock-order conformance cases − the one
A1V10 parametrization that moved out with OB-7). `make lint` exit 0; `make contracts-check`
OK (146 schemas, 118 valid, 190 invalid).

## Migration tail re-audit (Step 0)

`git ls-files microdrama | grep -E 'migrations/[0-9]' | sort | tail -3`:
`0080_v3_story_documents.sql`, `0081_v3_generation_rounds.sql`,
`0082_v3_llm_prompts.sql`, `0083_v3_episode_story_bindings.sql` (tail -3 shows
0081–0083; 0080 precedes them). **B1's four, nothing after — B2 adds nothing.** No
NEEDS-RULING condition met.

## Anchor drift (Step 0 sweep at `3a15518`)

Everything the brief's drift table named re-verified; all confirmed except:
- `S/core/v3_tracks.py` — `create_v3_season`'s inner `action`: brief `:1047` → actual
  **`:1048`** (`:1048-1084`; the spec's `:1046-1084` spans the comment + def).
- `S/review/intake.py` — the V1 wizard route: brief `:676` (stale, as the brief said) →
  actual `IntakeService.submit` at **`:670`**.
- `S/research/service.py:313` — stale as the brief said; the live `require_workflow` cites
  are `:370/:899`. Both V1-only, untouched.
- Exact (no drift): `runtime.py:349/:418`; `jobs.py` `_lock :409`, `_holds_lease :1043`,
  `finish :1087`, `_apply_finish :1121`, `finish_with_operation :1154`, `enqueue :463`,
  `claim :834` + `handler_job_types :841` (filter `:882/:888`); `v3_tracks.py`
  `AVAILABLE_PLANNING_EDGES :84` (still `{}`), gate map `:87`, `open_gate :570`,
  `advance_planning :754`, `advance_planning_for_decision :852`, `create_v3_season :1024`;
  `v3_gates.py` NOT_AVAILABLE `:383-385`; `contracts/v3_story.py` `ProposeStepInput :997`,
  `STORY_V3_JOB_TYPES :1044`; `prompts.py` `register_prompt :36`, `resolve_prompt :86`;
  `llm/step.py` `FrozenLlmCall :118`; `originality.py` `screen_concept :179`.

## Design-note edits

1. (applied, P1) §5: `ProposeStepInput.prompt_ref` is `PromptRef | None = None` — B1's
   unedited claim-availability suite builds the input without it; B2's enqueues always set
   it and the B2 handler refuses a missing one. `PromptRef` is a step-input shape, not a
   generated schema (`make contracts-check` 146 schemas unchanged).
2. (applied, P3) §6 step 3: a gateway-invalid output (`LlmCallFailed`, e.g. INVALID_OUTPUT
   at settlement) feeds the repair ladder as an invalid content attempt (B-T6's "invalid
   output → a new attempt") — caught, named in the repair prompt, next
   `logical_call_id`; never an immediate job failure.
3. (applied, P3) §6's `retry_failed_proposal`: the replacement inherits the failed job's
   `causation_id` — a round *k* > 1 names its revision-note refs, and the replacement
   retries the same round under the same producing notes.
4. (applied, P3) §6: the offline LlmStep composes `gate=False` +
   `expected_policy_identity="fake-identity"` over the fake gateway (no paid admission is
   possible through the fake client; provenance FAKE_SYNTHETIC).
5. (applied, P6) §10: `world.runtime`'s `v3_job_types` declares only the V3 types its own
   handler set serves (`(frozenset({"story_v3.propose"}) & set(handlers)) | v3_job_types`)
   — a handler-less runtime declares none, exactly as A3's AT-8/D7 check pins.
6. (applied, P6) §10: `build_handlers`' story lane guards on the composed world's
   attributes (a stub world composes without the propose handler, as a pre-B2 composition
   does); `api/compose.py`'s prompt registration guards on a real database
   (`hasattr(db, "transaction")` — the scheduling contract's `_NullDb` skips seeding).

## LOCK-ORDER proposals

None expected. (If a B2 transaction cannot be expressed in v1.4.1's ranks/guards: red test +
finding here.)

## Shared-registry edits

(planned, per the note's §10; each lands with its package and is listed here)
- `X/unit/pipeline/test_pipeline_world.py` — the T029 invariant narrows to the
  still-handlerless four when P3 installs the propose handler (a listed row, never silent).
- `S/core/jobs.py` + `S/workers/runtime.py` — the D5 additions, strictly additive; the
  ordinary finish path byte-identical (**landed, P2**: `CompletedInTransaction` +
  `finish_in` + the `_execute` branch; `tests/unit/workers/` re-green).
- `X/integration/v3/test_lock_order.py` — the seam-chain conformance cases (**landed,
  P2**: the conforming chain + the LO-1 negative control, beside existing cases).
- `tests/unit/pipeline/test_pipeline_world.py` — the T029 invariant narrowed to the
  still-handlerless four (**landed, P3**; listed above).
- `tests/integration/v3/test_commands.py` — the two A1V10 edge pins updated for OB-7
  (**landed, P4**; the OB-7 consequence, described above).
- `tests/contract/core/test_core_public_surface.py` +
  `tests/contract/core/test_core_routes_and_states.py` +
  `tests/unit/core/test_core_a0_defer.py` — the three `JobOutcome`-union pins gain
  `CompletedInTransaction` (**landed, P6**; OB-1's seventh member, exactly pinned).
- A1 decision suites — additions beside existing cases only, never a weakening. **One
  listed edit landed at P4** (OB-7's necessary consequence, not a weakening):
  `test_commands.py`'s two A1V10 cases pinned A1's empty edge set —
  `test_a1v10_no_plain_planning_edge_is_available_in_a1` now asserts
  `{"IDEA": "PROPOSED"}` (B2's activation, a stronger current pin) and
  `test_a1v10_unshipped_planning_edges_refuse_not_available_zero_writes` keeps its
  zero-writes oracle for the three still-unshipped edges (LOCKED→BIBLE, BIBLE→PLANNED,
  STORY_LOCKED→CASTING); the IDEA→PROPOSED parametrization moved out because that edge
  has shipped (OB-7).
- `S/contracts/v3_story.py` — `PromptRef` + `ProposeStepInput.prompt_ref` (**landed, P1**;
  additive, optional — see Design-note edit #1).

## Red/green lines

**P1** — red at `wip/b2-p1-red` (`064d466`, merged to the build branch as `a7d0a14`): all 7
cases of `tests/integration/v3/test_v3_intake.py` ERROR at collection
(`microdrama.story_v3.commands` absent — the whole file is the red line). Green (same 7):

- `test_mode_a_trend_is_refused_mode_unavailable_before_any_write`
- `test_title_intake_creates_season_intake_generation_and_round_one_job`
- `test_replay_returns_the_stored_response_and_writes_nothing`
- `test_a_fresh_idea_after_a_reject_is_a_new_season_and_scope`
- `test_intake_json_route_creates_the_season`
- `test_intake_route_refuses_trend_with_mode_unavailable`
- `test_intake_form_shows_trend_research_disabled_with_its_reason`

A2's `create_v3_season` suite **unedited** + the store suite: `test_budget_hierarchy.py` +
`test_story_v3_store.py` **26 passed**. `make lint` exit 0; `make contracts-check` OK
(146 schemas, 118 valid, 190 invalid).

**P2** — red at `wip/b2-p2-red` (`414d211`, cherry-picked onto the build branch): 5 of 7
cases of `tests/integration/v3/test_completion_seam.py` FAILED (`ImportError:
CompletedInTransaction`; `finish_in` absent) — the 2 red-passes are the ordinary-path
control and the foreign-worker guard whose pre-implementation AttributeError coincides
with the expected FAILED shape. Green (all 7):

- `test_a_completed_in_transaction_outcome_is_recorded_without_the_runtime_finishing`
- `test_a_handler_that_does_not_complete_finishes_exactly_as_today`
- `test_finish_in_refuses_a_job_the_worker_does_not_hold`
- `test_finish_in_refuses_an_already_finished_job` (test corrected at green: the first
  finish must go through a real cycle — a bare `finish` on a leased-less queued job
  refuses before `finish_in` is reached)
- `test_finish_in_refuses_a_deferred_outcome`
- `test_finish_in_never_passes_the_lease_check_on_a_foreign_worker`
- `test_fault_injection_at_the_commit_boundary_rolls_the_whole_completion_back` (the
  crash-mechanics probe: rollback → lease expiry → requeue → fresh claim → exactly one
  `job.succeeded`)

Lock-order conformance (the shared file, additions):
`test_b2_completion_seam_chain_conforms_with_no_lo1_or_lo5_event` +
`test_the_seam_shape_flags_an_lo1_inversion` (negative control) — both green.
`tests/unit/workers/` + the full `test_lock_order.py` (34): **80 passed**. `make lint`
exit 0 (after style commit `a575676`); `make contracts-check` OK.

**P3** — red proven in the throwaway worktree `/tmp/b2-p3-red-proof` at the P2 head
`a575676` with the two test files staged in: **all 16 FAILED** (the modules absent);
committed red-first as `wip/b2-p3-red` (`1d775af`, cherry-picked onto the build branch).
Green (`d693064`), `test_story_v3_propose.py` (8) + `test_v3_name_screening.py` (8):

- `test_mode_b_produces_proposals_advances_and_opens_the_gate` (incl. the OB-3 render
  oracle and the PB-2 minted ids)
- `test_an_episode_count_mismatch_is_refused_and_repaired` (C-M15)
- `test_three_invalid_attempts_fail_the_job` (C-N9 → PROPOSAL_INVALID)
- `test_a_revise_round_completion_retains_proposed_and_carries_the_notes` (PB5-3, C-N3)
- `test_death_at_the_commit_boundary_recovers_exactly_once` (PB5-2: the direct
  `complete_proposal` fault probe, lease expiry → requeue → healthy completion → one
  round, one `job.succeeded`, one activation)
- `test_a_failed_round_retry_is_a_replacement_job_with_a_fresh_key` (PB-2 +
  `IdempotencyConflict` changed-input collision)
- `test_successful_sibling_versions_are_retained_across_a_retry`
- `test_a_stale_fence_result_is_never_written_as_current` (CANCELLED/STALE_CONTENT)
- screening: persona BLOCKED/FLAGGED, UNKNOWN, CLEAR, scene n-grams, `screen_round`
  slots, the no-legacy-Scope source check, and the handler-level blocked-corpus ladder

Re-runs: `test_story_v3_claim_availability.py` + `test_v3_llm_prompts.py` +
`tests/unit/research/test_originality.py` + `tests/unit/pipeline/test_pipeline_world.py`
**29 passed**. `make lint` exit 0; `make contracts-check` OK (146 schemas).

**P4** — red at `wip/b2-p4-red` (`51f986f`, cherry-picked): 8 of 10 FAILED (the world's
zero-handler composition answered NOT_AVAILABLE for every decision; the 2 red-passes are
the NOT_AVAILABLE expectation itself and the production-boundary refusal). Green
(`c0cb7ea`), `test_v3_lock_decisions.py` (10):

- `test_approve_locks_the_scope_and_enqueues_the_bible_queued` (PROPOSED→LOCKED; the
  bible job QUEUED with the LOCK authority = canonical proposal hash + event id)
- `test_approve_refuses_a_target_outside_the_bound_round` (rolls back, stays PROPOSED)
- `test_approve_refuses_a_count_that_differs_from_the_intake` (C-M15 at the gate)
- `test_revise_closes_the_activation_and_enqueues_round_k_plus_one` (notes linked through
  the approval causation)
- `test_reject_leaves_proposed_and_never_cancels`
- `test_a_stale_binding_is_refused` / `test_an_idempotent_replay_returns_the_stored_response`
- `test_a_failing_approve_blocker_disables_approve_only` (PB-11 placement)
- `test_v3_lock_answers_not_available_without_the_b2_handler` (A1's zero-handler factory)
- `test_a1_decision_suites_stay_green_unedited` (the production boundary)

A1 decision suites re-run: `test_decision.py` + `test_gate_rules.py` +
`test_handler_availability.py` + `test_commands.py` +
`tests/unit/contracts/test_v3_decision_targets.py` — **106 passed after one listed
shared-registry edit** (below). `make lint` exit 0; `make contracts-check` OK.

**P5** — red at `wip/b2-p5-red` (`58686c2`, cherry-picked): 9 of 9 FAILED (the service had
no `reopen_v3_gate`). Green (`8a670e7` + style `462e936`), `test_v3_reopen_gate.py` (10):

- `test_reopen_opens_a_fresh_activation_over_the_recomputed_binding` (PB-14 + the replay)
- `test_reopen_is_refused_after_an_approve` (PB5-1)
- `test_reopen_is_refused_when_the_scope_was_not_rejected`
- `test_reopen_is_refused_during_a_revise_regeneration`
- `test_reopen_refuses_a_revision_mismatch`
- `test_reopen_refuses_an_already_open_activation`
- `test_reopen_refuses_a_gate_whose_phase_has_not_shipped` (STORY_LOCK → B5)
- `test_reopen_refuses_without_the_phase_handler_registered`
- `test_reopen_refuses_a_foreign_owner`
- `test_reopen_route_opens_the_activation` (the JSON route)

Re-runs beside it: `test_v3_lock_decisions.py` (10) + `test_v3_intake.py` (7) — **27
passed**. `make lint` exit 0; `make contracts-check` OK.

**P6** — the end-to-end `test_b2_end_to_end.py::test_reject_reopen_revise_decides_on_a_fresh_activation`
green on the first run after a fixture password fix (12+ chars): the real intake → the
real propose handler (fake gateway) → LOCK REJECT → `reopen_v3_gate` → LOCK REVISE on the
fresh activation → the round-2 completion through the seam: planning `PROPOSED` throughout,
round v2 with the note refs, three activations of which only the last is open, and both
prior decisions (REJECT, REVISE) preserved.

**P6 full sweep** (once, at the end; batched under the 45% quota, logs in
`/tmp/claude-0/b2-basetemp/logs/`; two background runs hit their wall-clock limits mid-sweep
and were resumed — the batches are idempotent and every count below is from a complete
batch on its final tree):

- First pass found three real cross-surface findings, each fixed in `5986b2e` (+
  the u6 guard in `ecb423c`): (1) `build_handlers`' story lane required the full world —
  the repair-handler tests' stub world broke (4 reds, guarded on the composed world's
  attributes; the full-world invariant still asserts the handler); (2) the prompt
  registration in `api/compose.py` ran on the scheduling contract's `_NullDb` (guarded on
  a real database); (3) `world.runtime`'s `v3_job_types` union over-declared the propose
  type for handler-less runtimes (A3's AT-8/D7 check broke; now a runtime declares only
  the V3 types its own handler set serves). The three `JobOutcome`-union pins
  (`test_core_public_surface`, `test_core_routes_and_states`, `test_core_a0_defer`) gained
  `CompletedInTransaction` — OB-1's seventh member; the unions stay exactly pinned.
- Final counts (every batch, on the fixed tree):

| Batch | Count |
|-------|-------|
| u1 analytics+api+budget+community | 405 |
| u2 contracts+core | 505 |
| u3 editing | 106 |
| u4 llm+memberships | 192 |
| u5 qa | 186 |
| u6 pipeline+publishing | 407 (post-fix) |
| u7 references+registry+research+scaffold+story | 510 |
| u8 rendering | 562 |
| u9 review+testing_harness+workers+lock_tracer | 585 |
| i1 integration/pipeline | 53 (one isolation-confirmed load flake) |
| i2 integration/v3 | 686 |
| c1 contract | 506 |
| **Total** | **4,703 green, 0 outstanding** |

## B-T3 clause → test mapping

| B-T3 clause | Test (file :: case) |
|-------------|---------------------|
| Mode A refused before any write | `test_v3_intake.py::test_mode_a_trend_is_refused_mode_unavailable_before_any_write` (+ `::test_intake_route_refuses_trend_with_mode_unavailable`, `::test_intake_form_shows_trend_research_disabled_with_its_reason`) |
| Mode B → 2–3 proposals | `test_story_v3_propose.py::test_mode_b_produces_proposals_advances_and_opens_the_gate` |
| `episode_count` ≠ `requested_episode_count` refused CRITICAL (C-M15) | `test_story_v3_propose.py::test_an_episode_count_mismatch_is_refused_and_repaired` (the handler side: repair → valid) + `test_v3_lock_decisions.py::test_approve_refuses_a_count_that_differs_from_the_intake` (the gate side) |
| stale binding refused (LOCK decisions) | `test_v3_lock_decisions.py::test_a_stale_binding_is_refused` |
| idempotent replay (LOCK decisions) | `test_v3_lock_decisions.py::test_an_idempotent_replay_returns_the_stored_response` |
| Revise regenerates the whole round, notes carried (C-N3) | `test_v3_lock_decisions.py::test_revise_closes_the_activation_and_enqueues_round_k_plus_one` (the enqueue + the durable note link) + `test_story_v3_propose.py::test_a_revise_round_completion_retains_proposed_and_carries_the_notes` (the round *k+1* job carries every note into the prompt and the record) |
| Reject leaves `PROPOSED`, doesn't cancel | `test_v3_lock_decisions.py::test_reject_leaves_proposed_and_never_cancels` |
| completion + LOCK opening through the D5 seam — one atomic completion, finished exactly once, the runtime does not finish it again — **including the commit-boundary crash case (PB5-2)** | mechanics: `test_completion_seam.py::test_a_completed_in_transaction_outcome_is_recorded_without_the_runtime_finishing` (+ the refusals and the stub crash probe in the same file); the real-handler gate: `test_story_v3_propose.py::test_mode_b_produces_proposals_advances_and_opens_the_gate` (exactly one `job.succeeded`, the gate opened, `opened_by_job` set); the crash case: `test_story_v3_propose.py::test_death_at_the_commit_boundary_recovers_exactly_once` (rollback → lease expiry → requeue → exactly one round, one finish, one activation) |
| failed round's retry = replacement job, fresh execution-attempt key, unchanged `logical_work_id` (PB-2) | `test_story_v3_propose.py::test_a_failed_round_retry_is_a_replacement_job_with_a_fresh_key` (+ `::test_successful_sibling_versions_are_retained_across_a_retry` for the retention clause) |
| re-entry guards: `reopen_v3_gate` refused on an approved scope (PB5-1) | `test_v3_reopen_gate.py::test_reopen_is_refused_after_an_approve` (+ the same file's not-rejected, regenerating-round, planning-state, stale-revision, open-activation, unregistered-handler, STORY_LOCK and foreign-owner cases) |
| Reject → `reopen_v3_gate` → Revise on a fresh activation, prior decisions preserved (PB-14) | `test_b2_end_to_end.py::test_reject_reopen_revise_decides_on_a_fresh_activation` (the end-to-end through the real intake, handler, decision and reopen surfaces) + `test_v3_reopen_gate.py::test_reopen_opens_a_fresh_activation_over_the_recomputed_binding` |
| fresh idea after Reject = new `submit_v3_intake`, new season, new scope (OB-14) | `test_v3_intake.py::test_a_fresh_idea_after_a_reject_is_a_new_season_and_scope` |

## Deviations

None in the brief's own terms: no test-file split or rename (every file the brief named
exists under that name; P6's end-to-end lives in the new `test_b2_end_to_end.py`, which
the brief left unnamed), no migration added or renumbered (0080–0083 unchanged), no
weakened acceptance test, no `LOCK-ORDER.md` edit, no edit to any applied migration byte,
to `v2_contract_documents` or to the V1/V2 contract modules (`git diff --exit-code
9757d42` over `season.py`/`v2.py`/`primitives.py` is empty), and
`test_discriminator.py` stayed byte-identical. The consequences B2's rules forced on
neighbouring files are each listed under "Shared-registry edits" and pinned in the note.

## Findings

1. (info, P2→P3) The runtime's handler-exception translation means a fault raised INSIDE a
   handler becomes an ordinary `Failed` attempt — so the commit-boundary crash case cannot
   be driven through the runtime (a "dead" process translates to a handler bug). The
   honest probe is the direct `complete_proposal(..., fault="before-commit")` call on a
   manually-claimed context (the test process plays the dead worker), followed by the real
   recovery (lease expiry → requeue → a healthy handler). Pinned in the note §2.
2. (info, P4) A1's `test_commands.py` A1V10 cases pinned the empty
   `AVAILABLE_PLANNING_EDGES` — OB-7's activation necessarily flips them; the edit is a
   listed shared-registry row (the assertions got stronger, not weaker).
3. (info, P5) `StoryV3Service`'s reopen guard (g) answers the same registration question
   the decision service's preflight asks; the compositions now share one
   `build_b2_gate_registry()` between both, so the two answers cannot drift.
4. (info, P6 sweep) `build_handlers`' story lane required the full world — the
   repair-handler tests' minimal stub broke (4 u6 reds); guarded on the composed world's
   attributes (`ecb423c`). A stub world composes without the propose handler exactly as a
   pre-B2 composition does; the full-world T029 invariant still asserts its presence.
5. (info, P6 sweep) `world.runtime`'s `v3_job_types` union over-declared the propose type
   for handler-less runtimes (A3's AT-8/D7 check broke); a runtime now declares only the
   V3 types its OWN handler set serves (`5986b2e`).
6. (info, P6 sweep) Three `JobOutcome`-union pins (`test_core_public_surface`,
   `test_core_routes_and_states`, `test_core_a0_defer`) gained `CompletedInTransaction` —
   OB-1's seventh member; the unions stay exactly pinned, never loosened (`5986b2e`).
7. (follow-up, **UNVERIFIED** — raised by the fix round, not worked; its Mission Control
   card is **not filed**: `save_task` answered `EMAXCONNSESSION` twice on 24 Nov) After
   Reject → Reopen → Revise, a regeneration that ends CANCELLED for stale content rather
   than FAILED leaves the LOCK scope with no operator path: `reopen_v3_gate` refuses by
   design (the fix round's guard (c) — the latest decision is the Revise) and
   `retry_failed` requires FAILED (`S/core/jobs.py`). Reachability is unverified: it needs a
   pre-LOCK scope's content revision to move while the round *k+1* job is in flight (the
   composed step's fence test cancels a job this way, but by seeding the revision directly).
   If an amendment can do that, the scope needs an exit — for example a replacement at the
   current revision for a stale-cancelled propose job. Refusing here is what finding 4 asks
   for; the gap is the missing way out, not the refusal.

## Pending-ruling items

(none yet)

## Test invocation

```
cd /root/AIVORA/drama-box/.scratch/b2-intake/microdrama
env MICRODRAMA_EXECUTION_MODE=OFFLINE_MOCK MICRODRAMA_PAID_REQUESTS_ENABLED=false \
    MICRODRAMA_CLOUD_RESOURCES_ENABLED=false MICRODRAMA_PUBLIC_ACTIONS_ENABLED=false \
    PATH="/usr/sbin:$PATH" \
    systemd-run --scope -p CPUQuota=45% --quiet \
    .venv/bin/python -m pytest tests/<target> -p no:cacheprovider \
    --basetemp=/tmp/claude-0/b2-basetemp/<run-name> -x -q
```

## Fix round (24 Nov 2026) — the twelve BLOCKING findings of the Codex review at `5986b2e`

Exactly one round, exactly the twelve findings, one test per finding, each added to a suite
the build already used (no test file rewritten). No migration, no contract edit
(`make contracts-check` unchanged), no `LOCK-ORDER.md` edit, no V1/V2 contract-module edit,
no new finding opened. Pins: `B2-design-note.md` v0.2 §13.

### Finding → change → test

| # | Site at `5986b2e` | The change | Test (`X/` = `microdrama/tests/`) |
|---|-------------------|------------|----------------------------------|
| 1 | `S/api/serve.py:65` | The staging `_build_app` passes the world's composed `v3_decision`, `v3_tracks` and `story_v3` into `Services` — the intake, reopen and LOCK decision routes are served as `build_services` composes them. | `X/unit/api/test_serve_entries.py::test_the_staging_app_serves_the_composed_b2_routes` |
| 2 | `S/pipeline/handlers.py:648` | The story lane's gateway is `testing.fakes.llm_gateway.AutoSettlingFakeGateway(output_for=pipeline.mocks.mock_proposal_output)`: an unscripted invocation is scripted `DONE` at `accept` with the mock output (two distinct proposals at the requested count); scripted records are untouched. The composed handler exposes it as its `gateway` attribute. | `X/integration/v3/test_story_v3_propose.py::test_the_composed_worker_completes_mode_b_and_opens_the_lock_gate` |
| 3 | `S/core/jobs.py:1552` | `JobService.bind_replacement_factory(job_type, factory)`; `retry_failed` routes a FAILED job of a bound type through it inside its own transaction. `propose.bind_proposal_replacement(db, jobs)` registers `enqueue_proposal_replacement` for `story_v3.propose` (both compositions call it at build): the retry advances the generation identity (fresh LLM call ids) and keeps `causation_id`. Idempotent per (failed job, current content revision), as `retry_failed`'s own contract promises. | `X/integration/v3/test_story_v3_propose.py::test_the_operators_generic_retry_routes_through_the_b2_replacement` |
| 4 | `S/story_v3/commands.py:281` | Reopen guard (c): the Reject must be the gate's LATEST decision (the latest `DECIDED` activation fact by `gate_activation_events.seq` — A1V2-1's rule). Guard (e): a `story_v3.propose` job for a round newer than the persisted current round refuses in ANY status. | `X/integration/v3/test_v3_reopen_gate.py::test_reopen_refuses_when_a_failed_regeneration_has_not_completed` |
| 5 | `S/story_v3/propose.py:327` | `revision_note_refs = _note_refs(note_keys)`: identifiers derived from the note keys (lowercased, non-identifier runs to `-`, separators trimmed, positional fallback, duplicates suffixed), capped at the contract's 16 in `ORDER BY note_key` order. Every note still reaches the prompt (C-N3). | `X/integration/v3/test_story_v3_propose.py::test_free_text_note_keys_and_overflow_notes_still_save_the_round` |
| 6 | `S/story_v3/propose.py:149` | `_revision_notes_for` reads `targets`; a note with targets renders `[key] (applies to …) body`, naming each targeted proposal's title, id and ending resolved against the current round. | `X/integration/v3/test_story_v3_propose.py::test_the_revise_prompt_identifies_each_notes_recorded_targets` |
| 7 | `S/story_v3/propose.py:138` | Two proposals whose bodies are identical once the minted `proposal_id` is removed are a named repair error ("not materially distinct"). | `X/integration/v3/test_story_v3_propose.py::test_two_identical_proposal_bodies_do_not_validate` |
| 8 | `S/pipeline/handlers.py:661` | The composed handler's `corpus_provider` is `pipeline.mocks.mock_comparator_corpus` — the corpus the intake service is configured with. | `X/integration/v3/test_story_v3_propose.py::test_the_composed_screen_blocks_a_corpus_match_and_triggers_the_repair` |
| 9 | `S/story_v3/propose.py:197` | The handler resolves `payload.prompt_ref.version` (never the code's constant) and refuses `Conflict` when the registry's hash differs from the pinned `text_sha256`. | `X/integration/v3/test_story_v3_propose.py::test_the_handler_renders_the_pinned_prompt_ref_and_refuses_a_tampered_pin` |
| 10 | `S/pipeline/handlers.py:645` | The composed `LlmStep` carries `admission=story_admission`: the V3 `fence` on `(season_id, "planning")` at every begin/rearm, before the lease guard. | `X/integration/v3/test_story_v3_propose.py::test_the_composed_story_step_fences_a_repair_attempt_on_stale_content` |
| 11 | `S/core/jobs.py:1174` | `finish_in` runs `_check_ownership()` before `_lock` and any write (A3R-2, as `lease_guard` does). | `X/integration/v3/test_completion_seam.py::test_finish_in_refuses_a_worker_that_lost_its_name_lock` |
| 12 | `S/review/v3_api.py:264` | A keyless form POST derives its idempotency key: `"ui-intake-" + canonical_hash({principal_id, mode, idea_line, requested_episode_count})[:32]`. | `X/integration/v3/test_v3_intake.py::test_a_keyless_form_resubmission_replays_one_season` |

### Red lines

All twelve **FAILED** on a pristine export of `5986b2e` (`git archive 5986b2e microdrama` into
`/tmp/claude-0/b2-fix/red/`, a throwaway directory — no git state touched) with ONLY the five
test files overlaid: `11 failed in 27.40s` (the integration eleven), `1 failed in 10.47s` (the
unit one). Each failed on its own finding's assertion:

- 1 — `the staging app is missing ('POST', '/v3/intake')`
- 2 — `'WAITING_EXTERNAL' == 'SUCCEEDED'` (the call parked at the fake gateway)
- 3 — semantic key `retry:…` for `story_v3.propose:…:r2:g2`
- 4 — `DID NOT RAISE GateNotReady`
- 5 — `ProposalRoundV3` `revision_note_refs.0` pattern `ValidationError`
- 6 — `assert 'Idea 1' in <the frozen prompt>`
- 7 — `'SUCCEEDED' == 'FAILED'`
- 8, 10 — `'function' object has no attribute 'gateway'` (the composed gateway was private, so
  a scripted attempt could not be set up at all)
- 9 — the frozen prompt carried the code's version, not the pinned one
- 11 — `DID NOT RAISE WorkerOwnershipLost`
- 12 — two season ids

Findings 8 and 10 fail in red on the missing gateway handle, so each fix was then reverted
ALONE on the green tree to prove its test is sensitive to that fix and not only to the
handle: 10 with `admission=None` → `'WAITING_EXTERNAL' == 'CANCELLED'` (the stale repair
attempt began); 8 with `corpus_provider=lambda: None` → `{'1'} == {'1', '2'}` (no repair).
`handlers.py` was restored byte-identical after each (`cmp`).

**Re-proven on the committed test files.** The first red run predated this session's
extension of finding 3's test with the repeated-retry assertions, so after the commit the
same twelve node ids ran again from the worktree with pytest's `-o pythonpath=` pointed at
the pristine export's `src` — `5986b2e` source under the `c93e464` tests: `11 failed in
23.97s`, `1 failed in 8.47s`, each on the same assertion as above, including finding 3's
`retry:` semantic key (which sits before the repeated-retry assertions).

### Green lines

The twelve on the working tree: `11 passed in 29.09s` + `1 passed in 10.10s`. After this
session's own edits (below): the five touched test files in full — `43 passed in 73.64s`
(`test_completion_seam.py`, `test_story_v3_propose.py`, `test_v3_intake.py`,
`test_v3_reopen_gate.py`) and `14 passed in 14.70s` (`test_serve_entries.py`); the reopen
guard's suites after the ordering change — `14 passed in 43.83s`
(`test_v3_reopen_gate.py`, `test_b2_end_to_end.py`, `test_v3_pilot.py`).

### What this session changed on top of the work it found in the tree

The tree already held an uncommitted pass at all twelve sites when this round resumed
(no report section, nothing committed). Every site was re-read against its contract. Three
places were changed:

1. **Finding 3 — retry idempotency.** `retry_failed`'s docstring ("idempotent per (failed job,
   current revision): a repeated retry replays the same replacement") and the recovery page's
   `created=False` branch ("already has its retry") promise a replay; the B2 helper advanced
   the generation on every call, so routing the operator's Retry into it would have turned a
   double-click into two live replacements. `enqueue_proposal_replacement` now replays a
   replacement of the same failed job stamped with the current content revision
   (`created=False`, no generation advance) before advancing. The finding's test gained the
   repeated-retry assertions.
2. **Finding 4 — the "latest decision" rule.** The inherited guard ordered
   `approval_events` by `expected_revision DESC`. The codebase already defines the scope's
   latest decision twice (`core/v3_gates.py:689`, `core/v3_amendments.py:132` — A1V2-1: the
   latest `DECIDED` fact by the persisted monotonic `gate_activation_events.seq`); the guard
   now uses that reader, so reopen cannot disagree with the authority readers.
3. **Findings 8 and 10 — the mutation checks** above.

Also: `retry_failed`'s docstring states that the bound factory keeps its idempotency; two
docstrings in `story_v3/propose.py` (the module's and `_validate_round`'s "pinned order")
were corrected after the sweep to name the distinctness check finding 7 inserted — a
comment-only change, covered by re-running that module's test file (see "Final sweep").

### Design-note edits (v0.2)

- §13 — the fix round's twelve pins, with the test homes.
- §2 (`finish_in`), §4 (the keyless form POST), §5 (the pinned prompt version), §6 step 1
  (note targets), §6 step 5 (`revision_note_refs`), §6 replacement retry (the
  `retry_failed` route and its idempotency), §9 guards (c) and (e), §10 (`handlers.py`
  bullet superseded; `serve.py` bullet added) — each carries an inline
  "**Fix round (§13 …)**" marker.

### LOCK-ORDER proposals

**None.** The fix round's transactions use existing ranks only: `retry_failed`'s factory
route runs in that method's own transaction and takes the #2 scope track FOR UPDATE it
already documents; the ownership check in `finish_in` precedes every lock; the reopen's two
new reads and the note/target reads are plain reads.

### Shared-registry edits

- `S/core/jobs.py` (shared A1/A3 surface) — strictly additive: `bind_replacement_factory` and
  `_replacement_factories`; the factory route in `retry_failed` (after its V1-scope and FAILED
  checks; no bound type behaves exactly as before); `_check_ownership()` in `finish_in` (B2's
  own D5 addition from P2 — its only production caller is the B2 completion).
- `S/workers/runtime.py` — untouched this round (the `WorkerOwnershipLost` re-raise already
  existed, `runtime.py:379`).
- `X/unit/api/test_serve_entries.py` — one case added beside the existing ones (the
  pre-existing home of the `serve.py` entry tests).
- Not edited: `X/integration/v3/test_lock_order.py`, `tests/lock_tracer.py`,
  `X/unit/pipeline/test_pipeline_world.py`, A1's decision suites,
  `X/integration/v3/test_discriminator.py`.

### Final sweep

Run ONCE, at the end, on the frozen tree (no source or test file edited while it ran), in
the brief's order, each batch its own `systemd-run --scope -p CPUQuota=45%` pytest session
with the offline env and a `--basetemp` under `/tmp/claude-0/`. The host sat at load 25–31
(the Wine terminals' floor plus other sessions), so three of the brief's batches ran past its
10-minute guideline (`U3` 17:59, `U7b` 10:35, `I-pipeline` 11:52) — and the extra batch
outside the brief's list did too (`I-rest` 20:51). They completed and are green; nothing was
re-run.

**`tests/unit`, by directory — 3,459 passed, 0 failed** (the build's 3,458 + the one new
unit test):

| Batch | Directories | Result |
|-------|-------------|--------|
| U1 | analytics + api + budget + community | 406 passed (5:09) |
| U2 | contracts + core | 505 passed (4:15) |
| U3 | editing + llm + memberships | 298 passed (17:59) |
| U4 | qa | 186 passed (8:02) |
| U5 | pipeline 136 + publishing 271 | 407 passed (0:54 + 2:11) |
| U6 | references + registry + research + scaffold 439 + story 71 | 510 passed (4:42 + 0:54) |
| U7 | rendering, in two halves | 562 passed (5:32 + 10:35) |
| U8 | review 369 + testing_harness + workers + `test_lock_tracer.py` 216 | 585 passed (6:24 + 2:15) |

Every batch equals the build's own per-directory count (plus the one new test in `api`).

**`tests/integration/pipeline` — 53 passed (11:52), 0 failed.**

**`tests/integration/v3` — 697 passed (16:22), 0 failed** (the build's 686 + the eleven new
integration tests).

Beyond the brief's list, the same sweep also ran the rest of `tests/integration` (the
directories `make check` adds): **llm_gateway + persistence + scaffold + script_maker +
validation — 336 passed (20:51), 0 failed.**

**`tests/contract` — 506 passed (5:09), 0 failed** (the build's 506).

**Total: 5,051 passed, 0 failed** — the brief's own set is 4,715 (the build's 4,703 + the
twelve new tests), plus the 336 in the other integration directories.

**Gates on the final tree:** `make lint` — `ruff check` "All checks passed!", `ruff format
--check` "754 files already formatted", exit 0. `make contracts-check` — "contracts 2.19.0:
146 schemas, 118 valid and 190 invalid examples; OK", exit 0 (unchanged from the build).

**After the sweep:** the two docstrings in `S/story_v3/propose.py` were corrected (comment
only — no statement changed), then on that final tree `X/integration/v3/test_story_v3_propose.py`
re-ran **16 passed in 36.71s** (the build's 8 + the eight new) and both `make` gates re-ran
green (the lines above are from that re-run). Every other file is byte-identical to the one
the full sweep ran on.

**A check that was first run wrong, and what it means:** the sweep script invoked
`python -m microdrama.contracts.build --check` without the Makefile's `PYTHONPATH := src`
and printed `No module named 'microdrama'`; an earlier line in this session's own log read
`CONTRACTS_EXIT=0` for the same reason plus a pipeline (it was `tail`'s exit status). Neither
was a result. The only contracts-check evidence this round relies on is the `make
contracts-check` output quoted above, run twice on the final tree.

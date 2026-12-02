# B4 build report — `story_v3.plan_episode`, the continuity state, the episode critic, translation, and B-T5's restricted planning role

B4: ALL PACKAGES DONE

Base: `46637e0ea46a9b8ac042036762b7b99adb21562f` — the launcher's head (the shipped `feat/b3-bible` head: B3's P6 `888e25c` + its fix round `46637e0`). Worktree `/root/AIVORA/drama-box/.scratch/b4-episode`, branch `feat/b4-episode`. `S/` = `microdrama/src/microdrama/`, `X/` = `microdrama/tests/`.

## Resume here

- **DONE (27 Nov 2026, session 4, 14:24Z).** Every package is committed on `feat/b4-episode` — P0.5 `0c9657e`, P0.6 `80801db`, P1 `d536f77`, P2 `9397761`, P3 `b9cb6d9`, P4 `4e16eda`, P5 `9a0c476`, P6 `3e0e9a5`, P7 `2c58609`, P8 `8ebf1c8` (the head; the worktree is clean; nothing was pushed, merged, amended or stashed) — and the design note is at v1.0 (`B4-design-note.md`, not committed). The final sweep on `8ebf1c8`: **5,259 passed, 0 failed** across the brief's four suites (unit 3,481 · integration/pipeline 53 · integration/v3 1,219 · contract 506), plus **336 passed** in the five other integration directories as insurance; `make lint` and `make contracts-check` pass; the migration tail is 0080–0083. Nothing is left to resume: the next step is the chain's own (review → fix round → check).
- **If a later session must touch this branch:** the report and the note live in the main checkout's `v3-workflow/` and are NOT committed; every batch's log and one-line summary is in `/tmp/claude-0/b4-work/` (`sweep.log`, `chains.log`, `s-<name>.log`); the scratch branches `wip/b4-p*-red` hold each package's red-state test files.
- **The sweep, as run (session 4):** the batch specs are GENERATED from the tree and checked before a chain starts (`gen_specs.py`: every test module that defines a test listed exactly once, alphabetical, paths exist; `gen_spec_x.py` for the insurance directories); each chain runs with `run_in_background` and is blocked on with `timeout 585 tail --pid="$(pgrep -f 'sweep.s[h] U1 ' | head -1)" -f /dev/null`, repeated while it returns 124. The chain's guard refuses the next batch while ANY `b4-run-*` unit is active — so nothing, not even a `--collect-only`, runs beside a chain. `pytest --collect-only tests/unit tests/integration/v3 …` in one invocation dies on the two `test_budget_concurrency.py` files (import file mismatch): collect per suite.
- **Resuming a dead session (session 4's first hour):** the report's state was one package behind the tree — the transcript (`tail_transcript.py <session>.jsonl <since> <upto> <n>`) showed session 3 had written P8's five cases, run them (4 failed) and died while debugging; its debug module had been moved out of the tests directory. Read the transcript's tail before running anything.
- **Writing tests in sections (session 3):** `EXTRA` is word-split by `run.sh` — a `-k` expression with spaces does not work; run the file. `ruff check --fix` prunes a half-written file's imports — run `ruff format` while writing and `--fix` once at the end. A job re-enqueued after a cancel is the NEWEST: `plan_jobs(...)[-1]`. **One composed world per database** — its ids are sequential (`SequentialIds("pipeline")`), so a second world over the same database re-mints them and the chain fails on `jobs_pkey`; a second switch value is a second CASE with its own `db` (an indirect world fixture). `support.frozen_calls` returns ids in string order (`e10` before `e2`): compare `sorted(...)`. In pytest 9 a fixture object is a `FixtureFunctionDefinition` (`_fixture_function_marker`, `_fixture_function`). `llm_invocations.logical_call_id` is the `story-v3-…` id; the gateway records A0's uuid5 of it.
- **Tooling (`/tmp/claude-0/b4-work/`):** `run.sh <name> <pytest targets…>` — one batch under `systemd-run --scope -p CPUQuota=45% --unit=b4-run-<name>`, bounded by `timeout -s INT -k 60 ${B4_LIMIT:-560}`, its log at `<name>.log`, printing `rc=… seconds=… <pytest's last line>`. `red.sh <tag> <targets…>` — the same batch against a pristine `git archive` export of `BASE` (default `46637e0`; pass the PREVIOUS package's commit for a later package) with the worktree's CURRENT tests copied over it and `-o pythonpath=<export>/microdrama/src`; it prints the export's `microdrama.__file__` and writes `red-<tag>.log`. `wip.sh <branch> <message> <paths…>` — a scratch-branch commit from HEAD plus the paths (a temporary index + `commit-tree` + `update-ref`), HEAD unmoved, no stash. **No `rm`, no `find -delete`:** each red export is a fresh directory under `/tmp/claude-0/b4-basetemp/` (the nightly cleaner removes them).
- **Always `git -C /root/AIVORA/drama-box/.scratch/b4-episode …` from the worktree root:** a shell left in `microdrama/` makes `microdrama/…` pathspecs miss.
- **Working notes:** a red that is an `ImportError` for a module the base lacks is reported as "no entry point" beside its red line, never counted as behavioural. **Compose long files in closed sections appended at a marked anchor** (three one-shot writes ran off the end in this session). `test_v3_episode_assembly.py` shares ONE module-scoped scope (`canon`) among its read-only cases; a test that writes takes its own `db`/`world`.

## Status

| Package | Commit | What it proved |
|---|---|---|
| P0 — the design note | (not committed) | written before any code: `B4-design-note.md` v0.1 |
| P0.5 — B2 carry-over | `0c9657e` | the five open B2 findings, each red on a pristine export of `46637e0` and green; 26 new tests; re-run list 191 + 218 green; B2's four pinning tests green unedited |
| P0.6 — B3 carry-over | `80801db` | the three open B3 findings, each red on a pristine export of `46637e0` (one by a missing entry point) and green; 8 new tests; re-run list 77 + 80 + 406 green |
| P1 — pins, prompts, mocks | `d536f77` | the three optional pins stamped on B3's continuation; three versioned prompts registered `owner_package='B4'` in all three compositions; the lane's three mock outputs and dispatch entries; 19 new tests, 18 red on a pristine export of `46637e0`; re-run 66 + 31 green |
| P2 — read phase, assembly, continuity | `9397761` | `S/story_v3/episode_assembly.py`: the wire → sealed `EpisodePackV3` by key (every id through the one minter, every estimate stamped, every guess a named error), `derive_continuity` with mutation-sensitivity proofs, the read phase with fact 14's same-version rule; 128 new tests, red on a pristine export of `d536f77`; also fixed a defect in P1's mock |
| P3 — deterministic episode critic | `b9cb6d9` | `S/story_v3/episode_critic.py`: phase-B §6.1 as 13 rule families / 22 rule ids over REAL records, pure, fail closed; 54 new tests over model-VALID packs (a missing entry point on a pristine export of `d536f77`); re-run 201 green |
| P4 — handler, completion, round-1 continuation, retry, lane | `4e16eda` | `S/story_v3/plan_episode.py` (the attempt loop, `complete_episode` through the seam with no #4, the replacement) and `S/story_v3/episode_join.py` (the ledger, the rule, the continuations); registered and bound in the staging world and the API composition; 37 + 3 new tests, 40 red on a pristine export of `b9cb6d9` (37 by a missing entry point, 3 behavioural); re-run 83 + 37 + 243 green |
| P5 — the join | `9a0c476` | the round carrier on `PlanEpisodeStepInput` (both or neither, bounded, the job's own episode in its set); the join over the carrier's membership, fail closed on a later round without it or without a cause; the carrier on both continuations; `next_critic_round` on later rounds; 42 + 1 new tests, 19 red on a pristine export of `4e16eda` (6 behavioural, 13 by the missing carrier); re-run 43 + 93 green |
| P6 — the LLM critic behind the switch | `3e0e9a5` | `Settings.v3_episode_critic` (off by default; `MICRODRAMA_V3_EPISODE_CRITIC` through `flag()`), read inside the handler at every dispatch; on: one critic call per content attempt that passed the deterministic critic, over its pinned prompt and the attempt's two stored outputs; its CRITICAL repairs, MAJOR and MINOR ride the report; 11 new tests, all 11 red (behavioural) on a pristine export of `9a0c476`; re-run 179 + 11 green |
| P7 — B-T5 | `2c58609` | a TEST-ONLY package: the restricted planning role's fixtures, its grants and REVOKE, the negative and positive controls, the view/function guard, the probe and the source scan; a whole season of 20 and of 30 episodes planned end to end under the role with nothing scripted (about 17 s and 26 s); 15 new tests; no red by nature — the non-vacuity mutation turns 9 of them red |
| P8 — B-T6 end to end, the clause maps | `8ebf1c8` | a TEST-ONLY package: the staging APP's own routes and the staging WORKER's own two calls carry a season to exactly one `story_v3.season_critic` with nothing scripted; the switch off and on, a restart after every cycle, the reconciler on each B4 call kind; `B_T5_CLAUSES` and `B_T6_CLAUSES` in code with the split pinned; the OB-3 oracle autouse in every B4 module; 11 new tests; no red by nature — green on a pristine export of `2c58609`, and the non-vacuity knob turns 7 of them red |

## Migration tail re-audit (Step 0)

`git ls-files microdrama | grep -E 'migrations/[0-9]' | sort | tail -4` at base → `0080_v3_story_documents.sql`, `0081_v3_generation_rounds.sql`, `0082_v3_llm_prompts.sql`, `0083_v3_episode_story_bindings.sql`. B1's four; nothing after; **B4 adds none.** Re-read at the final head `8ebf1c8`: the same four files, byte-identical (`git diff --stat 46637e0 HEAD -- microdrama/migrations` is empty) — unchanged.

## Contracts line

At base: `contracts 2.19.0: 146 schemas, 118 valid and 190 invalid examples; OK`. Re-read after every package and at the end (`p8-contracts.log`): **`contracts 2.19.0: 146 schemas, 118 valid and 190 invalid examples; OK` — unchanged.** No generated schema changed (step inputs are not generated schemas).

## Anchor drift (Step 0 sweep at `46637e0`)

In `B4-design-note.md` §0 (258 checks: 229 exact, 29 misses, every miss re-found by grep).

## The twenty-two facts — handling

`B4-design-note.md` §0's second table.

## The P0.5 table

B2 shipped under "ship and card" with seven BLOCKING findings open (`chains/b2fix2/REVIEW.md`; DECISIONS, 24 Nov 20:55Z).
P0.5 fixes five (cards #514–#516); each has its red line on a pristine export of the base and its green test. Tests:
`X/integration/v3/test_b2_carry_over.py` (8 cases, through the real surfaces) and `X/unit/pipeline/test_b2_carry_over_pure.py`
(18 cases, the pure functions). **Red on the base `46637e0`** (a `git archive` export with the FINAL test files copied over it;
`microdrama` proven to load from the export): `red-p05.log` + `red-p05b.log` — **19 failed, 7 passed** (the 7 are green on the
base BY DESIGN: the narrowness proofs and controls). Every red is behavioural — an assertion on the finding, never an
import or attribute error. WIP: `wip/b4-p0.5-red` (`bab6a79`), the final files on `wip/b4-p0.5-red-final`.

| # | Finding (the brief's P0.5) | Red on `46637e0` (node id :: the line) | The fix | Green |
|---|---|---|---|---|
| 1 | A terminal replay must not cancel a job whose later attempt is in flight | `test_b2_carry_over.py::test_a_terminal_replay_never_cancels_a_job_whose_later_attempt_is_in_flight` :: `the in-flight repair call was never settled: the provider operation is SUBMITTED (job CANCELLED)` | `S/llm/step.py`: `_replays_in_flight` → `_replays_observed_operation` over `_REPLAYED_STATES` (SUBMITTED, RUNNING, SUCCEEDED, FAILED, CANCELLED, UNKNOWN); the seam still runs before a begin/rearm that starts an operation (no op, REFUSED_PRELAUNCH, PENDING_SUBMIT); the contract comment updated | the same test: attempt 2's operation `SUCCEEDED`, the job `CANCELLED STALE_CONTENT`, no proposal, no activation, exactly two calls |
| 2 | Normalization must keep the digits that carry meaning | `test_b2_carry_over_pure.py::test_twins_whose_digits_carry_meaning_are_distinct_stories[0-vs-10\|3-vs-30\|1997-vs-2003\|thai-3-vs-30]` and `::test_an_ordinal_outside_a_round_is_not_a_slot_index` :: `Left contains one more item: 'proposals[0] and proposals[1] are not materially distinct …'`; `test_b2_carry_over.py::test_twins_whose_digits_carry_meaning_complete_the_round_and_open_lock[0-vs-10-survivors\|3-vs-30-days]` :: `WAITING_EXTERNAL != SUCCEEDED` | `S/story_v3/propose.py`: `_substance` keeps digits; `_body_shape` / `_digit_runs` / `_indexed_twice` / `_not_materially_distinct` — two bodies of one shape are one story only when their DIFFERING runs are a slot index (each body one ordinal, distinct, 1–3; Thai digits by value) | all six above; the narrowness proofs `::test_a_slot_index_is_still_one_story_indexed_twice[ascii\|thai]` and `::test_digits_common_to_both_bodies_do_not_hide_a_slot_index` |
| 3 | Identical bodies however titled | `test_b2_carry_over_pure.py::test_proposals_titled_with_roman_numerals_are_one_story_indexed_twice[upper\|lower\|title-case]` :: `assert 0 == 1`; `test_b2_carry_over.py::test_proposals_titled_with_roman_numerals_are_refused_as_one_story[upper\|lower]` :: `SUCCEEDED != SUCCEEDED` | the same file: a standalone Roman numeral (`i{1,3}`, any case) is folded into its value before the letter label is removed, so it is compared as the slot index it stands for; the pronoun `I`, common to both bodies, is not a differing run | all five; the controls `::test_the_control_two_titles_that_differ_by_a_word_stay_distinct`, `::test_a_pronoun_is_not_mistaken_for_a_roman_label`, `test_b2_carry_over.py::test_the_control_titles_that_differ_by_a_word_are_two_options` |
| 4 | Duplicate note keys within one Revise | `test_b2_carry_over.py::test_a_revise_with_duplicate_note_keys_is_refused_before_anything_commits` :: `the duplicate keys were refused by DuplicateSemanticKey, not SchemaInvalid: duplicate key value violates unique constraint "season_revision_notes_approval_event_id_note_key_key"` | `S/story_v3/lock_gate.py`: `B2DecisionService(V3DecisionService)` — `decide` refuses exact duplicate `note_key`s with `SchemaInvalid` naming them, then delegates; `build_b2_decision_service` returns it | the same test: `SchemaInvalid`, no approval, no note, no job, the activation open, round 1 |
| 5 | The mock reads the selected count from the structured field | `test_b2_carry_over_pure.py::test_the_count_is_read_even_when_the_idea_forges_the_end_marker[1\|2]` :: `[24, 24] == [20, 20]`; `::test_an_ambiguous_tail_is_never_guessed[1\|2]` :: `24 is None` (a second hole the red run found: an idea opening with a newline made the base read the FORGED count); `test_b2_carry_over.py::test_the_mock_reads_the_selected_count_past_a_forged_end_marker` :: `FAILED … episode_count: 24 != the requested 20 (C-M15)` | `S/pipeline/mocks.py`: `_COUNT_TAIL` — the template's own four-line tail matched as ONE unit that must occur exactly once (`_requested_episode_count`); the unused `INTAKE_MARK` import dropped; `prompts_b2.py` untouched | all five; `::test_the_templates_tail_is_the_unit_the_mock_reads` |

**Green on the worktree:** the two files — `26 passed` (`p05-green.log`). **The re-run list** (alphabetical, under the 45 % quota):
`test_b2_end_to_end.py test_b3_end_to_end.py test_completion_seam.py test_fence.py tests/unit/llm` — `191 passed` (`p05-rerun-a`);
`test_runtime_lanes.py test_story_v3_propose.py test_v3_lock_decisions.py test_v3_reopen_gate.py tests/unit/pipeline` — `218 passed`
(`p05-rerun-b`). **The B2 tests that stayed green UNEDITED:** `test_a_stale_job_settles_its_in_flight_call_before_the_fence_refuses`,
`test_the_composed_story_step_fences_a_bible_repair_attempt_on_stale_content`'s propose twin
(`test_the_composed_story_step_fences_a_repair_attempt_on_stale_content`), `test_proposals_that_differ_only_by_a_slot_number_or_label_are_not_distinct`
(`[slot-number]`, `[slot-label]`), `test_suffixed_duplicates_and_repeated_keys_resolve_to_their_own_notes`,
`test_the_mock_reads_the_selected_count_from_the_prompt_field_not_the_idea` (two cases) — all in `test_story_v3_propose.py` / `test_v3_lock_decisions.py`, in batch B.
No A0 or A3 test pins the seam on a terminal replay (grep `admission=` over `X/`: only A3's `dispatch_admission`), so none was weakened.

**Moot, not fixed:** `propose.py:309` and `:218` (ruling 24 Nov 20:55Z; card #517).

## The P0.6 table

B3 shipped under "ship and card" with three BLOCKING findings still open after its one fix round and check
(`chains/b3/CHECK.md`; DECISIONS, 25 Nov 19:50Z; card #527). P0.6 fixes all three. Tests: `X/integration/v3/test_b3_carry_over.py`
(5 cases, through the real surfaces) and `X/unit/pipeline/test_b3_carry_over_pure.py` (3 cases). **Red on the base `46637e0`**
(`red-p06.log`): **6 failed, 2 passed** (green on the base by design: the duplicate-key negative control and the default-cast
case). Five reds are behavioural; one — the live-mode control — is `ImportError: cannot import name 'story_gateway_provenance'`:
**the base has no entry point** for that function (it is the fix). WIP: `wip/b4-p0.6-red` (`60ce153`).

| # | Finding (the brief's P0.6; `chains/b3/CHECK.md`) | Red on `46637e0` (node id :: the line) | The fix | Green |
|---|---|---|---|---|
| 1 | Recovery provenance (`world.py:407`) | `test_b3_carry_over.py::test_a_call_the_scheduler_settles_carries_the_gateway_provenance_not_a_constant` :: `a restart changed the persisted provenance of one and the same offline call: the scheduler wrote 'LIVE_PROVIDER', the worker 'FAKE_SYNTHETIC'` | `S/pipeline/handlers.py::story_gateway_provenance(gateway)` — the label is the gateway's (the auto-settling offline fake → `FAKE_SYNTHETIC`, any other client → `LIVE_PROVIDER`); the lane's step and `world._build_llm_reconciler` both read it; `S/llm/reconciler.py` untouched | the same test (`recovered == by_the_worker == "FAKE_SYNTHETIC"`); the live-mode control `::test_a_reconciler_over_any_other_gateway_keeps_the_live_label` (no entry point on the base) |
| 2 | A frozen request is not proof of submission (`handlers.py:131`) | `::test_a_call_that_died_before_its_accept_is_resubmitted_once_never_settled_from_a_fabricated_result` :: `('PENDING_SUBMIT', 'DONE', 'SUBMITTED_WAIT') != ('PENDING_SUBMIT', None, 'NOT_FOUND_SETTLED')` | `handlers.accepted_request_text(db, invocation_id)` replaces `frozen_request_text` as the gateway's `request_for`: the frozen request only when the operation that froze it is past the pre-accept states; `None` otherwise (the fake answers 404) | the same test: `NOT_FOUND_SETTLED`, then a fresh worker re-admits it and `accept_count == 1`, the bible `SUCCEEDED` |
| 3 | The offline generator's fixed extras key (`bible_critic.py:539`) | `::test_a_valid_approved_proposal_never_collides_with_the_offline_generators_extras_key` :: `the bible was blocked after a valid LOCK approval: FAILED … attempt 3: [CRITICAL] BIBLE_CAST_KEY_COLLISION at extras_roles[0].role_key`; `test_b3_carry_over_pure.py::test_the_generators_extras_key_never_equals_a_cast_key[cast-holds-the-key\|cast-holds-two]` :: `['market-crowd'] == ['market-crowd-2']` | `S/pipeline/mocks.py::_free_extras_key` — the first key of the `market-crowd` family no cast key holds | the same three; the negative control `::test_the_duplicate_key_negative_control_is_still_refused` (green on the base) and `[default-cast]` |

**Green on the worktree:** the two files — `8 passed` (`p06-green.log`). **The re-run list:**
`test_b2_end_to_end.py test_b3_end_to_end.py test_production_composition.py test_scheduler_recovery.py` — `77 passed` (`p06-rerun-a1`);
`test_story_v3_bible.py test_story_v3_promote_profile.py test_story_v3_propose.py` — `80 passed` (`p06-rerun-a2`);
`test_story_v3_claim_availability.py test_v3_bible_critic.py test_v3_bible_prompts.py test_v3_llm_prompts.py test_v3_pilot.py test_v3_tiers.py tests/unit/llm tests/unit/pipeline` — `406 passed` (`p06-rerun-a3`). **B2 fix2 F1/F2's at-most-once guarantees stay green UNEDITED** (`test_a_fresh_worker_polls_a_call_an_earlier_worker_submitted`, `test_a_stale_job_settles_its_in_flight_call_before_the_fence_refuses`, in `test_story_v3_propose.py`); **B3's** (`test_death_after_submit_before_parking_recovers_through_the_composed_reconciler`, `test_a_cast_key_declared_twice_is_critical_in_each_shape`) likewise.

## P1 — the step-input pins, the three prompts, the mock outputs

Commit: `d536f77`. Tests: `X/integration/v3/test_v3_episode_prompts.py` (18 cases) and `X/integration/v3/b4_support.py`
(a TEST-helper module, imported and never collected: the OB-3 oracle over EVERY `story-v3-*` call kind of B2–B4, `to_plan_one` — a scope
whose `plan_episode(1)` is QUEUED and pinned, built through the real intake, propose, LOCK Approve and bible surfaces — and the call-id
helpers). **Red on the base `46637e0`** (`red-p1c.log`: a pristine `git archive` export with the FINAL test files copied over it,
`microdrama` proven to load from the export): **18 failed, 1 passed** — the one (`test_a_step_input_without_a_pin_still_validates`) is green
on the base BY DESIGN (the pins are optional). **Seven are behavioural assertions on the fact:**
`test_every_call_site_of_b3s_registration_registers_b4s_too` (`register_b4_prompts(db)` in no call site),
`test_each_composition_registers_the_b4_prompts[staging|api|production]` (`[] == [('story_v3.architect', 1, 'B4'), …]`),
`test_the_lane_output_dispatch_answers_each_call_kind` (`'episode' in {'proposals': …}` — the base answers a B4 marker with a proposal),
`test_b3s_continuation_carries_the_three_pins` (`[] == ['critic_prompt_ref', …]`) and the listed shared row
`test_story_v3_bible.py::test_the_bible_completes_through_the_seam_and_queues_episode_one` (the flipped presence pin). **Eleven are a
missing entry point** (`ModuleNotFoundError: No module named 'microdrama.story_v3.prompts_b4'`): the base has no B4 render, mock
or registration at all — the package IS the entry point. WIP: `wip/b4-p1-red` (`c2d64a6`).

| The brief's P1 list | Test (`test_v3_episode_prompts.py::`) |
|---|---|
| registration idempotent, `owner_package='B4'`, called twice without conflict; a different text under a registered (id, version) is a `Conflict` | `test_registration_is_idempotent_owned_by_b4_and_immutable` |
| each render's OB-3 byte-for-byte oracle, and the render is pure | `test_each_render_reproduces_the_registered_prompt_byte_for_byte` |
| the delimited untrusted framing (a marker string and an instruction-like sentence reach the model verbatim and forge no line) | `test_untrusted_values_reach_the_model_verbatim_and_forge_no_line` |
| one-pass substitution (L9) | `test_render_never_rewrites_markers_inside_inserted_text` |
| nothing renders as an empty block (L8) | `test_the_renders_refuse_an_empty_input_block` |
| the mock architect output's runtime in the band at n = 1 and n > 1 | `test_the_mock_architect_runtime_lies_in_the_band[1\|2\|30]` |
| each mock output satisfies its frozen schema; the translation covers every line id | `test_each_mock_output_satisfies_its_frozen_schema[1\|2]` |
| the dispatch answers each of B4's kinds, B2's and B3's as before | `test_the_lane_output_dispatch_answers_each_call_kind` |
| an echoed marker never changes a dispatch or a reading (L13) | `test_a_forged_marker_in_an_input_changes_no_dispatch_or_reading` |
| the three pins on B3's continuation | `test_b3s_continuation_carries_the_three_pins` |
| a step input without a pin still validates | `test_a_step_input_without_a_pin_still_validates` |
| registered in every composition that can reach a B4 pin resolver (L17, L23) | `test_every_call_site_of_b3s_registration_registers_b4s_too`, `test_each_composition_registers_the_b4_prompts[staging\|api\|production]` |
| the OB-3 oracle over every frozen call (L7, L16) | the autouse `_every_frozen_call_passes_the_ob3_oracle` — every case |

**Green on the worktree:** `19 passed` (`p1-green.log` — the file plus the flipped bible row). **The re-run list** (alphabetical):
`test_story_v3_bible.py test_story_v3_propose.py test_v3_lock_decisions.py` — `66 passed` (`p1-rerun-a`);
`test_v3_bible_prompts.py test_v3_llm_prompts.py test_v3_pilot.py tests/unit/pipeline/test_pipeline_world.py` — `31 passed` (`p1-rerun-b`).
`make lint` — "All checks passed!" / "774 files already formatted" (`p1-lint.log`); `make contracts-check` — "contracts 2.19.0: 146 schemas,
118 valid and 190 invalid examples; OK" (`p1-contracts.log`).

## P2 — the read phase, the pack assembly and the continuity state (pure)

Commit: `9397761`. New module `S/story_v3/episode_assembly.py`: `CastIndex` / `build_cast_index`, the wire walker over the two FROZEN
schemas, `EpisodeOutputInvalid(errors, side)`, `AssemblyInputs`, `AssembledEpisode`, `assemble_episode`, `derive_continuity`,
`continuity_fields`, `chain_continuity`, `continuity_record`, `PlanPrompts` / `resolve_plan_prompts`, `seam_for_bible_version` and
`PlanJobInputs` / `load_plan_job_inputs`. Tests: `X/integration/v3/test_v3_episode_assembly.py` (128 cases); `b4_support.py` grew the P2
helpers (`architect_prompt`, `architect_wire`, `translation_prompt`, `translation_wire`, `wire_lines`, `plan_input`, `persist_episode`,
`registered_text`, `T0`, `NO_PSYCHOLOGY`).

**Red — a pristine `git archive` export of the P1 head `d536f77` (the tree before any P2 code), the FINAL test files copied over it**
(`red-p2c.log`; `microdrama` proven to load from the export): **128 failed**, every one `ImportError: cannot import name
'episode_assembly' from 'microdrama.story_v3'` — **no entry point**: the base has no assembly, derivation or read phase at all; the module
IS the package. WIP `wip/b4-p2-red` (`b940b6c`). **One behavioural red on the same export** — a defect in P1's committed mock that P2's
assembly tests found (Findings 1): `test_v3_episode_prompts.py::test_the_mock_keeps_what_the_previous_state_gives` :: `assert ('everyday',
['neutral']) == ('SAME', ['SAME'])` (`red-p2d.log`).

| The brief's P2 list | Test (`test_v3_episode_assembly.py::`) |
|---|---|
| the wire's keys become exactly the demand ids `demands.py` mints (a seed's id and a pack's id for one outfit are equal) | `test_the_wires_keys_become_exactly_the_demand_ids_the_one_minter_mints`, `test_the_index_names_every_demand_id_by_its_key` |
| the model never supplies an id, an estimate or a version | `test_the_model_supplies_no_id_estimate_or_version` (13 placements), `test_the_assembly_stamps_every_estimate_and_the_runtime_is_their_sum` |
| B-T6-f at the model's boundaries | `test_the_runtime_band_at_its_boundaries[104_999\|105_000\|135_000\|135_001]`, `test_the_recap_limit_at_its_boundaries[10_000\|10_001]`, `test_the_cta_limit_at_its_boundary` |
| `SAME` and `@k` | `test_same_keeps_the_previous_state_and_nothing_to_keep_is_a_named_error`, `test_a_prop_cited_by_its_number_and_a_prop_named_by_a_new_key`, `test_a_prop_reference_the_previous_state_cannot_answer_is_a_named_error` (6) |
| the translation coverage | `test_the_translation_must_cover_every_line_id[missing\|unknown\|duplicate\|empty-zh\|empty-en]`, `test_the_checked_english_is_adopted_and_counted`, `test_a_shapeless_translation_is_refused_on_its_side` (5) |
| continuity per field (mutation sensitivity) | `test_the_state_after_an_episode_is_derived_from_the_pack_and_the_previous_state`, `test_each_change_flips_its_own_field_and_no_other` (16 cases), `test_a_new_character_is_appended_in_first_appearance_order` (2), `test_a_character_that_does_not_appear_is_carried_over_unchanged` |
| chaining 1..k equals the fold | `test_chaining_one_to_k_equals_the_whole_sequence_read_at_once` — against `chain_continuity` AND an independent whole-sequence oracle, for every prefix of a five-episode chain |
| the state read back from the store equals the derived one | `test_the_state_read_back_from_the_store_equals_the_derived_one_and_names_its_pack` (PB-9 through B1's own `verify_binding_continuity`) |
| a colliding key refused `[extra-extra \| extra-principal]` (L19, L25) | `test_a_colliding_key_is_refused[extra-extra\|extra-principal\|principal-principal\|location\|secret\|debt]` |
| fact 14's same-version rule | `test_a_previous_state_not_produced_by_the_current_predecessor_is_refused[superseded\|sha\|none\|pack-missing\|wrong-episode]` |
| the handler's input loader | `test_the_read_phase_loads_every_real_record_for_episode_one`, `test_the_read_phase_loads_the_previous_state_and_the_predecessor_it_names`, `test_the_bible_is_read_at_the_pinned_version_and_the_seam_never_as_current`, `test_the_read_phase_refuses_an_ambiguous_bible_before_any_model_call`, `test_the_read_phase_refuses_a_broken_intake_or_authority` (3), `test_an_episode_beyond_the_approved_count_is_refused[20\|30]` |
| the pins resolved by their pinned versions (L7) | `test_a_missing_or_tampered_pin_is_refused_in_the_read_phase[missing\|another-prompt\|tampered\|unregistered × 3 pins]` |
| named errors, never dropped (L14, L15) | `test_an_unknown_field_anywhere_in_the_wire_is_a_named_error` (13), `test_an_unknown_field_in_the_translation_is_refused_on_the_translations_side`, `test_a_cast_key_the_bible_does_not_hold_is_refused_by_name` (6), `test_a_location_secret_or_debt_key_the_bible_does_not_hold_is_refused_by_name` (3), `test_an_episode_wider_than_the_bible_is_refused_by_name` (13 vocabularies and model rules), `test_duplicate_ids_are_refused_by_name`, `test_lines_and_beats_must_agree_both_ways`, `test_a_psychology_entry_for_an_extras_role_or_a_non_appearing_character_is_refused`, `test_the_cliffhanger_must_be_a_beat_of_the_last_scene` |
| the mock's own chain through the real assembly (the note's §4.1) | `test_the_mocks_own_chain_plans_episode_after_episode_inside_the_band`, `test_over_a_wider_bible_the_mocks_psychology_covers_exactly_who_appears` |

**Green on the worktree:** `128 passed in 62.00s` (`p2-green.log`). **The re-run list** (the brief's `test_v3_tiers.py`, plus P1's prompts file
because P2 edits the architect mock): `test_v3_episode_assembly.py test_v3_episode_prompts.py test_v3_tiers.py` — **`168 passed in
93.96s`** (`p2-green-b.log`). `make lint` — "All checks passed!" / "776 files already formatted" (`p2-lint.log`); `make contracts-check` —
"contracts 2.19.0: 146 schemas, 118 valid and 190 invalid examples; OK" (`p2-contracts.log`). No migration; no shared code edited beyond the
B4 block of `S/pipeline/mocks.py`.

## P3 — the deterministic episode critic (§6.1)

Commit: `b9cb6d9`. New module `S/story_v3/episode_critic.py` — pure over REAL records: `critique_episode(candidate, *, previous,
predecessor, bible) -> list[EpisodeFinding]` (the sealed candidate, the real previous state, the real predecessor pack at
`recap_source`'s version, the bible; no database, no clock), `report_findings(findings) -> list[CriticFindingV3]` (what
`critic:<scope>:<n>` carries), `EpisodeFinding` (B3's `Finding` plus `target_kind` / `target_ref`), `RULE_ORDER` (13 rule families,
22 rule ids, lowercase snake_case because `CriticFindingV3.rule_id` is an `Identifier`), `RENDER_REQUIRED_FIELDS` (14 fields),
`LIGHT_STATE_WINDOWS` (16 segments) and `LEAK_FACT_MIN_CHARS`; B3's `finding_line`, `finding_summary` and `has_blocking`
re-exported. `_normalized_text` is IMPORTED from `S/story/script_maker.py` and the V2 leak loop is re-stated over the pack's own
`model_dump_json()` (fact 21; `S/story/` not edited). Tests: `X/integration/v3/test_v3_episode_critic.py` (54 cases).
`b4_support.py` took the generic builders the P2 file had kept to itself (`assemble_mock`, `assemble_chain`, `assembly_inputs`,
`mock_translation`, `wire_lines`, `put` / `wire_path`, `refused`, `wide_bible`, the wire edits `show` / `dress` / `reveal` /
`speak_off_stage` / `psychology_entry` / `rewire` / `wire_effect`) and gained the critic's `critique` and `unvalidated` (a real record
copied WITHOUT validation — what a re-stated model rule is proved on); `test_v3_episode_assembly.py` now imports them (its 39 test
functions are the same list before and after; 128 cases collected before and after).

**Red — a pristine `git archive` export of the P2 head `9397761` (the tree before any P3 code), the FINAL test files copied over it**
(`red-p3c.log`; `microdrama` proven to load from the export): **54 failed — every one a missing entry point** (38
`ModuleNotFoundError: No module named 'microdrama.story_v3.episode_critic'`, 16 `ImportError: cannot import name 'episode_critic'
from 'microdrama.story_v3'`): **the base has NO episode critic, so no entry point — and no behavioural red — exists for P3; the module IS
the package.** Nothing on the base reads a pack for a §6.1 rule, so no wrong outcome can be driven there; said beside the red lines as
the test rules require. WIP `wip/b4-p3-red` (`bf4e2f9`, the final test files). Two earlier runs of the same export while the file was
being written: `red-p3.log` (54 collection errors — the fixtures were not yet bound as module attributes) and `red-p3b.log` (54 failed,
the same import errors).

| The brief's P3 list | Test (`test_v3_episode_critic.py::`) |
|---|---|
| a clean pack — the base every defect flips | `test_a_clean_pack_has_no_findings[1\|2\|5]` — every episode of the mock's own chain |
| a visible character without wardrobe (CRITICAL) | `test_a_visible_character_without_wardrobe_is_critical` |
| an unknown speaker; an extras role neither declared nor already seen; the two legal extras roles pass | `test_an_unknown_speaker_is_critical_and_the_two_legal_extras_roles_pass` |
| a missing TH/EN/ZH text; an out-of-enum emotion (CRITICAL) | `test_a_missing_text_or_an_unknown_emotion_is_critical[text_th\|text_en\|text_zh\|emotion]` |
| a premature reveal; a leaked fact of ≥ 20 normalized characters (CRITICAL); a fragment is not the fact; the planned episode passes | `test_a_secret_revealed_or_leaked_before_its_episode_is_critical` |
| a `[TBD]` in each render-required field (CRITICAL) | `test_a_tbd_in_a_render_required_field_is_critical` (11 placements) + `test_a_tbd_in_the_translations_text_is_critical[text_en\|text_zh]` — 13 cases over the 14 fields |
| one elsewhere passes | `test_a_tbd_elsewhere_passes` (a `delivery_note`) |
| a recap beat and a recap line absent from the predecessor pack (CRITICAL, OB-17) | `test_a_recap_naming_a_beat_or_a_line_absent_from_the_predecessor_is_critical` |
| a recap on episode 1; none after it (the model's own rules, re-stated) | `test_a_recap_on_episode_1_or_none_after_it_is_critical` |
| a prop whose first entry contradicts the previous state (MAJOR) | `test_a_prop_whose_first_entry_contradicts_the_previous_state_is_major` |
| a `night` scene at 14:00 (MAJOR) | `test_a_light_state_is_split_into_segments_and_each_is_matched_exactly` (the brief's own case; `night-neon`; an interior state never judged; the exact match `afternoon` ≠ `noon`); every window of §5.4's table at its first hour and the first hour outside it — `test_each_light_state_is_judged_by_its_own_window` (16 cases, the table checked against the test's own literals) |
| a missing psychology entry for a speaking supporting character (MAJOR, C-M13a) | `test_a_missing_psychology_entry_for_a_speaking_supporting_character_is_major` |
| deterministic order | `test_findings_come_in_a_fixed_order` |
| rule 1, fail closed — a re-stated model rule is reported ONCE under its own rule, never again as a model error | `test_a_rested_model_rule_reports_a_record_the_model_refuses_once` (5 cases), `test_the_cliffhanger_rule_on_a_record_the_model_would_refuse` |
| a model error no rule re-states is CRITICAL under rule 1 | `test_a_model_error_no_rule_restates_is_critical_under_its_own_rule` |
| the persisted report's shape (§7) | `test_every_finding_fits_the_persisted_report` |

**Green on the worktree:** `test_v3_episode_critic.py` — `54 passed in 17.91s` (`p3-green-s3b.log`). **The re-run list** (the brief's
`test_v3_episode_assembly.py`, alphabetical, beside the prompts file because the helper move touched it):
`test_v3_episode_assembly.py test_v3_episode_critic.py test_v3_episode_prompts.py` — **`201 passed in 89.59s`** (`p3-green-s3.log`).
`make lint` — "All checks passed!" / "778 files already formatted" (`p3-lint-s3.log`); `make contracts-check` — "contracts 2.19.0: 146
schemas, 118 valid and 190 invalid examples; OK" (`p3-contracts-s3.log`). **No migration, no shared code, no contract**
(`prompts_b2.py` / `prompts_b3.py` byte-identical to the base; `S/core/jobs.py`, `S/workers/runtime.py`, `S/story/` and
`bible_critic.py` unchanged).

**Not in P3:** the critic's WIRING into the handler's loop is P4's — no handler exists before P4 (the note's §5.2 says so).
*(Session 3, 27 Nov: session 2 died on a 429 with P3 green and uncommitted; session 3 re-ran its green list (201), polished one
evidence line — an unknown speaker's finding names the line, never the bare demand id — re-ran lint and contracts, and committed.)*

## P4 — the `story_v3.plan_episode` handler, its seam completion, the round-1 continuation, the replacement retry and the lane

Commit: `4e16eda`. New modules `S/story_v3/plan_episode.py` — `build_plan_episode_handler` (the attempt loop:
architect → translation → assembly → deterministic critic, 1 initial + 2 repairs; a translation-only failure replays
the settled architect result), `complete_episode` (ONE transaction: #2a → the fence → **no #4** → `finish_in` → the
pack, the continuity state and the critic report through `save_bundle` → the read-back → the join's enqueue), the
`fault="before-commit"` hook, `enqueue_plan_replacement` / `bind_plan_replacement` — and `S/story_v3/episode_join.py`
(the member ledger, the pure rule and the two continuations, built here in their final form; **P5 adds the round
carrier**). Composition: `S/pipeline/handlers.py` (the lane's plan handler over the composed `story_step`),
`S/pipeline/world.py` (`v3_job_types` declares four types; the binding), `S/api/compose.py` (the binding). Tests:
`X/integration/v3/test_story_v3_plan_episode.py` (37 cases), `test_lock_order.py` (+3), `b4_support.py` (the P4
helpers), and the two listed shared rows (`test_pipeline_world.py` — T029 narrowed to one; `test_b3_end_to_end.py` —
`_composed` drops the handler with `pop(…, None)`).

**Red — a pristine `git archive` export of the P3 head `b9cb6d9` (the tree before any P4 code), the FINAL test files
copied over it** (`red-p4b.log`; `microdrama` proven to load from the export): **40 failed, 56 passed.**

- **37 — no entry point** (the base has no `plan_episode` handler, no join and no binding): 32
  `ModuleNotFoundError` (31 `No module named 'microdrama.story_v3.plan_episode'`, 1
  `'microdrama.story_v3.episode_join'` — `test_a_completed_episode_is_never_replanned_by_replay` imports the join) and
  5 `KeyError: 'story_v3.plan_episode'` (no composed handler whose gateway a test could reach). Said beside the red
  lines as the test rules require: nothing on the base serves a `plan_episode` job, so no wrong outcome can be driven
  on it beyond the three below.
- **3 behavioural:**
  - `test_story_v3_plan_episode.py::test_the_plan_job_becomes_claimable_once_its_handler_is_registered` ::
    `assert 'story_v3.plan_episode' in frozenset({'story_v3.bible', 'story_v3.promote_profile', 'story_v3.propose'})`
    (the composed runtime does not declare the type);
  - `test_story_v3_plan_episode.py::test_the_whole_initial_chain_ends_in_exactly_one_season_critic_job` :: `the
    composed worker did not reach the expected state in 400 cycles` (the queued plan job is never claimed);
  - `tests/unit/pipeline/test_pipeline_world.py::test_every_job_spec_has_exactly_one_handler` :: `the handler registry
    must cover every frozen job type exactly … Extra items in the right set: 'story_v3.plan_episode'`.
- **The 56 green on the base are the no-regression rows, by design:** `test_b3_end_to_end.py` (12 — through the
  narrowed `_composed`, a no-op on a tree without the handler), `test_lock_order.py` (its 38 existing cases) and the
  rest of `test_pipeline_world.py`.
- An earlier run (`red-p4.log`, 52 failed) counted the 12 `test_b3_end_to_end.py` cases red for the narrowing's OWN
  defect — `handlers.pop` raised `KeyError` on a tree without the handler; fixed to `pop(…, None)` before the final
  red. WIP `wip/b4-p4-red` (`4b262c9`, the final test files; `9762c00` the first).

| The brief's P4 list | Test (`test_story_v3_plan_episode.py::` unless named) |
|---|---|
| the happy path for episode 1: one pack version, one continuity version, one critic report, planning still `BIBLE`, exactly one `plan_episode(2)` QUEUED with its pins, exactly one `job.succeeded`, `COMPLETED_IN_TX`, no gate, no edge | `test_episode_one_completes_through_the_seam_and_queues_episode_two` |
| the frozen architect prompt carries the real previous state and the season plan (L8) | `test_the_frozen_architect_prompt_carries_the_previous_state_and_the_season_plan` (byte-exact over the real proposal, seam, bible and the bible's seed); `test_episode_two_opens_from_the_state_episode_one_left` (byte-exact over the PERSISTED episode 1 — its state and its pack — and episode 2's recap names real beat and line ids of it) |
| the last episode's completion → exactly one `story_v3.season_critic` QUEUED; the chain stops at N and never reaches 8_999 (readiness (7)); B4 activates no edge | `test_the_whole_initial_chain_ends_in_exactly_one_season_critic_job` — 20 episodes through the composed worker with NOTHING scripted (about 17 s): every pack in the band, every `continuity(n)` pinned to `pack(n)`, one critic job at round 1, unpinned, `repair_origin` None, caused by the last member; every member of the round shares the bible job as its origin |
| the crash case with settled-output replay (L10) | `test_death_at_the_commit_boundary_replays_the_settled_output_exactly_once` — both results settled before the fault; a healthy runtime with an EMPTY script completes it, no accept, no poll |
| the stale-fence refusal (L6) | `test_a_stale_episode_result_is_never_written_as_current` — nothing written, no continuation, CANCELLED `STALE_CONTENT`, the evidence kept |
| the composed step's fence on a repair attempt (L6) | `test_the_composed_story_step_fences_a_plan_repair_attempt_on_stale_content` |
| the name-lock loss (L5) | `test_the_episode_completion_refuses_a_worker_that_lost_its_name_lock` — `finish_in` in the traceback, never `lease_guard`; the transaction rolls back |
| the missing-pin and tampered-pin refusals and the pinned-version render (L7) | `test_the_handler_renders_the_pinned_prompt_refs_and_refuses_a_tampered_pin` (three registered v2 versions; the job pinned to v2 renders v2 for each call); `test_a_plan_job_without_a_prompt_pin_is_refused_before_any_model_call[critic_prompt_ref\|prompt_ref\|translation_prompt_ref]` |
| the Retry through `retry_failed` with fresh call ids and its double-click (L4, L3) | `test_the_operators_retry_routes_through_the_plan_replacement_with_fresh_call_ids`, `test_a_repeated_retry_creates_one_replacement`, `test_both_compositions_bind_the_plan_replacement` |
| a `QUOTA_5H` refusal on each call → parked, `WAITING_QUOTA` with a `retry_at`, nothing written, then completes | `test_a_quota_refusal_parks_the_job_as_waiting_quota_and_it_completes_afterwards[architect\|translation]` |
| a provider-reason refusal → `WAITING_PROVIDER` | `test_a_gateway_that_cannot_be_reached_parks_the_job_as_waiting_provider` — through `LlmStep` the reachable provider-reason park is `GATEWAY_UNAVAILABLE` (Findings 3) |
| an invalid architect output; three invalid attempts → FAILED, `BLOCKED (failed)`, nothing written (L21, L15, B-T6-f) | `test_a_failed_episode_shows_blocked_failed[out-of-band\|truncated\|unknown-cast-key]`; `test_an_unknown_output_field_is_refused_never_dropped` (two layers) |
| an invalid translation output and a translation-only repair (L14) | `test_a_translation_naming_other_line_ids_is_refused[other-id\|missing\|duplicate]`; `test_an_invalid_translation_output_is_repaired_on_the_same_architect_result[refused-output\|truncated-output]` — no second architect call, `t2` |
| the critic through the handler | `test_a_critical_from_the_deterministic_critic_repairs_with_new_call_ids_and_the_previous_findings`; `test_a_major_finding_passes_and_rides_the_persisted_report` |
| the in-flight call settled before the fence refuses (L12) | `test_a_stale_job_settles_its_in_flight_call_before_the_fence_refuses` |
| a mid-call crash resumed by `logical_call_id` with one accept | `test_a_mid_call_crash_is_resumed_by_logical_call_id_with_one_accept` |
| a completed episode never re-planned by replay (the same semantic key returns the SUCCEEDED job) | `test_a_completed_episode_is_never_replanned_by_replay` |
| the claim-availability flip (L1) | `test_the_plan_job_becomes_claimable_once_its_handler_is_registered` — a handler-less runtime skips the job; the composed one declares the type and completes it; `story_v3.season_critic` alone stays undeclared |
| a worker built from nothing polls a call an earlier worker submitted, for each B4 kind (L2) | `test_a_fresh_worker_polls_a_call_an_earlier_worker_submitted[architect\|translation]` (the critic kind is P6's); `test_an_unscripted_call_completes_for_each_b4_kind` |
| a recovered handler re-renders the frozen bytes (L16) | `test_a_recovered_handler_re_renders_the_frozen_bytes` |
| `test_lock_order.py`'s conformance | `test_lock_order.py::test_b4_episode_completion_chain_conforms_with_no_lo1_or_lo5_event`; its LO-3 negative control `::test_an_episode_document_locked_before_its_scope_track_is_an_lo3_breach`; the "no #4" probe `::test_b4_episode_completion_never_takes_the_season_row` (the bible completion its positive control) |

**Green on the worktree:** `tests/integration/v3/test_lock_order.py tests/integration/v3/test_story_v3_plan_episode.py
tests/unit/pipeline/test_pipeline_world.py` — **`83 passed in 217.31s`** (`p4-green-a.log`); after one hardening of
the completion's read-back (it asserts all three documents at their versions) the file plus the three lock-order
tests — **`40 passed in 161.09s`** (`p4-green-final.log`). **The re-run list** (alphabetical):
`test_b2_end_to_end.py test_b3_end_to_end.py test_completion_seam.py test_runtime_lanes.py` — **`37 passed`**
(`p4-rerun-b`); `test_story_v3_bible.py test_story_v3_claim_availability.py tests/unit/pipeline tests/unit/workers` —
**`243 passed`** (`p4-rerun-c`). `make lint` — "All checks passed!" / "781 files already formatted" (`p4-lint.log`);
`make contracts-check` — "contracts 2.19.0: 146 schemas, 118 valid and 190 invalid examples; OK" (`p4-contracts.log`).
`prompts_b2.py` / `prompts_b3.py`, `bible.py`, `S/core/`, `S/workers/`, `S/llm/`, `S/story/`, `S/contracts/`,
`S/config.py`, `S/pipeline/mocks.py`, `S/pipeline/production.py`, `S/testing/`, the migrations and `tests/lock_tracer.py`
are byte-identical to the P3 head.

**As built, worth the orchestrator's eye** (each pinned in the note, v0.6): the join module lands in P4 with the
ledger and the rule in their final form (P5 adds only the carrier); the fail-closed reason and the round's origin are
read BEFORE `finish_in`, so the job's own result carries `continuation_reason`; a job with no `causation_id`
continues nothing (`NO_CAUSE_REASON`); an output the FROZEN schema refuses is `INVALID_OUTPUT` at settlement — the
assembly's named unknown-field error is the second guard (Findings 4).

## P5 — the episode-continuation join: the round carrier, the member ledger, the rule and its fail-closed branch

Commit: `9a0c476`. `S/contracts/v3_story.py` — `PlanEpisodeStepInput` gains the round carrier, `repair_origin` and
`authorized_episode_numbers` (additive, optional; both or neither; distinct, 1–8999; the job's own episode in its set;
a later round WITHOUT a carrier still validates, so the join — not the model — fails closed and the job's result
names why). `S/story_v3/episode_join.py` — `round_members` (the carrier's set, ascending; else the initial round's
`1..N`), the carrier-aware `fail_closed_reason`, the SAME carrier and cause on the next member a scoped round
enqueues, the round's own origin and set on the terminal `story_v3.season_critic` job. No other shared code. Tests:
`X/integration/v3/test_v3_episode_join.py` (42 cases), `test_lock_order.py` (+1: the TERMINAL row's chain), and
`b4_support.py`'s P5 helpers (`enqueue_round` — a later round enqueued the way B5 will).

**Red — a pristine `git archive` export of the P4 head `4e16eda` (the tree before any P5 code), the FINAL test files
copied over it** (`red-p5c.log`; `microdrama` proven to load from the export): **19 failed, 24 passed.**

- **6 behavioural** — the base's step input carries no round carrier:
  `test_a_round_carrier_is_both_or_neither_and_validates[neither|both-automatic|both-human-revise|empty-set]`,
  `test_the_persisted_round_1_carrier_of_the_initial_round_is_never_assumed` and
  `test_the_whole_initial_chain_ends_in_exactly_one_season_critic_at_round_one`, each ::
  `assert frozenset({'authorized_episode_numbers', 'repair_origin'}) <= {… PlanEpisodeStepInput.model_fields …}` —
  "Extra items in the left set".
- **13 — no entry point** (the base refuses the carrier at the enqueue: `ValidationError: Extra inputs are not
  permitted`): the six malformed-carrier cases, the scoped round, the planning-state control, the later terminal, the
  two concurrent members, `[failed]`, `[cancelled]`, and the lock-order terminal. Said beside the red lines as the test
  rules require: nothing on the base can carry a later round's membership, so no scoped-round outcome can be driven on
  it.
- **The 24 green on the base are by design:** the two pure tables (the note's rule and fold — 20 cases, built in P4)
  and P4's mechanisms re-proved here — the later round without its carrier, the job with no cause, two completions of
  one member, death mid-chain.
- Two earlier runs (`red-p5.log`, `red-p5b.log`: 20 failed) counted test defects fixed before the final red — a cancel
  of an already-SUCCEEDED job, a `.message` on `LlmLeaseLost` (it has none: the lease guard's `Conflict` is its
  `__cause__`), attribute reads where the model's fields are what the base lacks. WIP `wip/b4-p5-red` (`5af1e2f`, the
  final test files).

| The brief's P5 list | Test (`test_v3_episode_join.py::`) |
|---|---|
| the whole initial chain 1..N through the real handler under the general rule, ending in exactly one `story_v3.season_critic` QUEUED at round 1 with `repair_origin` None; the critic job carries `logical_work_id` and no pin | `test_the_whole_initial_chain_ends_in_exactly_one_season_critic_at_round_one` — 20 episodes, nothing scripted; every member without a carrier and under one cause |
| a two-member round enqueued the way B5 will: both complete **concurrently** → exactly one critic job (B-T6-i) | `test_two_members_completing_concurrently_enqueue_exactly_one_critic_job` — two threads from one start line, the REAL completion on two claimed contexts; exactly one takes the terminal row; one new version of each document |
| one member FAILED, or CANCELLED stale → the other's completion enqueues nothing, and the failed member's Retry completing → exactly one critic job (B-T6-k) | `test_a_failed_or_cancelled_member_never_satisfies_the_join[failed\|cancelled]` — the replacement carries the carrier and the cause; `BLOCKED (failed)` shows and clears (L21); a CANCELLED member has no Retry path (`InvalidTransition`) |
| death at the boundary mid-chain → recovery replays and exactly one `plan_episode(k+1)` (B-T6-j) | `test_death_mid_chain_recovers_and_continues_exactly_once` — the join's enqueue rolls back with the dead transaction (no `plan(4)`); a healthy runtime continues once; the dead worker's stale context is refused by the step's lease guard (`LlmLeaseLost`) |
| two concurrent completions of one member → one continuation | `test_two_concurrent_completions_of_one_member_continue_once` — the shipped seam's lease check refuses the worker that lost the lease (`Conflict: lease lost`), its transaction rolls back |
| a scoped round stops at its last member and never reaches *n+1* outside its set (PB-4) | `test_a_scoped_round_stops_at_its_last_member_and_never_reaches_the_episode_after_it` — a serial scoped round (2 → 3, never 4), the carrier and the cause on the member the join enqueues, the terminal carrying both; its control (L20) `test_the_join_keys_on_the_persisted_round_never_on_the_planning_state` |
| a later round without its carrier enqueues nothing and says why | `test_a_later_round_without_its_carrier_enqueues_nothing_and_says_why`; the no-cause twin `test_a_job_with_no_causation_id_continues_nothing_and_says_why` |
| a carrier with one field set is refused by the model | `test_a_malformed_round_carrier_is_refused_by_the_model[origin-only\|set-only\|duplicate\|below-one\|at-9000\|own-episode-outside-the-set]`; the valid shapes `test_a_round_carrier_is_both_or_neither_and_validates[neither\|both-automatic\|both-human-revise\|empty-set]` |
| the general terminal for a later round and the next-critic-round resolver | `test_a_later_rounds_terminal_names_the_next_critic_round_and_carries_the_round` — critic rounds 1, 2, 3; a third round names 3 while 1 and 2 are still QUEUED |
| the member ledger and the rule (the note's tables) | `test_the_rule_over_every_row_of_the_table` (11 cases), `test_the_fold_of_one_members_jobs` (9 cases) — pure |
| `round` is not a membership (fact 5) | `test_the_persisted_round_1_carrier_of_the_initial_round_is_never_assumed` |
| `test_lock_order.py` extended with the chain's conformance | `test_lock_order.py::test_b4_terminal_continuation_chain_conforms_with_no_lo1_or_lo5_event` — the TERMINAL row's chain (the `story_v3.season_critic` enqueue) under the enforce-mode tracer |

**Green on the worktree:** `test_lock_order.py::test_b4_terminal_continuation_chain_conforms_with_no_lo1_or_lo5_event
tests/integration/v3/test_v3_episode_join.py` — **`43 passed in 117.68s`** (`p5-green.log`). **The re-run list** (the
brief's, plus the suites that build a `PlanEpisodeStepInput` — B1's claim-availability and contract tests, and P1's
prompts file — because the step input gained two fields): `test_completion_seam.py test_story_v3_claim_availability.py
test_story_v3_plan_episode.py test_v3_episode_prompts.py tests/contract/contracts/test_v3_story_contracts.py` —
**`93 passed in 219.42s`** (`p5-rerun.log`). `make lint` — "All checks passed!" / "782 files already formatted"
(`p5-lint.log`); `make contracts-check` — "contracts 2.19.0: 146 schemas, 118 valid and 190 invalid examples; OK"
(`p5-contracts.log`): a step input is not a generated schema.

## P6 — the LLM episode critic behind its switch

Commit: `3e0e9a5`. `S/config.py` — `Settings.v3_episode_critic: bool = False` and its `from_env` line
`flag("V3_EPISODE_CRITIC")` (the brief's one field and one line). `S/story_v3/plan_episode.py` — step (4) of the
loop: `if not blocking and settings.v3_episode_critic:` ONE critic call (`_critic_call`, `EPISODE_CRITIC_MODEL =
"opus"`, `EPISODE_CRITIC_DEADLINE_S = 180`, the id `story-v3-episode-critic:<scope>:e<n>:r<round>:g<gen>:a<attempt>`)
over the pinned critic text and `episode_text(architect_output, translation_output)` — the attempt's two STORED
outputs. `S/story_v3/episode_critic.py` — `llm_episode_findings(output, pack)`: B3's defensive reader, each target
matched EXACTLY against the pack's line / beat / scene ids (else the pack, the model's text at the head of the
evidence), the rule id normalized to a slug (the persisted report prefixes it `llm-`), the evidence bounded at 600.
Tests: `X/integration/v3/test_v3_episode_critic_switch.py` (11 cases).

**Red — a pristine `git archive` export of the P5 head `9a0c476` (the tree before any P6 code), the FINAL test
files copied over it** (`red-p6b.log`; `microdrama` proven to load from the export): **11 failed — every one
behavioural; no missing entry point this time**, because the base's handler accepts a `settings` object and simply
never makes a critic call:

- `test_the_switch_is_off_by_default_and_reads_its_environment_variable` and
  `test_default_off_no_critic_invocation_is_frozen` :: `assert 'v3_episode_critic' in {{… Settings.model_fields …}}`
  (the base carries no such switch; the second would otherwise pass on the base — the base makes no critic call);
- seven — `test_on_makes_one_critic_call_per_content_attempt_over_its_pinned_prompt`,
  `test_a_major_and_a_minor_from_the_llm_critic_pass_and_ride_the_persisted_report`,
  `test_the_llm_pass_never_runs_on_a_candidate_the_deterministic_critic_refused`,
  `test_a_deferred_critic_call_parks_the_job_and_it_completes_afterwards`,
  `test_an_invalid_critic_call_is_an_invalid_attempt`,
  `test_the_switch_is_read_at_every_dispatch_never_frozen_at_composition` and
  `test_a_recovered_handler_re_renders_the_critic_prompt_and_freezes_it_once` :: `the critic call was never
  submitted` (with the switch ON);
- `test_the_composed_worker_answers_the_critic_call_with_the_lanes_own_mock` :: `assert [] ==
  ['story-v3-episode-critic:…:e1:r1:g1:a1', …]`;
- `test_a_fresh_worker_polls_a_critic_call_an_earlier_worker_submitted` :: `the composed worker did not reach the
  expected state in 6 cycles`.

(A first run, `red-p6.log`, showed the same eleven as `KeyError` on the gateway's script — the same fact, the call
was never made; the helper now asserts it in words.) WIP `wip/b4-p6-red` (`9c10eee`, the final test files).

| The brief's P6 list | Test (`test_v3_episode_critic_switch.py::`) |
|---|---|
| `from_env({{}})` is False and the env value `true` is True (an invalid value is refused as `flag()` refuses the others) | `test_the_switch_is_off_by_default_and_reads_its_environment_variable` — also `1`, ` Yes `, `0`; `on` → `ValueError: MICRODRAMA_V3_EPISODE_CRITIC must be a boolean` |
| default off: no critic invocation is frozen and the frozen calls are exactly the architect's and the translation's | `test_default_off_no_critic_invocation_is_frozen` — the composed worker, nothing scripted, two episodes |
| on: one critic call per content attempt with its pinned prompt, a fresh id per attempt | `test_on_makes_one_critic_call_per_content_attempt_over_its_pinned_prompt` — `[c(a1), c(a2)]` |
| a CRITICAL from it repairs and a MAJOR passes | the same test (attempt 1's CRITICAL → a repair whose architect prompt carries `[CRITICAL] logic-break at beat-1 — …` on a value line); `test_a_major_and_a_minor_from_the_llm_critic_pass_and_ride_the_persisted_report` — the summary `llm:`-namespaced and sorted, the report `llm-`-prefixed with the target matched to `beat-1` / the pack |
| its call deferred → the job parks | `test_a_deferred_critic_call_parks_the_job_and_it_completes_afterwards` — `RETRY_WAIT`, `QUOTA_5H`, the wait `WAITING_QUOTA`, nothing written, then it completes under the same id |
| its call invalid → an invalid attempt | `test_an_invalid_critic_call_is_an_invalid_attempt` — a truncated critic document: three NEW content attempts (new architect, translation AND critic ids), then `EPISODE_INVALID` |
| its input is the real candidate pack (L8) | `test_on_makes_one_critic_call_per_content_attempt_over_its_pinned_prompt` — byte-exact over the two STORED outputs of each attempt; the Thai, English and Chinese lines, the title, the real state, cast and season plan |
| the deterministic rules never waive | `test_the_llm_pass_never_runs_on_a_candidate_the_deterministic_critic_refused` — no critic call for a refused attempt |
| read at every dispatch, never frozen at composition (OB-15 (b)) | `test_the_switch_is_read_at_every_dispatch_never_frozen_at_composition` — ONE handler, the switch flipped between two jobs |
| the lane answers the critic kind with ITS mock; a worker built from nothing polls it (L2) | `test_the_composed_worker_answers_the_critic_call_with_the_lanes_own_mock`; `test_a_fresh_worker_polls_a_critic_call_an_earlier_worker_submitted` |
| L16 — the same pin and id render the same bytes | `test_a_recovered_handler_re_renders_the_critic_prompt_and_freezes_it_once` |

**Green on the worktree:** the file — **`11 passed in 54.70s`** (`p6-green.log`). **The re-run list** (alphabetical;
the settings unit file added because `Settings` gained a field): `test_story_v3_plan_episode.py
test_v3_episode_prompts.py tests/unit/llm` — **`179 passed in 245.17s`** (`p6-rerun.log`); `tests/unit/scaffold/
test_config.py` — `11 passed` (`p6-rerun-b.log`). `make lint` — "All checks passed!" / "783 files already formatted"
(`p6-lint.log`); `make contracts-check` — "contracts 2.19.0: 146 schemas, 118 valid and 190 invalid examples; OK"
(`p6-contracts.log`).

## P7 — B-T5: the restricted planning DB role (a test-only package)

Commit: `2c58609`. **No production code changes** — one new file, `X/integration/v3/test_b_t5_planning_role.py`
(15 cases), holding the fixtures, the controls, the probe, the source scan and the two runs (the mechanism is
"The B-T5 DB-role mechanism as built" below). No migration, no shared-conftest edit.

**Red — none by nature, and proved non-vacuous instead.** On a pristine `git archive` export of the P6 head
`3e0e9a5` with the FINAL test file copied over it (`red-p7c.log`; `microdrama` proven to load from the export) the
file is **`15 passed in 66.59s`**: the package changes nothing in production, so there is nothing to make red. What
proves its tests DETECT a missing boundary is a mutation: the same file with `B4_T5_MUTATION=no-revoke` (a knob the
gates never set — it skips the REVOKE) goes **`9 failed, 6 passed`** (`p7-mutation-b.log`): the revoked-set pin, the
SEVEN negative controls and the probe go red — the probe's forbidden read then succeeds and the handler completes —
while the six that do not depend on the boundary stay green (the role's shape, the planning-side positive controls,
the view/function guard, the source scan, the two runs). An earlier run on the same export (`red-p7.log`: 3 failed)
found three defects in the test's OWN expectations, fixed before the final run — a guessed count of migrations (44
files; the test now pins the TAIL, 0080–0083), the definer function's full signature, and the source scan's hit
(the brief's literal clause is false at base by exactly one reader: Deviations). WIP `wip/b4-p7-red` (`3e5d97f`, the
final file).

| The brief's P7 list | Test (`test_b_t5_planning_role.py::`) |
|---|---|
| the role — a per-session LOGIN role a fixture creates and drops; NO migration creates it | `test_the_role_is_a_plain_login_that_no_migration_creates` — `rolsuper`/`rolcreatedb`/`rolcreaterole`/`rolinherit` all false, `rolcanlogin` true; the name `md_plan_<pid>_<hex6>`; no `migrations/*.sql` names `md_plan`; the tail pinned to 0080–0083 |
| the privileges — and the revoked set is exactly the seven; no DELETE, no TRUNCATE | `test_the_revoked_set_is_exactly_the_seven_tables` — every table of `public` read from the catalog: SELECT/INSERT/UPDATE held, DELETE/TRUNCATE nowhere, ALL withheld on exactly the seven (no eighth) |
| the negative controls (one per forbidden table) and the positive controls | `test_each_forbidden_table_refuses_the_role_and_admits_the_superuser[assets\|asset_lineage\|voices\|identity_locks\|identity_lock_assets\|reference_versions\|v2_contract_documents]` — `has_table_privilege` false ×4; an ACTUAL `SELECT … LIMIT 1` as the role raises `InsufficientPrivilege`, SQLSTATE 42501; the same statement succeeds on the fixture connection |
| the planning-side positive controls | `test_the_role_reads_inserts_and_updates_what_planning_needs` — reads `jobs` and `track_waits`; an INSERT and an UPDATE are admitted (no row left); a DELETE is refused |
| the guard that no view or function exposes a forbidden table | `test_no_view_or_security_definer_function_exposes_a_forbidden_table` — re-derived from the catalog: one view (`track_waits`), one `SECURITY DEFINER` function (`md_apply_cap_amendment(…)`), neither naming one of the seven |
| the source scan over `S/story_v3/` | `test_no_planning_module_names_a_forbidden_table_in_sql` — the WRITER's modules name none; the package's one hit, B1's compatibility `reader.py`, is pinned, and no module under `S/` imports it |
| the probe — a forbidden read inside the handler fails the job | `test_a_forbidden_read_inside_the_handler_fails_the_job_and_nothing_continues` — `permission denied for table assets`; nothing written, nothing continued, `BLOCKED (failed)`; its positive control (the same wrapper over `SELECT 1 FROM jobs LIMIT 1`) completes |
| 20 and 30 complete episodes planned end to end under the role, no scripting; the seven tables empty before and after; the switch at its default | `test_a_whole_season_is_planned_under_the_role_with_the_seven_tables_empty[20-episodes\|30-episodes]` |

**Green on the worktree:** the file — `15 passed in 64.77s` (`p7-green.log`). `make lint` — "All checks passed!" /
"784 files already formatted" (`p7-lint.log`). `make contracts-check` is unchanged by a test-only commit (146 / 118 /
190 at P6; re-read at P8).

## P8 — B-T6 end to end through the staging app, and the two clause maps (a test-only package)

Commit: `8ebf1c8`. **No production code changes** — one new file, `X/integration/v3/test_b4_end_to_end.py` (11 cases): the
composed world end to end with NOTHING scripted, and the two clause maps pinned in code. No migration, no shared test file.

**Red — none by nature, and proved non-vacuous instead.** On a pristine `git archive` export of the P7 head `2c58609` with
the FINAL test file copied over it (`red-p8.log`; `microdrama` proven to load from the export) the file is **`11 passed in
94.83s`**: the package changes nothing in production, so there is nothing to make red. What proves its tests DETECT a
missing handler is a mutation: the same file with `B4_E2E_MUTATION=no-plan-handler` (a knob the gates never set — it drops
the plan handler from the composition) goes **`7 failed, 4 passed`** (`p8-mutation.log`) — the seven end-to-end cases go
red: the two switch cases on their own assertion (`the composed worker did not reach the expected state in 600 cycles`),
the staging, restart and three reconciler cases on the handler's absence; the four clause cases stay green (they are maps).
WIP: `wip/b4-p8-wip` (`94be2ac`, the file as session 3 left it — five cases, two failing).

Session 3's first run of this file (`p8-green-a.log`: 4 failed, 2 passed) found two defects in the tests' OWN making, both
fixed before the final green (`p8-green-b.log` 3 failed / `p8-green-c.log` 1 failed / `p8-green-d.log` the one case): the
switch case drove TWO composed worlds over ONE database, and **the offline world's ids are sequential**
(`SequentialIds("pipeline")`), so the second world re-minted the first's job ids and the chain died on `jobs_pkey` (the
job `FAILED`, `DUPLICATE_SEMANTIC_KEY`) — the case is now parametrized over an indirect world fixture, one world per
database; and `accept_count` was reached on B4's support module (it is `b3_support`'s).

| The brief's P8 list | Test (`test_b4_end_to_end.py::`) |
|---|---|
| intake → propose → LOCK Approve (the real decision route) → bible → episodes 1..N through the staging worker's own two calls with no scripting → exactly one `story_v3.season_critic` QUEUED and still QUEUED after further cycles | `test_the_staging_app_carries_the_whole_path_to_the_season_critic_and_adds_no_route` — the staging APP (`serve._build_app(world)`) serves `POST /v3/intake` and the decision route (the UI's command, `b3_support.lock_approve_command`); the staging WORKER (`build_handlers(world)` + `world.runtime(handlers)`) runs the chain: 20 members SUCCEEDED and never a 21st, every one under THIS route's approval; ONE critic job at round 1 with its work id; planning `BIBLE`; ten further cycles leave it QUEUED with no further call; the call kinds are exactly the season's five |
| the switch off and on end to end | `test_the_whole_path_runs_end_to_end_with_the_episode_critic_off_and_on[off\|on]` — off: NO critic invocation frozen; on (the environment variable's value through `from_env`): exactly one critic call per episode, `e1`…`e20` at attempt 1, each answered by the lane's own mock for that kind; both end in exactly one critic job |
| a worker restart mid-chain: a fresh composition continues the chain to N | `test_a_restarted_worker_continues_the_chain` — the composition rebuilt from NOTHING after EVERY cycle (more than N workers, none the first) reaches exactly N members and one critic job; no call made twice (one architect, one translation per episode; one bible call) |
| the staging app's own routes carry the path and add no route | the staging test: the route set is EXACTLY B2's fifty-three (`B2_HEAD_ROUTES`), the twenty-two V3 ones among them; `X/unit/api/test_serve_entries.py` UNEDITED and green in the sweep |
| `B_T5_CLAUSES` and `B_T6_CLAUSES` pin both maps in code (every clause has a case, every named test exists in its module) | `test_b_t5_every_clause_is_mapped_to_a_named_test` — eight clauses, the runs' `[20, 30]`, the seven tables; `test_b_t6_every_clause_is_mapped_to_a_named_test_with_the_split_pinned` — thirteen clauses, the split, the three first proved by B4; `test_nothing_in_the_role_tests_captures_statements` — the dropped clause's guard |
| the OB-3 oracle over every `story-v3-*` call kind of B2–B4, skipping none, autouse in B4's files | `test_the_ob3_oracle_is_autouse_in_every_b4_test_module_and_skips_no_call_kind` — each of B4's eight test modules binds it autouse; the seven kinds each resolve to the pin that owns them; a kind the oracle does not map FAILS BY NAME (`story-v3-season-critic:` — the call B5 will freeze first) |
| the composed reconciler on B4's calls (L18, L24) | `test_the_reconciler_reconstructs_b4_calls[architect\|translation\|episode-critic]` — a call recorded `SUBMITTED` by a worker that died before parking the job is `DONE_SETTLED`, never `VANISHED_UNKNOWN`; a fresh worker replays it: the episode completes once, the call never accepted or polled again |
| the V1-unchanged sweep (A1/A2/A3/B1/B2/B3 suites re-green; `make lint` + `make contracts-check`) | "Final sweep" below |
| the report's two clause → test mappings complete | "The B-T5 clause → test mapping" and "The B-T6 clause → test mapping, with the split" |

**Green on the worktree:** the file — `11 passed in 93.91s` (`p8-green.log`). `make lint` — "All checks passed!" / "785 files
already formatted" (`p8-lint.log`).

## The B-T5 clause → test mapping

Every clause of B-T5 (phase-B §12), each naming its file and cases. All in `X/integration/v3/test_b_t5_planning_role.py`
unless named.

| B-T5 clause | Test |
|---|---|
| 20 and 30 complete episodes planned | `test_a_whole_season_is_planned_under_the_role_with_the_seven_tables_empty[20-episodes]`, `[30-episodes]` — the real surfaces end to end: intake → propose → the real LOCK Approve → bible → episodes 1..N → exactly one `story_v3.season_critic` job |
| … with no asset, wardrobe-assignment, identity-lock or voice rows in the database | the same two cases: the seven tables asserted EMPTY through the fixture (superuser) connection, before and after each run (`_forbidden_counts`) |
| every planning connection runs under the restricted DB role | the same two cases: ONE `Database` on the role's DSN feeds the composed planning world (`planning_db` → `planning_world`); `SELECT current_user` on the pool is the role; the season drive's every read and write goes through that pool (`_plan_whole_season(planning_db, …)`) |
| … with no privilege on the exact tables (the seven) | `test_the_revoked_set_is_exactly_the_seven_tables`; `test_each_forbidden_table_refuses_the_role_and_admits_the_superuser[…]` |
| denial is verified with negative controls | `test_each_forbidden_table_refuses_the_role_and_admits_the_superuser[…]` (`has_table_privilege` ×4 false; an actual SELECT raises 42501); the positive controls in the same cases and in `test_the_role_reads_inserts_and_updates_what_planning_needs`; the view/function guard `test_no_view_or_security_definer_function_exposes_a_forbidden_table` |
| a forbidden read under the role raises and fails the planning job | `test_a_forbidden_read_inside_the_handler_fails_the_job_and_nothing_continues` — the probe, with its positive control |
| the statement-capture clause is dropped (OB-16 (a)) | `test_b4_end_to_end.py::test_nothing_in_the_role_tests_captures_statements` (P8) — no driver wrapper and no SQL capture in any of the three modules the role tests are built from (the role file, `b4_support.py`, `b3_support.py`); the oracle is the two facts (the run succeeds under the role; the role provably cannot read the seven) |
| the V3 writer opens no such table | `test_no_planning_module_names_a_forbidden_table_in_sql` (the source scan — with the one pinned reader hit, Deviations) and the two runs under the role (a forbidden open would raise 42501 and fail the job, as the probe shows) |

## The B-T5 DB-role mechanism as built

- **The role.** `md_plan_<pid>_<hex6>` — a per-session LOGIN role (`CREATE ROLE … LOGIN NOSUPERUSER NOCREATEDB
  NOCREATEROLE NOINHERIT`; no password: the ephemeral server runs trust auth, so the DSN's user IS the boundary),
  created by the fixture `planning_login` (session-scoped) over the superuser connection and dropped with it — the
  `runtime_login` shape (`X/conftest.py:127-140`). **No migration creates it**; no `M/` file names `md_plan`.
- **The fixtures** (in the test module; no shared-conftest edit): `planning_login` (session) → `planning_dsn`
  (function-scoped) → `planning_db` (ONE `Database` opened on the role's DSN) → `planning_world`
  (`build_pipeline_world(offline_settings, planning_db)`).
- **The exact grants and revokes**, made by the superuser connection over THIS test's database:
  `GRANT USAGE ON SCHEMA public TO <role>`; `GRANT SELECT, INSERT, UPDATE ON ALL TABLES IN SCHEMA public TO <role>`;
  `GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO <role>`; then, for each of the seven,
  `REVOKE ALL PRIVILEGES ON TABLE public.<table> FROM <role>`. No DELETE, no TRUNCATE; no default privileges altered.
- **The exact forbidden tables:** `assets`, `asset_lineage`, `voices`, `identity_locks`, `identity_lock_assets`,
  `reference_versions`, `v2_contract_documents`.
- **The connections that ran under it:** every connection of the composed planning world's pool — the intake
  command, B2's propose handler, the real LOCK Approve (the decision transaction), B3's bible handler, the
  `story_v3.plan_episode` handler and its join, the `LlmStep` rows, the completions, the `story_v3.season_critic`
  enqueue — plus the test's own drive reads (the cycle predicates and the Approve's command inputs). The superuser
  (fixture) connection did exactly: the fixture's role and grants, the emptiness assertions, the negative and
  positive controls, and the completeness reads.
- **The controls.** Per forbidden table: `has_table_privilege` false for SELECT, INSERT, UPDATE, DELETE; an actual
  `SELECT 1 FROM <table> LIMIT 1` on a connection logged in as the role raises `InsufficientPrivilege` (SQLSTATE
  42501, "permission denied"). Positive controls: the same statement succeeds on the fixture connection; the role
  reads `jobs` and `track_waits`; an INSERT and an UPDATE statement are admitted, a DELETE refused. The guard: every
  view of `public` (`pg_views`) and every `SECURITY DEFINER` function of `public` (`pg_proc.prosecdef`,
  `pg_get_functiondef`) names none of the seven — re-derived from the catalog at test time (one view `track_waits`
  over `jobs`; one function `md_apply_cap_amendment` over budget tables).
- **The probe.** A wrapper closing over the real composed handler issues, on the planning pool (the job's own
  connection) in a readonly transaction, `SELECT 1 FROM assets LIMIT 1` BEFORE calling the handler. Under the role
  the job FAILS (`permission denied for table assets`), nothing is written, nothing continues, and the scope shows
  `BLOCKED (failed)`. The positive control — the same wrapper over `SELECT 1 FROM jobs LIMIT 1` — completes the
  episode.
- **Each run's measured duration** (under the 45 % quota, on the pristine P6-head export, `red-p7c.log`):
  **20 episodes 16.72 s; 30 episodes 25.53 s** (19.64 s and 26.74 s on the first run) — far under the ten-minute
  bound, so the faster drive the note allowed is not needed.

## The B-T6 clause → test mapping, with the split

Every clause of B-T6 (phase-B §12), each naming its file and cases — **read from the maps the committed code pins**
(`B_T6_CLAUSES`, `B_T6_ALREADY_TESTED`, `B_T6_FIRST_PROVED_BY_B4` in `X/integration/v3/test_b4_end_to_end.py`, whose two
mapping tests fail if a name disappears). **The split:** clauses B2's and B3's builds already test on THEIR surfaces stay
theirs; B4 re-proves each on its own three calls (the middle column), and owns outright the three nothing had tested
(marked **B4 only**). File names drop `test_` and `.py`: `story_v3_plan_episode::x` is
`X/integration/v3/test_story_v3_plan_episode.py::x`; the one file outside that directory is `v3_story_contracts`,
which is `X/contract/contracts/test_v3_story_contracts.py`. The parametrized cases are the collected ids.

| B-T6 clause | B4's proof on its own calls (file :: cases) | Already tested before B4 (the split) |
|---|---|---|
| a crash mid-call resumes by logical_call_id with no second model call | `story_v3_plan_episode::test_a_mid_call_crash_is_resumed_by_logical_call_id_with_one_accept`; `story_v3_plan_episode::test_a_fresh_worker_polls_a_call_an_earlier_worker_submitted` `[architect]` / `[translation]`; `v3_episode_critic_switch::test_a_fresh_worker_polls_a_critic_call_an_earlier_worker_submitted`; `b4_end_to_end::test_the_reconciler_reconstructs_b4_calls` `[architect]` / `[translation]` / `[episode-critic]` | `story_v3_propose::test_a_fresh_worker_polls_a_call_an_earlier_worker_submitted`; `story_v3_bible::test_death_at_the_commit_boundary_replays_the_settled_output_exactly_once`; `story_v3_promote_profile::test_death_at_the_profile_commit_boundary_replays_the_settled_output_exactly_once` |
| invalid output -> a new attempt | `story_v3_plan_episode::test_a_failed_episode_shows_blocked_failed` `[out-of-band]` / `[truncated]` / `[unknown-cast-key]`; `story_v3_plan_episode::test_an_invalid_translation_output_is_repaired_on_the_same_architect_result` `[refused-output]` / `[truncated-output]`; `story_v3_plan_episode::test_an_unknown_output_field_is_refused_never_dropped`; `story_v3_plan_episode::test_a_translation_naming_other_line_ids_is_refused` `[other-id]` / `[missing]` / `[duplicate]`; `v3_episode_critic_switch::test_an_invalid_critic_call_is_an_invalid_attempt` | `story_v3_bible::test_a_truncated_generation_output_is_an_invalid_content_attempt`; `story_v3_bible::test_three_invalid_outputs_fail_the_job_and_write_nothing` |
| a refusal with defer_reason='QUOTA_5H' -> WAITING_QUOTA with retry_at | `story_v3_plan_episode::test_a_quota_refusal_parks_the_job_as_waiting_quota_and_it_completes_afterwards` `[architect]` / `[translation]`; `v3_episode_critic_switch::test_a_deferred_critic_call_parks_the_job_and_it_completes_afterwards` | `track_waits::test_every_quota_reason_maps` `[QUOTA_5H-WAITING_QUOTA]` / `[PACE_WEEK-WAITING_QUOTA]` / `[QUOTA_UNREADABLE-WAITING_QUOTA]` / `[CONCURRENCY-WAITING_QUOTA]` / `[BUDGET-WAITING_BUDGET]` / `[GATEWAY_UNAVAILABLE-WAITING_PROVIDER]` / `[PROVIDER_RATE_LIMITED-WAITING_PROVIDER]` / `[RATE_LIMITED-WAITING_PROVIDER]`; `story_v3_bible::test_a_deferred_call_parks_the_bible_job_and_writes_nothing` |
| provider-reason refusals project WAITING_PROVIDER (C-N16) | `story_v3_plan_episode::test_a_gateway_that_cannot_be_reached_parks_the_job_as_waiting_provider` | `track_waits::test_every_quota_reason_maps` `[QUOTA_5H-WAITING_QUOTA]` / `[PACE_WEEK-WAITING_QUOTA]` / `[QUOTA_UNREADABLE-WAITING_QUOTA]` / `[CONCURRENCY-WAITING_QUOTA]` / `[BUDGET-WAITING_BUDGET]` / `[GATEWAY_UNAVAILABLE-WAITING_PROVIDER]` / `[PROVIDER_RATE_LIMITED-WAITING_PROVIDER]` / `[RATE_LIMITED-WAITING_PROVIDER]` |
| a stale fence result is quarantined | `story_v3_plan_episode::test_a_stale_episode_result_is_never_written_as_current`; `story_v3_plan_episode::test_a_stale_job_settles_its_in_flight_call_before_the_fence_refuses`; `story_v3_plan_episode::test_the_composed_story_step_fences_a_plan_repair_attempt_on_stale_content` | `story_v3_propose::test_a_stale_fence_result_is_never_written_as_current`; `story_v3_bible::test_a_stale_bible_result_is_never_written_as_current` |
| runtime band, recap and CTA limits | `v3_episode_assembly::test_the_runtime_band_at_its_boundaries` `[104999-False]` / `[105000-True]` / `[135000-True]` / `[135001-False]`; `v3_episode_assembly::test_the_recap_limit_at_its_boundaries` `[10000-True]` / `[10001-False]`; `v3_episode_assembly::test_the_cta_limit_at_its_boundary`; `story_v3_plan_episode::test_a_failed_episode_shows_blocked_failed` `[out-of-band]` / `[truncated]` / `[unknown-cast-key]`; `v3_episode_prompts::test_the_mock_architect_runtime_lies_in_the_band` `[1]` / `[2]` / `[30]` | `v3_story_contracts::test_v3_production_limits_values` |
| the episode critic default-off, and on when MICRODRAMA_V3_EPISODE_CRITIC is set (C-M14) | `v3_episode_critic_switch::test_the_switch_is_off_by_default_and_reads_its_environment_variable`; `v3_episode_critic_switch::test_default_off_no_critic_invocation_is_frozen`; `v3_episode_critic_switch::test_on_makes_one_critic_call_per_content_attempt_over_its_pinned_prompt`; `b4_end_to_end::test_the_whole_path_runs_end_to_end_with_the_episode_critic_off_and_on` `[off]` / `[on]` | **nothing before B4 — B4 only** |
| every FrozenLlmCall carries a prompt_ref in v3_llm_prompts and re-renders byte-for-byte (C-M4, PB-6; OB-3) | `v3_episode_prompts::test_each_render_reproduces_the_registered_prompt_byte_for_byte`; `v3_episode_prompts::test_b3s_continuation_carries_the_three_pins`; `story_v3_plan_episode::test_the_handler_renders_the_pinned_prompt_refs_and_refuses_a_tampered_pin`; `story_v3_plan_episode::test_a_plan_job_without_a_prompt_pin_is_refused_before_any_model_call` `[critic_prompt_ref]` / `[prompt_ref]` / `[translation_prompt_ref]`; `story_v3_plan_episode::test_a_recovered_handler_re_renders_the_frozen_bytes`; `v3_episode_critic_switch::test_a_recovered_handler_re_renders_the_critic_prompt_and_freezes_it_once`; `b4_end_to_end::test_the_ob3_oracle_is_autouse_in_every_b4_test_module_and_skips_no_call_kind` | `story_v3_propose::test_the_handler_renders_the_pinned_prompt_ref_and_refuses_a_tampered_pin`; `story_v3_propose::test_a_revise_call_frozen_under_the_old_prompt_version_replays_byte_exact`; `story_v3_bible::test_the_frozen_bible_prompt_is_the_pinned_render_over_the_real_inputs` |
| two concurrent completions of the last required members -> exactly one continuation | `v3_episode_join::test_two_members_completing_concurrently_enqueue_exactly_one_critic_job`; `v3_episode_join::test_two_concurrent_completions_of_one_member_continue_once` | **nothing before B4 — B4 only** |
| process death at the commit boundary leaves no half-finished join (recovery re-evaluates over persisted members) | `story_v3_plan_episode::test_death_at_the_commit_boundary_replays_the_settled_output_exactly_once`; `v3_episode_join::test_death_mid_chain_recovers_and_continues_exactly_once` | `completion_seam::test_fault_injection_at_the_commit_boundary_rolls_the_whole_completion_back`; `story_v3_bible::test_death_at_the_commit_boundary_replays_the_settled_output_exactly_once`; `story_v3_promote_profile::test_death_at_the_profile_commit_boundary_replays_the_settled_output_exactly_once` |
| a failed or cancelled sibling never satisfies the join | `v3_episode_join::test_a_failed_or_cancelled_member_never_satisfies_the_join` `[failed]` / `[cancelled]` | **nothing before B4 — B4 only** |
| a handler returning CompletedInTransaction is never finished twice | `story_v3_plan_episode::test_episode_one_completes_through_the_seam_and_queues_episode_two` | `completion_seam::test_a_completed_in_transaction_outcome_is_recorded_without_the_runtime_finishing` |
| the lock tracer records the §7.1 chain with no LO-1/LO-5 event (OB-1) | `lock_order::test_b4_episode_completion_chain_conforms_with_no_lo1_or_lo5_event`; `lock_order::test_b4_terminal_continuation_chain_conforms_with_no_lo1_or_lo5_event` | `lock_order::test_b2_completion_seam_chain_conforms_with_no_lo1_or_lo5_event`; `lock_order::test_b3_bible_completion_chain_conforms_with_no_lo1_or_lo5_event`; `lock_order::test_b3_profile_completion_chain_conforms_with_no_lo1_or_lo5_event` |

B5 keeps the three join clauses (two concurrent completions, death at the boundary, a failed or cancelled sibling) green on
its own fan-in joins — they stay B-T6's clauses, gated here for the first time.

## Lessons L1–L25

Each lesson from B2's and B3's reviews, as a requirement on B4's own surfaces with the test that proves it (every home
validated against its module's source when this table was generated; file names shortened as in the B-T6 map).

| # | Source — what was found | B4's requirement | Proof → package |
|---|---|---|---|
| L1 | B2 review `api/serve.py:65` — the staging app dropped composed services | B4 adds **no route and no command**; its handler is served where the staging worker composes it (`build_handlers(world)` registers `story_v3.plan_episode`; `world.runtime`'s `v3_job_types` declares it) | `b4_end_to_end::test_the_staging_app_carries_the_whole_path_to_the_season_critic_and_adds_no_route`; `story_v3_plan_episode::test_the_plan_job_becomes_claimable_once_its_handler_is_registered`; `pipeline_world::test_every_job_spec_has_exactly_one_handler`; `X/unit/api/test_serve_entries.py` UNEDITED and green in the sweep (`s-u1`) — 53 routes, 22 V3 → P4, P8 |
| L2 | B2 review `handlers.py:648`; fix2 F1; B3 review `handlers.py:681` — calls never settled; a restarted worker could not poll; the reconciler's empty gateway | The lane gateway settles **every** B4 call kind with a valid mock for that kind; the result is a pure function of the persisted frozen request, so a worker built from nothing polls an earlier worker's call and a restart mid-chain continues the chain to N; B4's kinds ride the reconciler's gateway | `v3_episode_prompts::test_the_lane_output_dispatch_answers_each_call_kind`; `story_v3_plan_episode::test_an_unscripted_call_completes_for_each_b4_kind`; `story_v3_plan_episode::test_a_fresh_worker_polls_a_call_an_earlier_worker_submitted` `[architect]` / `[translation]`; `v3_episode_critic_switch::test_the_composed_worker_answers_the_critic_call_with_the_lanes_own_mock`; `v3_episode_critic_switch::test_a_fresh_worker_polls_a_critic_call_an_earlier_worker_submitted`; `b4_end_to_end::test_a_restarted_worker_continues_the_chain`; → P1, P4, P6, P8 |
| L3 | B2 review `commands.py:281`, `v3_api.py:264`, `jobs.py:1552` — resubmission created twice | Every B4 write path is idempotent under resubmission: a Retry double-click creates ONE replacement; a recovered completion writes ONE pack version, ONE continuity version, ONE critic report and ONE continuation; a round produces ONE terminal job; `register_b4_prompts` twice conflicts nothing | `story_v3_plan_episode::test_a_repeated_retry_creates_one_replacement`; `story_v3_plan_episode::test_a_completed_episode_is_never_replanned_by_replay`; `story_v3_plan_episode::test_death_at_the_commit_boundary_replays_the_settled_output_exactly_once`; `v3_episode_join::test_two_concurrent_completions_of_one_member_continue_once`; `v3_episode_join::test_two_members_completing_concurrently_enqueue_exactly_one_critic_job`; `v3_episode_join::test_death_mid_chain_recovers_and_continues_exactly_once`; `v3_episode_prompts::test_registration_is_idempotent_owned_by_b4_and_immutable`; → P1, P4, P5 |
| L4 | B2 review `core/jobs.py:1552` — Retry reused the failed generation's call ids | `story_v3.plan_episode` binds its replacement factory in **both** compositions; the real `retry_failed` yields fresh `logical_call_id`s, an unchanged `logical_work_id`, `replaces_job_id`, a preserved `causation_id`, the same pins | `story_v3_plan_episode::test_the_operators_retry_routes_through_the_plan_replacement_with_fresh_call_ids`; `story_v3_plan_episode::test_both_compositions_bind_the_plan_replacement`; → P4 |
| L5 | B2 review `core/jobs.py:1174` — `finish_in` bypassed the name-ownership check | The completion calls the shipped `finish_in` — never a copy, never `finish_with_operation`, never a direct status write; the seam code is not edited (`S/core/jobs.py` byte-identical to the base) | `story_v3_plan_episode::test_the_episode_completion_refuses_a_worker_that_lost_its_name_lock`; → P4 |
| L6 | B2 review `handlers.py:645` — no admission fence; a late stale result started another attempt | The completion fence refuses a stale episode result (nothing written, no continuation); B4's handler rides the composed `story_step` with `admission=story_admission` | `story_v3_plan_episode::test_a_stale_episode_result_is_never_written_as_current`; `story_v3_plan_episode::test_the_composed_story_step_fences_a_plan_repair_attempt_on_stale_content`; → P4 |
| L7 | B2 review `story_v3/propose.py:197` — the code's prompt version rendered | Each of B4's calls resolves the step input's **pinned** version, never the code's constant; a pin whose hash is not the registry's is refused; a missing pin is refused before any model call (the critic's too, while its switch is off); **every** frozen call passes the OB-3 oracle | `story_v3_plan_episode::test_the_handler_renders_the_pinned_prompt_refs_and_refuses_a_tampered_pin`; `story_v3_plan_episode::test_a_plan_job_without_a_prompt_pin_is_refused_before_any_model_call` `[critic_prompt_ref]` / `[prompt_ref]` / `[translation_prompt_ref]`; `v3_episode_assembly::test_a_missing_or_tampered_pin_is_refused_in_the_read_phase` `[missing-prompt_ref]` / `[missing-translation_prompt_ref]` / `[missing-critic_prompt_ref]` / `[another-prompt-prompt_ref]` / `[another-prompt-translation_prompt_ref]` / `[another-prompt-critic_prompt_ref]` / `[tampered-prompt_ref]` / `[tampered-translation_prompt_ref]` / `[tampered-critic_prompt_ref]` / `[unregistered-prompt_ref]` / `[unregistered-translation_prompt_ref]` / `[unregistered-critic_prompt_ref]`; `b4_end_to_end::test_the_ob3_oracle_is_autouse_in_every_b4_test_module_and_skips_no_call_kind`; the autouse oracle in each of B4's eight test modules → P1, P2, P4, P6, P8 |
| L8 | B2 review `handlers.py:661` — the critic's corpus was always `None`; B3 L8 | **Every critic and prompt input is the real record**: the critic reads the sealed candidate, the real previous state, the real predecessor pack at `recap_source`'s version and the bible at the job's `bible_version`; the architect prompt carries the real previous state; nothing renders as an empty block; an unresolvable input is refused, never guessed | `story_v3_plan_episode::test_the_frozen_architect_prompt_carries_the_previous_state_and_the_season_plan`; `story_v3_plan_episode::test_episode_two_opens_from_the_state_episode_one_left`; `v3_episode_critic_switch::test_on_makes_one_critic_call_per_content_attempt_over_its_pinned_prompt`; `v3_episode_prompts::test_the_renders_refuse_an_empty_input_block`; and `test_v3_episode_critic.py`'s 54 cases, each injected defect over a model-VALID pack flipping the verdict. (The brief's `::test_the_frozen_critic_prompt_carries_the_candidate_pack` is carried by the switch file's `test_on_makes_one_critic_call_per_content_attempt_over_its_pinned_prompt` — the candidate is byte-exact the attempt's two STORED outputs.) → P2, P3, P4, P6 |
| L9 | B2 review `prompts_b2.py:183` (a card) — chained substitutions rewrote markers inside inserted text | B4's renders substitute in **one** pass: an input containing `{{…}}` markers reaches the model verbatim | `v3_episode_prompts::test_render_never_rewrites_markers_inside_inserted_text`; → P1 |
| L10 | B2 review `test_story_v3_propose.py:489` (BLOCKING[test], a card) — the crash test had no settled LLM result | The crash tests drive the **real handler** until the model results are persisted and settled, **then** die at the boundary; recovery replays the settled output with **no second model call** and completes exactly once | `story_v3_plan_episode::test_death_at_the_commit_boundary_replays_the_settled_output_exactly_once`; `v3_episode_join::test_death_mid_chain_recovers_and_continues_exactly_once`; → P4, P5 |
| L11 | B2 review `review/v3_api.py:239` (a card) — manual JSON coercion in a route | **Does not apply:** B4 adds no route. B2's site is not fixed here (it stays B2's card) | — |
| L12 | B2 fix2 F2; fix2 review `handlers.py:673` | A late result for superseded content is refused **only after** its call is polled and settled — on the architect, the translation and the critic call | `b2_carry_over::test_a_terminal_replay_never_cancels_a_job_whose_later_attempt_is_in_flight`; `story_v3_plan_episode::test_a_stale_job_settles_its_in_flight_call_before_the_fence_refuses`; → P0.5 (the shared seam), P4 |
| L13 | B2 fix2 F3; fix2 review `mocks.py:131` | A mock reads **structured fields, never the operator's free text**; a forged marker inside any input changes neither the dispatch nor a mock's reading | `v3_episode_prompts::test_a_forged_marker_in_an_input_changes_no_dispatch_or_reading`; `b2_carry_over_pure::test_the_count_is_read_even_when_the_idea_forges_the_end_marker` `[1]` / `[2]`; `b2_carry_over_pure::test_an_ambiguous_tail_is_never_guessed` `[1]` / `[2]`; `b2_carry_over::test_the_mock_reads_the_selected_count_past_a_forged_end_marker`; → P0.5 (item 5), P1 |
| L14 | B2 fix2 F4; fix2 review `mocks.py:134`, `propose.py:159` | Distinctness and validation compare **substance**, not ids or slot labels: the handler mints every demand id from keys and trusts no model-supplied id; the translation must cover every architect `line_id`; a colliding key is refused by a named error | `v3_episode_assembly::test_a_colliding_key_is_refused` `[extra-extra]` / `[extra-principal]` / `[principal-principal]` / `[location]` / `[secret]` / `[debt]`; `v3_episode_assembly::test_the_wires_keys_become_exactly_the_demand_ids_the_one_minter_mints`; `story_v3_plan_episode::test_a_translation_naming_other_line_ids_is_refused` `[other-id]` / `[missing]` / `[duplicate]`; `b2_carry_over_pure::test_twins_whose_digits_carry_meaning_are_distinct_stories` `[0-vs-10]` / `[3-vs-30]` / `[1997-vs-2003]` / `[thai-3-vs-30]`; `b2_carry_over_pure::test_proposals_titled_with_roman_numerals_are_one_story_indexed_twice` `[upper]` / `[lower]` / `[title-case]`; → P0.5 (items 2 and 3), P2, P4 |
| L15 | B2 fix2 F5; fix2 review `propose.py:198` | **No operator note or input is ever dropped silently**: an output field the handler would drop is refused; the chain plans **exactly N** episodes, N from the approved proposal (C-M15 made it the operator's selected count) | `story_v3_plan_episode::test_an_unknown_output_field_is_refused_never_dropped`; `v3_episode_join::test_the_whole_initial_chain_ends_in_exactly_one_season_critic_at_round_one`; `b_t5_planning_role::test_a_whole_season_is_planned_under_the_role_with_the_seven_tables_empty` `[20-episodes]` / `[30-episodes]`; `b2_carry_over::test_a_revise_with_duplicate_note_keys_is_refused_before_anything_commits`; the chain's length at N = 20 and N = 30 in the role file's two runs; `_assert_complete` in each end-to-end case → P0.5 (item 4), P1, P4, P5, P7, P8 |
| L16 | B2 fix2 F6 | **One prompt pin plus one logical call id always renders the same bytes**: the renders are pure functions of stored content; the moot pair is not rebuilt | `v3_episode_prompts::test_each_render_reproduces_the_registered_prompt_byte_for_byte`; `story_v3_plan_episode::test_a_recovered_handler_re_renders_the_frozen_bytes`; `v3_episode_critic_switch::test_a_recovered_handler_re_renders_the_critic_prompt_and_freezes_it_once`; → P1, P4, P6 |
| L17 | B3 review `lock_gate.py:212` — a pin resolved against a registry the production app never seeded | B4's prompts are registered at **every** composition that can reach a B4 pin resolver — all three call sites of `register_b3_prompts` | `v3_episode_prompts::test_each_composition_registers_the_b4_prompts` `[staging]` / `[api]` / `[production]`; `v3_episode_prompts::test_every_call_site_of_b3s_registration_registers_b4s_too`; → P1 |
| L18 | B3 review `handlers.py:681` — the reconciler could not reconstruct accepted calls | B4's three call kinds are covered by the composed reconciler (the B4 twin of B3's recovery test: a call the worker recorded `SUBMITTED` before dying is `DONE_SETTLED`, never vanished) | `b4_end_to_end::test_the_reconciler_reconstructs_b4_calls` `[architect]` / `[translation]` / `[episode-critic]`; `b3_carry_over::test_a_call_that_died_before_its_accept_is_resubmitted_once_never_settled_from_a_fabricated_result`; `b3_carry_over::test_a_call_the_scheduler_settles_carries_the_gateway_provenance_not_a_constant`; → P8; the P0.6 fixes it rides |
| L19 | B3 review `tiers.py:222` — duplicate keys, a key shared by an extra and a principal | B4's key → demand resolution refuses an ambiguous key with a named error before any model call; it never resolves by position | `v3_episode_assembly::test_a_colliding_key_is_refused` `[extra-extra]` / `[extra-principal]` / `[principal-principal]` / `[location]` / `[secret]` / `[debt]`; → P2 |
| L20 | B3 review `bible.py:799` — a decision keyed on the track state alone | B4's join keys on the **persisted round** — the carrier and the member ledger — never on the planning state or on `episode_count` alone for a scoped round | `v3_episode_join::test_a_scoped_round_stops_at_its_last_member_and_never_reaches_the_episode_after_it`; `v3_episode_join::test_the_join_keys_on_the_persisted_round_never_on_the_planning_state`; → P5 |
| L21 | B3 report findings 5 and 9 — random job order under the fake clock; `BLOCKED (failed)` needs a logical work id | B4's tests order jobs through `b3_support.jobs_in_enqueue_order`; every B4 enqueue carries its `logical_work_id`, so a failed episode shows `BLOCKED (failed)` | `story_v3_plan_episode::test_a_failed_episode_shows_blocked_failed` `[out-of-band]` / `[truncated]` / `[unknown-cast-key]`; `v3_episode_join::test_a_failed_or_cancelled_member_never_satisfies_the_join` `[failed]` / `[cancelled]`; → P4, P5 |
| L22 | B3's fix round and check — `chains/b3/FIX1_FINAL.md`, `CHECK.md` | Both read at Step 0 (session 1; the note's sources name them); every lesson they add is mirrored on B4's own surfaces as L23–L25 | → the three rows below |
| L23 | B3 fix `lock_gate.py:212` — a pin resolved against a registry the production app never seeded | Every composition that can reach a B4 pin resolver registers B4's prompts | `v3_episode_prompts::test_each_composition_registers_the_b4_prompts` `[staging]` / `[api]` / `[production]`; → P1 |
| L24 | B3 fix `handlers.py:681` — the reconciler's empty gateway | B4's kinds ride the one request-reconstructing gateway the reconciler shares; the reconciler labels what it settles with the gateway's own provenance | `b4_end_to_end::test_the_reconciler_reconstructs_b4_calls` `[architect]` / `[translation]` / `[episode-critic]`; and `test_b3_carry_over.py` → P8, P0.6 |
| L25 | B3 fix `tiers.py:222` / `bible.py:799` — a key declared twice; a decision keyed on the track state alone | B4's cast index refuses an ambiguous key before any model call; B4's join keys on the persisted round | `v3_episode_assembly::test_a_colliding_key_is_refused` `[extra-extra]` / `[extra-principal]` / `[principal-principal]` / `[location]` / `[secret]` / `[debt]`; `v3_episode_join::test_a_scoped_round_stops_at_its_last_member_and_never_reaches_the_episode_after_it`; → P2, P5 |

## Design-note edits

Every place the build pinned something `B4-design-note.md` left open (the note is updated before each commit; its version line names the
package):

- **v0.2 (before P0.5 and P0.6, session 1):** §12 — as-built notes on P0.5 item 5 (a second hole in the count reader: an idea opening with a
  newline put a FORGED count line at a line start; the one-unit read closes both), on P0.5 item 1 (`PENDING_SUBMIT` is neither a rearm nor
  an observation — it is fenced), on P0.6 items 1–3 (the as-built shapes of `story_gateway_provenance`, `accepted_request_text`'s
  pre-accept states, `_free_extras_key`).
- **v0.3 (before P1):** §2.6 — `B4_PROMPT_IDS`, `register_b4_prompts` registering every version in one transaction, the three resolvers
  failing `NotFound` on an unregistered composition; §4.1 — how a mock reads (`_section_fields`: a section's first run by `prefix: `, one
  value line per nested template label; a non-label non-value line ends the first run, a `=== ` marker ends the section), the trusted lines
  matched as whole lines at a line start, the fixed values (`ไปไหม`/`ใครวะ`/`บอกมา`, the English phrases, `Episode <n>: The Ledger Tightens`,
  the tier and key fallbacks), the NEW outfit keys `everyday` (a character) and `crowd` (an extras role) with `neutral`, the psychology
  entries over every PRINCIPAL/SUPPORTING bible character, the recap's reading of `beat_id` and the FIRST `line_ids` id with its own-numbering
  fallback, and that P1 proves n > 1's band over a `b3_support.build_pack` predecessor whose one recappable beat is exactly the 10 s cap (P2 and
  P4 prove the mock's own 7_000 ms chain); §4.3 — the three marker constants, `_DISPATCH` keyed by exact equality, the translation mock echoing
  `text_en` unchanged, `episode_text` as the merged candidate with the candidate's own labels prefixed (`> text_zh:` / `> > 你去吗？`).
- **v0.4 (before P2):** §3.2 — as built: the structural walk against each call's own frozen schema (nothing dropped, everything named),
  effects typed by kind, ONE path vocabulary for the assembly's and B1's model errors (indexes in brackets), the named refusals the v0.1–0.3
  note did not list (a duplicate visible-cast / wardrobe / psychology entry, the lines-versus-beats disagreement, a malformed prop
  reference, the cliffhanger, the runtime band), a NEW named rule — a psychology entry for a character that does not appear is refused
  (C-M13a) — the two sides' order (all the architect's checks, then the translation's) and a mixed `appearance_states` list; §3.3 —
  `derive_continuity(previous, pack)` (no `bible` argument: no rule reads it) and three readings pinned — location = the scene of the last
  WARDROBE entry (an off-stage speaker does not move a character), first-appearance order = visible cast, then wardrobe, then lines, and
  "appears" for secrets = seen or heard — plus `continuity_fields`, `chain_continuity`, `continuity_record`; §3.4 — as built:
  `PlanJobInputs.episode_number` a field, the three pins' refusals by kind, B3's `load_bible_job_inputs` reused by duck-typing, the
  past-N refusal, `seam_for_bible_version` over the SUCCEEDED bible job's own `outcome.result`, and each read-phase refusal's kind;
  §4.1 — two corrections to the P1 mock (the `SAME` reading; psychology only for the characters the scenes show); §15 — the module-scoped
  `canon` fixture and B-T6-f's boundaries as the tests reach them; §16 — the hand-off names.
- **v0.5 (before P3):** §5.1 — the rule ids are lowercase snake_case (`CriticFindingV3.rule_id` is an `Identifier`), `RULE_ORDER` and its stable sort, `report_findings`, a finding's target as a path in the assembly's vocabulary and its evidence by KEY / `@k` / secret id; §5.2 — as built: `critique_episode(candidate, *, previous, predecessor, bible)` (no `approved_episode_count`: no §6.1 rule reads N), rule 1 fail closed (a model error a rule re-states is that rule's, by location or by message; one nothing re-states stays under rule 1), rule 9's three more ids (`episode_recap_on_first_episode`, `episode_recap_missing`, `episode_recap_source_mismatch`) and one finding per unknown beat, rule 12's two severities under one id, rule 10 on a prop's FIRST entry, rule 11 per scene with the midnight-wrapped window, rule 13 in first-appearance order; §5.4 — `LIGHT_STATE_WINDOWS` as `(start, end)` inclusive; §14 — `b4_support.py`'s fixtures and generic builders; §16 — the hand-off names. *(Session 3:)* §5.1 — an unknown speaker's evidence names the line, never the bare demand id.
- **v0.6 (before P4):** §8 — as built: the structural check is the assembly over an EMPTY translation; an output the frozen schema refuses is `INVALID_OUTPUT` at settlement (the assembly's named error the second guard); the notes a failure carries; `tracks` / `settings` accepted for the lane's one shape. §8.1 — `complete_episode`'s signature, the cause and the fail-closed reason read BEFORE `finish_in`. §9 — `episode_join.py` as built (the ledger and the rule in their final form; P4's membership `1..N`; the vacuous-membership guard; `NO_CARRIER_REASON` and `NO_CAUSE_REASON`; the terminal enqueue's replay). §14 — the P4 shared surfaces and the P4 helpers; the lock-order block's three tests; `_composed`'s `pop(…, None)`. §15 — the P4 test home as built (the 20-episode chain, re-enqueueing for other pins, the provider-reason park).
- **v0.7 (before P5):** §1 — the carrier as built: the same bound validator as `SeasonCriticStepInput`'s, both or neither, and a NEW named rule — a job's own episode is one of its round's authorized episodes; the model does not refuse a later round without its carrier (the join fails closed, the result names why). §9 — `round_members`, the carrier-aware `fail_closed_reason`, the carrier on both continuations, `next_critic_round` on later rounds. §14 — the P5 shared rows (the step input's two fields; `episode_join.py`), the fourth lock-order case and the P5 helpers.
- **v0.8 (before P6):** §6 — as built: the field and its `from_env` line; the switch read inside the handler; the critic call's constants; an invalid critic output DROPS the architect result; `llm_episode_findings` — the exact target match, the slug rule id (the report's `Identifier`), the evidence bound. §14 — the P6 rows and helpers.
- **v0.9 (before P7):** §11 — as built: the four fixtures; what the superuser connection does; the probe and its positive control; the source scan's one pinned hit (`reader.py`, B1's compatibility reader); the runs' measured durations; the non-vacuity knob. §14 — the P7 row.
- **v1.0 (before P8):** §15 — as built: the staging APP and the staging WORKER literally; the switch case parametrized over an indirect world fixture because **one composed world per database** is a rule (the offline world's ids are sequential); the restart after every cycle; the reconciler on each B4 kind; the clause maps in code (`B_T5_CLAUSES`, `B_T6_CLAUSES`, `B_T6_ALREADY_TESTED`, `B_T6_FIRST_PROVED_BY_B4` — a home is `(the module under tests/, the test)`, read from each module's SOURCE); the OB-3 oracle test (autouse in each of B4's eight test modules; the FIRST matching prefix is the most specific — an earlier draft of that test wrongly asserted the prefixes were sorted by length, which the declaration order is not); the `B4_E2E_MUTATION` knob. **Also v1.0, a repair to the note itself:** the P6 as-built paragraph had been inserted INSIDE the P5 one by an earlier anchored insertion (the version line also still read "Version 0.7" at v0.9); the two paragraphs are back in order, their content unchanged, and the line reads Version 1.0.

## Hand-off seam points for the next briefs

Line numbers re-read from the tree at the FINAL head `8ebf1c8` (session 4: `grep -n` over every symbol below; every
line is unchanged since the package that built it, except `plan_episode.py` and `episode_critic.py`, which P6 shifted).

| For | Where (`file:line`) | What |
|---|---|---|
| B5 | `S/story_v3/episode_join.py:322` (`_enqueue_season_critic`; the `SeasonCriticStepInput(...)` at `:352`; called from `continue_round`, `:369`) — as of P8 (`8ebf1c8`) | **the `story_v3.season_critic` enqueue site.** B4 enqueues the job UNPINNED at critic round `next_critic_round(tx, season_id=…)`; `logical_work_id = season-critic:<scope>`; semantic key `story_v3.season_critic:<scope>:r<critic round>:g<generation round>`; `generation_round` = the completing job's; `causation_id` = the completing job's id; carrying the round's `repair_origin` and `authorized_episode_numbers` (neither for the initial round). B5 adds its pin to `SeasonCriticStepInput` (`S/contracts/v3_story.py:1104`; its carrier pair at `:1109-1110`) and stamps it here |
| B5 | `S/contracts/v3_story.py:1045` (`PlanEpisodeStepInput`; the validator at `:1087`); `S/story_v3/episode_join.py:214` (`round_members`), `:222` (`fail_closed_reason`), `:267` (`_enqueue_member`) — as of P8 (`8ebf1c8`) | **the round carrier and the cause rule every later-round producer must follow.** Set BOTH carrier fields on every member — the WHOLE authorized set, ascending or not (the join sorts it), and the job's own episode must be in it — and give every member ONE shared `causation_id` (the round's origin: B5's approval event or its critic job). A job of a later round without the carrier, or without a cause, still completes and continues NOTHING; its result names why (`continuation_reason`) |
| B5 | `S/story_v3/episode_join.py:252` (`next_critic_round`); `:238` (`next_plan_round`) — as of P8 (`8ebf1c8`) | **the ONE next-critic-round resolver** (one past the scope's highest existing `story_v3.season_critic` round, any status, any generation) which B5 may replace; and a member's own next planning round (one past the highest any plan job of the scope carries for that episode) |
| B5 | `S/story_v3/episode_join.py:180` (`decide_continuation`), `:142` (`read_member_ledger`) — as of P8 (`8ebf1c8`) | **the single pure seam where B5's stopping decision goes** (OR-4: the carrier is a ceiling). The ledger is by cause + episode; the fold: any SUCCEEDED → done, else any FAILED/CANCELLED → blocked, else live → pending, none → not enqueued |
| B5 | `S/story_v3/episode_assembly.py:870` (`derive_continuity(previous, pack)`), `:1003` (`continuity_fields`), `:1012` (`chain_continuity`), `:1023` (`continuity_record`), `:1164` (`load_plan_job_inputs(tx, store, payload)`), `:1135` (`PlanJobInputs`), `:1078` (`resolve_plan_prompts(tx, payload)` — the three pins by their PINNED versions), `:1095` (`seam_for_bible_version`); `S/story_v3/episode_critic.py:862` (`critique_episode(candidate, *, previous, predecessor, bible)`), `:898` (`report_findings`), `:97` (`RULE_ORDER`), `:148` (`LIGHT_STATE_WINDOWS`), `:125` (`RENDER_REQUIRED_FIELDS`), `:176` (`EpisodeFinding`), `:930` (`llm_episode_findings(output, pack)` — B3's defensive reader for an LLM critic's output, the shape B5's season critic can reuse) — as of P8 (`8ebf1c8`) | **the derivation the §6.2 rules and the closure revalidation read** (`chain_continuity` is the fold over a bound set); the read phase a later round's producer reuses; the per-episode critic the §6.1 re-check imports (pure, over real records — it restates B1's model rules, so a direct call is as strict as a handler call) |
| B5 | `S/story_v3/plan_episode.py:422` (`complete_episode`; the `CriticReportV3.seal(...)` at `:495`; the LLM critic's findings ride the same `findings=` list, `:495-505`) — as of P8 (`8ebf1c8`) | **the episode critic report's shape:** `critic:<scope>:<n>`, scope `episode`, `episode_number = n`, one version per completed planning attempt (written with the pack and the continuity state in one bundle); `CriticFindingV3(severity, rule_id, target = CriticTargetV3(kind, ref), evidence)`; deterministic rule ids lowercase snake_case, an LLM finding's prefixed `llm-` (the job result's summary namespaces it `llm:`); an honest EMPTY report for a clean episode; never a CRITICAL |
| B5 | `S/story_v3/plan_episode.py:556` (`enqueue_plan_replacement`), `:636` (`bind_plan_replacement`) — as of P8 (`8ebf1c8`) | **the operator's Retry for a failed member:** a replacement with a fresh generation-round identity (fresh call ids), the same `logical_work_id`, round, carrier, cause and pins, fenced at the current revision; idempotent per (failed job, current revision). A CANCELLED member has no Retry path (Findings 5) |
| B5 | `S/story_v3/prompts_b4.py:487` (`render_architect_prompt`; its previous-findings block) — as of P8 (`8ebf1c8`) | OR-5 A: a Revise's notes may ride it as value lines behind a carrier B5 adds; the v1 text needs no change |
| B5 | `S/story_v3/prompts_b4.py:1041` (`B4_PROMPT_IDS`), `:1054` (`register_b4_prompts(db)` — every version in one transaction, `owner_package='B4'`), `:1071` (`_pin`), `:1079` / `:1084` / `:1089` (the three resolvers, each `NotFound` on an unregistered composition); the call sites of `register_b4_prompts`: `S/pipeline/world.py` and `S/pipeline/production.py` beside B3's, `S/api/compose.py` under the `_NullDb` guard — as of P8 (`8ebf1c8`) | **how a B5 prompt registers and pins** — the precedent to copy: three module constants, three renders over `> ` value lines in ONE pass, line 1 the call marker, and the pins resolved by their pinned version. B5's `story_v3.season_critic` call is a kind B4's OB-3 oracle does not map (`b4_support.ALL_CALL_PINS`, `test_b4_end_to_end.py::test_the_ob3_oracle_is_autouse_in_every_b4_test_module_and_skips_no_call_kind` proves it fails by name on exactly that prefix): B5 adds its `(prefix, step-input attribute)` row |
| B5 | `S/story_v3/plan_episode.py:128` (`MAX_CONTENT_ATTEMPTS = 3`), `:141-142` (`EPISODE_CRITIC_MODEL`, `EPISODE_CRITIC_DEADLINE_S`), `:193` (`_critic_call` — the id `story-v3-episode-critic:<scope>:e<n>:r<round>:g<gen>:a<attempt>`); `S/story_v3/prompts_b4.py:684` (`render_episode_critic_prompt`), `:582` (`render_translation_prompt`), `:713` (`episode_text` — the candidate as text); `S/pipeline/mocks.py`'s `mock_episode_critic_output` — as of P8 (`8ebf1c8`) | **the switchable LLM critic, as built (C-M14, OB-15 (b)):** `Settings.v3_episode_critic`, read inside the handler at every dispatch; its CRITICAL repairs, its MAJOR and MINOR ride the persisted report as `llm-`-prefixed rule ids (the job result's summary namespaces them `llm:`); an invalid critic output is a whole new content attempt. B5's season critic has the same shape to follow |
| B5 | `X/integration/v3/test_b4_end_to_end.py` — `B_T5_CLAUSES`, `B_T6_CLAUSES`, `B_T6_ALREADY_TESTED`, `B_T6_FIRST_PROVED_BY_B4` and `B4_TEST_MODULES`; `X/integration/v3/b4_support.py:32` (`ALL_CALL_PINS`), `:71` (`assert_every_frozen_call_passes_ob3`), `:188` (`to_plan_one` — a scope whose `plan_episode(1)` is QUEUED and pinned, built through the real surfaces), `:932` (`enqueue_round` — a later round the way B5 will enqueue it) — as of P8 (`8ebf1c8`) | **the clause maps and the helpers B5 extends.** The B-T6 split names the three join clauses B5 keeps green on its own fan-in joins; B5's new homes go in `B_T6_CLAUSES` and its own gate's map; `test_b_t6_every_clause_is_mapped_to_a_named_test_with_the_split_pinned` asserts B4's homes sit in a B4 module or the lock tracer's — B5 adds its own set beside it, never widens B4's |

## LOCK-ORDER proposals

**None.** Every B4 transaction is expressed in v1.4.1's existing ranks and guards (the note's §13): the episode completion = #2a the scope track FOR UPDATE → the fence (SHARE, re-entrant) → no #4 → #5 its own job row via the shipped `finish_in` → the L27-guarded documents → the join's plain reads → the continuation `enqueue` → the L2 outbox leaf last; each replacement factory inside `retry_failed`'s own transaction; prompt registration its own short transaction. The tracer conformance tests are the proof, all green in the sweep (`s-i4b`): `test_lock_order.py::test_b4_episode_completion_chain_conforms_with_no_lo1_or_lo5_event` and `::test_b4_terminal_continuation_chain_conforms_with_no_lo1_or_lo5_event`, each with its negative control (`::test_an_episode_document_locked_before_its_scope_track_is_an_lo3_breach`) and the "no #4" probe (`::test_b4_episode_completion_never_takes_the_season_row`, the bible completion its positive control). `LOCK-ORDER.md` is not edited (`git diff --stat 46637e0 HEAD -- docs` is empty).

## Shared-registry edits

Every edit to a shared surface (each strictly additive) and every shared test file.

**P0.5** (`0c9657e`): `S/llm/step.py` — `_replays_in_flight` → `_replays_observed_operation` over `_REPLAYED_STATES` (the seam's replay
condition and its contract comment; A0's module, the brief's listed row). `S/story_v3/propose.py` — the distinctness rule (`_substance` keeps
digits; `_body_shape`, `_digit_runs`, `_indexed_twice`, `_not_materially_distinct`). `S/story_v3/lock_gate.py` — `B2DecisionService` and
`build_b2_decision_service` returning it. `S/pipeline/mocks.py` — `_COUNT_TAIL` / `_requested_episode_count`.

**P0.6** (`80801db`): `S/pipeline/handlers.py` — `story_gateway_provenance`, `accepted_request_text`, `build_story_gateway` reading both.
`S/pipeline/world.py` — the composed reconciler's provenance. `S/pipeline/mocks.py` — `_free_extras_key`.

**P1:** `S/contracts/v3_story.py` — `PlanEpisodeStepInput` gains the three OPTIONAL pins `prompt_ref`, `translation_prompt_ref`,
`critic_prompt_ref` (`PromptRef | None = None`) and a docstring; no other record model, no generated schema (146 / 118 / 190 unchanged).
`S/story_v3/bible.py` — `_enqueue_episode_one` stamps the three pins (one import block, three keyword arguments, the docstring); nothing
else in B3's file. `S/pipeline/mocks.py` — the B4 block (`_TRUSTED_LINE`, `_trusted_int`, `_trusted_flag`, `_section_fields`, `_prefixed`,
`mock_architect_output`, `_lines_of_beat`, `mock_translation_output`, `mock_episode_critic_output`), three `_DISPATCH` entries, `__all__`.
`S/pipeline/world.py` — the `register_b4_prompts` import and call beside B3's. `S/pipeline/production.py` — the same (the third composition,
the note's §2.6). `S/api/compose.py` — the same under the `_NullDb` guard. **Shared test file** `X/integration/v3/test_story_v3_bible.py` —
`test_the_bible_completes_through_the_seam_and_queues_episode_one`'s absence pin (`:197`) flips to a presence pin over the three pins and
their prompt ids, with a comment naming the listed row. `prompts_b2.py` and `prompts_b3.py` byte-identical (`git diff --stat` names neither).

**P2:** `S/pipeline/mocks.py` — B4's own block only (`mock_architect_output`): the previous-state `SAME` reading (`_prefixed(entry, …)`
instead of the whole value line) and psychology entries only for the appearing characters. `X/integration/v3/b4_support.py` (B4's own
helper module) — the P2 helpers. `X/integration/v3/test_v3_episode_prompts.py` (B4's own P1 file) — one case appended,
`test_the_mock_keeps_what_the_previous_state_gives`. **No other shared file, no contract model, no migration** (`make contracts-check`
146 / 118 / 190).

**P3:** no shared code. New `S/story_v3/episode_critic.py` (imports `_normalized_text` from `S/story/` and `Finding`, `finding_line`, `finding_summary`, `has_blocking` from `bible_critic.py` — neither edited). `X/integration/v3/b4_support.py` (B4's own helper module) — the generic builders moved in from the assembly tests, plus `critique` and `unvalidated`. `X/integration/v3/test_v3_episode_assembly.py` (B4's own P2 file) — refactored onto those builders: the same 39 test functions, 128 cases, no assertion weakened. New `X/integration/v3/test_v3_episode_critic.py`.

**P4:** `S/pipeline/handlers.py` — the story lane registers `story_v3.plan_episode` over the composed `story_step` and gateway (one import, one block, one comment line). `S/pipeline/world.py` — `v3_job_types`' literal gains `story_v3.plan_episode` (the listed row: `story_v3.season_critic` alone stays undeclared) and `bind_plan_replacement(db, jobs)` beside B3's. `S/api/compose.py` — the same binding. New `S/story_v3/plan_episode.py` and `S/story_v3/episode_join.py`. **Shared test files:** `X/unit/pipeline/test_pipeline_world.py` — T029's subtraction narrows to `{"story_v3.season_critic"}` and its positive set gains `story_v3.plan_episode` (the listed row). `X/integration/v3/test_b3_end_to_end.py` — `_composed` drops `story_v3.plan_episode` (`handlers.pop(…, None)`, with a comment naming the listed row: a no-op on a tree without the handler, so its five QUEUED pins, its call kinds and its documents stay exactly as written). `X/integration/v3/test_lock_order.py` — three cases appended (the conformance, its LO-3 negative control, the "no #4" probe). `X/integration/v3/b4_support.py` — the P4 helpers. `test_commands.py`, `X/unit/api/test_serve_entries.py` and `test_discriminator.py` unedited.

**P5:** `S/contracts/v3_story.py` — `PlanEpisodeStepInput` gains the two OPTIONAL carrier fields `repair_origin: CriticRepairOrigin | None = None` and `authorized_episode_numbers: tuple[int, …] = ()` with `_bound_episode_numbers` (the same validator as `SeasonCriticStepInput`'s) and `_round_carrier` (both or neither; the job's own episode in its set); no other record model, no generated schema (146 / 118 / 190). `S/story_v3/episode_join.py` — `round_members`, the carrier-aware `fail_closed_reason`, the carrier on both continuations. **Shared test file** `X/integration/v3/test_lock_order.py` — a fourth case appended (the terminal row's chain). `X/integration/v3/b4_support.py` — the P5 helpers; the invocation and drive helpers became round-aware (`round_no`, default 1 — P4's callers are unchanged).

**P6:** `S/config.py` — `Settings.v3_episode_critic: bool = False` and its `from_env` line `"v3_episode_critic": flag("V3_EPISODE_CRITIC")` (the brief's one field and one line). `S/story_v3/episode_critic.py` (B4's own) — `llm_episode_findings`, `_slug`. `S/story_v3/plan_episode.py` (B4's own) — the critic call, two constants, step (4) of the loop. `X/integration/v3/b4_support.py` — the P6 helpers; `plan_world` gains `settings=`. No other file.

**P7:** no production file, no shared test file. New `X/integration/v3/test_b_t5_planning_role.py` — its four fixtures live in the module (`X/conftest.py` unedited, as the brief's default).

**P8:** no production file, no shared test file. New `X/integration/v3/test_b4_end_to_end.py`. **The untouched set, re-read at `8ebf1c8`** (`git diff --stat 46637e0 HEAD -- <paths>` is empty for every one): `S/core/` (every module, `v3_tracks.py` included — no edge), `S/workers/` (the runtime), `S/api/serve.py`, `S/review/`, `S/contracts/v3.py`, `S/contracts/jobs.py`, `S/story/`, `S/story_v3/prompts_b2.py`, `prompts_b3.py`, `bible_critic.py`, `tiers.py`, `promote_profile.py`, `demands.py`, `S/testing/`, `S/llm/reconciler.py`, `M/` (the tail 0080–0083), the generated contracts, `X/conftest.py`, `tests/lock_tracer.py`, `test_commands.py`, `test_discriminator.py`, `X/unit/api/test_serve_entries.py` and `docs/`. **Everything B4 changed against the base: 33 files, +15,312 / −83** — 16 under `S/` (5 new, B4's own modules: `episode_assembly.py`, `episode_critic.py`, `episode_join.py`, `plan_episode.py`, `prompts_b4.py`; and 11 shared rows: `api/compose.py`, `config.py`, `contracts/v3_story.py`, `llm/step.py`, `pipeline/handlers.py`, `pipeline/mocks.py`, `pipeline/production.py`, `pipeline/world.py`, `story_v3/bible.py`, `story_v3/lock_gate.py`, `story_v3/propose.py`) and 17 test files (13 new — `b4_support.py` and twelve test modules — and 4 shared, each additive: `test_b3_end_to_end.py`, `test_lock_order.py`, `test_story_v3_bible.py`, `test_pipeline_world.py`).

## Deviations

- **P2 — the CTA's exact 5_001.** `estimate_line_ms` moves in 300 ms steps, so the assembly cannot PRODUCE an estimate of 5_001 ms. The
  test pins the MODEL's boundary (5_000 accepted, 5_001 refused, on `CallToActionV3` — B1's own contract test pins only the constant's
  value) beside the assembly's (14 Thai code points → 5_000 accepted; 15 → 5_300 refused by name). The runtime's and the recap's ±1 ms
  are reached through the real assembly.
- **P2 — `derive_continuity(previous, pack)`.** The note's v0.1 signature carried a `bible` argument that no rule reads; dropped.
- **P2 — one module-scoped scope for the pure tests.** 128 cases each building a real scope took 6:45; the tests that only READ now share
  one database and one scope (`canon`, built once through the real surfaces), and each test that WRITES builds its own — the file runs in
  1:33. No assertion was weakened by it.

## Findings

1. **A defect in P1's mock, found by P2 and fixed in P2** (`S/pipeline/mocks.py::mock_architect_output`, as committed in `d536f77`): the
   previous-state reader compared each field's WHOLE value line (`outfit: SAME keeps it`) with the bare text, so `SAME` never fired —
   every character got a new outfit key every episode and the seed's outfit was not kept into episode 1 (an outfit's demand id would have
   changed from episode to episode). **No card**: fixed in P2, with the regression case `test_v3_episode_prompts.py::
   test_the_mock_keeps_what_the_previous_state_gives` (red on the P1 head, green now).
2. **A prop re-invented under a new key is invisible to the assembly** (for the orchestrator; no fix in B4): the previous state carries
   demand IDS, never keys, so a pack that names an already-known prop by a NEW key mints a second PROP demand for it. Only the prompt's
   instruction to cite `@k` and the LLM episode critic stand against it. B5's demand derivation reads props and should know.
3. **A0's refusal map has no provider reason** (`S/llm/step.py:71-76`, `_REFUSAL_TO_DEFER`; for a card, not fixed — the module is A0's and P0.5 edited it once): through `LlmStep` a gateway REFUSAL naming `PROVIDER_RATE_LIMITED` parks a job as `QUOTA_UNREADABLE` → `WAITING_QUOTA`, while A1's waiting view maps that defer reason to `WAITING_PROVIDER` (C-N16). The real gateway client names no such refusal, and the reachable provider-reason park through the step is `GATEWAY_UNAVAILABLE` (a connect-level failure) — the one B4's test drives. Decide whether the step's map needs the three provider reasons.
4. **A frozen-schema refusal names no field in the repair note** (the class of B3's handler): through a handler an output the FROZEN schema refuses (an unknown field) fails at settlement — `LlmCallFailed`, `INVALID_OUTPUT` — and the repair prompt tells the model only `the architect call ended INVALID_OUTPUT`. The output is refused, never dropped (L15 holds at the step's layer; the assembly's named error is the second guard, proved on direct calls in P2), but a model that adds a field gets no pointer to it. `LlmCallFailed` carries only the outcome. No fix in B4.
5. **Recorded, not fixed (the brief's list):** an episode job CANCELLED for stale content (not FAILED) has no Retry path and projects no wait; a `plan_episode` job with a missing or tampered pin can never succeed, and its Retry repeats the failure — the replacement keeps the failed job's pins.
6. **A prompt-version bump mid-season splits a season across prompt versions:** each continuation resolves its three pins from the registry at the enqueue (the brief's words, as B3's enqueue does), so episodes after a bump render the new version while earlier ones rendered the old. The alternative — a whole season carrying the completing job's pins — is the orchestrator's call; nothing was changed.

7. **The offline composed world's ids are sequential — a test that builds a second world over one database gets `jobs_pkey` collisions** (`S/pipeline/world.py:448`, `SequentialIds("pipeline")`; the enqueue reports the unique violation as `DUPLICATE_SEMANTIC_KEY`, detail `duplicate key value violates unique constraint "jobs_pkey"`). Production cannot hit it (the real id factory is random); a test author reads it as a join defect — it cost session 3 its last minutes and session 4 its first hour. Recorded for the next test author (the note's §15, v1.0); no card needed.

## Deviations (P7 additions)

- **The source scan's one hit — the brief's literal clause is false at base by exactly one reader.** "No module under
  `S/story_v3/` names one of the seven in SQL" does not hold: `S/story_v3/reader.py` — B1's compatibility READER
  (`read_episode_story`, B1 §4), whose legacy arm reads `v2_contract_documents` for a V1/V2 season — names one. It is
  not the writer's: no module under `S/` imports it (asserted in the test), and the brief leaves every consumer
  migration to D/E/F. The scan therefore pins exactly that hit (so an offender can neither appear elsewhere nor
  grow) and asserts the reader has no importer. The clause's subject — the V3 WRITER — holds: the two runs under the
  role are the proof. Not fixed here (not B4's module).
- **A test-only package has no red.** P7 changes no production code, so its file is green on a pristine export of the
  P6 head. Its non-vacuity is proved by a mutation instead (`B4_T5_MUTATION=no-revoke`: 9 failed, 6 passed).

## Deviations (P8 additions)

- **The switch end to end is two CASES, not one test driving two worlds.** `[off]` and `[on]` each take their own database over an indirect `switch_world` fixture: the composed offline world's ids are sequential, so a second world over the same database re-mints the first's ids and the chain fails on `jobs_pkey` (P8 above). `[on]` still reads the switch the way the worker does — `Settings.from_env({"MICRODRAMA_V3_EPISODE_CRITIC": "true"})`.
- **A test-only package has no red** (as P7): green by nature on a pristine export of the P7 head; the non-vacuity knob `B4_E2E_MUTATION=no-plan-handler` turns the seven end-to-end cases red.
- **The B-T6 OB-3 clause is both already tested and completed by B4.** The brief's table lists it under B4 only; as built B2's and B3's own oracles already tested it on THEIR kinds (each skips the other's), so the split names them and B4's oracle — which maps every kind of B2–B4 — completes it. `B_T6_ALREADY_TESTED` therefore holds ten clauses, and `B_T6_FIRST_PROVED_BY_B4` the three nothing had tested.
- **Two names the brief's lessons table uses are built under other names:** L10's `test_v3_episode_join.py::test_death_mid_chain_replays_and_continues_exactly_once` is `::test_death_mid_chain_recovers_and_continues_exactly_once` (recovery is the lease-expiry → requeue → fresh-claim path; the replay is its first step); L8's `test_v3_episode_critic_switch.py::test_the_frozen_critic_prompt_carries_the_candidate_pack` is carried by `::test_on_makes_one_critic_call_per_content_attempt_over_its_pinned_prompt` (the candidate is byte-exact the attempt's two STORED outputs). Likewise L1's `::test_the_plan_job_becomes_claimable_once_its_handler_is_registered` is in `test_story_v3_plan_episode.py`, as the brief's table names it.
- **A rejected draft of the oracle test:** it first asserted the oracle's prefixes were sorted by length; they are not (the declaration puts `story-v3-bible-critic:` before `story-v3-bible:` and nothing else in length order). The property that matters is pinned instead: for each of the seven kinds the FIRST matching prefix is its own.

## Final sweep (once, at the end — 27 Nov 2026, session 4; the tree `8ebf1c8`)

The brief's order, in batches under 10 minutes each (`systemd-run --scope -p CPUQuota=45%`, the offline env, each batch its
own log and one-line summary in `/tmp/claude-0/b4-work/s-<name>.{log,summary}` and `sweep.log`; host load average 27.9 at 11:15Z and 26.4 at 13:56Z, the two readings of the sweep). **Every test passed — no summary line names a skip, an xfail, a deselect or an error; nothing is outstanding; no batch hit its bound.** The batches
were generated from the tree and CHECKED before the chain started: every test module that defines a test is listed exactly
once, every path exists, each batch's files are in the suite's own alphabetical order (B3's cut, with the slow files alone:
`test_hooks_candidates.py`'s four ~110 s cases two to a batch, the three long `integration/pipeline` files one per batch).

| Suite | Batches (passed) | Total |
|---|---|---|
| `tests/unit` | analytics + api + contracts + scaffold `s-u1` (152) · budget `s-u2` (237) · community + references + research + story `s-u3` (256) · core `s-u4a` + `s-u4b` (176 + 289) · pipeline + workers `s-u5` (203) · llm `s-u6` (123) · editing `s-u7a` + `s-u7h1` + `s-u7h2` + `s-u7h3` + `s-u7c` (49 + 2 + 2 + 17 + 36) · memberships `s-u8` (69) · publishing `s-u9a` + `s-u9b` (175 + 96) · qa `s-u10a` + `s-u10b` (95 + 91) · registry `s-u11a` + `s-u11b` (159 + 153) · rendering `s-r1`…`s-r4` (150 + 110 + 149 + 153) · review `s-rv1`…`s-rv3` (101 + 132 + 136) · `test_lock_tracer.py` + testing_harness `s-h1` (170) | **3,481** |
| `tests/integration/pipeline` | `s-i1` (1) + `s-i1b` (4) + `s-i1c` (2) + `s-i2` (46) | **53** |
| `tests/integration/v3` | `s-i4a1` (85) + `s-i4a2` (102) + `s-i4b` (242) + `s-i4c` (177) + `s-i4d1` (77) + `s-i4d2` (74) + `s-i4e` (56) + `s-i4f1` (268) + `s-i4f2` (138) | **1,219** |
| `tests/contract` | `s-c1` (166) + `s-c2` (152) + `s-c3` (188) | **506** |

**Total: 5,259 passed, 0 failed, 0 errors** in 43 batches and 123 minutes of chains. **B4's own additions over the base `46637e0` — 4,904 cases collected there, 5,259 here: +355, and none
removed** (every test file's collected count compared, base against head): twelve NEW test files with 351 cases
(`test_v3_episode_assembly.py` 128, `test_v3_episode_critic.py` 54, `test_v3_episode_join.py` 42,
`test_story_v3_plan_episode.py` 37, `test_v3_episode_prompts.py` 19, `test_b2_carry_over_pure.py` 18,
`test_b_t5_planning_role.py` 15, `test_b4_end_to_end.py` 11, `test_v3_episode_critic_switch.py` 11,
`test_b2_carry_over.py` 8, `test_b3_carry_over.py` 5, `test_b3_carry_over_pure.py` 3) and four cases APPENDED to
`test_lock_order.py` (38 → 42). The three other shared test files — the flipped bible pin, the narrowed B3 end-to-end
file, the T029 invariant — changed no count; `tests/contract` and `tests/integration/pipeline` are the base's own.

The three slowest batches, each well under the 560 s bound: `s-r3` 416 s, `s-i4c` 412 s, `s-r4` 389 s.

`make lint` — "All checks passed!" / "785 files already formatted" (`p8-lint.log`); `make contracts-check` — "contracts 2.19.0: 146 schemas,
118 valid and 190 invalid examples; OK" (`p8-contracts.log`). **Migration tail — `0080`–`0083`, nothing after: unchanged, none added.** `X/unit/api/test_serve_entries.py`
UNEDITED (`git diff --stat 46637e0 HEAD -- <it>` is empty) and green in `s-u1`: 53 routes, 22 V3.

**Extra, beyond the brief's list — insurance (the same runner, alphabetical and contiguous, in B3's cut, with its fix-round split for validation's tail): the five other `tests/integration/*` directories — 336 passed, 0 failed**, chain `X`, 10 batches, 28 minutes. `llm_gateway` 88 (`s-x-lg1` 39 + `s-x-lg2` 49) · `persistence` 167 (`s-x-p1` 101 + `s-x-p2` 66) · `scaffold` + `script_maker` 11 (`s-x-ss`) · `validation` 70 (`s-x-v1` 30; `s-x-v2` 28; `s-x-v2a` 1; `s-x-v2b` 6; `s-x-v2c` 5). B4 edits the composition these import (`handlers.py`, `world.py`, `compose.py`, `mocks.py`, `production.py`, `config.py`) and A0's shared step (`llm/step.py`, P0.5), so they were run for insurance; the chain's verify (`make check`) runs them again. **Everything run on the final tree: 5,595 passed, 0 failed, in 53 batches; no batch hit its bound, no stray unit was left (`systemctl list-units 'b4-run-*' empty after every chain).**

Not run here, per the brief (the chain's verify runs them): `make check` as one command, `make pilot`, `make v3-pilot`.

## Test invocation

```
# one batch: its own log and one-line summary (rc, seconds, pytest's last line)
/tmp/claude-0/b4-work/run2.sh <name> <pytest targets in the suite's alphabetical order>

# what the runner does:
cd /root/AIVORA/drama-box/.scratch/b4-episode/microdrama
env MICRODRAMA_EXECUTION_MODE=OFFLINE_MOCK MICRODRAMA_PAID_REQUESTS_ENABLED=false \
    MICRODRAMA_CLOUD_RESOURCES_ENABLED=false MICRODRAMA_PUBLIC_ACTIONS_ENABLED=false \
    PATH="/usr/sbin:$PATH" \
    systemd-run --scope -p CPUQuota=45% --quiet --unit=b4-run-<name> \
    timeout -s INT -k 60 ${B4_LIMIT:-560} .venv/bin/python -m pytest <targets> -p no:cacheprovider \
        --basetemp=/tmp/claude-0/b4-basetemp/<name> -q --tb=short > /tmp/claude-0/b4-work/<name>.log 2>&1

# a sweep chain: batches in order, one spec line each ("<name>|<pytest args>")
/tmp/claude-0/b4-work/sweep.sh <chain> <spec-file>        # spec generated and CHECKED by gen_specs.py
```

## Pending-ruling items

1. **A production DB role for planning (B4 owns no migration — a proposal, never a migration, a deployment change or
   a DSN edit).** A NOLOGIN group role like `md_runtime` (`M/0034`), the privileges exactly as the test fixtures grant
   them:

   ```sql
   CREATE ROLE md_planning NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT;
   GRANT USAGE ON SCHEMA public TO md_planning;
   GRANT SELECT, INSERT, UPDATE ON ALL TABLES IN SCHEMA public TO md_planning;
   GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO md_planning;
   REVOKE ALL PRIVILEGES ON TABLE public.assets, public.asset_lineage, public.voices,
       public.identity_locks, public.identity_lock_assets, public.reference_versions,
       public.v2_contract_documents FROM md_planning;
   -- tables a later migration adds must not widen the boundary silently:
   ALTER DEFAULT PRIVILEGES IN SCHEMA public
       GRANT SELECT, INSERT, UPDATE ON TABLES TO md_planning;
   ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT USAGE, SELECT ON SEQUENCES TO md_planning;
   -- a deployment's login is a member of the group (its own INHERIT carries the privileges):
   -- CREATE ROLE <login> LOGIN PASSWORD '…' IN ROLE md_planning;
   ```

   Open for the ruling: which migration owns it (B5's 0084 or a later one); whether the staging worker and the
   production worker share one login; and that a table added later is readable by the role until it is revoked by
   name (the guard is the B-T5 file's catalog pin, which an added forbidden table would fail).
2. **What "checks EN" does with a mismatch** (the brief's default, as built): the translator may return a corrected
   `text_en`; the handler adopts it and records the number of corrected lines in the job result (`en_corrections`); the
   critic runs on the merged pack. Nothing is refused on a mismatch — a translation whose `text_en` differs from the
   architect's is accepted, and only its coverage and text bounds are checked.
3. **The episode critic's model role:** Opus by default (the master lists no role for it; the episode builder's role
   was chosen).
4. **The light-state table** (the spec gives none; B4 note §5.4): `LIGHT_STATE_WINDOWS` as built — `night`/`midnight`
   20–5, `dawn`/`sunrise`/`daybreak` 5–7, `morning` 5–11, `noon`/`midday` 10–14, `afternoon` 12–17,
   `dusk`/`sunset`/`twilight` 16–19, `evening` 17–23, `day`/`daylight`/`daytime` 6–18 (hours inclusive, a window that
   wraps past midnight admitted on both sides); a light state is split on `-` and `_`, a segment outside the table is
   never judged.

---

## Fix round (27 Nov 2026 — the nine BLOCKING findings on `8ebf1c8`)

**Resume here: the fix round is DONE and committed — `73cd50e` on `feat/b4-episode`, on top of `8ebf1c8`, one commit,
worktree clean, nothing pushed, merged or amended. The next step is the chain's check of these nine findings.** The design
note is at v1.1: its §18 is the round's authority (the nine rows, the two moved join tests, the shared-surface edits, the
new hand-off rows and the new pending ruling). Exactly the nine findings were fixed — no refactor, no drive-by; everything
else seen is recorded under "Findings" below, not fixed.

Each red line was taken on a PRISTINE export of `8ebf1c8` (`git archive HEAD microdrama`, the FINAL test files copied in,
`microdrama` imported from the export — `head-red-pure`: 3 failed; `head-red-int`: 29 failed, 3 passed). Every red is an
assertion or the product's own refusal, never an import error. The 3 that pass on the base are the two existing join tests
the round moved to members that are not each other's predecessor (green on `8ebf1c8` and after, by design).

| # | Finding (the review's site) | What changed | Test — its red line on `8ebf1c8` |
|---|---|---|---|
| 1 | `S/llm/step.py:71` — `PROVIDER_RATE_LIMITED` projected `WAITING_QUOTA` | `_REFUSAL_TO_DEFER` gains `"PROVIDER_RATE_LIMITED": DeferReason.PROVIDER_RATE_LIMITED` (the step and the reconciler share the map) | `test_story_v3_plan_episode.py::test_a_provider_rate_limited_refusal_parks_the_job_as_waiting_provider[architect\|translation]` — `defer_reason` read `QUOTA_UNREADABLE`, the wait `WAITING_QUOTA` |
| 2 | `S/pipeline/handlers.py:138` — an accepted call, the worker dead before `SUBMITTED`, recovered `NOT_FOUND` and POSTed twice | The composed gateway records each accept on the call's operation before it answers (`_record_gateway_accept`: `provider_operations.external_id`, only a `PENDING_SUBMIT` operation, never a refused accept); `gateway_holds_call` reads the step's record OR the gateway's; `accepted_request_text` answers for a held call only. The fake is unedited; P0.6-2's test is green unedited | `test_b4_end_to_end.py::test_a_call_the_gateway_accepted_is_never_submitted_twice_when_the_worker_dies_unrecorded[architect\|translation\|episode-critic]` — `('PENDING_SUBMIT', None, 'NOT_FOUND_SETTLED')`; green: `('PENDING_SUBMIT', 'DONE', 'SUBMITTED_WAIT')`, 0 accepts on the replacement, the 1 accept on the gateway that made it |
| 3 | `S/story_v3/plan_episode.py:350` — the critic switched off while its call was in flight; `finish_in`'s answer ignored | (a) a critic call an earlier dispatch froze is settled whatever the switch reads now, its verdict stands, no new call while off; (b) `complete_episode` raises inside the transaction when `finish_in` did not finish `SUCCEEDED` — nothing written, nothing enqueued | `test_v3_episode_critic_switch.py::test_a_critic_call_in_flight_is_settled_when_the_switch_is_turned_off[MINOR\|CRITICAL]` — the job `NEEDS_RECONCILIATION` / `IN_FLIGHT_PROVIDER_OPERATION`, the critic operation `SUBMITTED`, three documents committed. `test_story_v3_plan_episode.py::test_the_completion_writes_nothing_when_its_job_cannot_finish` — no refusal; the documents landed under a quarantined job |
| 4 | `S/story_v3/episode_join.py:150` — any `SUCCEEDED` job counted as a finished member | The ledger reads the documents (`_completed_episodes`): DONE only when a SUCCEEDED job's result names the three versions and they are installed; otherwise BLOCKED | `test_v3_episode_join.py::test_a_member_resolved_succeeded_without_its_documents_never_satisfies_the_join` — the sibling's completion enqueued the season critic with that member missing |
| 5 | `S/story_v3/plan_episode.py:475` — the predecessor used to assemble the candidate was never rechecked | `AssembledEpisode` remembers `previous` and `predecessor_version`; `_require_predecessor_standing` runs under the held row before `finish_in` (the predecessor must still stand; in a round that re-plans it too, that member must already be DONE); a refusal is `PredecessorSuperseded`, code `EPISODE_PREDECESSOR_SUPERSEDED`, the job FAILS and the Retry re-plans on what stands then | `test_v3_episode_join.py::test_a_member_built_on_a_predecessor_its_own_round_superseded_is_never_written_as_current` (the window inside one claim) — the stale candidate landed as current. `test_v3_episode_join.py::test_a_member_does_not_complete_before_its_own_predecessor_member_does` (the other order) — no refusal |
| 6 | `S/story_v3/prompts_b4.py:624` — the frozen critic schema admitted an empty `target`/`evidence` | `target` and `evidence` carry `minLength: 1`; an empty one is `INVALID_OUTPUT` at settlement — an invalid attempt in the ladder | `test_v3_episode_critic_switch.py::test_a_critic_finding_with_an_empty_target_or_evidence_is_an_invalid_attempt` — the schema admits it; the job FAILED `ValidationError` at once |
| 7 | `S/story_v3/episode_assembly.py:168` — a location key equal to a cast key refused | `build_cast_index` claims cast keys and location keys separately; `CastIndex.names` is keyed by id (it merged by key and dropped one id) | `test_v3_episode_assembly.py::test_a_location_key_that_equals_a_cast_key_is_no_collision` — `Conflict` "declared twice". `test_story_v3_plan_episode.py::test_an_episode_of_a_bible_with_a_character_named_like_its_location_is_planned` — episode one FAILED `CONFLICT` before any model call |
| 8 | `S/story_v3/episode_critic.py:365` — whitespace-only dialogue passed | Rule 4 reads a whitespace-only text as missing | `test_v3_episode_critic.py::test_a_whitespace_only_text_is_a_missing_text[12 cases]` — no finding. `test_story_v3_plan_episode.py::test_a_whitespace_only_line_from_the_translator_is_repaired_never_persisted` — persisted as complete |
| 9 | `S/story_v3/propose.py:255` — `Proposal` and `Proposal I` accepted as distinct | A standalone Roman numeral is set aside (the P0.5 default), no longer folded into a digit run | `X/unit/pipeline/test_b2_carry_over_pure.py::test_an_optional_roman_ordinal_never_makes_one_story_two_options[3 cases]` — `0 == 1`. `test_b2_carry_over.py::test_an_untitled_twin_of_a_roman_titled_proposal_is_refused_as_one_story[2 cases]` — the twins opened LOCK |

**32 new test items**, none removed. Where a finding has two guards (3, 5 and 7), each was shown to be needed on a copy of
the pristine export with the fixed sources and ONE guard reverted (`/tmp/claude-0/b4fix1/mut/`): six copies, and on every
one the test of the reverted guard went red (3a, 3b, 5's version rule, 5's predecessor-member rule, 7's `names`, 7's
`claim`).

**Two existing tests moved, no assertion weakened.** `test_two_members_completing_concurrently_enqueue_exactly_one_critic_job`
(B-T6-i) now plans episodes 1 and 3 and `test_a_failed_or_cancelled_member_never_satisfies_the_join` (B-T6-k) episodes 2 and
4: their old pair (2, 3) is ADJACENT, and it completed in the order finding 5 now refuses. `B_T6_CLAUSES` gains two named
tests (findings 1 and 2).

### The sweep, once at the end (the tree of `73cd50e`, 18:05Z–20:41Z; host load average 28.9 at 18:05Z, the one reading taken)

The build's own cut, re-checked against the tree before either chain started (370 test modules, each in exactly one batch),
run as two chains under `systemd-run --scope -p CPUQuota=45%`, each batch bounded by `timeout -s INT -k 60 560` inside the
scope, its log and junit file in `/tmp/claude-0/b4fix1/`. Every batch ran exactly the cases it was asked for (collected
5,627 = run 5,627). No batch overran; the slowest were `r3` 444 s, `i4c` 428 s and `r4` 410 s.

| Suite | Passed | On `8ebf1c8` |
|---|---|---|
| `tests/unit` (27 batches) | **3,484** | 3,481 (+3) |
| `tests/integration/pipeline` (4) | **53** | 53 |
| `tests/integration/v3` (9) | **1,248** | 1,219 (+29) |
| `tests/contract` (3) | **506** | 506 |
| the five other `tests/integration/*` directories (10) | **336** | 336 |
| **Everything** | **5,627 passed, 0 failed, 0 skipped** | 5,595 (+32) |

`make lint` — "All checks passed!" / "785 files already formatted"; `make contracts-check` — "contracts 2.19.0: 146 schemas,
118 valid and 190 invalid examples; OK". Migration tail `0080`–`0083`, none added. `prompts_b2.py`, `prompts_b3.py`,
`S/core/`, `S/workers/`, `S/testing/fakes/llm_gateway.py` and `X/unit/api/test_serve_entries.py` are unedited. Not run, per
the brief: `make check`, `make pilot`, `make v3-pilot` (the chain's verify runs them).

### Shared-registry edits (the round's)

- `S/llm/step.py` — the refusal map, one entry: A0's module, B4's second edit to it.
- `S/pipeline/handlers.py` — `gateway_holds_call`, `_record_gateway_accept`, the builder's gateway class, `__all__`.
  `_record_gateway_accept` is the one write to `provider_operations` outside `core/provider_ops.py`: one nullable column
  on one row, no state change, no revision bump, no event. `record_result` is not touched.
- Shared test files: the two join tests above; `B_T6_CLAUSES`.

### Design-note edits (the round's)

One: the header to v1.1 and the new §18 (the nine rows, the two moved join tests, the shared-surface edits, lock rows, two
new hand-off rows for B5, one new pending ruling).

### LOCK-ORDER proposals (the round's)

None. The ledger's document read and the predecessor recheck are plain reads under the #2a row the completion holds.

### Hand-off for B5 (new)

- A producer that enqueues ADJACENT members of one round at once races them; whichever completes second is refused with
  `EPISODE_PREDECESSOR_SUPERSEDED` and needs a Retry. Enqueue adjacent members one at a time, or expect that Retry.
- Nothing may mark a plan job `SUCCEEDED` without `complete_episode`: reconciliation's `SUCCEEDED` leaves its member
  BLOCKED on purpose.

### Pending-ruling item (new)

5. **A journal of the composed gateway's accepts.** The record now lives on `provider_operations.external_id` because B4
   owns no migration. Proposed DDL if wanted: `ALTER TABLE provider_operations ADD COLUMN gateway_accepted_at timestamptz;`
   — set by the composed gateway at accept, read by `gateway_holds_call`, and the `external_id` record retired. Limit of
   the record as built: a re-armed operation keeps the `external_id` of its earlier submission, so the record is exact only
   where the composed gateway is un-scripted (it never refuses or loses a recorded call).

### Findings (the round's — recorded, not fixed)

8. A predecessor whose CONTENT changes while a job's call is in flight should fail that job at the architect's begin with
   `IDEMPOTENCY_CONFLICT` — read from `provider_ops.begin`'s `_same_request` (a replay with another request hash), NOT
   reproduced in this round. Safe if so (nothing stale is written), but an opaque code for the operator. What WAS run: a
   version change with identical content completes correctly (the next claim re-reads and re-freezes the same bytes).
9. A critic call's whitespace-only `target` or `evidence` still passes the schema (`minLength: 1`) and the report; only an
   EMPTY one is refused.
10. The completions of `bible.py`, `promote_profile.py` and `propose.py` still ignore the job `finish_in` returns (read
    from the code: each calls it for its effect only; B4's `complete_episode` now stops at it).


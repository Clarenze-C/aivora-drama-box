# B6 build report — tabs 1–3 (Script Maker, Bible, Episodes) in the phase A shell

B6: ALL PACKAGES DONE

**DONE — P0.5 and P1–P7 are committed; the end-of-build sweep is green (5,691 passed, 0 failed, 0 skipped).** Base
`4650248016b9bfdd9ce8559d3ce2653dca5b9c24` (`feat/b6-tabs`, the shipped `feat/b5-lock` head; worktree
`/root/AIVORA/drama-box/.scratch/b6-tabs`), head **`79e43c3`**. **NR-1 RULED (the default) and NR-2 RULED (option A) — both built.**
Migration tail at the base: `0081`–`0084`; **B6 adds none.** No package is stopped. **Four items wait on a ruling and stop nothing**
("Pending-ruling items"): the §10 route names, P0.5's B5-2, F-1, and the production retry bindings.

**FIX ROUND 1 (1 Dec 2026) — commit `ca296e3`: eight of the Codex review's ten BLOCKING findings are fixed, red then green each;
two stay open (NEEDS RULING) — the worker half of finding 1 and finding 10.** The design note is at v0.1.10. Section: "Fix round 1"
below; open items under its last heading and in "Pending-ruling items".

## Resume here

- **Fix round 1 (1 Dec 2026): done — commit `ca296e3` on `feat/b6-tabs` (parent `79e43c3`), the tree clean.** Eight of the
  review's ten BLOCKING findings fixed; the red lines are on `wip/b6-fix1-red` (`470dce8` the nine fixable findings' tests on
  `79e43c3`, `e518139` the open worker half's). The full suite ran once on `ca296e3`: 47 batches, **5,702 passed, 0 failed, 0 skipped** (02:45Z–06:53Z); `make lint` and `make contracts-check` green from their own
  lines. Open: finding 1's worker
  half and finding 10 ("Fix round 1", last heading). Helpers and logs of this round: `/tmp/claude-0/b6fix-work/`
  (`red.sh`, `swrun.sh`, `wip.sh`, `sweep.sh`; `logs/SUMMARY.txt`; the sweep reuses `/tmp/claude-0/b6-work/sweep-spec/`).
- **State (session 4, 30 Nov — resumed at 15:36Z after session 3 died on a 429 at ~13:19Z; finished 21:25Z):** Step 0 done; the
  design note v0.1.9; **P0.5 `21acb33`, P1 `46be276`, P2 `8c9a72a`, P3 `bda1fb7`, P4 `3f981a1`, P5 `d1dab22`, P6 `49d972e`, P7
  `79e43c3` committed; the tree is clean.** The end-of-build sweep ran once on `79e43c3` (17:35Z–21:21Z): 47 batches, **5,691 passed,
  0 failed, 0 skipped**; `make lint` and `make contracts-check` green from their own lines.
- **Nothing is owed by the build.** What remains is the orchestrator's: the chain's verify (every offline `make check` target and the
  pilots), the Codex review, and the four rulings ("Pending-ruling items"). If this build is resumed:
  `git -C /root/AIVORA/drama-box/.scratch/b6-tabs status --short` (it must print nothing),
  `git log --oneline 4650248..HEAD` (eight commits), and the marker on line 3.
- Helpers (not in the tree, under `/tmp/claude-0/b6-work/`): `run.sh <label> <timeout-s> <pytest args>` — one pytest batch under
  the offline env and the 45 % quota (scope `b6-build-<label>-<ts>`; refuses while a `b6-build-*` scope is active);
  `red.sh <label> <pytest args>` — a red run on a pristine `git archive HEAD` plus the working tree's TEST files (new and modified);
  `wip.sh <wip/branch> <message> <files...>` — a scratch-branch commit from a temporary index, HEAD unmoved;
  `mut.sh <label> <repo-root-relative file> <sed-expr> <pytest args>` — one guard reverted alone on a scratch export (the file path
  starts with `microdrama/`); `swrun.sh`, `sweep.sh`, `sweep_plan.py` — the end-of-build sweep (below); `anchors.py`, `mdcheck.py`.
  Logs in `logs/` (`SUMMARY.txt` holds one line per batch), junit in `xml/`, the sweep's batches in `sweep-spec/`. Scratch tests that
  must never enter the tree live in `scratch/` and run with `-p tests.conftest` and `PYTHONPATH=.:src`.
- **Host lessons this build:** batch B of P0.5's re-run list met a 3,000 s limit at 205 of 249
  green (B5's suites are slow: give a B5-heavy batch 3,300 s and `--junitxml`, or split it);
  `run_to_terminal` in a test always runs ONE more cycle than the job needs (it claims the NEXT
  episode's job) — stop a test's cycles the moment its job is terminal; an owner a test creates with
  `world.human_owner` must be created with `b6_support.PASSWORD` or `staging_client` cannot sign in.
  Session 4: read a tab BEFORE a member's model call is in flight (an open operation of a live job reads blocked — F-1), and
  post the decision BEFORE `script_architect` (it runs the worker until the call is frozen); httpx takes a list as raw content; an
  app registers path TEMPLATES and A5's bar is in basis points; a token-level reading of a served script cannot see a dead branch —
  run it (`b6_poll_harness.js`); `mut.sh` counts only from a `FAILED` line; a missing `sw-<name>` summary line is a skipped batch.

## Status

| Package | Commit | State |
|---|---|---|
| P0 the design note | (not committed, by the brief) | written v0.1.9 (kept current with every commit) |
| P0.5 carry-over | `21acb33` | done — six of seven findings fixed; B5-2 NEEDS RULING |
| P1 read models | `46be276` | done — 9 green; `test_v3_story_lock_view.py` + `test_ui_shell.py` re-run green |
| P2 shell rows | `8c9a72a` | done — 155 green (`test_v3_tab_vector.py`, `X/unit/api/`, `test_ui_story_shell.py`, `test_ui_shell.py`, `test_ui_progress_endpoint.py`, `test_a5_at7.py`) |
| P3 Tab 1 | `bda1fb7` | done — 18 green; the route set 56 / 25 |
| P4 Tab 2 | `3f981a1` | done — 15 green + one unit case; the route set 57 / 26 |
| P5 Tab 3 | `d1dab22` | done — 14 green; the route set 58 / 27; B5's two slow suites 43 green |
| P6 form endpoints | `49d972e` | done — 23 + 12 green; every B6 UI file 102 green; the route set 61 / 30; seven mutations red |
| P7 end to end | `79e43c3` | done — 36 green; the production app wired (NR-2 A); the stale view proved by behaviour; seven mutations red |
| Fix round 1 | `ca296e3` | done — eight of ten review findings fixed, red then green each; findings 1 (worker half) and 10 NEEDS RULING |
| The end-of-build sweep | on `79e43c3` | **47 batches, 5,691 passed, 0 failed, 0 skipped**; `make lint` + `make contracts-check` green |

## Fix round 1 — the Codex review's ten BLOCKING findings (commit `ca296e3`)

`chains/b6/REVIEW.md` (a review of `79e43c3`, VERDICT: NO-GO): ten `[BLOCKING][prod]` findings, two SHOULD-FIX. **Eight are fixed,
each with one test that is red on a pristine export of `79e43c3` and green on the fix; two stay open (NEEDS RULING)** — the worker
half of finding 1 and finding 10. No refactor, no drive-by fix; the two SHOULD-FIX findings are untouched (cards).

**Red, recorded before any source change** — the final test files on a pristine `git archive HEAD` (`79e43c3`) plus those files,
nothing of the fix in the export (the import is proved from the export before pytest starts): `logs/red-fix1-red.log` (168 s, 11
failed) and, after two test-driver corrections, `logs/red-fix1-red2.log` (73 s, 6 failed — the corrected cases re-run red). The
test files alone are committed on the scratch branch `wip/b6-fix1-red` (`470dce8`, parent `79e43c3`; HEAD never moved), with every
red line in the commit message. Logs and helpers: `/tmp/claude-0/b6fix-work/` (`red.sh`, `swrun.sh`, `wip.sh`, `sweep.sh`;
`logs/SUMMARY.txt`; junit in `xml/`; the docs of v0.1.9 backed up in `doc-backup/`).

| # | Finding (the review's anchor) | What changed | Red on `79e43c3` | Green |
|---|---|---|---|---|
| 1 | `pipeline/production.py:564` — production intake queues a proposal the worker never claims; B2's prompt not registered | **The registry half, fixed:** `register_b2_prompts(db)` in `build_production_world`, beside B3's, B4's and B5's (the round-1 job its own intake queues is pinned on that prompt; dispatched, it failed `NOT_FOUND` before any model call). **The worker half, OPEN (NEEDS RULING):** the composition's worker declares no handler — A6c's design (`api/worker.py`: "empty until C/D/F"); composing the story lane there is a LIVE `LlmStep` over the real gateway plus a comparator corpus, phase G's completion of the production composition (phase-G §3.1), a paid path outside B6. Recorded in the code beside the `story_v3` row; its red test is `test_b6_fix1_open.py`, a second commit on `wip/b6-fix1-red` (`e518139`) | `Failed: the queued round-1 job's pin resolves no registered prompt` | `test_b6_end_to_end.py::test_the_production_composition_registers_the_proposal_prompt_its_intake_pins` |
| 2 | `production.py:503` — production's Retry is the generic one | The five story replacement factories bound on the production `JobService` after the gate (`bind_{proposal,bible,profile,plan,critic}_replacement(db, jobs)`) — the pending item "the production retry bindings" is closed. In-memory wiring only | `assert None == UUID(…)` — the generic retry drops `causation_id` | `…::test_a_retry_through_the_production_composition_is_the_story_replacement` |
| 3 | `story_v3/plan_episode.py:500` — a job already at its second architect call starts a translation the in-flight call refuses | `_later_architect_frozen`: the architect result is kept for a translation-only repair ONLY when the next attempt's architect call was never frozen; a call an earlier dispatch froze is driven (polled, settled, resubmitted or replayed) and the ladder continues where the job started | the second architect call is never driven (`assert … translation_invocation(1, 2, 1) in client.script`) | `test_b4_carry_over.py::test_a_job_that_reached_its_second_architect_call_before_the_repair_drives_it` |
| 4 | `review/v3_story_ui.py:712` — a refused stale POST loses the draft | `unsent_draft` (`v3_story_ui.py`) and the `unsent_draft` macro (`_v3_tab_macros.html`): when the page a refusal re-renders has no gate form (rejected, locked, running), every typed field is kept in its own block (`data-unsent-draft`), labelled as its form labelled it, escaped | `assert 'data-unsent-draft' in <page>` | `test_ui_story_forms.py::test_a_stale_post_whose_gate_closed_keeps_the_draft_on_the_page` |
| 5 | `review/v3_story_forms.py:253` — a recorded Revise fails on replay after the round moved | `activation_proposals` (`v3_story_views.py`): the proposals of the round the form's ACTIVATION opened over, read by its binding hash (one version of the round record); `_tab_of` resolves against it — the latest round only when the activation is not on record. `story_notes`/`concept_notes` unchanged | `assert 422 == 303` — "a ticked proposal is not one of this round's proposals" | `…::test_a_recorded_revise_on_a_ticked_proposal_replays_after_the_round_moved` |
| 6 | `v3_story_forms.py:178` — "Revise these too" accepted for any bound episode | `story_notes(…, too_episodes=…)`, fed by the endpoint with the server's `invalid_dependents`: a `too_episode_*` field for any other episode is refused BY NAME before anything reaches the service. Called with no list (the pure assembly's own contract, P6's unit cases) the field keeps its bound unit | `assert 303 == 422` — "a forged 'Revise these too' was taken" (it closed the gate) | `…::test_a_forged_revise_these_too_for_an_episode_that_stands_valid_is_refused`; the pure case in `X/unit/review/test_v3_story_forms_pure.py` |
| 7 | `v3_story_ui.py:775` — enabled LOCK forms, every submission `NOT_AVAILABLE` | The decision endpoint requires the story service for the STORY_LOCK gate only (its fields resolve through it); a SEASON_CONCEPT decision needs the decision service every app composes | `assert 409 == 303`, each of the three apps | `test_b6_end_to_end.py::test_without_the_story_service_the_lock_gate_still_decides_through_its_forms` (three cases: the staging app, the first composition, the production app) |
| 8 | `review/v3_progress.py:610` — a schema-invalid intake escapes the progress read | `_story_progress` catches pydantic's `ValidationError` beside the store's `Conflict` (the basis names `SCHEMA_INVALID`); Tab 2's body reads the intake too, so each of tabs 1–3 answers the page with its error block | `('1', 422, '{"code":"SCHEMA_INVALID",…')`, `assert 422 == 200` | `test_ui_tab1_script.py::test_a_schema_invalid_intake_renders_the_error_block_on_each_story_tab` |
| 9 | `templates/_v3_story_waits.html:37` — an in-flight call shows a blocked warning and a "what stopped" panel | **The root cause, not the symptom:** A5's `_wait_rows` (`v3_progress.py`) leaves the `operation_unresolved` row out while its job is QUEUED, RUNNING or WAITING_EXTERNAL and its operation is `PENDING_SUBMIT`, `SUBMITTED` or `RUNNING` — one readonly SQL condition; the rule order and the four tab tables are byte for byte A5's. The tab keeps A5's `running` ("work is in flight") while the provider works. And in the template the `in-flight` row (which only a job the runtime DEFERRED can still carry) has its own panel, never the blocked one | `('blocked', 'blocked') == ('running', 'running')` | `test_ui_tab2_bible.py::test_an_in_flight_call_is_named_as_work_running_never_as_a_failure` — the build's F-1 pin, re-pinned to the fixed truth (same name) |
| 10 | `story_v3/demand_list.py:293` — the P0.5 prop-demand finding | **NOT built — NEEDS RULING** (as P0.5 and B5's fix round recorded): a prop's states and holders need a field on B1's `LogicalDemandV3` and a regenerated schema — `S/contracts/`, where the brief says stop. Unchanged in this round | `assert [] == ['closed', 'open']` (`wip/b5-fix1-red`, `975cc8d`) | — |

**Listed rows outside B6's list (each with its reason):**
- `S/review/v3_progress.py` — `_wait_rows` (finding 9): the liveness condition the design note named as F-1's fix "in A5's
  `_wait_rows` (not a listed row)". One SQL `AND NOT (… EXISTS (…))` clause and its docstring; the module docstring gains one
  sentence; a `pydantic.ValidationError` import. A5's suites stay green unedited (`test_ui_shell.py`, `test_ui_progress_endpoint.py`,
  `test_ui_recovery.py`, `test_a5_at7.py`, `X/unit/review/test_v3_tab_vector.py` — green-a): A5's own cases reach a blocked operation
  through `UNKNOWN` operations and jobs that need reconciliation, never a live job's call.
- `S/story_v3/plan_episode.py` (a P0.5 site) — `_later_architect_frozen` and one condition of the repair loop.
- `S/pipeline/production.py` — the B2 prompt registration and the five bindings (findings 1 and 2).

**Test-driver corrections found by the red run (no assertion weakened):** (1) finding 1's first draft read the defect in the intake
command — but the intake pins its prompt from the code's constants and succeeds; the registry is what the JOB needs at dispatch, so
the case now reads the queued job's pin (`NotFound` there is its red line); (2) finding 7's first draft used this file's `_at_gate`
(a LOCKABLE scope, its SEASON_CONCEPT gate already decided) — it now carries a season to the open LOCK gate through
`support.start_round` + `write_round`; (3) finding 4's refusal is the service's `GATE_NOT_READY` ("the named activation is already
closed", 409), not `STALE_REVISION`; (4) finding 6's assertion message reads on a 303 (no error block to parse).

**Targeted green (the new tests and the quick guards of the changed files), `green-a`: **`green-a` — 228 passed in 532 s:** the thirteen new or re-pinned cases (findings 1–9; three apps for finding 7) beside the quick guards of the changed files — `X/unit/review/test_v3_story_forms_pure.py`, `test_v3_tab_vector.py`, `test_a5_at7.py`, `test_b4_carry_over.py`, `test_track_waits.py`, `test_ui_progress_endpoint.py`, `test_ui_recovery.py`, `test_ui_shell.py`, `test_ui_story_shell.py`, `test_ui_tab1_script.py`, `test_ui_tab2_bible.py`, `test_v3_story_views.py`, and the five cases of `test_b6_end_to_end.py` and `test_ui_story_forms.py`.**

**The full suite, once at the end (the committed tree `ca296e3`, the build's own 47 batches — `/tmp/claude-0/b6-work/sweep-spec/`, each batch its own unit under the 45 % quota):** run once — 1 Dec 2026 02:45Z to 06:53Z — on the committed tree `ca296e3` (the working tree clean). **No batch went red; none
was re-run.** The build's own 47 batches (`/tmp/claude-0/b6-work/sweep-spec/`, unchanged — the round adds no test module), each
one bounded unit under `systemd-run --scope -p CPUQuota=45%` (`swrun.sh`, limit 900 s: `v32-12` grew from 480 s to 578 s with the
round's case and would have met the build's 560 s), with its log and its junit (`/tmp/claude-0/b6fix-work/`). Four background
commands ran the nine chains in this order — v3-2; v3-1 + v3-3; pipeline-1 + unit-1 + contract-1; unit-2 + v3-4 + v3-5 — each
started only after the previous one's unit was gone (each batch is its own pytest process, so the chains' order is free; every
chain keeps its suite's file order). Every planned batch ran exactly once with rc 0 — **47 of 47**, cross-checked by
`sweep_total.py` from `logs/SUMMARY.txt`'s `sw-` lines against the spec files and the junit files.

| Suite | Batches | Tests (unique, each at its only run) | Red on the way | Slowest batch | Batch minutes |
|---|---|---|---|---|---|
| `tests/unit` (by directory) | 13 | **3,517 passed** | none | 492 s | 75 |
| `tests/integration/pipeline` | 3 | **53 passed** | none | 452 s | 14 |
| `tests/integration/v3` (the WHOLE directory, in file order) | 30 | **1,626 passed** | none | 578 s | 148 |
| `tests/contract` | 1 | **506 passed** | none | 358 s | 6 |
| **Everything** | **47** | **5,702 passed, 0 failed, 0 skipped** | **none** | 578 s | 242 |

(The build's sweep on `79e43c3`: 5,691. The round adds eleven cases — one in `tests/unit`, ten in `tests/integration/v3` — and
re-pins one, finding 9's.) Not run, per the brief: `make check` as one command, the pilots, `tests/integration/persistence` and
the other integration directories — the chain's verify runs those.

**Gates (from their own lines):** `make lint` — "All checks passed!" and "823 files already formatted"; `make contracts-check` — "contracts 2.19.0: 146 schemas, 118 valid and 190 invalid examples; OK". No migration, no contract, no
prompt text moved.

**Open after this round (NEEDS RULING; neither is on a money, safety or data-loss path):**
1. **Finding 1's worker half** — the production composition's worker has no story handlers. To rule: (a) phase G composes the live
   story lane in the production worker (its G-T2 test seam; a comparator corpus for live proposals) — the default reading of
   phase-G §3.1; or (b) until then, withdraw NR-2 (A)'s intake half in production (the app would refuse to queue what no worker
   claims — that reverses `test_each_app_serves_every_b6_route[production]`'s "a season submitted at the intake page lands on its own
   Tab 1", so it is the orchestrator's call, not a fix round's). The shipped staging stack is not affected: its worker runs the story
   handlers.
2. **Finding 10** — the prop demand's `state_key` and holders: a contract change (`LogicalDemandV3.prop_states`, each state with its
   own usage and holder — the shape the red test on `wip/b5-fix1-red` reads). Third build to record it.

**Follow-ups of the same review (cards — not built in this round, per the round budget):**

- `[SHOULD-FIX][prod] S/review/v3_ui.py:213` — the stale banner's reload link resolves to the POST-only decision URL on a refused
  form response; clicking it returns 405 instead of reopening the tab.
- `[SHOULD-FIX][test] X/integration/v3/test_b6_end_to_end.py` (`test_no_v1_route_handler_or_template_file_changed`) — the scope test
  compares the checkout to B6's base, so later authorized work under `microdrama/src` or `microdrama/migrations` fails it (C1 will
  need its own base or its own rows in `LISTED_ROWS`).

## P7 — B-T12 end to end: the three apps, the whole path, the V1 sweep (commit `79e43c3`; `feat(microdrama): b6 p7 - B-T12 end to end: the three apps, the whole path, the V1 sweep`)

**NR-2 (RULED: option A) is built** exactly as design note §8 pinned it at P0: `S/pipeline/production.py` (+22 lines, nothing else
moves) — `ProductionWorld.story_v3: Any` (`:373`), built in `build_production_world` right after `v3_amendments` (`:564`) exactly as
`api.compose.build_services` builds it, over the SAME local registry `v3_decision` was built with (the reopen's guard and the read
model's `handler_available` cannot drift), and `story_v3=self.story_v3` (`:402`), one row of `services`. Composition only: no
transaction is opened; `S/api/serve.py` is unedited. The rest of the package is tests.

- **Red** (the FINAL test files on a pristine export of `49d972e`, the unwired production composition;
  `logs/red-p7-final2.log`, 232 s): **2 failed, 3 passed.**
  `X/integration/v3/test_b6_end_to_end.py::test_each_app_serves_every_b6_route[production]` and
  `X/integration/v3/test_ui_tab3_story.py::test_the_production_app_shows_what_it_cannot_do` — both on one line: the production app's
  Tab 3 reads `unavailable`, not `gate`. The three that pass are the tests-only proofs (the whole path, the staging app, the first composition). The red tests were
  recorded on `wip/b6-p7-red` (`02a147f`) before the wiring; an earlier red (`logs/red-p7.log`, 409 s: 23 failed, 7 passed; then
  `logs/red-p7-final.log`: 5 failed, 19 passed) carried, beside those two, test-driver faults corrected before the green run — the
  request/app checks of the clause case, concrete paths looked up among registered TEMPLATES, the bar read as `n/N` where the
  header renders basis points, a serviceless world built over another database, the one scripted answer requested before the job
  existed, and a serviceless intake page that offers NO form.
- **Green — the final tree** (`logs/p7-final.log`, 521 s): **36 passed** — `test_b6_end_to_end.py` (29 cases) + `test_ui_story_shell.py`
  (6) + the production case. `test_b6_end_to_end.py` holds: `test_the_whole_path_runs_through_the_staging_apps_own_pages_and_forms`
  (61 s), `test_each_tab_renders_each_of_its_states_through_its_real_route[<18 rows>]`, `test_tab_3_shows_a_quota_wait_with_its_retry_at`,
  `test_tab_3_renders_the_error_block_for_a_refused_read[wrong-hash|model-invalid]`,
  `test_each_tab_page_has_exactly_one_primary_action`, `test_each_app_serves_every_b6_route[staging|the-first-composition|production]`,
  `test_no_v1_route_handler_or_template_file_changed`, `test_a_v1_page_carries_no_b6_artifact`,
  `test_b_t12_every_clause_is_mapped_to_a_named_test`.
- **The whole path, as it ran:** one season from the intake page to `STORY_LOCKED` on the composed staging worker
  (`build_handlers(world)`), read and driven as its own owner at every step, nothing scripted but the one architect answer that
  renumbers episode 3's beats (B5's P12 recipe — an invalid dependent cannot arise without it): the intake page → its Submit → a
  303 to the new season's Tab 1, 0 of 1, "Round 1 is queued" → round 1 runs → the SEASON_CONCEPT gate: two or three Approve forms,
  one per proposal → Approve → Tab 1 locked, one approved proposal → Tab 2 **0 of 2** → the bible stands: **2 of 2**, its one action
  a LINK to Tab 3's page, no form of its own → Tab 3 **n of N** while the packs are planned in order → the STORY LOCK gate at
  **N of N**, every episode's outline, every pack `current` → a Revise on episode 3: **N−1 of N**, that pack alone `re_planning`
  (C-M5) → the round ends: `invalid_dependents` names 4, Approve DISABLED with its blockers beside it, every pack `current` again →
  "Revise these too" → the round ends clean, Approve enabled → Approve → **`STORY_LOCKED`**, no gate form, no wait, no live job.
  At every step the body's rendered status equals the header's, and exactly one element carries `data-primary-action`.
- **The three apps** (`test_each_app_serves_every_b6_route`): in the staging app, the first composition (`build_services`, the app
  A5's own tests build) and the production app (an https `TestClient` over `create_app(production_components(...))`), as the
  season's own owner — every B6 route is REGISTERED (four pages, three form endpoints, as path templates); the pages answer over the
  real records (Tab 1 `locked`, Tab 2 `done`, Tab 3 `gate` with its forms); a Reject and a "Revise later" are RECORDED through each
  app's own endpoint; a season submitted at the intake page lands on its own Tab 1. Then the same app over a composition that lacks
  the story service: Tab 3 reads `unavailable` with a visible `NOT_AVAILABLE` notice and no gate form; tabs 1 and 2 render (their
  read models need only B1's store); Home renders; the intake page offers NO form and says why; a forged submit and a forged
  decision each answer the page with the error block — never a 500, never a JSON body.
- **P5's `test_the_production_app_shows_what_it_cannot_do` rewritten over the wired app:** the read model is served; the
  degradation is proved through the production app's own components over `dataclasses.replace(production.services, story_v3=None)`
  and through the staging world `dataclasses.replace(world, story_v3=None)`.
- **Two states of Tab 3 its own file did not reach** (the clause map names them under P5): the quota wait (a Revise posted from
  the page, its architect call refused for `QUOTA_5H`, the job parked: the tab reads `waiting_for_quota`, the wait row names
  `story_v3.plan_episode`, episode 5 and the retry time, no gate form) and the error block over an unreadable record (the bible
  record tampered: 200, `CONFLICT` / `SCHEMA_INVALID`, the header still `waiting_for_you`, `unreadable`, no gate form).
- **The stale view, proved by BEHAVIOUR** (`X/integration/v3/test_ui_story_shell.py::test_the_served_poll_declares_a_stale_body_and_never_reloads_or_touches_it`
  + the new `X/integration/v3/b6_poll_harness.js`): the mutation that makes `checkStale` return before it ever shows the banner stayed GREEN against P2's token-by-token reading
  (`logs/mut-p2-stale-never.log`). The new case RUNS the served script — in Node (`/usr/bin/node` v22; it fails loudly where Node
  is absent and never skips) over the REAL Tab 1 page the app returned, turned into a tree of elements, with payloads handed to a
  stubbed `fetch`: the same state → the banner hidden; another status → SHOWN, naming the rendered and the current status, one link
  to this very page; the same state again → hidden; the header's tabs still update and a story tab's link stays its own page; no
  `location` assignment, no `reload()`, nothing submitted or clicked; every node outside the header's tabs and the two banners
  identical before and after — a half-typed note included. (It also proves S1 on a running page: every selector the script reads
  resolved on the real markup — the poll banner never said "Live update failed".)
- **Mutation checks** (each reverted alone on a scratch export):

  | Guard reverted | Red |
  |---|---|
  | P2 — the OLDEST attempt read as the latest (`_LATEST_FIRST` reversed) | `test_v3_tab_vector.py::test_tab_1_counts_one_unit_and_only_its_latest_attempt`, `::test_tab_3_counts_n_of_n_packs_and_holds_n_n_through_the_critic` |
  | P2 — any settled call of any attempt counts for the bible | `test_v3_tab_vector.py::test_tab_2_counts_the_generation_and_the_critic_call_of_the_current_attempt` |
  | P2 — the poll made to reload by itself | the token test **and** the behavioural test |
  | P2 — the banner never shown / never hidden again / the script made to clear text areas | the behavioural test (three mutations) — the token test stayed green on the first |
  | P7 — the Bible page's catch removed (`_bible_body`) | `test_ui_tab2_bible.py::test_a_tampered_bible_row_renders_the_error_block[wrong-hash]`, `[model-invalid]` |
  | P7 — Tab 3's catch removed (`_story_body`) | `test_b6_end_to_end.py::test_tab_3_renders_the_error_block_for_a_refused_read[wrong-hash]`, `[model-invalid]` |
  | P7 — `services` passes `story_v3=None` | `test_b6_end_to_end.py::test_each_app_serves_every_b6_route[production]` |

- **Gates, from their own lines** (final tree): `make lint` — "All checks passed!" and "823 files already formatted";
  `make contracts-check` — "contracts 2.19.0: 146 schemas, 118 valid and 190 invalid examples; OK".
- **The V1 sweep, read from the repository** (`test_no_v1_route_handler_or_template_file_changed`: `git diff`, `ls-files`, `ls-tree`
  and `show` against the base): under `microdrama/src`, `migrations` and `contracts` everything that differs from `4650248` is A5's
  listed rows, a file B6 created, or a P0.5 site — nothing under `core/`, `contracts/` or `migrations/`; the files B6 created are
  exactly its eleven; `v3_base.html` and `v3_home.html` moved ONE line each (26 and 14); every line that moved in `v3_ui.py` is inside
  the poll's comment block or the script; A5's four tab tables and its status rule order are byte for byte the base's; every template
  that stood at the base is the two rows or byte for byte the base's. It holds in the checkout; on a `git archive` export it says
  `fatal: not a git repository` (it reads the repository) and is not run on exports. `test_a_v1_page_carries_no_b6_artifact`: the
  three V1 pages the offline staging app renders for a signed-in owner — `/ui/intake`, `/ui/seasons`, `/auth/login` — carry no B6
  route, hook or primary action, and the nine V1 templates name no `v3_` template and no B6 route (a V1 season's own pages need a
  V1 season, which the offline world cannot create).
- **Recorded deviations:** (1) `test_each_tab_renders_each_of_its_states_through_its_real_route` is one parametrized case per row of
  the clause map — each row's named real-route cases exist, each reaches a client and its module a real app, and the row's marker is
  asserted in its modules — it does not re-run every state (P3–P6 did, each through its real route; the whole path walks the
  automatic ones on one season); (2) "no scripting" in the whole path is one scripted provider answer, the renumbered architect; (3)
  a test named by the brief as P5's, `test_the_production_app_shows_what_it_cannot_do`, is rewritten here — the brief says so; (4)
  the new Node-dependent case fails, never skips, where Node is absent.
- **B-T12 a (all three apps), b (one primary action on 19 pages in 19 states), c (per-pack version status in the whole path), d
  (Mode A in every app). Lessons N1, N5, L1, L23, L28 — and S2, closed by behaviour.**

## P6 — B6's form endpoints (NR-1, RULED: the default) (commit `49d972e`; `feat(microdrama): b6 p6 - the form endpoints of tabs 1 and 3`)

Three endpoints in `S/review/v3_story_ui.py`, mounted once in `compose.build_routers` (since P3): `POST /ui/v3/seasons/new`
→ `story_v3.submit_v3_intake` → a 303 to the new season's Tab 1; `POST /ui/v3/seasons/{season_id}/story/decision` (`gate`
is a field — `SEASON_CONCEPT` or `STORY_LOCK` only) → `v3_decision.decide` → a 303 to the tab;
`POST /ui/v3/seasons/{season_id}/story/reopen` → `story_v3.reopen_v3_gate` → a 303 to the tab. Each one:
`require_human_owner` → A5's `season_view` (the owner probe and the workflow check, before a field's meaning is read) → the typed
`V3DecisionCommand.model_validate` → the existing service call. **A refusal answers the tab (the intake page for the
intake) at the error's own HTTP status** — the shell's error block with the service's own code and message, read again
over the records as they stand now so the gate is still offered, every typed value handed back in its field, escaped. No
route opens a transaction; this package touches nothing in `S/core/`, `S/contracts/`, `S/review/v3_api.py` or
`S/story_v3/`. The field → note → target assembly is the pure `S/review/v3_story_forms.py` (design note §7): a target is
resolved from the activation's own `binding_units` by the field's identity (never from the form, never by position), keys
derive from the unit, and the assembly refuses BY NAME (a whitespace-only note, a field naming no unit, a field posted
twice, a note on a non-Revise or a reason on a non-Reject, a Revise with no note, an incomplete block, another gate, more
than eight hints); what it cannot see the service refuses with its own message.

**The forms, as built:** the intake (now carrying its two optional hint lists); Tab 1 — Approve (one per proposal),
Reject, "Revise later", Revise (one note and a tick-box per proposal of the round); Tab 3 — Approve, Reject, "Revise
later", the Revise form (a text area per episode of the binding, per free-text bible section, one for the seam, and a tier
select per editable key — the requested tiers less the current one, none for an unpromoted extras role), and "Revise these
too" as its OWN form (a text area per `invalid_dependents` episode, pre-filled with a sentence the operator may edit). The
Retry keeps A5's route. Every form carries the CSRF token and a page-minted idempotency key, one per form.

- **Red, recorded before any implementation** (`wip/b6-p6-red`, `29e01c6`): `red-p6-a2` (pristine `d1dab22` + the test
  files; unit + Tab 1 + Tab 3 + the route set; `logs/red-p6-a2.log`, 370 s) — 26 failed, 33 passed (the 12 unit cases on
  an `ImportError`: non-behavioural, fixed before any implementation); `red-p6-unit` (`logs/red-p6-unit.log`, 2 s) — the 12
  unit cases, each "the B6 story forms module does not exist on this base (no entry point)"; `red-p6-b` (pristine `d1dab22`
  + the test files; `test_ui_story_forms.py`; `logs/red-p6-b.log`, 315 s) — 23 failed, 0 errors.
- **The FINAL test files, red on a pristine export** (`logs/red-p6-final.log`, 822 s — pristine `d1dab22` + every P6 test
  file: `X/unit/api/test_serve_entries.py`, the pure file, B4's and B5's route pins, `test_ui_story_forms.py`,
  `test_ui_tab1_script.py`, `test_ui_tab2_bible.py`, `test_ui_tab3_story.py`): **52 failed, 47 passed.** The route set
  without the three POSTs (three files); the 12 pure cases ("no entry point"); the pages' forms on the base's routes —
  `/ui/v3/intake` against `/ui/v3/seasons/new`, A1's form and its 201/202 JSON answers against the 303, Tab 3 without
  `REVISE`, no tier select, no hint field; the 47 are the controls that post nothing to a B6 endpoint. Every line is
  behavioural.
- **Green** (working tree): `p6-c` 4 failed 26 passed → `p6-d` 3 failed 27 passed → `p6-e` **30 passed** (unit + Tab 1);
  Tab 3 `p6-f` 7 failed (a Jinja dict-method name in a template row) → `p6-g` **14 passed**; `p6-h` (the forms file, 442
  s) 11 failed — test-driver faults, none in the code; `p6-i` (510 s) 2 failed 21 passed; **on the final tree** `p6-j`
  (1,016 s, 102 items) **101 passed, 1 failed** — `test_ui_tab2_bible.py::test_a_title_with_markup_is_escaped` still
  asserted A1's JSON answer (P4's pin); re-pinned to the 303 → `p6-k` **15 passed** (81 s). On the final tree:
  `test_ui_story_forms.py` 23, the pure file 12, `test_ui_tab1_script.py` 18, `test_ui_tab2_bible.py` 15,
  `test_ui_tab3_story.py` 14, `test_ui_story_shell.py` 5, `X/unit/api/test_serve_entries.py` 15 — **102 green**; the
  staging route set is **61 routes, 30 carrying `/v3`**.
- **Mutation checks** (each guard reverted alone on a scratch export; `logs/mut-p6-*.log`):

  | Guard reverted | Red |
  |---|---|
  | a field naming no unit is dropped, not refused | `test_a_field_naming_no_unit_is_refused_by_name`, `test_each_field_resolves_its_own_unit_never_by_position`, `test_every_refusal_is_the_shell_s_own_error_with_its_fields` |
  | a whitespace-only note is dropped, not refused | `test_an_empty_or_whitespace_only_note_is_refused_not_dropped` |
  | a field posted twice is kept | `test_a_field_posted_twice_is_refused_by_name` |
  | a note's unit is resolved by position | `test_each_field_becomes_one_note_with_its_own_unit`, `…_resolves_its_own_unit_never_by_position`, `…_naming_no_unit…`, `test_two_fields_on_one_unit_become_two_notes`, `…_every_refusal…` |
  | a note on a non-Revise is dropped | `test_the_decision_block_plus_the_form_is_a_valid_command` |
  | core's CSRF check removed (`core/http.py`, on the copy) | `test_each_endpoint_refuses_no_session_a_missing_csrf_token_and_a_foreign_owner` |
  | the Approve form's idempotency key emptied (`_v3_story_parts.html`) | `test_a_double_submitted_approve_writes_once[STORY_LOCK]` |

- **Gates, from their own lines** (final tree): `make lint` — "All checks passed!" and "822 files already formatted";
  `make contracts-check` — "contracts 2.19.0: 146 schemas, 118 valid and 190 invalid examples; OK".
- **Test-driver corrections (recorded deviations; no assertion weakened):** (1) `page.text` on a `str` — `support.get()`
  and `AtGate.read()` already answer text (seven sites); (2) the anonymous POST followed its own 303 to the login page
  (`follow=False` now); (3) a tokenless POST is **403** `UNAUTHORIZED` — core's own status (`X/unit/core/test_core_api.py:446`)
  — where the test had written 401; (4) three notes on episodes 5, 6 and 8: B5's chain enqueues the members ONE AT A TIME
  (each completion enqueues the next) — the test read them before the round ran; it now pins the first member alone before
  the round and all three after it (design note v0.1.8); (5) "Revise these too": the form's `action` FIELD (`REVISE`)
  against the form's action ATTRIBUTE; (6) a name posted twice: httpx takes a list as raw content — the body is urlencoded
  by hand; (7) the whitespace case asserted the markup it never typed; (8) the Tab 2 file's one case that posts Tab 1's
  Approve asserted A1's JSON answer.
- **Listed rows:** `X/unit/api/test_serve_entries.py` — `B2_HEAD_ROUTES` gains the three POSTs (**61 routes, 30 V3**;
  docstring); `X/integration/v3/test_b4_end_to_end.py` and `test_b5_end_to_end.py` — the literal count 30 (docstrings);
  `test_ui_tab1_script.py`, `test_ui_tab3_story.py`, `test_ui_tab2_bible.py` — the cases that post a form assert the
  re-rendered tab.
- **Not re-run at this package (the end-of-build sweep runs them):** `test_v3_story_lock_decisions.py`,
  `test_v3_tier_revalidation.py`, `test_v3_revise_round.py`, `test_v3_reopen_gate.py`, `test_ui_recovery.py`,
  `test_b4_end_to_end.py` and `test_b5_end_to_end.py` whole — P6 changes no service, handler or record they read (their
  route pins ran green in `p6-j` and their red in `red-p6-final`).
- **B-T12 a (the tier controls — OB-13; the per-episode Revise notes; "Revise these too" — phase-B §5.5 item 3), d
  server-side (Mode A, an Approve at an open CRITICAL, the current tier and an unpromoted extras role, a stale gate form,
  a Revise with no note). Lessons N1–N4, L3, L11, L14, L15, L19, L25, L27, L30.**

## P0.5 — carry-over (commit `21acb33`, `fix(microdrama): b6 p0.5 - carry-over findings`)

The red tests were recorded on `wip/b6-p0.5-red` (`3115a5a`, then `ad89348` with one helper call
corrected) BEFORE any fix, and run on the unfixed tree (`4650248` + the three test files). Every
red is behavioural.

| # | Node id | Red on the base (`/tmp/claude-0/b6-work/logs/p05-red*.log`) | The fix | Green |
|---|---|---|---|---|
| B4-1 the critic after its switch is off | `tests/integration/v3/test_b4_carry_over.py::test_with_the_switch_off_the_next_dispatch_submits_no_critic_call_the_gateway_never_accepted` | `AssertionError: the next dispatch submitted the critic call` / `assert 2 == 1` | `plan_episode.py`: "frozen AND accepted" (`gateway_holds_call`) replaces "ever frozen" | 17 passed in 122 s (`p05-green`) |
| B4-2 a blank ZH line rewrites the episode | `…::test_a_whitespace_only_zh_line_is_retranslated_on_the_same_architect_result` | `AssertionError: a second ARCHITECT invocation was submitted` | `plan_episode.py`: `_translation_only` — the loop keeps the architect result | same |
| B4-2's other half (a guard) | `…::test_a_whitespace_only_thai_line_still_rewrites_the_whole_episode` | green on the base (a control: TH still discards) | — | same |
| B4-1's other half (a guard) | `…::test_a_critic_call_the_gateway_accepted_is_settled_whatever_the_switch_reads` | green on the base (a control) | — | same |
| B4-3 "Proposal I" / "Proposal 2" | `tests/unit/pipeline/test_b4_carry_over_pure.py::test_a_standalone_ordinal_is_slot_decoration_whichever_numeral_writes_it[roman-vs-arabic, arabic-vs-roman, untitled-vs-arabic, arabic-vs-untitled, thai-vs-roman, thai-title]` | `assert 0 == 1` (six cases) | `propose.py`: a standalone ordinal set aside in the TITLE's shape | same |
| B5 #570 a wardrobe effect survives its boundary change | `tests/integration/v3/test_b5_carry_over.py::test_an_effect_is_spent_by_the_day_boundary_change_it_names_too[no-third-effect]` | `assert [] == [('season_wardrobe_day_contradiction', 'CRITICAL', 5, 'scene-3')]` | `season_rules.py`: spent by the change it names, boundary or not | same (`[with-a-third-effect]` green on the base) |
| B5 #572 a tier-only Revise escalates a planned-with MAJOR | `…::test_a_tier_only_revise_does_not_escalate_a_mismatch_the_season_was_planned_with` | `assert ('continuity-dependent', 2) not in [('continuity-dependent', 2)]` | `season_rules.py` `carried_by` + the optional `accepted` reader; wired in `season_critic.py` | same |
| B5 #572's twin (the automatic path) | `…::test_an_automatic_repair_round_does_not_expand_over_a_mismatch_the_season_was_planned_with` | written after its fix — proved by the mutation: `accepted=carried` reverted alone → `assert ('story_v3.season_critic', None) in [('story_v3.plan_episode', 1), ('story_v3.plan_episode', 2)]` (`mut-join.log`) | the same reader in `season_join.py` | same |
| B5 #573 the seam comparison refuses a valid seam | `…::test_a_seam_returned_as_it_renders_is_unchanged_however_its_lines_are_split` | `BibleOutputInvalid: seam: the seam is returned changed, but no note targets the seam; nothing of it is taken` | `bible_revision.py`: compared as `_seam_text` renders it | same |
| B5 #571 the prop demand's `state_key` + holders | `test_v3_demand_list.py::test_a_prop_used_in_two_states_lists_each_states_exact_scenes` (on `wip/b5-fix1-red`, `975cc8d`) | B5's own record: `assert [] == ['closed', 'open']` | **NOT built — NEEDS RULING** (a field on B1's `LogicalDemandV3` and a regenerated schema; B6 may not touch `S/contracts/`) | — |

**Controls, unedited and green:** `test_v3_episode_critic_switch.py::test_a_critic_call_in_flight_is_settled_when_the_switch_is_turned_off`,
`test_v3_episode_critic.py::test_a_whitespace_only_text_is_a_missing_text`,
`test_b3_carry_over.py::test_a_call_that_died_before_its_accept_is_resubmitted_once_never_settled_from_a_fabricated_result`,
`test_b2_carry_over_pure.py::test_an_optional_roman_ordinal_never_makes_one_story_two_options`,
`test_b2_carry_over.py::test_an_untitled_twin_of_a_roman_titled_proposal_is_refused_as_one_story`,
`test_v3_season_rules.py::test_each_wardrobe_change_effect_authorizes_one_change_never_a_later_one`
(both cases), `test_v3_revise_round.py::test_an_unresolved_invalid_dependent_stays_reported_through_an_unrelated_revise`,
B4's meaning-digit cases, the control of two titles that differ by a word.

**One control's driver changed (a recorded deviation):**
`test_story_v3_plan_episode.py::test_a_whitespace_only_line_from_the_translator_is_repaired_never_persisted`
scripted a fresh ARCHITECT call per attempt — the call the requirement removes — and errored
with `KeyError` at its `settle_call` (`p05-a.log`). It now scripts a fresh TRANSLATION on
architect attempt 1; its assertions are byte-identical (FAILED / `EPISODE_INVALID`, the detail
names `episode_line_text_missing at episode.lines[3].text_zh`, nothing written). The brief names
it "unedited": that cannot hold together with the requirement.

**Re-run list:** batch A (`p05-a`, 635 s) — `test_b2_carry_over`, `test_b2_end_to_end`,
`test_b3_carry_over`, `test_b3_end_to_end`, `test_b4_end_to_end`, `test_story_v3_propose`,
`test_v3_lock_decisions`, `test_story_v3_plan_episode`, `test_v3_episode_critic`,
`test_v3_episode_critic_switch`, `test_v3_episode_join`, `tests/unit/pipeline`: 1 failed — the
driver conflict above — everything else green. Batch B (`p05-b`, interrupted at its 3,000 s
limit): 205 passed, 0 failed (`test_b5_end_to_end`, `test_story_v3_bible`,
`test_story_v3_season_critic`, `test_v3_season_critic_prompts`, `test_v3_season_join`,
`test_v3_season_rules`, `test_v3_revise_round`, `test_v3_tier_revalidation`, 16 of 17 of
`test_v3_story_lock_binding`). Batch c (`p05-c`, 566 s): 29 passed (`test_v3_story_lock_binding`,
`test_v3_story_lock_view`, the corrected control). Batch d (`p05-d`, 514 s): 32 passed
(`test_v3_story_lock_decisions`). Gates on the committed tree, from their own lines: `make lint`
— "All checks passed!" and "814 files already formatted"; `make contracts-check` — "contracts
2.19.0: 146 schemas, 118 valid and 190 invalid examples; OK".

**A base fact found here (F-1):** an in-flight provider operation of a LIVE job projects
`BLOCKED_RECONCILE` / `operation_unresolved` (migration 0031's view has no job-liveness condition),
so through A5's rule order the current tab reads `blocked` while a model call is in flight and
`running` only while its jobs sit queued. Outside B6's rows → a finding for the orchestrator
(design note §10, §15).

## P5 — Tab 3, the STORY LOCK screen (commit `d1dab22`; `feat(microdrama): b6 p5 - Tab 3, Episodes: the STORY LOCK screen`)

Route `GET /ui/v3/seasons/{season_id}/episode-builder` in `S/review/v3_story_ui.py`; templates `v3_story.html` and the
macros `_v3_story_parts.html`. The body renders B5's `StoryLockView` as it stands. In P5 Approve and Reject post to A1's
decision form and "Revise later" to B2's reopen form; the Revise control and B6's endpoints are P6's.

- **Red** (a pristine export of `3f981a1` + the new and modified test files, `logs/red-p5.log`, 298 s): **17 failed,
  3 passed.** `X/integration/v3/test_ui_tab3_story.py` — 14 cases
  (`::test_tab_3_is_empty_and_lists_1_to_n_as_missing`, `::test_planning_reads_n_of_n`,
  `::test_each_version_status_is_rendered_from_a_real_round`, `::test_a_repair_round_shows_its_blast_radius`,
  `::test_the_open_gate_shows_every_element_of_the_story_lock_screen`,
  `::test_an_open_critical_disables_approve_and_shows_its_blockers`,
  `::test_a_forged_approve_at_an_open_critical_is_refused`, `::test_reject_then_revise_later_opens_a_fresh_activation`,
  `::test_a_failed_member_shows_blocked_with_the_retry`, `::test_locked_shows_the_bound_story_and_no_gate_form`,
  `::test_a_handlerless_composition_shows_it_and_no_gate_form`, `::test_the_production_app_shows_what_it_cannot_do`,
  `::test_tab_3_refuses_a_foreign_owner_and_redirects_no_session`, `::test_markup_in_a_finding_is_escaped`), 13 of
  them on `/ui/v3/seasons/<id>/episode-builder: 404 {"detail":"Not Found"}`; `X/unit/api/test_serve_entries.py::test_the_staging_apps_route_set_is_exactly_b2s`
  — the set without `/episode-builder`; `X/integration/v3/test_ui_story_shell.py::test_every_selector_the_poll_reads_is_on_each_tab_page`
  and `::test_each_tab_pages_poll_endpoint_names_the_season_it_rendered` —
  `('episode-builder', '{"detail":"Not Found"}')`. The three that passed are the shell's controls that walk no new page.
- **One non-behavioural line in that run, corrected:** the Tab 3 owner case read a stranger's `404` before the owner's own
  page — on the base that `404` is the missing route's (`KeyError: 'code'`). The owner's own read now comes first; re-run
  red on a pristine export (`logs/red-p5-owner.log`, 43 s): the page's `404`.
- **One expectation corrected after the first green run:** the repair-round case expected the bar at N/N while a repair
  round re-plans episode 4. By fact 13 a pack is accepted when its LATEST plan attempt SUCCEEDED — the re-planned
  episode's latest attempt is the live repair job — so the bar reads **23 of 24** there, and N/N returns when its new pack
  stands (the critic and the promotions are not units and move nothing). The case now pins 23/24 with its basis.
- **Green:** first run 13 passed + 1 failed (`logs/p5-a.log`, 333 s); the corrected case 1 passed (`logs/p5-b.log`); on
  the FINAL tree, every B6 UI file together — `test_ui_tab1_script.py` (18) + `test_ui_tab2_bible.py` (15) +
  `test_ui_tab3_story.py` (14) + `test_ui_story_shell.py` (5) + `X/unit/api/test_serve_entries.py` (15): **67 passed
  in 488 s** (`logs/p5-c.log`: the staging route set is **58 routes, 27 carrying `/v3`**). The slow re-run list —
  `test_v3_story_lock_decisions.py` (32) + `test_v3_story_lock_view.py` (11): **43 passed in 926 s** (`logs/p5-d.log`).
- **Mutation checks:** the owner probe — `story_page` composes its view without `projection.season_view`
  (`logs/mut-p5-owner.log`) → `test_tab_3_refuses_a_foreign_owner_and_redirects_no_session` **failed**
  `assert 200 == 404`; the disabled Approve — the template no longer disables the button (`logs/mut-p5-approve.log`)
  → `test_an_open_critical_disables_approve_and_shows_its_blockers` **failed** (`assert False`); the handlerless gate —
  `story_state` answers `gate` whatever `handler_available` says (`logs/mut-p5-nohandler.log`) →
  `test_a_handlerless_composition_shows_it_and_no_gate_form` **failed** (`data-handler-available="false"` not on the page).
- **Gates, from their own lines:** `make lint` — "All checks passed!" and "819 files already formatted";
  `make contracts-check` — "contracts 2.19.0: 146 schemas, 118 valid and 190 invalid examples; OK".
- **How the scopes are built (the design note §13's rule):** three scopes are built ONCE for the cases that only read
  them (`open_gate`, `blocked_gate`, `repair_round` — module fixtures, each over its own database, like B5's `ready`);
  a case whose decision is RECORDED (the forged Approve, the Reject and reopen, the Approve that locks, the Revise
  that supersedes) builds its own. The file's own OB-3 oracle covers every database a case used.
- **The production app at this package** (`test_the_production_app_shows_what_it_cannot_do`): it composes no
  `StoryV3Service` until P7 lands NR-2 (A) — its Tab 3 reads `unavailable` with a visible `NOT_AVAILABLE` notice and no
  gate form, and tabs 1 and 2 render (their read models need only B1's store). P7 rewrites the case over the wired app
  and proves the same degradation through `dataclasses.replace(world, story_v3=None)`.
- **B-T12 a (Tab 3's states: empty, running n%, waiting for you, blocked with the retry, error, locked), c (per-pack
  version status, C-M5), and the season-critic blast radius (C-M2).**

## P4 — Tab 2, the Bible (commit `3f981a1`, `feat(microdrama): b6 p4 - Tab 2, the Bible`)

Route `GET /ui/v3/seasons/{season_id}/bible` in `S/review/v3_story_ui.py`; template `v3_bible.html` over the shared
includes. Tab 2 has no gate and no form of its own: its one action is `Next`, a GET link to Tab 3's page once the stage
is done, else a disabled `Next` with its reason.

- **Red** (a pristine export of `bda1fb7` + the new AND the modified test files — `red.sh` copies both since this
  package, so a support's new helpers cannot turn a red into an `AttributeError`; final run `logs/red-p4-final.log`,
  89 s): **18 failed, 4 passed.** `X/integration/v3/test_ui_tab2_bible.py` — 14 cases on
  `/ui/v3/seasons/<id>/bible: 404 {"detail":"Not Found"}` (the tampered pair on `assert 404 == 200`):
  `::test_tab_2_is_empty_before_the_bible_is_written`, `::test_tab_2_counts_0_1_2_as_the_two_calls_settle`,
  `::test_an_in_flight_call_is_named_as_work_running_never_as_a_failure`,
  `::test_a_repair_attempt_returns_tab_2_to_0_of_2`, `::test_a_quota_wait_shows_its_retry_at`,
  `::test_a_failed_bible_shows_the_last_attempts_findings_and_the_retry`,
  `::test_blocked_offers_the_retry_and_no_resume`, `::test_done_shows_the_bible_in_joey_order_with_tiers_and_tbd`,
  `::test_tab_2_has_no_form_and_no_decision_anywhere`, `::test_tab_2s_next_only_navigates`,
  `::test_each_tab_page_refuses_a_foreign_owner_and_redirects_no_session[2]`, `::test_a_title_with_markup_is_escaped`,
  `::test_a_tampered_bible_row_renders_the_error_block[wrong-hash]` and `[model-invalid]`;
  `X/unit/review/test_v3_tab_vector.py::test_a_failed_bible_job_accepts_no_call_however_many_settled` —
  `assert (2, 2, 10000, …) == (2, 0, 0, …)` (a FAILED bible job read a FULL bar); `X/unit/api/test_serve_entries.py::test_the_staging_apps_route_set_is_exactly_b2s`
  — the set without `/bible`; `X/integration/v3/test_ui_story_shell.py::test_every_selector_the_poll_reads_is_on_each_tab_page`
  and `::test_each_tab_pages_poll_endpoint_names_the_season_it_rendered` — `('bible', '{"detail":"Not Found"}')`.
  The four that passed are controls that walk no new page (`…[1]`, Tab 1's owner case, and the shell's three other
  cases). The scratch commits `wip/b6-p4-red` (`e1777bf` → `bad49ad`) carry the tests.
- **Three test drivers corrected after the first green run, none a red line:** the unit case's replacement job reused
  the failed job's call ids (a call id is frozen once — the `UniqueViolation` came AFTER its first assertion); the
  extras role has no `tier` field on the record (the tier values are read from P1's tier table, which P1 proves
  field for field); the `Next` case no longer fetches Tab 3's page (it is P5's — the whole path is P7's).
- **One implementation defect the first run caught:** `BibleJobView.attempt` unpacked the store's dict rows as
  tuples and read the column's NAME — the attempt never showed.
- **Green:** 16 passed in 63 s (`logs/p4-b.log`: Tab 2's 15 + the unit case); **re-run list** —
  `X/unit/api/test_serve_entries.py` + `X/unit/review/test_v3_tab_vector.py` (80) + `test_ui_story_shell.py` +
  `test_ui_tab1_script.py`: 118 passed in 179 s (`logs/p4-c.log`: the route set is **57 routes, 26 carrying `/v3`**);
  `test_story_v3_bible.py`: 28 passed in 99 s (`logs/p4-d.log`).
- **Mutation checks:** the owner probe — `bible_page` composes its view without `projection.season_view`
  (`logs/mut-p4-owner.log`) → `test_each_tab_page_refuses_a_foreign_owner_and_redirects_no_session[2]` **failed**
  `assert 200 == 404`; the failed-job rule — a FAILED bible job counts its settled calls again
  (`logs/mut-p4-failedbar.log`) → `test_a_failed_bible_job_accepts_no_call_however_many_settled` **failed**
  `(2, 2, 10000) != (2, 0, 0)` and `test_a_failed_bible_shows_the_last_attempts_findings_and_the_retry` **failed**
  `'10000' == '0'`; the in-flight reading — `wait_action` no longer answers `in-flight` (`logs/mut-p4-inflight.log`)
  → `test_an_in_flight_call_is_named_as_work_running_never_as_a_failure` **failed**
  (`'data-wait-action="in-flight"'` not on the page).
- **Gates, from their own lines:** `make lint` — "All checks passed!" and "818 files already formatted";
  `make contracts-check` — "contracts 2.19.0: 146 schemas, 118 valid and 190 invalid examples; OK".
- **Two readings found through the real handler and fixed in this package (design note v0.1.5):** (1) a FAILED bible
  job read "2 of 2 settled" — a full bar on a blocked tab (P2's rule counted settled calls; a FAILED or CANCELLED job
  now accepts nothing); (2) finding **F-1** at the base: A5's rule order projects the open provider operation of a
  LIVE job as `BLOCKED_RECONCILE` / `operation_unresolved`, so with a real gateway the header reads ⚠ during every
  model call and §10's "running n%" shows only while a job sits queued. B6 writes no second status rule; the body
  now names the job and the operation's state, says "this is the work running, not a failure", and offers nothing.
  **F-1 is a pending ruling that stops no package** (the fix is a `CREATE OR REPLACE VIEW` — a migration — or a
  liveness condition in A5's `_wait_rows`, not a listed row).
- **B-T12 a (Tab 2's states: empty, running n%, waiting for quota, blocked with the retry, error, done), b (tab 2's
  action is `Next`, navigation only).**

## P3 — Tab 1, the Script Maker, and the intake page (commit `bda1fb7`, `feat(microdrama): b6 p3 - Tab 1, the Script Maker, and the intake page`)

Routes `GET /ui/v3/seasons/new` and `GET /ui/v3/seasons/{season_id}/script` in the new `S/review/v3_story_ui.py`, mounted
once in `compose.build_routers` **before** the UI router; templates `v3_intake.html`, `v3_script.html`, the includes
`_v3_tab_macros.html` and `_v3_story_waits.html`. The gate forms post to A1's decision form and B2's reopen form (P6
moves them); the intake form posts to B2's `/ui/v3/intake`.

- **Red** (a pristine export of `8c9a72a` + the two untracked test files, final run `logs/red-p3-final.log`, 59 s):
  **18 failed** — `X/integration/v3/test_ui_tab1_script.py::test_the_intake_page_disables_mode_a_with_its_reason_and_offers_one_action`
  and `::test_a_forged_mode_a_post_is_refused_before_any_write` (`/ui/v3/seasons/new: 422 … uuid_parsing` — Home's
  UUID parameter answered first), and the other 16 on `/ui/v3/seasons/<id>/script: 404 {"detail":"Not Found"}` (B5's
  P12 precedent: a new page's red on the base is its route's 404): `::test_submit_creates_the_season_and_tab_1_shows_round_1_queued`,
  `::test_while_the_round_runs_tab_1_reads_running_at_0_of_1`,
  `::test_the_open_gate_shows_every_proposal_and_its_approve_form_is_accepted_by_a1`,
  `::test_a_revise_from_the_tab_queues_the_next_round_and_the_tab_does_not_read_100_percent`,
  `::test_a_reject_from_the_tab_keeps_the_season_proposed`, `::test_revise_later_reopens_a_fresh_activation`,
  `::test_a_quota_wait_shows_its_retry_at`, `::test_a_failed_round_shows_blocked_its_detail_and_one_retry`,
  `::test_blocked_shows_each_kind_with_its_action` (three cases), `::test_locked_shows_the_approved_proposal_and_no_gate_form`,
  `::test_a_foreign_owner_is_not_found_and_no_session_is_redirected`, `::test_a_title_with_markup_is_escaped`,
  `::test_a_tampered_story_row_renders_the_error_block` (two cases). The scratch commits `wip/b6-p3-red` (`c09c9f0`
  → `8722362`) carry the tests at each step; the first red run (`red-p3.log`) had three DRIVER errors in it (below).
- **Eight test drivers corrected before the implementation, none of them a red line** (the first red run's three
  non-behavioural lines are marked †): † the owner of `test_submit_creates…` was created with a password the support
  could not sign in with; † `cancel_season` was called without its `idempotency_key`; † the foreign-owner case read the
  stranger's 404 body before the owner's own page (a `KeyError` on the base — the owner's own read now comes first);
  the markup case counted a plain `<script>` where A5's asset tag is `<script src=…>` (a correct page has zero — it now
  counts `<script` and pins zero plain ones); the intake page's one form is selected beside the shell's sign-out form;
  the forged Mode A POST carries a valid idea line (an empty required field is a 422 before the mode is looked at);
  "every §4.1 field" is compared on the page as the operator reads it (`html.unescape` — an apostrophe is `&#39;` in
  the source); the Home "New season" link is asserted in `test_submit_creates…`.
- **Green:** 18 passed in 55 s (`logs/p3-d.log`); with `test_ui_story_shell.py` 23 passed in 77 s (`logs/p3-g.log`, the
  final tree). **Re-run list:** `X/unit/api/test_serve_entries.py` + `test_ui_shell.py` + `test_ui_story_shell.py` —
  31 passed in 59 s (`logs/p3-e.log`: the staging route set is exactly **56 routes, 25 carrying `/v3`**);
  `test_v3_lock_decisions.py` (11) + `test_v3_reopen_gate.py` (14) + `test_v3_story_views.py` (9) — 34 passed in 177 s
  (`logs/p3-f.log`).
- **Mutation checks** (each guard reverted ALONE on a scratch export; `mutpy.sh`, a Python patch beside `mut.sh`'s sed):
  the owner probe — `script_page` composes its view without `projection.season_view`
  (`logs/mut-p3-owner.log`) → `test_a_foreign_owner_is_not_found_and_no_session_is_redirected` **failed**
  `assert 200 == 404`; the unreadable-record error block — the catch re-raises (`logs/mut-p3-noerror.log`) →
  `test_a_tampered_story_row_renders_the_error_block[wrong-hash]` and `[model-invalid]` **failed** (`409 == 200`,
  `422 == 200`: the store's own JSON error instead of the tab's error block).
- **Gates, from their own lines:** `make lint` — "All checks passed!" and "817 files already formatted";
  `make contracts-check` — "contracts 2.19.0: 146 schemas, 118 valid and 190 invalid examples; OK".
- **B-T12 a (Tab 1's states: empty, running n%, waiting for you, waiting for quota, blocked, error, locked), d (Mode A
  rendered disabled).**

## P1 — the read models of tabs 1 and 2 (commit `46be276`, `feat(microdrama): b6 p1 - the read models of tabs 1 and 2`)

`S/review/v3_story_views.py`: pydantic models outside `S/contracts/`, two builders over plain reads on ONE
`readonly=True` transaction through B1's `StoryV3Store.read`, over a store built on `services.db`; `blocked_jobs`
names a blocked job's type, episode, error and detail.

- **Red** (a pristine export of `21acb33` + the test file, `logs/red-p1.log`, 48 s): 9 failed —
  `test_v3_story_views.py::test_the_script_maker_view_equals_the_stored_records_field_for_field`,
  `::test_before_the_round_is_written_the_intake_reads_and_nothing_is_invented`,
  `::test_a_scope_without_any_story_record_reads_as_not_yet`,
  `::test_a_tampered_story_row_is_the_stores_conflict_never_a_blank_view`,
  `::test_the_season_bible_view_equals_the_stored_bible_in_joey_order`,
  `::test_a_promoted_profile_stands_beside_its_key_with_its_tier`,
  `::test_before_the_bible_is_written_its_job_is_named`,
  `::test_a_failed_bible_job_shows_its_error_and_the_last_attempts_findings`,
  `::test_blocked_jobs_name_the_plan_job_and_its_episode` — each
  `AssertionError: the B6 story view module does not exist on this base (no entry point)` (the import is lazy in the
  tests, so the red is not an `ImportError`).
- **Green:** 9 passed in 42 s (`logs/p1-green.log`, `logs/p1-count.log`); the re-run list
  (`test_v3_story_lock_view.py`, `test_ui_shell.py`) rc = 0 in 389 s (`SUMMARY.txt` — that log file was overwritten
  by the next batch of the same label; the end-of-build sweep runs both files again).
- **Gates, from their own lines:** `make lint` — "All checks passed!" and "814 files already formatted";
  `make contracts-check` — "contracts 2.19.0: 146 schemas, 118 valid and 190 invalid examples; OK".
- **B-T:** none — the base tabs 1 and 2 are proved on (the clause map is P3–P7's).

## P2 — tabs 1–3 in the shell (commit `8c9a72a`, `feat(microdrama): b6 p2 - tabs 1-3 in the phase A shell`)

`S/review/v3_progress.py` (the listed rows, each strictly additive), the new `S/review/v3_story_progress.py` (the
three story denominators), `S/review/v3_ui.py` (`_POLL_JS` and its docstring only: the `STORY_PAGES` link rule and
the stale view), `templates/v3_base.html` line 26 only.

- **Red** (a pristine export of `46be276` + P2's test files, `logs/mut-p2.log` — the `mut.sh` label "p2" was used
  for the red run; 112 s): **50 failed, 35 passed** — `test_v3_tab_vector.py::test_matrix` (33 rows, each
  `AssertionError: ('3', 'a B6 tab still carries the marker')` / `assert '… ships with phase B' is None`),
  `::test_tabs_1_and_3_offer_their_own_page_while_the_gate_is_open`,
  `::test_tab_2s_next_navigates_to_tab_3_once_the_bible_is_done_and_is_disabled_before`,
  `::test_tab_1_counts_one_unit_and_only_its_latest_attempt`,
  `::test_a_finished_proposal_round_paints_nothing_on_tabs_2_and_3`,
  `::test_tab_2_counts_the_generation_and_the_critic_call_of_the_current_attempt`,
  `::test_tab_3_counts_n_of_n_packs_and_holds_n_n_through_the_critic`,
  `::test_later_tabs_stay_indeterminate_before_their_stages`,
  `::test_a_scope_without_a_story_intake_keeps_a5s_aggregate`, `::test_a_tampered_intake_never_fails_the_header`,
  `test_ui_story_shell.py` (its five cases) and `test_a5_at7.py::test_at7_7_unavailable_phases_show_their_reason`
  (`assert 11 == 8`).
- **Green:** 155 passed in 201 s (`logs/p2-green.log`) — `X/unit/review/test_v3_tab_vector.py` (78),
  `X/unit/api/test_app_shell.py` (11), `test_composition.py` (8), `test_serve_entries.py` (15),
  `test_ui_story_shell.py` (5), `test_ui_shell.py` (11), `test_ui_progress_endpoint.py` (12), `test_a5_at7.py` (14).
- **Gates, from their own lines:** `make lint` — "All checks passed!" and "814 files already formatted";
  `make contracts-check` — "146 schemas, 118 valid and 190 invalid examples; OK".
- **B-T12 b (structural) and a — running n% with §10's denominators** (P3–P5 prove each tab's states on them).
- **P2's own guards, mutated at the end of the build (P7's time; `logs/mut-p2-*.log`):** the latest-attempt rule of each
  denominator — `_LATEST_FIRST` reversed → `test_tab_1_counts_one_unit_and_only_its_latest_attempt` and
  `test_tab_3_counts_n_of_n_packs_and_holds_n_n_through_the_critic` red; any settled call counted for the bible →
  `test_tab_2_counts_the_generation_and_the_critic_call_of_the_current_attempt` red; the stale banner — a reload added → the
  token test red, but the banner made DEAD stayed green against it (a token-level reading cannot see a dead branch): the
  behavioural poll case of P7 closes that (`logs/mut-p2-stale-*-b.log`, `-hide`, `-touch` — four red).

## The B-T12 clause → test map

Every clause of the brief's map, each naming its file and cases (`X/` = `microdrama/tests/`). No clause waits on a ruling: NR-1 and
NR-2 are RULED and built. The same map is code — `B_T12_CLAUSES` and `ROW_MARKERS` in `X/integration/v3/test_b6_end_to_end.py`,
which `test_b_t12_every_clause_is_mapped_to_a_named_test` holds complete and unrotted, and
`test_each_tab_renders_each_of_its_states_through_its_real_route[<row>]` holds to real-route cases.

| B-T12 clause | Package | File :: case |
|---|---|---|
| **a.** Tabs 1–3 with real routes and templates | P3, P4, P5, P7 | `test_ui_tab1_script.py::test_locked_shows_the_approved_proposal_and_no_gate_form`; `test_ui_tab2_bible.py::test_done_shows_the_bible_in_joey_order_with_tiers_and_tbd`; `test_ui_tab3_story.py::test_the_open_gate_shows_every_element_of_the_story_lock_screen`; `test_b6_end_to_end.py::test_each_app_serves_every_b6_route` |
| a. — empty | P3, P4, P5 | `test_ui_tab1_script.py::test_the_intake_page_disables_mode_a_with_its_reason_and_offers_one_action`, `::test_submit_creates_the_season_and_tab_1_shows_round_1_queued`; `test_ui_tab2_bible.py::test_tab_2_is_empty_before_the_bible_is_written`; `test_ui_tab3_story.py::test_tab_3_is_empty_and_lists_1_to_n_as_missing` |
| a. — loading (A5's reading: a server render; the poll on the page) | P2, P7 | `test_ui_story_shell.py::test_every_selector_the_poll_reads_is_on_each_tab_page`, `::test_each_tab_pages_poll_endpoint_names_the_season_it_rendered`, `::test_the_served_poll_declares_a_stale_body_and_never_reloads_or_touches_it` |
| a. — running n%, with §10's denominators | P2, P3, P4, P5 | `test_ui_tab1_script.py::test_while_the_round_runs_tab_1_reads_running_at_0_of_1`; `test_ui_tab2_bible.py::test_tab_2_counts_0_1_2_as_the_two_calls_settle`; `test_ui_tab3_story.py::test_planning_reads_n_of_n`; `X/unit/review/test_v3_tab_vector.py::test_tab_1_counts_one_unit_and_only_its_latest_attempt`, `::test_tab_2_counts_the_generation_and_the_critic_call_of_the_current_attempt`, `::test_tab_3_counts_n_of_n_packs_and_holds_n_n_through_the_critic` |
| a. — waiting for you (Tab 2 never — it has no gate) | P3, P5, P4 | `test_ui_tab1_script.py::test_the_open_gate_shows_every_proposal_and_its_approve_form_is_accepted_by_a1`; `test_ui_tab3_story.py::test_the_open_gate_shows_every_element_of_the_story_lock_screen`; `test_ui_tab2_bible.py::test_tab_2_has_no_form_and_no_decision_anywhere` |
| a. — waiting for quota, with `retry_at` | P3, P4, P5, P7 | `test_ui_tab1_script.py::test_a_quota_wait_shows_its_retry_at`; `test_ui_tab2_bible.py::test_a_quota_wait_shows_its_retry_at`; `test_b6_end_to_end.py::test_tab_3_shows_a_quota_wait_with_its_retry_at` |
| a. — blocked, with the retry action | P3, P4, P5 | `test_ui_tab1_script.py::test_a_failed_round_shows_blocked_its_detail_and_one_retry`, `::test_blocked_shows_each_kind_with_its_action`; `test_ui_tab2_bible.py::test_a_failed_bible_shows_the_last_attempts_findings_and_the_retry`, `::test_blocked_offers_the_retry_and_no_resume`; `test_ui_tab3_story.py::test_a_failed_member_shows_blocked_with_the_retry` |
| a. — error | P3, P4, P5, P6, P7 | `test_ui_tab1_script.py::test_a_tampered_story_row_renders_the_error_block`; `test_ui_tab2_bible.py::test_a_tampered_bible_row_renders_the_error_block`; `test_b6_end_to_end.py::test_tab_3_renders_the_error_block_for_a_refused_read` (P5's file has no Tab 3 error case — P7 adds it); a refused POST: `test_ui_story_forms.py::test_a_refused_post_keeps_what_was_typed` |
| a. — done ✓ / locked 🔒 | P3, P4, P5 | `test_ui_tab1_script.py::test_locked_shows_the_approved_proposal_and_no_gate_form`; `test_ui_tab2_bible.py::test_done_shows_the_bible_in_joey_order_with_tiers_and_tbd`; `test_ui_tab3_story.py::test_locked_shows_the_bound_story_and_no_gate_form` |
| a. — the tier controls (a `TIER`-targeted Revise; OB-13) | P6 | `test_ui_story_forms.py::test_a_section_note_a_seam_note_a_tier_only_and_a_mixed_revise_each_run_through_the_page`, `::test_a_forged_tier_is_refused_by_the_service_and_shown`; `X/unit/review/test_v3_story_forms_pure.py::test_a_tier_select_becomes_a_note_whose_body_is_the_bare_tier` |
| a. — per-episode Revise notes on Tab 3 | P6 | `test_ui_story_forms.py::test_a_revise_on_episode_k_replans_only_k`, `::test_every_typed_note_reaches_its_units_prompt`; `test_v3_story_forms_pure.py::test_each_field_becomes_one_note_with_its_own_unit`, `::test_each_field_resolves_its_own_unit_never_by_position` |
| a. — "Revise these too" (phase-B §5.5 item 3) | P6, P7 | `test_ui_story_forms.py::test_revise_these_too_clears_the_invalid_dependents_and_approve_then_succeeds`; `test_b6_end_to_end.py::test_the_whole_path_runs_through_the_staging_apps_own_pages_and_forms` |
| a. — per-pack version status during a round (C-M5) | P5 | `test_ui_tab3_story.py::test_each_version_status_is_rendered_from_a_real_round` |
| a. — the season-critic blast radius while a repair round runs (C-M2) | P5 | `test_ui_tab3_story.py::test_a_repair_round_shows_its_blast_radius` |
| **b.** at most one primary action per tab (N18) | P2 (structural), P7 | `X/unit/review/test_v3_tab_vector.py` (one `TabPrimaryAction` per vector, A5's own matrix); `test_b6_end_to_end.py::test_each_tab_page_has_exactly_one_primary_action`, `::test_the_whole_path_runs_through_the_staging_apps_own_pages_and_forms` |
| b. Tab 2's is `Next`, navigation only (C-N20) | P4, P7 | `test_ui_tab2_bible.py::test_tab_2s_next_only_navigates`, `::test_tab_2_has_no_form_and_no_decision_anywhere`; `test_v3_tab_vector.py::test_tab_2s_next_navigates_to_tab_3_once_the_bible_is_done_and_is_disabled_before` |
| **c.** per-pack version status on Tab 3 (C-M5) | P5, P7 | `test_ui_tab3_story.py::test_each_version_status_is_rendered_from_a_real_round`; `test_b6_end_to_end.py::test_the_whole_path_runs_through_the_staging_apps_own_pages_and_forms` |
| **d.** a disabled Mode A with its reason | P3, P6, P7 | `test_ui_tab1_script.py::test_the_intake_page_disables_mode_a_with_its_reason_and_offers_one_action`; `test_ui_story_forms.py::test_a_forged_mode_a_post_is_refused_before_any_write`; `test_b6_end_to_end.py::test_each_app_serves_every_b6_route` (the intake submitted in every app) |

## The tabs as built

One router, `S/review/v3_story_ui.py::build_v3_story_ui_router` (`:396`), appended ONCE in `S/api/compose.py::build_routers` (`:303`)
BEFORE A5's UI router (`:314`) — so the literal `/ui/v3/seasons/new` is matched ahead of Home's `{season_id}` parameter. It takes
`story_v3` and `v3_decision` from the composition; tabs 1 and 2 read B1's store built over `services.db` (never the story service's
own), so they render wherever B1's table exists. Every handler is `require_human_owner` → A5's `projection.season_view` (the owner
probe, the workflow check) → a display read; no route opens a transaction that is not `readonly=True`.

| Route | Template | The body states it renders | Read model |
|---|---|---|---|
| `GET /ui/v3/seasons/new` | `v3_intake.html` (extends V1's `base.html` alone) | the intake form: Mode B (`TITLE`) and Mode A **disabled with B2's reason**; `idea_line`, `requested_episode_count` (20–30, 24 by default), the two optional hint lists, a page-minted idempotency key; ONE action, Submit | — |
| `GET /ui/v3/seasons/{season_id}/script` | `v3_script.html` | `empty`, `queued`, `running`, `waiting` (the round's 2–3 proposals with every master §4.1 field, one Approve per proposal, Revise, Reject), `rejected` ("Revise later" and a link to a new season — OB-14), `locked` (the approved proposal, no gate form), `waiting-for-quota`, `blocked`, `unreadable` | `v3_story_views.build_script_maker_view`, `last_concept_decision` |
| `GET /ui/v3/seasons/{season_id}/bible` | `v3_bible.html` | `empty` ("the bible is not written yet"), `writing` (generation, then the critic pass: 0, 1, 2 of 2), `done` (titles, the sections in Joey order, locations, characters with tiers, extras roles, the two ledgers, `initial_continuity`, `tbd[]`; `Next`), `waiting-for-quota`, `blocked` (the LAST attempt's findings from the failed job's detail), `unreadable`. No gate control of any kind | `v3_story_views.build_season_bible_view` |
| `GET /ui/v3/seasons/{season_id}/episode-builder` | `v3_story.html` + `_v3_story_parts.html` | `idle` (episodes `1..N` listed `missing`), `running` (`n/N`), `gate` (the STORY LOCK screen and its forms), `no-handler` (said in words, no gate form), `rejected`, `locked` (the bound story, read-only), `waiting-for-quota`, `blocked`, `unavailable` (no story service: a visible `NOT_AVAILABLE` notice, no gate form), `unreadable` | `StoryV3Service.story_lock_view` — B5's `StoryLockView` as it stands; `last_gate_decision` |

The shared includes: `_v3_tab_macros.html` (`tab_body` — the body root with `data-rendered-*`; `disabled_next` — the one primary
element of a tab with nothing to decide; `proposal_body`) and `_v3_story_waits.html` (`quota_panel`, `blocked_panel` — A5's own
waits beside what each names, with the tab's ONE action for the kind: `BLOCKED_FAILED` → A5's Retry form carrying the failed job's
id, `BLOCKED_RECONCILE` → the link to Recovery, a `CANCELLED` job → its cause and the words that it has no Retry, an open operation of
a LIVE job → "in flight", nothing offered).

**The forms and the service each calls** (every one carries `csrf_token` and a page-minted `idempotency_key`, one per form; a target is
never taken from the form):

| Form | Posted to | The service call |
|---|---|---|
| Submit (the intake) | `POST /ui/v3/seasons/new` | `story_v3.submit_v3_intake` → a 303 to the new season's Tab 1 |
| Approve, Reject, Revise — the SEASON_CONCEPT gate (Tab 1) | `POST …/story/decision` (`gate=SEASON_CONCEPT`) | `v3_decision.decide` (A1's transaction; the typed `V3DecisionCommand.model_validate`) |
| Approve, Reject, Revise, "Revise these too" — the STORY_LOCK gate (Tab 3) | `POST …/story/decision` (`gate=STORY_LOCK`) | `v3_decision.decide` |
| "Revise later" (Tabs 1 and 3) | `POST …/story/reopen` | `story_v3.reopen_v3_gate` (B2's transaction) |
| Retry (Tabs 1–3, a blocked state) | A5's `POST …/recovery/retry` — unchanged | `jobs.retry_failed` |

A refusal answers the TAB at the error's own HTTP status — the shell's error block with the service's own code and message, read
again over the records as they stand now, and every typed value handed back in its field, escaped. The field → note → target
assembly is the pure `S/review/v3_story_forms.py` (design note §7).

**How a disabled Approve renders** (an open CRITICAL; PB-11): the button is `disabled` exactly when B5's `approve_blockers` stands
non-empty; every line is listed beside it (`data-approve-blockers`); the CRITICAL findings are marked in the findings list and the
cascade preview's episodes are named; Revise and Reject stay enabled; the page says the budget attach is checked at Approve and never
before. B6 computes no blocker of its own — the Approve callback stays the authority, and the same page is what a forged Approve gets
back (`test_ui_tab3_story.py::test_an_open_critical_disables_approve_and_shows_its_blockers`, `::test_a_forged_approve_at_an_open_critical_is_refused`).

**The progress denominator of each tab** (`S/review/v3_story_progress.py`, called from `v3_progress.py::_story_progress` `:598` only
where a V3 story intake stands; `TabProgress` gains no field; V1 job types behave exactly as A5's tests pin):

| Tab | Required | Accepted | Mechanism |
|---|---|---|---|
| 1 — Script Maker | `1` (one proposal round) | `1` only when the unit's LATEST attempt SUCCEEDED | `jobs` `DISTINCT ON (logical_work_id)` by durable enqueue position, newest first: after a Revise, round k+1 queued → **0 of 1**, never 100 % |
| 2 — Bible | `2` (the generation call, the critic call) | the two calls settled in the bible job's CURRENT attempt; a `FAILED`/`CANCELLED` job accepts NOTHING | the latest generation bible job, its calls by attempt number |
| 3 — Episodes | `N` = the intake's `requested_episode_count` | the packs whose LATEST plan attempt SUCCEEDED | the same latest-attempt read over the plan units; the critic and the promotions are not units, so the bar stays at N/N through them (`basis` names the "then season-critic checks" phase); a re-planned pack reads N−1 of N until its new pack stands |

The header's link rule for tabs 1–3: the tab's OWN page in every state (`v3_base.html:26`; `_POLL_JS.applyTab` `:112-116`, with
`STORY_TABS`/`STORY_PAGES`); tabs 4–10 and Launch keep A5's rule untouched. **The stale view:** the poll compares the current tab's
`status`, `status_reason` and `progress_bp` with what the body was rendered for and, when they differ, shows a banner with a reload
LINK — it never reloads, submits or clicks by itself (proved by behaviour, P7).

## The three apps

One function wires them all — `compose.build_routers`:

| App | Serves after B6 |
|---|---|
| the staging app (`serve._build_app(world)`, `S/api/serve.py` unedited) | every B6 page and form route |
| the first composition (`build_services(world)` — the app A5's own tests build) | the same |
| the production app (`create_app(production_components(world))`, an https client) | the same since P7 (NR-2 A): B6's seven routes, and with the story service composed also B2's intake and reopen routes and B5's story-lock read; Tab 3 over the real records |

What the production app shows it cannot do: nothing, where its composition holds every service. Over a composition that lacks the
story service (as production stood before the ruling) Tab 3 reads `unavailable` with a visible `NOT_AVAILABLE` notice and offers no
gate form; the intake page offers no form and says why; tabs 1 and 2 render; a form that needs the service answers the page with its
error block. Without the gate's HANDLER (a composition that registers none) Tab 3 says so in words and shows no gate form
(`test_ui_tab3_story.py::test_a_handlerless_composition_shows_it_and_no_gate_form`). **A finding the wiring makes reachable — the
production retry bindings (NEEDS RULING, below).**

## The lessons table — L1–L44, S1–S8, N1–N5

Each check's test on B6's own surfaces (`X/` = `microdrama/tests/`; file names under `X/integration/v3/` unless they start with
`X/`). "Not B6's surface" is said where the lesson names a backend surface B6 does not have (its open item is a card, except
P0.5's). The mutation column names the guard reverted alone and its red test (the P3–P7 sections hold the logs).

| # | The check on B6's surfaces | Proof |
|---|---|---|
| L1 | every new route is wired into the staging app through `build_routers` once | `X/unit/api/test_serve_entries.py::test_the_staging_apps_route_set_is_exactly_b2s` (61 routes, 30 V3); `test_b6_end_to_end.py::test_each_app_serves_every_b6_route` |
| L2 | not B6's surface — B6 makes no LLM call; its neighbour is P0.5 item 1 (fixed) | — |
| L3 | a resubmission never creates twice | → N3 |
| L4 | not B6's code: a tab's Retry posts A5's route; the form carries the failed job's id and one click yields one replacement | `test_ui_tab1_script.py::test_a_failed_round_shows_blocked_its_detail_and_one_retry` |
| L5–L7 | not B6's surfaces (no `finish_in`, no handler, no prompt rendered) | — |
| L8 | every tab renders the real record through the sealed store; what does not exist is an explicit "not yet" | `test_v3_story_views.py::test_the_script_maker_view_equals_the_stored_records_field_for_field`, `::test_a_scope_without_any_story_record_reads_as_not_yet`, `::test_a_tampered_story_row_is_the_stores_conflict_never_a_blank_view`; `test_ui_tab3_story.py::test_the_open_gate_shows_every_element_of_the_story_lock_screen` |
| L9, L10, L12, L13, L16, L18 | not B6's surfaces | — |
| L11 | a tab body never infers a decision from the planning state: "rejected" is read from the decision that closed the gate | `test_ui_tab1_script.py::test_a_reject_from_the_tab_keeps_the_season_proposed`; `test_ui_tab3_story.py::test_reject_then_revise_later_opens_a_fresh_activation` |
| L14 | a note's target is resolved from the server's `binding_units` by the field's own unit, never by position | `X/unit/review/test_v3_story_forms_pure.py::test_each_field_resolves_its_own_unit_never_by_position` — mutation `p6-position`: 5 cases red |
| L15 | no operator note is dropped silently | → N2 |
| L17 | the production app is a first-class case; what it cannot do is said on the page | `test_ui_tab3_story.py::test_the_production_app_shows_what_it_cannot_do`; `test_b6_end_to_end.py::test_each_app_serves_every_b6_route` |
| L19 | a field naming no unit of the activation is refused BY NAME; an unpromoted extras role is refused by B5's code and shown | `test_v3_story_forms_pure.py::test_a_field_naming_no_unit_is_refused_by_name` — mutation `p6-byname`: 3 cases red; `test_ui_story_forms.py::test_a_forged_tier_is_refused_by_the_service_and_shown` |
| L20 | `version_status` and the round come from B5's model; the approved proposal from the effective approval | `test_ui_tab3_story.py::test_each_version_status_is_rendered_from_a_real_round`; `test_v3_story_views.py::test_the_script_maker_view_equals_the_stored_records_field_for_field` |
| L21 | every state is reached through the real surfaces; waits are read through A5's projection | every B6 UI file (`b3_support`, `b4_support`, `b5_support`, `b6_support`); `test_b6_end_to_end.py::test_each_tab_renders_each_of_its_states_through_its_real_route` |
| L22, L23, L24, L26 | not B6's surfaces (L23: → L17) | — |
| L25 | two fields can never mint one note key; a doubled one is refused by the wrapper and, forged past it, by STORY LOCK's own refusal — shown | `test_v3_story_forms_pure.py::test_a_field_posted_twice_is_refused_by_name` (mutation `p6-twice`); `test_ui_story_forms.py::test_duplicate_note_keys_are_refused_and_shown` |
| L27 | each guard B6 adds is reverted alone and its test goes red | the mutation tables: P3 (2), P4 (3), P5 (3), P6 (7), P2 (2 + 4), P7 (3) — 24 mutations, every one red |
| L28 | the production case: an https `TestClient`, the season's own owner, a real production composition | `test_b6_end_to_end.py::test_each_app_serves_every_b6_route[production]`; `test_ui_tab3_story.py::test_the_production_app_shows_what_it_cannot_do` — mutation `p7-wire` |
| L29 | no tab action dispatches, resumes or fabricates work (P0.5 item 1 fixed the neighbour) | `test_ui_tab2_bible.py::test_blocked_offers_the_retry_and_no_resume` |
| L30 | a whitespace-only note is refused visibly and the text kept (P0.5 item 2 fixed the neighbour) | `test_v3_story_forms_pure.py::test_an_empty_or_whitespace_only_note_is_refused_not_dropped` (mutation `p6-blank`); `test_ui_story_forms.py::test_a_refused_post_keeps_what_was_typed[whitespace-note]` |
| L31 | P0.5 item 3 fixed; Tab 1 shows each proposal's own stored title and body and ranks nothing | `test_ui_tab1_script.py::test_the_open_gate_shows_every_proposal_and_its_approve_form_is_accepted_by_a1` |
| L32–L34 | not B6's surfaces | — |
| L35 | a tab never derives "nothing is wrong" from a subset: the WHOLE season report is shown, nothing re-derived | `test_ui_tab3_story.py::test_the_open_gate_shows_every_element_of_the_story_lock_screen`, `::test_an_open_critical_disables_approve_and_shows_its_blockers` |
| L36 | a tab reads the CURRENT record through the store | `test_v3_story_views.py::test_the_script_maker_view_equals_the_stored_records_field_for_field` |
| L37 | `version_status` is B5's field, never recomputed in a template | `test_ui_tab3_story.py::test_each_version_status_is_rendered_from_a_real_round` |
| L38 | a form field is posted or refused by name, never dropped | `test_v3_story_forms_pure.py::test_the_decision_block_plus_the_form_is_a_valid_command` (a note never rides a Reject — mutation `p6-f5`); `test_ui_story_forms.py::test_a_hint_typed_at_intake_reaches_the_intake_record` |
| L39 | a stale page's POST is refused by A1's three-way comparison; the page shows the refusal and the typed text | `test_ui_story_forms.py::test_a_refused_post_keeps_what_was_typed[stale-revision]` |
| L40 | `approve_blockers` is rendered verbatim, every line; B6 adds no blocker | `test_ui_tab3_story.py::test_an_open_critical_disables_approve_and_shows_its_blockers` (mutation `mut-p5-approve`) |
| L41 | an "every element" test asserts presence over NON-EMPTY data | `test_ui_tab3_story.py::test_the_open_gate_shows_every_element_of_the_story_lock_screen` (`_assert_every_finding_is_on_the_page` over findings that exist) |
| L42 | the pure assembly is tested over several valid shapes, never the canonical alone | `test_v3_story_forms_pure.py::test_each_field_becomes_one_note_with_its_own_unit`, `::test_a_tier_select_becomes_a_note_whose_body_is_the_bare_tier`, `::test_an_empty_or_whitespace_only_note_is_refused_not_dropped` |
| L43 | B6's wrappers add no severity and no message of their own | `test_v3_story_forms_pure.py::test_every_refusal_is_the_shell_s_own_error_with_its_fields`; `S/review/v3_story_ui.py::refusal_of` (`:323`) |
| L44 | an idempotency key is spent by the first POST that names it | `test_ui_story_forms.py::test_a_replayed_post_shows_the_same_page_and_writes_nothing` |
| S1 | every selector a B6 script or rule reads is present, with its value, on the real template through the real route | `test_ui_story_shell.py::test_every_selector_the_poll_reads_is_on_each_tab_page`; and by behaviour — the poll never said "Live update failed" over the real page |
| S2 | `applyTab` still covers every header element; a body's staleness is DECLARED, never implied fresh | `test_ui_story_shell.py::test_the_served_poll_compares_the_rendered_state_and_never_reloads_by_itself`; `::test_the_served_poll_declares_a_stale_body_and_never_reloads_or_touches_it` — four mutations red |
| S3 | every page's poll endpoint names the season (and episode) it rendered | `test_ui_story_shell.py::test_each_tab_pages_poll_endpoint_names_the_season_it_rendered` |
| S4 | tabs 5–9's links untouched | `test_ui_shell.py::test_disabled_tab_links_keep_the_selected_episode` — green, UNEDITED; `test_ui_story_shell.py::test_later_tabs_link_exactly_as_before` |
| S5 | tabs 1–3 get only their own stage | `X/unit/review/test_v3_tab_vector.py::test_a_finished_proposal_round_paints_nothing_on_tabs_2_and_3` (and the three denominator cases) |
| S6 | a blocked tab names the unit and carries an action for each kind it can act on | `test_ui_tab1_script.py::test_blocked_shows_each_kind_with_its_action`; `test_ui_tab2_bible.py::test_blocked_offers_the_retry_and_no_resume`; `test_ui_tab3_story.py::test_a_failed_member_shows_blocked_with_the_retry` |
| S7 | B6 adds no action that dispatches or resumes work | `test_ui_tab2_bible.py::test_blocked_offers_the_retry_and_no_resume` |
| S8 | B6 adds no contract: its models live outside `S/contracts/` | the gates (146 / 118 / 190); `test_b6_end_to_end.py::test_no_v1_route_handler_or_template_file_changed` (nothing under `contracts/`) |
| N1 | the router is appended in `build_routers` only; `serve.py` unedited | `test_serve_entries.py::test_the_staging_apps_route_set_is_exactly_b2s`; `test_each_app_serves_every_b6_route`; `test_no_v1_route_handler_or_template_file_changed` |
| N2 | no operator input is dropped silently | `test_ui_story_forms.py::test_every_typed_note_reaches_its_units_prompt`, `::test_a_refused_post_keeps_what_was_typed`, `::test_a_hint_typed_at_intake_reaches_the_intake_record`; `test_v3_story_forms_pure.py::test_an_empty_or_whitespace_only_note_is_refused_not_dropped`; `test_ui_story_shell.py::test_the_served_poll_declares_a_stale_body_and_never_reloads_or_touches_it` |
| N3 | forms are idempotent on a double submit | `test_ui_story_forms.py::test_a_double_submitted_approve_writes_once` (both gates), `::test_a_double_submitted_submit_creates_one_season`, `::test_a_double_submitted_revise_enqueues_one_round`, `::test_a_double_submitted_reopen_opens_one_activation` — mutation `p6-key` |
| N4 | a disabled action is disabled server-side too | `test_ui_tab1_script.py::test_a_forged_mode_a_post_is_refused_before_any_write`; `test_ui_tab3_story.py::test_a_forged_approve_at_an_open_critical_is_refused`; `test_ui_story_forms.py::test_a_forged_revise_with_no_note_is_refused`, `::test_a_forged_tier_is_refused_by_the_service_and_shown`, `::test_a_forged_mode_a_post_is_refused_before_any_write` |
| N5 | at most one primary action per tab, in the vector and in each template | `test_b6_end_to_end.py::test_each_tab_page_has_exactly_one_primary_action` (19 pages, 19 states); `test_ui_tab2_bible.py::test_tab_2s_next_only_navigates` |

## Design-note edits

Every place the build pinned something the note left open, each ruling-dependent default, and every anchor fixed in the note —
`B6-design-note.md` (the main checkout's `v3-workflow/`, not committed), §17 carries the same list per version:

- **v0.1** (P0): the note as written before any code.
- **v0.1.1** (before P0.5): §10 — B5-3's fix is one optional `accepted` reader wired at BOTH callers; the control whose driver P0.5
  changed; the base fact **F-1**.
- **v0.1.2** (before P1): §3 — `StoryV3Store.read` as built (a model-invalid payload is pydantic's `ValidationError`; B6's pages catch
  both); §3.1 where P0.5's code landed; §13.
- **v0.1.3** (before P2): §4.3 — the header link of tabs 1–3 is the tab's own page WHATEVER the action's route (the first draft
  followed a done Bible tab's `Next` to Tab 3's page; the shell test caught it); §13 — A5's Costs page 404s without a budget account.
- **v0.1.4** (before P3): §3 — two thin reads (`wait_subjects`, `last_concept_decision`); §5 — the `basis` rendered in the tab's own
  body; ONE idempotency key per FORM (the brief's fact 20 says "once per page render", which would make one key for several commands);
  the retry time in UTC to the minute; §5.0a Tab 1's body state; §5.2 the intake page extends V1's `base.html` alone; §6.
- **v0.1.5** (before P4): §4.2 — a FAILED or CANCELLED bible job accepted nothing (found through the real handler: the bar stood at
  2 of 2 on a blocked tab); §5 — the in-flight reading of an open operation of a live job (F-1's handling); §5.0b; §3.
- **v0.1.6** (before P5): §5.1 — Tab 3 as built, how a disabled Approve renders, a handlerless or serviceless composition, the
  production app at that package; §3 — `last_gate_decision`.
- **v0.1.7** (before P6): §7 — the field grammar and its names; what the assembly refuses by name and what is left to the service's own
  message; a refused POST answers the page at the error's own status, read again over the current records; the tier selects offered;
  "Revise these too" and its default sentence; the keys per form; the intake's two hint lists.
- **v0.1.8** (before P6's commit): §7 — what a tab reads while a Revise round runs (the members are enqueued one at a time: the bar
  reads N−1, never N−k); the status of a tokenless or doubled POST.
- **v0.1.9** (before P7): §8 — the production story service AS BUILT (as §8 pinned it at P0) and the finding the wiring makes reachable
  (the production retry bindings — NEEDS RULING); §5.1 — the production app as of P7, the two Tab 3 states P7 proves; §13 — P7's file
  as built, the V1 sweep, the stale view proved by behaviour; §15.
- **v0.1.10** (the fix round, 1 Dec 2026): §5 — a call in flight is not a wait (the liveness condition in A5's `_wait_rows`) and a
  model-invalid intake is every story tab's error block; §7 — rules 10–12 ("Revise these too" refused for a valid episode; a LOCK
  form's proposals are its activation's round; a refused POST whose gate is gone keeps the draft); §8 — a SEASON_CONCEPT decision
  works without the story service, B2's prompts and the five bindings in the production composition, and the worker's missing story
  handlers as the open half of finding 1; §10 — F-1 resolved; §14 — the `_wait_rows` row and the `production.py` additions; §15.

**The defaults this brief names, and their status:** NR-1 — RULED, the default built. NR-2 — RULED, option (A) built. The §10 route
names — the brief's default (`/ui/v3/seasons/{id}/script`, `/bible`, `/episode-builder`, `/ui/v3/seasons/new`): a pending item. The
denominators — fact 13's defaults, with the mechanism the note pins (§4.2). The header link — the brief's default (own page in every
state). One idempotency key per form — the note overrules "once per page render" with the reason (v0.1.4).

## Hand-off seam points for C1

How a tab page, a form wrapper and a tab-table row are added — C's tab 4 follows the same shape. Lines are at `79e43c3`;
`S/` = `microdrama/src/microdrama/`, `X/` = `microdrama/tests/`.

**A tab page** (three lines of handler; the body is a function of A5's status):
1. In `S/review/v3_story_ui.py::build_v3_story_ui_router` (`:396`) add `@router.get("/ui/v3/seasons/{season_id}/<page>")`
   (`response_class=HTMLResponse`) whose handler is exactly `require_human_owner(principal)` →
   `view = projection.season_view(principal, season_id)` (the owner probe, the workflow check, the status rule, the waits) →
   `return _html(_<tab>_body(request, season_id, view, …))` — the shape of `script_page` (`:546-555`). The router is already
   mounted once in `S/api/compose.py::build_routers` (`:303`) before the UI router: **add no second mount.**
2. A `<tab>_state(tab, …)` function picks the body state FROM `tab.status` and the tab's own records, never against it
   (`script_state :184`, `bible_state :232`, `story_state :273`); the body builder (`_script_body :484`, `_bible_body :559`,
   `_story_body :611`) reads the tab's records on the display read, catches `(MicrodramaError, ValidationError)` into the shell's error
   block, and passes `**wait_rows(projection.db, view)` (`:140` — A5's own waits, split quota/blocked, each with its ONE action).
3. The template extends `v3_base.html` and opens with `tabui.tab_body(tab, key, page)` (`_v3_tab_macros.html:9` — the `data-rendered-*`
   the poll compares) and carries exactly ONE `data-primary-action`: the gate panel's heading (`v3_script.html:88`,
   `_v3_story_parts.html:237`), a `Next` link (`v3_bible.html:184`), or `tabui.disabled_next(tab)` (`_v3_tab_macros.html:21`). The wait
   panels are `_v3_story_waits.html::quota_panel` (`:7`) and `blocked_panel` (`:34`).
4. Tests: a new `X/integration/v3/test_ui_tab<N>_<page>.py` over the real staging app as the season's own owner
   (`b6_support.staging_client`, `get`, `forms`, `find_form`, `post`, `statuses`, `body_state`, `primary_actions`); add the page to
   `b6_support._TAB_PAGE` (`:30`) and to `TAB_PAGE`/`_pages()` in `X/integration/v3/test_ui_story_shell.py` (the selector and endpoint
   walks); the route to `B2_HEAD_ROUTES` (`X/unit/api/test_serve_entries.py`, `:310` onward) with the count (`:408`), to the literal in
   `X/integration/v3/test_b4_end_to_end.py:169` and `test_b5_end_to_end.py:214`, and to `_b6_routes()` / `NEW_FILES` /
   `B_T12_CLAUSES` in `X/integration/v3/test_b6_end_to_end.py`. A page's red on the base is its route's `404`.

**A form wrapper** (a thin wrapper over a service that already exists): `@router.post(...)` in the same builder (`:727`, `:750`,
`:795`) — `require_human_owner` → `projection.season_view` (BEFORE a field's meaning is read) → the typed command
(`V3DecisionCommand.model_validate`, as A1's own form does) → the existing service call → `_redirect(tab_route(season_id, gate))`
(`:307`); a refusal → `_refused(request, season_id, principal, gate, exc, values)` (`:700`), which re-renders the tab over the records
as they stand now with `refusal_of(exc)` (`:323` — the error's own status, code and message; B6 adds none of its own) AND the submitted
values. The field → note → target assembly is a pure function in `S/review/v3_story_forms.py`, refused by name before anything reaches
a service; a target is never taken from the form. Every form carries `csrf_token` and a page-minted `idempotency_key`
(`review/forms.py::new_idempotency_key`), ONE per form. `S/review/v3_api.py` (A1's and B2's routes), `S/core/` and `S/contracts/` are
not edited: a form endpoint that carries something A1's form cannot is a new route here — or a ruling.

**A tab-table row** (`S/review/v3_progress.py` — the listed rows only): `_TAB_STAGE_JOBS` (`:176`; a tab's job types beside A5's V1/V2
types); the story denominators come from `S/review/v3_story_progress.py::story_progress` through `_story_progress` (`:598`, called at
`:595` only where a V3 story intake stands) — `_STORY_TABS`/`_STORY_PAGE` (`:205-206`); the unavailable marker (`:712`) and
`_primary_action`'s story rule (`:757`) key on `_STORY_TABS`; `_waiting_items`'s `decide_route` (`:654`) names the tab page for its
gate. **Not edited, and C must not edit them either:** the rule order (byte for byte A5's —
`test_no_v1_route_handler_or_template_file_changed` pins it), `_TAB_DONE_AT`, `_TAB_LABELS`, `_TAB_GATE`, `_TRACK_OF_TAB`, every
episode-tab path. `TabProgress` is a registered contract: add no field (`basis` states a denominator in words).

**The header link rule:** `v3_base.html:26` (the Jinja map `{'1': 'script', '2': 'bible', '3': 'episode-builder'}`) and
`_POLL_JS.applyTab` (`S/review/v3_ui.py:112-116`, with `STORY_TABS`/`STORY_PAGES` `:59-60`) — a story tab links to its OWN page in every
state; tabs 4–10 and Launch keep A5's rule (the enabled action's route, else Home `?tab=N` with the selected episode — S4's pin
`test_ui_shell.py::test_disabled_tab_links_keep_the_selected_episode` must stay green unedited). Giving tab 4 its own page in every state
means editing BOTH places alike (each a listed row) and adding the tab to the stale-view comparison (it reads `data-rendered-tab` — any
page opened with `tab_body` is compared; `checkStale` `:187`). The behavioural proof is
`X/integration/v3/test_ui_story_shell.py::test_the_served_poll_declares_a_stale_body_and_never_reloads_or_touches_it` + `b6_poll_harness.js`
(the harness reads `tag`, `.class`, `[attr]`, `[attr="value"]`, `#id` and a tag with a class/attribute — extend `matches` if a new page
needs more).

**The route-set pins:** the staging route set is EXACTLY `B2_HEAD_ROUTES` — **61 routes, 30 carrying `/v3`** — asserted three times
(`X/unit/api/test_serve_entries.py::test_the_staging_apps_route_set_is_exactly_b2s`, `:408`; `X/integration/v3/test_b4_end_to_end.py:169`;
`test_b5_end_to_end.py:214`): a package that adds a route moves the set and the count in the same commit. An app registers path
TEMPLATES: look a route up by template, never by a season's concrete path. A literal segment (`/ui/v3/seasons/new`) must be registered
BEFORE Home's `{season_id}` parameter or it answers `422 uuid_parsing`.

**The three apps:** a new composition row goes where the service is composed once — `S/pipeline/production.py:373`, `:402`, `:564` is
NR-2's shape (a world field built beside `v3_decision`, one row of `services`); `S/api/serve.py` is never edited (`_build_app` already
calls `build_components`). A service a page may lack is taken as `None` and the page says so (`story_available`).
`test_each_app_serves_every_b6_route` builds each app the way its own entry point does.

**Costs to plan around:** a lockable 24-episode scope is ~30 s; B6's integration files are slow (`test_ui_story_forms.py` ~8.5 min,
`test_b6_end_to_end.py` ~8.5 min, `test_ui_tab3_story.py` ~6 min); read-only cases share a module-scoped scope, a case that writes takes
its own; the OB-3 oracle is autouse in each file over every database a case used.

## Shared-registry edits

Against the base `4650248` at `79e43c3` — `microdrama/src`: 23 files, +3,569 / −57.

| File | The edit |
|---|---|
| `S/api/compose.py` (M) | the import (`:48`) and ONE `routers.append(build_v3_story_ui_router(...))` in `build_routers` (`:303`), before the UI router |
| `S/pipeline/production.py` (M) | NR-2 (A): the import (`:45`), the field `story_v3` (`:373`), its construction (`:564`), one row of `services` (`:402`) — +22 lines |
| `S/review/v3_progress.py` (M) | the listed rows: `_TAB_STAGE_JOBS` rows "1"–"3" (the story types beside the V1/V2 types, `:176-190`); the story denominators (`_progress_by_stage`'s story branch `:595`, `_story_progress` `:598`, `_STORY_TABS`/`_STORY_PAGE` `:205-206`); `unavailable_reason` `None` for tabs 1–3 (`:712`); `_primary_action`'s label and route for tabs 1–3 (`:757`); `_waiting_items`'s `decide_route` for the two gates (`:654`). Not edited: the rule order, `_TAB_DONE_AT`, `_TAB_LABELS`, `_TAB_GATE`, `_TRACK_OF_TAB`, every episode-tab path — pinned byte for byte |
| `S/review/v3_ui.py` (M) | `_POLL_JS` and the comment block above it alone (`:36-235`): the tab link rule for tabs 1–3 (`STORY_TABS`, `STORY_PAGES`, `applyTab`) and `checkStale`. No handler change |
| `S/review/templates/v3_base.html` (M) | line 26 alone — the tab link rule |
| `S/review/templates/v3_home.html` (M) | line 14 alone — the "New season" link in the empty state |
| **New:** `S/review/v3_story_views.py`, `v3_story_progress.py`, `v3_story_ui.py`, `v3_story_forms.py`; the templates `_v3_tab_macros.html`, `_v3_story_waits.html`, `_v3_story_parts.html`, `v3_intake.html`, `v3_script.html`, `v3_bible.html`, `v3_story.html` | B6's own — eleven files, exactly the set `test_no_v1_route_handler_or_template_file_changed` pins |
| **P0.5's sites:** `S/story_v3/plan_episode.py`, `propose.py`, `bible_revision.py`, `season_rules.py`, `season_critic.py`, `season_join.py` (M) | the smallest diff that meets each check's sentence (the P0.5 table). `episode_critic.py` is NOT among them: item 2's fix landed in the repair loop (`plan_episode.py::_translation_only`), the deterministic rule did not change |
| **Expected untouched, and untouched:** | `S/review/v3_api.py`, `S/review/api.py`, `S/review/render.py`, `S/review/intake.py` and V1's nine templates (byte for byte), `S/core/`, `S/contracts/`, `S/llm/`, `S/workers/`, the prompt modules, every applied migration, `LOCK-ORDER.md` |

Shared TEST files (additions beside existing cases — no deletion, skip or weakened assertion):
`X/unit/api/test_serve_entries.py` (`B2_HEAD_ROUTES` + seven routes, the count 30, the docstring); `X/integration/v3/test_b4_end_to_end.py`
and `test_b5_end_to_end.py` (the literal count 23 → 30, their docstrings); `X/unit/review/test_v3_tab_vector.py` (the listed flips:
`test_matrix`'s F assertion and `test_every_later_tab_carries_the_unavailable_marker_in_phase_a` narrow to tabs 4–10 and Launch; the open
gate's route pin; the story rows beside A5's cases); `X/integration/v3/test_a5_at7.py::test_at7_7_unavailable_phases_show_their_reason` — fact 12's
own flip: tabs 1–3 no longer carry the "ships with phase B" marker, so the loop loses `phase B` and the count reads 8 (it was `11`);
`X/integration/v3/test_story_v3_plan_episode.py` (P0.5's one control whose driver changed — its assertions are byte-identical).
Green UNEDITED: `test_ui_shell.py` (both named pins), `test_ui_progress_endpoint.py`, `test_ui_recovery.py`, `test_ui_costs.py`,
`test_ui_amendments.py` and the rest of `test_a5_at7.py` (the `decide_route` flip the brief expected in A5's other suites did not
arise: their pins stayed green).

**No `LOCK-ORDER.md` edit:** B6 opens no transaction that is not `readonly=True`; every write is the existing service's own. No tracer
registry entry.

## Anchor drift (Step 0 at the base) and the twenty-eight facts

**Anchor drift** (174 anchors swept by a scripted line check at `4650248` — design note §0.2; recorded, not "fixed"):

| Anchors as the brief writes them | At the base | Why |
|---|---|---|
| `story_lock_view.py` `TierUnit :88`, `EpisodeView :145`, `RoundView :223`, `StoryLockView :238`, `_partial_view :616`, `build_story_lock_view :687` | +2 each (`:90`, `:147`, `:225`, `:240`, `:624`, `:695`) | B5's fix round, finding 8 (the view reads the persisted binding) |
| `b5_support.py` `lockable_scope :1037`, `require_decidable :1112`, `open_activation :1141`, `decision :1154`, `note :1317` … `revise :1362` | +126 (`:1163`, `:1238`, `:1267`, `:1280`, `:1443` … `:1488`) | B5's fix round added `seeded_scope` above them |
| `v3_ui.py` the amendment impact's `new_idempotency_key :662` | `:681` (`:662` is its import line) | the brief's line check read the import |
| `v3_progress.py` `unavailable :663-666` | the assignment `:663-666`; the `TabVector` kwarg `:679` | both true |
| `compose.py` the decision router `:277-283`, the story router `:291-297`, the UI router `:298-309` | the calls at `:279`, `:293`, `:300` — inside the ranges | no drift |

A5's UI modules were proved unchanged at the base — the log of
`git log 73cd50e..HEAD -- review/v3_ui.py review/v3_progress.py review/templates/` prints nothing. B5's check anchors are the check's own, at the head it checked. The migration tail at the base: `0081`–`0084` (`0084_v3_lock_approval_provenance.sql` last) — **B6 adds none.**

**The twenty-eight facts** — each handled as the brief requires (design note §11 has the full table):

| # | Handling | # | Handling |
|---|---|---|---|
| 1 | the router appended in `build_routers` once; a test drives each app | 15 | Tab 2 renders no gate control; its one action is the `Next` link |
| 2 | NR-2 (A) ruled and built; a serviceless composition still degrades visibly | 16 | `StoryLockView` rendered as it stands; no second read model |
| 3 | the brief's default route names; a pending item | 17 | the blocked state from A5's waits, never from `round.state`; a thin read names the job |
| 4 | the router before the UI router; `/ui/v3/seasons/new` proved | 18 | `season_view` first; the body renders FOR the status |
| 5 | P3/P5 posted to A1's form as it is; P6's endpoint carries targets | 19 | the failed job's `detail`; no report that does not exist |
| 6 | B2's form until P6; then always a page-minted key | 20 | a key minted once per page render, one per FORM |
| 7 | every B6 form carries a page-minted key | 21 | a refusal re-renders the error AND the submitted values |
| 8 | the Retry form per `BLOCKED_FAILED` wait, a Recovery link per `BLOCKED_RECONCILE` | 22 | each package moved the set and the three counts in its commit: 56/25 → 61/30 |
| 9 | `page_principal` everywhere; `csrf_token` in every form; a tokenless POST is 403 before any write | 23 | the state tests drive `serve._build_app(world)`; P7 all three apps |
| 10 | no `safe`, no inline script, no `onclick`; a markup test per tab | 24 | the season's own owner in every case; the foreign owner its own case |
| 11 | tabs 1–3 → their own page in every state; tabs 4–10 and Launch unchanged | 25 | nothing left behind; no scope shared between a read and a writing case; the sweep runs the whole of `tests/integration/v3` |
| 12 | tabs 1–3's marker `None`; the listed pins narrowed, never weakened | 26 | the tests use the supports' enqueue order; the denominators the durable position |
| 13 | the three story denominators (the table above); `TabProgress` gains no field | 27 | the select offers the other tiers only; B5 refuses a forged one and the tab shows it |
| 14 | label and route only, tabs 1–3 | 28 | followed; proved the way A5 proves them — and the poll by behaviour |

## Deviations

1. **P0.5:** one control's driver changed — `test_story_v3_plan_episode.py::test_a_whitespace_only_line_from_the_translator_is_repaired_never_persisted`
   scripted the very call the requirement removes; its assertions are byte-identical. B5-2 (the prop demand's `state_key` + holders) is
   **NOT built — NEEDS RULING** (a field on B1's contract and a regenerated schema; B6 may not touch `S/contracts/`). Item 2's fix sits in
   the repair loop (`plan_episode.py`), not `episode_critic.py`: the default site was "where the fix is expected", the requirement is the
   check's sentence.
2. **Route names:** §10's are the spec's; every page lives under `/ui/v3/` in A5's shell — the brief's default names, a pending item.
3. **P2:** the two page-walking cases are parametrized over the V3 pages and grew one page per package (each commit green); A5's Costs
   page 404s for a season without a budget account (a finding) and is not walked. One idempotency key per FORM, not per page render
   (v0.1.4, with the reason).
4. **P4:** a FAILED or CANCELLED bible job accepted nothing — found through the real handler (the bar stood at 2 of 2 on a blocked tab);
   one new unit case, red on the base. The in-flight reading of an open operation of a LIVE job (F-1): the header's ⚠ stays (A5's rule
   order is not B6's to change); the body says a call is in flight and offers nothing.
5. **P5:** during a repair or Revise round the bar reads N−1 of N, not N/N — by fact 13 (a pack is accepted when its LATEST attempt
   SUCCEEDED); the case pins 23/24 with its basis. The production case the brief named for P5 was rewritten in P7 over the wired app (the
   brief says so).
6. **P6:** eight test-driver corrections, no assertion weakened (the P6 section); five heavy suites (`test_v3_story_lock_decisions`,
   `test_v3_tier_revalidation`, `test_v3_revise_round`, `test_v3_reopen_gate`, `test_ui_recovery`, and B4's/B5's end-to-end files whole)
   were not re-run at the package — P6 changes no service, handler or record they read; the end-of-build sweep runs them.
7. **P7:** the clause case is a parametrized map proof, not a re-run of every state; "no scripting" is one scripted provider answer; the
   git-read guard holds in the checkout and cannot run on a `git archive` export; the V1 pages checked are the three the offline staging
   app renders (a V1 season's own pages need a V1 season); the Node-dependent poll case fails, never skips, where Node is absent.
8. **Tests the brief named and the build renamed or split:** none dropped. Added beside them: `test_a_replayed_post_shows_the_same_page_and_writes_nothing`
   (P6), `test_tab_3_refuses_a_foreign_owner_and_redirects_no_session` and the Tab 2 file's owner/markup/tamper cases, five more pure
   cases (P6), `test_an_in_flight_call_is_named_as_work_running_never_as_a_failure` (P4), `test_tab_3_shows_a_quota_wait_with_its_retry_at`
   and `test_tab_3_renders_the_error_block_for_a_refused_read` (P7), the behavioural poll case (P7).

## Findings

What B6 needs from the spec, the notes or B1's–B5's builds that they lack (each recorded, none fixed beyond P0.5's):

1. **The production retry bindings — CLOSED by the fix round (`bind_*_replacement` bound in `build_production_world`).** With
   NR-2 (A) the story lane is reachable in the production app, and
   `S/pipeline/production.py` bound no `bind_{bible,profile,plan,critic}_replacement` before the fix round (they are called in `S/pipeline/world.py:685-694`
   and `S/api/compose.py:161-167` only): a Retry there is the GENERIC one, which by `bind_plan_replacement`'s own docstring "would
   re-enqueue the failed generation's identity". B2–B5's gap. The fix is composition only — the four calls in `build_production_world` —
   but four rows outside the one the ruling names. **The fix round's review added the open half (finding 1):** the composition's
   WORKER declares no story handler, so a production-only deployment never claims the job its app's intake queues — a live story
   lane is phase G's (NEEDS RULING; "Fix round 1").
2. **B5-2, the prop demand's `state_key` + holders (NEEDS RULING; P0.5's one unbuilt finding).** A field on B1's `LogicalDemandV3`
   and a regenerated schema; `S/contracts/` is closed to B6. Its red test is on `wip/b5-fix1-red` (`975cc8d`).
3. **F-1 — CLOSED by the fix round (a liveness condition in A5's `_wait_rows`).** A5's `track_waits` view projects an open provider operation of a LIVE job as
   `BLOCKED_RECONCILE` — the header shows ⚠ while a model call is merely in flight. The fix is a `CREATE OR REPLACE VIEW`, a migration,
   or a liveness condition in A5's `_wait_rows` (not a listed row). B6's body says "in flight" and offers nothing.
4. **A5's Costs page 404s** (`NOT_FOUND`, "season has no setup budget account") for a season without a budget account — A5's route and
   rule. Tab 3 shows step 4's two numbers as `NOT_AVAILABLE` (C's).
5. **B5's pending item 26:** a round blocked on a FAILED or CANCELLED member reads `idle` on the read model — B6 takes the blocked state
   from A5's waits, never from `round.state`. **B5's finding 2:** a job CANCELLED for stale content has no Retry — the tab says so in
   words. **B5's finding 15:** the offline lane's mock plans no scene prop, so prop continuity on Tab 3 is not exercised with a real prop
   by B6's cases either. **B5's pending item 6:** the read model is not a generated contract (B6's view models are pydantic models
   outside `S/contracts/`, the same precedent).
6. **`StoryV3Store.read`** raises pydantic's `ValidationError` for a model-invalid payload, not the promised `Conflict` — B6's pages and
   endpoints catch both (v0.1.2).
7. **B2's `v3_api.py:239`** (manual JSON coercion in a route) stays a card: B6 does not edit `v3_api.py`; its own commands are built
   through the typed models.
8. **The denominators during a Revise round:** the members are enqueued one at a time (B5's chain), so the bar reads N−1 of N however
   many episodes are noted, until the last re-planned pack stands. By fact 13 as the note pins it; if the spec wants N−k, that is a
   change to the note's §4.2, not to a template.
9. **Host facts for the next build:** a lockable 24-episode scope is ~30 s; the OB-3 oracle is autouse per file; a test that reads a page
   between a job's submission and its settlement meets F-1 (blocked, "in flight"), not `running` — read the tab BEFORE the member's call
   is in flight; httpx takes a list as raw content (a doubled form name is urlencoded by hand); an app registers path TEMPLATES.

## Pending-ruling items

| Item | What is asked | Where it stops something |
|---|---|---|
| **The §10 route names** | confirm the defaults `/ui/v3/seasons/{id}/script`, `/bible`, `/episode-builder` and `/ui/v3/seasons/new`, or re-pin them in the note with a reason | nothing (the brief's default; C's tab 4 takes its name from the same ruling) |
| ~~F-1~~ — closed by the fix round (the liveness condition in A5's `_wait_rows`) | — | — |
| ~~The production retry bindings~~ — closed by the fix round | — | — |
| **The production worker's story handlers** (the review's finding 1, worker half) | (a) phase G composes the live story lane in the production worker (its G-T2 test seam, a live comparator corpus); or (b) until then the production app refuses an intake it cannot run (that reverses NR-2 (A)'s intake half and one assertion of `test_each_app_serves_every_b6_route[production]`: the orchestrator's call) | a production-only deployment: the job its app's intake queues is never claimed (the shipped staging stack is not affected) |
| **B5-2 / the review's finding 10** — the prop demand's states and holders | a field on B1's `LogicalDemandV3` (`prop_states`, each state with its own usage and holder) and a regenerated schema | P0.5's seventh finding; its red test is written (`wip/b5-fix1-red`, `975cc8d`) |

None is on a money, safety or data-loss path; none stops a package. B-T12's every clause is met and mapped.


## The end-of-build sweep

Run once, at the end — 30 Nov 2026 17:35Z to 21:21Z — on the committed tree of `feat/b6-tabs` at **`79e43c3`** (every package
landed, the working tree clean). **No batch went red; none was re-run.**

**How it was cut and run.** `sweep_plan.py` planned the batches from per-test junit costs (this build's runs first, then B5's sweep of
the base tree), with B6's own slow files costed whole from this build's batches, in each suite's own order, with a coverage check before
the start (every one of the 392 test modules of the four suites listed exactly once; no duplicates). Each batch is one bounded unit under
`systemd-run --scope -p CPUQuota=45%` (`swrun.sh`, `timeout -s INT -k 60 560`), with its log and its junit
(`/tmp/claude-0/b6-work/xml/`); nine chains, one per background command, each started only after the previous one's unit was gone. Every
planned batch ran exactly once with rc 0 — **47 of 47**, cross-checked from `logs/SUMMARY.txt`'s `sw-` lines against the spec files and
the junit files; the slowest batch took 487 s of its 560 s limit. Not run, per the brief: `make check`, the pilots, and the other
integration directories (the chain's verify runs those).

| Suite | Batches | Tests (unique, each at its only run) | Red on the way | Slowest batch | Batch minutes |
|---|---|---|---|---|---|
| `tests/unit` (by directory) | 13 | **3,516 passed** | none | 487 s | 74 |
| `tests/integration/pipeline` | 3 | **53 passed** | none | 439 s | 13 |
| `tests/integration/v3` (the WHOLE directory, in file order) | 30 | **1,616 passed** | none | 480 s | 132 |
| `tests/contract` | 1 | **506 passed** | none | 331 s | 6 |
| **Everything** | **47** | **5,691 passed, 0 failed, 0 skipped** | **none** | 487 s | 225 |

(B5's sweep of the base tree: 5,528 over these four suites — 5,866 less persistence's 169 and the four other integration directories'
169. B6 adds 163 cases: 32 in `tests/unit`, 131 in `tests/integration/v3`.) The counts are each test's from the junit files; the raw
batch sums equal them, so nothing ran twice.

**What the sweep proves that no package's own run did** (fact 25): the whole of `tests/integration/v3` in file order — B6's files beside
B1's–B5's — is green. B6's tests leave nothing behind (no module-level registration, no schedule, no cached row; no scope shared between
a read case and a writing case), and nothing B6 changed under `S/story_v3/`, `S/review/`, `S/api/compose.py` or
`S/pipeline/production.py` breaks another package's pin — B2's–B5's suites and the two end-to-end files included.

## Final gates — the committed tree `79e43c3`, from its own lines

- `make lint` — "All checks passed!" and "823 files already formatted".
- `make contracts-check` — "contracts 2.19.0: 146 schemas, 118 valid and 190 invalid examples; OK".
- The migration tail: `0081`–`0084`, B5's `0084_v3_lock_approval_provenance.sql` last — **B6 adds none** (nothing under
  `microdrama/migrations` differs from the base; `test_no_v1_route_handler_or_template_file_changed` pins it).

**The commits** (`4650248..79e43c3`, eight; never amended):

| Package | Commit | What it proved |
|---|---|---|
| P0.5 | `21acb33` | six of seven carry-over findings fixed, red → green each; B5-2 NEEDS RULING |
| P1 | `46be276` | the read models of tabs 1 and 2, field for field against the sealed store |
| P2 | `8c9a72a` | tabs 1–3 in the shell: the three denominators, the link rule, the stale view |
| P3 | `bda1fb7` | Tab 1 and the intake page; the router mounted once, before the UI router |
| P4 | `3f981a1` | Tab 2: no gate, no form, `Next` a link |
| P5 | `d1dab22` | Tab 3: the STORY LOCK screen over B5's read model; a disabled Approve with its blockers |
| P6 | `49d972e` | the three form endpoints; a target never taken from the form; nothing typed is dropped |
| P7 | `79e43c3` | the three apps (production wired); the whole path on one season; the V1 sweep; the stale view by behaviour |

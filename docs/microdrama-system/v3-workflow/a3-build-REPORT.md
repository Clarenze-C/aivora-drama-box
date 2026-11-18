# A3 build report — revision fence, cancellation, stale quarantine, per-queue workers

A3: ALL PACKAGES DONE

Build: GLM, started 18 Nov 2026. Base `7d580fc` on `feat/a0d-gateway` (worktree
`/root/AIVORA/drama-box/.scratch/a0d-gateway`). Design: `A3-design-note.md` v1.3 (APPROVED,
`codex-a3-r5.md`), under `LOCK-ORDER.md` v1.3 (which wins over the note's §7 where they differ).
This is a money/safety path: correctness beats speed.

## Status

| Package | Scope | Status | Commit |
|---|---|---|---|
| P0 | Migration 0035, `stale_artifacts`, fence-input CHECK, contract rows | DONE | `65b4120` |
| P1 | The fence (§3): helper, call sites, scopes, quarantine | DONE | `1764e19` |
| P2 | Cancellation (§4): `cancel_in`, sweep, `ScopeCancelled`, §4.1 recovery | DONE | `713d777` |
| P3 | Commands (§6/§6.1): `cancel_season`, `cancel_episode`, `rewind_for_amendment` | DONE | `df7985d` |
| P4 | Lock audit (§7): V3 paid begin/rearm order + seven competing tests | DONE | `8f6a493` |
| P5 | Per-queue workers (§5): `--queues`/`--name`, name lock, incarnation fence | DONE | `b727387` |
| P6 | A-T18 paid-unit recovery + D-7 render forecast gate; V1 unchanged proof | DONE | `86f6e2e` |

## Resume here

A3: ALL PACKAGES DONE — every package committed on `feat/a0d-gateway` (P6 at `86f6e2e`).
Final sweeps at that head: v3 integration 293 passed (all §7 races green in the same run),
`test_runtime_lanes.py` 11/11 (A-T8 + D-7), `test_paid_unit_recovery.py` 6/6 (A-T18),
`test_lock_order.py` 30/30, `test_fence.py` 38/38, contract 477, unit workers/api/testing 219,
core/pipeline 555, `make lint` clean. The orchestrator's gate (`make check` + `make pilot`) and
the Codex review (A-T8, A-T12a, A-T16's A3 part, A-T18, the §3.2 split, the enforcing tracer)
run next. The one design-level deviation for the review's attention:
`WorkerDeployment.v3_job_types` (see Deviations). One leftover: the neutralized scratch stub
`microdrama/tests/integration/v3/test_zz_probe.py` is untracked and safe to delete.

## Red / green lines (exact node ids)

### P6 (A-T18 + D-7)

- RED `tests/integration/v3/test_paid_unit_recovery.py` (before the machinery existed):
  `psycopg.errors.CheckViolation: v3 budget records exist only for v3 seasons` (the first
  seeding attempt used a v1-workflow season — impossible against the 0032/0033 budget guards;
  this red is what forced the `v3_job_types` deviation below), then
  `SchemaInvalid: a tracked job's payload carries its expected_content_revision fence` (the
  paid unit's payload became `V3ScopedStepInput`), then construction reds fixed in-package:
  `aggregate_type` pattern mismatch ('fake-generation' → 'fake_generation'),
  `production accounting requires the locked episode_production envelope` (the seed lacked the
  envelope row), `receipt step does not match its reservation` (the receipt now carries the
  hold's step, N2-8), `receipt replayed with different content` (the receipt is now
  deterministic per token — an idempotent canonical receipt), the collect classified
  `current` with `installed=False` on the happy path (the handler pre-recorded SUCCEEDED and
  the collector rightly replayed; the COLLECTOR records the result now, and boundary 3's crash
  moved INSIDE the settle callback — after the collector's commit, before the money),
  `NEEDS_RECONCILIATION != QUEUED` at `_force_requeue` (the frozen rule: an in-flight
  operation quarantines the expired job — boundaries 1/2 recover through the operator's
  RESUME, boundaries 3/4 through a real replacement child), and the §4.1 cancel case first
  drove the collector (classification `current`) instead of `settle_cancelled_operations`.
- GREEN all 6 A-T18 node ids in `tests/integration/v3/test_paid_unit_recovery.py`:
  `test_at18_boundary1_zero_submits_recovery_admits_exactly_one` (real `os._exit(1)` after the
  begin commit; journal proves ZERO submits; RESUME recovery reconciles the durable
  PENDING_SUBMIT against the provider's not-found evidence, then exactly ONE submit; money
  settled),
  `test_at18_boundary2_sigkill_after_accept_never_resubmits` (SIGKILL from the parent between
  the journaled acceptance and `record_result(SUBMITTED)`; recovery adopts the evidence —
  still exactly one accepted submission),
  `test_at18_boundary3_result_recorded_settlement_rederived_once` (death inside settle, after
  the collector's result commit; the replacement CHILD (fresh claim) re-derives the
  settlement: exactly one charge),
  `test_at18_boundary4_collect_committed_replay_never_reinstalls` (death after the collect
  commit; the replacement child's replay collect never re-installs — one ACCEPTED asset — and
  the settlement stays exactly-once),
  `test_at18_unknown_without_external_id_stays_unknown_exposure_held` (an ambiguous submit the
  provider never journaled: op UNKNOWN without an external id, reservation ACTIVE, and the
  resumed run NEVER resubmits — the journal still has zero submits),
  `test_at18_cancel_plus_late_success_settles_through_41` (cancel_in mid-flight; the provider
  completes afterwards; `settle_cancelled_operations` adopts: job STAYS CANCELLED with
  `settled_after_cancel.states=['SUCCEEDED']`, one `stale_artifacts` row
  `reason='cancelled_operation_result'`, the exposure held ACTIVE until the post-commit money
  post, then SETTLED).
- GREEN the two D-7 node ids in `tests/integration/v3/test_runtime_lanes.py`:
  `test_at8_d7_forecast_gate_blocks_dispatch_above_the_effective_cap` (episode plan 10M over a
  1M season envelope: `BUDGET_DEFERRED`, the A2 §6 "raise the cap or cut scope" blocker in the
  report detail, `defer_reason='BUDGET'` (the waiting view's WAITING_BUDGET), the handler
  NEVER ran, and the gate re-evaluated on the next admission — call-counted, never cached) and
  `test_at8_d7_forecast_gate_admits_below_the_cap_and_production_registers_none` (below the
  cap: dispatched and executed; the composed production composition registers NO
  `dispatch_admission` and NO `v3_job_types` — A6 wires the real one).
- P6 regression sweeps: `tests/integration/v3/` 293 passed (all races green in the same run);
  `tests/unit/workers` + `tests/unit/api` + `tests/unit/testing_harness` 219 passed;
  `tests/unit/core` + `tests/unit/pipeline` 555 passed; `tests/contract/` 477 passed;
  `make lint` clean.

### P5

- RED `tests/integration/v3/test_runtime_lanes.py` (module-level):
  `ImportError: cannot import name 'worker_children' from 'microdrama.testing'` — the A-T8 file
  could not even collect before `workers/name_lock.py`, `testing/worker_children.py`, the CLI
  flags and the runtime seams existed (the in-process signal tests' arms existed from A0).
- RED (subprocess reds, observed while landing the children, each fixed in the same package):
  the children booted and died with `ValueError: the pipeline needs an object store root`
  (`Settings.from_env` carries no root — the child env now sets
  `MICRODRAMA_OBJECT_STORE_ROOT` per test); `psycopg.errors.SyntaxError: SET application_name
  = $1` (SET takes no parameters — `set_config('application_name', …)` now); the name-lock
  check died with `OID out of range` (`pg_locks.objid` is an OID: a 64-bit advisory key
  decomposes across classid/objid — both lock queries recompose
  `(classid::bigint << 32 | objid::bigint) = hashtextextended(…)`); and the sleep handler's
  finish died on `SchemaInvalid: floats are not allowed in stored JSON documents` (the handler
  result now carries `slept_ms` as an integer).
- GREEN all 9 A-T8 node ids in `tests/integration/v3/test_runtime_lanes.py`:
  `test_at8_isolation_two_processes_serve_their_own_queues` (a 60 s production handler cannot
  delay a due publication job; publication done in seconds; both lease identities carry
  `name#incarnation`),
  `test_at8_without_flags_serves_all_three_queues_as_today` (`--once` drains all three queues,
  report worker `staging-worker`, exit 0),
  `test_at8_unknown_queue_name_exits_2`,
  `test_at8_duplicate_name_refused_and_replacement_starts_after_death` (second process exit 2
  naming the name; after SIGKILL a same-name replacement starts, claims the queued work,
  exit 0),
  `test_at8_incarnation_fence_old_process_exits_and_never_finishes_under_the_replacement`
  (`pg_terminate_backend` on the dedicated lock connection mid-handler; the replacement
  acquires the name and finishes its own lease under a distinct incarnation; the old process
  exits 3 and its job is left RUNNING with no outcome — never finished under the replacement),
  `test_at8_concurrent_janitor_sweeps_are_idempotent` (two `--janitor-only` children, both
  exit 0, exactly one `job.queued` event),
  `test_at8_sigterm_lets_the_in_flight_handler_finish_cleanly` (SIGTERM mid-handler: the job
  completes normally, exit 0),
  `test_at8_signal_translations_match_a0_exactly` (LlmWait→WAITING_EXTERNAL+external_id,
  LlmDeferred→RETRY_WAIT+attempt refunded+`defer_reason` persisted, LlmBlocked→FAILED
  LLM_BLOCKED, LlmCancelled→FAILED CANCELLED, LlmNeedsReconciliation→NEEDS_RECONCILIATION+
  external_id),
  `test_at8_lease_lost_stops_without_finish_and_finish_is_refused_after` (LEASE_LOST report,
  job stays RUNNING outcome-null, finish refused after ownership loss).
- P5 regression sweeps: `tests/integration/v3/` 285 passed (all races green in the same run);
  targeted unit subsets for the touched surfaces — `tests/unit/workers` + `tests/unit/api`
  76 passed, `tests/unit/core` + `tests/unit/pipeline` 555 passed,
  `tests/unit/testing_harness` 143 passed; `tests/contract/` 477 passed; `make lint` clean
  after `ruff format` (the whole `tests/unit/` tree does not fit one 10-minute window under
  the CPU quota; the touched-subset sweep is the P5 evidence, the orchestrator's gate runs the
  full suite).

### P4

- GREEN (all 8 §7 race node ids in `tests/integration/v3/test_lock_order.py`, file 30/30
  including the 22 pre-existing A1/A2 races; conftest tracer enforce mode active for every
  pooled transaction, so each race re-proves LO-1):
  `test_a3_t1_enqueue_vs_amendment_both_orders` (§7.1: fence SHARE inside the enqueue
  transaction; amendment-committed order refuses `StaleContentRevision`, no job row),
  `test_a3_t2_collector_vs_amendment_both_orders` (§7.2/A-T12a core: N-writes stay at N behind
  the moved fence; nothing intermediate lands as current at N+1; reverse order quarantines with
  `stale_artifacts`, money normal, no install),
  `test_a3_t3_resolve_reconciliation_vs_amendment_both_orders` (§7.3: both orders deadlock-free;
  amendment-wins records `outcome.quarantined=true` + one `stale_artifacts` row),
  `test_a3_t4_cancel_in_vs_live_worker` (§7.4/N3-8: worker guard and finish both `Conflict`,
  stop-without-finish, operation untouched and still blocking `track_waits`),
  `test_a3_t5_claim_vs_amendment_and_cancel_both_orders` (§7.5/N3R3-4/N3-4: amendment-first →
  `STALE_CONTENT`/`SCOPE_CANCELLED` admission, never leased; admission-first → leases but the
  first fenced mutation raises and never writes; current leases in both orders),
  `test_a3_t6_begin_vs_begin_and_rearm_vs_rearm` (§7.6/N3-5/N3R3-2: LLM and paid one-writer
  proofs; exactly one INSERT/rearm, the loser replays the `client_token` row or refuses
  `InvalidTransition`),
  `test_a3_t7a_paid_begin_and_rearm_vs_release_both_interleavings` (§7.7(a)/N3R3-2: begin and
  rearm audited separately, each against a release's #7 chain in both orders; release never
  lost, ineligible never begins/rearms, refusals roll back whole),
  `test_a3_t7b_paid_rearm_vs_settlement_and_v1_shape` (§7.7(b)/N3R3-2: settle-vs-settle exactly
  one commits; the rearmed operation settles exactly-once against a concurrent settlement; the
  V1 `provider_ops.begin` #7→#6 shape asserted unchanged for a V1 caller).
- RED (t7a/t7b construction reds, exact failures observed before the fixes; t1–t6 were green on
  first run because they exercise the P1–P3-built paths, whose reds are recorded under
  P1/P2/P3): `test_a3_t7a…` failed first with `Conflict('budget hierarchy detached')` (the raw
  `_a3_paid_scaffold` account was parentless, category-less and counter-consistent only by
  luck — `budget.release` refused; fixed by parenting the account and creating the reservation
  through the real `world.budget.reserve`), then with the parked begin's
  `AssertionError("park 'INSERT INTO provider_operations' never released")` (the uncommitted
  operation INSERT pins the reservation row FOR KEY SHARE through the `reservation_id` FK, so
  the release blocked ~15 s at `lock_reservation` and the park expired; fixed by moving the
  park to before the INSERT — see Deviations). `test_a3_t7b…` failed with
  `assert 0 == 1` on `settle3_err`: the test wrongly expected the settlement of a rearmed
  (PENDING_SUBMIT) operation to refuse; `ALLOWED_MOVES` admits PENDING_SUBMIT → SUCCEEDED, so
  the settlement legally commits — fixed to assert the exactly-once outcome, and the
  settle-committed-then-rearm race was dropped as unconstructable (see Deviations).

### P3

- RED (resumed mid-package: tests written, implementation incomplete — exact failures observed
  before the fixes): `test_cancel_season_marks_tracks_sweeps_jobs_and_replays` (str-vs-UUID set
  compare, then `dict(rows)` misuse), `test_cancel_episode_scope_separation_and_sweep_enumeration`
  (claim-order assumption + `RUNNING` pollution), `test_rewind_episode_and_release_edges_plus_rejections`
  (`UnboundLocalError: cannot access local variable 'column'` — the episode branch never set it —
  then `StaleRevision` from a stale `expected_revision` in the test), `test_rewind_bumps_marked_scopes_and_fences_their_work`
  (season job swept although the season scope was not content-marked — the sweep followed the
  rewind scope instead of the closure marks, fixed to §6.1's "no content authority → no fence").
- GREEN all 8 new node ids in `tests/integration/v3/test_fence.py`:
  `test_cancel_season_marks_tracks_sweeps_jobs_and_replays`,
  `test_cancel_season_negatives` (service credential → `Unauthorized`, foreign owner → `NotFound`,
  revision mismatch → `StaleRevision`, no write on any negative; CSRF is the route layer, not the
  service — same split as A1/A2's command rows),
  `test_cancel_episode_scope_separation_and_sweep_enumeration` (NEEDS_RECONCILIATION never
  cancelled; season-track job untouched),
  `test_rewind_every_legal_edge_and_the_rejections`,
  `test_rewind_episode_and_release_edges_plus_rejections` (incl. `APPROVED` target, episode
  planning target, `PUBLISHED_VERIFIED` source — all `NotAvailable` before any write),
  `test_rewind_extension_chain_and_closed_extension`,
  `test_rewind_bumps_marked_scopes_and_fences_their_work` (bump-follows-marks + semantic replay),
  `test_rewind_refuses_noncoordinator_callers` (OQ-4: even the season's own human owner refused;
  malformed coordinator context `SchemaInvalid`; zero `track.rewound` events).
- P3 regression sweeps: `tests/integration/v3/` 268 passed; `tests/contract/` +
  `tests/unit/core` 932 passed; lint clean after `ruff format` (2 files).

### P2

- GREEN (committed `713d777`): the 8 A-T12a recovery rows in `tests/integration/v3/test_fence.py`
  (30 total at that commit):
  `test_cancel_in_joins_the_caller_transaction_and_revokes_the_lease`,
  `test_cancel_in_needs_reconciliation_jobs_are_never_cancelled`,
  `test_settle_cancelled_operations_paid_arm_stays_cancelled_with_evidence`,
  `test_settle_cancelled_operations_paid_pending_submit_uses_not_found_only`,
  `test_recovery_discovery_and_completion_predicate`,
  `test_recovery_rediscovery_after_crash_between_result_and_aftermath`,
  `test_settle_under_recovery_llm_arm_never_installs_or_rearms`,
  `test_adopt_confirmed_cancels_extends_to_v3_evidence_and_unknown`.
- RED evidence gap (see Deviations): the prior session was interrupted between P2's red run and
  the report update; the red lines were observed pre-implementation (module-level ImportError
  pattern: `settle_cancelled_operations`, `settle_under_recovery`, `v3_recovery` did not exist)
  but not captured in this report. Recorded here honestly rather than reconstructed.

### P1

- RED `tests/integration/v3/test_fence.py` (22 collection/import failures before the fence
  module functions and the seams existed — first run: `cannot import name 'collect_paid_result'`
  etc.; recorded pre-implementation at the P1 red run).
- GREEN all 22 node ids in `tests/integration/v3/test_fence.py`, notably:
  `test_fence_admits_current_rejects_stale_and_cancelled`,
  `test_fence_classify_classifies_instead_of_raising`,
  `test_season_bump_alone_does_not_stale_episode_work`,
  `test_extension_scope_fences_on_the_extension_row`,
  `test_enqueue_refuses_stale_and_cancelled_before_any_write`,
  `test_enqueue_admits_current_and_replays`,
  `test_enqueue_requires_a_wellformed_fence_value`,
  `test_claim_admission_finishes_stale_candidates_without_running_the_handler`,
  `test_claim_admission_refuses_cancelled_scope_candidates`,
  `test_claim_leases_current_and_waiting_external_normally`,
  `test_first_fenced_mutation_after_premature_admission_raises_scope_cancelled`,
  `test_stale_result_quarantined_money_normal_no_installation`,
  `test_current_result_with_live_lease_installs`,
  `test_collector_rolls_back_whole_on_injected_midtransaction_failure`,
  `test_crash_between_result_and_settlement_rederives_settlement_once`,
  `test_recovery_collection_needs_no_lease_and_quarantines`,
  `test_current_collection_with_lost_lease_stops_without_finishing`,
  `test_paid_submit_admission_orders_fence_then_lease_then_v3_begin`,
  `test_begin_v3_refuses_an_inactive_reservation_atomically`,
  `test_resubmit_allowed_v3_rearms_not_found_with_own_eligibility`,
  `test_stale_needs_reconciliation_resolves_quarantined_and_refuses_resume`,
  `test_current_needs_reconciliation_resumes_like_v1`.
- Regression sweeps after P1: `tests/integration/v3/` 252 passed (one timing-sensitive
  `test_budget_concurrency.py` race failed under full-suite CPU contention and passes in
  isolation — the brief's known hazard, re-verified solo); `tests/unit/core` + `tests/unit/llm`
  + `tests/unit/workers` 624 passed; `tests/contract/` 477 passed; lint clean.

### P0

- RED `tests/integration/persistence/test_migrations.py::test_a3_0035_fence_input_and_stale_artifacts_upgrade`
  (before 0035 existed: `migrate(dsn, target="0034")` then `migrate(dsn) == ["0035"]` failed) and
  `::test_fresh_create_has_every_entity_group` (`stale_artifacts` missing from the live catalog).
- RED `tests/contract/contracts/test_v3_runtime_contracts.py` (collection ImportError:
  `TrackCancelledPayload`/`TrackRewoundPayload`/`V3ScopedStepInput` did not exist).
- GREEN (all P0 targets, after 0035 + contracts landed):
  `tests/integration/persistence/` 27 passed (test_migrations 15 incl. the new A3 test,
  test_t045_finality_migration 8, test_season_owner_migration 4);
  `tests/contract/contracts/` 113 passed (4 new in `test_v3_runtime_contracts.py`);
  `tests/integration/persistence/test_schema_catalog.py` 4 passed (`stale_artifacts` covered by
  the catalog guards automatically — AC-23).
- `make lint` clean; `contracts-check` green (drift-free regeneration, CORE_PAYLOADS 55 → 58).

## Transaction inventory

- (P6 adds no new audited transaction: the A-T18 paid unit composes the P1-audited
  transactions — `reserve` (A2's order), the fenced paid begin (`paid_submit_admission` +
  `begin_v3` in one transaction: #2/#3 SHARE → #5 job SHARE → 6a → 6c INSERT → 7b FOR SHARE +
  eligibility), `record_result` (#6c), the collector (§7's row) and the after-commit
  settlement (LO-2). The D-7 dispatch gate is one plain readonly transaction per admission
  (`forecast_gate_blockers`' own REPEATABLE-READ-free reads under the caller's READ COMMITTED
  snapshot — no locks taken, evaluated live, never cached). The provider journal writes are
  test-only `domain_events` appends on their own connection's transaction.)
- (P5 adds no audited transaction: the N3-9 name lock is a session-level
  `pg_try_advisory_lock(hashtextextended('md-worker-name:' || name, 0))` on ONE dedicated
  autocommit connection held outside every pool and never entered into a data transaction —
  the §7 audit row's "no ordering interaction" holds by construction. The N3R3-3 incarnation
  fence adds no lock either: the runtime leases under `name#incarnation`, and
  `_holds_lease`'s string equality authenticates the incarnation inside the EXISTING #5
  job-lock transactions (claim/guard/heartbeat/finish/defer). The ownership check
  (`SELECT count(*) FROM pg_locks WHERE … pid = pg_backend_pid()`) runs on the dedicated
  connection before every new claim and every guarded write — a read, never inside a data
  transaction.)
- (P4 adds no new transaction: the §7 races drive the P1–P3 transactions above against each
  other and against the budget release chain (mutex 7a → SEASON 7b → child 7b → step →
  categories → reservation 7b), which is A2's audited order. Two P4 audit facts worth naming:
  the uncommitted `provider_operations` INSERT holds the referenced reservation row FOR KEY
  SHARE (FK), which is what actually serialises a V3 paid begin against budget release even
  before the begin's own #7b FOR SHARE — an observation about the audited chain, not a new
  lock; and the release-side opponent in t7a is a full real `world.budget.release`, not a
  hand-held row lock.)
- (P0 adds no transaction: 0035 is DDL only. Direct-SQL rejection matrix asserted in the A-T16
  A3 part — INSERT of a track-bearing job row is refused for missing / JSON null / string /
  boolean / fractional / negative / >int4 `expected_content_revision`; `stale_artifacts`
  rejects `actual < expected` and equality with `reason='stale_content_revision'`, admits
  equality only with `reason='cancelled_operation_result'`.)
- P1 `enqueue` (V3 rows): #2 `season_tracks` SHARE → #2b/`season_extensions` or #3
  `episode_tracks` SHARE (LO-C2 ancestry-constrained) → `jobs` INSERT (rank 5; an INSERT, and
  inside an A1 decision transaction the SHARE is absorbed by the already-held #2 FOR UPDATE).
- P1 `claim` admission arm: #5 job FOR UPDATE SKIP LOCKED (held) → plain track reads, no lock
  (OQ-2) → `_move` UPDATE.
- P1 `LlmStep._begin_under_lease`/`_rearm_under_lease` with the admission callable: #2/#3 fence
  SHARE → #5 `lease_guard` jobs SHARE → #6a `md-job` advisory (`lock_linked`) → `llm_invocations`
  INSERT / operation UPDATE. (LLM is unmetered: no 6a reservation key, no 7b lock.)
- P1 fenced V3 paid begin (`paid_submit_admission` + `begin_v3`): #2/#3 fence SHARE → #5
  `lease_guard` jobs SHARE → #6a job/reservation advisories → `provider_operations` INSERT
  (6c) → #7b `reservations` FOR SHARE + eligibility, all inside the one transaction
  (N3R3-2; an ineligible reservation refuses and rolls the INSERT back whole).
- P1 fenced V3 paid rearm (`resubmit_allowed_v3`): #6a advisories → operation UPDATE (6c) →
  #7b reservation FOR SHARE + eligibility before the rearm commits.
- P1 collector `collect_paid_result`: #2/#3 `fence_classify` SHARE → current worker execution:
  #5 jobs SHARE (`lease_guard`) / recovery arm: #5 jobs FOR UPDATE → #6c
  `provider_operations` `_lock` UPDATE (`record_result`) → evidence inserts (new rows).
  Terminal replay skips `record_result` and never re-installs; settlement runs after commit.
- P1 `resolve_reconciliation` V3 rows: #2/#3 `fence_classify` SHARE (before the job lock) → #5
  `jobs` FOR UPDATE → status move + `record_stale` inserts. V1 rows unchanged (#5 `_lock` →
  workflow check → move).
- P1 `finish_admission_cancelled`: #5 jobs FOR UPDATE → `_move` UPDATE. No track lock (the
  fence rejection was proven under the seam's own locks).
- P2 `cancel_in`/`cancel()`: #5 `jobs` FOR UPDATE (`_lock`) → LLM cancel forwarding
  (`llm_invocations` UPDATE, guarded by the job row) → `_move` UPDATE + `job.cancelled` event.
  No track lock (a sweep caller holds #2/#3 already; §6's chain).
- P2 `settle_cancelled_operations` (§4.1 paid arm): #2/#3 `fence_classify` SHARE → #5 `jobs`
  FOR UPDATE → #6c `provider_operations` row UPDATE (`record_result`/`_lock`) → evidence
  inserts (`stale_artifacts`, new rows). Money settles after commit (LO-2).
- P2 `settle_llm_under_recovery` (`LlmStep.settle_under_recovery` body): #2/#3
  `fence_classify` SHARE → #5 `jobs` FOR UPDATE → #6c operation UPDATE → mirror + evidence
  inserts. Observation/settlement only: never `_guarded`, never begin/rearm/submit.
- P2 `adopt_confirmed_cancels` (V3 extension): unchanged A0 order — #6c operation rows →
  mirrors/evidence; V3-gated additions only (UNKNOWN in the scan, the V3 evidence row).
- P3 `cancel_season`: #2a `season_tracks` FOR UPDATE (`_lock_season_track`; revision +
  cancelled_at write) → #3 `episode_tracks` per-row UPDATEs in `et.id` order (guarded by #2a,
  season-constrained query, LO-C2/LO-8) → #5 jobs: id-ordered plain SELECT then `cancel_in`
  per row (`_lock` FOR UPDATE) → `track.cancelled` event inserts. One transaction via
  `IdempotencyService.execute` (A1 §5 preflight seam; replay returns the stored body).
- P3 `cancel_episode`: #2a `season_tracks` FOR UPDATE (the cancellation chain's ancestor) →
  #3 `episode_tracks` FOR UPDATE OF et (season-constrained, LO-C2) → #5 sweep as above →
  event insert.
- P3 `rewind_for_amendment`: coordinator context + `require_workflow` before any lock; #2a
  `season_tracks` FOR UPDATE → scope row FOR UPDATE (#2b extension or #3 episode, both
  guarded by #2a — LO-3 makes the 2b/3 relative order free inside one season) → the state
  UPDATE on the locked row → content bumps in mark order (season row already held; #2b rows
  then #3 rows, each a single-row season-constrained UPDATE; display `revision` +1 on every
  changed row) → #5 sweeps (id order, only content-bumped scopes) → `track.rewound` event.
  Semantic replay returns early on the stored `(aggregate, amendment_ref, to)` event.

## V1 lock-sequence changes

- P4/P5/P6: no V1 lock-sequence change at all — the races drive V3-gated code paths, and the
  worker/name-lock work adds locks only when `--queues`/`--name` is passed. `api/worker.py`
  without either flag keeps the name `staging-worker`, no lock connection, no incarnation, the
  same composed slots and the same loop; `world.runtime(...)` with default kwargs composes the
  byte-identical deployment (P6's `v3_job_types`/`dispatch_admission` both default OFF);
  `WorkerRuntime` with no `name_lock` skips every ownership check (a no-op branch) and leases
  under the bare deployment name; the D-7 `_dispatch_blockers` gate is a plain readonly
  transaction before dispatch (never inside a data transaction) and defaults to "no gate".
  §8's remaining rows: `cancel`, `enqueue`, `claim`/`finish`/`defer`/`heartbeat`/
  `lease_guard`/`requeue_expired`/`resolve_reconciliation`, `provider_ops.begin`/
  `resubmit_allowed`, `api/worker.py` without flags, the budget/queue surface, the catalog —
  each kept byte-identical or V3-gated per the P1–P3 rows above; the A-T16 upgrade test
  (P0) already proves a populated V1 database migrates through 0035 with every row and
  checksum unchanged.
- P1 `enqueue`: V1 rows (track NULL) take the identical path — the fence branch is gated on
  `track is not None`; the INSERT bytes and the V1 replay comparison are untouched.
- P1 `claim`: the admission arm is gated on `row["track"] IS NOT NULL AND status = 'QUEUED'`;
  V1 candidates skip it (lock set unchanged: job FOR UPDATE SKIP LOCKED only).
- P1 `provider_ops.begin`: the reservation guard was factored into `_require_reservation`
  (same check, same position in the file relative to the INSERT — the boundary contract test
  asserts both) — behaviour and lock sequence unchanged (W1 shape); `begin_v3` is new code.
- P1 `LlmStep`: `_begin_under_lease`/`_rearm_under_lease` gained a no-op-by-default admission
  hook (`if self._admission is not None`) — V1 compositions construct without it; the guarded
  transaction's lock sequence is unchanged.
- P1 `WorkerRuntime._execute`: a new exception arm before the generic `MicrodramaError` arm;
  V1 handlers never raise the two fence errors, so existing paths are unchanged.
- P1 `resolve_reconciliation`: the function now peeks the job row (plain read, no lock) before
  `_lock`; V1 rows then take the same `_lock` → workflow check → move sequence as before. The
  peek adds no lock.
- P2 `cancel()`: factored to call `cancel_in` on a fresh transaction — identical lock sequence
  (#5 `_lock` → forwarding → `_move`); `_forward_llm_cancellation` extracted and shared, same
  statements in the same position.
- P2 `adopt_confirmed_cancels` / reconciler: every new branch is gated on V3 markers
  (`track IS NOT NULL` / the V3 recovery rule); V1 rows take AD6-7's ruled skip exactly.
- P3 `TrackService.__init__` gained a `jobs` seam (default `None`); the AR-6 stubs
  `cancel_season`/`cancel_episode`/`rewind_for_amendment` were V3-only refusals with no lock
  sequence — replaced by real V3-gated code (V1 rows never reach them: `require_workflow('v3')`
  first). `create_extension` keeps its stub. No V1 caller or composition changed
  (`build_pipeline_world` passes the new seam; production composition registers nothing new).

## pending-ruling items

(none yet)

## Deviations

- P6 (the one design-level deviation of the build): **A1 §7's runtime guard refused every
  v3-workflow job unconditionally**, while A-T18's paid unit needs BOTH a v3 season (the
  0032/0033 budget guards refuse budget records on v1 seasons — proven by a red line above)
  AND execution in a real §5.1 worker child. Added `WorkerDeployment.v3_job_types` (default
  `frozenset()`): a deployment may DECLARE the V3-era types it serves; every UNDECLARED
  v3-workflow job still refuses with `WORKFLOW_MISMATCH` exactly as A1 §7 ruled, and every V1
  composition (empty set) keeps today's behaviour byte-for-byte. The A3 test bootstrap
  declares `at18.paid.unit`/`at8.render.gate`; A6's real composition declares its own types.
  This preserves A1 §7's intent (a V3 job never falls through to a V1 handler — the
  deployment must explicitly own the type) while making the note's A-T18 child-bootstrapped
  paid unit constructable. Flagged for the review's attention.
- P6 (A-T18 readings): the note's "PENDING_SUBMIT submit or NOT_FOUND rearm per the reconciled
  state" is exercised through the PENDING_SUBMIT-submit edge (the durable op is
  PENDING_SUBMIT at both zero-submit boundaries; the NOT_FOUND rearm needs an op that already
  recorded NOT_FOUND, which the journaled provider never produces — the rearm path itself is
  raced and asserted in §7's t6/t7). Recovery after boundaries (1)/(2) runs under the
  operator's `resolve_reconciliation RESUME` lease (the frozen `requeue_expired` quarantines
  an in-flight operation as NEEDS_RECONCILIATION — never a blind requeue), boundaries (3)/(4)
  (terminal operation) requeue QUEUED and a real replacement CHILD claims and completes them.
  "No lease revival" is asserted at every boundary (QUEUED/NR with the lease cleared, the
  replacement claims under its own incarnation).
- P4: the §7.7(a) "release wins" interleaving parks the begin after the 6a advisories and the
  client-token replay check, BEFORE the operation INSERT — not after the INSERT as the note's
  row wording suggests. An uncommitted `provider_operations` INSERT pins the reservation row
  FOR KEY SHARE through the `reservation_id` foreign key, so a budget release can never commit
  between the INSERT and the begin's #7b validation (the release's `lock_reservation` FOR
  UPDATE blocks on the KEY SHARE until the begin's transaction ends; observed live in
  `pg_stat_activity` during the P4 red run). With the earlier park the release genuinely wins;
  the begin's INSERT then lands and its #7b FOR SHARE validates the committed RELEASED state
  and refuses — the INSERT still rolls back whole, which is the property the note asserts
  (release never lost, ineligible never begins).
- P4: the §7.7(b) "settle-committed order, concurrent rearm refuses" race on ONE operation row
  cannot be constructed: the state machine gives the two writers disjoint legal pre-states
  (the V3 rearm is legal only from NOT_FOUND; `ALLOWED_MOVES[NOT_FOUND]` is empty, so every
  settlement edge from NOT_FOUND is refused before any write). "No settle-then-rearm of the
  same operation" therefore holds by construction and is asserted sequentially
  (SUCCEEDED → rearm raises `InvalidTransition`). The concurrent pair that CAN exist is
  asserted: rearm committed first, the blocked settlement then applies SUCCEEDED to the
  committed PENDING_SUBMIT exactly-once (a legal provider completion — the first draft wrongly
  expected a refusal).
- P4: `_a3_paid_scaffold` creates its reservation through the real `world.budget.reserve`
  (EPISODE account parented to the season aggregate, GPU category covering the hold). A raw
  `INSERT INTO reservations` leaves the ledger's counters inconsistent (`release` refuses
  with "a counter would go negative" or "budget hierarchy detached") — the honest scaffold is
  the service itself, matching how A2's own tests hold exposure.
- P2: the red lines for the §4/§4.1 tests were observed pre-implementation by the prior
  (interrupted) session but not captured in this report before its P2 commit; recorded as a
  gap, not reconstructed. All P2 node ids are green in `713d777` and still green at P3's head.
- P3: `rewind_for_amendment`'s sweep covers exactly the content-bumped scopes (the rewound
  scope only when the closure marked it) — §6.1's "an administrative edge that changes no
  content authority bumps no fence" read as: no bump, no fence, no sweep. The note's §6 row
  wording "the scope's V3 jobs" is implemented as "the marked scopes' V3 jobs". A season mark
  on an episode/extension-scope rewind bumps the season row (already held #2a) and sweeps the
  season scope — the mark-order loop keeps #2a → {#2b, #3} → #5 under LO-3's guard.
- P3: `content_revision_bumped` in the return body and `content_revision_after` in the
  `track.rewound` payload follow the marks (own-scope bump), not the raw arithmetic the first
  draft had (`bool(after_fence)` was wrong whenever `before_fence > 0`).
- P1: `fence_classify` maps a fence value from the future (actual < expected) to the same
  corruption `Conflict` `fence()` raises, not to one of the three classification values — the
  note's vocabulary has no slot for corruption, and mis-reporting it as 'stale' would attempt a
  `record_stale` write the 0035 CHECK forbids (actual >= expected). Recovery surfaces it to the
  operator; it cannot loop (the scope never reaches a smaller revision).
- P1: an extension row's terminal marker is `closed_at` (0030 has no `cancelled_at` on
  `season_extensions`); the fence treats it as the row's cancellation signal, matching §6.1's
  "a closed extension is never re-opened". Note: Python-float spellings of fractional fence values (and of fractional
  numbers inside `stale_artifacts` jsonb) are refused by the 0009 integer-numbers trigger
  before the 0035 CHECK sees them — the A-T16 A3-part test asserts the refusal (either guard)
  and probes the pure-JSON shapes (`1e2`) through psycopg's raw Jsonb adapter, which is the
  only way to express them past the house `jsonb()` float guard.

## Notes and decisions

- The parked uncommitted edit to `microdrama/tests/integration/v3/test_budget_hierarchy.py`
  named by the brief is NOT present in this worktree at `7d580fc` (status shows only
  `?? microdrama/.venv`); nothing to preserve.

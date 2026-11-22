# A4 build report — supersession, `effective_approval`, the amendment coordinator, Confirm

A4: ALL PACKAGES DONE

Builder: GLM-5.3 (A4 build brief, 18 Nov 2026). Base: the A3 ship head on `feat/a0d-gateway`
— **`3020124`** (A3 build `86f6e2e` + fix rounds A3R-1..6). A4 head: **`e8ceefd`**.

## Status

| Package | What | Commit | State |
|---------|------|--------|-------|
| P0 | `A4-design-note.md` (this dir, main checkout; orchestrator commits) | — | done (394 lines) |
| P1 | migration 0036 (`amendments`, `approval_supersessions`) + A-T16 upgrade | `782c6e7` | done |
| P2 | `effective_approval` / `approval_is_effective` in every authority reader | `8091872` | done |
| P3 | the coordinator: registry, closure (OQ-1), cost estimate, impact, plan | `a6d4154` (+`fd9a21a` format) | done |
| P4 | Confirm + apply transaction, `amendment.applied`, rollback | `222c0fc` | done |
| P5 | A-T12b + the four races + published-immutability + revalidation variants | `fbc7bd1` | done |
| sweep round | the two contract-sweep findings (see Deviations) | `e8ceefd` | done |

## Resume here

**Done.** Final state: `tests/contract` **478 passed** (exit 0, after the sweep round);
`tests/integration/v3` **333 passed, 1 load-flake**
(`test_runtime_lanes.py::test_at8_isolation_two_processes_serve_their_own_queues` —
two-real-subprocess timing that failed only under the full-directory run at CPUQuota 45%,
then passed alone AND with its whole file 15/15; A4's diff touches nothing in the worker/
queue path — recorded, not chased); `make lint` clean (ruff check + format over
src/tests/tools). The amendment suites re-green on the sweep-round tree: apply 5, at12b 9
(races included), readers 10, coordinator 6. The orchestrator runs `make check` /
`make pilot` (the gate).

## Red / green lines (exact node ids)

### P1

- RED `tests/integration/persistence/test_migrations.py::test_a4_0036_amendments_and_supersessions_upgrade`
  → `AssertionError: assert [] == ['0036']` (no 0036 on `3020124`); recorded on scratch
  branch `wip/a4-p1-red` (commit `c3e18b5` area — see branch), restored onto the build branch.
- RED `…::test_fresh_create_has_every_entity_group` → `Extra items in the left set:
  'amendments', 'approval_supersessions'`.
- Construction reds fixed in-package: `seed_gate1_approval` duplicated the Gate-1 approval
  `seed_season(state='SEASON_APPROVED')` had already recorded (one-per-revision) — the test
  now reads `seasons.approval_event_id`; `_a4_amendment_values` carried a stray 14th tuple
  element; the v3-only/human-session guards were first DEFERRED (fired only at commit, so the
  per-statement probes did not raise) — both made BEFORE INSERT immediate; `amendments` was
  missing its explicit row-level append-only trigger (the DO loop only adds TRUNCATE +
  integer guards) — `amendments_append_only` added.
- GREEN both node ids; `tests/integration/persistence/` 157 passed; `make lint` clean.
- Version-head lists in `test_migrations.py` (4 assertion sites + 3 list literals),
  `test_t045_finality_migration.py` (2) and `test_season_owner_migration.py` (1) extended
  with `0036` — the same maintenance every new migration required (A3 did it for 0035).

### P2

- RED `tests/integration/v3/test_amendments_readers.py` — all 10 node ids:
  `ImportError: cannot import name 'v3_amendments' from 'microdrama.core'`; recorded on
  scratch branch `wip/a4-p2-red`.
- Construction reds fixed in-package: the catalog class is `MembershipCatalogService`;
  the V1 Gate-2 APPROVE fixture needed a CURRENT aligned caption track (0009), a READY
  package listing it (0008), and a `release_approval_manifests` row whose payload binds
  the package (0021); a REVISE must reference a real package; an APPROVED package must
  bind the approval's media/policy/scope hashes (0007) — the fixture's package now
  carries the same hashes.
- GREEN all 10 node ids (predicate, effective_approval V3+V1, v3_require_gate_approval
  refusal, and the monkeypatch wiring proofs for state_machine / memberships /
  publishing manifest+live-binding / qa repairs / qualification / identity lock).
- V1-unchanged sweep: `tests/unit/core tests/unit/qa tests/unit/analytics
  tests/unit/references` — **775 passed** (background run).

### P3

- RED `tests/integration/v3/test_amendments_coordinator.py` against the P2 head
  (`wip/a4-p3-red`): no `V3AmendmentService` in the module at `8091872` (grep-verified;
  the import cannot resolve).
- Construction reds fixed in-package: `WorkflowMismatch` lives in `core.workflow`;
  `FakeClock(T0)` needs its start; plan ran in a readonly transaction, which cannot take
  `FOR SHARE` — plan now takes NO locks (pure display read; correctness is anchored at
  Confirm's recompute under FOR UPDATE; the note's §7 lock-audit row is updated to
  match); a season-scope plan always marks its own season (§3.2), so the shots test's
  "no season mark" assertion moved to an episode-scoped plan; a module-level
  `review.scope` import in `v3_amendments` created a circular import through
  `state_machine` — deferred into `plan` (and `_apply`).
- GREEN all 6 node ids: `test_plan_closure_marks_every_invalidated_episode_oq1`,
  `test_plan_wraps_invalidated_shot_ids_per_episode`,
  `test_plan_hash_is_deterministic_and_excludes_reason`,
  `test_plan_requires_providers_ownership_and_v3`,
  `test_plan_rewind_validation_mirrors_a3_rules`,
  `test_prior_amendments_moves_the_hash`.
- Sweeps: `tests/contract/` 477 passed (after the cycle fix); readers+coordinator 16
  passed together; `make lint` clean.

### P4

- RED `tests/integration/v3/test_amendments_apply.py` (all 5 node ids) on scratch branch
  `wip/a4-p4-red` (`6ec8cb5`): `AttributeError: 'V3AmendmentService' object has no attribute
  'confirm'` at the P3 head `a6d4154`.
- GREEN all 5: `test_confirm_applies_the_amendment`,
  `test_confirm_revalidation_refuses_stale_impact_and_revision`,
  `test_confirm_invalidates_queued_publication_submissions`,
  `test_confirm_rolls_back_everything_on_failure`,
  `test_confirm_with_rewind_uses_the_a3_primitive`
  (+ contract: `test_amendment_contracts_registered_and_valid`,
  `test_generated_contracts_still_drift_free`).
- Rollback injection point: `TrackService._sweep_cancellable` monkeypatched to raise —
  AFTER §5 step 9 (supersessions written), before the fence, exactly the brief's
  "inject a failure after step 2".
- The first confirm/_apply draft was misplaced after `build_v3_amendment_service` (parsed
  as a nested function); rewritten inside the class before any test ran — recorded here,
  not a deviation from the note.

### P5

- No test-first red branch: P5 is test-only — `test_amendments_at12b.py` exercises the
  P2–P4 code as shipped. Every node id was GREEN against `222c0fc` after the construction
  fixes; no implementation changed in P5.
- Construction reds (test-fixture defects, fixed in-package, with their node id):
  1. `test_published_episode_outside_the_closure_keeps_everything` —
     `Conflict: platform_posts_check` (0005): PUBLISHED_VERIFIED requires `external_id`
     AND `verified_at`; the fixture now sets both.
  2. `test_race_confirm_vs_worker_admission_both_orders` — the claim answered None: the
     directly-inserted job's `run_after` defaulted to DB `now()` (2026-11-18), past the
     fake clock's T0 (2026-10-27); the fixture sets `run_after = T0`.
  3. `test_race_confirm_vs_concurrent_decision_both_orders` —
     `DuplicateSemanticKey: approval_events_v3_one_per_revision` (0030): a second STORY_LOCK
     decision needs a fresh `expected_revision`; `_decide` gained the parameter (the
     concurrent decision uses 1 — still the latest by `gate_activation_events.seq`).
  4. `test_race_confirm_vs_rewind_for_amendment_both_orders` — `IdempotencyConflict`: the
     default confirm key reused across the two seeded owners; order 2 now carries its own
     key. Plus a wrong expectation corrected: A3's rewind moves the SEASON's `revision`
     only (`(0, 1)`); the content bump goes to the marked episode (`(1, 1)`).
- GREEN all 9 node ids (`test_amendments_at12b.py`): the three published-immutability
  arms, the principal revalidation variants + route CSRF/NOT_AVAILABLE, and the four
  races (confirm vs admission both orders; vs a concurrent V3 decision both orders — the
  real `V3DecisionService` blocks on the apply's #2a, then its three-way comparison
  refuses; two Confirms — the loser blocked at #2a, refused with its idempotency record
  rolled back; vs `rewind_for_amendment` both orders). Run 3× for stability; the lock
  tracer stayed in enforce mode with zero new registry entries.

## Transaction inventory

Every A4 transaction with its lock sequence (LOCK-ORDER v1.3 ranks; see the note §7 for
the full audit and the proposed v1.4 rows):

| Transaction | Lock sequence |
|---|---|
| `plan` (readonly, no writes) | NO locks (a readonly transaction cannot take them; correctness is anchored at Confirm's recompute under FOR UPDATE — the note's §7 row was updated to this in P3) |
| `confirm` apply (ONE transaction) | #1 `idempotency_records` (replay lookup; own-row INSERT) → #2a `season_tracks` FOR UPDATE → #2b/#3 the primary scope row FOR UPDATE (LO-C2-constrained) → #3 the other marked episodes' `episode_tracks` FOR UPDATE (`et.id` order) → #4 `seasons` FOR KEY SHARE → marked `episodes` FOR KEY SHARE (id order) → superseded `approval_events` FOR KEY SHARE (id order) → target `platform_posts` FOR UPDATE (`p.id` order) → writes: the mark bumps (or `rewind_for_amendment` — same-identity #2/#2b/#3 re-entries, then its #5 sweep as the apply's first #5) → `amendments`/`approval_supersessions` INSERTs (FK takes are same-identity re-entries of the §7 KEY SHAREs) → the posts invalidation UPDATEs (#4 already held) → #5 `_sweep_cancellable` per marked scope (`jobs` id order, `cancel_in`) → `amendment.applied` |
| readers (`approval_is_effective`, `effective_approval`) | plain reads, no locks |

## V1 unchanged-proof list

Every authority reader the inventory names, with its proof (all node ids in
`tests/integration/v3/test_amendments_readers.py`):

| Reader | Proof |
|---|---|
| `core/state_machine.py` `_require_gate_approval` | `test_state_machine_reader_consults_the_predicate` (monkeypatched predicate → refusal) + the unpatched V1 suites |
| `core/v3_gates.py` `v3_require_gate_approval` | `test_v3_require_gate_approval_refuses_superseded` (a REAL V3 supersession refuses; the unpatched V1 path cannot be superseded — 0036's guard) |
| `publishing/metadata.py` `approved_manifest_event` / `approved_live_binding` | `test_publishing_manifest_reader_consults_the_predicate` |
| `publishing/service.py` live admission (fetches through metadata.py) | same node id as above (the binding consults `approved_live_binding`) |
| `memberships/catalog.py` `_require_final_approval` | `test_memberships_reader_consults_the_predicate` |
| `qa/repairs.py` `plan_from_feedback` | `test_qa_repairs_reader_consults_the_predicate` |
| `analytics/qualification.py` `approval_bound` | `test_qualification_reader_consults_the_predicate` |
| `references/identity_lock.py` `current_lock_row` | `test_identity_lock_reader_consults_the_predicate` |
| the predicate + `effective_approval` themselves | `test_approval_is_effective_predicate`, `test_effective_approval_v3_latest_decision_and_supersession`, `test_effective_approval_v1_reads_today_answer` (V1 byte-for-byte) |

V1-unchanged sweep (P2): `tests/unit/core tests/unit/qa tests/unit/analytics
tests/unit/references` — **775 passed**, unedited.

Grep proof (build head): every `FROM approval_events` / `approval_event_id` read in
`src/` is one of the eight readers above, A4's own `core/v3_amendments.py` (the
predicate itself), or `pipeline/runner.py:267/635` — the pilot REPORT's provenance
echoes (`self.report.gate1/gate2_approval_id`), display-only, no authority decision.

## Registry entries added

None — zero new tracer waivers; every A4 acquisition is rank-conformant or a
same-identity/own-row re-entry the tracer already exempts (the races ran with the
tracer in enforce mode).

## Deviations

- **The §5 step-10 posts write moved out of core (final-sweep BLOCKING finding, fixed
  in-package).** The full `tests/contract` sweep failed
  `test_core_boundaries.py::test_state_writes_do_not_bypass_the_state_machine_for_episodes`:
  P4's `_apply` wrote `UPDATE platform_posts SET state = 'CANCELLED'` inline in
  `core/v3_amendments.py`, and the boundary regex forbids `SET state =` in any core
  module outside `state_machine.py`. `cancel_slot` could not be reused (V1-only: own
  transaction, own locks, `require_workflow('v1')`). The fix keeps the note's §5 step
  10 semantics, lock sequence and §7 selection exactly, but the UPDATE now lives in
  `publishing/service.py::invalidate_amendment_submissions(tx, post_ids, ...)` — the
  module that owns every other posts state edge — called from the apply under a
  deferred import (`publishing.metadata` imports `core.v3_amendments`; a module-level
  import would cycle). This is a deviation from the note's letter (§5 step 10 shows
  the UPDATE in the apply) that the note's own lock table already implied: the write
  runs inside the apply transaction on rows it already holds FOR UPDATE.
- **The payload-count literal (second sweep finding, same fix round).**
  `test_generated_contracts.py::test_every_spec_payload_has_valid_and_invalid_examples`
  pins `len(CORE_PAYLOADS) == 58`; P4's four §3.5 payloads make 62 — the same
  maintenance every phase's payload additions require (the literal's own comment
  chain: A1 §4, A2 §6, A3 §2.2). Bumped to 62 with the A4 §3.5 note appended. P4
  missed it because its contract run targeted `test_v3_runtime_contracts.py` only;
  the full sweep is what catches it.
- File layout vs the note §8: the note named one new file `test_amendments.py`; the
  build ships `test_amendments_readers.py` (P2), `test_amendments_coordinator.py` (P3),
  `test_amendments_apply.py` (P4) and `test_amendments_at12b.py` (P5) — same tests,
  split per package. Naming only.
- `plan` takes NO locks where the note's original §7 audit said FOR SHARE (a readonly
  transaction cannot take them); the note's row was updated in P3 and the note's §7
  table now records this. Correctness lives in Confirm's recompute under FOR UPDATE.

## pending-ruling items

(none)

## Notes and decisions

- Apply-ordering decision (see note §Apply): the apply locks #4 `platform_posts` BEFORE the
  rewind call / job sweeps, so the rewind's internal #5 sweep never follows a #4 lock.
- The six V1-only authority readers prove their supersession wiring by a monkeypatched
  `approval_is_effective` (behavioral proof the path consults the predicate), because a V3
  entity cannot reach a `require_workflow('v1')` gate by design; recorded in the note.

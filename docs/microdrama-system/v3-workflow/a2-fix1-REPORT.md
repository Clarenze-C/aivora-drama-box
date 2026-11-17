# A2 fix round 1 report — Codex findings A2R-1..A2R-15 + Minor (0034:167)

**A2 FIX1: ALL DONE** — closed at `868840c` (session 2, 17 Nov 2026).

Builder: GLM. Base: `feat/a0d-gateway` @ `825bf0f` (A2 build complete). Binding: the fix1 brief,
`A2-design-note.md` v1.5, **`LOCK-ORDER.md` v1.3**, `a2-build-brief.md` test rules. Review:
`codex-review-a2.md` (verdict FIX-REQUIRED; every finding accepted, including the Minor).

## Resume here

**(session 2, in progress)** Session 1 finished A2R-1..A2R-14 + Minor (see the table) and stopped
at the z.ai limit mid-A2R-15 (the 429 also landed in `a2-fix1-final.md`; rewrite it at the end).
Session 2 repaired and completed the A2R-15 WIP in
`tests/integration/v3/test_budget_hierarchy.py`: the four-level admission matrix (with the
committed 30M setup hold the level-4 witness needs, the level-3 fill on step_09 and per-episode
9M chunks that fit the 0.25M shutdown-reserve floor), the multi-step reduction test rebuilt
around `_apply_amendment` in the sanctioned transaction shape (category application in-transaction;
completed-state Σ break, named-but-unapplied step, rogue exact-value update as three distinct
refusals), the authority/V1 negatives on otherwise-valid no-op tip-chaining witnesses (Unauthorized
×2, Conflict ×1, nothing stored), the float witness on the jsonb column (the integer trigger fires
first alphabetically), the NOWAIT probe moved INSIDE the still-open transaction, and the wakeup
oracle asserting the run_after CHANGE. All 22 A-T9 tests green at HEAD (40.66s).
Next: commit, then the red runs at `825bf0f` on `wip/a2-fix1-red-a15` (plain run + single-site
production reverts: step-cap check, session/owner/v3-only triggers, Σ + value guards, run_after
wakeup, the lock_scope_track ancestry constraint), then final verification (budget units,
persistence, rendering, tracer units, `make contracts-check`), the findings table cleanup
(duplicate TODO rows), deviations, `A2 FIX1: ALL DONE`, and rewrite `a2-fix1-final.md`.

**Update (session 2):** A2R-15 committed `657fa03` (A-T9 22 passed). Red runs DONE on
`wip/a2-fix1-red-a15`: the six tests GREEN on the plain `825bf0f` base (the guards predate it —
A2R-15 is a coverage finding); with the eight single-site production reverts all five target
tests RED, each at its own removed protection (matrix `'episode allowance exhausted' !=
'step budget exhausted'`; multi-step two `DID NOT RAISE Conflict`; authority `DID NOT RAISE
Unauthorized` — the no-op witness committed, proving it otherwise-valid; wakeup `run_after !=
run_after_before` failed on identical timestamps; mismatched-scope `LockOrderViolation [LO-3]`).
Final verification then exposed a RESIDUAL: `_allocate_research_cost` locked a foreign season's
target account before the cross-season refusal (the A2R-5 shape; flaky LO-1 under enforce mode
whenever the stray season id sorts first). Fixed under A2R-5's ruled principle (ancestry
validated before locking; the foreign account never enters the family block) + a deterministic
NOWAIT-probe regression test; `test_budget_research_reports.py` green 3×.

**Update 2 (session 2):** rendering units then exposed a SECOND residual, a money-path one:
`test_t031_hcf_f1_receipts.py::test_hc2_incident_path_bills_discovered_pod_once_as_adjustments`
PASSES at `825bf0f`, FAILS from `4f7da45` (the A2R-2 wave; `f5a2f6e` alone is import-broken —
service.py references `reservation_request_hash` before 4f7da45 landed it). A2R-2 made
`resolve_billing_recovery` link its reassignment charge to the lease-window reservation, whose
root-lease fallback picks the very hold that already carries the janitor's attributed pod
interval — posting a SECOND ADJUSTMENT for the same window on the closed hold (additive after
settlement, A2R-4 → double-billed). Fixed by deduping on the already-attributed pod interval
(`_OVERLAP_SQL` on the bucket's window): the audited reassignment records its resolution row but
never posts a second charge for an interval already on the books. hcf f1+f3 (11), f2/f4/f5/r4 +
t045 ingestion (45), recovery reconciliation (2) and the A-T10 recovery races (2) all green.

**CLOSED.** Final verification at `868840c` (tracer in enforce mode throughout): unit/budget +
tracer units 264; unit/qa 186; unit/rendering 521 (t031+t045 186 post-fix, the rest 335);
integration/persistence 155; integration/v3 228 (A-T9 22); `make contracts-check` OK (107
schemas); `make lint` clean. The transaction inventory and registry tables above are unchanged
by session 2's two residual fixes (the recovery fix only skips a posting under the same lock
sequence). The two fix1b items from the Codex check (`codex-check-a2-fix1.md`: the A2R-1
per-Pod-guard residual and A2FIX1-M1 credits) stay with the operator's draft addendum — they
are NOT part of this round.

## Findings table

| Finding | Status | Commit | Red line | Green line | Node ids |
|---|---|---|---|---|---|
| A2R-1 | DONE | `dc87070` | `MISMATCHED, bucket_sum 500000` (wip/a2-fix1-red) | `1 passed` | `test_budget_concurrency.py::test_invoice_verification_revalidates_its_plan_snapshot` |
| A2R-2 | DONE | `f5a2f6e` (+tests `d3d0891`) | stepless-refusal regex DID NOT match / `receipt step does not match its reservation` (dc87070 worktree) | `2 passed` + V3 race `1 passed` | `test_budget_concurrency.py::test_recovery_reassignment_posts_on_v3_with_explicit_step`, `::test_lease_settlement_carries_the_reservations_step_on_v3`, `::test_resolve_billing_recovery_races_reserve` |
| A2R-3 | DONE | `4f7da45` | `IdempotencyConflict: semantic key … reused with different content` (d3d0891) | `1 passed` | `tests/unit/budget/test_reservation_replay_hash.py::test_pre_a2_reservation_replays_post_a2_without_conflict` |
| A2R-4 | DONE | `4f7da45` | `assert (400000, 100000) == (500000, 0)` (d3d0891) | `1 passed` | `test_cost_ledger.py::test_provider_totals_follow_apply_receipt_semantics` |
| A2R-5 | DONE | `99810d5` | `AttributeError: … attribute_setup_cost_in_transaction` (d3d0891; the observable seam ships with the fix) | `1 passed` (NOWAIT probe free) | `test_cost_ledger.py::test_attribution_foreign_target_refused_without_being_locked` |
| A2R-6 | DONE | `2d7ee72` | new tracer vs OLD code at d3d0891: competing-ingestion and same-season-expiry `LockOrderViolation [LO-1] … inside season …'s 7b block`; LO-C6 body test `v1.3 rank 7b requires the multi-row lock's ORDER BY` | ingestion 1 passed, `test_expiry_across_one_seasons_accounts_takes_family_blocks` 1 passed, body test 1 passed | `test_budget_concurrency.py::test_competing_ingestion_overlapping_buckets`, `::test_expiry_across_one_seasons_accounts_takes_family_blocks`, `test_migrations.py::test_lo_c6_md_apply_cap_amendment_body_matches_registry` |
| A2R-7 | DONE | `4f7da45` | `assert 10000000 == 14000000` (d3d0891) | `1 passed` | `test_cost_ledger.py::test_episode_summary_allowance_is_amendment_aware` |
| A2R-8 | DONE | `99810d5` | `DID NOT RAISE SchemaInvalid` (d3d0891) | `1 passed` | `test_cost_ledger.py::test_attribution_total_enforced_across_calls` |
| A2R-9 | DONE | `4f7da45` | `assert 0 is None` (d3d0891) | `1 passed` | `test_cost_ledger.py::test_all_unknown_estimates_report_none_never_zero` |
| A2R-10 | DONE | `1838625` | the omission assertions DID NOT raise TypeError (d3d0891) | `5 passed` (suite) | `test_story_lock_attach.py::test_story_lock_helper_requires_binding_inputs_and_cap_agreement` |
| A2R-11 | DONE | `2d7ee72` | classification unit tests vs the old registry: `K3`→`W1` shadow, `K1b`/`K3` KeyError shapes (d3d0891, 14 unit failures) | `28 passed` | `tests/unit/test_lock_tracer.py::test_classification_w1_and_k3_are_not_shadowed`, `::test_classification_w2_function_level_only` |
| A2R-12 | DONE | `2d7ee72` | the four probed gaps raise nowhere at d3d0891 (composite guard / LO-4 / schema-qualified / 7b within-family — 14 unit failures) | `28 passed` | `tests/unit/test_lock_tracer.py::test_lo3_composite_two_param_identity_checked_per_candidate`, `::test_lo4_nonwaiting_held_lock_counts_in_later_checks`, `::test_schema_qualified_tables_normalize`, `::test_lo1_7b_within_family_step_keys_envelope_last`, `::test_lo1_7b_descending_step_keys_refused` |
| A2R-13 | DONE | `2d7ee72` | same-identity re-entrancy absent at d3d0891 (season-B amendment accepted; concrete-identity resolution missing — unit failures) | `28 passed` | `tests/unit/test_lock_tracer.py::test_sql_function_reentrancy_only_for_the_same_identity`, `::test_sql_function_call_resolves_concrete_identities`, `::test_sql_function_reentrant_for_the_callers_prelocked_rows`; `test_migrations.py::test_lo_c6_md_apply_cap_amendment_body_matches_registry` |
| A2R-14 | DONE | `2d7ee72` | (hardening round; the two new races' pre-fix reds are the A2R-6 tracer reds above — the seam and the assertions ship together) | A-T10 `19 passed` | `test_budget_concurrency.py::test_verify_invoice_bucket_races_competing_ingestion_directly`, `::test_multi_bucket_verification_posts_real_charges_under_race` |
| A2R-15 | DONE | `657fa03` (+residual `bc1d1c9`) | the six tests are GREEN on the plain `825bf0f` base (coverage finding — every guarded behaviour predates it; `6 passed` on `wip/a2-fix1-red-a15`); with the eight single-site production reverts at the base all five target tests go RED, each at its own removed protection: matrix `AssertionError: 'episode allowance exhausted' == 'step budget exhausted'`; multi-step two `Failed: DID NOT RAISE Conflict` (Σ bound + value matching); authority `Failed: DID NOT RAISE Unauthorized` (the no-op witness COMMITTED — proof it is otherwise-valid); wakeup `run_after != run_after_before` failed on identical timestamps; mismatched-scope `LockOrderViolation [LO-3]` from the tracer itself | A-T9 `22 passed`; research file `10 passed` ×3 | `test_budget_hierarchy.py::test_admission_matrix_four_distinct_refusals`, `::test_valid_multi_step_reduction_commits_and_bounds_hold`, `::test_amendment_authority_negatives_via_direct_sql`, `::test_mismatched_scope_decision_locks_nothing_and_is_refused` (probe inside the open tx), `::test_amendment_wakes_budget_jobs_and_replays` (run_after CHANGE), `::test_direct_sql_negatives_part_1` (jsonb float witness); residual: `tests/unit/budget/test_budget_research_reports.py::test_research_allocation_foreign_target_is_refused_without_being_locked` (red at `825bf0f`: `ServiceUnavailable: could not obtain lock on row in relation "budget_accounts"`) |
| Minor 0034:167 | DONE | `2d7ee72` | the healthy direct-SQL witness refused by the new checks (`amendment_revision must equal the tip …`) until the witness advanced the counter | `19 passed` | `test_budget_hierarchy.py::test_amendment_guard_negatives_via_direct_sql` |

## Corrected transaction inventory

Corrected per A2R-6 (the A2 build report's `release` row omitted its step locks; the ingestion
and verification rows now state the 7b pre-block; V1 is no longer claimed byte-identical):

| Mutation | Rank sequence as built (post fix1) |
|---|---|
| `reserve` (V3) | `7a {season}` → `7b: SEASON → child → step {step_key} → envelope → categories → replay read → checks → atomic tail` |
| `release` | `7a` → `7b: SEASON → child → **step {the reservation's immutable step} → envelope** → categories → reservation` (the build report's row omitted the step/envelope locks) |
| `expire_stale` | `7a {every season, id asc}` → **per season (id asc), complete family blocks**: SEASON → all due child accounts (id asc) → the season's step block (`ORDER BY step_key`) → envelope → categories per account → due reservations per account (`ORDER BY id`) — never per-account interleaved chains (A2R-6) |
| `record_usage` / `_record_gpu_interval` | `7a` → `7b: SEASON → child → step → envelope → categories → linked reservation` |
| `settle_billed_lease` | `7a` → `7b: SEASON → child → step → envelope → categories → reservation` |
| billing ingestion | `6b: 451045 → 451046 {sorted} → 451047 {sorted}` → `6c` rows → `7a {sorted}` → **`_lock_budget_blocks_for_episodes`: per season (id asc) SEASON → accounts → step block → envelope → categories** → per-allocation reconcile chains (re-entrant; `_lease_window_reservation` last) |
| `verify_invoice_period` | `6b: 451045 → 451046 → 451047 → 451048 → 451050` (sorted blocks) → snapshot revalidation (A2R-1) → `6c` evidence/bucket rows → `7a {sorted}` → **7b pre-block (as ingestion)** → MATCHED loop (re-entrant) |
| `_verify_invoice` | plan-first (`6b: 451046 + 451048` → guarded bucket row) |
| `resolve_podless_create` | `6b: 451051` → `6c: pod_leases` → `7a/7b` (W2 domain unchanged) |
| `resolve_billing_recovery` | `6b: 451049` → `7a` → `7b: SEASON → child → step block → envelope → categories → lease-window reservation (GPU, when covered)` |
| `reconcile_provider_allocation_in_transaction` | standalone: `6b: 451047` → guarded posting row → `7a` → `7b: SEASON → child → steps → envelope → categories → _lease_window_reservation`; composed: rides the caller's plan + pre-block (re-entrant) |
| `record_provider_invoice_verification_in_transaction` | `6b: 451048` → guarded finalization row (no rank-7) |
| `transfer` | `7a` → `7b: SEASON → child → categories` |
| `attribute_setup_cost` | `7a` → `7b: SEASON → source → targets {id order, each locking query season-constrained (A2R-5)}` |
| amendments | `1` → `5 {RETRY_WAIT jobs}` → `7a` → `7b: SEASON → account → tip → [SQL fn: steps `ORDER BY step_key` → categories `ORDER BY category`]` (0034's lock queries now carry v1.3's ORDER BY) |
| STORY LOCK attach | A1 order (W3) → `7a` → `7b: setup → SEASON create → parent set → episode accounts → steps → envelope` |
| `create_v3_season` | `1` → `4/2a` creation order → `7a/7b` inserts |
| Costs reads | one REPEATABLE READ READ ONLY tx |
| V1 paths | see the V1 lock-sequence change list below — NOT byte-identical |

## V1 lock-sequence changes

No "byte-identical" claim (Codex showed V1 billing advisory order and settlement changed in the
A2 build itself). Each V1-reachable change this build/fix round introduced, and why it is
rank-conformant (LOCK-ORDER v1.3):

1. **Ingestion/verification planning (A2 build, C1/C2 fix)**: V1 batches now take the sorted
   6b advisory blocks up front — for a single-bucket/single-season V1 batch this acquires the
   same single keys in the same order (no observable change); multi-key batches acquire their
   bucket keys as one sorted block before any row lock instead of per-bucket interleaved.
   LO-2/LO-1 conformant by construction.
2. **Settlement prelocks (A2 build, C3 fix)**: `settle_billed_lease` prepends the hierarchy
   no-op + account lock before its reservation — for V1 the chain becomes account → categories
   → reservation (was child → reservation → categories-inside-record_usage). Rank-conformant
   (7b family order) and the C3 inversion fix.
3. **Step/envelope locks (fix1, A2R-2/6)**: V1 rows take no step locks — `lock_step` returns
   None and the envelope lock is skipped (no step row exists) — so this change adds nothing
   for V1; the reservation-linked settlement receipts now carry `step_key=None` exactly as V1
   always stored them.
4. **Ingestion/verification 7b pre-block (fix1, A2R-6)**: a V1 batch touching several episode
   accounts now locks all accounts (id order), then all categories, before the per-allocation
   reconcile chains (whose own locks become re-entrant); previously each allocation's chain
   interleaved account→categories→reservation. Family-order conformant (accounts → categories
   → reservations inside rank 7b).
5. **`release`/`record_usage` hierarchy prepend (A2 build)**: `lock_budget_hierarchy` is a
   no-op for V1 (reads identity, no mutex row, returns None) — no lock added; the order of the
   remaining locks is unchanged.

## Registry entries as they now stand

| Id | Callers (function-level) | Shape (rule / targets / held) |
|---|---|---|
| W1 | `provider_ops.begin`, `provider_ops.resubmit` | LO-1 / 6a advisories / a `reservations … FOR SHARE` hold (the ruled V1 begin shape only) |
| W2 | `benchmark_service.BenchmarkService._lock_gate_rows` / `.sweep` / `.resolve_create`, `benchmark_experiments.ExperimentBudgetService.reserve_linked`, `resolve_podless_create` | LEAF, LO-1, LO-2 / any / any (the §5-named T031 domain sites only — no whole-class or module patterns) |
| K1 | `identity_lock.IdentityLocks.create_lock`, `service.StoryService._claim_episode` | LO-1 / `seasons` / any |
| K1b (renamed from `pending-ruling:NEW-1…`, §10 B-1) | `service.ReferencesService._claim` | LO-1 / `seasons` / any |
| K2 | `service.PublishingService._mark_publishing`, `._maybe_complete_episode` | LO-1 / `episodes` / any |
| K3 (renamed from `pending-ruling:NEW-2…`, §10 B-2) | `service.PublishingService._rearm_absent` | LO-1 / 6a advisories / a `provider_operations` hold — the held-shape requirement keeps W1 from shadowing it (classification test) |
| W3 | no registry entry (LO-6 own-row exemption in the rule engine) | — |
| C1/C2/C3 | removed by the A2 P4 fix commits (regression = raise again) | — |

## Deviations

1. **0034 re-edited in `2d7ee72`** (the Minor: a first amendment's `old_effective` is checked
   against the base cap, `amendment_revision` against the tip — plus A2R-6's `ORDER BY`s).
   Allowed by the brief; recorded here as D-1 was (session 1 shipped the edit but never added
   this row). 0034 stays unmerged and is only ever applied to ephemeral test databases.
2. **Residual fixed beyond A2R-15's letter (`bc1d1c9`)**: final verification exposed
   `_allocate_research_cost` locking a foreign season's target account before the cross-season
   refusal — the A2R-5 shape, and a flaky LO-1 under the v1.3 tracer whenever the stray season id
   sorts first (`tests/unit/budget/test_budget_research_reports.py::…across_seasons…` failed at
   HEAD before the fix). Fixed under A2R-5's ruled principle with a deterministic NOWAIT-probe
   regression test; red on pristine `825bf0f`, green ×3 after.
3. **A2R-15 reds are revert-based**: the brief demands a red on `825bf0f` per finding, but every
   behaviour A2R-15 covers predates the base (the finding is missing coverage, not a code bug),
   so the reds are the eight single-site production reverts on `wip/a2-fix1-red-a15` (the
   A2R-14 pattern; each test fails exactly where its protection was removed). The scratch branch
   and its three WIP commits are kept as evidence.
4. **Second residual, money path (`868840c`)**: the A2R-2 wave regressed HC2 —
   `resolve_billing_recovery` linked its reassignment charge to the lease-window reservation
   whose root-lease fallback picks the hold already carrying the janitor's attributed interval,
   double-billing the window (green at `825bf0f`, red from `4f7da45`; the existing
   `test_hc2_incident_path_bills_discovered_pod_once_as_adjustments` is the oracle — no new test
   needed). Fixed by interval dedupe: the resolution row is recorded, no second charge posts.
5. **`f5a2f6e` is import-broken standalone**: its service.py imports `reservation_request_hash`,
   which only lands in `4f7da45`. Hygiene note only — the series is green from `4f7da45` on; no
   history rewrite (never amend).

---

**FIX-REQUIRED.** I could not save `codex-review-a2.md`: this session’s filesystem is read-only. The report follows.

# Codex review — A2

Reviewed `307a81e...825bf0f4c6e053c295f1be34a07dc65779a4471d` against LOCK-ORDER v1.2, A2 design note v1.5 and the build report. No integration suite was run.

## Findings

### A2R-1 — BLOCKING — Invoice verification uses an unlocked, stale planning snapshot

[budget/billing.py:592](/root/AIVORA/drama-box/.scratch/a0d-gateway/microdrama/src/microdrama/budget/billing.py:592), also `:766`.

`period_rows` is read before acquiring the advisory plan, then reused to decide and persist the invoice outcome. It is never refreshed after serialization.

Reproduction: verification reads a bucket total of 500; ingestion commits its revision to 600 before verification acquires its guards; verification then compares a 600 invoice against its saved 500 and persists `MISMATCHED`. An in-memory execution of the actual verification body reproduced this outcome. The comment claiming these rows were fetched “under the plan’s serialization” is false. A matched path can instead fail revision validation against the newly committed tip.

**Fix:** revalidate the planning snapshot after acquiring the complete plan. If revisions, allocations or the bucket set changed, restart the transaction and rebuild the plan before writing evidence.

### A2R-2 — BLOCKING — Several V3 billing paths cannot post their costs

[budget/service.py:1170](/root/AIVORA/drama-box/.scratch/a0d-gateway/microdrama/src/microdrama/budget/service.py:1170), also `:1030`, `:1247`, `:1301`, `:1486`.

`resolve_billing_recovery` constructs an unreserved receipt without `step_key`, locks no step/envelope and posts through a ledger without those mirrors. Migration 0033 rejects that charge on V3 accounts. The A-T10 recovery test explicitly switches its target to V1 because V3 fails.

Reconciliation also sets the step only from a linked GPU reservation. CPU/disk allocations, and GPU allocations without such a reservation, receive `None`.

Existing reservation-linked receipt producers remain incompatible too: for example `rendering/leases.py:624` and the settlement builders in `rendering/comfy_jobs.py` omit the step, while `_linked_reservation` now requires equality with the reservation’s non-null V3 step.

**Fix:** complete step attribution across every posting path. Derive linked attribution from immutable reservation identity; require an explicit valid attribution for unreserved recovery/provider costs; lock and mirror the step/envelope before categories and reservations. Restore the recovery race to V3.

### A2R-3 — BLOCKING — Adding the optional step changes existing V1 reservation replay identity

[contracts/cost.py:166](/root/AIVORA/drama-box/.scratch/a0d-gateway/microdrama/src/microdrama/contracts/cost.py:166), and `budget/service.py:540`, `:616`.

`canonical_hash(request)` now includes `"step_key": null`. Existing V1 reservations retain their pre-A2 `request_hash`, so an otherwise identical retry reaches `IdempotencyConflict`.

Using the committed base example, the old model-equivalent hash is `029705dc5882…`; the new model hash is `3acf67fd625d…`. No compatibility branch exists in replay comparison.

**Fix:** preserve the historical canonical representation for stepless V1 requests, or narrowly recognize its historical hash during replay. Add a pre-A2 reservation → post-A2 replay test.

### A2R-4 — BLOCKING — Provider totals misclassify adjustments and double-count replaced costs

[budget/reports.py:370](/root/AIVORA/drama-box/.scratch/a0d-gateway/microdrama/src/microdrama/budget/reports.py:370).

The query treats every `ADJUSTMENT` as settled money. Ledger semantics put adjustments against ACTIVE reservations into accrued exposure; a later settlement replaces that exposure.

Executing the actual query in memory alongside `Ledger.apply_receipt` produced:

| Receipt sequence | Ledger accrued / settled | Provider panel accrued / settled |
|---|---:|---:|
| ACCRUAL 400 | 400 / 0 | 400 / 0 |
| then ADJUSTMENT 100 | 500 / 0 | 400 / 100 |
| then SETTLEMENT 600 | 0 / 600 | 0 / 700 |

This affects ordinary Runpod reconciliation, whose positive postings use `ADJUSTMENT`.

**Fix:** derive provider totals from current reservation accounting, distinguishing pre-settlement adjustments from later additive adjustments. Test adjustments both before and after settlement.

### A2R-5 — SHOULD-FIX — Attribution locks foreign accounts before checking their season

[budget/service.py:2188](/root/AIVORA/drama-box/.scratch/a0d-gateway/microdrama/src/microdrama/budget/service.py:2188).

The target account is locked before its season is checked. Two invalid cross-season requests can each hold their own season mutex/source account and wait on the other source account.

**Fix:** validate immutable target ancestry before locking, and constrain the locking query to the owning season. Refuse mismatched targets without locking them.

### A2R-6 — SHOULD-FIX — The implementation does not consistently follow rank 7b’s stated ordering

[budget/service.py:572](/root/AIVORA/drama-box/.scratch/a0d-gateway/microdrama/src/microdrama/budget/service.py:572), also `:868`, `:1013`; `migrations/0034_v3_cap_amendments.sql:423`.

Production steps are locked before `episode_production`, although the envelope sorts first by `step_key`. This occurs in admission, release, usage, reconciliation, settlement and expiry.

Expiry processes account IDs rather than season-ordered 7b blocks. The amendment function’s step and category locking queries have no `ORDER BY`. The tracer separately substitutes per-account chains for LOCK-ORDER’s per-season ordering.

The season mutex prevents several immediate cycles, but the claimed exact conformance is unsupported.

**Fix:** acquire the required rows in the normative order, including the envelope, or obtain an explicit ruling for a changed order and enforce that order consistently.

### A2R-7 — SHOULD-FIX — Legacy episode summaries still calculate against the base cap

[budget/reports.py:46](/root/AIVORA/drama-box/.scratch/a0d-gateway/microdrama/src/microdrama/budget/reports.py:46).

The account queries load `effective_cap`, but `_summary` uses `account.cap` for both the reported allowance and remaining headroom. After a V3 amendment, this route and its callers report stale capacity. QA repair code also consumes this summary.

**Fix:** use the effective cap for amendment-aware allowance arithmetic while preserving V1 responses.

### A2R-8 — SHOULD-FIX — Attribution can exceed its source charge across separate calls

[budget/service.py:2185](/root/AIVORA/drama-box/.scratch/a0d-gateway/microdrama/src/microdrama/budget/service.py:2185).

Only the current call’s shares are compared with the source amount. Attributing a charge’s full amount to target A, then its full amount to target B, succeeds because the uniqueness constraint covers each distinct target.

**Fix:** under the existing serialization, validate the resulting total across existing allocations and new targets, excluding identical replays.

### A2R-9 — SHOULD-FIX — Unknown estimate totals are converted to zero

[budget/reports.py:391](/root/AIVORA/drama-box/.scratch/a0d-gateway/microdrama/src/microdrama/budget/reports.py:391).

The query uses `COALESCE(SUM(cost_estimate_microusd), 0)`, followed by unconditional `int(...)`. An all-unknown estimate set therefore reports zero despite §6 expressly requiring NULL to remain unknown. The response contract already permits `None`.

**Fix:** preserve the nullable sum and handle it without coercion. Add an all-unknown case.

### A2R-10 — SHOULD-FIX — STORY LOCK’s binding-count validation is optional

[core/v3_tracks.py:804](/root/AIVORA/drama-box/.scratch/a0d-gateway/microdrama/src/microdrama/core/v3_tracks.py:804), especially `:833`.

Omitting `binding_count` skips the normative count comparison. The helper also accepts independently supplied base-cap and `CostPolicy` values without checking agreement; the aggregate uses one while episode accounts and the forecast’s inferred plan use the other.

**Fix:** require the approved decision/binding inputs at this boundary and validate count and base-cap consistency. Keep direct test conveniences outside the production helper.

### A2R-11 — SHOULD-FIX — Registry patterns are broader than the ruled call sites

[tests/lock_tracer.py:603](/root/AIVORA/drama-box/.scratch/a0d-gateway/microdrama/tests/lock_tracer.py:603).

W1 matches `_lock_linked` regardless of caller, workflow, rule or target. It therefore also classifies the publishing-rearm K3 path as W1; an in-memory classification probe confirmed this.

W2 includes whole-class/module substrings beyond the exact domain wording. Classification ignores its `rule` and `target` arguments. The two NEW entries also retain pending names after B-1/B-2 ruled them K1b/K3.

**Fix:** match the precise ruled path and violation shape, distinguish W1 from K3, narrow W2 to its authorized domain and apply the ruled identifiers.

### A2R-12 — SHOULD-FIX — The tracer silently misses ordinary ordering and guard violations

[tests/lock_tracer.py:381](/root/AIVORA/drama-box/.scratch/a0d-gateway/microdrama/tests/lock_tracer.py:381), also `:433`, `:461`, `:551`.

Enforce-mode in-memory probes accepted all of these:

- An ancestry-constrained, two-parameter episode-track lock while only another season’s guard was held: multiple parameters discard the identity, so the guard check returns early.
- A job acquired with `SKIP LOCKED`, followed by a waiting season lock: previously non-waiting locks are excluded from later LO-1 comparisons, contrary to LO-4.
- `public.reservations` followed by a job lock: the parser records table `public` with no rank.

Rank 7b also bypasses its normal within-family key comparison.

**Fix:** retain actual/composite identities, normalize schema-qualified tables, and include successfully acquired non-waiting locks in subsequent checks.

### A2R-13 — SHOULD-FIX — SQL-function re-entrancy is table-wide, and its body test is incomplete

[tests/lock_tracer.py:403](/root/AIVORA/drama-box/.scratch/a0d-gateway/microdrama/tests/lock_tracer.py:403); `tests/integration/persistence/test_migrations.py:1091`.

Holding any row of a table suppresses checking a function acquisition on that table. A probe holding season A’s mutex/account/categories then calling an amendment for account B was accepted.

PostgreSQL re-entrancy applies to the same locks, not arbitrary rows of the same table.

The function-body test only searches six marker positions. Additional lock statements or missing locking clauses can escape it while those markers remain ordered.

**Fix:** resolve function parameters into concrete lock identities and compare the complete parsed locking sequence with the registry declaration.

### A2R-14 — SHOULD-FIX — A-T10 does not provide the claimed bounded, no-deadlock race evidence

[tests/integration/v3/test_budget_concurrency.py:63](/root/AIVORA/drama-box/.scratch/a0d-gateway/microdrama/tests/integration/v3/test_budget_concurrency.py:63).

The new race files and their database fixtures do not establish a bounded PostgreSQL `lock_timeout`. Thread joins do not bound server lock waits.

The deadlock detector checks raw psycopg exceptions, while production transaction handling translates them to `ServiceUnavailable`. `run_in_transaction` also retries deadlocks, allowing a race to pass after one occurred. Competing ingestion does not require both racers to succeed.

Additional coverage mismatches:

- No race calls `_verify_invoice`; public period verification does not call it.
- Recovery races a V1 target.
- Multi-bucket verification generates zero-delta allocations, rather than demonstrating charge posting during verification.

**Fix:** bound each connection’s lock wait, detect translated/retried deadlocks, disable or observe retries for these assertions, and exercise the named paths directly. Existing start barriers are outside mutex-held rendezvous, as required.

### A2R-15 — SHOULD-FIX — Several required A-T9 negatives are absent or have ineffective oracles

[tests/integration/v3/test_budget_hierarchy.py:562](/root/AIVORA/drama-box/.scratch/a0d-gateway/microdrama/tests/integration/v3/test_budget_hierarchy.py:562), also `:665`, `:1081`.

Missing cases include the explicit four-level admission matrix, valid multi-step reduction, unapproved exact-value step update, partially applied step amendments, completed step-bound failures, and several human-authority/V1 amendment negatives.

Tests that can pass without their claimed protection include:

- The integer guard test updates an amendment-protected bigint cap with `1.5`; the cap guard can reject it independently.
- The forged-xact/two-amendment test supplies invalid lineage, permitting an unrelated rejection.
- The foreign-track NOWAIT probe runs after rollback, when any improperly acquired lock has already been released.
- Wakeup checks that `run_after` is non-null, rather than that the future retry time changed.

**Fix:** use otherwise-valid witnesses, assert the intended rejection, and inspect contested locks while the original transaction remains open.

## Transaction inventory audit

| Report row | Code assessment |
|---|---|
| `reserve` | Admission checks precede the write tail; spill feasibility and V3 cleanup exemption are implemented. Hierarchy prefix present; step ordering differs, A2R-6. |
| `release` | Hierarchy → child → steps/envelope → categories → reservation. Report omits the step locks. |
| `expire_stale` | All V3 mutexes acquired first in season order. Subsequent account/step ordering differs, A2R-6. |
| `record_usage` / `_record_gpu_interval` | Hierarchy prefix present; step propagation incomplete, A2R-2. |
| `settle_billed_lease` | Full hierarchy/step/category chain precedes reservation. C3’s old child-first prefix is fixed. |
| Ingestion | Sorted 451045/451046/451047 plan precedes budget work; later billing-row locks have their guards. |
| `verify_invoice_period` | Full declared advisory families, including deterministic 451047 keys, are planned. Planning data is not revalidated, A2R-1. |
| `_verify_invoice` | 451046/451048 precede its guarded bucket lock. LO-C3 code fix present. |
| `resolve_podless_create` | W2-domain sequence retained; composed usage gains the hierarchy helper. |
| `resolve_billing_recovery` | 451049 precedes hierarchy, but V3 step accounting is missing, A2R-2. |
| Allocation reconciliation | 451047 → guarded posting row → hierarchy → child → steps/envelope → categories → reservation. |
| Invoice finalization | 451048 → guarded finalization row; no rank-7 work. |
| `transfer` | Hierarchy → child → categories; allocation-only movement. |
| Setup attribution | Parent/source prefix present; targets sorted but ancestry checked too late, A2R-5. |
| Amendments | Idempotency → jobs → hierarchy/account/tip → SQL function. Internal row sorting and tracer identity need correction. |
| STORY LOCK attach | Caller transaction retained; mutex and setup lock precede attachment; new-row acquisitions qualify for LO-6. |
| `create_v3_season` | Atomic scaffold/ownership/event creation present. |
| Costs/forecast reads | Financial panels use one REPEATABLE READ READ ONLY transaction; access checks precede financial reads. |
| V1 | **Not byte-identical lock sequences.** Billing advisories are reordered for V1 too, and settlement now prelocks categories before its reservation. Replay compatibility also breaks, A2R-3. |

LO-C2’s three production queries constrain child locks to the owning season. The C1/C2/C3 registry entries are removed.

## Remaining registry entries

| Entry | Actual patterns | Should remain? |
|---|---|---|
| W1 | `provider_ops._lock_linked` | Yes, narrowed to the ruled V1 begin shape. |
| W2 | `benchmark_service.BenchmarkService`, `benchmark_experiments.ExperimentBudgetService`, `experimental_world.`, `resolve_podless_create` | Yes for the ruled domain; current patterns are too broad. |
| K1 | `IdentityLocks.create_lock`, `StoryService._claim_episode` | Yes, until V1-LOCKFIX. |
| K2 | `PublishingService._mark_publishing`, `_maybe_complete_episode` | Yes, until V1-LOCKFIX. |
| `pending-ruling:NEW-1-references-claim-episode-season` | `ReferencesService._claim` | Keep the classification; rename K1b under B-1. |
| `pending-ruling:NEW-2-publishing-rearm-6a-after-6c` | `PublishingService._rearm_absent` | Keep as K3 under B-2; W1 currently shadows it. |
| W3 | No explicit registry entry; implemented through LO-6 | Preserve the own-row exemption. |
| C1/C2/C3 | Absent | Correct: none should remain classified. |

## Deviations

| Deviation | Ruling |
|---|---|
| D-1 | **Agree.** Qualification repairs the strict definer/deferred paths; pinning 0009’s existing function is sound without changing its migration bytes. |
| D-2 | **Object.** Same-table matching exceeds valid same-lock re-entrancy; A2R-13. |
| D-3 | **Agree.** Scaffold/contract adaptations fit the existing tests’ purposes. |
| D-4 | **Agree.** Lease reservation step attribution is necessary; receipt propagation remains incomplete. |
| D-5 | **Agree.** The policy seam enables the arithmetic witness; consistency with approved base-cap inputs still needs validation. |
| D-6 | **Agree.** The aggregate is not a reservation scope; excluding it from that enum is appropriate. |
| D-7 | **Agree as staged composition.** Callable/seam evidence is present; production checkpoint wiring remains future work, not demonstrated A2 behavior. |
| D-8 | **Agree to inherited regression tests.** The earlier broad A-T9 failure does not prove each individual race would detect removal of its claimed fix. |

## Bootstrap rulings

B-1 and B-2 correctly identify K1b/K3; registry naming and W1 shadowing remain unfinished.

No factual objection to B-3’s explicit waiver or B-5’s bootstrap coverage ruling. Enforce mode is the suite default, although enforcement has the gaps above.

**B-4 needs a factual qualification:** holding another row of a table does not make a new row lock re-entrant. Same-lock re-acquisition is sound; the implementation’s table-wide exemption is not.

## Minor

- `0034:167` does not independently check a first amendment’s `old_effective` against the base cap; the deferred guard also does not verify `amendment_revision` against the tip. The sanctioned function supplies these today, but privileged-write defense is weaker than documented.

## Validation performed

- Confirmed branch and unchanged reviewed HEAD; eight commits in scope.
- Compared Git blobs: **all 31 migration files, 0001–0031, are unchanged**.
- Read migrations 0032–0034, transaction implementations, tracer and acceptance tests.
- Counted acceptance tests: A-T9 **19**, A-T10 **13**, A-T11 **9**, STORY LOCK attach **4**.
- Targeted tracer unit tests: **16 passed**.
- In-memory probes reproduced stale invoice outcome, stepless recovery receipt, historical reservation hash incompatibility, provider accounting mismatch, stale summary arithmetic, registry shadowing and tracer omissions.
- `git diff --check` passed.
- No integration tests, full gate, live provider calls or database migrations were executed. Hostile-search-path behavior was reviewed statically; its PostgreSQL execution remains part of the orchestrator’s gate.
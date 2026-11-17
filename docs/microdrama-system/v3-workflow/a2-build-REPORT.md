# A2 build report — budget hierarchy, steps, cap amendments, lookup, STORY LOCK attach, Costs API

Builder: GLM (A2 build sessions 1–5). Base: `feat/a0d-gateway` @ `307a81e` (A0-D + A1 ACCEPTED).
Design: `A2-design-note.md` v1.5 (`ed10ee7`) + `LOCK-ORDER.md` v1.1 — binding.

**Status: A2: ALL PACKAGES DONE (session 5, 17 Nov — P0–P6 committed; gate + Codex review are
the orchestrator's).**

## Resume here

**(final, session 5, 17 Nov)** All packages committed on `feat/a0d-gateway`: P0 `b0efa86`,
P1 `ef438a3`, P2 `0a00cfb`, P3 `83d422b` + lint `30e2b40`, P4 `641ed7f`, P5 `bba09ca`, P6
`825bf0f` (HEAD). Nothing is left in progress; the dirty tree is empty except the `.venv`
symlink (never staged).

**(close-out, session 6, 17 Nov)** Re-verified at HEAD `825bf0f`, no changes made: the eight
commits above, clean tree, migrations 0032–0034, the tracer + its unit test, and every §10
test file (A-T9/T10/T11) present; `make lint` freshly green (ruff check + format, 662 files).
Still nothing for the builder.

Session-5 record (P6 completion over session-3/4's unverified tree):

1. Verified session-3/4's P6 work green as-is: contracts 6/6 + drift check OK (107 schemas,
   78 valid / 142 invalid examples); A-T11 9/9; A-T10 13/13.
2. Session-4 additions beyond the `wip/a2-p6-session3` snapshot were kept: the
   `SeasonCostsV3` valid + invalid (`fabricated_subscription_allocation`) example JSONs +
   manifest entries; `season_forecast`'s `plan` re-sourced to the LOCK base cap (MAX over
   EPISODE account caps — the immutable binding, not the amendable season envelope);
   `forecast_gate_blockers` (§6's blocker callable); the A-T10 file; the
   `CastLockForecastHandler` seam test.
3. Red lines via the scratch branch `wip/a2-p6-red` (the three test files committed at
   `bba09ca`, run in a throwaway worktree — no stash): contracts **red** =
   `ImportError: cannot import name 'SeasonCostsV3'` (collection error); A-T11 **red** =
   `7 failed, 2 passed` (the 2 green-at-red — receipt replay + the accrual→settlement→
   adjustment chain — test §6 dedupe requirements over pre-existing `_replay`/`apply_receipt`
   behaviour, which has no pre-A2 red); A-T10 **green at HEAD** — every behaviour it races is
   committed P2–P4 code; its red line is P4's A-T9 first run (`14 failed, 3 passed`) —
   recorded as deviation **D-8**.
4. One real failure found and fixed: `test_generated_contracts.py`'s `CORE_PAYLOADS` count
   guard still pinned 54 (A1) — bumped to 55 with the A2 §6 comment; the file 8/8 green after.
5. Suites re-run (tracer on/enforce, real PG): `tests/unit/budget` 235 passed; `tests/unit/api`
   30 passed (the legacy `/episodes/{id}/costs` route unchanged for V1); `tests/contract`
   473 passed (472 + the fixed guard); `tests/integration/v3` 213 passed; 
   `tests/integration/persistence` 155 passed (the two reformatted migration-era tests);
   `make lint` clean; drift check OK.
6. **Next: nothing for the builder.** The orchestrator runs the Codex review (A-T9..A-T11 +
   every §10 race test + tracer-on) and then the gate (`make check` + `make pilot` in a pinned
   detached checkout). Scratch branches kept for the record, never merged: `wip/a2-session1`,
   `wip/a2-p6-session3`, `wip/a2-p6-red`.

---

*(session-3 resume notes, kept for the record)*

P0–P3 committed as above. The dirty tree at session-3 resume held:

1. The session-1 P4/P5/P6 sources restored onto HEAD (`budget/*`, `core/v3_*`, `contracts/*`,
   `analytics/cost.py`, `pipeline/world.py`; diff vs HEAD ≈ the wip checkpoint's src diff) —
   **unverified**.
2. `tests/integration/v3/test_budget_hierarchy.py` (431 lines, A-T9, untracked).
3. Three post-P3 edits of unknown provenance (not in the wip checkpoint):
   - `migrations/0034` line 344: `SET search_path = pg_catalog` → `pg_catalog, public` — **edits a
     committed migration's bytes and weakens the SECURITY DEFINER pin (N2R2-3)**. Session 3 will
     test whether the strict committed version passes; if yes, revert the edit (exact line
     recorded here: `LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog AS $fn$`).
   - `tests/lock_tracer.py`: C1/C2/C3 REGISTRY entries removed (the documented P4 prep —
     LOCK-ORDER §5's last paragraph: the fixing package removes its baseline entry) plus an
     `MD_LOCK_TRACER_SEQ=1` debug flag on `record_sequence`. Kept.
   - `.venv` symlink (never staged).

**Next action:** P4 is verified green (see the P4 record and deviations D-1..D-6) and ready to
commit: 0034 body qualification + `ALTER FUNCTION` pin (D-1), tracer sqlfn re-entrancy (D-2),
A-T9 completed to 19 tests (incl. the LO-C2 mismatched-scope and SEASON-account direct-SQL
negatives), leases.py `LEASE_STEP_KEY` (D-4), A1 suite adaptations (D-3), contracts regenerated
(467 contract tests green), `make lint` green, `tests/unit/budget` 235 + `tests/integration/v3`
186→188 + persistence 155 + pipeline 46 (non-ffmpeg) + rendering 523 all green in enforce mode.
**Resume after the P4 commit at P5**: P5 is green and ready to commit (`test_story_lock_attach.py`
4/4: the handler-driven attach inside the real decision, OQ-1, N2-10, the §4 stale-parent race).
**Resume after the P5 commit at P6**: build `season_forecast` (§6, N2-12/N2R2-9: non-overlapping
committed+residual, `plan_source`/`plan_binding_sha256`, pre-LOCK setup-only view), the
`SeasonCostsV3` contract + `GET /v3/seasons/{season_id}/costs` (the N2R2-7/N2R3-5 access order:
service principals → NotFound BEFORE `require_season_access`, then workflow check; the legacy
`GET /episodes/{id}/costs` gains the V3-episode access rule), `attribute_setup_cost` (§6, no
counter moves), then A-T10 (`test_budget_concurrency.py`), A-T11 (`test_cost_ledger.py`) and the
contracts test file; the §7 command-table rows (events + responses) are already in
(`budget.cap_amended`, `season.created`).

---

*(session-2 resume log, kept for the record)*

Session 1 (16 Nov) wrote ~3.8k lines with **no commit and no report**; session 2 (this report)
started from the dirty tree per the orchestrator's resume rule (19:45Z). Nothing below
"verified" has been run yet at the time of this paragraph; each package's status is updated as
verification proceeds. Session-1 work is preserved as WIP commit `wip/a2-session1` on the
scratch branch (created by session 2 before any checkout; never merged, never stashed).

What existed on the dirty tree (all unverified at resume):

- `microdrama/tests/lock_tracer.py` (709 lines) — P0 tracer (test-only)
- `microdrama/tests/unit/test_lock_tracer.py` (230 lines) — P0 unit test
- `microdrama/tests/integration/v3/test_budget_hierarchy.py` (431 lines) — A-T9 (partial?)
- `microdrama/migrations/0032_v3_budget_accounts.sql` (76) — P1
- `microdrama/migrations/0033_v3_budget_mutex_steps.sql` (119) — P2
- `microdrama/migrations/0034_v3_cap_amendments.sql` (484) — P3
- Modified (session 1 diff, 1737 insertions / 88 deletions):
  `analytics/cost.py` (+11), `budget/billing.py` (+199), `budget/ledger.py` (+325),
  `budget/reports.py` (+12), `budget/service.py` (+717), `contracts/cost.py` (+20),
  `contracts/enums.py` (+2), `contracts/errors.py` (+12), `core/v3_gates.py` (+17),
  `core/v3_tracks.py` (+307), `pipeline/world.py` (+8), `tests/conftest.py` (+24),
  `tests/integration/persistence/test_migrations.py` (+166),
  `tests/unit/core/test_core_state_machine.py` (+5)

**Resume order (orchestrator's rule):** report first (this file) → WIP commit on scratch branch
→ verify + commit package by package (P0 bootstrap runs against `307a81e` production code) →
update this section before every commit.

**Session-2 progress log:**

- WIP checkpoint `e1b3f13` on `wip/a2-session1` created (all session-1 work, `.venv` excluded).
- P0 tracer unit test: **16 passed** at `307a81e`+tracer (red: both files absent at `307a81e`).
- Session-1's `test_core_state_machine.py` edit (+4/-1) restored for the bootstrap: one
  assertion widened from `tx_name == "Tx"` to `tx_name in ("Tx", "TracingTx")` — the tracer's
  test-only Tx subclass (LOCK-ORDER §7) otherwise fails 4 parametrized A1 tests. **Recorded as
  a deviation** (the only edit to an existing test).
- Bootstrap (record mode, `307a81e` production code) run in chunks under CPUQuota:
  U1 unit/rendering 523 passed (11:06); U2a core-part1 325 passed + 4 failed (the assertion
  above, pre-restore); U2b core-part2 232 passed; U3 publishing+story+memberships 409 passed;
  U4 review+community+references 435 passed (7:49); U5 budget+qa+workers passed (report u5.json);
  U6 registry+editing in progress; then U7a/U7b and integration chunks I1–I4.
- Session-1 code read in full (ledger/billing/service/v3_tracks/v3_gates/contracts/analytics/
  world + migrations 0032–0034 + A-T9 + A-T16 extension). Findings so far (to fix in P4/P6):
  1. **P4 real inversions introduced by session 1** (tracer will flag in enforce mode):
     `reconcile_provider_allocation_in_transaction` locks `_lease_window_reservation` (7b
     reservations) BEFORE `lock_categories`; `expire_stale` locks the due-reservation rows
     BEFORE the step/envelope/category rows; `settle_billed_lease` locks account+reservation,
     then `record_usage_in_transaction` locks step/envelope/categories below the held
     reservation. All three violate LOCK-ORDER rank 7b's within-chain order
     (account → steps → categories → reservations). Fix: reorder to lock the full 7b chain
     before any reservation row (pre-locking makes the inner helper's locks re-entrant).
  2. **P6 missing entirely**: `season_forecast`, `SeasonCostsV3`, `GET /v3/seasons/{id}/costs`,
     `attribute_setup_cost` — to be built. §7's `budget.cap_amended` event + both amendment
     commands + `create_v3_season`/`create_v3_episodes_in` exist.
  3. **A-T9 partial**: scaffold/pre-approval/isolation/A-T9 arithmetic/no-cross-step/wakeup/
     replay/stale/lookup/helper-negative tests exist; the direct-SQL negatives block, the
     N2R4-1 aggregate-amendment test and the LO-C2 mismatched-scope decision test are missing.
  4. **A-T10 (`test_budget_concurrency.py`), A-T11 (`test_cost_ledger.py`), the contracts test
     and the md_runtime conftest fixtures do not exist** — to be built.
  5. LO-C3 resolution chosen by session 1: **plan-first** (`_verify_invoice` plans 451046+451048
     before the bucket row lock, `billing.py`), keeping its unit-test caller.

Next action at resume: commit P0 (lint first), then P1: restore migration 0032 + verify
(A-T16 red at 307a81e / green at 0032) and commit; continue P2..P6 in order. Session-1 code
stays on `wip/a2-session1` (`e1b3f13`) until each package's files are verified and restored.

## Package status

| Package | Scope | Status | Commit |
|---|---|---|---|
| P0 | Lock-order tracer + bootstrap + registry (LOCK-ORDER §7, A2 §8.3a) | **DONE** — tracer verified (16 unit tests), bootstrap recorded above, REGISTRY populated (W1/W2/K1/K2/C1-C3 + 2 pending-rulings), enforce spot-check green | `b0efa86` |
| P1 | Migration 0032 (§2.1) | **DONE** — red `migrate()==[] vs ['0032']` at 307a81e (:637); green 1 passed; one session-1 negative fixed (parent-rules refusal asserted on the parentless SEASON aggregate — the set-once trigger fires first on re-parenting) | `ef438a3` |
| P2 | Migration 0033 (§2.2) | **DONE** — session-1 migration verified; A-T16 part 2 written (red without 0033, green 1 passed; full persistence suite 153 passed after extending the era tests' migration lists to the new head — the standard pattern) | `0a00cfb` |
| P3 | Migration 0034 (§2.3, §5) + tracer registration + LO-C6 body check | **DONE** — `83d422b` + lint `30e2b40`. **Session-3 post-commit fix required (see deviations D-1/D-2): the committed 0034's plpgsql trigger bodies were unqualified and could NOT execute under the definer's strict `search_path = pg_catalog` pin** — `md_apply_cap_amendment` had never actually run in any P3 test (the A-T16 part-3 tests were structural). Fixed by qualifying every 0034 body + `ALTER FUNCTION md_forbid_non_integer_numbers() SET search_path` (0009's body cannot be edited); the strict pin is kept. First successful execution: A-T9 hostile-path test (revision 1 through the runtime login under a hostile session path). | `83d422b`, `30e2b40` + P4 commit |
| P4 | Lookup, lock-chain helper, admission, §8.2 Fix rows, LO-C2/C3 | **DONE** — see the P4 record below | `641ed7f` |
| P5 | Pre-LOCK protocol + STORY LOCK attach + AR-6 activation | **DONE** — `create_v3_season` (AR-6) and the §4 attach execute and are tested through the REAL decision path: a registered STORY LOCK handler calls `create_v3_episodes_in` inside the decision transaction (§7 row 3), passing the command's binding hash (episodes carry it) and the recomputed count. `test_story_lock_attach.py` (4 tests, all green first run): the attach rides the decision's commit (episodes + tracks + SEASON aggregate + parents + steps + one revision advance); OQ-1's refusal names both numbers and writes NOTHING (no episodes, no aggregate, revision stays 0, no DECIDED event — the activation stays decidable); N2-10's count mismatch refuses; and the §4 stale-parent race — the decision parks holding the 7a mutex, the setup mutation is observed blocked on it (`pg_stat_activity`), the attach commits, and the mutation re-reads the attachment under the mutex, locks the parent and mirrors (SEASON reserved = its 1M; never detached, never skipped). | `bba09ca` |
| P6 | Forecasts + Costs data API (§6) + §7 command rows | **DONE** — `season_forecast` (plan = the LOCK base cap via MAX(EPISODE caps), `plan_source='lock_base_cap'` + `plan_binding_sha256`; pre-LOCK `phase='pre_lock'` setup-only view) + `forecast_gate_blockers` (§6's `forecast > md_effective_cap` blocker callable; the CAST_LOCK seam exercised by the `CastLockForecastHandler` test handler — see D-7) + `season_costs_v3` (one REPEATABLE READ READ ONLY tx; every §6 panel: cash/accrued/reserved separated, expired exposure in accrued + the unresolved listing, attribution rows only, step panel, provider totals replacement-aware, `subscription basis='unavailable'`, estimate/quota unknowns never COALESCEd) + `GET /v3/seasons/{season_id}/costs` (service principals → `NotFound` **before** `require_season_access`; owner check before workflow check) + the legacy `/episodes/{id}/costs` V3-episode two-step rule + `attribute_setup_cost` (allocations move no counters) + `SeasonCostsV3` contract (schema, valid + invalid examples, registry; CORE_PAYLOADS guard 54→55). §7's command rows landed with their packages: `create_v3_season` (P5, AR-6, one `season.created` event, `{season_id, replayed}` response), `approve_setup_budget`/`amend_account_cap` (P3, one `budget.cap_amended`, IdempotencyService-owned). Tests: contracts 6/6, A-T11 9/9, A-T10 13/13 — red lines under "Red/green" below | `825bf0f` |

### P4 record (session 3)

**Verified in the restored tree (code read + suites):** all three of session-2's finding-1
inversions are ALREADY fixed in the dirty tree — `reconcile_provider_allocation_in_
transaction` (step block + envelope before categories, `_lease_window_reservation` after),
`expire_stale` (7a block in season_id order, then chain before the due-reservation rows),
`settle_billed_lease` (hierarchy → account → step → envelope → categories → reservation row).
The §8.2 Fix rows are all present: `_plan_billing_advisories` (sorted LO-2 blocks) +
`_lock_budget_mutexes_for_episodes` (7a pre-acquisition); ingestion plans
451045/451046/451047; `verify_invoice_period` plans the full N2R4-2 block
(451045→451046→451047→451048→451050); `_verify_invoice` is **plan-first** (LO-C3 closed,
keeping its test caller); `resolve_billing_recovery` = 451049 → hierarchy; `release` and
`record_usage_in_transaction` prepend the hierarchy. LO-C2 ancestry-constrained queries
verified in `lock_scope_track`, `_lock_extension`, `open_gate`.

**Red → green (A-T9, `tests/integration/v3/test_budget_hierarchy.py`):**

- red (restored tree, first run): `14 failed, 3 passed` — root cause: 0034's unqualified
  trigger bodies (`function md_jsonb_has_non_integer(jsonb) does not exist` inside the
  definer path); then, after the fix, tracer LO-1 false positives on the sqlfn registry,
  `approved_scope_hash` NULL on LOCK episode inserts, StaleRevision not translated, and
  test-arithmetic bugs (FAKE_PRICE_AS_OF past-expiry, category/step capacities).
- green: `18 passed` (17 session-1 tests completed + the new LO-C2 mismatched-scope test).
  The A-T9 arithmetic now runs the design's numbers exactly: setup **committed** 30M (a real
  hold, not just an approval), 7 episodes × 9M spread over steps 5–9 (season-wide step caps
  of 2M×count make single near-cap holds inadmissible at step level — the holds must
  spread), committed asserted 93M, the 8th episode's hold refused with
  `season envelope exhausted` at level 4 while each child still caps at 10M.
  N2R4-1: envelope filled exactly to 20M (setup 1M + 2×9.5M), a 0.2M hold refused at
  level 4, SEASON amendment (deltas '{}'/'{}', allocations verified zero) to 22M, the same
  hold then admits.

**Suites:** `tests/unit/budget` 235 passed (enforce); `tests/integration/v3` 186 passed
(enforce, includes A-T9 18 + A1's lock_order/commands/decision suites). Rendering + pipeline
suites re-run after the lease-step change (see D-4).

## P0 bootstrap (at `307a81e`, before any A2 change)

Run: `MD_LOCK_TRACER=record` over the unit + integration suites, chunked under
`systemd-run -p CPUQuota=45%` (reports under `/tmp/claude-0/a2-build-basetemp/bootstrap/`).
**Coverage:** unit 3166/3227 passed (the 61 deselected are `ffmpeg`-marked `tests/unit/editing`
modules — real encodes exceed the 10-minute command window under the CPU quota; editing owns no
lock sites beyond single `episodes` row locks, `editing/service.py:650/693/1042`); integration
`v3` 168, `persistence` 151, `pipeline` 46 (non-ffmpeg), `llm_gateway`+`scaffold`+`script_maker`
99 — all passed. **Gap (recorded):** `tests/integration/validation` (70 tests) and the
`ffmpeg`-marked pipeline modules could not complete a traced run inside the command window
(media-subprocess tests); their lock surfaces (budget concurrency, identity lock, publish
faults) are the same call sites already traced via the unit suites and `integration/v3`.

**10,354 violation events → 169 distinct signatures → classified:**

| Class | Signatures (innermost caller, rule) | Evidence shape |
|---|---|---|
| **W2** | `benchmark_service.BenchmarkService._lock_gate_rows` (LEAF+LO-1 ×4), `.sweep` (LEAF), `.resolve_create` (LEAF+LO-1 ×2), `benchmark_experiments.ExperimentBudgetService.reserve_linked` (LEAF), `ledger.lock_reservation` (LEAF, benchmark callers only), `billing.BillingRepository.resolve_podless_create_in_tx` (LO-1 ×2, LO-2) | L18/L19 (7b) held, then L35 leaves, then L25/L24 (6c) and L15 (6b) — the legacy benchmark order; lease before operation; see the W2 table below |
| **W1** | `provider_ops._lock_linked` (LO-1 ×2, 414 events) | `advisory:md-job`/`md-reservation` (6a) acquired while `reservations … FOR SHARE` (7b) is held — V1 `begin`'s shape |
| **K1** | `identity_lock.IdentityLocks.create_lock` (LO-1, 15), `service.StoryService._claim_episode` (LO-1, 50) | `seasons` locked while `episodes` held |
| **K2** | `service.PublishingService._mark_publishing` (LO-1, 185), `._maybe_complete_episode` (LO-1, 154) | `episodes` locked while `platform_posts` held |
| **C1** | `billing.BillingRepository._ingest_in_transaction` (LO-1/LO-2: 451045/451046 after held 451050, 451046 after 451047), `service.BudgetService.reconcile_provider_allocation_in_transaction` (LO-2/LO-1: 451047 after held 451050/budget rows + unsorted 451047 keys, ~230 events) | the `#6 → #7 → #6` ingestion cycle (N2R2-4) |
| **C2** | `service.BudgetService.record_provider_invoice_verification_in_transaction` (LO-1/LO-2: 451048 after held 451047/451050), `billing.BillingRepository._verify_invoice.<locals>.operation` (**LO-3**, 1 event) | verification's outer `#6 → #7 → #6` + LO-C3's unguarded bucket row |
| **C3** | `billing.settle_billed_lease` via `ledger.lock_categories` (LO-1 7b-chain: categories after reservations, 14 events) | settle's child→reservation→record_usage(categories) inversion |
| **NEW-1** (pending) | `service.ReferencesService._claim` (LO-1, 48) | `seasons` locked while `episodes` held — the **K1 shape at a call site K1 does not name** |
| **NEW-2** (pending) | `service.PublishingService._rearm_absent → provider_ops.resubmit_allowed → _lock_linked` (LO-1, 7) | `md-job` advisory (6a) acquired while `provider_operations` (6c) and `platform_posts` (4) held — rank 4 → 6c → 6a |

No LO-5 (upgrade) violations. All classifications are in the tracer `REGISTRY`
(`tests/lock_tracer.py`); the enforce-mode spot check on
`tests/unit/budget/test_budget_billing_reconciliation.py` passes (7 passed) — classified items
record without raising, nothing unclassified fires there.

## W2 benchmark table

Every benchmark-domain sequence shape (5,500 traced sequences, 34 shapes; representative
canonical shapes below — `K` = a concrete key, `-` = no key parameter) and the shared-lock
table the orchestrator rules from:

| Lock id | Target | Benchmark-domain takers | Ranked (non-benchmark) paths that also take it |
|---|---|---|---|
| **L15** | `seed:451051` | `BenchmarkService.resolve_create`, `BillingRepository.resolve_podless_create_in_tx` (the canonical wrapper — itself in the W2 domain) | **none outside the W2 domain** |
| **L18** | `budget_accounts` | `_lock_gate_rows` (via `ledger.lock_account`, 2,540 events domain-wide) | `ledger.lock_account` (every budget path: reserve/release/expire/usage/settle/reconcile/amend), `billing.settle_billed_lease` |
| **L19** | `budget_category_allocations` | `_lock_gate_rows` (via `ledger.lock_categories`) | `ledger.lock_categories` (every budget path) |
| **L20** | `reservations` | `_lock_gate_rows` (465), `ExperimentBudgetService.reserve_linked` (256), `sweep` (53) | `ledger.lock_reservation` (505), `provider_ops.begin` FOR SHARE (144), `_lease_window_reservation` (44), `expire_stale` (20), `settle_billed_lease` (14), `_release_like_budget` |
| **L24** | `provider_operations` | `_lock_gate_rows` (465) | `provider_ops._lock` (567), `comfy_jobs._mark_unknown/_finish_failure/resolve_unknown_operation` (61) |
| **L25** | `pod_leases` | `_lock_gate_rows` (465), `resolve_create` via the wrapper (17+26) | `leases.*` (≈800 across 15 sites), `billing.resolve_podless_create_in_tx` (26), `finality._schedule_retry` (26), `janitor.*` (22) |

Canonical W2 sequence shapes (the deviation W2 describes):

1. `budget_accounts → budget_category_allocations → benchmark_experiments →
   benchmark_acquisitions → pod_leases → benchmark_dispatch_slots → benchmark_samples →
   reservations → provider_operations → benchmark_uploads` — 7b (L18/L19) **before** 6c
   (L25 before L24), L35 leaves interleaved (965 + 51 + 424 + … events).
2. `… benchmark_acquisitions → seed:451051 → pod_leases → (re-entrant) → budget_accounts →
   budget_category_allocations → reservations` — `resolve_create` + the wrapper: L15 (6b)
   acquired **after** 7b rows are held (16 events).
3. Multi-experiment repeats of (1) in `sweep` (189/171/54/31-event shapes).

The wrapper `resolve_podless_create_in_tx` itself follows `6b → 6c → 7b` internally; the W2
deviation arises composed (called under benchmark-held L18/L19). No non-W2 ranked path takes
L15 at all.

## Pending rulings

| Id | Item | Evidence |
|---|---|---|
| `pending-ruling:NEW-1-references-claim-episode-season` | `ReferencesService._claim` locks `episodes` then `seasons` — the K1 defect shape at a call site LOCK-ORDER §5's K1 does not name | 48 LO-1 events, unit suite (`tests/unit/references`); stmt `SELECT * FROM seasons WHERE id = %s FOR UPDATE` while the episode row is held |
| `pending-ruling:NEW-2-publishing-rearm-6a-after-6c` | `PublishingService._rearm_absent → resubmit_allowed` takes `platform_posts` (4) → `provider_operations` (6c) → 6a advisories — 6a after 6c, and rank 4 before 6 unproblematically, but 6a must precede 6c per §2 | 7 LO-1 events, `tests/unit/publishing` (`test_timeout_not_created_rearms_and_resubmits` et al.) |

Both are recorded-only (never raised, never marked safe) until the orchestrator rules; they
landed in the tracer REGISTRY as `pending-ruling:*`.

## Red/green lines per §10 test

| §10 test | Red (without the package's code) | Green |
|---|---|---|
| A-T9 `test_budget_hierarchy.py` | at session-3 restore: `14 failed, 3 passed` — 0034's unqualified definer-path bodies (`function md_jsonb_has_non_integer(jsonb) does not exist`), then tracer sqlfn LO-1 false positives, `approved_scope_hash` NULL on LOCK inserts, untranslated `StaleRevision`, test-arithmetic bugs (P4 record) | `18 passed` (P4, `641ed7f`) |
| A-T16 part 1 (0032) | at `307a81e`: `migrate()` returns `[]` vs `['0032']` (P1) | `1 passed` (P1) |
| A-T16 part 2 (0033) | the era tests' migration lists end at 0031 — 0033 absent (P2) | `1 passed`; persistence suite 153→155 green (P2; re-run 155 in P6) |
| A-T16 part 3 (0034) | structural-only until P4: the committed 0034 could not execute (D-1); first real execution = the hostile-search-path amendment in A-T9 | green inside A-T9 (P4) |
| A-T10 `test_budget_concurrency.py` | **inherited** — green at HEAD `bba09ca` (13/13) because every raced behaviour is committed P2–P4 code; the underlying red is A-T9's first run above (D-8) | `13 passed` (13 race cases incl. LO-C6 caller-vs-function and the N2R4-2 multi-bucket verification) |
| A-T11 `test_cost_ledger.py` | at HEAD (scratch branch `wip/a2-p6-red`): `7 failed, 2 passed` — the 2 green-at-red (receipt replay, accrual→settlement→adjustment chain) assert §6 exactly-once requirements over pre-existing `_replay`/`apply_receipt` behaviour that has no pre-A2 red line | `9 passed` |
| contracts `test_v3_budget_contracts.py` | at HEAD: `ImportError: cannot import name 'SeasonCostsV3'` (collection error) | `6 passed` + drift check `107 schemas, 78 valid and 142 invalid examples; OK`; full `tests/contract` 473 passed after the CORE_PAYLOADS guard bump 54→55 |
| STORY LOCK attach (§4, extra-§10) | OQ-1 refusal + N2-10 count-mismatch asserted write-nothing from the first run; P5's tests were green first run against the real decision path (P5 record) | `4 passed` (P5, `bba09ca`) |

## Transaction inventory (mutation → rank sequence → writes)

As built and verified (§8.2's table, with each row's verification):

| Mutation | Rank sequence as built | Writes | Verified by |
|---|---|---|---|
| `reserve` (V3) | policy → `7a {season}` → `7b: SEASON → child → step → categories` → replay read → checks → atomic tail | `reservations`; step/category/account mirrors (envelope + parent); spill `budget_transfers` + allocations; cleanup `cost_overruns`/`overrun_micro_usd`/blocked flags | A-T9 admission matrix; A-T10 reserve-vs-reserve/amendment |
| `release` | `7a` → `7b: SEASON → child → categories → reservation` | reservation state; counters | A-T10 interleaved siblings |
| `expire_stale` | `7a {every season, id asc}` → per account (id order) `7b: SEASON → child → categories → reservations` | `reserved → accrued`; counters | A-T10 multi-season expiry; A-T11 expired-exposure bucket |
| `record_usage_in_transaction` / `_record_gpu_interval` | `7a` → `7b: SEASON → child → categories → linked reservation` | `charges`; counters | A-T11 panels; A-T10 late billing |
| `settle_billed_lease` | `7a` → `7b: SEASON → child → reservation` (hierarchy prepended before the old child-first order) | settlement `charges`; counters | A-T10 settle-vs-reserve inversion test |
| billing ingestion (per pod) | `6b: 451045 → 451046 {sorted} → 451047 {sorted}` → `6c` rows → `7a {seasons sorted}` → `7b` | billing query/bucket/allocation rows; `charges` + counters via reconcile | A-T10 competing ingestion; invoice-vs-ingestion |
| `verify_invoice_period` | `6b: 451045 → 451046 → 451047 → 451048 → 451050` (sorted multi-key blocks) → `6c` evidence/bucket rows → `7a` → `7b` | period evidence; verified revisions; verifications; `charges` + counters | A-T10 invoice-vs-ingestion; N2R4-2 multi-bucket with reconciliation |
| `_verify_invoice` | **plan-first** (`6b: 451046 + 451048 → 6c guarded bucket row`), test caller kept — LO-C3 closed | dispute/verification rows for one bucket | A-T10 `_verify_invoice` vs competing ingestion |
| `resolve_podless_create` | `6b: 451051` → `6c: pod_leases` → `7a/7b` via `record_usage`; the wrapper stays in the W2 domain (no new caller joined) | resolution; lease window; event; BILLED-0 charge; counters | W2 table (P0 bootstrap); unchanged |
| `resolve_billing_recovery` | `6b: 451049` → `7a` → `7b: SEASON → child → categories → charge` | recovery charge; resolution; counters | A-T10 recovery-vs-reserve |
| `reconcile_provider_allocation_in_transaction` | standalone `6b: 451047` → `6c` guarded → `7a` → `7b: SEASON → child → categories → lease-window reservation`; composed: rides the caller's LO-2 plan | `charges`; counters | A-T10 ingestion/verification races |
| `record_provider_invoice_verification_in_transaction` | `6b: 451048` → `6c` guarded finalization row (no rank-7) | finalization row | A-T11 chain |
| `transfer` | `7a` → `7b: SEASON → child → categories` | `budget_transfers`; allocations; counters | A-T9 (no unfunded transfer on cleanup admission) |
| `attribute_setup_cost` (V3, new) | `7a {season}` → `7b: SEASON → source (setup) → targets {id order}` | `cost_allocations` rows only — no counters | A-T11 setup-counted-once |
| `approve_setup_budget` / `amend_account_cap` (new) | `1 {idempotency}` → `5 {job rows}` → `7a` → `7b: SEASON → account → amendment tip → steps → categories (baseline captured)` → amendment insert + revision advance → deltas → job UPDATE | `account_cap_amendments` (+`category_baseline`); `amendment_revision`; step caps; allocations; `jobs.run_after` | A-T9 amendment negatives/replay; A-T10 reserve-vs-amendment; LO-C6 |
| STORY LOCK decision + attach (new) | A1 §5 order (`1 → 2a → 4 → inserts → 3`, W3) → `7a` → `7b: setup → SEASON create → parent set → episode accounts → steps` | `SEASON`; `parent_account_id`; `EPISODE` accounts; `budget_steps` | P5 stale-parent race (pg_stat_activity) |
| `create_v3_season` (new) | `1 {idempotency}` → A1 creation order (`4 seasons` + `2a season_tracks` + owners link) → `7a/7b` inserts (mutex + SEASON_SETUP base 0) | seasons; `season_tracks(IDEA)`; mutex; `SEASON_SETUP`; `season_owners` | P5; commands suite |
| read-only Costs (`season_costs_v3`, `season_forecast`, `forecast_gate_blockers`) | one REPEATABLE READ READ ONLY tx; no locks beyond snapshot | none | A-T11 panels/forecast/blocker |
| V1 paths | helper no-op (no mutex row): byte-identical lock sequences | unchanged | unit/budget 235; unit/api 30 |

## Deviations

- **D-1 (0034 bytes edited after the P3 commit).** The P3-committed 0034 could not
  execute: its plpgsql guard bodies (`md_budget_account_rules` replacement, guards 1/2/4,
  `budget_steps_cap_amendment_only`) referenced tables/functions unqualified, which do not
  resolve under `md_apply_cap_amendment`'s mandated `SET search_path = pg_catalog` pin —
  and the deferred guard fires at COMMIT under the *caller's* session path (the hostile-
  path test commits under `search_path = hostile`). P3's green was structural (the
  function had never run). Fix: qualify every 0034 body + pin 0009's
  `md_forbid_non_integer_numbers` via `ALTER FUNCTION … SET search_path = pg_catalog,
  public` (0009's bytes are immutable; the alternative — relaxing the definer pin to
  include `public` — contradicts N2R2-3's "pinned trusted search path" ruling; the found
  dirty-tree edit doing exactly that was reverted). The migration is this build's own,
  unmerged, never applied outside ephemeral test DBs; the migrator's checksums re-derive
  from file bytes at template build. A new migration (0035) was not an option (the brief
  allocates 0032–0034 only).
- **D-2 (tracer sqlfn re-entrancy).** `tests/lock_tracer.py`'s re-entrancy predicate
  required kind+key equality, so a `md_apply_cap_amendment` call's registered sequence
  (templated targets, no keys) never matched the caller's pre-locked rows — LO-1 false
  positives on every amendment. Fixed: a sqlfn acquisition on a table the transaction
  already holds is re-entrant (Postgres no-ops same-xact row locks; the function's
  internal order stays pinned by the LO-C6 `pg_get_functiondef` test).
- **D-3 (two existing A1 test files edited).** `test_commands.py::test_a2_a3_b_gated_
  commands_refuse_without_writes`: `create_v3_season` is AR-6-activated (a service
  principal now refuses `Unauthorized` before any write; `create_v3_episodes` is no
  longer a principal-facing stub — it became the tx-level LOCK helper). `test_lock_order.
  py`: its four direct season seeders gain the A2 budget scaffold (`_seed_a2_budget_
  scaffold`: mutex + SEASON aggregate + zero categories + production steps + episode
  parents) and `_seed_lease`'s raw reservation carries `step_key='step_05'` — 0033 makes
  step keys mandatory for V3 reservations and `lock_budget_hierarchy` treats a
  mutex-less season as corruption, both by design. The tests' gate-mechanics intent is
  unchanged.
- **D-4 (`rendering/leases.py` gained `LEASE_STEP_KEY`).** 0033 requires every V3
  reservation to name a budgeted step; the lease claim and the shutdown-stop reservation
  are reservation writers. `_episode_step_key()` reads the episode's season version
  (V3 → `step_05`, the production GPU step; V1 → None, byte-identical behaviour). Red
  line: `test_a1v2_transfer_takes_the_destination_track_before_the_old_lease` failed with
  `v3 reservations must name a budget step` before the change. Phase B's step split may
  name the lease step precisely.
- **D-5 (test arithmetic helpers in A-T9).** The design's A-T9 arithmetic assumes
  episodes can hold ~US$9 of production; the DEFAULT CostPolicy allocates US$2.50 to GPU
  (spill cannot cover the rest), and season-wide step caps (2M×count) cap any single
  step. `create_v3_episodes_in`/`_attach_budget_at_story_lock` therefore gained a
  `cost_policy` seam (mirroring `per_episode_base_cap_micro_usd` — "categories per
  policy", §4 step 5) and the tests spread episode holds over steps 5–9. `binding_hash`
  became an explicit parameter: a V3 episode carries the LOCK binding's sha256 (the
  season row's `approved_scope_hash` is NULL until a decision approves an activation —
  the direct-call test path must supply it; the real handler passes the activation's
  hash).
- **D-6 (`BudgetScopeKind.SEASON` removed).** Session-1 had added it to the contract
  enum; §2.4 adds only `SEASON_SETUP`. `AccountRow.scope_kind` is a plain string, so the
  account kinds need no enum member; the aggregate-takes-no-reservations rule is enforced
  by the enum's absence + 0033's account-kind guard (direct-SQL reservation on a SEASON
  account refuses), asserted in A-T9.
- **D-7 (the §6 forecast checkpoints ship as a callable + seam test, not a wired production
  handler).** A1's production composition registers **zero** gate handlers by design
  (`build_v3_decision_service`, `core/v3_gates.py:738-754` — `validate_for_production` refuses
  test-injected handlers; handler composition is A6's). A2 therefore ships
  `forecast_gate_blockers(tx, season_id)` (`budget/reports.py`) as the blocker callable both
  checkpoints inject: a CAST_LOCK handler's `conditions(tx, binding)` calls it (exercised by
  A-T11's `CastLockForecastHandler`, which registers through the same registry protocol and
  asserts the gate refuses with the "raise the cap or cut scope" blocker above the effective
  cap), and the V3 render lane's admission injects it at first dispatch (A3's composition —
  §8.2 has no A2 render-admission transaction row). No production path was modified to install
  a handler; the forecast is evaluated live at every call (never cached, N2-12).
- **D-8 (A-T10's red line is inherited, not fresh).** At HEAD `bba09ca` (all P2–P4 code, no
  P6) the entire A-T10 file passes: 13/13. Every behaviour it races — the mutex, steps,
  amendments, the §8.2 lock fixes, cleanup admission — is P2–P4 production code whose red lines
  are recorded under P4 (A-T9's first run: `14 failed, 3 passed`). A fresh red would require
  reverting committed packages, which the resume rule forbids; the file is a new concurrency
  regression net over already-red-lined behaviour. Red evidence: scratch branch
  `wip/a2-p6-red` (the three P6 test files committed at `bba09ca`, run in a throwaway
  worktree).

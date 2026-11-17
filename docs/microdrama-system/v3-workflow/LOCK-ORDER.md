# Drama Box v3 — global lock order (normative)

Owner: Opus orchestrator, v1.3, 17 Nov 2026 (v1.2 + the A2 review rulings A2R-6 / A2R-13, §10). Inputs: `lock-factmap.md` (lock ids L1–L39, paths
P1–P19 / PN1–PN10, conflicts C1–C8, all cited at `feat/a0d-gateway` `307a81e`), phase-A spec §6,
`codex-a2-r4.md`.

**Authority.** This file is the single lock order for phases A–G. It keeps phase-A §6's ranks #1–#7
and fills in the order *inside* them. It **replaces A2 note §8.1**. A1 §9, A3 §7 and A6b §8 stay
valid where they agree with it; where they differ, this file wins. Design notes and briefs **cite
ranks from here and do not restate the order**. Changes need an orchestrator ruling recorded in §8.

Why one file: four A2 review rounds each fixed one ordering and broke another, because the order
lived in several sections and every new path re-derived it. From here on, rank numbers are the only
vocabulary, and a test-suite tracer (§7) checks every transaction against them.

## 1. Rules

- **LO-1 Monotonic.** Within one transaction, every *waiting* lock acquisition has a rank ≥ every
  lock already held. Within one rank, keys are taken in the stated order (§2).
- **LO-2 Plan first.** A transaction that needs several rank-6b advisories takes **all** of them
  before its first rank-6c or rank-7 lock. Each family is a sorted block of the keys the transaction
  may need (several keys per family allowed). Inner helpers called inside that transaction reuse the
  plan and take nothing new from rank 6b. Taking a 6b key you already hold is a re-entrant no-op, not
  a violation.
- **LO-3 Guards.** A lock listed in §3 as guarded may be taken at any point once its guard is held
  in the same transaction. This holds because every acquirer of the guarded lock takes the guard
  first (the tracer checks that), so the guarded lock can never be the second edge of a cycle.
- **LO-4 Non-waiting acquisitions** (`SKIP LOCKED`, `NOWAIT`, `pg_try_advisory*`) are exempt from
  LO-1 *as acquisitions*, but the lock counts as held for every later check.
- **LO-5 No upgrades.** Never take `FOR UPDATE` on a row this transaction already holds `FOR SHARE`
  or `FOR KEY SHARE`; take the strongest mode first.
- **LO-6 Own rows.** Locking a row this transaction itself inserted cannot wait and is exempt.
- **LO-7 Rank 0 is outside transactions.** Session advisories, process locks and file locks (§2
  rank 0) are taken before the transaction begins and released after it ends. No rank-1+ lock is
  ever held while waiting for a rank-0 lock. In-process `threading.Lock`s (L36, L37) are leaves: never
  held across a database call.
- **LO-8 Implicit locks.** `UPDATE` / `DELETE` on a ranked table targets only rows this transaction
  has already locked explicitly, or rows protected by the same guard. Not traced; code review checks it.

## 2. Ranks

| Rank | Lock (fact-map id) | Order inside the rank | Notes |
|---|---|---|---|
| **0** | Session / process / file locks: L3, L4 first-boot seed; L16 scheduler singleton; L38 worker name lock; L39 Nano Banana inode lock | — | LO-7. Each on its own connection or outside the DB. |
| **1** | Command idempotency row, `idempotency_records` (L31) | `(scope, idempotency_key)` | phase-A #1 |
| **2a** | `season_tracks` (L27) | `season_id` ascending | phase-A #2; guard of 2b and 3 (§3) |
| **2b** | `season_extensions` (L28) | `id` ascending | phase-A #2 |
| **3** | `episode_tracks` (L29) | `id` ascending | phase-A #3 |
| **4** | Scope domain rows (L30): `seasons` → `episodes` → `gate_activations` → `management_actions` / approvals → `platform_posts` (L33) | each table by `id`; **season before its episodes** | phase-A #4. `platform_posts` after its episode (LO-C5) |
| **5** | `jobs` (L26) | `id` ascending | phase-A #5. Claims use `SKIP LOCKED` (LO-4) |
| **6a** | Provider-op advisories, tag 0: `md-job:{job_id}` (L5) → `md-reservation:{reservation_id}` (L6) | job, then reservation | phase-A #6 |
| **6b** | Billing advisories, seed order **451045 (L9) → 451046 (L10) → 451047 (L11) → 451048 (L12) → 451049 (L13) → 451050 billing key (L14) → 451051 (L15)** | each family a block, keys as text ascending | phase-A #6; LO-2 |
| **6c** | Billing / provider rows: `runpod_billing_queries` (L21) → `runpod_billing_buckets` (L22) → `runpod_billing_budget_postings` / `_budget_finalizations` (L23) → **`provider_operations` (L24) → `pod_leases` (L25)** | each table by identity | phase-A #6: operations before leases (N2R4-3) |
| **7a** | **Every** `season_budget_mutex` the transaction needs (L17) | `season_id` ascending | phase-A #7; all mutexes before any 7b lock of any season |
| **7b** | Per season, in `season_id` order: `SEASON` account (L18) → child accounts (L18) → `budget_steps` → `budget_category_allocations` (L19) → `reservations` (L20) | children by `id`; **production steps by `step_key`, then the `episode_production` envelope row** (v1.3, A2R-6: the code's consistent order is made normative); categories by category; reservations by `id`. Every multi-row lock query in this rank, including those inside SQL functions, has an `ORDER BY` matching this order. A transaction spanning several seasons, such as `expire_stale`, takes complete per-season blocks in `season_id` order, with accounts by `id` inside each block | phase-A #7. `charges` / receipts are inserts, last |

## 3. Guards (LO-3)

| Guarded lock | Guard | Why it's sound |
|---|---|---|
| L28 `season_extensions`, L29 `episode_tracks` | the L27 row of the **owning** season | every path takes the season's L27 first. The child-lock query must be constrained to that season (e.g. `… JOIN episodes e … WHERE et.episode_id=%s AND e.season_id=%s FOR UPDATE OF et`), so a mismatched scope locks nothing and is refused (LO-C2). The L28 / L29 relative order inside one season is then free. |
| L21 query rows | L9 (451045, same `query_id`) | billing code locks a query row only under its advisory (`billing.py:256→260`) |
| L22 bucket rows | L10 (451046, same bucket identity) | `billing.py:297→302`. `_verify_invoice` (`billing.py:412-414`) violates this today; the A2 build fixes it (LO-C3) |
| L23 posting rows / finalization rows | L11 (451047) / L12 (451048) | `service.py:627→631`, `:745→748` |

A guarded row may be locked after rank-7 work: for example, ingestion's per-bucket row lock after the
previous bucket's budget chain. Its 6b advisory is still mandatory up front under LO-2.

## 4. Leaf families

Each leaf family is taken alone or at the end of a transaction. **No ranked waiting acquisition may
follow a leaf lock.**

| Family | Paths |
|---|---|
| L1 migrator advisory | P17 (DDL transactions) |
| L2 outbox advisory → `domain_events` rows | P16; A6a adds intent / attempt inserts only |
| L7 / L8 seed-0 advisories → L32 `v2_contract_documents` | P11, P12; also L32 after rank 4 in V1 review (P19) |
| L14 under the **preflight** key `keyframe-preflight:*` | P13. Same seed as the billing key but disjoint inputs (C8). A hash collision can only make one wait for the other, never a cycle, because preflight takes nothing else. |
| L34 `rate_limit_buckets` | P18 |
| L35 benchmark E/A/D/S/R rows | P15, only inside W2's scope |

## 5. Waivers (each one is exact; anything else needs a ruling)

| # | Path | Deviation | Why no cycle | Condition the tracer or tests check |
|---|---|---|---|---|
| **W1** | V1 `provider_ops.begin` (P5) | reservation FOR SHARE (7b) before 6a | The `md-reservation` key belongs to the same V1 reservation. The only other 6a holders are begin / resubmit / V3 begin, and none waits on that V1 row in a conflicting mode. Budget paths never take 6a. | V3 begin / rearm follow PN8 (6a → 6c → 7b). No path other than begin / resubmit takes 6a. |
| **W2** | The T031 benchmark domain: every transaction in `pipeline/benchmark_service.py` (its §6.1 order) and the canonical `BillingRepository.resolve_podless_create` wrapper | Legacy order: 7b account → categories → benchmark rows → 6b 451051 → lease → reservations → provider operations (`_lock_gate_rows`, `benchmark_service.py:423`). That puts 7b before 6, and lease before operation. | **Ruled 17 Nov (§10 B-3): accepted as a waiver, not proven cycle-free.** L15 (451051) is taken only inside this domain. A cycle on the shared L18–L20 / L24 / L25 rows is possible against ranked 6c → 7b paths, for example billing ingestion or settlement of a benchmark pod, but only on benchmark-owned rows. Postgres aborts one side with SQLSTATE 40P01 and rolls it back whole. No partial money write is possible, and the loser retries: the benchmark sample is re-run by the attended operator, and ingestion is re-run on its next cycle. | Call-site scoped to that module and wrapper. Phase D's production render adapter follows the ranks; no new caller may join this domain. |
| **W3** | A1 STORY LOCK decision (PN7) | rank 3 after rank 4 | It locks only `episode_tracks` rows it inserted itself (LO-6). | The tracer exempts rows inserted in the same transaction (see §7) |

**Known defects, not waivers** (K1, K1b, K2 and K3 are all fixed by the Small package V1-LOCKFIX after the A2 build, with race tests; until then the tracer registry lists them under their defect ids, never as safe):

- **K1** (LO-C1): V1 `IdentityLocks.create_lock` (episode → season → sibling episodes, `identity_lock.py:116,242`) vs `StoryService._claim_episode` (episode → season, `story/service.py:746`), cycle `S → ep2 → S`. Fix: resolve the immutable season, take the season row before any episode row in both, including the review caller's first episode lock. Test: episode-1 approval vs episode-2 claim.
- **K2** (LO-C5): publishing submit / poll outcome transactions lock `platform_posts`, then the episode (`publishing/service.py:775,896`). Fix: episode first, then the post.
- **K1b** (A2 bootstrap NEW-1, §10 B-1): `ReferencesService._claim` locks the episode, then the season. This is K1's shape at a call site K1 does not name (48 tracer events, `tests/unit/references`). Fix: season row before any episode row, as in K1. Test: a reference claim raced against a K1 caller on the same season.
- **K3** (A2 bootstrap NEW-2, §10 B-2): `PublishingService._rearm_absent → resubmit_allowed → _lock_linked` takes `platform_posts` (4) → `provider_operations` (6c) → the 6a `md-job` / `md-reservation` advisories. That is 6a after 6c, and it can cycle against `begin` (6a → 6c) on the same job. Fix: plan-first. Derive the keys from the post's job, take the 6a advisories before any 6c row, then the operation. Test: rearm raced against `begin` on one job.

Existing inversions the A2 build **fixes** (not waived): C1 / C2 ingestion and invoice verification
(LO-2 plan), C3 `settle_billed_lease` and `resolve_billing_recovery` (7a + 7b hierarchy before the
child), C7 `expire_stale` (7a for every season first). C5 (job vs track) is resolved by phase-A §6's
"track first" plus A3 §7; C4 is resolved by §2 rank 6c; C6 is W1; C8 is a leaf.

## 6. Rulings on Codex A2 R4 (adopted as written)

- **N2R4-1 (BLOCKING), SEASON baseline.** Adopt Codex's replacement. For `SEASON`, store
  `category_baseline='{}'`, require empty category deltas, and verify that its category allocations
  stay zero. Capture the full locked baseline only for spending accounts. Test: an aggregate-cap
  amendment followed by a child admission using the larger envelope.
- **N2R4-2 (BLOCKING), verification plan.** `verify_invoice_period` takes, under LO-2, every 451045
  synthetic-query key, every 451046 bucket key, **every 451047 allocation key** its inner
  reconciliation may post, every 451048 finalization key and its 451050 period key. Each family is a
  sorted block, and each family may hold several keys. Inner ingestion, reconciliation and
  finalization reuse the plan. Test: multi-bucket verification with reconciliation active, against
  competing ingestion.
- **N2R4-3 (SHOULD-FIX), stage 2.** Rank 6c puts `provider_operations` before `pod_leases`. Outside
  the W2 benchmark domain (lease → reservation → operation), no path at `307a81e` is known to lock both;
  the tracer bootstrap confirms that.
- **A3 errata (fact map §4).** A3 §7 calls the 451047 / 451048 / 451049 sites
  `pg_try_advisory_xact_lock`. At `307a81e` they are the blocking `pg_advisory_xact_lock`
  (`budget/service.py:627,745,777`). A3's build must not rely on try semantics there.

## 7. Enforcement: the lock-order tracer (the first step of the A2 build)

A **test-only** fixture, never imported by production code, wraps the transaction object used by the
integration suite and records each explicit lock statement:

- `SELECT … FOR UPDATE | FOR NO KEY UPDATE | FOR SHARE | FOR KEY SHARE [OF alias] [SKIP LOCKED | NOWAIT]`.
  Resolve the table from `FROM` / `JOIN` aliases.
- `pg_advisory_xact_lock` / `pg_try_advisory_xact_lock` with `hashtextextended(…, seed)`. Classify by
  seed, and for seed 0 / 451050 by the key prefix (`md-job:`, `md-reservation:`, `review-intake:`,
  `story-v2:`, `keyframe-preflight:`).

For each transaction the tracer applies LO-1 (ranks and within-rank key order where the key is a
statement parameter), LO-2, LO-3 (the guard family is held), LO-4, LO-5, §4 leaves and §5 waivers.
For a guarded lock it checks the **specific** guard: it resolves the episode's or extension's
  season with a plain read and requires that season's L27 to be held (LO-C2). **Lock-taking SQL
  functions** (e.g. `md_apply_cap_amendment`) are registered with their declared internal sequence; a
  call counts as acquiring that sequence, and a test compares each declaration with a parse of the
  function body from `pg_get_functiondef` (LO-C6). Waivers and known defects are a registry keyed by
  call-site qualname. A violation fails the test, naming the
transaction, the held set and the offending statement. For LO-6, the tracer records the ids returned
by `INSERT … RETURNING` and exempts later locks on them. Turn the tracer on for the whole unit +
integration suites in `make check`.

**Bootstrap.** The first run is on `307a81e` before any A2 change. Every violation it reports is
either one of C1–C8 / W1–W3 / K1–K2, or a new finding that goes to the orchestrator. It must not be silently
waived. Record the run in the A2 build report.

## 8. Change log

| Version | Date | Change |
|---|---|---|
| 1.0 | 16 Nov 2026 | First version, from `lock-factmap.md`; replaces A2 §8.1; rules N2R4-1 / 2 / 3 |
| 1.1 | 16 Nov 2026 | Codex critique (`codex-lock-order-critique.md`) LO-C1..C6 all accepted (§9): W4 → known defects K1 / K2; W2 rescoped and unproven until the bootstrap; `platform_posts` into rank 4; guard identity; `_verify_invoice`; SQL-function registry |
| 1.2 | 17 Nov 2026 | A2 build bootstrap rulings (§10): NEW-1 → K1b, NEW-2 → K3, W2 accepted as a waiver on the 40P01-rollback argument, the tracer's SQL-function re-entrancy (A2 report D-2) accepted |
| 1.3 | 17 Nov 2026 | Codex A2 review: 7b steps → envelope order made normative, with `ORDER BY` required and per-season blocks for multi-season transactions (A2R-6); B-4 corrected to same-identity re-entrancy only (A2R-13) |

## 9. Critique rulings (one round, closed)

| Finding | Ruling | Where it lands |
|---|---|---|
| LO-C1 BLOCKING | Accepted. W4 was wrong: V1 transactions can deadlock each other | K1 → V1-LOCKFIX |
| LO-C2 | Accepted | §3 guard row, §7; A2 build fixes `lock_scope_track`, `_lock_extension`, `open_gate` |
| LO-C3 | Accepted. Plan-first, or remove `_verify_invoice` if its only caller is a test | A2 build |
| LO-C4 | Accepted. W2 is unproven until the bootstrap table | §5 W2, §6 |
| LO-C5 | Accepted | rank 4, K2 → V1-LOCKFIX |
| LO-C6 | Accepted | §7 SQL-function registry + a caller-held-child vs amendment race test in A2 §10 |

## 10. A2 bootstrap rulings (17 Nov 2026, from `a2-build-REPORT.md` P0 and W2 tables)

| Item | Ruling | Where it lands |
|---|---|---|
| B-1 `pending-ruling:NEW-1-references-claim-episode-season` | Known defect **K1b** (K1's shape). Not safe, not waived | §5; V1-LOCKFIX fixes it with K1. The registry id changes to `K1b` there |
| B-2 `pending-ruling:NEW-2-publishing-rearm-6a-after-6c` | Known defect **K3**: 6a after 6c, which can cycle against `begin`. Not a W1 case | §5; V1-LOCKFIX, plan-first. The registry id changes to `K3` there |
| B-3 W2 benchmark table | **Waiver accepted.** L15 is exclusive to the domain. Shared-row cycles involve only benchmark-owned rows and resolve by 40P01 whole-transaction rollback, so there is no money inconsistency, and the T031 run is attended. Refactoring the pinned T031 harness before its live run is out of the question. **Condition:** no new caller joins the domain. Phase D's production render adapter follows the ranks, and the domain retires with the T031 harness | §5 W2 |
| B-4 Tracer SQL-function re-entrancy (A2 report D-2) | **Corrected in v1.3 (A2R-13): my v1.2 ruling was factually wrong.** Re-entrancy holds only for the **same lock identity** (same table and same row or key), never for another row of the same table. The tracer must resolve SQL-function parameters to concrete lock identities. The LO-C6 body test must compare the function's complete parsed locking sequence with its registry declaration, not a set of markers | §7; A2 fix round 1 |
| B-5 Bootstrap coverage gap (`tests/integration/validation`, ffmpeg-marked modules not traced in record mode) | Accepted for the bootstrap only. The tracer runs in **enforce** mode on the whole suite by default (`conftest.py`, `MD_LOCK_TRACER` defaults to `enforce`), so the full gate covers those modules | gate |


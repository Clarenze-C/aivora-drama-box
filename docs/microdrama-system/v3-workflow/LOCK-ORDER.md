# Drama Box v3 — global lock order (normative) — v1.4.2

Owner: Opus orchestrator. **v1.4, ACCEPTED 22 Nov 2026** by the Opus orchestrator. **v1.4.1 (22 Nov):
Phase B v0.7 adds one §3 guard row (OB-2, `opus-review-phase-B.md`; operator rulings in `DECISIONS.md`
§"Phase B").** **v1.4.2 (4 Dec): the C1 build's three documentation proposals (`c1-build-REPORT.md`
"LOCK-ORDER proposals"): one §3 guard row, the K4 erratum (§5, §7), and a rank-4 note. No rank changes (§8).** It is v1.3 (17 Nov)
plus the lock rows proposed since by the phase E/F/G specs and the A4/A6a/A6b builds (GLM merge, 21 Nov).
Codex critique: `codex-lock-order-v14-critique.md` (NO-GO, 4 findings, all applied 21 Nov; rulings in
`lock-order-v14-critique-rulings.md`). Codex check of the fixes: `codex-lock-order-v14-check.md` (GO, 4/4 closed,
none new; code `9757d42`). Sources merged:
`phase-E-spec.md` §10.1 (OE-1; ask: phase-e-v05-REPORT cross-phase #7), `phase-F-spec.md` §7.6
(OF-2; ask: phase-f-v05-REPORT cross-phase #5), `phase-G-spec.md` §2 "Lock order" paragraph
(OG-7; ask: phase-g-v05-REPORT cross-phase #5), `phase-C-spec.md` §10.1(c) rank-4 tail ruling
(OC-5; ask: phase-c-v05-REPORT cross-phase #4), `A4-design-note.md` §7 proposed rows
(a4-build-REPORT "Transaction inventory"), `a6a-build-REPORT.md` "Pending-ruling items"
(notification leaf), `a6b-build-REPORT.md` "LOCK-ORDER v1.4 proposals" (confirmations, L16 code
cite), and `v1-lockfix-REPORT.md` (K1/K1b/K2/K3 fixed — §5 status update). `DECISIONS.md` was
grepped: it carries no lock-order ruling (its "lock" rows are the business gates). Code cites are
against the merged worktree `drama-box/.scratch/v3-integrate` (`d62705e`), `microdrama/src/microdrama/`.

**Authority.** This file is the single lock order for phases A–G. It keeps phase-A §6's ranks #1–#7
and fills in the order *inside* them. It **replaces A2 note §8.1**. A1 §9, A3 §7 and A6b §8 stay
valid where they agree with it; where they differ, this file wins. Design notes and briefs **cite
ranks from here and do not restate the order**. Changes need an orchestrator ruling recorded in §8.

Why one file: four A2 review rounds each fixed one ordering and broke another, because the order
lived in several sections and every new path re-derived it. From here on, rank numbers are the only
vocabulary, and a test-suite tracer (§7) checks every transaction against them.

**What v1.4 adds** (each item cited in place; open choices in `## Open conflicts`):

- §2 rank 0: L16 scheduler singleton confirmed as built (`scheduling/service.py:45,188`).
- §2 rank 4: the C cast tail (7 tables, phase-C §10.1(c)); the A4 amendment-apply acquisition
  chain; the A4 evidence-insert tables (inserts only).
- §3: F's tables guarded by the owning season's L27 (phase-F §7.6); E's CURRENT-row tables guarded
  by the rank-4 `episodes` row (phase-E §10.1); the E and F transaction shapes recorded as §3.1.
- §4: the L2 outbox leaf extended with A6a's notification intent/attempt rows; a new G leaf family
  (`v3_ops_documents`) and the `g.quota_pause` tick order.
- §5: K1/K1b/K2/K3 updated to **fixed** (V1-LOCKFIX, in `d62705e`).
- §2/§4/§5 (critique round, 21 Nov): K4 recorded **open** (V1 `reference_versions` writers invert);
  the CAST LOCK decide must lock members before membership inserts (LO-5); `aggregate_sequences`
  joins the L2 family; the A6a notification and A6b firing-transaction descriptions corrected to
  the code.
- §8: this draft's change-log row.

New-in-v1.4 tables have no `lock-factmap.md` id yet (the fact map ends at L39, `307a81e`); they are
cited by table name, and the next lock-factmap revision assigns ids.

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
| **0** | Session / process / file locks: L3, L4 first-boot seed; L16 scheduler singleton; L38 worker name lock; L39 Nano Banana inode lock | — | LO-7. Each on its own connection or outside the DB. **(v1.4)** L16 is built: key `(0x6D645F73, 0x63686564)` two-int `pg_try_advisory_lock` on a dedicated connection (`scheduling/service.py:45,188`; A6b report row 0). Non-waiting → LO-4/rank 0, never inside a row-lock transaction. |
| **1** | Command idempotency row, `idempotency_records` (L31) | `(scope, idempotency_key)` | phase-A #1 |
| **2a** | `season_tracks` (L27) | `season_id` ascending | phase-A #2; guard of 2b and 3, and of F's tables (§3) |
| **2b** | `season_extensions` (L28) | `id` ascending | phase-A #2 |
| **3** | `episode_tracks` (L29) | `id` ascending | phase-A #3 |
| **4** | Scope domain rows (L30): `seasons` → `episodes` → `gate_activations` → `management_actions` / approvals → `platform_posts` (L33) → **(v1.4, C tail)** `identity_locks` (insert, LO-6) → `reference_versions` → `identity_lock_assets` → `characters` → `voices` → `voice_uploads` → `cast_pick_items` | each table by `id`; **season before its episodes**; `platform_posts` after its episode (LO-C5). **(v1.4)** The C tail sits after `platform_posts`, in the stated order — phase-C §10.1(c), OC-5 ruling request; CAST LOCK decide = §10.1(b),
**corrected here (v1.4 critique, BLOCKING 2, LO-5)**: the decide takes its member
`reference_versions` rows FOR UPDATE (id order) **before** inserting `identity_lock_assets` — the
membership FK (`migrations/0002_story_and_approvals.sql:272`) takes KEY SHARE on the existing
parent, so phase-C §10.1(b)/(c)'s insert-then-lock order is a forbidden upgrade (LO-6 exempts the
new membership row, not its parent). This file wins over the spec (Authority above); the C-tail
order above is already reordered accordingly (`reference_versions` before `identity_lock_assets`).
The V1 `create_lock` member loop carries the same insert-then-update shape — recorded with K4 (§5).
**(v1.4.2)** As built at C1 (`59c60c7`), the V1 `create_lock` `LOCKED` UPDATEs of `voices` and `characters`
(`references/identity_lock.py:258`, `:265`) are C-tail rows (tracer sub-ranks 4.9 and 4.8). The tracer has
recorded them since C1's P13. They are clean: each comes after 2a, the episode set (4.1) and the member
prelock (4.6), an ascending acquisition
(`tests/integration/v3/test_cast_v3_lock_order.py::test_the_real_v1_approval_is_clean_under_the_ranked_c_tail`).
LO-8 for these two UPDATEs is no longer "code review only, untraced".
**(v1.4)** The A4 amendment-apply chain inside this rank: `seasons` KEY SHARE → `episodes` KEY SHARE (id) → `approval_events` KEY SHARE (id) → `platform_posts` FOR UPDATE (`p.id`) (`core/v3_amendments.py:765–783`; A4 note §7, a4-build-REPORT inventory). **(v1.4)** A4 evidence inserts `amendments` → `approval_supersessions` sit at the tail — **inserts only (LO-6; never locked FOR UPDATE by any path)**; their FK takes are same-identity re-entries of the KEY SHAREs above (A4 note §7 row 1) | phase-A #4. `platform_posts` after its episode (LO-C5). C tail and A4 chain as above; C not yet built, A4 built (`d62705e`) |
| **5** | `jobs` (L26) | `id` ascending | phase-A #5. Claims use `SKIP LOCKED` (LO-4) |
| **6a** | Provider-op advisories, tag 0: `md-job:{job_id}` (L5) → `md-reservation:{reservation_id}` (L6) | job, then reservation | phase-A #6 |
| **6b** | Billing advisories, seed order **451045 (L9) → 451046 (L10) → 451047 (L11) → 451048 (L12) → 451049 (L13) → 451050 billing key (L14) → 451051 (L15)** | each family a block, keys as text ascending | phase-A #6; LO-2 |
| **6c** | Billing / provider rows: `runpod_billing_queries` (L21) → `runpod_billing_buckets` (L22) → `runpod_billing_budget_postings` / `_budget_finalizations` (L23) → **`provider_operations` (L24) → `pod_leases` (L25)** | each table by identity | phase-A #6: operations before leases (N2R4-3) |
| **7a** | **Every** `season_budget_mutex` the transaction needs (L17) | `season_id` ascending | phase-A #7; all mutexes before any 7b lock of any season |
| **7b** | Per season, in `season_id` order: `SEASON` account (L18) → child accounts (L18) → `budget_steps` → `budget_category_allocations` (L19) → `reservations` (L20) | children by `id`; **production steps by `step_key`, then the `episode_production` envelope row** (v1.3, A2R-6: the code's consistent order is made normative); categories by category; reservations by `id`. Every multi-row lock query in this rank, including those inside SQL functions, has an `ORDER BY` matching this order. A transaction spanning several seasons, such as `expire_stale`, takes complete per-season blocks in `season_id` order, with accounts by `id` inside each block | phase-A #7. `charges` / receipts are inserts, last |

**(v1.4) A6b confirmation (no new §2 row).** a6b-build-REPORT rows 1–7: every scheduler-owned
transaction is single-table, insert-only, or interleaved with the L2 leaf only — tick open/close
(`scheduler_ticks` insert + orphan update), due-read (read-only), the ATOMIC firing transaction
(firing claim via unique `(trigger_id, period_key)` + `ON CONFLICT DO NOTHING` → job INSERTs / the
w03 episode INSERT / `append_event`), the INTENT claim transaction (`scheduler_effect_intents`,
same table), and the summary firing transaction. **Not "insert-only", and not one leaf "taken
last" (v1.4 critique, SHOULD-FIX 4):** each enqueue emits its `job.enqueued` event immediately
(`core/jobs.py:677-688`), so the per-season enqueue loops (`scheduling/service.py:629-641`)
interleave own-row job INSERTs with L2 leaf hops inside the one firing transaction, and each
`append_event` upserts `aggregate_sequences` first — `ON CONFLICT (aggregate_id) DO UPDATE`, a
waiting UPDATE on the aggregate's counter row, not an insert (`core/events.py:101-108`) — then
INSERTs `domain_events`. That interleaving is legal (LO-6 inserts; §4 bars only *ranked waiting*
acquisitions after a leaf), but it is the shape the tracer must expect. Verified in code: no `FOR UPDATE` in
`scheduling/service.py`; the A6b report states the tracer needed no registry row. A6b row 6
(`llm_reconcile` sweep) stays covered by A0/A3's audits (rank 6a/6c + A3 §7 fence order).

## 3. Guards (LO-3)

| Guarded lock | Guard | Why it's sound |
|---|---|---|
| L28 `season_extensions`, L29 `episode_tracks` | the L27 row of the **owning** season | every path takes the season's L27 first. The child-lock query must be constrained to that season (e.g. `… JOIN episodes e … WHERE et.episode_id=%s AND e.season_id=%s FOR UPDATE OF et`), so a mismatched scope locks nothing and is refused (LO-C2). The L28 / L29 relative order inside one season is then free. |
| L21 query rows | L9 (451045, same `query_id`) | billing code locks a query row only under its advisory (`billing.py:256→260`) |
| L22 bucket rows | L10 (451046, same bucket identity) | `billing.py:297→302`. `_verify_invoice` (`billing.py:412-414`) violates this today; the A2 build fixes it (LO-C3) |
| L23 posting rows / finalization rows | L11 (451047) / L12 (451048) | `service.py:627→631`, `:745→748` |
| **(v1.4)** F's tables: `v3_release_documents`, `release_slot_identities`, `metadata_drafts` / `metadata_draft_versions`, `publication_admissions`; `corrective_posts` joins with the deferred corrective package (OF-15) | the L27 row of the **owning** season — FOR UPDATE for writers, FOR SHARE for the before-begin barrier | phase-F §7.6 (OF-2): every F transaction takes the season's L27 first; F's tables are written or locked only while that row is held. Source: phase-F-spec §7.6; phase-f-v05-REPORT cross-phase #5 (record "before the F1 note is accepted"). **Not yet built** — no code cite until F1. |
| **(v1.4)** E's V3 CURRENT rows: the `caption_tracks` / `v3_edit_documents` rows whose retirement an E writer UPDATEs (the per-episode serialiser's subjects) | the rank-4 `episodes` row of the **owning** episode | phase-E §10.1(1): every V3 writer of an episode's `caption_tracks` / `v3_edit_documents` CURRENT rows holds that `episodes` lock first — the retire-UPDATE is LO-8-protected by it. Source: phase-E-spec §10.1 (OE-1); phase-e-v05-REPORT cross-phase #7 (record "before the E1 note is accepted"). **Not yet built** — no code cite until E1. |
| **(v1.4, B)** `v3_story_documents`, `v3_episode_story_bindings`, the B-2 generation-round rows | the L27 row of the **owning** season (FOR UPDATE for writers) | phase-B §2, B1 §2.2/§8: every B writer holds the season's L27 first. `v3_llm_prompts` is a standalone short transaction (B1 §8 row 4) and needs no guard. |
| **(v1.4.2, C)** `v3_cast_documents` | the L27 row of the **owning** season (FOR UPDATE for writers) | C1 note §9.2; the twin of the (v1.4, B) row. The store emits no tracer event, and `v3_cast_documents` is not in `L27_GUARDED_TABLES` (B5's fact-24 rule), so the discipline is proved by test, not by the tracer (`tests/integration/v3/test_cast_v3_store.py::test_the_store_takes_no_lock_under_the_tracer`, at `59c60c7`). |

A guarded row may be locked after rank-7 work: for example, ingestion's per-bucket row lock after the
previous bucket's budget chain. Its 6b advisory is still mandatory up front under LO-2.

### 3.1 Recorded phase transaction shapes (v1.4; E and F cited, not restated in their notes)

E (phase-E §10.1; all traced, enforce mode; **no E transaction takes a 6b advisory**):

1. **Outcome install** (`edit_v3.assemble`; the derivatives job installs `DerivativeOutcomeV3` under
   the same shape): #2a SHARE (guard) → #3 `episode_tracks` SHARE + fence (`expected_content_revision`,
   A3 §3) → #4 `episodes` FOR UPDATE → #5 own `jobs` row → inserts (`assets`, `asset_lineage`,
   `ProvenanceRecord`, `edit_manifests`, `caption_tracks`, `v3_edit_documents`; LO-6).
2. **`adjust_mix` / `rebuild_edit_media`**: #1 idempotency → the A4 coordinator Apply order
   (phase-A §7.3; ranks 2a → 3 → 4 → 5).
3. **Step-7 close (`EDITING→DRAFTING`)**: #2a → #3 FOR UPDATE → readiness recomputed inside the
   transaction → transition.
4. **`sfx_fill`**: deferred after the pilot (OE-11); on return it uses C's media-lane reservation path
   unchanged (6a → 6c → 7a → 7b, PN8).

F (phase-F §7.6; all traced, enforce mode):

- **Admission:** #2a FOR UPDATE → #3 `episode_tracks` FOR UPDATE (LO-C2 season-constrained) → #4
  `episodes` FOR UPDATE → identity FOR UPDATE → `platform_posts` INSERT (LO-6) → #5 job INSERT (the
  enqueue fence SHARE is re-entrant).
- **Before-begin barrier:** A3 `fence(tx, scope, expected_content_revision)` (#2a SHARE → #3 SHARE) →
  #4 episode → `platform_posts` FOR UPDATE → `provider_ops.begin` (#6a → #6c, PN8), in **one**
  transaction, so the season SHARE is held through begin.
- **Submit / poll / reconcile outcome:** #2a → #3 → #4 episode → post → #6c (episode before post, K2).
- **Reschedule apply, LAUNCH allocation, rebind:** #1 → #2a FOR UPDATE → #3 for each affected episode
  (id asc) → #4 episodes (id asc) → identities → `platform_posts` (id asc) → #5 jobs (`cancel_in`,
  id asc). Operation linkage is read without locks under the season FOR UPDATE, which the barrier's
  SHARE serialises against. Only thumbnail generation takes 6b/7 locks, through C's metered path.

## 4. Leaf families

Each leaf family is taken alone or at the end of a transaction. **No ranked waiting acquisition may
follow a leaf lock.**

| Family | Paths |
|---|---|
| L1 migrator advisory | P17 (DDL transactions) |
| **(v1.4)** L2 outbox advisory → `aggregate_sequences` row (upsert — `ON CONFLICT DO UPDATE`, a waiting update, `core/events.py:101-108`) → `domain_events` rows → **notification intent / attempt rows** | P16; A6a adds the notification tables with these exact shapes (v1.4 critique, SHOULD-FIX 3 — **not** single-table): handler intent INSERT (`notifications/handler.py:54`); claim — intent `FOR UPDATE OF i SKIP LOCKED` (`sender.py:146`, LO-4) → attempt INSERT (`:169`, LO-6) → intent UPDATE (`:174`, re-entrant on the held row); recovery — attempt rows `FOR UPDATE OF a` (`:119`) → per row intent `FOR UPDATE` + UPDATE in `_apply_ambiguous` (`:320`); outcome persistence — attempt UPDATE (`:227`) → intent UPDATE (`:248`, or `_apply_ambiguous` / retry / dead-letter via `:320`); sweep — intent UPDATEs only (`:97`). Where both tables take waiting locks the order is **attempts → intents**; the claim's intent-first take is SKIP LOCKED (LO-4). Source: a6a-build-REPORT "Pending-ruling items" + A6a note §8; sequences verified against `notifications/sender.py` (v1.4 critique). The tracer already classifies both tables LEAF (`tests/lock_tracer.py:151-153`, comment citing LOCK-ORDER §4 L2). Leaf-after-leaf (documents leaf then L2, and L2 hops between own-row inserts) stays legal: only *ranked waiting* acquisitions are barred after a leaf. |
| L7 / L8 seed-0 advisories → L32 `v2_contract_documents` | P11, P12; also L32 after rank 4 in V1 review (P19) |
| **(v1.4)** G documents leaf: sealing advisories (as L7/L8 → L32) → `v3_ops_documents` rows | Every G transaction: rank 1 idempotency → (for `record_*` with season scope) rank 2a → the documents leaf → the L2 outbox leaf last. The `g.quota_pause` tick: rank 0 singleton (outside the tx) → `scheduler_firings` insert → L2. Source: phase-G-spec §2 "Lock order" (OG-7); phase-g-v05-REPORT cross-phase #5. **Not yet built** — the G1 note adds the tracer registry rows. |
| L14 under the **preflight** key `keyframe-preflight:*` | P13. Same seed as the billing key but disjoint inputs (C8). A hash collision can only make one wait for the other, never a cycle, because preflight takes nothing else. |
| L34 `rate_limit_buckets` | P18 |
| L35 benchmark E/A/D/S/R rows | P15, only inside W2's scope |

## 5. Waivers (each one is exact; anything else needs a ruling)

| # | Path | Deviation | Why no cycle | Condition the tracer or tests check |
|---|---|---|---|---|
| **W1** | V1 `provider_ops.begin` (P5) | reservation FOR SHARE (7b) before 6a | The `md-reservation` key belongs to the same V1 reservation. The only other 6a holders are begin / resubmit / V3 begin, and none waits on that V1 row in a conflicting mode. Budget paths never take 6a. | V3 begin / rearm follow PN8 (6a → 6c → 7b). No path other than begin / resubmit takes 6a. |
| **W2** | The T031 benchmark domain: every transaction in `pipeline/benchmark_service.py` (its §6.1 order) and the canonical `BillingRepository.resolve_podless_create` wrapper | Legacy order: 7b account → categories → benchmark rows → 6b 451051 → lease → reservations → provider operations (`_lock_gate_rows`, `benchmark_service.py:423`). That puts 7b before 6, and lease before operation. | **Ruled 17 Nov (§10 B-3): accepted as a waiver, not proven cycle-free.** L15 (451051) is taken only inside this domain. A cycle on the shared L18–L20 / L24 / L25 rows is possible against ranked 6c → 7b paths, for example billing ingestion or settlement of a benchmark pod, but only on benchmark-owned rows. Postgres aborts one side with SQLSTATE 40P01 and rolls it back whole. No partial money write is possible, and the loser retries: the benchmark sample is re-run by the attended operator, and ingestion is re-run on its next cycle. | Call-site scoped to that module and wrapper. Phase D's production render adapter follows the ranks; no new caller may join this domain. |
| **W3** | A1 STORY LOCK decision (PN7) | rank 3 after rank 4 | It locks only `episode_tracks` rows it inserted itself (LO-6). | The tracer exempts rows inserted in the same transaction (see §7) |

**Known defects — status update (v1.4).** K1 (LO-C1), K1b (A2 NEW-1), K2 (LO-C5) and K3 (A2 NEW-2)
are **fixed**: the V1-LOCKFIX package landed (in `d62705e`), the K1/K1b/K2/K3 tracer registry
entries were removed (`3b5cb33`, "remove the K1/K1b/K2/K3 registry entries - enforce raises on
regression"), and the enforce-mode suite now guards the regressions. Two fix-scope notes from
`v1-lockfix-REPORT.md`: the review caller's season-before-episode fix covers **every** Gate 2
decision (APPROVE, REVISE, REJECT — uniform order at one call site), and **K2's fix covers the
`reconcile_slot` outcome transaction too**, not just submit/poll (`publishing/service.py`).
Historical definitions, kept for the record — plus **K4**, the one defect this critique round
leaves **open**:

- **K1** (LO-C1): V1 `IdentityLocks.create_lock` (episode → season → sibling episodes) vs
  `StoryService._claim_episode` (episode → season), cycle `S → ep2 → S`. Fixed: the immutable season
  row is taken before any episode row in both, including the review caller's first episode lock
  (`references/identity_lock.py:112`).
- **K2** (LO-C5): publishing submit / poll outcome transactions locked `platform_posts`, then the
  episode. Fixed: episode first, then the post.
- **K1b**: `ReferencesService._claim` locked the episode, then the season (K1's shape at another
  call site). Fixed with K1's order.
- **K3**: `PublishingService._rearm_absent → resubmit_allowed → _lock_linked` took 6a after 6c.
  Fixed: plan-first — the 6a advisories before any 6c row (`5473171`).
- **K4** (v1.4 Codex critique finding 1; **FIXED** — v1.4.2 erratum: K4-LOCKFIX `aeea612` added the id-ordered
  FOR UPDATE prelocks, `references/identity_lock.py:184-188` and `references/service.py:1545-1549` at C1's `59c60c7`;
  the text below is the historical record): the V1 `reference_versions` writers
  invert inside rank 4. `IdentityLocks.create_lock` freezes member rows in `(ref_kind, ref_key,
  version)` order — FACE before a WARDROBE derived from it (`references/identity_lock.py:152-157`
  read, `:222-229` update) — while `ReferencesService._execute_change` supersedes dependents
  first, then the current row (`references/service.py:1527-1546`). Neither path prelocks its row
  set, and `_execute_change`'s own transaction (`service.py:1516`) holds no common guard — the
  season row its `_claim` took (`service.py:437-439`) belonged to an earlier, already-committed
  transaction — so approval can hold the FACE row and wait for the WARDROBE row while an explicit
  change holds WARDROBE and waits for FACE: a real cycle. The member loop's
  insert-membership-then-update is also the LO-5 shape corrected in §2 rank 4 (CAST LOCK).
  **Fix direction:** prelock the affected `reference_versions` rows FOR UPDATE in `id` order in
  the same transaction (strongest mode first), then insert membership rows and apply the state
  updates — the same shape §2 now requires of the C decide. K4 joins the tracer registry with the
  C tail at the C1 build (until then this row is the citation home); the fix vehicle (a
  V1-LOCKFIX-style round or the C1 build) is ruled at accept. **(v1.4.2)** Superseded: K4 was fixed before
  C1 (`aeea612`), so C1 added no K4 registry entry.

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

**(v1.4) Registry growth.** The A6a notification leaf rows are already in the tracer
(`tests/lock_tracer.py:151-153`). The C tail, E and F guard rows, the G leaf family and the K4
registry entry join the registry at their respective builds (K4 with the C tail, C1/E1/F1/G1
notes); until then the markdown rows above are the citation home. **(v1.4.2)** The C tail joined at C1's
P13 (`tests/lock_tracer.py`); K4 needs no entry, because it is fixed (`aeea612`). C §10.1(d)'s condition — C9 must not call V1 `IdentityLocks.create_lock` or
`ReferencesService._claim` until V1-LOCKFIX has landed — is **satisfied** (V1-LOCKFIX is in `d62705e`).

## 8. Change log

| Version | Date | Change |
|---|---|---|
| 1.0 | 16 Nov 2026 | First version, from `lock-factmap.md`; replaces A2 §8.1; rules N2R4-1 / 2 / 3 |
| 1.1 | 16 Nov 2026 | Codex critique (`codex-lock-order-critique.md`) LO-C1..C6 all accepted (§9): W4 → known defects K1 / K2; W2 rescoped and unproven until the bootstrap; `platform_posts` into rank 4; guard identity; `_verify_invoice`; SQL-function registry |
| 1.2 | 17 Nov 2026 | A2 build bootstrap rulings (§10): NEW-1 → K1b, NEW-2 → K3, W2 accepted as a waiver on the 40P01-rollback argument, the tracer's SQL-function re-entrancy (A2 report D-2) accepted |
| 1.3 | 17 Nov 2026 | Codex A2 review: 7b steps → envelope order made normative, with `ORDER BY` required and per-season blocks for multi-season transactions (A2R-6); B-4 corrected to same-identity re-entrancy only (A2R-13) |
| 1.4 | 22 Nov 2026 | ACCEPTED (Opus, 22 Nov; Codex check GO). Drafted by GLM 21 Nov, Codex critique applied: merges E §10.1, F §7.6, G leaf rows, A4/A6a/A6b proposals; critique round records K4 (open), corrects the CAST LOCK decide to member-locks-first (LO-5), adds `aggregate_sequences` to L2, and fixes the A6a/A6b transaction descriptions (rulings: `lock-order-v14-critique-rulings.md`) |
| 1.4.1 | 22 Nov 2026 | Phase B v0.7: OB-1/OB-2 rows — the §3 guard row for `v3_story_documents`, `v3_episode_story_bindings` and the B-2 generation-round rows (guard: the owning season's L27; `v3_llm_prompts` unguarded, standalone). OB-1's pinned completion chain uses existing §2 ranks only (#2a/#2b → #4 → #5, L2 leaf last), so no rank row changes. |
| 1.4.2 | 4 Dec 2026 | Opus (operator full autonomy), documentation only, from `c1-build-REPORT.md` "LOCK-ORDER proposals" (C1 note §9.2, critiqued with C1): the §3 guard row for `v3_cast_documents` (the owning season's L27, FOR UPDATE for writers); the K4 erratum (fixed in `aeea612`, §5 and §7); the rank-4 note that V1 `create_lock`'s `voices` / `characters` UPDATEs are traced and clean. No rank row changes, so every v1.4.1 rank citation stays valid. |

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

## Open conflicts (v1.4 draft — both options shown; the critique rules)

1. **A4's second proposed row (the `platform_posts` invalidation set as a separate rank-4 row) vs
   v1.3's existing rank-4 slot for `platform_posts` (L33, placed since v1.1).** A4 note §7 proposes a
   rank-4 extension row for the apply's invalidation set; v1.3 already places `platform_posts` in
   rank 4 after its episode, which is exactly the shape A4's apply uses (episodes KEY SHARE at
   `core/v3_amendments.py:768` before posts FOR UPDATE at `:779-783`).
   - **Option A (drafted):** no second row — fold A4's apply into the rank-4 order note as a cited
     conformant chain (one table, one slot; a second `platform_posts` row would make the within-rank
     order ambiguous).
   - **Option B:** add A4's row verbatim as a rank-4 extension, as the note proposed.
   - **Recommendation: A.**
2. **A4's first proposed row (`amendments` / `approval_supersessions` as §2 rank-4 rows) vs LO-6 and
   v1.3 precedent.** Both tables are insert-only and never locked `FOR UPDATE` (A4 note §7: "append-only
   A4 evidence tables; inserts only, never updated"), so a rank is formally unnecessary (LO-6), and no
   other insert-only tables (E's `assets`/`edit_manifests`/…) are proposed as §2 rows.
   - **Option A (drafted):** keep them as rank-4 tail rows, annotated "inserts only (LO-6; never
     locked FOR UPDATE)", so the A4 apply is citable in one place — what the note asked for.
   - **Option B:** no §2 row; record them in a note under §3 (own-row inserts; the explicit KEY
     SHAREs are already covered by rank 4), matching the insert-only precedent.
   - **Recommendation: A** (zero enforcement cost, honors the source), but B is defensible.
3. **The C tail's position relative to `platform_posts` inside rank 4.** Phase-C §10.1(c) says the C
   rows sit "at the tail of rank 4" without naming `platform_posts`; v1.3 has `platform_posts` as the
   rank-4 tail. No transaction takes both (CAST LOCK decide touches no posts; the A4 apply touches no
   C rows), so the relative order is unforced and a cycle cannot form either way.
   - **Option A (drafted):** C tail after `platform_posts` (the literal "tail" reading; keeps v1.3's
     LO-C5 note intact).
   - **Option B:** leave the C-tail-vs-posts order unspecified, with a note that no transaction takes
     both.
   - **Recommendation: A** — a fixed total order keeps the tracer's within-rank check simple.
4. **E's guard (the rank-4 `episodes` row) vs F's guard (the rank-2a `season_tracks` row): two
   different guards for phase tables in one §3 table.** Each spec's text is internally sound (every
   E writer takes the episode row first; every F writer takes the season row first; both phases take
   2a before 4 in every transaction, so the guards cannot invert against each other).
   - **Option A (drafted):** two guard rows, each matching its spec's text (E per-episode, tighter;
     F per-season, matching its barrier).
   - **Option B:** one uniform guard — make E's CURRENT-row tables also L27-guarded (E writers then
     hold 2a FOR UPDATE, not just SHARE + the episode row).
   - **Recommendation: A**; B tightens E beyond what phase-E §10.1 specifies and would need an E-spec
     edit, not a LOCK-ORDER edit.
5. **G's rows land in this v1.4 draft now vs deferred to the G1 note.** phase-G-spec §2 says "The G1
   note adds these rows to LOCK-ORDER §4 and to the tracer registry", while E/F/C asked for their rows
   to be recorded before their notes are accepted (this draft).
   - **Option A (drafted):** the markdown rows land now (uniform with E/F/C); the G1 note then adds
     only the tracer registry rows against built code.
   - **Option B:** hold the G rows out of v1.4 and add them at G1.
   - **Recommendation: A** — one draft carrying all pending proposals is what the critique can rule
     on in a single pass; nothing is enforced until the build lands anyway.

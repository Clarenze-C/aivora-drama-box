# Lock-domain fact map — input for the A2 global lock order

Orchestrator brief: `lock-factmap-brief.md` (16 Nov 2026). Facts only, no proposed order.

**Code citations** are `microdrama/src/...` paths in the worktree `.scratch/a0d-gateway`
(branch `feat/a0d-gateway`, pinned `307a81e`), read-only. **Doc citations** are files in this
directory, cited `file:line` or `file §section`. Where a note cites code lines that differ from
`307a81e`, the note's own line ref is shown as `note build`. Everything below was read at the
pinned commit unless marked otherwise.

- Migrations tail today: `0031_v3_job_workscope.sql` is the latest applied file
  (`microdrama/migrations/`); nothing from A2's 0032–0034, A3's 0035 or A6b's A6b-1 exists in the
  tree. `season_budget_mutex`, `budget_steps`, `account_cap_amendments`, `stale_artifacts`,
  `scheduler_*` — none exist in code today.
- `pg_try_advisory*`: zero hits in `microdrama/src/` today. Every existing advisory site is the
  blocking `pg_advisory_xact_lock` or the session-level `pg_advisory_lock` helper.
- `flock`/`fcntl`: zero hits in Python (`src/`, `deployment/`); `flock` appears only as shell in
  `deployment/pika-h3-flex/BUILD_EVIDENCE.md:40-44` (T031 render serialization, outside this
  domain). The Nano Banana shared-inode lock (SPEC-v3 §10.2) is phase C — not built.

## 1. Lock inventory

| id | kind | key / row identity | held for | defined at | in code today |
|----|------|--------------------|----------|------------|---------------|
| L1 | advisory xact (bigint `0x6D6472616D61` "mdrama") | fixed constant | tx | `persistence/migrate.py:25,86,92` | yes |
| L2 | advisory xact (bigint `0x6D645F6F7574` "md_out") | fixed constant | tx | `core/events.py:171,208` | yes |
| L3 | advisory **session** (`pg_advisory_lock(int)`, dedicated conn, `lock_timeout`→`ServiceUnavailable`) | int key | session | `persistence/db.py:228-258` | yes |
| L4 | advisory session via L3 | `sha256("microdrama:first-boot-seed")[:8]` signed | session | `pipeline/world.py:102-105` | yes |
| L5 | advisory xact tag-0 | `hashtextextended("md-job:{job_id}", 0)` | tx | `core/provider_ops.py:161` | yes |
| L6 | advisory xact tag-0 | `hashtextextended("md-reservation:{reservation_id}", 0)` | tx | `core/provider_ops.py:164` | yes |
| L7 | advisory xact seed-0 | `hashtextextended("review-intake:{contract_type}:{record_id}", 0)` | tx | `review/intake.py:460` | yes |
| L8 | advisory xact seed-0 | `hashtextextended("story-v2:{contract_type}:{record_id}", 0)` | tx | `story/v2_store.py:65` | yes |
| L9 | advisory xact **451045** | per `query_id` | tx | `budget/billing.py:256` | yes |
| L10 | advisory xact **451046** | per `bucket_identity_sha256` | tx | `budget/billing.py:297` | yes |
| L11 | advisory xact **451047** | per `allocation_id` (derived allocation) | tx | `budget/service.py:627` | yes |
| L12 | advisory xact **451048** | per bucket `observation_id` (finalization) | tx | `budget/service.py:745` | yes |
| L13 | advisory xact **451049** | per `allocation_id` (recovery resolution) | tx | `budget/service.py:777` | yes |
| L14 | advisory xact **451050** — one seed, **two callers** | billing: `{provider_account_ref}:{pod_id}`; preflight: `keyframe-preflight:{result_id}` | tx | `budget/billing.py:496`; `rendering/keyframe_preflight.py:74,1118` | yes |
| L15 | advisory xact **451051** | per `lease_id` (podless-create / lease settlement) | tx | `budget/billing.py:864`; `pipeline/benchmark_service.py:2668` | yes |
| L16 | advisory session **two-int** `pg_try_advisory_lock(key1,key2)`, `(0x6D645F73,0x63686564)` "md_sched" | scheduler singleton | session, dedicated conn | A6b §3 (`A6b-design-note.md:144-233`) | no (proposed) |
| L17 | row: `season_budget_mutex` FOR UPDATE | per `season_id` | tx | A2 §2.2/§3.2 (`A2-design-note.md:159,609`) | no (migration 0033) |
| L18 | row: `budget_accounts` FOR UPDATE | per account | tx | `budget/ledger.py:199`; `budget/billing.py:1329` | yes |
| L19 | row: `budget_category_allocations` FOR UPDATE, `ORDER BY category` | all rows of one account | tx | `budget/ledger.py:205-210` | yes |
| L20 | row: `reservations` FOR UPDATE (also `FOR UPDATE OF r` via lease join; `ORDER BY id` in expiry) | per reservation | tx | `budget/ledger.py:218`; `budget/service.py:582,1063,1079`; `budget/billing.py:1330` | yes |
| L21 | row: `runpod_billing_queries` FOR UPDATE | per `query_id` | tx | `budget/billing.py:260` | yes |
| L22 | row: `runpod_billing_buckets` FOR UPDATE | per identity/observation | tx | `budget/billing.py:302,414` | yes |
| L23 | row: `runpod_billing_budget_postings` / `_budget_finalizations` FOR UPDATE | per allocation / bucket | tx | `budget/service.py:631,748-752` | yes |
| L24 | row: `provider_operations` FOR UPDATE | per operation | tx | `core/provider_ops.py:133`; `rendering/comfy_jobs.py:858,895,1184,1255` | yes |
| L25 | row: `pod_leases` FOR UPDATE (incl. `FOR UPDATE OF l` join) | per lease | tx | `rendering/leases.py:214,442,547,1092,1130,1165,1220,1272,1304,1391,1429,1594`; `budget/billing.py:865`; `rendering/finality.py:193,216` | yes |
| L26 | row: `jobs` — `FOR UPDATE` (`_lock`), `FOR UPDATE SKIP LOCKED` (claim, requeue), `FOR SHARE` (`lease_guard`) | per job | tx | `core/jobs.py:381,738,752,924,1052` | yes |
| L27 | row: `season_tracks` FOR UPDATE | per `season_id` | tx | `core/v3_tracks.py:204`; `core/v3_gates.py:249,556` | yes |
| L28 | row: `season_extensions` FOR UPDATE | per extension | tx | `core/v3_tracks.py:212,359`; `core/v3_gates.py:264` | yes |
| L29 | row: `episode_tracks` FOR UPDATE | per episode | tx | `core/v3_tracks.py:260,366,571,626`; `core/v3_gates.py:256,557` | yes |
| L30 | row: scope domain rows (`seasons`, `episodes`, `gate_activations`, `management_actions`) FOR UPDATE | per entity | tx | `core/state_machine.py:82` (generic); `review/service.py:407,991,1018,1143`; `story/service.py:484,746,750,898,924,1339`; `references/service.py:292,428,480,…,1570`; `references/identity_lock.py:102,116,242`; `publishing/service.py:780,909`; `publishing/slots.py:133`; `editing/service.py:650,693,1042`; `core/v3_gates.py:408`; `core/approvals.py:66`; `core/v3_tracks.py:372`; `community/service.py:779` | yes |
| L31 | row: `idempotency_records` FOR UPDATE | `(scope, idempotency_key)` | tx | `core/idempotency.py:90` | yes |
| L32 | row: `v2_contract_documents` FOR UPDATE | `(contract_type, record_id[, version])` | tx | `review/intake.py:465`; `story/v2_store.py:70`; `references/v2_planning.py:377`; `review/service.py:318` (optional) | yes |
| L33 | row: `platform_posts` FOR UPDATE | per post / dedupe key | tx | `publishing/service.py:160,602` | yes |
| L34 | row: `rate_limit_buckets` FOR UPDATE | per `limiter_key` | tx | `workers/pg_limiter.py:84` | yes |
| L35 | rows: benchmark E/A/D/S/R (`benchmark_experiments/_acquisitions/_dispatch_slots/_samples`, reservations) FOR UPDATE in the shared order | per id | tx | `pipeline/benchmark_service.py:7-20,2655-2678` | yes |
| L36 | in-process `threading.Lock` (`_id_lock`) | per service instance | process | `editing/service.py:147`; `rendering/leases.py:669`; `rendering/comfy_jobs.py:254`; `budget/service.py:199`; `story/service.py:406`; `references/service.py:186` | yes |
| L37 | in-process `threading.Lock` (`self.lock`) | llm-gateway API ops | process | `deployment/llm-gateway/gateway.py:672,724,…` | yes |
| L38 | worker name lock: session `pg_try_advisory_lock`, dedicated conn + incarnation token | worker identity | session | A3 §5.1/§7 row "Worker name lock" (`A3-design-note.md:663`) | no (proposed) |
| L39 | shared exclusive inode lock (Nano Banana) | shared file | process | SPEC-v3 §10.2 (`SPEC-v3.md:686-697`) | no (phase C) |

## 2. Acquisition paths

Code paths (pinned `307a81e`):

| path | entry point | lock sequence |
|------|-------------|---------------|
| P1 | billing ingestion — `ingest` → `_ingest_in_transaction` (`budget/billing.py:208,244`) | L9 → L21 → per bucket: L10 → L22 → per allocation: reconcile = L11 → L23 → L18 → L19 → L20 (`_lease_window_reservation`) → **next** L10 |
| P2 | invoice verification — `verify_invoice_period` (`budget/billing.py:449`) | L14 (period) → per matched bucket: L22 (evidence row, `:413-416`) → inner `_ingest_in_transaction` (`:753`, fresh L9/L10/L11 + budget chain) → L12 + L23 (`budget/service.py:744-752`) |
| P3 | podless-create resolution — `resolve_podless_create_in_tx` (`budget/billing.py:834`) | L15 → L25 (`:864-865`) → budget usage chain (L18/L19/L20 via `record_usage`) |
| P4 | lease settlement sweep — `settle_billed_lease` (`budget/billing.py:1316`) | L25 read (no lock) → L18 (`:1329`) → L20 (`:1330`) — comment pins "account first" (`:1320-1321`) |
| P5 | provider op begin — `provider_ops.begin` (`core/provider_ops.py:185`) | L20 **FOR SHARE** read-guard (`:237`) → L5 → L6 (`:161-166`) → L24 insert |
| P6 | provider op resubmit — `resubmit_allowed` | L5 → L6 → L24 only, no reservation chain (A3 §7, `A3-design-note.md:639-641`; code `core/provider_ops.py:345,354-360`) |
| P7 | job claim — `jobs.claim` (`core/jobs.py:735`) | L26 `FOR UPDATE SKIP LOCKED` (`:738,752`) |
| P8 | job finish / guard / requeue — `_lock` `:381`, `lease_guard` `:924` (SHARE), `requeue_expired` `:1052` (SKIP LOCKED) | L26 only |
| P9 | gate open — `TrackService.open_gate` (`core/v3_tracks.py:230`) | L27 (`:204`) or L28 (`:212`) → L29 (`:260`) → admission reads (lease state, no L25 row lock per A1 §9 row `open_gate`) → L30 (`gate_activations`, `:372`) |
| P10 | gate decision / advance — `v3_gates._decide_action` etc. | L27 → L29 → L28 (`v3_gates.py:242-264`); seasons row L30 (`:408`); both ids (`:556-557`) |
| P11 | review/intake doc append — `intake._append_doc` (`review/intake.py:450`) | L7 → L32 (`:460-465`) |
| P12 | story v2 save — `v2_store._save_one` (`story/v2_store.py:62`) | L8 → L32 (`:65-70`) |
| P13 | keyframe preflight append (`rendering/keyframe_preflight.py:1110-1118`) | L14 (451050, preflight key) only |
| P14 | lease lifecycle — `LeaseService` mutations (`rendering/leases.py:1092-1594`), `accrue_lease_usage` `:442`, `record_terminate_verified` `:547`, pod-id record `:214` | L25 only (single-table), variously joined with L30 scope locks per A1 §9 |
| P15 | benchmark coordinator — `resolve_create` and all §6.1 transactions (`pipeline/benchmark_service.py:7-88,2655-2678`) | L18 → L19 → L35 E → A → **L15 → L25 (L)** → D → S → R → O(L24) → uploads — the documented shared order |
| P16 | outbox dispatch — `OutboxDispatcher.dispatch_pending` (`core/events.py:198-212`) | L2 → L30-class `domain_events` FOR UPDATE by `global_position` |
| P17 | migrator (`persistence/migrate.py:80-95`) | L1 per migration transaction |
| P18 | rate limiter — `pg_limiter.try_acquire` (`workers/pg_limiter.py:69-84`) | L34 only |
| P19 | V1 season/episode mutations (`review/service.py:407,991,1018,1143`; `story/service.py:484,746-750`; `references/service.py:292-1570`; `identity_lock.py:102-242`; `editing/service.py:650-1042`) | L30 (entity rows; identity_lock: episodes → seasons → sibling episodes) + L32/L31 where command-driven |

Note-proposed paths:

| path | source | lock sequence |
|------|--------|---------------|
| PN1 | A1 §5/§9 V3 decision (`A1-design-note.md:888`) | L31 (#1) → L27 (→ L29 / L28 per scope) → L30 seasons → inserts → L26 enqueues |
| PN2 | A1 §9 lease admission two-transaction pattern (`:890`) | tx1: L27/L29 → L20 insert; tx2: L27/L29 → L25 insert (scope lock re-taken per tx) |
| PN3 | A1 §9 Comfy dispatch (`:891`) | L27/L29 → L26 SHARE → L5 → L6 → L24 insert → commit → HTTP submit outside locks |
| PN4 | A2 §3.2 `lock_budget_hierarchy` (`A2-design-note.md:591-647`) | L17 (mutex, fetch+verify) → re-read attachment → L18 parent (SEASON returns None) |
| PN5 | A2 §8.1 global order stages 1a–4 (`A2-design-note.md:1019-1039`) | L9→L10→L11→L12→L13→L14→L15 as sorted blocks → stage 2 row locks (`runpod_billing_queries` → `_buckets` → `pod_leases` → `provider_operations`) → stage 3 all L17 (season_id asc) → stage 4 per season: SEASON → children (id) → steps → L19 → L20 → charges |
| PN6 | A2 §8.2 amendment row (`:1087`) | L31 (#1) → L26 (#5, RETRY_WAIT wakeup rows FOR UPDATE) → L17 → stage 4 chain |
| PN7 | A2 §8.2 STORY LOCK attach (`:1088`; §4 `:760-823`) | A1 §5 order then L17 → L18 setup → SEASON create → attach → episode accounts → steps |
| PN8 | A3 §7 V3 fenced rows (`A3-design-note.md:650-663`) | L27/L28/L29 SHARE (`fence`/`fence_classify`) first → L26 SHARE/FOR UPDATE → L5/L6 → L24 → **then** L20 (V3 begin/rearm: #6 before #7, eligibility before commit; V1 begin keeps P5's #7→#6) |
| PN9 | A3 §7 cancel rows (`:659-661`) | amendment context: L27/L29 FOR UPDATE already held → L26 id order (`cancel_in`); standalone `cancel_season/episode`: L31 → L27 → L29 → L26 → inserts |
| PN10 | A6b §8 rows (`A6b-design-note.md:582-591`) | L16 session singleton outside every tx; firing/intent txs: unique-index claims + inserts, **no** §6 locks; sweeps keep their component orders (A1/A2/A3) |

## 3. Order conflicts (X→Y in one path, Y→X in another)

| # | pair | path taking X→Y | path taking Y→X | status |
|---|------|-----------------|-----------------|--------|
| C1 | L10 (451046) ↔ stage-4 budget locks | P1 itself: bucket advisory → budget chain → **next** bucket advisory (`billing.py:297,370-373`) | competing ingestion holds L10 and waits for budget locks the first ingester holds | live today (N2-5/N2R2-4; A2 §8.1 "Why" `:1041-1046`) |
| C2 | L14 (451050) ↔ L9/L10 | P2: verifier takes L14 then inner-ingests with **fresh** L9/L10/L11 (`billing.py:496→753`) | P1 ingester (post-A2: holding mutex) needs bucket keys while verifier holds budget-side locks | live today; the cycle A2 §8.2 `:1080` fixes by plan-first (R4 says its plan still omits L11 — N2R4-2, open) |
| C3 | SEASON/parent lock ↔ child lock | P4: child account → reservation, no parent (`billing.py:1329-1330`) | every §5.3 commitment path: parent before child (phase-A §5.3 `phase-A-spec.md:225-228`; A1 §9 item 2 `A1-design-note.md:910`) | live today; A2 §8.2 `:1078` marks "fixed" by stage 3 prefix |
| C4 | `pod_leases` ↔ `provider_operations` (stage-2 row order) | A2 §8.1 stage 2: `pod_leases → provider_operations` (`A2-design-note.md:1037`) | binding order phase-A §6 #6 and A1 §9: `provider_operations → leases` (`phase-A-spec.md:290`; `A1-design-note.md:881`) | proposed-vs-binding contradiction, open (N2R4-3) |
| C5 | job lock ↔ track lock | worker completion: L26 first (`jobs.py:924` SHARE, `:381` FOR UPDATE) | amendment apply / cancel sweep: L27/L29 → L26 (phase-A §6:294; A1 §9 item 1 `A1-design-note.md:909`) | live tension; A3 §7 resolves structurally ("no A3 path takes job then track", `A3-design-note.md:630-632`) |
| C6 | reservation row/advisory ↔ tag-0 advisories | P5 (V1 begin): L20 SHARE → L5/L6 (`provider_ops.py:237→161-166`) | PN8 (V3 begin/rearm): L5/L6 → L20 | documented cross-version difference; A3 §7 `:655` preserves V1 shape for V1 callers only |
| C7 | season mutex ↔ account locks across seasons | PN5 stage 3: all L17 before any L18 | today's `expire_stale`: per-account loop takes account/category/reservation locks before the next season's mutex would be acquired (`budget/service.py:582`; A2 §8.2 `:1075`) | live "today" defect; A2 fix = stage 3 |
| C8 | L14 keyspaces | P2 billing key `{ref}:{pod_id}` | P13 preflight key `keyframe-preflight:{result_id}` | same seed 451050, disjoint inputs; documented as proof seeds don't partition the bigint space (`A6b-design-note.md:171`) — hash outputs occupy the same 64-bit space (A6b §3 `:146-153`) |

## 4. Review findings on locks (A2 lineage; latest status first round = R4)

| finding | source | claim (one line) | locks/paths | latest status |
|---------|--------|------------------|-------------|---------------|
| N2-1 | codex-a2-note-critique.md:5 | Parent lookup happens before the mutex | L17/L18 (PN4) | closed via R2/R3 chain (final form N2R3-4: CLOSED in R4) |
| N2-5 | codex-a2-note-critique.md:25 | "The lock audit stops inside shared helpers"; ingestion forms `#6→#7→#6` | P1/P2 (C1/C2) | closed at design level in R3 (N2R2-4 CLOSED, codex-a2-r3.md:12); **regressed by N2R4-2 (open)** |
| N2R2-4 | codex-a2-note-recritique.md:40 | Outer billing cycle still present; build the complete plan at the outermost tx | P1/P2/P3/P4 | closed R3 (`codex-a2-r3.md:12`); R4 finds the concrete verification plan omits L11 — see N2R4-2 |
| N2R2-10 | codex-a2-note-recritique.md:75 | Barrier instructions can deadlock a correct implementation | §10 tests | CLOSED R3; R4 re-verifies CLOSED (`codex-a2-r4.md:26-27`) |
| N2R3-1 | codex-a2-r3.md:20 | Deferred allocation validation cannot retrieve its baseline | amendment stage-4 (PN6) | PARTIAL in R4 → superseded by N2R4-1 |
| N2R3-2 | codex-a2-r3.md:25 | Function-only insertion assumes an unprovisioned privilege boundary | amendment SQL path | CLOSED R4 (`codex-a2-r4.md:8`) |
| N2R3-3 | codex-a2-r3.md:30 | Row-time bounds can reject a valid multi-step reduction | amendment guards | CLOSED R4 (`:9`) |
| N2R3-4 | codex-a2-r3.md:35 | SQL hierarchy handling still differs from Python | PN4 | CLOSED R4 (`:10`) |
| N2R3-5 | codex-a2-r3.md:40 | Service-credential refusal does not match the promised contract | §6 auth before financial reads | CLOSED R4 (`:11`) |
| **N2R4-1** | codex-a2-r4.md:13 | **BLOCKING — the new baseline capture rejects SEASON amendments** (§2.1 creates zero-valued category rows on aggregate accounts → §2.3's unconditional `jsonb_object_agg` captures a nonempty baseline while deferred validation requires `{}`) | amendment path (PN6) | **open** |
| **N2R4-2** | codex-a2-r4.md:18 | **BLOCKING — invoice verification's concrete lock plan omits 451047** (nested ingestion invokes reconciliation, which requires it; plan lists only 451045/46/48/50; "one key" entries contradict multi-bucket verification; N2R2-4 REGRESSED as concrete specification) | P2 (C2) | **open** |
| **N2R4-3** | codex-a2-r4.md:23 | SHOULD-FIX — Stage 2 reverses the binding provider/lease order | PN5 stage 2 vs phase-A §6 (C4) | **open, new in R4** |

A3/A1 lock-order findings:

| finding | source | claim | status |
|---------|--------|-------|--------|
| A1 §9 item 1 handover | A1-design-note.md:909 | worker completion takes job lock first; amendments take track → job; A3 owns the order | resolved by A3 §7 (`A3-design-note.md:627-632`) |
| N3R2-3 / N3R3-2 | codex-a3-r3.md:22 | paid lock audit contradicted #6→#7 correction; begin/rearm conflated | CLOSED in R4 (`codex-a3-r4.md:11`); R5 APPROVE (`codex-a3-r5.md`) |
| N3R4-2 | codex-a3-r4.md:24 | paid rearm row included LLM-only REFUSED_PRELAUNCH state | CLOSED R5 (`codex-a3-r5.md:8`) |
| N6-7 | A6b §3 (`A6b-design-note.md:146-175`) | single-bigint advisory space is crowded; scheduler uses the two-int namespace | accepted (rulings table `:640`) |
| (this map) | A3 §7 `A3-design-note.md:666` vs code | calls A2's sites "pg_try_advisory_xact_lock" (`service.py:611/729/761` note build) | **UNVERIFIED claim — contradicted at `307a81e`**: those sites are blocking `pg_advisory_xact_lock` (`budget/service.py:627,745,777`); no `pg_try_advisory*` exists in `src/` |

**What 451047 is** (L11) — quote at `307a81e`, `budget/service.py:626-633`, inside
`reconcile_provider_allocation_in_transaction`:

```python
tx.fetchval(
    "SELECT pg_advisory_xact_lock(hashtextextended(%s,451047))",
    (str(allocation.allocation_id),),
)
existing = tx.fetchone(
    "SELECT * FROM runpod_billing_budget_postings WHERE allocation_id=%s FOR UPDATE",
    (allocation.allocation_id,),
)
```

A per-allocation transaction-scoped advisory key serialising the idempotent budget posting of one
provider billing allocation before its `runpod_billing_budget_postings` row lock and the budget
chain. The A2 note cites it as stage 1c, `S/budget/service.py:611` (`A2-design-note.md:1032`).

## 5. A1 open questions parked for A2 (full quotes)

From `A1-design-note.md` §11 (v1.0 table, `:935-938`):

> **OQ-2** — "How is a cancelled track represented? Master §2.2 has no CANCELLED planning/release state, but spec §3 says `track_waits` includes "the track's own cancelled state"." — Resolution: "`cancelled_at` on `season_tracks`/`episode_tracks` (0030), surfaced as the `CANCELLED` wait; keeps the enums master-verbatim. Ruled accepted (§12)." (`:946`)

> **OQ-3** — "`defer_reason` vocabulary: spec §3 maps RETRY_WAIT causes to WAITING_QUOTA/PROVIDER/BUDGET, but A0 §5.2 does not enumerate the persisted reasons (one example is `GATEWAY_UNAVAILABLE`)." — Resolution: "Resolved by ruling 2 (§12): A0's 0027 CHECK enforces the closed enum at the jobs write boundary; the view maps every value explicitly; NULL = transport retry, no wait row." (`:936`; full §12 ruling at `:947`)

> **OQ-5** — "Does A1 ship any production (non-test) gate handler? Spec §2.7 implies none for unshipped phases, so **no V3 gate is decidable in production until B**." — Resolution: "Ship zero production handlers in A1; the LOCK test handler is test-world only. Ruled accepted (§12)." (`:938`; ruling `:949`: "A1 ships **zero** production gate handlers.")

Lock-order relevance: OQ-2 → the `cancelled_at` chain `fence`/`fence_classify` inspect under
L27/L28/L29 (A3 §3.1 `A3-design-note.md:219-243`); OQ-3 → the RETRY_WAIT rows PN6 locks FOR
UPDATE (#5) in the amendment transaction; OQ-5 → gate decisions stay test-world until B, so no
production path extends P9/P10 yet.

## 6. Package touch map (A3, A4, A5, A6a, A6b, A6c)

Declared dependencies: phase-A §10 table (`phase-A-spec.md:434-447`); activation rule AR-6
(`:449-453`): creation commands activate in A2, cancellation/fencing in A3; A3 "consumes A0
runtime"; A6a/b/c are the A6 packages of §8/§9 (`:351-433`).

| package | declared deps | locks it takes or relies on |
|---------|---------------|------------------------------|
| A3 | consumes A0 runtime; builds on A1 tracks + A2 budget (§10 rows) | adds: fence L27/L28/L29 SHARE (PN8), `stale_artifacts` inserts (0035, none today); relies on L26 jobs, L5/L6, L24, L20/L25 (budget/lease chains), proposed L38 worker name lock; owns the C5 resolution |
| A4 | builds on A1 approvals + A3 coordinator ("With the diff", §7.2-7.3 `phase-A-spec.md:312-341`) | no new family: apply transaction in §6 order — L27/L29 FOR UPDATE bump → supersession inserts → fence/cancel via `cancel_in` (L26, id order) → `amendment.applied`; readers use `effective_approval` (plain reads, `:315-321`) |
| A5 | UI shell ("With the diff", §10; §5.6 costs read-only) | **none found** — polling/read routes only; no lock sites declared in phase-A or an A5 note |
| A6a | outbox fan-out, intents/attempts/sender (§8 `:351-391`) | relies on L2 dispatcher advisory + `domain_events` FOR UPDATE (P16); inserts `notification_intents`/attempts (unique per `(event_id, channel)`, A6b §9 S7) |
| A6b | scheduler: try-lock singleton, calendar triggers, periods, catch-up (§9; critiqued AR-5) | takes L16 only, on a dedicated connection outside every transaction (`A6b-design-note.md:584`); firing/intent txs take no §6 locks (`:587-588`); sweeps rely on A1/A2/A3 orders (`:589-590`) |
| A6c | production compositions, qualifications, pilot (§9.2; "With the diff") | no new locks declared; composes the packages above and inherits their orders (`make v3-pilot` gate) |

No package beyond A2/A6b declares a new advisory family today; the 451045–451051 seeds and the
two tag-0 keys are the complete existing set (A6b inventory, `A6b-design-note.md:163-171`).

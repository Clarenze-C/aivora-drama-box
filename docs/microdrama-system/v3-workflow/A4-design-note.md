# A4 design note: approval supersession, `effective_approval`, the amendment coordinator, Confirm

**v1.0, 18 Nov 2026.** Author: GLM build session. Written with the diff (phase-A spec §10:
no separate critique; the package's one Codex review covers note and code together).

**Inputs:** phase-A-spec §7.2–7.4, §6, §10 (A4 row), §11 A-T12b; SPEC-v3 §12.6 (V3C-27, phase A
part only); codex-a-critique AC-16 + the reader inventory (line 134); LOCK-ORDER v1.3; A3 note
v1.3 §3.3 (OQ-1), §4/§6/§6.1 + the A3 build report's transaction inventory; A1 note §5 (the
decision transaction, human session/CSRF, preflight seam); A2 note §5.4 (cap amendments — a
**different** mechanism; no table or code is shared). Code refs relative to
`microdrama/src/microdrama/`, at `feat/a0d-gateway` `3020124`.

**Principle carried from A1:** V1 is preserved by enforcement, not convention — "a V1 approval is
never superseded" is a database guard (§1), not a promise in Python.

---

## 1. Migration plan — 0036 (`0036_v3_amendments.sql`)

One migration, two tables, DDL only. A4 starts at **0036**; 0001–0035 bytes untouched.

### 1.1 `amendments` (append-only)

| Column | Shape |
|---|---|
| `id` | uuid PK |
| `schema_version` | text `'1.0'` |
| `season_id` | uuid NOT NULL → seasons |
| `episode_id` / `extension_id` | uuid NULL → episodes / season_extensions; `CHECK (episode_id IS NULL OR extension_id IS NULL)` — one scope per amendment |
| `trigger_kind` | text CHECK IN (`'OPERATOR'`, `'GATE_REVISION'`) — phase A writes `OPERATOR`; `GATE_REVISION` is F's Revise-driven trigger, reserved now so F needs no new value |
| `trigger_ref` | text NULL (≤200) — e.g. the triggering approval event id |
| `reason` | text (1..2000) — operator explanation; **not** part of `impact_sha256` (§4.4) |
| `changed_roots` | jsonb NOT NULL — nonempty array of `{kind,id}` (§3.1) |
| `closure` | jsonb NOT NULL — `{invalidated: […], affected_scopes: […], superseded_approvals: […ids]}` (§4.2) |
| `cost_estimate` | jsonb NOT NULL (§4.3) |
| `impact_sha256` | hex64 NOT NULL |
| `scope_revision`, `scope_content_revision` | int ≥ 0 — the fence/display pair the impact was computed at |
| `rewind_to` | text NULL — the §6.1 backward target, or NULL for a pure supersession amendment |
| `confirmed_by_owner_id` | uuid NOT NULL → owners |
| `confirmed_session_id` | uuid NOT NULL → human_sessions |
| `applied_at`, `created_at` | timestamptz NOT NULL DEFAULT now() |

Guards: `md_forbid_mutation` BEFORE UPDATE OR DELETE + no-TRUNCATE + the integer-number row
trigger (the 0030 family, applied to both tables by the migration's guard loop); plus one
constraint trigger `md_amendment_v3_only` (AFTER INSERT, deferred like 0030's identity trigger):
`md_season_version_of('season', season_id) = 'v3'`, the episode/extension (when present)
belongs to that season, and `rewind_to` is NULL or a legal §6.1 backward target for the scope;
plus `md_amendment_requires_human_session` (AFTER INSERT, deferred): the session row exists,
belongs to `confirmed_by_owner_id`, is live at `applied_at`, and `season_owners` binds that
owner to the season — the 0007/0034 human-session pattern. Direct-SQL inserts without a live
owner session on a V3 season are refused; there is deliberately **no** `md_apply_*` function-only
boundary (A2 §5.4 has one because all its effects are SQL-side; the amendment apply spans
`cancel_in` and publishing rows in Python, so a SQL function cannot own the whole write set —
the guard pair above is the boundary, and A-T12b asserts direct-SQL refusals).

### 1.2 `approval_supersessions` (append-only)

| Column | Shape |
|---|---|
| `id` | uuid PK |
| `schema_version` | text `'1.0'` |
| `approval_event_id` | uuid NOT NULL → approval_events, **UNIQUE** — one supersession per approval, ever |
| `amendment_id` | uuid NOT NULL → amendments |
| `created_at` | timestamptz NOT NULL DEFAULT now() (spec §7.2's "at") |

Guards: the same append-only/integer family; plus `md_supersession_v3_only` (AFTER INSERT,
deferred): the superseded approval carries `activation_id IS NOT NULL` (a V3 decision identity,
0030 §"V3 approval-decision identity") **and** its scope resolves inside the amendment's season
(season gates: `entity_id = amendment.season_id`; `EPISODE_FINAL`: the episode's season). A V1
approval therefore **cannot** be superseded by any writer, including direct SQL.

Indexes: `amendments (season_id, applied_at)`; `approval_supersessions (amendment_id)`;
UNIQUE `approval_supersessions (approval_event_id)`. Catalog: `EXPECTED_TABLES` grows; the A-T16
upgrade test extends to 0036 on a populated database at the 0035 head.

---

## 2. `effective_approval` — the one reader (spec §7.2)

New module `core/v3_amendments.py`, two functions, one predicate each shape of question:

```python
def approval_is_effective(tx, approval_event_id: UUID) -> bool
    # False iff an approval_supersessions row exists for the id. For a V1 approval
    # this is structurally always True (§1.2's guard: no supersession row can exist).

def effective_approval(tx, *, gate: GateType, season_id: UUID,
                       episode_id: UUID | None = None,
                       extension_id: UUID | None = None) -> dict | None
    # The scope's LATEST decision (V3: latest gate_activation_events seq for the
    # (gate, scope) activation chain, A1V2-1's ordering rule; V1: latest by
    # (created_at, id)) — returned iff its action is APPROVE and it is effective
    # (approval_is_effective). A REJECT/REVISE answer, or a superseded APPROVE,
    # returns None: no current authority for that gate+scope.
```

Both are plain reads (no locks) — callers that need serialisation hold the track locks already
(every authority reader below runs inside a transaction that has the scope locked, or is a
display read where staleness is acceptable and the mutation fence is the backstop).

### 2.1 Authority-reader inventory (every reader of approval authority)

| # | Reader (`file:line` at `3020124`) | Current check | Replacement |
|---|---|---|---|
| 1 | `core/state_machine.py:111` `_require_gate_approval` (V1 transitions) | fetch by id; gate/action/entity/revision match | same fetch **+ `approval_is_effective`** → `Unauthorized("approval event does not authorise this transition")` |
| 2 | `core/v3_gates.py:699` `v3_require_gate_approval` (V3 gate edges) | fetch by id + the r+1/fence arithmetic (docstring already promises "a supersession never authorises") | same **+ `approval_is_effective`** → `GateNotReady` before the arithmetic |
| 3 | `publishing/metadata.py:180` `approved_live_binding` (`load_approved_metadata`) | fetch release_manifest_hash by id+entity+APPROVE | same **+ effective** → `Conflict("V1-only approval …")` family (a superseded approval has no live metadata authority) |
| 4 | `publishing/service.py:413` live admission binding (submit) | fetch by id+entity+APPROVE, hash match | same **+ effective** → `PolicyDenied("publication manifest is not bound…")` |
| 5 | `memberships/catalog.py:418` `_require_final_approval` | fetch gate/action/entity by id | same **+ effective** → `PolicyDenied("cannot sell early access…")` |
| 6 | `qa/repairs.py:515` `plan_from_feedback` | fetch gate/action/entity by id | same **+ effective** → `Conflict("repair planning consumes a Gate 2 REVISE decision…")` |
| 7 | `analytics/qualification.py:130` `approval_bound` | `release_packages.approval_event_id IS NOT NULL` | fetch the id; `approval_bound = approval is not None and approval_is_effective(...)` — a superseded package approval fails the window (`"no approved package bound…"`) |
| 8 | `references/identity_lock.py:283` `current_lock_row` (lock authority) | latest `identity_locks` row for the season | same **+ the lock's `approval_event_id` is effective** → the lock is not current authority (returns None: no lock, exactly like a lockless season — the caller's existing "no lock" branch decides) |
| 9 | UI reads | A5 owns the screens; every authority question the V3 surface can ask today goes through #2; V1 UI reads route through #1/#3–#8 | nothing separate in A4 |

Grep proof at build time: every `FROM approval_events` / `approval_event_id` authority read in
`src/` is one of rows 1–8 (writers aside: `core/approvals.py`, `core/v3_approvals.py`,
`review/service.py` decision paths, `references/identity_lock.py:176` lock creation inside the
approval transaction). The report carries the grep output.

**Why a Python predicate call and not inline SQL:** one definition, and the wiring is
behaviorally provable — a test monkeypatches `approval_is_effective → False` and asserts every
reader refuses an approval it otherwise accepts (A-T12b's "reader in every authority path").
V1 unchanged: unpatched, the predicate is True for every V1 id (no row can exist), so each
reader's decision is byte-identical; the V1 suites run unedited (§8).

---

## 3. The coordinator (spec §7.3)

`V3AmendmentService` in `core/v3_amendments.py`, composed with `TrackService` (`tracks`) and
`JobService` (`jobs`); commands run through `IdempotencyService.execute` with A1's preflight
seam. Plan is a pure computation; Confirm is the apply (§5).

### 3.1 The `DependencyProvider` registry

Phase A wraps the two existing invalidation helpers (SPEC-v3 §12.6 "the coordinator subsumes the
existing invalidation helpers"):

```python
class DependencyProvider(Protocol):
    kind: str                                   # 'references' | 'shots'
    def invalidations(self, tx, *, season_id: UUID,
                      roots: Sequence[AmendmentRoot]) -> list[InvalidationUnit]

@dataclass(frozen=True)
class InvalidationUnit:
    provider: str        # 'references' | 'shots'
    unit_kind: str       # 'reference' | 'shot'
    unit_id: str
    episode_id: UUID | None    # None = season-level work (OQ-1 attribution)
```

- **`ReferencesDependencyProvider(loader)`** — `loader(tx, season_id)` returns the season's
  reference dependency graph plus unit→episode attribution (phase A: supplied by the test
  composition; C/F supply real loaders). Roots of kinds `reference`/`character`/`voice` map to
  graph source ids; invalidated dependents come from
  `references/v2_planning.py:1022 targeted_invalidation` (the helper itself, unmodified).
- **`ShotsDependencyProvider(loader)`** — `loader(tx, episode_id)` returns the episode's
  `DirectingManifest` + changed-source attribution; invalidated shots come from
  `story/directing.py:418 invalidated_shot_ids` (unmodified).

**Production composition registers no providers** — `build_v3_amendment_service(...)` with the
default empty registry makes plan/confirm answer `NOT_AVAILABLE` in the preflight, before any
write (the A1 zero-handler pattern: the machinery ships in A4, the real dependency data arrives
with C/D/F, and F's integration registers loaders through this seam). Test worlds inject the two
adapters with seeded loaders. A blanket tracer registry entry is not needed (§7).

### 3.2 Closure computation (OQ-1)

`compute_impact` runs under the caller's held track locks (plan: FOR SHARE of the scope rows;
apply: FOR UPDATE — §5). Given the scope, trigger and `changed_roots`:

1. **Units**: each provider's `invalidations(...)` (plain reads under the locks).
2. **Affected scopes**: the season scope is marked iff the primary scope is season/extension or
   any unit is season-attributed; **every episode with ≥1 invalidated unit is marked — OQ-1's
   obligation: the closure bumps every episode track whose work the amendment invalidates** (the
   episode bumps ride the same §6.1 mark mechanics A3 built). The primary episode scope is
   always marked.
3. **Superseded approvals**: for each marked scope, every currently-effective APPROVE approval
   of that scope's V3 gates (season scope: `STORY_LOCK`/`CAST_LOCK`/`TEASER_FINAL`/`LAUNCH`
   season activations incl. extension-scoped ones of this season; episode scope: `EPISODE_FINAL`
   of that episode), read through `effective_approval` — i.e. an already-superseded approval is
   never re-superseded (the UNIQUE of §1.2 backstops it). Unrelated scopes' approvals are never
   touched (AR-3/AR-4's scoped invalidation). Conservative and recorded: phase A supersedes at
   scope granularity, not per-binding-unit — bindings are not persisted on activations (0030
   stores the hash only), so finer granularity is not computable until the binding-unit store
   ships; the registry seam is where F narrows it.
4. **Published immortality**: if the primary scope's release is at/past the immutable line
   (§6.1's `immutable_from` table) or any marked episode is `PUBLISHED_VERIFIED`, the whole
   amendment is refused `NOT_AVAILABLE` **at plan and again at apply, before any write** — the
   operator amends without that root instead.

### 3.3 Cost estimate

Deterministic from the closure: `{"units": {provider: count}, "affected_scopes": n,
"superseded_approvals": n, "unit_price_micro_usd": {provider: price},
"estimated_micro_usd": Σ}` — prices from a composition-supplied map (documented constants in
the module default; F refines). An estimate recorded on the row for the impact screen; **no
budget row, reservation or step cap is read or written** — nothing in A2's tables is touched
(budget cap amendments are a different mechanism, A2 §5.4).

### 3.4 `impact_sha256` — the exact canonical bytes

`canonical_hash` (contracts/hashing.py) over exactly this object (canonical JSON: sorted keys,
`,`/`:` separators, UTF-8, UUIDs lowercase-string; floats impossible — counts and micro-USD are
ints):

```json
{
  "schema": "md-amendment-impact-v1",
  "season_id": "…", "episode_id": "…|null", "extension_id": "…|null",
  "scope_revision": 7, "scope_content_revision": 3,
  "trigger_kind": "OPERATOR", "trigger_ref": "…|null",
  "rewind_to": "…|null",
  "changed_roots": [{"id": "…", "kind": "character"}, …],
  "prior_amendments": 2,
  "closure": {
    "invalidated": [{"episode_id": "…|null", "provider": "references",
                     "unit_id": "…", "unit_kind": "reference"}, …],
    "affected_scopes": [{"id": "…", "kind": "episode"}, …],
    "superseded_approvals": ["…", …]
  },
  "cost_estimate": { … §3.3 … }
}
```

Every list sorted by its canonical encoding (hashing.py's set/list rules); `reason` excluded
(operator prose, not impact). `prior_amendments` = count of `amendments` rows for the same scope
identity — under the apply's FOR UPDATE locks this is deterministic, and it makes a second
Confirm of the same shown impact **always** stale, even for a closure-empty no-op. The shown
value is what Confirm must repeat; `scope_revision` + `scope_content_revision` additionally
refuse anything that moved the scope (a decision, a rewind, another amendment).

### 3.5 Contracts (`contracts/v3.py`)

`AmendmentRoot {kind: RevisionTargetKind, id: UUID}` (the A1 enum; D/F extend it through their
own contract bumps); `V3AmendmentPlanRequest` (scope ids, trigger, roots, `rewind_to?`, reason);
`V3AmendmentConfirmCommand` = the plan fields + `expected_revision` (the scope's shown display
revision) + `impact_sha256` + `idempotency_key`; `AmendmentImpact` response (the §3.4 object +
`impact_sha256`); `AmendmentAppliedPayload` (registered event payload, examples +
`tests/contract` drift). Routes (JSON only — A5 owns screens): `POST
/v3/seasons/{season_id}/amendments/impact` (plan; human session) and `POST
/v3/seasons/{season_id}/amendments/confirm` (human session + CSRF, the existing
`human_session_dependency` machinery, owner-scoped like every V3 route), composed beside
`build_v3_router`.

---

## 4. Confirm (spec §7.3) — revalidation inside the apply transaction

Confirm is one idempotent command (`scope='v3-amendment-confirm'`). Inside the apply
transaction, under the held locks: the human session + CSRF (route dependency + the §1.1 SQL
guard), `require_season_access` (a foreign scope is `NotFound` before anything else), the shown
`impact_sha256` (recomputed closure hash must equal it — **a stale impact is refused**:
`StaleRevision`, nothing written), and the scope revision (`expected_revision` vs the locked
track row). The idempotent replay path precedes all validation (A1 §5 step 1). A second Confirm
with a different key but the same shown hash fails §3.4's `prior_amendments`/revision bytes
after the first commits; the same key replays the stored response.

---

## 5. Apply — one transaction in the §7.3 order

`V3AmendmentService.confirm` action body (all ranks per LOCK-ORDER v1.3 §2):

1. **#1** `idempotency_records` FOR UPDATE (`IdempotencyService.execute`); preflight (registry
   non-empty, workflow v3) after the replay lookup, before the INSERT.
2. Owner scope + `require_workflow('v3')` (plain reads; foreign scope `NotFound`).
3. **#2a** `season_tracks` FOR UPDATE (cancelled season → `InvalidTransition`).
4. **#2b/#3** the primary scope row FOR UPDATE (`season_extensions` / `episode_tracks`,
   season-constrained — LO-C2); cancelled check; `expected_revision` check (`StaleRevision`);
   the §3.2(4) immutable-line check.
5. Recompute the impact under the locks (§3.2); `impact_sha256` must equal the shown hash
   (`StaleRevision` — the stale-impact refusal).
6. **#3** the other marked episodes' `episode_tracks` FOR UPDATE, `et.id` order
   (season-constrained; `PUBLISHED_VERIFIED` episode → `NOT_AVAILABLE`, §3.2(4)).
7. **#4** `seasons` row FOR KEY SHARE → marked `episodes` rows FOR KEY SHARE (id order) → the
   superseded `approval_events` rows FOR KEY SHARE (id order; §2 rank 4's table order) → the
   target `platform_posts` rows FOR UPDATE (id order): posts of marked scopes, state IN
   (`RELEASE_APPROVED`,`SCHEDULED`), `submitted_at IS NULL AND external_id IS NULL`, whose
   `approval_event_id` is in the superseded set. (The KEY SHAREs make the later
   amendments/supersessions INSERT FK takes same-identity re-entries, and §2 rank 4's internal
   order — seasons → episodes → approvals → platform_posts — is followed literally.)
8. **Step 1 — bump `content_revision`** on every marked scope (+ display `revision` +1 — §6.1's
   "every changed scope advances exactly once"):
   - `rewind_to` present: call `tracks.rewind_for_amendment(tx, …, coordinator=
     AmendmentCoordinator(impact_sha256=…), content_bumps=marks)` — the A3 primitive performs
     the state edge, the mark bumps and its **#5** job sweeps (id order), and appends
     `track.rewound`. Its #2/#2b/#3 acquisitions are same-identity re-entries (held); it is
     called here, before any #5 lock of our own, because §7's posts lock is already held —
     the rewind's sweep is the transaction's first #5.
   - else: the service's own mark loop (the same UPDATE shapes and §6.1 mark order the rewind
     uses: season row held → extensions (#2b) → episodes (#3), each row already locked).
9. **Step 2 — supersessions**: INSERT the `amendments` row (with `closure`, `cost_estimate`,
   `impact_sha256`, `scope_revision`, confirmed owner/session), then one
   `approval_supersessions` row per superseded approval.
10. **Step 3 — fence**: `tracks._sweep_cancellable` per marked scope (QUEUED/RUNNING/
    WAITING_EXTERNAL/RETRY_WAIT, id order, `cancel_in` — queued continuations carry the
    work-scope columns, so the sweep covers them; NEEDS_RECONCILIATION never selected). Skipped
    when the rewind already swept exactly these scopes. Then UPDATE the locked posts →
    `CANCELLED`, `blocker = 'amendment {id}'`, `revision+1` (a legal `ReleaseState` edge:
    `RELEASE_APPROVED/SCHEDULED → CANCELLED`, states.py:85-86 — the same edge
    `cancel_slot` takes; V1 callers are untouched because V1 approvals can never be in a
    superseded set).
11. **Step 4 — `amendment.applied`** appended (aggregate `season`; payload: amendment id, scope,
    marks, bumps, superseded approvals, cancelled job ids, invalidated post ids,
    `impact_sha256`). Per-job `job.cancelled` events come from `cancel_in`; `track.rewound`
    from the rewind.
12. Idempotent response stored; **any failure rolls back everything** (§8's test injects one
    after step 9).

**Published media is never touched**: PUBLISHED_VERIFIED posts are excluded by the §7 predicate
and the whole amendment is refused if a marked episode is past the line; in-flight posts
(SUBMITTED/PROCESSING/RETRY_WAIT with `submitted_at`) are not written — their approvals are
superseded, so readers #3/#4 refuse any re-submission (their existing error paths), which is
the authority answer for in-flight work.

---

## 6. What A4 does not build

A5's screens; A6a's outbox fan-out (the `amendment.applied` row is all A4 writes); F's
integration (real provider loaders, `GATE_REVISION` triggers, per-binding-unit supersession,
V3 publication admission end-to-end); anything in A2's cap-amendment tables.

---

## 7. Lock order (LOCK-ORDER v1.3 ranks; audit of every A4 transaction)

| Transaction | Locks in order | Verdict |
|---|---|---|
| `plan` (readonly) | #2 `season_tracks` FOR SHARE → #2b/#3 scope row FOR SHARE (LO-C2-constrained) → plain reads | conforms (a display/read path; serialisation for correctness lives in Confirm's recompute) |
| `confirm` apply | #1 → #2a → #2b/#3 → #3 (marked, id order) → #4 (season KEY SHARE → episodes KEY SHARE → approvals KEY SHARE → platform_posts FOR UPDATE) → #5 sweeps (id order; or inside the rewind: same-identity #2/#3 re-entries then #5) → inserts (`amendments`, `approval_supersessions`, events — new rows; FK takes are same-identity re-entries of the §7 KEY SHAREs) | conforms — LO-1 monotone, within-rank orders per §2, LO-2/LO-5 n/a (one 6-family never entered), LO-6/own-row and same-identity re-entrancy only |
| `rewind_for_amendment` called from apply | audited by A3 (§7 row); from the apply its #2/#2b/#3 are held identities (tracer: not re-recorded), its #5 sweep is the apply's first #5 | conforms |
| reader helpers (`approval_is_effective`, `effective_approval`) | plain reads, no locks | n/a |

**Against A3's paths:** vs **admission** (`claim`: #5 job SKIP LOCKED → plain track reads) — the
apply never holds #5 while waiting on #2/#3, and the claim takes no track lock, so no cycle;
both interleavings are the P5 race. vs **the sweep** (`cancel_in`: #5 only) — the apply reaches
#5 after all its #2–#4 locks, sweeps in id order, exactly the A3 sweep shape. vs
**`rewind_for_amendment`** (standalone: #2a → scope → #3/#2b marks → #5) — the apply is a
superset in the same order; the P5 race drives both orders.

**Proposed LOCK-ORDER rows (for the orchestrator to merge as v1.4):**

| Rank | Lock (fact-map id) | Order inside the rank | Notes |
|---|---|---|---|
| 4 (extension) | `amendments` / `approval_supersessions` rows (inserts; FK KEY SHARE on seasons/episodes/approvals taken explicitly first) | amendments → supersessions | append-only A4 evidence tables; inserts only, never updated |
| 4 (extension) | `platform_posts` invalidation set inside the amendment apply | after its episodes, id order | the apply's queued-submission invalidation; same K2-fixed shape (episode before post) |

No waiver, no defect, **no tracer registry entry** is added: every A4 acquisition is either
ranked-conformant or a same-identity/own-row re-entry the tracer already exempts.

---

## 8. Test plan (A-T12b + §10's rollback/race/published-immutability; real PostgreSQL)

New `tests/integration/v3/test_amendments.py` (behaviour + races) and
`test_amendments_readers.py` (the reader inventory); A-T16 extends
`tests/integration/persistence/test_migrations.py`; contracts extend
`tests/contract/contracts/test_v3_runtime_contracts.py`. Every A-T12b clause maps:

| Test | A-T12b clause | Shape |
|---|---|---|
| supersession reader per authority path | "the supersession reader in every authority path" | per inventory row 1–8: the reader's real entry point authorizes a V1/effective approval (unchanged) and **refuses when `approval_is_effective` answers False** (monkeypatched — the wiring proof; V3 data cannot reach a `require_workflow('v1')` gate by design, recorded here); rows 2 + `effective_approval` driven with **real** V3 supersessions (a decided activation → amendment → refused/None; a later non-APPROVE decision → None; V1 → today's answer) |
| queued publication invalidated | "queued publication invalidated" | seeded V3-season posts (fixture SQL): RELEASE_APPROVED/SCHEDULED with superseded approvals → CANCELLED + blocker; SUBMITTED and PUBLISHED_VERIFIED posts unwritten |
| Confirm revalidation | "Confirm revalidation (stale impact refused)" | wrong hash / moved scope revision / moved content revision / `prior_amendments` change / missing CSRF / service credential / foreign owner / wrong session → refused, nothing written |
| published media untouched | "published media untouched" | §5's exclusion set + the §3.2(4) refusal for a marked `PUBLISHED_VERIFIED` episode (no writes at all); a published episode **outside** the closure keeps everything when another scope is amended |
| rollback on failure | "rollback on failure" | inject a raise after step 9 (supersessions written, before the sweep): assert no amendments/supersessions rows, no bumps, no cancelled jobs, no posts written, no idempotency record, no events |
| race: Confirm vs worker admission | §10 races | two connections, start barrier before the first lock, bounded `lock_timeout`; both synchronised orders: amendment-first → the claim's plain reads see the bump → admission CANCELLED/STale, handler never runs; admission-first → the job leases, the apply's sweep cancels it (RUNNING ∈ cancellable), the worker's next guarded write stops under the lease guard (asserted, not tolerated) |
| race: Confirm vs concurrent approval | §10 races | barrier; both orders: decision-first → the apply's recomputed impact includes the new approval + moved revision → `StaleRevision`, no writes; apply-first → the decision's three-way comparison fails under its track lock (or succeeds against a *new* activation — then the approval is simply not superseded by the already-applied amendment; asserted) |
| race: two Confirms, one scope | §10 races | barrier; exactly one applies; the loser refused with no writes; same-key replay returns the stored response |
| race: Confirm vs `rewind_for_amendment` | §10 races | barrier; both orders; the loser's revision/impact validation refuses; no deadlock |
| A-T16 (A4 part) | migrations | 0036 applies on a populated V1 database at 0035: rows/checksums unchanged, both tables in `EXPECTED_TABLES`, guards covered; direct-SQL: superseding a V1 approval refused; an amendments row without a live owner session refused; non-integer numbers refused |
| V1 unchanged proofs | "V1 behaviour byte-for-byte" | the eight readers driven with V1 approvals through their real services (unpatched predicate) + the existing V1 suites unedited |
| contracts | drift | `AmendmentAppliedPayload` schema/example + the confirm/plan commands; drift check green |

Race rules: real connections, `lock_timeout` bounded, barriers before the first lock, never
while other heavy loads run; targeted tests while working, the full
`tests/integration/v3` + `tests/contract` + touched unit subsets + `make lint` once at the end
(the orchestrator runs `make check`/`make pilot`).

---

## 9. Open questions (conservative reading taken, never blocking)

| # | Question | Reading taken |
|---|---|---|
| OQ-A1 | Supersession granularity is scope-level, not per binding unit | Taken (§3.2(3)): activations persist no binding units; the registry is the seam F narrows through. The impact shows the exact approval ids, so the human confirms with full knowledge. |
| OQ-A2 | "Queued publication submissions" in a phase with no V3 publishing | The mechanism ships now (§5 step 10 + readers #3/#4): posts of marked scopes, pre-first-submission, superseded approvals → CANCELLED; in-flight/published untouched, refused by readers instead. F's V3-AT-30 drives the composed flow. |
| OQ-A3 | A no-op amendment (empty closure) is applicable once | Taken (§3.4 `prior_amendments`): the second identical Confirm is stale by construction; the operator replans. |
| OQ-A4 | The apply bumps display `revision` on marked scopes (not just `content_revision`) | Taken (§5 step 8): §6.1's "every changed scope advances exactly once", and it is what makes stale page-level commands refuse. |

— end of note —

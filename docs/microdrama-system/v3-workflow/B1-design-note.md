# B1 design note: V3 story records, stores, prompt registry, and the B contract base

**Version 0.4 DRAFT, 22 Nov 2026. Author: GLM (design note only; one file, no code).**
**v0.4 applies the Opus review of phase-B v0.7** ([`opus-review-phase-B.md`](opus-review-phase-B.md)
+ `DECISIONS.md` §"Phase B", 22 Nov) where it names this note: OB-2 (§2.2 locking, §8 tracer
registration), OB-3 (§2.5), OB-5 (§0/§1 numbers), OB-6 (§7/§8 helper), OB-1/OB-9 (§5/§8 D5 rows),
OB-8 (§8 row 5), OB-12/OB-13/OB-14 (§5 D3, §6/§7 rows cut with the spec's §9/§11 cuts).
**Round-1 critique applied:** [codex-b1-note-critique.md](codex-b1-note-critique.md) (B1-1..B1-12) —
**all 12 ACCEPTED** per [b1-critique-rulings.md](b1-critique-rulings.md) (GLM ruling, Opus re-check
Mon); each finding integrated individually per its Replacement paragraphs, B1-1's document-DDL
immutability enforcement first. No acceptance row weakened; no BLOCKED finding left unapplied.
**Round-2 critique applied:** [codex-b1-note-recritique.md](codex-b1-note-recritique.md) — 10 of 12
CLOSED; **B1R2-1 (BLOCKING, guard placement) and B1R2-2 (SHOULD-FIX, extension-scope verification)
both ACCEPTED** per [b1-recritique-rulings.md](b1-recritique-rulings.md) (GLM ruling, Opus re-check
Mon), each folded per its Replacement paragraphs — the Replacement wording wins where it restates
v0.2 text. No acceptance row weakened; no BLOCKED finding left unapplied; R3 verification follows
under the operator's standing waiver. Nothing here builds until the note is accepted and A0–A3 have
shipped.

**Binding inputs:** [phase-B-spec.md](phase-B-spec.md) **v0.7 (ACCEPTED)** §0–§13, esp. §2/§2.1–§2.4,
§5.4, §7, §9, §11 (B1 row), §12 (B-T1/B-T2); [phase-A-spec.md](phase-A-spec.md) v0.3 §1–§7;
[A1-design-note.md](A1-design-note.md) v1.4 §2–§6, §9; [A2-design-note.md](A2-design-note.md) v1.3
§2.2, §4, §11 OQ-2; [A3-design-note.md](A3-design-note.md) v1.3 §1–§3, §5.2;
[phase-A0-spec.md](phase-A0-spec.md) v0.4 §5.1/§5.6; [SPEC-v3.md](SPEC-v3.md) v0.4.6 §4.1–§4.3, §15;
[DECISIONS.md](DECISIONS.md) (O-B1..O-B6 answers recorded in phase-B §13; the 12 Nov "D2 revised
again" one-neutral-voice rule). Style model: the accepted A-phase notes' chain shape.

**Citation convention (D4, C-B1):** "phase-B §x" = `phase-B-spec.md`; "A1 §x"/"A2 §x"/"A3 §x" = the
design notes; "phase-A §x" = `phase-A-spec.md`; "master §x" = `SPEC-v3.md`. Code references are
relative to `microdrama/`: `S/` = `src/microdrama/`, `M/` = `migrations/`, `X/` = `tests/`.

**Facts:** re-verified read-only on `feat/microdrama-m0-m4` @ `a34a9ff` (the applied migration tail,
the V1/V2 contract anchors, the store and runtime shapes, and every consumer module named in §4
below). The v0.2 pins add round-1 anchors verified the same way: `S/contracts/build.py:41-44/:139`
(the classifier), `S/rendering/routing.py:262/:279`, `S/qa/observation.py:366`,
`S/qa/comparison.py:642`, `S/references/v2_planning.py:174/:239/:295/:366/:550`,
`S/core/jobs.py:478` (`claim`), and the §4 call-site pins. The v0.3 pins add the round-2 anchors,
verified the same way: `S/qa/continuity_sources.py:112/:127` (the `continuity_expectations` entry
and the manifest-state early return that precedes the v0.2 helper guards) and
`S/references/v2_dispatch_context.py:186/:204` (`load_reference_context` and its episode read inside
the transaction it owns). Where this note cites an A-phase object
that is specced but not yet merged, the citation names the note section that defines it.

---

## 0. Scope, prerequisites, and the migration-tail re-audit

**B1 builds** (phase-B §11 B1 row): the V3 record models + `V3ProductionLimits` + vocabularies —
typed beat effects, the generation-round identity store, the seam's `reserves_growth`, and the
ledger sibling that **reuses** the existing `PayoffDebt.debt_id` (`S/contracts/v2.py:206`, nothing
added, PB5-5); `v3_story_documents` + `StoryV3Store`; `v3_episode_story_bindings` (both fence
columns); the readers + `WORKFLOW_MISMATCH` guards (C-M10); the §2.4 deltas (D2's contract code,
`V3DecisionCommand.target`; D5 registered); the B1 LLM prompt registry (PB-6); the five
`story_v3.*` job-type registrations (C-M20); the contract bump (V1/V2 artifacts byte-identical).

**B1 does not build:** any command's route/handler (B2/B5), any prompt text (B2–B5), any job handler
(B2–B5), the D5 completion seam itself (B2), the UI (B6).

**Migration-tail re-audit (phase-B §11: "B's migrations are allocated in the B1 note after
re-auditing the tail").** Verified on the branch @ `a34a9ff` (v0.3) — and re-audited at `9757d42`
(v0.4, OB-5):

| Fact | Evidence |
|------|----------|
| The applied tail on `feat/microdrama-m0-m4` is **0025** | `M/` ends at `0025_t045_billing_finality.sql` |
| 0026 (T031) exists only staged in the T031 worktree | `.scratch/t031-fix3-worktree/microdrama/migrations/0026_t031_benchmark_experiments.sql`; not in `M/` |
| A0 (0027) and A1–A3 (0028–0035) are **accepted but not merged here** | no `S/contracts/v3.py`, no `S/core/v3_*.py` (A1), no `story_v3/` package; A1 v1.4 header records the same tail |
| **(v0.4, OB-5)** the tail on the Phase A complete baseline `feat/v3-integrate2` @ `9757d42` is **0070** | `M/`: …0035 A3 → `0036_v3_amendments` → `0040_v3_notifications` → `0050_v3_scheduler_periods` → `0060_v3_provider_qualifications` → `0070_v3_cards_duplicate_flag`; 0036/0040 are taken, so B takes the 0080 block |

**Consequence (a prerequisite, not a blocker):** phase-B §11's prerequisite — "A1–A3 shipped (gates
green, migration tail at 0070 (`9757d42`); C-N18)" — is met on the Phase A complete baseline
(`feat/v3-integrate2` @ `9757d42`: 0036 amendments, 0040 notifications, 0050 scheduler periods,
0060 provider qualifications, 0070 cards-duplicate-flag). This note allocates
**symbolic** migrations `B-1..B-4` with **expected** real numbers 0080–0083 (the next free block
after `0070`; OB-5); the builder re-audits
the tail at build time and allocates contiguously from `0080`. If A-phase allocations change first,
the B numbers shift **as a block** (order and purposes do not); applied bytes are never edited
(`S/persistence/migrate.py` checksum discipline, A1 §1).

**Deviations considered (C-N22 checklist item): none.** C-M11 is honoured — `SeasonBibleV3` wraps
the existing `SeasonBible` (`S/story/models.py:63`) and `RichBible` (`S/story/script_maker.py:206`)
for the sections they already cover, plus the master §4.2 sections, with no deviation from the
master's field list.

## 1. Migration allocation (symbolic; expected 0080–0083 — OB-5)

One purpose each, A1 §1 style. All four create only new objects; none touches an applied table's
bytes (the single existing-table edit B needs — none — is deliberately empty; D2 needs no DDL, §5).

| # | Expected | File | Purpose |
|---|----------|------|---------|
| **B-1** | 0080 | `0080_v3_story_documents.sql` | `v3_story_documents` + guards + the `contract_type` allowlist CHECK + the current-row partial unique index |
| **B-2** | 0081 | `0081_v3_generation_rounds.sql` | The generation-round identity store (PB-2) |
| **B-3** | 0082 | `0082_v3_llm_prompts.sql` | The B1 LLM prompt registry (PB-6) |
| **B-4** | 0083 | `0083_v3_episode_story_bindings.sql` | `v3_episode_story_bindings` with both fence columns (phase-B §5.4, PB-10) |

Ordering: B-1..B-4 are mutually independent (no forward references); they land after the Phase A tail
(`0070` at `9757d42`).
Guard pattern everywhere: `md_forbid_mutation` (row DELETE + statement TRUNCATE), the
`md_forbid_non_integer_numbers`-style integer guard on INSERT OR UPDATE via the 0026-style DO loop
over the new tables, and `md_immutable_columns` — on identity columns for the counter table (§2.4),
and on **all columns except `current`** for the document table (§2.2, B1-1) — the A1 §2 pattern; the
catalog tests (`X/integration/persistence/test_schema_catalog.py:22-37`, `relkind='r'` only) then
cover every new table automatically. `EXPECTED_TABLES`
(`X/integration/persistence/test_migrations.py:32`) grows by the four names; the fresh-create tail
assertions extend to B1's last applied number. **(Build pin, P1)** each migration file carries its
own 0031-style DO loop over that file's tables (trigger names
`<table>_no_truncate` / `<table>_integer_numbers`), not one shared loop — keeps the four files
independent; every to-head assertion in `X/integration/persistence/test_migrations.py` (12 sites),
`test_season_owner_migration.py` (1) and `test_t045_finality_migration.py` (2) gains
`"0080".."0083"`, and test_a6c's checksum-exclusion tuple gains the same four (the T045 lesson).

## 2. Records: identity, vocabulary, DDL

### 2.1 The namespace and the identity convention

One namespace constant, pinned in `S/contracts/v3_story.py` (new module, §2.3):

```python
STORY_V3_NS = uuid5(NAMESPACE_URL, "https://microdrama.invalid/story/v3")
```

This matches the codebase convention verbatim — the V2 script maker's `_NS`
(`S/story/script_maker.py:64`) is `uuid5(NAMESPACE_URL, "https://microdrama.invalid/story/script-maker/v2")`
— so V3 IDs are reproducible across builds and disjoint from every V2 namespace.

**Identity (phase-B §2):** `record_id = uuid5(STORY_V3_NS, "<type>:<planning_scope_id>[:<key>]")`,
where `planning_scope_id` is the season ID or the extension ID (phase-B §8) and `<type>` is the
short slug below. Regeneration advances `version` and keeps the ID (the V2 convention,
`S/story/script_maker.py:73-75`: "revisions advance the version, not the ID").

| contract_type (slug) | record_id derivation | Model (§2.3) |
|----------------------|----------------------|--------------|
| `intake` | `intake:<scope>` | `ConceptIntakeV3` |
| `proposals` | `proposals:<scope>` | `ProposalRoundV3` (versions = all rounds ever written for the scope; the per-intake `round` field resets after a Reject — C-N7) |
| `bible` | `bible:<scope>` | `SeasonBibleV3` |
| `character` | `character:<scope>:<character_key>` | `CharacterProfile` (standalone records for **promoted** profiles, phase-B §4.2; embedded copies inside the bible are not separate rows) |
| `episode` | `episode:<scope>:<n>` | `EpisodePackV3` |
| `continuity` | `continuity:<scope>:<n>` | `ContinuityStateV3` |
| `critic` | `critic:<scope>:<n>` / `critic:<scope>:season` | `CriticReportV3` — `findings` may be **empty** (b1 fix round, 23 Nov: a clean episode/season round seals without fabricating a finding; a CRITICAL blocks a STORY LOCK Approve — phase-B §5.5 — but zero findings is the passing case) |
| `demands` | `demands:<scope>` | `SeasonDemandListV3` |
| `seam` | `seam:<scope>` | `ExtensionSeamV3` |
| `story-lock` | `story-lock:<scope>:<content_revision>` | `StoryLockBindingV3` |

The slug list is exactly the **enforced** `contract_type` CHECK vocabulary (§2.2) — one vocabulary
serves the CHECK, the uuid5 derivation, and `StoryV3Store`'s model registry (D6, §5).

**Embedded identities** (not standalone rows, but pinned here because D2 targets and later packages
reference them):

- `SeasonProposalV3.proposal_id = uuid5(STORY_V3_NS, "proposal:<scope>:<generation_round>:<slot>")`
  (PB-2: includes the generation-round identity, so IDs never repeat across intakes or retries).
- `LogicalDemand.demand_id = uuid5(STORY_V3_NS, "demand:<scope>:<kind>:<logical key>")` (phase-B
  §4.3; stable across revisions).

### 2.2 Migration B-1 — `v3_story_documents`

Mirrors `v2_contract_documents` (`M/0019…sql:4-20`) — whose class-name allowlist and
`payload->>'schema_version' = '2.0'` CHECK are exactly why V3 must not widen it (O-B6, phase-B §16) —
with slugs and the `'3.0'` schema version:

```sql
CREATE TABLE v3_story_documents (
  contract_type       text NOT NULL CHECK (contract_type IN
                        ('intake','proposals','bible','character','episode','continuity',
                         'critic','demands','seam','story-lock')),
  record_id           uuid NOT NULL,
  version             integer NOT NULL CHECK (version >= 1),
  payload             jsonb NOT NULL CHECK (jsonb_typeof(payload) = 'object'
                                           AND payload ? 'schema_version'
                                           AND jsonb_typeof(payload->'schema_version') = 'string'
                                           AND payload->>'schema_version' = '3.0'),
  content_sha256      text NOT NULL CHECK (content_sha256 ~ '^[0-9a-f]{64}$'),
  planning_scope_id   uuid NOT NULL,   -- the season id or the extension id; no FK: extensions
                                       -- are created later (A1 0030), and the scope-resolution
                                       -- rule is enforced in Python at write time (§8)
  valid_from          timestamptz NOT NULL,
  valid_until         timestamptz,
  current             boolean NOT NULL DEFAULT true,
  created_at          timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (contract_type, record_id, version),
  CHECK (valid_until IS NULL OR valid_until > valid_from)
);
CREATE UNIQUE INDEX v3_story_documents_one_current
  ON v3_story_documents (contract_type, record_id) WHERE current;
CREATE TRIGGER v3_story_documents_identity_immutable BEFORE UPDATE ON v3_story_documents
  FOR EACH ROW EXECUTE FUNCTION md_immutable_columns(
      'contract_type','record_id','version','payload','content_sha256',
      'planning_scope_id','valid_from','valid_until','created_at');
CREATE TRIGGER v3_story_documents_no_delete BEFORE DELETE ON v3_story_documents
  FOR EACH ROW EXECUTE FUNCTION md_forbid_mutation();
-- + statement TRUNCATE refusal and the integer-number guard via the §1 DO loop.
-- Only `current` may change on an existing row (the supersede flag flip): the trigger's
-- argument list is exhaustive over the column set minus `current` (B1-1).
```

**Immutability is enforced by the DDL itself, not by store discipline (B1-1).** Only `current` may
change on an existing document row. The trigger freezes **every** other column: identity
(`contract_type`, `record_id`, `version`), content (`payload`, `content_sha256`), scope
(`planning_scope_id`), and the timestamp/validity columns (`created_at`, `valid_from`, `valid_until`)
— `md_immutable_columns` checks exactly its named arguments, so the list is exhaustive over the
column set minus `current`. The schema-version CHECK requires an **explicitly present JSON string**:
`payload ? 'schema_version'` fails a missing key, `jsonb_typeof(payload->'schema_version') =
'string'` fails a JSON null and any non-string value, and the equality pins `'3.0'` — the v0.1 form
(`payload->>'schema_version' = '3.0'` alone) passed SQL NULL through when the key was absent. B1
tests all of this through **direct SQL** (B-T2): UPDATE attempts on each frozen column fail; the
`current` flip succeeds; INSERTs with a missing, null or non-string `schema_version` fail. The
validity-window columns mirror `v2_contract_documents` (`M/0019…sql:19-21`) — V3 **retains**
`valid_from`/`valid_until` with the same semantics, so the model definition (§2.3) and the §3
envelope mapping agree (B1-9).

Differences from the V2 mirror, each pinned: (a) slugs instead of class names (§2.1); (b)
`content_sha256` (the V3 field name, phase-B §2) instead of `payload_sha256`; (c)
`planning_scope_id` explicit, so scope-keyed reads never parse it out of `record_id`; (d) no
`rights_*` columns — B owns no rights-bearing assets (rights records are C's, master §15 C row).

**`StoryV3Store`** (new, `S/story_v3/store.py`) mirrors `StoryV2Store`'s **record rules**
(`S/story/v2_store.py:17`) **but not its locking (OB-2)**: it takes **no advisory lock** (V2's seed-0
`pg_advisory_xact_lock`, `S/story/v2_store.py:65`, is dropped) and **no document-row `FOR UPDATE`**
(`:70` is dropped) — it runs only on the caller's transaction under the held scope-track lock, and its
rows are guarded by the owning season's L27 row (LOCK-ORDER v1.4.1 §3). `save_bundle(records)` appends
a group atomically on the **caller's** transaction, refusing duplicate
`(type, id, version)` **strictly — an identical replay is a Conflict too (build pin, P3:
idempotent replays return their stored command/job response before reaching the store, so
nothing legitimate re-appends; V2's identical-replay tolerance is not carried over)**,
verifying each record's canonical hash before write (`verify_v2_record_hash`
discipline, `S/contracts/v2.py:87`), enforcing **consecutive versions** (the new version must be
exactly `current.version + 1`, or `1` for a new record — checked under the caller's held scope-track
lock, §8), and flipping the predecessor's `current` flag in the same transaction; `read(type, id,
version=None)` re-validates the model **and** re-verifies the stored hash on every read, refusing a
mismatch (`S/story/v2_store.py:50-56` is the mirrored shape). The model↔slug mapping is one registry
dict; a payload whose slug is unknown to Python is refused (the CHECK is the SQL backstop).

### 2.3 The record models (`S/contracts/v3_story.py`, new)

All V3 story records extend one base mirroring `V2Record` (`S/contracts/v2.py:45-85`): `record_id`,
`version`, `content_sha256`, `created_at`/`updated_at`, **`valid_from`/`valid_until | None` (the
validity window is retained — the full `V2Record` envelope, §2.2/§3; B1-9)**, `schema_version =
'3.0'`, the same seal/hash-match machinery (`seal()`, `calculated_content_sha256()`,
`content_hash_matches()`), and append-only semantics. Field-level content per record = phase-B
§2/§2.1 **verbatim**; this section pins only what that table leaves to B1:

- **`V3ProductionLimits`** (frozen config, V3 records only — the V1 `ProductionLimits`
  (`S/contracts/primitives.py:54`) is never edited, AT-19/V3C-5):

  | Rule | Value |
  |------|-------|
  | `episode_count` (intake band / LOCK band) | 20–30; a proposal's `episode_count` **must equal** the intake's `requested_episode_count` (CRITICAL otherwise, C-M15) |
  | episode length | target `120_000` ms; band `105_000–135_000` incl. recap ≤ `10_000` and CTA ≤ `5_000` |
  | distinct speakers per episode | ≤5, counting off-screen (MA19, O-12) |
  | speakers per beat | ≤2 (phase-B §1.6) |
  | main cast briefs per proposal | 3–6 |
  | active locations per episode | 3, counted as distinct `location_key` values in `scenes[]`, recap excluded (O-B1, C-M13c) |
  | `emotion` | `NEUTRAL`, `HAPPY`, `SAD`, `ANGRY`, `FEARFUL`, `SURPRISED` (O-B3; closed — out-of-enum rejected, B-T7) |

- **Typed beat effects (PB-12):** `BeatEffect` is a tagged union — `WARDROBE_CHANGE{subject_character_id,
  target_outfit_demand_id}` and `PAYOFF_SETTLEMENT{debt_id, resolving_action}`. `debt_id` values
  reference the ledger's stable `PayoffDebt.debt_id` (`S/contracts/v2.py:206`) — the sibling reuses
  it unchanged; the V3 pack's `payoff_debt` prose is display-only (PB5-5). The seam's thread
  `status` is **derived** from settlement effects, never stored as a hand-set label (C-M9); the seam
  carries `reserves_growth: bool` explicitly (PB-12).
- **`ContinuityStateV3` gains `source_pack_version` + `source_pack_sha256`** — the PB-9 pin: the
  state names the pack version that produced it. `StoryLockBindingV3` hashes each continuity record
  by `(record_id, version, content_sha256)` in episode order, and binding-time verification checks
  `continuity(n).source_pack_version == bound pack(n).version` for every *n* — a standalone
  continuity record can never sit outside the hash as an unqualified "last stored" authority, and a
  later re-write of continuity (a new version) visibly breaks the match instead of silently changing
  what a lock bound.
- **`CharacterProfile`** standalone records (promoted profiles) key on `character:<scope>:<key>`
  (§2.1) and carry the phase-B §2 field list, including the **voice descriptor** required when the
  character speaks, and `tier`.
- **Reused V2 shapes** embed as V3 models with the same validators: `SecretEntry`
  (`S/contracts/v2.py:276`), `PayoffDebt` (`:206`), `SeasonEscalation` (`:213`), `StoryTime`
  (`:284`). The V3 `validate_season_story_ledger` sibling binds the ledger to the bible + LOCK
  authority at bible time and to the packs once they exist (PB-13's population rule).
- **`EpisodePackV3`** carries phase-B §2.1 exactly: `lock_authority` (the approved proposal's
  `content_sha256` + LOCK approval event ID), logical demand IDs everywhere (no asset/voice/
  wardrobe-assignment IDs), `estimated_runtime_ms` in `105_000–135_000`, **no** `scoped_map_only`
  (R-3.1), `cta` with no `template_id`.

**Contract bump (A1 §4 loop, explicitly extended to the new module — B1-2):** A1's classifier change
covers only models in `contracts.v3` — `_schema_generation` (`S/contracts/build.py:41-44`) classifies
everything non-v2 as v1 and the manifest loop (`:139`) spans only `("v1","v2")`, so a
`contracts.v3_story` model would silently generate — and validate — as V1. B1 therefore classifies
**every model defined in `contracts.v3_story` as V3**: the module joins the schema-generation
classification and the manifest loop, its models generate under `schemas/v3` + `examples/v3` with
their own manifest, **validation manifest discovery learns them** (v3 examples are validated against
their manifest, not merely emitted), and its examples and negatives register through
`V3_STORY_VALID_BUILDERS` beside `V2_VALID_BUILDERS` (`S/contracts/examples.py:694`). Asserted in
B-T2: **no B1 model or example appears under V1/V2** — the v1/v2 schema sets, example trees and
manifests are disjoint from `v3_story`'s, and the test asserts the disjointness — and V1/V2 generated
bytes are asserted byte-identical to the accepted A-phase baseline (A1's frozen-baseline test
extended to the B1 diff — drift fails the build).
**(Build pins, P2)** (a) "with their own manifest" is implemented as a distinct generation dir
`v3_story` — `schemas/v3_story/` + `examples/v3_story/` + its own `manifest.json`, `validate()`'s
manifest list and the render loop's version dirs both gain it — because the render loop writes one
manifest per directory, so a shared `examples/v3` tree cannot carry a separate manifest; the
disjointness oracle (nothing under v1/v2) is unaffected. (b) The no-drift oracle's artifact half is
byte-identity **across the B1 diff** (`git diff --exit-code <B1 base> -- contracts/schemas/{v1,v2,v3}
contracts/examples/{v1,v2,v3} …` is empty), not against `9757d42` — T031 R5's
`PodCreateRequest.provision_models`/`ProviderOperationResult.sampler_ms` regen landed between the
Phase A baseline and B1 (operator-approved, `2e42540`/`c02e918`); the `9757d42` byte-identity command
covers exactly the three contract modules, as OB-10/B-T1 word it. `build.main(["--check"])` proves
committed == regenerated, so the empty B1 diff over the trees proves the regenerated artifacts are
byte-identical. (c) The envelope base carries `planning_scope_id` (the payload twin of the M/0080
column) so the store writes the column straight from the record. (d) `StoryTimeV3` carries the V2
`StoryTime` content fields + validators without the V2 document envelope (an embedded scene time is
content, not a second sealed document); `SecretEntry`/`PayoffDebt`/`SeasonEscalation`/`CriticalTerm`
are imported unchanged. (e) The bible's embedded characters/extras and the standalone
promoted-profile records share `CharacterProfileFields` (embedded copies are not rows, §2.1);
`ContinuityStateFields` likewise factors the continuity content for the bible's `initial_continuity`
seed (which carries no source-pack pins — no pack produced it).

### 2.4 Migration B-2 — the generation-round identity store (PB-2)

Phase-B §2 pins the semantics (monotonic per scope, never reset, included in proposal IDs and every
B semantic key); B1 pins the storage:

```sql
CREATE TABLE v3_generation_rounds (
  planning_scope_id uuid PRIMARY KEY,
  generation_round  integer NOT NULL CHECK (generation_round >= 1),
  updated_at        timestamptz NOT NULL DEFAULT now()
);
CREATE TRIGGER v3_generation_rounds_scope_immutable BEFORE UPDATE ON v3_generation_rounds
  FOR EACH ROW EXECUTE FUNCTION md_immutable_columns('planning_scope_id');
-- + no-delete, no-truncate, integer-number guards (§1 DO loop).
```

A **counter table, not an append-only document** — it is coordination state, not story content; the
guards make it undeletable and its number integral. Rows are created lazily (`INSERT … ON CONFLICT
DO NOTHING`, first value 1) inside the same transaction that first needs the identity.

**Advance points (binding, from phase-B §2/§5.2/§9):** (1) intake replacement — "`replace_v3_intake`
advances the generation-round identity" (post-pilot with OB-14; the D6 `intake.replaced` vocabulary
stays registered); (2) a **terminal-failure retry**, before enqueueing the
replacement job — this is what makes the replacement's execution-attempt key (the semantic key
including the generation-round identity, phase-B §7.1) fresh where the round number is unchanged.
**Not** advanced on: a Revise round (the round number already freshens the semantic key), transport
recovery (retains the call identity, §7.4), or repair rounds (numbered). Both advance points run
under the scope track lock FOR UPDATE (§8), so `UPDATE … SET generation_round = generation_round + 1
RETURNING` is race-free, and the returned value is stamped into the enqueued job's semantic key and
any proposal IDs the round mints.

**Durable generation linkage (B1-6).** A mutable scope counter alone does not tie work to the inputs
it governs, so every generation persists its exact provenance. **Job inputs:** each of the five
`story_v3.*` input models (§6) embeds the frozen intake reference `(record_id, version,
content_sha256)`, the `generation_round` identity it runs under, and its applicable work `round`
(§6's allocation) — every job row is therefore self-describing about which intake version and which
generation identity produced it, and the enqueue-time semantic-key check (`S/core/jobs.py:429-438`,
which refuses a same-key/different-input re-enqueue with `IdempotencyConflict`) is faced with frozen,
linkable inputs rather than repairing an ambiguity. **Records:** `ProposalRoundV3` persists the
intake reference and `generation_round` that produced it — every proposal version is durably linked
to the exact generation it answered, the record-side twin of PB-2's "proposal IDs never repeat".
**Recovery semantics:** transport recovery reuses the frozen inputs and identity (same
`logical_call_id`, §7.4 mapping); a terminal-failure retry reuses the frozen inputs under an advanced
generation round (fresh execution-attempt key, unchanged `logical_work_id`, §2.4); intentional new
work (a replacement intake, a Revise round) gets a fresh attempt key by construction. B-T3 exercises
changed-input collisions, replacement intake, terminal retry, and the retention of successful
siblings over this linkage (§9).

### 2.5 Migration B-3 — the B1 LLM prompt registry (PB-6)

Asset-independent, own storage (phase-B §7.3); the V2 render `PromptManifest`
(`S/contracts/v2.py:773`) — whose validator requires shot bindings with eligible asset references —
and the V2 storage stay unchanged (B-T5, O-B6):

```sql
CREATE TABLE v3_llm_prompts (
  prompt_id      text NOT NULL CHECK (prompt_id ~ '^[a-z0-9][a-z0-9_.\-]{0,119}$'),
  version        integer NOT NULL CHECK (version >= 1),
  canonical_text text NOT NULL CHECK (canonical_text <> ''),
  text_sha256    text NOT NULL CHECK (text_sha256 ~ '^[0-9a-f]{64}$'),
  owner_package  text NOT NULL CHECK (owner_package IN ('B2','B3','B4','B5')),
  created_at     timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (prompt_id, version)
);
CREATE TRIGGER v3_llm_prompts_append_only BEFORE UPDATE OR DELETE ON v3_llm_prompts
  FOR EACH ROW EXECUTE FUNCTION md_forbid_mutation();
-- + statement TRUNCATE refusal and the integer-number guard (§1 DO loop).
```

**Mechanism:** each prompt is a module constant in its owning package (`S/story_v3/prompts_*.py`).
**Canonical encoding and hash calculation (B1-12):** canonical text is UTF-8, Unicode NFC, `\n` line
endings — the normalisation is defined once in the registry module — and `text_sha256` is
**calculated** as the SHA-256 of that encoding at registration; no constant carries a hand-written
hash. Registration is an idempotent `INSERT … ON CONFLICT (prompt_id, version) DO NOTHING` followed
by a comparison of the **complete immutable registration** — canonical text, `text_sha256`,
`owner_package` — against the conflicting row; any difference is a `Conflict` (a prompt never
silently changes meaning; a change is `version + 1`). Lookup: `resolve_prompt(tx, prompt_id,
version) -> (canonical_text, text_sha256)` **re-verifies text/hash agreement on every read** (the
hash is recomputed over the stored canonical text; a mismatch refuses), and it resolves **by the
pinned version** — the B step input carries the pinned `prompt_ref` (prompt ID + version + sha256;
phase-B §7.4); A0's `FrozenLlmCall` is unchanged (OB-3), resolution never chooses a latest version,
and a call resolves its exact
prompt identity/hash without consulting any "current" pointer. B's tests assert the registry
contains each referenced prompt (B-T6 clause, prepared here). The `owner_package` CHECK is advisory
provenance (which package's diff introduced it), not an enforced workflow — it keeps the registry
auditable against §7.3's ownership table.

### 2.6 Migration B-4 — `v3_episode_story_bindings` (phase-B §5.4, PB-10)

```sql
CREATE TABLE v3_episode_story_bindings (
  episode_id                        uuid NOT NULL REFERENCES episodes(id),
  season_id                         uuid NOT NULL REFERENCES seasons(id),
  episode_number                    integer NOT NULL CHECK (episode_number >= 1),
  pack_record_id                    uuid NOT NULL,
  pack_version                      integer NOT NULL CHECK (pack_version >= 1),
  pack_sha256                       text NOT NULL CHECK (pack_sha256 ~ '^[0-9a-f]{64}$'),
  story_lock_approval_event_id      uuid NOT NULL REFERENCES approval_events(id),
  content_revision                  integer NOT NULL CHECK (content_revision >= 0),
  story_lock_scope_revision         integer NOT NULL CHECK (story_lock_scope_revision >= 0),
  created_at                        timestamptz NOT NULL DEFAULT now(),
  UNIQUE (episode_id, content_revision)
);
CREATE TRIGGER v3_episode_story_bindings_append_only BEFORE UPDATE OR DELETE
  ON v3_episode_story_bindings FOR EACH ROW EXECUTE FUNCTION md_forbid_mutation();
-- + statement TRUNCATE refusal and the integer-number guard (§1 DO loop).
```

The two revision columns are **distinct fences** (PB-10): `content_revision` = the episode track's
fence value at approval; `story_lock_scope_revision` = the originating STORY LOCK scope revision.
Later amendments (A4) append rows at the new `content_revision`; the current binding is the row at
the episode's current `content_revision`. Approval never reseals or modifies the approved pack — the
link lives only here. Writes happen inside the B5 STORY LOCK decision transaction (§8).

## 3. Field mapping (C-N5 obligation: every field of the three source models)

Phase-B §2.3's mapping extended to **every** field, with the verified source anchors. "Dropped"
always carries a reason. V3-new fields are omitted from these tables (they are phase-B §2/§2.1).
B1-9: the nested beat fields and the inherited envelope fields are disposed of individually below —
no source field of the three models is left implicit.

**V1 `EpisodePlan` (`S/contracts/season.py:313`) → `EpisodePackV3`:**

| V1 field | V3 destination |
|----------|----------------|
| `episode_id` | bound at STORY LOCK only, via `v3_episode_story_bindings` (PB-10) |
| `season_id` | `planning_scope_id` (season or extension scope, phase-B §8) |
| `approved_scope_hash` | `lock_authority` (proposal `content_sha256` + approval event ID) |
| `episode_number` | `episode_number` (identity before rows exist) |
| `title_th` / `title_en` | `titles` TH/EN |
| `synopsis` | `synopsis` |
| `target_duration_ms` (validator 180–300 s, `:333`) | `duration_target_ms = 120_000`; enforced band `estimated_runtime_ms` 105–135 s (V3 limits) |
| `featured_character_ids` | `scenes[].visible_cast[]` with framing (C-M13b extends speakers to extras roles) |
| `location_ids` (episode level) | per-scene `location` demand ID + light state |
| `planned_beats` | `scenes[].beats[]` (`beat_id`, text, effects, ≤2 speakers) |
| `planned_reveals` | `beats[].reveals[]` (secret IDs, ledger-bound) |
| `cliffhanger` | `cliffhanger_beat_id` (a beat of the last scene) |
| `canon_version` | dropped — V3 canon authority is the LOCK/STORY LOCK approval chain, not a counter |

**V1 `Script` (`S/contracts/season.py:366`) with `Scene` (`:358`) and `DialogueLine` (`:346`):**

| V1 field | V3 destination |
|----------|----------------|
| `script_id` / `version` | dropped — the pack is one append-only document; versions are the record's |
| `episode_id` / `approved_scope_hash` | as above |
| `canon_version` | dropped (as above) |
| `scenes[].scene_id` | `scenes[].scene_id` |
| `scenes[].location_id` / `summary` | location demand ID + light state / dropped (the pack's beats carry the content) |
| `scenes[].lines[]` | `lines[]` (episode-level, beat-linked) |
| `DialogueLine.line_id` / `speaker_character_id` | `line_id` / `speaker` (character **or** extras-role demand ID, C-M13b) |
| `DialogueLine.voice_id` | dropped — the writer reads no voice table (V3C-4); one neutral voice **demand** per speaker is derived (phase-B §2.2/§4.3) |
| `text_th` / `text_en` | `text_th` / `text_en` |
| — (absent in V1) | `text_zh`, `emotion`, `delivery_note`, `off_screen` — V3-new |
| `estimated_duration_ms` | `estimated_ms` (from `estimate_line_ms`, `S/story/prompts.py:367`) |
| `actual_duration_ms` | dropped from planning — measured in D/E |
| `critical_terms` | `critical_terms[]` (V1 shape, `S/contracts/season.py:339`) |
| `estimated_runtime_ms` (script-level) | `estimated_runtime_ms` (band 105–135 s) |

**V2 `EpisodePack` (`S/contracts/v2.py:353`) with `EpisodeScene` (`:310`) and `PackBeat` (`:297`):**

| V2 field | V3 destination |
|----------|----------------|
| `episode_id` / `season_id` / `approved_scope_hash` / `episode_number` | as above |
| `duration_target_ms` (validator 180–300 s, `:357`) | `duration_target_ms = 120_000` (band via `estimated_runtime_ms`) |
| `character_logic[]` | `psychology[]` (start/end states per appearing principal **or supporting** character, C-M13a) + `ContinuityStateV3` psychology |
| `promise` / `escalation` | `promise` / `escalation` |
| `payoff_debt[]` (free text, `:361`) | retained prose, **display-only**; machine-checked debt references use the ledger's `PayoffDebt.debt_id` (`:206`, PB5-5) |
| `scenes[].story_time` | `story_time` (reuses `StoryTime`, C-N10) |
| `scenes[].location_id` (asset ID) | **logical** location demand ID + light state |
| `scenes[].visible_character_ids` (`:314`) | `visible_cast[]` with framing |
| `scenes[].prop_ids` | `props[]` (demand ID + holder + state; proof-prop flag in the demand list, C-N2) |
| `scenes[].wardrobe_assignment_ids` (V2 asset rows, `M/0019…sql` `SceneWardrobeAssignment`) | **logical** outfit + appearance-state demands for every visible character (asset binding is C's `CastBinding`) |
| `scenes[].scene_number` (`:310`) | dropped — the `scenes[]` array order is the episode's scene order and `scene_id` is the identity; a positional number is derivable (index + 1) and no V3 validator or consumer reads one |
| `scenes[].beats[]` (`PackBeat`, `:297`) — per field below | `beats[]` + `effects[]` (typed, PB-12) |
| `PackBeat.beat_id` | `beats[].beat_id` |
| `PackBeat.visible_action` | `beats[].text` (the beat's on-screen content) |
| `PackBeat.function` | dropped — a free-text structural label; V3 derives beat structure from the typed effects and the deterministic critics, and no V3 validator consumes it |
| `PackBeat.reveal_ids` | `beats[].reveals[]` (secret IDs, ledger-bound) |
| `PackBeat.proof_object_ids` | the referenced props' **proof flag** on their demands in `SeasonDemandListV3` (C-N2) — not a beat field; demand completeness (B-T8) checks it |
| `PackBeat.required_asset_ids` | dropped — asset IDs are absent by design (phase-B §2.1); the V2 "required asset" relation becomes the scene's wardrobe/props demands, bound to assets only in C (`CastBinding`) |
| `PackBeat.dependency_beat_ids` | dropped — with the scene-level dependency graph (below): V3 ordering authority is the explicit `ContinuityStateV3` chain + deterministic critics, not an intra-pack dependency graph |
| `PackBeat.state_in` / `state_out` | dropped — per-character `psychology[]` start/end states (C-M13a) plus the `ContinuityStateV3` chain carry V3 state; `StateValue` deltas are not stored |
| `scenes[].dependency_scene_ids` / scene `state_in` / `state_out` | dropped — V3 continuity is the explicit `ContinuityStateV3` chain + deterministic critics, not intra-pack state deltas |
| `scoped_map_only` (`:363`, rule `S/story/script_maker.py:818`) | **absent by design** (R-3.1: every pack is full) |
| `record_id` / `version` / `content_sha256` / `valid_from` / `valid_until` | the V3 append-only document envelope (§2.2) — **the validity window is retained** with the same semantics (`V2Record` envelope mirrored, §2.3; B1-9) |

## 4. Readers and `WORKFLOW_MISMATCH` guards (C-M10)

**The compatibility reader** (new, `S/story_v3/reader.py`): `read_episode_story(tx, episode_id) ->
EpisodeStoryView` returns the version-tagged view — `V1(EpisodePlan, Script)`, `V2(EpisodePack)` or
`V3(EpisodePackV3)` — selected through `episodes.season_id → seasons.workflow_version` (A1 0028),
whose **enforced vocabulary is exactly `v1`/`v3`** (the 0028 CHECK): there is no `v2` workflow —
historical V2 packs are the legacy partition under `v1` seasons, so the reader never resolves a
"v2" workflow version (B1-4). Selection:

- **`v3`:** select the binding at the episode track's **current `content_revision`** (§2.6 — the
  row at the episode's current fence value), then load the pack by the binding's exact
  `pack_record_id`/`pack_version`/`pack_sha256` and verify the record's recomputed hash. Resolve the
  expected planning scope through the binding's STORY LOCK approval (via
  `story_lock_approval_event_id`): its `extension_id`, when present, otherwise its season ID
  (B1R2-2 — §2.6 stores no `planning_scope_id` column, so the expected scope is derived through the
  approval, never read off the binding; comparing the pack's `planning_scope_id` with the binding's
  `season_id` alone would reject extension packs). Verify approval/episode/extension ancestry and
  range, binding season and episode number, then compare the pack's scope and number. The approval
  event must **be** STORY LOCK authority — `gate_type = 'STORY_LOCK'` **and** `action = 'APPROVE'`
  (b1 fix round, 23 Nov: entity/ancestry checks alone admitted a decided `SEASON_CONCEPT` approval
  or a `STORY_LOCK` rejection as authority), and the binding's `season_id` must equal the
  **episode's** `season_id` (the same fix round: a binding internally consistent with another
  season must not serve that season's story at a matching episode number). Any mismatch
  fails without fallback. A missing binding or episode row is `NotFound`; a hash or scope mismatch
  is `Conflict` (the store discipline). B-T2 tests both season and extension bindings.
  **(Build pins, P5)** the binding's `pack_sha256` is the pack record's **seal** (`content_sha256`,
  the RecordRef identity StoryLockBindingV3's members and the PB-9 pins use) — the document column
  keeps the whole-record canonical hash, and the reader verifies BOTH (column vs recomputed, seal vs
  binding). On the `v1` arm, more than one current V2 pack claiming the episode is a `Conflict`
  (ambiguity corrupts the selection; never silently treated as absent), and the V1 pair reads
  `episodes.plan` plus the script at `episodes.current_script_id` (script absent until scripted;
  plan absent → `NotFound`).
- **`v1`:** explicitly select a **qualifying V2 pack when one exists** (the episode's current
  `EpisodePack` document in `v2_contract_documents`, validated under schema `2.0`; V2 pack reads
  reuse `read_v1_manifest` (`S/contracts/v2.py:1041`) where it applies), **otherwise** the V1
  `EpisodePlan` + `Script` pair, validated under schema `1.0`.
- **No fallback:** a corrupt **selected** V2 or V3 record fails — `Conflict`/`NotFound` as above —
  and never triggers fallback to the other variant; each payload is validated under **its own**
  schema version and hash rules.

**A V1 or V2 consumer given a V3 episode raises `WORKFLOW_MISMATCH`** (phase-A §1) — enforced at the
consumer entry points below, not inside the reader (the reader itself is version-aware by contract).

**One pinned guard site per §2.3 consumer** (phase-B §2.3 requires the B1 note to confirm the qa
trio per module and pin exactly one site each — an existing A1 guard, a dispatch guard, or a new
module guard B1 adds). **B1-3: each row pins an exact callable and the transaction/workflow context
available there** — a `require_workflow` guard needs a transaction, so pure functions over
already-loaded records are never named as guard sites; they are preserved **behind** an explicitly
guarded boundary. **B1R2-1: guards sit inside entry transactions, before legacy-document reads or
early returns; entry methods without `tx` open an explicit workflow-check transaction before
interpretation/effects, and generic persistence entries get an explicit, ancestry-validated scope.**
All callables verified present @ `a34a9ff`:

| Consumer (phase-B §2.3) | Pinned guard site — exact callable (context) | Class |
|-------------------------|---------------------------------------------|-------|
| D: `S/story/directing.py` (`compile_episode_pack` `:101`, `invalidated_shot_ids` `:418`) | the module is **pure** (verified: every callable takes loaded records; no transaction anywhere, and `compile_episode_pack` has no caller in `src/` today) — its only transaction-bearing loaders are A1's guarded story-service compile boundary `compile_season` (`S/story/service.py:473`) / `_claim_episode` (`:733`) / `_persist_success` (`:1321`); the pure compiler stays behind that boundary, and D's single-shot compiler entry takes its own module guard in D's note | existing A1 guard (boundary) |
| D: `S/references/v2_planning.py` (+ `v2_binding.py`) | new module guards at `V2ReferenceRepository`'s transaction-bearing planning entries — `prepare_demands` (`:239`), `persist_generated` (`:295`), `persist_document` (`:366`; the repository holds the db, `:174`). The generic persistence entry `persist_document(tx, record)` takes no episode/season parameter of its own, so it is given an **explicit, ancestry-validated scope** (B1R2-1): the caller names the scope the write belongs to, the guard validates the record's ancestry against that scope's track before any write, and a scope that does not ancestry-validate refuses. `validate_episode_reference_state` (`:550`) is pure over already-loaded records and stays behind the boundary (no separate guard); `v2_binding.py` is enumerated separately in the shared fixture (below) | B1 module guard |
| D: `S/references/v2_dispatch_context.py` | new module guard at `load_reference_context` (`:186`) — it **owns a transaction and directly interprets episode records** (the episode row read at `:204`, then the legacy `_current_doc` loads), so leaving its module without a guard left this entry uncovered (B1R2-1). The guard runs inside that entry transaction, before any legacy-document read | B1 module guard |
| D: `S/rendering/routing.py` (`ShotRouter` `:262`) | new module guard at `ShotRouter.route_shot` (`:279`) — the routing entry the D compiler calls. `route_shot` has **no caller transaction** (persistence opens a separate transaction later), so this entry without `tx` **opens an explicit workflow-check transaction before interpretation/effects** (B1R2-1). `RoutingPolicy` (`:146`) is configuration, not an entry — no guard | B1 module guard |
| D: `S/qa/continuity_sources.py` | new module guard at `V2RecordContinuityExpectations.continuity_expectations` (`:112`) — the entry that opens the module's transaction; the guard runs **inside that entry transaction, before legacy-document reads or early returns** (B1R2-1: the manifest-state early return at `:127` fires before either v0.2 helper site, so guarding only `_verified_doc` (`:38`) / `_current_script` (`:76`) left those paths uncovered). The readers stay behind the guarded entry | B1 module guard |
| E: `S/editing/service.py` (`_claim` `:638`, `_persist` `:994`, `rebuild_caption_outputs` `:226` — A1 §7 inventory) | **existing A1 refusal guards** — B1 adds nothing | existing |
| E: `S/editing/edl.py` (`build_edl`, `:102`) | `build_edl` is pure over loaded sources (no transaction) — guarded at its transaction-bearing caller `S/editing/service.py assemble_episode` (calls `build_edl` at `:605`): new module guard at `assemble_episode` entry; the builder stays behind it | B1 module guard (service entry) |
| E: `S/editing/captions.py` (`spot_caption_track`, `:49`) | `spot_caption_track` is pure (no transaction) — guarded at its transaction-bearing caller `S/editing/service.py _execute` (calls it at `:791`): new module guard at `_execute` entry; the variants path `S/editing/variants_service.py _export_hooks` (calls it at `:1845`) reaches the spotter only through the public hooks entry, which takes its **own** module guard (b1 fix round, 23 Nov: `generate_hook_candidates` called `_export_hooks` directly with no guard — a V3 episode died `NotFound` at `_require_main_edl` instead of `WORKFLOW_MISMATCH`; the guard opens the workflow-check transaction before that first legacy read) | B1 module guard (service entry) |
| F: `S/review/packages.py` (`store_release_package`, `:216`) | **existing A1 refusal guard** (A1 §7 boundary table) | existing |
| F: `S/review/intake.py` progress views | **existing A1 refusal guards** (`_status`/`_phase`/`_workbench`, A1 §7 inventory) | existing |
| F: `S/community/grounding.py` (`load_facts`, `:179`) | new module guard at `load_facts` — takes `tx` (the transaction entry); `validate_claims` is pure over its facts and stays behind the boundary | B1 module guard |
| qa: `S/qa/coverage.py` | **dispatch guard only** — pure functions over records already loaded inside job/review execution behind A1's replay guard (`S/workers/runtime.py:216`); the one qa module that qualifies for the pure-helper treatment (B1-3) | existing dispatch |
| qa: `S/qa/observation.py` (`ObservationService.observe_media`, `:366`) | new module guard at `observe_media` — a direct service entry point that reads the database and performs effects (build → replay-check → reserve → dispatch → freeze); covered **as well as** worker dispatch, not only behind it | B1 module guard |
| qa: `S/qa/comparison.py` (`ComparisonService.compare`, `:642`) | new module guard at `compare` — likewise a direct database-reading, reserving service entry (load → replay-check → reserve); covered as well as worker dispatch | B1 module guard |

New module guards follow A1 §7's shape: refusal after owner access, **before** projection or
package interpretation — `WORKFLOW_MISMATCH` (409), never a filtered-away NotFound. B migrates no
consumer (phase-B §2.3): the guards make the listed D/E/F entries refuse V3 rows until each owning
phase moves them to the V3 reader.

**(Build pins, P6)** The tx-less entries (`route_shot`, the editing/qa service entries) share one
helper `require_episode_workflow(db, episode_id, expected="v1")`, added to A1's
`S/core/workflow.py` beside `require_workflow` — it opens a `readonly=True` transaction (a plain
read, no locks — §8's read row) and calls `require_workflow` inside. The generic persistence
entries take the named scope as a **keyword-only** parameter: `persist_document(tx, record, *,
season_id)` and `persist_companion_records(records, *, season_id)`; the ancestry check compares
the record's own `season_id` field against the scope when the model carries one (`EpisodePack`,
`WardrobeBible`, `StyleBible` …), **resolves an episode-bound record's ancestry through its
`episode_id → episodes.season_id`** (b1 fix round, 23 Nov: `PromptManifest`/
`SceneWardrobeAssignment`/`StateEvent` carry an episode id and no season id — an unresolved or
mismatching ancestry refuses, so a V3 episode's record cannot ride an unrelated V1 scope;
`ShotReferenceBinding`/`PropSheet`/`LocationLayout` carry neither —
scope-check only), and callers inside `src/` name the scope by the episode's own season row.

**Shared fixture (B-T2):** the guard inventory lives in one imported module —
`X/integration/v3/guard_inventory.py` holds **two enumerations** (B1-3): the entry-point table (A1's
A-T5 rows + the B1 rows above, `load_reference_context` included), and a **separate list of the
binding/dispatch modules** that carry no module guard of their own — `S/references/v2_binding.py`,
the `_export_hooks` caption path (`S/editing/variants_service.py:1845`), and the workers dispatch
boundary — each asserted reachable only through a guarded entry. The fixture **tests direct calls
with V3 episodes lacking legacy documents, alongside worker paths** (B1R2-1): every entry-table site
is invoked directly on a V3 episode that has no V1/V2 documents and must still refuse
`WORKFLOW_MISMATCH` — the refusal comes from the guard, not from document absence. A1's
`test_discriminator.py` and B1's `test_guard_sites.py` both **import** it. No re-edited copy of A1's
A-T5; refusals never hard-code D/E/F future state (each site asserts only "V3 episode →
`WORKFLOW_MISMATCH`; V1 episode → unchanged behaviour").

## 5. The contract-delta register (D1..D6; C-B1, first-class deliverable)

The spec assigns D1..D5 (phase-B §2.4). D6 is **this note's addition** under the standing rule
("any B identifier that crosses an A-phase enforced contract is checked against that contract's
enforced vocabulary before the B1 note is accepted") — B1 itself creates enforced vocabularies that
B2–B6 will cross, so they are registered now.

| # | Delta | Contract touched | Mechanism / vocabulary match |
|---|-------|------------------|------------------------------|
| **D1** | Step keys `step_01` = Script Maker, `step_02` = bible, `step_03` = episodes | A2's `budget_steps` CHECK (`step_01..step_10`, `launch`, `episode_production`) and `md_reservation_step_rules` (A2 §2.2) | **Adopt; no CHECK amendment.** Verified against A2 §2.2's enforced trigger: `SEASON_SETUP` accounts admit reservations under `step_01..step_04`/`step_10`/`launch` — B's three keys are inside the enforced set. Pilot calls are unmetered (`llm.subscription`): **B writes no reservation and posts no charge**; when a metered adapter ships (O-5), B's flows name these keys against the `SEASON_SETUP` account. B1 builds no admission logic |
| **D2** | Decision-target kinds `PROPOSAL`, `EPISODE_PLAN`, `BIBLE_SECTION`, `SEAM`, `TIER` | A1's `RevisionTargetKind` + validators (A1 §4, `S/contracts/v3.py`) and `V3DecisionCommand`; targets are jsonb validated in Python (A1 §2.3), never a SQL CHECK | **Contract-code delta, no SQL DDL** (ruled at critique — OQ-1): `RevisionTargetKind` gains the five values **with explicit serialized wire values** (`proposal`, `episode_plan`, `bible_section`, `seam`, `tier`) beside A1's unchanged existing lowercase values (`episode`, `character`, `voice`, `reference`, `story_unit`, `note` — A1 §4 serializes kinds as lowercase; B1-7); `V3DecisionCommand` gains an optional typed `target: RevisionNoteTarget | None = None` that is **absent for A1's existing gates by enforcement, not convention** (B1-7): the validator **requires** the proposal target `{kind: PROPOSAL, id: proposal_id}` on a LOCK Approve (phase-B §3.3) and **rejects a non-null decision target on every gate/action combination that does not define one** — A1's existing gates therefore admit only `None`, so A1's behaviour, note and build are not reopened (phase-B §2.4). Regenerated `schemas/v3` ship in B1's contract bump. Target-ID derivations (uuid5, §2.1's namespace): `PROPOSAL` → the slot's `proposal_id`; `EPISODE_PLAN` → the pack record `uuid5(STORY_V3_NS, "episode:<scope>:<n>")`; `SEAM` → `uuid5(STORY_V3_NS, "seam:<scope>")`; `BIBLE_SECTION` → `uuid5(STORY_V3_NS, "bible-section:<scope>:<section_path>")` over the dotted section path in master §4.2 Joey order (`premise`, `thesis`, `timeline`, `era_aesthetics`, `world_rules`, `locations`, `factions`, `characters`, `relationships`, `story_engines`, `production_rules`, plus the V3 sections `camera_package`, `palette`, `lighting_language`, `pacing_rule`, `ledgers`, `initial_continuity`); `TIER` → `uuid5(STORY_V3_NS, "tier:<scope>:<character_key>")`. Validation stays A1's and extends to notes: every decision and note target is checked at decision time against the **activation's recomputed binding units** (A1 §4/§5; phase-B §3.3's Revise note targets included) |
| **D3** | ~~`edit_tier` command-table row~~ — **cut with OB-13** (post-pilot; the standalone command is B7's): tiers are edited only through a `TIER`-targeted STORY LOCK Revise. The number stays retired | A1 §6 command format | — |
| **D4** | Citation convention | — | This note's header (phase-B §2.4 D4); swept with the note |
| **D5** | B's caller-transaction completion seam | A1/A3 job lifecycle + lock order (runtime calls the handler first, finishes after — verified `S/workers/runtime.py:412` handler call + finish; `finish` at `S/core/jobs.py:1066`; OB-9) | **Registered here; ships in B2** (PB5-2): proposal completion + LOCK opening, incl. the B2 commit-boundary crash case; B3 uses it for bible completion + continuation; B4/B5 add the joins. **The mechanism is pinned in phase-B §2.4 D5/§7.1 (OB-1): the `CompletedInTransaction(job_id)` runtime outcome and `JobService.finish_in(tx, job_id, *, worker_id, outcome, now)` (the `_lock` → `_holds_lease` → `_apply_finish` sequence inside the caller's transaction), with the v1.4 lock chain as pinned there.** B1 creates everything the seam persists into — `logical_work_id`/`replaces_job_id` (A1 0031), the document store (§2.2), the generation-round store (§2.4) — and **no** seam code |
| **D6** (B1-added) | B1's own enforced vocabularies for B2–B6 | new: `v3_story_documents.contract_type` CHECK (§2.2); `v3_llm_prompts` identity + `owner_package` CHECK (§2.5); the five `story_v3.*` job types (§6) and their enqueue/dispatch split; the **`intake.replaced` event name + payload shape** (§7; B1-10); `STORY_V3_NS` + the uuid5 derivations (§2.1); `V3ProductionLimits` values (§2.3) | Registered so later B packages cross **this** note's enforced vocabularies the same way B crosses A's: a B2+ identifier touching any of these is checked against it before that package's build, and a change is a new register row, not a silent edit |

**Standing-rule compliance beyond the table** (phase-B §2.4): the LOCK Approve target and Revise
note targets ride D2 (validated against the activation's binding units, A1 §5); the continuation
idiom rides A1's
`replaces_job_id` validation — one `logical_work_id` per replacement link (A1 §2.4) — so the round
number scopes the **semantic key**, never the logical work ID (§6).

**(Build pins, P7 — corrected in the b1 fix round, 23 Nov)** D2's requirement sits on the
**command model**: the LOCK Approve is the **`SEASON_CONCEPT`** gate (phase-B §3.3 — the fix
round's BLOCKING finding; the earlier "STORY LOCK + APPROVE" pin here misread §3.3's title), so
SEASON_CONCEPT + APPROVE refuses a missing or non-PROPOSAL target; every other gate/action
combination refuses a non-null one — **including STORY_LOCK + APPROVE**, whose Approve defines
no decision target (phase-B §5.3; its Revise targets ride notes) (the exact validator branches
in `S/contracts/v3.py::_decision_rules`). The B2 Approve callback adds round-membership against
the bound round's slots — not B1's. Consequences pinned: the `V3DecisionCommand__approve`
example is a SEASON_CONCEPT Approve carrying a stable synthetic proposal target; the offline
pilot's STORY LOCK Approve carries **no** target; the HTML decision form
(`S/review/v3_api.py::decide_form`) keeps its `target_kind`/`target_id` form fields so both
surfaces still build every gate×action (A1V-6); test helpers that build a SEASON_CONCEPT
Approve (e.g. `test_commands.py`'s fence row) add a **stable** synthetic target (same-key
replays must build byte-identical content). The regenerated `schemas/v3`+`examples/v3` surface
is exactly the 10-file allowlist the extended generated-contracts test asserts.

## 6. Jobs: the five `story_v3.*` registrations (C-M20)

**B1 registers all five job types** (enqueue-allowed; handlers land per package) so B2's Approve can
enqueue `story_v3.bible` (B3's handler) and B4's last episode can enqueue `story_v3.season_critic`
(B5's) at their own gates. Registration = `JOB_SPECS` entries (`S/contracts/jobs.py:69`, the
generated-contract registry) + the dispatch-availability rule below. Queue: the existing
**PRODUCTION** lane (`QueueName.PRODUCTION`, `S/contracts/enums.py:242`; phase A added no lanes,
phase-B §7.2).

| Job type | Input model (extends `V3ScopedStepInput`, A3 §2.2) | Extra input fields | Handler ships |
|----------|------------------------------------------------------|--------------------|---------------|
| `story_v3.propose` | `ProposeStepInput` | `round` (the scope's proposal round — never resets, OB-14), `generation_round`, the frozen intake ref `(record_id, version, content_sha256)` | B2 |
| `story_v3.bible` | `BibleStepInput` | `round`, `generation_round`, `lock_authority`, the frozen intake ref | B3 |
| `story_v3.promote_profile` | `PromoteProfileStepInput` | `character_key`, **`round`** (B1-6 — the key formula needs one; allocation below), `generation_round`, the frozen intake ref | B3 |
| `story_v3.plan_episode` | `PlanEpisodeStepInput` | `episode_number`, `round`, `generation_round`, `lock_authority`, `bible_version`, the frozen intake ref | B4 |
| `story_v3.season_critic` | `SeasonCriticStepInput` | `round`, `generation_round`, the frozen intake ref, repair origin + authorized episode set (PB-4) | B5 |

All carry `expected_content_revision` (the 0035 fence CHECK enforces its presence on `track`-bearing
rows; A3 §2.1) and `track='planning'`; `paid=False` (pilot calls are unmetered `llm.subscription`;
B posts no charge — D1). Owner module `story_v3`.

**Work identity and semantic keys (phase-B §7.1, restated as the enforced formulas):**
`logical_work_id` ∈ {`propose:<scope>`, `bible:<scope>`, `plan:<scope>:<n>`,
`profile:<scope>:<character_key>`, `season-critic:<scope>`}; `jobs.semantic_key`
(`M/0001…sql:78`, UNIQUE) = work id + round + **generation-round identity** — `plan` adds
`(scope, n, lock_authority, bible_version, round, generation_round)`. A Revise's round *k+1* differs by round; a terminal-failure retry differs by the
advanced generation round (§2.4); a deliberate re-plan therefore never dedupes to a no-op (C-M1),
and replacements chain through `replaces_job_id` under the unchanged `logical_work_id`.

**Round allocation for all five job types (B1-6 — every key formula needs a round; v0.1's
`PromoteProfileStepInput` had none):**

| Job type | Applicable `round` (source) |
|----------|------------------------------|
| `story_v3.propose` | the scope's proposal round: 1 on the initial intake; *k+1* on each LOCK Revise (repair attempts are call-level, not round-level — C-N9; the round never resets — OB-14) |
| `story_v3.bible` | the scoped bible generation round: 1 on the initial post-Approve run; *k+1* on each bible regeneration (a bible-section Revise) |
| `story_v3.promote_profile` | the round of the scoped bible generation whose finalization promoted the role — first promotion carries that bible round; a re-promotion after a later bible revision carries the later round (PB-13) |
| `story_v3.plan_episode` | the episode's planning round: 1 on the initial plan; *k+1* on each re-plan (episode Revise, repair-round membership, deliberate re-plan — C-M1) |
| `story_v3.season_critic` | the season-critic round: 1 on the initial pass; *k+1* for each repair round and each post-Revise critic pass (C-N13: the work ID's fourth component is this round) |

**Dispatch availability (the C-M20 mechanism, with its runtime contract pinned — B1-11).** Verified:
a claimed job whose type has no handler in the deployment **fails** — `Failed("NO_HANDLER")`
(`S/workers/runtime.py:237-241`) — and `JobService.claim` (`S/core/jobs.py:478`) today receives no
deployment-handler information at all. Between B2 (enqueue) and B3 (handler) that would burn a round
and project `BLOCKED (failed)` on healthy work. B1 therefore pins the concrete contract: **`claim`
gains an immutable deployment handler-availability set** (the frozen set of handler-registered job
types, built once per worker at startup and passed in), and candidate selection **excludes
unavailable B1-registry types (`story_v3.*` with `track IS NOT NULL`) before any candidate row is
locked** — an unavailable head-of-queue candidate is skipped, the next runnable work claims, and the
skipped job stays QUEUED with `run_after` untouched until its package's deployment arrives. The rule
applies only to B1-registry types; **legacy unknown-handler behaviour is preserved byte-identically**
— a V1 job with no handler still fails `NO_HANDLER`. B-T2 asserts: (a) an unavailable head candidate
followed by runnable work — the runnable job claims; (b) the skipped job's attempts and events are
unchanged; (c) after the handler is installed, the job claims. (See OQ-2.)

**(Build pins, P8)** The five step inputs live in `S/contracts/v3_story.py` (beside the records —
`contracts/jobs.py` imports them for `JOB_SPECS`; no import cycle; like A1/A3's job-input shapes
they are **not** generated-contract schemas): a shared `_StoryV3StepFields` base carries
`round`/`generation_round`/`intake_ref: RecordRef` beside the `V3ScopedStepInput` fence base.
`SeasonCriticStepInput` carries `repair_origin: Literal["automatic", "human-revise"] | None` (None =
the initial pass, PB-4) and `authorized_episode_numbers: tuple[int, ...] = ()` (distinct, each
1–8999, OF-3). The work-identity formulas are functions in the same module —
`story_v3_logical_work_id(kind, scope, *, n, character_key)` and
`story_v3_semantic_key(job_type, scope, *, round, generation_round, n, lock_authority,
bible_version, character_key)`; the key string format is pinned by the tests as
`<job_type>:<scope>[:<character_key> | :<n>:<proposal_sha256>:<approval_event_id>:b<bible_version>]:r<round>:g<generation_round>`.
`claim`'s parameter is `handler_job_types: frozenset[str] | None = None` (None = nothing filtered,
the legacy path byte-identical); the exclusion sits in the candidate SELECT's WHERE clause —
`AND (job_type NOT LIKE 'story_v3.%' OR track IS NULL OR job_type = ANY(%s))` — ahead of the
`FOR UPDATE SKIP LOCKED` row lock. `WorkerRuntime.__init__` freezes
`frozenset(deployment.handlers)` once and passes it on every `run_cycle` claim (the
"built once per worker at startup" side).

## 7. The command rows (phase-B §9; A1 §6 format)

`TrackService`/`StoryV3` command surfaces; human commands run through `IdempotencyService.execute`
with A1's §5 preflight seam (`NOT_AVAILABLE` before any write when a dependency is unshipped).
Replay: idempotency key (human) / semantic keys (system). Activation = the package that ships the
row's effect.

| Command | Actor | Scope / revision owner | Prerequisites | Effect (edges) | Writes · jobs · events | Activation |
|---|---|---|---|---|---|---|
| `submit_v3_intake(mode, idea_line, hints, requested_count)` | Operator (human session + CSRF) | season / — (via `create_v3_season_in` (extracted in B2), B1-5) | `mode = TITLE` only (`TREND` → `MODE_UNAVAILABLE` **before any write**, C-N12); `idea_line` 1–300; `requested_count` 20–30 (default 24, O-B2) | **One outer intake idempotency transaction owns season creation, ownership, setup state, intake, generation identity and proposal enqueue** (B1-5): the composition calls **`create_v3_season_in` (extracted in B2, OB-6)** carrying A2 §7's audited writes (seasons + `season_tracks` + `season_budget_mutex` + `SEASON_SETUP` account + `season_owners` creator link); A2's `create_v3_season` **delegates to it without nesting `execute`** (its own `execute` opens the transaction and calls it — A2's standalone behaviour, exact event set and replay semantics unchanged; B2 extracts it from the inner `action`, `S/core/v3_tracks.py:1046-1084`). Then: `ConceptIntakeV3` v1; generation-round row created (§2.4); enqueue `story_v3.propose` round 1; planning `IDEA → PROPOSED` runs **only on the scope's initial proposal completion** (PB5-3, via the D5 seam) — not in this command | W: the helper's audited creation writes + intake document + generation-round row, all in the one outer transaction · J: `story_v3.propose` · E: **exactly one `season.created` with payload `{season_id, workflow_version}`** — A2 v1.3 §7's exact creation event, on first success only; **a matching replay emits none** (no `season.created_v3`, no `track.created` — A2 replaced that older set; B1-10) | **B2** (phase-B §11 B2 "Intake + Mode A refusal"; needs A2's `create_v3_season`, refactored onto `create_v3_season_in`) |
| `reopen_v3_gate(gate, scope)` | Operator (human session + CSRF; owner scope enforced, PB5-1) | season: `season_tracks.revision` (PB5-1; the extension-scope entry moves to B7 — OB-12) | the gate's scope was rejected with its planning state (`PROPOSED` at LOCK, `PLANNED` at STORY LOCK) and required work completed; refused after Approve / during Revise regeneration; expected revision matches; the gate's phase handler registered; no activation already open for the (gate, scope) | opens a fresh activation over the **recomputed current binding** via A1's `open_gate`, preserving every prior decision — the re-entry path after Reject at either gate | W: `gate_activations` row · J: none · E: `gate.opened` | **B2** (LOCK gate; PB-14); the STORY LOCK gate becomes decidable with **B5**'s handler |

**Cut from the table with phase-B v0.7 (post-pilot B7):** `replace_v3_intake` + its `intake.replaced`
event (D6 vocabulary stays registered; OB-14 — a fresh idea is a new `submit_v3_intake`), the standalone
`edit_tier` (OB-13 — tier edits ride the `TIER`-targeted STORY LOCK Revise), and `create_extension`
(OB-12 — the extension flow moves to B7 with F11).

**Revision effects and replay refusal, stated per command (B1-10).** `submit_v3_intake`: creates
the season — `season_tracks` starts at its initial revision and the command advances no revision of
its own. `reopen_v3_gate`:
the revision effect is A1 `open_gate`'s own (this command adds no extra advance). For **every** row:
a matching replay (same idempotency key, same parameters) returns the stored response and writes and
emits nothing; the same key with different parameters raises `IdempotencyConflict` (A2 §7's rule,
restated for each B command).

Both rows' transactions are audited in §8. The D5 seam's mechanism and lock chain are **pinned in
phase-B §2.4 D5/§7.1 (OB-1)** — `CompletedInTransaction` + `finish_in`, the v1.4 chain as written
there; B2 builds it — B1 registers it and creates its persistence targets only.

## 8. Transaction and lock audit (phase-A §6 order = A1 §9's table)

Normative order: **1** idempotency row → **2** `season_tracks`, then `season_extensions` →
**3** `episode_tracks` (id order) → **4** scope domain rows → **5** jobs (id order) →
**6** `provider_operations`/leases → **7** budget. Fence reads take track SHARE; amendments FOR
UPDATE (phase-A §6). Every B1-owned mutation, and every command row §7 pins for later packages:

| Mutation | Locks in order | Verdict |
|---|---|---|
| `StoryV3Store.save_bundle` (B2–B5 callers) | caller already holds **#2** scope track (FOR UPDATE in decision/command transactions; the D5 seam mandates it) → **#4** document INSERTs + predecessor current-flag UPDATE (keyed by the held scope; no new lock class; **no advisory lock, no document-row FOR UPDATE — OB-2**) | conforms — the rows are **guarded by the owning season's L27 row** (LOCK-ORDER v1.4.1 §3); version-consecutive check runs under the scope lock, so two writers cannot fork a version chain. **The B1 build registers `v3_story_documents`, `v3_episode_story_bindings` and the B-2 generation-round rows in `tests/lock_tracer.py` as guarded by L27 (not LEAF, not unregistered — OB-2c; `v3_llm_prompts` is a standalone short transaction, row 4, and needs no guard)** |
| Generation-round advance (§2.4) | inside the caller's transaction that already holds **#2** FOR UPDATE (`replace_v3_intake`; the retry path) → counter UPDATE | conforms — no separate lock; monotonicity is the held track lock |
| Generation-round lazy create | **#2** held → `INSERT … ON CONFLICT DO NOTHING` | conforms |
| Prompt registration (B2–B5, at composition/import) | own short transaction; PK-conflict-tolerant INSERT; **no** track/job/budget locks (registry rows are not scope state) | conforms — no ordering interaction; the byte-compare refusal is conflict-free under the PK |
| `v3_episode_story_bindings` insert (B5 STORY LOCK Approve) | inside the A1 decision transaction: **1** idempotency → **2** `season_tracks` → **4** seasons/approvals → episode/track INSERTs (A2's `create_v3_episodes`) → binding INSERT (a domain row) → **5** the CD7 `cast_v3.enter_casting` INSERT when registered (LO-6; OB-8) → single revision advance | conforms — the binding is one more #4-class write in the audited A1/A2 chain |
| `submit_v3_intake` (B2) | **one outer intake idempotency transaction** (B1-5): **1** idempotency row → **`create_v3_season_in` (extracted in B2, OB-6)** (A2 §7's audited writes — seasons + `season_tracks` + `season_budget_mutex` + `SEASON_SETUP` account + `season_owners`; `create_v3_season` delegates to it, never a nested `execute`) → **#4** intake document + generation-round row → **5** `story_v3.propose` enqueue | conforms — the complete outer sequence is **new-row INSERTs for a brand-new season**: it takes no lock on any pre-existing row, and the phase-A §6 / A2 §8.1 order governs locks on **existing** rows (a transaction must keep the relative order of the locks it takes), so a creation-only transaction has nothing to invert — that is the new-row exception behind v0.1's blanket verdict (B1-5); the enqueue's semantic-key check is a plain read (`S/core/jobs.py:429-438`) |
| `reopen_v3_gate` (B2/B5) | **1** → **2** track → A1's `open_gate` admission checks under it → activation INSERT | conforms — A1's `open_gate` row plus the preflight |
| D5 completion seam (B2 ships) | handler's caller transaction (phase-B §2.4 D5/§7.1, **as pinned by OB-1**): **#2a** `season_tracks` FOR UPDATE (extension scope: then **#2b** `season_extensions` FOR UPDATE) → `fence` on the held rows (re-entrant) → **#4** `seasons` FOR UPDATE **only if** this completion may advance planning or open a gate → **#5** its own job row via `finish_in` (FOR UPDATE first — never `lease_guard` SHARE first, v1.4 LO-5) → `v3_story_documents` writes (L27-guarded, OB-2) → the join read over persisted members (plain reads) → `advance_planning`/`open_gate` (re-entrant; activation INSERT is LO-6) → continuation `enqueue` (INSERT; fence SHARE re-entrant) → the L2 outbox leaf last (v1.4 §4); the runtime outcome `CompletedInTransaction` + `JobService.finish_in` (`S/workers/runtime.py:412`, `S/core/jobs.py:1066`) | conforms by construction (phase-B §2.4 D5); the B2 commit-boundary crash case is B-T3's; B-T6 asserts the tracer records the chain with no LO-1/LO-5 event |
| B1 guard/reader reads (`require_workflow`, `read_episode_story`, registry lookups, and the explicit workflow-check transactions opened at `tx`-less entries — e.g. `route_shot`, B1R2-1) | plain reads, no locks | n/a |

No B1 mutation takes a #6/#7 lock (no provider operations, no budget writes in B1's scope). No
inversion is introduced: the store never locks a document row before the caller's track lock, and
the claim-boundary skip (§6) takes no lock at all (a candidate filter, A1 §7 class (b)).

## 9. Acceptance: what B1 gates, and what it prepares

**B1's gate rows (phase-B §11): B-T1 and B-T2.**

- **B-T1 (V3-AT-19) — migration upgrade on a populated V1+V2 database.** Fixture records named per
  C-N15: V1 seasons/episodes/approvals seeded through `S/testing/seed.py`; a V2 `EpisodePack` (and
  its `SecretLedger`/`SeasonStoryLedger`/`SceneWardrobeAssignment` companions) written through the
  committed V2 example builders (`S/contracts/examples.py:694` `V2_VALID_BUILDERS`) with historical
  values — `duration_target_ms = 240_000` (inside the frozen 180–300 s band,
  `S/contracts/v2.py:357`) and a V1 season with `expected_episode_count = 6`
  (`S/contracts/season.py:213`, inside the 1–10 rule). The test migrates that database through
  B-1..B-4 and asserts: every V1/V2 record still validates under its own schema; recomputed hashes
  byte-identical; no row deleted or rewritten; applied 0001–0070 checksums unchanged; the V1/V2
  contract modules byte-identical to `9757d42` (`git diff --exit-code 9757d42 --` over
  `S/contracts/season.py`, `S/contracts/v2.py`, `S/contracts/primitives.py`) and the regenerated
  V1/V2 schema artifacts byte-identical (OB-10 replaces the `ast.dump` fixtures); the four new
  tables guarded
  and in the catalog; fresh-create tail asserts B1's numbers.
- **B-T2 — version selection + guard enumeration + DDL/classification/claim behaviour.**
  `V3ProductionLimits` rejects a V3 record at 180_000 ms and a 10-episode V3 intake (20–30
  enforced); V1/V2 validators unchanged (byte-identical to `9757d42` and the regenerated artifacts,
  as B-T1 — OB-10); every guarded entry point
  from §4 — A1's A-T5 rows **and** the B1 module guards — enumerated through the shared
  `guard_inventory.py` fixture (the entry table **and** the separate binding/dispatch list), each
  refusing a V3 episode with `WORKFLOW_MISMATCH` while V1 rows pass unchanged, **and tested by
  direct call with V3 episodes lacking legacy documents, alongside worker paths** (B1R2-1); the
  **direct-SQL DDL
  tests** (B1-1): UPDATE on each frozen `v3_story_documents` column fails, the `current` flip
  succeeds, and INSERTs with a missing, null or non-string `schema_version` fail; the
  **schema-classification assertions** (B1-2): no `v3_story` model or example appears under V1/V2;
  the **reader selection tests** (B1-4): `v3` resolves through the current-`content_revision`
  binding with exact pack ID/version/hash verification and the §4 scope/episode-number check — the
  expected scope resolved through the STORY LOCK approval (`extension_id` when present, otherwise
  the season ID), approval/episode/extension ancestry and range verified, **tested against both
  season and extension bindings** (B1R2-2); `v1` prefers a qualifying V2 pack over the V1 pair, and
  a corrupt selected V2/V3 record fails without fallback;
  the **claim-availability tests** (B1-11): an unavailable head candidate followed by runnable work
  claims, the skipped job's attempts/events are unchanged, and the job claims after its handler is
  installed.

**Prepared but not gated by B1** (the clause each later package's gate exercises):

| Clause (owner) | B1's preparation |
|----------------|------------------|
| B-T3 (B2): D5 seam, LOCK decisions, intake/reopen lifecycle, PB-2 retry identity, **generation-linkage recovery (B1-6)** — changed-input collisions (`IdempotencyConflict` on a same-key/different-input enqueue), terminal retry, retention of successful siblings | the document store, generation-round store, the frozen intake references + `ProposalRoundV3` linkage (§2.4), D2 targets, job registration, §7 rows |
| B-T4 (B3): bible critic, tiers/promotion | `SeasonBibleV3`/`CharacterProfile` records; `character:` standalone key; prompts registry capacity |
| B-T5/B-T6 (B4): DB-role isolation; `LlmStep` per-call behaviour; registry-referenced prompts | record models free of asset/voice fields (§3 drops verified); `v3_llm_prompts` + `resolve_prompt`; the step-input `prompt_ref` surface (OB-3) |
| B-T7/B-T8 (B4/B5): typed-effect findings; demand completeness | `BeatEffect` union; demand-ID derivations; ledger sibling bound to `PayoffDebt.debt_id` |
| B-T9/B-T10 (B5): STORY LOCK transaction, tier revalidation (Revise entry) | `v3_episode_story_bindings` DDL (both fences); `StoryLockBindingV3` hash inputs incl. the PB-9 continuity pin. **B-T11 and the extension authorization are B7's (OB-12)** |
| B-T12 (B6): tabs 1–3 | readers/records the UI projects |

## 10. Risks

| Risk | Mitigation | Owner |
|------|------------|-------|
| The A-phase builds slip, moving B's real migration numbers | symbolic B-1..B-4 with a build-time tail re-audit (§0); purposes and order fixed | orchestrator |
| A queued, handlerless `story_v3.*` job fails `NO_HANDLER` in the B2→B3 window | the claim-boundary exclusion via the immutable handler-availability set passed into `claim` (§6), V3-scoped, applied before candidate row locking; V1 behaviour byte-identical | B1 builder |
| Slug-vs-class-name divergence from the V2 store pattern confuses later readers | one vocabulary for CHECK + uuid5 + store registry (§2.1/§2.2); OQ-5 records the alternative | B1 |
| Continuity drift between the bound packs and standalone states | `source_pack_version`/`source_pack_sha256` + binding-time verification (§2.3, PB-9) | B1 |
| Prompt registry rows drift from the code constants | append-only PK + byte-compare refusal; text changes are `version + 1` (§2.5) | B2–B5 |

## 11. Alternatives rejected (one per major choice)

| Choice | Rejected alternative | Why |
|--------|----------------------|-----|
| Four symbolic migrations, one purpose each (§1) | One `0036_v3_story` bundle | the A-phase convention (A1 §1) keeps upgrade-test attribution and guard attachment per purpose; a bundle mixes story content, coordination state and B5's fence table |
| Dedicated `v3_generation_rounds` table (§2.4) | Deriving the generation round from `ProposalRoundV3.version` counts, or a column on `season_tracks` | derivation fails for non-proposal works and retries that write no proposal version; a column on an A-owned table reopens A1's build for a B concern |
| DB-backed prompt registry (§2.5) | Code constants only, or widening V2 `PromptManifest` | PB-6 names "its own storage and symbolic migration"; the V2 manifest's validator requires shot/asset bindings (`S/contracts/v2.py:773-786`) — it cannot register an intake or bible prompt (O-B6) |
| `source_pack_version` on `ContinuityStateV3` (§2.3) | "Latest stored continuity" reads at binding time | PB-9: a mutable current state must not silently change what a prior lock bound; the pin makes the mismatch a visible refusal |
| Slugs as the `contract_type` vocabulary (§2.2) | V2-style class names | the spec's §2 table already speaks in slugs (`intake`, `proposals`, …); one vocabulary for CHECK, uuid5 and store registry beats mirroring a naming accident |
| Claim-boundary skip for handlerless V3 jobs (§6) | Letting them fail `NO_HANDLER` (today's runtime behaviour), or refusing the enqueue | a fail burns a content attempt and projects `BLOCKED (failed)` on healthy work; refusing the enqueue breaks the spec's cross-package sequencing (B2's Approve enqueues B3's handler, C-M20) |

## 12. Open questions

| # | Question | Recommendation |
|---|----------|----------------|
| OQ-1 | Phase-B §2.4 D2 says "B1 owns a migration in B's range: contract code + regenerated v3 schemas" — but targets are jsonb validated in Python (A1 §2.3), so D2 needs no SQL DDL. Reading? | **Ruled at critique (round 1, closing note: "D2 can be a contract/schema migration without an empty SQL file")**: the delta lands **in B1** (contract code + regenerated `schemas/v3` artifacts) inside B's migration range, with **no** SQL object and no empty-purpose file; B-1..B-4 (§1) are B1's actual migrations |
| OQ-2 | The claim-boundary skip (§6) is a runtime change in B1 — is a claim filter the right shape, vs. per-deployment queue filtering? | Ship the skip with the concrete runtime contract (§6, B1-11): the immutable handler-availability set is passed into `claim`, unavailable B1 types are excluded **before candidate row locking**, and V1 `NO_HANDLER` stays byte-identical — no new queue lanes. B-T2's clauses (skip-to-runnable with untouched attempts/events; claimability after install) pin it |
| OQ-3 | Should a Revise round also advance the generation-round identity? | No (§2.4): the round number already freshens the semantic key; advancing on Revise would needlessly change proposal-ID inputs mid-intake. Advance only on intake replacement (post-pilot, OB-14) and terminal-failure retry |
| OQ-4 | `STORY_V3_NS` value | `uuid5(NAMESPACE_URL, "https://microdrama.invalid/story/v3")` (§2.1) — the script-maker convention; a contract test asserts the constant and one derived ID for stability |
| OQ-5 | `contract_type` slugs vs V2's class-name keying | Slugs (§2.2); the store's model registry is the single translation point. Class names would double the vocabulary with no gain |
| OQ-6 | The extension authorization's table (phase-B §8) is created in B5, but `create_extension`'s atomicity is a B1-pinned row (§7). Allocation? | **(v0.4, OB-12)** the whole question moves to post-pilot B7 with `create_extension`; the v0.3 answer stands for B7: its note allocates the table (first B-number after B4's needs), B1 deliberately allocates nothing for it |
| OQ-7 | `v3_story_documents.planning_scope_id` has no FK (§2.2) — acceptable? | Yes: extensions arrive with A1 0030's table but the scope-resolution rule (season or extension, same-ownership) is Python-enforced at write time under the scope lock; an FK to two tables is not expressible, and a partial FK to `seasons` only would wrongly admit extension scopes' rows keyed to nothing |

## 13. Traceability

**Phase-B findings pinned here:** C-B1 (§5 register incl. D6); C-M10 (§4 guards + shared fixture);
C-M11/C-N22 (§0 deviations: none; the gate checklist = §5 register, §7 rows, §10/§11, §0); C-M20
(§6); C-N5 (§3 field mapping); C-N7 (§2.1); PB-1/D5 (§5, §8); PB-2 (§2.1, §2.4, §6); PB-6 (§2.5);
PB-9 (§2.3); PB-10 (§2.6); PB5-5 (§2.3); PB-14's storage side (§7); O-B1..O-B3, O-B6 (§2.2/§2.3).

**Round-1 critique map (v0.2 — all 12 ACCEPTED per `b1-critique-rulings.md`):** B1-1 → §1/§2.2 +
B-T2; B1-2 → §2.3 + B-T2; B1-3 → §4; B1-4 → §4 + B-T2; B1-5 → §7/§8; B1-6 → §2.4/§6 + B-T3; B1-7 →
§5 D2; B1-8 → §7/§8; B1-9 → §2.2/§2.3/§3; B1-10 → §5 D6/§7; B1-11 → §6 + B-T2; B1-12 → §2.5.

**Round-2 critique map (v0.3 — both ACCEPTED per `b1-recritique-rulings.md`):** B1R2-1 → §4 intro +
guard table + shared fixture + §8 read row + B-T2; B1R2-2 → §4 `v3` selection + B-T2.

**Requirement coverage (phase-B §14):** R-1.2/R-2.1/R-2.2/R-3.2/R-3.3 record shapes (§2); R-3.1
(no `scoped_map_only`, §3); R-2.3 ledger sibling (§2.3). B1 gates no R-ID end to end — the R-IDs
gate with their packages (§9's table).

— end of note —

# Phase C: Character bible → picks → wardrobe → voices → CAST LOCK

**Version 0.5, 19 Nov 2026** (v0.1 11 Nov, GLM draft; v0.2 applies the Goldfish rulings
(`phase-c-goldfish-rulings.md`); v0.3 applies the Codex round-1 critique rulings
(`phase-c-critique-rulings.md`) — all 16 findings ACCEPTED (PC-1..PC-16); **v0.4 applies the Codex
round-2 rulings (`phase-c-recritique-rulings.md`)** — all 7 ACCEPTED (PC5-1..PC5-7), replacement
wording folded into the sections it corrects; both operator items decided 14 Nov; v0.4.1 added the
round-3 APPROVE-WITH-CHANGES clarification PC6-1; **v0.5 applies `opus-review-phase-C.md` with the
operator's 19 Nov rulings (DECISIONS, "Phase C") plus the accepted cross-phase requests OF-3
(carrier exclusions) and OG-3/GD5 (the provisional-price exception)**). Author: GLM (spec draft
job); orchestrator Opus.

**Status: Opus review applied (`opus-review-phase-C.md`) with the operator's 19 Nov rulings
(DECISIONS, "Phase C"); no further Codex round (round budget).**

**Finding map (v0.5):** OC-1 → §1 item 2, §2.2 CD7, §4, §12, C-T3 · OC-2 → §3, §12, §15 O-C3,
C-T14a · OC-3 → §3, §8, C-T13d · OC-4 → §8, §10, §11, C-T13c · OC-5 → §10.1 (new), §8, §1.9,
C-T13e · OC-6 → §9 · OC-7 → §2.2 CD8, C-T13b · OC-8 → §1.9, §2.2 CD9, §8, §18, C-T13e · OC-9 →
C-T12 (inspection half) · OC-10 → §5, C-T6, §17 · OC-11 → §14 (C-T13 split into C-T13a–f), §13,
C-T11/C-T14a references · OC-12 → header erratum · OC-C1 (keep, B) → no change (C9b stays) ·
OC-C2 (A) → §5, §10, §13 C3 + "Deferred after the pilot", C-T6, §17 · OC-C3 (keep, B) → no change
(the adoption helper stays in C9; OC-8's clarification applies on top) · OC-C4 (A) → §2.2 CD6, §7,
§10, §13 C6 + "Deferred after the pilot", §17 · OC-O1 (B) → §1 item 5, §7, §17 · OC-O2 → answered
by the OC-O1/OC-C2/OC-C4 rulings · OF-3 → §8 step 5 · OG-3/GD5 → §2.2 CD10, §3, §5, §13 C3,
§15 O-C4, C-T14b, §17.

**Master:** [SPEC-v3.md](SPEC-v3.md) v0.4.6. **Depends on:**
- [phase-A0-spec.md](phase-A0-spec.md) v0.4 (`LlmStep`, the jobs schema incl. `defer_reason`; C consumes
  the jobs/runtime schema, adds no LLM calls);
- [phase-A-spec.md](phase-A-spec.md) v0.3: gates, the decision transaction, budget accounts/steps, the
  fence, the command table, the outbox event names;
- [A1-design-note.md](A1-design-note.md) v1.2 (+ A2/A3 notes): migrations 0028–0034+, the discriminator
  (`seasons.workflow_version`), `RevisionTargetKind`, `work_scope`, the lock order — audited against
  **[LOCK-ORDER.md](LOCK-ORDER.md) v1.3** (§10.1, OC-5);
- [phase-B-spec.md](phase-B-spec.md) **v0.4**: `SeasonDemandListV3` (§4.3), the STORY LOCK hand-off,
  `v3_story_documents`, `StoryLockBindingV3` (§5.4).

**Citation convention:** "master §x" = [SPEC-v3.md](SPEC-v3.md); "phase-A §x.y" = a real subsection of
`phase-A-spec.md`; "phase-A §2 item 7" = numbered **item** inside phase-A §2 (item refs always say
"item"); "A1/A2/A3 note §x" = the design notes; "B §x" = `phase-B-spec.md` v0.4; "DECISIONS" =
[DECISIONS.md](DECISIONS.md); "REQUIREMENTS" = [REQUIREMENTS.md](REQUIREMENTS.md). All citations were
swept in v0.2.

**Facts:** [c-factmap.md](c-factmap.md) (13 Nov), cited `FM §n`. The orchestrator's spot-checks confirmed
FM §1 (DDL and dead callers), §3, §5 (helpers unwired), §6–§8; v0.2 re-verified every code anchor this
spec cites directly; **v0.3 re-verifies the additional anchors its folded replacements cite**
(`models.py:27`, `season.py:489–492`, `models.py:122–125`, `service.py:228/287/397`, `db.py:193`,
`v2_planning.py:1067–1072`, `0002:142`). Code references relative to `microdrama/src/microdrama/` (`S/`); migrations `M/`;
tests `X/`. Migration numbers here are **symbolic `C-1…C-n`**; real numbers are allocated in the C1 note
after A and B land. **`C-3` is dropped in v0.2 (§2); the remaining symbolic names are unchanged.**

**Owns:** V3-AT-5, 6, 7, 15, 22, 23, 33 and the **offline half** of V3-AT-28 (its live half — real ARISA —
is phase G's), plus R-4.1..R-4.11, R-12.1..R-12.5, R-12.9 (master §15.1–15.2). R-12.7 is A-owned; C
consumes its `step_04` key.

**Erratum requested (not edited here):** master §4.4.4 items 3–4 still say "per expression"; DECISIONS
12 Nov supersedes them (one neutral clip per speaker). The erratum request is routed to the master owner
(Opus, Mon 14 Nov) as was done for R-4.6; this spec implements the superseding rule. Master §10.0 and
A3 note §5.2 list `sfx` + `music` lanes; C builds one `media` lane (§18). That erratum request also
goes to the master owner (OC-12).

---

## 0. Scope

**Phase C builds tab 4 of the stepper and the CAST LOCK gate:**
1. **Pick items** derived from B's `SeasonDemandListV3`: the **initial-generation batch**, candidates,
   votes, re-roll, "generate next", dependent invalidation — the picks engine and its UI.
2. **Image generation:** the Nano Banana adapter seam (fake by default, live behind a per-provider
   switch), the **cross-system single-process lock** shared with ARISA, queue lanes, metering through
   phase A's accounts, the image-volume projection and cost forecast (the panels B §4.3 left
   `NOT_AVAILABLE`).
3. **Wardrobe per story day** with timed changes across episode boundaries, appearance states, props,
   locations with coverage plates, extras looks — castkit/scenecraft packages by tier.
4. **Voices:** the two-source Botnoi catalogue, the deterministic shortlist, the audition record, the
   casting sheet, the **upload intake** (trust boundary, quarantine, normalisation, `OPERATOR_ATTESTED`
   rights). One neutral reference per speaker; **no per-emotion variants**.
5. **CAST LOCK:** the planning-scope lock contract (season, or extension — §1.13) through phase A's
   decision transaction, the R-12.1 fix, season-2 import.
6. **Provenance records** (V3-AT-33) and **output inspection** (master §12.2), consumed by D and F.
7. **SFX route qualification** and the **YuE2 music-library job** (master §7, §4.7; the libraries are
   derived assets accepted in the CAST review).

**Not in C:** shots and the shot compiler, the reference-budget selection (≤9/≤3) — D; the EDL, music
placement/ducking, SFX placement — E; thumbnails (they reuse C's image adapter + inspection); the live
LLM adapters; the live-ARISA lock proof.

## 1. Binding decisions

1. **V1/V2 never change** (B §1.1's rule). V3 cast code lives in new modules `S/cast_v3/`. The frozen V2
   wardrobe shapes are **reused as embedded V3 models** (B §2 "reused shapes" pattern), stored in C's own
   document table, never in `v2_contract_documents`.
2. **A pick is a vote only** (master §4.4.1). Votes start no work. **Generate next** and **Re-roll** are
   operator actions that enqueue jobs (N23). Pick/vote states are **UI projections** of the job lifecycle
   (master §10.0 state mapping), derived, never stored as side state (AR-4, [codex-a-critique.md](codex-a-critique.md)).
   **The one automatic enqueue in the phase is the initial-generation batch, fired by a common
   idempotent entry helper that runs after setup approval and after STORY LOCK** (§4, PC-1):
   **Either authority may come second.** In the pilot, B's calls are unmetered (B §2.4 D1), so setup
   approval normally *follows* STORY LOCK; with metered B calls it precedes it. The helper
   `enter_casting(scope)` never runs inside A2's or B's transactions. It runs only as the job
   **`cast_v3.enter_casting`** (queue `production`, track `planning`,
   `logical_work_id = enter-casting:<scope>`, semantic key `enter-casting:<scope>:<content_revision>`).
   Two triggers enqueue it: (a) **B's STORY LOCK APPROVE callback** enqueues it in the decision
   transaction (crossing **CD7**, a B delta: one enqueue after `v3_episode_story_bindings`). (b) The C
   route behind the cast overview's Approve-setup button enqueues it in a **second transaction** after
   `approve_setup_budget` commits; a crash between the two is recovered by replaying the Approve
   (idempotent). The job's transaction follows LOCK-ORDER `1 → 2a FOR UPDATE (→ 2b for an extension) →
   4 seasons → C rows → advance_planning(STORY_LOCKED→CASTING) → 5 enqueue`. It re-reads both
   authorities under 2a: if either is missing it succeeds as a no-op; if planning is already `CASTING`
   it succeeds as a no-op. Once **both** authorities exist the helper
   derives the pick items and the forecast, advances the applicable planning scope (season or extension,
   item 13) to `CASTING`, and enqueues each initial root's three jobs **exactly once** — a bounded set of
   ordinary `cast_v3.generate` job rows; no fourth operator verb, no batch orchestrator. **Votes never
   invoke this helper.** `derive_pick_items` is claimed by **C2**; the entry transition
   `STORY_LOCKED → CASTING` is claimed by **C4** (asserted by C-T3).
3. **One neutral voice reference per speaker** (DECISIONS "D2 revised again", 12 Nov). Per-emotion voice
   variants are **not built**. The prompt carries emotion (B §2.2 owns the vocabulary); C supplies only
   the neutral clip and its binding.
4. **Botnoi catalogue, two sources** (DECISIONS "D2 update"): API import (`get_speaker_data`,
   `get_speaker_data_v2`, no token) + operator CSV additions — **in the pilot the API half loads once
   from the captured snapshot (§7, OC-C4); the live refresh is deferred**. Community voices are
   excluded from
   shortlists by default and need per-voice operator approval in their rights record. `has_v4` is an
   operator confirmation; `last_verified` >90 days is flagged (N13).
5. **Botnoi rights basis is `OPERATOR_ATTESTED`** (O-11), stored verbatim from DECISIONS in every Botnoi
   voice rights record, **with `territories` a separate field set to the release markets (`TH`)**
   (OC-O1, operator 19 Nov: O-11's basis string carries no territory text — "territories WORLDWIDE" is
   removed from the verbatim string; a missing territories value would otherwise fail closed as
   UNKNOWN and block every voice).
6. **Nano Banana (Q8):** model `gemini-nano-banana-2.1` — "Nano Banana Pro" in master §10.3's wording —
   on the shared Vertex project. Fake by default; live behind a per-provider switch + qualification +
   rights + a non-None `image_price` quote (the same predicate as §5). **One Nano Banana process across
   ARISA and Drama Box**, interoperating with ARISA's existing flock (FM §8): same inode, crash-safe,
   bounded Drama batches (master §10.2).
7. **All paid work goes through phase A's accounts:** `SEASON_SETUP` account, `step_key = 'step_04'`
   (A2 0033 CHECK vocabulary; R-12.7 is A-owned — C consumes the key), admission order unit → step →
   child → `SEASON`. Unknown price = refused (FM §3 config rule). The setup sub-budget value is
   **proposed by C, operator-approved** (O-6).
8. **CAST LOCK is a V3 gate through the A1 decision transaction.** The mechanical freeze reuses
   `identity_locks` + `identity_lock_assets` and their readers; the SQL relaxes `source_episode_id` /
   `release_package_hash` to nullable **for V3 rows only** (`seasons.workflow_version`, §2 `C-7`). The
   episode-1 Gate 2 lock path never fires for V3 seasons (master §4.4.5).
9. **R-12.1 fix (adopt-if-present):** CAST LOCK stamps **every** episode row of the applicable scope
   (§8 step 5); V3 episodes created at STORY LOCK exist **before any lock** and are stamped by the lock
   transaction, not at insert — **stamping all initial episodes at CAST LOCK remains the correct
   counterpart** (PC-6). `attach_identity_lock` (`S/references/service.py:285`, verified no production
   caller today) is refactored into a **transaction-owned adoption helper** with **adopt-if-present**
   semantics: the helper takes the **creator's `tx`** and is invoked **before the episode-creation
   transaction commits**, under the §10.1 lock order (LOCK-ORDER v1.3) — its current pooled own-transaction shape
   (`service.py:287`; `persistence/db.py:193`) can neither see the uncommitted episode nor keep creation
   and adoption atomic. It resolves the applicable **effectively approved** lock (not merely the highest
   version). Every V3 episode is stamped by **its own scope's** CAST LOCK (§8 step 5). Extension
   episodes are created at the extension STORY LOCK, before that scope's lock, and are **not** adopted
   at insert. Adopt-at-insert applies only to an episode created **inside an already `CAST_LOCKED`
   scope**, which today means only an A4 episode-count amendment. A4's apply transaction calls the
   helper (crossing **CD9**, A4-owned); the existing public V1
   wrapper and its typed `IdentityLockRequired` error path stay for V1 callers (`service.py:294–299`).
10. **Canonical setting ID = the location demand ID** everywhere in V3 (N30). `StoryTime.setting` free
    text is never a key; the V2 compiler comparison stays V2.
11. **C makes no LLM calls.** Shortlist ranking, casting-sheet scripts, wardrobe derivation, forecasts
    and output inspection are deterministic. Nothing in master §4.4 requires an LLM in step 4.
12. **No second job system** (master §10.0): generation units are jobs + `ProviderOperation`
    (`S/contracts/cost.py:711`) through the existing `GenerationProvider` protocol
    (`S/contracts/providers.py:188`, verified). C adds the lanes `image`, `voice_intake`, `media` through
    phase A's four-point checklist (queue CHECKs, `budget/policy.py` ownership, worker set, generated
    contracts). Music and SFX share the one `media` lane: each carries ~1 job/season with the same
    admission profile, so separate lanes would add CHECK and worker sprawl with no contention to manage.
13. **Planning scope is carried explicitly (PC-14).** B scopes demands and documents by season **or
    extension** (`planning_scope_id`, B §8). C commands, jobs, demand selection and STORY binding
    resolution all carry the planning-scope/extension identity: the entry helper (item 2) advances the
    **applicable** scope to `CASTING`; **initial CAST LOCK binds and stamps all initial episodes;
    extension locking binds the extension's episodes only.** Earlier published episode bindings remain
    unchanged; any other rebinding requires a scoped amendment authority (master §12.6, A4's
    coordinator). This defines C's seam — **no F extension UI is implied.**

## 2. Records (contract package, guardian-owned bump; symbolic migrations `C-1…`)

All V3 cast documents are append-only, versioned, hash-sealed, stored in a new **`v3_cast_documents`**
table through `CastV3Store`, mirroring B's `StoryV3Store` (B §2): PK `(contract_type, record_id,
version)`, one `current` row, hash re-verified on read, standard guards, a `contract_type` allowlist
CHECK. `record_id = uuid5(CAST_V3_NS, "<type>:<planning_scope_id>[:<key>]")` — **the scope is the
season or extension ID (item 13/PC-14): a `planning_scope_id` column stores the owning scope and every
read validates scope ownership; current documents and lock keys resolve within their scope, so
extension wardrobe/forecast writes never share or supersede the initial scope's current-document
stream (PC5-6)**. `v2_contract_documents` and `v3_story_documents` are not touched.

| Migration | Object | Decisive columns / rules |
|---|---|---|
| `C-1` | **`cast_pick_items`** | `season_id`, `demand_id`, `pick_kind` (below), `item_key`, `target_ref_kind`/`target_ref_key` (nullable; maps to `reference_versions` per §2.1), `required bool` (one meaning: the item must be *resolved* before Approve — picked or bulk-accepted), `selection_mode` (`HUMAN_PICK` \| `DERIVED`), `parent_pick_id` nullable, `extension_id` nullable (the extension whose demand produced the item — B §8's scope; NULL = the season's initial scope, item 13/PC-14); `UNIQUE (season_id, demand_id, pick_kind, item_key)`; guarded. **The parent staleness stamp is per candidate, never an item column here (§4, PC-3)** |
| `C-2` | **`cast_pick_votes`** (append-only) | `pick_id`, `candidate_kind` (`REFERENCE_VERSION` \| `CATALOG_ENTRY`), `candidate_id`, `note`, human-session ref, `created_at`; a vote records only a choice — no state mutation, no job |
| ~~`C-3`~~ | **dropped in v0.2** (MAJ-6): dependency edges are a **computed closure** over `cast_pick_items` (`parent_pick_id` + `pick_kind` determine both edge kinds), delivered to A4's `DependencyProvider` as a function — no table, no registration path to drift. **The remaining symbolic names `C-4…C-8` are unchanged.** |
| `C-4` | **`botnoi_voice_catalog`** (global, not season-scoped) | `source` (`api_v1` \| `api_v2` \| `operator_csv`), `voice_name`, `speaker_id` nullable, `gender`, `age_group`, `accent`, `style_notes`, `has_v4` (NULL = unconfirmed), `voice_kind` (`cast` \| `api` \| `community`), `last_verified`, `raw jsonb`; `UNIQUE NULLS NOT DISTINCT (source, voice_name, speaker_id)` (PG15+ is the deployed floor) so operator rows with NULL speaker are still deduplicated; guarded |
| `C-5` | **`provenance_records`** (append-only) | `subject_kind` (`ASSET` \| `METHOD` \| `DETECTOR_WEIGHTS` \| `FONT` \| `VOICE` \| `SFX_ROUTE` \| `MUSIC_JOB`), `subject_ref`, `basis`, `basis_version`, `entitlement` (generation-time entitlement of the subject — what the licence lets us *generate*; plan/subscription upgrade rights are a different axis and never re-read here), `model_provider`, `prompt_hash`, `seed`, `license_hash`, `evidence jsonb`; `UNIQUE (subject_kind, subject_ref, basis_version)` |
| `C-6` | **`voice_uploads`** (guarded) | `season_id`, `character_demand_id`, `slot` (`neutral`), `state` (`QUARANTINED` \| `REJECTED` \| `NORMALISED` \| `REGISTERED` \| `SUPERSEDED`), `idempotency_key` UNIQUE, `expected_content_revision`, `object_key` (the quarantine object-store key, §7), `source_sha256`, `normalised_sha256`, `rejection_reason`, `checks jsonb`, `attestations jsonb`, `asset_id` nullable, **`audition_vote_id` (the `cast_pick_votes` row this upload satisfies — the immutable audition binding, PC-4), `catalogue_entry` (the stable catalogue identity it renders: the `C-4` row for `CATALOG_ENTRY` auditions; NULL for "other" auditions, whose voice tuple and stable provider reference instead carry the tagged audition identity `other:<audition_vote_id>` — PC5-3)** |
| `C-7` | **`identity_locks` relaxation + version-aware CHECKs** | `ALTER COLUMN source_episode_id DROP NOT NULL`, same for `release_package_hash` (0002:258, 261 — verified); a version-aware constraint trigger keeps both **required when the lock's season has `seasons.workflow_version = 'v1'`** (join `identity_locks.season_id → seasons.workflow_version`, A1 0028's discriminator; no `schema_version` column is involved). V3 lock rows carry the table's own `schema_version = '1.0'` (the row shape is unchanged; the discriminator is the season's workflow version) and require a `CastLockV3` document ref in `body`. **The same migration grows `reference_versions.ref_kind` and `identity_lock_assets.asset_kind`** (0002:158/275) with the §2.1 values, version-aware the same way: V1 seasons keep exactly the five-kind vocabulary, V3 seasons admit the extended set. `md_forbid_mutation` stays |
| `C-8` | queue lanes + rights/provenance CHECK plumbing | `jobs.queue` CHECK gains `image`, `voice_intake`, `media` (0001:77 today: `production/publication/community` — verified); matching reservations/charges and `budget/policy.py` ownership |

**`pick_kind` vocabulary:** `FACE`, `SHEET_VIEW`, `EXPRESSION`, `OUTFIT`, `APPEARANCE_STATE`, `PROP`,
`LOCATION_MASTER`, `LOCATION_COVERAGE`, `EXTRAS_LOOK`, `VOICE_NEUTRAL`, `MUSIC_LIB`, `SFX_LIB`.

### 2.1 The pick-kind → ref_kind/asset_kind mapping and ref_key namespacing (binding)

`reference_versions.ref_kind` and `identity_lock_assets.asset_kind` are hard CHECKs over
`FACE/VOICE/WARDROBE/LOCATION/STYLE` (0002:158/275). C maps **where the semantics are true** and extends
both CHECKs with honest values for the rest (via `C-7`'s version-aware pattern — V1 rows and writers keep
the five-kind vocabulary):

| pick_kind | `ref_kind` | `asset_kind` | `ref_key` namespace |
|---|---|---|---|
| `FACE` | `FACE` | `FACE` | `face:<character_key>` |
| `SHEET_VIEW` | `FACE` | `FACE` | `sheet:<character_key>:<view>` |
| `EXPRESSION` | `FACE` | `FACE` | `expr:<character_key>:<expression>` |
| `OUTFIT` | `WARDROBE` | `WARDROBE` | `outfit:<character_key>:<outfit_key>` |
| `APPEARANCE_STATE` | `WARDROBE` | `WARDROBE` | `state:<character_key>:<state_key>` |
| `PROP` | `PROP` *(new)* | `PROP` *(new)* | `prop:<prop_key>:<state_key>` |
| `LOCATION_MASTER` | `LOCATION` | `LOCATION` | `loc:<location_demand_id>:<light_state>` |
| `LOCATION_COVERAGE` | `LOCATION` | `LOCATION` | `loc-cov:<location_demand_id>:<light_state>:<view>` |
| `EXTRAS_LOOK` | `EXTRAS_LOOK` *(new)* | `EXTRAS_LOOK` *(new)* | `extras:<role_key>` |
| `VOICE_NEUTRAL` | `VOICE` | `VOICE` | `voice:<character_key>:neutral` |
| `MUSIC_LIB` | `MUSIC_LIB` *(new)* | `MUSIC_LIB` *(new)* | `music:<season_id>:<recipe>` |
| `SFX_LIB` | `SFX_LIB` *(new)* | `SFX_LIB` *(new)* | `sfx:<season_id>:<recipe>` |

The `ref_key` namespace prefixes are load-bearing: §4 defines an item's candidate set per
`(target_ref_kind, target_ref_key)`, and distinct prefixes are what keep a character's `FACE` and its
sheet views (both `ref_kind FACE`) from silently merging candidate sets. `STYLE` stays V1-only (C never
writes it). **Library items (`MUSIC_LIB`, `SFX_LIB`) are `reference_versions` rows** like every other
candidate (their audio assets link by content hash at lock); `cast_pick_votes.candidate_kind` is therefore
`REFERENCE_VERSION | CATALOG_ENTRY` only — no `ASSET` kind.

### 2.2 C contract crossings (the C-B1 pattern, B §2.4)

Every C identifier crossing an A- or B-enforced contract, checked against that contract's enforced
vocabulary **before the C1 note is accepted**:

| # | Delta | Contract touched | Mechanism |
|---|---|---|---|
| CD1 | Queue lanes `image`, `voice_intake`, `media` | A0/A3's `jobs.queue` CHECK (0001:77) | `C-8` grows the CHECK; worker set + `budget/policy.py` ownership land in C3 |
| CD2 | `identity_locks` NOT-NULL relaxation; `ref_kind`/`asset_kind` CHECK growth (§2.1) **+ the typed Python contracts that read and write them** | 0002:158/258/261/275; `RefKind = IdentityAssetKind` (five kinds, `S/references/models.py:27`); `IdentityLock`/`LockView` requiring `source_episode_id` + `release_package_hash` (`S/contracts/season.py:489–492`; `S/references/models.py:122–125`); lock readers casting member kinds (`S/references/service.py:228,397`) | `C-7`'s version-aware constraint triggers keyed on `seasons.workflow_version` (A1 0028); V1 rules preserved exactly. **CD2 includes V3 reference-kind, lock-body and lock-view contracts plus workflow-aware readers/builders — new V3 contract types alongside the frozen ones; V1/V2 schemas and validation remain unchanged. C-T1 exercises every new kind and a V3 lock with NULL source/package fields through the actual typed paths (roundtrips through the readers/builders, not SQL alone)** (PC-2) |
| CD3 | `RevisionTargetKind` grows `PICK = "pick"` | A1 note §4's StrEnum + validators (`S/contracts/v3.py`) | C-owned migration in C's range, mirroring B's D2; CAST Revise notes target `{kind: pick, id: cast_pick_items.id}` |
| CD4 | `DeferReason` grows `PROVIDER_LOCK_BUSY` | A0's 0027 CHECK; A1 0031's wait-view CASE **and its `defer_reason IN (...)` allowlist** (A1 §2.4 filters rows through **both** — adding only the CASE leaves `PROVIDER_LOCK_BUSY` invisible in `track_waits`) | C-owned migration; the 0031 view's CASE **and IN filter** both admit `PROVIDER_LOCK_BUSY` → `WAITING_PROVIDER` (flock-busy deferrals, §5); **C-T5 asserts the resulting row through the production wait reader** (PC-8) |
| CD5 | B's `CharacterProfile` gains structured `visual_lock.sheet_views` (list of view names) | B's `v3_story_documents` contract (v0.4 carries visual lock as **text**) | requested as a B contract delta through this register (B owner confirms in the C2 note); C's deterministic fallback in §3 makes C2 buildable either way |
| CD6 | ~~`cast_v3.botnoi_refresh` global-maintenance exception~~ **deferred after the pilot (OC-C4, operator 19 Nov)** | A1 0031's work-scope CHECKs (`(track IS NULL) = (logical_work_id IS NULL)`; `replaces_job_id` requires track) | the live refresh job and its work-scope exception become a **post-pilot card** (§13 "Deferred after the pilot"); the pilot loads `botnoi-api-speakers-2026-11-11.csv` **once** through the operator-CSV import path (§7) — no untracked job exists in the pilot. When the card is built, the refresh runs untracked with its own calendar-day replay identity as originally registered here (PC-12, PC5-5) |
| CD7 | B's STORY LOCK APPROVE callback enqueues `cast_v3.enter_casting` in the decision transaction — **one enqueue, after the `v3_episode_story_bindings` write** (OC-1) | B's STORY LOCK decision transaction (B §5.4; B's register has no C hook today) | requested as a B contract delta through this register (B owner confirms — the B review, 22 Nov); the enqueue is a plain `jobs` insert (queue `production`, track `planning`, `logical_work_id = enter-casting:<scope>`) — **no C code runs inside B's transaction**; the job itself is §1 item 2's `cast_v3.enter_casting` |
| CD8 | F's FD1 extends the pick vocabularies: `pick_kind` gains `THUMBNAIL`, `cast_pick_votes.candidate_kind` gains `ASSET` (F's migration, F §2.2 FD1/`F-3`) | C's `C-1` `pick_kind` CHECK and `C-2` `candidate_kind` CHECK (§2.1's "REFERENCE_VERSION \| CATALOG_ENTRY only" note is scoped to C's own kinds) | **F's FD1: `pick_kind` / `candidate_kind` CHECKs are F-extendable (F's migration). Every C reader (required-item resolution, membership, binding hash, progress bars, the forecast, activation readiness) selects only the twelve §2 pick kinds by an explicit allowlist, never by "all rows of the scope" (OC-7).** THUMBNAIL items exist only for release picks and never enter CAST LOCK membership or cast forecasts (F's consumer-scope rule) |
| CD9 | A4's episode-count amendment apply transaction calls the adoption helper — an episode created inside an already `CAST_LOCKED` scope adopts at insert (OC-8) | A4's amendment apply transaction (phase-A §7/A4; no C hook registered today) | requested as an **A4-owned** delta through this register (A4 owner confirms); the helper's contract is §1.9: the creator's `tx`, invoked before the episode-creation transaction commits, under the §10.1 lock order |
| CD10 | **C's O-C4 provisional-price exception (GD5, OG-3/OG-14 — requested by phase G, accepted 18 Nov):** the operator's recorded provisional rate-card quote stands in as the price for **the pilot season's initial-batch `cast_v3.generate` jobs only** | phase A/A2's "unknown price = refused" admission rule (FM §3 config rule; A2 §3.3 step check) | named, visible on C's forecast panel (§3), **never valid for a re-roll, generate-next or later episodes** — those refuse typed (O-C4 BLOCKED) until measured receipts replace the quote; the pilot season's `SEASON_SETUP` account (A2 hard stop) bounds the spend; **built in C3**; the exception expires when the first O-C7 fairness batch's measured receipts replace the quote and the forecast recomputes (G §7.2) |

**Standing rule (C-B1 for C):** any further C identifier that crosses an A/B enforced contract (enum,
CHECK, validator) is added to this register and checked before the C1 note is accepted.

**Documents in `v3_cast_documents`:**

| Record | Key (within the scope's `record_id` namespace, PC5-6) | Content |
|---|---|---|
| `CastForecastV3` | `forecast` (versions = recomputes) | the image-volume projection and cost forecast (§3), the inputs hash, the proposed setup sub-budget (O-6) |
| `CastWardrobePlanV3` | `wardrobe` | §6: outfit definitions (story-day ranges, setting tags = location demand IDs), per-scene assignments for **every** visible character in **every** episode, timed change events, prop sheets, appearance-state map, reuse reasons |
| `VoiceCastingV3` | `voice:<character_key>` | the shortlist (2–3 entries + reasons, **each snapshot storing the ranked catalogue payload + hash, or immutable catalogue-version references — PC5-5**), the audition pick (catalog ref, or "other" + reason), the casting sheet (script, source lines, suggested tags), the upload reference (`voice_uploads.id`) |
| `CastLockV3` | `cast-lock:<content_revision>` | §8: the STORY binding hash, the full membership (every pick: demand, item, picked version + `content_sha256`; derived assets; voice WAV hashes), the provenance basis set, the approval event, `cast_lock_hash` |

**`ProvenanceRecord` (V3-AT-33)** is the `C-5` table + a typed contract `ProvenanceRecordV3` — it does not
exist today (FM §2: only the per-asset `Provenance` enum, `S/contracts/enums.py:28`). Covers everything
master §12.1 lists; **every asset registered by V3 code gets one in the same transaction** (§9).

## 3. Demand list → work: items, projection, forecast (R-3.4 consumer, R-4.11, R-12.7 consumed)

**Derivation** `derive_pick_items(season, demand_list)` — deterministic, rerun idempotently (items keyed
by demand + kind + key, so a B Revise that keeps an item keeps its picks). It also **upserts `characters`
rows keyed by the character demand ID** (B §4.3's `character_key`): `voices.character_id` is
`NOT NULL REFERENCES characters` (0002:138), so without this the first accepted voice upload fails on the
FK. B's promotion facts are referenced from the demand list — **no lineage table** (B §4.2 is the record).

| Demand (B §4.3) | Pick items |
|---|---|
| `CHARACTER` PRINCIPAL | `FACE`; `SHEET_VIEW` × (front, rear, tight face, profiles if the bible asks — the sheet-view ask below); `EXPRESSION` × (neutral, signature, extreme) |
| `CHARACTER` SUPPORTING | `FACE`; `SHEET_VIEW` × (front, tight face); `EXPRESSION` × (neutral, signature) |
| `OUTFIT` | `OUTFIT` (built on that character's `FACE`) |
| `APPEARANCE_STATE` | `APPEARANCE_STATE` (built on `FACE`) |
| `PROP` (+ state) | `PROP` per `state_key` |
| `LOCATION` + light state | `LOCATION_MASTER` per light state; then a **rerun-safe second pass** creates `LOCATION_COVERAGE` × (reverse, tighter) once the master pick exists (a vote on the master); idempotent — the pass creates each coverage item once, keyed by demand + kind + key |
| `EXTRAS_ROLE` | `EXTRAS_LOOK` (2–4 candidate looks → pick one; §15 O-C6, decided) |
| `VOICE` | `VOICE_NEUTRAL` (§7) |
| — (season libraries, N16) | `MUSIC_LIB`, `SFX_LIB`, accepted in the CAST review (§12) |

"Reverse" = the master plate's opposite camera direction over the same geometry, time and weather;
"tighter" = a tighter framing of the same geometry — both defined in the prompt lineage (§6).

**Sheet-view ask (the named field).** The ask is read from **B's
`CharacterProfile.visual_lock.sheet_views`** (a list of view names; CD5). If B has not shipped the field
when C2 builds, the deterministic fallback is: the tier-standard set (§3's rows) plus any explicitly
enumerated view tokens found in the existing visual-lock **text** (`front`, `rear`, `tight`, `profile`) —
never an LLM, never a guess outside the closed view vocabulary.

**Human picks vs derived assets (master §4.4.1).** `required` keeps one meaning — *the item must be
resolved before Approve*. `selection_mode` says how:

| Class | pick kinds | Resolution before Approve |
|---|---|---|
| `HUMAN_PICK` | `FACE`, `OUTFIT`, `APPEARANCE_STATE`, `PROP`, `LOCATION_MASTER`, `EXTRAS_LOOK`, `VOICE_NEUTRAL` | a latest vote exists (operator vote; audition vote for voices) |
| `DERIVED` | `SHEET_VIEW`, `EXPRESSION`, `LOCATION_COVERAGE`, `MUSIC_LIB`, `SFX_LIB` | accepted at the CAST review (bulk acceptance, §4) or re-rolled |

An item whose `demand_id` is absent from the **current** demand-list version (a post-STORY-LOCK amendment
dropped the demand) is **not-required by derivation** — computed at read time by joining the current
demand list, never a stored flag (append-only rows are never rewritten). It neither blocks the lock nor
enters the binding hash; its votes stay as history.

**Image-volume projection** (master §10.4): projected count = Σ per item (**3 candidates** per root
generation item — master §4.4's "2–3" pinned to 3 for forecast and metering stability — **3 per OUTFIT
and `APPEARANCE_STATE` dependent and 1 per derived view item: exactly the counts §4's dispatch
policy generates, so forecast and dispatch can never disagree** (PC-9, PC5-4)) × (1 + re-roll rate). Re-roll rate and lock throughput (images/hour) are **config with measured
defaults pending P0** (`UNVERIFIED` until then; the panel labels them "estimated"). Wall-clock estimate =
count ÷ throughput, shown with the fairness batch parameters (§5).

**Cost forecast** (master §12.3, before CAST LOCK): volume × unit price + voice/music/SFX lines +
already-committed setup spend; the **average-episode capacity line** (`(season cap − setup) ÷ episodes`)
is shown; the step-4 projection is compared with the `step_04` step cap (blocker (ii), §8); the
season-level check is A2's. **While `image_price` is unknown (pre-qualification) the forecast does not estimate or zero-fill:
the panel and the CAST LOCK forecast condition read BLOCKED (price unverified)** until the operator
supplies the measured price (O-C4, resolved — block, don't estimate). Offline tests configure a fixture
quote. **GD5 provisional-price exception (OG-3/OG-14, via phase G; built in C3, §2.2 CD10):** the
operator's recorded provisional rate-card quote stands in as `image_price` for **the pilot season's
initial-batch `cast_v3.generate` jobs only** — named, visible on the forecast panel, bounded by the
`SEASON_SETUP` hard stop; a re-roll or generate-next before the measured checkpoint refuses typed
(O-C4 BLOCKED). The first fairness batch's measured receipts replace the quote, the forecast
recomputes and the exception expires (G §7.2). The **step-4 proposal** (O-6) is computed here. **If
the setup account's effective cap is 0**, the operator approves it through
`approve_setup_budget(amount = proposal total, step_caps incl. step_04)`. **Otherwise** it goes
through `amend_account_cap(setup account, expected_old_effective, expected_revision, new_effective,
category_deltas, step_deltas = {step_04: proposal − current step_04 cap})`. After STORY LOCK, A2 §5's
ancestor limit applies: a raise that does not fit the SEASON envelope is refused with A2's message,
and the panel shows "raise the SEASON cap first". No `cast_v3.generate` is admitted while `step_04`
lacks headroom (A2 §3.3 step check).

**Panels from B §4.3 that C fills:** the step-4 cost forecast panel and the image-volume projection
panel on the STORY LOCK screen (`NOT_AVAILABLE` until the C2 package ships).

## 4. The picks engine (V3C-8; V3-AT-5, V3-AT-22; R-4.8)

- **Initial generation (the phase's entry flow, PC-1).** The entry helper is the job
  **`cast_v3.enter_casting`** (§1 item 2): **either authority may come second** — in the pilot, setup
  approval normally *follows* STORY LOCK (B §2.4 D1) — and it is enqueued by two triggers (B's STORY
  LOCK APPROVE callback, **CD7**; the cast overview's Approve-setup route, after `approve_setup_budget`
  or the §3 `amend_account_cap` step-4 raise commits). It never runs inside A2's or B's transactions;
  if either authority is missing, or planning is already `CASTING`, it succeeds as a no-op — STORY LOCK
  alone is unauthorized (no paid work before approval, AC-13). Once **both authorities exist**, the helper
  derives the pick items and the forecast (§3), advances the applicable planning scope to `CASTING`
  (item 13), and enqueues a bounded batch of ordinary `cast_v3.generate` job rows: **exactly 3 jobs per
  root generation item** (`FACE`, `PROP`, `LOCATION_MASTER`, `EXTRAS_LOOK` — items with no parent),
  **each root enqueued exactly once** (idempotent across rerun, replay and restart). One job emits
  **one candidate**; the fairness batching in §5 bounds dispatch. No fourth operator verb, no
  batch-orchestrator component. **Initial library jobs are explicitly scheduled (PC-9):** the same
  helper enqueues the season's `cast_v3.music_lib` and `cast_v3.sfx_lib` jobs (one each per recipe,
  §10) — libraries are derived-class items, but their generation is initial paid work, not an operator
  action. Dependents are never auto-generated — **generate next** is the operator action for them.
  **Votes never invoke this helper.**
- **Candidates** are `reference_versions` rows (FM §1: multiple versions per
  `(season, ref_kind, ref_key)` are the de-facto candidate grid today; nothing records a choice). The
  item's candidate set = versions in `PROVISIONAL`/`ACCEPTED` for its `(target_ref_kind, target_ref_key)`
  (namespaced per §2.1).
- **`vote(pick, candidate, note)`** — human session + CSRF + idempotency key. Appends one
  `cast_pick_votes` row; **starts no work**. The current selection = the latest vote. Votes on superseded
  candidates stay as history.
- **Derived acceptance (one mechanism, two policies).** The CAST review's "accept derived assets" action
  is a **bulk operator action that appends one session-marked `cast_pick_votes` row per derived item**
  (candidate_kind `REFERENCE_VERSION`, note "bulk acceptance", one idempotency key for the batch) — the
  same vote mechanism, the derived policy. No second state machine.
- **`reroll(pick, note)`** — operator action; **dispatch is per pick kind (the dispatch policy,
  PC-9):** image kinds (`FACE`, `SHEET_VIEW`, `EXPRESSION`, `OUTFIT`, `APPEARANCE_STATE`, `PROP`,
  `LOCATION_MASTER`, `LOCATION_COVERAGE`, `EXTRAS_LOOK`) enqueue exactly **one** `cast_v3.generate` job —
  one new candidate (new versions append; the selection is untouched until a new vote); **library kinds
  (`MUSIC_LIB`, `SFX_LIB`) re-enqueue their corresponding media job** (`cast_v3.music_lib` /
  `cast_v3.sfx_lib`); **voice replacement (`VOICE_NEUTRAL`) goes through intake** — a new audition vote +
  upload (§7), never an image job. Counted in the forecast's re-roll metric and metered normally.
- **`generate_next(parent_pick)`** — operator action (N23); enqueues the parent's dependents' jobs
  **against the selected parent revision** (the request's `reference_asset_ids` carries it; **each
  emitted candidate records its parent binding immutably**, below). **Candidate counts per dependent
  kind (PC-9, PC5-4): `OUTFIT` and `APPEARANCE_STATE` → 3 candidates each (variants to pick from, like
  roots); each derived view item (`SHEET_VIEW`, `EXPRESSION`, `LOCATION_COVERAGE`) → 1 candidate.
  Forecasts use these same counts (§3); C-T3/C-T14a exercise every dependent image kind.**
- **Staleness / invalidation (V3-AT-22, PC-3, PC5-1):** **each candidate immutably records its parent
  reference/version and the invalidation generation at its creation** — a per-candidate record (the C1
  note pins its physical home), **never an item-level stamp**: an item-level stamp updated by a later
  sibling generation would make an old *selected* candidate look current though it still depicts the old
  parent. **Freshness is evaluated for the selected candidate (PC5-1):** a selected dependent is fresh
  only when its immutable parent reference/version **and invalidation generation** match the parent's
  current selected reference/version **and current invalidation generation** — computed from stored
  records, never a stored flag. **An explicit parent reroll advances that generation idempotently,
  invalidating descendants without enqueueing them; retries do not advance it; unrelated selections
  survive. Generating a fresh unselected candidate cannot freshen an older selection** (a selection's
  staleness changes only through a new vote on a fresh candidate). A stale dependent's candidates are
  visually marked; **its item must be re-picked (re-roll + vote) before lock**; unrelated picks are
  untouched. A4's coordinator uses the same **computed dependency closure** for post-lock amendments
  (master §12.6).
- **State projection** per master §10.0: queued/leased → `QUEUED`/`GENERATING`; succeeded → `READY`;
  after a vote → `VOTED`; derived jobs done → `DERIVED_READY`; at CAST review → `ACCEPTED`; retry →
  `FAILED_RETRYABLE` (+`WAITING_PROVIDER`/`WAITING_QUOTA` by cause); unknown → `UNKNOWN`/`BLOCKED
  (reconcile)`; terminal → `FAILED`/`BLOCKED`. Progress bars per category (R-4.11): generated n/N,
  picked n/N.
- **Lock refusal (V3-AT-5):** Approve is refused with the typed list of unresolved required items and
  stale descendants (§8; gated at C9, C-T13a).

## 5. Image generation: adapter, cross-system lock, metering (Q8, V3C-19; V3-AT-15/28)

- **Adapter seam:** `NanoBananaProvider` implements `GenerationProvider`
  (`submit(op, ImageRequest | VoiceRequest) / status / reconcile / fetch_output`,
  `S/contracts/providers.py:188–205` — verified). Prompt building is **castkit/scenecraft structured
  builders** (V3-only, `S/cast_v3/promptkit.py`): the face-lock prompt is the 18% neutral gray field,
  directionless light, no baked lighting, forehead-to-upper-chest framing (master §4.4.2). Output
  inspection (§9) runs inside the job after `fetch_output`.
- **Reuse (the adapter wrap):** C3 **wraps/extends the existing `GenerationAdapter`** scoped to
  season/`step_04` work, reusing its `check_rights` and `build_image_request` unchanged. **Seed policy
  (PC-15): the seed and the immutable request inputs are persisted once per `<pick, gen_seq>`.** New
  initial candidates and explicit re-rolls allocate new sequences/seeds; **transport retries, status
  polling, reconciliation and restart retain them** — a request hash or cache input is never re-derived
  from the jobs retry counter. Every generation — initial candidate or byte-identical-looking re-roll —
  thus derives a distinct `cache_key` input; the fake provider varies its output bytes by seed. The
  `UNIQUE (season_id, cache_key)` constraint on `reference_versions` (FM §1) is the duplicate guard and
  is **never weakened**.
- **Fake by default:** the composition wires `image_provider = 'fake-generation'` (the existing fake,
  FM §3). **Live switch:** per-provider config `nano_banana.enabled` + an A6 `provider_qualifications`
  row + a rights route `route-nano-banana` (evidence required; fail-closed `check_rights`, FM §7) + a
  non-None `image_price` quote (the GD5 provisional quote of §3/§2.2 CD10 counts, for the pilot
  initial batch only). Any missing piece keeps the provider disabled — never zero-priced.
- **Cross-system single-process lock (V3-AT-15, V3-AT-28):** `cross_process_generation_lock(path)`
  opens the configured lock file **read-only** and takes `fcntl.flock(LOCK_EX | LOCK_NB)` — exactly
  ARISA's pattern (`arisa/studio/sfw/recovery.py:91–105`, file verified present). Busy → a typed busy
  error → the job defers `WAITING_PROVIDER` with `retry_after` (**DeferReason `PROVIDER_LOCK_BUSY`**,
  CD4; bounded backoff; **waiting is visible and holds no GPU lease**).
  **Lock-file integrity:** the acquisition `fstat`s the descriptor and compares `st_dev`/`st_ino` against
  the **pinned inode** recorded in the A6 `provider_qualifications` row for the provider (qualified and
  re-expired on the same cadence as any other qualification); a mismatch — the canonical path was
  replaced, breaking mutual exclusion — raises a typed **BLOCKED** with operator visibility.
  **The canonical inode is not replaced while generators may run (PC-7):** an ARISA-side deploy that
  must replace the lock file quiesces its generators first (coordinated with the ARISA owner), and
  **the mount topology must expose canonical-path replacement to the acquisition checks (PC5-2):
  Drama binds the canonical *parent directory*, or the C3 note specifies another replacement-visible
  topology — a file-only bind is ineligible** — the
  `fstat`-vs-pinned-inode comparison above is that check, so a bind-mount topology that would keep
  serving a stale pinned inode after a host-path replacement is a deployment error the qualification
  record calls out; the deployment topology (parent-directory bind, never a file-only bind) is a
  **qualification check** recorded in the A6 `provider_qualifications` row and run by the
  live-enable checklist, not by `make check` — offline, C-T6 exercises replacement in a temp
  directory standing in for the canonical parent (OC-10). A **missing or unreadable** canonical lock
  file is a typed error (not an unhandled `FileNotFoundError`): the job defers `WAITING_PROVIDER`
  (`GATEWAY_UNAVAILABLE`) with operator visibility.
  **Crash and in-flight safety (PC-7; PC5-2 superseded by OC-C2, operator 19 Nov):** the kernel
  releases flock on process death — but
  **flock release alone does not establish safety**: a dead worker's accepted remote operation may
  still be running, and a submit-through-final-poll span can exceed the batch seconds. **The C3 note
  defines Drama-local recovery admission (OC-C2)** — published
  before Drama submits and **checked under flock before any new Drama submit; worker death or ambiguous
  submission retains the blocker until reconciliation proves no prior Drama work remains active**.
  Under flock,
  recovery admission may be cleared after reconciliation proves **either terminal completion or
  `NOT_FOUND` — the provider never accepted the recorded operation** (Drama's own `provider_operations`
  are re-derived through `ProviderOperation.reconcile`, which permits resubmission after `NOT_FOUND`);
  running or unknown outcomes retain the blocker. **Before resubmission, recovery admission is
  published again.** **Batch limits stop new submissions; they do not release protection around
  unfinished work** — the limit is checked before submitting the next operation, never mid-operation.
  A Drama restart therefore cannot inherit a hold and cannot overlap a still-running accepted Drama
  operation. **ARISA keeps flock only (OC-C2): the ARISA-side shared protocol is deferred after the
  pilot (§13) — the operator's reason: Nano Banana runs on free credits, so an overlap costs no
  money.** C-T6 also kills a **Drama** holder **after admission publication but before submit**, then
  proves safe recovery without overlapping submissions.
  **Fairness:** bounded Drama batches — at most `fairness_batch_images` (default 8) or
  `fairness_batch_seconds` (default 120 s) per hold, then release and re-acquire, so ARISA's turns and
  Drama's interleave. **The seconds setting limits further submissions, not total hold duration
  (PC5-2).** **Hold span: submit through final poll** — the lock is held from the first submit
  of a bounded batch through the final status poll of its last operation (not per POST), and
  unfinished operations keep their protection past the batch seconds. `retry_after`
  defaults to 20 s mirroring ARISA's. Defaults are config (O-C7); P0 measures real throughput.
- **The shared inode:** the canonical lock file is **ARISA's**
  `/root/AIVORA/arisa/studio/sfw/vertex-generation.lock`, reached through Drama's own bind mount of the
  canonical parent directory (same inode — the property ARISA's docstring relies on; the mount clause
  above, PC5-2). Drama never creates a second lock file. **ARISA-side adoption (flock interop on the
  shared inode) is coordinated with the ARISA owner and is a prerequisite for live image jobs**
  (master §10.2) — the shared recovery-admission protocol is **no longer part of that prerequisite**
  (OC-C2: ARISA keeps flock only; an ARISA-side protocol is a post-pilot card, §13); C's offline
  acceptance simulates the competitor (C-T5/C-T6).
- **Metering:** every dispatch is a `ProviderOperation` with a reservation (`step_key = 'step_04'`,
  `SEASON_SETUP` account); `UsageReceipt` measured only; admission per §1.7. Re-rolls are counted in the
  forecast. The season music/SFX libraries also run under `step_04` (N16).

## 6. Wardrobe, appearance, props, locations (V3C-10; V3-AT-7, V3-AT-23; R-4.2–R-4.5, R-12.2)

- **`CastWardrobePlanV3`** is built deterministically from the locked packs + demand list, then
  operator-editable (human session, expected revision, idempotency):
  - **Outfit definitions:** per character, valid for story-day ranges (from the OUTFIT demands' story
    days) and setting tags = **location demand IDs** (§1.10).
  - **Assignments:** every visible character in every scene gets the pack's outfit + appearance states
    (B §2.1 `scenes[].wardrobe` already guarantees coverage; the plan is the season-wide projection).
  - **Reuse rule (V3-AT-7):** a new story day gets a different outfit unless a `reuse_reason` is
    recorded; the validator refuses an unreasoned repeat.
  - **Timed changes:** scene-relative `StateEvent` intervals (non-empty; the frozen V2 validator rule),
    **per-episode with resolver continuity across boundaries** — the frozen V2 `StateEvent` shape stays
    episode-scoped; no new season-level wrapper (the C5 note pre-makes the shape). **The C5 note defines
    the semantics the V2 resolver today leaves to fallback** (outside active intervals it silently falls
    back to the assignment, `S/references/v2_planning.py:1067–1072`; PC-10): **transition versus
    temporary-interval semantics** (a state held onward from an interval's start versus one that reverts
    at its end), **terminal-state carry into the next scene/episode**, **explicit-reset rules**,
    **simultaneous-state composition and precedence**, and **rejection of incompatible combinations** —
    no continuity-by-assertion; **C-T8 verifies each through the V3 resolver and the emitted reference
    expectations**. A mid-scene change is an **operator-planned refinement** on the wardrobe screen: it
    must cite a beat or scene break that allows it — the same evidence B's "impossible wardrobe day"
    critic accepts (B §6.2, C-M19). B's pack schema expresses per-scene wardrobe only — recorded as
    O-C2, not silently resolved.
  - **Appearance states:** dedicated `AppearanceStateV3` entries (kind, story days/scenes held, asset =
    the picked `APPEARANCE_STATE` item) — today only a generic `StateEvent` exists (FM §5,
    REQUIREMENTS R-4.3).
  - **Props:** `PropSheet`-shaped entries (states, owner) + holder/state per scene from the packs;
    proof-prop flags flow from the demand list.
- **Resolver wiring (the R-4.2 gap):** `outfit_for_scene_time_v3(episode, scene, character, at_ms)`
  resolves the exact outfit + appearance states at any instant, including immediately before/at/after
  episode boundaries (V3-AT-23), and `shot_reference_expectations_v3` feeds it into the reference
  expectation builder (the V2 seam `resolve_shot_reference_expectations` exists, FM §5, but V2 routing
  passes no `state_events` — V3 code is new and wired; V2 routing is untouched, D replaces it). A shot
  crossing an incompatible boundary is **split by D**; C supplies the boundary data.
- **Locations (scenecraft):** `LOCATION_MASTER` pick per light state, then coverage plates generated
  from the picked master (same geometry, time, weather — enforced by prompt lineage: master asset as
  `reference_asset_ids`, fixed seed family, and a provenance link), accepted in the CAST review. The two
  coverage views are §3's **reverse** and **tighter**.
- **`LineAudio`-style orphan note:** FM §6 records that line-level TTS audio is unused by rendering; V3
  has no line TTS at all (native Pika audio), so C adds none.

## 7. Voices (R-4.6 as superseded by D2 chain; V3R-1, V3R-2, V3R-11)

**Catalogue (C-4).** **Pilot source (OC-C4, operator 19 Nov): the API half loads once, from the
captured snapshot `botnoi-api-speakers-2026-11-11.csv`, through the operator-CSV import path** —
`source = api_v1|api_v2` taken from the snapshot's `source` column, `last_verified = 2026-11-11`
(this narrows DECISIONS "D2 update" for the pilot: the API stays a named source, captured once). The
live importer job `cast_v3.botnoi_refresh` and its **global-maintenance exception (CD6) are deferred
after the pilot (§13)**; when that card is built, the refresh runs untracked with its own
calendar-day replay identity as registered in CD6 (PC-12), and offline tests use fixture responses.
Today's writes are protected by the idempotent `UNIQUE (source, voice_name, speaker_id)`
upsert — never a season content fence, and never a delete. **Casting consumes a recorded catalogue
snapshot (PC5-5):** each shortlist stores **the ranked catalogue payload and its hash — or immutable
catalogue-version references — never bare mutable row ids**, so a mid-casting refresh can never
silently change a ranked shortlist: **refresh never changes an existing shortlist snapshot; explicit
reranking creates a new version** — a recorded operator action:
- maps `get_speaker_data` / `_v2` rows (fields verified in
  `botnoi-api-speakers-2026-11-11.csv`, whose actual header carries a leading `source` column:
  `source, speaker_id, eng_name, thai_name, language, gender, age_style, voice_style, speech_style,
  speed, price, sample_audio`) into catalogue rows, `source = api_v1|api_v2`, stamps `last_verified`
  (**the pilot's one-time load stamps `2026-11-11`; the live endpoints run only in the deferred
  refresh — OC-C4**);
  **archetype labels are not inferred** (DECISIONS 12 Nov correction: monks 582/583 are unlabelled in
  API fields) — archetypes come only from operator additions;
- never deletes or overwrites `operator_csv` rows; entries with `last_verified` >90 days are flagged
  (N13);
- operator additions import from `botnoi-v4-voices.csv` (header-only today, verified — the seed
  template) with exactly the DECISIONS field list; the Studio archetypes (7 monk, 2 grandpa, 2 grandma,
  Ananda, Bow) are entered when a season casts them.

**Shortlist (V3R-11).** Deterministic ranking of the catalogue against the `CharacterProfile` voice
descriptor (B §2): gender must match exactly; then a **normalized tag-overlap score** over the
descriptor's fields (age band, accent, style tokens — per-field token-set overlap normalised, weighted
age 0.4 / accent 0.3 / style 0.3) with a **stable, total tie-break (PC-12)**: score desc, then
`voice_name` asc, then `speaker_id` asc **with explicit NULL ordering (`NULLS LAST`)**, then the
**unique catalogue identity** (`botnoi_voice_catalog.id`) asc — the final key is unique, so
source-separated/operator rows that share the earlier keys can never tie. Output: **top-3 suggestions with reasons, no audio generated**, stored in
`VoiceCastingV3`; the shortlist is **flagged "thin"** when the rank-2→3 score gap is < ε (0.05). If
**fewer than 2** voices survive the gender-exact filter, the shortlist is flagged and **1 entry is still
shown** (never padded, never empty when one exists). The exact formula lives in the C6 note; §1.11's
determinism assertion and C-T9's shape check test against it. Community voices are excluded unless their
per-voice approval exists (a `rights_registry` VOICE row with the operator's explicit approval as
evidence); `has_v4 IS NULL` entries may appear but are flagged "confirm V4 in Studio".

**Audition.** The operator auditions in Botnoi externally and records the pick (catalog ref) or "other"
with a reason. The audition pick is the `VOICE_NEUTRAL` item's vote (candidate_kind `CATALOG_ENTRY`;
an "other" vote's candidate id is the tagged audition identity `other:<audition_vote_id>`, used
verbatim in the voice tuple and the stable provider reference — PC5-3) — it selects no asset yet. **The vote is the binding anchor (PC-4):** every upload for the character binds
immutably to the current audition vote and its stable catalogue identity (`C-6`), so a later base-voice
change (a new vote) supersedes clips registered against the old one — a character-level REGISTERED clip
can never silently survive a base-voice change. **An "other" pick is rights-treated as a community
voice (PC-11):** its own rights record with explicit evidence is required before a clip can register.

**Casting sheet.** One **neutral** 10–15 s Thai script per speaker, assembled deterministically from the
character's own pack lines (longest TH lines fitting the window; a template fallback is marked if the
character has too few lines). Suggested V4 inline tags are listed **as options only** — the pilot leak
observation (master §4.4.4 8) applies: if tag vocalisations leak into Pika output, scripts go tag-free.

**Upload intake (V3R-1).** One slot per character (`neutral`), single upload or **zip bulk import** with
files named exactly `<character_key>__neutral.wav|.mp3`, where `character_key` is **B's character demand
key** (the `character_key` in `SeasonDemandListV3`); the upload UI shows each character's expected
filename. Every request requires owner scope, CSRF, `expected_content_revision` (the fence value) and an
idempotency key. **Numeric limits C sets:** request ≤ 50 MB; zip entries ≤ 64 (the per-import entry cap
is enforced before extraction — the same 64); expanded total ≤ 500 MB; decoded length 3–60 s per clip;
processing ≤ 120 s per import — **exceeding the processing budget rejects the import** (`REJECTED`,
reason `processing_timeout`; a retry with a new idempotency key is allowed). **Rejected:** path
traversal, absolute paths, symlinks/hardlinks, duplicate slots, unknown keys, undecodable audio.

**Quarantine storage.** Untrusted bytes persist between HTTP request and the async `cast_v3.voice_intake`
job in the **object store under the private bucket prefix `voice-quarantine/<season_id>/<upload_id>/`**
(server-generated keys, recorded in `voice_uploads.object_key`); never local scratch, never the upload
path. Files land `QUARANTINED`; **QUARANTINED rows survive a restart** (the bytes and the row are
durable) and are **re-scanned**: an intake reconcile finds rows with no live job and re-enqueues by
`logical_work_id`. Decoding runs isolated (a subprocess with a timeout against a scratch dir, never from
the quarantine prefix); **failed imports never overwrite accepted assets** (registration only ever
appends versions). Hostile-input tests are acceptance C-T10.

**Normalisation and assessment (V3R-2).** A versioned profile `voice-normalisation-v1`: PCM WAV,
24 kHz, mono, 16-bit (matches the T031 references, 24 kHz mono — DECISIONS 12 Nov). **Validator of
record: C's own profile check**, extending `references/media.py` (`wav_media_info`, `verify_generated` —
the real seam), with **ffmpeg as the isolated-decode subprocess**; the binder's byte validator (which
lands with D's T031 merge) **must agree** with this profile — the C7 note records the agreement
obligation. **Only the resulting PCM WAV is registered** as the asset; `source_sha256` and
`normalised_sha256` are both kept. Recorded technical checks (duration, rate, channels, clipping,
leading/trailing silence) + assessment of Thai speech, transcript match, single-speaker suitability and
consistency with the base voice — automated where a qualified detector exists, otherwise a **recorded
human check**; **V4 origin and voice identity are operator attestations, labelled separately** from
machine checks. The accepted clip becomes the `VOICE` reference version + a `voices` row
(`provider = 'botnoi'`, `provider_voice_ref` = a **stable provider reference**, `anchor_asset_id` = the
WAV) — the table exists today (0002:134–151, verified; `provider_voice_ref` is **NOT NULL**, 0002:142).
**The stable provider reference (PC-4, PC5-3):** the Botnoi speaker id when the catalogue entry has
one; for operator entries without `speaker_id`, the stable catalogue identity
(`botnoi-catalog:<source>:<id>`); for "other" auditions, the tagged audition identity
`other:<audition_vote_id>` — never NULL, never a mutable display name; catalogue auditions use their
stable catalogue identity. The `VOICE_NEUTRAL` item's **job lifecycle is the intake
job** (`cast_v3.voice_intake`), not image generation.

**Rights (O-11).** A `rights_registry` route `route-botnoi-voice` (subject `VOICE`) with basis stored
verbatim: `OPERATOR_ATTESTED (Botnoi sales-page use cases: ads/product videos, stories, audiobooks; no
licence document found; 11 Nov 2026)` — **no territory text inside the verbatim string (OC-O1,
operator 19 Nov: option B)** — plus a separate `territories` field set to the release markets (`TH`),
and a `provenance_records` row per voice.
**Rights are validated on every selection path (PC-11):** audition, intake registration, CAST approval,
season-2 import and dispatch each validate **the selected voice's own rights record** — **gated at the
owning package (PC5-7): audition at C6, intake registration + the reusable rights validator at C7,
CAST approval at C9, import at C9b, downstream dispatch at D (enforced against C's binding); each
package tests its implemented path without requiring later packages.** Community voices
require explicit **per-voice evidence** (a `rights_registry` VOICE row with the operator's explicit
approval); **the general O-11 attestation does not satisfy a community voice.** Botnoi-owned voices
retain the `OPERATOR_ATTESTED` basis and the `TH` territories field (OC-O1). A missing, corrupt or unapproved
neutral reference **blocks dispatch** (the binding exposes a typed blocker D enforces). Changing the
base voice supersedes the clips bound to the old audition vote (the item goes stale, PC-4); after lock,
master §12.6.

## 8. CAST LOCK (V3C-6; V3-AT-5/6; R-4.9, R-12.1, R-12.5)

**The gate.** The C handler registers `CAST_LOCK` (phase-A §2 item 7: `NOT_AVAILABLE` before C ships).
The activation opens — **only through the `cast_v3.open_cast_lock` job (§10, OC-4)** — when every
required item's generation work is terminal-successful, with binding =
canonical hash of (demand-list version, all pick items + current selections, **the complete proposed
cast membership, the exact registered voice clips, the wardrobe-plan record/version/hash, and the
reviewed inspection records — PC-5**). **The sealed CAST contract includes the wardrobe binding and
provenance-basis references; mutating any bound input supersedes and reopens the activation** (a stale
binding is refused below). **Every binding-input mutation** (`vote`, `accept_derived`,
`edit_wardrobe`, intake registration, inspection-finding resolution, a collector installing a
candidate) does two things in its own transaction: if an activation is open, it calls
`supersede_gate(activation)`, and it enqueues `cast_v3.open_cast_lock`. Opening happens only in that
job. **Approve conditions** (evaluated in the A1 decision transaction): the
binding is current; **every required item is resolved** (human picks have a latest vote; derived items
are accepted or re-rolled — refused with the typed list otherwise, V3-AT-5); **every speaker has a
registered, rights-approved neutral voice clip matching the current audition** (`voice_uploads.state =
REGISTERED` + approval of **the selected voice's own rights record**, §7 — the `route-botnoi-voice`
approval covers Botnoi-owned voices; a community or "other" voice additionally needs its own per-voice
evidence, PC-11) — without this condition the lock could Approve with no voice WAVs and the hash below
could not be computed; **no stale descendant** (V3-AT-22); the wardrobe plan validators pass; **two
budget blockers, both evaluated live in `conditions(tx, …)`**: (i) A2's
`forecast_gate_blockers(tx, season_id)`, called verbatim, never re-implemented; (ii) C's
`cast_step04_blockers(tx, scope)`, which blocks if `image_price` is unknown, or if the projected
*remaining* step-4 spend (unfinished required items plus the configured re-roll allowance) exceeds
`step_04 cap − step_04 committed`; the setup budget is approved. **Stale hash refused; Revise regenerates only the noted
units** — notes target typed
`{kind: pick, id}` (CD3's `RevisionTargetKind.PICK`), and only those items re-roll (a scoped enqueue),
then the gate reopens with a new binding. **Reject** leaves planning at `CASTING` without cast authority
(phase-A §2 item 2).

**The lock transaction** (one transaction, the §10.1 lock order — LOCK-ORDER v1.3 ranks, OC-5), on
Approve:
1. write the `CastLockV3` document (including **the wardrobe binding and the provenance-basis
   references**, PC-5). **`cast_lock_hash` preimage, exactly per member class:**
   - **STORY binding hash:** read from B's `StoryLockBindingV3` (`story-lock:<content_revision>` in
     `v3_story_documents`, §5.4) — the hashed set STORY LOCK approved, named source;
   - **picks:** per pick **whose selection is a `REFERENCE_VERSION`** (demand id, item id, picked
     `reference_versions` id + `content_sha256`) — **reference-pick tuples apply only to
     `REFERENCE_VERSION` selections; `VOICE_NEUTRAL` contributes through its voice tuple below
     (PC5-3)** — as today;
   - **derived assets:** per member (`ref_kind`, `ref_key`, `reference_versions` id +
     `content_sha256`) — asset content hashes + kind;
   - **voice clips (PC-4, PC5-3):** per speaker (speaker demand, **voice identity: the stable
     catalogue identity for catalogue auditions, the tagged audition identity
     `other:<audition_vote_id>` for "other"**, audition vote,
     registered `reference_versions` id, `content_sha256`, `normalised_sha256`) of **the registered
     clip matching the current audition** — reference picks and derived members retain their separately
     specified tuples above;
   - **wardrobe plan (PC-5):** the `CastWardrobePlanV3` record id + version + content hash.
   All canonical-JSON encoded with a fixed field order, **every member array canonically ordered**, then
   sha256 (V3-AT-5: the hash covers **every picked version**);
2. insert the `identity_locks` row (version = next; `source_episode_id`/`release_package_hash` NULL;
   `approval_event_id` = this decision; `body` references the `CastLockV3` record);
3. write `identity_lock_assets` members per §2.1's mapping table (`pick_kind` → `asset_kind`); the table
   and readers stay (FM §1);
4. freeze: members → `LOCKED`, voices/characters → `LOCKED` (the existing state machines);
5. stamp **the scope's** episode rows `identity_lock_id` — **story episodes only: every C episode
   enumeration (stamping here, the §1.9 adoption resolution, `cast_binding`) filters
   `release_carrier IS NULL` — F's carriers (episode numbers ≥ 9000, F §2.2 FD7) are never C's
   (OF-3)** — the initial lock stamps all initial
   episodes (all N — the locked episode count — exist from STORY LOCK); an extension lock stamps the
   extension's episodes only. Earlier published episode bindings are never restamped; any other
   rebinding requires a scoped amendment authority (item 13, PC-14)**;
6. `advance_planning(CASTING → CAST_LOCKED)`; the handler emits exactly **`gate.waiting`** when it opens
   the activation (before the decision) and **no** gate event after Approve (the activation is closed);
   the picks screens emit **`picks.waiting`** per category activation and the CAST review **`review.ready`**
   (phase-A §8 item 4's registered names — there is no "event family").

**R-12.1 (V3-AT-6):** the V3 episode-creation path is **adopt-if-present** (§1.9): episodes created at
STORY LOCK carry no lock (none exists) and are stamped by step 5 above; **an episode created inside an
already `CAST_LOCKED` scope — today only an A4 episode-count amendment (CD9) — adopts at insert**
through the **transaction-owned adoption helper refactored out of
`attach_identity_lock`** (`S/references/service.py:285`, verified no production caller today) — invoked
with the creator's `tx` **before the episode-creation transaction commits**, under the §10.1 lock
order, resolving the applicable **effectively approved** lock (§1.9; PC-6). Extension episodes are
created at the extension STORY LOCK, **before** their scope's lock, and are stamped by that scope's
lock (step 5) — they are not adopted at insert (OC-8). A regression test creates an episode inside a
`CAST_LOCKED` scope (the A4 path) and proves attachment **and rollback/concurrency atomicity** (a
rolled-back creation leaves no adoption; a concurrent lock decision serialises under the §10.1 lock
order — C-T13e; the helper itself stays in C9 per OC-C3, keep B); the
render gate's `IdentityLockRequired` hint (FM §1) is then unreachable for V3. **V1 carve-out (OPEN —
OPERATOR, §15 O-C9):** V1 `create_episode` still sets no lock and the public V1 wrapper stays unused
there; making that permanent needs the operator's nod.

**`CastBinding` (master §13):** the per-demand binding D consumes is **read from the lock** —
`cast_binding(tx, episode)` resolves, for every demand that episode's packs use, the locked
reference version/asset + provenance ref, and the voice neutral reference per speaker with its
approval state (a missing/corrupt/unapproved one is a typed blocker). No second binding table: the
`CastLockV3` membership is the binding of record.

**Legacy paths:** the episode-1 Gate 2 `IdentityLockHook` refuses V3 seasons (`require_workflow` guard);
V1 lock creation is unchanged (master §4.4.5 "removing episode-1 lock creation from the V3 Gate 2 path").

**Season-2 reuse (R-12.5):** `import_cast(source_season → new_season)` copies locked faces, outfits,
props, locations, coverage and voices as new-season `reference_versions` with `asset_lineage`
(`derived_from`, 0004:41–49) and carried `provenance_records` (basis noted as reuse); **the selected
voices' own rights records are revalidated at import** (expired/unknown blocks the item; PC-11);
voices re-attest per season. Built in the trailing **C9b** package (§13), not in C9.

## 9. Provenance and output inspection (V3C-33, MA7; V3-AT-33; R-12.4, R-12.9)

- **Write path:** every asset registered by V3 code gets a `provenance_records` row **in the same
  transaction** as registration — through A3's `collect_paid_result` (one caller-owned transaction):
  the candidate's `reference_versions` row, its asset, its `provenance_records` row and its inspection
  records are written inside it; a stale/cancelled classification goes to `record_stale` without
  installing a candidate. Provider bytes and inspection run **before** the transaction (A3's
  `_collect_outputs` discipline). `cast_v3.voice_intake` registration uses the same `fence_classify`
  entry, with no paid operation (OC-6; acceptance lives only in `collect_paid_result` — A3 §3.2).
  Basis values include `OPERATOR_ATTESTED` (Botnoi; the T031 benchmark attestation —
  [T031-benchmark-packet.md](../T031-benchmark-packet.md)), `LICENSED` (fonts, detector weights, SFX
  route), `INTERNAL_METHOD_CREDITED` (Joey's skills — [joey-digest.md](joey-digest.md): internal only,
  credited, not redistributed, full text never embedded), `SUBSCRIPTION_TERMS`, `REUSE_WITH_LINEAGE`.
  Imported methods (weights, fonts, routes) get rows once, versioned.
- **Completeness (V3-AT-33):** CAST LOCK Approve additionally checks **every member asset has a complete
  `ProvenanceRecord`** (all §2 `C-5` fields present for its subject kind); a gap blocks the lock with the
  typed list.
- **Output inspection (master §12.2):** an `OutputInspectionProvider` seam runs on **every generated
  image** inside the generation job (and is reusable by D/F for thumbnails and clip-sampled frames):
  on-frame text (OCR), branding (a maintained mark list), and **two separately recorded likeness
  assessments (PC-13)**: **cast consistency** — face-embedding similarity against **the current selected
  candidate set** (the faces picked so far; most candidates are generated before any lock) — and
  **forbidden likeness** — master §1's "no real people … or celebrity likeness" rule, assessed against
  the forbidden-likeness policy **independent of any selected comparison set**. **Every candidate
  receives the forbidden-likeness assessment — root candidates included; an empty selected set never
  produces PASS.** Checks without a qualified detector (O-2) — both likeness assessments **and**
  OCR/branding — are a **recorded human check** (batched at the picks/CAST review), never an auto-PASS
  and **no detector plumbing is built before detectors exist**. Findings are recorded on the candidate,
  surfaced on the pick grid and the CAST review; unresolved findings follow QA/repair and Gate 2.
  R-12.9's "no on-frame text in generated frames" is enforced here (text is added in edit).
- **SFX route qualification (master §7, O-9):** compare fal.ai `fal-ai/elevenlabs/sound-effects/v2`
  ($0.002/s, commercial label — **re-verified at qualification**; `UNVERIFIED` here) vs OpenRouter
  (unverified → ineligible). The chosen route, terms and billing units are persisted
  (`provenance_records` `SFX_ROUTE` + a rights route); equivalent requests compared at all-in bounded
  prices; the maximum authorised charge reserved per request; unknown capability/terms/price ⇒
  ineligible, never zero-priced; if none qualifies, the SFX library job blocks.
- **YuE2 music library (V3C-20, N16):** a `GenerationProvider` adapter for the Drama-owned YuE2 job.
  **C8 is routed pre-critique, note first (§13)** — the C8 design note pins the **pinned instrumental
  recipe, the host the job runs on, the library composition (track counts, durations, loop targets), the
  fake adapter's unit counts** (the forecast's music line and C-T14c consume them), the
  vocal-leakage inspection (recorded human check until a qualified detector exists — same rule as OCR),
  rights, and the canonical YuE2 holds/recovery/finality semantics (the YuE2 skill's terms; see the
  `yue2-music` skill docs). The season library is generated in step 4's job graph under `step_04`, with
  A40 qualification recorded. Live behind its own per-provider switch; fake by default.

## 10. Jobs, fence and waits

| Job | Queue | Provider ops | Logical work ID |
|---|---|---|---|
| `cast_v3.generate` (one item, **one candidate**) | `image` | 1 image op | `cast-gen:<scope>:<pick>:<gen_seq>` — `<scope>` is the planning-scope id (season, or extension — item 13); `gen_seq` is a per-item monotone generation counter (1–3 = the initial batch; 4+ = re-rolls); deliberately **not** named "attempt", which is the jobs system's retry vocabulary — **the seed and immutable request inputs are persisted per `<pick, gen_seq>` and retained across retries/polling/reconcile/restart (§5, PC-15)** |
| `cast_v3.enter_casting` (§1 item 2's entry helper — OC-1) | `production` | none | `enter-casting:<scope>`; semantic key `enter-casting:<scope>:<content_revision>`; enqueued by B's STORY LOCK APPROVE callback (**CD7**) or by the cast overview's Approve-setup route after `approve_setup_budget` / the §3 `amend_account_cap` raise commits; **no-op unless both authorities exist, and when planning is already `CASTING`**; its transaction follows §1 item 2's LOCK-ORDER sequence (§10.1) |
| `cast_v3.open_cast_lock` (opens/reopens the CAST_LOCK activation — OC-4) | `production` | none | `cast-lock-open:<scope>:<binding_sha256>`. It evaluates readiness (every required item's generation work is terminal-successful, and §8's binding inputs exist). If ready, it calls `open_gate(CAST_LOCK, scope, binding)` |
| `cast_v3.voice_intake` (quarantine → decode → normalise → assess) | `voice_intake` | none (local) | `voice-intake:<season>:<upload>` |
| `cast_v3.music_lib` | `media` | YuE2 ops | `music-lib:<season>:<recipe>` |
| `cast_v3.sfx_lib` | `media` | SFX ops | `sfx-lib:<season>:<recipe>` |

*(`cast_v3.botnoi_refresh` is **deferred after the pilot** with CD6 — OC-C4, operator 19 Nov; §13. Its
deferred form keeps the registered untracked shape: calendar-day replay identity
`botnoi-refresh:<yyyy-mm-dd>`, Asia/Bangkok.)*

- **Fence:** every **content-scoped** job input carries its scope's `expected_content_revision`
  (PC5-5); the pilot has **no untracked C job** (the CD6 refresh is deferred, OC-C4 — its deferred
  form uses an importer-run authority, never a season content revision). Stale results are
  quarantined (phase-A §7.1; A3 note §3.4).
- **Waits:** lock busy → `WAITING_PROVIDER` (`PROVIDER_LOCK_BUSY`, CD4; `retry_after`); lock file
  missing/unreadable → `WAITING_PROVIDER` (`GATEWAY_UNAVAILABLE`); budget → `WAITING_BUDGET`; reconcile →
  `BLOCKED (reconcile)` — all projected through `track_waits` (phase-A §3).
- **Crash/restart:** a restart resumes unfinished units and never regenerates successes (master §10.5);
  `reconcile` NOT_FOUND = safe to resubmit; QUARANTINED voice uploads are re-scanned (§7).
- **Offline:** every C test uses the fake generation provider, fixture Botnoi responses and synthetic
  flocks; no test calls the network, Vertex or Telegram. `make check` + V1 `make pilot` stay green.

### 10.1 Lock order (cites LOCK-ORDER v1.3 ranks only — OC-5)

(a) Every §11 command and `cast_v3.*` collector takes `1 {idempotency}` → `2a season_tracks` (SHARE
for votes/edits/uploads, FOR UPDATE for `enter_casting` and CAST LOCK decide) → `2b` for an extension,
then re-checks `CASTING` under that lock. (b) CAST LOCK decide: `1 → 2a FOR UPDATE → (2b) → 4 seasons
→ episodes FOR UPDATE by id → gate_activations → approvals → C rows` (inserts; then
reference_versions/characters/voices `FOR UPDATE ORDER BY id` before the freeze UPDATEs). (c) C rows
sit at the **tail of rank 4** in the order `identity_locks → identity_lock_assets →
reference_versions → characters → voices → voice_uploads → cast_pick_items`; votes and documents are
inserts only. (d) C9 must not call V1 `IdentityLocks.create_lock` or `ReferencesService._claim` until
V1-LOCKFIX (K1/K1b) has landed; it reuses readers only. **Requested LOCK-ORDER ruling:** add (c) as
rank-4 tail rows.

## 11. C commands (A1 note §6 format; MAJ-12)

| Command | Actor | Prerequisites / allowed states | Effect | Events | Replay identity |
|---|---|---|---|---|---|
| `vote(pick, candidate, note)` | Operator (human session + CSRF) | planning scope (season or extension, item 13) `CASTING`; candidate in the item's candidate set | appends one `cast_pick_votes` row; starts no generation work; never invokes the entry helper; current selection = latest vote | `picks.waiting` only if a category activation opens | idempotency key (replay returns the stored response) |
| `reroll(pick, note)` | Operator (human session + CSRF) | planning scope (season or extension) `CASTING` | enqueues **one** job **per the §4 dispatch policy**: image kinds → one `cast_v3.generate` (next `gen_seq`, new persisted seed); library kinds → the corresponding media job; voice → intake (a new audition vote + upload); selection untouched; counted in the re-roll metric | — | idempotency key; a **new** key is a **new** re-roll |
| `generate_next(parent_pick)` | Operator (human session + CSRF) | planning scope (season or extension) `CASTING`; parent has a current selection | enqueues the dependents' jobs against the selected parent revision (outfits and appearance states ×3 candidates, derived views ×1, §4); **each emitted candidate records its parent binding immutably (§4)** | — | idempotency key (replay returns the stored job list) |
| `accept_derived(scope)` | Operator (human session + CSRF) | planning scope (season or extension) `CASTING`; scoped derived items' jobs terminal-successful | bulk-appends one session-marked vote per derived item (§4) | `review.ready` when all required items are resolved | one idempotency key for the batch |
| `edit_wardrobe(plan edits)` | Operator (human session + CSRF) | planning scope (season or extension) `CASTING`; expected revision | edits `CastWardrobePlanV3` (validators run) | — | idempotency key |
| `record_audition(character, catalog_ref or "other"+reason)` | Operator (human session + CSRF) | planning scope (season or extension) `CASTING` | appends the `VOICE_NEUTRAL` item's vote (`CATALOG_ENTRY`) | — | idempotency key |
| `upload_voice(file or zip)` | Operator (owner scope + CSRF) | planning scope (season or extension) `CASTING`; `expected_content_revision`; limits §7 | creates `voice_uploads` rows (`QUARANTINED`, bound to the current audition vote, `C-6`) in the object store; enqueues `cast_v3.voice_intake` | — | idempotency key |
| `import_cast(source_season → new_season)` | Operator (human session + CSRF) | new season `CASTING`; source season `CAST_LOCKED` with a lock | season-2 copy with lineage + rights revalidation (§8); **C9b** | — | idempotency key |

A-contract deltas these commands rely on are registered in §2.2 (CD3 `RevisionTargetKind.PICK` for CAST
Revise notes; CD4 `PROVIDER_LOCK_BUSY`). Per §8 (OC-4), every command whose effect mutates a binding
input (`vote`, `accept_derived`, `edit_wardrobe`; intake registration inside `cast_v3.voice_intake`)
supersedes an open CAST_LOCK activation and enqueues `cast_v3.open_cast_lock` **in its own
transaction** — no command opens the activation itself.

## 12. UI (tab 4, built into the phase A shell, A5)

| Screen | Route | Primary action |
|---|---|---|
| Cast overview + forecast | `/v3/seasons/{id}/cast` | **Approve setup budget** (before any paid work; **either authority may come second — OC-1**: the route funds the setup account — `approve_setup_budget` when its effective cap is 0, otherwise the §3 `amend_account_cap` step-4 raise — and then enqueues `cast_v3.enter_casting` in a second transaction, §1 item 2/§4), then the category progress bars (R-4.11) |
| Picks grid per category | `/v3/seasons/{id}/cast/picks/{category}` (`category` ∈ the §2 vocabulary — constrained, nested under `/cast/picks/`, so it cannot collide with the fixed children below) | **Pick** (vote) — the one primary action; Re-roll and Generate next are secondary |
| Wardrobe plan | `/v3/seasons/{id}/cast/wardrobe` | timed-change editor, reuse reasons |
| Voices | `/v3/seasons/{id}/cast/voices` | shortlist → audition record → casting sheet → upload (single + zip, expected filenames shown) |
| CAST review | `/v3/seasons/{id}/cast/review` | derived assets + inspection findings; the CAST LOCK gate buttons |

States per master §3.2 (empty/loading/running/waiting for you/waiting quota/blocked/error/done); the
pick screens emit `picks.waiting` (phase-A §8 item 4). The forecast panel and image-volume projection
appear on B's STORY LOCK screen once C2 ships (filling its `NOT_AVAILABLE` panels).

**Pick-screen activation lifecycle (C-T15's "once per activation"):** an activation is **scoped to
the planning scope (season or extension, item 13) and per category**. It opens when the planning track
enters `CASTING` (the entry helper's transition — C4, after C2's derivation) and the category has
items; it closes when every item in the category is resolved and no
unresolved inspection findings remain, and finally at the CAST LOCK decision. Pick screens are **not
`gate_activations` rows** (A1's CHECK admits the six gate types only): a category shows as **"waiting
for you"** as a UI projection — open human-pick items with candidate sets and no current selection
(unresolved findings also count at review). `picks.waiting` is emitted once per category-activation
open.

## 13. Build packages (in order; `make check` + V1 `make pilot` green at every gate)

Prerequisites: A0–A6 accepted; B accepted. Real migration numbers allocated in the C1 note after
re-auditing the tail. **Applied migration bytes are never edited.**

| Package | Builds | Gate | Design note |
|---|---|---|---|
| **C1** | Records + migrations `C-1`, `C-2`, `C-4..C-8` (`C-3` dropped, §2); §2.1 mapping + §2.2 crossing register (CD6's deferred note + **CD7–CD10**) delivered; **V3 reference-kind/lock-body/lock-view contracts + workflow-aware readers/builders (CD2, PC-2)**; contracts bump; `CastV3Store`; V1/V2 artifact byte-identity | C-T1 | **Critiqued first** (migrations + the crossing register) |
| **C2** | `derive_pick_items` (+ `characters` upsert, coverage second pass) + the **computed dependency closure** for A4; image-volume projection; cost forecast + the **step-4 proposal (both branches, OC-2)**; fills B's panels | C-T2, C-T14a | With the diff |
| **C3** | Generation runtime: lanes, `cast_v3.generate` (gen_seq, per-`<pick, gen_seq>` seed persistence, the `GenerationAdapter` wrap), fake-first wiring, Nano Banana adapter + live switch, **cross-system lock + fairness + inode pinning + Drama-local recovery admission (PC-7; PC5-2 superseded by OC-C2 — ARISA keeps flock only; the ARISA-side protocol is a post-pilot card, §13)** + **the GD5 provisional-price exception (OG-3, §2.2 CD10 — admits only the pilot initial batch; re-roll/generate-next refuse typed)**, metering + provenance write path | C-T5, C-T6, C-T14b | **Critiqued first** (money, locks) |
| **C4** | Picks engine: **the entry helper — the `cast_v3.enter_casting` job (setup approval + STORY LOCK, PC-1, OC-1/CD7)**, initial-generation batch + initial library jobs, votes, bulk derived acceptance, re-roll (per-kind dispatch, PC-9), generate-next, staleness (per-candidate parent bindings, PC-3), state projections, **the STORY_LOCKED→CASTING transition on the applicable scope** | C-T3, C-T4 | With the diff |
| **C5** | Wardrobe plan + timed changes + appearance/props/locations + resolver wiring (the per-episode StateEvent shape pre-made in the note) | C-T7, C-T8 | With the diff |
| **C6** | Botnoi catalogue (**the one-time snapshot load through the operator-CSV path, OC-C4** — the live importer is deferred, §13) + shortlist (the ranking formula pinned in the note) + audition **rights checks (PC5-7)** + casting sheet | C-T9 | With the diff |
| **C7** | Voice intake: upload, quarantine storage, normalisation (the profile check of record), assessment, **registration + the reusable per-voice rights validator (PC5-7)** | C-T10, C-T11 | **Pre-critique, note first** (trust boundary — in C7's definition of done; N24) |
| **C8** | SFX qualification + YuE2 library job (recipe, host, composition, fake unit counts pinned in the note) | C-T14c | **Pre-critique, note first** (money; MAJ-14) |
| **C9** | CAST LOCK gate + `CastLockV3` + identity-lock reuse + **R-12.1 (adopt-if-present — the A4 path, OC-8; the helper stays here per OC-C3 keep-B)** + the `cast_v3.open_cast_lock` job (OC-4) + provenance completeness | C-T12 (provenance half), C-T13a–e | **Critiqued first** (lock transaction, migration) |
| **C9b** | Season-2 `import_cast` (R-12.5) — split out of C9 to shrink the riskiest package's critique surface (N26) | C-T13f | With the diff |
| **C10** | Output inspection seam + deterministic checks | C-T12 (inspection half) | With the diff |
| **C11** | Tab 4 UI (all screens, states, events, activation lifecycle) | C-T15 | With the diff |

**Routing:** GLM builds each package (`ai-route build -w`); Codex critiques the C1/C3/C7/C8/C9 notes
(C7/C8 note-first) and reviews every diff; one package at a time.

### Deferred after the pilot

| Deferred item | Owning package |
|---|---|
| **ARISA-side shared recovery-admission protocol** — PC5-2's ARISA half (OC-C2, operator 19 Nov: C3 builds **Drama-local** recovery admission only; ARISA keeps flock; the operator's reason: Nano Banana runs on free credits, so an overlap costs no money) | a post-pilot **card** (ARISA-side adoption, coordinated with the ARISA owner) |
| **The live Botnoi catalogue refresh** — `cast_v3.botnoi_refresh`, its **CD6** global-maintenance exception and the calendar-day replay record (OC-C4, operator 19 Nov: the pilot loads `botnoi-api-speakers-2026-11-11.csv` once through the operator-CSV import path, §7) | a post-pilot **card** |

## 14. Acceptance (offline; real PostgreSQL for every transaction test)

| Test | Package | Proves |
|---|---|---|
| C-T1 | C1 | `C-1..C-8` (minus the dropped `C-3`) apply on a populated V1+V2 database; V1 `identity_locks` rows still require `source_episode_id` + `release_package_hash` (the version-aware trigger keyed on `seasons.workflow_version = 'v1'`); V1 `ref_kind`/`asset_kind` still admit only the five kinds; no row deleted or rewritten; **every new §2.1 kind and a V3 lock with NULL source/package fields roundtrip through the actual typed readers/builders — lock-body and lock-view contracts, workflow-aware reference kinds (CD2, PC-2); V1/V2 schemas and validation unchanged**; **scope-owned cast documents (PC5-6): `record_id` carries the planning-scope identity and reads validate scope ownership — an extension's documents resolve in their own scope and cannot collide with or supersede the initial scope's current documents**; **generated contracts show no drift — the baseline is committed generated code: regenerate in a clean checkout and diff (V1/V2 families byte-identical; any diff fails)** |
| C-T2 | C2 | Demand→item completeness both ways against a B demand list; tier-correct packages (incl. §3.1's sheet-view ask); **the computed dependency closure is correct** (FACE→sheets/expressions/outfits/states, master→coverage — no edge table); `characters` upserted per character demand; coverage second pass idempotent |
| C-T3 | C4 | **Votes start no work and never invoke the entry helper; the entry helper (`cast_v3.enter_casting`, PC-1/OC-1): both orders** — approval→STORY LOCK fires at STORY LOCK, STORY LOCK→approval fires at approval; each order enqueues the batch exactly once; concurrent triggers (two connections) enqueue it once; the tracer is clean — enqueuing exactly 3 jobs per root generation item plus the initial library jobs, each exactly once; nothing paid runs before setup approval; Re-roll dispatches per the §4 policy (image kinds → one `cast_v3.generate` with a new persisted seed; library → the media job; voice → intake); a transport retry/restart retains the persisted seed and request inputs (no new candidate); generate-next enqueues dependents against the selected revision (outfits and appearance states ×3, derived views ×1 — every dependent image kind, PC5-4); the STORY_LOCKED→CASTING transition fires on the applicable scope; staleness is computed, never stored** |
| **C-T4 (V3-AT-22)** | C4 | **A face re-roll/stale selection invalidates its dependent outfits/views — marking them stale without enqueueing anything; unrelated selections survive; the old-selected/new-unselected case (PC-3): a selection generated against parent F1 stays stale while a newer unselected candidate generated against F2 exists — freshness reads the selected candidate's own immutable parent binding; the unchanged-selection reroll (PC5-1): a parent reroll that keeps the same selection advances the invalidation generation idempotently and descendants comparing recorded parent version and generation against the current authority go stale, while a retry advances neither** |
| **C-T5 (V3-AT-15)** | C3 | **A second concurrent image job waits:** a simulated competitor holds the flock → the job defers `WAITING_PROVIDER` (`PROVIDER_LOCK_BUSY`) with `retry_after`; never two Nano Banana dispatches; **the wait is visible through the production `track_waits` reader — CD4's CASE and IN filter both admit the new reason (PC-8)** |
| **C-T6 (V3-AT-28)** | C3 | Competing processes (two workers, separate connections) share the same lock inode; **accepted-but-unfinished work across holder death (PC-7; PC5-2 superseded by OC-C2): a killed Drama holder's accepted operation is not assumed finished — a competing Drama worker after holder death is blocked by Drama-local recovery admission until reconciliation proves no prior Drama work remains active; batch limits stop new submissions and never release protection around unfinished work**; crash/restart cannot overlap provider processes; an inode swap (delete+recreate) raises the typed BLOCKED; **offline, the lock lives in a temp directory that stands in for the canonical parent — replacement is exercised by (i) `unlink` + recreate and (ii) `os.replace` of a new file onto the canonical path; both must raise the typed BLOCKED at the next acquisition. The deployment topology (parent-directory bind, never a file-only bind) is a qualification check recorded in the A6 `provider_qualifications` row and run by the live-enable checklist, not by `make check` (OC-10)** |
| **C-T7 (V3-AT-7)** | C5 | A timed mid-scene outfit change appears in the resolved shot-reference expectations; a new story day gets a different outfit unless a reuse reason is recorded |
| **C-T8 (V3-AT-23)** | C5 | Wardrobe continuity spans episode boundaries (per-episode StateEvents + resolver continuity); canonical setting IDs agree across plan/assignment/resolver; timed changes resolve immediately before/at/after boundaries |
| C-T9 | C6 | Catalogue: two sources merge without deleting operator rows (NULL-speaker rows deduplicated); >90-day and unconfirmed-V4 flags; community voices excluded without per-voice approval, included with it; shortlist = top-3 with reasons (flagged thin on <ε gap; **fewer-than-2 → flagged, 1 shown**), **no audio generated** |
| C-T10 (V3R-1) | C7 | Hostile uploads: traversal, absolute paths, links, duplicate slots, unknown keys, oversized requests/zips, long decodes, processing-timeout rejection — all rejected pre-extraction/post-decode as specified; **failed imports never overwrite accepted assets; QUARANTINED rows survive a restart and are re-scanned** |
| C-T11 (V3R-2) | C7 | Only the normalised PCM WAV registers and passes **C's profile check (the validator of record, extending `references/media.py`; ffmpeg isolated)**; both hashes kept; attestations labelled separately from machine checks; **uploads bind immutably to the audition vote + voice identity (catalogue identity, or the tagged `other:<audition_vote_id>` — PC5-3), and a base-voice change (a new vote) supersedes the clips bound to the old one (PC-4); a community/"other" voice cannot register without its own per-voice rights record — C7 tests intake registration + the reusable rights validator (PC5-7); the remaining paths gate at their owning packages: audition at C6, Approve at C9 (C-T13a), import at C9b (C-T13f), downstream dispatch at D — each package tests its implemented path without requiring later packages (PC-11)** |
| **C-T12 (V3-AT-33), provenance half** | C9 | **Every member asset has a complete `ProvenanceRecord` (a gap blocks lock)** |
| **C-T12 (V3-AT-33), inspection half** | C10 | **With no qualified detector (the default composition), every generated candidate gets one `PENDING_HUMAN` record each for OCR, branding, cast-consistency and forbidden-likeness, and never PASS; root candidates with an empty selected set get forbidden-likeness `PENDING_HUMAN`. A recorded human FAIL appears on the grid and in the CAST review and blocks Approve until it is resolved. A test-world fake detector registered for one check records an injected finding through the same seam (OC-9; PC-13's separate recording rule holds)** |
| **C-T13a (V3-AT-5/6/22)** | C9 | **The lock transaction: Approve is refused until every required item is resolved (typed list) and every speaker has a registered, rights-approved neutral clip matching the current audition; stale descendants cannot freeze; an extension cannot supersede the initial scope's current documents or bindings — PC5-6** |
| **C-T13b (V3-AT-5)** | C9 | **The hash preimage: the hash covers every picked version + derived + voice preimage + wardrobe binding — each member class changes the hash when altered; an added THUMBNAIL pick row (F's FD1 extension, CD8/OC-7) changes neither the binding nor the resolution** |
| **C-T13c (OC-4)** | C9 | **Supersede/reopen: the stale-review cases (PC-4/5) — replacing a registered clip under the same audition, or editing a bound wardrobe/inspection input, supersedes the binding and reopens the activation; a vote after open supersedes the activation; the `cast_v3.open_cast_lock` job reopens it with a new binding; the old `activation_id` decision is refused** |
| **C-T13d (OC-3)** | C9 | **The two §8 budget blockers asserted separately (PC-16): (i) A2's `forecast_gate_blockers` — season forecast over cap — and (ii) C's `cast_step04_blockers` — unknown `image_price`, or remaining step-4 projection over `step_04 cap − step_04 committed` — each refuses Approve with a typed blocker** |
| **C-T13e (OC-5, OC-8)** | C9 | **Scope stamping and the two-connection races: the applicable scope's episode rows are stamped (initial lock: all; extension lock: the extension's; earlier bindings untouched — PC-14); an episode created inside a `CAST_LOCKED` scope (the A4 episode-count path, CD9) attaches (adopt-if-present, R-12.1) with insert rollback/concurrency proved atomic under the §10.1 lock order (PC-6 — the helper stays in C9 per OC-C3 keep-B); decide vs vote and decide vs extension-episode creation on two connections, in one serial order, with the tracer clean** |
| **C-T13f (C9b)** | C9b | **C9b — import copies with lineage and revalidates the selected voices' own rights records** |
| C-T14a | C2 | Forecast data + panel behaviour (the CAST condition itself gates at C9, C-T13d — PC-16): volume from the pinned counts (roots ×3, outfits and appearance states ×3, derived views ×1 — the same counts §4 dispatches, PC5-4); capacity line shown; **unknown `image_price` ⇒ the panel and forecast data read BLOCKED, no estimate**; the proposal is shown, and both branches (cap 0 → approve; cap > 0 → `amend_account_cap` step delta) are exercised; a raise that does not fit the envelope is refused (OC-2) |
| C-T14b | C3 | Budget: admission through `step_04`/`SEASON_SETUP` in phase-A §5.2 order; no paid work before the setup approval; re-rolls counted; **the GD5 provisional-price exception (OG-3, §2.2 CD10) admits only the pilot's initial-batch `cast_v3.generate` jobs — a re-roll or generate-next before the measured checkpoint refuses typed (O-C4 BLOCKED)** |
| C-T14c | C8 | **Unknown SFX/YuE2 terms, capability or price ⇒ ineligible and blocked** (never zero-priced); chosen route persisted; the fake adapter's unit counts match the note |
| C-T15 | C11 | Tab 4 screens: every state in §12; one primary action per screen (**Pick** on the grid); `picks.waiting` emitted once per category activation |

## 15. Open questions and decisions

Both former operator items were **DECIDED by the operator on 14 Nov 2026** (see the table):

| # | Question | Status |
|---|---|---|
| **O-C1** | **API V2 vs Studio V4 neutral clip** (DECISIONS: "decide before phase C"). T031's evidence clips are V4 (the S05/S06 scenario runs — [T031-authorization-packet.md](../T031-authorization-packet.md)); the public API serves only V1/V2. | **DECIDED by the operator, 14 Nov 2026**: the recorded recommendation is adopted — **manual Studio upload is the only P0 neutral-clip intake**; the Thai-listener V2-vs-V4 comparison runs as a follow-up; an API-generation path may later feed the **same** normalisation/assessment intake unchanged, only if V2 qualifies. C6/C7 unblocked |
| **O-C9** | **V1 lock carve-out:** V1 `create_episode` sets no lock and `attach_identity_lock` stays unused for V1 — permanent? | **DECIDED by the operator, 14 Nov 2026: YES, permanent.** The R-12.1 fix covers V3 paths only; V1 history is never retro-fitted with locks |

Decisions recorded (were open in v0.1):

| # | Question | Decision |
|---|---|---|
| O-C2 | B's pack expresses per-scene wardrobe only; master §4.4.3 requires mid-scene timed changes | C's operator-planned timed events (citing an allowing beat/scene break, per B §6.2's evidence rule) cover it; **flagged to the orchestrator** whether B §2.1 grows a `wardrobe_change` beat annotation in a B revision — recorded, not resolved here |
| O-C3 | Setup sub-budget value (O-6) | Propose from the forecast arithmetic (image volume × price + libraries); default **US$30** (A2's default) until the first real forecast; operator approves on the cast overview screen — through `approve_setup_budget` when the setup account's effective cap is 0, otherwise the §3 `amend_account_cap` step-4 raise (OC-2) |
| O-C4 | Nano Banana per-image price unknown (`UNVERIFIED`) | **Block, don't estimate:** live dispatch refused (fail-closed) **and** the forecast/gate read BLOCKED (price unverified) until the operator supplies the measured price; the fake path is unaffected (§3) — **one exception (OG-3/OG-14): the GD5 provisional rate-card quote (§2.2 CD10, built in C3), valid only for the pilot season's initial-batch `cast_v3.generate` jobs; a re-roll or generate-next stays refused until measured receipts replace it** |
| O-C5 | Lock-file ownership/placement for cross-system interop | Keep **ARISA's inode** as the one canonical lock (pinned in `provider_qualifications`, §5); Drama binds the same path read-only; ARISA-side adoption is coordinated with the ARISA owner (prerequisite for live jobs, outside C's offline acceptance) |
| O-C6 | Extras: pick one of 2–4 looks, or keep a look pool? | **Decided:** generate 2–4, **pick one** look per role as its reference (master §4.4.1 lists extras looks as required human picks). **"Discarded at lock" defined:** losing candidates stay as `reference_versions` rows (excluded from lock membership); nothing is deleted or unregistered |
| O-C7 | Fairness numbers (batch size / hold time / retry) | Defaults 8 images or 120 s per hold — **the seconds setting limits further submissions, not total hold duration; the hold spans submit-through-final-poll (PC5-2)** — `retry_after` 20 s (mirrors ARISA); config-owned, re-measured by P0 (master §10.4) |
| O-C8 | Should the C7 trust-boundary note be Codex-critiqued before code? | **Yes — C7 is pre-critique, note first** (§13; definitive, in C7's definition of done) |

## 16. Requirement trace

| R-ID | Where |
|---|---|
| R-4.1 | §3 (packages by tier), §5 (castkit face lock), §9 (expression set inspection) |
| R-4.2 | §6 (plan, timed changes, resolver wiring — the R-4.2 gap closed for V3) |
| R-4.3 | §6 `AppearanceStateV3` |
| R-4.4 | §6 props; §3 pick items |
| R-4.5 | §6 locations + coverage |
| R-4.6 | §7 (as superseded by D2 refined/revised-again: Botnoi manual neutral, not ElevenLabs Voice Design) |
| R-4.7 | §3 `EXTRAS_LOOK` (recurring roles already promoted by B §4.2) |
| R-4.8 | §4, §12 (votes, re-roll, lock; SFW-picks behaviour) |
| R-4.9 | §8 |
| R-4.10 | §5 (Q8: `gemini-nano-banana-2.1` = "Nano Banana Pro"; shared quota + one process) |
| R-4.11 | §4, §12 |
| R-12.1 | §1.9, §8 (R-12.1 fix; C-T13e) |
| R-12.2 | §6 (records + pre-render validation; QA-after is D's) |
| R-12.3 | §3 `EXTRAS_LOOK` items (the extras pool) |
| R-12.4 | §9 (provenance), §7 (rights), §9 SFX terms |
| R-12.5 | §8 season-2 import (C9b) |
| R-12.9 | §9 output inspection + B's originality checks upstream |
| R-12.7 | A-owned (budget steps); **C consumes** `step_04` (§1.7) — no C-owned row |

**Findings resolved here:** V3C-6 (§8), V3C-8 (§4), V3C-10 (§6), V3C-19 (§5), V3C-20 (§9, C8 note),
V3C-33 (§9), V3R-1 (§7), V3R-2 (§7), V3R-9 (§9 SFX qualification), V3R-11 (§7), N7 (§7/§8 — C supplies
the neutral binding D consumes), N13 (§7), N16 (§9), N23 (§4), N30 (§1.10, §6), O-6 (§3, O-C3), O-9
(§9), O-10/O-11 (§7).

## 17. Risks and limits (B §15 convention; master §18)

| Risk | Limit / mitigation | Owner |
|---|---|---|
| Lock starvation / ARISA contention on the shared Vertex process | fairness bounds (≤8 ops or ≤120 s per hold — they stop new submissions, never release protection around unfinished work), `retry_after` 20 s, Drama-local recovery admission after death/ambiguous submission (§5, OC-C2), waits visible through `track_waits`; P0 re-measures | Operator (pacing) |
| ARISA-side lock adoption is a prerequisite for live images | offline acceptance simulates the competitor (C-T5/C-T6); live dispatch stays disabled until adoption + qualification | Operator / ARISA owner |
| An ARISA deploy replaces the lock file (inode swap) silently breaking mutual exclusion | inode pinned in `provider_qualifications`; `fstat` on every acquisition; typed BLOCKED on mismatch; **the canonical inode is not replaced while generators may run, and the mount topology must expose replacement to acquisition checks — parent-directory bind, file-only ineligible (§5, PC-7/PC5-2); the deployment topology is a qualification check run by the live-enable checklist, and C-T6 exercises replacement offline in a temp parent (OC-10)** | C3 builder |
| Botnoi catalogue drift (API fields/shape change) | the pilot loads the captured 2026-11-11 snapshot (fixture-tested against the verified header); `last_verified` flags; the operator-CSV path is independent; the live refresh is a post-pilot card (OC-C4) | C6 builder |
| Tag vocalisation leakage into Pika output | pilot observation (master §4.4.4 8); tags are options only; tag-free fallback is one decision | F (observation), C (sheet options) |
| Hostile upload bytes (the phase's only untrusted surface) | quarantine prefix in the object store, isolated ffmpeg decode, bounded limits, C-T10 | C7 builder |
| `OPERATOR_ATTESTED` legal exposure (no licence document) | basis stored verbatim (no territory text inside the string) + `territories = TH` as a separate field (OC-O1); the attestation is the operator's, never implied by machine checks | Operator |
| Quarantine retention (untrusted bytes accumulate) | quarantine objects retained until `SUPERSEDED`/`REJECTED` + a bounded cleanup window (C7 note pins the number) | C7 builder |
| Human-check burden while detectors are unqualified (O-2: likeness, OCR, branding, vocal leakage) | recorded human checks batched at the picks/CAST review; no detector plumbing before detectors exist | Operator |
| Forecast built on `UNVERIFIED` throughput/price | panel labels "estimated"; unknown price blocks the gate rather than estimating (O-C4); the GD5 provisional quote unblocks only the pilot initial batch (OG-3, §2.2 CD10) | Operator (supplies measured price) |

Master-level risks and their owners: master §18 (Joey licence, quota terms, throughput SLO).

## 18. Alternatives rejected (B §16 convention; one per major design choice)

| Choice | Rejected alternative | Why rejected |
|---|---|---|
| Reuse `identity_locks` + `identity_lock_assets` for CAST LOCK | A new cast-lock table family | master §4.4.5 mandates the identity-lock readers; a second lock family would fork Gate 2 authority and D's consumers |
| `flock` on the shared inode | A Postgres advisory lock for cross-system mutual exclusion | ARISA already flocks this inode (FM §8); an advisory lock needs ARISA-side adoption to be mutual at all — two mechanisms, one winner: the existing one |
| Append-only `cast_pick_votes` (latest vote = selection) | A mutable selection column on the item | master §4.4.1: "a pick records a vote only"; a selection column loses history and races concurrent operators |
| Derived acceptance = bulk-appended session-marked votes | A second acceptance state machine | one mechanism, two policies (§4); a second machine would drift from the vote/projection rules |
| Zip bulk import beside single upload | Single-file upload only | ~one neutral clip per speaker across a 20–30 episode season; per-file uploads are operator-hostile (master §4.4.4 4 mandates the zip path) |
| Adopt-if-present at insert (only episodes created inside a `CAST_LOCKED` scope — the A4 path, OC-8) + stamp-at-lock (every other episode) | Auto-adopt every episode at insert | episodes at STORY LOCK exist before any lock (verbatim auto-adopt raises `IdentityLockRequired` on every creation, `service.py:294–299`); the split keeps both paths honest (§1.9) |
| New `v3_cast_documents` table | Extending B's `v3_story_documents` | cast documents are C-guarded with a different `contract_type` allowlist; B's store is story-scoped and B-owned (mirrors B's own O-B6 rejection) |
| Computed dependency closure over `cast_pick_items` | A persisted `cast_dependency_edges` table (v0.1's `C-3`) | both edge kinds derive from `parent_pick_id` + `pick_kind`; a second persisted graph only drifts (MAJ-6) |
| Three queue lanes (`image`, `voice_intake`, `media`) | Four lanes (music and SFX separate) | each library is ~1 job/season with the same admission profile; separate lanes are CHECK/worker sprawl (N42) |

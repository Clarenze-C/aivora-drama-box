# Phase F spec — release: metadata, Gate 2, teaser, calendar, slots, amendment integration (v0.5)

Status: **v0.5**, 18 Nov 2026, GLM. Opus review applied (`opus-review-phase-F.md`) with the
operator's 18 Nov rulings; no further Codex round (round budget). CUT/OPERATOR rulings
(`DECISIONS.md`, "Opus spec reviews", 18 Nov): OF-14 (a) no `release` lane; OF-15 (a) corrective
posts deferred after the pilot; OF-16 (a) extension flow → post-pilot F11 (V3-AT-31); OF-17 (a)
keep `rebind_release_slot` with OF-8's mechanism. Prior: v0.4 (13 Nov) — Codex round-2 recritique
applied per `phase-f-recritique-rulings.md` (PF5-1..7, all 7 ACCEPTED; verdict REWORK — 9/17
CLOSED, 8 PARTIAL); v0.3 — round-1 critique per `phase-f-critique-rulings.md` (PF-1..17, all
ACCEPTED; PF-9 = first option); v0.2 — Goldfish rulings per `phase-f-goldfish-rulings.md` (all
ACCEPTED).

**Finding map (ID → section changed):** OF-1 → §7.1, §7.1.2, §7.3, §7.4, F-T4 · OF-2 → §7.6 (new),
§1.13, §7.1, §7.1.2, F-T2/F-T9/F-T10 · OF-3 → §2 (F-4), §2.2 FD7, §5, F-T6 · OF-4 → §1.13,
§7.1 (check 7), §8.1, F-T9 · OF-5 → §1.4, §2, §8.1, §8.5, F-T9 · OF-6 → §2.2 FD3, §5, §13 (F1) ·
OF-7 → §6.2, F-T7 · OF-8 → §8.2 · OF-9 → §0, §5, §13, §15 O-F1, §16, F-T6 · OF-10 → header
Conventions, §1.15 · OF-11 → §6.2, §11, F-T2 · OF-12 → §10 · OF-13 → §14, F-T4, F-T8 ·
OF-14 → §1.14, §2 (F-8 dropped), §2.2 (FD2 dropped), §10, §13 (F1), Conventions, F-T1 ·
OF-15 → §1.13, §2 (F-7 dropped), §8.2, §8.3, §11, §12, §13 (F7, Deferred), §17, F-T9 ·
OF-16 → §0, §1.6, §2, §6.1, §6.2, §7.1, §8.4, §8.5, §11, §12, §13 (F8, Deferred), §16, F-T10 ·
OF-17 → §8.2 (kept; OF-8's mechanism added).

Binding inputs:
`SPEC-v3.md` v0.4.6 (§4.8–4.10, §9, §12.6, §15.1–15.2; V3C-26 — SPEC §4.3; O-8/N35 — SPEC
§9.2 + §19.1; N11 — SPEC §9.2; O-3/O-6/O-7 — SPEC §19.1), `DECISIONS.md`
(Q6, line 61), `phase-A-spec.md` v0.3, `phase-B-spec.md` v0.4, `phase-A0-spec.md` v0.4,
`phase-C-spec.md`, `f-factmap.md` (cited as **FM §n**; spot-checked — every FM fact relied on
below was verified in code unless marked `UNVERIFIED`; v0.2 corrects the one v0.1 claim that
broke this promise, §1.4).

Conventions: `S/` = `microdrama/src/microdrama/`, `M/` = `microdrama/migrations/` (at `7d580fc`
the tail is 0034 and A3 takes 0035; F numbers follow the last accepted A–E migration at F1 time —
OF-10). New migrations are symbolic `F-1…`; real numbers are allocated in the F1 note from the
migration tail (the highest applied number at F1 time — a lookup against the migrations directory,
not an interpretation). **Applied migration bytes are never edited.** Three id namespaces, never
interchangeable: build packages **F1…F10** (plus post-pilot F11 — "Deferred after the pilot",
§13), migrations **F-1…F-6**, acceptance tests **F-T1…F-T14**; prose says "package F2" where a
package is meant.

## 0. Scope

**Problem.** A V3 season ends step 7 with approved episodes and nowhere to go: today's publisher
pins dates into `platform_posts` at schedule time and has no calendar, no season teaser, no Gate-2
prefill, no thumbnail pick and no amendment-safe reschedule (FM §11). Phase F closes that gap — it
carries a locked season from "episodes approved" to "published on schedule, in Thai, on three
destinations, with EN/ZH captions where the operator has ruled them in" without touching V1/V2
publishing semantics.

**Phase F builds tabs 8–10 plus Launch, and the release half of the state model:**

1. **Step 8 (SPEC §4.8):** per-slot metadata drafts (prefill → edit → seal) and thumbnail
   candidates (2–3 variants, operator pick) — V3-AT-11, R-8.1, R-8.3.
2. **Step 9 (SPEC §4.9):** Gate 2 for V3 episodes through phase A's decision transaction —
   prefilled drafts, the thumbnail pick, caption tracks, later-episode slot binding — R-9.1.
3. **Step 10 (SPEC §4.10):** the season teaser contract, `TEASER_FINAL`, the `PROMO_CUT` slot at
   premiere − 3 days, and teaser-gates-premiere — R-10.1, R-10.2, V3-AT-12.
4. **SPEC §9.1–9.3:** the versioned release calendar, LAUNCH authority, stable slot identities
   per destination, release admission, predecessor dependencies, HELD/MISSED/PARTIAL handling,
   reschedule + the N11 corrective post (SPEC §9.2 — deferred after the pilot, §8.3/OF-15) —
   V3-AT-29.
5. **SPEC §12.6 / V3C-26:** the release-side amendment fences (the amendment-vs-job-vs-publication
   triad, §8.5) and the carry-forward/equivalence rule — V3-AT-30, R-3.7. The extension flow
   itself (decision screen, calendar continuation, viewership windows — V3-AT-31, R-3.7's
   extension half) is **deferred after the pilot** to package F11 (OF-16, operator 18 Nov — §13
   "Deferred after the pilot").
6. **SPEC §9.4 (MA11):** throughput measurement, buffer counters, Costs/status surfaces, bot
   alerts.
7. **R-8.2 delivery:** EN/ZH caption-track delivery per destination, per the operator's O-8
   decision (§1.9; ruled 14 Nov — §15 O-F1).

**Not in F:** caption translation and cue alignment (B's packs carry EN/ZH line text; E's edit
binds tracks to the TH cue timing — V3-AT-10 is E's); the image adapter, cross-system lock and
output inspection (C's — F only calls them); live platform qualification (T032 → G/live);
analytics ingestion (existing W11); the EDL (edit-decision-list) export tooling the teaser cut
assembles from (E's — the deterministic assembly seam itself already exists, `S/editing/`, §5).

## 1. Binding decisions

1. **V1/V2 never change** (B §1.1 / C §1.1 rule). V3 release code lives in new modules
   `S/release_v3/`. Today's publishing machinery is **reused, not forked — through
   version-selected adapters** (PF-1): F supplies the V3 adapters for **scheduling, command
   construction, submit, poll/reconcile, recovery and release views**, and **registers distinct V3
   submit/poll/reconcile job types with A's work scope (PF5-1)** — the routed V3 lifecycle is
   complete: W13 discovers admitted V3 posts needing poll, reconciliation or authorized retry
   independently of its admission window (§7.1), and **W09 remains legacy-only**. V3 transitions use
   `episode_tracks`; legacy episode state remains pinned (`PLANNED` — A §1). Shared transport
   and persistence primitives are reused beneath those adapters — `metadata_versions`,
   `platform_posts`, `approval_events`, `approved_slot_metadata`, `release_approval_manifests`
   and the publishing service's submit/reconcile cores stay the one implementation (FM §1–§2,
   §5) — and V1/V2 behavior remains unchanged. This is forced, not stylistic: A1 §7 guards
   `schedule_release`, `_validate_and_begin`, submit, completion, recovery
   (`retry_held_slot`/`cancel_slot`) and the metadata loaders with `WORKFLOW_MISMATCH`, and
   filters V3 rows out of W09's selection — the unchanged legacy paths can never execute for
   V3. F adds V3 rows and V3-only guards **beside** the V1/V2 rules; no historical row is
   rewritten, and no historical dated approval is reinterpreted against any calendar
   (SPEC §9.2 item 7).
2. **Release authority is two-part.** Content authority = a Gate 2 (or `TEASER_FINAL`) approval
   that is *effective* (A §7.2 `effective_approval` — not superseded) and hash-matches the current
   package. Calendar authority = the LAUNCH decision and the calendar revision it bound.
   **Dispatch requires both** (SPEC §9.2 item 5); the check lives in one place, **release
   admission** (§7) — one name for that transaction everywhere in this document.
3. **The calendar is a versioned document, not slot columns.** `ReleaseCalendarV3` (a record of
   the F-1 store) holds the premiere date, the daily 19:00 Asia/Bangkok cadence, the teaser
   instant (premiere − 3 days, 19:00), the episode→date map for every episode number in scope,
   and a monotone revision. It is **proposed before step 7 editing** (release track →
   `CALENDAR_PROPOSED`). A change of any instant is a **new calendar revision** —
   `reschedule_calendar`, the propose→confirm operator flow of §8.1 in which **Confirm is Apply**;
   a revision is never edited in place (row-level dates follow §1.4). Nothing in
   `platform_posts` is date-authoritative for V3 (§1.4).
4. **V3 `platform_posts` rows are created at release admission**, with the date resolved from the
   identity's effective calendar revision (the current revision or its carried-forward
   equivalent — §8.4) — not at Gate 2 and not at LAUNCH. Grounds (verified; corrects v0.1 —
   CON-M1): the immutability trigger pins **identity columns only** (`M/0005:77-80`);
   `scheduled_utc`/`local_time`/`iana_zone` are ordinary updatable columns, date-pinned in V1/V2
   by service-layer convention at `schedule_release` time. The slot-identity columns carry a hard
   UNIQUE (`M/0005:32-78`; FM §4), so a **second row for the same identity can never be created**.
   Creating the row when both authorities already hold means no V3 row is ever re-created — and
   **reschedule updates the date columns in place** on V3 rows still locked in SCHEDULED **or
   HELD with no begun operation** (operation/linkage evidence, §7.4 — OF-5)
   (identity columns byte-identical; published rows immutable; rows past `provider_ops.begin`
   settle per §8.5 — CON-B1). The V1/V2 triggers and conventions stay untouched. **V3 defines
   content obligations separately from resolved calendar instants** (PF-5): `ReleasePackage`'s
   dated plans are hashed at Gate 2 (`release.py:280,335-355`), so "fill the instant at
   admission" cannot modify the approved package without breaking its immutable hash. The V3
   release-scope shape therefore pins the **obligation** (slot identity, kind, asset, deps,
   disclosures, caption tracks) in the hashed plan and resolves the **instant** outside it: the
   V3 command builder resolves the schedule from the current authorized calendar binding and
   checks it against the post projection (§2.2 FD6; §7.1.1). Legacy dated packages and hashes
   retain their existing interpretation. (Alternatives: §18.)
5. **LAUNCH is a season gate through A's decision transaction** (A §2.6), binding: the exact
   calendar revision hash, the slot-identity map (§6), and the current approval hashes of **the
   first five consecutive episodes and the teaser** (SPEC §9.2 item 3). It is **refused while
   fewer than 5 episodes have current Gate 2 approvals** (O-7 — SPEC §19.1; V3-AT-12) or while
   the teaser approval is missing/stale. Reject LAUNCH leaves the release track at
   `CALENDAR_PROPOSED` without launch authority; the planning track is untouched (A §2.2).
6. **Gate 2 records content authority independently of allocation; allocation binds everything
   already approved** (PF-12, correcting v0.2's two-writer split; N21 — SPEC §4.9). **Before
   allocation, content authority remains discoverable through the decided activation, approval
   and package (PF5-5)** — no identity row exists yet and none is written: pre-allocation
   authority lives on the decision side (the activation-bound approval event + package hash).
   **Allocation resolves and binds every effective in-scope approval** — the teaser and *all*
   episodes holding current Gate 2 approvals, not only the first five (episodes 6+ approved
   before LAUNCH bind at LAUNCH; their later renewals re-bind). **After allocation, approval
   handlers refresh existing identity bindings** (`bound_approval_event_id`) — later-episode
   first approvals, **renewed approvals for episodes 1–5, and teaser replacements** — without
   rerunning LAUNCH. One record shape; the writers are the decision handlers themselves (Gate 2,
   `TEASER_FINAL`; the extension approval writer is deferred with the extension flow to F11 —
   §13 "Deferred after the pilot", OF-16), with LAUNCH as the bulk initial writer at allocation.
7. **A draft is not an approval.** Metadata drafts and thumbnail picks exist **before** the Gate 2
   activation opens; they carry no release authority of any kind. The sealed manifest equals the
   edited drafts at the moment of Gate 2 APPROVE (V3-AT-11), through the existing manifest path
   (FM §2: `release_approval_manifests`, `md_gate2_manifest_binding`).
8. **Thumbnail pick = phase C's picks engine, extended** (C §4; §2.2 FD1): generation produces
   2–3 candidates; **a vote appends a `cast_pick_votes` row; starts no work**; Approve is refused
   with a typed reason while no candidate is picked (or while the pick is stale, §3.3). The
   picked candidate becomes the cover triple (`id/version/sha256`) the existing V2 binding
   already requires (FM §1).
9. **O-8 RULED by the operator, 14 Nov 2026** (binding; the recorded recommendation adopted verbatim):
   **YouTube = EN/ZH caption tracks, uploaded post-publish via `upload_captions`; TikTok/Facebook =
   Thai-only** (no EN/ZH delivery there); **per-destination config flip allowed once T032 platform
   qualification proves caption-file support**; no burned-in per-language video variants. Recorded per
   destination in `CaptionRouteV3` (§2; written by `record_caption_route`, §12) and enforced at release
   admission (§7.1 item 5). **F5 is UNBLOCKED** and implements the YouTube delivery surface now; the
   TikTok/Facebook legs stay unbuilt until the T032 flip (PF-15): a delivery job/continuation binds the
   **exact E-produced tracks**, uploads them through the destination's qualified surface, reconciles
   upload outcomes, and verifies the required languages; a required-caption failure **holds release
   qualification** (typed blocker) and exposes retry/reconcile. Ordinary publication verification
   (`visibility`/`disclosures`) is unchanged — caption delivery is a separate, route-gated workflow,
   never a second submit.
10. **HELD / MISSED / PARTIAL are derived, per-destination episode-release states** (SPEC §2.2
    cites N43), computed from operation/linkage evidence (`provider_ops`), `platform_posts` rows,
    `publication_admissions` and the calendar — never stored side state (AR-4; §7.4 names its
    provenance; PF5-6). The stored per-slot
    states stay today's enum (`M/0005:51-52`, verified: no PARTIAL/MISSED — FM §5). Definitions
    in §7.4.
11. **A post is never duplicated.** The existing invariants carry over unchanged: unique external
    id per platform+account (`M/0005:76`), idempotent `client_token = hash(dedupe_key,
    package_hash)` (FM §5), reconcile adopts-by-external-id first and **re-arms only a
    proven-absent publish slot** (FM §5, `S/publishing/service.py:947-980`). F adds no second
    dedupe mechanism.
12. **Reschedule is calendar authority, not an amendment.** It changes dates, not content: it
    appends a new calendar revision (§1.3), rebuilds **date-bearing content** (CTA/recap copy
    that names dates, SPEC §4.7:460-461; teaser instants), **updates the date columns in place**
    on un-submitted V3 `platform_posts` rows (§1.4), **re-binds every moved slot identity —
    never-admitted and admitted-pre-begin alike — to the new revision, atomically with their date
    projections and replacement commands** (§8.1 — PF5-3), and **fences or replaces obsolete queued commands
    atomically** — checking operation history/linkage, not post state alone (§7.1.2 — PF-6). It
    never touches published media, never supersedes a
    content approval by itself, and shares the Confirm-with-impact-hash shape of A §7.3. Content
    that must materially change still goes through Gate 2 (renewed approval, SPEC §9.2 item 6).
13. **Amendments fence publication at release admission and at the submit barrier.** Release
    admission re-validates, in one transaction and in the §7.6 sequence (LOCK-ORDER v1.3): the
    content fence (the effective approval's activation-bound `content_revision` vs the scope's
    current — §7.1 item 1,
    never `approval_events.expected_revision` — PF-2), the effective
    approval, the manifest↔current-metadata equality (FM §2 live binding), **and** the calendar
    revision. (§7.1 enumerates the seven admission checks authoritatively; this item states the
    principle.) **Admission and submit are separate fenced transactions (PF5-3):** admission
    commits before the worker submits, so an amendment landing between them is caught by the
    submit adapter's before-begin revalidation under the §7.6 sequence (LOCK-ORDER v1.3) — final
    validation compares
    the command's revision and instant with the authorized calendar binding under locks held
    through `provider_ops.begin` (§7.1.2) — and past-begin attempts retain their recorded request
    and reconcile. A submission already past
    `provider_ops.begin` when an amendment applies is handled by A §7.3 invalidation + the
    existing reconcile; if it published, it stays published (immutable), its approval is
    superseded so **changed artifacts cannot follow it**, and the pilot's only remedy is the
    existing metadata policy edits (the N11 corrective post is deferred after the pilot — §8.3,
    OF-15).
14. **No new job system, no new dedupe, no second state machine** (SPEC §10.0). F's jobs are jobs
    + provider operations; F's states are projections; F's jobs run on the existing lanes through
    A's four-point checklist (A §4; C §1.12 pattern). **F adds no lane** (OF-14, operator ruling
    18 Nov): submit/poll/reconcile/`deliver_captions` run on the existing `publication` lane;
    `teaser_cut` and `rebuild_dated` on `production` — thumbnails ride C's `image` lane; the
    metadata prefill rides A0's LLM runtime on the
    existing `production` queue, B's LLM lane (B §7.2 — "the existing `PRODUCTION` queue";
    verified).
15. **Budgets:** per-episode paid work (episode thumbnail variants) meters to the episode's
    EPISODE account; the teaser's key art meters to the **season-setup sub-budget** (SPEC §12.3
    puts the teaser there; A §5.1's SEASON account is aggregate-only — it takes no reservations —
    so season-level reservations must charge the setup sub-budget, which does reserve — CON-M7).
    Step keys are A2's settled ones (`S/budget/ledger.py:86-87` — OF-10): episode thumbnails
    charge `step_08` (production step, EPISODE account); teaser key art charges `step_10`
    (setup step, `SEASON_SETUP`). The metadata prefill is an unmetered `llm.subscription` call
    (A0 §5.1) —
    quota-admitted, never billed. Unknown price ⇒ refused (C §1.7 rule).
16. **Per-destination text limits come from the capability record.** `CapabilityLimits` gains
    nullable `max_title_chars` and `max_hashtags` fields (contract bump, package F1 — §2.2 FD4;
    today the class carries neither, `S/contracts/release.py:469-475`, verified, and YouTube's
    100-character title limit exists only in an EvidenceRef note — CON-M13). The **effective
    cap** for a slot = min(capability limit, contract cap) — title ≤ min(cap, 200), hashtags ≤
    min(cap, 30) (`S/contracts/release.py:362-374`) — which resolves the 200-vs-100 conflict for
    the prefill lint (§3.1): a null capability field means "no platform limit pinned" and the
    contract cap governs.

## 2. Records (contract package, guardian-owned bump; symbolic migrations `F-1…`)

Documents live in one new append-only, versioned, hash-sealed store **`v3_release_documents`**
(F-1), mirroring B's `StoryV3Store` / C's `CastV3Store` (C §2): PK `(contract_type, record_id,
version)`, one `current` row, hash re-verified on read, `contract_type` allowlist CHECK,
`record_id = uuid5(RELEASE_V3_NS, "<type>:<season_id>[:<key>]")`. `v2_contract_documents`,
`v3_story_documents`, `v3_cast_documents` are not touched.

| Migration | Object | Decisive columns / rules |
|---|---|---|
| `F-1` | **`v3_release_documents`** | the release document store above; guarded |
| `F-2` | **`metadata_drafts`** + **`metadata_draft_versions`** (committed — CON-M15; the `metadata_versions` reuse option is dropped as non-viable: its `platform_post_id` is NOT NULL, `M/0005:85`, and drafts exist pre-post) | `metadata_drafts`: `season_id`, `target_kind` (`EPISODE` \| `TEASER`), `episode_id` **nullable** (NULL iff `TEASER` — the teaser key shape, CON-N9), `slot_key` (destination-scoped: platform + locale + `release_slot` name), `state` (`PREFILLING`/`DRAFT`/`SEALED`/`SUPERSEDED`; a projection — §2.1), `draft jsonb` (typed `MetadataDraftV3`: TH title/caption/description/hashtags/CTA + optional EN/ZH fields + the deterministic disclosure text ref), `prefill_job_id`, `calendar_revision` (the revision the CTA/date text was resolved against), `sealed_manifest_hash` nullable, `sealed_at`; `UNIQUE NULLS NOT DISTINCT (season_id, target_kind, episode_id, slot_key)`. `metadata_draft_versions`: `draft_id`, `version`, `draft jsonb`, `editor_session`, `created_at` (append-only); guarded |
| `F-3` | **C picks-engine extension — no new tables** (CON-M6; §2.2 FD1) | `cast_pick_items.pick_kind` gains `THUMBNAIL` (item key `thumb:ep:<episode_number>` / `thumb:teaser`; `selection_mode HUMAN_PICK`); candidates are the generated variant **assets**; `cast_pick_votes.candidate_kind` gains `ASSET`. **Each candidate persists, per candidate (PF-14):** the exact asset id/version/sha256, the **source pack/cast/content bindings it was generated from**, and its `inspection_ref` (C §9 output-inspection evidence). Voting semantics are C §4's unchanged — **voting only selects**: a vote can never make a stale candidate current (a candidate generated from an obsolete pack/cast binding stays stale until regenerated and re-selected — §3.3). **Consumer scope:** THUMBNAIL items exist only for release picks (explicit consumer scope); they never enter CAST LOCK membership (C §8) or cast forecasts (C §3) — the C-side register entry carries that exclusion |
| `F-4` | **`release_slot_identities`** + **`episodes.release_carrier`** (OF-3) | `release_slot_identities`: `season_id`, `episode_number` (**the real episode number** — the teaser carrier's own number, 9000 per §5's carrier pinning; **the logical-0 key is dropped** — OF-3; carrier rows never legacy-writable), `platform`, `locale`, `account_ref`, `release_slot` name, `dedupe_key` (computed exactly as `ReleaseSlotKey.canonical_hash`, `S/contracts/release.py:74-76`, verified), `calendar_revision_allocated`, `bound_approval_event_id` nullable, `bound_calendar_revision` nullable, `platform_post_id` nullable (**set once, at release admission; never cleared** — reschedule updates the row's date columns in place, §1.4, so the pointer never moves); `UNIQUE (season_id, episode_number, platform, locale, account_ref, release_slot)`; `dedupe_key UNIQUE`; guarded, no-delete. `episodes.release_carrier text NULL CHECK (release_carrier IN ('TEASER','CORRECTIVE'))` plus the guarded trigger of §5's carrier pinning |
| `F-5` | **`publication_admissions`** (append-only) | one row per release-admission decision: `slot_identity_id`, `calendar_revision`, `content_revision`, `approval_event_id`, `manifest_hash`, `admitted_at`, `outcome` (`CREATED_POST`/`REFUSED` + typed reason); the audit trail behind §7 and V3-AT-30 |
| `F-6` | **`release_throughput_observations`** | `season_id`, `interval_start_utc`/`interval_end_utc` (**explicit closed, non-overlapping interval** — PF-17; default the 24 h ending at each 19:05 Asia/Bangkok trigger; `UNIQUE (season_id, interval_start_utc)` makes writes idempotent and late ticks a backfill), `approved_episodes` (episodes whose **first** Gate 2 APPROVE fell inside the interval — CON-M29), `released_episodes` (episodes reaching all-required-destinations verified inside the interval), `buffer_days` (§6.3), `cost_to_date`; written by the throughput schedule (§9); append-only. **Rolling aggregates (sustained 7-day rate, catch-up) are derived on read from complete intervals only, never stored** (AR-4 — CON-N3) |

**Dropped in v0.5:** `F-7` (`corrective_posts`) — deferred after the pilot with the whole N11
corrective-post flow (OF-15, operator 18 Nov; §8.3, §13 "Deferred after the pilot"); `F-8` (the
`release` lane) — dropped, F adds no lane (OF-14, operator 18 Nov; §1.14). The symbolic migration
range is therefore **F-1…F-6**.

### 2.1 `metadata_drafts` unpacked (CON-N12)

- **Schema:** one live row per (season, target, slot); every edit appends a
  `metadata_draft_versions` row; the row's `draft` jsonb is the latest version's payload.
- **Projection:** `state` is computed from the prefill job, the version chain and the seal ref —
  never authoritative; readers re-derive it the way C §4 derives pick state.
- **UNIQUE:** one live draft per (season, target, slot); `NULLS NOT DISTINCT` keys the teaser
  (NULL episode) cleanly beside episodes.
- **SUPERSEDED:** an older sealed draft replaced by a newer version (re-prefill, an edit past
  seal, or an amendment) — only the newest version is ever `DRAFT`/`SEALED`; the marker keeps
  history legible, it grants no authority.

### 2.2 F contract crossings (the C-B1 pattern, C §2.2 / B §2.4)

Every F identifier crossing an A/B/C-enforced contract, checked against that contract's enforced
vocabulary **before the F1 note is accepted**:

| # | Delta | Contract touched | Mechanism |
|---|---|---|---|
| FD1 | Thumbnail picks: `pick_kind` gains `THUMBNAIL`; `cast_pick_votes.candidate_kind` gains `ASSET`; items carry `inspection_ref` + **per-candidate source pack/cast/content bindings and exact asset/version/hash (PF-14 — candidate-level freshness, C §4/PC-3's selected-candidate rule)**; C's CAST LOCK membership and cast-forecast queries **exclude** THUMBNAIL items | C's `cast_pick_items`/`cast_pick_votes` CHECKs, C §2.1's "`candidate_kind` is `REFERENCE_VERSION \| CATALOG_ENTRY` only", C §8's membership completeness and C §3's forecast queries | **requested as a C-side register entry** — this row is the note; phase C's owner adds it to C's crossing register (this job does not edit phase-C-spec.md). Item keys, per-candidate persistence and consumer scope: `F-3` above |
| FD3 | `TEASER_FINAL`/`LAUNCH` already exist (A1: `S/contracts/enums.py:189-190`, M/0029, M/0030); F adds no gate values. F's only gate-side delta is the `md_gate2_manifest_binding` V3 branch for `TEASER_FINAL` APPROVE (§5, OF-3) | A's decision-transaction gate vocabulary; the `md_gate2_manifest_binding` trigger (M/0021) | V3 trigger branch in F's guarded range; V1/V2 gate events and bindings unchanged (F-T11) |
| FD4 | `CapabilityLimits` gains nullable `max_title_chars` / `max_hashtags` (§1.16) | the release contracts (`S/contracts/release.py:469-475` — neither exists today, verified) | contracts bump in package F1; capability records pin per destination |
| FD5 | **Gate-2 Revise typed targeting as a compatible extension of A's Gate 2 feedback contract (PF-9, ruling = first option).** A's contract is retained unchanged: EPISODE_FINAL REVISE carries timecoded feedback and season notes stay prohibited (A §2; A1 §4 — identical in both versions). `RevisionTargetKind` gains `METADATA`/`THUMBNAIL`; the V3 REVISE command carries timecoded feedback **plus** a typed target payload routing "regen noted units only" (§4) | A1's `RevisionTargetKind` (C's CD3 grew it for `PICK`), A1 §4's feedback validators and the 0030 deferred notes trigger (episode Gate 2 never writes `season_revision_notes`) | F-owned migration mirroring B's D2 / C's CD3, **registered as an explicit compatible extension**: feedback validation untouched; the typed target is additive and refused where A's contract would be violated. V1/V2 unchanged. Test: real JSON/HTML feedback submission + typed target commits in one transaction (F-T5) |
| FD6 | **V3 release-scope obligations vs resolved calendar instants (PF-5).** The V3 slot-plan shape separates the hashed content obligation (slot identity, kind, asset, dependencies, disclosures, caption tracks) from the resolved calendar instant; the V3 command builder resolves the schedule from the current authorized calendar binding and checks it against the post projection (§1.4, §7.1.1) | the release contracts' dated plans + package/scope hashes (`S/contracts/release.py:280,335-355`; `publication_command_for_post` reads `plan.schedule` — `S/publishing/commands.py:154`) | contracts bump in package F1 (the V3 scope shape omits the mutable instant from the hashed obligation); the V3 command-construction adapter (§1.1) supplies the resolved instant. **Legacy dated packages and hashes retain their existing interpretation**; V1/V2 unchanged |
| FD7 | **The carrier as an explicit V3 contract crossing (PF-3).** Registered components: **(a)+(b) carrier pinning and season-decision→carrier binding — the pinned design text is §5's (a)+(b), applied verbatim there (OF-3)**: `episodes.release_carrier` + guarded trigger (⇔ `episode_number >= 9000`, v3-only), teaser carrier = 9000 (one per season), correctives 9001+, no `episode_tracks` row and no EPISODE account, exclusion from every V3 episode enumeration, the real `episode_number` stored (logical-0 dropped), and the binding through the `md_gate2_manifest_binding` V3 branch with no new table; (c) manifest resolution; (d) catalog policy; (e) corrective-post authority — **deferred after the pilot with the corrective flow (OF-15)** | `episodes.episode_number >= 1` CHECK (`M/0002:62`); `ReleasePackage.episode_number` PositiveInt (`S/contracts/release.py:271`); A1's season-gate command (no `episode_id` on `TEASER_FINAL`) vs the manifest/live loaders requiring approval entity = carrier episode (`M/0021:61-62`; `S/publishing/metadata.py:177-180`); live submit's current-membership-catalog check (`S/publishing/service.py:502-513`) | F-owned guarded migration + version-aware validation in F's range (package F5): the `release_carrier` column + guarded trigger (§5's pinned text) and the V3 branch of the SQL trigger and loaders — **the legacy branch remains unchanged (PF5-2)**; carrier rows are admitted **only** through the V3 carrier adapter, which preserves the V1/V2 constraints (a legacy attempt at carrier numbering still fails its CHECKs); the carrier's catalog policy is its own (never membership-episode semantics); the corrective-carrier binding moves with (e) to the post-pilot package. **F-T6 exercises the real typed and SQL paths** (§5) |

**Standing rule (C-B1 for F):** any further F identifier that crosses an A/B/C enforced contract
(enum, CHECK, trigger, validator) is added to this register and checked before the F1 note is
accepted.

**Documents in `v3_release_documents`:**

| Record | Key | Content |
|---|---|---|
| `ReleaseCalendarV3` | `calendar` (versions = revisions) | premiere date; cadence (daily 19:00 Asia/Bangkok); teaser instant; the episode→air-instant map for **every** episode number in the current scope (base season; extension ranges append via new revisions — §8.4); `extension_mode` (`CONTINUED`/`RESUMED`) **required on any revision carrying an extension range; base-season revisions omit it**; **carry-forward/equivalence: a revision that leaves an identity's obligation and air instant byte-unchanged carries that identity's authority forward (§8.4 — PF-8)**; `calendar_hash` over all of the above |
| `SeasonTeaserPlanV3` | `teaser-plan` | `carrier_episode_id` (§5), source episodes (approved-only refs), the spoiler limit (from B's beat/reveal vocabulary — the plan names the latest reveal it may show), duration target 30–60 s, the release obligation (PROMO_CUT at premiere − 3 days per destination), own copy + thumbnail refs |
| `LaunchBindingV3` | `launch:<release-track revision at approval>` (the `season_tracks.revision` of the release track — CON-N28) | the calendar revision + `calendar_hash`, the slot-identity set allocated, the approval hashes bound (episodes 1–5 + teaser), the LAUNCH approval event ref |
| `CaptionRouteV3` | `caption-route:<platform>` | the O-8 outcome per destination: route (`CAPTION_FILES` \| `TH_ONLY`), the deciding operator decision ref, the flip audit (each flip = a new version) — the storage home behind §1.9/§7.1 item 5 (CON-M14) |
| `EpisodeCloseoutV3` | `closeout:<episode_number>` | the episode, the typed reason, the decision event ref, the successor-override note (§12 `close_out_episode`) |
| `RescheduleImpactV3` | `reschedule:<old>:<new>` | the proposed revision pair, per-slot effects (to-dispatch: date change; dispatched-not-published: in-place date update if still SCHEDULED **or HELD with no begun operation (§7.4 — OF-5)**, else "will land on the old date" — §8.5; published: untouched), the rebuilt date-bearing content list, the inaccurate-published-CTA list (displayed for hand correction — the corrective post is deferred after the pilot, OF-15), the unpublished identities requiring re-approval (`requires_reapproval` — §7.1 check 7, OF-4), `impact_sha256` |

`ExtensionDecisionV3` (extension decision record) is **not** an F document in v0.5: the extension
flow is deferred after the pilot to package F11 (OF-16), which will add the record type to the
store allowlist — §13 "Deferred after the pilot".

**Reused unchanged:** `metadata_versions` + `ApprovedMetadataPolicy` (post-approval edits,
`S/publishing/metadata.py:29-37,78-140`, FM §1), `platform_posts` + the publishing service,
`approval_events` (+ A's V3 gate columns), `approved_slot_metadata` / `release_approval_manifests`
/ `md_gate2_manifest_binding` (M/0021 — verified objects), `performance_snapshots`, the
outbox + bot (A §8), the schedule registry (A6b).

## 3. Step 8: metadata and thumbnail drafts (V3-AT-11; R-8.1, R-8.3)

### 3.1 Drafts

- **One draft per destination slot** (`metadata_drafts` row per (episode, slot_key)), in TH, with
  EN/ZH fields where the destination supports them (§1.9). Fields: title and hashtags bounded by
  the **effective cap** = min(capability limit, contract cap) — title ≤ min(`max_title_chars`,
  200), hashtags ≤ min(`max_hashtags`, 30) (§1.16), caption and description (≤5000), CTA,
  AI-disclosure text. Grounded in B's episode pack; **no spoilers beyond the episode** (the
  prefill prompt takes the pack's own reveal boundary as input; deterministic lint refuses draft
  text that quotes lines from later episodes — sources list in the prompt contract).
- **The CTA is resolved from the calendar revision the draft records a dependency on** (SPEC
  §4.7:460-461): the next air time, a confirmed continuation, or the finale follow message — never
  an unapproved extension. `metadata_drafts.calendar_revision` is that dependency record (SPEC
  §9.2 item 1's "date-bearing content records its dependency on the revision"); a calendar bump
  marks dependent drafts stale (rebuilt in §8.2).
- **Prefill** is one `release_v3.prefill_metadata` job per episode (all slots in one job): an A0
  `LlmStep` call (A0 §5.1 — frozen call, resumable, quota-admitted, unmetered) plus deterministic
  assembly (disclosure text from the capability/disclosure config — **never LLM output**; hashtag
  truncation to the effective cap, §1.16; CTA from the calendar). One call per episode, all
  locales and slots in the result (§15 O-F9).
- **Edit surface** = tab 8: every field editable while the Gate 2 activation for the episode is
  open; edits append draft versions; nothing here starts paid work.

### 3.2 Thumbnails (R-8.3)

1. A `release_v3.make_thumbnails` job produces **2–3 key-art variants (default 3** — SPEC §4.8;
   the count is config so R-8.3's "2–3" and the job's default agree) through C's image adapter
   (Nano Banana seam, cross-system lock + fairness, metering, provenance — C §5) from **locked
   assets only** (the current cast-lock bindings). Episode scope meters to the EPISODE account;
   teaser scope to the season-setup sub-budget (§1.15).
2. The job composites the **Thai title locally** with the licensed font (O-3 — SPEC §19.1 —
   provenance record; no provider call), runs **output inspection** (C §9) on each variant, and
   registers the passing candidates as assets carrying, **per candidate (PF-14)**: the exact
   asset id/version/sha256, the source pack/cast/content bindings it was generated from, and the
   `inspection_ref` (§2.2 FD1, `F-3`). Failed inspection ⇒ the candidate is not registered (it
   exists as quarantined job evidence).
3. **Pick = one vote in C's engine** (`pick_kind THUMBNAIL`): **appends a vote; starts no work;
   voting only selects**. A vote on a candidate whose recorded source bindings are no longer
   current does **not** make that candidate current — stale candidates require **regeneration
   and a fresh selection** (re-roll + re-vote; §3.3). Approve at Gate 2 is refused with a typed
   list while the episode (or teaser) has no current pick, or while the pick's candidate is
   stale (§3.3).
4. The picked candidate becomes the cover triple + rights in the sealed `ApprovedSlotMetadata`
   (the existing required shape, `S/contracts/v2.py:857-860` — verified), re-checked at submit
   exactly as today (FM §1). Release picks carry an explicit consumer scope: THUMBNAIL items
   never enter CAST LOCK membership or cast forecasts (§2.2 FD1).

### 3.3 Staleness

A draft or thumbnail pick is **stale** when: the episode's `content_revision` moved (amendment,
Revise); the pack version it was generated from is no longer current; or (drafts) the instants
its CTA text names changed — the recorded `calendar_revision` no longer reflects the **effective
revision in force for that obligation** (the latest proposed revision before LAUNCH, the bound
revision after it — CON-M25), **evaluated under the carry-forward/equivalence rule (§8.4 —
PF-8)**: a revision that carries the draft's obligation and instants forward byte-unchanged does
*not* stale it, so an extension appending r2 never marks unchanged base drafts stale. For
picks, staleness is **candidate-level (PF-14)**: computed from the selected candidate's recorded
source pack/cast/content bindings vs their current versions — an asset generated from an
obsolete pack cannot be made current by re-voting. Staleness is computed from stored columns,
never a stored flag (C §4 pattern). A stale draft must be re-prefilled/edited; a stale pick must
be **regenerated and freshly selected** (re-roll + re-vote); **Gate 2 APPROVE refuses on any
stale dependent** (typed list) — the same refusal shape as C's lock (C §4; V3-AT-5 is C's test —
§16).

## 4. Step 9: Gate 2 in V3 (R-9.1)

(The gate invariant V3-AT-2 — no transition passes a gate without a human approval event bound to
the current hash — is A's, enforced by the decision transaction F rides; F claims no ownership of
it.)

- **The gate runs through phase A's decision transaction** (A §2.6): idempotency replay, scope
  locks, activation + binding hash + authoritative content revision comparison (stale page
  refused), conditions, the approval event, the handler callback, the idempotent response — one
  transaction, all-or-nothing.
- **What carries over from V2 exactly** (FM §2, verified): the manifest binding
  (`release_approval_manifests`, `md_gate2_manifest_binding` — only Gate 2 APPROVE binds a release
  manifest; manifest covers every current slot with exact (metadata_id, version, content_sha256));
  the human-session/CSRF rules (`actor_owner_id` + `actor_session_id`, `require_human_owner`);
  `gate2_blockers` emptiness (QA findings, per-asset hash + persisted-object verification, policy
  hash, no live pod leases — `S/review/gate_conditions.py:118-190`); the **caption-alignment
  guard** ("a current caption track is not aligned to actual audio", `M/0008:24-34`); live-approve
  requires the manifest, OFFLINE_MOCK exempt.
- **What changes for V3:** (a) the form is **prefilled from `metadata_drafts`** (V3-AT-11) — the
  sealed `ApprovedSlotMetadata` per slot is the edited draft, verbatim; (b) **the thumbnail pick
  is a blocker** (§3.2); (c) the handler records the **content binding** — content authority
  independent of allocation (§1.6): **pre-allocation approvals stay discoverable through the
  decided activation, approval and package until LAUNCH's allocation binds them; after
  allocation**, first approvals for later episodes, renewals for episodes
  1–5, and teaser replacements all refresh their (existing) identity bindings — plus the
  calendar-revision dependency of the sealed CTA; (d) recaps/CTA previews and costs join
  the existing page (SPEC §4.9); (e) **Revise retains A's Gate 2 feedback contract and adds
  typed targeting through an explicitly registered compatible extension (PF-9 — §2.2 FD5).**
  The V3 EPISODE_FINAL REVISE command carries **timecoded feedback** exactly as A §2 / A1 §4
  require (persisted to `feedback_events` in both versions; `season_revision_notes` is
  season-gate-only and never written by an episode Gate 2 — A1's deferred trigger enforces
  this), **plus** a typed target payload (`metadata` / `thumbnail`, targets
  `{kind, id}`): "regen noted units only" — targeting `metadata` re-prefills drafts, targeting
  `thumbnail` re-rolls candidates, targeting content routes to the owning phase's amendment
  path (A §2.2). The typed target is additive and validated against A's contract; V1/V2 Revise
  behavior is unchanged (CON-N2's intent preserved; the notes-based command of v0.2 is dropped
  as contradicting A).
- **V1/V2 history stays readable, not reinterpreted:** V3 Gate 2 writes V3 rows beside the
  existing ones; V1/V2 approval events, manifests and dated slots keep their exact semantics and
  readers (no V3 calendar is ever applied to them — §1.4). Compatibility test F-T11 pins this.
- The **episode-1 identity-lock hook never fires for V3** (C §1.8: CAST LOCK replaced it).

## 5. Step 10: teaser (V3-AT-12; R-10.1, R-10.2)

- **`SeasonTeaserPlanV3`** (a record of the F-1 store): multi-episode sources (approved episodes
  only — the plan refuses unapproved sources), the spoiler limit (the latest reveal it may show,
  expressed against B's beat/reveal vocabulary), 30–60 s, hook-led, its own copy + thumbnail (a
  draft set + candidates exactly like an episode's — §3, keyed `target_kind = TEASER`, §2), and
  the release obligation: one `PROMO_CUT` slot per destination at **premiere − 3 days, 19:00
  Asia/Bangkok** (§15 O-F3).
- **Carrier — season-scoped posts ride the ordinary path through a registered V3 contract
  crossing (CON-B2 option a, corrected by PF-3 — §2.2 FD7).** `platform_posts`
  is episode-scoped — `episode_id`, `release_package_id` and `approval_event_id` are all NOT NULL
  (`M/0005:36,45-46`) — so the teaser travels on a **synthetic carrier episode**: one carrier
  row per season for the teaser (`SeasonTeaserPlanV3.carrier_episode_id` records it), plus a
  **season-scoped teaser release package**: an ordinary `ReleasePackage` whose media is the
  teaser cut asset, whose `release_scope` is the per-destination `PROMO_CUT` slot plans, and
  whose caption tracks follow the O-8 route (§1.9). **v0.2's `episode_number = 0` is unpassable**
  — `episodes.episode_number >= 1` is enforced (`M/0002:62`) and `ReleasePackage.episode_number`
  is `PositiveInt` (`S/contracts/release.py:271`) — so the carrier is registered as an **explicit
  V3 contract crossing** whose components are (§2.2 FD7): **Carrier pinning (PF5-2).** A carrier
  is an `episodes` row with `release_carrier` set. F-4 adds `episodes.release_carrier text NULL
  CHECK (release_carrier IN ('TEASER','CORRECTIVE'))` plus a guarded trigger:
  `release_carrier IS NOT NULL` ⇔ `episode_number >= 9000`, permitted only for
  `seasons.workflow_version='v3'`. The teaser carrier is number 9000, one per season (partial
  UNIQUE `(season_id) WHERE release_carrier='TEASER'`); correctives are 9001+. Its
  `approved_scope_hash` = the teaser plan hash. Carriers have no `episode_tracks` row and no
  EPISODE account. Every V3 episode enumeration excludes them (`release_carrier IS NULL`): B's
  builder/extension numbering (refuses ≥ 9000), C/D/E work selection, §6.2, §6.3, §9.
  `release_slot_identities.episode_number` stores the real number; the logical-0 key is dropped.
  **Binding, with no new table:** the V3 branch of `md_gate2_manifest_binding` admits
  `TEASER_FINAL` APPROVE with a non-null `release_manifest_hash` by resolving
  `release_packages WHERE episode_id = (SELECT id FROM episodes WHERE season_id = NEW.entity_id
  AND release_carrier='TEASER') AND package_hash = NEW.package_hash`, then the existing manifest
  checks. The loaders (`S/publishing/metadata.py:177-180`) resolve a carrier post's approval as
  the season's effective `TEASER_FINAL` by the same lookup — the legacy branch remains unchanged
  (a V1/V2 row never sees a season-scoped approval);
  **(c) manifest resolution** — for `TEASER_FINAL` (already in A1's `GateType`), the
  `md_gate2_manifest_binding` trigger's V3 branch (above) admits the teaser's APPROVE in F's
  guarded range (V1/V2 bindings unchanged — F-T11), so the teaser seals a manifest exactly as an
  episode does and §7.1's checks read identically for the carrier; **(d) catalog policy** — the
  V3 command builder supplies the carrier's catalog policy (live submit's
  current-membership-catalog check, `S/publishing/service.py:502-513`, treats a carrier by its
  own policy, not as a membership episode); **(e) corrective-post authority — approval/manifest
  binding defined (PF5-2)** — N11 corrective
  posts use the same carrier pattern: each decision's own carrier (recorded in
  `corrective_posts.carrier_episode_id` — the deferred F-7 migration, owned by the post-pilot
  corrective package) carries its slot identities (fixed `corrective`
  release-slot name never collides) and binds the **corrective decision event as content
  authority plus the decision's posting instant**; its **required approval/manifest references
  are defined: the corrective decision event is the approval reference and the decision's sealed
  posted-content manifest is the manifest reference, both validated by the same V3
  trigger/loader branch as (b)**; its **catalog policy** follows the corrective route's own
  qualified capability (O-F5), never membership-episode semantics — no calendar obligation, no
  Gate 2 (§8.3). **(e) is deferred after the pilot with the whole corrective flow (OF-15,
  operator 18 Nov): carriers 9001+, the `corrective_posts` decision and its authority binding
  move to the post-pilot corrective package — §13 "Deferred after the pilot"; the `release_carrier`
  CHECK reserves the value, and the teaser carrier (9000) is unaffected.**
  **F-T6 exercises these real typed and SQL paths** — carrier creation through the guarded
  adapter, season-decision→carrier binding (approval entity season-scoped), manifest bind and
  catalog policy — not a parallel mock.
- **`TEASER_FINAL`** is a season-scoped gate through A's decision transaction (values from A §2.1;
  **entity = the season scope** — A1's season-gate command carries no `episode_id`; the
  persisted season-decision→carrier-package/manifest binding, validated by the V3 trigger/loader
  branch, carries the season approval onto the carrier — the approval entity itself is never
  re-scoped, §2.2 FD7(b) — PF5-2). It
  approves teaser *content*: the cut, its metadata drafts, its
  thumbnail pick. It binds nothing calendular — the teaser's slot identities and instant come from
  the calendar revision that LAUNCH binds.
- **The cut** is a `release_v3.teaser_cut` job: deterministic assembly from the source episodes'
  approved edit artifacts (E's EDL/export outputs) per the plan — **reusing the existing
  deterministic seam `S/editing/{edl,export,ffmpeg}.py`** (T015; CON-M12) — no new provider, no
  new budget line beyond the key art (§1.15). The spoiler limit is enforced by a deterministic
  check (cut segments must precede the limit's reveal point) — a violation blocks `TEASER_FINAL`
  with a typed blocker. **Loudness (E ED4):** `teaser_cut` measures the cut's integrated loudness
  with E's `ebur128`/`LoudnessReportV3` seam against E §5's per-artifact target; out of range ⇒
  typed `TEASER_FINAL` blocker.
- **The teaser gates the premiere per destination** (SPEC §9.3): episode 1's slot identity per
  destination declares `depends_on` the teaser's slot identity on the **same destination**
  (`depends_on` semantics = "dedupe_keys that must be PUBLISHED_VERIFIED first",
  `S/contracts/release.py:86-88`, verified; the check at submit is `S/publishing/service.py:654-668`,
  verified). The teaser itself has no predecessor.
- **Late or failed teaser ⇒ the premiere holds.** If the teaser instant passes without a verified
  teaser post on a destination, that destination's episode-1 release admission refuses
  (dependency not `PUBLISHED_VERIFIED`) and the episode shows **HELD (teaser)** in the derived
  state (§7.4). The bot alert offers exactly two recoveries, both operator-approved (SPEC §9.3):
  1. **Repair:** fix the teaser (re-cut job + `TEASER_FINAL` re-approval), then the premiere
     proceeds on the original dates — permitted only while the premiere instant has not passed
     **and the repair can still complete in time** (re-cut + re-approval + admission lead +
     verification must all fit before the premiere instant; the alert shows the latest safe
     start — CON-N4);
  2. **Reschedule:** §8.1 moves teaser + premiere (new revision; date-bearing content rebuilt;
     §8.2) — the path when the premiere instant already passed (the episode is then MISSED on
     that destination, §7.4, and the calendar must move).

## 6. Calendar, LAUNCH, slots (V3R-6 — SPEC §4.7/§4.9/§9.2; V3-AT-12)

### 6.1 Slot identities (SPEC §9.1)

- **Allocation:** LAUNCH allocates one `release_slot_identities` row per (episode number in the
  calendar revision × destination {YOUTUBE, TIKTOK, FACEBOOK} × locale th-TH × the season's
  account) with `slot_kind FULL_EPISODE` for episodes and `PROMO_CUT` for the teaser
  (`SlotKind` values exist, `S/contracts/enums.py:430-434` — verified). Identities are **stable**:
  they survive reschedules (only their `bound_calendar_revision` changes) and are never deleted.
  A later calendar revision may only **append** identities (extension episodes) or re-bind —
  never renumber. **Extension identities are allocated and bound by the extension approval
  handler** (§8.4) — deferred after the pilot with the extension flow to F11 (OF-16) — never by
  a re-run LAUNCH (CON-M2). Allocation enumerates story episodes only (`release_carrier IS
  NULL`, §5's carrier pinning).
- **Binding:** `bound_approval_event_id` + `bound_calendar_revision` are set by the decision
  handlers — LAUNCH's allocation **resolves and binds every effective in-scope approval** (the
  teaser and all episodes with current Gate 2 approvals, not only the first five;
  pre-allocation approvals stay discoverable through the decided activation, approval and
  package until allocation binds them — §1.6 — PF5-5); after LAUNCH, each
  effective Gate 2 / `TEASER_FINAL` / extension approval refreshes the **existing** bindings it
  affects (later episodes, initial-five renewals, teaser replacements — §1.6; the extension
  approval writer is deferred to F11 — OF-16). Release admission
  requires a current binding whose approval is effective and hash-matches.
- **Slot matrix per destination:** exactly one full-episode post, TH (SPEC §9.1); EN/ZH as caption
  tracks per the O-8 decision (§1.9, §15 O-F1); disclosures ≥1 with MD-015 mandatory (the existing
  plan validator, `S/contracts/release.py:93-101` — verified); capability pin from the
  destination's current capability record. **Instagram is excluded** (Q6 — DECISIONS.md:61).

### 6.2 LAUNCH

`LAUNCH` runs through A's decision transaction with conditions (all must hold, typed refusals):

1. a calendar revision is current and its premiere lies in the future;
2. **≥5 episodes have current Gate 2 approvals** (O-7 — SPEC §19.1; V3-AT-12) — the first five
   consecutive episodes by number;
3. the teaser has a current `TEASER_FINAL` approval;
4. the drafts/picks bound for episodes 1–5 + teaser are not stale (§3.3);
5. **invariant:** every destination in the slot matrix (§6.1) has a current capability record —
   no required destination lacks a pinned, non-stale record at LAUNCH. **Exception:** a record
   that exists but is unqualified for a specific route (e.g. Facebook AI disclosure until T032)
   does not refuse LAUNCH; it holds that destination's slots at release admission (§7.3).
   Rationale: excluding a destination from the matrix is a season decision (Q6), not a per-run
   one (CON-M27);
6. `forecast_gate_blockers(tx, season_id)` is empty (A2 §6, "raise the cap or cut scope"); typed
   refusal `FORECAST_OVER_CAP` (OF-11).

APPROVE writes the approval event + `LaunchBindingV3`, allocates identities, records the
bindings, and moves the release track `CALENDAR_PROPOSED → LAUNCH_APPROVED`. RELEASING begins at
the first verified publication (stored; writer below). **Stored track writers (A §3 — OF-7).**
`episode_tracks.release_state`: UNSCHEDULED→SCHEDULED in the episode's first admission
transaction; SCHEDULED→PUBLISHING in the first before-begin barrier transaction that reaches
`provider_ops.begin` for any of its identities; PUBLISHING→PUBLISHED_VERIFIED in the outcome
transaction (or `close_out_episode`) that makes the resolved predicate true.
`season_tracks.release_state`: LAUNCH_APPROVED→RELEASING in the outcome transaction that
verifies the season's first post; RELEASING→COMPLETE in the transaction that resolves the last
in-scope episode; COMPLETE→RELEASING only in `decide_extension` (the deferred extension flow,
F11 — "Deferred after the pilot", OF-16; if A1's edge map lacks this edge, F11 registers it as a
crossing). Each is a guarded transition, `revision+1`, idempotent on the target state.
**COMPLETE quantifies over identities, not post rows
(PF-11):** an in-scope episode is resolved when **every required allocated identity** for it —
including identities that have not yet admitted and therefore have no `platform_posts` row — is
verified or explicitly closed out (`close_out_episode`, §12 — CON-M16); the season is COMPLETE
when every in-scope episode is resolved. The V3 completion reader is the version-selected
release-view adapter (§1.1), because the legacy `_maybe_complete_episode` counts `platform_posts`
rows (`S/publishing/service.py:928-933`) and would complete an episode early when YouTube
verified before held TikTok/Facebook identities ever created rows. **Track advance happens
once:** the episode's release-dispatch advance is recorded at its **first destination
admission** and never replayed; subsequent destination admissions remain valid while the release
track is in the appropriate release states (`LAUNCH_APPROVED`/`RELEASING`) and can never replay
as a whole-episode completion.

### 6.3 Buffer

The buffer rule is enforced at LAUNCH (≥5 approved = first five) and monitored during RELEASING.
**Authoritative definition (cited by §9 and F-6; PF-17):** `buffer_days` = the number of
**consecutive, currently approved release obligations ahead of the next release instant** — the
run of episodes, in air order starting at the next unaired one, each holding a current
(content-effective, hash-matching) Gate 2 approval, counting until the first gap (an episode
beyond an unapproved or unresolved gap never counts, however long ago it was approved) — ÷ 1 per
day. **Destination constraints are shown:** for each counted episode the board displays any
per-destination admissibility constraint (capability/qualification holds), so "5 days of buffer,
Facebook-held on 2" is readable off the surface. **Alert below 2 days** (SPEC §9.4) — the
`w13b-throughput` schedule raises the bot alert (A §8); the operator decides (pace, parallelism,
start date).

## 7. Dispatch, dependencies, failures (V3-AT-29)

### 7.1 Release admission (one transaction, the §7.6 sequence (LOCK-ORDER v1.3))

A new schedule **`w13-release-admission`** (5 min; registered in A6b's registry — FM §6 lists
today's 14) discovers due slot identities **inside the permitted dispatch window** (air instant
in `(now, now + lead]`; the lead is config **`release_admission_lead_seconds`, default 600 s** —
CON-M28). **W13's discovery also extends past the admission window for admitted posts (PF5-1):**
it discovers admitted V3 posts needing **poll, reconciliation or authorized retry** — processing,
ambiguous (`NEEDS_RECONCILIATION`) and re-armed posts — independently of the dispatch window,
feeding the distinct V3 poll/reconcile jobs (§1.1, §10). **A past-air identity is never
dispatched by discovery (PF-13):** once `air + release_begin_grace_seconds`
passes without a verified post the destination state is MISSED (§7.4) and the only recoveries
are an approved reschedule supplying valid calendar authority (§8.1), the §5 teaser repair
inside its window, or closeout — a blocker clearing after the begin window closes does not
re-open dispatch, and queued jobs alone never authorize overdue publication. **The begin window
is enforced again before begin and on retry (PF5-6):** a queued command past
`air + release_begin_grace_seconds` is fenced at the before-begin barrier and never executes
late (§7.1.2); begun work
remains owned by reconciliation (§7.4). For each discovered
identity, under the season track lock:

1. **fence (PF-2):** resolve the effective approval's **decided activation** and compare its
   bound `content_revision` with the authoritative scope `content_revision`. **Never compare
   `approval_events.expected_revision` with the content fence** — that column is the *decision*
   revision, which A1 §4/§5 advances independently of the content fence, so the wrong comparator
   fails ordinary approvals without any content change (tested with decision ≠ content
   revisions — F-T4);
2. **content authority:** `effective_approval` for the episode's Gate 2 — or the carrier's
   `TEASER_FINAL` (§5) — and the package hash match;
3. **calendar authority:** the identity was bound by the **latest binding authority** — LAUNCH or
   a later-episode Gate 2 (an extension approval joins with the deferred extension flow, F11 —
   §8.4) — and its `bound_calendar_revision`
   equals the current revision **or a prior revision whose carry-forward leaves the identity's
   obligation and air instant byte-unchanged (§8.4 — PF-8)**; the air instant matches the
   identity's effective revision's map (CON-M2);
4. **live binding:** manifest ↔ current metadata equality (FM §2 — existing
   `validate_live_release_metadata` semantics, `S/contracts/v2.py:940-965` verified; OFFLINE_MOCK
   exempt);
5. **caption route:** the route recorded for the destination in `CaptionRouteV3` (§2) is
   available; a route that needs an unqualified capability holds instead (§7.3);
6. **dependencies:** predecessor + teaser dependencies verified on the **season-scoped identity
   graph** (§7.2 — PF-4), with approved swap/closeout dependency overrides applied;
7. **dated-content currency (OF-4):** re-run §3.1's deterministic CTA/date resolution for the
   sealed manifest's slots against the identity's effective calendar revision. Any byte
   difference from the sealed text ⇒ refuse `DATED_CONTENT_STALE` (HELD pre-air) until a
   metadata-delta Gate 2 re-approval (O-F10) is effective. That approval installs through the
   ordinary binding refresh for a never-admitted identity, or through `rebind_release_slot` for
   an admitted one.

All hold ⇒ **create the `platform_posts` row** (SCHEDULED, date from the identity's effective
calendar revision) through **`schedule_release_slot`** — the V3 scheduling adapter's per-slot
row creation (§7.1.1) — set `platform_post_id` on the identity, append
`publication_admissions (CREATED_POST)`, and enqueue the **distinct V3 submit job**
`release_v3.submit_slot` (§1.1, §10 — registered with A's work scope, PF5-1; the
version-selected submit path reusing the shared transport and
persistence primitives, with the §7.1.2 barriers). Any
refusal ⇒ `publication_admissions (REFUSED, reason)`; the derived state shows the typed cause.
**`w09` is not modified — it remains legacy-only (PF5-1)** — A1 §7's candidate filter keeps V3
rows (submit **and** poll candidates) out of its selection; V3
submits, polls and reconciles run through the distinct registered V3 jobs over the adapters,
never through W09.

#### 7.1.1 The row-creation invariants (one owner — CON-M4; PF-1)

`schedule_release` (`S/publishing/slots.py:116-222`, verified — FM §4) owns the most
invariant-dense insert in the system — and A1 §7 guards it with `WORKFLOW_MISMATCH` for V3 rows,
so release admission reaches its invariants through the **V3 scheduling adapter**: package F2
exposes **`schedule_release_slot`**, a per-slot variant that preserves, for the single identity:

- the episode (or carrier) row lock `FOR UPDATE`;
- the APPROVED-package + approval-event requirement;
- **season-scoped identity-graph validation** (§7.2 — PF-4) in place of package-local
  `validate_scope_dag` revalidation: same-season/same-destination checks + cycle detection over
  identity dedupe_keys, with decision overrides applied;
- the deterministic `platform_post_id(dedupe_key)` and `client_token = hash(dedupe_key,
  package_hash)`;
- the full slot-column set, `state = SCHEDULED`, the date columns from the **instant resolved by
  the command builder from the current authorized calendar binding** (§2.2 FD6 — PF-5; never a
  hashed plan instant), checked against the identity's effective revision map;
- the `platform_post.scheduled` outbox event;
- **the V3 track transition in the same transaction (PF-1):** the episode's release dispatch is
  recorded on `episode_tracks` (advancing once at first destination admission — §6.2); legacy
  episode state stays pinned at `PLANNED`; there is no `RELEASE_APPROVED → SCHEDULED` legacy
  transition for V3;
- replay idempotency; a different package ⇒ `Conflict` — **except through the guarded V3
  rebinding operation** (§8.2 — PF-7), the only path that installs renewed authority on an
  admitted identity.

V1/V2's `schedule_release` is untouched and remains the owner for whole-package expansion.

#### 7.1.2 Submit-time revalidation and barriers (PF-6)

Admission commits **before** the worker submits, so admission's lock cannot fence the later
submit transaction — a reschedule or amendment can land between them. Worse, the shared
`_validate_and_begin` commits an operation link while the post row stays SCHEDULED during the
external call (`S/publishing/service.py:568-595`), so locking a SCHEDULED row proves nothing
about pre-`begin` state. The V3 submit adapter therefore adds two barriers around the shared
3-phase submit:

- **Before `provider_ops.begin`:** the adapter revalidates, in one transaction and under the
  §7.6 sequence (LOCK-ORDER v1.3), **content authority** (effective approval + hash match),
  **calendar authority** —
  **final validation compares the command's calendar revision and resolved instant with the
  current authorized calendar binding under locks held through begin** (the resolved instant vs
  the post projection — §2.2 FD6 — PF5-3) — **the begin window** (re-enforced here and on
  retry — PF5-6): `provider_ops.begin` is permitted only while `now ∈ [air −
  release_admission_lead_seconds, air + release_begin_grace_seconds]` (config, default 900 s);
  outside it the command is fenced and never executes late. A destination that cannot schedule
  ahead (`_supports_schedule` false, `S/publishing/service.py:660`) is never submitted before
  `air`: on that `PolicyDenied` the V3 submit job **defers** (`RETRY_WAIT`, not-before = `air`)
  instead of failing, and begins inside the grace, **cancellation**, and **binding authority**
  (manifest/live binding where applicable).
  Any drift ⇒ the command is fenced, never submitted. **Admission and submit are separate fenced
  transactions (PF5-3)** — this barrier, not the admission transaction's lock, closes the gap
  between them.
- **After begin / before the response transaction:** the outcome transaction reconciles against
  **operation history/linkage** — a reschedule or amendment that landed between the barriers is
  detected from the recorded operations and the post settles per §8.5, never silently adopting a
  stale date. **Past-begin attempts retain their recorded request and reconcile (PF5-3).**

**Reschedule cooperates from its side (PF-6):** the apply transaction (§8.1) checks operation
history/linkage — **not post state alone** — and **fences or replaces obsolete queued commands
atomically**: queued V3 submit commands (`release_v3.submit_slot`) carrying a superseded
calendar revision are
cancelled and re-enqueued against the new revision inside the same transaction, so a queued
command can never submit a stale date. Past-`begin` work reconciles (§8.5).

### 7.2 Predecessor dependencies per destination — the season-scoped identity graph (SPEC §9.3; PF-4)

Episode N's identity per destination depends on episode N−1's identity on the same destination;
episode 1 depends on the teaser's identity on the same destination. **V3 validates a
season-scoped identity graph:** dependencies are edges between `release_slot_identities`
dedupe_keys within one season, with same-season and same-destination checks and cycle detection
over the whole graph — necessary because every predecessor edge crosses episode packages, which
the preserved package-local `validate_scope_dag` (`S/publishing/slots.py:60-68`) rejects, and
because the legacy submit checker searches verified dependencies only within the current
episode (`S/scheduling/service.py:583-585`). **Discovery (§7.1 item 6) and the submit-time
dependency check both use this graph.** **Approved swap and closeout decisions supply explicit
dependency overrides**, recorded with the decision and **consumed by both checks**: a closeout's
successors resolve past the closed identity (§12 `close_out_episode`); a swap's calendar
remap re-edges the affected dependents (§7.3, O-F4). V1/V2 retain package-local DAG validation
unchanged. The calendar's episode→date map normally makes predecessors air earlier; the
dependency still enforces order when reschedules compress dates. Successor holding is *derived*
(a slot identity whose dependency is HELD/MISSED waits — the `PolicyDenied` "this slot waits"
semantics carried through the V3 submit adapter, `S/publishing/service.py:663-668` verified —
plus the admission-time check).

### 7.3 HELD, and the near-air-time options (SPEC §9.3)

- **Destination blockers** (capability stale/unavailable, unsupported disclosure, mock metadata on
  live routes) keep today's `HeldSlot` semantics: **the publish slot HELDs, the episode does not
  fail** (`S/publishing/service.py:101-102`, verified); the V3 **recovery adapter** (§1.1 — PF-1;
  the legacy `retry_held_slot` is guarded against V3 rows by A1 §7) re-checks the destination
  and returns HELD→SCHEDULED only when the checks now pass (`service.py:1060-1068` semantics,
  reused beneath the adapter) **and the begin window is re-checked on retry (PF5-6)** — a
  retry past `air + release_begin_grace_seconds` never re-arms dispatch (the identity is MISSED,
  §7.4; recovery is §7.1's approved paths). T032 qualifying a held capability flips the capability record;
  the V3 retry then clears against it — no change to the legacy path.
- **A rejected or unready episode near its air time** (release admission due within the lead
  window — `release_admission_lead_seconds` — with no current Gate 2, an open Revise, or stale
  dependents): the derived episode state goes **HELD**, successors (same destination) hold, and
  the bot alert offers three operator-approved options (SPEC §9.3): **repair**
  (Revise/amendment path, then re-admission), **swap** (a later approved episode takes this date
  via a calendar revision that remaps episode→date — numbers immutable, §15 O-F4 — **with the
  swap decision's dependency overrides recorded and consumed by both checks, §7.2**), **push**
  (`propose_reschedule`/`confirm_reschedule` for the affected tail — §8.1). No option is
  automatic.

### 7.4 Derived episode-release states (SPEC §2.2 cites N43; AR-4 — phase-A-spec's architecture-rule appendix: side states are derived, never stored)

Computed from operation/linkage evidence (`provider_ops`), `platform_posts` rows,
`publication_admissions` and the calendar (CON-N25) — never stored side state.

**Per-destination states, with precedence (PF-13, PF5-6):** evaluation is exclusive per
destination and **derives unresolved external effects from operation/linkage evidence, never row
state alone** — a post row with **no begun operation** (never-begun SCHEDULED/HELD; existing
reconciliation refuses exactly those states, `S/publishing/service.py:953`) is not an unresolved
external effect: past `air + release_begin_grace_seconds` it is **MISSED**; a row with a
**begun operation**
(SUBMITTED/PROCESSING/NEEDS_RECONCILIATION — operation linkage exists) claims the identity as
HELD pre-air or **UNVERIFIED-PAST-AIR** past air, owned by reconciliation; an identity past
`air + release_begin_grace_seconds` with a refusal and no post is
MISSED, never HELD; before the air instant, a refusal is HELD. **The begin window is
re-enforced before begin and on retry (§7.1/§7.1.2 — PF5-6), so a queued command never executes
past `air + release_begin_grace_seconds`; begun work remains owned by reconciliation.**

| State | Meaning |
|---|---|
| `HELD` | **pre-air:** release admission refused, or the publish slot HELD, with a typed blocker (capability, dependency, teaser, authority) — recoverable held work; retry/repair paths apply |
| `MISSED` | past `air + release_begin_grace_seconds` with no verified post **and no begun operation** — never-begun SCHEDULED/HELD rows included: row state alone is not operation evidence (PF5-6) — terminal for that obligation: recovery is an **approved reschedule** (new calendar authority, §8.1), the §5 teaser repair inside its window, or closeout; discovery never re-dispatches it (§7.1), **queued jobs alone do not authorize overdue publication**, and the before-begin/retry window check fences any queued command outside its begin window (§7.1.2 — PF5-6; CON-N22's no-queued-jobs clause is necessary, not sufficient) |
| `UNVERIFIED-PAST-AIR` | a post exists **with a begun operation** and is past its air instant but not yet verified (RETRY_WAIT / NEEDS_RECONCILIATION / poll pending) — display only; reconcile owns it (CON-N11); the **unresolved external effect** state, distinguished from never-begun rows by operation/linkage evidence (PF5-6), distinct from recoverable HELD work |

**Cross-destination aggregate:**

| State | Meaning |
|---|---|
| `PARTIAL` | ≥1 destination verified, ≥1 required destination not verified (retry/reconcile per destination; SPEC §9.3) |

The season/episode tracks keep the stored coarse states (A §3); these are display + bot
projections, defined once here because SPEC §2.2 cites N43, which is not defined in
REQUIREMENTS/DECISIONS (grep verified — §15 O-F8 flags the anchor).

### 7.5 Never duplicated; proven absence re-arms

Carried over verbatim from today (FM §5, verified): unique external id per platform+account;
idempotent client token per (slot, package); 3-phase crash-safe submit with
`PUBLISH_DEADLINE_MS`/`MAX_SUBMIT_ATTEMPTS`; ambiguous ⇒ `NEEDS_RECONCILIATION`; reconcile adopts
a found post by external id, or **re-arms only a proven-absent publish slot** (same token,
capped). F adds no new path — V3 posts reach poll/reconcile/authorized-retry execution through
the distinct registered V3 jobs and W13's extended discovery (§7.1 — PF5-1); the 30-episode
simulation (F-T8) exercises all of them.

### 7.6 Lock order (OF-2)

All F transactions follow `LOCK-ORDER.md` v1.3 (ranks cited, not restated). F's tables
(`v3_release_documents`, `release_slot_identities`, `metadata_drafts`/`_versions`,
`publication_admissions`; `corrective_posts` joins this list with the deferred corrective
package — OF-15) are **guarded by the owning season's L27** (LO-3).
They are written or locked only while the transaction holds that `season_tracks` row: FOR UPDATE
for writers, FOR SHARE for the before-begin barrier. The orchestrator records this as LOCK-ORDER
v1.4 §3 rows before the F1 note is accepted. **Admission:** #2a FOR UPDATE → #3
`episode_tracks` FOR UPDATE (LO-C2 season-constrained) → #4 `episodes` FOR UPDATE → identity
FOR UPDATE → `platform_posts` INSERT (LO-6) → #5 job INSERT (the enqueue fence SHARE is
re-entrant). **Before-begin barrier:** A3 `fence(tx, scope, expected_content_revision)` (#2a
SHARE → #3 SHARE) → #4 episode → `platform_posts` FOR UPDATE → `provider_ops.begin` (#6a →
#6c, PN8), in **one** transaction, so the season SHARE is held through begin. **Submit/poll/
reconcile outcome:** #2a → #3 → #4 episode → post → #6c (episode before post, K2). **Reschedule
apply, LAUNCH allocation, rebind:** #1 → #2a FOR UPDATE → #3 for each affected episode (id asc)
→ #4 episodes (id asc) → identities → `platform_posts` (id asc) → #5 jobs (`cancel_in`, id
asc). Operation linkage is read without locks under the season FOR UPDATE, which the barrier's
SHARE serialises against. Only thumbnail generation takes 6b/7 locks, through C's metered path.

## 8. Reschedule, corrective post, amendment, extension (V3C-26 — SPEC §4.3; V3-AT-30/31) — the
corrective post (§8.3) and the extension flow (§8.4) are deferred after the pilot (OF-15/OF-16)

### 8.1 Reschedule (SPEC §9.2 item 6)

`propose_reschedule` builds `RescheduleImpactV3` (typed effects per slot identity: to-dispatch ⇒
date change; dispatched-not-published ⇒ in-place date update if still SCHEDULED **or HELD with
no begun operation (operation/linkage evidence, §7.4 — OF-5)**, else "will land
on the old date" (§8.5); published ⇒ untouched; the date-bearing content to rebuild; the
**inaccurate published CTAs** — published posts whose CTA text names an instant the change moves,
found by re-resolving each published CTA against the new revision). **Confirm requires** the
human session, CSRF, and the shown `impact_sha256` + scope revision, both revalidated in the
apply transaction (A §7.3 shape). **Confirm is Apply** (one transaction):

1. append the new calendar revision;
2. **fence or replace obsolete queued commands atomically (PF-6):** checking operation
   history/linkage — not post state alone — cancel every queued V3 submit command
   (`release_v3.submit_slot`) whose calendar revision is superseded and re-enqueue it against
   the new revision, inside this
   transaction, so no queued command can submit a stale date;
3. **update the date columns in place** (`scheduled_utc`, `local_time`, `iana_zone`) on every V3
   `platform_posts` row the transaction can lock in SCHEDULED **or HELD with no begun
   operation** (operation/linkage evidence, §7.4) — identity columns (slot identity,
   package, approval, asset, `client_token`) byte-identical (§1.4); rows past
   `provider_ops.begin` are left to settle and surface on the impact screen (§8.5);
4. **atomically update the calendar bindings of every moved identity — never-admitted
   (`platform_post_id IS NULL`) and admitted-pre-begin alike — together with their date
   projections (step 3) and replacement commands (step 2) (PF5-3):** without this, an
   already-approved later episode could never admit after one reschedule (CON-M2), and a moved
   admitted identity would keep a revision no longer equivalent to its instant — the post
   projection and `bound_calendar_revision` never diverge; final submit-side validation compares
   the command's revision and resolved instant with this authority under locks held through
   begin (§7.1.2 — PF5-3); identities whose obligation and instant the revision leaves
   byte-unchanged are simply **carried forward** by the equivalence rule (§8.4);
5. mark dependent drafts stale where the instants their CTA text names actually changed (§3.3 —
   carry-forward revisions stale nothing), and record on `RescheduleImpactV3` every unpublished
   identity check 7 will refuse (`requires_reapproval`), so the screen shows the re-approvals
   the reschedule creates.

**Published media is immutable** — no row, asset or platform object is touched. There is no
cancel and no re-create anywhere on this path (CON-B1).

### 8.2 Rebuilding date-bearing content; the guarded rebinding operation

**The amendment dependency closure is registered, not ad hoc (PF-10).** Job fences quarantine
stale executions; they do not discover already-current dependent artifacts. F therefore
**registers its dependency edges and rebuild handlers with A4** (the `DependencyProvider`
registry, A §7.3): episode content → dependent release artifacts — teaser plan sources,
successor recaps, captions, **date-bearing CTA media from step 7**, metadata drafts, thumbnail
picks/candidates, sealed metadata, approvals, and unpublished submissions — each edge recording
the **exact source versions and approval/identity bindings** it depends on. The coordinator's
**Impact and Apply traverse that closure**; `release_v3.rebuild_dated` is the registered handler
for date-bearing text rebuild (deterministic from the new revision; no LLM; the thumbnail
composite re-runs only if the art itself embeds a date — operator choice at proposal, default:
key art carries no dates). **E-owned recap/CTA media and caption rebuilds require E's pinned
rebuild contract — a declared dependency (§13):** those edges are registered but marked BLOCKED
until E pins the contract; BLOCKED is reported, never forced. Unchanged published artifacts are
excluded from the closure.

**Renewed content authority installs through the guarded V3 rebinding operation (PF-7).** For a
sealed but unaired episode the default renewed-approval path is a **metadata-delta
Gate 2 re-approval** (a scoped, low-cost re-approval of the metadata-only delta; the amendment
coordinator's metadata rebuild branch, SPEC §12.6 item 6, drives it): `metadata_versions` policy
edits require an existing `platform_posts` row (`M/0005:85`) and the live-binding equality
refuses any drift from the sealed manifest (FM §1/§2), so nothing else can rebind pre-publication
(CON-M3). But a renewed approval cannot mutate the admitted row — `release_package_id`,
`approval_event_id`, media and `client_token` are trigger-immutable once written
(`M/0005:77-80`) — so F **registers a guarded V3 SQL rebinding exception preserving legacy
immutability (PF5-4)** — the trigger keeps its behavior for every write except the V3 rebinding
operation's guarded path; V1/V2 and all other V3 writes stay fully immutability-guarded — and
the re-approval is **installed by `rebind_release_slot` (§12)**:

- **preconditions, all proven before any mutation:** the identity is unpublished —
  operation history/linkage proves **no external effect**: **either no `provider_ops.begin` for
  its post row (or no post row yet), or definitive reconciled absence — reconcile proved the old
  execution produced no external post — with the old execution fenced (PF5-4)**; any
  **unresolved begun work is reconciled first** (settled per §8.5); the renewed approval is
  **effective and hash-matches the renewed package — an effective episode re-approval (the
  metadata-delta Gate 2 default above) or a renewed `TEASER_FINAL` for teaser replacement
  (PF5-4)**;
- **effect:** **one atomic transaction replaces authority/media, current metadata and queued
  commands (PF5-4)** — the admitted row's package/approval/media references rebind to the
  renewed authority, current metadata moves to the renewed sealed manifest, queued V3 submit
  commands for the identity are replaced against the renewed authority, and the `client_token`
  re-derives from the renewed package hash with **token/operation linkage specified** (the
  re-derived token links to the renewed package; operation history records the old→new request
  linkage) — through the V3 adapter's guarded write path under the registered SQL exception,
  while **preserving immutable old requests, history and attempt caps** (prior admissions and
  submissions stay in `publication_admissions`/operation history as the audit trail; caps never
  reset);
- **invariants:** **published media remains immutable — a published identity can never rebind**
  (its pilot remedy stays the existing metadata policy edits; the corrective post is deferred
  after the pilot — §8.3, OF-15);
  a **date-only UPDATE remains valid where content authority is unchanged** (§1.4) — rebinding
  is only for renewed *content* authority.

**Mechanism (OF-8, kept per the operator's OF-17 (a) ruling):** F's guarded migration replaces
the `platform_posts` identity-immutability trigger (M/0005:77-80) with
`md_platform_posts_immutable_v3()`. It keeps today's check byte-for-byte, except that for rows of
`workflow_version='v3'` seasons it permits UPDATE of exactly `release_package_id`,
`approval_event_id`, the media refs and `client_token`, and only when
`current_setting('md.v3_rebind', true) = OLD.id::text`. `rebind_release_slot` alone sets that
value (`set_config(..., true)`, transaction-local) after proving its preconditions. F-T11 pins
V1/V2 refusal; F-T9 pins that a V3 write without the setting is refused.

### 8.3 Corrective community post (N11 — SPEC §9.2) — deferred after the pilot (OF-15)

**Operator ruling 18 Nov (OF-15 (a)):** the corrective post is deferred until after the first
pilot. The reschedule screen still lists the inaccurate published CTAs (from §8.1 — SPEC §9.2
item 6), and **the operator corrects a published CTA by hand**. The `corrective_posts` decision
(F-7), its carrier/binding/catalog authority (§2.2 FD7(e)), carriers 9001+, the
`decide_corrective_post` command and their tests move to the post-pilot corrective package —
§13 "Deferred after the pilot". The deferral is recorded in SPEC-v3 §15. The v0.4 design of the
flow (decision event as content authority, sealed posted-content manifest as manifest reference,
same V3 trigger/loader branch as the teaser binding, corrective-route catalog policy, no calendar
obligation, no Gate 2, nothing auto-posts) is preserved in git history for that package.

### 8.4 Extension (V3C-26 — SPEC §4.3; V3-AT-31) — flow deferred after the pilot (OF-16)

**Operator ruling 18 Nov (OF-16 (a)):** the season-extension flow — the decision screen, the
`CONTINUED`/`RESUMED` calendar modes, `ExtensionDecisionV3`, the `decide_extension` command,
extension-identity allocation/dispatch/completion and V3-AT-31 — moves to post-pilot package
**F11** (§13 "Deferred after the pilot"; the pilot never extends a season — G §7.0 makes
extension an operator decision). **What stays in F:** the carry-forward/equivalence rule below
(reschedule depends on it) and the §8.5 amendment fences (V3-AT-30). The v0.4 extension design
(B `create_extension` seam, viewership windows from `performance_snapshots`, changed-cast fences,
extension-identity binding by the extension approval handler) is preserved in git history for
F11; B's §8/§9 extension seam is untouched by the deferral.

- **Carry-forward/equivalence (PF-8 — stays in F):** an appending revision **preserves authority
  for unchanged existing obligations** — every identity whose obligation and air instant the
  new revision leaves byte-unchanged keeps its binding and stays admissible (recorded per
  revision on `ReleaseCalendarV3`, §2); admission compares against the identity's effective
  revision (§7.1 item 3), and drafts/picks carried forward unchanged do not go stale (§3.3).
  Without this rule, appending calendar r2 while base identities hold r1 would stop every base
  episode from admitting. New obligations that a revision *does* add (post-pilot: extension
  ranges) take their authority from the decision that appends them (CON-M2: LAUNCH is never
  re-run), and their **new Gate 2 approvals supply content authority**.
- **During release or after completion (deferred to F11):** from `RELEASING` or `COMPLETE`;
  existing approvals, published hashes and authority remain intact; the COMPLETE→RELEASING
  release-track edge is `decide_extension`'s (F11 — §6.2's stored writers).

### 8.5 Amendment vs job vs publication (V3-AT-30)

| Race | Fence |
|---|---|
| Amendment vs F's jobs (prefill, thumbnails, teaser cut, rebuild) | `expected_content_revision` at enqueue, admission, and before every canonical mutation under the track SHARE lock (A §7.1); stale results quarantined (`stale_artifacts`); charges stand — the enqueueing handler's accounting, no refund path added. **F's edges and rebuild handlers are registered with A4; Impact and Apply traverse the registered closure** (§8.2 — PF-10), so dependent artifacts are *discovered*, not just fenced |
| Amendment vs release admission | admission holds the same locks in the same order and revalidates the fence inside its transaction — an amendment cannot interleave (A §6/A §7.1) |
| Amendment vs in-flight submit | A §7.3 invalidates queued publication submissions; past-`begin` submissions reconcile; if published: immutable, approval superseded ⇒ changed artifacts refused at any later admission; remedies = metadata policy edits / N11 |
| Reschedule vs in-flight submit | the apply transaction **fences or replaces obsolete queued commands atomically**, checking operation history/linkage — not post state alone (§7.1.2, §8.1 step 2 — PF-6); it updates in place only rows it can lock in SCHEDULED **or HELD with no begun operation** (operation/linkage evidence, §7.4 — OF-5); a row past `begin` is left to settle and shows on the impact screen as "dispatched — will land on the old date" (typed, operator-visible); the submit adapter's before-begin barrier revalidates calendar authority so a stale command never reaches `provider_ops.begin` |
| Extension vs publication | the extension flow is deferred after the pilot (F11 — OF-16); the fence it will rely on is already in force for any appending revision (reschedule today, extension post-pilot): a revision append never rewrites the bound calendar revision of an unchanged obligation — in-flight releases keep their authority; **unchanged existing obligations carry forward (§8.4 — PF-8)**; new identities only bind after the appending decision's own approvals |

## 9. Throughput (MA11; SPEC §9.4)

- **Measured over explicit closed, non-overlapping intervals (PF-17; F-6):** each observation
  covers the closed interval ending at its trigger — schedule `w13b-throughput` at 19:05
  Asia/Bangkok, a **calendar-triggered** schedule (A6b adds calendar triggers — A §A6b row),
  **ordered after the 19:00 release instant** (CON-N31), writes the row for the interval
  `[previous trigger, this trigger)` (default 24 h). Intervals never overlap and never move, so
  an approval that lands after a snapshot is counted in the *next* interval — never omitted
  permanently. **Writes are idempotent per (season, interval)** and a missed tick **backfills**
  on the next run from the append-only sources (`approval_events`, posts/verifications, A2
  ledger); catch-up/backfill never rewrites a closed row's inputs. Measured per interval:
  `approved_episodes` (episodes whose **first** Gate 2 APPROVE fell inside the interval —
  CON-M29; re-approvals never count), released episodes (all required
  destinations verified), `buffer_days` (§6.3), season cost to date from A's accounts (A2).
  **Rolling aggregates — sustained 7-day rate, catch-up (2-episode days over the last 2 days) —
  are derived on read from complete intervals only, never stored** (CON-N3).
- **SLO surface:** the Launch tab shows sustained rate vs **≥1.25 approved episodes/day**,
  catch-up vs **≥2/day for 2 consecutive days**, buffer vs **≥3 days (alert below 2 days)** — bot
  alerts on breach; the operator decides (SPEC §9.4). The **Costs page** (A2's) gains the
  release-phase cost line; the status page shows the same numbers. LIVE acceptance (SPEC §16.3,
  G) reads F-6 — F's obligation is the offline counter + surfaces (V3-AT-29 covers the
  simulation; the live measurement is G's).

## 10. Jobs, schedules, fence, waits

| Job | Queue/lane | Provider | Metering |
|---|---|---|---|
| `release_v3.prefill_metadata` | the existing `production` queue (B §7.2 — verified, CON-N1) | A0 gateway (`llm.subscription`) | unmetered, quota-admitted, `LlmStep` |
| `release_v3.make_thumbnails` | C's `image` lane | Nano Banana seam (C §5) | episode scope: EPISODE account, `step_08`; teaser scope: season-setup sub-budget, `step_10` (§1.15 — CON-M7) |
| `release_v3.teaser_cut` | `production` (OF-14 — no `release` lane) | none (deterministic assembly of approved artifacts, reusing `S/editing/{edl,export,ffmpeg}.py` — §5) | none |
| `release_v3.rebuild_dated` | `production` (OF-14) | none | none |
| `release_v3.submit_slot` / `release_v3.poll_slot` / `release_v3.reconcile_slot` — **the distinct V3 submit/poll/reconcile jobs, registered with A's work scope (PF5-1)**; discovered by W13's admission-window and admitted-post discovery (§7.1) | `publication` (OF-14) | the shared submit/poll/reconcile cores beneath the version-selected adapters (§1.1) — never W09 | none |
| `release_v3.deliver_captions` | `publication` (OF-14) | destination caption surface (e.g. YouTube `upload_captions` — FM §9) | none — **YouTube leg active per the O-8 ruling (§1.9, ruled 14 Nov); TT/FB legs wait on the T032 flip**; binds the exact E-produced tracks, reconciles upload outcomes, verifies required languages; failure holds release qualification with retry/reconcile |

**F adds two schedules** to A6b's registry (CON-N8): `w13-release-admission` (5 min; §7.1) and
`w13b-throughput` (daily 19:05 Asia/Bangkok, calendar-triggered, ordered after the 19:00 release
instant; §9).

All jobs carry A §3's `work_scope` (`track = 'release'`, `logical_work_id`,
`expected_content_revision`; date-sensitive jobs also carry `expected_calendar_revision`, an F
payload field that F's handlers check (the §7.1.2 barrier; `rebuild_dated` before its write)
against the current `ReleaseCalendarV3` revision under the season SHARE. On mismatch the job
finishes `CANCELLED` (`STALE_CALENDAR`) and is never retried; A3's fence is unchanged (OF-12).
Waits project through `track_waits`
(A §3): quota waits (`WAITING_QUOTA`), the image lock (`WAITING_PROVIDER`, C §5), reconcile
blocks. Thumbnail jobs respect the cross-system lock and fairness exactly as C's (no second lock
path).

## 11. UI (tabs 8–10 + Launch; built into the A5 shell)

| Tab | Route | Scope | Progress denominator | Primary action |
|---|---|---|---|---|
| 8 Metadata | `/v3/seasons/{id}/metadata` | episode | slots drafted n/N; thumbnails picked n/N | **Draft** (prefill) — then edits |
| 9 Gate 2 | existing review page, V3 variant | episode | drafts sealed n/N; blockers cleared | the Gate 2 buttons (Approve/Revise/Reject) |
| 10 Teaser | `/v3/seasons/{id}/teaser` | season | plan → cut → inspection → gate | the `TEASER_FINAL` buttons |
| Launch | `/v3/seasons/{id}/launch` | season | calendar proposed → LAUNCH → release board | **Propose calendar**, then the LAUNCH buttons |

The Launch tab carries: the calendar proposal + revision history; the LAUNCH gate with its typed
refusals (the §6.2 conditions: calendar, five approvals, teaser, staleness, capability records,
forecast — CON-N24, OF-11); the **release board** (episode × destination grid: derived
HELD/MISSED/UNVERIFIED-PAST-AIR/PARTIAL/verified, per-slot blockers, retry/reconcile actions);
the reschedule screen (§8.1–§8.2, with the inaccurate-published-CTA list for hand correction —
the corrective post itself is deferred after the pilot, §8.3/OF-15; the extension screen is
deferred with the extension flow, §8.4/OF-16); throughput
(§9). Every screen follows SPEC §3.2's state set and one-primary-action rule; bot alerts link
here.

## 12. F commands (A1 note §6 format)

| Command | Actor | Scope / revision owner | Prerequisites | Effect | Events | Replay identity | Activation |
|---|---|---|---|---|---|---|---|
| `propose_calendar(season, premiere, cadence)` | Operator (human session + CSRF) | season / `season_tracks.revision` | planning ≥ STORY_LOCKED (dates need episode count; SPEC §9.2 item 1 — before editing) | appends `ReleaseCalendarV3` r1; release track → `CALENDAR_PROPOSED` | `release.calendar_proposed` | idempotency key | **F** |
| `decide_launch(...)` (gate) | Operator | season / activation binding | §6.2 conditions | LAUNCH approval + `LaunchBindingV3` + identity allocation + bindings; → `LAUNCH_APPROVED` | `release.launched` | gate idempotency (A §2.6) | **F** |
| `decide_teaser(...)` (gate) | Operator | season / activation binding | cut + inspection + drafts + pick current, spoiler check passes | `TEASER_FINAL` approval | `teaser.final` | gate idempotency | **F** |
| `edit_metadata_draft(episode, slot, fields)` | Operator | episode / draft revision | a Gate 2 activation open for the episode, or pre-activation | appends a draft version | `metadata.draft_edited` | idempotency key | **F** |
| `vote_thumbnail(target, candidate, note)` | Operator | episode/teaser | candidates registered | appends a vote; starts no work | — | idempotency key | **F** |
| `record_caption_route(destination, route)` | Operator (human session + CSRF) | season | O-8 ruled (or a later flip); route `CAPTION_FILES` only where the destination's capability is qualified | appends a `CaptionRouteV3` version (§2); §7.1 item 5 reads the current row | `release.caption_route_recorded` | idempotency key | **F** |
| `propose_reschedule` / `confirm_reschedule(impact_sha256)` | Operator | season / `season_tracks.revision` | a bound calendar exists; LAUNCH_APPROVED/RELEASING | §8.1 apply (**Confirm is Apply** — the confirm command runs the apply transaction) | `release.rescheduled` | idempotency key | **F** |
| ~~`decide_corrective_post`~~ / ~~`decide_extension`~~ | — | — | — | **deferred after the pilot** (OF-15/OF-16): the corrective-post and extension commands move to the post-pilot corrective package and F11 respectively — §13 "Deferred after the pilot" | — | — | post-pilot |
| `close_out_episode(episode, reason)` | Operator (human session + CSRF) | season | release track `RELEASING` or later; the episode is not `PUBLISHED_VERIFIED` on any destination; typed reason (`WITHDRAWN_BY_OPERATOR` / `UNAIRABLE`) | appends an `EpisodeCloseoutV3` document (§2); the board shows CLOSED OUT; COMPLETE's predicate counts the episode resolved; successors' `depends_on` on it is treated as resolved (the recorded override) | `release.episode_closed_out` | idempotency key | **F** |
| `rebind_release_slot(identity, renewed_approval)` | Operator (human session + CSRF) | season / identity | an **effective episode re-approval (metadata-delta Gate 2 default) or renewed `TEASER_FINAL`** hash-matches the renewed package; the identity is unpublished — **no `provider_ops.begin`, or definitive reconciled absence with the old execution fenced**; unresolved begun work reconciled first (§8.2 — PF-7/PF5-4) | atomically replaces authority/media, current metadata and queued commands on the identity + admitted row through the guarded V3 SQL rebinding exception (token/operation linkage specified; immutable old requests, history and attempt caps preserved; published identities refuse — §8.2) | `release.slot_rebound` | idempotency key | **F** |
| `retry_slot` / `cancel_slot` | existing | — | existing (`service.py:1045,1060`) | existing — **V3 rows route through the version-selected recovery adapter (§1.1, §7.3 — PF-1); the legacy entry points stay guarded** | existing | existing | today |

## 13. Build packages (in order; `make check` + V1 `make pilot` green at every gate)

**Prerequisites** (each cited to its acceptance artifact — CON-M12): A0–A6 accepted (the A-spec
acceptance rows; build reports `a0d-build-REPORT.md`, `a0r1-build-REPORT.md`, and the A1/A2/A3/A6b
notes); B accepted (B-spec acceptance table; `phase-b-review/`); C accepted (C-spec acceptance
table; `phase-c-review/`). **Phase D** supplies render/QA and requires the T031 qualification
record with `feat/t031-fix3` merged (SPEC §4.6 N36); no phase-D spec exists yet (verified
13 Nov 2026). **Phase E** supplies the edit artifacts the teaser assembles and the caption tracks
Gate 2 checks; phase-E-spec v0.4 pins F's inputs in ED4 (track assets, readiness blockers, teaser
input E §6, rebuild contract E decision 13); F8's E edges stay BLOCKED only until E is accepted
— **package F5 is blocked until
E is accepted; F1–F4 build and test offline with seeded
caption tracks** (the `teaser_cut` job reuses the existing deterministic `S/editing` seam, §5,
but its V3 input contract is E's). **E is also the declared owner of the pinned rebuild contract
for E-owned recap/CTA media and captions inside the A4-registered amendment closure (§8.2 —
PF-10): those edges are registered but BLOCKED until E pins it — reported, never forced.** Real migration numbers allocated in the F1 note from the
migration tail (§ header conventions). **Applied migration bytes are never edited.**

| Package | Builds | Gate | Design note |
|---|---|---|---|
| **F1** | **Create** migrations `F-1..F-6` (§2), the `ReleaseV3Store` (§2) and the contracts bump — `CapabilityLimits` fields (§1.16, FD4), pick-engine kinds + per-candidate persistence (FD1), Revise-target compatible extension (FD5), the V3 obligation/instant scope split (FD6); registers FD7 (carrier) in the crossing register for F5 to implement; **Reuse** V1/V2 rows byte-identical (§1.1). **F-T11 at F1 covers schema compatibility; its workflow half re-asserts after each workflow package (PF-16)** | F-T1, F-T11 (schema half) | **Critiqued first** (migrations + the §2.2 crossing register) |
| **F2** | **Create** the calendar document type, `propose_calendar`, the LAUNCH gate, identity allocation/binding, the buffer rule (§6), the `w13-release-admission` schedule with its dispatch window **and admitted-post poll/reconcile/retry discovery (§7.1 — PF5-1)**, the season-scoped identity graph (§7.2), the per-slot row-creation variant `schedule_release_slot` (§7.1.1) and the distinct V3 submit/poll/reconcile jobs registered with A's work scope (§1.1, §10 — PF5-1) plus the V3 submit/poll adapters with the §7.1.2 barriers; **Reuse** F1's tables — F2's "`publication_admissions`" and calendar mentions are F2's logic over F1's objects, not second creates (CON-M21) | F-T2, F-T3, F-T4 | **Critiqued first** (authority, locks) |
| **F3** | **Create** metadata drafts — prefill job, edit surface, staleness (§3.1, §3.3) — and thumbnail generation/composite/inspection/pick through C's extended engine (§3.2); **Reuse** C's `image` lane + A0's LLM runtime | F-T14 (+ `make check`) | With the diff |
| **F4** | **Create** the Gate 2 V3 flow — prefilled form, pick blocker, seal = edited drafts, later-episode slot binding, typed Revise targets (§4); **Reuse** A's decision transaction + the existing manifest path | F-T5, F-T11 | **Critiqued first** (seal transaction) |
| **F5** | **Create** the teaser — plan, carrier through the guarded V3 carrier adapter + teaser package (§5, §2.2 FD7), cut job (`S/editing` reuse), spoiler check, `TEASER_FINAL`, `PROMO_CUT` identities, premiere gating, recovery options, **and — the YouTube leg (O-8 ruled) — the caption delivery + verification workflow (`release_v3.deliver_captions`, §1.9/§10 — PF-15)** | F-T6 | **Blocked** until E is accepted (E §2.1 ED4) |
| **F6** | **Create** the derived states (precedence + window, §7.4) + successor holding + near-air bot options + retry/swap/push wiring + the V3 recovery/release-view adapters (§7.2–§7.4, §1.1) | F-T7, F-T8 | With the diff |
| **F7** | **Create** reschedule (queued-command fencing + **moved admitted identities' atomic re-binding** included — §8.1/§7.1.2, PF5-3) + rebuild + the guarded rebinding operation (`rebind_release_slot` through the registered V3 SQL exception, §8.2 — PF5-4; the N11 corrective posts are deferred after the pilot — §8.3, OF-15); **re-runs the 30-day simulation with recovery execution (F-T8 completion — PF-16) and re-runs F-T6's teaser repair for the admitted teaser with renewed `TEASER_FINAL` authority + rebinding (PF5-7)** | F-T9, F-T8 (re-run), F-T6 (admitted-teaser repair re-run) | **Critiqued first** (immutability edges) |
| **F8** | **Create** amendment fences + the A4 `DependencyProvider` registration (edges + rebuild handlers, E-contract edges BLOCKED and reported — §8.2, PF-10) + carry-forward/equivalence (§8.4–§8.5); the extension flow (V3-AT-31) is deferred after the pilot to F11 (OF-16) | F-T10 | **Critiqued first** (races — V3-AT-30) |
| **F9** | **Create** throughput counters + Costs/status surfaces + bot alerts (§9) | F-T12 | With the diff |
| **F10** | **Create** tabs 8–10 + Launch UI (§11) | F-T13 | With the diff |

**Routing:** GLM builds each package (`ai-route build -w`); Codex critiques the F1/F2/F4/F7/F8
notes and reviews every diff; one package at a time. T032 gates only *live* publishing (SPEC §15
phase F row) — every F package is offline/mock first.

### Deferred after the pilot (operator rulings, 18 Nov 2026)

Removed from F's packages, tests and acceptance mapping; each returns as a post-pilot package:

| Deferred item | Owning package | What moves |
|---|---|---|
| **N11 corrective community post** (OF-15 (a)) | a post-pilot corrective package (unnumbered) | migration F-7 (`corrective_posts`), §8.3's flow (decision screen proposal, carrier/binding/catalog authority — §2.2 FD7(e)), carriers 9001+, the `decide_corrective_post` command + `release.corrective_decided`/`release.corrective_proposed` events, and F-T9's N11 assertions. Until then the reschedule screen lists inaccurate published CTAs and **the operator corrects by hand**. Recorded in SPEC-v3 §15 |
| **Season-extension flow** (OF-16 (a)) | **F11** (post-pilot) | the decision screen + viewership windows, `CONTINUED`/`RESUMED` calendar modes, `ExtensionDecisionV3`, `decide_extension`, extension-identity allocation/dispatch/completion, the COMPLETE→RELEASING stored-track edge, and **V3-AT-31** (with its F-T10 extension assertions). **Stays in F:** the carry-forward/equivalence rule (§8.4 — reschedule uses it) and the amendment fences (V3-AT-30, §8.5) |

G's pilot never exercises either flow (a season is never extended in the pilot, and no corrective
post is required), so the pilot's acceptance is unaffected. `rebind_release_slot` is **kept**
(OF-17 (a)) with OF-8's trigger mechanism (§8.2).

## 14. Acceptance (offline; real PostgreSQL for every test; **the transaction tests — F-T2, F-T3, F-T4, F-T5, F-T9, F-T10 — additionally assert one-transaction all-or-nothing behavior**; the rest are contract/UI tests — CON-N35.) Time-dependent tests drive the scheduler's `now` parameter and the service clock; W13 runs as single ticks; no sleeps (OF-13)

| Test | Proves |
|---|---|
| F-T1 | Given a populated V1+V2 database, applying `F-1..F-6` ⇒ every migration applies; guards + catalog present; applied-migration rows byte-unchanged; generated contracts show zero drift |
| F-T2 (V3-AT-12; **seeded**) | Seeding: five current Gate-2 approvals produced through **explicit A-compliant test handlers/fixtures driving A's V3 decision transaction** in OFFLINE_MOCK (the legacy Gate-2 service refuses V3 rows — A1 §7; PF-16; stated seeding, not F4's flow). Stimulus: LAUNCH with 4 approved ⇒ typed refusal; with 5 ⇒ LAUNCH proceeds and binds the calendar hash + identities + approval hashes; **allocation resolves and binds every effective in-scope approval, not only the first five — pre-LAUNCH approvals beyond episode five (episodes 6+ approved before LAUNCH) bind at allocation (§1.6 — PF-12/PF5-5; explicitly asserted — PF5-7)**; the teaser instant lands at premiere − 3 days. A seeded forecast above `md_effective_cap` refuses LAUNCH with `FORECAST_OVER_CAP` (OF-11). The transaction and its seeds run under the enforce-mode tracer with zero F-attributed violations (OF-2) |
| F-T3 (**seeded as F-T2**) | Given a LAUNCH-approved season: dispatch attempted without LAUNCH ⇒ refused; with a superseded/stale calendar revision ⇒ refused at release admission; Reject LAUNCH ⇒ release track returns to `CALENDAR_PROPOSED`, planning track untouched. (Reschedule assertions live in F-T9 — CON-B4.) |
| F-T4 | Each admission check injected in turn (fence mismatch, superseded approval, stale binding, unqualified capability, unmet dependency, caption route unavailable, dated-content stale — check 7) ⇒ the matching typed refusal; unqualified capability ⇒ HELD, not failed. **Admission comparator (PF-2): a seeded episode whose approval's decision revision ≠ its content revision admits successfully — the comparator reads the activation-bound `content_revision`, never `approval_events.expected_revision`; an admission variant that compares `approval_events.expected_revision` refuses the same seed (so the seed distinguishes the comparators — OF-13). Dispatch window (PF-13): a past-air identity is never discovered, even after its blocker clears. Begin window (OF-1): a non-scheduling destination admitted at air−600 s defers, begins at air+60 s and verifies; the same command at air+grace+1 s is fenced and the identity derives MISSED** |
| F-T5 (V3-AT-11) | Drafts prefilled from the pack ⇒ the Gate 2 form is prefilled; after edits ⇒ the sealed manifest equals the edited drafts verbatim; Approve with no thumbnail pick ⇒ typed refusal; with a stale pick ⇒ typed refusal; the sealed CTA records its calendar-revision dependency. **Revise extension (PF-9): a real JSON/HTML timecoded-feedback payload + typed target (`metadata`/`thumbnail`) submits and commits in one transaction; a notes-only episode Revise (no feedback) is refused per A's contract** |
| F-T6 (V3-AT-12) | A cut quoting a later reveal ⇒ the spoiler check blocks `TEASER_FINAL`; episode 1 per destination waits until the teaser verifies; a late teaser ⇒ HELD with repair/reschedule options — **repair proven end-to-end for the never-admitted subset here; admitted-teaser repair (renewed `TEASER_FINAL` authority installed through rebinding) is staged to F7 and re-run at its gate, and the reschedule recovery is staged to F-T9** (here: the options are offered and the holds asserted — PF5-7). **Carrier through the real typed + SQL paths (PF-3/§2.2 FD7):** the teaser's posts exist as ordinary `platform_posts` rows — carrier created through the guarded V3 carrier adapter (a legacy writer attempting carrier numbering still fails the enforced CHECKs), the season decision's persisted binding resolves onto the carrier package/manifest (**approval entity season-scoped, validated by the V3 trigger/loader branch — PF5-2**), the manifest binds through that branch, and the catalog policy holds (CON-B2). **Carrier pinning (OF-3):** a V3 episodes row numbered 9000 with `release_carrier` NULL, or a V1 row with `release_carrier='TEASER'`, raises `check_violation`; a season with a carrier reports its story-episode count unchanged. **Loudness (OF-9):** an out-of-range teaser loudness report blocks `TEASER_FINAL`. **Caption delivery, the YouTube leg (O-8 ruled; PF5-7/PF-15):** where a destination's route is `CAPTION_FILES`, `release_v3.deliver_captions` binds the exact E-produced tracks, reconciles upload outcomes and verifies the required languages; a required-language failure holds release qualification with retry/reconcile offered |
| F-T7 (**seeded**) | Seeding: a held dependency; a passed air instant with no post; one verified + one unverified destination; **a required destination with no post row at all (not yet admitted)**. ⇒ HELD/MISSED/PARTIAL (+ `UNVERIFIED-PAST-AIR`) derived per destination from stored rows **+ operation/linkage evidence** with §7.4's precedence (**past-air + no begun operation ⇒ MISSED, never HELD — a never-begun SCHEDULED/HELD row is MISSED, not an unresolved external effect; begun-but-unverified ⇒ UNVERIFIED-PAST-AIR — PF5-6**); successors hold; no stored side state; **the episode stays incomplete while any required identity lacks a verified post, even after another destination verified (PF-11)**; the stored track states move exactly at §6.2's named writer transactions and never twice (OF-7) |
| **F-T8 (V3-AT-29)** | **The 30-episode release simulation — late teaser, rejected episode near air time, zero buffer, partial destination failure, ambiguous publication ⇒ no duplicated post anywhere; re-arm only on proven absence; every recovery offered and operator-approved (push execution itself is F-T9's assertion; here its offer, approval gate and hold — CON-B4). The full simulation re-runs at F7's gate with recovery execution included (PF-16) — the F6 run asserts offers/gates/holds; the F7 re-run completes V3-AT-29. Oracle = a committed table (OF-13): for each injected fault, the derived state per destination, the exact set of offered options, and `count(platform_posts)` = admitted identities with zero duplicate `(platform, account_ref, external_id)`** |
| F-T9 (**seeded**) | Seeding: a launched season mid-RELEASING with to-dispatch, dispatched and published rows. **Two reschedules applied ⇒ still exactly one `platform_posts` row per identity; only the date columns changed; identity columns byte-identical (CON-B1); obsolete queued commands fenced/replaced — none submits a stale date (§7.1.2); moved admitted identities' `bound_calendar_revision` updates atomically with their date projection and replacement command — post row and binding never diverge (PF5-3/PF5-7).** Impact lists published inaccurate CTAs; rebuild rewrites only date-bearing content; published rows/objects untouched; the listed inaccurate CTAs carry no auto-posted correction (corrective posts deferred after the pilot — §8.3, OF-15); an in-flight submit settles and is surfaced on the impact screen. **Date-only and rebuilt-content paths asserted separately (PF-16/PF-7): the date-only reschedule leaves content authority untouched; a rebuilt-content case re-approves through the metadata-delta Gate 2 and installs via `rebind_release_slot` through the guarded V3 SQL exception (no duplicate rows; immutable old requests, history and attempt caps preserved — PF5-4; a V3 write without the `md.v3_rebind` setting is refused — OF-8).** **Dated-content currency (OF-4):** moving episode 4 makes episode 3 (whose CTA names ep 4's instant) refuse `DATED_CONTENT_STALE`; after a metadata-delta re-approval it admits; a reschedule that changes no instant ep 3 names leaves it admissible. **HELD recovery (OF-5):** a never-begun HELD row past air derives MISSED; after a reschedule that moves it, its date columns update in place, the recovery retry returns it to SCHEDULED inside the new window, and still exactly one row exists. **The apply transaction and its seeds run under the enforce-mode tracer with zero F-attributed violations (OF-2)** |
| **F-T10 (V3-AT-30)** | **Races injected — amendment vs F-job completion vs admission vs in-flight submit ⇒ stale results quarantined, old approvals cannot release changed artifacts; both §7.1.2 submit barriers tested explicitly (PF5-7): before-begin — a reschedule/amendment landing between admission and begin ⇒ the stale command is fenced, never submits a stale date (PF-6), and the re-enforced begin window fences a queued command past `air + release_begin_grace_seconds` (PF5-6/OF-1); after-begin — a reschedule landing between begin and the response transaction ⇒ detected from operation history/linkage, the recorded request retained, settles per §8.5, never silently adopting a stale date (PF5-3); a reschedule revision that leaves an identity's obligation and instant byte-unchanged ⇒ base identities remain admissible under the carry-forward rule with carried-forward drafts not stale (PF-8 — the extension race itself is deferred to F11 with the extension flow, OF-16). The fences run under the enforce-mode tracer with zero F-attributed violations (OF-2)** |
| F-T11 | V1/V2 compatibility, **split per PF-16**: **schema half (F1's gate)** — V1/V2 tables, triggers and readers unchanged and readable beside the V3 DDL; applied-migration bytes unchanged; **workflow half (re-asserted after each workflow package, completing at F10)** — V1/V2 Gate 2, manifests, dated slots and their readers unchanged and readable beside *live* V3 rows; no V3 calendar applied to a historical approval; legacy paths still refuse V3 rows (`WORKFLOW_MISMATCH`) |
| F-T12 (MA11) | Seeded approvals/releases ⇒ counters correct over explicit closed intervals (`approved_episodes` counts first-time Gate-2 approvals per interval; a late-evening approval lands in the next interval, never omitted; a missed tick backfills idempotently — PF-17); **buffer counts consecutive approved obligations ahead of the next release — an approved episode beyond a gap does not count, and destination constraints render**; buffer below 2 days ⇒ the alert fires; Costs/status show sustained/catch-up/buffer/cost |
| F-T13 | Tabs 8–10 + Launch: every state in §11 renders; one primary action per screen; admission refusals render typed; bot alerts deduplicated with timeouts (A §8) |
| F-T14 | Drafts/thumbnails without Gate 2 (F3's own gate — CON-B4): one prefill call assembles all slots (disclosure deterministic; hashtags truncated to the effective cap — §1.16); candidates register with per-candidate asset/version/hash + source pack/cast/content bindings + `inspection_ref`s; a vote picks and starts no work; **a vote on a stale candidate does not make it current — regeneration + fresh selection required (PF-14); THUMBNAIL items never appear in CAST LOCK membership or cast forecasts**; staleness computed from stored columns only (§3.3) |

## 15. Open questions (each with a recommendation)

| # | Question | Recommendation |
|---|---|---|
| **O-F1 (O-8)** | **EN/ZH on TikTok/Facebook without caption-file support — RULED 14 Nov 2026 (§1.9): (d) now, (a) per destination after T032. Closed.** Options: (a) platform caption files where supported (TT/FB `subtitles_present` readback-unverified — FM §9; needs T032 evidence); (b) burned-in EN/ZH variants as the single post (drops TH burn-in or doubles render; conflicts with the TH-first mix, SPEC §4.7); (c) extra EN/ZH posts (**excluded** by SPEC §9.1 "no extra posts" unless the operator changes it); (d) TH-only on TT/FB, EN/ZH on YouTube via the existing `upload_captions` surface (adapter-verified, not part of submit — FM §9) | Adopted as ruled (§1.9 — OF-9): YouTube delivers real caption tracks post-publish; TT/FB stay TH-only until their caption route is qualified, then a per-destination flip recorded in `CaptionRouteV3` (§2). Keeps one post per destination, no double render, no unverified claims |
| O-F2 | `platform_posts` rows created at release admission (§1.4) vs at LAUNCH | **Resolved in v0.2 (CON-B1/CON-M1): admission-time creation + in-place date UPDATE on un-submitted rows (§1.4)**; the create-at-LAUNCH alternative is evaluated and rejected in §18 (rows would exist with calendar authority only, visible to `w09` before content authority binds) |
| O-F3 | Does the teaser air at 19:00 Asia/Bangkok like episodes? | **Yes** — same daily instant, 3 days earlier; one cadence constant |
| O-F4 | Swap semantics: remap dates vs renumber episodes | **Remap**: episode numbers are immutable identities (continuity, canon); a swap is a calendar revision mapping change, never a renumber |
| O-F5 | N11 corrective post route (community tab vs regular post) per platform | Per-destination capability record decides; offline mock covers both; no auto-fallback — an unqualified corrective route shows as held. **Deferred after the pilot with the corrective flow (OF-15); F11-era package resolves it** |
| O-F6 | MA11 window: calendar day vs rolling | Record the **daily snapshot** (19:05, stored in F-6); **derive the rolling 7-day sustained on read** (§9) — the SLO reads the rolling one (SPEC §9.4 "sustained"); nothing rolling is stored (CON-N3) |
| O-F7 | Source of truth for per-platform hashtag/title limits | **Resolved in v0.2 (CON-M13):** the pinned capability record — `CapabilityLimits` gains `max_title_chars`/`max_hashtags` (package F1, §2.2 FD4); effective cap = min(capability, contract); a null capability field ⇒ the contract cap governs; static config only as the mock default |
| O-F8 | SPEC §2.2 cites **N43** for HELD/MISSED/PARTIAL, but N43 is defined nowhere in REQUIREMENTS/DECISIONS (grep verified) | Adopt §7.4's derived per-destination reading; **flag to the orchestrator** to anchor N43 in SPEC (formatting fix, not a design change) |
| O-F9 | One LLM call per episode (all slots/locales) vs per slot | **One per episode** (fewer calls, one quota admission); per-slot split only if F-T14's prefill evidence pack shows per-slot quality divergence (decidable trigger — CON-N34) |
| O-F10 | Rescheduled CTA text: which renewed-approval path applies where | **Resolved in v0.2 (CON-M3): unaired sealed episodes ⇒ metadata-delta Gate 2 re-approval (§8.2's default — the only implementable path pre-publication); published slots ⇒ metadata policy edits / N11 post.** A fresh full Gate 2 only when the operator marks the change substantive at proposal |

## 16. Requirement trace

| Requirement | Section | Package(s) |
|---|---|---|
| R-3.7 (extend after launch) | §8.4 (extension flow deferred after the pilot — OF-16) | F11 (post-pilot) |
| R-8.1 (LLM per-slot drafts, prefill) | §3.1 | F3 |
| R-8.2 (multi-language caption delivery) | §1.9, §7.1 item 5, §15 O-F1 (ruled 14 Nov; package F5 blocked until E is accepted — OF-9; production of the tracks: B/E) | F5 |
| R-8.3 (thumbnail generator, 2–3 variants → pick) | §3.2 | F3 |
| R-9.1 (one Gate 2 screen, prefilled, Revise targeted) | §4 | F4 |
| R-9.2 (scheduler posts at the LOCK cadence; held capabilities hold) | §6, §7.1, §7.3 | F2, F6 |
| R-10.1 (teaser cut, own copy + thumbnail) | §5 | F5 |
| R-10.2 (own slot, X days before episode 1, teaser approval) | §5, §6.1 | F2, F5 |
| V3-AT-11 | §3, §4 | F-T5 |
| V3-AT-12 | §5, §6 | F-T2, F-T6 |
| V3-AT-29 | §7 | F-T8 |
| V3-AT-30 | §8.5 | F-T10 |
| V3-AT-31 | §8.4 (extension flow) | **deferred after the pilot — F11 (OF-16)**; its F-T10 extension assertions moved with it |
| V3-AT-5 (C-owned — SPEC §15.1 phase C; F reuses only its refusal shape) | §3.2, §3.3 | — |
| V3R-6 (SPEC §4.7/§4.9/§9.2) | §3.1, §6, §8.1 | F2, F7 |
| AR-4 (phase-A-spec architecture-rule appendix: side states are derived, never stored) | §1.10, §7.4, §9 | F6, F9 |
| SPEC §12.6 (amendment integration) | §8.5 | F8 |
| MA11 (throughput) | §9 | F9 |

## 17. Risks and limits (CON-M32, folding CON-M5)

| Risk | Limit / mitigation | Owner |
|---|---|---|
| `w13-release-admission` is a new single point on the publication critical path | the 5-min registry schedule is stateless (due-slot discovery = air instant inside the dispatch window `(now, now + lead]`, plus admitted-post poll/reconcile/retry discovery — §7.1, PF5-1): a missed tick catches up on the next; the bot alerts when a due slot identity has no admission row within 2 ticks (10 min); a down scheduler delays admissions, it never drops them | F2 builder |
| `publication_admissions` REFUSED rows grow unboundedly while a due slot identity stays held (re-refusal every 5 min) | rows stay append-only audit, but the alert collapses to one deduplicated bot alert per identity per day (`admission_refusal_alert_cap`, default 1/day); the board shows only the latest typed reason | F6 builder |
| No mid-RELEASING abort/rollback story | **A's `cancel_season` / `cancel_episode`** (A §2's command table; terminal) **is the abort path**: it cancels queued jobs through the transaction-owned helper and the release board surfaces the held remainder; F adds no second mechanism | Operator |
| Lead time vs predecessor verification latency (episode N's admission hostage to N−1's verify finishing inside the window) | the daily cadence gives each predecessor ~24 h; the exposure is compressed reschedules only — the reschedule impact screen warns when a compression leaves less than `release_admission_lead_seconds` between consecutive episodes, and a successor that misses shows HELD (dependency) pre-air — past-air with no in-flight row it is MISSED (§7.4) with §7.3's options | Operator |
| Security: the new operator-facing surfaces (caption-route record, reschedule confirm, `rebind_release_slot`; the corrective-post and extension screens are deferred after the pilot — OF-15/OF-16) | every surface is a decision/command with human session + CSRF + idempotency (A §2.6, §12); none auto-posts; blast radius = one season | Operator |

Master-level risks and their owners: SPEC §18.

## 18. Alternatives rejected (CON-M31; one per major design choice)

| Choice | Rejected alternative | Why rejected |
|---|---|---|
| One `v3_release_documents` store (F-1) | Per-record tables | mirrors B's/C's stores (B §2/C §2): one guard/hash/allowlist story; per-record tables duplicate the sealing machinery per type |
| `publication_admissions` (F-5) | Reusing `approval_events` | admissions are high-frequency non-decisions (one refusal row per 5-min tick); `approval_events` is A's one-decision-per-revision gate vocabulary (FM §2) — different invariants |
| New `w13-release-admission` schedule (§7.1) | Extending `w09` | `w09`'s discovery is "due SCHEDULED rows" (FM §6); pre-row discovery needs the calendar + slot identities — a different query shape; `w09` stays untouched — A1 §7's candidate filter already excludes V3 rows (submit and poll candidates) from its selection, and V3 submits/polls/reconciles run through the distinct registered V3 jobs over the version-selected adapters (§1.1, PF-1/PF5-1) |
| Calendar as a versioned document (F-1 store) | Date columns on slot rows | SPEC §9.2 makes the revision the authority; columns cannot express proposal, history or impact (FM §4); V1/V2 already pin dates at schedule time by convention |
| Admission-time row creation **+ in-place date UPDATE** on un-submitted rows (§1.4) — adopted (CON-B1/CON-M1) | Create rows at LAUNCH and UPDATE dates on reschedule | rows would exist with calendar authority only and be visible to `w09` before content authority binds; admission-time creation holds both authorities at insert; the UPDATE is safe because dates are not trigger-pinned (`M/0005:77-80`, §1.4) |
| Cancel + re-create on reschedule | — (structurally impossible) | one-way `cancel_slot`, `dedupe_key`/identity UNIQUEs, no CANCELLED→SCHEDULED transition, trigger-immutable `client_token` (CON-B1) — rejected before B1 adopted the in-place UPDATE |
| Synthetic carrier episode + season-scoped teaser package (§5) — adopted (CON-B2 option a) | (b) a parallel season-posts table; (c) relaxing `platform_posts` constraints | (b) a second state machine (violates §1.14); (c) touches the shared V1/V2 table and needs its own §1.1 compatibility argument; the carrier rides the ordinary path with zero new row machinery |
| Extend C's picks engine — `pick_kind THUMBNAIL` (§2.2 FD1) — adopted (CON-M6) | Parallel `thumbnail_candidates`/`thumbnail_votes` tables (v0.1's F-3) | permanent duplication of vote semantics, staleness computation and UI pick patterns; the teaser makes a third consumer of the same pattern |
| `metadata_draft_versions` (F-2) — committed (CON-M15) | Reusing `metadata_versions` | `metadata_versions.platform_post_id` is NOT NULL (`M/0005:85`) — non-viable for drafts that exist pre-post |
| Metadata-delta Gate 2 re-approval as the unaired default (§8.2) — adopted (CON-M3) | Metadata policy edits pre-publication | policy edits require an existing `platform_posts` row (`M/0005:85`) and live-binding equality refuses any drift from the sealed manifest — only Gate 2 APPROVE can rebind pre-publication |
| Version-selected adapters for scheduling/command/submit/poll/recovery/release views (§1.1) — adopted (PF-1) | Running V3 through the unchanged legacy schedule/submit/recovery paths (v0.2's framing) | A1 §7 guards every legacy entry point with `WORKFLOW_MISMATCH` and filters V3 rows out of W09 — the unchanged paths cannot execute for V3; the adapters reuse the shared transport/persistence primitives beneath without forking, and V3 transitions live on `episode_tracks` with legacy state pinned (A §1) |
| Typed Revise targeting as a compatible extension of A's timecoded feedback contract (§4, §2.2 FD5) — adopted (PF-9, ruling = first option) | `season_revision_notes` with typed targets for episode Gate 2 (v0.2's FD5) | A §2 / A1 §4 keep EPISODE_FINAL REVISE on timecoded feedback in both versions and A1's deferred trigger refuses season notes on episode gates — the notes-based command is unpassable; the compatible extension adds targeting without touching A's contract |
| Guarded V3 rebinding `rebind_release_slot` through a registered V3 SQL exception (§8.2, §12) — adopted (PF-7, PF5-4) | "Different package ⇒ `Conflict`" on every re-admission (v0.2) | trigger-immutable identity columns mean a renewed approval could never install on an admitted row — recovery would permanently refuse; the guarded V3 SQL exception preserves legacy immutability while rebinding accepts no-begin or definitive reconciled absence (old execution fenced), atomically replaces authority/media, current metadata and queued commands with token/operation linkage, preserves immutable old requests, history and attempt caps, and never touches published identities |

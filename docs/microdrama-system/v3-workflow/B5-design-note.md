# B5 design note: season critic, finalization, and the STORY LOCK transaction

**Version 0.4 DRAFT, 22 Nov 2026. Author: GLM (design note only; one file, no code).**
**v0.5, 25 Nov 2026 (GLM): a facts-only refresh for the B5 build brief — no design change; its change
log is the v0.5 paragraph below and its open items are `## v0.5 open rulings`.**
**v0.5 critique applied, 25 Nov 2026 (GLM): the Codex critique of the build brief
([`codex-b5-brief-critique.md`](codex-b5-brief-critique.md)), applied under the Opus standing ruling — facts-only edits
in the v0.5 refresh and in `## v0.5 open rulings`; the v0.4 design is unchanged. Its change log is the
`v0.5 critique applied` paragraph below, its edits are tagged `[c1]`–`[c11]`.**
**v0.4 applies the Opus review of phase-B v0.7** ([`opus-review-phase-B.md`](opus-review-phase-B.md)
+ `DECISIONS.md` §"Phase B", 22 Nov) where it names this note: OB-12 (§5 — the extension branch, its
migration B-5 and B-T11 move to post-pilot **B7**; B5's handler takes only the season branch), OB-13
(§6 — the standalone `edit_tier` entry is cut), OB-4 (§2.2 location demand), OB-1/OB-9 (§9 "phase 2"
row), OB-5 (§0 migration numbers), OB-8 (§3.1 step 5, §8, §9 — the CD7 enqueue). Critiqued
first before any B build (phase-B §11 B5 row): the lock transaction and the closure. Nothing here
builds until the note is accepted and A0–A3 plus B1–B4 have shipped. **v0.2 applied the round-1
critique — all eight findings ACCEPTED per [`b5-critique-rulings.md`](b5-critique-rulings.md)
(`codex-b5-note-critique.md` B5-1..B5-8), each integrated per its Replacement paragraph:** B5-1 the
binding-hash / record-seal split (§2.1); B5-2 the extension-context snapshot (§5.1, §5.2, §5.3);
B5-3 the initial extension document set + effective-bible resolution (§5.1, §5.4); B5-4 the full
authorization predicate + the equality DDL (§5.2, §5.3, §5.5); B5-5 the critic's LlmStep outside
the completion transaction (§1, §9); B5-6 the typed input-model delta + OQ-1 resolved (§5.3, §8,
§13); B5-7 the binding document's address across the approval fence bump (§2.1); B5-8 the
completed callback/finalization audit + tier-only Revise (§3.2, §6, §8, §9). No acceptance row
weakened; A2-parked conflicts stay open questions (§13). **v0.3 applies the round-2 rulings — all
five findings ACCEPTED per [`b5-recritique-rulings.md`](b5-recritique-rulings.md)
(`codex-b5-note-recritique.md` B5R2-1..B5R2-5, each folded per its Replacement wording, which wins
where it restates v0.2):** B5R2-1 the serial-planning-aware admission predicate — the complete
pack-number set required at initial critic admission and STORY LOCK approval, not at every
enqueue/dispatch (§5.3, §5.5, §10); B5R2-2 authorities loaded exclusively from the verified
snapshot, duplicated input fields compared field-by-field — hash equality alone proves nothing
about them (§5.2, §5.3, §10); B5R2-3 the conditional extension-context addition and its
enqueue/dispatch validation registered for all four affected inputs — bible, promoted profile,
episode plan, season critic (§5.2, §5.3); B5R2-4 the lock-approval provenance contract — the
approved activation durably associated before the fence bump with the exact binding-document
`(record_id, version, content_sha256)` and its separate `binding_sha256`, replacing verification
against an activation that stores no document version (§0, §2.1, §3.1, §5.2, §5.3, §5.4, §5.5, §9,
§10, §12); B5R2-5 the critic enqueue behind the round's join — tier updates synchronous, the
critic's sole enqueue direct only when no asynchronous members remain (§1, §3.2, §6, §8, §9, §10).
No acceptance row weakened; no BLOCKED finding left unapplied; R3 verification follows under the
operator's standing waiver.
**v0.5 (25 Nov 2026, GLM — a facts-only refresh for the B5 build brief; the v0.4 design is unchanged).**
Re-verified read-only at `46637e0` (the `feat/b3-bible` head, after B3's fix round 1) and against
`b4-build-brief.md` (accepted 25 Nov). Each edit carries its number `[v0.5-n]` where it lands:
[1] the binding inputs below (B1 v0.4, B2 v0.2, B3 v0.7, B4's brief); [2] the Facts paragraph (the
migration tail, `S/story_v3/` as it exists, the anchors that moved, the new anchors); [3] §0 (B-1..B-4 as
shipped, 0084 free, 0083's as-shipped guard pattern and B1's migration tests); [4] §1 call sites (B4's
terminal continuation and join as briefed, the B-T6 split, B4's continuity shape); [5] §1 step 3
(`CriticReportV3` as shipped); [6] §2's lifecycle table (the `edit_tier` row marked cut); [7] §9's
initial-finalization row (the profile completion's `#4`); [8] §2.1 after the DDL (the provenance table's
as-shipped facts); [9] §3's handler bullets (A1's recorder and the target ids); [10] §3.1 step 1
(`create_v3_episodes_in` as built); [11] §3.1 step 5 (the callback runs before the bump); [12] §3.2 and
§1 step 4 (the scoped bible round and later plan rounds carry no note as built or briefed; the
repair-membership reading); [13] §7 (B2's reopen guards as shipped); [14] §9 and §2.1 (LOCK-ORDER
v1.4.1's W3, the INSERT-after-#7 fact, the C spec's moved anchors); [15] §10 (the B-T6 split); [16] a new
`## v0.5 open rulings` (OR-1..OR-5) — **none applied**.

**v0.5 critique applied (25 Nov 2026, GLM — the Codex critique of the B5 build brief,
[`codex-b5-brief-critique.md`](codex-b5-brief-critique.md): 10 BLOCKING, 5 SHOULD-FIX, all applied; three findings name
this note, and a brief fix that had to reach the note for consistency carries a tag here too).** Facts-only: the v0.4
design is unchanged, and no open ruling is applied. Each edit carries its number `[c-n]` where it lands:
[c1] §0 (the schema catalog tests discover the public tables from the catalog, independently of
`EXPECTED_TABLES`); [c2] §2.1 (the Approve callback is the table's sole writer, INSERT only; the approved-binding
resolver reads it with a plain SELECT); [c3] §9's read row (that SELECT); [c4] §10 [15] (B4 owns B-T6 (f) and (g); B5
re-proves (a)–(e), (h), (l) and (m) on its new call paths and (i)–(k) on its joins); [c5] §3's `binding()` bullet (refuses
a non-null `extension_id` first); [c6] §3.1 step 1 (the two independently derived counts and the `1..count` check);
[c7] §3.2 (every note carries a target; a `TIER` note's body is the requested tier, as a bare value); [c8] §2 step 1 (finalization
persists the post-promotion findings in a new season-report version and binds it); [c9] §6 (a tier-only bible version
inherits its predecessor's producing round); [c10] §2.1's DDL note (no fractional-`version` refusal is provable by the
trigger); [c11] `## v0.5 open rulings` — its preamble, OR-1 C, OR-3 and OR-4 A (the brief's fallback for OR-1 and OR-3
builds nothing while they are open; OR-4's persisted range is a ceiling the join decides under).

**v0.6, 27 Nov 2026 (GLM — the B5 build keeps this note current; facts only, no design change).** Anchors re-read at the build base
`73cd50e` (the shipped `feat/b4-episode` head: B4's P8 `8ebf1c8` + its fix round) and every pin the build makes where the note left a
choice, each tagged `[b5-n]` where it lands and listed in `b5-build-REPORT.md` "Design-note edits". The five open rulings are RULED
(`DECISIONS.md` 25 Nov 21:00Z: OR-1 A, OR-2 A, OR-3 A, OR-4 A with the ceiling reading, OR-5 A else B) — "Opus rulings on OR-1..OR-5"
below is the authority the build follows; the `## v0.5 open rulings` text above it stands as the record of what was open.
The build's pins by package: P2 `[b5-2]`–`[b5-5]`, P3 `[b5-6]`–`[b5-12]`, P4 `[b5-13]`–`[b5-16]`, P5 `[b5-17]`–`[b5-20]`,
P6 `[b5-21]`, P7 `[b5-22]`–`[b5-28]`,
P8 `[b5-29]`–`[b5-32]`, P9 `[b5-33]`–`[b5-34]`, P10 `[b5-35]`–`[b5-39]`, P11 `[b5-40]`–`[b5-43]`,
P12 `[b5-44]`–`[b5-52]`.
P13 (a test-only package) pins none: the end-to-end proof, the clause maps and the two cases it owed P11 are in
`b5-build-REPORT.md`.
**The build finished 29 Nov 2026** — HEAD `644c96f` on `feat/b5-lock` (the production code is P12 `d3134df`'s; every
commit after it is test-only). The end-of-build sweep is green (5,866 tests); its three reds were test pins, recorded in
the report's "The end-of-build sweep": one touches THIS note's neighbours — B4's B-T5 source-scan guard now names the
STORY LOCK Approve as the one module under `S/` that imports the compatibility reader (`read_episode_story`, for §3.1's
PB-10 read-back).

**Binding inputs:** [phase-B-spec.md](phase-B-spec.md) **v0.7 (ACCEPTED)** §0–§12, esp. §4.2–§4.3
(tiers, demand list), §5 (episodes → STORY LOCK), §5.4 (binding), §5.5 (closure revalidation),
§6.2 (season rules), §7 (jobs, the continuation idiom, prompts), §8 (extension), §9 (commands),
§11 (B5 row), §12 (B-T7..B-T11); [B1-design-note.md](B1-design-note.md) **v0.4** §0–§13 *(v0.5:
"v0.3" → v0.4, as shipped)*
(records, store, registry, job registrations, command rows, lock audit — B5 consumes exactly these
shapes); *(v0.5 [1]: added —)* [B2-design-note.md](B2-design-note.md) **v0.2** §0, §2 (the seam as B2
built it), §8 (the LOCK handler), §9 (`reopen_v3_gate`'s guards), §10, §13–§14;
[B3-design-note.md](B3-design-note.md) **v0.7** §2–§3 (the render rule, the mocks), §4.5 (the bible
completion), §7 (tiers + promotion), §8–§10, §15 (the hand-off seam points);
`b3-build-REPORT.md` "Hand-off seam points"; `b4-build-brief.md` (accepted 25 Nov; B4 unbuilt at v0.5 —
its pins are as briefed, re-verified by B5's builder at Step 0);
[A1-design-note.md](A1-design-note.md) **v1.4 (ACCEPTED)** §2 (DDL), §4 (contracts),
§5 (decision transaction), §6 (command table), §9 (lock audit); [phase-A-spec.md](phase-A-spec.md)
v0.3 §2, §5.1/§5.4, §6, §7.1; [A2-design-note.md](A2-design-note.md) **v1.3 (parked — R4 pending)**
§2.2, §4, §5, §7, §8 (budget hierarchy facts cross-checked only; its parked items are **recorded,
not resolved**, §11); [phase-C-spec.md](phase-C-spec.md) v0.4.1 §8 (the `cast_lock_hash` preimage
that consumes B's binding — the downstream seam); [phase-E-spec.md](phase-E-spec.md) v0.4 (ED2: E
consumes pack fields through the reader); [phase-F-spec.md](phase-F-spec.md) v0.4 §8.4 (extension
decision, calendar modes, published canon); [SPEC-v3.md](SPEC-v3.md) v0.4.6 §4.3, §2.2. Style
model: B1 v0.3.

**Citation convention (D4):** "phase-B §x" = `phase-B-spec.md`; "B1 §x"/"A1 §x"/"A2 §x" = the
design notes; "phase-A §x" = `phase-A-spec.md`; "master §x" = `SPEC-v3.md`. Code references are
relative to `microdrama/`: `S/` = `src/microdrama/`, `M/` = `migrations/`, `X/` = `tests/`. Where
this note cites an A- or B-phase object that is specced but not yet merged, the citation names the
note section that defines it (B1's convention).

**Facts:** re-verified read-only on `feat/microdrama-m0-m4` @ `2446627` (applied migration tail
**0025**; no `S/story_v3/` package exists — `S/` holds only `story/`; the anchors below were each
read at this commit: `S/workers/runtime.py:245` handler call with `self._finish` immediately after
(the D5 premise), `S/core/jobs.py:676` `finish` under `self._lock` **(v0.4/OB-9: re-verified at
`9757d42` — `runtime.py:412`, `jobs.py:1066`)**, `S/core/jobs.py:429-438` the
semantic-key replay check, `M/0001…sql:78` `semantic_key … UNIQUE`, `S/contracts/v2.py:206`
`PayoffDebt.debt_id`, `S/story/script_maker.py:64` the `_NS` convention,
`S/scheduling/service.py:199` `_w03_episode_cadence`; only docs commits have landed since, and
for v0.2 the sealing anchor was re-read at the current head: `S/contracts/v2.py:66-68`
`calculated_content_sha256` hashes the whole record minus the hash field itself — identity,
version and timestamps included — B1 §2.3's inherited seal and the premise of §2.1's split).
For v0.3 the round-2 cross-checks were re-read the same way: A1 §2.3's `gate_activations` carries
`binding_sha256` and the revision stamps and **no binding-document version or `content_sha256`**
(B5R2-4's premise); B1 §6 registers all four input models the extension-context addition touches —
`BibleStepInput`, `PromoteProfileStepInput`, `PlanEpisodeStepInput`, `SeasonCriticStepInput`
(B5R2-3); and phase-B §5.1 plans **one episode job at a time, in order**, while §7.1 gives a Revise
round's **last job** the critic enqueue (B5R2-1/B5R2-5).
**One pointer correction, recorded here**
(never a spec conflict): the task brief cites "lock order (A1 §7)" — A1 §7 is the
`require_workflow` inventory; the normative order is **phase-A §6 = A1 §9's table**, used
throughout this note.

**v0.5 re-verification (`46637e0`, 25 Nov — read-only).** *(v0.5 [2])* The applied migration tail is
**0083** — `0080_v3_story_documents.sql`, `0081_v3_generation_rounds.sql`, `0082_v3_llm_prompts.sql`,
`0083_v3_episode_story_bindings.sql` (B1's four; B2 and B3 added none; B4's brief allocates none) —
and `S/story_v3/` exists: B1's `reader.py`, `store.py`, `prompts.py`, `demands.py`; B2's `propose.py`,
`lock_gate.py`, `commands.py`, `screening.py`, `prompts_b2.py`; B3's `bible.py`, `bible_critic.py`,
`promote_profile.py`, `tiers.py`, `prompts_b3.py`. **Anchors that moved** (B2's seam code and A6b's
scheduler shifted lines; each re-read at this head): `S/workers/runtime.py:412` → the handler call
`:350`, the seam branch `:407-413`, `self._finish` `:426`; `S/core/jobs.py:1066` → `finish` `:1134`
(`finish_in` `:1168`); `S/core/jobs.py:429-438` (the semantic-key replay check) → the replay lives in
`enqueue` (`:510`; the lookup `:574-583`; `ON CONFLICT (semantic_key) DO NOTHING` `:699`) — `:429-438`
is now B2's `bind_replacement_factory` (`:431`); `S/story/script_maker.py:64` → `:65`;
`S/scheduling/service.py:199` → `:669` (its V1-only filter, `workflow_version = 'v1'`, at `:689`);
`S/contracts/v2.py:206` is the `PayoffDebt` class line and `debt_id` is `:207`. Unchanged:
`S/contracts/v2.py:66-68`, `M/0001_foundation.sql:78`, `S/story/script_maker.py:540-545`.
**Anchors this revision relies on that v0.4 did not carry:** `S/core/v3_gates.py` (`LOCK_FENCE_GATES
:232`, `finalize_scope_revision :279`, the callback `:479`, the single advance `:492`);
`S/core/v3_tracks.py` (`AVAILABLE_PLANNING_EDGES :89`, `fence :293`, `open_gate :575`,
`advance_planning :759`, `advance_planning_for_decision :857`, `create_v3_episodes_in :1160`,
`_attach_budget_at_story_lock :1256`); `S/core/v3_approvals.py` (`record_v3_decision :39`, the
target check `:57`); `S/core/jobs.py:663-689` (the admission fence every tracked enqueue runs);
`S/contracts/v3_story.py` (`CriticReportV3 :729`, `StoryLockBindingV3 :857`,
`verify_binding_continuity :883`, `SeasonCriticStepInput :1053`, `story_v3_semantic_key :1110` *(B5 build, 27 Nov, anchor fix at the
base `73cd50e` — B4's pins and round carrier moved them: `SeasonCriticStepInput :1104`, `story_v3_semantic_key :1161`)*);
`S/story_v3/lock_gate.py` (`_approve :125`, `_revise :223`, `build_b2_gate_registry :301` *(B5 build: `:126`, `:224`, `:302`)*);
`S/story_v3/commands.py` (`_reopen_action :237`); `S/story_v3/promote_profile.py`
(`complete_promoted_profile :394`, B5's join point `:456-458`); `S/story_v3/bible.py`
(`complete_bible :707`, the round-1 branch `:818` *(B5 build: `:717`, `:828` — B4's three pins in `_enqueue_episode_one`)*);
`S/story_v3/tiers.py` (`build_promotion_plan :217`,
`effective_tier_table :262`).

**Anchor refresh at the build base (B5 build, 27 Nov 2026; read-only sweep at `73cd50e`, facts only — no design change).** The brief's
surface table was checked by a scripted symbol sweep: 218 checks, 132 exact, 83 moved or new, 3 false misses (two parameters and an
import the sweep looked for as a definition). Every moved anchor below was re-read at its current line before use; the full table is
`b5-build-REPORT.md` "Anchor drift". The ones this note cites, as they read at `73cd50e`: `S/story_v3/prompts_b3.py`
`BIBLE_PROMPT_TEXT :345` (`:379` at `46637e0`; `render_bible_prompt :441`, `register_b3_prompts :1047` and the three pin resolvers
`:1072`/`:1077`/`:1082` are unchanged); `S/story_v3/bible.py` `_pinned_text :244-261`, the round-1 branch `:824-836`; the
three compositions' registration sites — `S/pipeline/world.py` (`register_b3_prompts(db) :660`, `register_b4_prompts(db) :663`,
`build_b2_gate_registry :664`, `build_b2_decision_service :724`), `S/api/compose.py` (`:139`, `:142`, `:143`, `StoryV3Service :155`)
and `S/pipeline/production.py` (`build_b2_decision_service :531`, `build_b2_gate_registry :538`, `register_b3_prompts(db) :562`,
`register_b4_prompts(db) :566` — B4 wired the production composition, as L23 asked to verify). Unchanged: `S/core/` in full
(`v3_gates.py`, `v3_approvals.py`, `v3_tracks.py`, `jobs.py`), `S/workers/runtime.py`, `S/llm/step.py`'s named functions (its
`_REFUSAL_TO_DEFER` is `:71`), `S/story_v3/commands.py`, `promote_profile.py`, `tiers.py`, `store.py`, `reader.py`, `demands.py`,
`prompts.py`, `S/review/v3_api.py`, `S/review/v3_progress.py` and `S/api/serve.py :65-84`.

---

## 0. Scope, prerequisites, migration allocation

**B5 builds** (phase-B §11 B5 row): the season critic + repair + closure revalidation (§5.2/§5.5);
the demand list (§4.3); `StoryLockBindingV3` finalization; **the lock-approval provenance
(B5R2-4, §2.1, migration B-6)**; the STORY LOCK handler + episode rows + bindings — **the season
branch only (the extension branch is post-pilot B7 — OB-12/PB-7)**; **tier revalidation through the
`TIER`-targeted STORY LOCK Revise (C-M3, PB-5 — the standalone `edit_tier` is cut, OB-13)**; the
season critic prompt (PB-6); `reopen_v3_gate` at the
STORY LOCK gate (PB-14). Gate rows: **B-T7..B-T10** (§10; B-T11 is B7's — OB-12).

**B5 does not build:** any episode planning handler (B4), any promotion job handler (B3), the LOCK
gate (B2), the UI (B6), the D5 seam itself (B2 shipped it; B5 adds its joins), any C/E/F consumer.

**Prerequisites:** A0–A3 and B1–B4 shipped and accepted (B4 is B5's direct predecessor: the last
episode's completion enqueues `story_v3.season_critic` — B1 §6 registered the type, C-M20). A2
v1.3 is **parked** (operator-authorized R4 pending); B5 consumes its facts as written and records
the dependency in §13 (OQ-5) — if R4 moves A2 §4/§5 shapes, B5's §5/§8 rows shift with them.

**Migration allocation (B1 §0 discipline; symbolic, expected 0084 — OB-5).** B1 allocated
B-1..B-4 (expected 0080–0083) and B1 §12 OQ-6 explicitly leaves the extension authorization's table
to a later note: "its note allocates it (first B-number after B4's needs)" — with OB-12 that note
is **B7's**, not B5's. B2–B4 allocate no migrations
(their notes carry none), so B5 allocates one:

| # | Expected | File | Purpose |
|---|----------|------|---------|
| **B-6** | 0084 | `0084_v3_lock_approval_provenance.sql` | The append-only **lock-approval provenance** — the approved activation durably bound to the exact binding-document `(record_id, version, content_sha256)` and its separate `binding_sha256` (B5R2-4; §2.1) |

**B-5 (the extension authorization) is cut with the extension branch (OB-12)** — B7 allocates it.
Each row is one purpose and creates only new objects (B-6 references A1 0030's `gate_activations`
and `approval_events` — landed before any B build starts). Guard pattern per B1 §1:
`md_forbid_mutation` (UPDATE+DELETE), statement TRUNCATE refusal and the integer-number guard via
the 0026-style DO loop; `EXPECTED_TABLES` grows by the name. The builder re-audits the tail at
build time and allocates contiguously; if A/B allocations shift, B-6's number shifts with them
(purpose and order do not); applied bytes are never edited.

*(v0.5 [3], at `46637e0`.)* B1 shipped B-1..B-4 exactly as allocated — `0080_v3_story_documents.sql`,
`0081_v3_generation_rounds.sql`, `0082_v3_llm_prompts.sql`, `0083_v3_episode_story_bindings.sql` — B2
and B3 shipped none and B4's accepted brief allocates none, so **0084 is free for B-6** at this head
(`git ls-files microdrama | grep -E 'migrations/[0-9]' | sort | tail -4` ends `0080..0083`; B5
re-audits at its Step 0). **B-6 follows 0083's as-shipped shape:** a header comment naming the package
and the purpose; `CREATE TABLE` with its CHECKs; `CREATE TRIGGER <table>_append_only BEFORE UPDATE OR
DELETE … EXECUTE FUNCTION md_forbid_mutation()` (`M/0083…sql:24`); the 0026/0031-style `DO` loop adding
the statement TRUNCATE refusal (`<table>_no_truncate`) and `md_forbid_non_integer_numbers` on INSERT OR
UPDATE (`M/0083…sql:26-31`). **B1's migration tests** are the pattern: `X/integration/persistence/
test_migrations.py` — `EXPECTED_TABLES` (`:35`; B1's four at `:138-142`), the applied-version lists
(fifteen sites in that file name `0083`, plus `test_season_owner_migration.py:134` and
`test_t045_finality_migration.py:99`, `:347`), the populated-upgrade case
(`test_b1_populated_v1_v2_upgrade_through_b1`, `:2205`) and the direct-SQL DDL cases
(`test_b1_counter_registry_and_bindings_ddl`, `:2479`); `X/integration/persistence/test_migrations.py`'s
`EXPECTED_TABLES` gains the table **for the migration tests**; `…/test_schema_catalog.py` **discovers the public tables
from the catalog itself** (`_catalog`, `:22-27`), independently of
`EXPECTED_TABLES`, and so covers the new table with no edit, verifying its guards (`:51`, `:57`, `:65`) *(25 Nov critique
[c1]; v0.5 said it "covers every `EXPECTED_TABLES` member automatically")*. `X/lock_tracer.py`'s `L27_GUARDED_TABLES`
(`:88-96`) carries B1's three tables. *(B5 build, P1 — 27 Nov 2026, [b5-1] facts only.)* **0084 is taken by B-6:** `M/0084_v3_lock_approval_provenance.sql`, the §2.1 DDL
verbatim in 0083's as-shipped shape (the header comment, `CREATE TABLE` with its CHECKs, the `…_append_only` trigger, the DO loop's
statement TRUNCATE refusal and `md_forbid_non_integer_numbers`). `X/integration/persistence/test_migrations.py`: `EXPECTED_TABLES`
gains the table; the fifteen sites that named `0083` and the three in `test_season_owner_migration.py` / `test_t045_finality_migration.py`
now also name `0084`; a `# --- B5 (0084)` section adds `test_b5_populated_v1_v2_upgrade_through_0084` (the populated upgrade FROM AN ALREADY
POPULATED 0083 DATABASE: only 0084 applies, every pre-existing row and the 0001–0083 checksums byte-identical) and
`test_b5_lock_approval_provenance_ddl_guards`. After P1 the B1 tests sit at `test_b1_populated_v1_v2_upgrade_through_b1` `:2226`,
`test_b1_v3_story_documents_ddl_guards` `:2391`, `test_b1_counter_registry_and_bindings_ddl` `:2500` (they were `:2205`, `:2370`,
`:2479` at `46637e0`). **No fractional-`version` refusal is proved** (the column type is the guarantee; the catalog check proves the
type and the enabled trigger) — the [c10] note below stands.

**Two facts against the DDL in §2.1:** `id uuid PRIMARY KEY` has
no default, so the writer mints it (A1's recorder's convention, `uuid.uuid4()`); and the two FK
parents exist — `gate_activations` (`M/0030_v3_tracks_and_gates.sql:68`) and `approval_events`
(`M/0002_story_and_approvals.sql:181`).

**Deviations considered (the B1/C-N22 checklist): none.** Every mechanism below rides A1/A2/B1
primitives as specced. The two places the spec was silent were §13 open questions in v0.1; the
round-1 rulings resolved them inside the accepted contracts — the extension's first planning
enqueue (B7's now, OB-12) was the adopted atomic enqueue, recorded as a **D6 register row** against
B1 §7's inherited
`J: none` (a new register row, never a silent edit; v0.3 §5.3, §8, §13 OQ-1), and the binding-member
encodings are pinned by the §2.1 hash split and the §5.2 snapshot (§13 OQ-4). The round-2 rulings
add two registered deltas of the same kind: the **lock-approval provenance** is a new B-owned
append-only table (migration B-6, §2.1 — B5R2-4: A1's activation row stores no document version,
and B never edits an A table's enforced shape), and the input-model register row now covers **all
four affected inputs** (B5R2-3). The A2-parked items (OQ-2/OQ-3/OQ-5) stay open questions —
recorded, not resolved.

## 1. The season critic (`story_v3.season_critic`, B5's handler)

New module `S/story_v3/season_critic.py`. Job type, input model (`SeasonCriticStepInput`:
`round`, `generation_round`, the frozen intake ref, **repair origin + authorized episode set**,
PB-4 — B1 §6), queue (PRODUCTION) and registration are B1's, already landed; B5 ships the handler.

**Call sites** (every enqueue is a D5-seam continuation join, phase-B §7.1; B1 §6 registered the
type so B4 could enqueue it before B5 existed):
1. the round's last `plan_episode` completion (B4's join enqueues it; B5's handler consumes it);
2. the last repair re-plan's completion (§1.4 below);
3. a STORY LOCK Revise round's **last asynchronous member** (origin `human-revise`, phase-B
   §5.3/§7.1) — the round's **sole** critic enqueue whenever asynchronous regeneration members
   exist; only a tier-only round (no asynchronous members) enqueues it directly in the decision
   transaction (§3.2, B5R2-5).

*(v0.5 [4] — B4's brief as accepted 25 Nov; B4 is unbuilt, so its builder re-verifies each pin at
Step 0.)* B4's **terminal continuation** enqueues this job at critic round 1 with `logical_work_id =
season-critic:<scope>`, semantic key `story_v3.season_critic:<scope>:r1:g<gen>`, the scope's real
intake ref, the held row's content revision, `repair_origin=None` and an empty set — **unpinned**
(`SeasonCriticStepInput` carries no `prompt_ref`, `S/contracts/v3_story.py:1053-1069` — `:1104-1120` at the build base). B5 adds the pin
(additive and optional, as B3 and B4 did; B5's handler refuses a missing one) and stamps it at that
site. **The join B4 builds:** a round's members are the scope's `plan_episode` jobs that share the
completing job's `causation_id` (the initial round's cause is B3's bible job; a later round's is a
Revise's approval event or a season-critic job); `PlanEpisodeStepInput` gains a two-field round carrier
(`repair_origin`, `authorized_episode_numbers` — both or neither); the member ledger reads, per episode
of the round's set, the persisted jobs (any SUCCEEDED → done; else any FAILED or CANCELLED → blocked;
else any live → pending; else not yet enqueued); every member done → the terminal continuation; a
later round's continuation carries the round's own origin and set at the **next** critic round,
resolved by ONE named function (default: one past the scope's highest existing critic round) **that B5
may replace**. B5 owns every producer of a later round. **The continuity shape the §6.2 rules and the
§4 revalidation read:** `ContinuityStateV3(n)` is **derived** (`derive_continuity(previous, pack,
bible)`), never model-written, and names `source_pack_version`/`source_pack_sha256` of the pack just
written; every pack version has exactly one continuity version, written in the same completion; the
deterministic episode critic is B4's pure `S/story_v3/episode_critic.py`, which the §6.1 re-check
imports. **The B-T6 split** is recorded in §10.

**Handler phases (B5-5: the resumable external call never runs inside the completion
transaction).** A0's step protocol commits durable intent before submission and can return waits
across executions (phase-A0 §5.1), while D5 is the **completion** transaction — so the season
critic runs in two phases:

- **Phase 1 — the LLM pass, outside any completion transaction.** One `LlmStep.ensure` (Opus,
  phase-B §5.2) whose step input carries the pinned `prompt_ref` (prompt ID + version + sha256;
  §1.5, phase-B §7.4 — A0's `FrozenLlmCall` is unchanged, OB-3) and is
  persisted as canonical text **before any POST**. A0's outcome mappings are preserved verbatim:
  `LlmWait` → `WaitExternal`; `LlmDeferred` → `Deferred` (the track projects
  `WAITING_QUOTA`/`WAITING_PROVIDER` through `track_waits`); `LlmBlocked` → `Failed
  ("LLM_BLOCKED")`; `LlmLeaseLost` → no finish — the janitor quarantines and phase-A0 §5.3's
  reconciler resolves the durable operation under its own authority. **Phase 1 performs no
  completion-transaction write.**
- **Phase 2 — the D5 completion transaction, entered only on valid completion** (phase-B §2.4 D5,
  B1 §5; **mechanism as pinned by OB-1**): acquire the scope track FOR UPDATE **before** job locks
  — `season_tracks` (then `season_extensions` when the scope is an extension — B7's, OB-12);
  validate fence,
  lease and the frozen inputs; then the steps below — outputs, the handler's own successful
  completion (its own job row via `finish_in`), and the join evaluation — all atomic. The runtime
  records `CompletedInTransaction` and does not finish the job again
  (`S/workers/runtime.py:412`; `S/core/jobs.py:1066`; OB-9).

1. **The deterministic season checks** (phase-B §6.2), pure functions over the scope's **current**
   documents loaded under the held lock: every §6.1 rule re-checked against the final set; the
   impossible-wardrobe-day rule through `WARDROBE_CHANGE` effects; debts matched by stable
   `PayoffDebt.debt_id` (`S/contracts/v2.py:206`) through `PAYOFF_SETTLEMENT` effects; unknown
   `debt_id` references CRITICAL (PB5-5); seam `status` **derived** from settlement effects, never
   a stored label (C-M9/PB-12); the episode-count authority check. Findings persist as a new
   version of `critic:<scope>:season`.
2. **The phase-1 LLM findings merge into that findings version:** character drift against the
   drift exclusions, psychology resets, weak escalation, payoff timing.
3. **Round persistence before any re-plan** (PB-4): the round's `origin` (`automatic` |
   `human-revise`) and its **authorized episode set** persist with the findings version — the
   continuation never regenerates a unit the round's persisted origin does not authorize.
   *(v0.5 [5]: `CriticReportV3` as shipped carries `scope`, `episode_number` and `findings` only —
   `S/contracts/v3_story.py:729-746`; `CriticFindingV3` carries `severity`, `rule_id`, `target`,
   `evidence` (`:722-725`). Where the round facts persist is open ruling OR-2.)*
4. **Repair policy:** for findings that name packs, at most 2 repair rounds (C-M2). The initial
   `automatic` round may re-plan the **earliest** named episode and every later episode whose
   continuity input changed (§4), **at most 6 episodes per round**; a round that would exceed 6
   stops: the finding is recorded with an **impact preview** (the episodes that would re-plan) and
   the flow continues to finalization — the gate opens with the finding and preview, Approve's
   callback blocker refuses while the CRITICAL is open, Revise and Reject stay usable (PB-11), and
   the operator decides. *(v0.5 [12]: which later episodes "changed" is known only after each
   re-plan, so the reading of "a round that would exceed 6 stops" is open ruling OR-4.)* **After a human Revise the critic reports newly invalid dependents
   without regenerating them** (§4); `human-revise` rounds regenerate exactly the noted units.
   While a repair round runs, tab 3's wait state shows the blast radius (B6 consumes the
   projection; phase-B §5.2 step 3).
5. **Continuation join:** re-plans enqueue through the continuation idiom (`replaces_job_id` under
   the unchanged `logical_work_id` `plan:<scope>:<n>`; semantic keys carry round + generation
   round, so a deliberate re-plan never dedupes to a no-op — C-M1, B1 §6); the last repair
   re-plan's completion enqueues the next season-critic round; after the final round — tier
   promotion (B3's deterministic promotion over the effective profiles), **one
   `story_v3.promote_profile` job per promoted role** (C-M12; B3's handler), and **the last one to
   complete runs finalization inline (§2); the season critic itself finalizes inline when no
   promotions are pending** (phase-B §7.1). No quarantined work enqueues anything (A3 §3.4).

**Failure handling.** Invalid LLM output is a **content attempt, never a repair round** (B5-5):
a new `logical_call_id`, **1 initial + 2 repair = 3 content attempts** (C-N9), then the job
fails → `BLOCKED (failed)`. Content attempts never touch the two-round/six-episode episode-repair
budget — that budget counts origin-tagged repair rounds only (PB-4). Transport recovery retains
the call identity (phase-B §7.4); content retries **retain the critic round and episode-repair
counters**. **Rounds are the unit of retry** (C-M5/PB-2):
the operator's retry re-runs the failed round only, from its earliest failed episode, **as a
replacement job with a fresh execution-attempt key** (semantic key + the advanced generation-round
identity, B1 §2.4) **under the unchanged `logical_work_id`; successful members of the failed round
are retained**; **a retry never resets the repair counters** — the two-round/six-episode budget is
consumed per origin-tagged round (PB-4). Completed packs are kept (stable pack and demand IDs make
them safe); tab 3 labels per-pack version status during a round (C-M5).

**On an extension scope (B7, post-pilot — OB-12; design preserved for B7)** the same handler runs
with `planning_scope_id = extension_id` and the
§6.2 reinterpretations (C-M8): the episode-count authority is the **authorization's recorded
appended range and cumulative count** (§5) — never a count inferred from a monetary cap; the §6.1
"final set" re-check covers **the extension's packs only**; "seam thread resolved in the finale" is
CRITICAL **only when the thread's explicit `reserves_growth` is set** (PB-12).

**Acceptance anchor:** B-T7 (every injected defect fired through typed-effect derivation; the
six/seven repair-membership boundary), B-T10 (post-Revise reporting without regeneration).

### 1.5 The season critic prompt (PB-6)

One prompt, `story_v3.season_critic`, owned by **B5**: a module constant in
`S/story_v3/prompts_season_critic.py` *(B5 build [b5-2]: built as `S/story_v3/prompts_b5.py`, holding both B5 prompts — the paragraph below §1.5's end)*, registered at composition into B1's registry
(`v3_llm_prompts`, B1 §2.5) with `owner_package = 'B5'` (inside the table's CHECK vocabulary),
`version = 1`, and the **calculated** SHA-256 of the canonical encoding (UTF-8, NFC, `\n` —
B1-12: no hand-written hash). `resolve_prompt` resolves **by the pinned version** and re-verifies
text/hash agreement on every read; every `FrozenLlmCall` in B5's tests has its job's step input
carrying this registration's `prompt_ref`, and re-rendering reproduces `prompt_text` byte-for-byte
(B-T6's clause, extended to B5's calls — OB-3). A text change is `version + 1`, never an
edit.

*(B5 build, P2 — 27 Nov 2026, as built; four pins the note left open, facts only — no design change.)*

- **[b5-2] The module.** Both B5 prompts live in one module, `S/story_v3/prompts_b5.py` (the note named
  `prompts_season_critic.py` for one prompt; OR-3 A makes B5 own two, and each package keeps its prompts in one module —
  `prompts_b3.py`, `prompts_b4.py`). `register_b5_prompts(db)` registers both, `owner_package='B5'`, at each of the three
  compositions' registration sites beside `register_b4_prompts(db)`: `S/pipeline/world.py`, `S/api/compose.py` and
  `S/pipeline/production.py`.
- **[b5-3] The second prompt (OR-3 A): `story_v3.bible_revision`, version 1**, call marker `[call: story_v3.bible_revision]`,
  call ids `story-v3-bible-revision:<scope>:r<round>:g<gen>:a<attempt>`. Its render carries the notes that target the sections or
  the seam (each its own `note N:` section: key, targets, body), the CURRENT bodies of exactly the noted sections (`section N:` →
  `section_path`, `current body`), the CURRENT SEAM block's threads and one trusted line `revise seam: true|false`; it returns
  only the revised parts — `{"sections": [{section_path, body}], "seam": {"threads": […]}}` — whose two sub-schemas are B3's
  frozen bible schema's own section item and seam, referenced from `prompts_b3._BIBLE_SCHEMA` (never re-declared). The render
  refuses: no note, a note that targets nothing, a missing seam, a section no note names or listed twice, nothing to regenerate.
  B3's registered v1 text and row are untouched.
- **[b5-4] What the season critic prompt carries per pack, and its size bound** (a pending-ruling default). Per episode, its own
  `episode N:` section — titles (160 characters each), synopsis (600), the scenes' story day, local time, location and cast (200
  each), the psychology entries (start → end, 150 a state, at most 6), the reveals (at most 8 ids of 60), the debts the pack's
  typed `PAYOFF_SETTLEMENT` effects settle (at most 6), promise (360), payoff-debt lines (at most 3 × 240), escalation (360) and
  the cliffhanger beat's text (360) — never every line, never a version, hash or record id. Beside them: the season plan (B4's
  `season_plan_text`), the cast with psychology by story state and drift exclusions (B4's `cast_text`), the extras roles' keys, the
  ledger (the promise, each debt by `debt_id` with its due episode, each escalation — a debt's STORED status label is not
  rendered), the seam (B4's `_seam_text` — no status label) and the previous attempt's findings. Bounds: an episode's outline at
  most 7,000 characters, the whole prompt at most 250,000; a clip appends ` …`, and the render refuses to exceed either (never a
  silently shortened season). **The finding's target is typed** — `{kind: episode|debt|character|section|seam_thread, ref?,
  episode_number?}` — so the handler can refuse a target the scope does not have by name.
- **[b5-5] The pin on B4's terminal continuation.** `SeasonCriticStepInput.prompt_ref` (optional, so pre-B5 payloads stay valid)
  is stamped at `episode_join.py::_enqueue_season_critic` from the registry; a composition that never registered B5's prompts
  answers `NotFound` there, never an unpinned job. B4's two absence pins flipped to presence pins.

*(B5 build, P6 — 28 Nov 2026, as built; the handler §1 pins, facts only — no design change.)*

- **[b5-21] The handler as built** (`S/story_v3/season_critic.py`). **The read phase** (`critic_request`) reads the pin by its pinned
  version, the hash-pinned intake, and the scope's current records through `finalization.load_finalization_inputs(...,
  require_season_report=False)` — the same read finalization makes; the prompt's name index is B4's own
  `episode_assembly.build_cast_index(...).names` (characters, extras roles and locations). **The LLM finding's target is validated
  BY NAME** (`llm_season_findings`): `episode` needs an `episode_number` inside the LOCK authority's count and persists as
  `CriticTargetV3(kind="pack", ref="<n>")`; `debt`, `character`, `section` and `seam_thread` need a `ref` the bound ledger, the cast
  (promoted roles included), the current bible's sections or the seam actually hold, and persist as `(kind="season", ref)` — the
  episode a non-episode target names rides its evidence. Anything else is an invalid content attempt with one NAMED error per
  fault (`SeasonCriticOutputInvalid`), never a guessed target. **Phase 1** is the content-attempt ladder outside any completion
  transaction (1 initial + 2 repair); a gateway-invalid document and an unknown target are both invalid attempts; after three the
  job fails `SEASON_CRITIC_INVALID` → `BLOCKED (failed)`. **Phase 2** (`complete_season_critic`) takes `#2a` → the fence → `#4` →
  `#5` `finish_in` → the report → the read-back; its job result carries the round facts (OR-2 A): `round`, `generation_round`,
  `repair_origin`, `authorized_episode_numbers`, `critic_version`, `attempts`, `findings`. **A season that changed while the call
  was in flight is refused twice:** first by A0's idempotency rule — the critic renders every episode, so the poll would re-freeze
  different bytes under the same `logical_call_id` (`IdempotencyConflict`; the job goes `NEEDS_RECONCILIATION` with its call in
  flight and is recorded `FAILED` only after the reconciler settled it); behind it the completion's own standing check (the bible,
  the packs and the seam must still be the records the prompt rendered over — `SeasonChangedInFlight`,
  `SEASON_CRITIC_INPUT_CHANGED`) covers a change that leaves the bytes alone. Either way nothing is written and the operator's
  Retry — a replacement at a fresh generation identity — critiques the season that stands then. **The replacement**
  (`enqueue_critic_replacement`, bound in the two compositions that bind story factories) keeps the SAME critic round, origin and
  authorized set and the failed job's `causation_id`. **Composition:** the handler rides the composed story step; `world.runtime`'s
  `v3_job_types` declares the type — B4's own chains (`b4_support.composed_plan`, `test_b4_end_to_end._composed`) now compose it
  out, and B5's tests use `b5_support.composed`.

*(B5 build, P7 — 28 Nov 2026, as built; the continuation joins — §1 steps 3–5 and §4's [b5-10] — facts only, no design
change.)*

- **[b5-22] The joins' module, and where the round facts persist (OR-2 A).** `S/story_v3/season_join.py`. In the job rows of the same
  transaction: the critic job's `Succeeded.result.continuation` is `{"kind": "repair", "episode_number", "authorized_episode_numbers"}` or
  `{"kind": "promotions" | "finalization", "reason", "bible_round", "character_keys"}`, beside `finalization` (the finalization facts, or
  `null`); a profile job's `Succeeded.result.round_join` is `no_b5_round` | `pending` | `blocked` | `finalizing`, beside `finalization`; a
  repair member's `Succeeded.result.repair_decision` is `{"kind": member | critic | over_cap, "member", "preview",
  "authorized_episode_numbers"}` — present on `automatic` members only. The read model (P12) and the next critic read these back; nothing
  is recomputed from a guess.
- **[b5-23] What the critic's completion continues with** (`critic_outcome`). A `human-revise` round settles (`SETTLE_HUMAN`); a round whose
  cause is the re-plan that stopped an automatic round at its cap settles (`SETTLE_OVER_CAP` — `caused_over_cap` reads the persisted
  decision through the critic's CAUSE); a round naming no pack in a CRITICAL finding settles (`SETTLE_CLEAN`); with the budget spent it
  settles (`SETTLE_BUDGET`): `automatic_rounds_used` = the scope's SUCCEEDED `story_v3.season_critic` jobs whose carrier says
  `automatic`, plus the completing one — so at most TWO automatic repair rounds run, and a failed critic's replacement never counts
  twice. Otherwise ONE repair round starts at the earliest named episode (C-M2, PB-4). A settled round then plans the promotions over the
  current packs and the already-promoted keys (B3's `build_promotion_plan`); an empty plan finalizes inline in the critic's own
  completion.
- **[b5-24] The repair round's first member** (`enqueue_repair_member`): B4's own `_enqueue_member` — one formula for the planning round, the
  key and the carrier — with the carrier (`automatic`, the ceiling `e..min(e+5, N)`) and `causation_id` = the critic job's id: the round's
  identity, which every member this round enqueues then shares.
- **[b5-25] The promotion caller** (`enqueue_promotions`): one `story_v3.promote_profile` job per planned entry, B3's reference shape —
  `round` = the bible's producing round, `causation_id` = the critic job's id, the work id `profile:<scope>:<key>` and B3's semantic key.
  Idempotent per (role, producing round, generation identity): a job already standing under the same key is not enqueued twice (the fan-in
  that owns it finalizes). One exception, fail closed: a job CANCELLED for stale content has no Retry path, so a later round never dedupes
  onto it — the scope's generation identity advances once and the job stands under a fresh key.
- **[b5-26] Where a tier-only bible version's producing-round association is recorded** (the brief's pending item — no table, no record
  field): an additive optional step-input carrier, `_BibleProvenanceFields` (`bible_version_written`, `bible_producing_round`; both or
  neither) on `PlanEpisodeStepInput` and `SeasonCriticStepInput`. The decision transaction that writes a tier-only bible version stamps the
  pair on the round's first job; the join propagates it to every later member and to the terminal critic.
  `bible_producing_round(tx, scope=, bible_version=)` answers: (1) the round of the SUCCEEDED `story_v3.bible` job whose result names
  EXACTLY that version; (2) else the recorded association — the predecessor's producing round, inherited; (3) else the named error
  `the current bible version has no producing round` — never a round read from a job that names another version, never a guess.
- **[b5-27] The promote fan-in and the `#4` predicate** (`complete_promoted_profile`, B3's completion extended at its named seam point). The
  round's members are the scope's `story_v3.promote_profile` jobs sharing the completing job's `causation_id` when that cause is a
  season-critic job (`profile_round_cause`); a job with no such cause is `no_b5_round` and completes exactly as B3 built it. The ledger
  (`read_promotion_ledger`) folds by `logical_work_id`: DONE only when a SUCCEEDED job's result names a profile version that is installed
  (a Retry's replacement counts for the failed job it replaces); else FAILED or CANCELLED → blocked; else pending. **"May finalize"** is a
  plain read of the round's OTHER members under the already-held `#2a` row, BEFORE any job lock; `#4` (`seasons` FOR UPDATE) is taken
  only when it reads finalizing (LO-1); after `finish_in` and the read-back the authoritative read re-evaluates, and the last member runs
  `finalization.finalize_in` inline. A completion that became finalizable without `#4` fails closed (`Conflict`) rather than take rank 4
  after rank 5. The fault probe (`fault="before-commit"`) sits BELOW the join.
- **[b5-28] The ONE join's automatic branch** (`episode_join.continue_repair`, reached from B4's `continue_round` — B4's rule is untouched
  for the initial and the `human-revise` rounds). The ledger is read over the round's ENQUEUED members (`enqueued_members`: the distinct
  episode numbers of the cause's plan jobs) — never over the ceiling, a survivor being no member. Any PENDING or BLOCKED member continues
  nothing (B-T6 k); else the completing member's persisted decision names the one continuation: `member` → B4's `_enqueue_member`,
  `critic` or `over_cap` → `_enqueue_season_critic` (the terminal's `causation_id` = the completing member's job id). A production round is
  SERIAL (one live member); should two members of one automatic round ever stand side by side, they are waited for as B4's join waits and
  the LAST completion carries the round's one terminal — in either order, so the critic never reads past a live member of its own round.
  The decision itself (`stopping_decision`) is made under the held `#2a` row BEFORE the finish, over the candidate this completion is
  about to install and every other pack current on record.

*(B5 build, P8 — 28 Nov 2026, as built; the STORY LOCK handler §3 and the reopen §7 — facts only, no design change.)*

- **[b5-29] The handler as built** (`S/story_v3/story_lock.py`). `binding()` refuses a non-null `extension_id` FIRST
  (`GATE_NOT_READY`), then recomputes the §2.1 hash through P5's `current_binding` over the scope's CURRENT records — a record that
  does not resolve is a named `GATE_NOT_READY` ("the STORY LOCK binding cannot be recomputed: …"). The units, in this order:
  one `EPISODE_PLAN` per pack (`v3_story_record_id("episode", scope, str(n))`), one `BIBLE_SECTION` per section of the current
  bible in its own order (`("bible-section", scope, section_path)`), the `SEAM` (`("seam", scope)`), one `TIER` per key of the
  effective tier table, sorted (`("tier", scope, character_key)`) — `unit_index`. `conditions()` returns `[]`. **Approve**, in
  order: (a) no open CRITICAL in the CURRENT season report — `GATE_NOT_READY("… open CRITICAL findings …", blockers=[…])`;
  (b) the activation's hash is the recomputed one AND the binding DOCUMENT under the scope's current fence has that member hash
  (`document_binding_sha256`); (c) the document's tier table equals the effective table (re-asserted, not re-derived); then the
  bound packs — read at the versions the document names, each the scope's current pack — are exactly `1..N`, N the LOCK
  authority's; `create_v3_episodes_in(count=N, binding_count=len(bound packs), binding_hash=…, now, correlation_id)` at the
  helper's DEFAULT caps (the callback passes none); one `v3_episode_story_bindings` row per episode (`content_revision` = the new
  track's fence read back, zero; `story_lock_scope_revision = binding.decision_revision`, the pre-decision revision r); every new
  episode read through `read_episode_story` (a `v3` view over its bound pack) in the same transaction;
  `advance_planning_for_decision(PLANNED → STORY_LOCKED)`; `record_lock_approval(…)`; then the CD7 enqueue (P9). A refusal
  anywhere rolls the whole decision back. The test-only probes (`fault`): after the attach, after the binding rows, after the
  provenance row (and after the CD7 enqueue — P9). The callback's `1..N` check is the SECOND line behind `binding()`: through the
  real service the recomputed binding refuses a pack set that is not `1..N` before anything is recorded.
- **[b5-30] The Revise refusals as built** (`parse_revise`): every note names at least one target — the untargeted note of a
  mixed command refuses the whole decision (`SchemaInvalid`, `note_keys`); a note that names a `TIER` target names tiers ONLY, and
  its body is the requested tier as the bare value (whitespace-trimmed; `PRINCIPAL`, `SUPPORTING`, `EXTRA`); two tier notes asking
  different tiers for one key are refused (`character_key`, `tiers`); two notes on one unit are allowed — it regenerates once.
  **Until the round's members ship, a Revise that passes every check is refused whole (`NOT_AVAILABLE`)** — fail closed, no note
  recorded and dropped; the tier-revalidation and the Revise-round packages replace that line.
- **[b5-31] The registration**: `register_story_lock_handler(registry, tracks, jobs, db, clock=)` registers the handler in the
  SAME production registry that carries B2's LOCK handler and re-runs the production boundary — at each of the three
  `build_b2_gate_registry(...)` sites (`S/pipeline/world.py`, `S/api/compose.py`, `S/pipeline/production.py`; the production
  composition now builds its registry in a local). `S/api/serve.py` is unedited.
- **[b5-32] The reopen as built** (`commands.py::_reopen_action`, B2's): the owner probe is a plain read BEFORE the track lock;
  guard (a) admits `SEASON_CONCEPT` and `STORY_LOCK`, each re-entering at its own planning state (`PROPOSED`, `PLANNED`); guard (e)
  at STORY LOCK refuses while any `story_v3.plan_episode`, `story_v3.bible`, `story_v3.season_critic` or
  `story_v3.promote_profile` job of the scope is `QUEUED`, `RUNNING`, `WAITING_EXTERNAL`, `RETRY_WAIT` or `NEEDS_RECONCILIATION`
  (the round's last member re-opens the gate itself); the effect asks the REGISTRY for the gate's handler and recomputes the
  binding through it (B2 built a `SeasonConceptLockHandler` directly). B2's reopen tests are green unedited.
- **[b5-33] The CD7 seam as built (OR-1 A; P9 — the ruling's one authorized edit to A1/A3 seam code).** `S/core/jobs.py`: `LockApproval` (a frozen dataclass — the scope, its content revision on the locked row, the activation, the approval event) and one additive, default-off keyword on `JobService.enqueue`, `lock_approval=None`. With the context of the SAME scope and `expected == context.content_revision + 1`, `_prove_lock_approval` proves the context against the rows THIS transaction wrote (the approval row, its `DECIDED` activation event, an `APPROVE` on a gate of `LOCK_FENCE_GATES`, for that scope) and the fence then runs at the context's revision — the scope's current one, which keeps the ancestor SHARE and the cancellation check. Every other `+1` is "a fence value from the future" as before. `S/core/v3_gates.py`: `GateBinding.lock_approval` (default `None`), set only by A1's decision at its step 8 for an `APPROVE` on a `LOCK_FENCE_GATES` gate — the callback receives it through the binding it already takes. The Approve's `_enqueue_casting` is its last step, after the provenance row: ONE `jobs.enqueue` of `cast_v3.enter_casting`, only while `JOB_SPECS_BY_TYPE` registers the type — the payload validated by the REGISTERED spec's own input model over `{season_id, track: "planning", expected_content_revision}`, `logical_work_id = enter-casting:<scope>`, the semantic key `enter-casting:<scope>:<content_revision>` (the key and the fence carry the post-Approve revision), `causation_id` = the approval event. Without C's registration nothing is enqueued. The probe `fault="cd7"` is OB-11's fourth crash point. A1's and A3's suites are green UNEDITED (`b5-build-REPORT.md`, P9).
- **[b5-34] The CD7 INSERT in the lock order (P9).** Inside the Approve it is the row's `#5` — after the binding INSERTs and the provenance INSERT — and its fence takes the scope's rows SHARE, RE-ENTRANT on the `#2a` row the decision already holds (the tracer's Approve-chain case carries it with no LO-1/LO-5 event). No rank row and no guard row is added. A fact for C, not a proposal: another scope's tracked work is never enqueued inside a decision — its fence would take THAT scope's track lock after this scope's season row, an LO-1 inversion (the tracer refuses it; P9's context case probes the cross-scope refusal in its own transaction).

*(B5 build, P10 — 28 Nov 2026, as built; the tier Revise §3.2/§6 and the round's producers — facts and build pins, no design
change.)*

- **[b5-35] The Revise callback's round as built** (`story_lock.StoryLockHandler._revise`, on the decision's own transaction after
  A1's recorder wrote the approval row, the notes and the `DECIDED` event). In order: (1) `parse_revise`; (2) the lifecycle guard
  (PB5-1): any `story_v3.plan_episode`, `story_v3.bible`, `story_v3.season_critic` or `story_v3.promote_profile` job of the scope
  that is `QUEUED`, `RUNNING`, `WAITING_EXTERNAL`, `RETRY_WAIT` or `NEEDS_RECONCILIATION` refuses (`GATE_NOT_READY` — the round's
  last member re-opens the gate itself; `revise_round.live_member`); (3) **the TIERS, synchronously**: `tiers.apply_tier_update`
  per key, in key order — a refusal is re-raised as `SchemaInvalid(message, **details)`, so the WHOLE decision is refused and
  rolls back; (4) **the asynchronous members**: the decision enqueues ONLY the round's FIRST member, `causation_id` = the approval
  event (the round's identity) — the scoped `story_v3.bible` job when a note names a bible section or the seam (P11), else the
  lowest noted pack through B4's own `episode_join._enqueue_member` (the template `revise_round.plan_template`: origin
  `human-revise`, the noted episodes ascending as the authorized set, the revision carrier, the scope's CURRENT bible version —
  a tier-only one included — and the provenance pair when the decision wrote a bible version); **a tier-only Revise enqueues the
  `human-revise` season critic itself** (`episode_join.enqueue_critic_round`: the join's own terminal enqueue — critic-round
  resolver, key, carrier and pin — made callable from the decision transaction; authorized set empty). Each later member is
  enqueued by the ONE join at its predecessor's completion, exactly as B4 built it for a carried round; the terminal critic's
  cause is the last member's id. The successor activation opens at the finalization after the round. **No fail-closed
  `NOT_AVAILABLE` line remains in `_revise`.**
- **[b5-36] `tiers.apply_tier_update(tx, store=, scope, character_key, tier, bible, packs, seam, episode_count, profiles, keys,
  now)`** — the shared internal tier-update/revalidation operation (PB-5), its one pilot entry the `TIER`-targeted Revise. **The
  override persists as a NEW VERSION of the document that already carries the key's tier**: the bible (that character's `tier`)
  for an embedded character, the standalone `CharacterProfile` for a promoted one; nothing else — no fence bump, no supersede, no
  successor open. **Everything is revalidated before the one write**, each refusal named (`TierUpdateRefused`, `details`): (a) the
  key identifies exactly ONE cast member (a key both a character's and an extras role's is refused — never resolved by position);
  (b) an UNPROMOTED extras role has no tier to edit (it becomes a character through promotion, C-M12); (c) the asked tier is not
  the one the key already has; (d) **a demotion to `EXTRA` is the promotion validation re-run** (phase-B §4.2, N22): a character
  that speaks keeps its voice demand, one framed `RECOGNISABLE` in two scenes keeps its identity coverage, one that appears in two
  episodes is at least `SUPPORTING` — *this is how "a demotion that would leave a speaker without a voice demand or a recognisable
  character without an identity demand" is read at the build base: the as-built derivation mints a voice for every speaker and an
  identity for every character whatever the tier, so a refusal read off the derivation alone would be vacuous*; (e) the
  deterministic bible rules pass over the updated bible (an `EXTRA` inside `characters[]` is `BIBLE_TIER_EXTRA`); (f) the demand
  derivation's requirements hold under the updated tiers and no voice or identity demand id is dropped (V3R-4, the two
  derivations compared); (g) the season critic's deterministic checks report no CRITICAL the update introduced. Returns
  `TierUpdate(document, version_written, bible, profiles, tiers)` — the scope's records AFTER the update.
- **[b5-37] A tier-only bible version's provenance, as P10 writes it**: the decision resolves the PREDECESSOR's producing round
  (`season_join.bible_producing_round`) before the first embedded update and stamps the pair `bible_version_written` /
  `bible_producing_round` on every job the round enqueues (the plan template and `enqueue_critic_round` both carry it; the join
  propagates it). **B4's seam resolver learns the same fact** (`episode_assembly.seam_for_bible_version`, a listed row): a bible
  version no completion wrote, which the scope's job rows record as a tier-only write, inherits the seam of the version it derives
  from (consecutive versions; resolved recursively to the completion below). Without it every re-plan pinned at a tier-only
  version failed by name and a mixed embedded-tier Revise stalled the gate — found by P10's own mixed-round case.
- **[b5-38] OR-5 A as built**: `PlanEpisodeStepInput.revision_approval_event_id` (additive, optional; `_enqueue_member` propagates
  it). `revise_round.episode_note_lines` reads the notes of that approval event whose targets name the job's OWN episode from their
  persisted rows and hands them to the architect prompt's previous-findings block as value lines — `the operator's revision note
  '<note_key>' for this episode: <body>` — before any attempt's findings. A note that names only other episodes never rides that
  prompt; a job without the carrier renders none; no registered text changed.
- **[b5-39] The round's round-independent facts** (`revise_round.RoundFacts`): the generation round read from B1's
  `v3_generation_rounds`, the intake reference by B2's own formula off the `proposals` record. A tier-only Revise's critic job
  carries `repair_origin="human-revise"` and an EMPTY authorized set: nothing was regenerated, so closure revalidation has no
  earliest episode to start from (the critic's completion runs it only for a non-empty set) — the tier round's proof of C-M18 is
  that every pack keeps its exact identity triple across it.

*(B5 build, P11 — 28 Nov 2026, as built; the Revise-round chain and the scoped `story_v3.bible` round §3.2/§4 — facts and build
pins, no design change.)*

- **[b5-40] The noted-pack round as built.** The decision enqueues the round's FIRST member only (`[b5-35]`). Each member's
  completion runs B4's ONE join — `episode_join.continue_round`'s carried branch, untouched: the ledger over the carrier's
  authorized set (the noted episodes), the lowest member not yet enqueued, and the terminal `story_v3.season_critic` through
  `_critic_job`, whose cause is the completing (last) member's id. A FAILED or CANCELLED member continues nothing; the operator's
  Retry routes a failed re-plan through B4's bound replacement (a fresh generation identity, the same round, cause, carrier and
  pins) and the chain resumes at that member. A re-plan reads the notes of its own episode (`[b5-38]`).
- **[b5-41] The scoped `story_v3.bible` round as built (OR-3 A).** `BibleStepInput` gains three optional fields:
  `revision_prompt_ref` — the pin of the scoped call, naming B5's registered `story_v3.bible_revision` v1 (the OB-3 oracle's
  own mapping; B3's `prompt_ref` and `critic_prompt_ref` stay B3's and a scoped job carries all three) — `revision_approval_event_id`
  and B4's pair (`repair_origin`, `authorized_episode_numbers`: the noted packs that FOLLOW this member; empty when the Revise
  names only sections or the seam). The model refuses a job that carries one of the three without the others. The decision
  enqueues the job at `revise_round.next_bible_round` (one past the highest round any `story_v3.bible` job of the scope carries),
  `logical_work_id = bible:<scope>`, `causation_id` = the approval event. `resolve_bible_prompts` answers B3's two pins as before
  and, with the carrier, the third. `S/story_v3/bible_revision.py`: the read phase (`load_scoped_round`) reads the CURRENT bible
  and seam and the notes that name a section or the seam (a note naming only episodes or tiers is not this member's; a section
  the current bible does not have is a named refusal); the call id is `story-v3-bible-revision:<scope>:r<round>:g<gen>:a<attempt>`
  over the revision prompt's own frozen schema, with B3's profile, model, budget and deadline; the merge (`revise_candidates`)
  takes returned sections only for sections a note named — each once, with a non-empty body, and every noted section returned
  — replaces those bodies and carries everything else byte-identical (the path set and the Joey order, every other section, every
  structured field); the seam's threads are taken from the output only when the seam is targeted, each keeping the status the
  current seam stands with (the status is DERIVED, never the model's) and a new thread opening; the attempt ladder is B3's shape
  (three content attempts, the refusal notes riding the next prompt); B3's two critics run unchanged, the LLM one over the MERGED
  candidate's wire (a pure function of the stored output and the current records, so a recovered attempt re-freezes it
  byte-for-byte); `complete_bible`'s scoped branch writes the documents, advances nothing and continues through
  `revise_round.after_scoped_bible` — the first noted pack through B4's own producer, else the round's terminal critic.
- **[b5-42] The bundle rule.** A scoped completion re-seals BOTH documents, as B3's completion always did: for a seam-only Revise
  the bible gains a version whose content is byte-identical. So every bible version a job wrote is named by exactly one completion
  with exactly one seam version, and both resolvers that look for the completion — B4's `seam_for_bible_version` and P7's
  `bible_producing_round` — answer by their first rule; the tier-only version (`[b5-36]`, `[b5-37]`) remains the only kind no
  completion names.
- **[b5-43] A renumbered re-plan in the critic's report.** When a re-plan changes every beat id of episode *k*, the round's critic
  reports TWO CRITICALs for the same stale recap: the §6.1 re-check's `episode_recap_unknown_beat` (OB-17) and the closure
  finding `continuity-dependent` naming episode *k+1*. Both block Approve and both clear when the dependent is re-planned.

## 2. Finalization and the STORY LOCK activation

Finalization is deterministic, inline in the completing handler's phase-2 completion transaction
(the last `promote_profile`, or the season critic when no promotions are pending — B5-5: no
external call runs inside it), under the already-held scope track lock (D5). Order (PB-13/PB-3):

1. **Post-promotion re-validation:** re-run the deterministic checks against the **effective**
   profiles and tiers — promotions may have added speakers, psychology and profile fields since
   the critic's pass. A newly promoted speaker with missing psychology/profile data is caught
   **here**, not by the pre-promotion checks (B-T8's PB-13 clause). *(25 Nov critique [c8]: the re-run's
   changed findings are **persisted in a new version of the season report in the finalization transaction** — the LLM
   findings, the closure findings and the over-cap impact-preview CRITICAL that still apply are carried forward — and
   **that report is the one bound** in §2.1;
   §8's rows call it "the findings".)*
2. **Derive the demand list** (§2.2) — only after step 1.
3. **Write `StoryLockBindingV3`** (§2.1) and, in the same transaction, **complete the planning
   transition before the activation opens (PB-3): `BIBLE → PLANNED` first**, then
   `open_gate(STORY_LOCK, season[, extension — an extension scope is B7's, OB-12], binding = the
   binding record's `binding_sha256`)`
   **stamped with the
   final revisions** — the activation's `decision_revision`/`content_revision` equal the track's
   post-transition values, so A1 §5's three-way comparison reads it against current authority.
4. **Re-finalization after a Revise retains `PLANNED`** and opens a fresh activation without
   repeating the initial edge (phase-B §5.2 step 4) — the same rule PB5-3 states for proposals,
   applied to the `BIBLE → PLANNED` edge.

If CRITICAL findings remain after repair, the gate **still opens** (the operator must be able to
see and Revise); **Approve's callback blocker refuses** while any CRITICAL is open (PB-11).

**Who opens and closes the STORY_LOCK activation** (B5's complete lifecycle; A1 §2.3's immutable
rows mean every transition is an appended fact):

| Event | Activation effect |
|---|---|
| Finalization (§2 step 3) | opens, stamped with final revisions |
| `edit_tier` (standalone entry — *v0.5 [6]: cut by OB-13; post-pilot B7*) | supersedes the open activation, opens the successor (§6 — B7's row) |
| STORY LOCK Revise (non-tier) | the decision closes it; finalization after the round opens a fresh one (§3.2) |
| STORY LOCK Revise (tier target) | the decision closes it; the successor opens after the revision advance — **no supersede of the just-closed activation** (PB-5) |
| STORY LOCK Approve / Reject | the decision closes it; Approve opens nothing (step 4 is C's); Reject leaves reopening to `reopen_v3_gate` (§7) |

### 2.1 `StoryLockBindingV3` — the exact preimage per member class

The record is `story-lock:<scope>:<content_revision>` (B1 §2.1 — the enforced slug list; C reads it
by this key, phase-C-spec.md:671-672 *(v0.5 [14]: C's spec moved this passage; v0.4 cited `:593`)*). **Two hashes, two jobs (B5-1):** the record's `content_sha256`
**retains B1's whole-record sealing rules** — B1 §2.3's inherited `V2Record` seal
(`S/contracts/v2.py:66-68`: the canonical hash of the entire record minus the hash field itself,
identity, version and timestamps included), which `StoryV3Store` verifies on every write and read;
a value hashing only the member preimage would fail that verification. A separate, explicitly
typed field **`binding_sha256`** hashes the member preimage: **exactly phase-B §5.4's member
classes**, each encoded as canonical JSON with a fixed field order and canonically ordered arrays
by the shared canonical encoder, then sha256 — the same preimage discipline as C's `cast_lock_hash`
(phase-C-spec.md:671 *(v0.5 [14]: v0.4 cited `:608`)*), so the family's locks hash alike. A leading `"planning_scope_id"` field
separates the domains (encoding hygiene; it adds no member). **Activations and C consume
`binding_sha256`** — A1 0030's `gate_activations.binding_sha256` carries it — while the
document-reference triples inside the preimage retain each document's own `content_sha256`,
sealed under B1's rule and never re-derived here.

| Member class (phase-B §5.4) | Per-member encoding | Canonical order |
|---|---|---|
| the bible | `(record_id, version, content_sha256)` of the current `bible:<scope>` | single |
| every pack | one triple per `episode:<scope>:<n>` | `episode_number` ascending |
| every `ContinuityStateV3` | one triple per `continuity:<scope>:<n>`; **binding-time verification: `continuity(n).source_pack_version == pack(n).version` for every *n*** (B1 §2.3's PB-9 pin — a standalone continuity record can never sit outside the hash as an unqualified "last stored" authority; a mismatch refuses finalization) | episode order |
| the demand list | triple of `demands:<scope>` | single |
| the seam | triple of `seam:<scope>` | single |
| the tier table | the **derived** canonical mapping `[character_key, tier]` over the effective profiles (bible-embedded + promoted), sorted by `character_key` — phase-B §5.4 names "the tier table" as a member without naming a record; B5 pins it as this derived projection of the hashed profiles (no new `contract_type`, D6-clean; §13 OQ-4) | `character_key` ascending |
| the promoted character profiles | one triple per standalone `character:<scope>:<key>` (C-M12; promotion completed before the gate opens, phase-B §4.2) | `character_key` ascending |
| the critic reports | one triple per current `critic:<scope>:<n>` and `critic:<scope>:season` | episode ascending, then season |

**That member hash — `binding_sha256` — is the activation binding** (phase-A §2.5): `open_gate`
carries it into `gate_activations.binding_sha256`, and A1 §5's resolver recomputes it from current
content — the recomputation is authoritative and doubles as the stale-page check (A1 §4). **On an
extension scope (B7, post-pilot — OB-12)** the member set is the same **scoped** document set
(`planning_scope_id =
extension_id` for packs, continuity, demands, seam, promoted profiles, critic reports) plus the
**pinned-authorities block** — §5.4's typed projection of the extension-context snapshot's
authorities (PB-9, §5.2); the season's documents are never re-hashed — they are pinned by
reference.

**The binding document's address across the approval fence bump (B5-7 + B5R2-4: the lock-approval
provenance).** Approve bumps the scope track's `content_revision` (§3.1 step 4) *after* finalization
wrote `story-lock:<scope>:<content_revision>` — the track's post-approval fence therefore no longer
names the approved document. v0.2 told the reader to verify "the record's version … against the
activation's value" — but **the activation row stores no document version**: A1 0030's
`gate_activations` (A1 §2.3) carries `binding_sha256`, `content_revision` and `decision_revision`
and nothing finer — and a tier edit rebuilds the binding at an **unchanged fence** (§6a: no
`content_revision` bump), so multiple binding-document versions can exist under one
`content_revision` with no activation column to pick among them. B5R2-4 therefore makes the
association an explicit, durable fact:

- **The write — before the approval fence bump.** Inside the Approve decision transaction, ahead of
  §3.1 step 4's bump (and, on an extension scope, ahead of the B7 branch's bump — v0.3 §5.5 step 5),
  the callback appends the
  **lock-approval provenance** row (migration B-6, §0): the approved `activation_id` (UNIQUE), the
  `approval_event_id`, and the exact approved binding-document `(record_id, version,
  content_sha256)` **plus its separate `binding_sha256`** — the activation's own value, which
  blocker (b) has just proved current, over the document whose member preimage produced it.

```sql
CREATE TABLE v3_lock_approval_provenance (
  id                uuid PRIMARY KEY,
  schema_version    text NOT NULL DEFAULT '1.0',
  activation_id     uuid NOT NULL UNIQUE REFERENCES gate_activations(id),
  approval_event_id uuid NOT NULL REFERENCES approval_events(id),
  record_id         uuid NOT NULL,
  version           integer NOT NULL CHECK (version >= 1),
  content_sha256    text NOT NULL CHECK (content_sha256 ~ '^[0-9a-f]{64}$'),
  binding_sha256    text NOT NULL CHECK (binding_sha256 ~ '^[0-9a-f]{64}$'),
  created_at        timestamptz NOT NULL DEFAULT now()
  -- no FK on (record_id, version): the document is addressed through B1 §2.2's store,
  -- which enforces (contract_type, record_id, version) uniqueness and re-verifies the hash
);
CREATE TRIGGER v3_lock_approval_provenance_append_only BEFORE UPDATE OR DELETE
  ON v3_lock_approval_provenance FOR EACH ROW EXECUTE FUNCTION md_forbid_mutation();
-- + statement TRUNCATE refusal and the integer-number guard (§0 DO loop).
-- (25 Nov critique [c10]: `version integer` is what guarantees an integral value — a fractional numeric SQL
--  value is coerced to `integer` before a row trigger sees it, so the integer-number trigger cannot prove a
--  fractional-`version` refusal; the build verifies the column type and the enabled trigger in the catalog.)
```

*(v0.5 [8] — as-shipped facts against this DDL.)* `id uuid PRIMARY KEY` has no default: the writer
mints it (`uuid.uuid4()`, A1's recorder's convention in `S/core/v3_approvals.py`). **The STORY LOCK Approve callback is
the table's sole writer and uses INSERT only** — inside the Approve decision transaction, under the `#2a` row the
transaction already holds (LO-6); **the approved-binding resolver reads the provenance row with a plain SELECT** — the
read the next paragraph names; no lock, no tracer event *(25 Nov critique [c2]; v0.5 said the INSERT was the only
statement any path issues)*. Neither statement
emits a lock-tracer event (`tests/lock_tracer.py` ranks explicit `FOR …` statements only), and
LOCK-ORDER v1.4.1's §3 "(v1.4, B)" guard row names `v3_story_documents`,
`v3_episode_story_bindings` and the B-2 generation-round rows — not this table; whether it joins that
row is a proposal in the build report, never an edit to the file.

- **The read — resolve through the provenance, never the fence.** Downstream readers (C's included)
  and the extension pin (B7's, v0.3 §5.2) resolve: approval event → its `activation_id` (A1 §5
  step 7, N1R-3) →
  the provenance row → the exact `(record_id, version)`; read that version through B1 §2.2's store
  and verify its `content_sha256` and `binding_sha256` against the provenance row's values. **It
  never constructs the record address from the subsequently incremented track fence, never selects
  an unqualified current version, and never substitutes `binding_sha256` for the document-reference
  seal** — the seal is `content_sha256` under B1 §2.3's whole-record rule; `binding_sha256` is the
  separate member-preimage hash (§2.1's split, B5-1).

The extension-context snapshot pins exactly this provenance (approval event ID + the document triple
+ the separate `binding_sha256`, v0.3 §5.2), and B-T11 (B7's, OB-12) exercises the chain approval →
provenance → reader
resolution → extension pin, **including an approval after multiple same-fence binding versions** (a
tier edit between finalization and Approve — B5R2-4's case).

### 2.2 The demand list (`SeasonDemandListV3`, deterministic)

Derived per phase-B §4.3 after step 1: one `LogicalDemand` per item, `demand_id =
uuid5(STORY_V3_NS, "demand:<scope>:<kind>:<logical key>")` (B1 §2.1) — **stable across revisions**,
which `CastBinding` (C) relies on. The seven kinds and logical keys are phase-B §4.3's table
verbatim. Checks B5 enforces at derivation: two-way reference completeness (every pack reference
resolves to a demand; every demand used at least once — AT-4); the promotion merge (a promoted
role's `EXTRAS_ROLE` demand merged into its `CHARACTER` demand with lineage; pack references to
the role resolve to the `CHARACTER` demand — C-M7, one on-screen person, exactly one identity
demand, V3R-4); one neutral voice demand per speaker; the proof-prop flag on the props beats
depend on (C-N2). **(OB-4)** the `LOCATION` kind is one demand per `location_key` listing its light
states (each with its local times and episodes/scenes); a scene's `{demand_id, light_state}`
reference must name a listed light state of its location demand — the two-way check is per
(demand, light state). The STORY LOCK screen's counts by kind and tier are read from this record; the
cost forecast and image-volume projection are **C's** (`NOT_AVAILABLE` until C ships — phase-B
§4.3).

## 3. The STORY LOCK handler (the B handler for `STORY_LOCK`)

New module `S/story_v3/story_lock.py`, registered in every composition where phase B has shipped
(A1 §5 registry; `NOT_AVAILABLE` before that — A1 §12 OQ-5). The handler implements A1 §5's
protocol exactly; B5 pins the B-specific bodies.

- **`binding(tx, …)`** — recomputes the §2.1 hash from current content; returns the binding units
  (the D2 target vocabulary: `EPISODE_PLAN` packs, `BIBLE_SECTION`s, the `SEAM`, `TIER`s — so
  Revise note targets validate against the activation's recomputed units, A1 §4/§5). *(25 Nov critique [c5]:
  `binding()` first **refuses a non-null `extension_id`**, before resolving any season document — A1's resolver accepts
  an extension-scoped activation and calls the same registered handler with it (`S/core/v3_gates.py:98`, the call `:133`),
  and this handler is the season branch only (OB-12).)*
- **`conditions(tx, binding)`** — **common decision prerequisites only** (PB-11): the activation is
  open (the resolver's checks). Every Approve-specific blocker lives inside the Approve callback.
- **`on_decision(tx, …)`** — per action below; its writes join the decision transaction.

*(v0.5 [9] — A1's decision transaction as built, `S/core/v3_gates.py`.)* The protocol: `binding(tx,
*, season_id, episode_id, extension_id) -> GateBinding`; `conditions(tx, binding) -> list[str]` — its
blockers refuse **every** action (`:461-464`), which is why PB-11 keeps it to common prerequisites;
`on_decision(tx, *, principal, command, binding, approval_event_id, now, correlation_id)` (`:154-181`).
A1's **recorder** runs before the callback and checks every note target against the activation's
recomputed `binding_units` (`S/core/v3_approvals.py:54-61`; the notes INSERT `:131-143`; the DECIDED
event that closes the activation `:147-155`) — so `binding()` must return one unit for every target a
Revise may name. A STORY LOCK **Approve carries no decision target**: the command validator refuses a
non-null `target` on every gate/action but a `SEASON_CONCEPT` Approve (`S/contracts/v3.py:88-105`);
the wire kinds are `episode_plan`, `bible_section`, `seam`, `tier` (`:40-44`). The target ids are B1
§5 D2's derivations through the one helper (`S/contracts/v3_story.py:61`):
`v3_story_record_id("episode", scope, str(n))`, `("seam", scope)`, `("bible-section", scope,
section_path)`, `("tier", scope, character_key)`. The three-way comparison the resolver runs
(`:434-459`) already refuses a stale command (`StaleRevision`) and a changed activation
(`GateNotReady`); the scope revision advances once, at step 9, after the callback.

### 3.1 Approve

**Callback blockers, checked at the start of the callback in the same rollback transaction
(PB-11; phase-B §5.3):** (a) **no open CRITICAL** (the critic reports re-read under the held
locks; an invalid dependent or impact-previewed CRITICAL counts); (b) **the binding is current**
(recomputed hash = the activation's hash); (c) **the tier revalidation passed** (the §2.1 tier
table *is* the revalidated one — a binding whose derivation failed never finalizes, so this is
re-asserted, not re-derived); (d) **the STORY LOCK budget attach succeeds** (phase-A §5.1; A2 §4 —
run, not pre-checked: an attach that cannot fit refuses and rolls the whole decision back, naming
both numbers, A2 §11 OQ-1). Then, still inside the one transaction:

1. **Season scope:** call **`create_v3_episodes_in(tx, decision_context, N)`** (A2 §7 — the
   internal helper, never a command; it creates **all N episode rows independently of the release
   cadence**, AT-18, plus `episode_tracks`, and runs the A2 §4 attach: mutex → SEASON account →
   setup attach → `EPISODE` accounts → production steps → base-cap validation → **count-vs-binding
   validation**, A2 §4 step 8's N2-10). **(An extension scope's branch is B7's — OB-12.)**
   *(v0.5 [10]: as built the helper is `TrackService.create_v3_episodes_in(tx, *, season_id, count,
   binding_count, binding_hash, now=None, correlation_id=None, per_episode_base_cap_micro_usd=
   10_000_000, production_step_cap_micro_usd=2_000_000, cost_policy=None) -> list[UUID]`
   (`S/core/v3_tracks.py:1160-1254`). There is no `decision_context` parameter — it runs on the
   caller's transaction and inherits the decision's replay identity. `binding_count` must equal
   `count` (`:1193`, N2-10); `binding_hash` becomes the episodes' `approved_scope_hash` (`:1229`); a
   committed setup above `count × base cap` refuses with both numbers (`:1287-1293`). It has **no
   production caller yet** — only A2's test handler (`X/integration/v3/test_story_lock_attach.py:
   44-109`, the shape this callback mirrors) — so B5's callback is its first production caller, at
   the helper's default caps.)* *(25 Nov critique [c6]: the callback derives the two counts
   **independently** — `count` is the LOCK authority's episode count, `binding_count` the size of the exact bound pack
   set — and verifies the bound packs' episode numbers are exactly `1..count` before creating episodes; one variable
   passed twice would make the N2-10 guard vacuous.)*
2. **Write `v3_episode_story_bindings`** (B-4, B1 §2.6): one append-only row per episode —
   `pack_record_id`/`pack_version`/`pack_sha256` from the bound pack, `story_lock_approval_event_id`
   = this decision, `content_revision` = the **new episode track's fence value at approval** (A1's
   episode tracks default to zero), `story_lock_scope_revision` = **the deciding transaction's
   revision *r*** (the originating STORY LOCK scope revision — the season's;
   PB-10's two distinct fences). **Approval never reseals
   or modifies the approved pack to add its episode ID (PB-10)** — the link lives only in this row
   — and **B-T9 immediately reads every newly created episode through the compatibility reader**
   (B1 §4) inside the same transaction.
3. `advance_planning(PLANNED → STORY_LOCKED)` — authorized inside the deciding transaction (A1 §5
   step 8).
4. **`content_revision` bumps** (A1 §6: lock approvals bump it): the season track. **Immediately
   before the
   bump, the callback appends the lock-approval provenance row (B5R2-4, §2.1, migration B-6): the
   approved activation durably associated with the exact binding-document `(record_id, version,
   content_sha256)` and its separate `binding_sha256`.** The bump does not orphan the approved
   binding document: §2.1's provenance contract (B5-7/B5R2-4) keeps its exact address resolvable.
5. **Then, only when the composition registers the job type `cast_v3.enter_casting` (phase-C CD7,
   OB-8), one `enqueue` of it after the `v3_episode_story_bindings` write** (queue `production`,
   track `planning`, `logical_work_id = enter-casting:<scope>`, semantic key
   `enter-casting:<scope>:<content_revision>`); without C, nothing is enqueued and C's own route
   is the trigger. *(v0.5 [11]: `cast_v3.enter_casting` is registered nowhere at `46637e0`. The
   callback runs at A1's step 8, **before** the single revision advance at step 9 that bumps
   `content_revision` on a lock APPROVE (`S/core/v3_gates.py:479-494`, `:300-301`), and every tracked
   enqueue runs the admission fence at equality before its INSERT (`S/core/jobs.py:663-689`). See
   open ruling OR-1.)*
6. The decision's single revision advance closes the transaction (A1 §5 step 9 — the season's
   `revision`).

### 3.2 Revise

Notes (`season_revision_notes`, ≥1; targets `EPISODE_PLAN`/`BIBLE_SECTION`/`SEAM`/`TIER`, D2 —
validated against the recomputed binding units). *(25 Nov critique [c7]: **every note carries at least one valid
target** — a Revise with any untargeted note is refused whole, because A1's recorder accepts an empty `targets` list
(`S/contracts/v3.py:55`) and such a note would be recorded and dropped (B2's F5); and the **body of a `TIER` note is
the requested tier** as the bare value `PRINCIPAL`, `SUPPORTING` or `EXTRA` — an absent, unknown or conflicting value
refuses the decision.)* In the one transaction: the activation closes
(A1 §5 step 7); **only the noted units regenerate** — noted packs via `plan_episode(n)` rounds,
bible sections via a scoped `story_v3.bible` round, the seam likewise — **and the regeneration
enqueues join the decision transaction** (A1 §5 step 8 / §6's decide row: "J: handler callback
enqueues only"). *(v0.5 [12]: as built and as briefed, neither later-round producer carries an
operator note — a `story_v3.bible` job of round > 1 writes both documents and continues nothing
(`S/story_v3/bible.py:814-826` — `:824-836` at the build base); `BibleStepInput` has no notes field
(`S/contracts/v3_story.py:1018-1029`); the registered `story_v3.bible` v1 text has no revision block
(`S/story_v3/prompts_b3.py:379` — `:345` at the build base) and `_pinned_text` refuses a pin naming another prompt
(`bible.py:239-256` — `:244-261` at the build base); B4's `PlanEpisodeStepInput` has no note input either (its brief's L15). The
mechanism that carries a note into both producers is open rulings OR-3 and OR-5.)* **A tier target invokes the shared internal tier-update/revalidation operation
under this decision context (PB-5, §6, B5-8): during `on_decision` it applies its update
synchronously — persisting the tier change and every affected document version — *without* the
standalone entry's fence bump, supersede or successor open** (A1 §5 runs the callback at step 8,
before the transaction's sole revision advance at step 9, and no post-advance callback exists;
the activation this decision just closed is already closed at step 7 — there is nothing left to
supersede). **The round's members are then collected across both kinds of target (B5R2-5):** the
asynchronous regeneration rounds (noted packs, bible, seam) plus the synchronously applied tier
update. **The `human-revise` season-critic continuation is enqueued directly inside the decision
transaction only when no asynchronous members remain — a tier-only Revise; when any asynchronous
member exists (a pure regeneration round or a mixed tier-plus-regeneration round), the critic's
sole enqueue belongs to the last asynchronous member's completion join** (phase-B §7.1: a Revise
round's last job enqueues the season critic) — a mixed round can therefore never start the critic
before its required members complete. **The successor activation opens at the later finalization,
after the decision commits** (§6b). After the round: the closure revalidation (§4), then the
season critic round (origin `human-revise`, PB-4), and finalization reopens the gate with a new
binding (§2). A stale binding, a target outside the binding units, or an in-flight regeneration
refuses (the PB5-1 lifecycle guards).

### 3.3 Reject

A1 §6's row: no episode-creation authority; planning stays `PLANNED`; the scope revision advances
once; the operator re-enters through **`reopen_v3_gate`** (§7), which opens a fresh activation over
the current binding and preserves every prior decision (PB-14). The season is never cancelled.

## 4. Closure revalidation after a Revise or repair (phase-B §5.5, B5-owned)

1. Regenerate exactly the units the round's persisted origin authorizes (PB-4).
2. Re-run the deterministic continuity check **forward** from the earliest regenerated episode,
   against the stored later packs. A later pack that no longer satisfies its continuity input
   becomes an **invalid dependent**: a CRITICAL finding `continuity-dependent` naming the episode.
3. Invalid dependents are **never regenerated silently** — after a human Revise the critic only
   reports them. The STORY LOCK screen lists them with one "Revise these too" action (the scoped
   revision authority, master §2.1); regenerating them requires that authority, never the
   automatic repair path. Approve's callback blocker refuses until none remain (PB-11).
4. Non-episode targets (C-M18): a bible-section or seam Revise regenerates the noted section/seam,
   then runs this revalidation; **non-invalidated packs survive** — the machinery catches
   continuity invalidation, not conceptual drift; drift beyond continuity is the operator's
   judgement at the reopened gate.

*(B5 build, P3 — 28 Nov 2026, as built; seven readings the spec's rule text left to the build, each pinned
here and flagged in `b5-build-REPORT.md` "Pending-ruling items" — no phase redesign.)*

- **[b5-6] The season rules as built** (`S/story_v3/season_rules.py`, pure; rule ids are the persisted
  report's). The episode count against the LOCK authority: `season_episode_missing` (a pack absent),
  `season_episode_out_of_range`, `season_lock_authority_mismatch` (a pack bound to another authority) —
  CRITICAL. Debts and the seam read TYPED EFFECTS only: `season_debt_reference_unknown` (a
  `PAYOFF_SETTLEMENT` effect, or a seam thread's open payoff, naming a `debt_id` the bound ledger does not
  hold), `season_ledger_invalid` (B1's own `validate_v3_season_story_ledger` refusing — the authority or a
  due episode past the count), `season_debt_unpaid` (unsettled at the finale and held by no seam thread),
  `season_seam_status_label_mismatch` (the stored label ≠ the derived status), `season_seam_thread_resolved`
  (derived RESOLVED at the finale: it holds at least one payoff open and a settlement effect settled every
  one) — CRITICAL. **The impossible wardrobe day, both halves as ONE tracked rule** (C-M19): an outfit is
  tracked with the story day it was last worn (entering a pack: the previous state's outfit and the wardrobe
  history's last day); it changes lawfully through a `WARDROBE_CHANGE` effect naming that character AND that
  outfit at or before the scene, or across a story-day boundary; any other change inside one story day is
  CRITICAL — `season_wardrobe_change_without_effect` inside a scene, `season_wardrobe_day_contradiction`
  across a scene break or the episode boundary. **An escalation step that regresses** (MAJOR,
  `season_escalation_regressed`) reads: a later episode's `escalation` prose returns, by case-folded
  whitespace-collapsed equality, to the step an EARLIER episode showed after the one before it moved off
  that step; a season whose escalation prose repeats or moves on never trips it (the offline mock's does
  neither).
- **[b5-7] The §6.1 re-check** calls B4's `critique_episode` for every pack against the continuity chain
  FOLDED from the packs given (`derive_continuity` over the bible's seed — for an untouched season exactly
  the stored continuity records, after a re-plan the NEW chain) — never a copy of its rules. **One of its
  rules is read apart: `episode_recap_source_mismatch`.** A stored later pack's `recap_source` names the
  predecessor version it was planned on; after a re-plan that is a superseded version by construction, so
  the pin's mismatch is not itself a season defect — the recap's CONTENT rules against the new predecessor
  (`episode_recap_unknown_beat`, `episode_recap_unknown_line`, OB-17) decide. Were the pin counted, every
  successor of a re-planned episode would be invalid and §4's "non-invalidated packs survive" (C-M18)
  could never hold.
- **[b5-8] PB-13's catch.** B4's critic gains the defaulted parameter `effective_tiers` (character key →
  tier over the EFFECTIVE profiles — the build brief's listed row); under it a newly PROMOTED extras role is
  held to the psychology rule, which the bible's own tiers cannot do. In the season report such a finding —
  a promoted character **SPEAKING in the episode** with no psychology entry — is CRITICAL as
  `season_promoted_psychology_missing` *(B5 build, corrected 28 Nov 2026 at P7's preparation: B-T8 e's own wording is
  "a newly promoted SPEAKER"; P3 had lifted every APPEARING promoted presence, under which the unscripted season — its
  extras role visible BACKGROUND in every episode and never speaking — would open STORY LOCK blocked by 24 CRITICALs and
  B-T9's Approve could never pass. A promoted presence that only appears now keeps B4's MAJOR
  `episode_psychology_missing`, exactly as a bible character's does)*; a bible character's own missing entry stays
  B4's MAJOR `episode_psychology_missing`.
- **[b5-9] Closure revalidation** (`revalidate_forward`): the continuity-dependent §6.1 rules are the
  ones that read a pack's INPUT — the unknown-speaker rule, the recap's two content rules and the prop
  continuity rule; from the earliest regenerated episode every stored later pack is checked against the
  folded (new) chain, and one that fails is one CRITICAL `continuity-dependent` naming the episode. The
  regenerated episode itself and everything before it are never judged.
- **[b5-10] The repair membership (OR-4 A).** `authorized_range(e, N)` = `e..min(e+5, N)` — the persisted
  ceiling; `next_repair_member(completed, ceiling, invalidated, N)` answers `member` (the next eligible
  episode is an invalidated dependent inside the ceiling), `critic` (a survivor or the finale ends the
  chain) or `over_cap` (required but past the ceiling: the preview names every flagged episode beyond it).
  The preview is one CRITICAL `season_repair_over_cap` whose evidence follows the pinned grammar
  `impact preview: episodes 7, 8 would re-plan; the automatic repair round stopped at its cap of 6 episodes
  (PB-4); the operator decides` (`impact_preview_episodes` reads it back).
- **[b5-11] Findings** come in a fixed order — the season rules in emission order, then the §6.1 re-check
  (B4's own rule ids), then PB-13's catch, the closure findings, the over-cap preview, an LLM finding last
  (its rule id prefixed `llm-`).
- **[b5-12] A fact about B4's rule 1, found in the build and recorded, not fixed:** on a `model_construct`ed
  record whose hash is NOT recomputed, pydantic (2.12) stops at the record's hash-seal error before
  `_pack_rules` runs, so `episode_model_invalid` cannot see an after-validator error there. P3's tests build
  CORRECTLY SEALED constructed records (the hash recomputed — what "the store would write" means, fact 3),
  on which the model reports the rule's own message.

*(B5 build, P4 — 28 Nov 2026, as built; five facts the note left open, and one gap in the records — `b5-build-REPORT.md`
"Pending-ruling items" and "Findings" 9.)*

- **[b5-13] Where an id's logical key comes from.** §2.2 derives one demand per item by logical key, but a pack and a
  continuity state carry demand IDS, never keys (B4 note §2.4). A character, an extras role and a location are named by
  the bible, so their keys are the bible's. An outfit, an appearance state or a prop first named by a pack was minted
  from a key that lives only in the model's STORED output — the bible generation's seed, or a plan attempt's architect
  output. `S/story_v3/demand_list.py::key_index_from_wires(scope, bible_wire, pack_wires)` reads those outputs into
  `id -> ItemKey(kind, logical key)` (the reader that loads them is the handler's/finalization's read phase). The
  derivation refuses an id the index does not hold — never a guessed key — and an index entry that does not mint back
  to its id. `SAME` and `@k` mint nothing. An output of a refused attempt is harmless: an id no pack references is never
  looked up. On the real offline season the index holds eight ids (four outfits, four appearance states; the mock
  writes no prop).
- **[b5-14] The list as built.** `derive_demand_list(*, scope, bible, packs, tiers, keys)` — pure, a fixed order (by
  kind, then by logical key), every id through the one minter, only items a scene USES (a bible character no scene
  shows is no orphan demand). `tiers` is B3's `effective_tier_table(bible, profiles)`. The promotion merge: a
  promoted role's demand is the `CHARACTER` demand (the minter's CHARACTER id — not the role's id), the profile's
  tier, `merged_from_role_key` = the role key, the role's own usage; the packs still reference the role's id and
  resolve to that demand. A voice demand is used by the scenes its speaker speaks in; a speaker without one is a
  named error. `identity_coverage_required` = `PRINCIPAL`/`SUPPORTING` or any `RECOGNISABLE` framing (so a profile
  tiered `EXTRA` needs it only when framed recognisable). An unpromoted role's `EXTRAS_ROLE` demand carries the
  framing the scenes give it. `demand_counts(demands)` is the screen's counts (by kind, the characters by tier, the
  total); `demand_list_record(scope, version, demands, now)` seals `demands:<scope>` through B1's own `seal`.
- **[b5-15] The two-way check** (`check_demand_list(packs, demands, aliases)`), named errors in a fixed order: a
  reference that resolves to no demand; a speaker with no voice demand; a (location demand, light state) a scene
  uses and the demand does not list; a listed light state no scene uses; a demand no scene uses (OB-4's check is per
  (demand, light state)). The derivation runs it over its own output and refuses on any error; a colliding or
  ambiguous key is named BEFORE B1's model sees the list.
- **[b5-16] A gap in the records — the proof-prop flag (C-N2), handled fail-safe.** "The prop a beat depends on as
  evidence" has no typed link in a V3 pack: B1's field mapping dropped V2's `PackBeat.proof_object_ids` (B1 §2.3
  maps it to "the referenced props' proof flag on their demands — not a beat field") and B4's architect output
  contract never asks which props a beat depends on. The flag therefore cannot be derived per beat. B5 flags every
  prop any scene uses `proof_prop` — nothing is droppable — until a typed link exists; recorded for a ruling.

*(B5 build, P5 — 28 Nov 2026, as built; three pins §2/§2.1 left to the build, facts only — no design change; `b5-build-REPORT.md`
"Pending-ruling items" 12–13.)*

- **[b5-17] The binding as built** (`S/story_v3/finalization.py`, pure). `build_binding(*, scope, content_revision, version, bible, packs,
  continuity, demand_list, seam, tiers, promoted, episode_reports, season_report, now)` → `(StoryLockBindingV3, binding_sha256)`. The packs are
  canonicalized by `episode_number` (the order a caller hands them in is no member) and a list that is not `1..N` refuses; one continuity triple per
  pack in episode order, VERIFIED through B1's `verify_binding_continuity` (PB-9 — a refusal is `FinalizationRefused`); the tier table is
  `[character_key, tier]` sorted by key, each key once (a duplicate refuses by name before B1's model); the profiles by key; the critic reports
  episodes ascending then the season. `binding_preimage(...)` is §2.1's member preimage — a leading `planning_scope_id`, each member its identity
  triple, arrays in canonical order — and `binding_sha256 = canonical_hash(preimage)` through the shared canonical encoder
  (`S/contracts/hashing.py`); the record's own `content_sha256` stays B1's whole-record seal (`triple(record)` reads it back). No field is added to
  B1's record. The address is `story-lock:<scope>:<content_revision>`; the version is the caller's.
- **[b5-18] Finalization's entry points.** `load_finalization_inputs(tx, store, scope)` is the read phase — the current bible and seam; the approved
  proposal BY LOCK HASH with its approval re-proved (B3's `approved_proposal` / `require_lock_approval`, reused); the packs, continuity records and
  episode critic reports `1..N` (N = the approved proposal's `episode_count`); the season report; the EFFECTIVE tier table over the promoted profiles
  (B3's `effective_tier_table`, `read_promoted_profiles`); the key index over the stored model outputs ([b5-13]) — anything missing is a named
  `FinalizationRefused`, never a guess. `finalize_in(tx, *, tracks, store, inputs, track, now, correlation_id, opened_by_job, fault)` runs on the
  CALLER'S completion transaction (the caller holds `#2a` — `track` is that row — and `#4`, and has finished its own job through the shipped seam)
  and writes documents, the edge and the activation, nothing else. **The initial-finalization predicate:** `BIBLE → PLANNED` runs only when no
  `story-lock` document exists for the scope AND the track reads `BIBLE`; a re-finalization advances nothing whatever the track reads; a track
  reading neither `BIBLE` nor `PLANNED` refuses by name (L26's four cases). **The unchanged-members rule:** a re-finalization whose member set equals
  the current binding's keeps the current binding version (and an unchanged demand list keeps its version) — no version churn for an identical
  binding; changed members write the next version under the same address. `current_binding(tx, store, scope, *, content_revision, now)` recomputes
  the §2.1 hash from current content for the handler's `binding()`.
- **[b5-19] What step 1 carries and what it recomputes.** The deterministic season rules are RECOMPUTED against the effective profiles and tiers
  and replace every deterministic finding the critic's completion wrote (a stale one is dropped); carried forward as written are the LLM findings
  (`llm-*`), the closure findings (`continuity-dependent`) and the over-cap impact preview (`CARRIED_RULES`) — no pack changes between the critic's
  completion and finalization, only promotions do. The merged list is written as the NEXT version of `critic:<scope>:season` only when it differs
  from the current one (an unchanged verdict writes no version and binds the critic's own report); that report is the bound one (PB-13).
- **[b5-20] The provenance as built.** `record_lock_approval(tx, *, activation_id, approval_event_id, binding, binding_sha256)` is the table's one
  writer — an INSERT (`id` minted by the writer, `uuid4()`), for the Approve callback. `resolve_approved_story_lock(tx, store, *, scope,
  approval_event_id)` → `ApprovedStoryLock(approval_event_id, activation_id, record, binding_sha256)`: `NotFound` for anything but a STORY LOCK
  APPROVE of that scope; `Conflict` when the activation has no provenance row, the row names another approval event, the exact document version does
  not resolve through B1's store, or the document's `content_sha256` or its recomputed member hash differs from the row's. It never builds the
  address from the track's current fence and never selects an unqualified current version.

## 5. The extension branch — moved to post-pilot B7 (OB-12, operator 22 Nov)

The v0.3 §5 (PB-7/PB-8/PB-9/PB5-4): `create_extension` eligibility and atomicity, migration B-5 (the
extension authorization with its context snapshot), the extension planning edges and builder
admission, the extension's binding, and the extension-aware STORY LOCK Approve
(`create_v3_extension_episodes_in`) — **all of it moves to post-pilot package B7, built with F11**
(master §15), together with B-T11 and `reopen_v3_gate`'s extension-scope entry. The pilot never
extends a season, and the operator already moved F's extension flow to post-pilot F11, so B's
extension branch had no caller. B5's STORY LOCK handler takes **only the season branch** (§3.1); B7
re-enters this note's v0.3 text (git history) when the extension flow is built, re-audited against
the A2/B1 shapes of its day. (The v0.2/v0.3 header paragraphs' §5.1–§5.5 references point at that
v0.3 text, preserved in git history.)

**What stays in B (phase-B §8):** `ExtensionSeamV3` — written with the bible, revised at STORY LOCK,
bound by STORY LOCK. The seam record and its derived `status`/`reserves_growth` semantics (§1.1,
B1 §2.3) are unchanged.

## 6. Tier revalidation (C-M3, PB-5) — the `TIER`-targeted STORY LOCK Revise

**OB-13: the standalone `edit_tier` command is cut (post-pilot); tier edits happen only as a
`TIER`-targeted STORY LOCK Revise.** The single name for the re-check is **tier revalidation**,
implemented once as the **shared
internal tier-update/revalidation operation** `apply_tier_update(tx, scope, character_key, tier,
…)`, living beside B3's promotion code in `S/story_v3/tiers.py`, with one pilot entry:

- **A tier-targeted STORY LOCK Revise** — the internal operation **under the decision
  context** (B5-8): during `on_decision` it **persists its update only** — the tier change and
  every affected document version — **with no fence bump, supersede or
  successor open**. A1 §5 runs the callback at step 8, *before* the transaction's sole revision
  advance at step 9, and no post-advance callback exists; the activation the decision just closed
  is already closed at step 7 — there is nothing left to supersede. The operation then **enqueues
  the `human-revise` season-critic continuation inside the decision transaction directly only
  when the round has no asynchronous regeneration members (a tier-only Revise); in a mixed round
  the critic's sole enqueue belongs to the last asynchronous member's completion join** (A1 §6's
  decide row: "J: handler callback enqueues only"; B5R2-5, §3.2), and **the successor activation
  opens at the later finalization, after the decision commits** — the decision transaction's own
  revision advance; no double advance. Exercised through the real
  decision route in B-T10, **including the mixed tier-plus-regeneration round**. *(25 Nov critique [c9]: when the update
  writes a **new bible version** for an embedded character, that tier-only version — which no `story_v3.bible` job
  names — **inherits the producing round of its predecessor**, and the decision transaction records the association; the
  season critic's promotion caller resolves the current bible's producing round through that provenance, so a mixed
  tier-plus-episode Revise still reaches promotion and the gate reopens. Where the association is recorded is the
  build's to pin.)*

**Overrides never waive** speaker counting, the voice requirement or identity coverage (V3R-4): a
tier Revise whose demotion would drop a voice or identity demand is refused and the decision rolls
back (phase-B §4.2/B-T10, OB-13).

## 7. `reopen_v3_gate` at the STORY LOCK gate (PB-14)

B2 shipped the command and the LOCK-gate entry; **the STORY LOCK gate becomes decidable with
B5's handler** (the §9 prerequisite "the gate's phase handler is registered" now holds). B5's
entry: prerequisites — the requested gate's scope was **rejected**, with planning `PLANNED` at
STORY LOCK and its required work completed; refused after Approve and during Revise regeneration;
the expected revision matches (**`season_tracks.revision`** — PB5-1; the extension-scope entry is
B7's, OB-12); no activation
already open for the (gate, scope). Effect: a fresh activation over the **recomputed current
binding**, preserving every prior decision — the re-entry path after a Reject ("Revise later").

*(v0.5 [13] — B2's command as shipped, `S/story_v3/commands.py::_reopen_action` (`:237-367`).)* The
guards are B2's; three lines are LOCK-specific and B5 makes them gate-aware: guard (a) refuses every
gate but `SEASON_CONCEPT` (`:253-257`); guard (d) requires `PROPOSED` (`:306-310` — `PLANNED` at
STORY LOCK); guard (e) counts `story_v3.propose` jobs only (`:316-337`). The effect builds a
`SeasonConceptLockHandler` directly instead of asking the registry (`:352-355`). Guards (b), (c),
(f) and (h) and the owner check are already gate-generic; the idempotency scope and the `202
REOPENED` body are the route's (`POST /v3/seasons/{season_id}/gates/{gate}/reopen`,
`S/review/v3_api.py:292`, gate-generic). B2's test
`test_reopen_refuses_a_gate_whose_phase_has_not_shipped` pins the STORY LOCK refusal
(`X/integration/v3/test_v3_reopen_gate.py:240-254`). One fact of order: the `#2` track lock
(`:262-264`) precedes the owner probe (`:268-270`), the reverse of A1's `decide`, which probes with a
plain read before any track lock (`S/core/v3_gates.py:404-409`).

## 8. B5's command rows (phase-B §9; B1 §6 format)

| Command | Actor | Scope / revision owner | Prerequisites | Effect (edges) | Writes · jobs · events | Replay | Activation |
|---|---|---|---|---|---|---|---|
| `reopen_v3_gate(gate=STORY_LOCK, scope)` | Operator (human session + CSRF; owner scope enforced, PB5-1) | season: `season_tracks.revision` | §7 | opens a fresh activation over the recomputed binding | W: `gate_activations` row · J: none · E: `gate.opened` | idempotency key | **B2** (command); the STORY LOCK entry lives with **B5** |

**Cut with phase-B v0.7 (post-pilot B7 — OB-12/OB-13):** the `edit_tier` and `create_extension`
rows; the tab-3 tier controls invoke the `TIER`-targeted STORY LOCK Revise instead. **Revision
effects per command (B1-10 discipline):** `reopen_v3_gate`'s advance is `open_gate`'s own. A
matching replay returns the stored response and writes nothing; the same key with different
parameters raises `IdempotencyConflict`.

**Decision-callback and finalization entries (B5-8 — the scoped rows §9 audits; A1 §5/§6's common
events and replay rules are inherited, not restated):**

| Entry | Writes · jobs · events beyond A1's `approval.recorded`/`gate.decided`/`track.advanced` |
|---|---|
| STORY LOCK **Approve** (season branch; the extension branch is B7's — OB-12) | W: episodes + `episode_tracks` + accounts (A2 §7) + `v3_episode_story_bindings` + the planning advance + **the lock-approval provenance row (B5R2-4, §2.1 — written before the bump)** + the `content_revision` bump · J: **the CD7 `cast_v3.enter_casting` enqueue when the composition registers the job type (OB-8; B1 §8's row)** · E: `episode.created` + `track.created` per episode (A2's) |
| STORY LOCK **Revise**, non-tier targets | W: the notes rows (A1's) · J: the regeneration rounds for exactly the noted units (`plan_episode(n)` / scoped `story_v3.bible` / the seam round), enqueued in the decision transaction; the critic's enqueue belongs to the round's last member (phase-B §7.1) · E: none beyond A1's |
| STORY LOCK **Revise**, tier-only target | W: the tier change + affected document versions (profile/demand/critic) — **no fence bump, no supersede, no open** · J: `story_v3.season_critic` (origin `human-revise`) in the decision transaction — **no asynchronous members, so the direct enqueue is the round's sole critic enqueue (B5R2-5)** · E: none beyond A1's; the successor opens at finalization, after the decision commits |
| STORY LOCK **Revise**, **mixed targets** (tier + episode/bible/seam; B5R2-5) | W: the notes rows (A1's) + the synchronous tier change + affected document versions — **no fence bump, no supersede, no open** · J: the regeneration rounds for the noted non-tier units, enqueued in the decision transaction — **no critic enqueue here: its sole enqueue belongs to the last regeneration member's completion join** (phase-B §7.1) · E: none beyond A1's; the successor opens at finalization, after the decision commits |
| STORY LOCK **Reject** | W: nothing beyond A1's row (no episode-creation authority; planning stays `PLANNED`) · J: none · E: none beyond A1's |
| **Finalization, initial** (inline in the last completer) | W: the findings + demand-list + `story-lock` document writes, the `BIBLE → PLANNED` advance, the activation open · J: §1 step 5's continuation enqueues (promotion join) · E: `gate.opened` (+ `track.advanced`) |
| **Finalization, re-** (after a Revise/repair round) | W: a fresh findings + `story-lock` version + the activation open — **`PLANNED` retained**, no repeated edge · J: as above, over the round's members · E: `gate.opened` |

### 8.1 The Tab 3 read model (P12, as built — phase-B §10; B6 consumes it and adds no backend transaction or migration)

`S/story_v3/story_lock_view.py` — `StoryLockView` and `build_story_lock_view(tx, store, season_id,
handler_available=)` — behind ONE read route, `GET /v3/seasons/{season_id}/story-lock`
(`review/v3_api.py::build_v3_story_router`), through `StoryV3Service.story_lock_view(principal, season_id)`
(`commands.py`). B6 reads the payload and posts the typed `V3DecisionCommand` to the existing decision route;
B5 builds no template, script or page. The field list is the brief's "What B6 needs from B5" (its defaults,
kept); the pins below are what the brief and this note left open.

- **[b5-44] Where it lives and where it is served.** Plain `ContractModel`s OUTSIDE `S/contracts/` — no
  generated schema moves (`make contracts-check` stays 146 / 118 / 190; whether it should become a generated
  contract stays a pending-ruling item). The route rides the story router, so it is served wherever
  `services.story_v3` is: `build_services` and the staging app (`serve.py` is unedited). The production
  composition composes no `StoryV3Service` (B2's recorded gap), so it serves neither the intake, the reopen nor
  this read route — recorded, not fixed. Owner-scoped like every scoped read: a foreign, a missing or a trackless
  (non-V3) season answers `404`, exactly like a missing one; no human session → `401`/`403`. Plain reads on a
  readonly transaction — no lock, no write, no tracer event.
- **[b5-45] Two renderings, one shape.** The FULL view when `finalization.current_binding` resolves — the binding
  recomputed from current content, what the handler's own `binding()` answers (its hash does not depend on the
  clock); otherwise the PARTIAL view (planning not complete, or finalization's own read refuses): what exists is
  shown — the episodes so far, `binding_units` `[]`, `demands` `null`, `approve_blockers` `[]` — and nothing is
  invented. Every field is present in both. The test file's `_GOLDEN` pins every field of every nested model by
  name and type (read from the models themselves) and is walked over every payload of the file: no key appears or
  vanishes between states, no `None` where a list is meant.
- **[b5-46] `version_status`** (C-M5), per episode: `re_planning` when a live `story_v3.plan_episode` job of the
  scope names it; else `superseded` when the pack's version is not the one the CURRENT binding document names;
  else `current`; `missing` when no pack exists.
- **[b5-47] The round and its blast radius** (phase-B §5.2 step 3). A round's identity is its cause (§1): ONE live
  job is read back up the chain — a promotion job's cause is the critic that planned it, the critic continuation's
  is the member that completed last, a member's cause is the round's ORIGIN — so the critic and the promotions that
  END a repair or Revise round still name it. `state`: `planning` (the initial round — no origin on its carrier),
  `repair` (`automatic`), `revise` (`human-revise`), `idle` (no planning job of the scope is live). `members`: the
  round's jobs by cause plus the chain and the live jobs — a retried member shows the job that stands for its work.
  `replanning_now`: the episodes a repair/Revise round has taken on (its plan members, whatever their status); for
  the initial round, the episodes being planned. `deferred`: the rest of the round's authorized CEILING while its
  chain is advancing (a plan or scoped-bible member live); empty once the critic continuation stands — every
  episode of the ceiling is decided then (a survivor, the finale or the cap ended it). **A round blocked on a
  FAILED or CANCELLED member reads `idle`**: the blocked state and its Retry action are A5's `progress.json`; the
  cancelled-member gap stays the recorded finding.
- **[b5-48] The seam's threads carry their DERIVED status** (PB-12): `season_rules.derived_seam_status` over
  `season_rules.settled_debts(packs)` — the stored label is never shown as the status (in the partial view, over
  the packs that exist). A label that disagrees with its derivable status is the critic's CRITICAL, shown as a
  finding beside it.
- **[b5-49] `binding_units` are the handler's own targets.** Built from `story_lock.unit_index` — the one source
  A1's recorder validates every note's targets against — in its order (the packs ascending, the sections, the seam,
  the tier keys sorted), each with what B6 shows beside it: an episode's number; a section's path; a tier unit's
  character key, its current tier (the effective table's) and `requested_tier_values` — the three bare values its
  note body may carry. `tiers[]` is the same table sorted by key — the binding's own order (§2.1).
- **[b5-50] `approve_blockers` mirror the Approve callback's (a)–(c)** as they read now: one line per open
  CRITICAL (`<rule_id> — <target kind> <ref>`), "the activation was not opened over the current binding", "the
  current binding document is not the one the activation was opened over", "the binding's tier table is not the
  revalidated one". Never (d): the budget attach is not pre-checked. A PREVIEW — the callback stays the authority
  (the tests pin that a refused Approve's `blockers` equal the payload's).
- **[b5-51] `invalid_dependents` and `impact_preview`**: the episodes of the CRITICAL `continuity-dependent`
  findings and of the over-cap finding (`season_rules.impact_preview_episodes` — the pinned grammar) in the CURRENT
  season report. A finding's `target.episode_number` is set for a `pack` or `episode` target whose ref is digits.
- **[b5-52] `handler_available`** is whether THIS composition's story service holds a STORY LOCK handler — the
  same registry `reopen_v3_gate` asks (guard (g)); before one is registered a decision answers `NOT_AVAILABLE`
  there, and the read model says so over the same route.
- **`decision` is not a command.** B6 copies its concurrency fields into a complete `V3DecisionCommand` (it adds
  the season, the action, a fresh idempotency key and the notes or the reason). P12 proves a real JSON Revise
  assembled from the payload, and "Revise these too" as one note per listed `invalid_dependents` episode.

## 9. Transaction and lock audit (phase-A §6 = A1 §9's table; the task brief's "A1 §7" pointer is
recorded in the header)

Normative order: **1** idempotency → **2** `season_tracks`, then `season_extensions` → **3**
`episode_tracks` (id order) → **4** scope domain rows → **5** jobs (id order) → **6**
provider-operations/leases → **7** budget (A2 §8.1's stages). Every B5 mutation:

| Mutation | Locks in order | Verdict |
|---|---|---|
| Season-critic handler — **phase 1: the LlmStep** (B5-5) | A0's step protocol **outside any completion transaction**: durable intent — **#5** job SHARE under `lease_guard` → **#6** provider-operation advisories + invocation/operation INSERTs (`provider_ops.begin`) → **commit** — then the external call with no data locks held; waits/defers/lease-loss return with **no completion-transaction write** (janitor + phase-A0 §5.3 reconciler own recovery) | conforms (phase-A0 §5.1/§5.2; the A1 §9 begin/rearm shape; no #2 lock is taken, so no order to invert) |
| Season-critic handler — **phase 2: the D5 completion transaction** (B5-5; **chain as pinned by OB-1**) | on valid completion: **#2a** `season_tracks` FOR UPDATE **before** job locks → `fence` on the held rows (re-entrant) → **#4** `seasons` FOR UPDATE only if this completion may advance planning or open a gate → **#5** its own job row via `finish_in` (FOR UPDATE first — never `lease_guard` SHARE first, v1.4 LO-5) → **#4** document writes (findings + round persistence; re-plan pack versions — L27-guarded, OB-2) → the join read over persisted members (plain reads) → `advance_planning`/`open_gate` (re-entrant; activation INSERT is LO-6) → continuation `enqueue` (INSERT; fence SHARE re-entrant) → the L2 outbox leaf last (v1.4 §4); the runtime outcome `CompletedInTransaction` + `JobService.finish_in` (`S/workers/runtime.py:412`, `S/core/jobs.py:1066`; OB-9) | conforms (D5; B1 §8's row; B-T6 asserts the tracer records the chain with no LO-1/LO-5 event) |
| Finalization, **initial** (inline in the last completer; B5-8) | #2 held (the completer's) → **#4** demand-list + `story-lock` document writes + binding verification reads → `BIBLE → PLANNED` track update → `open_gate` activation INSERT — one atomic commit with the completion (PB-3: transition before activation) | conforms *(v0.5 [7]: the `#4` `seasons` FOR UPDATE precedes `#5` in the completer's chain, as D5's "only if this completion may advance planning or open a gate" clause says. A `promote_profile` completion takes no `#4` today (`S/story_v3/promote_profile.py:433`, proved by `X/integration/v3/test_lock_order.py:3312`): the completion that may finalize — every other required member already SUCCEEDED, read under the already-held `#2a` row before any job lock, since a rank-4 lock cannot follow `#5` (LO-1) — takes it; one that is not the last member keeps B3's shape.)* |
| Finalization, **re-** after a Revise/repair round (B5-8) | #2 held → **#4** fresh findings + `story-lock` version + activation INSERT — **`PLANNED` retained**, no track-edge write; same atomicity with the completion | conforms (PB5-3-analogue, §2 step 4) |
| STORY LOCK Revise, non-tier or mixed targets (B5-8, B5R2-5) | **1** → **2** track FOR UPDATE → **4** the notes rows (**mixed: the synchronous tier change + affected document versions here, before the enqueues — no fence bump, no supersede, no open**) → **#5** the regeneration-round enqueues (`plan`/`bible`/seam) inside the decision transaction — **no critic enqueue in this transaction when asynchronous members exist; its sole enqueue rides the last member's completion join** (phase-B §7.1) → single revision advance | conforms (A1 §5 step 8: "handler callback enqueues only") |
| STORY LOCK Revise, tier-only target (B5-8, B5R2-5) | **1** → **2** → **#4** tier change + affected document versions (**no fence bump, no supersede, no open**) → **#5** the `human-revise` season-critic continuation enqueue — **direct: no asynchronous members exist, so this is the round's sole critic enqueue** → single revision advance | conforms (§6; the cut standalone entry's supersede/open/advance writes are absent by design — OB-13) |
| STORY LOCK Reject (B5-8) | **1** → **2** → **4** the approval/notes rows only → single revision advance; **no #5, no #7** | conforms (A1 §6's row) |
| STORY LOCK Approve, season branch | **1** → **2** `season_tracks` FOR UPDATE → **4** seasons/approvals/notes → episode + `episode_tracks` INSERTs (A2 §7) → **#7** stage 3 mutex → stage 4 (setup lock → SEASON create → parent set → `EPISODE` accounts → steps — A2 §4) → **#4** binding INSERTs → planning advance → **#4 the lock-approval provenance INSERT (B5R2-4, before the bump)** → `content_revision` bump → **#5 the CD7 `cast_v3.enter_casting` INSERT when registered (OB-8; LO-6; fence SHARE re-entrant)** → single revision advance | conforms (A2 §8.2's row + B1 §8's binding row, composed) |
| `reopen_v3_gate` (STORY LOCK) | **1** → **2** track (season) → `open_gate` admission checks → activation INSERT | conforms (A1 §6's row) |
| Closure revalidation reads, builder-admission checks, `resolve_prompt`, the approved-binding resolver's provenance read *(25 Nov critique [c3])* | plain reads, no locks (A1 §7's read row) | n/a |

The only #6 locks B5 touches are phase 1's A0 protocol writes (their own audited row above — the
seam's, not a B5 transaction's); every B5-owned completion or decision transaction takes #2
before #4/#5/#7, and the seam mandates #2 before job locks. No inversion.

*(v0.5 [14] — LOCK-ORDER v1.4.1 facts.)* The file already carries the two rows these transactions
need, so no row is added: **W3** (§5) — "A1 STORY LOCK decision (PN7): rank 3 after rank 4 — it locks
only `episode_tracks` rows it inserted itself (LO-6)" — which is the Approve's `create_v3_episodes_in`
inserting `episode_tracks` after the `#4` `seasons` row; and the §3 "(v1.4, B)" guard row for
`v3_story_documents` and `v3_episode_story_bindings` (guarded by the owning season's L27 row, which
every B5 transaction holds first). In the Approve row the binding INSERTs and the provenance INSERT
follow the `#7` budget attach: both are own-row INSERTs (LO-6) whose FK parents the transaction
already holds — the approval event is its own row, and the activation row has been KEY-SHARE-locked
since the recorder's DECIDED insert at step 7 — so neither is a waiting acquisition and LO-1 is not
engaged; the tracer does not trace FK locks (LO-8: code review checks it). The phase-2 row's anchors
are `S/workers/runtime.py:407-413` and `:426`, `S/core/jobs.py:1168`.

## 10. Acceptance mapping (phase-B §12; B5's gate rows B-T7..B-T10 — B-T11 is B7's, OB-12)

| Row | B5 alone passes | Clauses needing C/E/F (surface in B5's build) |
|---|---|---|
| **B-T7** (V3-AT-3 family) | every clause: all-24-pack renderability fixtures (B4 planned them; the critic catches each injected defect through typed-effect derivation — wardrobe-day both halves, unknown `debt_id`, RESOLVED-in-finale); the 6-vs-7 repair-membership boundary with impact preview; **the B5-5 boundary: waits/defers/lease-loss during the critic's phase-1 LlmStep leave no completion-transaction write, and the phase-2 completion transaction runs only on valid completion — malformed-output content attempts never consume the episode-repair budget** | none |
| **B-T8** (V3-AT-4) | every clause: demand completeness two ways; ID stability across a Revise; one promotion → one `promote_profile` call; the `EXTRAS_ROLE`→`CHARACTER` merge; post-promotion re-validation; **the D5 join clauses re-run for B5's joins: two concurrent last-promote completions → exactly one finalization; commit-boundary death → recovery re-evaluates over persisted members** (B-T6's seam clauses, exercised on B5's join set) | none (B3's promotion handler is a shipped prerequisite, not a co-owner) |
| **B-T9** | all N rows + tracks + accounts + bindings in one transaction; the OB-11 fault-injection points (after the `episodes` INSERTs, after the budget attach (`create_v3_episodes_in`), after the `v3_episode_story_bindings` INSERTs, after the CD7 enqueue (OB-8)) each roll back with unchanged counts, an OPEN activation and unchanged revisions; `content_revision` bump; the cadence selector never creates V3 episodes (`S/scheduling/service.py:199` guarded, A1 §7); **the CD7 stub case (OB-8): with a registered `cast_v3.enter_casting` stub exactly one such job exists after Approve, and none after a rolled-back Approve**; the compatibility read; the pack byte-unchanged (PB-10) | none in the row; **step 4 (casting) starts only when C's handler registers** — B5 asserts `NOT_AVAILABLE` for CAST_LOCK, never opens it |
| **B-T10** | scoped Revise on *k*; `continuity-dependent` blocking; post-Revise reporting without regeneration (PB-4); bible-section/seam/tier revises (C-M18) with the tier revise through the real decision route (PB-5) **and the mixed tier-plus-pack round through the same route (B5R2-5): the tier update lands synchronously in the decision transaction, the pack re-plans asynchronously, and the critic starts only at the last member's completion — never before**; **the refused demotion (OB-13): a tier Revise whose demotion would drop a voice or identity demand is refused and the decision rolls back**; the PB-11 blocker split; Reject → `reopen_v3_gate` → Revise on a fresh activation | none |
| **B-T11** | **Cut to post-pilot B7 with the extension branch (OB-12)** — the v0.3 row (eligibility refusals, atomic creation rollback, builder admission, the synthetic published canon, the extension Approve branch, the B5-2/B5-4/B5-7/B5R2 additions) moves with §5 and is re-audited when B7 builds | the real published-canon source and the extension decision screen/viewership windows stay **F's** (phase-F §8.4) |

Beyond the rows: the STORY LOCK screen's cost forecast and image-volume projection stay
`NOT_AVAILABLE` until C (phase-B §4.3); `text_zh` remains a planning aid — delivered captions are
E's (phase-B §15); the real-person/brand check is C's output inspection (C-M6). B-T6's
registry-prompt clause extends to B5's season-critic `FrozenLlmCall`s (§1.5).

*(v0.5 [15] — the B-T6 split, as B4's accepted brief pins it; corrected 25 Nov, critique [c4].)* B-T6's thirteen
clauses are B4's
gate: B4 proves a–h, l and m on its own three calls and i, j and k on the plan join. **B4 owns (f) and (g)** — its
episode limits and its episode critic switch. B5 re-proves
**(a)–(e), (h), (l) and (m) on its new call paths** (the season critic's, the scoped bible round's) and **(i), (j) and
(k) on
its own joins** — two concurrent last-`promote_profile` completions → exactly one finalization; death
at the commit boundary mid-join → recovery re-evaluates over persisted members; a failed or cancelled
sibling (a re-plan, the scoped bible job, a profile job) never satisfies a join. They stay B-T6's
clauses; B5's report maps each to its test. (Clause letters as B4's brief uses them: a crash mid-call,
b invalid output, c `QUOTA_5H`, d provider refusals, e the stale fence, f the limits, g the episode
critic switch, h the OB-3 oracle, i concurrent completions, j death at the boundary, k a failed
sibling, l never finished twice, m the tracer chain.)

## 11. Risks

| Risk | Mitigation | Owner |
|---|---|---|
| Finalization inline in a completer lengthens the completion transaction (demand derivation over 24 packs) | deterministic, read-mostly derivation under the already-held #2 lock; the B-T6/B-T8 commit-boundary cases cover process death mid-join | B5 builder |
| A parked-A2 R4 change moves `create_v3_episodes_in`/`md_effective_cap`/amendment shapes | B5's §5/§8/§9 cite A2 sections, not line numbers; the dependency is recorded (§13 OQ-5) — a shift is a re-audit of those sections, not a redesign | orchestrator |
| Repair-cascade cost at the season critic (up to 6 episodes × 2 rounds re-planned serially) | the persisted membership + impact preview + operator checkpoint (PB-4); blast radius on the wait state | Operator (pacing) |
| (B7, post-pilot — with §5) The authorization's funding predicate over- or under-shoots (multiple amendments; an amendment partially consumed by a prior extension) | §5.1's two-part check (the named row's delta **and** the current envelope) + OQ-2 | B5 |
| (B7, post-pilot — with §5) Extension binding encoding drifts from C's cast-lock preimage discipline | §2.1 pins the identical per-member triple + canonical ordering; C §8 consumes the record by key, not by re-derivation | B5/C boundary |
| (B7, post-pilot — with §5) A frozen snapshot authority diverges from later reality (an extension created pre-C keeps its `absent-until-C` CAST slot; a pinned season document is later revised) | B5-2's ruling: the snapshot is the authority **as pinned at creation**; C consumes the explicit sentinel, never an implicit "latest"; a season revision after the pin is exactly what PB-9's pin-and-verify discipline exists to surface — a mismatch refuses, it never silently re-points | B5/C boundary |
| A future edit sneaks a completion-transaction write into the critic's phase 1 | Phase 1 owns no completion surface — its only writes are A0's durable-intent rows under the job's own locks; B-T7's boundary case asserts no completion writes on wait/defer/lease-loss | B5 builder |

## 12. Alternatives rejected (one per major choice)

| Choice | Rejected alternative | Why rejected |
|---|---|---|
| Finalization inline in the last completing handler (§2) | A dedicated finalizer job type | the family adds no second job system (phase-B §16); the D5 seam exists precisely so joins commit atomically with completions (PB-1/PB5-2) |
| The tier table as a derived projection inside the binding (§2.1) | A stored `tier-table` document (new `contract_type`) | phase-B §5.4 lists it as a member, not a record; a derived projection adds no vocabulary to B1's enforced CHECK (D6-clean) |
| (B7, post-pilot) A sibling `create_v3_extension_episodes_in` (v0.3 §5.5) | Reusing `create_v3_episodes_in` with flags | PB-7: the initial path (SEASON creation, setup attach, base cap) must not run again; flags would reopen A2's accepted row for a B concern |
| (B7, post-pilot) A dedicated authorization table (v0.3 §5.2) | Range/count columns on `season_extensions` | PB-8 names an immutable, append-only, guarded authorization; A1 0030's table is A-owned and mutable-tracked — B does not edit an A table's enforced shape |
| `edit_tier` as two implementations (command + decision entry) | One shared internal operation (§6) | PB-5's ruling: one name, one implementation — and OB-13 cuts the standalone entry for the pilot: the command + its two-entry shape return with B7 |
| (B7, post-pilot) Builder admission at enqueue only (v0.3 §5.3) | Dispatch-only checks | enqueue-time refusal keeps a bad job out of the queue and the semantic-key space; dispatch re-validation is the defense in depth (A1's replay guard shape) |
| (B7, post-pilot) The extension-context snapshot as columns on the authorization row (v0.3 §5.2) | A separate snapshot table, or a `v3_story_documents` record | the authorization and its context are one creation fact with one guard and one atomicity unit; a new slug would cross B1's enforced CHECK vocabulary (D6), and a second table would re-state the append-only guard for no gain |
| The critic's LlmStep outside the completion transaction (§1) | All handler steps inside one caller transaction (v0.1) | A0's protocol commits durable intent before submission and returns waits across executions — a caller transaction cannot return a wait; holding #2 track locks across a minutes-long Opus call would serialize every decision on the scope (B5-5) |
| The lock-approval provenance as its own append-only table (B-6, §2.1) | Selecting the binding version by matching `binding_sha256` against the activation, or adding document columns to `gate_activations` | B5R2-4: the activation stores no document version (A1 §2.3) and tier edits create multiple same-fence binding versions — hash-matching re-derives identity at every reader instead of recording it once in the approval's own transaction, before the fence bump; B never edits an A table's enforced shape (D6), so the association is a B-owned append-only fact every downstream reader and extension pin resolves through |

## 13. Open questions

| # | Question | Recommendation |
|---|----------|----------------|
| OQ-1 | **(B7, post-pilot — with §5, OB-12)** The extension's first `plan_episode` driver — RESOLVED by the round-1 critique (B5-6); no longer open. v0.1 recorded the gap: B1 §7's row says "J: none", A1 §6's row likewise, yet something must start planning and PB5-4's "builder admission" presumes enqueue-time enforcement has a first enqueue to guard. | **Adopted:** `create_extension` enqueues `story_v3.plan_episode(episode_start)` on the extension scope **in the same creation transaction** — authorization + scope + context snapshot + initial seam + first job atomically; the admission check passes in-transaction by construction and guards every later enqueue/retry (§5.1). Recorded as a **D6 register row amending B1 §7's inherited "J: none"** — a deliberate, registered delta, never a silent edit (§5.3, §8). The alternative — a separate operator "start planning" command — stays rejected: it adds a command surface the spec's §9 table does not carry. |
| OQ-2 | **(B7, post-pilot — with §5, OB-12)** The "funding the requested count" predicate (PB5-4). A2 §5 records money only; the named amendment need not be the latest; a prior extension may have consumed part of an earlier raise. | The two-part check of §5.1 item 5 (the named row's own delta ≥ count × base **and** the current `md_effective_cap` − committed ≥ count × base). **Recorded against parked A2 (R4 pending): if A2's R4 reshapes amendments or `md_effective_cap`, this predicate is re-audited, not silently kept.** Not resolved here beyond the recommendation. |
| OQ-3 | **(B7, post-pilot — with §5, OB-12)** Production step rows for the appended episodes. A2 §4 step 6 minted `step_05..step_09` + the `episode_production` envelope at initial LOCK scaled by count; PB-7 says that path must not run again — but nothing else raises step caps. | B5's branch mints **no** step rows; the operator's SEASON amendment carries `step_deltas` (A2 §5's mechanism, validated by A2's own guards). Recorded against parked A2: the split of "who mints extension steps" stays with the amendment until R4 rules. |
| OQ-4 | **(B7, post-pilot — with §5, OB-12)** The extension binding's member encodings — RESOLVED by the round-1 critique (B5-1/B5-2); no longer open. v0.1 asked: the bible member's fallback when no extension-scope bible record exists; the CAST slot's representation; whether pinned authorities belong inside the hashed payload or beside it. | Pinned: the hash split is §2.1's — `binding_sha256` over the typed member preimage, `content_sha256` staying B1's whole-record seal; the authorities are **§5.2's snapshot, frozen at creation** — the CAST slot is the exact approved reference when the season has one, otherwise the explicit `absent-until-C` sentinel, and **C's deployment never rewrites an existing snapshot** (v0.1's "C's registration replaces it" is withdrawn — it contradicted frozen authority); the authorities ride **inside** the `binding_sha256` preimage as a typed payload field group (§5.4); the bible member is §5.1's effective-bible resolution (the extension-local record once written; the pinned season triple until then). |
| OQ-5 | **(B7 re-audits the §5 touchpoints with it; the §3.1/§9 rows below re-audit now)** A2 v1.3 is parked (R4 pending) and B5 consumes §4 (the attach), §5 (amendments) and §7 (`create_v3_episodes_in`) as facts. | Treat them as binding inputs exactly as written; B5's build re-audits the four A2 touchpoints (§3.1 step 1, §5.1 item 5, §5.5 steps 2–3, §9's two Approve rows) if R4 lands first. Recorded, not resolved (the task's instruction). |
| OQ-6 | **(B7, post-pilot — with §5, OB-12)** `season_extensions.closed_at` has no B5 writer — the extension scope outlives B (its own CAST lifecycle, master §2.2), and `create_extension` refuses while one is open. | Correct as-is: closure belongs to the extension's CAST completion (C) or an operator close action, both outside B5. Recorded so the B-T11 "no open extension" refusal is read as lifecycle-correct, not a leak. |
| OQ-7 | **The `story-lock` record key vs phase-B §2's table.** Phase-B §2 writes `story-lock:<content_revision>`; B1 §2.1 (accepted, enforced slug list) pins `story-lock:<scope>:<content_revision>`; C reads by B1's key (phase-C-spec.md:593). | Follow B1 §2.1 (the enforced vocabulary); the spec's shorter form is the same convention at scope elision. No action beyond this record. |

## v0.5 open rulings (25 Nov 2026 — where an as-shipped fact meets a v0.4 sentence; none applied)

Each item records a fact B1–B4 changed or made precise, the v0.4 sentence it meets, the options and a
recommendation. **The v0.4 text stands unchanged**; the build brief (`b5-build-brief.md`) names which
option it builds meanwhile — **or, since the 25 Nov critique of the brief, none: for OR-1 and OR-3 the brief's stopped
packages wait for the ruling** *(25 Nov critique [c11])*.

**OR-1 — the CD7 continuation cannot be fenced at the revision its own decision writes.** §3.1 step 5
and §9's Approve row enqueue `cast_v3.enter_casting` inside the decision transaction, keyed
`enter-casting:<scope>:<content_revision>`. Facts: the callback is A1's step 8 (`S/core/v3_gates.py:
479`); the `content_revision` bump is step 9's single revision writer (`:492`, `:300-301`); every
tracked enqueue runs the admission fence at equality before its INSERT (`S/core/jobs.py:663-689`), and
`fence` raises `StaleContentRevision` when the scope is past the expected value and `Conflict` when the
expected value is ahead (`S/core/v3_tracks.py:270-315`). A CD7 job enqueued in the callback with the
pre-bump value passes `enqueue` and is **stale at its first claim** — cancelled `STALE_CONTENT` before
any handler runs; one with the post-bump value is refused by `enqueue` ("a fence value from the
future"). A1 has no post-advance callback. No other B5 enqueue is affected: finalization and Revise
advance `revision` only.
- **A (recommended) — fence and key the job at the revision the decision is about to write.** One
  additive, default-off keyword on `JobService.enqueue` (A3's front door) admitting `expected ==
  current + 1` only for a caller inside a lock-APPROVE decision of that scope; `LOCK_FENCE_GATES`
  makes the +1 deterministic. CD7's letter holds (one enqueue in the decision transaction; B-T9's
  fault point after it) and the job is current at C's first claim. Cost: one listed edit to A1's seam
  file with A1's and A3's suites re-green — outside B5's edit rules without this ruling.
- **B — enqueue after commit.** The decision's own `gate.decided` event is the durable intent; an
  outbox consumer enqueues the job in its own transaction at the post-bump revision, idempotent on the
  semantic key. No A-code edit; CD7's "in the decision transaction" becomes "atomic intent plus an
  idempotent after-commit enqueue", and B-T9's "after the CD7 enqueue" fault point becomes the event
  append.
- **C — the call shape as v0.4 wrote it.** The shipped
  `enqueue`, fenced **and keyed** at the pre-bump value (the only value the front door admits). B-T9's
  two CD7 clauses hold as row counts; nothing is enqueued while C's type is unregistered (the whole pilot); the job
  is dead on arrival once C registers it, so C1 must land A or B before trigger (a) is relied on. The
  key must carry the same value as the fence — a post-bump key would make C's own later trigger dedupe
  onto the stale job. *(25 Nov critique [c11]: C was the build brief's fallback while this was open; it no longer
  is — **P9 builds nothing until this is ruled.** The ruled implementation must preserve OB-8's single in-transaction
  enqueue and OB-11's fault points, and prove with an offline registered stub that the committed job carries the
  post-Approve fence and reaches its handler through normal worker admission, and that a rolled-back Approve leaves
  no job.)*

**OR-2 — the round's origin and authorized set cannot persist "with the findings version".** §1 step
3. Fact: `CriticReportV3` as shipped carries `scope`, `episode_number` and `findings` only
(`S/contracts/v3_story.py:729-746`); the record models are generated contracts (`make contracts-check`
146 / 118 / 190).
- **A (recommended) — the round facts persist in the job rows of the same completion transaction.**
  The season critic's own input already carries `round`, `repair_origin` and
  `authorized_episode_numbers` (B1 §6); each re-plan's carrier repeats them; the impact preview is one
  finding's `evidence` in a pinned grammar and a typed field of the job's `Succeeded.result`. PB-4's
  "before any re-plan starts" holds by atomicity — the findings version, the result and the re-plan
  enqueues commit together. No contract changes.
- **B — `CriticReportV3` gains optional round fields** (origin, authorized set, preview): a B1
  record-model change and a generated-schema change, B1's contract-bump territory — not B5's to make.

**OR-3 — the scoped `story_v3.bible` round has no prompt that can carry a note.** §3.2 and §4 item 4
regenerate noted bible sections and the seam through "a scoped `story_v3.bible` round". Facts: the
registered `story_v3.bible` v1 text has no revision block and renders the approved proposal, not a
current bible (`S/story_v3/prompts_b3.py:379` — `:345` at the build base — `, `:441`); `_pinned_text` refuses a pin naming another
prompt (`bible.py:239-256` — `:244-261` at the build base); a round > 1 job today regenerates the whole bible from unchanged inputs
(`bible.py:814-826` — `:824-836` at the build base).
- **A (recommended) — one new B5-owned registered prompt**, `story_v3.bible_revision` v1,
  `owner_package='B5'`, Opus: rendered over the current bible's noted sections (or the seam) and the
  notes, returning only the revised parts; the scoped round merges them into the current bible and
  runs B3's two critics unchanged. Registered texts stay immutable and B3's v1 row is untouched. It is
  a second B5 prompt, which phase-B §7.3's table does not list.
- **B — version 2 of `story_v3.bible`** with a revision block, registered by B5 under B3's prompt id:
  the same text change under the owning package's id; B3's round-1 jobs stay pinned to v1.

*(25 Nov critique [c11]: the build brief's first draft built option A as its fallback while this was open. §1.5 above
names one B5 prompt and phase-B §7.3 lists only the season critic prompt for B5, so **the scoped bible and seam prompt
path builds nothing until this is ruled**; after the ruling the authorized prompt is implemented, registered and its pin
tested under OB-3, without editing an existing registered prompt version.)*

**OR-4 — "a round that would exceed 6 stops": before the first re-plan, or at the sixth?** §1 step 4.
Which later episodes' continuity input changed is known only after each re-plan (the closure
revalidation of §4), so the full set cannot be counted up front.
- **A (recommended) — the authorized set is the cap-bounded range from the earliest named episode**
  (`e..min(e+5, N)`), persisted before any re-plan; the chain advances while the next episode is an
  invalidated dependent and stops at the first survivor, the finale or the cap. The seventh would-be
  member is recorded as a CRITICAL with the impact preview and the flow continues to finalization.
  B-T7: six affected → all six re-plan; seven → six re-plan and the seventh is previewed (phase-B
  §5.2's "may expand within the persisted limits"). *(25 Nov critique [c11]: the persisted range is a **ceiling**,
  not the required set — B4's join as briefed re-plans every episode of the round's set, so B5's single join decides,
  under the scope lock at each member's completion and through closure revalidation, whether the next eligible episode is
  required, and persists the stopping decision and any over-cap impact preview with that completion.)*
- **B — predict the set from the finding's named packs and refuse to start when it exceeds 6.** A
  cruder blast radius, and no automatic repair for long cascades.

**OR-5 — later `plan_episode` rounds carry no operator note.** §3.2: "noted packs via
`plan_episode(n)` rounds". Fact: B4's brief gives `PlanEpisodeStepInput` no note input (its L15). A
re-plan whose prompt carries no note regenerates from unchanged inputs — the note recorded and
dropped.
- **A (recommended when B4's as-built architect render has a previous-findings block) — the notes ride
  that block as value lines**: a `revision_approval_event_id` carrier on the step input, the notes read
  from the persisted rows. No registered text changes.
- **B — version 2 of the architect prompt with a revision block** (as OR-3 B). The builder stops that
  package with NEEDS RULING only if neither is possible without editing B4's registered v1 text.

### Opus rulings on OR-1..OR-5 (25 Nov 2026 21:00Z; DECISIONS "B5 open rulings") — ALL RULED, build these

- **OR-1 → A.** `JobService.enqueue` gains one additive, default-off keyword that admits `expected == current + 1`
  **only** when the caller passes the live lock-APPROVE decision context of that same scope (an object A1's decision
  transaction hands the callback, never a bare boolean). The CD7 job is keyed and fenced at the post-bump revision.
  This is the one authorized edit to A1/A3 seam code (`S/core/jobs.py` enqueue, and the context hand-off in
  `S/core/v3_gates.py`'s callback step); A1's and A3's suites stay green **unedited**. Required tests (offline,
  registered stub handler):
  - the committed job carries the post-Approve fence and reaches its handler through normal worker admission;
  - a rolled-back Approve (each OB-11 fault point) leaves no job and no bump;
  - `+1` without the decision context, or with another scope's context, is refused as today ("a fence value from the
    future");
  - OB-8's single in-transaction enqueue and B-T9's fault point after it hold.
- **OR-2 → A.** The round facts persist in the job rows of the same completion transaction; no contract change.
- **OR-3 → A.** One new B5-owned registered prompt `story_v3.bible_revision` v1 (`owner_package='B5'`), with the same
  model role as `story_v3.bible` v1. B3's registered v1 text and row stay untouched. Phase-B §7.3's B5 row is amended
  to list it (spec erratum, 25 Nov). Pin, replay and OB-3 tests are the same as for the season critic prompt.
- **OR-4 → A**, with the 25 Nov critique's [c11] reading: the persisted range is a ceiling, and the single join decides
  under the scope lock.
- **OR-5 → A** when B4's as-built architect render has a previous-findings block. Otherwise **B without stopping**:
  B5 registers version 2 of the architect prompt with a revision block, B4's v1 stays immutable and pinned for B4's
  jobs, and the report records which was built.

## 14. Traceability

**Phase-B findings pinned here (v0.4 — PB-7, PB-8, PB-9's extension half and PB5-4's extension
guards move to post-pilot B7 with §5, OB-12):** PB-4 (§1.3/§1.4, §4); PB-5 (§6); PB-7 (B7);
PB-8 (B7); PB-9 (§2.1; the extension pinning was §5.3/§5.4, now B7's); PB-10 (§3.1 step 2); PB-11 (§2, §3.1 blockers, §4 item 3); PB-12
(§1.1, §1 extension, §5.4); PB-13 (§2 steps 1–2); PB-14 (§3.3, §7); PB5-1 (§5.1 item 7, §7, §5.5
step 5); PB5-3-analogue for finalization (§2 step 4); PB5-4 (§5.1 item 5, §5.2, §5.3, §5.5); PB5-5
(§1.1); C-M2 (§1.4, §4 asymmetry); C-M3 (§6); C-M5 (§1 failure, §1.4); C-M7 (§2.2); C-M8 (§1
extension, §5.4); C-M9 (§1.1); C-M12 (§2.1, §1 step 5); C-M13d (§2 step 2); C-M18 (§4 item 4);
C-M19 (§1.1); PB-6 (§1.5); PB-1/D5 joins (§1, §2, §9); O-B1..O-B6 n/a here (B1's). **Round-1
critique findings integrated (all ACCEPTED, `b5-critique-rulings.md`):** B5-1 (§2.1); B5-2 (§5.1,
§5.2, §5.3, §5.4); B5-3 (§5.1, §5.4); B5-4 (§5.2, §5.3, §5.5); B5-5 (§1, §2, §9, §10);
B5-6 (§0, §5.3, §8, §13 OQ-1); B5-7 (§2.1, §3.1 step 4); B5-8 (§3.2, §6, §8, §9). **Round-2
rulings integrated (all 5 ACCEPTED, `b5-recritique-rulings.md`):** B5R2-1 (§5.3, §5.5, §10);
B5R2-2 (§5.2, §5.3, §10); B5R2-3 (§5.2, §5.3); B5R2-4 (§0, §2.1, §3.1, §5.2, §5.3, §5.4, §5.5,
§9, §10, §12); B5R2-5 (§1, §3.2, §6, §8, §9, §10). **B1
consumed:** §2.1 slugs, §2.2 store, §2.4 generation rounds, §2.5 registry, §2.6 bindings, §6 job
registrations, §7 command rows, §8 audit. **Downstream:** C §8's `cast_lock_hash` reads
`story-lock:<scope>:<content_revision>` (§2.1); E ED2 reads packs through B1 §4's reader; F §8.4
calls `create_extension` (§5.1) and owns the decision screen, viewership windows, calendar modes
and the published-canon source (§10). **Requirement coverage (phase-B §14):** R-3.4 (§2.2, B-T8);
R-3.5 (§3, B-T9/B-T10); R-3.7 mechanism (§8 seam + B7 — C-N19: the milestone is F's; OB-12).

— end of note —

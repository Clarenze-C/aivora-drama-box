# C1 build (GLM): the cast records and migrations 0085–0091, the §2.1 mapping, the §2.2 crossing register, the `v3_cast` contracts, `CastV3Store` and the workflow-aware lock/reference readers

Orchestrator: Opus (task of 28 Nov 2026; this brief drafted 29 Nov 2026, while B5's verify was running and B6 had not
started — B5's and B6's review files did not exist at brief time). **Revised 29 Nov 2026 under the Opus standing ruling:
the Codex critique of this brief and of the note (`codex-c1-brief-critique.md` — NO-GO, 12 BLOCKING + 1 SHOULD-FIX) is
applied to both files; where this brief disagrees with its first draft, the revised text wins.** Each applied edit
carries its finding's number `[c1]`–`[c13]`, the note's own tags. **Three things the critique changed — do not miss
them:** (1) **[c8] a V1 LO-1 inversion is known in the shipped base** — Step 0, item 4 checks it **before P1** and the
build stops if the authorized prerequisite correction is not on your base; (2) **[c4] C1 edits three V1 lookups**
(`S/references/service.py`, `S/qa/comparison.py` — fact 28; nothing else in those modules moves); (3) **[c3] the vote
order key (`vote_seq`) is NOT applied** — it is the note's OR-4, built only if ruled before P2.
- **Base:** the **shipped `feat/b6-tabs` head**, in a fresh worktree the launcher created for you. **HEAD is the head the
  launcher recorded; read it with `git rev-parse HEAD`**, put that SHA on the report's first content line, and set it as
  `C1_BASE` in `X/contract/contracts/test_generated_contracts.py` (beside `B1_BASE`, `:29`) — **and, [c12], the head
  after P0.5's commit (if P0.5 is not empty; else the same SHA) as `C1_SOURCE_BASE` beside it**. (At brief time the newest
  code was `644c96f`, B5's build head; every anchor below was read there and 282 of them were checked by a scripted
  line check. B6 lands after this brief — **your head differs: record it, do not "fix" it.** The migration tail there
  ends at `0084_v3_lock_approval_provenance.sql`; B6 owns no migration.)
- **The design note exists and is the critiqued design: `C1-design-note.md` v0.2** (its `v0.2 critique applied` change
  log names each edit `[c1]`–`[c13]` — the one Codex critique, `codex-c1-brief-critique.md`, applied to both files under
  the Opus standing ruling). It lives in the main checkout (`/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/C1-design-note.md`)
  and is **not committed**. You build what it says; you do not redesign it. Keep it current as the build proceeds
  (update it before every commit) and list **each such edit** in the report under "Design-note edits".
  - **You may fix anchor drift in it** (a `file:line` or a symbol name that moved at your base) and must list each such edit.
  - **A design change is `NEEDS RULING`.** Stop the package that needs it, write the red test and the finding in the
    report, and continue with the packages that do not depend on it. Never redesign phase C, never weaken an acceptance
    test, never reopen the A, B1–B6 or K4 notes or builds.
  - **Six items are under ruling at brief time — the note's `## 14. Open rulings` (OR-1..OR-6).** Read their status at
    Step 0: if `DECISIONS.md` or the note records a ruling, build the ruled option; if an item is still open, build the
    **default this brief names for it** and say so in the report. **No open-ruling default stops a package** — every
    fallback builds something complete — but two are worth ruling early: **OR-1** (where `v3_cast_documents`'s DDL
    lives — the default puts it in P1's file) and **OR-4** (the vote order key — the default builds the spec's columns,
    and its recommended option [c3] adds `vote_seq` to P2's migration, which is cheap only before P2 commits; **the
    Codex critique asked for that option and it is held for ruling, not applied**). **One thing does stop the build
    [c8]:** the V1 lock-order prerequisite — Step 0, item 4.
- **Risk:** C1 is the package that **changes constraints on three applied V1 tables** (`identity_locks`,
  `identity_lock_assets`, `reference_versions`) and on the two job-`queue` CHECKs, and the **first to rank the C tail in
  the lock tracer**. Surfaces that must not move for V1/A/B: (a) `S/references/**`, `S/pipeline/runner.py`,
  `S/qa/comparison.py` — not one byte **outside the three lock-guarded lookups of fact 28 [c4]**; (b) the V1/V2
  contract modules and the A/B V3 contract modules
  (`S/contracts/season.py`, `v2.py`, `primitives.py`, `enums.py`, `jobs.py`, `v3.py`, `v3_story.py`); (c) the generated
  `v1`, `v2`, `v3` and `v3_story` families, `contracts/VERSION`, `contracts/COMPATIBILITY.md`; (d) the applied
  migrations 0001–0084; (e) B5's CD7 seam (`S/story_v3/story_lock.py`) and B1's store (`S/story_v3/store.py`) — import
  only; (f) no job type, no handler, no route, no prompt: C1 edits no composition file.
- **Scope: C1 only.** C2 derives the pick items and the forecast; C3 the runtime; C4 the picks engine; C9 the CAST LOCK.
  See "Not in C1".

## Step 0 (before any code)

1. Read the requirement list below fully.
2. **Read the note's `## 14. Open rulings` and `DECISIONS.md`'s latest entries** and record in the report, per item
   (OR-1..OR-6): ruled (which option, citing the line) or open (the default you build).
3. **Re-verify every anchor in this brief and in the note at YOUR base** (grep the symbol, then Read the lines — never
   bulk-read), and record every drift line in the report's "Anchor drift" section. The anchors were verified by a
   scripted check at `644c96f` (brief-time facts — re-verify, don't trust). **Known drift to expect at your base:**

   | Anchors as written (at `644c96f`) | B6 may move them because | What to do |
   |---|---|---|
   | `S/story_v3/story_lock.py` `:92`, `:96`, `:578-628`; `S/story_v3/finalization.py:642`; `S/story_v3/store.py`; `X/integration/v3/test_v3_story_lock_decisions.py` `:408`, `:1012`, `:1263`; `X/integration/v3/b5_support.py:1234` | B6's P0.5 carries every BLOCKING finding still open in `chains/b5/CHECK.md` — a B5 fix may touch these | re-read; the register test (P14) asserts through the **symbols** (`CD7_JOB_TYPE`, `_enqueue_casting`), never a line number |
   | `X/integration/persistence/test_migrations.py` (every applied-head site), `test_season_owner_migration.py`, `test_t045_finality_migration.py`, `X/integration/v3/test_b_t5_planning_role.py:258` | B6 owns no migration — these should **not** move; if the tail is no longer 0084, something else landed: find out what before P1 | re-run the `"0084"` grep (fact 3) and the tail check (item 4) |
   | `S/story_v3/*`, `S/review/*`, `X/unit/api/test_serve_entries.py` | B6's tabs and its carry-over fixes | none is a C1 site; re-read only |
   | `S/references/identity_lock.py` `:112`–`:122`, `:171`–`:175`, `:260`–`:264`; `S/references/service.py` `:327`–`:363`, `:445`–`:466`; `S/qa/comparison.py` `:573`–`:626`, `:655` | **[c8]** the separately authorized V1 lock-order correction, if it has landed on your base | re-read — the three guards (fact 28) go where the lock is read, wherever the correction left it; assert through symbols |
   | The note's anchors (`C1-design-note.md` §0–§15) | any of the above | fix the note and list the edit |

4. **Confirm the migration tail** (below, "Migrations"): `git ls-files microdrama | grep -E 'migrations/[0-9]' | sort |
   tail -3` must end `0082..0084`. **If anything past 0084 exists, stop with NEEDS RULING before writing a file.**

   **[c8] The inherited V1 lock order — checked before P1.** Registering the C tail makes a known inversion visible:
   `IdentityLocks.create_lock` takes the K4 member prelock on `reference_versions`
   (`S/references/identity_lock.py:171-175`) and **after** it the season's later episode rows `FOR UPDATE` (`:260-264`) —
   rank 4's `episodes` (sub-rank 1) acquired while the C tail (sub-rank 6) is held: an LO-1 breach (fact 29). Run the
   real episode-one approval with a **second episode** (so the later-episode statement locks a row) under the
   **enforce-mode** tracer with **all seven C-tail ranks enabled** — in a scratch copy (a `wip/` commit's export, or a
   test-side patch of `TABLE_RANKS`), never in your working tree — and record the tracer's output verbatim in the
   report. **If the inversion is present on your base: stop before P1 with NEEDS RULING.** It needs a **separately
   authorized prerequisite correction** (lock the episode set in ID order before the member set) — the orchestrator's to
   authorize; never your edit, never a waiver, never a partial registration. If the correction **is** on your base (it
   landed before the launcher cut your worktree), record the re-read lines of `create_lock` and go on. *(Brief time:
   the inversion is present at `644c96f`.)* **The one other way, only by a recorded ruling:** if `DECISIONS.md` says C1
   carries the correction itself, **P0.5 is that package** — a V1-LOCKFIX-style commit (the episode set locked in ID
   order before the member set) with its own red-then-green two-episode case under the tracer; `C1_SOURCE_BASE` is its
   commit, and the check above re-runs on that commit before P1 — stop if it still fails.
5. **Read B5's and B6's review files** — `chains/b5/REVIEW.md` and `chains/b6/REVIEW.md`, plus each directory's
   `FIX1_FINAL.md` and `CHECK.md` if they exist — and mirror their findings as lessons (L35 onward; "Lessons").
6. Write `c1-build-REPORT.md` (see "Report") with a "Resume here" section before your first commit; update it before
   every commit.
7. **Read "Facts at the base that shape C1" below** — twenty-nine traps, each with its required handling.

## The requirement (read fully, in this order)

All in `/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/` unless named otherwise.
`S/` = `microdrama/src/microdrama/`, `M/` = `microdrama/migrations/`, `X/` = `microdrama/tests/`
(read code by range: grep the symbol, then Read the lines).

1. **`C1-design-note.md` — your main input, in full**: §0 (scope; the tail re-audit), §1 (the numbers; the down-path
   policy; the three DDL rules), §2 (each migration's DDL), §3 (the §2.1 mapping), §4 (the crossing register and the V1
   reader/writer inventory), §5 (the `v3_cast` family: envelope, the four documents, kinds, lock contracts,
   `ProvenanceRecordV3`, row records, the bump), §6 (`CastV3Store`), §7 (the readers and builders), §8 (byte-identity),
   §9 (the lock audit; the tracer's C tail), §10 (C-T1's clauses), §11 (what C2–C9 consume), §12–§13, **§14 Open
   rulings**, §15.
2. **`phase-C-spec.md` v0.5**: §13's **C1 row** and "Deferred after the pilot"; §1 (binding decisions 1, 8, 9, 11 and
   13); **§2** (the `C-1…C-8` table; the `pick_kind` vocabulary; the documents table), **§2.1**, **§2.2** and the
   standing rule; §3 (the two classes; what the forecast record carries); §4 ("the C1 note pins its physical home";
   CD8's allowlist rule); §5 (the `cache_key` unique guard is never weakened); §6 (what the wardrobe plan carries); §7
   (the catalogue columns; the audition binding); §8 (the lock document's members; steps 1–3); §9 (provenance); §10.1
   (c) and (d) — as corrected by LOCK-ORDER; §14 **C-T1**; §18.
3. **`LOCK-ORDER.md` v1.4.1**: LO-1..LO-8; §2 rank 4 (the C tail and its LO-5 correction — it wins over phase-C §10.1
   (c)); §3 (the (v1.4, B) guard row); §4; §5 (K4's printed status is stale — fact 15); §7 (registry growth). Cite
   ranks; never edit the file.
4. **`DECISIONS.md`**: "Phase C" (operator, 19 Nov — OC-O1, OC-C1..OC-C4, OC-O2); the 24 Nov **16:20Z** entry (the
   autonomy rule: after the round budget, ship and card unless a data-loss path); the 25 Nov **17:10Z** entry (B6 adds
   no backend transaction or migration); the 28 Nov **12:15Z** entry (this pipeline; B6's check leftovers become C1
   P0.5).
5. **`opus-review-phase-C.md`** (OC-5's lock-order text, OC-7's CD8, OC-8's CD9, "Notes on the checks") and
   **`phase-c-v05-REPORT.md`** ("Cross-phase requests" #4 — the LOCK-ORDER ruling, done in v1.4; #5 — V1-LOCKFIX,
   landed; #7 — the two post-pilot cards, the orchestrator's).
6. **`B1-design-note.md` v0.4** — the pattern C1 mirrors: §1 (allocation and build pins), §2.1–§2.2 (identity; the
   document DDL; the store), §4 (the workflow-aware reader), §5 (the register D1–D6), §8 (the lock audit). And
   **`b1-build-REPORT.md`**: P1–P3, "V1/V2 artifact state", "Design-note edits".
7. **`b5-build-brief.md`** (P1's migration recipe; "Migrations"; "Lock rows and shared registries"; "Test rules") and
   **`b5-build-REPORT.md`** (P1, P9, "Hand-off seam points for B6 and C", "LOCK-ORDER proposals", the lessons table).
8. **`chains/b5/` and `chains/b6/`**: `REVIEW.md`, and `FIX1_FINAL.md` + `CHECK.md` if they exist (Step 0, item 5).
9. **`B5-design-note.md` §2.1** (the provenance table — whose 0084 shape every C1 table copies) and
   **`k4-lockfix-REPORT.md`** (what K4 fixed).
10. **The code surface at YOUR base** (anchors verified at `644c96f`; re-verify per Step 0):

| Surface | Anchors |
|---|---|
| The tables C-7 and C-8 change | `M/0002_story_and_approvals.sql:154-174` (`reference_versions`; the `ref_kind` CHECK `:158`; the immutable trigger `:175`), `:254-266` (`identity_locks`; `:258`, `:261`, `body :262`), `:270-279` (`identity_lock_assets`; the CHECK `:275`), `M/0001_foundation.sql:72-105` (`jobs`; the `queue` CHECK `:77`), `M/0003_budget_and_compute.sql:71` (`reservations.queue`), `M/0028_v3_workflow_version.sql:8-12` (the discriminator), `M/0030_v3_tracks_and_gates.sql:13`, `:47` (`season_tracks`, `season_extensions`) |
| The DDL pattern | `M/0001_foundation.sql:9`, `:16` (`md_forbid_mutation`, `md_immutable_columns`), `M/0009_m0_round3_hardening.sql:94` (the integer guard), `M/0002_story_and_approvals.sql:215-231` (a `BEFORE INSERT` rule trigger), `M/0080_v3_story_documents.sql:18-55`, `M/0084_v3_lock_approval_provenance.sql:18-36` |
| The V1 lock and reference code (**never edited, except the three lock-guarded lookups of fact 28 [c4]**) | `S/references/identity_lock.py`: `create_lock` (called `:65`; the V1 guard `:122`; the K4 prelock `:164-175`; the body `:184`; the cast `:193`; the inserts `:204-233`; the `LOCKED` updates `:234-246`), `current_lock_row :297` (the guard `:303`; the select `:305`; `approval_is_effective :313`), `members :318`, `broken_member_keys :327`, `mark_reviewed :345`. `S/references/service.py`: `current_lock :213` (the guard `:218`; the `LockView` build `:220-237`), `cast_package_assets :269`, `attach_identity_lock :289` (its transaction `:291`; the guard `:295`), `render_request_bindings :315`, `_ref_keys_of_assets :395`, `_claim :419` (the guard `:445`), `_anchor_view :1286`, `_execute_change :1507` (its prelock `:1536-1537`). `S/references/anchors.py:199-247`, `:272`, `:308`. `S/references/models.py:27`, `:109`, `:119-127` |
| The frozen contracts (**never edited**) | `S/contracts/season.py:479` (`LockedAsset`), `:488-496` (`IdentityLock`); `S/contracts/enums.py:28` (`Provenance`), `:140` (`DeferReason`), `:275` (`QueueName`), `:345` (`IdentityAssetKind`); `S/contracts/v3.py:31` (`RevisionTargetKind`), `:181` (`V3ScopedStepInput`); `S/contracts/jobs.py:64-76`, `:311` (`JOB_SPECS_BY_TYPE`); `S/contracts/v2.py:438` (`StateEvent`); `S/contracts/__init__.py:3` (`CONTRACT_VERSION`) |
| What C1 imports from B | `S/contracts/v3_story.py:43` (`STORY_V3_NS`), `:61`, `:133-190` (the envelope; `calculated_content_sha256 :168`; `seal :176`; `verify_v3_record_hash :187`), `RecordRef :193`, `VoiceDescriptor :416`, `CharacterProfileFields :434` (`visual_lock :443`), `:960`, `:974`. `S/story_v3/store.py:32-145` (the mirror: `save_bundle :38`, `read :54`, `_save_one :95`, `_slug_for :141`). `S/story_v3/story_lock.py:92`, `:96`, `:578-628` (CD7 as built). `S/story_v3/finalization.py:642` |
| The contract build (**the three shared files C1 edits**) | `S/contracts/build.py:41` (`LEGACY_CONTRACT_VERSION`), `:47-63` (`_V1_ENUM_PINS` — A1's N1R-2 pin, C3's to extend), `:66-75` (`_schema_generation`), `:136`, `:141` (`$id`), `:147-151`, `:174`, `:187-196`; `S/contracts/registry.py:153-170`; `S/contracts/examples.py:1472` (`_v3_record`), `:1994-2005` (`V3_STORY_VALID_BUILDERS`), `:3351` (`invalid_cases`) |
| Workflow guards, the migrator, the seed | `S/core/workflow.py:20-23`, `:27` (`season_workflow_version`), `:47` (`require_workflow`); `S/core/v3_tracks.py:1906-1907` (`create_extension` is `NotAvailable`); `S/persistence/migrate.py:45-111` (forward-only; the checksum refusal `:95`); `S/testing/seed.py:125`, `:170`, `:187`; `S/budget/policy.py:35` |
| The tracer | `X/lock_tracer.py:67-77` (`_TABLES_4`), `:88-96` (`L27_GUARDED_TABLES`), `:154-187` (`TABLE_RANKS`), `:193` (`KEY_ORDERED_TABLES`), `:605-608` (an unranked table returns), `:962` |
| **The three lock-guarded V1 lookups [c4]** — the only V1 code C1 edits (fact 28) | `S/qa/comparison.py:643` (`compare`; its episode guard `:655`), `:573` (`_intent`), `:610-616` (the lock lookup — an existence read), `:626` (`IdentityLocks.members`); `S/references/service.py:315` (`render_request_bindings`; its guard `:327`), `:331` (`lock_id = episode["identity_lock_id"]`), `:348` (the lock row), `:354`, `:363`; `:419` (`_claim`; its guard `:445`), `:453`, `:462-463` |
| What the register's revised rows cite [c5] | `M/0031_v3_job_workscope.sql:17`, `:18` (the two work-scope CHECKs); `X/integration/v3/b5_support.py:1234` (`CD7`), `:1241` (`register_casting_stub`); `S/story_v3/story_lock.py:608`–`:609` (the season scope; the post-Approve fence); `S/core/v3_amendments.py:677` (`V3AmendmentService._apply`); `S/budget/policy.py:97-141` (`UnknownPrice`); `X/integration/v3/test_budget_hierarchy.py:1270-1273`; `X/unit/qa/test_comparison_canon_anchors.py:84`, `:97` |
| The FK parents of the helpers' caller sequence [c9] | `M/0002_story_and_approvals.sql:157` (`reference_versions.season_id`), `:257`, `:260` (`identity_locks.season_id`, `.approval_event_id`), `:264` (`UNIQUE (season_id, version)`), `:271`, `:272` (`identity_lock_assets`' two FKs); `M/0004_media_and_qa.sql:37` (`reference_versions_asset_fk`); `X/lock_tracer.py:69` (`episodes`, sub-rank 1) |
| Tests that pin what C1 touches | `X/integration/persistence/test_migrations.py:35` (`EXPECTED_TABLES`; B1's four `:138-142`, B5's `:144`), `:163`, `:171`, `:358`, `:457`, the applied-head sites of fact 3, B1's upgrade `:2226` (head `:2308`; checksums `:2322`), B1's document DDL `:2391`, B5's upgrade `:2672` (target `:2695`; head `:2760`; checksums `:2771`), B5's DDL `:2796`; `X/integration/persistence/test_schema_catalog.py:22-37`, `:51`, `:57`, `:65`, `:79`; `X/integration/persistence/test_season_owner_migration.py:134`; `X/integration/persistence/test_t045_finality_migration.py:99`, `:348`. `X/contract/contracts/test_generated_contracts.py:29` (`B1_BASE`), `:32-39` (the `94` pin at `:38`), `:46-53`, `:67`, `:83`, `:113-116` (`_git`), `:119-132`, `:135-153`, `:159-183`, `:186-226`. `X/integration/v3/test_b_t5_planning_role.py:62`, `:119`, `:258`, `:381`. `X/integration/v3/test_lock_order.py:2875`, `:2890`, `:3174`. `X/integration/v3/test_story_v3_store.py:25-29`, `:71`, `:101`, `:127`. `X/integration/v3/test_episode_story_reader.py:177`. `X/integration/v3/test_v3_story_lock_decisions.py:408`, `:1012`, `:1263`. `X/unit/references/references_support.py:94`, `:443`, `:520`, `:605`, `:632`; `X/unit/references/test_references_lock_hook.py:15`, `:25`, `:205`. `X/contract/core/test_core_boundaries.py:9`. `X/conftest.py:49`, `:54`. `pyproject.toml:36` |

If anything is impossible against the code, stop at a red test and explain it in the report. Do
not redesign phase C.

## Facts at the base that shape C1 (verified at `644c96f` unless named; re-verify — each has a required handling)

1. **B6 lands after this brief and its P0.5 may touch B5's files.** Your base is B6's shipped head, not `644c96f`: the
   CD7 anchors and B5's absence pins may have moved. Handling: Step 0's drift table; the register test asserts through
   symbols, never a line number.
2. **The migration tail should end at 0084.** B1 owns 0080–0083, B5 owns 0084, B6 owns none (note §0). If it does not:
   NEEDS RULING before any file is written.
3. **Every persistence-test site that names the applied head gains C1's numbers**, one number per migration package. At
   `644c96f`, in `X/integration/persistence/test_migrations.py`: the ten applied-version lists (`:220`, `:316`,
   `:400`, `:562`, `:738`, `:935`, `:1148`, `:1337`, `:1607`, `:1774` — each ends `"0083", "0084"`), the two head
   asserts (`:1905`, `:2122`), the two checksum filters (`:2136`, `:2322`), B1's populated-upgrade head assert
   (`:2308`), and B5's own upgrade (`:2695` migrates to `target="0083"`; `:2760` asserts `== ["0084"]`; `:2771`
   filters `v != "0084"`); beside it `X/integration/persistence/test_season_owner_migration.py:134-135` and
   `X/integration/persistence/test_t045_finality_migration.py:99-100`, `:348-349`. **Grep `"0084"` under `X/` at
   your base and extend every site.** **[c1] B5's upgrade case is target-pinned:** its second `migrate` gets
   `target="0084"` (it still applies only 0084), and its two full-head assertions change with it — all `APPLIED` becomes
   `APPLIED` **through 0084 and `PENDING` after it**, and `EXPECTED_TABLES <= _tables(dsn)` becomes the table set of 0084
   (the six C1 tables are not there yet). Left as written, both go red the moment 0085 lands. B1's upgrade case (`:2226`)
   and every other applied-head site keep their bare `migrate(dsn)` to head and gain the seven numbers — their
   full-head assertions stay. **Never a deletion, a skip or a weaker assertion:** a target-pinned assertion is a
   different one, not a weaker one — it names the later files `PENDING` and the later tables absent.
4. **`X/integration/v3/test_b_t5_planning_role.py:258` pins the last five migration file names** ("never a weaker
   pin"). Each migration package widens the slice by one and appends its file name. The role's grants are catalog-wide
   (`GRANT … ON ALL TABLES IN SCHEMA public`, `:119`), so the new tables are covered with no edit; `FORBIDDEN` (`:62`)
   is unchanged by C1.
5. **`EXPECTED_TABLES`** (`X/integration/persistence/test_migrations.py:35`) gains the **six** new tables [c1] — the
   seven files create six; 0090 and 0091 create none — under a `# C1 (0085-0089)` comment, in file order.
   `X/integration/persistence/test_schema_catalog.py:22-37` discovers
   tables from the catalog and needs no edit.
6. **B1's and B5's populated-upgrade cases compare `SELECT *` of every pre-existing table.** They seed no
   `reference_versions` row, so 0090's two new columns do not break them. **C1's own cases seed V1 lock and reference
   rows** (fact 7), so each compares the pre-existing rows **over the pre-existing column list** and asserts that the
   two new columns read NULL on every pre-existing row.
7. **The real V1 lock path is the references lane's `World`.** `X/unit/references/references_support.py:94` (`World`),
   `:443` (`prepared_episode`), `:520` (`store_review_package`), `:605` (`to_awaiting_review`), `:632`
   (`approve_episode`); the recipe `_approve_episode_one` (`X/unit/references/test_references_lock_hook.py:15`). P6's
   and P14's upgrade cases seed their V1 lock and reference rows **through it**, over a `Database` on the DSN migrated to
   the previous number. The import idiom is `from tests.unit.references import references_support` (no `__init__.py`
   under `X/`; `X/conftest.py:49` puts `tests/` on `sys.path`; the contract lane already imports this module,
   `X/contract/references/conftest.py`). If the `world` fixture's wiring blocks that in `X/integration/persistence/`,
   seed by direct SQL with the 0002 column set and say so in the report.
8. **`TrackService.create_extension` answers `NotAvailable`** (`S/core/v3_tracks.py:1906`) — the extension flow is B7's
   (OB-12). The extension scope row of C-T1 (g) is inserted by direct SQL; the only precedent is
   `X/integration/v3/test_episode_story_reader.py:177`. Say so in the test's docstring.
9. **The contract-count pins.** `len(CORE_PAYLOADS) == 94` (`X/contract/contracts/test_generated_contracts.py:38`)
   becomes 101, and the set equality above it (`:32-35`) subtracts `V3_CAST_VALID_BUILDERS`; `test_version_file`
   (`:50-53`) is **unedited** (OR-3's default); B1's tests (`:119-226`) are **unedited**. Expected after P8:
   `make contracts-check` reads 153 schemas, 125 valid and 197 or more invalid examples (note §5.7). Read the base's own
   output line first and record it.
10. **B1's exact-surface pin forbids any change under `contracts/schemas/v3` and `contracts/examples/v3`**
    (`test_b1_d2_changes_exactly_the_d2_v3_regeneration_surface`, `:173-183`; the ten-file allowlist `:159-170`). So
    C1 cannot grow `RevisionTargetKind` (CD3), cannot grow `QueueName`, cannot bump the version — OR-2, OR-3 and fact 11.
11. **`QueueName` is embedded in two published V1 schemas** — `contracts/schemas/v1/JobStatusView.schema.json` and
    `contracts/schemas/v1/BudgetReservationRequest.schema.json`. C1 grows the SQL `queue` CHECKs only (note §2.7). P7
    pins `QueueName` at three members and `_OWNED_CATEGORIES` at three keys (`S/budget/policy.py:35`), and names A1's
    N1R-2 pin (`S/contracts/build.py:47-63`) as C3's.
12. **`tests/contract` is where every contract pin lives, and it was in none of B5's re-run lists** — B5's third sweep
    red (`644c96f`). Every contract-touching package here (P8, P12, P14) re-runs the **whole** of `tests/contract`.
13. **The lock tracer ranks none of the seven C-tail tables** (`X/lock_tracer.py:154-187`; an unranked table returns at
    `:605-608`), so the two K4 prelocks are untraced today. P13 registers them, and **one V1 statement is known to
    violate the moment they are** (fact 29). Handling [c8]: note §9.1 — **all seven rows or the package stops**; the
    v0.1 "leave the one offending table unranked" handling is withdrawn; never a fix to V1 code, never a waiver.
14. **`v3_cast_documents` has no row in LOCK-ORDER v1.4.1.** Do **not** add it to `L27_GUARDED_TABLES`
    (`X/lock_tracer.py:88-96`) on your own — B5's fact-24 rule. The store's discipline is proved by test (P9); the row is
    proposed in the report.
15. **K4 is fixed; LOCK-ORDER §5 still prints it open.** The K4-LOCKFIX round (`aeea612`) is in your base
    (`S/references/identity_lock.py:164-175`, `S/references/service.py:1536-1537`). **No K4 registry entry** — the
    K1/K1b/K2/K3 entries were removed with their fixes (`X/lock_tracer.py:962`). Propose the doc erratum; edit nothing.
16. **B5's absence pins on `cast_v3.*`** — `X/integration/v3/test_v3_story_lock_decisions.py:408`, `:1263` ("the Approve
    enqueued nothing for C") — and `CAST_LOCK`'s handlerless pin (`:1012`). C1 registers no job type and no handler, so
    they stay green **unedited**; C4 and C9 flip them.
17. **Three generated-contract tests constrain how the `v3_cast` models are written:** `test_schemas_are_closed_objects`
    (`:83` — build on `ContractModel`), `test_generation_is_deterministic_across_hash_seeds` (`:67` — no builder
    iterates an unordered set or dict into a payload; `SortedStrSet` exists, `S/contracts/primitives.py:130`), and
    `test_structural_defects_are_rejected_by_the_published_schemas` (`:99` — a case added to `SCHEMA_MUST_REJECT` must
    be structural). Every registered model needs one valid example and at least one invalid case (`:32-36`); B1's
    own-manifest test (`:211-226`) is the pattern.
18. **The integer guard covers jsonb** (`M/0009_m0_round3_hardening.sql:94` — it walks `to_jsonb(NEW)`). Every example
    and row record carries integers and strings only; the Botnoi snapshot's `price` cell is the string `"1.0"`.
19. **`UNIQUE NULLS NOT DISTINCT` is used here for the first time in `M/`** (none at `644c96f`). PostgreSQL 15+; the
    host's server is 16.15. P3's DDL case proves it with two NULL-speaker rows.
20. **The V1 lane is the oracle that V1 did not move:** `X/unit/references/` (the lock hook, the render gate,
    invalidation, concurrency, the K4 race) and V1 `make pilot` ("episode-one identity lock created by the Gate 2
    approval" — `microdrama/runbooks/pilot.md:25`) run **unedited** after P6 and P7. The chain's verify runs the pilot;
    you run the references lane in **P6's** re-run list (P7 changes only the queue CHECKs; its re-run list adds
    the V1 pipeline).
21. **A 300 s per-test timeout** (`pyproject.toml:36`). The clean-checkout regeneration test runs `make contracts` once
    in an export (seconds); keep each migration's DDL case its own test. A 300 s timeout under host load is a load flake
    until the same file passes solo (card #524).
22. **One scope per database, one scope per writing case.** Read-only cases may share a scope a module fixture built; a
    case that writes owns its own (B5's second sweep red, `430eb16`). Never a second world over one database.
23. **The planning role's source scan covers `S/story_v3/` only** (`X/integration/v3/test_b_t5_planning_role.py:381`)
    and the core-boundary scan covers `S/core/` only (`X/contract/core/test_core_boundaries.py:9`). C1 adds nothing to
    either directory and widens neither scan — which tables a cast **writer** role may open is C4's row.
24. **The C1 diff under `S/` is exactly three new things, three shared files and three listed V1 lookups [c4].** New:
    `S/contracts/v3_cast.py` and `S/cast_v3/` (its modules). Shared: `S/contracts/build.py`, `registry.py`,
    `examples.py`. **The V1 lookups (fact 28): `S/references/service.py` and `S/qa/comparison.py`, each only inside its
    listed line range.** Every other file under `S/` stays byte-identical across the diff — `S/core/`, `S/story_v3/`,
    `S/pipeline/`, `S/api/`, `S/review/`, `S/workers/`, `S/budget/`, `S/llm/`, the rest of `S/references/`, and the
    contract modules of the header's (b). P14 pins it with one test **against `C1_SOURCE_BASE` [c12]** — the head after
    P0.5's commit, because P0.5's inherited fixes are authorized outside this list; another edit is a listed row with
    its reason.
25. **The generated-contracts tests read `git` at `MODULE_ROOT`** (`_git`, `X/contract/contracts/test_generated_contracts.py:113-116`).
    The C1 pins compare committed state against `C1_BASE` (`C1_SOURCE_BASE` for the source allowlist), so they are green
    on the base and go red only after a change: **their red lines are not behavioural on the base**, and **[c12] each
    mutation check runs in a detached scratch worktree that holds the real baseline objects**
    (`git -C <repo-root> worktree add --detach <scratch> <the pin's base>` — never `cp -a` plus `git init`: a fresh
    repository answers `bad object` before any byte changes, and a Git object or path error **fails the proof**, it is
    not a red line). In the scratch the pin must **pass first**, then fail with a diff naming the mutated path; remove
    the scratch with `git worktree remove` (note §8.2).
26. **`make contracts` needs an interpreter.** A clean export has no `.venv`: pass the worktree's venv to make
    (`PY=/root/AIVORA/drama-box/.scratch/c1-records/microdrama/.venv/bin/python make contracts`). Gates go through
    `make`, never a bare `python -m microdrama.contracts.build` ("Test rules").
27. **These anchors were checked by a script, not by eye** (282 line checks at `644c96f`). Yours is the same job at your
    base: sweep each symbol, then record.

28. **[c4] Three V1 lookups follow a bare lock ID — C1 edits exactly those, nothing else in V1 code.** The V1 episode
    guard says the *episode* is `v1`; it says nothing about a lock named by ID, and after C1 a V3 lock exists:
    `S/qa/comparison.py` `_intent` (`:573`; the existence read `:610-616`; `IdentityLocks.members` `:626`; the episode
    guard `:655`); `S/references/service.py` the render gate (`render_request_bindings :315`; guard `:327`;
    `lock_id = episode["identity_lock_id"]` `:331`; the lock row `:348`; `:354`, `:363`) and the claim (`_claim :419`;
    guard `:445`; `:453`; `:462-463`). **Each gains one V1 workflow check on the lock it follows** — read the lock's
    `season_id` with the lock and `require_workflow(tx, season_id=…, expected="v1")` before any member or version is
    used; a V3 lock is a `WorkflowMismatch` by name. **Keep the existing V1 success and missing-lock results** (the
    `NotFound` / `Conflict` branches of each lookup) and their tests unedited. In 0090 the member trigger reads the
    referenced version's season too and refuses a mixed-workflow pair (P6). P11 adds the tests with V1 and V3 lock IDs
    on all three, plus a mixed-workflow membership through direct SQL. `S/pipeline/runner.py` reads locks by season,
    never by a bare ID — not edited.
29. **[c8] A V1 LO-1 inversion is known in the base; it is a prerequisite, not C1's to fix.** `IdentityLocks.create_lock`
    takes the K4 member prelock on `reference_versions` (`S/references/identity_lock.py:171-175`) and **after** it the
    season's later episode rows `FOR UPDATE` (`:260-264`). Rank 4's order is
    `seasons → episodes → … → platform_posts → C tail` (LOCK-ORDER §2); the tracer gives `episodes` sub-rank 1
    (`X/lock_tracer.py:69`) and reports a held rank above the acquired one (`_check_lo1`, `:605-647`). Once P13 ranks
    `reference_versions`, **the real V1 approval goes red** (with a second episode, so the statement locks a row).
    Handling: **Step 0, item 4** — checked before P1; the fix is a **separately
    authorized prerequisite correction** (lock the episode set in ID order before the member set) that must be on your
    base; never your edit, never a waiver, never a partial registration.

## Build readiness → C1's steps

| source point | C1's step |
|---|---|
| `phase-c-v05-REPORT.md` cross-phase #4 — LOCK-ORDER: add phase-C §10.1 (c) as rank-4 tail rows | done in v1.4 — and reordered there (the LO-5 correction; it wins over the spec). C1's step: **register** them in the tracer (P13), in LOCK-ORDER's order |
| cross-phase #5 — V1-LOCKFIX: C9 must not call V1 `create_lock` or `_claim` | landed (`d62705e`). C1's `insert_cast_lock` calls neither (P11) |
| cross-phase #7 — Mission Control: file the two post-pilot cards | the orchestrator's at accept. The report says whether they exist; you file nothing |
| LOCK-ORDER §7 — "The C tail … join the registry at … C1" | P13 |
| phase-C §2.2 — "checked against that contract's enforced vocabulary before the C1 note is accepted" | the note §4; P14's register test keeps each check green |

## What C1 is (and is not)

Names below (modules, functions, test files, cases, record fields) are **defaults**; the note's names are authority
once it pins them, and a rename from these is a recorded deviation.

- **New source — exactly two places** (fact 24): `S/contracts/v3_cast.py` and the package `S/cast_v3/` (`store.py`,
  `kinds.py`, `references.py`, `locks.py`, `records.py`). **Shared files — exactly three:** `S/contracts/build.py`,
  `registry.py`, `examples.py`. **V1 code — exactly three lookups [c4]** (fact 28): one workflow check on the lock each
  already follows, in `S/references/service.py` and `S/qa/comparison.py`; nothing else in `S/references/`, `S/qa/` or
  `S/pipeline/` moves.
- **The migrations — seven files, 0085–0091**, in the note's §1 order and names; each its own package (P1–P7).
- **`CastV3Store`** — `S/cast_v3/store.py`: B1's record rules plus a scope on every read and a recomputed identity; it
  takes no lock, commits nothing, and **never leaves a partial bundle in the caller's transaction** — its bundle runs
  inside a savepoint [c6] (note §6).
- **The workflow-aware readers and builders** — `S/cast_v3/kinds.py`, `references.py`, `locks.py` (note §7). Each
  selects by the season's `workflow_version`, or refuses the other version by name before any read or write.
- **The row records** — module-local, not generated (note §5.6), roundtripped once per table (P12).
- **The tracer's C tail** — seven `TABLE_RANKS` rows (P13).
- **The register** — one test case per CD row, pinning the enforced vocabulary as it stands (P14).
- **What C1 is not:** no command, route, job type, handler, prompt, composition edit, planning transition, gate
  handler, UI. `CAST_LOCK` stays handlerless and answers `NOT_AVAILABLE` after C1 exactly as before.

## Packages (one commit each on the build branch; never amend)

Test files are named here; any split or rename is a recorded deviation pinned in the note first. **Targeted tests
only while working; the full suites run ONCE, at the end** ("Test rules"). Tests first: each package records its red
lines on a scratch branch before its implementation commit.

- **P0.5: carry-over (one commit, before P1).** Every BLOCKING finding still open in `chains/b6/CHECK.md` **if that file
  ends NO-GO** — the ship-and-card leftovers B6's check left. Each gets a red-then-green test and is fixed as B6's own
  code (never as a C1 design change). **If none is open, P0.5 is empty and the report says so in one line.** If one
  would need a new backend transaction, a migration or a C1 design change, list it under NEEDS RULING instead.
  **Opus rulings, 1 Dec 2026, on the two findings B6's fix round left as NEEDS RULING (`chains/b6/FIX1_FINAL.md`).
  They apply whether or not B6's check closes them:**
  - **`production.py:564`, the worker half** (the production worker claims no story job): **NOT in C1.** Phase G composes
    the production worker's story lane (phase-G §3.1); it stays an MC card. NR-2 (A)'s production intake stands and
    `test_each_app_serves_every_b6_route[production]` is not edited. P0.5 does not touch `api/worker.py`.
  - **`demand_list.py:293`, a prop's states and holders per scene (card #571, needed before C2): C1's P0.5 carries
    it.** Add one optional field to `LogicalDemandV3`, `prop_states`, a list of `{state_key, scenes, holder}` that
    defaults to empty, so existing rows and V1/V2 artifacts stay byte-identical. Regenerate the `v3_story` schema and
    examples with `build.py`. If B1's generated-contract pin (`test_generated_contracts.py`) changes, the only change
    allowed is adding the regenerated files to the expected set; no assertion is weakened. `CONTRACT_VERSION` is not
    bumped (OR-3). The gate is the red test `test_v3_demand_list.py::test_a_prop_used_in_two_states_lists_each_states_exact_scenes`
    from `wip/b5-fix1-red` (`975cc8d`); cherry-pick or re-type it, red first, then green. If the field needs more than
    this (a migration, a V1/V2 byte change, or a weakened pin), it goes under NEEDS RULING. P0.5 still commits its other
    items and C1 continues with P1.

### The migration packages — the common recipe (P1–P7)

Each is **one migration file and its tests**, B5's P1 recipe (`b5-build-brief.md` P1; `b5-build-REPORT.md` P1):

- **The file**, in 0084's as-shipped shape: a header comment naming the package and purpose (`-- 00NN (C1 §2.x, C-n):
  …`), the DDL of the note's §2, the guard triggers, and the 0031-style DO loop (`M/0084_v3_lock_approval_provenance.sql:31-36`).
  P6 and P7 carry `ALTER`s and rule triggers instead of a `CREATE TABLE`.
- **`X/integration/persistence/test_migrations.py`:** `EXPECTED_TABLES` gains the package's tables (fact 5); **every
  applied-head site gains the number** (fact 3); a new `# --- C1 (00NN)` section holds the cases named below.
- **`X/integration/v3/test_b_t5_planning_role.py:258`:** widen the slice by one, append the file name (fact 4).
- **The populated-upgrade case is target-pinned [c1]** — B5's (`X/integration/persistence/test_migrations.py:2672-2793`),
  run from an already populated database at the **previous** number: `migrate(dsn, target="<previous>")`, seed the V1+V2
  rows as B5's case does, snapshot every pre-existing table's rows and the `schema_migrations` checksums, then
  **`migrate(dsn, target="<00NN>") == ["00NN"]`** — never a bare `migrate(dsn)`, which would also apply every later C1
  file once its package has landed. Then, **read at that target**: every pre-existing row byte-identical (over the
  pre-existing columns — fact 6), the earlier checksums unchanged, the V2 documents re-validated with byte-identical
  hashes; `status(dsn)` **`APPLIED` through the target and `PENDING` after it**; the table set appropriate to that
  target — the tables created through this number present, the later C1 tables absent; the new objects present. The
  **full-head** assertions (a bare migrate to 0091, all `APPLIED`, the complete `EXPECTED_TABLES`) stay only in the
  fresh-head tests (fact 3) and in P14's consolidated 0084→0091 case.
- **SQLSTATE through raw psycopg [c1]** — the file's own idiom (`psycopg.connect(dsn)`, then
  `pytest.raises(psycopg.errors.CheckViolation)` inside `conn.transaction()`, `:259`, `:1346-1358`): a DDL case asserts
  the server's SQLSTATE class, never a translated application error.
- **Fractional numbers [c1].** Where the table has a JSONB column, the DDL case puts a fractional JSON number into
  **each** JSONB column and expects `CheckViolation` (the integer guard walks `to_jsonb(NEW)`, jsonb included), and the
  same cell as a JSON string accepted (fact 18). No fractional-input refusal is proved for an integer-family column (a
  fractional numeric SQL value is coerced before a row trigger sees it): `X/integration/persistence/test_schema_catalog.py`
  proves the **type** from the catalog. `cast_pick_items` and `cast_pick_votes` have no JSONB column.
- **Re-run, every migration package:** the **whole `tests/integration/persistence`** directory and
  `X/integration/v3/test_b_t5_planning_role.py`. `make contracts-check` does not move: 146 / 118 / 190.

The packages:

- **P1: migration 0085 (C-1) — `v3_cast_documents` and `cast_pick_items`** (note §2.1; OR-1's default puts the document
  table in this file — if OR-1 is ruled otherwise at Step 0, build the ruled option and renumber as the ruling says).
  Tests: `test_c1_0085_populated_v1_v2_upgrade` (from a populated **0084** database);
  `test_c1_0085_v3_cast_documents_ddl_guards` — B1's document cases (`X/integration/persistence/test_migrations.py:2391-2497`) on the cast table: the positive
  insert; each frozen column refuses UPDATE while `current` flips; the schema-version CHECK's five bad payloads (a
  missing key, a JSON null, a non-string, a wrong value, a non-object); the slug allowlist (each of B1's ten story
  slugs refused, an unknown slug refused, the four cast slugs accepted); the version floor; the hash shape; the PK; one
  current row per record; DELETE and TRUNCATE refused; a fractional JSON number inside `payload` refused and the same
  value as a JSON string accepted [c1];
  `test_c1_0085_cast_pick_items_ddl_guards` — the positive insert; each CHECK refused: a thirteenth `pick_kind`, a
  `selection_mode` that contradicts its `pick_kind` (one `HUMAN_PICK` kind marked `DERIVED` and one `DERIVED` kind marked
  `HUMAN_PICK`), a `target_ref_kind` of `STYLE`, a half-set target pair, an out-of-range `item_key`; the `parent_pick_id`
  FK to a missing item; `UNIQUE (season_id, demand_id, pick_kind, item_key)`; UPDATE, DELETE and TRUNCATE refused; the
  integer columns' catalog types (no JSONB column [c1]). **C-T1 a, d.**
- **P2: migration 0086 (C-2) — `cast_pick_votes`** (note §2.2). Tests: `test_c1_0086_populated_v1_v2_upgrade` (target
  0086, from 0085); `test_c1_0086_cast_pick_votes_ddl_guards` — the positive insert; `candidate_kind` `ASSET` refused (CD8
  reserves it for F) and each of the two accepted; **[c3] the three `candidate_id` forms:** canonical UUID text accepted
  for `REFERENCE_VERSION`; for `CATALOG_ENTRY` canonical UUID text accepted, and exactly `other:<its own id>` accepted;
  **refused:** the tag under `REFERENCE_VERSION`, a tag naming **another** vote (`other:<some other vote's id>`), a
  malformed tag, a non-canonical UUID text (upper case, no hyphens, a truncated one); the `pick_id` FK to a missing item;
  `human_session_id` NOT NULL and its FK; UPDATE, DELETE and TRUNCATE refused; the integer columns' catalog types (no
  JSONB column [c1]). **OR-4 — not applied [c3]:** while it is open the file carries the spec's columns **and no
  `vote_seq`**; if it is ruled (B) at Step 0, the file also carries `vote_seq bigint NOT NULL`, `CHECK (vote_seq >= 1)`
  and `UNIQUE (pick_id, vote_seq)` (note §14 OR-4, the critique's form), and the DDL case proves the unique and the
  floor. The report says which was built. **C-T1 a, d.**
- **P3: migration 0087 (C-4) — `botnoi_voice_catalog`** (note §2.3). Tests: `test_c1_0087_populated_v1_v2_upgrade` (from
  0086); `test_c1_0087_botnoi_voice_catalog_ddl_guards` — the positive insert; the `source` and `voice_kind` CHECKs; the
  **null-safe unique** (fact 19) [c2]: two `operator_csv` rows with the same name and a NULL speaker → `UniqueViolation`;
  two names → both accepted; one name under two sources → both accepted; **an `api_v1` row and an `operator_csv` row
  sharing a name and a speaker id → both accepted** (their sources differ — the accepted catalogue merge, C-T9), and **the
  operator row is asserted intact — byte-identical — after the API row is inserted**; the same `(source, name, speaker)`
  twice under one API source → `UniqueViolation`; UPDATE allowed (a mutable row: `last_verified` moves under
  `update_with_revision`) while DELETE and TRUNCATE are refused; a fractional JSON number inside `raw` refused and the
  same cell as the string `"1.0"` accepted (fact 18). **C-T1 a, d.**
- **P4: migration 0088 (C-5) — `provenance_records`** (note §2.4; OR-5). Tests: `test_c1_0088_populated_v1_v2_upgrade`
  (from 0087); `test_c1_0088_provenance_records_ddl_guards` — the positive insert; the `subject_kind` CHECK (seven values,
  an eighth refused); the `basis` CHECK over OR-5's default nine values (if OR-5 is ruled (B) for `basis`, the file has no
  basis CHECK and this case is dropped with a note); the `entitlement` object CHECK (an array refused); both hash shapes;
  `UNIQUE (subject_kind, subject_ref, basis_version)`; a fractional JSON number inside `entitlement` and inside `evidence`
  refused [c1]; the integer columns' catalog types; UPDATE, DELETE, TRUNCATE refused. **C-T1 a, d.**
- **P5: migration 0089 (C-6) — `voice_uploads`** (note §2.5). Tests: `test_c1_0089_populated_v1_v2_upgrade` (from 0088);
  `test_c1_0089_voice_uploads_ddl_guards` — the positive insert; the `slot` and `state` CHECKs; the `idempotency_key`
  UNIQUE; each FK to a missing parent (`season_id`, `audition_vote_id`, `catalogue_entry_id`, `asset_id`) — **each FK case
  names a different existing or missing parent** (PostgreSQL inserts into the unique index before its FK triggers run —
  B5's DDL case says why); `audition_vote_id` NOT NULL; **each frozen column refuses UPDATE while `state` moves**; DELETE
  and TRUNCATE refused; a fractional JSON number inside `checks` and inside `attestations` refused [c1]; the integer
  columns' catalog types. **C-T1 a, d.**
- **P6: migration 0090 (C-7) — the relaxation, the version-aware guards, the per-candidate columns** (note §2.6). Tests:
  `test_c1_0090_populated_v1_v2_upgrade` — the populated database at 0089 **with V1 lock, member and reference rows seeded
  through the real V1 path** (fact 7); rows compared over the pre-existing columns; the two new columns NULL on every
  pre-existing row; the checksums 0001–0089 unchanged; **`ReferencesService.current_lock(season)` answers the same
  `LockView` before and after** — the case target-pinned at 0090 [c1];
  `test_c1_0090_v1_lock_shape_is_still_required` — raw psycopg [c1]: for a `v1` season a lock row with `source_episode_id`
  NULL → `psycopg.errors.CheckViolation` (SQLSTATE 23514), with `release_package_hash` NULL → the same, both set →
  accepted (**C-T1 b**);
  `test_c1_0090_v1_kinds_are_still_five` — raw psycopg: on a `v1` season each of `PROP`, `EXTRAS_LOOK`, `MUSIC_LIB`,
  `SFX_LIB` refused on a `reference_versions` row and on an `identity_lock_assets` row, the five accepted (**C-T1 c**);
  `test_c1_0090_the_nine_kinds_are_admitted_on_a_v3_season` [c11] — on a `v3` season all nine accepted on both tables,
  **`STYLE` included** (the typed builder cannot produce it: P6 alone proves the compatibility value) (**C-T1 c**);
  `test_c1_0090_a_mixed_workflow_membership_is_refused` [c4] — by direct SQL a membership whose lock and referenced
  version sit in different workflows is a `CheckViolation`, a same-workflow pair accepted (**C-T1 c**);
  `test_c1_0090_v3_relaxes_and_requires_the_cast_lock_ref` — on a `v3` season a lock row with both fields NULL is
  accepted **with** a `cast_lock` object carrying `record_id`, `version` and `content_sha256`, and refused without it (no
  key; not an object; a missing member); the three trigger facts read from the catalog (name, enabled, `BEFORE`,
  `INSERT|UPDATE`);
  `test_c1_0090_candidate_binding_columns_are_immutable` — a row written with both columns set refuses an UPDATE of either;
  a `v1` season's row with either set is refused at INSERT. A `v3` season in these cases comes from
  `X/integration/persistence/test_migrations.py:672` (`_seed_v3_season`), never an `UPDATE` of `workflow_version`. **Re-run adds the whole `X/unit/references/` lane
  and `tests/integration/pipeline`** (fact 20). **C-T1 a, b, c, d, f (the V1 readers).**
- **P7: migration 0091 (C-8) — the queue lanes** (note §2.7). Tests: `test_c1_0091_populated_v1_v2_upgrade` — from 0090,
  with V1 `jobs` and `reservations` rows seeded (`seed_job`, `S/testing/seed.py:187`; `X/integration/persistence/test_migrations.py:854`'s `_seed_v1_reservation`)
  and unchanged after — the case target-pinned at 0091 [c1]; `test_c1_0091_queue_lanes` — `pg_get_constraintdef` of both CHECKs equals the six-lane
  vocabulary; a `jobs` row and a `reservations` row on each new lane, inserted by direct SQL, are accepted; **`QueueName`
  has exactly three members and `_OWNED_CATEGORIES` exactly those keys** (`S/contracts/enums.py:275`,
  `S/budget/policy.py:35` — C3's flip, named in a comment). **Re-run adds `tests/integration/pipeline`.** **C-T1 a, d.**

### The code packages

- **P8: the `v3_cast` contract family and the contract bump.** `S/contracts/v3_cast.py` (note §3.3, §5): `CAST_V3_NS`,
  `CAST_V3_SLUGS`, `v3_cast_record_id`; `V3CastRecord` (B1's envelope, subclassed, with `cast_identity_key`); the four
  document records with their nested entries and **only the validators the note lists** (§5.2 — the §6, §7 and §8 rules
  are C5's, C6's and C9's; **[c11] `CastLockV3` validates structure only — C9 owns the `VOICE_NEUTRAL` exclusion**);
  `CastRefKindV3`, `CastPickKind`, `CAST_PICK_KINDS`, `CastPickSelectionMode`, `CAST_PICK_SELECTION_MODE`,
  `CastPickRefRule`, `CAST_PICK_REF_MAPPING`, `CAST_TARGET_REF_KINDS`, `cast_ref_key`, `CastCandidateKind`;
  `CastLockMemberV3`, `CastLockBodyV3`, `CastLockViewV3`, `IdentityLockView`; `ProvenanceRecordV3` and its enums (OR-5);
  the four module-local row records (§5.6 — [c3] `CastPickVoteV3.candidate_id` is text, in three forms). The **three
  shared files** as note §5.7 lists them. Then `make contracts`: **new files only**, under `contracts/schemas/v3_cast/`
  and `contracts/examples/v3_cast/`. Tests — new `X/contract/contracts/test_v3_cast_contracts.py`:
  **[c13] the mapping against an independent expected table** — all twelve phase-C §2.1 rows, each with an expected pick
  kind, reference kind, asset kind, ordered part list and **one exact rendered key**, written out in the test and never
  read from the mapping (cardinality, prefix distinctness and vocabulary checks alone pass with two rows swapped), and
  `cast_ref_key` driven with those expected keys; the mapping's properties beside it (no key of one kind equal to a key
  of another; `ref_kind = asset_kind` in every rule; the eight-kind image; `STYLE` admitted by `CastRefKindV3` and
  produced by no rule; `CAST_PICK_KINDS` exactly twelve and disjoint from `THUMBNAIL`; `CAST_PICK_SELECTION_MODE` equal
  to phase-C §3's class table); `cast_ref_key` refusing a wrong arity, an empty part **and a part containing a colon**
  by name, with the ambiguous split `('a:b', 'c')` versus `('a', 'b:c')` refused [c13]; **[c11]** every `v3_cast`
  **document** example sealed and self-consistent — its seal and its **scoped** `record_id` recomputed — and the
  lock-body, lock-view and provenance examples validated against their own contracts (they carry no seal); **[c11]** the
  lock body's validators (a duplicate member; a duplicate `(ref_kind, ref_key, version)`); the wardrobe and voice
  records' validators (a shortlist-only `VoiceCastingV3` validates — no audition, no casting sheet, no upload; an
  audition with no casting sheet is refused; each shortlist entry's `catalogue_entry_sha256` equals the canonical hash of
  its `catalogue_payload`); **[c10]** a blocked forecast validates with no `step04` and no `cost`
  (`price.status = BLOCKED_PRICE_UNVERIFIED`) and one carrying either in that state is refused, a ready one carrying
  both validated; `CastLockViewV3` carrying both relaxed fields as `None`; `test_v1_v2_validation_unchanged`
  (`IdentityLock` without either field refused; `RefKind("PROP")` raises; `IdentityAssetKind` five members; `QueueName`
  three). In `X/contract/contracts/test_generated_contracts.py`: `C1_BASE` and `C1_SOURCE_BASE` [c12]; the `94 → 101`
  pin and the set equality (fact 9); the note's §8.2 tests —
  `test_c1_regenerated_v1_v2_artifacts_are_byte_identical_across_the_c1_diff`,
  `test_c1_v1_v2_and_ab_v3_contract_modules_are_byte_identical_across_the_c1_diff`,
  `test_c1_the_v3_and_v3_story_families_are_untouched`, `test_c1_no_v3_cast_model_or_example_under_v1_or_v2`,
  `test_c1_clean_checkout_regeneration_is_byte_identical` (**[c12]** `git -C <repo-root> archive HEAD microdrama` — never
  the bare `git archive` from `MODULE_ROOT` — against a HEAD that carries P8's committed artifacts, comparing the
  complete `contracts/` tree), `test_c1_v3_cast_examples_validate_under_their_own_manifest` (B1's `:211-226` pattern: one
  valid example per model, at least one invalid case each). **The four `git diff` pins have no behavioural red on the
  base** (fact 25) — say so beside each red line and give the mutation check **in a detached scratch worktree that holds
  the baseline objects [c12]**: the pin passes there first, then fails with a diff naming the mutated path. **Re-run: the
  whole `tests/contract`** (fact 12), `X/unit/contracts`, `X/unit/pipeline/test_pipeline_world.py` (unedited — C1
  registers no job type), then `make lint` and `make contracts-check`. **C-T1 f, h.**
- **P9: `CastV3Store`** — `S/cast_v3/store.py` (note §6). Tests — new `X/integration/v3/test_cast_v3_store.py`: B1's
  three cases mirrored (`X/integration/v3/test_story_v3_store.py:71`, `:101`, `:127`) plus: the six cases of note §10
  (g) — `test_the_same_key_in_two_scopes_has_two_record_ids`,
  `test_an_extension_write_leaves_the_initial_scopes_current_row_byte_identical` (fact 8),
  `test_a_read_in_the_wrong_scope_answers_none_both_ways`, `test_an_id_minted_for_one_scope_cannot_be_stored_under_another`,
  `test_a_stored_payload_of_another_scope_is_a_conflict` (a row written by direct SQL, sealed for one scope, stored under
  another's column), `test_a_v1_seasons_scope_is_refused_by_name_before_any_write`; **[c6]**
  `test_an_extension_scope_of_another_season_is_refused`; `test_a_bundle_rolls_back_whole` (all-or-nothing on the
  caller's transaction); **[c6] the savepoint:**
  `test_a_refused_third_record_leaves_no_bundle_row_when_the_caller_catches_and_commits` (the refusal is raised
  **inside** the outer transaction and the caller catches it and commits unrelated work: every bundle row and every
  prior `current` flag is unchanged) and `test_a_sealed_payload_stored_under_the_wrong_row_version_is_a_conflict` (a
  row written by direct SQL — a correctly sealed payload under another row `version`);
  `test_save_bundle_writes_in_a_deterministic_order` (ordered by `(slug, record_id, version)` [c6]);
  `test_save_bundle_refuses_gap_versions_and_duplicates`; `test_save_bundle_refuses_a_replayed_bundle_and_writes_nothing`;
  `test_a_mixed_scope_bundle_is_refused`; `test_an_unknown_scope_is_not_found`;
  `test_the_store_takes_no_lock_under_the_tracer` (a `save_bundle` and a `read` under the `db` fixture emit no tracer
  event). The caller's held lock is `X/integration/v3/test_story_v3_store.py:25-29`'s helper shape — never a lock inside
  the store. **Re-run:** `X/integration/v3/test_story_v3_store.py` (B1's, unedited) and B1's guard cases
  (`X/integration/v3/test_lock_order.py:2875`, `:3174`, unedited). **C-T1 g.**
- **P10: the workflow-aware kinds and the typed reference builder/reader** — `S/cast_v3/kinds.py`,
  `S/cast_v3/references.py` (note §7.1, §7.2). Tests — new `X/integration/v3/test_cast_v3_references.py`:
  `test_each_of_the_twelve_pick_kinds_roundtrips_through_the_typed_builder_and_reader` (parametrized over the twelve:
  `insert_cast_reference`, then `read_cast_reference`, every field equal and `ref_kind` a `CastRefKindV3` — **driven
  with the expected keys of P8's independent table [c13], so the typed builder renders exactly them**);
  `test_the_four_new_kinds_are_admitted_on_a_v3_season` (and none is an `IdentityAssetKind`);
  `test_the_v1_vocabulary_refuses_each_new_kind`; `test_the_kind_vocabulary_follows_the_seasons_workflow_version`;
  `test_a_v1_season_is_refused_before_any_write`; `test_a_v1_seasons_reference_row_is_refused_by_name_on_read`;
  `test_a_replayed_insert_is_a_duplicate_not_a_second_row` (the `(season_id, ref_kind, ref_key, version)` unique);
  `test_the_cache_key_guard_is_never_weakened` (a second row with the same `cache_key` → `DuplicateSemanticKey`);
  `test_the_namespace_and_the_kind_cannot_disagree` (`STYLE` unreachable; a `pick_kind` whose rule's prefix is another
  kind's is refused; **a key part containing a colon is refused by name [c13]**);
  `test_face_sheet_view_and_expression_of_one_character_stay_in_separate_candidate_sets` (through the builder: one
  character key, three distinct `(ref_kind, ref_key)` pairs under one `ref_kind FACE` [c13]);
  `test_the_candidate_binding_is_written_once` (both columns set at INSERT; each refuses UPDATE).
  **Re-run:** the whole `X/unit/references/` lane (unedited). **C-T1 e (the kinds), c.**
- **P11: the lock builder, the lock readers, the version-tagged reader — and the three V1 lookups** — `S/cast_v3/locks.py`
  (note §7.3) plus **the three targeted V1 edits of fact 28 [c4]**. Tests — new `X/integration/v3/test_cast_v3_locks.py`:
  `test_a_v3_lock_with_null_source_and_package_roundtrips_through_the_typed_builder_and_reader` (a real `CastLockV3`
  document written through the store first; the row's two columns NULL **in the table**; `read_cast_lock` returns an
  equal `CastLockViewV3`); `test_every_pick_kind_roundtrips_through_the_lock_view` (**parametrized over the twelve pick
  kinds [c11]**, each reference built through `insert_cast_reference` — the builder cannot produce `STYLE`, and P6 proves
  that value at the SQL boundary; each member's `asset_kind = ref_kind`); **[c7]**
  `test_memberships_come_from_the_body_only` (`insert_cast_lock(tx, *, body)` — no second members argument);
  `test_two_scopes_of_one_season_resolve_independently` (an initial lock and an extension lock;
  `current_cast_lock(season_id, planning_scope_id)` answers each scope its own — never the other's);
  `test_the_row_version_is_allocated_season_wide` (the two locks take consecutive versions under
  `UNIQUE (season_id, version)`); `test_a_scope_of_another_season_is_refused`;
  `test_a_membership_that_disagrees_with_its_body_entry_is_refused`;
  `test_a_document_whose_approval_event_or_hash_disagrees_with_the_body_is_refused`;
  `test_a_persisted_membership_that_disagrees_with_the_body_is_a_conflict_on_read`; **the lookups [c4]:** new
  `X/unit/references/test_v1_lock_lookups_references.py` — `test_the_render_gate_refuses_a_v3_lock_by_name` and
  `test_the_reference_claim_refuses_a_v3_lock_by_name` (a V1 later episode whose `identity_lock_id` names a real V3
  lock, set by direct SQL: `WorkflowMismatch`, nothing dispatched or claimed), and
  `test_a_v1_lock_still_renders_and_claims` (the V1 arm unchanged); new `X/unit/qa/test_v1_lock_lookups_comparison.py`
  — `test_the_comparison_refuses_a_v3_lock_by_name` (`compare(episode_id, identity_lock_id=<a V3 lock>)` →
  `WorkflowMismatch`), beside the unedited `X/unit/qa/test_comparison_canon_anchors.py:84` (the V1 success) and `:97`
  (the typed `NotFound`). **The V3 lock in every lookup case is a real one** — built through `insert_cast_lock` on a
  `v3` season seeded as `X/integration/persistence/test_migrations.py:672` does (`_seed_v3_season`), never a
  hand-seeded row; the episode pointer to it is set by direct SQL — `episodes.identity_lock_id` carries no FK
  (`M/0002_story_and_approvals.sql:74`); `test_the_v1_arm_of_the_workflow_aware_reader_equals_the_v1_reader` (a V1 lock through
  `_approve_episode_one`; `read_identity_lock(season)` is a `LockView` equal to `ReferencesService.current_lock(season)`);
  `test_the_version_tagged_reader_dispatches_on_workflow_version`;
  `test_a_member_that_disagrees_with_its_reference_row_is_refused` (each of `ref_kind`, `version`, `asset_id`,
  `content_sha256`; a member of another season — and of another workflow);
  `test_a_missing_or_mismatched_cast_lock_document_is_refused`;
  `test_a_lock_body_that_disagrees_with_its_columns_is_a_conflict_on_read` (a row written by direct SQL);
  `test_a_v1_season_is_refused_before_any_write`; `test_a_replayed_lock_insert_is_a_duplicate`;
  `test_a_v1_lock_still_carries_both_fields_through_the_v1_path`;
  `test_a_lock_whose_approval_was_superseded_is_not_the_current_lock` (A4's rule, mirrored). The V1 arm duplicates
  `S/references/service.py:220-237` — the equality test is what keeps the two together (note §7.3). **Re-run — all
  unedited:** `X/unit/references/test_references_lock_hook.py`, `X/unit/references/test_references_render_gate.py`,
  `X/unit/references/test_references_prepare.py`, `X/unit/qa/test_comparison_canon_anchors.py`,
  `X/integration/v3/test_v3_story_lock_decisions.py` (B5's cases), and the two integration files that carry a lock id
  (`X/integration/validation/test_at03_identity_lock.py`, `X/integration/pipeline/test_full_mock_path.py`). **The three
  edits are the only change to V1 code: each is listed in the report under "Shared-registry edits" with its base line
  range [c4].** **C-T1 e (the lock), b, c, f.**
- **P12: the row records and their DDL agreement** — `S/cast_v3/records.py`: thin typed insert/read helpers over the
  row records (no business rule). Tests — new `X/integration/v3/test_cast_v3_records.py`:
  `test_each_row_record_roundtrips_once` (parametrized over `cast_pick_items`, `cast_pick_votes`,
  `botnoi_voice_catalog`, `provenance_records`, `voice_uploads`);
  `test_every_ddl_check_vocabulary_equals_its_constant` — `pg_get_constraintdef` of every CHECK on the **six** new tables
  [c1] and the three C-7 tables, compared with the Python constant: the twelve pick kinds, the two candidate kinds, the two
  selection modes and their tie, the eight target kinds, the three catalogue sources, the three voice kinds, the five
  upload states, the seven subject kinds, the basis vocabulary, the six lanes, the nine kinds, and [c3] the
  `candidate_id` forms CHECK;
  `test_the_row_records_field_names_are_the_ddl_columns` (each record's field set equals the table's columns less the
  timestamps the record derives); **[c3]** `test_the_vote_candidate_id_forms_roundtrip` (all three forms roundtrip
  through `CastPickVoteV3`; a tag naming another vote is refused by the model); **[c10]**
  `test_a_library_item_whose_demand_is_in_no_demand_list_roundtrips` (a `MUSIC_LIB` and an `SFX_LIB` item with a
  synthetic `demand_id`, their `(target_ref_kind, target_ref_key)` per the mapping) and
  `test_a_blocked_forecast_roundtrips_with_no_proposal` (stored and read back with no `step04` and no `cost`).
  **Re-run:** the **whole `tests/contract`** (fact 12) and `tests/integration/persistence`.
  **C-T1 a (the DDL ↔ contract half), d.**
- **P13: the lock tracer's C tail** — `X/lock_tracer.py`: the seven rows of note §9.1, in LOCK-ORDER's order — **all
  seven [c8]**. Tests — new `X/integration/v3/test_cast_v3_lock_order.py`:
  `test_the_c_tail_is_ranked_after_platform_posts_in_lock_order_order` (B1's pattern,
  `X/integration/v3/test_lock_order.py:2875`: the seven in `TABLE_RANKS`, sub-ranks ascending, none `LEAF`;
  `v3_cast_documents`, `cast_pick_votes`, `botnoi_voice_catalog` and `provenance_records` deliberately absent, and none
  of the eight in `L27_GUARDED_TABLES`);
  `test_a_reference_versions_lock_after_a_jobs_lock_is_an_lo1_breach`; **[c8]
  `test_the_real_v1_approval_is_clean_under_the_ranked_c_tail`** — the real `create_lock` through `_approve_episode_one`
  on a **two-episode** season (so the later-episode statement at `S/references/identity_lock.py:260-264` locks a row),
  under the enforce-mode tracer with all seven rows registered: no `LockOrderViolation`. *(A missing rank or a violation
  here blocks the gate — note §9.1 and fact 29: never a waiver, never a partial registration.)*
  `test_the_c_tail_writes_are_clean_under_the_documented_sequence` **[c9]** — the store's caller sequence, a reference
  insert and a lock insert driven **exactly as note §9.2 documents them** (the owning season row before the job row; the
  asset reused or created in the caller's transaction; the season and approval rows before the sorted member prelocks;
  `FOR UPDATE` first on the members to be frozen; then the inserts) under the enforce-mode tracer: no event, no
  violation; `test_the_documented_sequence_matches_the_actual_fk_definitions` **[c9]** — every foreign key of
  `reference_versions`, `identity_locks` and `identity_lock_assets`, read from `pg_constraint`, equals the documented set
  of parents (so a new FK fails this test until the sequence names it), and each documented step names a column of that
  set; `test_the_two_v1_prelocks_are_clean_under_the_tracer` (`_approve_episode_one` — the real `create_lock` — and an
  explicit change under the `db` fixture: no `LockOrderViolation`). **Re-run:** `X/unit/test_lock_tracer.py`, the
  **whole** `X/integration/v3/test_lock_order.py`, the **whole** `X/unit/references/`, `tests/integration/pipeline` and
  `X/integration/v3/test_b_t5_planning_role.py`. **A V1 violation is handled as note §9.1 says [c8]** (fact 29): recorded
  verbatim, **P13 stopped with NEEDS RULING and nothing registered in part** — the v0.1 handling (one table left unranked
  behind a `# NEEDS RULING` comment) is withdrawn. **No C-T1 clause — the base the lock-order tests of C4–C9 stand on.**
- **P14: the crossing register, the consolidated upgrade, the clean-checkout regeneration and the C-T1 map** — tests
  only. New `X/integration/v3/test_c1_crossing_register.py`: **one case per CD row** (note §4.1), each pinning the
  enforced vocabulary **as it stands** — CD1 (the two CHECKs at six lanes, read from `pg_get_constraintdef`; `QueueName`
  three), CD2 (the three guard triggers exist and are enabled; the V1 modules differ from the base only in the listed
  lookups), CD3 (`RevisionTargetKind` without `pick`), CD4 (`DeferReason` without `PROVIDER_LOCK_BUSY`, and the wait
  view's definition listing eight reasons), CD5 (`CharacterProfileFields.visual_lock` still text and no `sheet_views`),
  **CD6 [c5]** (both of 0031's work-scope CHECKs present, read from `pg_get_constraintdef`; no `cast_v3.*` job type in
  `JOB_SPECS_BY_TYPE` — `botnoi_refresh` absent), **CD7 [c5]** (the callback as shipped: B5's offline stub registered with
  `register_casting_stub` (`X/integration/v3/b5_support.py:1241`) and a lockable scope approved through the real handler —
  exactly one job of the type, on `production`, enqueued after the bindings write;
  `logical_work_id = enter-casting:<season_id>`; the payload's `expected_content_revision` equal to the post-Approve
  fence; and, unregistered, nothing enqueued), **CD8 [c5]** (`THUMBNAIL` and `ASSET` absent from the three CHECKs —
  `pick_kind`, the `selection_mode`↔`pick_kind` tie, `candidate_kind`; `CAST_PICK_KINDS` twelve; a source scan finds no
  pick-kind or candidate-kind literal under `S/cast_v3/` outside the definitions, and the two mappings keyed by exactly
  `CAST_PICK_KINDS`), **CD9 [c5]** (`V3AmendmentService._apply` names no adoption helper; the public V1 wrapper present,
  its own transaction, V1-guarded), **CD10 [c5]** (the existing offline refusal exercised: an unpriced reservation
  request through `BudgetService.reserve` raises `UnknownPrice` and nothing reaches the ledger — the shape of
  `X/integration/v3/test_budget_hierarchy.py:1270-1273`; the case's docstring records C3's exception — the pilot season's
  initial batch only, bounded by `SEASON_SETUP`, expired by the first fairness batch's measured receipts); **plus** the
  standing-rule case `test_the_ddl_slugs_equal_the_store_registry`; **[c4]**
  `test_c1_v1_reference_modules_differ_from_the_base_only_in_the_listed_lookups` (note §8.1 row 5: `S/pipeline/runner.py`
  and `S/references/**` but `service.py` byte-identical against `C1_BASE`; for `S/references/service.py` and
  `S/qa/comparison.py`, `git diff --unified=0 C1_BASE -- <file>` whose every hunk starts on its base side inside one of
  fact 28's ranges); **[c12]** `test_c1_the_source_diff_is_exactly_the_listed_files` (fact 24, against
  `C1_SOURCE_BASE`); `test_c1_applied_migrations_are_byte_identical` (`git diff --name-status C1_BASE -- migrations`
  lists **only additions**). New `X/integration/persistence/test_c1_upgrade.py::test_c1_populated_v1_v2_upgrade_through_c1`
  **[c1]**: one populated **0084** database with V1 lock, member, reference, job and reservation rows, migrated straight to
  0091 — `migrate(dsn) == ["0085", …, "0091"]` and **the full-head assertions kept here** (all `APPLIED`, the complete
  `EXPECTED_TABLES`); every pre-existing row byte-identical over the pre-existing columns; the 0001–0084 checksums
  unchanged; `ReferencesService.current_lock` the same `LockView`; `QueueName`-named V1 jobs untouched. **Re-run:**
  `tests/integration/persistence` and the whole `tests/contract`. **C-T1 a, d, h (the report's half), f.**

## C-T1 clause → package map (the report restates each with file :: case)

Clause letters are the note's labels (the spec writes the row as one cell); the report's map uses them.

| clause | package(s) |
|---|---|
| a. `C-1..C-8` (minus the dropped `C-3`) apply on a populated V1+V2 database | P1, P2, P3, P4, P5, P6, P7 (each migration's own case); P12 (the DDL ↔ contract half); P14 (one populated 0084 database straight to 0091) |
| b. V1 `identity_locks` rows still require `source_episode_id` + `release_package_hash` (the version-aware trigger keyed on `seasons.workflow_version = 'v1'`) | P6 (the trigger, by direct SQL); P11 (the real V1 path still writes both) |
| c. V1 `ref_kind` / `asset_kind` still admit only the five kinds | P6 (raw psycopg, both tables; the nine kinds on a `v3` season, `STYLE` included [c11]; a mixed-workflow membership refused [c4]); P10 (the typed resolver); P11 (member kinds — all twelve pick kinds) |
| d. no row deleted or rewritten | P1–P7 (each case's row and checksum comparison); P14 |
| e. every new §2.1 kind and a V3 lock with NULL source/package fields roundtrip through the actual typed readers/builders — lock-body and lock-view contracts, workflow-aware reference kinds (CD2, PC-2) | P10 (the twelve kinds through `insert_cast_reference` / `read_cast_reference`, each with its exact key [c13]); P11 (the lock through `insert_cast_lock` / `read_cast_lock`, and the lock view — memberships from the body, two scopes resolving independently [c7]) |
| f. V1/V2 schemas and validation unchanged | P8 (the byte-identity pins over the modules and the generated families; `test_v1_v2_validation_unchanged`); P11 (the V1 arm equals the V1 reader; **the three V1 lookups refuse a V3 lock by name and keep their V1 results [c4]**); P14 (the V1 reference modules differ from the base only in the listed lookups [c4]; the V1 `LockView` unchanged across the upgrade) |
| g. scope-owned cast documents (PC5-6) | P9 (the savepoint and the wrong-row-version refusal included [c6]) |
| h. generated contracts show no drift — the baseline is committed generated code: regenerate in a clean checkout and diff (V1/V2 families byte-identical; any diff fails) | P8 (`test_c1_clean_checkout_regeneration_is_byte_identical` and the artifact pins); P14 (the report's clean-checkout command and its empty diff) |

## Lessons from the B2–B5 reviews — explicit checks for C1's own surfaces

Each is a **requirement** on C1's own surfaces with the test that proves it, or a "does not apply" with its reason. L1–L28
carry `b5-build-brief.md`'s list forward, re-stated for C1; L29–L34 are B5's as-built table (`b5-build-REPORT.md`); N1–N7
are this brief's (N5–N7 answer the Codex critique); L35 onward are B5's and B6's review files, read at Step 0. The A and
B packages' own code paths are not fixed here — their open items are cards.

| # | Source — what was found | C1's requirement | Proof → package |
|---|---|---|---|
| L1 | B2 review `api/serve.py:65` — the staging app dropped composed services | Does not apply by construction: C1 adds no route and no service (N4) | — |
| L2 | B2 review `handlers.py:648`; fix2 F1; B3 review `handlers.py:681` — calls never settled | Does not apply: C1 adds no LLM call and no handler | — |
| L3 | B2 review `commands.py:281`, `v3_api.py:264`, `jobs.py:1552` — resubmission created twice | Every C1 write path is idempotent where it has an identity: a replayed bundle writes nothing (strict duplicate, `Conflict`); `insert_cast_reference` and `insert_cast_lock` are INSERT-only — a replay is a `DuplicateSemanticKey`, never a second row | `test_cast_v3_store.py::test_save_bundle_refuses_a_replayed_bundle_and_writes_nothing`; `test_cast_v3_references.py::test_a_replayed_insert_is_a_duplicate_not_a_second_row`; `test_cast_v3_locks.py::test_a_replayed_lock_insert_is_a_duplicate` → P9, P10, P11 |
| L4 | B2 review `core/jobs.py:1552` — Retry reused the failed generation's call ids | Does not apply: C1 registers no job type and binds no replacement factory | — |
| L5 | B2 review `core/jobs.py:1174` — `finish_in` bypassed the name-ownership check | Does not apply: C1 calls no finish path | — |
| L6 | B2 review `handlers.py:661` — a late stale result started another attempt | C1 has no job input and no fence. Its analogue: **the typed builders refuse the wrong workflow before any write** — on a `v1` season `insert_cast_reference` and `insert_cast_lock` raise `WorkflowMismatch` with nothing written | `test_cast_v3_references.py::test_a_v1_season_is_refused_before_any_write`; `test_cast_v3_locks.py::test_a_v1_season_is_refused_before_any_write` → P10, P11 |
| L7 | B2 review `story_v3/propose.py:197` — the code's prompt version rendered | Does not apply: no prompt | — |
| L8 | B2 review `handlers.py:661`; B3 L8 — every critic input is the real record | Every `v3_cast` example is a real sealed record built through the real derivations — the uuid5 identity, `cast_ref_key`, the §2.1 rule — never a hand-typed id | `test_v3_cast_contracts.py::test_every_v3_cast_example_is_sealed_and_self_consistent` → P8 |
| L9 | B2 review `prompts_b2.py:183` (a card) — chained substitutions rewrote markers | Does not apply: no render | — |
| L10 | B2 review `test_story_v3_propose.py:489` (a card) — a crash test had no settled result | Does not apply: no handler, no crash boundary | — |
| L11 | B2 review `review/v3_api.py:239` (a card) — manual JSON coercion in a route | Does not apply: no route. C1 publishes typed models only. Do not fix B2's site here | — |
| L12 | B2 fix2 F2; fix2 review `handlers.py:673` — a late result settled before the fence refuses | Does not apply: no in-flight call | — |
| L13 | B2 fix2 F3; fix2 review `mocks.py:131` — a mock read the operator's free text | Does not apply: no mock. Its form holds for the catalogue's DDL: the CSV cells are stored as strings and nothing is inferred from them (note §2.3) | `test_migrations.py::test_c1_0087_botnoi_voice_catalog_ddl_guards` → P3 |
| L14 | B2 fix2 F4; fix2 review `mocks.py:134`, `propose.py:159` — validation compares substance | C1's surfaces compare **recomputed** values, never trusted ones: the seal, the record id (note §6 rule 4), the column hash; the lock builder compares each member with its reference row | `test_cast_v3_store.py::test_an_id_minted_for_one_scope_cannot_be_stored_under_another`; `test_cast_v3_locks.py::test_a_member_that_disagrees_with_its_reference_row_is_refused` → P9, P11 |
| L15 | B2 fix2 F5; fix2 review `propose.py:198` — an operator note was dropped silently | C1 takes no operator input. Its data analogue: **`save_bundle` never drops or skips a record** — a bad third record takes back the first two | `test_cast_v3_store.py::test_a_bundle_rolls_back_whole` → P9 |
| L16 | B2 fix2 F6 — one pin and one call id render the same bytes | Generation is deterministic across hash seeds, and a clean checkout regenerates the committed tree byte for byte — no builder iterates an unordered set or dict into a payload (fact 17) | `test_generated_contracts.py::test_generation_is_deterministic_across_hash_seeds` (unedited, over the larger set); `::test_c1_clean_checkout_regeneration_is_byte_identical` → P8 |
| L17 | B3 review `lock_gate.py:212` — a pin resolved against a registry the production app never seeded | Does not apply as written (no prompt registry). Its general form: **nothing C1 defines needs a composition step** — the mapping, the allowlist and the store's registry are plain modules | `test_c1_crossing_register.py::test_the_ddl_slugs_equal_the_store_registry` → P14 |
| L18 | B3 review `handlers.py:681` — the reconciler could not reconstruct accepted calls | Does not apply: no LLM step | — |
| L19 | B3 review `tiers.py:222` — duplicate keys, a key shared by an extra and a principal | A colliding identity is a **named refusal before any write**, never resolved by position: a bundle with two records of one `(slug, record_id, version)`; a lock body with a duplicate member; a reference key of the wrong arity | `test_cast_v3_store.py::test_save_bundle_refuses_gap_versions_and_duplicates`; `test_v3_cast_contracts.py::test_a_lock_body_with_a_duplicate_member_is_refused`, `::test_cast_ref_key_refuses_a_wrong_arity` → P8, P9 |
| L20 | B3 review `bible.py:799` — a decision keyed on the track state alone | **Every workflow-aware path keys on the season's `workflow_version`** (`season_workflow_version`, `S/core/workflow.py:27`) — never on a schema marker, a table name or a caller's claim | `test_cast_v3_references.py::test_the_kind_vocabulary_follows_the_seasons_workflow_version`; `test_cast_v3_locks.py::test_the_version_tagged_reader_dispatches_on_workflow_version` → P10, P11 |
| L21 | B3 report findings 5 and 9 — random job order under the fake clock | C1 orders nothing by the clock: the store writes in `(slug, record_id)` order and the lock builder in `reference_version_id` order. **"Latest vote" is OR-4** — C1 builds no selection rule | `test_cast_v3_store.py::test_save_bundle_writes_in_a_deterministic_order` → P9 |
| L22 | B3's fix round and check | Read at Step 0 in B5's time; its lessons are L23–L28 | — |
| L23 | B3 review `lock_gate.py:212` (fix 1) — prompts registered wherever the production app serves them | Does not apply as written. Its general form is N4 | N4 → P14 |
| L24 | B3 review `handlers.py:681` (fix 2) — the scheduler's reconciler could not settle a dead worker's call | Does not apply | — |
| L25 | B3 review `tiers.py:222` (fix 3) — duplicates rejected before a pass | Same as L19, in order: (a) the store names a duplicate before any INSERT; (b) the lock body names a duplicate member before `insert_cast_lock` runs; (c) `cast_ref_key` names a wrong arity before a key exists; (d) the DDL refuses a duplicate `UNIQUE (season_id, demand_id, pick_kind, item_key)` | L19's tests; `test_migrations.py::test_c1_0085_cast_pick_items_ddl_guards` → P1, P8, P9, P11 |
| L26 | B3 review `bible.py:799` (fix 4) — an advance keyed on the track state alone | C1 advances no planning state; the reader half is L20 | — |
| L27 | B3's fix round — the mutation-check discipline | Each guard C1 adds is reverted **alone** on a copy of a pristine export or a scratch database and its test goes red — at least: each of the three C-7 triggers (dropped one at a time on a scratch database), the cast-binding immutability trigger's column list, the store's rule 4, the lock builder's member comparison, each builder's `expected="v3"` guard, and one byte of each pinned path group — **in a detached scratch worktree that holds the baseline objects: the pin passes there first, then fails naming the mutated path [c12]** (fact 25) | the report's "Mutation checks" table → P6, P9, P10, P11, P14 |
| L28 | B3's fix round — three test-authoring traps on the production app | C1 drives no production app. The two traps that apply on this host: a case builds the rows it needs itself (never a second world over one database), and a writing case owns its scope (fact 22) | throughout |
| L29–L34 | B5's as-built table — B4's and B3's check items on B5's calls: `plan_episode.py:409` (work after a switch was off), `episode_critic.py:367` (a whitespace-only line), `propose.py:178` (two identical bodies), `world.py:407` (a recovered result's label), `handlers.py:131` (a frozen request read as a submission), `bible_critic.py:539` (a colliding key) | None touches a C1 surface: no LLM call, no switch, no scheduler recovery. **L30's and L34's form does:** a blank or whitespace-only identity part is refused by name — `cast_ref_key` refuses an empty part; the store refuses a blank key part — never trimmed into validity | `test_v3_cast_contracts.py::test_cast_ref_key_refuses_an_empty_part` → P8 |
| **N1** | This brief — phase-C §13 ("applied migration bytes are never edited"); `S/persistence/migrate.py:95`; `X/integration/persistence/test_migrations.py:457` | **No package edits a file of 0001–0084.** A C1 migration file is written once: after its commit a change to it is a NEEDS RULING item — it may already be applied in a database a test or the operator kept | `test_c1_crossing_register.py::test_c1_applied_migrations_are_byte_identical`; every populated-upgrade case's checksum comparison → P1–P7, P14 |
| **N2** | This brief — CD2 / PC-2; B1 §4 | **Every new reader is workflow-aware:** it selects by the season's `workflow_version`, or refuses the other version **by name before any read or write**, so V1/V2 rows behave exactly as before; **no V1 entry is edited except the three lock-guarded lookups of fact 28 [c4]** | L6's and L20's tests; `test_cast_v3_store.py::test_a_v1_seasons_scope_is_refused_by_name_before_any_write`; `test_cast_v3_locks.py::test_the_v1_arm_of_the_workflow_aware_reader_equals_the_v1_reader`; `test_c1_crossing_register.py::test_c1_v1_reference_modules_differ_from_the_base_only_in_the_listed_lookups` [c4] → P8–P11, P14 |
| **N3** | This brief — LOCK-ORDER v1.4.1; OC-5 | **Every write path holds the LOCK-ORDER rows it needs, in order.** C1's write paths take no lock themselves: every test that drives one first takes the documented sequence (rank 2a of the owning season FOR UPDATE for a writer; **[c9] for the two typed inserts, the full sequence of note §9.2 — every FK parent held or created first**) and runs under the enforce-mode tracer with no event | `test_cast_v3_store.py::test_the_store_takes_no_lock_under_the_tracer`; `test_cast_v3_lock_order.py::test_the_c_tail_writes_are_clean_under_the_documented_sequence`; `::test_the_documented_sequence_matches_the_actual_fk_definitions` [c9]; `::test_the_real_v1_approval_is_clean_under_the_ranked_c_tail` [c8]; the report's lock-audit table → P9, P13 |
| **N4** | This brief — L1/L23's general form; `b5-build-REPORT.md` (the third sweep red) | **Prompts, routes and handlers are registered wherever the production app serves them.** C1 registers none: verify by grep at the base (no `register_*` call site gains a C1 argument; `JOB_SPECS_BY_TYPE` gains no type; the route set is unchanged) and say so in the report | `test_c1_crossing_register.py::test_c1_the_source_diff_is_exactly_the_listed_files`; `X/unit/api/test_serve_entries.py` and `X/unit/pipeline/test_pipeline_world.py` unedited → P14 |
| **N5** | This brief — the Codex critique [c4]; phase-C §2.2 CD2 / PC-2 | **A workflow guard on the episode does not guard a lock or a reference named by ID.** Every path that follows a bare lock or reference ID checks the owning row's workflow before using it: C1's own readers refuse the other workflow by name, and the three V1 lookups that follow an episode's or a caller's lock ID now do too | `test_v1_lock_lookups_references.py::test_the_render_gate_refuses_a_v3_lock_by_name`, `::test_the_reference_claim_refuses_a_v3_lock_by_name`; `test_v1_lock_lookups_comparison.py::test_the_comparison_refuses_a_v3_lock_by_name`; `test_migrations.py::test_c1_0090_a_mixed_workflow_membership_is_refused` → P6, P11 |
| **N6** | This brief — the Codex critique [c6] | **A refusal a caller can catch must not leave partial work.** The store's bundle runs inside a savepoint: whatever the caller does with the exception, no bundle row and no flipped `current` flag survives | `test_cast_v3_store.py::test_a_refused_third_record_leaves_no_bundle_row_when_the_caller_catches_and_commits` → P9 |
| **N7** | This brief — the Codex critique [c1] | **A migration case never runs a bare `migrate` once a later file can exist.** Every upgrade case is target-pinned and asserts exactly its own number — `APPLIED` through, `PENDING` after, the target's table set; the full-head assertions live in the fresh-head tests and P14's consolidated case | `test_migrations.py::test_c1_00NN_populated_v1_v2_upgrade` (seven); `test_c1_upgrade.py::test_c1_populated_v1_v2_upgrade_through_c1` → P1–P7, P14 |
| L35+ | B5's and B6's review, fix round and check — `chains/b5/` and `chains/b6/`: `REVIEW.md`, `FIX1_FINAL.md`, `CHECK.md` | At Step 0 read them. **Mirror every lesson they add on C1's own surfaces as a requirement with a test**, and list each in the report's lessons table as L35 onward. If a file does not exist at your base, say so in the report | → the packages they touch |

The anchors in the **Source** column are the reviews' own, at the heads they reviewed — they locate the finding, not
your base.

## What C2 needs from C1 (spec §13 — C2 derives the pick items, the closure, the projection and the forecast)

These are the surfaces C1 exposes so C2 builds **without touching C1's code**. Names are defaults; the note's are
authority once pinned, and the report's "Hand-off seam points for C2" restates each with `file:line` (note §11 is the
same list).

| C2 needs | What C1 hands it |
|---|---|
| a table and a record for pick items | `cast_pick_items` (0085) and `CastPickItemV3` — append-only; `parent_pick_id` is the closure's only edge |
| the kinds, the classes, the key namespaces | `CastPickKind`, `CAST_PICK_KINDS`, `CAST_PICK_SELECTION_MODE`, `CAST_PICK_REF_MAPPING`, `cast_ref_key` — the derivation's **only** source of `target_ref_kind` and `target_ref_key` |
| the twelve-kind allowlist | `CAST_PICK_KINDS` — every C2 reader selects by it, never "all rows of the scope" (CD8) |
| a home for the forecast | `CastForecastV3` and `CastV3Store.save_bundle` / `.read`, slug `forecast`, under the scope's track lock — **[c10] with no `step04` and no `cost` while `price.status = BLOCKED_PRICE_UNVERIFIED`** |
| a demand id for the library items | **[c10] the library identity:** `MUSIC_LIB` / `SFX_LIB` items carry a deterministic synthetic `demand_id` per `(season_id, pick_kind, recipe)` in the cast namespace (note §3.1) — C2 pins the exact derivation and applies the current-demand-list removal rule to B-derived items only |
| the dependency closure for A4 | a **function over** `(parent_pick_id, pick_kind)` — no table, no registration C1 makes with A4's `DependencyProvider` |
| `characters` rows | the existing table (`M/0002_story_and_approvals.sql:118`), written today only by the V1 story service (`S/story/service.py:662`); `voices.character_id` requires it (`:138`). The upsert keyed by the character demand id is C2's |
| what C2 does **not** get | any job type, route, handler, or the `STORY_LOCKED → CASTING` transition — C4's |

## Not in C1 (do not start these)

- **C2:** `derive_pick_items`, the `characters` upsert, the coverage second pass, the computed closure's delivery to
  A4, the image-volume projection, the cost forecast, the step-4 proposal, B's two panels.
- **C3–C11:** the generation runtime, lanes in Python (`QueueName`, `_OWNED_CATEGORIES`, the worker set), the seed and
  request-input persistence, the cross-system lock, metering, the provenance **write path**, the picks engine (votes,
  re-roll, generate-next, staleness), the entry helper and the `cast_v3.enter_casting` registration, wardrobe, voices,
  the intake, SFX and the library jobs, the CAST LOCK gate and `cast_binding`, the adoption helper (OC-C3: it stays in
  C9), `import_cast`, inspection, Tab 4.
- **CD3 and CD4** (OR-2): `RevisionTargetKind.PICK` and `DeferReason.PROVIDER_LOCK_BUSY` are **not** built here — C1
  pins them absent.
- **Deferred after the pilot** (phase-C §13): the live Botnoi refresh and CD6's global-maintenance exception (OC-C4);
  the ARISA-side recovery-admission protocol (OC-C2).
- **A consumer migration to the V3 readers:** C1 adds `read_identity_lock` and moves **no** D/E/F consumer to it.
- **Phase B's own code beyond the listed rows, and V1 code beyond the three listed lookups (fact 28 [c4]):**
  `S/references/**` (but those lookups), `S/story_v3/**`, B1's store. A4's amendment apply, B7's extension branch,
  K4's registry, **and the V1 lock-order prerequisite correction (fact 29 [c8]) — authorized separately, never C1's
  edit**.
- **`LOCK-ORDER.md`**: never edited (below).

## Migrations

**Seven — C-1 (0085), C-2 (0086), C-4 (0087), C-5 (0088), C-6 (0089), C-7 (0090), C-8 (0091)** (note §1; `C-3` is
dropped and its number is not reused). Each is its own package (P1–P7), following B5's P1 pattern exactly as the common
recipe describes. **The DDL is the note's §2 as it stands** — the column lists and CHECK vocabularies are binding; the SQL
text is yours. **Down path: none**, the repo's forward-only policy (note §1). **[c1] Every upgrade case is
target-pinned** (the common recipe): no case's second `migrate` runs past its own number.

Re-audit the tail at your base and record it in the report. **If the tail is not 0084, or C1 seems to need an eighth
migration, or a generated family other than `v3_cast` changes by one byte, stop with NEEDS RULING**: report it, say it
in the final message, build nothing further on it. Do not renumber, do not allocate, do not edit any applied migration
byte — 0001–0084, and any C1 file after its package commit (N1). `v3_cast_documents` lives in C-1's file under OR-1's
default; a ruling that moves it is the one way an eighth file appears.

## Lock rows and shared registries

- **No `LOCK-ORDER.md` edits.** v1.4.1 carries every row C1's paths need, each citable in its vocabulary: the store's
  writes run under the caller's **#2a** row (the (v1.4, B) guard row's pattern); the typed inserts under the caller's
  **#2a** (→ **#2b**) row and the rank-4 rows it updates, in the C tail's stated order; the tracer rows are §2 rank 4's
  C tail — **and, [c9], the documented caller sequence of note §9.2: every FK parent of the two typed inserts held
  or created in the caller's transaction before the insert**. If a C1 path cannot be expressed in v1.4.1's ranks and
  guards, that is a red test + finding; **propose the row
  in the report** under "LOCK-ORDER proposals". **Expected: three** (note §9.2) — the §3 guard row for
  `v3_cast_documents`; the stale K4 text in §5; the LO-8 note on the V1 `voices` update. No rank row.
- **Shared surfaces** (every edit listed in the report under "Shared-registry edits"; each strictly additive):
  - `S/contracts/v3_cast.py` (new) — all of C1's contracts (note §3.3, §5).
  - `S/contracts/build.py` — the `v3_cast` arm of `_schema_generation` (`:66-75`), the valid-builder merge (`:151`), the
    manifest loop (`:174`), `validate()`'s manifest list (`:187-196`). **`_V1_ENUM_PINS` (`:47-63`) is not touched** —
    C3 extends it (fact 11).
  - `S/contracts/registry.py` — `V3_CAST_CORE_PAYLOADS` and its update, beside B1's block (`:153-170`).
  - `S/contracts/examples.py` — `V3_CAST_VALID_BUILDERS`, the `_v3_cast_record` helper (beside `_v3_record`, `:1472`),
    the invalid cases.
  - `S/cast_v3/` (new package) — `store.py`, `kinds.py`, `references.py`, `locks.py`, `records.py`.
  - `X/lock_tracer.py` — the seven `_TABLES_4` rows (`:67-77`). **Nothing else in that file**: not
    `L27_GUARDED_TABLES` (fact 14), not `KEY_ORDERED_TABLES`, no K4 entry (fact 15) — and **all seven rows or none [c8]**
    (fact 29).
  - **The three V1 lookups [c4]** (fact 28): `S/references/service.py` — the render gate (`:331`–`:363`) and the claim
    (`:453`–`:466`); `S/qa/comparison.py` — `_intent`'s lock lookup (`:610-616`, `:626`). One
    `require_workflow(…, expected="v1")` on the lock's season in each; nothing else in either file.
  - **Expected untouched** (fact 24; each byte-identical across the diff): `S/core/**`, `S/story_v3/**`, `S/story/**`,
    `S/pipeline/**`, `S/api/**`, `S/review/**`, `S/workers/**`, `S/budget/**`, `S/llm/**`,
    `S/contracts/__init__.py`, `season.py`, `v2.py`, `primitives.py`, `enums.py`, `jobs.py`, `v3.py`, `v3_story.py`,
    `S/qa/**` but `comparison.py`, `LOCK-ORDER.md`, and **`S/references/**` but `service.py` — and `service.py` and
    `S/qa/comparison.py` outside the three lookups of fact 28 [c4]**. If one needs an edit it is a listed row with the
    reason — **except `S/references/`, `S/qa/comparison.py` beyond the listed lookups, and the contract modules, where
    it is NEEDS RULING**: the byte-identity pins (note §8) would fail.
- **Shared test files** (additions beside existing cases — never a weakening; each a listed row):
  - `X/integration/persistence/test_migrations.py` — `EXPECTED_TABLES` (+6 tables [c1]), every applied-head site (+7
    numbers), the seven `# --- C1 (00NN)` sections.
  - `X/integration/persistence/test_season_owner_migration.py`, `X/integration/persistence/test_t045_finality_migration.py`
    — their applied-head lists.
  - `X/integration/v3/test_b_t5_planning_role.py:258` — the tail pin widens to twelve file names.
  - `X/contract/contracts/test_generated_contracts.py` — `C1_BASE` and `C1_SOURCE_BASE` [c12]; the `94 → 101` pin and
    the set equality; the C1
    block. **B1's five tests are unedited.**
  - **B1's and B5's upgrade cases stay green [c1]**: `test_b1_populated_v1_v2_upgrade_through_b1` (its list and its
    checksum filter gain the seven numbers — it runs to head); `test_b5_populated_v1_v2_upgrade_through_0084` (its second
    `migrate` gets `target="0084"`; its all-`APPLIED` assertion becomes `APPLIED` through 0084 and `PENDING` after it;
    its `EXPECTED_TABLES` assertion becomes the table set of 0084) — never its list extended as well.
  - **B5's CD7 cases stay green unedited** (`X/integration/v3/test_v3_story_lock_decisions.py:408`, `:1012`, `:1263`):
    C1 registers no job type and no handler.
  - **Never a deletion, a skip or a weakened assertion.**

## Where you work

Worktree `/root/AIVORA/drama-box/.scratch/c1-records`, branch `feat/c1-records`, created by the launcher from the shipped
`feat/b6-tabs` head. HEAD is that head; do not rebase, merge or move the branch.
- Commit on top. Never amend. The launcher symlinks `microdrama/.venv` (→
  `/root/AIVORA/drama-box/microdrama/.venv`); if it is missing, create that symlink and never stage it.
- **No stash** (shared stacks across worktrees); WIP goes in scratch-branch commits (`wip/c1-p<N>-red`), recorded
  without moving HEAD (B3's form: a temporary index built from HEAD plus the test files, committed with `git commit-tree`
  onto the scratch branch and `git update-ref`) or on the scratch branch itself.
- **Change only files under `microdrama/`.** The note and the report live in the main checkout and are not committed.
- **Resume:** write `c1-build-REPORT.md` first, with a "Resume here" section, and update it before every commit. If it
  exists, resume from it. The report is `/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/c1-build-REPORT.md`
  (the main checkout's `v3-workflow/`); you do not commit it, the note or any other doc.

## Test rules

- **Tests first.** Before each implementation, record a red line per test, using a WIP commit on a scratch branch, **never a
  stash**. Record the exact node ids. A test added after its fix is already in the tree is proved red against a pristine
  export, not by reverting files: `mkdir -p /tmp/claude-0/c1-basetemp/head &&
  git -C /root/AIVORA/drama-box/.scratch/c1-records archive HEAD microdrama/src microdrama/migrations
  microdrama/contracts microdrama/deployment microdrama/evidence | tar -x -C /tmp/claude-0/c1-basetemp/head`, copy the
  final test files in, then pytest with
  `-o pythonpath=/tmp/claude-0/c1-basetemp/head/microdrama/src`. **A red line is behavioural** — a failing assertion or a
  wrong outcome — never an `ImportError` or an `AttributeError` for a symbol the base lacks; where the base has no entry
  point at all, say so beside the red line. **A `git diff` pin has no behavioural red on the base** (fact 25): say so and
  give its mutation check **in a detached scratch worktree [c12]** —
  `git -C <repo-root> worktree add --detach <scratch> <the pin's base>`, where `<repo-root>` is
  `/root/AIVORA/drama-box/.scratch/c1-records` and `<scratch>` a path under `/tmp/claude-0/c1-basetemp/`. The pin
  passes there first — run it from the scratch with the pinned interpreter and
  `-o pythonpath=<scratch>/microdrama/src`, so `MODULE_ROOT` resolves inside it; append one byte, commit, run it
  again — it fails with a diff naming the mutated path. **A Git object or path error fails the proof.** Remove the
  scratch with `git worktree remove` — never `cp -a` plus `git init` (a fresh repository lacks the base object) and
  never `rm`.
- **While working:** only the targeted tests — the new tests named above plus each package's re-run list. After a fix,
  re-run the failing tests, not the suite.
- **Once, at the end:** `tests/unit` **split by directory** (under load a whole directory can run ~an hour; keep each
  command under 10 minutes; split by file if one directory still exceeds it), then `tests/integration/pipeline`, then
  `tests/integration/v3`, then **`tests/integration/persistence`** (C1 owns seven migrations), then **`tests/contract`**
  (C1 owns a contract family — fact 12), then `make lint` + `make contracts-check`. Each command under 10 minutes (split
  further if needed). Do not run the full `make check` or V1 `make pilot` — **the chain's verify runs them for you**: its
  list is every offline `make check` target, split by directory — `make lint`, `make contracts-check`, `tests/unit`, the
  **complete** `tests/integration` (`llm_gateway`, `persistence`, `pipeline`, `scaffold`, `script_maker`, `v3`,
  `validation`) and `tests/contract` — plus `make v3-pilot` and V1 `make pilot` (phase-C §13: "`make check` + V1 `make
  pilot` green at every gate"); you prove the suites with your targeted tests and this end-of-build sweep.
- **The clean-checkout regeneration** (C-T1 h), once after the last commit, recorded in the report with its empty
  output: `mkdir -p /tmp/claude-0/c1-basetemp/c1-regen &&
  git -C /root/AIVORA/drama-box/.scratch/c1-records archive HEAD microdrama | tar -x -C
  /tmp/claude-0/c1-basetemp/c1-regen && make -C /tmp/claude-0/c1-basetemp/c1-regen/microdrama contracts
  PY=/root/AIVORA/drama-box/.scratch/c1-records/microdrama/.venv/bin/python` (redirected to a file; its own output line
  read), then `diff -r /tmp/claude-0/c1-basetemp/c1-regen/microdrama/contracts
  /root/AIVORA/drama-box/.scratch/c1-records/microdrama/contracts` — **no output**. **[c12]** Git is pointed at the
  repository root: the bare `git archive HEAD microdrama` fails from `microdrama/` with the error
  `pathspec 'microdrama' did not match any files`. The compare covers the complete `contracts/` tree, and `HEAD`
  carries P8's committed artifacts.
- Real PostgreSQL (ephemeral, the standard `X/conftest.py` fixtures; loopback stays open under the network guard). The
  offline env vars (`MICRODRAMA_EXECUTION_MODE=OFFLINE_MOCK MICRODRAMA_PAID_REQUESTS_ENABLED=false
  MICRODRAMA_CLOUD_RESOURCES_ENABLED=false MICRODRAMA_PUBLIC_ACTIONS_ENABLED=false`), `env PATH="/usr/sbin:$PATH"`,
  `systemd-run --scope -p CPUQuota=45% --quiet`, and `--basetemp=/tmp/claude-0/c1-basetemp` (an absolute path). No
  interactive pytest flags. `make lint` before every commit (unmasked — never `make lint | tail`). `make contracts-check`
  after every contract-touching commit and after P8.
- **Gates through `make`, never through a pipe.** `microdrama` is imported from `src` through pytest's `pythonpath` and the
  Makefile's `PYTHONPATH := src` — a bare `.venv/bin/python -m microdrama.contracts.build --check` fails with
  `ModuleNotFoundError` while every test is green. Run `make contracts-check` / `make lint` as the Makefile defines them,
  redirect to a file, and state a gate passed only from its own output line ("…; OK", "All checks passed!") — never from
  `$?` after a pipe (that is `tail`'s status).
- **Host lessons from the B2–B5 builds and fix rounds (24–29 Nov), all measured on this host:** chain at most ~45
  minutes of batches per background command, each batch its own log and a one-line summary (`rc`, seconds, pytest's last
  line). A background batch in a headless build cannot be awaited by ending the turn — block on its process
  (`tail --pid=<pid> -f /dev/null` under a `timeout`, repeated while it returns 124); no sleep or until loops. Give each
  `systemd-run` unit a recognisable `--unit=c1-*` prefix and start no batch while one of yours is still active (a stray
  unit trips the next batch's test database, and a stray cannot be stopped from inside the build). Pass targeted test
  files to pytest in the suite's own alphabetical order. `tests/unit/editing` is the slow directory (four ~110 s cases):
  split it most. Never loop a claim.
- **Offline only. No paid call, no cloud resource, no public action — in code and tests alike.** C1 needs no model and no
  network: every test uses the real database and the committed example builders. No test calls `claude`, ai-route or the
  network. No pushes, merges, service restarts or deletions (`rm`). Never print environment variables, keys or tokens. No
  domain or deployment actions. `rm` is refused by the chain's safety path.
- At the z.ai limit or a 429: stop clean, commit green work, and update "Resume here".

## Report

`/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/c1-build-REPORT.md`, containing:
- **the two base SHAs** — `C1_BASE` (`git rev-parse HEAD` at start) and `C1_SOURCE_BASE` (after P0.5's commit, else the
  same — [c12]) — and **the result of the Step-0 lock-order check (item 4) with the tracer's output verbatim [c8]**; a
  status table per package (commit);
- **the ruling status of OR-1..OR-6** at Step 0 (ruled, citing the line, or open and the default built) and of every
  default this brief names;
- **P0.5**: the findings carried and their red-then-green tests, or the one line that says none was open;
- red and green lines with exact node ids;
- **the C-T1 clause → test mappings** — clauses a–h, each naming its file and cases;
- **the seven migrations as built** — each file's DDL and guards, every persistence-test site edited, the populated-upgrade
  result (and for 0090: the V1 `LockView` before and after);
- **the `v3_cast` family as built** — every model and nested entry, the files added under `schemas/v3_cast` and
  `examples/v3_cast`, the `make contracts-check` output line (expected: 153 / 125 / 197 or more), and the clean-checkout
  command with its empty diff;
- **the §2.1 mapping and the §2.2 crossing register as built** — the constants and, per CD row, the pin and its owner;
- **the lessons table L1–L35+** — each check's test (or its "does not apply");
- **the lock-audit table** — note §9.2 restated with `file:line`, and P13's result (which tables were ranked; any V1
  violation verbatim);
- **the mutation checks** — each guard and each pinned path group, **each pinned path group in its detached scratch
  worktree [c12]**;
- **the migration tail re-audit** (expected: 0084, seven added);
- **Design-note edits** — every place the build pinned something the note left open, each ruling-dependent default, and
  every anchor you fixed in the note;
- **Hand-off seam points for C2 and for C3–C9**, each with `file:line` (note §11's two tables);
- **LOCK-ORDER proposals** (expected: the three of note §9.2 — say so explicitly, or the rows);
- **Shared-registry edits** (every file + row);
- the anchor drift found re-verifying this brief's and the note's line refs (Step 0), and the handling of each of the
  twenty-seven facts;
- deviations; findings (anything C1 needs from the spec, the notes or the A/B builds that they lack);
- **Pending-ruling items** (expected: OR-1..OR-6 while open; whether the two post-pilot cards of `phase-c-v05-REPORT.md`
  cross-phase #7 exist in Mission Control; whether a cast writer role is needed — C4's row; **none other unless a stop
  was hit**);
- "Resume here".

Top marker when done (its own line within the report's first 12): `C1: ALL PACKAGES DONE`. Write it only when every package
is done; with a package stopped under NEEDS RULING the first line names the package and the ruling instead. **The chain's
verify holds at its first command (the marker grep) while any package is stopped** — it proceeds only when the ruling is
recorded in `DECISIONS.md` or the note and the stopped package has landed. **[c8] A Step-0 stop for the V1 lock-order
prerequisite ends the build before P1** — no marker is written; the orchestrator authorizes the correction and the
build restarts from the corrected base.
Final message: one line per package (commit and what it proved), then the final test counts.
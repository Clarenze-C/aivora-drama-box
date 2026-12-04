# C1 design note: V3 cast records, the migrations, the C contract crossings, and the workflow-aware lock/reference contracts

**Version 0.2, 29 Nov 2026. Author: GLM (design note only; one file, no code).**
**v0.2 critique applied, 29 Nov 2026 (GLM): the Codex critique of this note and of `c1-build-brief.md`
([`codex-c1-brief-critique.md`](codex-c1-brief-critique.md): NO-GO — 12 BLOCKING, 1 SHOULD-FIX), applied under the Opus
standing ruling; its change log is the `v0.2 critique applied` paragraph below and its edits are tagged `[c1]`–`[c13]`.**
Status: **critiqued; `c1-build-brief.md` (revised the same day) is current with it.** phase-C §13 marks C1 **"Critiqued
first (migrations + the crossing register)"**. Two things the critique left for the orchestrator: **OR-4 is held for
ruling** (the critique's vote order key is not applied — §14 [c3]; the spec's columns build while it is open) and **a V1
lock-order prerequisite correction must be authorized and on the base before P1** (§9.1 [c8]).
**Both are RULED (§14 "Opus rulings", `DECISIONS.md` 29 Nov ~02:30Z): OR-4 is (B) — `vote_seq` is in 0086 — and C1
carries the LO-1 correction itself (P0.5 commit (2)).** The C1 build runs from `f61ed42` (B6's shipped head); its
report is `c1-build-REPORT.md`, and every edit this build makes to this note is listed there under "Design-note edits".

**Build log (the C1 builder, 2 Dec 2026; each entry is listed in `c1-build-REPORT.md` "Design-note edits").**
- **P0.5 commit (1)** — the B6 carry-over (`chains/b6/CHECK.md`: four of its five BLOCKING findings; the production
  worker's story lane is phase G's and not C1's) and `LogicalDemandV3.prop_states` (ruled 1 Dec, `DECISIONS.md`):
  `list[PropStateUsageV3]` (`state_key`; `usage: list[PropStateSceneV3]` — `episode_number`, `scene_ids`,
  `holder_character_demand_id`), default empty and **left out of every dump while empty**, so a list sealed before the
  field existed and one with an empty list seal to the same bytes. It edits `S/contracts/v3_story.py` and regenerates
  `contracts/schemas/v3_story/SeasonDemandListV3.schema.json` (the counts do not move: 146 / 118 / 190). **Consequence
  for §8 [c12's two-base rule]:** rows 2 and 4 pin those two paths against `C1_SOURCE_BASE`, and against `C1_BASE` name
  exactly those two paths as the authorized difference; everything else of rows 1–7 keeps `C1_BASE`.
- **P0.5 commit (2)** — the V1 LO-1 correction (§9.1 [c8]; `DECISIONS.md` 29 Nov): `IdentityLocks.create_lock`
  locks the season's episode set — the approved episode and its later episodes that carry no lock — in **one
  id-ordered statement** right after the season row, before the K4 member prelock; the stamp at the end updates the
  rows that statement already locked (which rows are stamped does not move). It edits `S/references/identity_lock.py`
  only: §8.1 row 5's pin against `C1_SOURCE_BASE` is byte-identical for the whole of `S/references/**` but
  `service.py`, and against `C1_BASE` the module's only differing range is `create_lock` (base `:102`–`:273`). The
  brief's anchors in that file move by ten lines after `:114`: the K4 prelock `:183`–`:188`, the lock insert
  `:216`–`:229`, the member loop `:234`–`:253`, the stamp `:272`–`:281`, `current_lock_row :307`, `members :328`,
  `broken_member_keys :337`, `mark_reviewed :355`.
- **P1 — migration 0085 (C-1)**: built as §2.1 stands (OR-1, ruled A). Pinned by the build: the two `CHECK`s of
  `cast_pick_items` that phase-C §2.2 CD8 names as F's extension points carry PostgreSQL's default and one explicit
  name — `cast_pick_items_pick_kind_check` (the inline `pick_kind` CHECK) and
  `cast_pick_items_selection_mode_pick_kind_check` (the class tie); the third is
  `cast_pick_votes_candidate_kind_check` (0086). `v3_cast_documents_one_current` is a partial unique INDEX, as
  0080's.
- **P2 — migration 0086 (C-2)**: built as §2.2 stands with OR-4 ruled (B): `vote_seq bigint NOT NULL`,
  `CHECK (vote_seq >= 1)`, `UNIQUE (pick_id, vote_seq)`; the `candidate_id` CHECK is named
  `cast_pick_votes_candidate_id_check`, the inline kind CHECK `cast_pick_votes_candidate_kind_check` (CD8's
  third extension point).
- **P3 — migration 0087 (C-4)**: built as §2.3 stands. Pinned by the build: `botnoi_voice_catalog` is the one C1 table whose UPDATE is legal —
  nothing in its DDL requires `update_with_revision` (the writers' convention is C6's to keep; the test moves
  `last_verified` under `revision = revision + 1`).
- **P4 — migration 0088 (C-5)**: built as §2.4 stands, OR-5 ruled (A) with (i): the `basis` CHECK carries the nine values.
- **P5 — migration 0089 (C-6)**: built as §2.5 stands; `audition_vote_id NOT NULL` (the note's own default) and the ten frozen columns of its
  table are as the note lists them.
- **P6 — migration 0090 (C-7)**: built as §2.6 stands (a)–(d) in one file. Pinned by the build: the three guards' names are
  `reference_versions_v1_kind_guard`, `identity_locks_v1_shape_guard` and `identity_lock_assets_v1_kind_guard`
  over functions `md_<name>`; the V3 arm of the shape guard reads `body->'cast_lock'` for three present, non-null
  members (it does not read the document — `insert_cast_lock` does, §7.3).
- **P7 — migration 0091 (C-8)**: built as §2.7 stands: the two CHECKs keep PostgreSQL's default names (`jobs_queue_check`,
  `reservations_queue_check`); nothing else of the lanes moves (`QueueName` three — C3's flip, pinned).

- **P8 — the `v3_cast` family**: built as §3.3 and §5 stand. Pinned by the build:
  (1) `CastPickRefRule.asset_kind` is a **data field**, written out per row beside `ref_kind` (not a
  property of it), so "`ref_kind = asset_kind` in every row" is checked over the data; the
  `VOICE_NEUTRAL` row's key is `("character_key",)` closed by the literal suffix `neutral`;
  (2) `IdentityLockView` (§5.4) — the RUNTIME alias `LockView | CastLockViewV3` lives in
  `S/cast_v3/locks.py` (§7.3, P11): `S/contracts/` never imports `S/references/` (the contracts are
  the leaf every layer reads), so `v3_cast.py` carries the alias for type checkers only
  (`TYPE_CHECKING`);
  (3) two identity derivations beside `v3_cast_record_id`, for the typed builders of §7 —
  `cast_reference_id(season_id, ref_kind, ref_key, version)` (§7.2's own formula) and
  `cast_lock_id(planning_scope_id, version)` = `uuid5(CAST_V3_NS, "lock:<scope>:v<version>")` (a
  lock's id is derived from its scope and its season-wide version, §7.3);
  (4) the row records' jsonb cells (`raw`, `checks`, `attestations`) are typed
  `Mapping[str, str | int]` — integers and strings only, the integer guard's domain (§1 rule 3);
  `CastStateEventV3` carries V2's ten content fields without V2's "must change state" rule — only
  the two validators of §5.2;
  (5) seven valid examples and **seventeen** invalid cases; each invalid DOCUMENT example is
  RE-SEALED over its changed content, so the model's seal check passes and only the rule the case
  names refuses it (a stale seal proves nothing about a validator): 146 / 118 / 190 →
  **153 / 125 / 207**. The contract tests carry the brief's names (L8, L19, L25, L29, L39).
- **P9 — `CastV3Store`** (`S/cast_v3/store.py`): built as §6 stands. Pinned by the build:
  (1) the interface's two optional keywords — `save_bundle(tx, records, *, season_id=None)` and
  `read(…, season_id=None)`: `season_id` is how a caller names **its own season** (the one whose track
  lock it holds, rule 1); given, a scope that belongs to another season is the `Conflict` of rule 3
  [c6] — without it the scope's own owning season alone decides;
  (2) `resolve_cast_scope(tx, planning_scope_id, *, season_id=None) -> CastScope` (the scope's id, its
  owning season, whether it is an extension) is public — the typed builders of §7 resolve their scope
  through it;
  (3) a stale declared seal on a stored row is named as the seal it is (`Conflict`, "V3 cast
  content_sha256 does not match canonical record content"), not as a schema fault — B1's seal check
  runs inside the model's own validation;
  (4) on `read` the identity check recomputes the record id from the payload's OWN scope and key; the
  four-way comparison [c6] (row scope = payload scope = the scope asked for; record id; version; column
  hash) is what refuses a payload sealed for another scope — "the stored V3 cast document row disagrees
  with its payload";
  (5) a record id is minted for ONE scope (rule 4) and 0085's one-current index is per
  `(contract_type, record_id)`, so two scopes never share a current row; the predecessor read and the
  `current` flip are scoped by the bundle's `planning_scope_id` as defence in depth behind rule 4 (no
  typed path reaches a cross-scope predecessor);
  (6) the test support module `X/integration/v3/c1_support.py` (the `bN_support.py` precedent): v3 and
  v1 seasons with their track rows, an extension scope by direct SQL (B7's flow is not built),
  `hold_scope` (rank 2a, and 2b of an extension), `hold_season`, assets, an approval event.
- **P10 — the workflow-aware kinds and the typed reference builder/reader** (`S/cast_v3/kinds.py`,
  `S/cast_v3/references.py`): built as §7.1–§7.2 stand. Pinned by the build:
  (1) `CastReferenceV3` — one field per `reference_versions` column (0002, 0004's `asset_id`, and 0090's
  two), `ref_kind: CastRefKindV3`; `insert_cast_reference` returns it (the row read back through
  `read_cast_reference` in the same transaction);
  (2) the reference identity `cast_reference_id` is the contract module's ONE definition (P8) — the
  builder re-exports it, a second copy does not sit beside the builder;
  (3) the builder refuses an unknown `state` by name (`Conflict`) and takes the next version itself
  (`COALESCE(MAX(version), 0) + 1`), so a second version of one reference is version 2 — a lost
  allocation race lands on `(season_id, ref_kind, ref_key, version)` as `DuplicateSemanticKey`;
  (4) `CALLER_SEQUENCE` and `FK_PARENTS` are data in `references.py` — the lock-order test (P13) compares
  `FK_PARENTS` with `pg_constraint` [c9];
  (5) P10's typed-builder cases read phase-C §2.1's independent table from P8's test module
  (`tests.contract.contracts.test_v3_cast_contracts.EXPECTED_PICK_MAPPING`) — one table, two lanes [c13].
- **P11 — the lock builder, the lock readers, the version-tagged reader — and the three V1 lookups [c4]**
  (`S/cast_v3/locks.py`; `S/references/service.py` and `S/qa/comparison.py`, each only inside the lookups fact 28
  lists): built as §7.3 and §4.2's handling stand. Pinned by the build:
  (1) a lock's id is DERIVED — `cast_lock_id(planning_scope_id, version)` (P8) — and `insert_cast_lock` allocates
  the row's version season-wide itself (`next_lock_version(tx, season_id)`, public): a body must carry the version
  this call allocates and the id derived from it, else `Conflict` (a stale body is never written under a taken
  version); `build_cast_lock_body(...)` takes the version and mints the id — C9 reads the next version inside its
  transaction, under the season row, and builds the body for it;
  (2) a lock body's members are EXACTLY the reference versions its document names (picks + derived + voices): a
  member the document does not list, or a listed one the body drops, is refused by name; each member must agree
  with its document entry (its hash; and for a derived entry its kind and key) and with its reference row as it
  stands — the build's reading of "each checked against its reference row and the lock document" [c7];
  (3) an approval event authorizes exactly ONE lock row: a replay is a named `DuplicateSemanticKey` BEFORE the
  INSERT (the twin of `UNIQUE (approval_event_id)`, `M/0002_story_and_approvals.sql:265`) (L37/L40);
  (4) a member of another season, or of another workflow (a V1 reference row), is refused by name;
  (5) on read (`read_cast_lock`, `current_cast_lock`) the checks run again on the stored row: the body against
  the columns, the two V1-only columns NULL, the document re-read through the store with its three agreements,
  each member against its row, and every PERSISTED membership against its body entry [c7];
  (6) `current_cast_lock(tx, *, season_id, planning_scope_id)` selects the scope's locks through
  `body->>'planning_scope_id'` (the row shape is unchanged — the scope lives in the body), newest first, and
  applies A4's rule (`v3_amendments.approval_is_effective`) to the newest only;
  (7) `IdentityLockView` — the runtime alias of §5.4 — is defined in this module;
  (8) **the three V1 edits** — one `require_workflow(tx, season_id=<the lock's season>, expected="v1")` each:
  the render gate (after its missing-lock `Conflict`, base `:353`), the claim (the SELECT reads `season_id`
  beside `version`; the guard before the version is used — base `:463`–`:466`), and the comparison's `_intent`
  (the SELECT reads `season_id`; the guard sits BETWEEN the existence read and the missing-lock `NotFound`, with
  a function-local import, so that both of its hunks start inside `:610`–`:616` — the missing-lock branch
  itself is byte-identical). Five hunks in all; each starts on its base side inside fact 28's ranges;
  (9) the lock-building helpers of the C1 tests (`cast_lock`, `prepared_lock`, `under_caller_sequence`, …) live
  in `X/integration/v3/c1_support.py` — P13 and P14 and the lookup tests build a REAL V3 lock through them. The
  tracer's LO-3 guard refuses a caller that locks ANOTHER season's `season_extensions` row: a caller holds only
  its own scope lock, so the builder's own "another season" refusal is what a foreign scope meets.
- **P12 — the row records and their DDL agreement** (`S/cast_v3/records.py`): built as §5.6 and §10 stand.
  Pinned by the build:
  (1) one thin pair per table — `insert_pick_item` / `read_pick_item`, `insert_pick_vote` / `read_pick_vote`,
  `insert_catalogue_entry` / `read_catalogue_entry`, `insert_provenance_record` / `read_provenance_record`,
  `insert_voice_upload` / `read_voice_upload` — over `ROW_TABLES` (five: the four row records of §5.6 and
  `ProvenanceRecordV3`); no business rule, no lock, no upsert: a refusal is the server's own, translated;
  `v3_cast_documents` has no row record of its own (its records are the sealed documents through the store);
  (2) the records carry the DDL's own rules for a pick item — the class tie and the target pair are model
  validators beside the twelve-kind allowlist — so a row the server would refuse is refused by name first;
  (3) `test_every_ddl_check_vocabulary_equals_its_constant` also pins the NAME set of every CHECK on the six new
  tables (a CHECK added to or dropped from one of them without a register row is noticed), and reads the two
  C-7 tables' kind CHECK and the two queue CHECK as the server prints them (a one-value vocabulary prints
  without `ANY (ARRAY[…])`).
- **P13 — the lock tracer's C tail** (`X/lock_tracer.py`; tests `X/integration/v3/test_cast_v3_lock_order.py`):
  built as §9.1 stands — **all seven rows**, in LOCK-ORDER's order, sub-ranks 5–11 as §9.1's table gives them
  (its LO-5 correction kept: `reference_versions` 6 before `identity_lock_assets` 7); `L27_GUARDED_TABLES`,
  `KEY_ORDERED_TABLES` and the K4 text untouched (§9.1, §9.2 proposal 2). Pinned by the build:
  (1) the seven rows sit at `X/lock_tracer.py:82-88` (the comment above them `:77-81`), so **every anchor of this
  note and of the brief below `:76` in that file moves by twelve lines**: `L27_GUARDED_TABLES` `:100-108` (was
  `:88-96`), `TABLE_RANKS` `:166-199` (was `:154-187`), `KEY_ORDERED_TABLES` `:205` (was `:193`), `_check_lo1`
  `:617` and its unranked return `:620` (were `:605`, `:608`), `:962` → `:974`; the brief's `:67-77` for
  `_TABLES_4` is now `:67-89`;
  (2) the documented caller sequence of §9.2 is DATA beside each typed builder — `CALLER_SEQUENCE` and
  `FK_PARENTS` in `S/cast_v3/references.py` (two steps: the owning season row, the asset) and in
  `S/cast_v3/locks.py` (five steps: the season, the approval, the NULL `source_episode_id`, the members `FOR
  UPDATE` first, the lock row's own INSERT) — and `test_the_documented_sequence_matches_the_actual_fk_definitions`
  reads every single-column foreign key of `reference_versions`, `identity_locks` and `identity_lock_assets` from
  `pg_constraint` and requires the documented set to equal it: **a new FK fails that test until the sequence names
  it** [c9];
  (3) under the real rows the two V1 prelocks are traced as rank-(4, 6) acquisitions — `create_lock`'s at
  `S/references/identity_lock.py:184-188` (after the episode set `:123-128`, P0.5 commit (2)) and
  `_execute_change`'s at `S/references/service.py:1545-1549` — and the real two-episode approval is clean in
  enforce mode; with P0.5 commit (2) reverted alone on a scratch copy the same case fails as the tracer's own
  verdict — `lock-order violation [LO-1] in identity_lock.IdentityLocks.create_lock`, the statement the episode
  set's `FOR UPDATE`, held `seasons`, `episodes`, `reference_versions`;
  (4) the first enforce-mode check of every explicit lock on the seven tables found **no other violation**: the
  whole `test_lock_order.py`, the whole `tests/unit/references/`, `tests/integration/pipeline` and the planning
  role pin are green under the ranked tail (the end-of-build sweep is the report's);
  (5) the tracer names a statement's caller by its SHORT module name (`_caller_path`:
  `locks.insert_cast_lock <- …`, `store.CastV3Store._save_one <- …`), so a test filter on the package name
  `cast_v3` never matches one: this package's "no event from either helper" assertion and P9's
  `test_the_store_takes_no_lock_under_the_tracer` name the helper's own qualname instead (a dead assertion
  corrected in each by the mutation evidence — P13's commit carries that one tests-only edit to P9's file).
- **P14 — the crossing register, the consolidated upgrade and the C1 source pins** (tests only:
  `X/integration/v3/test_c1_crossing_register.py`, `X/integration/persistence/test_c1_upgrade.py`): built as §4.1,
  §8.1 rows 5–6 and §10 stand. Pinned by the build:
  (1) one case per CD row of §4.1, each reading the ENFORCED vocabulary — the two queue CHECKs and 0031's two
  work-scope CHECKs from `pg_get_constraintdef`; the C-7 guards and the extension points' trigger sets from the
  catalog; the `track_waits` view's definition; the allowlists and the two mappings from the contract module; and
  CD8's "no pick-kind or candidate-kind literal of its own" by an AST scan of `S/cast_v3/`;
  (2) CD7 is two cases — the control (the type registered nowhere: an Approve enqueues no `cast_v3.*` job) and the
  callback as shipped (B5's offline stub through `b5_support.register_casting_stub`, `:1367`): exactly one job, on
  `production`, `logical_work_id = enter-casting:<season_id>`, fenced at the post-Approve revision, enqueued after
  the bindings write and the provenance row;
  (3) §8.1 row 5's pin is two-sided [c12]: against `C1_SOURCE_BASE` the untouched modules are byte-identical
  (`S/pipeline/runner.py`, `S/references/**` but `service.py`); against `C1_BASE` the three listed lookups' hunks
  start inside fact 28's ranges and `identity_lock.py`'s inside `create_lock` (base `:102-273`) — P0.5 commit (2)'s
  authorized difference;
  (4) the consolidated upgrade case is, with the fresh-head tests, the only place the full-head assertions live:
  `migrate(dsn) == ["0085", …, "0091"]` on ONE populated 0084 database carrying V1 lock, member, reference, job and
  reservation rows — every pre-existing row byte-identical, the same `LockView`;
  (5) P14 adds no implementation, so each pin's red line is a mutation on a detached scratch worktree at the
  commit's tree, the baseline green there first (the report's table);
  (6) **the per-guard mutation sweep of L27, run at the close for the first time** (each guard of 0085–0091
  reverted alone on a scratch copy), found four kinds of guard no case asserted on their own: the new tables'
  NOT NULL columns (45 of the 53 had no case; eight did), `cast_pick_items.season_id`'s foreign key, and
  each table's PRIMARY KEY as a primary key (the cases pin uniqueness, which a UNIQUE constraint gives as well), and
eight CHECK predicates no refusal exercises on its own.
  `X/integration/persistence/test_c1_ddl_guards.py` (six tables × four cases) closes that from lists read from
  the DDL: the catalog's NOT NULL set, primary key and foreign keys of each table equal the DDL's, and the server
  refuses a NULL in each NOT NULL column (23502), a missing parent in each FK (23503) and a duplicate key (23505);
  a fourth case pins all 39 CHECK definitions as `pg_get_constraintdef` prints them (P12's DDL-agreement case keeps
  the name set alone).
- **Fix round 1 (4 Dec 2026, GLM — `chains/c1/REVIEW.md`: the review's seven BLOCKING findings, one round).** Each
  finding's test is red on `d68a61f` and on a scratch copy with its fix reverted alone; nothing else moved. The code
  edits and what each changes in this note:
  (1) finding 1 — `CastV3Store.read` with an exact `version` selects `version = %s` ALONE (the current row no longer
  answers in a missing revision's place): §6's `(current | version = %s)` reads as either clause alone, and §7.3's
  `_document_of` can no longer bind a revision that does not exist;
  (2) finding 2 — `_view_of` (behind `read_cast_lock` and `current_cast_lock`) checks the season's workflow BEFORE it
  reads the row's body: a `v1` season's lock row is `WorkflowMismatch`, never a schema `Conflict` (§7.3);
  (3) finding 3 — `resolve_cast_scope` reads an initial scope's season `workflow_version` first and asks for the
  `season_tracks` row only after it (§6 rule 3): a `v1` season with no track row is `WorkflowMismatch`, never
  `NotFound`; a `v3` season with no track row, and a season that does not exist, stay `NotFound`;
  (4) finding 4 — B5's `S/story_v3/demand_list.py` (P0.5's `prop_states`): a prop's holder named by a PROMOTED
  extras role's id is resolved to the `CHARACTER` demand that stands for it, in `_prop_state_usage` and in
  `check_demand_list`'s used set. It is the one path outside the C1 list this round edits: §8's source pin
  (`C1_SOURCE_DIFF`, `X/integration/v3/test_c1_crossing_register.py`) names it;
  (5) finding 5 — `CastLockV3._structure`'s `reference_version_id` rule runs over `picks`, `derived` AND `voices`
  (§5.2);
  (6) finding 6 — `VoiceCastingV3`: an audition requires its casting sheet (§5.2);
  (7) finding 7 — `VoiceCastingV3`: "other" and "catalogue" are read from the tagged voice identity, whatever the
  `candidate_kind` (§5.2).
  Three invalid cases join the `v3_cast` family and one gains its casting sheet, so each is refused by its own rule
  only: 153 / 125 / 207 → **153 / 125 / 210**; no schema, no version and no V1/V2 or `v3`/`v3_story` byte moves.

**v0.2 critique applied (29 Nov 2026, GLM — the Codex critique of the C1 build brief and this note,
[`codex-c1-brief-critique.md`](codex-c1-brief-critique.md): 12 BLOCKING, 1 SHOULD-FIX. Thirteen findings: twelve applied in
full, one — the vote order key — applied in part and otherwise held for ruling as §14 OR-4; every code claim was re-read at
`644c96f` before its finding was applied.)** Each edit carries its finding's number `[c-n]` where it lands:
[c1] §1, §10 (every upgrade case target-pinned; six new tables, not seven; raw-psycopg SQLSTATE assertions; fractional JSON
numbers where there is a JSONB column, catalog types for integer columns);
[c2] §2.3, §10 (the catalogue's unique key: same-source duplicates refused, cross-source duplicates accepted, the operator
row intact);
[c3] §2.2, §5.6, §14 OR-4 (`candidate_id` is text — the `other:<vote id>` audition identity — in three forms; the vote
order key is **not applied**);
[c4] §0, §2.6 (c), §4.2, §8, §10, §13 (the owning workflow of each lock and reference followed by ID — three targeted V1
reader guards; the member trigger refuses a mixed-workflow pair);
[c5] §4.1 (CD6–CD10: what each pin checks, and who owns the rest);
[c6] §6, §10 (g) (`save_bundle` inside a savepoint; the read compares scope, record id, version and column hash);
[c7] §7.3, §10 (e) (`current_cast_lock` takes the scope; memberships from `body.members` only, each checked against its
reference row and the lock document; the row version season-wide);
[c8] §9.1, §12 (the C-tail registration exposes a known V1 LO-1 inversion — a separately authorized prerequisite correction,
checked before P1; no partial registration);
[c9] §9.2 (the FK parents each caller holds or creates; the documented caller sequence);
[c10] §2.1, §3.1, §5.2, §11 (the library items' synthetic demand id; a blocked forecast carries no proposal);
[c11] §2.6 (b), §5.2, §7.2, §10 (c) and (e) (the shortlist stores the ranked payload; a shortlist precedes its audition;
`CastLockV3` validates structure only; the typed builders run all twelve pick kinds; `STYLE` proved at the SQL boundary);
[c12] §8, §10 (f) and (h) (two base constants; `git -C <repo-root> archive`; mutation checks in a detached scratch
worktree);
[c13] §3.3, §10 (e) (the twelve rows pinned with exact keys; colon-free key parts).

**Binding inputs:** [phase-C-spec.md](phase-C-spec.md) **v0.5** (19 Nov) — §1 items 1, 8, 9 and 13; §2 (the `C-1…C-8`
table, `C-3` dropped), **§2.1** (the pick-kind → ref_kind/asset_kind mapping), **§2.2** (the crossing register
CD1–CD10), §3–§9 (what the records carry), §10.1 (lock order, cited through LOCK-ORDER), §13 (the C1 row, "Deferred
after the pilot"), **§14 C-T1**; [DECISIONS.md](DECISIONS.md) "Phase C" (operator, 19 Nov: OC-O1, OC-C1..OC-C4,
OC-O2) and the 24–28 Nov entries; [opus-review-phase-C.md](opus-review-phase-C.md) and
[phase-c-v05-REPORT.md](phase-c-v05-REPORT.md); [LOCK-ORDER.md](LOCK-ORDER.md) **v1.4.1**; as built and accepted:
[B1-design-note.md](B1-design-note.md) v0.4 (the records-package pattern this note mirrors),
[B5-design-note.md](B5-design-note.md) v0.5, [b5-build-REPORT.md](b5-build-REPORT.md) ("Hand-off seam points for B6
and C").

**Citation convention:** "phase-C §x" = `phase-C-spec.md`; "B1 §x" / "B5 §x" = the design notes; "LOCK-ORDER §x" =
`LOCK-ORDER.md` v1.4.1 — **ranks are cited from it and never restated here** (its Authority rule). Code references
are relative to `microdrama/`: `S/` = `src/microdrama/`, `M/` = `migrations/`, `X/` = `tests/`.

**Facts:** every `file:line` below was read at, and checked by a scripted line check on, `feat/b5-lock` @ **`644c96f`**
(B5's build head, 29 Nov 00:40Z — the newest Phase B code at note time; B6's worktree did not exist yet). C1 builds
from **B6's shipped head**: B6 owns no migration and edits the tab UI plus its carry-over fixes, so these anchors
should hold; the builder re-verifies each at its base (the brief's Step 0) and records drift. The anchors the
critique added ([c1]–[c13]) were read at the same head on 29 Nov and checked the same way before their findings
were applied.

**Anchor drift at C1's base (the C1 builder's Step-0 sweep at `f61ed42`, 2 Dec 2026 — `c1-build-REPORT.md`
"Anchor drift").** Every `file:line` anchor of the build brief's code-surface tables holds there line for line. Three
**symbol** anchors of this note and of the brief moved (B5's fix round and B6); the symbols are authority:

| This note / the brief says | Is at `f61ed42` | What it is |
|---|---|---|
| `S/story_v3/finalization.py:642` (`resolve_approved_story_lock` — §5.2, §8.2, §11, §15) | `S/story_v3/finalization.py:690` | the approved-binding resolver |
| `X/integration/v3/b5_support.py:1241` (`register_casting_stub` — §4.1 CD7) | `X/integration/v3/b5_support.py:1367` | B5's offline casting stub |
| `X/integration/v3/b5_support.py:1234` (`CD7` — the brief's "What the register's revised rows cite") | `X/integration/v3/b5_support.py:1105` (`approve_setup`, the helper the CD7 case drives) | — |

**Spec-anchor drift.** phase-C §2.2's CD2 row and §1 item 9 cite lines that moved since 19 Nov. Read at `644c96f`:

| phase-C cites | Is at `644c96f` | What it is |
|---|---|---|
| `S/contracts/season.py:489–492` | `S/contracts/season.py:488` (`IdentityLock`), `:493`, `:496` | `IdentityLock`; `source_episode_id: UUID`; `release_package_hash: Sha256Hex` — both still required |
| `S/references/models.py:27`, `:122–125` | exact | `RefKind = IdentityAssetKind`; `LockView.source_episode_id` / `.release_package_hash` |
| `S/references/service.py:228`, `:397` | `:230`, `:403` | the two member-kind casts `RefKind(...)` in `current_lock` (`:213`) and `_ref_keys_of_assets` (`:395`) |
| `S/references/service.py:285`, `:287`, `:294–299` | `:289`, `:291`, `:295` | `attach_identity_lock`; its own pooled transaction; its V1 guard |
| `S/references/service.py:437-439`, `:1516`, `:1527-1546` | exact, exact, `:1536-1537` | `_claim`'s season row; `_execute_change`'s own transaction; its K4 prelock |
| `S/references/identity_lock.py:152-157`, `:222-229` | exact, `:234-239` | the members read; the member `LOCKED` update — **after the K4 prelock `:164-175`** |
| `0002:158/258/261/275`, `0001:77`, `0002:134–151` | exact | the three CHECKs, the two NOT NULLs, `voices` |
| `0031:110,116` | `M/0031_v3_job_workscope.sql:110`, `:116-117` | the wait view's `GATEWAY_UNAVAILABLE` arm and its `defer_reason IN (...)` filter |

**K4 is fixed in code.** LOCK-ORDER §5 still prints K4 as "open" (its file was last written 23 Nov); the K4-LOCKFIX
round landed on 22 Nov (`k4-lockfix-REPORT.md`, `aeea612`) and `644c96f` carries it: both V1 `reference_versions`
writers prelock their row set `FOR UPDATE` in id order (`S/references/identity_lock.py:164-175`,
`S/references/service.py:1536-1537`). See §9.2 — C1 adds **no** K4 registry entry.

---

## 0. Scope, prerequisites, the migration-tail re-audit

**C1 builds** (phase-C §13, C1 row): the seven migrations `C-1`, `C-2`, `C-4`..`C-8` with their real numbers (§1);
the §2.1 mapping and the §2.2 crossing register, each as a table a builder can follow **and** as a test against the
enforced vocabulary at the base (§3, §4); the `v3_cast` contract family — the V3 reference-kind, lock-body and
lock-view types, the four cast document records, `ProvenanceRecordV3`, the module-local row records — and its contract
bump (§5); `CastV3Store` (§6); the workflow-aware kind, reference and lock readers/builders (CD2, PC-2 — §7); the
lock tracer's C-tail rows (§9.1); and the V1/V2 byte-identity oracle (§8). **Since v0.2 [c4]: three targeted V1
workflow guards** — the lookups of §4.2 that follow a bare lock ID — the only V1 code C1 edits. Gate: **C-T1**
(§10).

**C1 does not build:** any command, route, job type, job handler or handler registration (C makes no LLM calls —
phase-C §1 item 11 — so no prompt); `derive_pick_items` (C2); any generation or collector code (C3); votes, re-roll,
generate-next, staleness (C4); wardrobe, voices, SFX, the library jobs (C5–C8); the CAST LOCK gate, `cast_binding`
and the adoption helper's refactor (C9, OC-C3 keep-B); `import_cast` (C9b); inspection (C10); Tab 4 (C11); the CD3 and
CD4 contract deltas (§14 OR-2); the live Botnoi refresh and CD6's exception (deferred after the pilot, OC-C4).

**Migration-tail re-audit** (phase-C §13: "Real migration numbers allocated in the C1 note after re-auditing the
tail"):

| Fact | Evidence |
|---|---|
| The applied tail at `644c96f` is **0084** | `M/` ends at `0084_v3_lock_approval_provenance.sql`; 45 SQL files: 0001–0036, then one block per A package (0040, 0050, 0060, 0070), then B's 0080–0084 |
| 0080–0083 are B1's, 0084 is B5's | `b1-build-REPORT.md` P1; `b5-build-REPORT.md` P1 (`09a301e`); B5's brief, "Migrations" |
| B6 owns none | DECISIONS 25 Nov 17:10Z ("B6 adds no backend transaction or migration"); `b6-brief-draft-brief.md` |
| No other open worktree allocates past 0084 | `git worktree list`: `b1-records` (0080–0083), `b2-intake`, `b3-bible`, `b4-episode` (none), `b5-lock` (0084); the T031 worktrees' 0026 has landed |
| B numbered sequentially inside its block (0080–0084), as A1 did (0028–0036) | `M/` listing |

**Consequence:** C1 takes **0085–0091**, contiguous, in the spec's own order (§1). The builder re-audits the tail at
B6's shipped head: if it still ends at 0084 the numbers stand; if B6 or a parallel package took one, the block shifts
**as a whole** (order and purposes do not) and the builder stops with NEEDS RULING before writing a file — it never
renumbers on its own and never edits an applied byte (`S/persistence/migrate.py:95` refuses a changed checksum).

**Prerequisite met:** phase-C §13's "A0–A6 accepted; B accepted" — B is built through B5 (`644c96f`), B6 is the UI
package; C1 builds from B6's shipped head.

## 1. Migration allocation (symbolic → expected real numbers)

One purpose per file, B1 §1 style. File names are defaults — a rename is a recorded deviation.

| # | Expected | File (default name) | Creates / changes | Depends on |
|---|---|---|---|---|
| **C-1** | 0085 | `0085_v3_cast_documents_and_pick_items.sql` | `v3_cast_documents`, `cast_pick_items` | — |
| **C-2** | 0086 | `0086_v3_cast_pick_votes.sql` | `cast_pick_votes` | C-1 (`pick_id` FK) |
| **C-4** | 0087 | `0087_v3_botnoi_voice_catalog.sql` | `botnoi_voice_catalog` (global) | — |
| **C-5** | 0088 | `0088_v3_provenance_records.sql` | `provenance_records` | — |
| **C-6** | 0089 | `0089_v3_voice_uploads.sql` | `voice_uploads` | C-2 (`audition_vote_id` FK), C-4 (`catalogue_entry_id` FK) |
| **C-7** | 0090 | `0090_v3_cast_lock_relaxation.sql` | `identity_locks`, `identity_lock_assets`, `reference_versions` | — |
| **C-8** | 0091 | `0091_v3_cast_queue_lanes.sql` | the `queue` CHECKs of `jobs` and `reservations` | — |

`C-3` is dropped (phase-C §2, MAJ-6) and its number is not reused. 0092+ stay free for C's later packages (CD4's
migration and any C3+ need — §14 OR-2).

**Down-path policy: forward-only, the repo's.** The migrator has no down path (`S/persistence/migrate.py:45-111`:
`discover`, `applied`, `migrate`, `status`); the repo's rollback is a pre-migration backup restore
(`X/integration/persistence/test_migrations.py:358`). No C1 migration ships a down script, and **none rewrites a
row**: C-1, C-2, C-4, C-5 and C-6 create new objects only; C-7 and C-8 are catalog operations — `DROP NOT NULL`,
`DROP CONSTRAINT`, `ADD CONSTRAINT … CHECK` (validated against existing rows under the table lock), and two nullable
columns added without a default (a metadata change in PostgreSQL ≥ 11; the host runs 16.15, the deployed floor is 15).

**Shared DDL pattern** — every new table gets the 0084 shape (`M/0084_v3_lock_approval_provenance.sql:18-36`): a
header comment naming the package and purpose; `CREATE TABLE` with its CHECKs; the `md_forbid_mutation` DELETE
refusal (`M/0001_foundation.sql:9`); the statement TRUNCATE refusal and `md_forbid_non_integer_numbers` on INSERT OR
UPDATE (`M/0009_m0_round3_hardening.sql:94`) through one 0031-style DO loop per file (`M/0080_v3_story_documents.sql:50-55`).
`X/integration/persistence/test_schema_catalog.py` then covers each table from the catalog with no edit (`:22-37`,
`:51`, `:57`, `:65`, `:79`). Column immutability uses `md_immutable_columns` (`M/0001_foundation.sql:16`) where §2
says so.

**Three DDL rules for every C1 table:**

1. **No FK on a scope or demand column** — `planning_scope_id`, `extension_id`, `demand_id`,
   `character_demand_id`. B1 §2.2's rule, for B1's two reasons (the extension flow is not built:
   `TrackService.create_extension` answers `NotAvailable`, `S/core/v3_tracks.py:1906`; the scope rule is enforced in
   Python under the scope lock) plus a lock-order one: an FK's implicit `KEY SHARE` on a lower-ranked row, taken after a
   rank-4 or rank-5 acquisition, is a waiting acquisition LO-1 forbids and the tracer cannot see. B's demand ids are
   uuid5 values inside the `demands` document (`S/contracts/v3_story.py:68`), not rows.
2. **An FK only to a row the writer already holds or creates in the same transaction** — the repo convention
   `season_id REFERENCES seasons(id)`, and C's own: `cast_pick_votes.pick_id`, `cast_pick_items.parent_pick_id`,
   `voice_uploads.audition_vote_id`, `voice_uploads.catalogue_entry_id`, `voice_uploads.asset_id → assets(id)`.
3. **jsonb columns carry integers and strings only.** The integer guard walks `to_jsonb(NEW)` of the whole row, jsonb
   included: the Botnoi snapshot's `price` cell is the string `"1.0"`, so every CSV cell is stored as a JSON string.

**How a refusal is asserted [c1].** DDL cases assert SQLSTATE classes through raw psycopg — the file's own idiom
(`X/integration/persistence/test_migrations.py:259`: `psycopg.connect(dsn)`, then
`pytest.raises(psycopg.errors.CheckViolation)` inside `conn.transaction()`) — never a translated application error. A
fractional number is proved refused **inside each JSONB column** (the integer guard walks `to_jsonb(NEW)`, jsonb
included); for an integer-family column no fractional refusal is provable (a fractional numeric SQL value is coerced
before a row trigger sees it), so `X/integration/persistence/test_schema_catalog.py` proves the **type** from the
catalog. `cast_pick_items` and `cast_pick_votes` have no JSONB column.

**The populated database each migration must apply on** (C-T1 a; B5's recipe — `X/integration/persistence/test_migrations.py:2672`).
Every case starts from B5's seed — a V1 season with its Gate-1 approval, two episodes, a job and three V2 documents
written through the committed V2 example builders. The upgrade case of a new-table migration needs nothing more (its
DDL-guard case builds the FK parents it probes); the two that change an existing table add the rows whose constraints
move, so the proof touches what the migration touches:

| # | Applies on | What the upgrade case adds |
|---|---|---|
| C-1 (0085) | a populated V1+V2 database at **0084** | nothing — new tables only |
| C-2 (0086) | … at 0085 | nothing — a new table (its DDL-guard case builds a pick item for the `pick_id` FK) |
| C-4 (0087) | … at 0086 | nothing — a global table |
| C-5 (0088) | … at 0087 | nothing — a new table |
| C-6 (0089) | … at 0088 | nothing — a new table (its DDL-guard case builds a pick item, a vote and a catalogue row for the FKs) |
| C-7 (0090) | … at 0089, **with V1 lock, member and reference rows created through the real episode-one approval** (`X/unit/references/test_references_lock_hook.py:15`) | the V1 lock, its members and the reference rows — the rows whose NOT NULLs and CHECKs it relaxes; after it, the V1 readers answer the same `LockView` |
| C-8 (0091) | … at 0090, **with V1 `jobs` and `reservations` rows** | a job and a reservation on `production` — the rows whose CHECK it grows |

**Target-pinned [c1].** After each, read **at that number**: exactly that migration applied — the case calls
`migrate(dsn, target="<number>")` and asserts `["<number>"]`, never a bare `migrate(dsn)` (which, once a later package
has landed, would apply every later C1 file as well); `status` `APPLIED` through the target and `PENDING` after it; the
table set appropriate to that target — the tables created through this number present, the later C1 tables absent; every
pre-existing row byte-identical **over the pre-existing columns**; the earlier checksums unchanged; the V2 documents
re-validated with byte-identical hashes. The full-head assertions (a bare migrate to 0091, all `APPLIED`, the complete
`EXPECTED_TABLES`) belong to the fresh-head tests and to the consolidated 0084→0091 case (§10 a). The seven files create
**six** tables — 0090 and 0091 create none.

## 2. Records: the DDL of each migration

Column lists are binding; SQL text is the builder's. Types marked *hash* are `text … CHECK (~ '^[0-9a-f]{64}$')`.
"Append-only" = `BEFORE UPDATE OR DELETE … md_forbid_mutation()` (`M/0002_story_and_approvals.sql:267`). Every table
also takes the DO loop's TRUNCATE refusal and integer guard (§1). Every migration's tests are B5's recipe
(`X/integration/persistence/test_migrations.py:2672` populated upgrade, `:2796` direct-SQL guards), named in §10.

### 2.1 C-1 (0085) — `v3_cast_documents` and `cast_pick_items`

**Why two tables in C-1's file.** phase-C §2's table gives `C-1` one object, `cast_pick_items`, yet its prose and the
§13 C1 row need a second — `v3_cast_documents` — and **no symbolic migration creates it**. This note puts it in
C-1's file, ahead of `cast_pick_items`, so no eighth file appears (§14 OR-1; ruled otherwise, it moves whole).

**`v3_cast_documents`** — `M/0080_v3_story_documents.sql:18-55`'s DDL with the cast names and slugs:

| Column | Rule |
|---|---|
| `contract_type` | `text NOT NULL CHECK (IN ('forecast','wardrobe','voice','cast-lock'))` — the four slugs of phase-C §2's document table (§5.1) |
| `record_id`, `version` | `uuid NOT NULL`; `integer NOT NULL CHECK (version >= 1)` |
| `payload` | `jsonb NOT NULL`, object, with `schema_version` present, a string, and equal to `'3.0'` (B1-1's four-part CHECK, `M/0080_v3_story_documents.sql:24-27`) |
| `content_sha256` | *hash* |
| `planning_scope_id` | `uuid NOT NULL` — the season id or the extension id; **no FK** (rule 1) |
| `valid_from`, `valid_until` | `timestamptz NOT NULL`, nullable; `valid_until > valid_from` when set |
| `current`, `created_at` | `boolean NOT NULL DEFAULT true`; `timestamptz NOT NULL DEFAULT now()` |
| keys | `PRIMARY KEY (contract_type, record_id, version)`; `UNIQUE INDEX v3_cast_documents_one_current ON (contract_type, record_id) WHERE current` |

Guards: `v3_cast_documents_identity_immutable BEFORE UPDATE` freezes every column except `current`
(`md_immutable_columns`); `v3_cast_documents_no_delete BEFORE DELETE`; the DO loop. Only the `current` flip changes
a row (B1-1).

**`cast_pick_items`** (phase-C §2, `C-1`):

| Column | Type / rule |
|---|---|
| `id` | `uuid PRIMARY KEY` |
| `season_id` | `uuid NOT NULL REFERENCES seasons(id)` |
| `extension_id` | `uuid`, nullable — the extension whose demand produced the item; NULL = the season's initial scope (item 13 / PC-14). **No FK** (rule 1) |
| `demand_id` | `uuid NOT NULL` — B's `LogicalDemand.demand_id`. **No FK** (rule 1). The two library kinds have no B demand (phase-C §3's "—" row): each `MUSIC_LIB` / `SFX_LIB` item carries a deterministic **synthetic** demand id per `(season_id, pick_kind, recipe)`, reserved in the cast namespace [c10] — C2 derives it (§3.1) |
| `pick_kind` | `text NOT NULL CHECK` in the twelve §2 pick kinds (§3.1) |
| `item_key` | `text NOT NULL CHECK (length BETWEEN 1 AND 200)` — the logical key inside the demand; C2's derivation pins its values |
| `target_ref_kind` | `text`, nullable, `CHECK` in the §2.1 mapping's image — eight kinds (§3.2) |
| `target_ref_key` | `text`, nullable, `CHECK (length BETWEEN 1 AND 500)` — namespaced per §2.1 |
| `required` | `boolean NOT NULL` — one meaning: the item must be resolved before Approve (phase-C §3) |
| `selection_mode` | `text NOT NULL CHECK (selection_mode IN ('HUMAN_PICK','DERIVED'))` **and** tied to `pick_kind` by a second CHECK built from phase-C §3's class table (§3.3) |
| `parent_pick_id` | `uuid REFERENCES cast_pick_items(id)`, nullable — the dependency closure's only edge (C-3 is dropped: no edge table) |
| `created_at` | `timestamptz NOT NULL DEFAULT now()` |
| keys | `UNIQUE (season_id, demand_id, pick_kind, item_key)`; `CHECK ((target_ref_kind IS NULL) = (target_ref_key IS NULL))` |

**Append-only**, no `revision`/`updated_at`: "append-only rows are never rewritten" (phase-C §3 — not-required is
computed at read time, never a stored flag). The parent staleness stamp is **not** a column here (PC-3; its home is
§2.6 part d).

### 2.2 C-2 (0086) — `cast_pick_votes` (append-only)

| Column | Type / rule |
|---|---|
| `id` | `uuid PRIMARY KEY` |
| `pick_id` | `uuid NOT NULL REFERENCES cast_pick_items(id)` |
| `candidate_kind` | `text NOT NULL CHECK (candidate_kind IN ('REFERENCE_VERSION','CATALOG_ENTRY'))` — no `ASSET` kind in C (phase-C §2.1; CD8 reserves it for F) |
| `candidate_id` | `text NOT NULL` with a CHECK over three forms [c3] — **no FK** (polymorphic): canonical UUID text for `REFERENCE_VERSION`; for `CATALOG_ENTRY` canonical UUID text, or exactly `other:<this row's id>` |
| `note` | `text`, nullable — `"bulk acceptance"` for the derived policy (phase-C §4) |
| `human_session_id` | `uuid NOT NULL REFERENCES human_sessions(id)` — every vote is an operator's, the bulk acceptance included (phase-C §4, §11) |
| `created_at` | `timestamptz NOT NULL DEFAULT now()` |

**`candidate_id` is text, not uuid [c3].** phase-C §7 makes an "other" audition's candidate id the tagged audition
identity `other:<audition_vote_id>` (PC5-3) — no uuid column can store it. The CHECK admits canonical UUID text for the
two id-bearing forms and the exact tag `other:<this row's id>` for an "other" `CATALOG_ENTRY` (it can compare with the
row's own `id`); a tag naming another vote, and the tag under `REFERENCE_VERSION`, are refused. `CastPickVoteV3` (§5.6)
carries the same representation; `voice_uploads.catalogue_entry_id` stays a uuid (NULL for an "other" audition, §2.5).

These are phase-C §2's columns. **"The current selection = the latest vote" needs an order key the list does not
give**: under a frozen clock two votes on one pick share `created_at`. That is §14 OR-4 (recommendation: one per-pick
monotone `vote_seq`); C1 builds the spec's columns unless OR-4 is ruled first. **The critique's order key is not applied
[c3]** — it is OR-4's option (B), a design choice the spec leaves open.

### 2.3 C-4 (0087) — `botnoi_voice_catalog` (global; the one mutable C1 table)

| Column | Type / rule |
|---|---|
| `id` | `uuid PRIMARY KEY` |
| `source` | `text NOT NULL CHECK (source IN ('api_v1','api_v2','operator_csv'))` |
| `voice_name` | `text NOT NULL CHECK (length BETWEEN 1 AND 200)` |
| `speaker_id` | `text`, nullable (operator rows) |
| `gender`, `age_group` | `text NOT NULL CHECK (length BETWEEN 1 AND 40)` — no vocabulary CHECK: phase-C enumerates only `source` and `voice_kind`, and the snapshot's `Female`/`Male`, `Adult`/`Teens`/`Child` are the API's words (C6 reads them) |
| `accent`, `style_notes` | `text`, nullable |
| `has_v4` | `boolean`, nullable — NULL = unconfirmed |
| `voice_kind` | `text NOT NULL CHECK (voice_kind IN ('cast','api','community'))` |
| `last_verified` | `timestamptz NOT NULL` — both write paths stamp it (the pilot's load: 2026-11-11; the operator CSV carries the column) |
| `raw` | `jsonb NOT NULL CHECK (jsonb_typeof(raw) = 'object')` — rule 3: every CSV cell a JSON string (`price` is `"1.0"`) |
| `created_at`, `updated_at`, `revision` | the mutable-row convention (`revision >= 0`) |
| key | `UNIQUE NULLS NOT DISTINCT (source, voice_name, speaker_id)` |

Guards: DELETE and TRUNCATE refused ("never a delete", phase-C §7), the integer guard; UPDATE allowed only through
`update_with_revision`. `NULLS NOT DISTINCT` is PostgreSQL 15+ and is used here for the first time in `M/` — the DDL
test inserts two operator rows with a NULL speaker and one name and expects the unique refusal. **What the key refuses
[c2]:** two rows with the same `(source, voice_name, speaker_id)` — two `operator_csv` rows with one name and a NULL
speaker included. **What it accepts:** identical names and speaker IDs under distinct sources — an `api_v1` row and an
`operator_csv` row sharing both, which is the accepted catalogue merge (phase-C §7, C-T9: "two sources merge without
deleting operator rows"). The DDL case asserts the operator row remains intact after the API row is inserted.

### 2.4 C-5 (0088) — `provenance_records` (append-only; phase-C §2 `C-5`, §9)

| Column | Type / rule |
|---|---|
| `id` | `uuid PRIMARY KEY` |
| `subject_kind` | `text NOT NULL CHECK (subject_kind IN ('ASSET','METHOD','DETECTOR_WEIGHTS','FONT','VOICE','SFX_ROUTE','MUSIC_JOB'))` |
| `subject_ref` | `text NOT NULL CHECK (length BETWEEN 1 AND 500)` |
| `basis`, `basis_version` | `text NOT NULL` under a closed CHECK; `integer NOT NULL CHECK (basis_version >= 1)` — the vocabulary is §14 OR-5 |
| `entitlement` | `jsonb NOT NULL CHECK (jsonb_typeof(entitlement) = 'object')` — the generation-time entitlement snapshot (§14 OR-5) |
| `model_provider` | `text`, nullable |
| `prompt_hash`, `license_hash` | *hash*, nullable |
| `seed` | `bigint`, nullable, `CHECK (seed >= 0)` |
| `evidence` | `jsonb NOT NULL DEFAULT '[]' CHECK (jsonb_typeof(evidence) = 'array')` — `rights_registry.evidence`'s shape (`M/0006_registries.sql:46`) |
| `created_at` | `timestamptz NOT NULL DEFAULT now()` |
| key | `UNIQUE (subject_kind, subject_ref, basis_version)` |

Every field but the identity is nullable at the DDL: which fields a subject kind must carry is the completeness rule
of CAST LOCK (phase-C §9, C-T12's provenance half) — **C9's**, on the typed contract (§5.5), never a second CHECK.

### 2.5 C-6 (0089) — `voice_uploads` (phase-C §2 `C-6`, §7)

| Column | Type / rule | Frozen? |
|---|---|---|
| `id` | `uuid PRIMARY KEY` | — |
| `season_id` | `uuid NOT NULL REFERENCES seasons(id)` | yes |
| `character_demand_id` | `uuid NOT NULL` — B's character demand id. **No FK** (rule 1) | yes |
| `slot` | `text NOT NULL CHECK (slot IN ('neutral'))` | yes |
| `state` | `text NOT NULL CHECK (state IN ('QUARANTINED','REJECTED','NORMALISED','REGISTERED','SUPERSEDED'))` | no |
| `idempotency_key` | `text NOT NULL UNIQUE` | yes |
| `expected_content_revision` | `integer NOT NULL CHECK (expected_content_revision >= 0)` | yes |
| `object_key` | `text NOT NULL` — the quarantine object-store key | yes |
| `source_sha256` | *hash*, `NOT NULL` | yes |
| `normalised_sha256` | *hash*, nullable | no |
| `rejection_reason` | `text`, nullable | no |
| `checks`, `attestations` | `jsonb NOT NULL DEFAULT '{}' CHECK (jsonb_typeof(…) = 'object')` — machine checks and operator attestations in **separate** columns (phase-C §7) | no |
| `asset_id` | `uuid REFERENCES assets(id)`, nullable | no |
| `audition_vote_id` | `uuid NOT NULL REFERENCES cast_pick_votes(id)` — the immutable audition binding (PC-4) | **yes** |
| `catalogue_entry_id` | `uuid REFERENCES botnoi_voice_catalog(id)`, nullable — NULL for an "other" audition (PC5-3) | **yes** |
| `created_at`, `updated_at`, `revision` | the mutable-row convention | `created_at` yes |

Guards: DELETE and TRUNCATE refused (QUARANTINED rows survive a restart; registration only appends versions —
phase-C §7), the integer guard, and `voice_uploads_binding_immutable BEFORE UPDATE` over every "yes" column — the
audition binding can never be re-pointed (PC-4). `audition_vote_id` is NOT NULL: every upload binds to the current
audition vote at upload (phase-C §7, §11).

### 2.6 C-7 (0090) — the relaxation and the version-aware guards (phase-C §2 `C-7`, §1 item 8; CD2)

Four parts, one file. The discriminator is `seasons.workflow_version` (A1 0028: `v1`/`v3`, immutable —
`M/0028_v3_workflow_version.sql:8-12`); no `schema_version` column is involved.

**(a) The relaxation.** `ALTER TABLE identity_locks ALTER COLUMN source_episode_id DROP NOT NULL` and the same for
`release_package_hash` (the NOT NULLs of `M/0002_story_and_approvals.sql:258` and `:261`).

**(b) The CHECK growth.** `reference_versions.ref_kind` and `identity_lock_assets.asset_kind` drop their inline
CHECKs (`M/0002_story_and_approvals.sql:158`, `:275`) and regain one each over **nine** kinds — the five V1 kinds plus
`PROP`, `EXTRAS_LOOK`, `MUSIC_LIB`, `SFX_LIB`. "The extended set" is a superset of the five: `STYLE` stays admitted
and C never writes it (phase-C §2.1). The inline CHECKs have PostgreSQL's default names
(`reference_versions_ref_kind_check`, `identity_lock_assets_asset_kind_check`); the DDL test reads them from
`pg_constraint` at the base before the migration relies on the names. **`STYLE` at the SQL boundary [c11]:** the typed
builder cannot produce it (§7.2), so P6 alone proves the compatibility value — by direct SQL a `STYLE` reference row
and a `STYLE` member row on a `v3` season are accepted, as is each of the nine kinds on both tables (§10 c).

**(c) The version-aware guards.** Three `BEFORE INSERT OR UPDATE … FOR EACH ROW` triggers in the repo's trigger idiom
for a cross-row rule (`approval_events_human_session`, `M/0002_story_and_approvals.sql:215-231`: a `BEFORE INSERT`
row trigger that looks other rows up). Each raises with `ERRCODE = 'check_violation'` — the code `md_forbid_mutation`
and the integer guard use, so a refused row surfaces as the same `CheckViolation` a CHECK gives — and none is
deferrable, so a violating row never exists inside a transaction:

| Trigger | Table | When the row's season is `v1` | When it is `v3` |
|---|---|---|---|
| `reference_versions_v1_kind_guard` | `reference_versions` (by `season_id`) | `ref_kind` in the five kinds **and** both part-(d) columns NULL | — |
| `identity_locks_v1_shape_guard` | `identity_locks` (by `season_id`) | `source_episode_id` and `release_package_hash` both NOT NULL | `body` carries a `cast_lock` object with `record_id`, `version` and `content_sha256` (the `CastLockV3` document ref) |
| `identity_lock_assets_v1_kind_guard` | `identity_lock_assets` (through `identity_locks.season_id`, **and the referenced row's through `reference_versions.season_id`** [c4]) | `asset_kind` in the five kinds | `asset_kind` in the nine kinds; in **both** arms the lock's season and the referenced version's season resolve to the **same** workflow version — a mixed-workflow pair is refused [c4] |

The V1 arm of each restores **exactly** the constraint part (a) or (b) relaxed — nothing more is required of a V1
row, so V1 writes are as strict and as permissive as before. A season that does not resolve raises nothing here: the
FK refuses the row. The three tables never change their guarded value after INSERT (`identity_locks` and
`identity_lock_assets` are append-only, `M/0002_story_and_approvals.sql:267`, `:278`; `ref_kind` is immutable,
`:175`), so the UPDATE arm is unreachable and exists for completeness. **The one addition [c4]:** the member trigger
reads the referenced version's season as well as the lock's and refuses a **mixed-workflow pair** — a V1 lock over a
V3 season's reference, or the reverse — with the same `check_violation`; by direct SQL too, where no V1 writer's
same-season check stands between. No legitimate V1 row is affected: every V1 membership's reference belongs to the
lock's own `v1` season.

**(d) The per-candidate record's physical home** (phase-C §4: "a per-candidate record (the C1 note pins its physical
home)"). Two nullable columns on `reference_versions`, in the one migration that already alters that table:

| Column | Type / rule |
|---|---|
| `cast_parent_reference_version_id` | `uuid`, nullable — the parent's `reference_versions.id` the candidate was generated against; **no FK** (rule 1's lock reason: C3's collector inserts a candidate after its rank-5 job lock, and a self-FK's `KEY SHARE` on a rank-4 tail row could wait there) |
| `cast_invalidation_generation` | `integer`, nullable, `CHECK (>= 0)` — the parent pick's invalidation generation at the candidate's creation |

`reference_versions_cast_binding_immutable BEFORE UPDATE` freezes both (`md_immutable_columns`). They are written once,
at the candidate's INSERT, by whoever inserts it (C3's collector), and read by C4's freshness rule and C9's lock;
C1 only provides them and the typed builder that sets them (§7.2). The V1 arm of (c) keeps them NULL on every V1 row.
Rejected homes: a new table (a migration C1 does not own), `provenance_records.evidence` (lineage of an asset, not
of a pick), a fifth document slug (phase-C §2 lists exactly four).

### 2.7 C-8 (0091) — the queue lanes (phase-C §2 `C-8`; CD1)

`jobs.queue` (`M/0001_foundation.sql:77`) and `reservations.queue` (`M/0003_budget_and_compute.sql:71`) — the only two
`queue` CHECKs in `M/` — each regain their CHECK over six lanes: `production`, `publication`, `community`, `image`,
`voice_intake`, `media`. `charges` has no `queue` column. Default constraint names `jobs_queue_check` and
`reservations_queue_check`, read from `pg_constraint` first as in (b).

**C1 grows the SQL CHECKs and nothing else of the lanes.** The Python vocabulary `QueueName`
(`S/contracts/enums.py:275`), `_OWNED_CATEGORIES` (`S/budget/policy.py:35`) and the worker set are C3's (CD1: "worker
set + `budget/policy.py` ownership land in C3"), and growing `QueueName` is not free: it is embedded in two
published V1 schemas, `schemas/v1/JobStatusView.schema.json` and `schemas/v1/BudgetReservationRequest.schema.json`,
so C3 grows it under A1's N1R-2 pin (`_V1_ENUM_PINS`, `S/contracts/build.py:47`). C1 pins `QueueName` at three
members (C3's flip). **"Rights/provenance CHECK plumbing"** (the `C-8` row's words) needs no DDL at C1: every rights
subject C names is already inside `rights_registry.subject_kind`'s CHECK (`VOICE`, `MODEL`, `MODEL_OUTPUT`, `MUSIC`,
`FONT`, `REFERENCE`, `STOCK` — `M/0006_registries.sql:39`), and the provenance CHECKs are C-5's own columns (§14 OR-6).

## 3. The §2.1 mapping (phase-C §2.1, binding) as a builder's table

phase-C §2.1's table, unchanged, with the one derived column the builders need (the `ref_key` prefix — the text before
the first colon). Every row has `ref_kind = asset_kind`.

### 3.1 The `pick_kind` vocabulary (phase-C §2) and its two classes (phase-C §3)

| Class (`selection_mode`) | Pick kinds |
|---|---|
| `HUMAN_PICK` — resolved by a latest vote | `FACE`, `OUTFIT`, `APPEARANCE_STATE`, `PROP`, `LOCATION_MASTER`, `EXTRAS_LOOK`, `VOICE_NEUTRAL` |
| `DERIVED` — accepted at the CAST review or re-rolled | `SHEET_VIEW`, `EXPRESSION`, `LOCATION_COVERAGE`, `MUSIC_LIB`, `SFX_LIB` |

Twelve kinds, the explicit allowlist **every C reader selects by** — never "all rows of the scope" (phase-C §2.2 CD8 /
OC-7: F's `THUMBNAIL` must enter neither CAST LOCK membership nor a forecast). `THUMBNAIL` is F's, and
`cast_pick_votes.candidate_kind` is `REFERENCE_VERSION | CATALOG_ENTRY` only in C (F adds `ASSET`).

**The library items' identity [c10].** `MUSIC_LIB` and `SFX_LIB` have no B demand (phase-C §3 lists them under "—"),
yet `demand_id` stays NOT NULL — the key `UNIQUE (season_id, demand_id, pick_kind, item_key)` (§2.1) must still
deduplicate them. C2 therefore reserves each one a **deterministic synthetic demand id** per
`(season_id, pick_kind, recipe)`, derived in the cast namespace (`CAST_V3_NS`); the exact derivation is C2's to
pin, under that shape. The current-demand-list removal rule (phase-C §3: an item whose `demand_id` is absent from the
current demand-list version is not-required by derivation) applies to **B-derived items only** — a library item is never
dropped from resolution by a join that cannot find its demand. C2 derives the two libraries, their inclusion and their
recipes; C1 roundtrips the identity (§10).

### 3.2 pick_kind → ref_kind / asset_kind / ref_key

| `pick_kind` | Class | `ref_kind` = `asset_kind` | `ref_key` | Prefix | New kind? |
|---|---|---|---|---|---|
| `FACE` | HUMAN_PICK | `FACE` | `face:<character_key>` | `face` | V1 kind |
| `SHEET_VIEW` | DERIVED | `FACE` | `sheet:<character_key>:<view>` | `sheet` | V1 kind |
| `EXPRESSION` | DERIVED | `FACE` | `expr:<character_key>:<expression>` | `expr` | V1 kind |
| `OUTFIT` | HUMAN_PICK | `WARDROBE` | `outfit:<character_key>:<outfit_key>` | `outfit` | V1 kind |
| `APPEARANCE_STATE` | HUMAN_PICK | `WARDROBE` | `state:<character_key>:<state_key>` | `state` | V1 kind |
| `PROP` | HUMAN_PICK | `PROP` | `prop:<prop_key>:<state_key>` | `prop` | **new** |
| `LOCATION_MASTER` | HUMAN_PICK | `LOCATION` | `loc:<location_demand_id>:<light_state>` | `loc` | V1 kind |
| `LOCATION_COVERAGE` | DERIVED | `LOCATION` | `loc-cov:<location_demand_id>:<light_state>:<view>` | `loc-cov` | V1 kind |
| `EXTRAS_LOOK` | HUMAN_PICK | `EXTRAS_LOOK` | `extras:<role_key>` | `extras` | **new** |
| `VOICE_NEUTRAL` | HUMAN_PICK | `VOICE` | `voice:<character_key>:neutral` | `voice` | V1 kind |
| `MUSIC_LIB` | DERIVED | `MUSIC_LIB` | `music:<season_id>:<recipe>` | `music` | **new** |
| `SFX_LIB` | DERIVED | `SFX_LIB` | `sfx:<season_id>:<recipe>` | `sfx` | **new** |

The prefixes are load-bearing (phase-C §2.1): a character's `FACE` and its sheet views share `ref_kind FACE` and are
kept apart only by `face:` versus `sheet:`. **`STYLE` is V1-only: in no row, never written by C.** The mapping's image
is therefore eight kinds — the `CHECK` on `cast_pick_items.target_ref_kind` (§2.1) — while `CastRefKindV3` (§5.3) has
nine.

### 3.3 What C1 writes for it (`S/contracts/v3_cast.py`, §5)

One vocabulary serves the DDL CHECKs, the uuid5 derivations and every later reader — B1 §2.1's rule:

- `CastPickKind` — the twelve kinds, in the table's order; `CAST_PICK_KINDS` — the explicit allowlist tuple.
- `CastPickSelectionMode` (`HUMAN_PICK`, `DERIVED`) and `CAST_PICK_SELECTION_MODE: Mapping[CastPickKind,
  CastPickSelectionMode]` — §3.1; the DDL's second CHECK on `cast_pick_items` is its SQL twin.
- `CastRefKindV3` — nine members (the five V1 kinds and the four new ones).
- `CastPickRefRule` and `CAST_PICK_REF_MAPPING: Mapping[CastPickKind, CastPickRefRule]` — §3.2 as data:
  `pick_kind`, `ref_kind`, `asset_kind`, `prefix`, `key_parts`; `CAST_TARGET_REF_KINDS` — its eight-kind image.
- `cast_ref_key(pick_kind, *parts) -> str` — builds a namespaced key, refusing a wrong arity by name — and a part
  that is empty or contains a colon, by name [c13]: prefix and parts are joined with `:`, so a colon inside a part
  would let two tuples of one kind serialize to one key.
- `CastCandidateKind` — `REFERENCE_VERSION`, `CATALOG_ENTRY`.

**Proved by test** (§10 — P8, P10, P11 and P14) [c13]: **all twelve rows of phase-C §2.1 against an independent expected
table** — an expected pick kind, reference kind, asset kind, ordered part list and **one exact rendered key per row**,
written out in the test and never read from the mapping (cardinality, prefix distinctness and vocabulary checks alone
would pass with two rows swapped); every key part non-empty and colon-free, with an ambiguous split refused by name
(`('a:b', 'c')` versus `('a', 'b:c')`); no key of one kind equal to a key of another; `ref_kind = asset_kind` in every
rule; the image exactly the eight kinds; `STYLE` admitted by `CastRefKindV3` and produced by no rule; the `FACE`,
`SHEET_VIEW` and `EXPRESSION` keys of one character in **separate candidate sets** — three distinct `(ref_kind, ref_key)`
pairs under one `ref_kind FACE`, through the typed builder, with the expected keys; every DDL CHECK vocabulary equals
its constant, read back from `pg_get_constraintdef`.

## 4. The §2.2 crossing register (CD1–CD10) as a builder's table

phase-C §2.2's rows, each checked against **the enforced vocabulary as it stands at `644c96f`**. "C1 delivers" is
what this note builds; the rest names the package that does. One test case per row (`X/integration/v3/
test_c1_crossing_register.py`, §10 P14) pins each "as it stands" fact, so the package that changes it flips a pin
deliberately.

### 4.1 The register

| # | Delta | Contract touched — enforced vocabulary at the base | C1 delivers | The rest |
|---|---|---|---|---|
| **CD1** | Queue lanes `image`, `voice_intake`, `media` | `jobs.queue` (`M/0001_foundation.sql:77`) and `reservations.queue` (`M/0003_budget_and_compute.sql:71`): three lanes. Python `QueueName`: three (`S/contracts/enums.py:275`); `_OWNED_CATEGORIES` keyed by them (`S/budget/policy.py:35`) | C-8 grows the two CHECKs to six lanes (§2.7); pins `QueueName` at three | **C3**: `QueueName`, `_OWNED_CATEGORIES`, the worker set, and A1's N1R-2 pin for the two V1 schemas that embed `QueueName` |
| **CD2** | `identity_locks` relaxation; `ref_kind`/`asset_kind` growth; **the typed contracts that read and write them** | `M/0002_story_and_approvals.sql:158`, `:258`, `:261`, `:275`; `RefKind = IdentityAssetKind`, five kinds (`S/references/models.py:27`, `S/contracts/enums.py:345`); `IdentityLock` requires both fields (`S/contracts/season.py:488`, `:493`, `:496`) and so does `LockView` (`S/references/models.py:119`, `:122`, `:125`); the member-kind casts (`S/references/service.py:230`, `:403`, `:1288`; `S/references/identity_lock.py:193`) | C-7 (§2.6); `CastRefKindV3`, `CastLockBodyV3`, `CastLockViewV3` (§5.3–§5.4); the workflow-aware readers/builders (§7). **No V1 file is edited and no V1 guard moves** (§4.2) | **C9**: the lock transaction and `cast_binding`, on C1's typed rows |
| **CD3** | `RevisionTargetKind` grows `PICK = "pick"` | `S/contracts/v3.py:31` — eleven values, no `pick`; targets are Python-validated jsonb, never a SQL CHECK | **Nothing** — `pick` is pinned absent | **OR-2** (§14): C9 by default — a contract-code delta, no SQL DDL |
| **CD4** | `DeferReason` grows `PROVIDER_LOCK_BUSY` | `M/0027_a0_llm_gateway.sql:37` (the CHECK), `S/contracts/enums.py:140` (the enum); the wait view's CASE and IN filter (`M/0031_v3_job_workscope.sql:106-112`, `:116-117`) list eight reasons | **Nothing** — pinned absent | **OR-2** (§14): C3 by default — a migration in C3's range |
| **CD5** | B's `CharacterProfile` gains `visual_lock.sheet_views` | B as shipped carries `visual_lock: LongText` (`S/contracts/v3_story.py:443`, on `CharacterProfileFields`; `CharacterProfile` at `:462`) — no `sheet_views` field | **Nothing** — pinned: still text | **C2**: the deterministic fallback (phase-C §3) makes it buildable either way; the B delta is the B owner's |
| **CD6** | `cast_v3.botnoi_refresh` — **deferred after the pilot** (OC-C4) | A1 0031's **two** work-scope CHECKs (`M/0031_v3_job_workscope.sql:17`, `:18`: `(track IS NULL) = (logical_work_id IS NULL)`; `replaces_job_id` requires a track); `JOB_SPECS_BY_TYPE` (`S/contracts/jobs.py:311`) | **The deferred note, as two pins [c5]:** both 0031 CHECKs are in force (read back from `pg_get_constraintdef`); and **no `cast_v3.*` job type exists at C1** — `botnoi_refresh` absent from `JOB_SPECS_BY_TYPE`, so the pilot has no untracked C job (phase-C §10) | **C6**: the one-time CSV load — the captured snapshot through the operator-CSV import path, with its original `source` (`api_v1`/`api_v2`) and verification date (`last_verified = 2026-11-11`, OC-C4). The live refresh and its global-maintenance exception: a post-pilot **card** |
| **CD7** | B's STORY LOCK APPROVE callback enqueues `cast_v3.enter_casting` | **Built by B5** (OR-1 A, `a0c8934`): `CD7_JOB_TYPE = "cast_v3.enter_casting"` (`S/story_v3/story_lock.py:96`); `_enqueue_casting` (`:578`) enqueues **only while `JOB_SPECS_BY_TYPE` has the type** (`:597-601`); the payload is `{season_id, track: "planning", expected_content_revision}` validated against **the registered spec's `input_model`** (`:610-616`); `semantic_key = enter-casting:<season_id>:<revision>`, `logical_work_id = enter-casting:<season_id>`, `causation_id` = the approval event, `lock_approval=` (`:617-628`). **The shipped callback uses the initial season scope** (`season_id = command.season_id`, `:608`; the fence is the post-Approve revision, `:609`): its work id and semantic key carry the **season** id, and the extension branch (`enter-casting:<extension>`, phase-C §1 items 2 and 13) awaits **B7** [c5] | **C's side, checked [c5] — the callback as shipped, exercised:** P14's case registers the type with B5's own offline stub (`register_casting_stub`, `X/integration/v3/b5_support.py:1241`), approves a lockable scope through the real handler and asserts **one** enqueue on `production`, written **after** the `v3_episode_story_bindings` write; `logical_work_id = enter-casting:<season_id>`; the payload's `expected_content_revision` equal to the **post-Approve fence** (the activation's revision + 1, which is the track's `content_revision` after the decision). Unregistered, the Approve enqueues nothing — B5's own absence pins (`X/integration/v3/test_v3_story_lock_decisions.py:408`, `:1263`) | **C4**: registers the type for production (queue `production`, that input model) and builds the handler — **its registration flips B5's absence pins**. **B7**: the extension-scope enqueue |
| **CD8** | F's FD1 extends `pick_kind` (`THUMBNAIL`) and `candidate_kind` (`ASSET`) | **Three F-extension points [c5], each a plain named CHECK F's migration can drop and re-add** (no trigger pins the vocabulary): the `cast_pick_items.pick_kind` CHECK (§2.1), the `cast_pick_items` CHECK that ties `selection_mode` to `pick_kind` (§3.3), and the `cast_pick_votes.candidate_kind` CHECK (§2.2) | **Pinned [c5]:** `THUMBNAIL` and `ASSET` absent from the CHECKs (read from `pg_get_constraintdef`); `CAST_PICK_KINDS` exactly twelve; **every C reader selects by `CAST_PICK_KINDS`** — a source scan finds no pick-kind or candidate-kind literal under `S/cast_v3/` outside the definitions, and `CAST_PICK_SELECTION_MODE` and `CAST_PICK_REF_MAPPING` are keyed by exactly `CAST_PICK_KINDS` | **F**: its migration (F-3) drops and re-adds the three CHECKs; F's readers add `THUMBNAIL` to their own allowlist — C's twelve never grow |
| **CD9** | A4's episode-count amendment apply transaction calls the adoption helper — an episode created inside an already `CAST_LOCKED` scope adopts at insert (OC-8) | **The seam [c5]: A4's amendment apply transaction — `V3AmendmentService._apply`** (`S/core/v3_amendments.py:677`). It names no adoption helper today (`attach_identity_lock` has no production caller anywhere under `S/`: `S/references/service.py:289`, its own transaction `:291`, V1-guarded `:295`). `TrackService.create_extension` answering `NotAvailable` (`S/core/v3_tracks.py:1906`) is **B7's** extension seam, not this row's | **Nothing built — two pins [c5]:** `_apply` names no adoption helper (the call is A4's to add); the public V1 wrapper keeps its shape (present, its own transaction, V1-guarded). **C9's helper contract, recorded:** it takes the **creator's `tx`**, runs **before the episode-creation transaction commits**, under the §10.1 lock order, and resolves the applicable **effectively approved** lock of that scope (phase-C §1 item 9; OC-C3 keep-B) | **C9**: the transaction-owned helper. **A4's owner**: the call in `_apply` |
| **CD10** | The GD5 provisional-price exception | phase A/A2's "unknown price = refused" admission rule — **as enforced offline [c5]:** `S/budget/policy.py:97-141` raises `UnknownPrice` before any budget check (`X/integration/v3/test_budget_hierarchy.py:1270-1273` is its integration case) | **Nothing built — one pin [c5]:** the existing offline refusal is exercised: an unpriced reservation request is refused with `UnknownPrice` and nothing reaches the ledger. **C3's exception, recorded:** the operator's provisional rate-card quote stands in as `image_price` for **the pilot season's initial-batch `cast_v3.generate` jobs only**; bounded by the pilot season's `SEASON_SETUP` account (A2's hard stop); never valid for a re-roll, generate-next or later episodes (O-C4 BLOCKED); it **expires when the first O-C7 fairness batch's measured receipts replace the quote** and the forecast recomputes (phase-C §2.2 CD10, §3; C-T14b) | **C3** |

**Standing rule (C-B1 for C).** Every identifier C1 itself introduces that crosses an enforced contract is in §3
(the twelve `pick_kind`s, the two classes, the nine kinds, the four document slugs of §5.1, the three catalogue
sources, the five upload states): C2–C11 cross **these** vocabularies the way C crosses A's and B's — a change is a
new register row, never a silent edit.

### 4.2 The V1/V2 readers and writers — every path that could change behaviour

phase-C §2.2 CD2 names the typed contracts; PC-2 asks that no V1/V2 reader or builder change behaviour. Inventory at
`644c96f` (every statement on `reference_versions`, `identity_locks` and `identity_lock_assets` in `S/`):

| Path | Touches | V1 guard today | C1's handling |
|---|---|---|---|
| `IdentityLocks.create_lock` (called at `S/references/identity_lock.py:65`) | the **only** V1 writer of `identity_locks` and `identity_lock_assets` (`:204-233`); writes both NOT NULL columns (`:210`, `:213`); casts `IdentityAssetKind(member["ref_kind"])` (`:193`) | `:122` | not edited; its rows satisfy the V1 trigger arm exactly as they satisfied the NOT NULLs and CHECKs |
| `S/references/identity_lock.py`: `IdentityLocks.current_lock_row`, `.members`, `.broken_member_keys`, `.reviewed_members_of`, `.mark_reviewed` (`:297`, `:318`, `:327`, `:333`, `:345`) | lock and member reads; one UPDATE | `:303`, `:354`; the two plain row readers are reached only through guarded entries | not edited |
| `ReferencesService`: `current_lock` (`S/references/service.py:213`), `cast_package_assets` (`:269`), `attach_identity_lock` (`:289`), `render_request_bindings` (`:315`), `_ref_keys_of_assets` (`:395`) | lock reads; the casts at `:230` and `:403` | `:218`, `:281`, `:295`, `:327` | `render_request_bindings` **edited at one lookup [c4]** — the lock it follows from `episode["identity_lock_id"]` (`:331`–`:363`); the rest not edited; C1's typed readers sit **beside** them (§7) |
| `S/references/service.py`: `_claim` (`:419`), `_register` (`:865`), `_insert_reference` (`:906`), `_insert_voice` (`:943`), `_anchor_view` (`:1286`), `_execute_change` (`:1507`; its own transaction `:1516`, its K4 prelock `:1536-1537`) | the V1 reference lifecycle; the cast at `:1288` | `:445`; `_execute_change` through `_change_claim` (`:1455`) | `_claim` **edited at one lookup [c4]** (`:453`–`:466`: the lock it follows from the episode pointer); the rest not edited |
| `S/references/anchors.py`: `next_version` (`:199`), `by_cache_key` (`:208`), `live_version` (`:216`), `locked_member` (`:224`), `insert_reference_version` (`:232`), `insert_voice_row` (`:272`), `dependents_of` (`:308`) | the **only** V1/V2 INSERT into `reference_versions` (`:232`); typed by `RefKind` | reached through the guarded service entries and B1's guarded V2 repository entries (B1 §4) | not edited |
| `V2ReferenceRepository` (`S/references/v2_planning.py:175`; `prepare_demands :240`, `persist_generated :300`, `persist_document :374`) | V2 planning writes | B1's module guards (B1 §4) | not edited |
| `S/pipeline/runner.py:343`, `:647` | V1 pilot reads — by season, never by a bare lock ID | V1 pipelines | not edited |
| `S/qa/comparison.py`: `ComparisonService.compare` (`:643`), `_intent` (`:573`) | a lock read and the member read that follows a **caller-supplied** `identity_lock_id` (`:610-616`, `:626`) | the episode (`:655`) — **not the lock** | **edited at one lookup [c4]** — a V1 workflow check on the lock's own season |

**The audit [c4]: the owning workflow of each lock and reference followed by ID.** (a)–(d) below hold for every entry
that reaches its lock or its reference **through a guarded episode**. They do **not** hold for an ID supplied on its own:
the V1 episode guard says the *episode* is `v1`; it says nothing about a lock the caller names by ID. Three V1 lookups
follow a bare ID, and once C1 can create a V3 lock each could consume one:

1. `ComparisonService.compare` (`S/qa/comparison.py:643`) guards the episode (`:655`), then `_intent` (`:573`) accepts
   **any** `identity_lock_id` — an existence read (`:610-616`) — and passes it to `IdentityLocks.members` (`:626`), which
   is unguarded.
2. the render gate (`render_request_bindings`, `S/references/service.py:315`): guarded at `:327`, it takes
   `lock_id = episode["identity_lock_id"]` (`:331`) and follows it — the lock row at `:348`, then
   `IdentityLocks.broken_member_keys` (`:354`) and `.members` (`:363`) — with no check of the lock's own season.
3. the reference claim (`_claim`, `:419`): guarded at `:445`, it takes `identity_lock_id = episode["identity_lock_id"]`
   (`:453`) and reads the lock's version (`:462-463`) with no check of the lock's own season.

A V3 lock met on any of the three would feed a `PROP` or `MUSIC_LIB` member into a `RefKind(...)` cast — an untyped
`ValueError` where a refusal by name belongs — or be read as V1 authority. Below them, the membership FK
(`M/0002_story_and_approvals.sql:272`) would let a V1 membership point at a V3 season's reference, and the member trigger
of v0.1 checked the lock's workflow alone.

**C1's handling [c4] — three targeted edits, nothing else.** Each lookup gains **one V1 workflow check on the lock it
follows**: the lock's `season_id` is read with the lock and
`require_workflow(tx, season_id=<that season>, expected="v1")` runs before any member or version is used — a V3 lock
raises `WorkflowMismatch` by name (`S/core/workflow.py:20-23`). In 0090 the member trigger reads the referenced
version's season as well as the lock's and refuses a mixed-workflow pair (§2.6 c). The three edits are listed in the
brief's source allowlist; the V1/V2 **contract** pin and the generated-artifact pin are untouched, and the two edited
modules stay byte-identical everywhere outside the lookups (§8.1 row 5). The existing V1 success results and the existing
missing-lock results (`NotFound("identity lock not found")` in the comparison,
`Conflict("episode names an identity lock that no longer exists")` in the render gate,
`Conflict("episode names a missing identity lock")` in the claim) are **unchanged** and their tests run unedited.

**Why no V1 row behaves differently — (a)–(d):** (a) C1 edits no file in this table **except the three listed lookups**,
and those only to refuse a lock of the other workflow by name — the byte-identity oracle covers the rest (§8); (b) the V1
typed contracts are untouched, so no V1 writer can produce a sixth kind or an empty source/package — nothing a V1 path
writes is refused that was accepted before, and nothing is accepted that was refused before (the V1 trigger arm restores
exactly the relaxed constraints); (c) every V1 entry is episode-guarded, so a V3 row reached **through a guarded
episode** — a `PROP` reference, a lock with NULL source/package — never reaches a `RefKind(...)` cast, and since [c4]
the three lookups that follow a bare ID are lock-guarded too; (d) the DDL guards back (b) for any writer that bypasses
the typed layer, and the member trigger's same-workflow rule back (c) at the membership. C1 adds the version-tagged
reader D and F will call (§7.3) and moves no consumer to it: **no V1 path reads a V3 lock after C1** — the oracle of
§10 (f), proved with V1 and V3 lock IDs on all three lookups.

## 5. Contracts: the `v3_cast` family (`S/contracts/v3_cast.py`, new)

### 5.1 The namespace, the slugs, the envelope

- **A generation family of its own** — `schemas/v3_cast/`, `examples/v3_cast/`, its own `manifest.json`. Without a
  classifier entry a `contracts.v3_cast` model would silently generate — and validate — as V1 (B1-2; the classifier
  is `S/contracts/build.py:66-75`).
- **`CAST_V3_NS = uuid5(NAMESPACE_URL, "https://microdrama.invalid/cast/v3")`** — the codebase's convention
  (`STORY_V3_NS`, `S/contracts/v3_story.py:43`); disjoint from the V2 and story namespaces.
- **`CAST_V3_SLUGS = ("forecast", "wardrobe", "voice", "cast-lock")`** — phase-C §2's document table; one list serves
  the DDL CHECK (§2.1), the uuid5 derivations and the store's registry.
- **`v3_cast_record_id(slug, planning_scope_id, *key)`** = `uuid5(CAST_V3_NS, "<slug>:<scope>[:<key>]")` — the twin of
  `v3_story_record_id` (`S/contracts/v3_story.py:61`). The scope is the season id or the extension id (item 13 / PC-14).

| slug | key | `record_id` name | Model |
|---|---|---|---|
| `forecast` | — | `forecast:<scope>` | `CastForecastV3` |
| `wardrobe` | — | `wardrobe:<scope>` | `CastWardrobePlanV3` |
| `voice` | `<character_key>` | `voice:<scope>:<character_key>` | `VoiceCastingV3` |
| `cast-lock` | `<content_revision>` | `cast-lock:<scope>:<content_revision>` | `CastLockV3` |

- **The envelope is B1's, imported — never copied:** `class V3CastRecord(V3StoryRecord)` (`S/contracts/v3_story.py:141`;
  its seal `:176`, its hash rule `:168`, `verify_v3_record_hash :187`). One abstract member is added,
  `cast_identity_key(self) -> tuple[str, ...]` — the key parts after the scope, which is how the store recomputes a
  record's id (§6, rule 4). A cast record is refused by B1's store (not in `STORY_V3_RECORD_MODELS`, `:960`) and a
  story record by C's — fail-closed both ways.

**The record-content rule.** phase-C §2 gives each document one line of content. The field lists in §5.2 are C1's
v0.1 reading of that line and of the section that describes it. **The owning package's note** (C2, C5, C6, C9 — each
"with the diff") **may regroup or extend a document's nested entries before the first document of that type is stored
anywhere but tests**, regenerating only its own `schemas/v3_cast` files; a top-level field is renamed or dropped only
by ruling. The seal hashes the whole record (`S/contracts/v3_story.py:168`), so a field added after documents exist
would fail their re-verification on read — hence the "before".

### 5.2 The four document records (v0.1 field lists)

`RecordRef` is B1's, imported (`S/contracts/v3_story.py:193`). `CastReferenceRefV3` — a picked version:
`reference_version_id`, `version`, `asset_id`, `content_sha256`.

**`CastForecastV3`** (phase-C §3; versions = recomputes):

| field | type | carries |
|---|---|---|
| `demand_list` | `RecordRef` | the `SeasonDemandListV3` triple the projection reads |
| `inputs_sha256` | `Sha256Hex` | the inputs hash — the demand-list triple and the sorted item tuples |
| `volume` | `CastImageVolumeV3` | `root_items`, `variant_dependent_items`, `derived_view_items`, `projected_images`, `projected_images_with_reroll` (Counts); `reroll_rate_bp` (BasisPoints) |
| `rates_measured` | `bool` | false while re-roll rate and throughput are config defaults — the panel's "estimated" label |
| `throughput_images_per_hour`, `wall_clock_ms` | `Count`, nullable | NULL while unmeasured |
| `price` | `CastPriceLineV3` | `image_price_micro_usd` (`MicroUSD`, nullable); `price_basis` (`MEASURED` \| `PROVISIONAL` \| `UNVERIFIED`); `status` (`READY` \| `BLOCKED_PRICE_UNVERIFIED`) |
| `cost` | `CastCostLinesV3`, nullable | `images`, `voices`, `music`, `sfx`, `committed_setup`, `total` — `MicroUSD`; NULL while blocked, never zero-filled |
| `capacity` | `CastCapacityLineV3` | `season_cap_micro_usd`, `setup_committed_micro_usd`, `average_episode_capacity_micro_usd` (`MicroUSD`); `episode_count` |
| `step04` | `CastStep04ProposalV3`, nullable [c10] | `proposal_micro_usd`, `current_step04_cap_micro_usd`, `step04_committed_micro_usd` (`MicroUSD`, nullable); `branch` (`APPROVE_SETUP` \| `AMEND_STEP04`, nullable). **NULL whenever `price.status` is `BLOCKED_PRICE_UNVERIFIED`** — the accepted unknown-price branch has no defensible amount and the forecast never estimates or zero-fills (phase-C §3); there is no actionable approval proposal in that state, so neither an amount nor a branch is stored. All four are set when the price is `READY` |

The arithmetic — the pinned counts, the capacity line, both OC-2 branches — is C2's (C-T2, C-T14a). **C1 ships one
structural validator on this record [c10]:** `cost` and `step04` are present exactly when `price.status` is `READY`
and NULL exactly when it is `BLOCKED_PRICE_UNVERIFIED`. The derivation, the arithmetic and the panel wiring are C2's.

**`CastWardrobePlanV3`** (phase-C §6):

| field | type | carries |
|---|---|---|
| `demand_list` | `RecordRef` | the demand list it was built from |
| `outfits` | `list[CastOutfitV3]` | `character_key`, `outfit_key`, `demand_id`, `story_days`, `setting_demand_ids` (location demand ids — item 10), `pick_id`, `reference` (nullable `CastReferenceRefV3`) |
| `appearance_states` | `list[CastAppearanceStateV3]` | `character_key`, `state_key`, `demand_id`, `kind`, `story_days`, `scene_refs`, `pick_id`, `reference` |
| `assignments` | `list[CastSceneWardrobeV3]` | `episode_number`, `scene_key`, `character_key`, `outfit_key`, `appearance_state_keys`, `reuse_reason` (nullable) |
| `state_events` | `list[CastStateEventV3]` | the per-episode timed change — the frozen V2 `StateEvent`'s content fields (below) |
| `props` | `list[CastPropV3]` | `prop_key`, `demand_id`, `owner_character_key`, `known_states`, `picks` (`state_key`, `pick_id`, `reference`), `scene_states` (`episode_number`, `scene_key`, `holder_character_key`, `state_key`) |

`CastStateEventV3` carries the frozen V2 `StateEvent`'s ten content fields verbatim (`S/contracts/v2.py:438`:
`episode_id`, `sequence`, `entity_id`, `field`, `before`, `after`, `scene_id`, `effective_from_ms`,
`effective_until_ms`, `evidence_sha256`) without the V2 document envelope — B1's "reused shapes" rule. **C1 ships only
two validators:** a non-empty interval (`effective_until_ms > effective_from_ms`) and distinct `pick_id`s. The §6
rules — the reuse rule, transition versus temporary-interval semantics, continuity across episode boundaries — and
the resolver are **C5's** (C-T7, C-T8), and C5's note owns the shape (phase-C §13: "the per-episode StateEvent shape
pre-made in the note").

**`VoiceCastingV3`** (phase-C §7):

| field | type | carries |
|---|---|---|
| `character_key` | `Identifier` | the key of the record id |
| `voice_demand_id` | `UUID` | the VOICE demand |
| `profile` | `RecordRef` | the `CharacterProfile` triple the descriptor came from |
| `descriptor` | `VoiceDescriptor` (imported, `S/contracts/v3_story.py:416`) | what the shortlist is ranked against |
| `shortlist` | `list[VoiceShortlistEntryV3]` (≤ 3) | `catalogue_entry_id`, `catalogue_payload` (**the ranked catalogue payload itself**), `catalogue_entry_sha256` (its matching canonical hash — PC5-5 [c11]), `score_bp`, `reasons`. A hash without its payload cannot reproduce a ranked snapshot once the catalogue row changes, so each entry stores both |
| `flags` | `list[Literal["THIN", "FEWER_THAN_TWO", "CONFIRM_V4"]]` | the shortlist flags (phase-C §7) |
| `audition` | `VoiceAuditionV3`, nullable [c11] | `vote_id`, `candidate_kind`, `catalogue_entry_id` (nullable), `other_reason` (nullable), `voice_identity` (the Botnoi speaker id, `botnoi-catalog:<source>:<id>`, or `other:<audition_vote_id>` — PC5-3). NULL until the operator auditions |
| `casting_sheet` | `VoiceCastingSheetV3`, nullable [c11] | `script`, `source_lines`, `suggested_tags`, `template_fallback`. NULL until a casting sheet exists |
| `upload_id` | `UUID`, nullable | the `voice_uploads.id` |

C1 ships two validators [c11]: an "other" audition has no catalogue entry and a reason, a catalogue audition the
reverse; and **a shortlist revision is storable before an audition and a casting sheet exist** — `audition`,
`casting_sheet` and `upload_id` are nullable, and when `audition` is NULL so are `casting_sheet` and `upload_id`. Each
shortlist entry's `catalogue_entry_sha256` equals the canonical hash of its own `catalogue_payload` (the store
re-verifies the seal over the whole record, this field included). The ranking formula and the rights checks are
**C6's** (C-T9).

*Fix round 1 (4 Dec 2026, review findings 6 and 7) — three readings made explicit, no field changes:* (a) an audition is
storable only WITH its casting sheet — phase-C §7 orders the sheet before the pick, and the build brief's P8 names "an
audition with no casting sheet is refused": `audition` non-NULL requires `casting_sheet` non-NULL ("an audition never
stands without its casting sheet"); (b) "other" and "catalogue" are read from the TAGGED voice identity (PC5-3:
`other:<audition_vote_id>` versus `botnoi-catalog:<source>:<id>`), never from `candidate_kind` — an `other:` audition
naming `REFERENCE_VERSION` as its candidate kind is refused without its reason exactly as a `CATALOG_ENTRY` one is;
(c) `CastLockV3`'s `reference_version_id` rule runs over picks, derived members AND voice tuples (see below).

**`CastLockV3`** (phase-C §8, step 1):

| field | type | carries |
|---|---|---|
| `content_revision` | `Count` | the key of the record id |
| `story_binding`, `story_binding_sha256` | `RecordRef`, `Sha256Hex` | the approved `StoryLockBindingV3` triple and its binding hash — resolved by B5's `resolve_approved_story_lock` (`S/story_v3/finalization.py:642`), never from the track's current fence |
| `picks` | `list[CastLockPickV3]` | `demand_id`, `pick_id`, `reference_version_id`, `content_sha256` — `REFERENCE_VERSION` selections only (PC5-3) |
| `derived` | `list[CastLockDerivedV3]` | `ref_kind` (`CastRefKindV3`), `ref_key`, `reference_version_id`, `content_sha256` |
| `voices` | `list[CastLockVoiceV3]` | `speaker_demand_id`, `voice_identity`, `audition_vote_id`, `reference_version_id`, `content_sha256`, `normalised_sha256` (PC-4) |
| `wardrobe` | `RecordRef` | the `CastWardrobePlanV3` binding (PC-5) |
| `inspection` | `list[RecordRef]` | the reviewed inspection records (PC-5) |
| `provenance_basis` | `list[CastProvenanceBasisRefV3]` | `subject_kind`, `subject_ref`, `basis_version` — the `provenance_records` keys of the basis set |
| `approval_event_id` | `UUID` | the approval event |
| `cast_lock_hash` | `Sha256Hex` | C9's preimage function computes it (phase-C §8, member class by member class); C1 ships the field |

C1 ships the **structural** validator only [c11]: no duplicate `pick_id`, `reference_version_id` or
`speaker_demand_id`. One reference version is named ONCE, however it contributes — the `reference_version_id` rule
runs over `picks`, `derived` AND `voices` (fix round 1, review finding 5: `CastLockBodyV3` admits one member per
reference version, so a document naming one twice could be sealed but never locked). **`VOICE_NEUTRAL` is not excluded
here:** a `CastLockPickV3` carries no `pick_kind` — it is a
reference-pick tuple (`demand_id`, `pick_id`, `reference_version_id`, `content_sha256`) — so this model cannot tell a
voice pick from an image pick. **C9 validates that reference-pick membership excludes `VOICE_NEUTRAL`** (phase-C §8,
PC5-3: a voice contributes through its voice tuple, never a reference-pick tuple) against the typed pick rows, when it
has them. The hash preimage and its sensitivity table are **C9's** (C-T13b).

### 5.3 The kind contracts

§3.3 lists them. `CastRefKindV3` is a **new** enum beside the frozen `IdentityAssetKind`
(`S/contracts/enums.py:345`): that enum is embedded in a published V1 schema
(`contracts/schemas/v1/IdentityLock.schema.json`), so it is not grown. V1 code never sees `CastRefKindV3`, and C's
code never widens `RefKind`.

### 5.4 The lock contracts (CD2, PC-2)

"New V3 contract types alongside the frozen ones" — `IdentityLock`, `LockedAsset` (`S/contracts/season.py:488`,
`:479`) and `LockView`, `LockMember` (`S/references/models.py:119`, `:109`) are not edited.

- **`CastLockMemberV3`** — one member: `ref_kind: CastRefKindV3`, `ref_key`, `reference_version_id`, `version`,
  `asset_id`, `content_sha256`, `character_key` (nullable).
- **`CastLockBodyV3`** — the `identity_locks.body` of a V3 row. "The row shape is unchanged; the discriminator is the
  season's workflow version" (phase-C §2 `C-7`): `lock_id`, `season_id`, `planning_scope_id` (the applicable scope —
  the season id for the initial lock, the extension id for an extension lock, item 13), `version`, `approval_event_id`,
  `cast_lock: RecordRef` (the `CastLockV3` document ref the V3 trigger arm requires, §2.6 c), `cast_lock_hash`,
  `members: list[CastLockMemberV3]` (≥ 1), `created_at`. The two V1-only members are **absent, not null**: a V3 lock
  has no episode-1 source and no release package. Validators: unique `reference_version_id`; unique
  `(ref_kind, ref_key, version)`. That the body agrees with its own row (`lock_id`, `season_id`, `version`,
  `approval_event_id`) is checked by the builder and the reader (§7.3) — a model cannot see its row.
- **`CastLockViewV3`** — what a V3 lock reads as; `LockView`'s twin (`S/references/models.py:119-127`): `lock_id`,
  `season_id`, `planning_scope_id`, `source_episode_id: None = None`, `release_package_hash: None = None`, `version`,
  `approval_event_id`, `cast_lock`, `cast_lock_hash`, `created_at: str`, `members`. The view carries the two relaxed
  fields as `None` on purpose: a consumer switching on a version-tagged lock sees a V3 lock as "the same view with the
  two absent", which is what its table row is.
- **`IdentityLockView = LockView | CastLockViewV3`** — the version-tagged type §7.3's reader returns.

### 5.5 `ProvenanceRecordV3` (phase-C §2: "the `C-5` table + a typed contract `ProvenanceRecordV3`")

One field per C-5 column (§2.4), named after it: `id`, `subject_kind` (`ProvenanceSubjectKind` — the seven values),
`subject_ref`, `basis` (`ProvenanceBasisV3` — §14 OR-5), `basis_version`, `entitlement` (`ProvenanceEntitlementV3`:
`commercial_use`, `output_release_allowed` — `bool` or NULL, unknown — and `credit_required: bool`; stored as the
`entitlement` jsonb), `model_provider`, `prompt_hash`, `seed`, `license_hash` (all nullable), `evidence:
list[ShortText]`, `created_at`. It mirrors the two decision flags `rights_registry` already carries
(`M/0006_registries.sql:35`) rather than inventing a vocabulary. **No completeness rule here** — which fields a
subject kind must carry is C9's (§2.4).

### 5.6 The row records — module-local, not generated

`CastPickItemV3`, `CastPickVoteV3`, `BotnoiVoiceCatalogEntryV3`, `VoiceUploadV3`: `ContractModel`s in
`S/contracts/v3_cast.py`, one strictly-typed field per DDL column and named after it (the enums of §3 and §5.3 where
the column has a CHECK), **not registered in `ALL_MODELS`** — no generated schema (B5's read-model precedent). They are
what C2, C4, C6 and C7 start from, and what P12 roundtrips once per table to prove the DDL and the contract agree. The
package that first publishes one on a route promotes it to a generated contract. `CastPickVoteV3.candidate_id` is
`text` with the three forms of §2.2 [c3]: the model validates UUID text for `REFERENCE_VERSION`, and for
`CATALOG_ENTRY` either UUID text or a tag equal to `other:<its own id>`; P12 roundtrips all three forms and refuses
a tag naming another vote.

### 5.7 The contract bump

Four strictly additive edits in shared files, B1-2's list:

| file | edit |
|---|---|
| `S/contracts/build.py` | `_schema_generation` gains the `v3_cast` arm beside `v3_story`'s (`:66-75`); the valid-builder merge (`:151`); the manifest loop (`:174`); `validate()`'s manifest list (`:187-196`) |
| `S/contracts/registry.py` | `V3_CAST_CORE_PAYLOADS` and its `CORE_PAYLOADS.update(...)` beside B1's block (`:153-170`) |
| `S/contracts/examples.py` | `V3_CAST_VALID_BUILDERS` beside `V3_STORY_VALID_BUILDERS` (`:1994`); a `_v3_cast_record` helper mirroring `_v3_record` (`:1472`); one invalid case per registered model in `invalid_cases()` (`:3351`) |
| `make contracts` | writes **new files only**, under `schemas/v3_cast/` and `examples/v3_cast/` |

**Seven registered models:** `CastForecastV3`, `CastWardrobePlanV3`, `VoiceCastingV3`, `CastLockV3`, `CastLockBodyV3`,
`CastLockViewV3`, `ProvenanceRecordV3` (the row records, the envelope, the enums and the nested entries are embedded).
**Expected counts:** schemas 146 → **153**, valid 118 → **125**, invalid 190 → **197 or more** (one valid example and at
least one invalid case per model); `len(CORE_PAYLOADS)` 94 → **101** (`X/contract/contracts/test_generated_contracts.py:38`).
Every number is read back at the base and restated in the report.

**The version number is not bumped by C1** (§14 OR-3): `CONTRACT_VERSION` stays `2.19.0`
(`S/contracts/__init__.py:3`; `test_version_file`, `X/contract/contracts/test_generated_contracts.py:50-53`) — B1's
reading of "contract bump", the family's registration. A number bump is not free: `build.py` stamps `CONTRACT_VERSION`
into every non-V1 schema's `$id` (`S/contracts/build.py:67-74`, `:141`), so it would rewrite the **V2** family (C-T1's
byte-identity clause) and every `schemas/v3*` file (B1's exact-surface pin).

## 6. `CastV3Store` (`S/cast_v3/store.py`, new): interface and transactions

"Mirroring B's `StoryV3Store`" (phase-C §2): B1's record rules (`S/story_v3/store.py:38-52`, `:95-138`) plus the two
things C-T1 (g) adds — a scope on every read and a recomputed identity — **and, since v0.2, a savepoint around each
bundle [c6]**.

```python
CAST_V3_RECORD_MODELS: dict[str, type[V3CastRecord]]   # slug -> model, the four of §5.1
class CastV3Store:
    def save_bundle(self, tx: Tx, records: Sequence[V3CastRecord]) -> None: ...
    def read(self, tx: Tx, record_type: type[R], record_id: UUID, *,
             planning_scope_id: UUID, version: int | None = None) -> R | None: ...
```

**`save_bundle` — on the caller's transaction, under seven rules:**

1. **No lock taken.** The caller holds rank 2a: the owning season's `season_tracks` row FOR UPDATE (and rank 2b of
   the extension when it writes an extension scope). No advisory lock and no document-row `FOR UPDATE` — B1's OB-2
   discipline (`S/story_v3/store.py:1-6`); the test helper that stands for the caller is
   `X/integration/v3/test_story_v3_store.py:25-29`.
2. **One scope per bundle** — every record's `planning_scope_id` is equal, else `Conflict`. **The scope is resolved by
   kind [c6]: an initial scope by its **season id**, an extension by its **extension id and owning season**.
3. **The scope exists and is V3's** — it is a `season_tracks` row whose season's `workflow_version` is `v3`, or a
   `season_extensions` row whose `season_id` names such a season: plain reads. An unknown scope → `NotFound`; a `v1`
   season's → `WorkflowMismatch`; an extension id that belongs to **another** season → `Conflict` [c6]. **The store is
   workflow-aware:** a cast document is never written for, nor read from, a V1 season. (Fix round 1, review finding 3:
   for an initial scope the SEASON's `workflow_version` is read first and the `season_tracks` row is asked for only
   after it — a `v1` season with no track row is `WorkflowMismatch` too, never `NotFound`; a `v3` season with no track
   row, and a season that does not exist, are `NotFound`.) **A write requires the owning
   season's track lock [c6]:** the caller holds rank 2a FOR UPDATE of the season that owns the scope (rule 1), and 2b
   for an extension scope — a documented precondition, taken by every writing test, which the proposed §3 guard row
   (§9.2) will let the tracer check.
4. **The identity is recomputed, never trusted** — `record.record_id == v3_cast_record_id(slug,
   record.planning_scope_id, *record.cast_identity_key())`, else `Conflict` and nothing written. **This is what makes
   "`record_id` carries the planning-scope identity" true:** an id minted for one scope cannot be stored under another.
5. **B1's rules** — the seal verified before write (`verify_v3_record_hash`), a duplicate `(slug, record_id, version)`
   refused strictly (an identical replay is a `Conflict` too), consecutive versions (`latest + 1`, or 1), the
   predecessor's `current` flag flipped in the same transaction — **the predecessor read and the `current` flip both
   constrained by the bundle's own `planning_scope_id` [c6]** (B1 reads by `(slug, record_id)` alone; C's two scopes
   over one season are two version streams).
6. **Deterministic order** — `(slug, record_id, version)` [c6].
7. **Inside a savepoint [c6].** The sorted bundle is applied inside one savepoint on the caller's transaction. Any
   refusal — a Python-level one or a database error — **rolls back to the savepoint and propagates**; nothing of the
   bundle stays pending, whatever the caller then does with the exception.

**`read` — scoped, re-validated, re-verified.** Rule 3's scope check runs first (a `v1` season's scope →
`WorkflowMismatch`). The selection carries the scope — and [c6] selects the row's `version` column beside `payload` and
`content_sha256`:
`WHERE contract_type = %s AND record_id = %s AND planning_scope_id = %s AND (current | version = %s)` — either
clause ALONE: `AND (current)` when no version is named, `AND (version = %s)` when one is. An exact version selects
that revision's row alone, never the current row in its place: a revision that does not stand answers `None` (fix
round 1, review finding 1 — the lock builder reads a body's document at exactly `(record_id, version)`, so it can
never bind a revision that does not exist). A document
therefore resolves **only in its own scope** — a record of another scope is not *this* scope's document and answers
`None`. A found row is validated through its model, its seal and its column hash re-verified, its identity recomputed
(rule 4), and **the selected row compared with the validated and re-sealed payload on four things [c6]**: its
`planning_scope_id` (equal to the record's, and to the scope asked for), its `record_id`, its `version`, and its
`content_sha256` (equal to the record's whole-record canonical hash); any disagreement is a `Conflict`, never silently
absent content. **A correctly sealed payload stored under the wrong row version is such a disagreement** — the payload
carries its own `version` (B1's envelope, `S/contracts/v3_story.py:133-190`) and the row's column differs. An
unregistered model is a `Conflict` (B1's `_slug_for`, `S/story_v3/store.py:141`). Plain reads — callable inside a
readonly transaction.

**Transactions — all-or-nothing, and never the store's to commit.** The store commits nothing and catches nothing: an
exception on the third record of a bundle propagates. **The first two do not stay pending in the caller's transaction
[c6]:** the bundle runs inside a savepoint, and the refusal rolls back to it before it propagates — so a caller that
**catches** the refusal and commits cannot commit a partial bundle (v0.1 proved only the case where the exception
escaped the outer transaction). There is no upsert, no partial write and no "best effort" path. The savepoint is the
store's own three statements through `tx.execute` (`SAVEPOINT`, `RELEASE SAVEPOINT`, `ROLLBACK TO SAVEPOINT`):
`S/persistence/db.py` carries no savepoint helper at `644c96f` and is not edited; the statements take no ranked lock
and emit no tracer event. Proved by test (§10, P9): a three-record bundle whose third record is refused **inside** the
outer transaction — the caller catches, commits its unrelated work, and **every bundle row and every prior `current`
flag is unchanged**; the same bundle with a valid third record writes all three in one commit.

**Why a store-level scope check at all, when `record_id` already embeds the scope (PC5-6):** B1's store reads by
`(slug, record_id)` alone. C's extension and initial scopes are two current-document streams over one season; the
column and the WHERE are what keep an extension write from touching the initial scope's stream even if a caller
passes the wrong scope id — and rule 4 keeps a mis-minted id out of the table.

## 7. The workflow-aware readers and builders (CD2, PC-2)

B1's pattern (`read_episode_story`, B1 §4): one entry that selects by the row's season's `workflow_version`. C1's sit
**beside** the V1 entries — none of which is edited (§4.2) — and move no consumer.

### 7.1 Workflow-aware reference kinds (`S/cast_v3/kinds.py`)

- `ref_kind_vocabulary(tx, *, season_id) -> type[StrEnum]` — `RefKind` (five kinds) for a `v1` season,
  `CastRefKindV3` (nine) for a `v3` season, selected through `season_workflow_version` (`S/core/workflow.py:27`, a
  plain read).
- `resolve_ref_kind(tx, *, season_id, value)` — the same choice applied to one value. A value outside the season's
  vocabulary raises the enum's `ValueError` — exactly what `RefKind(...)` raises today (`S/references/service.py:230`);
  a missing season is `NotFound`.

### 7.2 The typed reference builder and reader (`S/cast_v3/references.py`)

- **`CastReferenceV3`** — the typed view of a V3 `reference_versions` row: one field per column (`M/0002_story_and_approvals.sql:154-174`
  plus §2.6 d), `ref_kind: CastRefKindV3`.
- **`insert_cast_reference(tx, *, season_id, pick_kind, key_parts, asset_id, content_sha256, cache_key,
  character_key=None, state="PROVISIONAL", parent_reference_version_id=None, invalidation_generation=None)`** —
  refuses unless the season is `v3` (`require_workflow(expected="v3")`, `S/core/workflow.py:47`: C never writes a V1
  season's row); takes `pick_kind` and `key_parts`, **not** a kind and a key — it derives `ref_kind` from the §2.1 rule
  and the key from `cast_ref_key`, so the namespace and the kind can never disagree and `STYLE` cannot be reached
  (by design — so the tests that use this builder run **all twelve pick kinds**, never "the nine kinds" [c11];
  every key part is non-empty and colon-free [c13]);
  takes the next version itself (`COALESCE(MAX(version), 0) + 1` over `(season_id, ref_kind, ref_key)`);
  `id = uuid5(CAST_V3_NS, "reference:<scope>:<ref_kind>:<ref_key>:v<version>")`; writes the two §2.6 (d) columns once;
  one `insert_row`, no lock. A lost version race surfaces as `DuplicateSemanticKey` on the `(season_id, ref_kind,
  ref_key, version)` unique — never a silent overwrite; **serialising that allocation is the caller's** (C3's — §11).
  `UNIQUE (season_id, cache_key)` is the duplicate guard and is never weakened (phase-C §5).
- **`read_cast_reference(tx, reference_version_id)`** — refuses a V1 season's row with `WorkflowMismatch`
  (`S/core/workflow.py:20-23`): C's code never reads a V1 row.

No production caller exists in C1 — C3's collector writes first, C4 and C9 read. C1 builds them because C-T1 (e)
requires the roundtrip "through the actual typed readers/builders", and because C3–C9 must not each grow a private one.

### 7.3 The lock builder, the lock readers, and the version-tagged reader (`S/cast_v3/locks.py`)

- **`build_cast_lock_body(...)`** — pure: a `CastLockBodyV3` from its parts.
- **`insert_cast_lock(tx, *, body) -> UUID`** — the typed INSERT of phase-C §8's steps 2–3, for C9 to call inside its
  transaction; C1 writes no production caller. It refuses unless the season is `v3`. **Memberships come from
  `body.members` as the single source [c7]** — there is no second `members` argument, so two lists can never disagree
  and nothing is persisted under one lock authority that the body does not carry. Each member is checked against its
  reference row: it must name a `reference_versions` row **of the same season and the same workflow** whose `ref_kind`,
  `version`, `asset_id` and `content_sha256` equal the member's (`asset_kind = ref_kind` — §2.1 in every row). Then **the
  document must agree on three things [c7]:** the exact scoped `CastLockV3` document — read through `CastV3Store.read`
  in the body's `planning_scope_id` at exactly `(record_id, version)` — has a seal equal to the ref's `content_sha256`,
  **an `approval_event_id` equal to the body's**, and **a `cast_lock_hash` equal to the body's**. It then inserts the
  `identity_locks` row with **`source_episode_id` and `release_package_hash` NULL** and the `identity_lock_assets` rows
  in `reference_version_id` order. **The row's `version` is allocated season-wide [c7]** — `COALESCE(MAX(version), 0) + 1`
  over the lock's `season_id`, because `identity_locks` carries `UNIQUE (season_id, version)`
  (`M/0002_story_and_approvals.sql:264`): an extension lock and the season's initial lock share one sequence. Takes no
  lock (the caller's sequence is §9.2). It is not `IdentityLocks.create_lock` and calls nothing of it (phase-C §10.1
  (d)). **C9 owns approval, freezing and stamping** — this helper inserts rows and freezes nothing.
- **`read_cast_lock(tx, lock_id)`** and **`current_cast_lock(tx, *, season_id, planning_scope_id)`** — the V3 row
  readers. **Both scope arguments are required [c7]:** the reader validates that the scope belongs to the season (the
  season id itself, or a `season_extensions` row whose `season_id` is that season) and selects **only locks of that
  scope** — a `(tx, season_id)` signature alone could answer an extension lock to a caller resolving the initial scope.
  Among them it chooses the **newest effectively approved lock** (A4's rule, as `IdentityLocks.current_lock_row` applies
  it — `S/references/identity_lock.py:305-314`); the season's workflow is checked FIRST, before the row's body is
  read at all, so a `v1` season's lock row is `WorkflowMismatch` and never a schema `Conflict` about a V1 body (fix
  round 1, finding 2); the body is validated through `CastLockBodyV3` and compared with its
  columns; the members are resolved through `CastRefKindV3`, and **each persisted membership is compared with its
  `body.members` entry [c7]** — kind, key, version, asset and hash.
- **`read_identity_lock(tx, *, season_id, planning_scope_id: UUID | None = None) -> LockView | CastLockViewV3 | None`**
  — **the workflow-aware reader.** (`planning_scope_id` is the V3 arm's scope of §7.3 [c7]; `None` means the season's
  initial scope and is ignored on the V1 arm.)
  `v1`: the frozen row readers `IdentityLocks.current_lock_row` and `.members` (imported — "it reuses readers only")
  and the `LockView` built exactly as `ReferencesService.current_lock` builds it (`S/references/service.py:220-237`).
  `v3`: `current_cast_lock(tx, season_id=…, planning_scope_id=… or season_id)`.
  A missing season → `NotFound`; `None` when the season has no current lock. **Its V1 arm
  is proved equal to `ReferencesService.current_lock` on the same season** — the oracle that V1 rows read exactly as
  before. The arm duplicates seventeen lines of `LockView(...)` construction because `S/references/` is not edited
  (§8); the equality test is what keeps the two from drifting.

## 8. Byte-identity: what stays byte-identical, and how the test proves it

Two base constants [c12], both full SHAs the builder records at Step 0 beside B1's
(`X/contract/contracts/test_generated_contracts.py:29`). **`C1_BASE`** is B6's shipped head — the launcher's base; it is
the baseline of the V1/V2 **artifact** pins, of the applied-migration pin (row 6) and of every other byte pin of §8.1.
**`C1_SOURCE_BASE`** is the head **after P0.5's commit** when P0.5 is not empty (else `C1_BASE`); it is the baseline of
the **source-allowlist** pin (the brief's fact 24 — "the diff under `S/` is exactly the listed files"), because P0.5
authorizes inherited fixes outside that allowlist. The report records both.

### 8.1 Across the C1 diff, byte-identical

| # | What | Why it matters |
|---|---|---|
| 1 | The three V1/V2 contract modules against Phase A's baseline `9757d42` — `S/contracts/season.py`, `v2.py`, `primitives.py` | B1's test keeps running **unedited** (`X/contract/contracts/test_generated_contracts.py:119-132`): `IdentityLock` and `LockedAsset` still require `source_episode_id` and `release_package_hash` |
| 2 | `S/contracts/enums.py`, `jobs.py`, `v3.py`, `v3_story.py` across the C1 diff | C1's own pin: the A and B V3 contract modules — `IdentityAssetKind` five, `QueueName` three, `RevisionTargetKind` without `pick`, `DeferReason` without `PROVIDER_LOCK_BUSY`, B1's envelope as C1 imported it |
| 3 | The generated **V1 and V2 families**: `contracts/schemas/v1/**`, `schemas/v2/**`, `examples/v1/**`, `examples/v2/**`, `contracts/VERSION`, `contracts/COMPATIBILITY.md` | C-T1: "V1/V2 families byte-identical; any diff fails". B1's test over them (`X/contract/contracts/test_generated_contracts.py:135-153`) keeps running unedited |
| 4 | The generated **`v3` and `v3_story` families** | B1's exact-surface pin fails on any change under `schemas/v3` or `examples/v3` (`X/contract/contracts/test_generated_contracts.py:173-183`, the ten-file `_D2_V3_REGENERATED` at `:159`). This is why CD3 and a version-number bump cannot ride C1 (§14 OR-2, OR-3) |
| 5 | `S/references/**`, `S/pipeline/runner.py`, `S/qa/comparison.py` — **except the three lookups listed in §4.2** [c4] | every V1/V2 reader and writer of §4.2. Each listed lookup gains one V1 workflow check on the lock it already follows; every other byte of those modules is pinned. The V1/V2 **contracts** (row 1) and the generated **artifacts** (row 3) stay pinned whole |
| 6 | The applied migrations `0001`–`0084` | no byte edited (`S/persistence/migrate.py:95`); their checksums unchanged on a populated database (each migration's populated-upgrade case) |
| 7 | V1 **validation** | = 1 + 2 + 3: the same models, the same enums, the same published schemas — nothing a V1 payload was refused for is accepted, nothing accepted is refused |

### 8.2 How it is proved

**B1's two-step oracle** (`b1-build-REPORT.md`, "V1/V2 artifact state"): (a) `build.main(["--check"]) == 0` — the
committed artifacts equal the regenerated ones (`test_committed_contracts_match_source`, `:46-47`); (b) an empty
`git diff --exit-code <base> -- <paths>` — the committed artifacts did not change across the diff. Together: the
regenerated V1/V2 artifacts are byte-identical to the base's. **The baseline is committed generated code.** C1's
tests, in `X/contract/contracts/test_generated_contracts.py`:

| test | asserts |
|---|---|
| `test_c1_regenerated_v1_v2_artifacts_are_byte_identical_across_the_c1_diff` | (b) over row 3's paths, against `C1_BASE` |
| `test_c1_v1_v2_and_ab_v3_contract_modules_are_byte_identical_across_the_c1_diff` | (b) over rows 1 and 2, against `C1_BASE` (row 1 against `9757d42` is B1's test, unedited) |
| `test_c1_the_v3_and_v3_story_families_are_untouched` | (b) over row 4 |
| `test_c1_no_v3_cast_model_or_example_under_v1_or_v2` | B1's disjointness test for the new family (`X/contract/contracts/test_generated_contracts.py:186-208`): no `v3_cast` model or example under V1/V2, and the classifier agrees |
| `test_c1_clean_checkout_regeneration_is_byte_identical` | **the clause's own words** — "regenerate in a clean checkout and diff" [c12]: `git status --porcelain -- contracts` is empty (every generated file committed, none modified), then **`git -C <repo-root> archive HEAD microdrama`** into the test's temp directory — Git is pointed at the repository root, because the same command run from `MODULE_ROOT` (`microdrama/`) fails with `pathspec 'microdrama' did not match any files` — then `make contracts` **in the export** (the venv's interpreter passed as `PY`), and a recursive compare of the export's **complete `contracts/` tree** with the committed tree — no differing, missing or extra file. The test runs against a `HEAD` that already carries P8's committed artifacts |
| `test_v1_v2_validation_unchanged` (in `test_v3_cast_contracts.py`) | row 7 on the typed paths: `IdentityLock` without either field is refused; `RefKind("PROP")` raises; `IdentityAssetKind` and `QueueName` have five and three members |

Rows 5 and 6 of 8.1 are proved outside `tests/contract`: row 5 by
`test_c1_v1_reference_modules_differ_from_the_base_only_in_the_listed_lookups` (in
`X/integration/v3/test_c1_crossing_register.py` — CD2's half, [c4]): `S/pipeline/runner.py` and every module under
`S/references/` but `service.py` byte-identical against `C1_BASE`; for `S/references/service.py` and
`S/qa/comparison.py`, `git diff --unified=0 C1_BASE -- <file>` whose every hunk starts — on its base side — inside one
of the three lookups' base line ranges of §4.2; row 6 by each migration's populated-upgrade case and by
`git diff --name-status C1_BASE -- migrations` listing **only additions**.

**Sensitivity [c12].** Every (b) test is a `git diff` over committed state, so it is green on the base by construction
(nothing has changed yet): **its red line is not behavioural on the base**, and the brief says so beside each. Its
mutation check runs in a **detached scratch worktree that holds the real baseline objects** —
`git -C <repo-root> worktree add --detach <scratch> <the pin's base>` — never `cp -a` plus `git init`: a fresh repository
lacks the pinned object, so the test would go red with `bad object` before any byte changed and prove nothing. In the
scratch: run the pin and **require it to pass first**; append one byte to one pinned file and commit; run it again and
**require it to fail with a diff naming the mutated path**. A Git object or path error **fails the proof** — it is never
read as the pin going red. The scratch is removed with `git worktree remove`, never `rm`; nothing is mutated in the
worktree. Each pin reads the repository through the `_git` helper — `git -C MODULE_ROOT`,
`X/contract/contracts/test_generated_contracts.py:113-116` — so the check runs the test **from the scratch** with the
pinned interpreter and `-o pythonpath=<scratch>/microdrama/src`, which makes `MODULE_ROOT` resolve inside the scratch.
One mutation per pinned path group; the report's "Mutation checks" table names each.

## 9. Transaction and lock audit (LOCK-ORDER v1.4.1; ranks cited, not restated)

### 9.1 The lock tracer's C tail (`X/lock_tracer.py`)

LOCK-ORDER §2 rank 4 names seven C tables — the "C tail", after `platform_posts` — and §7 says the C tail "joins the
registry at its respective build (… C1 … notes)". `TABLE_RANKS` (`X/lock_tracer.py:154-187`) has none of them, so an explicit
`FOR UPDATE` on `reference_versions` — both K4 prelocks — is **unranked and untraced** today (`_check_lo1` returns at
`:605-608`). C1 adds the seven to `_TABLES_4` (`X/lock_tracer.py:67-77`, where `platform_posts` is sub-rank 4) in LOCK-ORDER's order:

| table | sub-rank | note |
|---|---|---|
| `identity_locks` | 5 | insert only (LO-6) |
| `reference_versions` | 6 | — |
| `identity_lock_assets` | 7 | — |
| `characters` | 8 | — |
| `voices` | 9 | — |
| `voice_uploads` | 10 | — |
| `cast_pick_items` | 11 | append-only: never locked |

**LOCK-ORDER's order differs from phase-C §10.1 (c)** — it puts `reference_versions` before `identity_lock_assets`
(the v1.4 critique's LO-5 correction) and says "This file wins over the spec". C1 follows LOCK-ORDER. The sub-rank
numbers are C1's (LOCK-ORDER gives the order, not numbers). **Not** added to `KEY_ORDERED_TABLES` (`X/lock_tracer.py:193`): no rank-4
table is there today; "each table by id" inside rank 4 is a single statement's `ORDER BY`. **Not** added to
`L27_GUARDED_TABLES` (`X/lock_tracer.py:88-96`): LOCK-ORDER §3 has no C row (B5's fact-24 rule — §9.2). **No K4 entry**: the defect is
fixed (`k4-lockfix-REPORT.md`), and the K1/K1b/K2/K3 entries were removed with their fixes (`X/lock_tracer.py:962`).

**What registration does to V1 paths — one LO-1 inversion is already known [c8].** Once ranked, the two V1 prelocks
(`S/references/identity_lock.py:171-175`, `S/references/service.py:1536-1537`) and any other explicit lock on the seven
tables are checked under enforce mode for the first time. One of them inverts: the inherited V1 Gate 2 path,
`IdentityLocks.create_lock`, takes the K4 member prelock on `reference_versions` —
`S/references/identity_lock.py:171-175` — and **after it** the season's later episode rows `FOR UPDATE` (`:260-264`).
Rank 4's stated order is `seasons → episodes → … → platform_posts → C tail` (LOCK-ORDER §2), so a `reference_versions`
lock (the C tail) held while an `episodes` row is waited for is a descending acquisition — an **LO-1 breach** as soon as
`reference_versions` has a rank; the tracer gives `episodes` sub-rank 1 (`X/lock_tracer.py:69`) and reports a held rank
greater than the acquired one (`_check_lo1`, `:605-647`). **The real V1 approval goes red the moment both ranks are
visible.**

**Handling [c8] — no partial registration, no waiver, no C1 edit to V1 code.**

1. **Before P1**, the builder checks the inherited path with a **second episode** (so the later-episode statement locks
   a row, not an empty set) and **the full C-tail ranks enabled**, under the enforce-mode tracer.
2. If the member-before-episode acquisition is still in the shipped base, it needs a **separately authorized
   prerequisite correction** that locks the episode set in ID order **before** the member set — a V1-LOCKFIX-style round
   the orchestrator authorizes (LOCK-ORDER §5's own reading for K4: "the fix vehicle … is ruled at accept"). C1 then
   builds from **that corrected head as its base**. The builder never makes that edit: it stops before P1 with NEEDS
   RULING, naming the statement, the caller path and the held set.
3. **P13 registers all seven rows, in LOCK-ORDER's order, and runs the real V1 approval case in enforce mode.**
4. **A missing rank or an unresolved inversion blocks this gate (C-T1).** v0.1's handling — leave the one offending
   table unranked behind a `# NEEDS RULING` comment and register the other six — is **withdrawn [c8]**: it would let the
   gate pass without the required coverage. Any *other* LO-1 or LO-5 violation a V1 path shows once ranked is likewise
   **not C1's to fix or to waive**: record it verbatim (the statement, the caller path, the held set), stop P13 with
   NEEDS RULING, and register nothing partially.

*Fact at `644c96f`: the inversion **is** in the shipped base — read, not inferred. At note time the prerequisite
correction is owed before the C1 build; the orchestrator authorizes it.*

### 9.2 The lock rows each C1 path needs

| Path | Locks | Verdict |
|---|---|---|
| `CastV3Store.save_bundle` | **none taken.** Precondition: the caller holds rank 2a of the scope's owning season (FOR UPDATE), and rank 2b for an extension scope when it writes. Its writes: one `UPDATE … SET current = false` (a row the guard protects — LO-8) and INSERTs (LO-6) | conforms, by B1's OB-2 discipline. **`v3_cast_documents` has no row in LOCK-ORDER §3** — proposal 1 below |
| `CastV3Store.read`, the scope reads | plain reads | n/a |
| `insert_cast_reference`, `insert_cast_lock` | **none taken.** Precondition — **the documented caller sequence [c9], which covers the rows the caller updates *and* the FK parents an INSERT can wait on.** An own-row INSERT is exempt (LO-6), but its foreign keys take `KEY SHARE` on **existing** parent rows, and that is a waiting acquisition LO-1 forbids when the parent ranks below something already held (a job row at rank 5, a member row in the C tail). **References** — `reference_versions` references `seasons` (`M/0002_story_and_approvals.sql:157`) and `assets` (`M/0004_media_and_qa.sql:37`): the caller acquires the owning **season** row **before** the job row (rank 4 before rank 5), and **reuses or creates the asset in the caller's transaction** (an own row — LO-6 — instead of a `KEY SHARE` on someone else's). **Locks** — `identity_locks` references `seasons` and `approval_events` (`M/0002_story_and_approvals.sql:257`, `:260`; `source_episode_id` is NULL on a V3 row, so `episodes` is not taken), and `identity_lock_assets` references `reference_versions` (`:272`): the caller **holds the season and the approval rows before the sorted member `reference_versions` prelocks** (rank 4's own order: `seasons → … → approvals → C tail`), and takes **`FOR UPDATE` first on the members that will be frozen**, so the membership FK's `KEY SHARE` re-enters a lock the caller already holds (LO-5's "strongest mode first") instead of upgrading one. Each helper documents, per FK, which parent the caller must hold or have created in the same transaction | conforms; no production caller until C3 and C9. **C1 adds no collector, approval handler or freeze path [c9]** — the sequence is proved on the helpers alone |
| the C readers (§7) | plain reads | n/a |
| the catalogue upsert — C6's, listed because C1 creates the table | its own short transaction; `INSERT … ON CONFLICT DO UPDATE` on a global, unseasoned table; no ranked lock — B1's prompt-registration row (B1 §8 row 4) | no row needed |

No C1 path takes a rank 5, 6 or 7 lock: C1 enqueues nothing and reserves nothing.

**LOCK-ORDER proposals** — for the report's section; the builder never edits `LOCK-ORDER.md`:

1. **§3 gains a row:** `v3_cast_documents` \| the L27 row of the **owning** season (FOR UPDATE for writers) — the twin of
   its (v1.4, B) row for B1's tables (`LOCK-ORDER.md:123`). Until it lands the store's discipline is proved by test, not
   by the tracer (the store emits no tracer event).
2. **§5's K4 text is stale:** K4 is fixed (K4-LOCKFIX `aeea612`; `S/references/identity_lock.py:164-175`,
   `S/references/service.py:1536-1537`), so "K4 joins the tracer registry with the C tail at the C1 build" no longer
   applies — no entry was added. A doc erratum, not a ruling.
3. **A note for §2 rank 4, not a row:** the V1 `create_lock` UPDATEs `voices` rows without a prior explicit lock
   (`S/references/identity_lock.py:244-246`); LO-8 is "code review checks it", untraced. Recorded; V1 code, not C1's.
   *As built (P13): both tables are C-tail rows (4.9 `voices`, 4.8 `characters` — the second UPDATE is at
   `:265` at the final commit, the first at `:258`), so since the registration the tracer records them and the real
   approval is clean under them.*

## 10. Acceptance: C-T1's clauses → packages and tests

phase-C §14 writes C-T1 as one cell. The letters are this note's labels; the report's map uses them. Every transaction
test runs on real PostgreSQL (the ephemeral server of `X/conftest.py`). Test names are defaults — a split or rename is
a recorded deviation.

| clause | C-T1 says | package(s) | proof |
|---|---|---|---|
| **a** | `C-1..C-8` (minus the dropped `C-3`) apply on a populated V1+V2 database | P1–P7, each; P14, consolidated | per migration, in `X/integration/persistence/test_migrations.py`: `test_c1_<number>_populated_v1_v2_upgrade` — B5's recipe from an already populated database at the previous number (`:2672`), **target-pinned [c1]** (`migrate(dsn, target="<number>") == ["<number>"]`; `APPLIED` through, `PENDING` after; the target's table set; rows and checksums compared at the target; SQLSTATE through raw psycopg); P14: `X/integration/persistence/test_c1_upgrade.py::test_c1_populated_v1_v2_upgrade_through_c1` — one populated 0084 database with V1 **lock, reference, job and reservation rows** through the real V1 path, migrated straight to 0091 with the **full-head** assertions [c1] |
| **b** | V1 `identity_locks` rows still require `source_episode_id` + `release_package_hash` — the version-aware trigger keyed on `seasons.workflow_version = 'v1'` | P6 (the trigger), P11 (the typed path) | `test_c1_0090_v1_lock_shape_is_still_required` — direct SQL: for a `v1` season a lock row with either field NULL is a `CheckViolation`; both set is accepted; `test_cast_v3_locks.py::test_a_v1_lock_still_carries_both_fields_through_the_v1_path` — the real episode-one approval still writes both; B's `X/unit/references/test_references_lock_hook.py` runs **unedited** |
| **c** | V1 `ref_kind` / `asset_kind` still admit only the five kinds | P6, P10, P11 | `test_c1_0090_v1_kinds_are_still_five` — direct SQL: each of the four new kinds refused on a `v1` season's reference row and member row, the five accepted; `test_c1_0090_the_nine_kinds_are_admitted_on_a_v3_season` — all nine accepted on both tables, **`STYLE` included [c11]** (the typed builder cannot produce it; P6 proves the compatibility value here); `test_c1_0090_a_mixed_workflow_membership_is_refused` — by direct SQL a membership whose lock and referenced version sit in different workflows is a `CheckViolation` [c4]; `test_cast_v3_references.py::test_the_v1_vocabulary_refuses_each_new_kind` — the typed resolver |
| **d** | no row deleted or rewritten | P1–P7; P14 | every populated-upgrade case: each pre-existing table's rows **over the pre-existing columns** byte-identical after the migration — **read at the case's target [c1]** — and the 0001–0084 checksums unchanged. (0090 adds two NULL columns to `reference_versions`: the comparison projects them out and asserts they read NULL on every pre-existing row.) |
| **e** | every new §2.1 kind and a V3 lock with NULL source/package fields roundtrip through the actual typed readers/builders — lock-body and lock-view contracts, workflow-aware reference kinds (CD2, PC-2) | P10 (kinds and references), P11 (the lock) | `test_cast_v3_references.py::test_each_of_the_twelve_pick_kinds_roundtrips_through_the_typed_builder_and_reader`, `::test_the_four_new_kinds_are_admitted_on_a_v3_season`, `::test_face_sheet_view_and_expression_of_one_character_stay_in_separate_candidate_sets` [c13] — each kind driven with the exact key of the independent table; `test_cast_v3_locks.py::test_a_v3_lock_with_null_source_and_package_roundtrips_through_the_typed_builder_and_reader`, `::test_every_pick_kind_roundtrips_through_the_lock_view` — **parametrized over the twelve pick kinds through `insert_cast_reference` [c11]**, never "the nine kinds" (the builder cannot produce `STYLE`; P6 proves that value at the SQL boundary) — **not SQL alone**: each goes through `insert_cast_reference` / `insert_cast_lock` and `read_cast_reference` / `read_cast_lock` |
| **f** | V1/V2 schemas and validation unchanged | P8, P11, P14 | §8.2's table; `test_v3_cast_contracts.py::test_v1_v2_validation_unchanged`; `test_cast_v3_locks.py::test_the_v1_arm_of_the_workflow_aware_reader_equals_the_v1_reader`; **[c4] the three V1 lookups with V1 and V3 lock IDs:** `X/unit/references/test_v1_lock_lookups_references.py::test_the_render_gate_refuses_a_v3_lock_by_name`, `::test_the_reference_claim_refuses_a_v3_lock_by_name`, `::test_a_v1_lock_still_renders_and_claims`, and `X/unit/qa/test_v1_lock_lookups_comparison.py::test_the_comparison_refuses_a_v3_lock_by_name` — beside the existing V1 success and missing-lock cases, which run unedited (`X/unit/qa/test_comparison_canon_anchors.py:84`, `:97`); B1's tests unedited |
| **g** | scope-owned cast documents (PC5-6): `record_id` carries the planning-scope identity and reads validate scope ownership — an extension's documents resolve in their own scope and cannot collide with or supersede the initial scope's current documents | P9 | `test_cast_v3_store.py::test_the_same_key_in_two_scopes_has_two_record_ids`, `::test_an_extension_write_leaves_the_initial_scopes_current_row_byte_identical`, `::test_a_read_in_the_wrong_scope_answers_none_both_ways`, `::test_an_id_minted_for_one_scope_cannot_be_stored_under_another`, `::test_a_stored_payload_of_another_scope_is_a_conflict`, `::test_a_v1_seasons_scope_is_refused_by_name_before_any_write`, `::test_an_extension_scope_of_another_season_is_refused` [c6], `::test_a_sealed_payload_stored_under_the_wrong_row_version_is_a_conflict` [c6], `::test_a_refused_third_record_leaves_no_bundle_row_when_the_caller_catches_and_commits` [c6] |
| **h** | generated contracts show no drift — the baseline is committed generated code: regenerate in a clean checkout and diff (V1/V2 families byte-identical; any diff fails) | P8, P14 | `test_c1_clean_checkout_regeneration_is_byte_identical`, `test_c1_regenerated_v1_v2_artifacts_are_byte_identical_across_the_c1_diff`, `test_c1_the_v3_and_v3_story_families_are_untouched`; `test_committed_contracts_match_source` unedited; P14's report carries the clean-checkout command and its empty diff |

**The critique's proofs, by tag** (each in the package its row names): [c1] every upgrade case target-pinned, raw-psycopg
SQLSTATE, a fractional JSON number refused in each JSONB column, catalog types for integer columns — (a), (d);
[c2] `test_c1_0087_…` — the same-source duplicate refused, the cross-source duplicate accepted, the operator row intact —
(a); [c3] P2 and P12 — the three `candidate_id` forms, a tag naming another vote refused — (a), (d); [c4] (c), (f) as
their rows say; [c5] `X/integration/v3/test_c1_crossing_register.py` — CD6–CD10 as §4.1 now writes them; [c6] (g) — the
caught refusal commits no partial bundle, and a sealed payload under the wrong row version is a `Conflict`; [c7] (e) —
two scopes of one season resolve independently, and a membership, an approval event or a hash that disagrees is refused;
[c8] `X/integration/v3/test_cast_v3_lock_order.py` — the real V1 approval with a second episode under enforce mode, all
seven rows ranked; [c9] the same file — the documented caller sequence against the catalog's actual FK definitions;
[c10] P8 and P12 — the library identity and the blocked forecast (no `step04`) roundtrip; [c11] (c), (e) as their rows
say, and P8 — the shortlist payload's hash, and a shortlist-only record validates; [c12] (f), (h) — the two base
constants, the archive command, each mutation check in a detached scratch worktree; [c13] (e) — the twelve rows with
exact keys.

**What C-T1 does not gate, and C1 proves anyway** (its own surfaces): the scope-ownership proof's extension row is
inserted by direct SQL — the only precedent is `X/integration/v3/test_episode_story_reader.py:177`, because
`create_extension` is `NotAvailable` (B7's).

## 11. What C2 needs from C1 — and what C3–C9 consume

Names are defaults; the report's "Hand-off seam points for C2" restates each with `file:line`.

| C2 needs | C1 hands it |
|---|---|
| a table to write items to | `cast_pick_items` (§2.1) and `CastPickItemV3` (§5.6), roundtripped once in `X/integration/v3/test_cast_v3_records.py` |
| the twelve kinds, their two classes, the key namespaces | `CastPickKind`, `CAST_PICK_SELECTION_MODE`, `CAST_PICK_REF_MAPPING`, `cast_ref_key` (§3.3) — the derivation's **only** source of `target_ref_kind` and `target_ref_key` |
| the dependency closure's edge | `parent_pick_id` — the closure is a function over `(parent_pick_id, pick_kind)`; no edge table exists and C1 registers nothing with A4's `DependencyProvider` (C-3 is dropped) |
| the allowlist every reader selects by | `CAST_PICK_KINDS` — twelve kinds, never "all rows of the scope" (CD8) |
| a home for the forecast | `CastForecastV3` (§5.2) and `CastV3Store.save_bundle` / `.read` under the scope lock, slug `forecast` (§6) |
| a demand id for items no B demand produces | the **library identity [c10]**: `MUSIC_LIB` and `SFX_LIB` items carry a deterministic synthetic `demand_id` per `(season_id, pick_kind, recipe)` in the cast namespace (§3.1); the current-demand-list removal rule is C2's to apply to B-derived items only |
| a forecast that can be blocked | `CastForecastV3` with **no proposal while the price is unverified [c10]** — `step04` and `cost` NULL exactly when `price.status = BLOCKED_PRICE_UNVERIFIED` (§5.2); the arithmetic is C2's |
| `characters` rows for the voices FK | the existing table (`M/0002_story_and_approvals.sql:118`), written today only by the V1 story service (`S/story/service.py:662`); `voices.character_id` is `NOT NULL REFERENCES characters(id)` (`M/0002_story_and_approvals.sql:138`). The upsert keyed by the character demand id is C2's |
| what C2 does **not** get | any job type, route, or the `STORY_LOCKED → CASTING` transition (C4's) |

| package | consumes from C1 | adds itself |
|---|---|---|
| **C3** | `insert_cast_reference`; the two per-candidate columns; the `image`, `voice_intake`, `media` lanes in the two CHECKs | `QueueName`, `_OWNED_CATEGORIES`, the worker set, A1's N1R-2 pin (CD1); CD4's migration (OR-2); **the serialization of version allocation per `(season_id, ref_kind, ref_key)`** — three candidates of one root are generated concurrently (§7.2) |
| **C4** | `cast_pick_votes` (`candidate_id` text, three forms — §2.2 [c3]), `CastPickVoteV3`; CD7's contract as B5 built it, on the **initial season scope** (§4.1 [c5]) | the `cast_v3.enter_casting` registration (which flips B5's absence pins); the vote order rule (OR-4) |
| **C5** | `CastWardrobePlanV3`, the store | the §6 rules, the resolver, the StateEvent shape (record-content rule) |
| **C6** | `botnoi_voice_catalog`, `BotnoiVoiceCatalogEntryV3`; `VoiceCastingV3` — its shortlist entry stores the ranked payload and its hash ([c11], §5.2) | the one-time CSV load (OC-C4), the shortlist formula, the rights checks |
| **C7** | `voice_uploads`, `VoiceUploadV3` | intake, normalisation, registration |
| **C8** | `provenance_records` (its `SFX_ROUTE` and `MUSIC_JOB` subjects) | the library job |
| **C9** | `CastLockV3`, `CastLockBodyV3`, `CastLockViewV3`, `insert_cast_lock`, `read_cast_lock`, `read_identity_lock`; B5's `resolve_approved_story_lock` (`S/story_v3/finalization.py:642`) for the story binding | the lock transaction, the hash preimage, `cast_binding`, the adoption helper, the completeness rule, and the `VOICE_NEUTRAL` exclusion from reference-pick membership ([c11], §5.2) |

## 12. Risks

| risk | limit |
|---|---|
| Registering the C tail turns a **known** V1 LO-1 inversion red (`create_lock`: the member prelock before the later-episode locks) | [c8] the prerequisite correction, authorized before the build (§9.1); P13 registers all seven rows or stops — never a partial registration, never a waiver |
| The document models' content is C1's reading of one line each | the record-content rule (§5.1); nothing is stored before the owning package's note |
| C4 needs a vote order key C1 did not build | OR-4 — rule before the build reaches P2 |
| `NULLS NOT DISTINCT` needs PostgreSQL 15+ | the deployed floor is 15; the DDL test fails loudly on an older server |
| The V3 trigger arm checks the `cast_lock` ref's shape, not the document's existence | `insert_cast_lock` does (§7.3), in C9's transaction |
| C3's three candidates of one root race for the next version number | `insert_cast_reference` surfaces it as `DuplicateSemanticKey`, never an overwrite; the serialization is named as C3's (§11) |
| "Latest vote" under one clock value | OR-4 |
| "Latest vote" under one clock value | OR-4 — the critique's order key is recorded there as option (B)'s form and is not applied [c3] |
| Three targeted edits to V1 readers (§4.2 [c4]) | each is one workflow check on a lock the lookup already followed; the existing V1 success and missing-lock results are pinned unedited; every other byte of the two edited modules is pinned (§8.1 row 5) |
| A caller catches a store refusal and commits | [c6] the savepoint: no bundle row and no flipped `current` flag survives a refused bundle |
| P0.5 edits files outside the C1 source allowlist | [c12] a second base constant, `C1_SOURCE_BASE`, taken after P0.5's commit |
| A migration case runs a bare `migrate(dsn)` after a later package landed | [c1] every upgrade case is target-pinned and asserts exactly its own number |

## 13. Alternatives rejected (one per major choice)

| choice | rejected alternative | why |
|---|---|---|
| A `v3_cast` family of its own | C's models in B1's `v3_story` family, or in `v3` | B's store is story-scoped and B-owned (phase-C §18); a shared family is one registry for two owners |
| `class V3CastRecord(V3StoryRecord)` | a copy of B1's envelope | two seal tokens to keep equal; B1's is imported unchanged |
| `BEFORE` row guards keyed on `workflow_version` | application-only discipline; a CHECK | a CHECK cannot see the season row; phase-C §2 `C-7` names a version-aware constraint trigger |
| Two columns on `reference_versions` for the parent binding | a binding table; `provenance_records.evidence`; a fifth slug | §2.6 (d) |
| One `identity_locks` family with a V3 arm | a second lock table family | phase-C §18: it would fork Gate 2 authority and D's consumers |
| The SQL queue CHECKs in C1, `QueueName` in C3 | both in C1 | `QueueName` is embedded in two published V1 schemas; CD1 puts the rest in C3 |
| Module-local row records | generated row contracts | no route publishes one yet; a later package promotes what it publishes |
| A scoped `read` with a recomputed identity | B1's `(slug, record_id)` read | C-T1 (g) |
| The V1 `LockView` construction duplicated behind an equality test | a shared helper extracted into `S/references/` | nothing in `S/references/` changes for C1's own readers; the V1 reference package differs from the base only in the three lock-guarded lookups of §4.2 [c4] (§8.1 row 5) |
| Three targeted V1 workflow guards on the lookups that follow a bare lock ID (§4.2) [c4] | leaving the V1 modules byte-identical and relying on the episode guard; a DDL-only guard | the episode guard says nothing about a lock supplied by ID (the comparison path takes no episode pointer for it); "V1/V2 never change" is B §1.1's validator rule, and the V1 readers already carry phase A's `require_workflow` guards |
| `candidate_id` as text (§2.2) [c3] | `uuid NOT NULL`; a second column for the tag | phase-C §7's "other" audition identity `other:<audition_vote_id>` is not a uuid |
| The store's bundle inside a savepoint (§6) [c6] | B1's shape — propagate, and let the caller's rollback take the first rows back | a caller that catches the refusal can commit them |
| A detached scratch worktree holding the real baseline objects for each mutation check (§8.2) [c12] | `cp -a` plus `git init` | a fresh repository lacks the pinned object: `bad object` before any byte changes |
| A deterministic synthetic demand id for the library items (§3.1) [c10] | a nullable `demand_id` | the key `UNIQUE (season_id, demand_id, pick_kind, item_key)` would stop deduplicating them |

## 14. Open rulings

Six questions the spec leaves undecided. Each gives the options, this note's recommendation and what the brief builds
**by default**; none is applied as a decision here. The builder checks each at Step 0 and builds the ruled option if
one is recorded in `DECISIONS.md` or this note.

**OR-1 — `v3_cast_documents` has no symbolic migration.** phase-C §2's table numbers `C-1`…`C-8` and gives `C-1` one
object, `cast_pick_items`; yet §2's prose and the §13 C1 row need the table (`CastV3Store` stores there), and no row
creates it.
- (A) its DDL rides in the `C-1` file (0085), ahead of `cast_pick_items` — no eighth file, and C-T1 (a) "`C-1..C-8`
  apply" stays literally true.
- (B) a new symbolic `C-9` by spec erratum — its own file, and C1 owns eight.
- (C) it folds into `C-7`.
- **Recommendation: (A)** — B1's first migration is likewise the document table, and a file that creates two tables
  costs nothing to split before any database applies it. **Default: (A).**

**OR-2 — CD3 and CD4 have no package, and CD4 no number.** phase-C §2.2 says "C-owned migration in C's range" for both;
the §13 C1 row names neither; C-T1 exercises neither.
- (A) CD4 with **C3** (C-T5 asserts it through the production wait reader; the generation runtime is its only user)
  and CD3 with **C9** (CAST LOCK Revise is its only consumer; a contract-code delta with no SQL DDL — B1's D2 pattern
  — which makes B1's ten-file v3 allowlist a listed row there).
- (B) both in C1.
- (C) CD3 with C4.
- Why not C1: CD3 regenerates `schemas/v3` — B1's exact-surface pin goes red, with §8.1 row 4 — and CD4's migration
  is a file C1 does not own.
- **Recommendation: (A). Default: C1 builds neither and pins both absent**; the two pins name their owners.

**OR-3 — The contract version number.** The §13 C1 row says "contracts version bump"; §2's heading says "contract
package, guardian-owned bump".
- Facts: B1–B5 added a family and about twenty models without moving `CONTRACT_VERSION` from `2.19.0`
  (`contracts/VERSION`'s last change is A6c's, `f75c05b`); `build.py` stamps the number into every non-V1 schema's `$id`
  (`S/contracts/build.py:67-74`, `:141`), so a bump rewrites the **V2 family** (29 schemas — C-T1's clause) and every
  `schemas/v3*` file.
- (A) C1 is the family's registration under 2.19.0 — B1's reading of "contract bump"; the guardian bumps the number
  once for Phase C at its merge, deciding then whether the three earlier families' `$id` versions are pinned (A1's
  N1R-2 pattern).
- (B) C1 bumps to 2.20.0 now, with `$id` pins for `v2`, `v3` and `v3_story` and two listed test rows.
- **Recommendation: (A). Default: (A)** — `test_version_file` unedited.

**OR-4 — The vote order key.** phase-C §2's `C-2` row lists `pick_id`, `candidate_kind`, `candidate_id`, `note`, a
human-session ref and `created_at`; §4 makes the current selection the **latest** vote. `created_at` orders votes only
while the clock moves: under a frozen clock two votes on one pick share it (B5's L21 is the same class of bug in job
order).
- (A) the spec's columns; latest = the greatest `(created_at, id)` — deterministic, arbitrary among same-instant votes.
- (B) one more column, `vote_seq bigint NOT NULL` with `UNIQUE (pick_id, vote_seq)`, allocated under the caller's scope
  lock (`COALESCE(MAX(vote_seq), 0) + 1` — B1's generation-round pattern); latest = the greatest `vote_seq`. **The
  critique's form of (B) [c3]:** `vote_seq bigint NOT NULL`, `CHECK (vote_seq >= 1)` and `UNIQUE (pick_id, vote_seq)`, in
  0086; **C4 allocates the next sequence while holding the pick row `FOR UPDATE`** in the documented order (the C tail's
  last table, before the vote INSERT — an own-row insert) **and reads the greatest sequence as current**.
- (C) a trigger forcing `created_at` to increase per pick — it would refuse a second vote under a frozen clock.
- **Recommendation: (B), in the critique's form. Default: (A), the spec's columns** — build (B) only if OR-4 is ruled
  before the build reaches P2. Left for C4, (B) becomes a migration C4 does not own. **Not applied [c3]:** the critique
  asked for (B) as a BLOCKING fix; it is a design choice the spec leaves open, so under the Opus standing ruling it is
  listed here for ruling, and no `vote_seq` column is in the DDL of §2.2 until one is recorded.

**OR-5 — `provenance_records.basis` and `.entitlement`.** phase-C §9 says basis values "**include**" five names
(`OPERATOR_ATTESTED`, `LICENSED`, `INTERNAL_METHOD_CREDITED`, `SUBSCRIPTION_TERMS`, `REUSE_WITH_LINEAGE`) and §2
describes `entitlement` in prose only; neither vocabulary is closed by the spec, and a CHECK on an applied migration is
never edited.
- `basis` — (A) a closed CHECK over **nine** values: the five names plus the `Provenance` enum (`S/contracts/enums.py:28`
  — `FAKE_SYNTHETIC`, `LIVE_PROVIDER`, `DERIVED_LOCAL`, `ORIGINAL_FIXTURE`, `LICENSED`), which is what an asset's row
  carries; (B) free `text`, the vocabulary in the typed contract only.
- `entitlement` — (i) a jsonb object mirroring the two decision flags of `rights_registry` plus one
  (`commercial_use`, `output_release_allowed`, `credit_required`): no new vocabulary; (ii) a closed text vocabulary
  C1 would have to invent; (iii) free text.
- **Recommendation: (A) with (i). Default: (A) with (i)**; under (B) or (iii) the DDL loses a CHECK and nothing else
  moves.

**OR-6 — What "rights/provenance CHECK plumbing" in the `C-8` row means.**
- Reading at `644c96f`: no rights or provenance CHECK needs DDL for C — every rights subject C names is already in
  `rights_registry.subject_kind` (`M/0006_registries.sql:39`), and the provenance CHECKs are C-5's own columns.
- (A) nothing beyond the two queue CHECKs — this note's DDL; (B) the orchestrator names the CHECKs it meant.
- **Recommendation: (A). Default: (A)**, recorded on the register's CD1 row.

### Opus rulings on OR-1..OR-6 and the LO-1 prerequisite (29 Nov 2026 ~02:30Z, operator full autonomy) — ALL RULED, build these

- **OR-1: (A)** — `v3_cast_documents` DDL rides in the `C-1` file (0085), ahead of `cast_pick_items`.
- **OR-2: (A)** — CD4 belongs to C3, CD3 to C9; C1 builds neither and pins both absent, naming their owners.
- **OR-3: (A)** — no `CONTRACT_VERSION` bump in C1 (the B1 reading); `test_version_file` unedited.
- **OR-4: (B)** — `vote_seq bigint NOT NULL`, `CHECK (vote_seq >= 1)`, `UNIQUE (pick_id, vote_seq)` in the `C-2` file
  (0086); the current selection is the greatest `vote_seq`; C4 allocates it under the pick row lock. C1 pins the
  column, the constraints and a frozen-clock test (two votes, one instant, the later `vote_seq` wins).
- **OR-5: (A) with (i)** — `basis` a closed CHECK over the nine values; `entitlement` jsonb with the three flags.
- **OR-6: (A)** — nothing beyond the two queue CHECKs; recorded on the register's CD1 row.
- **LO-1 prerequisite (the V1 `create_lock` inversion, brief fact 29 / Step 0 item 4): C1 carries the correction
  itself** (the brief's "one other way"; recorded in `DECISIONS.md` 29 Nov). P0.5 is two commits, in order:
  (1) the B6 carry-over (if `chains/b6/CHECK.md` leaves BLOCKING open; otherwise none), then (2) the V1 lock-order
  correction — `IdentityLocks.create_lock` locks the season's episode set in ID order **before** the member prelock on
  `reference_versions` — with its own red-then-green two-episode case under the enforce-mode tracer.
  `C1_SOURCE_BASE` is commit (2); Step 0's tracer check re-runs on it before P1 and the build stops if it still fails.
  Why not a separate round first: the fix is two statement moves on one function; C1's own verify (`make check` + V1
  pilot), Codex review and check cover it, and a separate chain would add a full review cycle to the critical path.

**Defaults under a spec delegation — not open.** The per-candidate record's physical home: phase-C §4 says "the C1
note pins its physical home", and §2.6 (d) pins it (two columns on `reference_versions`, in C-7). Listed here so the
critique sees the pin and can overrule it before the build. C1's own defaults, each with its alternative in §13: the
`selection_mode` CHECK, `audition_vote_id NOT NULL`, the nine-kind reading of "the extended set", the file names, the
sub-rank numbers and the document field lists. **The critique has since corrected six of this note's own v0.1 choices
— [c4], [c6], [c7], [c10], [c11], [c12] — each applied under the standing ruling, each with its rejected alternative
added to §13. One critique item is a design choice the spec leaves open and is held for ruling: the vote order key,
OR-4 [c3].**

## 15. Traceability

| source | where |
|---|---|
| phase-C §13, C1 row: "Records + migrations `C-1`, `C-2`, `C-4..C-8`" | §1, §2 |
| phase-C §13, C1 row: "§2.1 mapping + §2.2 crossing register (CD6's deferred note + CD7–CD10) delivered" | §3, §4 |
| phase-C §13, C1 row: "V3 reference-kind/lock-body/lock-view contracts + workflow-aware readers/builders (CD2, PC-2)" | §5.3, §5.4, §7 |
| phase-C §13, C1 row: "contracts bump; `CastV3Store`; V1/V2 artifact byte-identity" | §5.7; §6; §8 |
| phase-C §14 C-T1, clauses a–h | §10 |
| phase-C §1 item 8 (the relaxation), item 13 / PC-14 (scope), item 1 (new modules, V2 shapes reused) | §2.6; §5.1, §6; §5.2 |
| phase-C §2.2 CD1–CD10; the standing rule | §4 |
| phase-C §4 "the C1 note pins its physical home" | §2.6 (d), §14 |
| phase-C §13 "Real migration numbers allocated in the C1 note…; applied migration bytes are never edited" | §0, §1 |
| LOCK-ORDER v1.4.1 §2 rank 4 (C tail), §3, §5 (K4), §7 (registry growth) | §9 |
| DECISIONS "Phase C" (OC-C4: CD6 deferred; OC-C3: the helper stays in C9; OC-O1) | §0, §4.1 (CD6, CD9), §5.5 |
| B1 §1–§2, §4, §5, §8 (the pattern mirrored) | throughout |
| phase-C §7 PC5-5 (each shortlist snapshot stores the ranked catalogue payload + hash) and PC5-3 (the tagged `other:<audition_vote_id>` identity); §3 ("does not estimate or zero-fill"); §2.2 CD6–CD10 | §5.2; §2.2; §5.2; §4.1 |
| [`codex-c1-brief-critique.md`](codex-c1-brief-critique.md) — 12 BLOCKING, 1 SHOULD-FIX | the `v0.2 critique applied` paragraph; tags `[c1]`–`[c13]` |

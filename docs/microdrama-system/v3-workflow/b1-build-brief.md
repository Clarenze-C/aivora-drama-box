# B1 build (GLM): V3 story records, stores, prompt registry, and the B contract base

Orchestrator: Opus, 23 Nov 2026.
- **Base:** the `feat/v3-m0m4` head (Phase A complete + T031 R5), in a fresh worktree the launcher
  created for you. **HEAD is the head the launcher recorded; read it with `git rev-parse HEAD`** and
  put that SHA on the report's first content line. (At brief time that head was `6ab70b9` — the
  merge of `feat/microdrama-m0-m4` into the v3 tree at `aeea612`; if your `git rev-parse HEAD`
  differs, the launcher's head wins — record it, do not "fix" it.) The migration tail there is
  `0070_v3_cards_duplicate_flag.sql` — B1's block starts at **0080**.
- **The design note exists.** `B1-design-note.md` v0.4 is B1's design: Codex round-1 (B1-1..B1-12)
  and round-2 (B1R2-1/B1R2-2) applied, r3 verified, updated by spec v0.7 (OB-1/OB-2/OB-3/OB-5/
  OB-6/OB-8/OB-9/OB-12/OB-13/OB-14). **No separate critique step.** The note is the build's
  authority: pin every DDL detail, test home and derivation it leaves open **in the note**, keeping
  it current as the build proceeds (update before every commit; the orchestrator commits it), and
  list **each such edit** in the report under "Design-note edits". If anything proves impossible
  against the code, stop at a red test and record a finding — never redesign phase B, never weaken
  an acceptance test, never reopen A1's note or build.
- **Risk:** B1 widens the enforced contract surface (new CHECK vocabularies, new guards, a
  runtime `claim` change, the `contracts.v3_story` classification) while the V1/V2 surface must
  stay **byte-identical** and A1's gate behaviour must not move (D2: A1's existing gates admit
  only `target = None`, by enforcement). The no-drift oracle is byte-identity against `9757d42`
  (below), not structural comparison.
- **Scope: B1 only.** B2–B5 own every handler, command effect, prompt text and edge activation;
  the extension flow, intake replacement and `edit_tier` are post-pilot B7. See "Not in B1".

## Step 0 (before any code)

1. Read the requirement list below fully.
2. **Re-verify the code anchors at YOUR base** (Build-readiness (10), OB-9): the note's anchors
   were verified at `a34a9ff`/`9757d42`; sweep them at your HEAD (grep the symbol, then Read the
   lines — never bulk-read), and record every drift line in the report's "Anchor drift" section.
   The OB-9 sweep already fixed `runtime.py:245/:259 → :412`, `jobs.py:676 → :1066` and
   `S/config.py:42 → :43` in the docs — your sweep covers what remains.
3. **Re-audit the migration tail** (below, "Migrations"). If 0080 is taken: **stop with NEEDS
   RULING** — report it, say it in the final message, build nothing.
4. Write `b1-build-REPORT.md` (see "Report") with a "Resume here" section before your first
   commit; update it before every commit.

## The requirement (read fully, in this order)

All in `/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/` unless named otherwise.
`S/` = `microdrama/src/microdrama/`, `M/` = `microdrama/migrations/`, `X/` = `microdrama/tests/`
(read code by range: grep the symbol, then Read the lines).

1. **`phase-B-spec.md` v0.7 (ACCEPTED)**: §11's **B1 row** and its prerequisites; §2 (records,
   identity, versioning, the generation-round identity PB-2, the record table); §2.1
   (`EpisodePackV3`); §2.2 (`V3ProductionLimits` + vocabularies — **episode numbers 1–8999,
   ≥ 9000 refused**, OF-3); §2.3 (field mapping, the reader, the consumer order); **§2.4 D1–D5
   as now pinned** (D5's "Mechanism (pinned)" is B2's to build — B1 registers it); §5.4
   (`v3_episode_story_bindings`, both fences); §7.1 (only the work-identity formulas B1's
   registrations carry); §7.3–§7.4 (the prompt registry PB-6 and the call/fence rules later
   packages ride); §9 (command rows — their effects are B2/B5's); §12 **B-T1 and B-T2** (B1's
   only gates); §13 (O-B1..O-B6 resolved); §20 (finding map + "Deferred after the pilot" — B7's
   list).
2. **`B1-design-note.md` v0.4 in full** — your main input. §0/§1 (scope, migration allocation),
   §2.1–§2.6 (namespace, four DDLs, models, store, registry, bindings), §3 (field mapping),
   §4 (reader + the pinned guard table + the shared fixture), §5 (D1..D6 register), §6 (job
   registrations + the claim contract, B1-11), §7 (command rows), §8 (transaction/lock audit),
   §9 (acceptance), §10–§13.
3. **`phase-b-v07-REPORT.md` "Build readiness" (1)–(10)** — binding. Points (2), (7), (8), (10)
   are B1 steps (below); points (1), (3)–(6), (9) are NOT in B1 (below).
4. **`LOCK-ORDER.md` v1.4.1**: LO-1..LO-6, §2 ranks (#2a/2b, #4, #5; L2 leaf last), **§3's
   (v1.4, B) guard row** (`v3_story_documents`, `v3_episode_story_bindings`, the B-2
   generation-round rows — guarded by the owning season's L27; `v3_llm_prompts` unguarded,
   standalone short transaction), §7 (the tracer). Cite ranks; never edit the file (below).
5. **`DECISIONS.md` §"Phase B: Opus review rulings (operator, 22 Nov)"** — OB-12/OB-13/OB-14
   cuts, OB-15 keep, OB-16 mechanism, the branch ruling Phase B builds from.
6. **A-phase notes the B1 note cites** (for the cross-references, not to reopen): A1 v1.4 §2–§6,
   §7, §9; A2 v1.3 §2.2, §4, §11 OQ-2; A3 v1.3 §2.1–§2.2, §5.2; phase-A §1, §6; phase-A0 §5.1.
7. **The code surface at YOUR base** (anchors from the note; re-verify per Step 0):
   `S/story/v2_store.py:17/:50-56/:65/:70` (the record rules B1 mirrors — and the seed-0 advisory
   + document-row FOR UPDATE B1 **drops**, OB-2); `S/contracts/v2.py:45-85/:87` (V2Record, hash
   verify), `:206/:213/:276/:284` (the reused shapes), `:353/:361`, `:773` (PromptManifest —
   unchanged), `:1041` (read_v1_manifest); `S/contracts/season.py:213/:313/:333/:339/:346/:358/:366`;
   `S/contracts/primitives.py:54`; `S/contracts/build.py:41-44/:139` (the classifier + manifest
   loop B1 extends — B1-2); `S/contracts/examples.py:694` (V2_VALID_BUILDERS);
   `S/contracts/jobs.py:69` (JOB_SPECS); `S/contracts/enums.py:242` (PRODUCTION lane);
   `S/contracts/v3.py` (A1's `RevisionTargetKind`/`V3DecisionCommand` — grep the symbols);
   `S/workers/runtime.py:237-241` (NO_HANDLER), `:412`; `S/core/jobs.py:429-438/:478/:1066`;
   `M/0001…sql:78` (semantic_key UNIQUE); `S/core/v3_tracks.py:84/:852/:1046-1084` (read-only —
   B2's edges and extraction); `S/scheduling/service.py:199`; `S/persistence/migrate.py`
   (checksum discipline); `S/testing/seed.py`; and every §4 guard-table callable. Tests:
   `X/integration/persistence/test_migrations.py` (`EXPECTED_TABLES` :32), `…/test_schema_catalog.py`,
   `tests/lock_tracer.py` + `X/integration/v3/test_lock_order.py`,
   `X/integration/v3/test_discriminator.py`, `X/contract/contracts/test_generated_contracts.py`,
   `X/conftest.py`.

If anything is impossible against the code, stop at a red test and explain it in the report. Do
not redesign phase B.

## What B1 is (and is not)

- **Migrations B-1..B-4 (expected 0080–0083)**: `v3_story_documents` (+ guards, slug CHECK,
  current-row partial unique index, B1-1 immutable-all-but-`current`), the `v3_generation_rounds`
  counter, `v3_llm_prompts`, `v3_episode_story_bindings` (both fence columns, PB-10).
- **`S/contracts/v3_story.py`** (new): `STORY_V3_NS`, the `V2Record`-mirroring envelope
  (validity window retained — B1-9), the ten record models of note §2.1/§2.3, typed `BeatEffect`
  union (PB-12/PB5-5 — `debt_id` reuses the ledger's `PayoffDebt.debt_id`, nothing added to it),
  `ContinuityStateV3`'s `source_pack_version`/`source_pack_sha256` (PB-9), the ledger-validator
  sibling, and **`V3ProductionLimits`** (20–30; 120 s band 105–135 s; ≤5 speakers/episode
  counting off-screen; ≤2/beat; 3–6 briefs; 3 distinct `location_key`s; the closed 6-value
  emotion enum; **episode numbers 1–8999, ≥ 9000 refused** — readiness (7)).
- **The contract bump (B1-2)**: `contracts.v3_story` joins the classifier and the manifest loop;
  `schemas/v3` + `examples/v3` with their own manifest; validation discovery learns them;
  `V3_STORY_VALID_BUILDERS` beside `V2_VALID_BUILDERS`; **V1/V2 generated bytes stay
  byte-identical** (the frozen-baseline test extended to the B1 diff).
- **`StoryV3Store`** (`S/story_v3/store.py`): record rules mirrored, locking **not** mirrored —
  **no advisory lock, no document-row FOR UPDATE** (readiness (2), OB-2); runs on the caller's
  transaction under the held scope-track lock; consecutive versions; hash re-verified on read;
  the slug↔model registry. Plus the generation-round lazy create and the race-free advance
  (`UPDATE … SET generation_round = generation_round + 1 RETURNING` under held #2).
- **The prompt registry mechanics**: canonical encoding (UTF-8, NFC, `\n`; hash **calculated**,
  never hand-written — B1-12), idempotent registration with full-row byte-compare refusal,
  `resolve_prompt(tx, prompt_id, version)` re-verifying text/hash on every read. **No prompt
  texts** — B2–B5 own those (`owner_package` CHECK admits only them).
- **The compatibility reader** `read_episode_story` (`S/story_v3/reader.py`, note §4): the
  version-tagged view; `v3` resolves through the current-`content_revision` binding with exact
  pack ID/version/hash verification and the expected scope derived through the STORY LOCK
  approval (B1R2-2 — season **and** extension bindings tested); `v1` prefers a qualifying V2
  pack; no fallback on a corrupt selected record.
- **The `WORKFLOW_MISMATCH` guards** (C-M10): one pinned guard site per note-§4 consumer — new
  module guards exactly at the note's table, A1's existing guards untouched — plus the shared
  fixture `X/integration/v3/guard_inventory.py` (two enumerations, B1-3; direct calls with V3
  episodes lacking legacy documents, B1R2-1).
- **D2** (note §5): `RevisionTargetKind` + the five wire values; `V3DecisionCommand.target`
  optional and typed; validators requiring the proposal target on LOCK Approve and rejecting
  any non-null target on combinations that define none — A1's behaviour unchanged.
- **The five `story_v3.*` job registrations** (C-M20) + input models + semantic-key formulas +
  round allocation (B1-6), and the **claim-boundary skip** (B1-11): the immutable deployment
  handler-availability set passed into `JobService.claim`; unavailable B1-registry types are
  excluded before candidate row locking; V1 `NO_HANDLER` byte-identical.
- **The lock-tracer registration** (readiness (2), OB-2c): `tests/lock_tracer.py` registers
  `v3_story_documents`, `v3_episode_story_bindings` and the B-2 generation-round rows as
  **L27-guarded (not LEAF, not unregistered)**; `v3_llm_prompts` unguarded (standalone short
  transaction).
- B1 is **not**: anything in "Not in B1" below.

## Packages (commit each one; never amend)

B-T1/B-T2's clauses map to packages as marked; the report carries the full clause → test
mapping. Test files are named here; any split or rename is a recorded deviation pinned in the
note first. **Targeted tests only while working; the full suites run ONCE, at the end** ("Test
rules").

- **P1: migrations B-1..B-4 + catalog + tracer rows.** The note's four DDLs at their re-audited
  numbers; the §1 guard pattern everywhere (`md_forbid_mutation`, TRUNCATE refusal, the
  integer-number DO loop, `md_immutable_columns` per table); `EXPECTED_TABLES` + the fresh-create
  tail assertions in `X/integration/persistence/test_migrations.py`; the catalog tests then cover
  the tables automatically; the tracer rows above. Include the **populated V1+V2 upgrade test**
  (B-T1's migration half): seed per C-N15 through `S/testing/seed.py` + the committed
  `V2_VALID_BUILDERS` with historical values (`duration_target_ms = 240_000`; a V1 season with
  `expected_episode_count = 6`), migrate through B-1..B-4, assert every V1/V2 record still
  validates under its own schema, recomputed hashes byte-identical, no row deleted or rewritten,
  applied-migration checksums unchanged; and the **direct-SQL DDL cases** (B1-1): UPDATE on each
  frozen `v3_story_documents` column fails, the `current` flip succeeds, INSERTs with a missing,
  null or non-string `schema_version` fail. Tests: `X/integration/persistence/test_migrations.py`
  (extended; the new upgrade case), `…/test_schema_catalog.py`, `X/integration/v3/test_lock_order.py`
  (the L27 classifications). **B-T1 (migration clauses) + B-T2 (DDL clauses).**
- **P2: `S/contracts/v3_story.py` + `V3ProductionLimits` + the contract bump.** Everything in the
  second and third "is" bullet above. The **no-drift oracle** (readiness (8), OB-10): with the
  bump applied, `git diff --exit-code 9757d42 -- microdrama/src/microdrama/contracts/season.py
  microdrama/src/microdrama/contracts/v2.py microdrama/src/microdrama/contracts/primitives.py`
  (from the worktree root) is **empty**, and the regenerated V1/V2 schema artifacts are
  byte-identical — assert it by extending A1's frozen-baseline coverage in
  `X/contract/contracts/test_generated_contracts.py` to the B1 diff, plus the disjointness
  assertions (no `v3_story` model or example under V1/V2). Tests: new
  `X/contract/contracts/test_v3_story_contracts.py` (validators: the 180_000 ms and 10-episode
  rejections, **≥ 9000 refusal**, out-of-enum emotion, speaker/location/brief limits, hash/seal
  round-trip, examples + negatives) + the extended generated-contracts cases + `make
  contracts-check`. **B-T2 (version-selection + classification clauses) + B-T1 (contract-drift
  clauses).**
- **P3: `StoryV3Store` + the generation-round store.** The store discipline per note §2.2 (no
  advisory lock, no document-row FOR UPDATE — readiness (2); consecutive versions under the
  caller's held scope lock; duplicate `(type, id, version)` refused; hash re-verified on read)
  and the round store's lazy create + advance. Tests: new
  `X/integration/v3/test_story_v3_store.py` (append/version/current-flip/hash-refusal cases; the
  round monotonicity and the no-reset rule). **Prepares B-T3 (not gated here).**
- **P4: the prompt registry mechanics.** Registration, canonical encoding, calculated hash,
  byte-compare refusal, version-pinned `resolve_prompt` with read-time re-verification. Tests:
  new `X/integration/v3/test_v3_llm_prompts.py`. **Prepares B-T6's `prompt_ref` clause.**
- **P5: the compatibility reader.** `read_episode_story` per note §4. Tests: new
  `X/integration/v3/test_episode_story_reader.py` (the `v3` binding-resolution + scope/ancestry
  cases against **both season and extension bindings** (B1R2-2); `v1`-prefers-V2-pack; corrupt
  selected record → `Conflict`, never fallback). **B-T2 (reader-selection clauses).**
- **P6: the module guards + the shared fixture.** The new module guards exactly at note §4's
  pinned sites (B1-3/B1R2-1: inside entry transactions, before legacy-document reads or early
  returns; `tx`-less entries open an explicit workflow-check transaction first; generic
  persistence entries get the ancestry-validated scope); `X/integration/v3/guard_inventory.py`
  with both enumerations; every entry-table site refuses a V3 episode (no legacy documents) with
  `WORKFLOW_MISMATCH` while V1 rows pass unchanged. Tests: the new fixture module + new
  `X/integration/v3/test_guard_sites.py`; A1's `test_discriminator.py` imports the fixture and
  stays **unedited** (any edit is a listed shared-registry row). **B-T2 (guard-enumeration
  clauses).**
- **P7: the D2 contract delta.** `RevisionTargetKind`'s five values with explicit wire values;
  `V3DecisionCommand.target`; the validators (proposal target required on LOCK Approve; non-null
  rejected wherever undefined — A1's gates admit only `None`); the target-ID uuid5 derivations;
  regenerated `schemas/v3`. Tests: new `X/unit/contracts/test_v3_decision_targets.py` (grep
  `V3DecisionCommand` in `X/` for A1's existing cases — extend beside them if that is the note's
  pinned home, never weakening one) + `make contracts-check`. **Registers D2; B-T2 needs the
  regenerated schemas green.**
- **P8: job registrations + the claim-boundary skip.** The five `JOB_SPECS` entries + input
  models (frozen intake ref, `generation_round`, `round` per B1-6's allocation,
  `expected_content_revision`, `track='planning'`, `paid=False`, PRODUCTION lane) and the
  semantic-key formulas; the `claim` change per note §6 (immutable handler-availability set,
  exclusion **before** candidate row locking, V1 `NO_HANDLER` byte-identical). Tests: new
  `X/integration/v3/test_story_v3_claim_availability.py` (B1-11's (a) skip-to-runnable, (b)
  untouched attempts/events, (c) claims after install) + the registration/validation cases.
  **B-T2 (claim-availability clauses). Prepares B-T3.**
- **P9: B-T1/B-T2 end to end + V1-unchanged sweep.** One named test per clause not already
  covered; the no-drift oracle re-run on the final tree (the `git diff --exit-code 9757d42`
  command + the regenerated-artifact comparison); the D2/A1-behaviour re-proof; `make lint` +
  `make contracts-check` green; the report's clause → test mapping complete. **B-T1 + B-T2,
  every clause named.**

## Not in B1 (do not start these)

Build-readiness points owned by B2–B5, and the spec's cuts:

- **(1) The D5 completion seam** — `CompletedInTransaction(job_id)` and
  `JobService.finish_in(tx, …)` with the pinned v1.4 chain — is **B2's** (then B3/B4/B5's
  joins). B1 registers the delta (note §5 D5 row) and creates only what it persists into.
- **(3) The step-input `prompt_ref` pin** (`{prompt_id, version, text_sha256}`) and B-T6's
  byte-for-byte re-render oracle — **B2–B5**, with their calls. B1 ships the registry and
  `resolve_prompt` only.
- **(4) Planning-edge activation** — `IDEA → PROPOSED` (B2), `LOCKED → BIBLE` (B3),
  `BIBLE → PLANNED` (B5) in `AVAILABLE_PLANNING_EDGES` (`S/core/v3_tracks.py:84`). B1 touches
  no edge.
- **(5) `create_v3_season_in`** — extracted in **B2** from `create_v3_season`'s inner action.
- **(6) The CD7 `cast_v3.enter_casting` enqueue** at STORY LOCK Approve — **B5** (C registers
  the type).
- **(9) B-T5's restricted-role mechanism** (OB-16(a)) — **B4**.
- Also not B1's: any command handler or route (B2/B5 — §9's rows ship their effects); any prompt
  text (B2–B5); any job handler (B2–B5); the UI (B6); the extension flow, `replace_v3_intake`,
  the standalone `edit_tier`, B-T11 and migration B-5 (**post-pilot B7**, §20); any consumer
  migration (D/E/F own their moves to the V3 reader — B1 only adds the guards); any edit to
  `LOCK-ORDER.md`, `v2_contract_documents`, the V1/V2 contract modules, or any applied
  migration byte.

## Migrations

**B1 owns 0080–0083 only** (B-1..B-4: `0080_v3_story_documents.sql`,
`0081_v3_generation_rounds.sql`, `0082_v3_llm_prompts.sql`,
`0083_v3_episode_story_bindings.sql` — symbolic numbers resolved at build time; purposes and
order fixed). Re-audit the tail at your base first (`git ls-files microdrama | grep -E
'migrations/[0-9]' | sort | tail -3`) and record it in the report. **If 0080 is taken, stop with
NEEDS RULING** — do not renumber, do not allocate elsewhere. D2 needs **no** SQL file (OQ-1
ruled: contract code + regenerated `schemas/v3` inside B's range; no empty-purpose migration).
B-6 (0084) is B5's; B-5 is cut with the extension branch (B7's). **Applied migration bytes are
never edited** — everything below 0080 is untouchable. A fifth migration only if the note forces
it, and the report explains why.

## Lock rows and shared registries

- **No `LOCK-ORDER.md` edits.** v1.4.1 §3 already carries the (v1.4, B) guard row covering B1's
  three guarded tables, and OB-1's chain uses existing ranks only. If any B1 transaction cannot
  be expressed in v1.4.1's ranks/guards, that is a red test + finding; **propose the row in the
  report** under "LOCK-ORDER proposals" (expected: none — say so explicitly).
- **Shared test files** (every edit listed in the report under "Shared-registry edits"):
  `X/integration/persistence/test_migrations.py` (`EXPECTED_TABLES` + the version-head sites),
  `tests/lock_tracer.py` (the L27 rows — the tracer module, with `test_lock_order.py` asserting
  the classifications), `X/contract/contracts/test_generated_contracts.py` (the frozen-baseline
  extension), `S/contracts/v3.py` (A1's module — B1's D2 delta, listed with its rows),
  `S/contracts/build.py` + `S/contracts/examples.py` (the classification/registry extension).
  `X/integration/v3/test_discriminator.py` must stay unedited.

## Where you work

Worktree `/root/AIVORA/drama-box/.scratch/b1-records`, branch `feat/b1-records`, created by the
launcher from the `feat/v3-m0m4` head. HEAD is that head; do not rebase, merge or move the branch.
- Commit on top. Never amend. If `microdrama/.venv` is missing, create the same symlink the
  other worktrees use (→ `/root/AIVORA/drama-box/microdrama/.venv`) and never stage it.
- **No stash** (shared stacks across worktrees); WIP goes in scratch-branch commits
  (`wip/b1-p<N>-red`), restored onto the build branch.
- **Resume:** write `b1-build-REPORT.md` first, with a "Resume here" section, and update it
  before every commit. If it exists, resume from it. The report lives in the main checkout's
  `v3-workflow/`
  (`/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/b1-build-REPORT.md`); you do not
  commit it, and you do not commit `B1-design-note.md` or any other doc.

## Test rules

- **Tests first.** Before each implementation, record a red line per test, using a WIP commit
  on a scratch branch, **never a stash**. Record the exact node ids.
- **While working:** only the targeted tests — the new tests named above plus the test files of
  the code you touched (the migration packages always include
  `X/integration/persistence/test_migrations.py`; the guard package includes
  `X/integration/v3/test_lock_order.py`; the contract packages include
  `X/contract/contracts/`). After a fix, re-run the failing tests, not the suite.
- **Once, at the end:** `tests/unit` **split by directory** (under load a whole directory can
  run ~an hour; keep each command under 10 minutes; split by file if one directory still
  exceeds it), then `tests/integration/pipeline`, then `tests/integration/v3`, then
  `tests/contract`, then `make lint` + `make contracts-check`. Each command under 10 minutes
  (split further if needed). Do not run the full `make check` or V1 `make pilot` — the chain's
  verify runs them (the spec's "V1 pilot green at every B gate" is the orchestrator's gate); you
  prove the suites.
- Real PostgreSQL (ephemeral, the standard `X/conftest.py` fixtures; loopback stays open under
  the network guard). The offline env vars (`MICRODRAMA_EXECUTION_MODE=OFFLINE_MOCK
  MICRODRAMA_PAID_REQUESTS_ENABLED=false MICRODRAMA_CLOUD_RESOURCES_ENABLED=false
  MICRODRAMA_PUBLIC_ACTIONS_ENABLED=false`), `env PATH="/usr/sbin:$PATH"`,
  `systemd-run --scope -p CPUQuota=45% --quiet`, and
  `--basetemp=/tmp/claude-0/b1-basetemp`. No interactive pytest flags. `make lint` before
  every commit (unmasked — never `make lint | tail`). `make contracts-check` after every
  contract-touching commit.
- **Offline only. No paid call, no cloud resource, no public action — in code and tests
  alike.** No pushes, merges, service restarts or deletions (`rm`). Never print environment
  variables, keys or tokens. No domain or deployment actions. `rm` is refused by the chain's
  safety path.
- At the z.ai limit or a 429: stop clean, commit green work, and update "Resume here".

## Report

`/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/b1-build-REPORT.md`, containing:
- the base SHA (`git rev-parse HEAD` at start) and a status table per package (commit);
- red and green lines with exact node ids;
- **the B-T1/B-T2 clause → test mapping** — every clause of both, each naming its file and
  cases;
- **the migration tail re-audit** and the four receipts (0080–0083);
- **Design-note edits** — every place the build pinned something `B1-design-note.md` left open;
- **LOCK-ORDER proposals** (expected "none" — say so explicitly, or the rows);
- **Shared-registry edits** (every file + row);
- the anchor drift found re-verifying this brief's line refs (Step 0);
- deviations; findings (anything B1 needs from the spec, the note or A-phase that they lack);
  pending-ruling items; "Resume here".

Top marker when done (its own line within the report's first 12): `B1: ALL PACKAGES DONE`.
Final message: one line per package (commit and what it proved), then the final test counts.

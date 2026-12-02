# Draft the C1 design note, the C1 build brief and its chain file (doc job, no code)

Orchestrator: Opus, 28 Nov 2026, under the operator's full autonomy ("finish Phase B and proceed with Phase C").
Phase C is spec v0.5 (`phase-C-spec.md`, 19 Nov, operator rulings in `DECISIONS.md` "Phase C").

C1 is Phase C's first package: records + migrations `C-1`, `C-2`, `C-4..C-8` (`C-3` dropped), the §2.1 mapping, the
§2.2 crossing register, the V3 reference-kind / lock-body / lock-view contracts and workflow-aware readers/builders
(CD2, PC-2), the contracts bump, `CastV3Store`, and V1/V2 artifact byte-identity. Gate: **C-T1**. The spec marks C1
**"Critiqued first (migrations + the crossing register)"**: after you, one Codex critique reads your note and brief,
and a revise step applies it.

C1 builds on **B6**, Phase B's last package. B5 and B6 are not shipped yet; the launcher creates C1's worktree from
B6's shipped head. Phase B's accepted briefs (`b4-build-brief.md`, `b5-build-brief.md`) and code are your references.

**You write no code, launch nothing and commit nothing.**

## Read (by range; grep first)

- **`phase-C-spec.md` v0.5:** the header change log; §2 (records, symbolic migrations `C-1…C-8`, the `C-7`
  `identity_locks` relaxation), §2.1 (mapping), §2.2 (crossing register: CD6's deferred note + CD7–CD10), the CD2
  row (§3 or wherever `CD2` is defined), §13 (build packages; the C1 row and "Real migration numbers allocated in the
  C1 note after re-auditing the tail. Applied migration bytes are never edited."), **C-T1** and every line citing C1
  or C-T1, and "Deferred after the pilot".
- **`DECISIONS.md`:** the "Phase C" operator rulings (19 Nov: OC-*, OC-C1..OC-C4), and every 24–28 Nov entry.
- **`opus-review-phase-C.md`** and `phase-c-v05-REPORT.md` (its build-readiness notes that belong to C1).
- **`LOCK-ORDER.md` v1.4.1** (K4 shipped before Phase C): every row a C1 migration or store touches.
- **The code at the newest Phase B worktree, read only:** `/root/AIVORA/drama-box/.scratch/b5-lock` (B5 building; if
  `/root/AIVORA/drama-box/.scratch/b6-tabs` exists, use it). Grep `microdrama/migrations/` for the tail (B1 owns
  0080–0083, B5 owns 0084; B6 owns none) and how B1 and B5 tested their migrations; grep the `identity_locks`
  definition (0002) and every reader/writer of it; grep the V1/V2 artifact builders C1 must keep byte-identical.
- **Templates:** `b5-build-brief.md` (section order, Step 0, lessons, "What the next package needs"),
  `B5-design-note.md` (note shape), `chains/b5.toml`.

## Write

### 1. `/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/C1-design-note.md` (v0.1, main checkout, not committed)

The note Codex critiques. It pins, with file:line anchors verified at the B5 worktree:
- **Migration numbers:** re-audit the tail and allocate real numbers to `C-1`, `C-2`, `C-4..C-8` (expected to start
  at 0085; verify). Each migration: tables/columns/constraints/triggers, the populated V1+V2 database it must apply
  on, and its down-path policy (match the repo's). Applied bytes of earlier migrations are never edited.
- **`C-7`:** the `identity_locks` NOT-NULL relaxation for V3 rows only and the version-aware CHECK/trigger, with the
  V1 invariant C-T1 keeps (V1 rows still require `source_episode_id` + `release_package_hash`).
- **The §2.1 mapping and the §2.2 crossing register** (CD6 deferred note + CD7–CD10) as tables a builder can follow.
- **Contracts:** the V3 reference-kind, lock-body and lock-view types, the workflow-aware readers/builders (CD2,
  PC-2), the contracts version bump, `CastV3Store`'s interface and transactions, and the lock rows each takes.
- **Byte-identity:** which V1/V2 artifacts must stay byte-identical and how the test proves it.
- **What C2 needs from C1.**
- A `## Open rulings` heading for anything the spec leaves undecided (options + your recommendation). Do not decide
  design questions the spec leaves open.

### 2. `/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/c1-build-brief.md`, in the shape of `b5-build-brief.md`

- **Worktree:** `/root/AIVORA/drama-box/.scratch/c1-records`, branch `feat/c1-records`, created by the launcher from
  B6's shipped head. The builder records `git rev-parse HEAD` as the base.
- **Step 0, before any code:** re-verify every anchor in the brief and the note at the base (B5/B6 may have moved
  them) and record drift in the report; read B5's and B6's review files (`chains/b5/` and `chains/b6/`: `REVIEW.md`,
  `FIX1_FINAL.md`, `CHECK.md` if they exist) and mirror their findings as lessons; a design change is
  `NEEDS RULING` (stop that package, continue with packages that don't depend on it).
- **P0.5 — carry-over, one commit before P1:** every BLOCKING finding still open in `chains/b6/CHECK.md` if it ends
  NO-GO (ship-and-card leftovers). If none, P0.5 is empty and says so.
- **Packages P1..Pn,** one commit each, migrations first, each migration its own package following B1's/B5's
  migration test pattern. Map **every C-T1 clause** to a package. Name the targeted tests per package; run the full
  suite ONCE, at the end.
- **Lessons:** carry `b5-build-brief.md`'s list forward; add: applied migration bytes never edited; every new reader
  is workflow-aware (V1/V2 rows behave exactly as before); every write path holds the LOCK-ORDER rows it needs, in
  order; prompts/routes registered wherever the production app serves them.
- **Not in C1:** C2–C11 scope (derive_pick_items, generation runtime, picks, wardrobe, voices, SFX, CAST LOCK gate,
  import_cast, inspection, Tab 4 UI), anything "Deferred after the pilot", and any live/paid call.
- **Migrations:** only C1's. If C1 seems to need another, the builder stops with NEEDS RULING. **Lock rows:** a row
  LOCK-ORDER v1.4.1 lacks is proposed in the report, not added to `LOCK-ORDER.md`.
- **Report:** `c1-build-REPORT.md` in the main checkout's `v3-workflow/`, with "Resume here"; not committed. Top line
  when done: `C1: ALL PACKAGES DONE`.
- **Tests, safety, scope** as in `b5-build-brief.md`: basetemp `/tmp/claude-0/c1-basetemp`; no `rm`, no stash, no
  push; never print env or secrets; offline/mock only; change only files under `microdrama/`.

### 3. `/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/chains/c1.toml`, copied from `chains/b5.toml`

`name = "dramabox-c1"`, `cwd = "/root/AIVORA/drama-box/.scratch/c1-records"`, the new `build_brief`,
`out_dir = ".../v3-workflow/chains/c1"`, `safety_path = true`, `size = "L"`, no `review_not_before`, basetemps
renamed `c1-chain-verify-*`, `scope = ["^microdrama/.*"]`; the same verify list and order as b5 with B5's migration
command replaced by the same command for C1's migrations; marker `C1: ALL PACKAGES DONE` in `c1-build-REPORT.md`;
`tests/integration/v3 tests/contract` stays **last**. Check: `python3 -c "import tomllib;tomllib.load(open('<c1.toml>','rb'))"`.

## Final message

First line `C1 BRIEF: DONE` or `C1 BRIEF: BLOCKED` + why. Then, in under 20 lines: the migration numbers, the
package list with the C-T1 mapping, the note's open rulings, the defaults you chose.

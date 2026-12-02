# Draft the B4 build brief and chain file (doc job, no code)

Orchestrator: Opus, 24 Nov 2026. B3 is the bible package: `story_v3.bible`, the bible critic, tiers and promotion,
and `LOCKED → BIBLE`. It builds in chain `dramabox-b3` (worktree `/root/AIVORA/drama-box/.scratch/b3-bible`, branch
`feat/b3-bible`). B4's worktree is created later by the launcher, from B3's head once B3 ships. You write the two files
B4's build needs. **You write no code, launch nothing and commit nothing.** Phase B is spec v0.7, ACCEPTED 23 Nov.

## Read (by range; grep first)

- **`phase-B-spec.md` v0.7:**
  - the **B4 row** in the §11 package table (around line 719), and every section it cites:
    - `plan_episode`, continuity state, the episode critic, translation;
    - §7.1, the D5 seam's **episode-continuation joins** (the seam itself shipped in B2);
    - §7.3, the architect, translation and episode-critic prompts (PB-6);
    - C-M16;
  - **B-T5** (around line 735, the restricted DB role mechanism, OB-16(a)) and **B-T6** (around line 736);
  - §2, §2.1, §2.4 (D1–D5 as pinned), the §13 data-model rows B4 touches, and §20 (finding map + "Deferred after the
    pilot").
- **`phase-b-v07-REPORT.md` "Build readiness":** the points that belong to B4. The B1, B2 and B3 briefs list which
  points they took. Take what is left and belongs to B4.
- **`DECISIONS.md`:**
  - "Phase B: Opus review rulings (operator, 22 Nov)", especially **OB-16 (a)** (around line 400: restricted role +
    negative controls, no statement capture), OB-1 (`CompletedInTransaction` + `JobService.finish_in`) and OB-3
    (prompt replay);
  - the 24 Nov entries (B2 fix2, the Joey-method question).
- **`LOCK-ORDER.md` v1.4.1:** LO-1…LO-6, and the rows for the seam and the joins.
- **What B2 and B3 built, which B4 builds on.** Read in the B3 worktree (read only) and in the main checkout's
  `v3-workflow/`:
  - `b3-build-REPORT.md` and `B3-design-note.md`;
  - `chains/b3/REVIEW.md`, plus `chains/b3/FIX1_FINAL.md` and `chains/b3/CHECK.md` if they exist;
  - `b2-fix2-REPORT.md` and `chains/b2fix2/REVIEW.md` (the scoped check), plus `chains/b2/REVIEW.md` and
    `chains/b2/CHECK.md`.
- **B-T6 split:** B2's and B3's reports say which B-T6 clauses (LlmStep behaviour, prompt replay, the completion seam)
  already have tests. B4 owns the rest of B-T6, and every clause that concerns B4's own steps (the architect,
  translation and episode critic). List which clause goes where.
- **Templates:**
  - `b3-build-brief.md`, the latest shape: keep its section order (Step 0, The requirement, Facts at the base, Build
    readiness, What B4 is, Packages, the clause → package map, Lessons, Not in B4, Migrations, Lock rows, Where you
    work, Test rules, Report);
  - `chains/b3.toml`.

## Write

1. `/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/b4-build-brief.md`, in the shape of `b3-build-brief.md`:
   - **Worktree:** `/root/AIVORA/drama-box/.scratch/b4-episode`, branch `feat/b4-episode`, created by the launcher from
     B3's shipped head. The builder reads HEAD with `git rev-parse HEAD` and records it as the base.
   - **Design note "with the diff"** (§11):
     - Package P0 writes `/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/B4-design-note.md` before any code.
       It goes in the main checkout and is not committed.
     - It pins:
       - the `plan_episode` input/output shapes;
       - the continuity-state model and how it chains episode to episode;
       - the episode critic: default-off, on when `MICRODRAMA_V3_EPISODE_CRITIC` is set (C-M14);
       - translation;
       - how the episode-continuation joins use the D5 seam;
       - **the B-T5 DB-role mechanism** (C-M16/OB-16(a)):
         - the restricted role's name, and how tests create it without a migration;
         - which planning connections run under it;
         - the exact forbidden tables per B-T5;
         - the negative controls.
     - The builder keeps the note current and lists each later edit in the report. There is no separate critique step.
   - **Packages:**
     - P1..Pn, each with its tests named and one commit per package.
     - Map every B-T5 clause and every B4-owned B-T6 clause to a package.
     - Name the targeted tests per package, and run the full suite ONCE, at the end.
   - **"Lessons from B2's and B3's reviews" section:** explicit checks for B4's own surfaces, each a requirement with a
     test where it applies. Carry B3's lessons list forward:
     - new routes and handlers wired into the staging app;
     - the staging worker's gateway settles B4's new LLM step types and survives a worker restart (B2 fix2 F1);
     - idempotent commands;
     - Retry gets fresh LLM invocation ids;
     - `finish_in` keeps the lease-ownership check;
     - a late result for superseded content is refused only AFTER its call is polled and settled (B2 fix2 F2);
     - a mock reads structured fields, never the operator's free text (F3);
     - distinctness and validation compare substance, not ids or slot labels (F4);
     - no operator note or input is ever dropped silently (F5);
     - one prompt pin plus one logical call id always renders the same bytes (F6);
     - the inputs a critic reads are the real ones.
     - Add every lesson that B3's REVIEW, FIX1 or CHECK adds.
   - **Package P0.5 "B2 carry-over", before P1** (Opus ruling, 24 Nov 20:55Z). B2 shipped under "ship and card" with
     seven BLOCKING findings still open (`chains/b2fix2/REVIEW.md`). B4 runs on the same gateway and proposal code, so
     P0.5 fixes five of them. Each gets a red-then-green test and the smallest diff:
     - `pipeline/handlers.py:673`: replaying settled attempt 1 must never cancel the job while attempt 2 is in flight.
       Attempt 2 is polled and settled before any admission fence refuses it.
     - `story_v3/propose.py:159`: normalization must keep the digits that carry meaning (`0 survivors` and
       `10 survivors` are different stories).
     - `pipeline/mocks.py:134`: the validator rejects identical bodies, however they are titled (`Proposal I` and
       `Proposal II` do not make them distinct).
     - `story_v3/propose.py:198`: the Revise command refuses duplicate note keys within one command, before commit,
       with a clear error. No database uniqueness error.
     - `pipeline/mocks.py:131`: the mock reads the selected count from the structured field. An idea containing
       `=== END INTAKE ===` cannot truncate it.
     - **Moot, not fixed:** `propose.py:309` and `propose.py:218` (replay hash conflicts for prompts frozen under
       unreleased B2 commits). Ruling: prompt-pin replay compatibility starts at the first release, so no pre-release
       frozen request must replay. Name these two in "Not in B4".
     - One commit, `fix(microdrama): b4 p0.5 - b2 carry-over findings`. Cards #514–#516 track the five; #517 the moot pair.
   - **Migrations: B4 owns none** (§2.4: 0080–0083 are B1's, 0084 is B5's). The restricted role must come from test
     fixtures or existing grants. If B4 seems to need a migration, stop with NEEDS RULING.
   - **Out of scope:** B4's build-readiness points become explicit steps. Under "Not in B4", list B5's and B6's points and
     package rows, so the builder doesn't start them:
     - the season critic, closure revalidation, the demand list;
     - `StoryLockBindingV3`, the STORY LOCK handler and episode rows;
     - `BIBLE → PLANNED`, `reopen_v3_gate` at STORY LOCK;
     - Tabs 1–3.
   - **Anchors:** re-verify the code anchors at the base. B3 changed the story lane, `pipeline/handlers.py`,
     `pipeline/mocks.py`, `story_v3/*`, the prompt registry, and `AVAILABLE_PLANNING_EDGES`.
   - **Lock rows:** if B4 needs a row that v1.4.1 lacks, propose it in the report. Don't edit `LOCK-ORDER.md`.
   - **Report:** `b4-build-REPORT.md` in the main checkout's `v3-workflow/`, with a "Resume here" section; not
     committed. Top line when done: `B4: ALL PACKAGES DONE`.
   - **Tests, safety and scope rules** as in `b3-build-brief.md`:
     - basetemp `/tmp/claude-0/b4-basetemp`, an absolute path;
     - no `rm`, no stash, no push;
     - never print env or secrets;
     - offline/mock only.
2. `/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/chains/b4.toml`, copied from `chains/b3.toml` with:
   - `name = "dramabox-b4"` and `cwd = "/root/AIVORA/drama-box/.scratch/b4-episode"`;
   - the new `build_brief`, and `out_dir = "/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/chains/b4"`;
   - `safety_path = true`, `size = "L"` (even if b3.toml has an auto-resize comment), and no `review_not_before`;
   - basetemps renamed `b4-chain-verify-*`;
   - `scope = ["^microdrama/.*"]` unchanged;
   - the same verify list and order as b3. The marker check becomes `B4: ALL PACKAGES DONE` in `b4-build-REPORT.md`,
     and `tests/integration/v3 tests/contract` stays **last**.

Check: `python3 -c "import tomllib;tomllib.load(open('<b4.toml>','rb'))"` parses.

Final message: first line `B4 BRIEF: DONE` (or `B4 BRIEF: BLOCKED` plus why), then the package list with the B-T
mapping and any open ruling, in under 20 lines.

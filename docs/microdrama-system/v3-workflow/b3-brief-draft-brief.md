# Draft the B3 build brief and chain file (doc job, no code)

Orchestrator: Opus, 24 Nov 2026. B2 (intake, `story_v3.propose`, the LOCK handler, the D5 completion seam) is in its
post-fix verify (chain `dramabox-b2`, worktree `/root/AIVORA/drama-box/.scratch/b2-intake`, branch `feat/b2-intake`).
B3's worktree is created later by the launcher, from B2's head once B2 ships. You write the two files B3's build needs.
**You write no code, launch nothing and commit nothing.** Phase B is spec v0.7, ACCEPTED 23 Nov.

## Read (by range; grep first)

- `phase-B-spec.md` v0.7:
  - the B3 row in the §11 package table (around line 718) and every section it cites (§3.2, §4.1, §4.2 tiers +
    promotion, §5.1/§5.2 where they cite C-N9, §7.1 the D5 seam, §7.3 prompts);
  - B-T4 (around line 734), plus any other B-T the spec maps to B3;
  - §2, §2.1, §2.4 (D1–D5 as pinned), the §13 data-model rows B3 touches, and §20 (finding map + "Deferred after the
    pilot").
- `phase-b-v07-REPORT.md` "Build readiness": the points that belong to B3. B1's and B2's briefs list which points
  they took. Take what is left and belongs to B3.
- `DECISIONS.md` "Phase B: Opus review rulings (operator, 22 Nov)":
  - OB-1 pins `CompletedInTransaction` + `JobService.finish_in`; B3's bible completion uses them;
  - OB-7: B3 activates `LOCKED → BIBLE` in `AVAILABLE_PLANNING_EDGES`;
  - OB-12/13/14 are CUT, OB-15 is kept, and OB-16 is the restricted role.
- `LOCK-ORDER.md` v1.4.1 (the OB-1/OB-2 rows; LO-1…LO-6).
- What B2 built, which B3 builds on. Read in the B2 worktree (`/root/AIVORA/drama-box/.scratch/b2-intake`, read only)
  and the main checkout's `v3-workflow/`:
  - `b2-build-REPORT.md`, `B2-design-note.md`;
  - `chains/b2/REVIEW.md` (Codex's 12 BLOCKING findings on B2) and `chains/b2/FIX1_FINAL.md` (how they were fixed).
- Templates: `b2-build-brief.md` (latest shape) and `chains/b2.toml`.

## Write

1. `/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/b3-build-brief.md`, in the shape of `b2-build-brief.md`.
   - **Worktree:** `/root/AIVORA/drama-box/.scratch/b3-bible`, branch `feat/b3-bible`, created by the launcher from B2's
     shipped head. The builder reads HEAD with `git rev-parse HEAD` and records it as the base.
   - **Design note "with the diff"** (§11):
     - Package P0 writes `/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/B3-design-note.md` before any code.
       It goes in the main checkout (absolute path, like the report) and is not committed.
     - It pins the bible document shape and Joey section order, the bible critic + repair loop (C-N9: 1 initial + 2 repair
       rounds → `BLOCKED (failed)`), the tier promotion rules, and how bible completion plus its continuation run
       through B2's D5 seam.
     - The builder keeps the note current and lists each later edit in the report. There is no separate critique step.
   - **Packages:**
     - Packages P1..Pn, each with its tests named and one commit per package.
     - Map every B-T case B3 owns (B-T4 in full, both the bible and tier-promotion halves) to a package.
     - Name the targeted tests per package, and run the full suite ONCE, at the end.
   - **"Lessons from B2's review" section, written as explicit checks for B3's own surfaces.** Codex found these in B2.
     Each one becomes a requirement with a test where it applies to B3:
     - new routes and handlers wired into the staging app (`api/serve.py` `_build_app` / `build_services`);
     - the staging worker's gateway settles B3's new LLM steps (no fake that never returns);
     - idempotent commands: a resubmitted request creates nothing twice;
     - Retry of a FAILED B3 job gets fresh LLM invocation ids;
     - `finish_in` keeps the worker-lease ownership check;
     - a late LLM result for a superseded revision is refused;
     - the prompt version a job saved is the one it renders;
     - the comparison corpus or inputs a critic reads are the real ones, not empty.
   - **Migrations: B3 owns none.** §2.4: 0080–0083 are B1's and 0084 is B5's. If B3 seems to need one, stop with
     NEEDS RULING.
   - **Out of scope:** B3's build-readiness points become explicit steps. Under "Not in B3", list B4's, B5's and B6's
     points and package rows (plan_episode, the episode critic, translation, the season critic, STORY LOCK, the tabs), so
     the builder doesn't start them.
   - **Anchors:** re-verify the code anchors at the base. B2 changed `api/serve.py`, `api/compose.py`, `core/jobs.py`,
     `pipeline/handlers.py`, `pipeline/world.py`, `review/v3_api.py`, `story_v3/*` and `workers/runtime.py`.
   - **Lock rows:** if B3 needs a row that v1.4.1 lacks, propose it in the report. Don't edit `LOCK-ORDER.md`.
   - **Report:** `b3-build-REPORT.md` in the main checkout's `v3-workflow/`, with a "Resume here" section; not
     committed. Top line when done: `B3: ALL PACKAGES DONE`.
   - **Tests, safety and scope rules** as in `b2-build-brief.md`:
     - basetemp `/tmp/claude-0/b3-basetemp`, an absolute path;
     - no `rm`, no stash, no push;
     - never print env or secrets;
     - offline/mock only.
2. `/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/chains/b3.toml`, copied from `chains/b2.toml` with:
   - `name = "dramabox-b3"` and `cwd = "/root/AIVORA/drama-box/.scratch/b3-bible"`;
   - the new `build_brief`, and `out_dir = "/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/chains/b3"`;
   - `safety_path = true`, `size = "L"` (the original value, not a later auto-resize comment), and no
     `review_not_before`;
   - basetemps renamed `b3-chain-verify-*`;
   - `scope = ["^microdrama/.*"]` unchanged;
   - the same verify list and order as b2. The marker check becomes `B3: ALL PACKAGES DONE` in `b3-build-REPORT.md`,
     and `tests/integration/v3 tests/contract` stays **last**.

Check: `python3 -c "import tomllib;tomllib.load(open('<b3.toml>','rb'))"` parses.

Final message: first line `B3 BRIEF: DONE` (or `B3 BRIEF: BLOCKED` plus why), then the package list with the B-T
mapping, in under 20 lines.

# Draft the B2 build brief and chain file (doc job, no code)

Orchestrator: Opus, 23 Nov 2026. B1 SHIPPED (chain `dramabox-b1`: Codex check GO, no findings open) and is
fast-forwarded into `feat/microdrama-m0-m4` (code `5efe389`, docs `3a15518`). The launcher creates B2's worktree
from that head. Phase B is spec v0.7, ACCEPTED 23 Nov (`phase-b-v07-REPORT.md`). You write the two files B2's build
needs. **You write no code, launch nothing and commit nothing.**

## Read (by range; grep first)

- `phase-B-spec.md` v0.7:
  - the B2 row in the §11 package table (around line 717) and every section it cites;
  - B-T3, plus any other B-T the row maps to B2;
  - §2, §2.1, §2.4 (D1–D5 as pinned), §7.1 (the D5 completion seam, PB5-2 commit-boundary crash case);
  - the §13 data-model rows B2 touches, and §20 (finding map + "Deferred after the pilot").
- `phase-b-v07-REPORT.md` "Build readiness": the points that belong to B2 (B1's brief listed (1), (3)–(6) and (9) as
  "B2–B5"; decide which of those are B2's).
- `DECISIONS.md` "Phase B: Opus review rulings (operator, 22 Nov)": OB-1 pins `CompletedInTransaction` and
  `JobService.finish_in`; OB-7 activates `IDEA → PROPOSED` in `AVAILABLE_PLANNING_EDGES`.
- `LOCK-ORDER.md` v1.4.1 (the OB-1/OB-2 rows; LO-1…LO-6).
- What B1 built, which B2 builds on: `b1-build-REPORT.md` and `B1-design-note.md` (store, contracts, reader, guards).
- Templates: `b1-build-brief.md` (latest shape) and `chains/b1.toml`.

## Write

1. `/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/b2-build-brief.md`, in the shape of `b1-build-brief.md`:
   - Worktree `/root/AIVORA/drama-box/.scratch/b2-intake`, branch `feat/b2-intake`, created by the launcher. The builder
     reads HEAD with `git rev-parse HEAD` and records it as the base.
   - **Design note "with the diff"** (§11): package P0 writes `/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/
     B2-design-note.md` (main checkout, absolute path, like the report; not committed) before any code. It pins the D5 seam's shape (OB-1), the LOCK handler, and the intake / Mode A refusal. The builder keeps
     the note current and lists each later edit in the report. There is no separate critique step.
   - Packages P1..Pn, each with its tests named and one commit per package. Map every B-T case B2 owns to a package,
     **including the commit-boundary crash case (PB5-2)** as an explicit test. Name the targeted tests per package, and
     run the full suite ONCE, at the end.
   - **Migrations: B2 owns none** (§2.4: 0080–0083 are B1's, 0084 is B5's). If B2 seems to need one, stop with NEEDS
     RULING.
   - B2's build-readiness points as explicit steps. List the points that belong to B3–B5 under "Not in B2", together with
     B3's, B4's and B5's package rows (bible, plan_episode, season critic, STORY LOCK, …), so the builder doesn't start
     them.
   - Re-verify the code anchors at the base. B1 changed `contracts/v3.py`, `story_v3/*` and `references/v2_planning.py`.
   - Lock rows: if B2 needs a row that v1.4.1 lacks, propose it in the report; don't edit `LOCK-ORDER.md`.
   - Report `b2-build-REPORT.md` in the main checkout's `v3-workflow/`, with a "Resume here" section; not committed. Top
     line when done: `B2: ALL PACKAGES DONE`.
   - Tests, safety and scope rules as in `b1-build-brief.md`:
     - basetemp `/tmp/claude-0/b2-basetemp`, an absolute path;
     - no `rm`, no stash, no push;
     - never print env or secrets;
     - offline/mock only.
2. `/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/chains/b2.toml`, copied from `chains/b1.toml` with:
   - `name = "dramabox-b2"` and `cwd = "/root/AIVORA/drama-box/.scratch/b2-intake"`;
   - the new `build_brief`, and `out_dir = "/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/chains/b2"`;
   - `safety_path = true`, `size = "L"`, and no `review_not_before`;
   - basetemps renamed `b2-chain-verify-*`;
   - `scope = ["^microdrama/.*"]` unchanged (the note and the report live in the main checkout, outside the worktree);
   - the same verify list and order as b1. The marker check becomes `B2: ALL PACKAGES DONE` in `b2-build-REPORT.md`, and
     `tests/integration/v3 tests/contract` stays **last**.

Check: `python3 -c "import tomllib;tomllib.load(open('<b2.toml>','rb'))"` parses.

Final message: first line `B2 BRIEF: DONE` (or `B2 BRIEF: BLOCKED` plus why), then the package list with the B-T mapping,
in under 20 lines.

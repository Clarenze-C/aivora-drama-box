# Draft the B5 build brief and chain file, and refresh the B5 design note (doc job, no code)

Orchestrator: Opus, 25 Nov 2026 ~17:15Z, under the operator's full autonomy (25 Nov). Phase B is spec v0.7, ACCEPTED
23 Nov.

B5 is the STORY LOCK package. It is "critiqued first" (spec §11 B5 row). Its design note, `B5-design-note.md` v0.4, has
already had three Codex critique rounds (14 Nov) and the Opus Phase B rulings (22 Nov). After you, one Codex critique
reads your brief and the note, and a revise step applies it.

B5 builds on **B4**. B4 has not been built yet; its accepted brief is `b4-build-brief.md`. The launcher creates B5's
worktree from B4's shipped head.

**You write no code, launch nothing and commit nothing.**

## Read (by range; grep first)

- **`B5-design-note.md` v0.4 (the critiqued design).**
  - Your brief implements it. It must not contradict it.
  - Read its header first: the change log of v0.2–v0.4 and the critique rulings it already integrated
    (`b5-critique-rulings.md`, `b5-recritique-rulings.md`, `codex-b5-r3.md`).
- **`phase-B-spec.md` v0.7:**
  - the **B5 row** of the §11 package table (around line 720), and every section it cites:
    - the season critic, repair and closure revalidation;
    - the demand list;
    - `StoryLockBindingV3`;
    - the STORY LOCK handler, episode rows and bindings, **season branch only** (OB-12/PB-7);
    - tier revalidation through the `TIER`-targeted STORY LOCK Revise (C-M3, PB-5; `edit_tier` is cut, OB-13);
    - `BIBLE → PLANNED` in `AVAILABLE_PLANNING_EDGES` (OB-7);
    - the season critic prompt (PB-6, row around line 633);
    - `reopen_v3_gate` at the STORY LOCK gate (PB-14, row around line 685);
  - **B-T7..B-T10** and every line that cites them (grep `B-T7`, `B-T8`, `B-T9`, `B-T10`);
  - §2, §2.1, §2.4 (migration numbers: 0084 is B5's), the §13 data-model rows B5 touches, and §20 ("Deferred after the
    pilot").
- **`phase-b-v07-REPORT.md` "Build readiness":** the points that belong to B5. The B1–B4 briefs list the points they
  took. Take what is left and belongs to B5.
- **`DECISIONS.md`:**
  - "Phase B: Opus review rulings (operator, 22 Nov)": OB-1, OB-4, OB-5, OB-7, OB-8, OB-9, OB-12, OB-13, OB-16;
  - every 24 Nov and 25 Nov entry, including "B4 brief accepted" (25 Nov 11:00Z).
- **`LOCK-ORDER.md` v1.4.1:** LO-1…LO-6, and every row the STORY LOCK transaction takes.
- **What B5 builds on:**
  - `b4-build-brief.md`, in full: its packages, "Lessons" and "Not in B4", plus the drafter's defaults recorded in
    DECISIONS 25 Nov 11:00Z;
  - from B3, in the main checkout's `v3-workflow/`: `chains/b3/REVIEW.md`, plus `chains/b3/FIX1_FINAL.md` and
    `chains/b3/CHECK.md` if they exist;
  - `b3-build-brief.md` "Lessons";
  - the code in `/root/AIVORA/drama-box/.scratch/b3-bible` (read only). It is the newest code. Anchors B4 changes are
    re-verified by B5's builder at Step 0.
- **Templates:** `b4-build-brief.md` (keep its section order) and `chains/b4.toml`.

## Write

### 1. `B5-design-note.md` → v0.5 (edit in place, main checkout, not committed)

- **Facts only.** Update the note where B1–B4, as shipped or briefed, changed a fact it relies on:
  - code anchors (file:line) and symbol names;
  - the B-T6 split;
  - the continuity state and `plan_episode` shapes B4 pins;
  - the seam and join rows;
  - migration 0084's exact contents against B1's 0080–0083 as shipped.
- **Do not change the design:** the lock transaction, the closure, the season critic, the demand list, the bindings,
  or the tier revalidation.
- If a fact change forces a design change, write it under a new heading `## v0.5 open rulings` with the options and
  your recommendation. Do not apply it.
- Add a v0.5 change-log line at the top that lists each edit.

### 2. `/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/b5-build-brief.md`, in the shape of `b4-build-brief.md`

- **Worktree:** `/root/AIVORA/drama-box/.scratch/b5-lock`, branch `feat/b5-lock`, created by the launcher from B4's
  shipped head. The builder reads HEAD with `git rev-parse HEAD` and records it as the base.
- **Step 0, before any code:**
  - Re-verify every anchor in the brief and the note at the base. Record any drift in the report.
  - Read B4's review files and mirror their findings as lessons: `chains/b4/REVIEW.md`, plus `FIX1_FINAL.md` and
    `CHECK.md` if they exist.
  - The builder may fix anchor drift in the note and must list each such edit in the report.
  - A design change is `NEEDS RULING`: the builder stops that package and continues with packages that don't depend
    on it.
- **Packages:**
  - P1..Pn, each with its tests named and one commit per package.
  - Migration 0084 gets its own package, first among the schema work. It follows the repo's existing migration
    pattern and tests: grep how B1 tested 0080–0083.
  - Map **every B-T7..B-T10 clause** to a package.
  - Name the targeted tests per package, and run the full suite ONCE, at the end.
- **"Lessons from B2's, B3's and B4's reviews" section:**
  - carry B4's list forward;
  - add B3's four REVIEW findings, generalised to B5's surfaces:
    - prompts registered wherever the production app serves a route that renders them;
    - the scheduler's reconciler can settle every B5 LLM step from its frozen request (no empty fake gateway);
    - duplicate keys rejected before a critic passes;
    - an advance checks the round as well as the track state;
  - add anything in B3's FIX1/CHECK if they exist.
  - Each lesson is a requirement with a test where it applies.
  - The STORY LOCK transaction gets explicit ones:
    - all-or-nothing on any failure (episode rows, bindings, the edge and the job enqueue commit together or not at
      all);
    - idempotent Approve and Revise;
    - an open CRITICAL disables Approve while Revise and Reject stay usable;
    - stale-revision refusal;
    - owner scope on `reopen_v3_gate`.
- **"What B6 needs from B5" section:**
  - Tab 3 carries the STORY LOCK gate buttons and the TIER-targeted Revise (spec §10).
  - List the routes, handlers, read models and response shapes B5 must expose for B6 to build Tab 3 without touching
    B5's code.
  - B5 builds no UI.
- **Not in B5:**
  - the extension branch, migration B-5 and B-T11 (post-pilot B7, OB-12);
  - standalone `edit_tier` (OB-13);
  - Tabs 1–3 UI (B6);
  - B4's own packages;
  - anything §20 defers.
- **Migrations:** 0084 only. If B5 seems to need another migration, the builder stops with NEEDS RULING.
- **Lock rows:** if the transaction needs a row LOCK-ORDER v1.4.1 lacks, the builder proposes it in the report and
  does not edit `LOCK-ORDER.md`.
- **Report:** `b5-build-REPORT.md` in the main checkout's `v3-workflow/`, with a "Resume here" section; not committed.
  Top line when done: `B5: ALL PACKAGES DONE`.
- **Tests, safety and scope rules** as in `b4-build-brief.md`:
  - basetemp `/tmp/claude-0/b5-basetemp`, an absolute path;
  - no `rm`, no stash, no push;
  - never print env or secrets;
  - offline/mock only;
  - change only files under `microdrama/`.

### 3. `/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/chains/b5.toml`, copied from `chains/b4.toml`

- `name = "dramabox-b5"` and `cwd = "/root/AIVORA/drama-box/.scratch/b5-lock"`;
- the new `build_brief`, and `out_dir = "/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/chains/b5"`;
- `safety_path = true`, `size = "L"` (even if b4.toml carries an auto-resize comment), and no `review_not_before`;
- basetemps renamed `b5-chain-verify-*`;
- `scope = ["^microdrama/.*"]` unchanged;
- the same verify list and order as b4. The marker check becomes `B5: ALL PACKAGES DONE` in `b5-build-REPORT.md`, and
  `tests/integration/v3 tests/contract` stays **last**.
- If B1's `chains/b1.toml` has a migration-specific verify command, add the same command for 0084 before the
  contract step.

Check: `python3 -c "import tomllib;tomllib.load(open('<b5.toml>','rb'))"` parses.

## Final message

- **First line:** `B5 BRIEF: DONE`, or `B5 BRIEF: BLOCKED` plus why.
- **Then, in under 20 lines:**
  - the package list with the B-T7..B-T10 mapping;
  - the note's v0.5 edits, counted;
  - any `v0.5 open rulings`;
  - the defaults you chose.

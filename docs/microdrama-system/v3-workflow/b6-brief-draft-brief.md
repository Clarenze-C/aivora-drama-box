# Draft the B6 build brief and chain file (doc job, no code)

Orchestrator: Opus, 25 Nov 2026 ~17:25Z, under the operator's full autonomy (25 Nov). Phase B is spec v0.7, ACCEPTED
23 Nov.

B6 is Phase B's last package: **Tabs 1–3**, built into the phase A shell (A5, `d9c129d`, already in the lineage).
- The spec's B6 row (§11, around line 721) gives it B-T12 and a design note "with the diff".
- B6 builds on **B5**, the STORY LOCK package, from B5's shipped head:
  - Tab 3 carries the STORY LOCK gate buttons and the TIER-targeted Revise (§10);
  - B5 builds the routes and handlers behind them;
  - B6 builds only the UI on top.

This draft runs once B5's Codex review exists.

**You write no code, launch nothing and commit nothing.**

## Read (by range; grep first)

- **`phase-B-spec.md` v0.7:**
  - §10 "UI (tabs 1–3, built into the phase A shell, A5)" (around line 692), in full;
  - the B6 row and **B-T12** (around line 741): real routes and templates, each state in §10, and at most one primary
    action per tab (tab 2's is `Next`, navigation only, C-N20);
  - §20 "Deferred after the pilot";
  - grep every C-N/C-M/PB finding that cites §10 or B-T12 (the finding map near line 850).
- **What B6 builds on (main checkout `v3-workflow/`):**
  - `b5-build-brief.md`, especially its "What B6 needs from B5" section: the routes, handlers, read models and
    response shapes;
  - `B5-design-note.md` (v0.5);
  - `chains/b5/REVIEW.md`, plus `chains/b5/FIX1_FINAL.md` and `chains/b5/CHECK.md` if they exist;
  - `b5-build-REPORT.md` if it exists;
  - `b4-build-brief.md`, `b3-build-brief.md` and `b2` reports, for the tab 1/tab 2 surfaces those packages built
    (intake/proposals, bible, episode plans);
  - the phase A shell (A5): grep its templates and routes in the newest worktree (B5's if it exists, otherwise B4's or
    B3's, read only).
- **`DECISIONS.md`:** "Phase B: Opus review rulings" and every 24–25 Nov entry.
- **Templates:** `b5-build-brief.md` (or `b4-build-brief.md`) for section order, and `chains/b5.toml`.

## Write

### 1. `/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/b6-build-brief.md`

Write it in the shape of the B5/B4 brief.

- **Worktree:** `/root/AIVORA/drama-box/.scratch/b6-tabs`, branch `feat/b6-tabs`, created by the launcher from B5's
  shipped head. The builder records `git rev-parse HEAD` as the base.
- **Design note "with the diff" (§11):**
  - Package P0 writes `/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/B6-design-note.md` before any code,
    in the main checkout and not committed.
  - It pins:
    - each tab's states from §10, mapped to the route and template that renders each one;
    - the one primary action per tab;
    - which B2–B5 route or read model each element calls;
    - CSRF and owner scope on every mutating form;
    - how a disabled Approve (open CRITICAL) renders.
  - The builder keeps the note current and lists each later edit in the report.
- **Step 0:**
  - Re-verify every anchor at the base.
  - Mirror B5's review/fix/check findings as lessons.
  - If a §10 state needs a backend route that B2–B5 don't provide, that is `NEEDS RULING`: B6 adds no backend
    transaction. It may add thin read-only view helpers.
- **Packages:**
  - P1..Pn, one commit each; Tab 1, Tab 2 and Tab 3 are at least one package each.
  - Map every B-T12 clause to a package.
  - Name the targeted tests per package, and run the full suite ONCE, at the end.
  - Tests render the real templates through the real app routes (B-T12 "real routes and templates"), not snapshots of
    fakes.
- **P0.5 — carry-over (added by Opus 28 Nov 2026), one commit before P1:** the BLOCKING findings that B4's and B5's
  chain checks left open under ship-and-card. B6 owns no backend transaction, but these are small backend fixes the
  operator ruled ship-and-card; each gets a red-then-green test.
  - B4 (`chains/b4/CHECK.md`, cards #566–#568): `plan_episode.py:409` the critic must not submit after its switch is
    off (a frozen `NOT_FOUND` invocation is settled, not re-submitted); `episode_critic.py:367` a whitespace-only ZH
    line retries translation on the same architect result, no episode rewrite; `propose.py:178` "Proposal I" and
    "Proposal 2" with identical bodies are rejected as duplicates.
  - B5: every BLOCKING finding still open in `chains/b5/CHECK.md`, if that file ends NO-GO. If one would need a new
    backend transaction or migration, list it under NEEDS RULING instead.
- **Lessons section:** carry B5's list forward. Add:
  - every new route wired into the staging app;
  - no operator input dropped silently;
  - forms are idempotent on double submit;
  - a disabled action is disabled server-side too, not only in the template;
  - at most one primary action per tab.
- **Not in B6:**
  - any new backend transaction, migration or LLM step;
  - the extension branch (B7);
  - anything §20 defers.
- **Migrations:** B6 owns none. If B6 seems to need one, the builder stops with NEEDS RULING.
- **Report:** `b6-build-REPORT.md` in the main checkout's `v3-workflow/`, with "Resume here"; not committed. Top line
  when done: `B6: ALL PACKAGES DONE`.
- **Tests, safety and scope rules** as in the B5 brief:
  - basetemp `/tmp/claude-0/b6-basetemp`;
  - no `rm`, no stash, no push;
  - never print env or secrets;
  - offline/mock only;
  - change only files under `microdrama/`.

### 2. `/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/chains/b6.toml`, copied from `chains/b5.toml`

- `name = "dramabox-b6"` and `cwd = "/root/AIVORA/drama-box/.scratch/b6-tabs"`;
- the new `build_brief`, and `out_dir = "/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/chains/b6"`;
- `safety_path = true`, `size = "L"` (even if b5.toml carries an auto-resize comment), and no `review_not_before`;
- basetemps renamed `b6-chain-verify-*`;
- `scope = ["^microdrama/.*"]` unchanged;
- the same verify list and order as b5, minus any B5-only migration command. The marker check becomes
  `B6: ALL PACKAGES DONE` in `b6-build-REPORT.md`, and `tests/integration/v3 tests/contract` stays **last**.

Check: `python3 -c "import tomllib;tomllib.load(open('<b6.toml>','rb'))"` parses.

## Final message

- **First line:** `B6 BRIEF: DONE`, or `B6 BRIEF: BLOCKED` plus why.
- **Then, in under 20 lines:**
  - the package list with the B-T12 mapping;
  - any §10 state with no backend route (NEEDS RULING);
  - the defaults you chose.

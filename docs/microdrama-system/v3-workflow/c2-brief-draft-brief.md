# Draft the C2 design note, the C2 build brief and its chain file (doc job, no code)

Orchestrator: Opus, 4 Dec 2026 16:45Z, under the operator's full autonomy (operator away until ~06:00Z 5 Dec).
Phase C is spec v0.5 (`phase-C-spec.md`, 19 Nov; operator rulings in `DECISIONS.md` "Phase C").

C2 is Phase C's second package (spec §13): **`derive_pick_items` (+ the `characters` upsert, the coverage second pass)
+ the computed dependency closure for A4; the image-volume projection; the cost forecast + the step-4 proposal (both
branches, OC-2); it fills B's panels.** Gates: **C-T2, C-T14a**. §13 marks C2's note "With the diff", but the
orchestrator adds one Codex critique of your note and brief before the build (the package touches the budget
proposal), then a revise step applies it.

C2 builds on **C1**, shipped 4 Dec under the ship-and-card rule at `feat/c1-records` **`59c60c7`** (DECISIONS 4 Dec).
C1's accepted brief, note and report are your references.

**You write no code, launch nothing and commit nothing.**

## Read (by range; grep first)

- **`phase-C-spec.md` v0.5:** the header change log; §1 (binding decisions: the lines that name C2 or
  `derive_pick_items`); **§3 whole** (demand list → items, projection, forecast, the step-4 proposal, §3.1); §4's
  lines on the pinned counts and the computed dependency closure (grep "same counts", "dependency closure"); §8's
  step-4 blocker lines only to see what stays in C9 (C-T13d); §12 only where it names B's panels; §13 (the C2 row);
  **C-T2** and **C-T14a**; §16/§18 rows citing C2 or the closure; "Deferred after the pilot".
- **`DECISIONS.md`:** the "Phase C" operator rulings (19 Nov: OC-*, OC-C1..OC-C4) and every entry from 28 Nov on.
- **C1:** `C1-design-note.md` §11 ("What C2 needs from C1"), `c1-build-brief.md` "What C2 needs from C1",
  `c1-build-REPORT.md` "Hand-off seam points for C2" (grep the heading) and its deviations; `chains/c1/REVIEW.md`,
  `FIX1_FINAL.md`, `CHECK.md` (mirror their findings as lessons).
- **`LOCK-ORDER.md`** (current version) plus the rows C1 proposed in `c1-build-REPORT.md`: every row a C2 write path
  takes.
- **The code at C1's shipped head, read only:** `/root/AIVORA/drama-box/.scratch/c1-records` (`59c60c7`). Grep the
  B demand-list derivation and contracts (`story_v3/demand_list.py`, `contracts/v3_story.py`), C1's `cast_v3/`
  store and contracts (`cast_pick_items`, `characters`), the budget service's `approve_setup_budget` /
  `amend_account_cap` and the envelope check, and the B6 review panels C2 fills (`review/v3_*`).
- **Templates:** `c1-build-brief.md` (section order, Step 0, P0.5, lessons, "What the next package needs"),
  `C1-design-note.md` (note shape), `chains/c1.toml`.

## Write

### 1. `/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/C2-design-note.md` (v0.1, main checkout, not committed)

It pins, with file:line anchors verified at `59c60c7`:
- **`derive_pick_items(season, demand_list)`:** keys, tiers and packages per demand kind (incl. §3.1's sheet-view
  ask), determinism and idempotent rerun, the `characters` upsert per character demand, the coverage second pass,
  what a changed demand list does to existing items. The store calls and the transaction each takes.
- **The computed dependency closure** (FACE → sheets/expressions/outfits/states, master → coverage; no edge table):
  its function signature, inputs, output order, and the call A4's coordinator makes.
- **The image-volume projection and the forecast:** the pinned counts (roots ×3, outfits and appearance states ×3,
  derived views ×1 — the same counts §4 dispatches), the capacity line, and unknown `image_price` ⇒ BLOCKED with no
  estimate.
- **The step-4 proposal (OC-2), both branches:** effective cap 0 → `approve_setup_budget`; cap > 0 →
  `amend_account_cap` step delta; a raise that does not fit the envelope is refused. Name the exact budget calls,
  their arguments and their typed refusals. **C2 adds no budget code path beyond calling these**; the CAST condition
  itself (C-T13d) stays in C9.
- **B's panels:** which panels, where they live (file:line), what data each gets.
- **Error precedence** for every new reader and command (NotFound / WorkflowMismatch / Conflict / Stale…): one pinned
  order per entry point, each branch tested. C1's review and check findings were all about this.
- **Lock rows** each write path takes, in LOCK-ORDER order.
- **What C3/C4 need from C2.**
- A `## Open rulings` heading for anything the spec leaves undecided (options + your recommendation). Do not decide
  design questions the spec leaves open.

### 2. `/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/c2-build-brief.md`, in the shape of `c1-build-brief.md`

- **Worktree:** `/root/AIVORA/drama-box/.scratch/c2-items`, branch `feat/c2-items`, created by the launcher from
  `feat/c1-records` `59c60c7`. The builder records `git rev-parse HEAD` as the base.
- **Step 0, before any code:** re-verify every anchor in the brief and the note at the base and record drift in the
  report; a design change is `NEEDS RULING` (stop that package, continue with packages that don't depend on it).
- **P0.5 — carry-over, one commit before P1:** the BLOCKING finding still open in `chains/c1/CHECK.md`
  (`cast_v3/store.py:116`: reading a trackless V3 season's initial scope with a different `season_id` raises
  `Conflict`; C1 rule 3 requires `NotFound`). Fix it as C1's own code with one test red on `59c60c7` and green after.
- **Packages P1..Pn,** one commit each. Map **every C-T2 and C-T14a clause** to a package and a test. Name the
  targeted tests per package; run the full suite ONCE, at the end.
- **Lessons:** carry `c1-build-brief.md`'s list forward; add the C1 review/check lessons (error precedence pinned and
  tested per branch; exact-version lookups never match the current row; validators cover every member list; promoted
  roles resolve through the alias map).
- **Not in C2:** C3–C11 scope (generation runtime and dispatch, the entry helper, votes, re-roll, staleness,
  wardrobe, voices, SFX, the CAST LOCK gate and `cast_step04_blockers`, import_cast, inspection, the Tab 4 UI),
  anything "Deferred after the pilot", and any live/paid call.
- **Migrations:** none expected (C1 delivered 0085–0091). If C2 seems to need one, the builder stops with NEEDS
  RULING. **Lock rows:** a row LOCK-ORDER lacks is proposed in the report, not added to `LOCK-ORDER.md`.
- **Report:** `c2-build-REPORT.md` in the main checkout's `v3-workflow/`, with "Resume here"; not committed. Top line
  when done: `C2: ALL PACKAGES DONE`.
- **Tests, safety, scope** as in `c1-build-brief.md`: basetemp `/tmp/claude-0/c2-basetemp`; no `rm`, no stash, no
  push; never print env or secrets; offline/mock only; change only files under `microdrama/`.

### 3. `/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/chains/c2.toml`, copied from `chains/c1.toml`

`name = "dramabox-c2"`, `cwd = "/root/AIVORA/drama-box/.scratch/c2-items"`,
`build_brief = "/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/c2-build-brief.md"`,
`out_dir = ".../v3-workflow/chains/c2"`, `safety_path = true`, `size = "L"`, `build_effort = "xhigh"`,
`fix_effort = "xhigh"`, **`verify_timeout_s = 14400`** (DECISIONS 3 Dec), no `review_not_before`, basetemps renamed
`c2-chain-verify-*`, `scope = ["^microdrama/.*"]`; the same verify list and order as c1 with the marker
`C2: ALL PACKAGES DONE` in `c2-build-REPORT.md`; `tests/integration/v3 tests/contract` stays **last**. Rewrite the
header comment for C2. Check: `python3 -c "import tomllib;tomllib.load(open('<c2.toml>','rb'))"`.

## Final message

First line `C2 BRIEF: DONE` or `C2 BRIEF: BLOCKED` + why. Then, in under 20 lines: the package list with the
C-T2/C-T14a mapping, the note's open rulings, the defaults you chose.

# Draft the A6c build brief and chain file (doc job, no code)

Orchestrator: Opus, 21 Nov 2026 (GLM weekend driver). A4, A5, A6a and A6b are merged on `feat/v3-integrate` at `d62705e`
(`v3-integrate-REPORT.md`). A6c builds on that head in its own worktree. At the same time, `v3-cards` fixes the review
cards on its own branch from the same head. You write the two files A6c's build needs. **You write no code, launch nothing
and commit nothing.**

## Read (by range; grep first)

- `phase-A-spec.md` §10, the A6c row: "Production compositions (all roles), qualifications, final shell pilot", acceptance
  **A-T15..A-T17** + `make v3-pilot`, note "With the diff". Read §9.2 (production composition, AC-21) in full, A-T15..A-T17 in
  full, and every section they cite.
- `SPEC-v3.md` sections A6c cites; the `DECISIONS.md` rulings that touch it; `LOCK-ORDER.md`; `lock-factmap.md` §6 (A6c row);
  `phase-G-spec.md` where it names A6c (`provider_qualifications`, the production composition).
- What A6c composes: `a4-build-REPORT.md`, `a5-build-REPORT.md`, `a6a-build-REPORT.md`, `a6b-build-REPORT.md`,
  `v3-integrate-REPORT.md`.
- Templates: `a6b-build-brief.md` (latest shape) and `chains/a6b.toml`.

## Write

1. `/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/a6c-build-brief.md`, in the shape of `a6b-build-brief.md`:
   - Worktree `/root/AIVORA/drama-box/.scratch/a6c-prod`, branch `feat/a6c-prod`, created from `d62705e` by the launcher
     ("read HEAD with `git rev-parse HEAD`").
   - **"With the diff":** the builder writes `A6c-design-note.md` (in `v3-workflow/` of the main checkout) as its first
     package, before code, and keeps it current. There is no separate critique step.
   - Packages P1..Pn, each with its tests named and one commit per package; every A-T15..A-T17 case mapped to a package, plus
     a working `make v3-pilot` target (offline/mock only; no paid call, cloud resource or public action). Report
     `a6c-build-REPORT.md` in the main checkout's `v3-workflow/`, with a "Resume here" section; not committed. Top line when
     done: `A6c: ALL PACKAGES DONE`.
   - **Migrations: A6c owns numbers 0060–0069 only.**
   - **Parallel sibling:** `v3-cards` edits `review/v3_ui.py`, `review/v3_progress.py`, `notifications/{sender,messages,
     transport,__main__}.py`, `contracts/v3.py`, `core/v3_amendments.py` and `tests/integration/v3/test_runtime_lanes.py`.
     Avoid them where you can. List every shared-registry edit, and every edit to those files, under "Shared-registry
     edits" for the later merge.
   - Lock rows go in the report as LOCK-ORDER v1.4 proposals; do not edit `LOCK-ORDER.md` (v1.4 is being drafted in parallel).
   - Tests, safety rules and scope rules as in `a6b-build-brief.md` (basetemp `/tmp/claude-0/a6c-basetemp`; no `rm`; no stash;
     never print env or secrets). Name the targeted tests per package, and run the full suite ONCE, at the end.
2. `/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/chains/a6c.toml`, copied from `chains/a6b.toml` with
   `name = "dramabox-a6c"`, `cwd = "/root/AIVORA/drama-box/.scratch/a6c-prod"`, the new `build_brief`,
   `out_dir = ".../v3-workflow/chains/a6c"`, `safety_path = true`, `size = "L"`, **no `review_not_before`**, and basetemps renamed
   `a6c-chain-verify-*`. Verify list, in this order: marker check `head -12 …/a6c-build-REPORT.md | grep -q 'A6c: ALL PACKAGES
   DONE'`; `make lint`; `tests/unit`; `tests/integration/pipeline`; `make v3-pilot` (offline env vars set); and **last**
   `tests/integration/v3 tests/contract`. The waiver scripts need v3+contract to be the last command.

Check: `python3 -c "import tomllib;tomllib.load(open('<a6c.toml>','rb'))"` parses.

Final message: first line `A6c BRIEF: DONE` (or `A6c BRIEF: BLOCKED` plus why), then the package list with the
A-T15..A-T17 mapping in under 20 lines.

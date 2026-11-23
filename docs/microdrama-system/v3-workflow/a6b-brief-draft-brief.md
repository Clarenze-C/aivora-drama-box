# Draft the A6b build brief and chain file (doc job, no code)

Orchestrator: Opus, 19 Nov 2026. A4 waits for its Codex review (held until 20 Nov 10:40Z). A5,
A6a and A6b build **in parallel**, each in its own worktree, on the same A4 head. You write the two
files A6b's build needs. **You write no code, launch nothing and commit nothing.**

## Read (by range; grep first)

- `phase-A-spec.md` §10, the A6b row: "Scheduler: try-lock singleton, calendar triggers, periods + effect intents, catch-up", acceptance **A-T14**. Design note: already written and critiqued: `A6b-design-note.md` with `a6b-critique-rulings.md` (build from the note; no new note).
  Read A-T14 in full and every section the row and A-T14 cite.
- `SPEC-v3.md` sections A6b cites; `DECISIONS.md` rulings that touch it; `LOCK-ORDER.md`.
- `A4-design-note.md` and `a4-build-REPORT.md`: what A6b consumes from A1–A4.
- Templates: `a5-build-brief.md` (latest shape) and `chains/a5.toml`.

## Write

1. `/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/a6b-build-brief.md`, in the shape of
   `a5-build-brief.md`:
   - Worktree `/root/AIVORA/drama-box/.scratch/a6b-scheduler`, branch `feat/a6b-scheduler`, created from the A4 head by the
     launcher ("read HEAD with `git rev-parse HEAD`").
   - Packages P1..Pn, each with its tests named and one commit per package; every A-T14 case mapped
     to a package. Report `a6b-build-REPORT.md` in the main checkout's `v3-workflow/`, with a
     "Resume here" section; not committed. Top line when done: `A6b: ALL PACKAGES DONE`.
   - **Migrations: this package owns numbers 0050–0059 only** (A5 owns 0037–0039, A6a
     0040–0049, A6b 0050–0059; the runner applies them in sorted order, so gaps are fine).
   - **Parallel siblings:** A5 (UI shell) and the other A6 package build at the same time on
     their own branches. Do not build their parts. Where A6b adds rows to shared registries (job
     specs, handler registry, route tables, contract-test pins such as `test_job_specs`), list
     each such edit in the report under "Shared-registry edits", for the later rebase.
   - The note's lock rows go in the report as LOCK-ORDER v1.4 proposals; do not edit `LOCK-ORDER.md`.
   - Tests, safety rules and scope rules as in `a5-build-brief.md` (basetemp
     `/tmp/claude-0/a6b-basetemp`).
2. `/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/chains/a6b.toml`, copied from
   `chains/a5.toml` with `name = "dramabox-a6b"`, `cwd = "/root/AIVORA/drama-box/.scratch/a6b-scheduler"`, the new
   `build_brief`, `out_dir = ".../v3-workflow/chains/a6b"`, `safety_path = true`, `size = "L"`,
   the marker check against `a6b-build-REPORT.md`, and basetemps renamed `a6b-chain-verify-*`.

Check: `python3 -c "import tomllib;tomllib.load(open('<a6b.toml>','rb'))"` parses.

Final message: first line `A6b BRIEF: DONE` (or `A6b BRIEF: BLOCKED` plus why), then the package list
with the A-T14 mapping in under 20 lines.

# Draft the A6a build brief and chain file (doc job, no code)

Orchestrator: Opus, 19 Nov 2026. A4 waits for its Codex review (held until 20 Nov 10:40Z). A5,
A6a and A6b build **in parallel**, each in its own worktree, on the same A4 head. You write the two
files A6a's build needs. **You write no code, launch nothing and commit nothing.**

## Read (by range; grep first)

- `phase-A-spec.md` §10, the A6a row: "Outbox fan-out, intents/attempts/sender", acceptance **A-T13**. Design note: with the diff (write `A6a-design-note.md` alongside the code).
  Read A-T13 in full and every section the row and A-T13 cite.
- `SPEC-v3.md` sections A6a cites; `DECISIONS.md` rulings that touch it; `LOCK-ORDER.md`.
- `A4-design-note.md` and `a4-build-REPORT.md`: what A6a consumes from A1–A4.
- Templates: `a5-build-brief.md` (latest shape) and `chains/a5.toml`.

## Write

1. `/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/a6a-build-brief.md`, in the shape of
   `a5-build-brief.md`:
   - Worktree `/root/AIVORA/drama-box/.scratch/a6a-outbox`, branch `feat/a6a-outbox`, created from the A4 head by the
     launcher ("read HEAD with `git rev-parse HEAD`").
   - Packages P1..Pn, each with its tests named and one commit per package; every A-T13 case mapped
     to a package. Report `a6a-build-REPORT.md` in the main checkout's `v3-workflow/`, with a
     "Resume here" section; not committed. Top line when done: `A6a: ALL PACKAGES DONE`.
   - **Migrations: this package owns numbers 0040–0049 only** (A5 owns 0037–0039, A6a
     0040–0049, A6b 0050–0059; the runner applies them in sorted order, so gaps are fine).
   - **Parallel siblings:** A5 (UI shell) and the other A6 package build at the same time on
     their own branches. Do not build their parts. Where A6a adds rows to shared registries (job
     specs, handler registry, route tables, contract-test pins such as `test_job_specs`), list
     each such edit in the report under "Shared-registry edits", for the later rebase.
   - The brief must also register G's `track.wait_started` scope variant and `ops.llm_route_paused`/`resumed` (OG-5/OG-6; see the Cross-phase requests in `phase-g-v05-REPORT.md` and DECISIONS).
   - Tests, safety rules and scope rules as in `a5-build-brief.md` (basetemp
     `/tmp/claude-0/a6a-basetemp`).
2. `/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/chains/a6a.toml`, copied from
   `chains/a5.toml` with `name = "dramabox-a6a"`, `cwd = "/root/AIVORA/drama-box/.scratch/a6a-outbox"`, the new
   `build_brief`, `out_dir = ".../v3-workflow/chains/a6a"`, `safety_path = true`, `size = "L"`,
   the marker check against `a6a-build-REPORT.md`, and basetemps renamed `a6a-chain-verify-*`.

Check: `python3 -c "import tomllib;tomllib.load(open('<a6a.toml>','rb'))"` parses.

Final message: first line `A6a BRIEF: DONE` (or `A6a BRIEF: BLOCKED` plus why), then the package list
with the A-T13 mapping in under 20 lines.

# Draft the A5 build brief and chain file (doc job, no code)

Orchestrator: Opus, 19 Nov 2026. A4 is built and waits for its Codex review (held until 20 Nov
10:40Z). To keep GLM busy, A5 builds on top of the A4 head in its own worktree while A4 waits.
You write the two files that build needs. **You write no code, launch nothing and commit
nothing.**

## Read (by range; grep first)

- `phase-A-spec.md` §10, the A5 row: "UI shell: typed progress, selected episode,
  Home/waiting/recovery/costs/amendment screens, polling", acceptance **A-T7 with real routes and
  templates**, design note "with the diff". Read A-T7 in full, and every §-section the A5 row and
  A-T7 cite.
- `SPEC-v3.md` sections the A5 screens cite; `DECISIONS.md` rulings that touch the UI.
- `A4-design-note.md` and `a4-build-REPORT.md`: the routes, commands and read models A5 consumes.
- Templates to copy the shape from: `a4-build-brief.md` and `chains/a4.toml`.
- Last migration number on `feat/a0d-gateway` (`git -C /root/AIVORA/drama-box/.scratch/a0d-gateway ls-files microdrama | grep -i migration | sort | tail -3`).

## Write

1. `/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/a5-build-brief.md`, in the shape of
   `a4-build-brief.md`:
   - Worktree `/root/AIVORA/drama-box/.scratch/a5-ui`, branch `feat/a5-ui`, created from the A4
     head by the launcher (the brief says: "HEAD is the A4 head the launcher recorded; read it with
     `git rev-parse HEAD`").
   - Packages P1..Pn, each with its tests named and one commit per package; A-T7 cases mapped to
     packages. GLM writes `A5-design-note.md` alongside the diff (spec: "with the diff") and keeps
     `a5-build-REPORT.md` in the main checkout's `v3-workflow/` with a "Resume here" section; it
     does not commit those two files.
   - Top line of the report when done: `A5: ALL PACKAGES DONE`.
   - Migrations, if any, start after the last number you found.
   - Tests: targeted tests while working; once at the end `tests/unit` split by directory,
     `tests/integration/v3`, `tests/contract`, `make lint` (each command under 10 minutes). After a
     fix, re-run the failing tests, not the suite.
   - The same safety rules as A4's brief (offline env vars, real PostgreSQL, CPUQuota scope,
     basetemp under `/tmp/claude-0/a5-basetemp`, no pushes/merges/`rm`/stash/service restarts,
     never print env, keys or tokens).
   - Scope: A5 only. Anything A5 needs from A4 that A4 lacks goes in the report as a finding, not
     into A4's code.
2. `/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/chains/a5.toml`, copied from
   `chains/a4.toml` with: `name = "dramabox-a5"`, `cwd = "/root/AIVORA/drama-box/.scratch/a5-ui"`,
   the new `build_brief`, `out_dir = ".../v3-workflow/chains/a5"`, `safety_path = false`,
   `size = "L"`, efforts `xhigh`, `review_not_before = "2026-11-20T10:40:00Z"`,
   `verify_timeout_s = 7200`, and the same four verify commands as A4 (marker check against
   `a5-build-REPORT.md`, `make lint`, `tests/unit`, `tests/integration/v3 tests/contract`), with
   basetemps renamed `a5-chain-verify-*`.

Check: `python3 -c "import tomllib;tomllib.load(open('<a5.toml>','rb'))"` parses.

Final message: first line `A5 BRIEF: DONE` (or `A5 BRIEF: BLOCKED` plus why), then the package list
with the A-T7 mapping in under 20 lines.

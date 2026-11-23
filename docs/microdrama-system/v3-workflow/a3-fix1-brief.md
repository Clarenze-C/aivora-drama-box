# A3 fix round 1 (GLM): BLOCKING findings in production code only

Orchestrator: Opus, 18 Nov 2026. This is the A3 build's only fix round under the round budget.
After it comes one Codex check of these fixes only, then ship. This is a money and safety path.

## Inputs

All in `/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/` unless noted:
1. **`codex-review-a3.md`**: Codex's review of `7d580fc..86f6e2e`.
2. **The gate receipts** in `/root/AIVORA/drama-box/.scratch/a2-gate/.scratch/gate/`:
   `a3-keyids.log`, `check.log`, `pilot.log`, `overall.exit`. These come from `make check` and
   `make pilot` at `86f6e2e` in a pinned checkout.
3. Still binding:
   - `a3-build-brief.md`: its test rules and hard limits.
   - `A3-design-note.md` v1.3.
   - **`LOCK-ORDER.md` v1.3**.
   - `a3-build-REPORT.md`: the package record.

## What to fix

1. **Every BLOCKING finding whose fix is in production code** (`microdrama/` source and migration
   0035). The finding's text is the requirement.
2. **Gate failures.** For each failing node id in `check.log` or `pilot.log`, re-run that test
   alone under the CPU quota, twice.
   - If it passes both times, it is a load flake (the host ran at load ~32 on 8 cores during the
     gate). Record it under "Flakes" and do not change code.
   - If it fails alone, it is BLOCKING: fix it like a finding.
3. **Do not fix** SHOULD-FIX, NIT, "Minor", or test-oracle-only findings: a test that is weak or
   missing while the production code is correct. List each one under "Cards" with a one-line
   card title. The orchestrator files the cards.
4. **Stop and ask instead of fixing** when a BLOCKING finding:
   - contradicts `A3-design-note.md` v1.3 or `LOCK-ORDER.md` v1.3;
   - needs a redesign;
   - needs a migration other than 0035;
   - asks to remove or rework the `WorkerDeployment.v3_job_types` deviation.

   Do not apply that finding. Record it under "pending-ruling" with the finding, the conflict and
   your recommended ruling, then carry on with the others.

If the review's verdict is ACCEPT and the gate passed, change nothing: write the report with the
top marker `A3 FIX1: NOTHING TO FIX` and stop.

## Where

Worktree `/root/AIVORA/drama-box/.scratch/a0d-gateway`, branch `feat/a0d-gateway`, HEAD `86f6e2e`.
- Commit on top, one commit per finding or per small group. Never amend. Never stage the `.venv`
  symlink or the untracked `test_zz_probe.py`.
- Migration 0035's bytes may change: it is unmerged and has never been applied outside ephemeral
  test databases. Record any change as a deviation. Never touch 0001–0034.

**Resume:** write `a3-fix1-REPORT.md` first, with a "Resume here", and update it before every
commit. If it already exists, resume from it.

## Rules

- **Tests first.** Each fixed finding gets at least one test that is red on `86f6e2e` (use a WIP
  commit on a scratch branch, never a stash). Record the red and green lines and the exact node
  ids.
- **While working, run only the targeted tests:** the new tests plus the test file(s) of the code
  you touched. After a fix, re-run the failing tests, not the suite.
- **Once, at the end:** `tests/integration/v3` (the whole directory, race tests included, with
  nothing else heavy running in your session) and `make lint`. Do not run the full `make check` or
  `make pilot`; the orchestrator re-runs the gate.
- Same limits as `a3-build-brief.md`:
  - real PostgreSQL;
  - the offline env vars and `env PATH="/usr/sbin:$PATH"`;
  - `systemd-run --scope -p CPUQuota=45% --quiet`;
  - `--basetemp=/tmp/claude-0/a3-fix1-basetemp`;
  - each command under 10 minutes;
  - no interactive pytest flags.
- Offline only. No pushes, merges, `rm`, stash or service restarts. Never print environment
  variables, keys or tokens. At the z.ai limit or a 429, commit green work and update "Resume
  here".

## Report

`/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/a3-fix1-REPORT.md`, with:
- one row per BLOCKING finding: fixed or pending-ruling, commit, red and green lines, node ids;
- "Flakes" (gate failures that passed alone twice);
- "Cards" (every finding not fixed, one line each);
- "pending-ruling";
- deviations;
- any change to the report's transaction inventory;
- "Resume here".

The top marker when done is `A3 FIX1: ALL DONE`, or `A3 FIX1: NOTHING TO FIX`. Final message: one
line per BLOCKING finding, then the node-id list.

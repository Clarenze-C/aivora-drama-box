# A4 verify fix (Small): two red tests at the A4 build head

Orchestrator: Opus, 19 Nov 2026. The A4 chain (`dramabox-a4`) stopped at verify (exit 4), and the
A3 ship-head gate (`3020124`) failed one unit test. Fix both here; the runner then resumes the
chain at verify. The Codex review stays held until 20 Nov 10:40Z.

## The two failures

**F1 (unit, from the A3 fix rounds).**
`tests/unit/rendering/test_t031_h2b_lf_luna.py::test_l1_l2_shot_scoped_costume_change_stages_and_binds`
- Fails at `3020124`: `microdrama.contracts.errors.EffectDenied: native staging requires the
  current canonical sample job/hold` (assertion near `execution_state != "FAILED"`).
- Passed at `86f6e2e` (gate: 3,260 unit passed). Suspect range `86f6e2e..3020124`:
  `c1f3705` A3R-1, `c74fd0b` A3R-2, `ccc51c0` A3R-3/4/5, `dde40b2` + `3020124` A3R-6.
- First run it alone at HEAD. If it passes alone, it is order-dependent: find the polluting test.
  If it fails alone, find the commit that turned it red: test each commit in a detached worktree
  (`git worktree add --detach .scratch/a4vf-bisect <sha>`; remove it with `git worktree remove`
  when done). Never move the HEAD of `.scratch/a0d-gateway` to do this.

**F2 (contract, A3 or A4).**
`tests/contract/contracts/test_states_routes_jobs.py::test_job_specs`:
`assert len(JOB_SPECS_BY_TYPE) == len(JOB_SPECS)` → `30 == 23`. Seven job types are in the
by-type map but not in the canonical `JOB_SPECS` tuple. Find where they came from
(`git log -S` on the job types). Make the registry agree with itself. **Keep the invariant**
(each job type appears exactly once in the canonical list); do not weaken or delete the assertion.
If the test also pins an explicit job list, extend it only with types the A3/A4 specs or the A4
note name, and cite the section in the commit message.

## How to decide test vs production fix

- If the test catches a real behaviour regression, fix the production code.
- If A3/A4 legitimately tightened a rule and the old test fixture no longer sets up what the rule
  requires (for F1: a current canonical sample job/hold), fix the fixture and cite the A3 finding
  (A3R-n) or the A4 note section in a comment beside it.
- **Stop and write `NEEDS RULING`** if the fix would loosen a paid-effect, staging or fence guard,
  or if you cannot tell which side is right. Put the evidence (red/green lines, the commit that
  turned it red, both options) in the report.

## Where and how

- Worktree `/root/AIVORA/drama-box/.scratch/a0d-gateway`, branch `feat/a0d-gateway`, HEAD
  `e8ceefd`. One commit per failure on top. Never amend. Never stage `.venv`. Leave the worktree
  clean (the chain's preflight needs it).
- Run while working: the single failing test, then its file.
- Run once at the end: `tests/unit/rendering`, `tests/contract`, `make lint`. Each command under
  10 minutes; split by directory if one would take longer. The chain's verify then runs the full
  `tests/unit`, `tests/integration/v3` and `tests/contract`.
- Real PostgreSQL, the offline env vars (`MICRODRAMA_EXECUTION_MODE=OFFLINE_MOCK`,
  `MICRODRAMA_PAID_REQUESTS_ENABLED=false`, `MICRODRAMA_CLOUD_RESOURCES_ENABLED=false`,
  `MICRODRAMA_PUBLIC_ACTIONS_ENABLED=false`), `env PATH="/usr/sbin:$PATH"`,
  `systemd-run --scope -p CPUQuota=45% --quiet`, `--basetemp=/tmp/claude-0/a4vf-basetemp`.
- Offline only. No pushes, merges, `rm`, stash or service restarts. Never print environment
  variables, keys or tokens. Do not edit or commit anything in the main checkout except the report.

## Report

Write `/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/a4-verify-fix-REPORT.md`
(do not commit it). Top line: `A4 VERIFY FIX: DONE` or `A4 VERIFY FIX: NEEDS RULING`. Then, per
failure: root cause, the commit that turned it red, test or production fix, the new commit, red
and green lines. Then the end-of-work counts. Final message: the commits, the node ids and the
counts.

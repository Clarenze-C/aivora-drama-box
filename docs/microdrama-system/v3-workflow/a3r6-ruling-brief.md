# A3R-6 follow-up, ruled (Small): gate the NOT_FOUND rearm; withdraw the PENDING_SUBMIT test

Orchestrator: Opus, 18 Nov 2026. This follows `a3r6-fix-REPORT.md`, whose verdict was
`A3R-6 FIX: NEEDS RULING`.

**Ruling A, as the report recommends.** The report's §3 is correct:
- A `PENDING_SUBMIT` operation can never reach dispatch, because `claim` and `requeue_expired`
  quarantine every in-flight operation first.
- Gating it would need a change to the A0 ambiguous-effect discipline. That is out of scope.

The reachable hole is the `NOT_FOUND` rearm dispatch.

## Do

1. **Bring the tests over.** Cherry-pick (or re-create) tests 2 and 4 from `wip/a3r6-red-evidence`
   (`30989a4`, `f49e6bc`) onto `feat/a0d-gateway` at `dde40b2`:
   - `test_at8_d7_gate_blocks_a_not_found_rearm_dispatch_above_the_cap`;
   - `test_at8_d7_gate_admits_a_pending_submit_dispatch_below_the_cap`.

   **Drop test 1** (`..._blocks_a_pending_submit_dispatch_above_the_cap`). In its place, add a
   short comment beside the family citing this ruling: the PENDING_SUBMIT state is unreachable at
   dispatch.
2. **Apply the report's §4 fix:**
   - `provider_ops.py` exports `V3_REARM_ADMITS = frozenset({ProviderOperationState.NOT_FOUND})`,
     and `resubmit_allowed_v3`'s guard consumes it;
   - in `workers/runtime.py`, the gate applies iff the job has no operation, or its operation's
     state is in `{PENDING_SUBMIT} ∪ V3_REARM_ADMITS`;
   - observation (`SUBMITTED`/`RUNNING`), settlement (terminal states) and `REFUSED_PRELAUNCH`
     (unmetered) skip the gate;
   - update the A3R-6 comment in `runtime.py` to match.
3. **Expected results:** test 2 is red before the fix and green after it. Test 4 and
   `test_at8_d7_gate_never_blocks_observation_of_existing_paid_work` stay green.

## Where and how

- Worktree `/root/AIVORA/drama-box/.scratch/a0d-gateway`, branch `feat/a0d-gateway`, HEAD
  `dde40b2`. One commit on top. Never amend. Never stage `.venv`.
- Run while working: `-k at8_d7` in `tests/integration/v3/test_runtime_lanes.py`.
- Run once at the end: `test_runtime_lanes.py`, `test_paid_unit_recovery.py`, `test_fence.py`,
  `test_lock_order.py`, and `make lint`.
  - If an AT-8 subprocess-timing test fails once in a full-file run, re-run it alone (card #423).
- Same rules as `a3r6-fix-brief.md`: real PostgreSQL, the offline env vars,
  `env PATH="/usr/sbin:$PATH"`, `systemd-run --scope -p CPUQuota=45% --quiet`,
  `--basetemp=/tmp/claude-0/a3r6-basetemp`, each command under 10 minutes.
- Offline only. No pushes, merges, `rm`, stash or service restarts. Never print environment
  variables, keys or tokens.

## Report

**Rewrite** `/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/a3r6-fix-REPORT.md`:
- keep §3–§5 as history, under the heading "Ruling request (answered: Ruling A)";
- put the new commit, the red and green lines, and the final suite counts on top.

Top line when done: `A3R-6 FIX: DONE`. Final message: the commit, the node ids and the counts.

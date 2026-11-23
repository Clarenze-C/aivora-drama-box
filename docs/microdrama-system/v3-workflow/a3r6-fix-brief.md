# A3R-6 follow-up (Small): the D-7 gate must still apply to rearm and new submissions

Orchestrator: Opus, 18 Nov 2026. One file and its tests. This is not a new review round. The
Codex check of fix round 1 (`codex-check-a3-fix1.md`) closed A3R-1..A3R-5 and marked **A3R-6
REGRESSED**. It is a money path, so it is fixed here rather than carded.

## The defect

`microdrama/src/microdrama/workers/runtime.py` (~line 295, in the dispatch path after the claim):

```python
blockers = (
    []
    if self._deployment.dispatch_admission is None or self._owns_operation(job)
    else self._dispatch_blockers(job)
)
```

`_owns_operation(job)` skips the D-7 forecast gate whenever the job has **any** provider
operation. That includes two kinds of new paid work that the gate must still refuse:
- `PENDING_SUBMIT`: a submit that has not yet happened;
- `NOT_FOUND`: a rearm.

Codex's probe showed both dispatching their handlers with zero forecast-gate calls while the gate
was over cap.

## The requirement (A3 note §3.2 admission vs observation; the review's A3R-6 fix text)

- **The gate applies** when this dispatch may begin new paid work:
  - no operation yet;
  - an operation in `PENDING_SUBMIT` (submit);
  - an operation in `NOT_FOUND` (rearm).
- **The gate is skipped** only for observation and settlement:
  - an operation already submitted to the provider and being polled (`SUBMITTED` and the
    waiting-external poll);
  - a terminal operation whose result or settlement is being collected.

  Derive the skip set from the operation state machine (`ALLOWED_MOVES` / the state enum). Do not
  hard-code a list that can drift.
- **When the gate refuses** a job that owns a `PENDING_SUBMIT` or `NOT_FOUND` operation:
  - the job defers as BUDGET (`BUDGET_DEFERRED`, the waiting view's WAITING_BUDGET) and retries
    later;
  - the operation stays exactly in its state;
  - nothing is submitted or rearmed;
  - the job must **not** move to NEEDS_RECONCILIATION.

  If `JobService.defer` / `_apply_defer` cannot express that without a design change, stop. Leave
  the code unchanged, write the conflict and your recommended ruling in the report, and finish.

## Tests (in `microdrama/tests/integration/v3/test_runtime_lanes.py`, beside `test_at8_d7_*`)

Tests 1 and 2 must be red on `dde40b2`. Record each red line with a WIP commit on a scratch branch,
never a stash.
1. Over-cap gate, job with a `PENDING_SUBMIT` operation: zero submit calls, the job is
   BUDGET-deferred (not NEEDS_RECONCILIATION), and the operation is unchanged.
2. Over-cap gate, job with a `NOT_FOUND` operation: zero rearm calls, the job is BUDGET-deferred,
   and the operation is unchanged.
3. Over-cap gate, job with a `SUBMITTED` operation: the polling handler runs. The existing A3R-6
   test covers this, and it must stay green.
4. Gate clear, `PENDING_SUBMIT`: exactly one submit.

## Where and how

- Worktree `/root/AIVORA/drama-box/.scratch/a0d-gateway`, branch `feat/a0d-gateway`, HEAD
  `dde40b2`. Commit on top. Never amend. Never stage `.venv` or the untracked `test_zz_probe.py`.
- Run while working: the new tests, then `tests/integration/v3/test_runtime_lanes.py`.
- Run once at the end: `test_runtime_lanes.py`, `test_paid_unit_recovery.py`, `test_fence.py`,
  `test_lock_order.py`, and `make lint`.
- Same rules as `a3-build-brief.md`:
  - real PostgreSQL;
  - the offline env vars and `env PATH="/usr/sbin:$PATH"`;
  - `systemd-run --scope -p CPUQuota=45% --quiet`;
  - `--basetemp=/tmp/claude-0/a3r6-basetemp`;
  - each command under 10 minutes.

  If an AT-8 subprocess-timing test fails once in a full-file run, re-run it alone before
  treating the failure as real.
- Offline only. No pushes, merges, `rm`, stash or service restarts. Never print environment
  variables, keys or tokens.

## Report

Write `/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/a3r6-fix-REPORT.md`:
- the commit;
- red and green lines with node ids;
- the derived skip set and how it was derived;
- anything stopped for a ruling.

Its top line is `A3R-6 FIX: DONE`, or `A3R-6 FIX: NEEDS RULING`. Final message: the commit, the
four node ids and the final counts.

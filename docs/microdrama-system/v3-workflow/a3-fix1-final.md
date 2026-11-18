**A3 FIX1: ALL DONE** — six BLOCKING findings fixed, report at `docs/microdrama-system/v3-workflow/a3-fix1-REPORT.md`. Gate receipts at `86f6e2e` were fully green (no failures, no flakes to triage); no pending-ruling items; 16 SHOULD-FIX/Minor cards listed for the orchestrator.

- **A3R-1** fixed (`c1f3705`) — rewind own-marks now compare against the natural scope identity (`season_id`/`episode_id`/`extension_id`), never the track-row UUID: own-season marks bump+fence again, own-episode marks bump exactly once with correct fence metadata.
- **A3R-2** fixed (`c74fd0b`) — the runtime binds its name-lock check into `JobService`; `lease_guard` and `heartbeat` validate ownership *before* the write (incarnation comparison stays under the row lock), and `_execute` stops immediately on loss — never a Failed, never a finish.
- **A3R-3** fixed (`ccc51c0`) — `settle_cancelled_operations` locks and validates each result's operation against the job, recognizes an already-recorded terminal result (repairs evidence/aftermath without re-transitioning, refuses contradictory evidence); the pass re-runs the idempotent settler until the reservation closes. No terminal transition widened.
- **A3R-4** fixed (`ccc51c0`) — the paid arm serves stale/cancelled-scope NEEDS_RECONCILIATION jobs (job stays NR; current ones left for RESUME) and the recovery-closed quarantined-SUCCEEDED/reconciled-FAILED populations, which discovery retains until accounting completes; money stays outside the operation-lock transaction (LO-2).
- **A3R-5** fixed (`ccc51c0`) — required accounting is derived from the reservation (ACTIVE/EXPIRED holds stay discoverable until settled/released), independently of `submitted_at`, so unsubmitted paid failures with usage are never forgotten.
- **A3R-6** fixed (`dde40b2`) — the D-7 forecast gate is admission-only: it fires solely for dispatches of jobs that own no provider operation; WAITING_EXTERNAL polls, terminal collection and settlement run regardless of a budget refusal (gate-less V1 compositions skip the check entirely).

Final sweeps at `dde40b2`: `tests/integration/v3` **302 passed in 443.84 s** (races green in the same run, CPU-quota'd) and `make lint` clean.

Node ids:
- `tests/integration/v3/test_fence.py::test_rewind_own_season_mark_bumps_and_fences_the_season_scope`
- `tests/integration/v3/test_fence.py::test_rewind_own_episode_mark_bumps_once_and_reports_the_fence`
- `tests/integration/v3/test_fence.py::test_settle_cancelled_terminal_replay_settles_again_after_crash_before_money`
- `tests/integration/v3/test_fence.py::test_settle_cancelled_validates_the_linked_operation`
- `tests/integration/v3/test_fence.py::test_recovery_pass_settles_stale_needs_reconciliation_paid`
- `tests/integration/v3/test_fence.py::test_recovery_pass_completes_accounting_after_quarantined_closure`
- `tests/integration/v3/test_fence.py::test_recovery_keeps_unsubmitted_paid_failure_until_accounting_completes`
- `tests/integration/v3/test_runtime_lanes.py::test_at8_ownership_loss_inside_the_handler_fences_the_guarded_write`
- `tests/integration/v3/test_runtime_lanes.py::test_at8_d7_gate_never_blocks_observation_of_existing_paid_work`

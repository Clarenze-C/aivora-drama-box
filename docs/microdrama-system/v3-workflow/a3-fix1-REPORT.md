# A3 fix round 1 — BLOCKING findings from `codex-review-a3.md`

A3 FIX1: ALL DONE

Worktree `/root/AIVORA/drama-box/.scratch/a0d-gateway`, branch `feat/a0d-gateway`, base `86f6e2e`.
Builder: GLM, 18 Nov 2026. Gate receipts at base: `check.exit=0`, `pilot.exit=0`,
`overall.exit=0` — no failing node ids, so there are no gate failures to triage and no Flakes.
Review verdict: FIX-REQUIRED — six BLOCKING findings (A3R-1..A3R-6); A3R-7..A3R-15 and the
Minor list are SHOULD-FIX/test-oracle → Cards below.

## Status table

| Finding | Severity | Status | Commit | Red line (on `86f6e2e`) | Green line | Node ids |
|---|---|---|---|---|---|---|
| A3R-1 own_bump scope identity | BLOCKING | fixed | `c1f3705` | `assert False is True` at `test_fence.py:1573` (season: no bump, no sweep) and `:1613` (episode: `content_revision_bumped` False) | `40 passed` (`test_fence.py` whole file, 38+2) | `test_rewind_own_season_mark_bumps_and_fences_the_season_scope`, `test_rewind_own_episode_mark_bumps_once_and_reports_the_fence` |
| A3R-2 ownership in lease_guard/heartbeat | BLOCKING | fixed | `c74fd0b` | `AssertionError: assert 'heartbeat-done' not in ['handler', 'heartbeat-done', 'write-done']` at `test_runtime_lanes.py:503` | `1 passed`; sweeps: `test_runtime_lanes.py` 12/12, `tests/unit/core/test_core_jobs.py` 76/76, `tests/unit/llm` 123/123 | `test_at8_ownership_loss_inside_the_handler_fences_the_guarded_write` |
| A3R-3 settle_cancelled terminal replay | BLOCKING | fixed | `ccc51c0` | `InvalidTransition: provider operation SUCCEEDED -> SUCCEEDED is not allowed` (`provider_ops.py:357`, raised out of `run_recovery_pass`); linkage: `Failed: DID NOT RAISE SchemaInvalid` | `5 passed` (the group's node ids); sweeps `test_fence.py` 45/45, `test_core_jobs.py` 76/76 | `test_settle_cancelled_terminal_replay_settles_again_after_crash_before_money`, `test_settle_cancelled_validates_the_linked_operation` |
| A3R-4 paid arm for stale NR + closed jobs | BLOCKING | fixed | `ccc51c0` | `AssertionError: assert 'paid:settled:SUCCEEDED' in ['skipped:NEEDS_RECONCILIATION:PENDING_SUBMIT']` (`test_fence.py:1191`) and `... in []` for the quarantined closure (`:1240`) | `5 passed`; sweeps as A3R-3 | `test_recovery_pass_settles_stale_needs_reconciliation_paid`, `test_recovery_pass_completes_accounting_after_quarantined_closure` |
| A3R-5 completion predicate ignores submitted_at | BLOCKING | fixed | `ccc51c0` | `AssertionError: assert 'paid:settled:FAILED' in []` (`test_fence.py`, zero candidates: the FAILED result never set `submitted_at`) | `5 passed`; sweeps as A3R-3 | `test_recovery_keeps_unsubmitted_paid_failure_until_accounting_completes` |
| A3R-6 D-7 gate on observation dispatches | BLOCKING | fixed | `dde40b2` | `AssertionError: assert 'BUDGET_DEFERRED' == 'EXECUTED'` at `test_runtime_lanes.py:814` (red run at pre-fix head `ccc51c0`; the gate path there is byte-identical to `86f6e2e` for this finding) | `1 passed`; file sweep `test_runtime_lanes.py` 13/13 (one transient isolation flake mid-session, see Flakes) | `test_at8_d7_gate_never_blocks_observation_of_existing_paid_work` |

## Flakes

None in the gate — it passed at `86f6e2e` (`671 passed` in `check.log`, pilot OK, `overall.exit=0`).
One transient during THIS session (not a gate node): `test_at8_isolation_two_processes_serve_their_own_queues`
failed once in a full-file `test_runtime_lanes.py` run under the 45% CPU quota (subprocess
timing), then passed alone (19.3 s) and in the re-run full file (13/13) with the final code.

## pending-ruling

## Cards

- A3R-7 — collector replay assumes quarantine evidence exists; installation authority from
  operation state alone.
- A3R-8 — LLM recovery aftermath: separate AD-11/evidence transactions, terminal replay
  transitions, UNKNOWN scan reachability, no recovery driver wired.
- A3R-9 — a season mark sweeps unmarked child scopes (`_sweep_cancellable` wildcards).
- A3R-10 — completion/defer-boundary lease-loss races escape as raw Conflict (no
  stop-without-finish outcome).
- A3R-11 — migration 0035 non-object input NULL escape in the fence CHECK.
- A3R-12 — A-T18 fake provider dedups submit journal entries; UNKNOWN rerun vacuous;
  no-lease-revival assertions incomplete.
- A3R-13 — A-T8/A-T12a missing V3 coverage (admission matrix, LlmStep admission callable,
  guarded-write incarnation, recovery-to-completion drive, rewind edges).
- A3R-14 — §7 races synchronized by sleeps; T4/T2/T7b weaker than reported.
- A3R-15 — W1 tracer substring match accidentally covers the V3 begin/rearm functions.
- Minor — `jobs.py:1451`: multi-result operation locks not id-ordered (linkage validation
  landed with A3R-3; the ordering did not).
- Minor — `v3_collect.py:146` / `cancel_outbox.py:425`: recovery bypasses need audited
  authority + linkage validation.
- Minor — `v3_recovery.py:195`: success evidence created with empty artifact/receipt refs.
- Minor — `v3_tracks.py:1583`: recheck cancellability under the job lock.
- Minor — `v3_tracks.py:1398`: season cancellation does not advance child display revisions.
- Minor — `runtime.py:281`: forecast gate precedes workflow refusal (undeclared V3 job can
  get BUDGET_DEFERRED instead of WORKFLOW_MISMATCH).
- Minor — `test_migrations.py:1212`: A-T16 preservation compares jobs only.

## pending-ruling

(none)

## Deviations

- **A3R-4 arm naming:** the review's fix asks for "the observation-only paid arm for
  stale/cancelled-scope NEEDS_RECONCILIATION jobs" plus durable rediscovery after a
  `resolve_reconciliation` closure. Implemented by WIDENING `JobService.settle_cancelled_operations`
  (the §4.1 settlement arm the note names) to serve the three populations — CANCELLED
  (unchanged, `settled_after_cancel` aftermath), stale/cancelled-scope NEEDS_RECONCILIATION
  (operations + evidence only, job stays NR for the operator's resolution), and
  recovery-closed SUCCEEDED(quarantined)/FAILED(reconciled) — instead of adding a second
  method. No new name, one audited transaction shape, N3R4-1's separate completion
  predicates honoured (only CANCELLED writes `settled_after_cancel`). For the closure half of
  A3R-4 the "retain a durable aftermath item that survives the closure" option was taken (the
  quarantined/reconciled outcome flags + the ACTIVE/EXPIRED reservation keep the job
  discoverable), not "complete settlement before closing" — `resolve_reconciliation` itself is
  unchanged.
- **A3R-4 routing, advisory:** routing of NR candidates uses a plain-read classification
  computed in discovery (`RecoveryCandidate.scope_classification`, values
  current/stale/cancelled/future); the arm re-validates authoritatively under the fence locks
  (fence_classify) and refuses a current NR job. Staleness and cancellation are monotone, so
  an advisory non-current can never flip back; an advisory current may go stale right after
  and is picked up by the next pass (OQ-2's plain-read philosophy).
- **A3R-4 discovery also retains reconciled-FAILED closures.** The review names only the
  SUCCEEDED quarantine closure; `resolve_reconciliation(FAILED)` has the identical loss shape
  (closes the job with an ACTIVE reservation and no settlement check), so the discovery
  predicate covers both (`outcome @> {"quarantined": true}` on SUCCEEDED, `{"reconciled": true}`
  on FAILED). Same defect, same arm — not a redesign.
- **A3R-6 gate placement.** "Evaluate the live forecast gate at actual begin/rearm/new-submit
  admission boundaries" is implemented at the dispatch boundary the runtime can see: the gate
  fires only for a dispatch whose job owns no provider operation yet (the dispatch that may
  begin/submit new work); a dispatch of a job that already owns its operation is
  polling/collection/settlement and is never gated. The gate callable stays a deployment
  attribute (`dispatch_admission`); moving it inside the LLM/paid submit seams would have
  re-plumbed the composition (a redesign), and the discriminator matches §3.2's
  observation-vs-admission split exactly. The gate is not consulted at all when no gate is
  registered (V1 compositions unchanged).
- **A3R-3 linkage validation included, ID-ordering not.** The finding's fix text ("lock and
  validate the linked operation") is implemented (operation locked FOR UPDATE, job linkage
  enforced, `SchemaInvalid` on a foreign operation). The Minor item "acquire multiple
  operation locks in ID order" is NOT implemented (a Card).
- **Red-line provenance:** A3R-2/A3R-6 reds were captured at the pre-fix heads of their own
  commits (`c1f3705`/`ccc51c0`), not at `86f6e2e` — the code paths under test were untouched
  by the intervening commits (verified by the diff scope of each commit). All other reds ran
  on `86f6e2e` itself.

## Transaction-inventory changes

Against `a3-build-REPORT.md`'s inventory:

- `P2 settle_cancelled_operations` row — lock sequence UNCHANGED in rank order (#2/#3
  `fence_classify` SHARE → #5 jobs FOR UPDATE → #6c `provider_operations` FOR UPDATE/UPDATE →
  evidence inserts), with two additions inside the same transaction: the per-result operation
  lock/validation SELECT (rank 6c, before the transition UPDATE — same rank, same row), and
  terminal-replay recognition (a read on that locked row; no new locks). The aftermath write
  (`settled_after_cancel` + event) now runs only for the CANCELLED population; the NR /
  recovery-closed populations add no job-row writes at all.
- `run_recovery_pass` — the discovery transaction stays one plain readonly read (plus, per
  NEEDS_RECONCILIATION row, the two documented plain-read helpers `scope_cancelled` /
  `current_revision` — no locks, OQ-2's admission-read class); the settlement transaction is
  the audited `settle_cancelled_operations` row above; money posting stays after commit
  (`paid_settler`), preserving LO-2.
- `WorkerRuntime._execute` D-7 row — the gate evaluation gains one preceding plain readonly
  read (`SELECT id FROM provider_operations WHERE job_id = … LIMIT 1`) when a gate is
  registered; no locks, no new transaction class. Gate-less deployments skip it entirely.
- A3R-1 (`rewind_for_amendment`) and A3R-2 (`lease_guard`/`heartbeat`) add no locks and no
  transactions: the own-mark comparison is in-memory; the ownership validator runs on the
  runtime's dedicated name-lock connection (rank 0, LO-7, never inside a data transaction),
  before the guard's `FOR SHARE`.

## Resume here

A3 FIX1: ALL DONE — all six BLOCKING findings fixed (`c1f3705` A3R-1, `c74fd0b` A3R-2,
`ccc51c0` A3R-3/4/5, `dde40b2` A3R-6). Final sweeps at `dde40b2`: `tests/integration/v3`
whole directory **302 passed in 443.84 s** (293 at the `86f6e2e` base + the 9 new fix-round
tests; every §7 race green in the same run, under `systemd-run` 45% CPU quota, nothing else
heavy in the session) and `make lint` clean (ruff check + format, 674 files). No
pending-ruling items; nothing staged beyond the four commits; `.venv` and the neutralized
`test_zz_probe.py` never staged. Ready for the Codex check of these fixes (scoped to
A3R-1..A3R-6), then the orchestrator's gate re-run.

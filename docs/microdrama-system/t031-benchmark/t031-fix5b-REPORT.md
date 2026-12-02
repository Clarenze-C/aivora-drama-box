T031 FIX5B: DONE

# Base and head

- Base: `32beb3e` (fix5 review round, verified with `git rev-parse HEAD` before work)
- Head: `bda5365` — `fix(microdrama): t031 fix5b - restore termination recovery in the
  scoped billing pass` (branch `feat/t031-fix4`, worktree `.scratch/t031-fix4`; one commit
  for the package: implementation + red-first tests)

# What changed

- `microdrama/src/microdrama/rendering/janitor.py:196-231` — `Janitor.sweep_billing`
  now runs `self._sweep_provider_orphans(now, report, lease_ids=lease_ids)` FIRST, before
  `_sweep_billing_ingestion` and `_sweep_terminal_leases` (order requirement). Docstring
  records the fix5b contract.
- `janitor.py:688-825` — `_sweep_provider_orphans` gained a `lease_ids` keyword scope.
  It reuses the existing full-sweep phase — the F-1 tail (`_stop_terminate_and_verify`,
  stop → terminate → verify → close, runpod-only selection with the CR-3 superseded and
  CR-9 account guards) is the SAME code, not a second implementation:
  - `janitor.py:725-737` — the scan (`find_owned`) still runs and still publishes
    `_present_owned_pod_ids`, so the billing-ingest F-1 deferral (an unverified terminal
    pod present in the scan defers ingest) now works in the scoped pass too.
  - `janitor.py:740-741` — scope guard: only pods the given leases name are ever read
    for action (`SELECT DISTINCT pod_id FROM pod_leases WHERE id = ANY(%s)`).
  - `janitor.py:749-757` + `janitor.py:776` — the unverified-terminate selection gains
    `AND cur.id = ANY(%s)` when scoped; unscoped SQL is byte-identical (empty `scoped`
    fragment, same params), so the full sweep is unchanged.
  - `janitor.py:819-824` — when scoped, the pass recovers termination only: late-pod
    adoption and plain orphan stops stay full-sweep jobs.
  - A failed terminate is recorded as a report failure + `janitor.action_failed`
    evidence; every later pass retries the tail until `record_terminate_verified` and
    `close_storage_ownership` complete (retry-until-confirmed requirement).
- `experimental_world.py` untouched — `ingest_provider_billing` (~746) still resolves
  this experiment's lease ids and calls `sweep_billing`; the pre-pod dry-run (~1538) and
  input-bytes (~668) fixes are untouched (their suites pass).

# Tests (red first, then green)

New: `microdrama/tests/unit/pipeline/test_t031_fix5b_termination_recovery.py` — the
composed office harness (register-shaped world over `build_experiment_world`) with a
scripted Runpod that serves the owned scan and can fail the terminate DELETE. The
finding's state is seeded the way the system leaves it (the set-once schema guards
forbid mutating a verified terminate back): a second-generation acquisition whose lease
is RELEASED with the late pod attached, terminate unverified, storage ownership open.

**Red on `32beb3e`** (all three failed at the same first assertion):
`AssertionError: the scoped billing pass never retried termination`
`assert 'pod-at17-2' in ['pod-at17-1', 'pod-at17-1']`
(the two `pod-at17-1` DELETEs are the drive's pre-existing AT-17-fixture
stop-escalation quirk; the scoped pass never touched the late pod).

**Green on `bda5365`** (basetemp `/tmp/claude-0/t031-fix5b-basetemp`):
- `test_t031_fix5b_termination_recovery.py` — 3 passed in ~30 s:
  (a) retry until confirmed; cleanup `PENDING` while the terminate fails, `VERIFIED`
  only after the retry verifies and ownership closes at exactly that instant;
  (b) the foreign experiment's pod is never read/stopped/terminated/billed, its lease
  row and events untouched, while the own pod IS recovered;
  (c) one pass: terminate attempted, no billing pull for the still-running pod, the
  hold stays `ACTIVE`, the retry backoff moves, `cleanup_state` PENDING.
- Targeted regressions (janitor/rendering sweep coverage + the fix5 files), all green:
  - fix5 files + `test_workers_janitor.py` — 16 passed
  - `test_t045_billing_ingestion.py`, `test_t045_storage_ownership.py`,
    `test_t045_finality_port.py`, `test_t031_hcf_f1_receipts.py` — 50 passed
  - `test_t031_h2b_p4_resolution.py` — 12 passed
  - `test_t031_h2b_p3_ambiguity.py` — 29 passed
  - `test_t031_hcf_f3_finality.py`, `test_lease_shutdown.py`, `test_t031_r5b_boot.py`,
    `test_lease_lifecycle.py` — 40 passed
  - `test_t031_r5e_results.py`, `test_t031_r5f_billing_verify.py`,
    `test_benchmark_experiments.py` — 21 passed
- `make check` NOT run (per instructions); the chain runner's verify step runs the full
  suite. Ruff lint + format applied to the two touched files.
- Offline/mock only: no RunPod or paid API call, no benchmark CLI invocation, no paid DB.

# Open questions

None. One judgment call to flag for the check: the scoped recovery covers the finding's
case — an ATTACHED pod the scan still sees (retry termination through the provider
seam). The full sweep's CR-2 "complete by absence" pass stays full-sweep only: it makes
no provider call and the finding's pod is present-and-accruing, so it is outside this
round's scope.

---

# Fix round 1 (Codex review of `bda5365`, 24 Nov) - five BLOCKING findings

- Base: `bda5365`
- Head: `215a3fe` - `fix(microdrama): t031 fix5b review round - close the five scoped-pass
  BLOCKING findings` (branch `feat/t031-fix4`, tree clean)

## What changed

- `benchmark_service.py` (`BenchmarkService.sweep`) - when the open-acquisition query
  finds nothing, a fallback selects a `NO_CREATE_PROVEN` acquisition whose resolution is
  contradicted, so the scoped pass runs and retries the late pod's terminate before the
  terminal-lease branch reads it.
- `janitor.py`:
  - `sweep_billing` runs `_complete_absent_terminal_terminates(lease_ids=...)` between
    the recovery tail and billing ingestion.
  - `_not_superseded` (new; one helper for the orphan, by-absence and billing
    selections): the full sweep's SQL is unchanged; scoped, later leases count only among
    the given ids, and a handover to a lease OUTSIDE the scope is read from the handing
    lease's own `pod_lease.transferred_away` event (the only path that puts a later lease
    on an existing Pod), so a transferred pod is still never terminated.
  - The scoped live-holder read is `id = ANY(%s) AND pod_state <> 'RELEASING'`.
  - `_scoped_unverified_terminates` (new): the scoped recovery selection - a terminal
    lease with an unverified terminate, or a live RELEASING one; both run the SAME
    `_stop_terminate_and_verify` tail.
  - By absence also completes a live RELEASING lease (scoped only), and the scoped billing
    selection defers such a lease while its terminate is unverified.
- `experimental_world.py` (`CanonicalExperimentWorld.cleanup`) - `shutdown()` only when the
  lease is not EXPIRED/ORPHANED.

## Tests

`test_t031_fix5b_termination_recovery.py` (extended): 8 new items, one test per finding -
F4 has three cases (the retry verifies / its stop is refused / the DELETE's 503 deleted
the pod), F5 covers EXPIRED and ORPHANED.

**Red on `bda5365`** (re-run against the pristine HEAD sources through `git archive` +
pytest `-o pythonpath=`; all 8 failed):
- F1 `no scoped pass ran for a proven-only experiment: the contradicted late pod was never terminated`
- F2 `a pod the scan no longer sees was never completed by absence`
- F3 `a lease-table read of the scoped pass is not restricted to the experiment's lease ids`
  (the live-holder read and both supersession reads)
- F4 `scoped billing was pulled before the termination` / `the sweep aborted in its cleanup
  loop: the scoped pass left the interrupted shutdown to it` / `scoped billing was pulled
  before the interrupted shutdown's termination was retried`
- F5 `Conflict: lease is not live` (EXPIRED and ORPHANED)

**Green on `215a3fe`:**
- `test_t031_fix5b_termination_recovery.py` - 11 passed.
- Targeted (janitor, rendering, benchmark and fix5 files, 26 files): 293 passed, 5 failed.
  The 5 are `test_l6_live_policy_never_widens_production_eligibility` in
  `test_t031_h2b_lf_luna.py`, caused by a PRE-EXISTING leak: three thread-based tests in
  `test_t031_h2b_p3_ambiguity.py` leave the `_PatchedPolicy` no-op validate installed
  (a scratch plugin attributed it). It shows only when `lf_luna` is listed after
  `p3_ambiguity`; with the leak neutralized the same order passes 129/129, and
  `make check`'s alphabetical order is unaffected. Card #509.
- `make check` once: `make check: all offline checks passed` (3187 unit / 462 contract /
  279 integration).
- Offline/mock only: no RunPod or paid API call, no benchmark CLI invocation, no paid DB.

## Cards

- #509 - `_PatchedPolicy` is entered from two threads and can leak its patch (test hygiene).
- #510 - `settle_billed_lease` still reads every lease of a pod by pod id (evidence only)
  under the scoped pass; a ruling is needed on whether the scope invariant reaches the
  ledger core.

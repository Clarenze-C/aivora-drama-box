T031 fix5b is done. Summary:

**T031 FIX5B: DONE** — report at `docs/microdrama-system/t031-benchmark/t031-fix5b-REPORT.md` (main checkout, not committed).

**The fix** (`bda5365`, base `32beb3e`, one commit):
- `Janitor.sweep_billing` (`janitor.py:196`) now runs the orphan-scan phase **first**, scoped to the caller's lease ids, before billing ingestion and terminal settlement.
- `_sweep_provider_orphans` (`janitor.py:688`) gained the `lease_ids` scope while **reusing the same F-1 tail** — no second implementation: the scan still publishes pod presence (which also activates the billing-ingest F-1 deferral in the scoped pass), only the given leases' pods are candidates (`janitor.py:740`), the unverified-terminate selection gains `AND cur.id = ANY(%s)` (`janitor.py:776`), and the unscoped SQL is byte-identical so the full sweep is unchanged. Adoption and orphan stops stay full-sweep-only (`janitor.py:819`).
- Retry-until-confirmed falls out of the existing design: a failed terminate is recorded as a failure, and every later pass retries the tail until `record_terminate_verified` + `close_storage_ownership` complete.

**Tests** (`test_t031_fix5b_termination_recovery.py`, red-first): the finding's state is seeded the way the system leaves it — the set-once schema guards block mutating a verified terminate back, so the suite inserts a second-generation acquisition whose lease is RELEASED with the late pod attached, terminate unverified, ownership open. All three failed on `32beb3e` with *"the scoped billing pass never retried termination"* and pass on `bda5365` (a: retry until verified, cleanup PENDING→VERIFIED; b: the foreign experiment's pod never read/stopped/terminated/billed; c: no billing pull for the running pod, hold stays ACTIVE, backoff moves).

**Regressions**: 171 tests green across the fix5 files, workers-janitor, t045 billing/ownership/finality, hcf f1/f3, p3/p4 resolution, lease shutdown/lifecycle, r5b/r5e/r5f and benchmark experiments; `experimental_world.py` untouched (all three fix5 fixes intact). `make check` was not run, per instructions. Offline/mock throughout.

One judgment call flagged in the report: the scoped recovery covers attached pods the scan still sees (the finding's accruing-storage case); the full sweep's CR-2 complete-by-absence pass stays full-sweep only, since it makes no provider call and sits outside this finding.

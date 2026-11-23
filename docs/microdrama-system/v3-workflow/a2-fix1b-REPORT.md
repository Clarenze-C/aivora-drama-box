# A2 fix 1b report — the two money-path leftovers from the Codex check + the slow caption test

Builder: GLM. Base: `feat/a0d-gateway` @ `3b5cb33` (A2 fix1 + V1-LOCKFIX done). Binding: the fix1b
brief, `LOCK-ORDER.md` v1.3, `a2-build-brief.md` test rules. Source findings:
`codex-check-a2-fix1.md` (both items re-confirmed at HEAD `3b5cb33`). Operator-approved Small fix:
no further Codex round; Opus verifies from the red and green lines below.

## A2 FIX1B: ALL DONE

Commit: `7d580fc (base 3b5cb33)`. All four required suites green with the tracer enforcing
(`MD_LOCK_TRACER` unset → enforce, the conftest default) and offline defaults throughout.

| Id | Status | Commit | Red line (at `3b5cb33`) | Green line | Node ids |
|---|---|---|---|---|---|
| A2R-1 residual (ingestion per-Pod guard) | DONE | see above | `AssertionError: the ingester never queued on the per-Pod guard and committed inside verification's revalidation→evidence window: the verification then persisted MISMATCHED with bucket sum 500000 against the 600000 invoice while the stored sum had already become 600000 — the false MISMATCHED of the A2R-1 residual` (1 failed in 13.19s) | `1 passed in 10.54s` | `tests/integration/v3/test_budget_concurrency.py::test_ingestion_waits_on_the_per_pod_guard_through_the_revalidation_window` |
| A2FIX1-M1 (unreserved CREDIT in provider spend) | DONE | see above | `assert (0, 100000) == (0, 0)` / `At index 1 diff: 100000 != 0` (1 failed in 10.79s) | `1 passed in 9.88s` | `tests/integration/v3/test_cost_ledger.py::test_unreserved_credit_is_recorded_but_never_provider_spend` |
| Slow caption test | DONE | see above | baseline **301.74s** (`1 passed`, `--timeout=560`, CPUQuota=45%) vs the 300s pytest timeout that the gate hit | **81.44s** (`1 passed`, default 300s timeout); 75.27s in the full-file run | `tests/integration/pipeline/test_repair_media_chain.py::test_caption_defect_rebuilds_outputs_then_resolves_and_reopens` |

## Fixes

- **A2R-1 residual** (`src/microdrama/budget/billing.py`, `_ingest_in_transaction`): the upfront
  plan now also takes `(451050, "{provider_account_ref}:{pod_id}")` for every distinct
  (account, Pod) pair among the ingested buckets — appended to the same `plan` list and taken by
  the same single `_plan_billing_advisories` call (no separate lock call), so the family's sorted
  order holds (451045 → 451046 → 451047 → 451050, key-sorted inside each class). An ingester can
  no longer add a Pod's bucket between the verification's final revalidation and its evidence
  insert: the decision and the membership change now serialize, whichever lands first.
- **A2FIX1-M1** (`src/microdrama/budget/reports.py`, provider panel query): the settled FILTER is
  now `c.kind <> 'CREDIT' AND (...)` — one exclusion in front of the whole aggregation, which
  covers the unreserved branch (`OR c.reservation_id IS NULL`) that leaked the credit into
  settled spend. The accrued branch was already kind-restricted; credits stay visible in the
  charge row and the account's `credits_micro_usd` (both asserted by the new test).
- **Caption test runtime** (`src/microdrama/pipeline/runner.py` + the test file): profiling (a
  throwaway scratchpad plugin wrapping every ffmpeg seam) showed **263.3s of the 296.9s was
  ffmpeg**, dominated by the W06 `edit.variants_and_hooks` derivative wave — the 48s timeline is
  re-encoded once per derivative (master 26.5s, variants 15.6–26.2s each, hooks and every burn
  9.7–19.6s each). `MockPipelineRunner.w06_edit` gained a keyword-only `variants_and_hooks=True`
  param (every existing caller unchanged); the caption test and the shot-defect test pass
  `variants_and_hooks=False` through `_run_to_assembled`. No assertion was weakened: neither test
  asserts anything about derivatives, and with none exported the repair's variant/hook rebuilds
  (`rebuild_burned_variants`, hooks rebuild) are the honest documented no-ops ("a rebuild never
  invents a derivative the original export did not produce").

## Race test design (A2R-1 residual)

`_bounded_races` (bounded `lock_timeout`, retries disabled), start barrier before the first lock
(the racers' threads), two real connections. The main connection holds
`LOCK TABLE runpod_billing_period_evidence IN SHARE ROW EXCLUSIVE MODE`, which parks the
verification exactly at its evidence INSERT — strictly after the final revalidation, while it
holds the whole plan including the per-Pod guard (observed blocked via `pg_stat_activity`). The
ingester then delivers the missing middle bucket inside that window. Red at base: no guard in
the ingester's plan → it commits → the verification persists MISMATCHED (500k) against the
already-current 600k. Green: the ingester queues on the guard (the §10 blocked-chain
observation, `pg_blocking_pids`), the verification serializes on the old set (MISMATCHED, 500k),
and the middle bucket commits strictly after — current sum 600k, decided set consistent.

## Green verification (tracer enforcing, CPUQuota=45%, offline defaults)

| Suite | Result |
|---|---|
| `tests/integration/v3/test_budget_concurrency.py` | `20 passed in 49.20s` |
| `tests/integration/v3/test_cost_ledger.py` | `15 passed in 34.20s` |
| `tests/unit/budget` | `237 passed in 139.06s` |
| `tests/integration/pipeline/test_repair_media_chain.py` | `4 passed in 189.99s` (caption 75.27s, shot-defect 74.99s) |

`make lint` clean (ruff check + format) immediately before the commit.

## Caption test durations

- Before: **301.74s** (and 296.91s in the profiled run) — over the 300s pytest timeout that the
  gate enforces.
- After: **81.44s** standalone (75.27s inside the full-file run) — well under the 120s target;
  the timeout was not raised.

## Deviations

1. **`test_shot_defect_re_renders_through_the_routed_attempt_path` got the same
   `variants_and_hooks=False` flag** as the caption test (same helper, same 300s timeout, ~275s
   baseline — the same gate flake one base-bump away). Test-only; none of its assertions touch
   derivatives. Full file green above.
2. **`src/microdrama/pipeline/runner.py` touched** (the mock-pipeline runner is test
   infrastructure — `mock=True`, offline-only — so this stays a test-only change in effect; the
   keyword defaults to True, leaving every other caller byte-identical in behavior).
3. One environmental note, not a deviation from the brief: the first full concurrency-suite run
   had 1 failure (`test_reserve_races_amendment_raise_between_two_reserves`, `BudgetExhausted`)
   because I ran it in parallel with the unit suite (CPU contention shifted that race's
   interleaving). It passed alone (13.54s) and the full suite then passed clean on a quiet
   machine (`20 passed in 49.20s`). Race suites in this repo should not run concurrently with
   other loads.

## Observations (not acted on)

- An OPEN (skipped) bucket insert for a Pod is covered by neither verification's revalidation
  (which re-reads buckets/allocations only) nor the new guard; a skip landing between the
  `unresolved_skip` read and the evidence insert would not be seen by that verification. Outside
  the Codex finding (stored-bucket membership); left for the orchestrator to card if wanted.

## Resume here

Nothing left: commit `7d580fc` on `feat/a0d-gateway` (base `3b5cb33`), all items DONE, report
final. Next owner: the orchestrator's gate (`make check`).

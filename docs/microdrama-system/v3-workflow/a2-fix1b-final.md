**A2 FIX1B: ALL DONE** — commit `7d580fc` on `feat/a0d-gateway` (base `3b5cb33`), report at `docs/microdrama-system/v3-workflow/a2-fix1b-REPORT.md`.

- **A2R-1 residual** — ingestion's upfront plan now takes `(451050, "{provider_account_ref}:{pod_id}")` for every ingested bucket's Pod through the same `_plan_billing_advisories` call (no separate lock; family sort order holds). Red: `MISMATCHED with bucket sum 500000 against the 600000 invoice while the stored sum had already become 600000` → green `1 passed`.
- **A2FIX1-M1** — provider spend aggregation excludes `CREDIT` (`c.kind <> 'CREDIT'` in front of the settled FILTER, covering the unreserved branch); credits stay visible in the charge row and account `credits_micro_usd`. Red: `assert (0, 100000) == (0, 0)` → green `1 passed`.
- **Caption test** — profiled: 263.3s of 296.9s was ffmpeg, ~210s of it the W06 variant/hook derivative wave re-encoding the 48s timeline per derivative. `MockPipelineRunner.w06_edit` gained `variants_and_hooks=True` (all other callers unchanged); the caption and shot-defect tests skip the un-asserted wave, with the repair's derivative rebuilds remaining documented no-ops. **301.74s → 81.44s** (75.27s in-file), timeout untouched, no assertion weakened.

Green with the tracer enforcing, CPUQuota=45%, offline defaults: `test_budget_concurrency.py` 20 passed · `test_cost_ledger.py` 15 passed · `tests/unit/budget` 237 passed · `test_repair_media_chain.py` 4 passed. `make lint` clean before the commit. One flake note (report §Deviations 3): the concurrency suite had 1 failure only when I ran it parallel with the unit suite — passed alone and clean on the quiet full rerun; race suites here shouldn't run under concurrent load. Node ids:

- `tests/integration/v3/test_budget_concurrency.py::test_ingestion_waits_on_the_per_pod_guard_through_the_revalidation_window`
- `tests/integration/v3/test_cost_ledger.py::test_unreserved_credit_is_recorded_but_never_provider_spend`
- `tests/integration/pipeline/test_repair_media_chain.py::test_caption_defect_rebuilds_outputs_then_resolves_and_reopens`

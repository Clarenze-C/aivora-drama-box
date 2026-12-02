T031 FIX5C: DONE

- **Base:** `215a3fefb80fad80153e7fd1ebb652b121a1c103` · **Head:** `44b6f4bc5295bc7c131cc41d38a618c1ae62e340` (`feat/t031-fix4`, one commit, tree clean).
- **Changed:** `microdrama/src/microdrama/rendering/janitor.py`, `microdrama/src/microdrama/pipeline/benchmark_service.py`. New tests:
  `microdrama/tests/unit/pipeline/test_t031_fix5c_scoped_pass_janitor.py` (janitor level) and `…_scoped_pass_benchmark.py` (composed sweep).
  `ruff check` and `ruff format --check` are clean on all four files. Logs: `/tmp/claude-0/t031-fix5c-logs/`.

| Finding | What changed | Red on `215a3fe` | Green test |
|---|---|---|---|
| **F1** `janitor.py:743` | No behaviour change (allowed by the ruling). Docstrings now say what the allocation reads (`janitor.py:244-256`, `:1255-1261`). The test proves the conditions: allocations equal the full sweep's (a mirror chain only the full sweep ingests), a re-ingest by the full sweep and by the scoped pass adds nothing (5 allocations, 500 000 µUSD posted once), and experiment 2's root lease row and events are unchanged. No double-count, so nothing to fix. | **Green on the base too.** It is a proof test; the base already meets the ruling. | `test_fix5c_f1_scoped_ingest_writes_the_full_sweeps_chain_allocations_once` |
| **F2** `janitor.py:744` | The scoped pass fails closed: billing is deferred unless this pass's scan proved the pod gone (`_scan_proves_gone`, `janitor.py:792`; deferral `:1338-1355`). This covers a failed list call and a pod bound after the scan. | `AssertionError: [{'subject': 'pod:pod-t045-bill', 'action': 'billing_ingest', 'outcome': 'INGESTED', 'detail': '1 bucket(s) stored'}]` (both lease shapes). Composed: `billing was ingested for an ACTIVE lease in RELEASING while the provider list call failed, before the termination was retried` | `test_fix5c_f2_a_failed_list_call_defers_scoped_billing[terminal lease]` and `[interrupted shutdown]`; `test_fix5c_f2_failed_list_call_defers_billing_until_the_terminate_is_confirmed` |
| **F3** `benchmark_service.py:1911` | `sweep()` collects the open and the contradicted proven acquisitions and runs one scoped pass per distinct `authorization_sha256` (`benchmark_service.py:1889-1935`). One authorization is still one pass. | `the later contradicted acquisition's pod was never terminated: the scoped pass ran only under the oldest acquisition's namespace, account and credential` | `test_fix5c_f3_each_contradicted_acquisition_is_swept_under_its_own_authorization` (scan and DELETE under the second credential; the first acquisition's finished cleanup is untouched) |
| **F4** `janitor.py:1063` | The scoped leases' pod bindings are read BEFORE the scan (`janitor.py:836-853`, kept in `_scan_bound_pod_ids`). A pod not in that set is never declared absent (`:1126`) and its billing is deferred. | `a pod attached after the scan was declared terminated by absence from that scan` | `test_fix5c_f4_a_late_pod_attached_after_the_scan_is_never_absent_from_it` (the real `_adopt_late_pod` runs between the scan and the comparison; the pod stays unverified, its storage open, nothing billed; the next pass terminates it) |
| **F5** `janitor.py:907` | The tail records `self._now()` after the terminate read-back (`janitor.py:739`). Absence records the scan's own instant `_scanned_at` (`:878`, `:1147`). Never the sweep start. | Tail: `the verified terminate is 2026-11-02 14:59:50+00:00, not the provider's confirmation 2026-11-02 15:00:10+00:00: the sweep start was recorded`. Absence: `… not the absence scan's instant 2026-11-02 15:00:05+00:00 …`. Composed: `the verified terminate is 2026-11-13 15:59:50+00:00, not the provider's confirmation 2026-11-13 16:00:10+00:00: the sweep start was recorded` | `test_fix5c_f5_tail_records_the_confirmed_terminate_and_keeps_the_final_hour`; `test_fix5c_f5_absence_records_the_scan_instant_not_the_sweep_start`; `test_fix5c_f5_releasing_lease_keeps_the_confirmed_terminate_through_the_shutdown` (hh:59:50 to hh+1:00:10; the later shutdown keeps the confirmed time; the hour hh+1 bucket is ingested, 110 000 µUSD) |

**Test runs** (this worktree, `systemd-run -p CPUQuota=45%`, basetemp `/tmp/claude-0/t031-fix5c-basetemp`)

- **Red:** the two new files against a `git archive 215a3fe` export of the sources gave `8 failed, 1 passed`. The pass is F1.
- **Green:** the two new files on the fix gave `9 passed in 54.22s`.
- **Targeted list:** fix5, fix5b and fix5c files; the rendering lease tests and `test_t045_billing_ingestion`, `test_t045_finality_port`, `test_t045_storage_ownership`; `tests/unit/workers/test_workers_janitor.py`; the `tests/unit/budget` billing files. Result: `171 passed, 1 warning in 367.38s`. The warning is the known Pydantic one from `test_t045_invoice_period.py`.
- **Beyond the list,** because the fix touches the full sweep's shared tail: `tests/integration/validation/test_at04_crash_recovery.py` and `tests/integration/pipeline/test_t045_canary_composed.py` gave `48 passed in 288.99s`.
- **Not run:** `make check` (the chain's verify step) and every other test file.

**Open questions**

1. **F1 has no red.** The base already satisfies the ruling, so its proof test passes there as well.
2. **Full sweep on a failed list call.** The T045 rule is unchanged there: no deferral. The same fail-closed rule would apply. Card?
3. **F4, smallest diff.** The "a direct lookup confirms it is gone" branch is not built. A pod bound after the scan waits for the next pass, as the brief's test states.
4. **F2 reading.** "Termination is not confirmed" is read as "terminate owed and unverified" (a terminal lease or an interrupted shutdown). A healthy running lease's periodic billing pull is not deferred on a failed list call.
5. **F3.** A pass whose world cannot be composed still aborts the sweep, as before.

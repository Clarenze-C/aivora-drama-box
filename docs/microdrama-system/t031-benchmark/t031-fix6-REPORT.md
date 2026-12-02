T031 FIX6: DONE

- **Base:** `44b6f4bc5295bc7c131cc41d38a618c1ae62e340` · **Head:** `9f45eec7e60b037320f95e85a2e7a6e450530167` (`feat/t031-fix4`, one commit, tree clean).
- **Changed:** `budget/billing.py`, `pipeline/benchmark.py`, `pipeline/benchmark_service.py`, `rendering/comfy_jobs.py`, `rendering/janitor.py`, `rendering/runpod_billing.py`. New tests: `microdrama/tests/unit/pipeline/t031_fix6_support.py` and the three `test_t031_fix6_f*.py` files. One existing fake changed (question 1). `ruff check` and `ruff format --check` are clean on the whole tree. Logs: `/tmp/claude-0/t031-fix6-logs/`.

| Item | What changed, under `src/microdrama/` | Red on `44b6f4b` | Green test |
|---|---|---|---|
| **F1.** Option (b): `resolve_sample` accepts it as the `VERIFIED_SOURCE_GONE` case. | `benchmark_service.py:3505`; `comfy_jobs.py:1133`, `:1168`, guards `:1201` and `:1217`; the audit records `source_state` (`:1232`). | `AssertionError: the parked SUBMITTED sample cannot be operator-resolved although its pod's termination is verified: CONFLICT: only an UNKNOWN operation can be operator-resolved` | `test_fix6_f1_submitted_sample_on_a_verified_gone_source_is_operator_resolvable` |
| **F2.** Incident kind: `PROVIDER_BILLED_AFTER_TERMINATION`. | A terminated pod's request runs through the last closed hour (`runpod_billing.py:151`, `janitor.py:1440`). The bucket goes to the episode and writes one incident row with both instants (`billing.py:1031`, `:1159`). The lease is not BILLED while such an hour is unverified (`:1196`, `:1268`). The verifier query is fixed (`:744`, question 2). | `the provider-billed hour after the stored termination was dropped: the ingest asked [('pod-at17-1', '2026-11-13T15:00:00Z', '2026-11-13T16:00:00Z')] and stored [(…15:00…16:00)]` (two tests); `the lease was BILLED on its first hour while Runpod's later hour for the pod (37849 µUSD of GPU) was never ingested or verified` | `test_fix6_f2_provider_hours_after_a_too_early_termination_are_ingested`; `test_fix6_f2_the_dropped_hour_of_an_already_ingested_pod_is_recovered_and_verified`; `test_fix6_f2_the_lease_is_not_billed_while_a_provider_billed_hour_is_unverified` |
| **F3.** | Guard `benchmark_service.py:1859`, applied after the R3 fence (`:2265`) and reported as `sweep_skipped` in the JSON and on stderr (`:2464`). The override is audited (`:1924`). CLI: `benchmark.py:70`, `:322`, `:420`. | `the operator CLI sweep stopped or terminated a running phase's pod: [('stop', 'pod-at17-1'), …, ('terminate', 'pod-at17-1')]`; `TypeError: BenchmarkService.sweep() got an unexpected keyword argument 'stop_running'`; `SystemExit: 2` | `test_fix6_f3_cli_sweep_never_stops_a_running_phases_pod`; `test_fix6_f3_stop_running_override_needs_an_actor_and_a_reason_and_is_audited`; `test_fix6_f3_cli_stop_running_flag_requires_actor_ref_and_reason` |

**Tests** (under `systemd-run -p CPUQuota=45%`, basetemp `/tmp/claude-0/t031-fix6-basetemp`)

- **Red:** the three new files against a `git archive 44b6f4b` export gave `7 failed, 4 passed`. The four passes are by design: the two F1 negatives, the F3 owed-cleanup proof and the F3 R3 proof. The R3 proof fails if the guard runs before the fence.
- **Green:** all 11 fix6 tests pass on the fix.
- **Regressions:** `673 passed`, none failed. That covers every fix4, fix5, fix5b and fix5c file; the rendering lease, h2b, hcf, r5 and T045 janitor tests; the budget billing files; the pipeline benchmark, r5 and canary tests; the workers janitor tests.
- **Beyond the brief's list:** `tests/integration/persistence/test_billing_repository.py` and two `tests/contract/rendering` files, all green.
- **CLI rehearsal** (scratch, not committed): the sequence below through the real `benchmark` CLI and the verify tool on the harness fakes, `3 passed`.
- **Not run:** `make check` and every other test file.

**Wind-down on the paid DB.** Run it from a checkout that carries `9f45eec`, with the run-sheet preamble. `$EXP` is the full experiment UUID.

1. `d78f5b77` (run 3). Its pod: `SELECT l.pod_id FROM benchmark_acquisitions a JOIN pod_leases l ON l.id=a.lease_id WHERE a.experiment_id='$EXP'`.
   ```bash
   $PY -m microdrama.pipeline.benchmark resolve --experiment-id "$EXP" --sample-id S01-R1 \
       --actor-ref <actor> --reason "<reason>" --evidence-sha256 <sha256 of an evidence file>
   $PY -m microdrama.pipeline.benchmark sweep --experiment-id "$EXP"
   $PY tools/t031_billing_verify.py --dsn "$MICRODRAMA_DATABASE_URL" --experiment-id "$EXP" --pod-id <POD> \
       --period-start <first bucket start> --period-end <last bucket end> --amount-micro-usd <sum of stored totals> \
       --evidence "$RUN/billing-run3-<POD>.txt" --source CONSOLE
   $PY -m microdrama.pipeline.benchmark sweep --experiment-id "$EXP"
   ```
2. `cbbc3794`, pod `h876namm3nncv3`.
   ```bash
   $PY -m microdrama.pipeline.benchmark sweep --experiment-id "$EXP"
   $PY tools/t031_billing_verify.py --dsn "$MICRODRAMA_DATABASE_URL" --experiment-id "$EXP" --pod-id h876namm3nncv3 \
       --period-start 2026-11-23T15:00:00Z --period-end 2026-11-23T17:00:00Z --amount-micro-usd <sum of stored totals> \
       --evidence "$RUN/billing-h876namm3nncv3.txt" --source CONSOLE \
       [--supersedes <period_evidence_id> --actor <actor> --reason "<reason>"]
   $PY -m microdrama.pipeline.benchmark sweep --experiment-id "$EXP"
   ```
   - **Amount:** sum `total_amount_micro_usd` over the stored buckets. It is 46,767 only if RunPod billed GPU alone.
   - **Supersede:** pass the three bracketed flags only if a `MISMATCHED` row that nothing superseded overlaps the period. Never pass `--actor` and `--reason` alone: the tool refuses that with exit 2. The run sheet's step 14(c) example passes them alone.
   - **Third hour:** if RunPod bills one, the period must end at its close.
   - **Pacing:** a sweep makes no billing call before `runpod_billing_ingest_backoff.next_ingest_at`, and it settles only after `pod_leases.next_finality_check_at`. Both waits are at most an hour, so re-run the last sweep while the state is still `PENDING_PROVIDER_FINALITY`.
   - **End state, each experiment:** `billing_state` BILLED, COMPUTE SETTLED, STORAGE no longer ACTIVE, acquisition CLOSED.

**Open questions**

1. **A fix5 fake changed.** It echoed the asked window as one bucket, so the wider request produced a second two-hour bucket for the same hour. It now serves the pod's single hourly bucket. No assertion changed.
2. **Verifier, beyond the F2 anchors.** The internal query of a verified bucket carried the period as its resolved window. A period was verifiable only if it equalled the one response window its buckets came from; anything else raised an uncaught `ValueError`. The paid DB has two buckets from two requests. The query now carries the bucket's own window; equal windows behave as before.
3. **F3 is narrower than the brief's two facts.** The guard also requires a healthy lease (live, not RELEASING, no verified stop or terminate), so an owed cleanup still runs. The R3 deadline fence runs first and keeps its exception. The guard is a lock-free read, so a coordinator that takes the lease between that read and the cleanup is not protected; the base has the same race.
4. **The override is `sweep --stop-running --actor-ref … --reason …`.** Both are audited on the lease.
5. **Not covered.** A `RUNNING` operation on a verified-gone source stays refused. A lease that is already BILLED and later gets a bucket takes the existing REOPENED path, which fix6 does not exercise.
6. **Request width.** A terminated pod's request now spans its creation to the last closed hour, on every ingest (at most hourly per pod). RunPod's public OpenAPI page shows no maximum window; I made no API call.

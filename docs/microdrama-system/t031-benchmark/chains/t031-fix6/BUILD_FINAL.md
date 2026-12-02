T031 FIX6: DONE. All three items are built, red-then-green, with no regressions in 673 targeted tests. `make check` was not run, as instructed; the chain's verify step runs it.

- **Base:** `44b6f4bc5295bc7c131cc41d38a618c1ae62e340`
- **Head:** `9f45eec7e60b037320f95e85a2e7a6e450530167` (`feat/t031-fix4`, one commit, tree clean, not pushed)
- **Report:** `/root/AIVORA/drama-box/docs/microdrama-system/t031-benchmark/t031-fix6-REPORT.md` (not committed)

## What changed

- **F1:** I took option (b). `resolve_sample` now accepts a `SUBMITTED` operation as the `VERIFIED_SOURCE_GONE` case of its R7 matrix, and the audit records the state it was resolved from. A `SUBMITTED` operation on a live bound pod or an indeterminate source is refused as before.
- **F2:** a terminated pod's billing request now runs through the last closed hourly boundary, so provider hours after a too-early stored `terminate_verified_at` are ingested. The incident kind is `PROVIDER_BILLED_AFTER_TERMINATION`, one row per pod with both instants, and `terminate_verified_at` is never rewritten.
- **F3:** the CLI sweep no longer stops or terminates an `ACTIVE` acquisition in a running phase. It still runs the billing-only janitor pass and reports `sweep_skipped` with the reason. `sweep --stop-running --actor-ref … --reason …` is the audited override.

## Test evidence

- **Red on the base:** the 11 new tests against a `git archive 44b6f4b` export gave `7 failed, 4 passed`. The four passes are by design: the two F1 negatives, and two F3 proofs (an owed cleanup still runs; the R3 fence keeps its exception).
- **Green on the fix:** all 11 pass.
- **Regressions:** 673 passed, none failed. That covers every fix4, fix5, fix5b and fix5c file plus the janitor, billing, lease and benchmark-service tests.
- **Beyond the brief's list:** I also ran `tests/integration/persistence/test_billing_repository.py` and two `tests/contract/rendering` files, all green.
- **CLI rehearsal (scratch, not committed):** I ran the report's wind-down sequence through the real `benchmark` CLI and the verify tool on the harness fakes; 3 passed.

## Before the wind-down

- **Run-sheet trap:** `t031_billing_verify.py` exits 2 when given `--actor`/`--reason` without `--supersedes`. The run sheet's step 14(c) example passes them alone. Pass all three, or none.
- **Amount to verify:** pass the sum of the stored buckets' totals. It is 46,767 only if RunPod billed GPU alone.
- **Pacing:** a sweep makes no billing call before that pod's ingest backoff expires, and settles only after the lease's finality retry is due. Both waits are at most an hour, so the last sweep may need a re-run.

## Judgment calls for the reviewer

1. **A fix5 test fake changed.** It echoed the asked window as one bucket, so the wider request made it fabricate a second bucket and the fix5 test failed. It now serves the pod's single hourly bucket; no assertion changed.
2. **Verifier change beyond the F2 anchors.** A period could only be verified if it equalled the one response window its buckets came from; anything else raised an uncaught `ValueError`. The paid DB has two buckets from two requests, so F2's own test could not pass otherwise. The internal query now carries each bucket's own resolved window.
3. **F3 is narrower than the brief's two facts.** The guard also requires a healthy lease, so an owed cleanup still runs. The R3 deadline fence runs first and keeps its exception. A guard placed before it would have broken the R3 path for CLI sweeps; nothing in the existing suite catches that, so I added a proof test.
4. **Not covered:** a `RUNNING` operation on a verified-gone source stays refused. A lease that is already BILLED and later gets a bucket takes the existing REOPENED path, which fix6 does not exercise.

## Safety note

One pytest assertion message echoed the throwaway test server's DSN (loopback, no password) into a local log under `/tmp/claude-0/t031-fix6-logs/`. I masked it in every log file there. RunPod was not called and the paid DB was never contacted.

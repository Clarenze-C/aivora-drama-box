# T031 fix5c: the five scoped-pass findings fix5b's check left open (one scoped round, money path)

Orchestrator: Opus, 24 Nov 2026 ~18:35Z. The operator granted full autonomy at 16:20Z. The rule in `DECISIONS.md`: on
T031, a money path, one more scoped round runs when BLOCKING findings remain after fix5b's check.
- Codex's check of chain `dramabox-t031-fix5b` (`chains/t031-fix5b/CHECK.md`) left the five findings below.
- Fix exactly these five, with the **smallest diff** that makes each test pass.
- Reuse the existing janitor phases and repositories. No new design, no refactor.

- Worktree: `/root/AIVORA/drama-box/.scratch/t031-fix4`, branch `feat/t031-fix4`.
- Base: `215a3fe`. Check it with `git rev-parse HEAD` and record it as the base.
- Context:
  - `t031-fix5b-build-brief.md`, the scoped billing pass;
  - `chains/t031-fix5b/REVIEW.md` and `chains/t031-fix5b/FIX1_FINAL.md`, what the last round changed.

## Ruling first: what the scope invariant means (Opus, replaces fix5b's wording)

fix5b's brief said that no SQL in the scoped pass may *select* a lease outside `lease_ids`. That was too strict. The
invariant is:

- **Lifecycle:** the scoped pass never changes the lifecycle or termination state of a lease outside `lease_ids`.
  - That covers its status, releasing/terminated marks, termination records and storage intervals.
  - It never calls the provider to terminate a pod that is not bound to a lease in `lease_ids`.
- **Billing:** for a pod bound to a lease in `lease_ids`, it MAY read that pod's whole lease chain and write that
  bucket's billing allocations across the chain through the existing `BillingRepository.derive_allocations()`.
  - That is the same accounting the full sweep writes.
  - The condition: ingesting the same bucket again, through the scoped pass or the full sweep, must not double-count.

## The findings (verbatim from `chains/t031-fix5b/CHECK.md`) and what "fixed" means

**F1 `microdrama/src/microdrama/rendering/janitor.py:743`.** The scoped pass still reads leases outside `lease_ids`
during billing. When it ingests a new bucket for a warm-transferred pod, `BillingRepository.derive_allocations()` selects
the entire lease chain by pod ID, including the other experiment's lease.
- **Fixed means:** it is allowed under the ruling above, so prove the conditions with a test.
- **Test:** a pod is warm-transferred from experiment 2's lease to experiment 1's lease. The scoped pass for
  experiment 1 ingests the bucket.
  - Allocations equal what the full sweep would write.
  - Running the full sweep afterwards, and the scoped pass again, adds no second allocation.
  - Experiment 2's lease lifecycle state is unchanged.
- If the re-ingest double-counts, fix that.

**F2 `janitor.py:744`.** If the RunPod list call fails, the billing deferral is bypassed, because
`_present_owned_pod_ids` is `None`. A successful direct pod lookup can then let billing ingest for an `ACTIVE` lease in
`RELEASING` before the cleanup loop retries termination.
- **Fixed means:** fail closed.
  - When the list call fails, this pass defers billing ingestion for every lease in `lease_ids` whose termination is
    not confirmed.
  - Termination recovery still runs.
  - Billing happens on a later pass, once termination is confirmed.
- **Test:** the list call raises. A lease in `RELEASING` has a pod that answers a direct lookup. No billing is ingested
  for it this pass, and termination is retried.

**F3 `microdrama/src/microdrama/pipeline/benchmark_service.py:1911`.** The new fallback always uses the oldest
contradicted acquisition's credentials and namespace, even after its cleanup finishes. If a later contradicted
acquisition used a different namespace or account, every scoped sweep misses its pod. The terminal cleanup branch then
leaves it accruing charges.
- **Fixed means:** each contradicted acquisition is handled with its own credential ref and namespace. When one
  acquisition's cleanup finishes, the others are still handled.
- **Test:** two contradicted acquisitions in different namespaces/accounts. The first one's cleanup is already done.
  The scoped sweep still finds and terminates the second one's pod.

**F4 `janitor.py:1063`.** The new scoped absence check compares current lease bindings against an earlier provider
scan. If the independent janitor attaches a late pod after that scan, the scoped pass can mark the still-running pod
terminated and close its storage interval. Later recovery then skips the pod, because termination is already recorded.
- **Fixed means:** a pod is declared terminated-by-absence only if:
  - it was bound before the provider scan began (read the bindings before the scan), or
  - a direct lookup made after the binding read confirms it is gone.
- A pod attached after the scan is never declared absent from that scan.
- **Test:** a late pod is attached between the scan and the comparison. It is not marked terminated, its storage
  interval stays open, and the next pass handles it.

**F5 `janitor.py:907`.** The new recovery path for `RELEASING` leases records the sweep start as the verified
termination time. If deletion crosses an hourly billing boundary, the stored window excludes the final hour of charges.
The later shutdown keeps that earlier timestamp.
- **Fixed means:**
  - The verified termination time is when the provider confirmed termination: the observation after the delete, or the
    absence scan that came after it. It is never the sweep start.
  - The shutdown keeps that confirmed time.
  - The billing window covers every hour up to the confirmed time.
- **Test:** the sweep starts at hh:59:50 and termination is confirmed at hh+1:00:10. The stored window includes hour
  hh+1, and its charges are ingested.

## Rules

- **Tests:** red first, then green. Each new test must FAIL on `215a3fe`; record the red message in the report.
  - Put them in `microdrama/tests/unit/pipeline/test_t031_fix5c_*.py`.
  - While working, run only the fix5/fix5b test files and the janitor, billing and lease rendering unit tests (the same
    list `chains/t031-fix5b/FIX1_FINAL.md` used).
  - **Do NOT run `make check`.** The chain's verify step runs it after you.
  - basetemp: `/tmp/claude-0/t031-fix5c-basetemp`, an absolute path.
- **No regressions:** fix5b's tests and the three fixes of `32beb3e` must still pass.
- **Commit:** one commit, `fix(microdrama): t031 fix5c - the check's five scoped-pass findings`.
- **Safety (unchanged):**
  - offline/mock only; never call RunPod or any paid API;
  - never run `benchmark execute|resume|reconcile|sweep|record-screening`, and never connect to or write the paid DB;
  - never print env, `.env` files, keys, tokens, DSNs or auth headers;
  - no `rm`, no stash, no push;
  - change only files under `microdrama/`.

## Report

Write `/root/AIVORA/drama-box/docs/microdrama-system/t031-benchmark/t031-fix5c-REPORT.md` (main checkout, not committed).

- **First line:** `T031 FIX5C: DONE` (or `T031 FIX5C: NEEDS RULING` plus why).
- **Then:**
  - the base and head SHAs;
  - for each finding: what changed (file:line), the red message and the green test name;
  - any open question.

Keep it under one page.

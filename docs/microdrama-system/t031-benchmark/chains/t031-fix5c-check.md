# Check of fixes: __NAME__

A scoped fix round ran on a money path (RunPod billing and termination) for the five findings below. They are the ones
Codex's check of chain `dramabox-t031-fix5b` left open (`chains/t031-fix5b/CHECK.md`). This is NOT a fresh review.
Check ONLY whether each listed finding is resolved by the fix diff `__BASE__...__HEAD__`. The diff is read-only, and the
working directory is the build's worktree. The fix brief is `__BRIEF__`. It states what "fixed" means for each finding.

**The Opus ruling in the brief replaces fix5b's scope wording; check F1 against it.**
- The scoped pass must never change the lifecycle or termination state of a lease outside `lease_ids`.
- It must never terminate a pod that is not bound to a lease in `lease_ids`.
- It MAY read a bound pod's whole lease chain and write that bucket's allocations through `derive_allocations()`,
  provided that re-ingesting the bucket never double-counts.
- So F1 is resolved when those conditions hold and are tested. Reading the chain alone is not a finding.

Findings to check:

```
- [BLOCKING][prod] microdrama/src/microdrama/rendering/janitor.py:743 — The scoped pass still reads leases outside `lease_ids` during billing. When it ingests a new bucket for a warm-transferred pod, `BillingRepository.derive_allocations()` selects the entire lease chain by pod ID, including the other experiment’s lease.
- [BLOCKING][prod] microdrama/src/microdrama/rendering/janitor.py:744 — If the RunPod list call fails, the billing deferral is bypassed because `_present_owned_pod_ids` is `None`. A successful direct pod lookup can then let billing ingest for an `ACTIVE` lease in `RELEASING` before the cleanup loop retries termination.
- [BLOCKING][prod] microdrama/src/microdrama/pipeline/benchmark_service.py:1911 — The new fallback always uses the oldest contradicted acquisition’s credentials and namespace, even after its cleanup finishes. If a later contradicted acquisition used a different namespace or account, every scoped sweep misses its pod and the terminal cleanup branch leaves it accruing charges.
- [BLOCKING][prod] microdrama/src/microdrama/rendering/janitor.py:1063 — The new scoped absence check compares current lease bindings against an earlier provider scan. If the independent janitor attaches a late pod after that scan, the scoped pass can mark the still-running pod terminated and close its storage interval. Later recovery skips the pod because termination is already recorded.
- [BLOCKING][prod] microdrama/src/microdrama/rendering/janitor.py:907 — The new recovery path for `RELEASING` leases records the sweep start as the verified termination time. If deletion crosses an hourly billing boundary, the stored window excludes the final hour of charges, and the later shutdown preserves that earlier timestamp.
```

Verify evidence from the fix round (tail of the verify log):

```
__VERIFY__
```

Report a finding ONLY if:

- a listed finding is NOT resolved by the fix diff (repeat its line, with what still fails), or
- the fix diff itself introduced a new defect (a new line, tagged as usual).

Anything else you notice is out of scope here; it becomes a card, not a round.

Severity and scope tags:
- `[BLOCKING]` = shipped code loses work, gives wrong results, leaves a paid resource running or mis-billed, or breaks a
  stated rule of the brief;
- `[SHOULD-FIX]` = real but survivable;
- `[NIT]` = style;
- `[prod]` = shipped code;
- `[test]` = tests and fixtures.

Output format — EXACTLY this, and nothing after the findings:

```
VERDICT: GO
FINDINGS:
- [BLOCKING][prod] path/to/file.py:120 — what is wrong; how it fails
```

or:

```
VERDICT: GO
FINDINGS: none
```

VERDICT is GO or NO-GO. NO-GO only when at least one `[BLOCKING][prod]` finding is listed.

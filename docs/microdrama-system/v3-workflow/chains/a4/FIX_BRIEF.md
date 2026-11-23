# Fix round: dramabox-a4 (exactly one round)

A review of the build at HEAD ec6b96ccc0 found the BLOCKING findings below. You get exactly
ONE fix round; the next step is a Codex check of these findings only, then the chain ships
or stops for the operator. Fix EXACTLY these findings and nothing else:

```
- [BLOCKING][prod] microdrama/src/microdrama/core/v3_amendments.py:865 — A season mark invokes the cascading season cancellation helper, cancelling jobs in unrelated episodes and extensions outside the confirmed closure; valid queued and running work is lost.
- [BLOCKING][prod] microdrama/src/microdrama/core/v3_amendments.py:729 — Publication invalidation excludes RETRY_WAIT posts, including definitive non-acceptance retries with no submitted_at or external_id; queued submissions retain retryable state after their approval is superseded.
- [BLOCKING][prod] microdrama/src/microdrama/core/v3_amendments.py:448 — An extension amendment marks and bumps both season and extension, but collects only extension approvals for supersession; the affected season’s approvals remain effective.
- [BLOCKING][prod] microdrama/src/microdrama/core/v3_amendments.py:857 — Cancellation sweeps follow scope order rather than global job-ID order; a multi-episode closure can lock a higher job ID before a lower one, violating binding LOCK-ORDER LO-1 and failing the enforced tracer.
```

Rules:

- The build brief at /root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/a4-build-brief.md still governs: same file scope, same stated rules, same
  acceptance tests.
- One test per finding: a test that fails before your change and passes after it. Extend
  the suite the build already used; do not rewrite it.
- Tests: while fixing, run only the new tests and the tests of the files you change. Run the
  build's full suite ONCE, at the end; if something fails, re-run the failing tests, not the
  suite. The chain runs the full suite again after you finish.
- No refactors, no drive-by fixes, no new findings from you — those are cards for another
  day, and spending this round on them is how builds stall.
- Commit your work when done (the chain also WIP-commits anything you leave uncommitted,
  in scope, before the check).

Final message (your `--out` file): one line per finding above, each saying what you changed
to resolve it, in the same order. Nothing else.

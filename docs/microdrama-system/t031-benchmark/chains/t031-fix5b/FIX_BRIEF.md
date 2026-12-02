# Fix round: dramabox-t031-fix5b (exactly one round)

A review of the build at HEAD bda5365617 found the BLOCKING findings below. You get exactly
ONE fix round; the next step is a Codex check of these findings only, then the chain ships
or stops for the operator. Fix EXACTLY these findings and nothing else:

```
- [BLOCKING][prod] microdrama/src/microdrama/pipeline/benchmark_service.py:1892 — An experiment whose only acquisition is `NO_CREATE_PROVEN` skips the scoped pass even after a late pod contradicts the resolution. The terminal-lease branch only checks the recorded termination, so repeated sweeps leave the pod accruing charges.
- [BLOCKING][prod] microdrama/src/microdrama/rendering/janitor.py:224 — The scoped pass omits the full sweep’s confirmation by absence. If RunPod deletes a pod but returns 503, the pod disappears from later scans, the termination timestamp stays unset, and billing and cleanup remain pending.
- [BLOCKING][prod] microdrama/src/microdrama/rendering/janitor.py:743 — The live-holder query and the supersession subquery at line 768 select leases by pod ID without the `lease_ids` restriction. A warm transfer can make both queries read another experiment’s lease, breaking the brief’s SQL scope invariant.
- [BLOCKING][prod] microdrama/src/microdrama/rendering/janitor.py:744 — Shutdown records `RELEASING` in `pod_state` while `lease_state` stays `ACTIVE`. The live-holder check skips this interrupted shutdown, so scoped billing can ingest before the benchmark’s later cleanup loop retries termination.
- [BLOCKING][prod] microdrama/src/microdrama/pipeline/experimental_world.py:727 — After the scoped pass verifies termination for an `EXPIRED` or `ORPHANED` lease, cleanup still calls `shutdown()`, which raises `Conflict` for both states. The benchmark sweep aborts before recording verified cleanup.
```

Rules:

- The build brief at /root/AIVORA/drama-box/docs/microdrama-system/t031-benchmark/t031-fix5b-build-brief.md still governs: same file scope, same stated rules, same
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

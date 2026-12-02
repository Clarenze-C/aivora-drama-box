# Fix round: dramabox-t031-fix4 (exactly one round)

A review of the build at HEAD 8cf12d255e found the BLOCKING findings below. You get exactly
ONE fix round; the next step is a Codex check of these findings only, then the chain ships
or stops for the operator. Fix EXACTLY these findings and nothing else:

```
- [BLOCKING][prod] microdrama/src/microdrama/pipeline/benchmark.py:145 — Redaction misses token headers and quoted Basic authorization values. Confirmed that `X-Auth-Token: sentinel` and `{'Authorization': 'Basic sentinel'}` reach the debug writer unchanged, violating P2’s mandatory credential redaction.
```

Rules:

- The build brief at /root/AIVORA/drama-box/docs/microdrama-system/t031-benchmark/t031-fix4-build-brief.md still governs: same file scope, same stated rules, same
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

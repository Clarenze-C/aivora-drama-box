# Fix round: dramabox-v3-cards (exactly one round)

A review of the build at HEAD 72868ae67f found the BLOCKING findings below. You get exactly
ONE fix round; the next step is a Codex check of these findings only, then the chain ships
or stops for the operator. Fix EXACTLY these findings and nothing else:

```
- [BLOCKING][prod] microdrama/src/microdrama/core/v3_recovery.py:154 — Ordinary FAILED jobs now enter recovery, but settle_cancelled_operations still rejects failures without outcome.reconciled; a paid recovery pass raises InvalidTransition, leaves reservations unsettled and aborts remaining recovery work.
- [BLOCKING][prod] microdrama/src/microdrama/review/v3_progress.py:421 — Completed and current tabs still receive the entire track’s aggregate, violating C5’s per-stage progress rule; one earlier success plus one queued next-stage job makes both stages show 50%.
```

Rules:

- The build brief at /root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/v3-cards-build-brief.md still governs: same file scope, same stated rules, same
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

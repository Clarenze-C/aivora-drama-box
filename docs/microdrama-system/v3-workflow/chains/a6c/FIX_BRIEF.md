# Fix round: dramabox-a6c (exactly one round)

A review of the build at HEAD 1b09b8c4cc found the BLOCKING findings below. You get exactly
ONE fix round; the next step is a Codex check of these findings only, then the chain ships
or stops for the operator. Fix EXACTLY these findings and nothing else:

```
- [BLOCKING][prod] microdrama/src/microdrama/pipeline/production.py:389 — The production worker claims all three queues with an empty handler map; existing V1 jobs, including jobs its scheduler enqueues, permanently fail with NO_HANDLER instead of remaining pending.
- [BLOCKING][prod] microdrama/src/microdrama/pipeline/production.py:527 — Qualification expiry raises an exception that NotificationSender classifies as AMBIGUOUS; two refusals dead-letter an unsent notification, preventing delivery after requalification.
- [BLOCKING][prod] microdrama/src/microdrama/pipeline/production.py:254 — The migration check only detects missing versions; with MICRODRAMA_SKIP_MIGRATE=1, unknown newer migrations and changed checksums pass, allowing production roles to start against an incompatible schema.
- [BLOCKING][prod] microdrama/src/microdrama/config.py:84 — The expected gateway policy identity defaults to None, disabling identity verification; a healthy gateway with a changed policy passes startup while the qualification hash remains unchanged, violating A0 §5.7.
```

Rules:

- The build brief at /root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/a6c-build-brief.md still governs: same file scope, same stated rules, same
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

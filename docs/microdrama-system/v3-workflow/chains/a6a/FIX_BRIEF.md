# Fix round: dramabox-a6a (exactly one round)

A review of the build at HEAD 73cc485150 found the BLOCKING findings below. You get exactly
ONE fix round; the next step is a Codex check of these findings only, then the chain ships
or stops for the operator. Fix EXACTLY these findings and nothing else:

```
- [BLOCKING][prod] microdrama/src/microdrama/notifications/sender.py:239 — A 429 on the flagged ambiguous retry returns the intent to PENDING; its next claim violates notification_attempts_one_duplicate, terminating the sender and leaving the intent outside the dead-letter list.
- [BLOCKING][prod] microdrama/src/microdrama/notifications/sender.py:257 — One timestamp is reused throughout the batch; slow sends backdate subsequent claims and retry deadlines, allowing premature recovery of live attempts and retries before Telegram’s retry_after expires.
- [BLOCKING][prod] microdrama/src/microdrama/notifications/sender.py:344 — A late success can mark an intent DELIVERED while its retry remains CLAIMED; the terminal-row trigger then rejects that retry’s outcome and every subsequent recovery pass, stopping notification processing.
- [BLOCKING][prod] microdrama/src/microdrama/notifications/sender.py:274 — The default sleep function does nothing, and the CLI supplies no replacement; the sender ignores its interval and continuously executes database transactions even when idle.
- [BLOCKING][prod] microdrama/migrations/0040_v3_notifications.sql:131 — Both tables lack the DELETE guards required by A1’s guarded-DDL contract; pending alerts and attempt history can be erased, and test_every_table_refuses_delete will fail.
```

Rules:

- The build brief at /root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/a6a-build-brief.md still governs: same file scope, same stated rules, same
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

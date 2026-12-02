# Fix round: dramabox-b3 (exactly one round)

A review of the build at HEAD 888e25cdbf found the BLOCKING findings below. You get exactly
ONE fix round; the next step is a Codex check of these findings only, then the chain ships
or stops for the operator. Fix EXACTLY these findings and nothing else:

```
- [BLOCKING][prod] microdrama/src/microdrama/story_v3/lock_gate.py:212 — The production app serves LOCK Approve through this callback without registering the B3 prompts. With a valid persisted proposal and an unseeded registry, Approve raises `NotFound` and rolls back.
- [BLOCKING][prod] microdrama/src/microdrama/pipeline/handlers.py:681 — The worker can reconstruct accepted B3 calls from frozen requests, but the scheduler’s reconciler uses an empty fake gateway. If the worker dies after recording `SUBMITTED` and before parking the job, recovery marks the call `UNKNOWN` and leaves the job blocked.
- [BLOCKING][prod] microdrama/src/microdrama/story_v3/tiers.py:222 — A bible can pass the deterministic critic with duplicate extras keys or a key shared by an extra and a principal. The plan emits duplicate entries for the same role, and the promoted profile can overwrite the principal’s tier in the effective table.
- [BLOCKING][prod] microdrama/src/microdrama/story_v3/bible.py:799 — The advance checks the track state alone. A round-two completion on a `LOCKED` track advances it to `BIBLE`, although the brief requires later rounds to leave planning unchanged.
```

Rules:

- The build brief at /root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/b3-build-brief.md still governs: same file scope, same stated rules, same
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

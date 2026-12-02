# Fix round: dramabox-t031-fix6 (exactly one round)

A review of the build at HEAD 384b69c747 found the BLOCKING findings below. You get exactly
ONE fix round; the next step is a Codex check of these findings only, then the chain ships
or stops for the operator. Fix EXACTLY these findings and nothing else:

```
- [BLOCKING][prod] microdrama/src/microdrama/pipeline/benchmark_service.py:3505 — F1 treats `VERIFIED_SOURCE_GONE` as proof of termination. The recovery binder also returns that result for a podless lease with no-create evidence. A `SUBMITTED` row in that state can now be failed without a verified termination or verified cleanup.
- [BLOCKING][prod] microdrama/src/microdrama/budget/billing.py:1268 — F2 extends billing coverage only after the late bucket is stored. If the 15:00 bucket is verified while the 16:00 bucket is still open, readiness returns `BILLED` and permits settlement and storage release. Both ingestion paths then exclude the ordinary settled reservation, so the late bucket is dropped.
- [BLOCKING][prod] microdrama/src/microdrama/budget/billing.py:1036 — F2 extends the terminating lease’s window only for allocation. On a warm-transferred pod, the budget posting still checks the stored window and falls back to the root lease. A late GPU charge for the receiving episode posts without its reservation and is omitted from that lease’s settlement total.
- [BLOCKING][prod] microdrama/src/microdrama/pipeline/benchmark_service.py:1880 — F3 checks the acquisition token and ignores the dispatch-slot token. `_advance` clears the slot when the drive returns but leaves the acquisition timestamp live. A plain sweep therefore skips an idle acquisition and can leave its pod billing for the remainder of the hour.
- [BLOCKING][prod] microdrama/src/microdrama/pipeline/benchmark_service.py:2265 — F3 runs the deadline fence before applying the CLI guard. A plain sweep can revoke a live coordinator and terminate its running phase’s pod without the audited override. The brief preserves fenced recovery for caller-supplied worlds.
- [BLOCKING][prod] microdrama/src/microdrama/pipeline/benchmark_service.py:2272 — F3 gates its fresh check on the pre-janitor snapshot. An acquisition that becomes `ACTIVE` while the billing pass runs bypasses the guard and can be terminated under its live coordinator. The guard also leaves a gap between checking ownership and starting shutdown.
```

Rules:

- The build brief at /root/AIVORA/drama-box/docs/microdrama-system/t031-benchmark/t031-fix6-build-brief.md still governs: same file scope, same stated rules, same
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

## Resume note (orchestrator, 26 Nov 2026 08:55Z)

The first attempt (05:30–07:33Z) was cut off by z.ai's 5h limit before it committed. It left
uncommitted edits in 8 files (926+/88-): `budget/billing.py`, `budget/service.py`,
`pipeline/benchmark_service.py` and five test files.
- Start with `git status` and `git diff`. Check each edit against the findings above. Keep the
  correct edits and finish the rest. Do not discard them (no `git checkout`/`git restore` of whole
  files, no stash) unless an edit is wrong.
- Commit each finding's fix as soon as its targeted tests pass, one commit per finding
  (`fix(microdrama): t031 fix6 review - <finding>`). Another quota cut must not lose finished work.
- Run the full suite once, at the end, as above.

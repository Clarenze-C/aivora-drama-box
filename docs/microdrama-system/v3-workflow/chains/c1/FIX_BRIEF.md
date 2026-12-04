# Fix round: dramabox-c1 (exactly one round)

A review of the build at HEAD d68a61f1b7 found the BLOCKING findings below. You get exactly
ONE fix round; the next step is a Codex check of these findings only, then the chain ships
or stops for the operator. Fix EXACTLY these findings and nothing else:

```
- [BLOCKING][prod] microdrama/src/microdrama/cast_v3/store.py:271 — An exact-version lookup also matches the current row. A request for a missing revision can return the current document, allowing a cast lock to bind a revision that does not exist.
- [BLOCKING][prod] microdrama/src/microdrama/cast_v3/locks.py:337 — `read_cast_lock` validates the body before checking the workflow. A valid V1 lock raises a schema `Conflict` instead of `WorkflowMismatch`.
- [BLOCKING][prod] microdrama/src/microdrama/cast_v3/store.py:109 — The scope resolver requires a track row before checking the season’s workflow. A cast document read against an existing V1 season without a track returns `NotFound` instead of `WorkflowMismatch`.
- [BLOCKING][prod] microdrama/src/microdrama/story_v3/demand_list.py:524 — A prop held by a promoted extras role retains the old role’s demand ID. The demand list emits only the promoted character’s ID, leaving the prop’s holder unresolved.
- [BLOCKING][prod] microdrama/src/microdrama/contracts/v3_cast.py:893 — The duplicate-reference validator omits voice entries. It can seal and persist a cast document whose repeated reference version makes it unusable by the identity-lock builder.
- [BLOCKING][prod] microdrama/src/microdrama/contracts/v3_cast.py:814 — `VoiceCastingV3` accepts an audition with no casting sheet even though P8 explicitly requires that case to be refused.
- [BLOCKING][prod] microdrama/src/microdrama/contracts/v3_cast.py:807 — An `other:` audition can bypass the required reason by using `REFERENCE_VERSION` as its candidate kind. The contract seals the invalid audition and the store accepts it.
```

Rules:

- The build brief at /root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/c1-build-brief.md still governs: same file scope, same stated rules, same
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

# Fix round: dramabox-t031-fix5 (exactly one round)

A review of the build at HEAD 99de51dbba found the BLOCKING findings below. You get exactly
ONE fix round; the next step is a Codex check of these findings only, then the chain ships
or stops for the operator. Fix EXACTLY these findings and nothing else:

```
- [BLOCKING][prod] microdrama/src/microdrama/pipeline/experimental_world.py:746 — Billing ingestion invokes the full janitor, whose lease queries span the database; sweeping experiment A can mark another same-namespace experiment’s stale lease RELEASING before A’s cleanup guard refuses it, disrupting unrelated work.
- [BLOCKING][prod] microdrama/src/microdrama/pipeline/experimental_world.py:1538 — The dry run builds the graph without calling validate_api_graph against the captured schema; missing required inputs pass this check and fail during submit_v2 after paid boot, violating P2.
- [BLOCKING][prod] microdrama/src/microdrama/pipeline/experimental_world.py:668 — The pre-pod check never reads canonical source objects or runs validate_input_bytes; missing, corrupted, malformed or oversized inputs pass and fail during staging after paid boot, violating P2’s required local validation.
```

Rules:

- The build brief at /root/AIVORA/drama-box/docs/microdrama-system/t031-benchmark/t031-fix5-build-brief.md still governs: same file scope, same stated rules, same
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

# Fix round: dramabox-b4 (exactly one round)

A review of the build at HEAD 8ebf1c8114 found the BLOCKING findings below. You get exactly
ONE fix round; the next step is a Codex check of these findings only, then the chain ships
or stops for the operator. Fix EXACTLY these findings and nothing else:

```
- [BLOCKING][prod] microdrama/src/microdrama/llm/step.py:71 — A `PROVIDER_RATE_LIMITED` refusal falls back to `QUOTA_UNREADABLE` and projects `WAITING_QUOTA`. B-T6 explicitly requires `WAITING_PROVIDER`, and the mapped test exercises a connection failure.
- [BLOCKING][prod] microdrama/src/microdrama/pipeline/handlers.py:138 — A crash after the composed gateway accepts a call but before the worker records `SUBMITTED` makes recovery report `NOT_FOUND`. The replacement submits the already accepted call again, violating B-T6’s single-call guarantee.
- [BLOCKING][prod] microdrama/src/microdrama/story_v3/plan_episode.py:350 — Turning the critic off while its call is in flight skips settlement. `finish_in` returns `NEEDS_RECONCILIATION`, but the handler ignores that result and commits the pack, continuity and report as current.
- [BLOCKING][prod] microdrama/src/microdrama/story_v3/episode_join.py:150 — The ledger counts any `SUCCEEDED` job as complete without checking its documents. An operator can resolve a job as `SUCCEEDED` through reconciliation without installing its pack, continuity or report, and a sibling can then enqueue the season critic with that member missing.
- [BLOCKING][prod] microdrama/src/microdrama/story_v3/plan_episode.py:475 — Completion checks the season revision but never rechecks the predecessor used to assemble the candidate. Adjacent members in a scoped round can both succeed while the later pack’s recap and continuity still use the predecessor version that the same round superseded.
- [BLOCKING][prod] microdrama/src/microdrama/story_v3/prompts_b4.py:624 — The frozen critic schema accepts a `MINOR` finding with empty target and evidence. Report validation then raises during completion, failing the job immediately and bypassing the three-attempt repair ladder.
- [BLOCKING][prod] microdrama/src/microdrama/story_v3/episode_assembly.py:168 — The cast index rejects a location key that matches a cast key even though the fields resolve separately. A valid proposal with a character named `market-row` passes Bible generation, then episode one fails before any call because the offline Bible uses `market-row` for its location.
- [BLOCKING][prod] microdrama/src/microdrama/story_v3/episode_critic.py:365 — Whitespace-only dialogue passes the TH, EN and ZH checks. A translator can return a Chinese line containing only a space and the handler will persist it as complete.
- [BLOCKING][prod] microdrama/src/microdrama/story_v3/propose.py:255 — Identical proposals titled `Proposal` and `Proposal I` are accepted as distinct because the optional ordinal changes the comparison shape. This regresses the base behavior and leaves the P0.5 title-decoration requirement unmet.
```

Rules:

- The build brief at /root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/b4-build-brief.md still governs: same file scope, same stated rules, same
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

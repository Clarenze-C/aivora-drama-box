# Fix round: dramabox-b6 (exactly one round)

A review of the build at HEAD 79e43c3762 found the BLOCKING findings below. You get exactly
ONE fix round; the next step is a Codex check of these findings only, then the chain ships
or stops for the operator. Fix EXACTLY these findings and nothing else:

```
- [BLOCKING][prod] microdrama/src/microdrama/pipeline/production.py:564 — Production intake accepts and queues a proposal, but the shipped production worker has no story handlers and never claims it. Production also omits the B2 prompt registration that the proposal job needs.
- [BLOCKING][prod] microdrama/src/microdrama/pipeline/production.py:503 — Production’s Retry uses the generic replacement path for story jobs. It reuses the failed generation’s call IDs and drops the original causation link, so Retry can replay failed content and lose the Revise notes linked to that job.
- [BLOCKING][prod] microdrama/src/microdrama/story_v3/plan_episode.py:500 — A job that reached its second architect call before the upgrade now tries to start a translation from the first architect result. The existing in-flight call blocks the new operation, and the handler skips the path that would settle it.
- [BLOCKING][prod] microdrama/src/microdrama/review/v3_story_ui.py:712 — A refused stale POST loses the operator’s draft if the gate closed while they were editing. The response renders the current running, rejected, or locked state, and those templates have no place for the submitted note or reason.
- [BLOCKING][prod] microdrama/src/microdrama/review/v3_story_forms.py:253 — A recorded Revise targeting the third proposal fails on replay if the next round has two proposals. Validation uses the latest round and returns 422 before the decision service can replay its stored success.
- [BLOCKING][prod] microdrama/src/microdrama/review/v3_story_forms.py:178 — The server accepts “Revise these too” for any bound episode, including when the page hides that action because there are no invalid dependents. The submission can close STORY LOCK and enqueue a regeneration.
- [BLOCKING][prod] microdrama/src/microdrama/review/v3_story_ui.py:775 — With the story read service unavailable, Tab 1 still renders enabled LOCK forms, but every submission returns `NOT_AVAILABLE` even when the decision service is present.
- [BLOCKING][prod] microdrama/src/microdrama/review/v3_progress.py:610 — A schema-invalid stored intake escapes the progress read’s error handler. Tabs 1–3 return a JSON 422 before they can render the required error block with the shell intact.
- [BLOCKING][prod] microdrama/src/microdrama/review/templates/_v3_story_waits.html:37 — A normal in-flight model call displays a blocked warning and a “what stopped” panel. B-T12’s running state disappears while the provider is doing the work.
- [BLOCKING][prod] microdrama/src/microdrama/story_v3/demand_list.py:293 — The P0.5 prop-demand finding remains open. A prop used sealed in one scene and opened in another loses its state and holder association in the derived demand. The build records that a contract ruling is required.
```

Rules:

- The build brief at /root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/b6-build-brief.md still governs: same file scope, same stated rules, same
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

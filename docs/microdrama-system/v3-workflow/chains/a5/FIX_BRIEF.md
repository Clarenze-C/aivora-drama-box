# Fix round: dramabox-a5 (exactly one round)

A review of the build at HEAD 93c69a8fb6 found the BLOCKING findings below. You get exactly
ONE fix round; the next step is a Codex check of these findings only, then the chain ships
or stops for the operator. Fix EXACTLY these findings and nothing else:

```
- [BLOCKING][prod] microdrama/src/microdrama/review/v3_ui.py:42 — The poll reads its endpoint from `<body>`, but the template places it on an inner `<div>`; every V3 page exits before registering polling or failure recovery.
- [BLOCKING][prod] microdrama/src/microdrama/review/v3_ui.py:65 — Refresh updates only tab attributes, bars and badges; gate links, icons, Home lists and budget values remain stale even after successful polls.
- [BLOCKING][prod] microdrama/src/microdrama/review/v3_ui.py:171 — The progress endpoint ignores episode selection, and its template URL carries none; polling always projects the first episode over whichever episode the operator selected.
- [BLOCKING][prod] microdrama/src/microdrama/review/templates/v3_base.html:24 — Tab links omit the selected episode whenever their primary action is disabled; clicking an unfinished tab silently switches episode 2 back to episode 1.
- [BLOCKING][prod] microdrama/src/microdrama/review/v3_progress.py:98 — Tabs 6–8 complete at their starting states rather than their closing states; during RENDERING, rendering appears done with Next enabled while its running job appears under Edit.
- [BLOCKING][prod] microdrama/src/microdrama/review/v3_progress.py:707 — Episode mini-steppers never inspect running jobs; the board reports not_started for an episode whose header correctly reports running, violating the shared status rules.
- [BLOCKING][prod] microdrama/src/microdrama/review/v3_ui.py:239 — Recovery lists only operation-recovery candidates, excluding ordinary failed jobs and reconciling jobs without operations; blocked work can produce “nothing to recover” with no action available.
- [BLOCKING][prod] microdrama/src/microdrama/review/v3_ui.py:334 — RESUME grants a RUNNING lease to a fabricated UI worker without executing or dispatching the job; normal workers cannot claim it, and unresolved operations return to reconciliation after lease expiry.
- [BLOCKING][prod] microdrama/src/microdrama/review/templates/v3_amendment_impact.html:49 — Confirm omits the episode_id submitted for the impact; episode-scoped amendments become season-scoped commands and fail revision/hash validation even when the shown impact is fresh.
- [BLOCKING][prod] microdrama/src/microdrama/review/v3_progress.py:730 — The Home budget cap reads only the SEASON account; before STORY LOCK it reports zero despite an approved SEASON_SETUP budget, contradicting the displayed commitment and remaining capacity.
```

Rules:

- The build brief at /root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/a5-build-brief.md still governs: same file scope, same stated rules, same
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

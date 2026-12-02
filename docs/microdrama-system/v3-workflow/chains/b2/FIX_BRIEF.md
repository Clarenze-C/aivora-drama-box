# Fix round: dramabox-b2 (exactly one round)

A review of the build at HEAD 5986b2efd7 found the BLOCKING findings below. You get exactly
ONE fix round; the next step is a Codex check of these findings only, then the chain ships
or stops for the operator. Fix EXACTLY these findings and nothing else:

```
- [BLOCKING][prod] microdrama/src/microdrama/api/serve.py:65 — The staging app drops the composed B2 services. Intake, reopen, and LOCK decision routes are absent from the running app.
- [BLOCKING][prod] microdrama/src/microdrama/pipeline/handlers.py:648 — The staging worker creates a private, unscripted fake gateway. Calls stay at `ACCEPTED` without a result, so Mode B cannot produce proposals or open LOCK through the normal worker.
- [BLOCKING][prod] microdrama/src/microdrama/core/jobs.py:1552 — The operator’s existing Retry path bypasses the B2 replacement helper. It reuses the failed generation’s LLM call IDs and drops `causation_id`, so it can replay invalid output and loses the notes on a Revise retry.
- [BLOCKING][prod] microdrama/src/microdrama/story_v3/commands.py:281 — Reopen accepts any historical Reject and checks only four active job states. After Reject → Reopen → Revise, a failed or unreconciled regeneration lets the operator reopen and approve the old round before the required work completes.
- [BLOCKING][prod] microdrama/src/microdrama/story_v3/propose.py:327 — LOCK Revise commits and closes the activation with note keys such as `Raise Stakes` or with 17 distinct notes. The regenerated round cannot save either input because `revision_note_refs` requires identifier syntax and caps the list at 16.
- [BLOCKING][prod] microdrama/src/microdrama/story_v3/propose.py:149 — The Revise prompt drops the recorded proposal targets. A note such as “keep this ending” reaches the model without identifying the proposal or ending it applies to.
- [BLOCKING][prod] microdrama/src/microdrama/story_v3/propose.py:138 — Two identical proposal bodies pass validation because the handler gives each slot a different UUID. LOCK opens even though the operator has only one distinct option.
- [BLOCKING][prod] microdrama/src/microdrama/pipeline/handlers.py:661 — The composed handler always supplies `None` as the comparator corpus. Every proposal screens as `UNKNOWN`, so even a match against the configured mock corpus cannot trigger the required repair.
- [BLOCKING][prod] microdrama/src/microdrama/story_v3/propose.py:197 — The handler resolves the code’s prompt version and discards the resolved hash. A queued job can render a different version or hash from its persisted `prompt_ref`, breaking OB-3 replay.
- [BLOCKING][prod] microdrama/src/microdrama/pipeline/handlers.py:645 — The proposal worker omits the V3 admission fence from `LlmStep`. If the content revision moves during an external wait, a late invalid result can start another model attempt for stale work before the completion fence runs.
- [BLOCKING][prod] microdrama/src/microdrama/core/jobs.py:1174 — `finish_in` bypasses the worker name-ownership check. A worker that loses its name lock after LLM settlement can still write the proposal and open LOCK while its old job lease remains unexpired.
- [BLOCKING][prod] microdrama/src/microdrama/review/v3_api.py:264 — The intake form generates a fresh idempotency key on every keyless POST. Resubmitting the same form after a lost response creates a second season and proposal job.
```

Rules:

- The build brief at /root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/b2-build-brief.md still governs: same file scope, same stated rules, same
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

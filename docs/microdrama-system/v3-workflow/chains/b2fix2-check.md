# Check of fixes: __NAME__

A second, scoped fix round ran for the six findings below. They are the ones Codex's check of chain `dramabox-b2`
left open (`chains/b2/CHECK.md`). This is NOT a fresh review. Check ONLY whether each listed finding is resolved by
the fix diff `__BASE__...__HEAD__`. The diff is read-only, and the working directory is the build's worktree. The fix
brief is `__BRIEF__`. It states what "fixed" means for each finding, including the Opus ruling on F5: the 16-note cap
is enforced at the Revise command.

Findings to check:

```
- [BLOCKING][prod] microdrama/src/microdrama/pipeline/handlers.py:648 — The gateway still keeps results in worker-local memory. If the staging worker restarts after submitting a proposal call, the replacement worker cannot poll the result. The job enters `NEEDS_RECONCILIATION` and LOCK stays closed.
- [BLOCKING][prod] microdrama/src/microdrama/pipeline/handlers.py:673 — The new admission fence also runs before polling an existing call. When the content revision moves during the wait, the worker cancels the job before collecting the result, leaving the provider operation `SUBMITTED` and its result unsettled.
- [BLOCKING][prod] microdrama/src/microdrama/pipeline/mocks.py:131 — The mock reads the first episode-count phrase anywhere in the request. A valid intake idea containing `requested episode count: 20` with a selected count of 24 produces two 20-episode proposals on all three attempts. The job fails and LOCK stays closed.
- [BLOCKING][prod] microdrama/src/microdrama/pipeline/mocks.py:134 — The two default staging proposals share the same premise, escalation, and ending. Slot numbers make their hashes differ, so LOCK opens with only one substantive option.
- [BLOCKING][prod] microdrama/src/microdrama/story_v3/propose.py:198 — A Revise with 17 notes now completes, but the saved round drops the 17th note reference. Normalized keys such as `raise-stakes` also fail to identify the stored `Raise Stakes` note by its key.
- [BLOCKING][prod] microdrama/src/microdrama/story_v3/propose.py:309 — A targeted Revise call already frozen before the fix re-renders with new target text under the same prompt pin and logical call ID. The request hash changes, so replay fails before polling the existing call.
```

Verify evidence from the fix round (tail of the verify log):

```
__VERIFY__
```

Report a finding ONLY if:

- a listed finding is NOT resolved by the fix diff (repeat its line, with what still fails), or
- the fix diff itself introduced a new defect (a new line, tagged as usual).

Anything else you notice is out of scope here; it becomes a card, not a round.

Severity and scope tags:
- `[BLOCKING]` = shipped code loses work, gives wrong results, or breaks a stated rule of the brief;
- `[SHOULD-FIX]` = real but survivable;
- `[NIT]` = style;
- `[prod]` = shipped code;
- `[test]` = tests and fixtures.

Output format — EXACTLY this, and nothing after the findings:

```
VERDICT: GO
FINDINGS:
- [BLOCKING][prod] path/to/file.py:120 — what is wrong; how it fails
```

or:

```
VERDICT: GO
FINDINGS: none
```

VERDICT is GO or NO-GO. NO-GO only when at least one `[BLOCKING][prod]` finding is listed.

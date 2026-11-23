# Review: __NAME__

You are the reviewer for one build under the operator's round budget (2026-11-17). You get
exactly one review; there is no second full pass, so judge this diff as if it ships next.

Read-only review. Do not modify anything.

**Scope — read this first.** This build MERGES one fix commit (feat/a6c-prod faffa8d, A6c qualification-refusal fix) into feat/v3-integrate2; the fix was test-gated
and the tree it lands on was Codex-reviewed. Do NOT re-review either side on its own. Review ONLY
what the merger changed:
  1. for each merge commit M in `git log --merges --first-parent --format=%H __BASE__..HEAD`, run
     `git show --remerge-diff M` — it shows exactly how the conflicts were resolved versus git's automatic merge;
  2. every non-merge commit in `git log --no-merges --first-parent __BASE__..HEAD` (fixes for what the merge broke).
  3. the fix commit itself, `git show faffa8d`: it must close A6c's open BLOCKING (`pipeline/production.py:588`, qualification
     refusals use up notification retries, so the operator's alert is dead-lettered after about 7 min; see
     `docs/microdrama-system/v3-workflow/chains/a6c/REPORT.md`) without breaking notification retry semantics. This is the
     one Codex check of that fix under the round budget.
A finding is in scope only if the fix commit leaves that BLOCKING open or breaks retry semantics, or if a conflict resolution or a fix commit loses one side's behavior, keeps a stale version,
breaks a shared registry, or breaks a rule of the brief. Pre-existing issues in the merged packages are out of scope.

- The change to review is `git diff __BASE__...HEAD` (ai-route passes `--base __BASE__` and
  appends the diff line; the working directory is the build's worktree, HEAD is __HEAD__).
- The contract is the build brief at __BRIEF__ — its acceptance tests above all, then its
  stated rules and file scope.
- Verify evidence from the build run (tail of the verify log):

```
__VERIFY__
```

Severity and scope tags (every finding carries both):

- `[BLOCKING]` — shipped code loses work, gives wrong results, or breaks a stated rule of
  the brief. Only these stop the ship.
- `[SHOULD-FIX]` — real, but survivable; it becomes a card, not a round.
- `[NIT]` — style or polish.
- `[prod]` — shipped code. `[test]` — tests and fixtures. A `[BLOCKING][test]` finding does
  NOT block; only `[BLOCKING][prod]` does.

Output format — EXACTLY this, and nothing after the findings:

```
VERDICT: GO
FINDINGS:
- [BLOCKING][prod] path/to/file.py:120 — what is wrong; how it fails
- [SHOULD-FIX][test] path/to/test_x.py:40 — what is missing
```

or, when nothing blocks and nothing needs a card:

```
VERDICT: GO
FINDINGS: none
```

VERDICT is GO or NO-GO. NO-GO only when at least one `[BLOCKING][prod]` finding is listed.
One line per finding; cite path and line; say what is wrong and how it fails.

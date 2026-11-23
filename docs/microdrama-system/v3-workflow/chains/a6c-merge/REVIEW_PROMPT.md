# Review: dramabox-a6c-merge

You are the reviewer for one build under the operator's round budget (2026-11-17). You get
exactly one review; there is no second full pass, so judge this diff as if it ships next.

Read-only review. Do not modify anything.

**Scope — read this first.** This build MERGES one fix commit (feat/a6c-prod faffa8d, A6c qualification-refusal fix) into feat/v3-integrate2; the fix was test-gated
and the tree it lands on was Codex-reviewed. Do NOT re-review either side on its own. Review ONLY
what the merger changed:
  1. for each merge commit M in `git log --merges --first-parent --format=%H 9757d426a7..HEAD`, run
     `git show --remerge-diff M` — it shows exactly how the conflicts were resolved versus git's automatic merge;
  2. every non-merge commit in `git log --no-merges --first-parent 9757d426a7..HEAD` (fixes for what the merge broke).
  3. the fix commit itself, `git show faffa8d`: it must close A6c's open BLOCKING (`pipeline/production.py:588`, qualification
     refusals use up notification retries, so the operator's alert is dead-lettered after about 7 min; see
     `docs/microdrama-system/v3-workflow/chains/a6c/REPORT.md`) without breaking notification retry semantics. This is the
     one Codex check of that fix under the round budget.
A finding is in scope only if the fix commit leaves that BLOCKING open or breaks retry semantics, or if a conflict resolution or a fix commit loses one side's behavior, keeps a stale version,
breaks a shared registry, or breaks a rule of the brief. Pre-existing issues in the merged packages are out of scope.

- The change to review is `git diff 9757d426a7...HEAD` (ai-route passes `--base 9757d426a7` and
  appends the diff line; the working directory is the build's worktree, HEAD is 0edddf08e0).
- The contract is the build brief at /root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/a6c-merge-build-brief.md — its acceptance tests above all, then its
  stated rules and file scope.
- Verify evidence from the build run (tail of the verify log):

```
53 passed in 711.79s (0:11:51)
[exit 0]

$ cd microdrama && env MICRODRAMA_EXECUTION_MODE=OFFLINE_MOCK MICRODRAMA_PAID_REQUESTS_ENABLED=false MICRODRAMA_CLOUD_RESOURCES_ENABLED=false MICRODRAMA_PUBLIC_ACTIONS_ENABLED=false PATH=/usr/sbin:$PATH make v3-pilot
.venv/bin/python -m microdrama.pipeline.v3_pilot
[v3-pilot] microdrama V3 shell pilot — OFFLINE_MOCK, test handlers
[v3-pilot] season       {"ok": true, "season_id": "d3e4e4f8-8e93-5db3-b52a-3679dd833b10"} (HUMAN)
[v3-pilot] story_lock   {"ok": true, "action": "APPROVE", "episodes_created": 4} (HUMAN)
[v3-pilot] enqueue      {"ok": true, "jobs": 4} (auto)
[v3-pilot] workers      {"ok": true} (auto)
[v3-pilot] jobs         {"ok": true, "succeeded": 4, "failed": 0, "other": 0} (auto)
[v3-pilot] scheduler    {"ok": true} (auto)
[v3-pilot] outbox       {"ok": true, "dispatched": 24, "intents": 1, "delivered": 1} (auto)
/root/AIVORA/drama-box/.scratch/v3-integrate2/microdrama/.venv/lib/python3.13/site-packages/fastapi/testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
  from starlette.testclient import TestClient as TestClient  # noqa
[v3-pilot] shell        {"ok": true, "home_status": 200, "progress_status": 200} (auto)
[v3-pilot] done: 8 stages, 0 failed
[exit 0]

$ cd microdrama && for i in $(seq 1 20); do env MICRODRAMA_EXECUTION_MODE=OFFLINE_MOCK MICRODRAMA_PAID_REQUESTS_ENABLED=false MICRODRAMA_CLOUD_RESOURCES_ENABLED=false MICRODRAMA_PUBLIC_ACTIONS_ENABLED=false PATH=/usr/sbin:$PATH .venv/bin/python -m pytest -q -p no:cacheprovider --basetemp=/tmp/claude-0/a6c-merge-chain-verify-at8-basetemp tests/integration/v3/test_runtime_lanes.py::test_at8_isolation_two_processes_serve_their_own_queues || exit 1; done
.                                                                        [100%]
1 passed in 17.19s
.                                                                        [100%]
1 passed in 17.28s
.                                                                        [100%]
1 passed in 17.68s
.                                                                        [100%]
1 passed in 17.49s
.                                                                        [100%]
1 passed in 16.87s
.                                                                        [100%]
1 passed in 17.69s
.                                                                        [100%]
1 passed in 17.51s
.                                                                        [100%]
1 passed in 17.38s
.                                                                        [100%]
1 passed in 17.18s
.                                                                        [100%]
1 passed in 17.50s
.                                                                        [100%]
1 passed in 17.50s
.                                                                        [100%]
1 passed in 17.20s
.                                                                        [100%]
1 passed in 17.62s
.                                                                        [100%]
1 passed in 17.39s
.                                                                        [100%]
1 passed in 17.48s
.                                                                        [100%]
1 passed in 17.21s
.                                                                        [100%]
1 passed in 18.09s
.                                                                        [100%]
1 passed in 18.20s
.                                                                        [100%]
1 passed in 17.41s
.                                                                        [100%]
1 passed in 18.02s
[exit 0]

$ cd microdrama && env MICRODRAMA_EXECUTION_MODE=OFFLINE_MOCK MICRODRAMA_PAID_REQUESTS_ENABLED=false MICRODRAMA_CLOUD_RESOURCES_ENABLED=false MICRODRAMA_PUBLIC_ACTIONS_ENABLED=false PATH=/usr/sbin:$PATH .venv/bin/python -m pytest -q -p no:cacheprovider --basetemp=/tmp/claude-0/a6c-merge-chain-verify-basetemp tests/integration/v3 tests/contract
........................................................................ [  6%]
........................................................................ [ 13%]
........................................................................ [ 20%]
........................................................................ [ 27%]
........................................................................ [ 34%]
........................................................................ [ 40%]
........................................................................ [ 47%]
........................................................................ [ 54%]
........................................................................ [ 61%]
........................................................................ [ 68%]
........................................................................ [ 75%]
........................................................................ [ 81%]
........................................................................ [ 88%]
........................................................................ [ 95%]
................................................                         [100%]
1056 passed in 1132.12s (0:18:52)
[exit 0]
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

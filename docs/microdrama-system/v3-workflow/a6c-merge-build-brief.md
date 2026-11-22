# Build brief: merge the A6c fix into feat/v3-integrate2

Written by the Opus orchestrator on 22 Nov 2026. Runner: ai-chain `dramabox-a6c-merge`. Builder: GLM-5.3. Size S.

## Context

- `feat/v3-integrate2` (`9757d42`) already merges `feat/v3-cards` and A6c's pre-fix head `e871e2e`.
- A6c's chain stopped with one BLOCKING open: `pipeline/production.py:588`. Qualification refusals use up notification
  retries, so the operator's alert is dead-lettered after about 7 min. The operator-approved fix is commit **`faffa8d`** on
  `feat/a6c-prod` (report `a6c-fix-flash-REPORT.md`).
- `faffa8d` branched from `e871e2e`, before `feat/v3-cards` changed `notifications/sender.py` (card #475: a retry after
  AMBIGUOUS → 429 must keep `possible_duplicate`; see `v3-cards-REPORT.md`).
- `git merge-tree 9757d42 faffa8d` shows ONE conflict: `microdrama/src/microdrama/notifications/sender.py`.
  `notifications/transport.py` auto-merges.

## Steps

1. Your cwd is `/root/AIVORA/drama-box/.scratch/v3-integrate2` (branch `feat/v3-integrate2`). Check that the tree is clean
   and HEAD is `9757d42`. If not, stop and write NEEDS RULING.
2. `git merge --no-ff feat/a6c-prod -m "Merge branch 'feat/a6c-prod' (A6c qualification-refusal fix) into feat/v3-integrate2"`.
3. Resolve `sender.py` so **both** behaviours hold: card #475's fix and A6c's fix. Read both reports first. Check the
   auto-merged `transport.py` hunk against #475 too. Change nothing beyond what the conflict needs.
4. While working, run only targeted tests:
   - A6c's red→green test(s) in `tests/integration/v3/test_production_composition.py`;
   - #475's red→green test (named in `v3-cards-REPORT.md`);
   - every test file that imports `notifications.sender` or `notifications.transport` (grep).
   After a fix, re-run only the failing tests.
5. Once, at the end: `make lint`, `tests/unit`, `tests/integration/v3` + `tests/contract`. The runner's verify re-runs the
   full sweep (pipeline, v3-pilot, AT-8 ×20), so don't run those yourself.
6. Commit the merge; the conflict resolution lives in the merge commit. If a test proves the merge broke something else, fix
   it in one separate commit named `fix(microdrama): a6c-merge - <what the merge broke>`.

## Rules

Same as the `## Rules` section of `v3-integrate-build-brief.md` (read it): merges only, no rebase/amend/force/push/stash, the
offline test env on every pytest run, `--basetemp=/tmp/claude-0/a6c-merge-<lane>-basetemp`, never print env/.env/auth
headers, avoid `rm`. Touch no other worktree or branch. In the main checkout, write only the report.

## Acceptance tests

- **AT-1** `git log --merges --first-parent --format=%s 9757d42..HEAD` lists exactly one merge (feat/a6c-prod), and `faffa8d`
  is an ancestor of HEAD.
- **AT-2** A6c's red→green test(s) and #475's red→green test pass on the merged tree.
- **AT-3** `make lint` is clean; `tests/unit` and `tests/integration/v3` + `tests/contract` are green. If AT-8
  (`test_at8_isolation_two_processes_serve_their_own_queues`) is the only red, say so; the operator waives it.
- **AT-4** `git show --remerge-diff <merge>` touches only `notifications/sender.py` (plus `transport.py` if you had to), and
  the report explains every changed hunk.

## Report

`/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/a6c-merge-REPORT.md` in the main checkout (not committed). The
first line must be exactly `A6C MERGE: DONE` or `A6C MERGE: NEEDS RULING`. Sections:
- what conflicted;
- each resolved hunk and which side's behaviour it keeps;
- the tests you ran, with counts;
- AT-1…AT-4 PASS or FAIL;
- NEEDS RULING (or "none");
- `## Resume here`.

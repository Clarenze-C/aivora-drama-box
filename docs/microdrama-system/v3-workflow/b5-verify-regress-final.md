B5 VERIFY REGRESSION: FIXED

Nothing leaked. The red comes from the A6b kill test mixing two clocks, and B5 only made that test run late. The fix is committed as `92f6b9e107153637096201cf40cac72dfb8e1fee` on `feat/b5-lock` (base `644c96fd4a34588f93be7f0f26b482703eda612c`), one file, +10 −3, not pushed.

## Cause

`tests/integration/v3/test_scheduler_recovery.py` is unchanged since A6b (`f7b813a`).

- **Two clocks:** the module stamps `NOW` at collection (`:36`) and the parent resumes at `NOW + 30 min` (`:813`), but the killed child fires on the wall clock (`_KILL_CHILD`, `:734`: `fire(now=datetime.now(UTC))`).
- **Why that goes red:** `w12-gpu-janitor` is an elapsed-interval schedule. `fire()` hands the child's `fired_at` to `ScheduleCatalog.due` (`scheduling/service.py:207-208`), which yields it only when `now - last >= 10 min` (`scheduling/registry.py:115-116`).
- **The rule:** the test fails whenever it starts more than 20 minutes after collection. Recovery completes, nothing is due, `fired == []` — the verify's exact report. Run alone it starts seconds after collection.
- **What B5 changed:** only the time before that file. New `test_b5_end_to_end.py` (279 s) and the ten tests B5 added to `test_lock_order.py` (66 → 298 s) took the files before it from 977 s to 1498 s.

No B5 test, fixture or production code leaves state behind. B5's production change in `pipeline/production.py` runs inside `build_production_world`, which this test never builds.

## Change

The child now fires at the test's own instant: `_spawn_kill_child` passes `NOW.isoformat()` (`:756-763`) and `_KILL_CHILD` fires `now=FIRE_AT` (`:706`, `:735`). The assertions are untouched; nothing is xfailed, skipped or reordered.

This edits an A6b test's child helper, not a B5 file, so Codex's review of `73cd50e..HEAD` will see it. Say if you would rather rule on that; the alternative would be a NEEDS RULING with no fix.

## Evidence

All runs used the chain's own `systemd-run --scope -p CPUQuota=45%`.

| Run | Tree | Kill test starts after collection | Gap to `NOW + 30` | Result |
|---|---|---|---|---|
| Ordered: every file collected before `test_scheduler_recovery.py`, then it | `git archive 73cd50e` (B4) | 988–1000 s (16.5 min) | 794–800 s | **594 passed** |
| same | `git archive 644c96f` (before) | 1512–1524 s (25.3 min) | 269–276 s | **2 failed**, 615 passed: the verify's two cases |
| same | `git archive 92f6b9e` (after) | 1438–1450 s (24.1 min) | 1800 s | **617 passed** |
| Test alone, unmodified file, scratch `-p` plugin moves the stamp back N minutes | `644c96f` | N = 19 / 21 / 25 min | 654 / 534 / 294 s | 19: **3 passed**; 21 and 25: **2 failed, 1 passed** |
| same, N = 21 / 25 / 45 min | fix content | | 1800 s | **3 passed** each |
| Whole `test_scheduler_recovery.py`, alone and 21 min late | fix content | | | **23 passed**, twice |

The plugin runs used the worktree with the fix content before the commit; the ordered "after" run used an export of the commit itself. The before and B4 ordered runs were concurrent; the after run was alone.

## Not run

Per the brief I did not run the full suite or `make check`; the chain's verify still has to do that. The chain's verify needs relaunching at `92f6b9e`.

Report: `/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/b5-verify-regress-REPORT.md` (not committed). Logs and the scratch plugin: `/tmp/claude-0/b5-verify-regress/`.

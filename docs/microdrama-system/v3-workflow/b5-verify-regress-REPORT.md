B5 VERIFY REGRESSION: FIXED

**Nothing leaked: the red is the A6b kill test's own two clocks, and B5 only made it late.** No B5 test, fixture or production code leaves a row, claim, registry entry or schedule behind. B5's one scheduling-adjacent production change (`pipeline/production.py`: the STORY LOCK handler on a per-world gate registry, `register_b5_prompts(db)`) runs inside `build_production_world`, which this test never builds — it builds `build_pipeline_world`. The failing report (`fired == []` beside `recovery … completed: True`) can only come from the killed child's own firing row in the test's own fresh database.

- **Base** `644c96fd4a34588f93be7f0f26b482703eda612c` → **head** `92f6b9e107153637096201cf40cac72dfb8e1fee`: one commit, one file, +10 −3, no production code.
- **Cause** — `tests/integration/v3/test_scheduler_recovery.py`, unchanged since A6b (`f7b813a`). The module stamps `NOW` at collection (`:36`) and the parent resumes at `NOW + 30 min` (`:813`), but the child it kills fires on the wall clock (`_KILL_CHILD`, `:734`: `fire(now=datetime.now(UTC))`). `w12-gpu-janitor` is an elapsed-interval schedule: `fire()` hands `last_fired` (the child's `fired_at`) to `ScheduleCatalog.due` (`scheduling/service.py:207-208`), which yields it only when `now - last >= 10 min` (`scheduling/registry.py:115-116`). The test is therefore red whenever it starts more than 20 min after collection: recovery completes, nothing is due, nothing fires. Alone it starts seconds after collection.
- **What B5 changed:** only the time before that file. New `test_b5_end_to_end.py` (279 s) and the ten tests B5 added to `test_lock_order.py` (66 → 298 s) took the files before it from 977 s to 1498 s. The chain's two runs stamped the child's bucket 02:30–02:40Z and 06:00–06:10Z (sessions started ≈02:12Z and ≈05:42Z, from the verify's own start and durations).
- **Change:** the child fires at the test's own instant. `_spawn_kill_child` passes `NOW.isoformat()` (`:756-763`); `_KILL_CHILD` fires `now=FIRE_AT` (`:706`, `:735`). It is an A6b test, not a B5 one. The assertions are untouched; nothing is xfailed, skipped or reordered.

| Run (45 % quota, as the verify) | Tree | Kill test starts after collection | Gap to `NOW + 30 min` | Result |
|---|---|---|---|---|
| Ordered: every file collected before `test_scheduler_recovery.py`, then it | `git archive 73cd50e` (B4) | 988–1000 s (16.5 min) | 794–800 s | **594 passed** |
| same | `git archive 644c96f` (before) | 1512–1524 s (25.3 min) | 269–276 s | **2 failed**, 615 passed: the verify's two cases |
| same | `git archive 92f6b9e` (after) | 1438–1450 s (24.1 min) | 1800 s | **617 passed** |
| The test alone; a scratch `-p` plugin moves the stamp back N minutes (test file unmodified) | `644c96f` | N = 19 / 21 / 25 min | 654 / 534 / 294 s | 19 min: **3 passed**; 21 and 25: **2 failed, 1 passed** |
| same, N = 21 / 25 / 45 min | `92f6b9e` | | 1800 s | **3 passed** each |
| Whole `test_scheduler_recovery.py`, alone and 21 min late | `92f6b9e` | | | **23 passed**, twice |

Logs, the plugin and the runner: `/tmp/claude-0/b5-verify-regress/` (`summary.txt`, `*.log`, `*.xml`, `*.jsonl`), outside the tree.

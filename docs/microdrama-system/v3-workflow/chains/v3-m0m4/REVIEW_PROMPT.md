# Review: dramabox-v3-m0m4

You are the reviewer for one build under the operator's round budget (2026-11-17). You get
exactly one review; there is no second full pass, so judge this diff as if it ships next.

Read-only review. Do not modify anything.

**Scope — read this first.** This build MERGES feat/microdrama-m0-m4 (T031 R5 run-readiness + test-Postgres reaper, each already reviewed and accepted)
into the Codex-reviewed v3 tree. Do NOT re-review either side on its own. Review ONLY
what the merger changed:
  1. for each merge commit M in `git log --merges --first-parent --format=%H aeea612c9c..HEAD`, run
     `git show --remerge-diff M` — it shows exactly how the conflicts were resolved versus git's automatic merge;
  2. every non-merge commit in `git log --no-merges --first-parent aeea612c9c..HEAD` (fixes for what the merge broke).
  3. generated contract files must equal a fresh `make contracts` output (they were regenerated, not hand-merged).
A finding is in scope only if a conflict resolution or a fix commit loses one side's behavior, keeps a stale version,
breaks a shared registry, or breaks a rule of the brief. Pre-existing issues in the merged packages are out of scope.

- The change to review is `git diff aeea612c9c...HEAD` (ai-route passes `--base aeea612c9c` and
  appends the diff line; the working directory is the build's worktree, HEAD is c52c9e9d9b).
- The contract is the build brief at /root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/v3-m0m4-build-brief.md — its acceptance tests above all, then its
  stated rules and file scope.
- Verify evidence from the build run (tail of the verify log):

```
    
        episode_id = _v1_episode(db)
        lease_id = _seed_expired_lease(db, episode_id)
        proc = _spawn_kill_child(db_dsn, tmp_path / f"objects-{hold}", hold)
        try:
            _kill_at(proc, marker)
        finally:
            if proc.poll() is None:  # pragma: no cover - cleanup
                proc.kill()
                proc.wait(timeout=10)
    
        settings = Settings(
            execution_mode=ExecutionMode.OFFLINE_MOCK, object_store_root=tmp_path / "objects-b"
        )
        world = build_pipeline_world(settings, db, clock=FakeClock(NOW + timedelta(minutes=30)))
        scheduler = TriggerScheduler(world, default_catalog())
    
        # same-period recovery through the scheduler entry point
        first = scheduler.fire(now=NOW + timedelta(minutes=30), only={"w12-gpu-janitor"})
>       assert "w12-gpu-janitor" in first.fired
E       AssertionError: assert 'w12-gpu-janitor' in []
E        +  where [] = FireReport(fired=[], skipped=[], errors=[], enqueued_jobs=0, actions={'recovery': [{'effect': 'gpu_janitor_sweep', 'period': '2992354', 'completed': True}]}).fired

tests/integration/v3/test_scheduler_recovery.py:814: AssertionError
_ test_kill_around_the_canonical_effects_recovers_through_fire[after-effect-SWEEP_DONE] _

db = <microdrama.persistence.db.Database object at 0x76a4d9b8c290>
db_dsn = 'user=microdrama dbname=md_t_d56c3b4c545b host=127.0.0.1 port=51837'
tmp_path = PosixPath('/tmp/claude-0/v3-m0m4-check-basetemp/test_kill_around_the_canonical2')
hold = 'after-effect', marker = 'SWEEP_DONE'

    @pytest.mark.parametrize(
        "hold,marker",
        [
            ("before-intent", "BEFORE_INTENT"),
            ("after-intent", "SWEEP_RUNNING"),
            ("after-effect", "SWEEP_DONE"),
        ],
    )
    def test_kill_around_the_canonical_effects_recovers_through_fire(
        db, db_dsn, tmp_path, hold, marker
    ) -> None:
        """N6-12: SIGKILL at each boundary — before the claim+intent commits, after
        it (the sweep not started), after the first canonical effect (the clean
        committed, the intent unfinished) — recovery re-enters through the scheduler
        entry point (fire), within the same period and after rollover: the lease is
        cleaned exactly once (one evidence event, deduplicated by the deterministic
        id), the intent ends COMPLETED, no duplicate work."""
    
        episode_id = _v1_episode(db)
        lease_id = _seed_expired_lease(db, episode_id)
        proc = _spawn_kill_child(db_dsn, tmp_path / f"objects-{hold}", hold)
        try:
            _kill_at(proc, marker)
        finally:
            if proc.poll() is None:  # pragma: no cover - cleanup
                proc.kill()
                proc.wait(timeout=10)
    
        settings = Settings(
            execution_mode=ExecutionMode.OFFLINE_MOCK, object_store_root=tmp_path / "objects-b"
        )
        world = build_pipeline_world(settings, db, clock=FakeClock(NOW + timedelta(minutes=30)))
        scheduler = TriggerScheduler(world, default_catalog())
    
        # same-period recovery through the scheduler entry point
        first = scheduler.fire(now=NOW + timedelta(minutes=30), only={"w12-gpu-janitor"})
>       assert "w12-gpu-janitor" in first.fired
E       AssertionError: assert 'w12-gpu-janitor' in []
E        +  where [] = FireReport(fired=[], skipped=[], errors=[], enqueued_jobs=0, actions={'recovery': [{'effect': 'gpu_janitor_sweep', 'period': '2992354', 'completed': True}]}).fired

tests/integration/v3/test_scheduler_recovery.py:814: AssertionError
=========================== short test summary info ============================
FAILED tests/integration/llm_gateway/test_gateway_recovery.py::test_shim_killed_without_a_result_is_unknown_and_never_relaunched
FAILED tests/integration/pipeline/test_scheduler_driven_path.py::test_scheduler_and_workers_drive_release_with_only_the_two_gates
FAILED tests/integration/v3/test_scheduler_recovery.py::test_kill_around_the_canonical_effects_recovers_through_fire[after-intent-SWEEP_RUNNING]
FAILED tests/integration/v3/test_scheduler_recovery.py::test_kill_around_the_canonical_effects_recovers_through_fire[after-effect-SWEEP_DONE]
================== 4 failed, 954 passed in 3336.95s (0:55:36) ==================
make: *** [Makefile:51: test-integration] Error 1
[exit 2]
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

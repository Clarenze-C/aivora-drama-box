**A0-R1 FIX4: ALL DONE** — commit `61c2b2e` on `worktree-a0r1-airoute` (one commit on `1ce19ad`; nothing copied into the live `/root/.claude`).

**F4-1** — the stuck marker carries the answer: `_annotate_stuck_claim` stores the full terminal (`barrier_result`) durably; in `strict_claim`, under the registry lock, a dead owner's stuck claim is repaired (completion record written from the stored terminal only if absent, marker cleared) and answered as `("replay", barrier_result)` — no launch, whatever the clock says. A live stuck owner answers `in_progress` with a 5 s retry. The 10-minute window is deleted: a stuck claim is never reclaimable by time, so the reconciler's retry at `retry_at_ms` can only ever meet a replay. **F4-2** — the owner retries `strict_publish` 3× under its own 5 s bound (0.25 s gaps, never the run deadline); a lock held past the first attempt still ends published with exactly one emission. Out of scope untouched: a mid-run kill with no terminal keeps its reclaimable dead marker.

Red `3 failed in 12.90s` on `1ce19ad` → green `3 passed in 11.54s`; fix3's RR3-4 kept green with only its two retry-window assertions adjusted (marker must carry `barrier_result`; final probe expects the replay+repair). Scripts: `test_goldfish.py` ALL PASS; `test_guards.py`/`test_observability.py` fail with the documented pre-existing flakes, parity held against pristine `main` @ `02b361a`. Report appended to `/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/a0r1-build-REPORT.md` ("Fix round 4"), final stub `a0r1-fix4-final.md`.

Node-id list for the orchestrator's re-run:

```
scripts/tests/ai_route/test_dramabox_fix4.py::test_f4_dead_owner_past_window_replays_and_repairs
scripts/tests/ai_route/test_dramabox_fix4.py::test_f4_dead_owner_inside_window_replays_too
scripts/tests/ai_route/test_dramabox_fix4.py::test_f4_owner_barrier_retry_publishes_and_clears
scripts/tests/ai_route/test_dramabox_fix3.py::test_rr3_4_publication_lock_held_through_expiry_keeps_the_replay_barrier
```

Full-suite line: `135 passed in 379.92s`

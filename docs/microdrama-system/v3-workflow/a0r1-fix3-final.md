**A0-R1 FIX3: ALL DONE** — commit `1ce19ad` on `worktree-a0r1-airoute` (one commit on `f24de0a`). Red `10 failed in 61.48s` on `f24de0a` → green `10 passed`; full suite **`132 passed in 380.54s`**, independently re-verified by this session (`132 passed in 333.39s`); R1d snapshot baselines byte-identical. The first fix3 session died at the z.ai limit after its green run — this session re-verified the identical tree before the report and commit.

- **RR3-1 (S1)** — one output guard at startup (registry dir, every registry file, live owners' recorded paths), re-checked by the one result writer on *every* write, pre-claim prompt-timeout outputs included; per-invocation claim ledger keeps owner paths protected after publication. Both reproductions: exit-2 refusal, owner's SUCCEEDED survives.
- **RR3-2 (S3)** — a rogue Bash call with no init is ISOLATION_VIOLATION over both DEADLINE and CANCELLED; a truncated stream suppresses only the missing-init assertion.
- **RR3-3** — expiry re-checked at terminal selection after every read, post-run quota reads included (fix2 judgement call 4 overruled): DEADLINE, never a post-expiry SUCCEEDED.
- **RR3-4 (S4)** — completion record durable before emission under its own 5s lock bound; on barrier failure the `.running` claim is retained+annotated (10-min window) so dedupe blocks a replay; exactly one emission; a publication timeout never re-enters emission.
- **RR3-5** — every remote policy source, present or absent, binds its actual resolved path (`realpath`) and both rules into the identity; changing any refuses.
- **S2** — every exit path funnels through the one `strict_finalize` (fixed precedence, one emission per process); invariant test counts funnel/emit entries across seven exit paths.

Scripts rechecked on the committed tree: `test_goldfish.py` ALL PASS; `test_guards.py`/`test_observability.py` fail with the documented pre-existing plan-race/live-file flakes, parity held against pristine `main` @ `02b361a` (artifacts: `/tmp/claude-0/a0r1-fix3-*.txt`).

Node-id list for the orchestrator's re-run:

```
scripts/tests/ai_route/test_dramabox_fix3.py::test_rr3_1_pre_claim_prompt_timeout_never_overwrites_an_owner
scripts/tests/ai_route/test_dramabox_fix3.py::test_rr3_1_registry_done_path_as_output_is_refused
scripts/tests/ai_route/test_dramabox_fix3.py::test_rr3_2_rogue_tool_call_without_init_wins_over_deadline
scripts/tests/ai_route/test_dramabox_fix3.py::test_rr3_2_rogue_tool_call_without_init_wins_over_cancellation
scripts/tests/ai_route/test_dramabox_fix3.py::test_rr3_3_post_run_quota_read_crossing_the_deadline_is_deadline
scripts/tests/ai_route/test_dramabox_fix3.py::test_rr3_4_publication_lock_held_through_expiry_keeps_the_replay_barrier
scripts/tests/ai_route/test_dramabox_fix3.py::test_rr3_5_present_cache_path_change_refuses
scripts/tests/ai_route/test_dramabox_fix3.py::test_rr3_5_present_remote_identity_binds_path_and_rules
scripts/tests/ai_route/test_dramabox_fix3.py::test_rr3_5_identity_binds_the_actual_resolution
scripts/tests/ai_route/test_dramabox_fix3.py::test_rr3_s2_every_terminal_goes_through_the_funnel_exactly_once
```

Report: `/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/a0r1-build-REPORT.md` ("Fix round 3" section — per-RR3 rows, the exit-path→finalize map, 10 judgement calls; banner `A0-R1 FIX3: ALL DONE`).

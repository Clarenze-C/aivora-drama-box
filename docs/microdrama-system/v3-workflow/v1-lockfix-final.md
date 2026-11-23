V1-LOCKFIX complete. Base `2d7ee72` (branch HEAD at start: `868840c`); five commits on `feat/a0d-gateway`, working tree clean, no pushes.

- **K1** `0e234f3` — `IdentityLocks.create_lock`, `StoryService._claim_episode` and the review caller's first episode lock (`_gate2_action`) resolve the immutable season and lock the season row before any episode row; red on `wip/v1-lockfix-red` (`('claim', deadlock detected)`), green after.
- **K1b** `6f2e24e` — `ReferencesService._claim` takes the season row first; red in the intermediate state at `0e234f3` (on the fully-defective base both sides serialize on the episode row — deviation 1 in the report), green after.
- **K2** `f067d41` — the submit, poll and reconcile outcome transactions lock the episode row before its `platform_posts` row (`_lock_episode_then_post`; reconcile covered too, deviation 4); red (`('poll', deadlock detected)`), green after.
- **K3** `5473171` — `_rearm_absent` takes the 6a `md-job`/`md-reservation` advisories (`provider_ops.lock_linked`, now public) before any 6c `provider_operations` row; racing side is `resubmit_allowed` (a literal `begin` can never wait on the committed row — deviation 2); red (`('resubmit', deadlock detected)`), green after.
- **Registry** `3b5cb33` — K1/K1b/K2/K3 entries removed from `tests/lock_tracer.py` so enforce mode raises on regression; `test_classification_w1_and_k3_are_not_shadowed` updated (rearm shape → `unclassified`).

Enforce-mode suites, all green with no new registry entries: touched unit suites `1288 passed`, tracer + lock-order `49 passed`, integration v3 + pipeline `281 passed`; `make lint` clean. Report: `docs/microdrama-system/v3-workflow/v1-lockfix-REPORT.md` (top marker `V1-LOCKFIX: ALL DONE`).

Node ids for re-run (from `microdrama/`, offline env, CPU quota, scratchpad basetemp):

```
tests/unit/references/test_lock_order_races.py::test_k1_approval_races_story_claim_without_deadlock
tests/unit/references/test_lock_order_races.py::test_k1b_reference_claim_races_approval_without_deadlock
tests/unit/publishing/test_publishing_lock_races.py::test_k2_poll_outcome_races_episode_first_writer_without_deadlock
tests/unit/publishing/test_publishing_lock_races.py::test_k3_rearm_races_advisory_first_resubmit_without_deadlock
tests/unit/test_lock_tracer.py
tests/integration/v3/test_lock_order.py
```

# V1-LOCKFIX report — known lock-order defects K1, K1b, K2, K3

V1-LOCKFIX: ALL DONE

Builder: GLM (V1-LOCKFIX brief, 17 Nov 2026). Normative: `LOCK-ORDER.md` v1.3 §5 (known
defects) and §10 (rulings B-1, B-2). Scope: **lock order only**.

- **Base:** `2d7ee72` (A2 fix round 1 closed there under the round budget). Worktree
  `/root/AIVORA/drama-box/.scratch/a0d-gateway`, branch `feat/a0d-gateway`; commits land on
  top of the branch HEAD at task start, `868840c`.
- Red runs: WIP commit on scratch branch `wip/v1-lockfix-red` (never a stash).

## Status

DONE. Per-defect commits on `feat/a0d-gateway`: K1 `0e234f3`, K1b `6f2e24e`, K2 `f067d41`,
K3 `5473171`, registry removal `3b5cb33`. Every suite green with the tracer enforcing.

## Per-defect record

### K1 — season row before any episode row (LO-C1)

- Sites: `IdentityLocks.create_lock` (`identity_lock.py`), `StoryService._claim_episode`
  (`story/service.py`), and the review caller's first episode lock
  (`ReviewService._gate2_action`, `review/service.py`) which reaches `create_lock` inside the
  same approval transaction.
- Commit: `0e234f3`
- Red (scratch branch `wip/v1-lockfix-red`, WIP commit `2456279`):
  `AssertionError: ('claim', ServiceUnavailable('deadlock detected'))`
- Green: `tests/unit/references/test_lock_order_races.py::test_k1_approval_races_story_claim_without_deadlock`
  passed (`1 passed`); references+review+story unit suites: `438 passed, 1 deselected` (the
  deselected one is K1b's test, red by design in this intermediate state).

### K1b — `ReferencesService._claim` (§10 B-1)

- Commit: `6f2e24e`
- Red (intermediate state at `0e234f3`, K1 fixed / K1b not — on the fully-defective base both
  sides are episode-first and serialize on the episode row, so the deadlock is only reachable
  once one side follows the fixed order, exactly the shape the A2 bootstrap tracer flagged):
  `AssertionError: ('claim', ServiceUnavailable('deadlock detected'))`
- Green: `tests/unit/references/test_lock_order_races.py::test_k1b_reference_claim_races_approval_without_deadlock`
  — `2 passed` (both file tests) and `tests/unit/references`: `67 passed`.

### K2 — episode row before `platform_posts` (LO-C5)

- Sites: the submit outcome transaction (`submit_slot` phase 3), the poll outcome
  transaction (`poll_status`), and the reconcile outcome transaction (`reconcile_slot`) —
  all three reached `_mark_publishing` / `_maybe_complete_episode` with the post row held and
  were all covered by the K2 registry entry's callers, so all three take the episode row
  first now (`_lock_episode_then_post`).
- Commit: `f067d41`
- Red (scratch branch `2456279`): `AssertionError: ('poll', ServiceUnavailable('deadlock detected'))`
- Green: `tests/unit/publishing/test_publishing_lock_races.py::test_k2_poll_outcome_races_episode_first_writer_without_deadlock`
  — `1 passed`; `tests/unit/publishing` (minus K3's then-red test): `270 passed, 1 deselected`.

### K3 — rearm plan-first (§10 B-2)

- Site: `PublishingService._rearm_absent` (`publishing/service.py`): the 6a `md-job` /
  `md-reservation` advisories are derived from the post's operation and taken
  (`provider_ops.lock_linked`, made public for the plan) BEFORE `_finish_operation` /
  `record_result` locks the 6c `provider_operations` row; `resubmit_allowed`'s own
  `lock_linked` is a re-entrant no-op under the plan.
- Commit: `5473171`
- Red (scratch branch `2456279`): `AssertionError: ('resubmit', ServiceUnavailable('deadlock detected'))`
- Green: `tests/unit/publishing/test_publishing_lock_races.py::test_k3_rearm_races_advisory_first_resubmit_without_deadlock`
  — `2 passed` (both file tests); `tests/unit/publishing tests/unit/core tests/unit/llm`:
  `849 passed`.

## Registry

- Entries removed from `tests/lock_tracer.py` REGISTRY: `K1`, `K1b`, `K2`, `K3` (with the
  registry-tail comment naming the fixed sites and the race-test evidence; the module
  docstring's classification map updated the same way). `tests/unit/test_lock_tracer.py`'s
  `test_classification_w1_and_k3_are_not_shadowed` updated: the rearm shape (same
  `lock_linked` statement under a `provider_operations` hold) is still NOT W1, and with K3
  gone it now classifies `unclassified` — enforce raises on any regression.
- Post-removal green: `tests/unit/test_lock_tracer.py tests/integration/v3/test_lock_order.py`
  → `49 passed`.
- Tracer-enforce suite lines (the conftest default is enforce; no new registry entries were
  needed anywhere):
  - touched unit suites — `tests/unit/references tests/unit/review tests/unit/story
    tests/unit/publishing tests/unit/core tests/unit/llm` → `1288 passed in 996.37s (0:16:36)`
  - `tests/unit/test_lock_tracer.py tests/integration/v3/test_lock_order.py` → `49 passed`
  - integration suites driving the touched paths — `tests/integration/v3
    tests/integration/pipeline` → `281 passed in 1517.94s (0:25:17)`
- Registry commit: `3b5cb33`; `make lint` green (`All checks passed!`, `665 files already
  formatted`).

## Race-test harness notes

Real PostgreSQL (`pytest.mark.db`), ≥2 pool connections plus a steering connection, bounded
`lock_timeout` (SET LOCAL 15s, retries disabled — the A2 `_bounded_races` fixture), each
racer's start barrier is its thread entry point (before its first lock; the interleaving is
steered by a main-connection row hold observed through `pg_stat_activity`, never a
rendezvous inside a serialized section). The red signature is a deadlock (SQLSTATE 40P01)
or lock-wait timeout in either racer; green is both racers completing (typed domain
refusals tolerated, deadlocks/timeouts never).

## Exact pytest node ids (for the orchestrator to re-run)

```
microdrama/tests/unit/references/test_lock_order_races.py::test_k1_approval_races_story_claim_without_deadlock
microdrama/tests/unit/references/test_lock_order_races.py::test_k1b_reference_claim_races_approval_without_deadlock
microdrama/tests/unit/publishing/test_publishing_lock_races.py::test_k2_poll_outcome_races_episode_first_writer_without_deadlock
microdrama/tests/unit/publishing/test_publishing_lock_races.py::test_k3_rearm_races_advisory_first_resubmit_without_deadlock
microdrama/tests/unit/test_lock_tracer.py
microdrama/tests/integration/v3/test_lock_order.py
```

(Run from `microdrama/ with `env PATH="/usr/sbin:$PATH" MD_RUNTIME_MODE=OFFLINE_MOCK`,
under the CPU quota, with `--basetemp` under the session scratchpad.)

## Deviations

1. **K1b's red is captured in the intermediate state, not on the base.** The brief's test
   recipe is "a reference claim vs a K1 caller on one season". On the fully-defective base
   both sides are episode-first and serialize on the episode row (no deadlock); the
   references claim on a LATER episode refuses at its identity-lock gate before ever taking
   the season row, and a claim on a planted-lock episode is never stamped by the approval.
   The defect is observable exactly when the K1-fixed approval (season-first) races the
   still-defective claim — the shape the A2 bootstrap tracer flagged from the start. Red
   line captured at `0e234f3` (between the K1 and K1b fixes); green at `6f2e24e`.
2. **K3's racing 6a-first side is `provider_ops.resubmit_allowed`, not a literal `begin`.**
   A literal `begin` cannot be the deterministic opponent: its same-token
   `INSERT .. ON CONFLICT DO NOTHING` against a *committed* operation row resolves without
   waiting, so begin never waits on the rearm transaction's 6c row and the inversion is not
   observable against it. `resubmit_allowed` is the resubmission arm beside `begin` in W1's
   holder set ("the only other 6a holders are begin / resubmit / V3 begin") and exhibits the
   ruled cycle deterministically: rearm holds the 6c row and waits for the 6a advisory while
   the resubmit holds 6a and waits for the 6c row.
3. **The review caller's fix applies to every Gate 2 decision.** `_gate2_action` now takes
   the season row before the episode row for APPROVE, REVISE and REJECT alike (the first
   episode lock is shared by all three; only APPROVE reaches `create_lock`). The extra
   season lock on REVISE/REJECT is the first lock of the transaction and the top of rank 4
   for that season's rows, so it cannot introduce a cycle — the uniform order at one call
   site instead of an action-dependent one.
4. **K2's fix covers the reconcile outcome transaction too.** The defect table names submit
   and poll (`publishing/service.py:775,896`), but `reconcile_slot`'s outcome reaches
   `_maybe_complete_episode` under the post row as well, and the K2 registry entry's callers
   covered it — so all three outcome transactions take the episode row first.

## Resume here

Nothing left; V1-LOCKFIX is complete. The scratch branch `wip/v1-lockfix-red` (WIP commit
`2456279`) is kept as the red-run record.

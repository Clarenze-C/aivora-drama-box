**A3R-6 FIX: NEEDS RULING** — report at `docs/microdrama-system/v3-workflow/a3r6-fix-REPORT.md`.

The stop clause fired. The requirement's refusal contract is half-expressible: for **NOT_FOUND** (the live money hole — reconciler settles → janitor requeues → dispatch re-arms above cap, gate never fires) a BUDGET defer works today and test 2 is fully greenable. For **PENDING_SUBMIT** it is not: `_apply_defer` quarantines any job with an in-flight op (`jobs.py:961-963`, and PENDING_SUBMIT is in `_IN_FLIGHT_OPERATIONS`, `jobs.py:49-54`), so a gate refusal moves the job to NEEDS_RECONCILIATION — exactly what the requirement forbids — and even a bypassed defer would be re-quarantined by the next claim scan (`jobs.py:859-862`). Moreover the state can't reach a dispatch at all: claim, requeue_expired, defer and finish all refuse/quarantine PENDING_SUBMIT ops, so Codex's probe scenario exists only outside the service contract (stub persistence). Code left unchanged per the task.

**Commits:** `feat/a0d-gateway` still at `dde40b2`, clean. Red evidence on scratch branch `wip/a3r6-red-evidence`: `30989a4` (test 1 red), `f49e6bc` (test 2 red + test 4 green). `.venv`/`test_zz_probe.py` never staged; no stash used.

**Four node ids** (`microdrama/tests/integration/v3/test_runtime_lanes.py`):
1. `test_at8_d7_gate_blocks_a_pending_submit_dispatch_above_the_cap` — **RED** (`assert 'EXECUTED' == 'BUDGET_DEFERRED'`)
2. `test_at8_d7_gate_blocks_a_not_found_rearm_dispatch_above_the_cap` — **RED** (`assert 'EXECUTED' == 'BUDGET_DEFERRED'`), staged entirely inside JobService's contract
3. `test_at8_d7_gate_never_blocks_observation_of_existing_paid_work` (existing) — **GREEN**
4. `test_at8_d7_gate_admits_a_pending_submit_dispatch_below_the_cap` — **GREEN**

**Final counts:** D-7 family on dde40b2: 2 failed, 4 passed. End suites on pristine `dde40b2`: lock_order 30 passed · paid_unit_recovery 6 passed · fence 45 passed · runtime_lanes 12 passed + 1 AT-8 isolation flake that passed alone on re-run (pre-existing, tree byte-identical) · `make lint` clean.

**Ruling requested (report §5):** Ruling A (recommended) — gate applies to {no operation, NOT_FOUND}, derived from a `V3_REARM_ADMITS` constant beside `resubmit_allowed_v3`'s guard so it can't drift; runtime-only, closes the live hole. Ruling B — also gate PENDING_SUBMIT at the runtime, which is a design change to the A0 ambiguous-effect discipline (defer + claim + reconciler interplay) and needs a spec + critique, not this Small fix.

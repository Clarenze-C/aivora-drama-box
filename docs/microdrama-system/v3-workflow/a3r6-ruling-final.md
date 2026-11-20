**`A3R-6 FIX: DONE`**

**Commit:** `3020124` on `feat/a0d-gateway`, one commit on top of `dde40b2`, tree clean.

**Node ids** (`tests/integration/v3/test_runtime_lanes.py`, `-k at8_d7`):
- `test_at8_d7_gate_blocks_a_not_found_rearm_dispatch_above_the_cap` — **RED on dde40b2**: `assert 'EXECUTED' == 'BUDGET_DEFERRED'` (line 915) → **green after**
- `test_at8_d7_gate_admits_a_pending_submit_dispatch_below_the_cap` — green before and after
- `test_at8_d7_gate_never_blocks_observation_of_existing_paid_work` — green before and after
- Test 1 (`..._blocks_a_pending_submit_dispatch_above_the_cap`) withdrawn per Ruling A; a comment beside the family cites the ruling (PENDING_SUBMIT unreachable at dispatch).

**Counts:**
- `-k at8_d7`: **1 failed, 4 passed in 14.69s** on dde40b2 + the two tests → **5 passed in 12.40s** after `3020124`
- Final four suites (runtime_lanes, paid_unit_recovery, fence, lock_order): **96 passed in 238.21s** — no AT-8 flake, no solo re-run needed
- `make lint`: **clean** (ruff check + format, 673 files)

**The fix:** `provider_ops.py` exports `V3_REARM_ADMITS = frozenset({NOT_FOUND})`, consumed by `resubmit_allowed_v3`'s guard; `runtime.py`'s gate now applies iff the job owns no operation or its state is in `{PENDING_SUBMIT} ∪ V3_REARM_ADMITS` (`_begins_paid_work`, built from the same export — no drift). Observation, settlement and `REFUSED_PRELAUNCH` still skip the gate.

Report rewritten at `docs/microdrama-system/v3-workflow/a3r6-fix-REPORT.md` with the history under "Ruling request (answered: Ruling A)". The report file itself is uncommitted in the main checkout's docs, as before — say the word if you want it committed.

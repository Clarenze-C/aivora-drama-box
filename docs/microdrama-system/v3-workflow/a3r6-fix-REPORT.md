A3R-6 FIX: DONE

Ruling A applied, 18 Nov 2026. Worktree `.scratch/a0d-gateway`, branch
`feat/a0d-gateway`: one commit, `3020124`, on top of `dde40b2` (never amended;
`.venv` never staged). The reachable hole — a settled `NOT_FOUND` operation's
rearm dispatch skipping the D-7 forecast gate — is closed. The
`PENDING_SUBMIT` test is withdrawn per the ruling: that state cannot reach a
dispatch (proof kept in the "Ruling request" section below, and as a comment
beside the `test_at8_d7_*` family).

## 1. Commit

| Branch | Commit | Content |
|---|---|---|
| `feat/a0d-gateway` | `3020124` | `V3_REARM_ADMITS` + the state-aware admission gate; tests 2 and 4 brought over; ruling comment |
| `wip/a3r6-red-evidence` (off `dde40b2`) | `30989a4`, `f49e6bc` | red evidence, kept for history |

The fix, exactly as §4 of the ruling request below derived it:

- `core/provider_ops.py` exports
  `V3_REARM_ADMITS = frozenset({ProviderOperationState.NOT_FOUND})` beside the
  state machine, and `resubmit_allowed_v3`'s guard consumes it
  (`if current not in V3_REARM_ADMITS`).
- `workers/runtime.py` replaces the existence-only `_owns_operation` skip with
  `_begins_paid_work`: the gate applies iff the job owns no provider operation,
  or its operation's state is in
  `_V3_ADMITS_DISPATCH = frozenset({PENDING_SUBMIT}) | V3_REARM_ADMITS` — built
  from the same export the rearm guard consumes, so the two cannot drift.
  Observation (`SUBMITTED`/`RUNNING`), settlement (the terminal states) and
  `REFUSED_PRELAUNCH` (its rearm is the unmetered llm.subscription path) skip
  the gate.

## 2. Red and green lines

In `microdrama/tests/integration/v3/test_runtime_lanes.py`, beside the
`test_at8_d7_*` family:

1. `test_at8_d7_gate_blocks_a_not_found_rearm_dispatch_above_the_cap` — **RED
   on `dde40b2`**: `assert 'EXECUTED' == 'BUDGET_DEFERRED'`
   (test_runtime_lanes.py:915) — the reconciler→janitor requeue lane re-entered
   dispatch and re-armed above the cap with zero gate calls. **GREEN after
   `3020124`**: zero rearm calls, the job BUDGET-deferred (RETRY_WAIT,
   `defer_reason='BUDGET'`), the operation unchanged in `NOT_FOUND`, never
   NEEDS_RECONCILIATION.
2. `test_at8_d7_gate_admits_a_pending_submit_dispatch_below_the_cap` — **GREEN
   before and after** (gate clear → exactly one submit; the positive arm of
   the admission contract).
3. `test_at8_d7_gate_never_blocks_observation_of_existing_paid_work`
   (pre-existing A3R-6 test) — **GREEN before and after**.
4. `test_at8_d7_gate_blocks_a_pending_submit_dispatch_above_the_cap` —
   **withdrawn per ruling A**: `PENDING_SUBMIT` is unreachable at dispatch; a
   comment beside the family cites the ruling.

Family line `-k at8_d7`: **1 failed, 4 passed in 14.69s** on `dde40b2` + the
two tests; **5 passed in 12.40s** after `3020124`.

## 3. Final suites (offline, real PostgreSQL, systemd-run 45%)

- `tests/integration/v3/test_runtime_lanes.py` +
  `tests/integration/v3/test_paid_unit_recovery.py` +
  `tests/integration/v3/test_fence.py` +
  `tests/integration/v3/test_lock_order.py` — **96 passed in 238.21s**. No
  AT-8 subprocess-timing flake in this run; nothing needed a solo re-run
  (card #423 rule unused).
- `make lint` — **clean** (ruff check + format --check, 673 files).

## Ruling request (answered: Ruling A)

*The orchestrator ruled Ruling A on 18 Nov 2026; §4 below was applied as
commit `3020124`. Sections 3–5 are kept as written at ruling time.*

### The conflict (why the first pass stopped)

**The NOT_FOUND arm is fully expressible and fixable in `runtime.py` alone.**
`NOT_FOUND` is settled — not in `_IN_FLIGHT_OPERATIONS` (`core/jobs.py:49-54`)
— and `defer`'s own contract blesses deferring after it (`core/jobs.py:937-938`:
"REFUSED_PRELAUNCH and NOT_FOUND are settled, so a deferral after them is
allowed"). Gate refuses → `defer(reason=BUDGET)` → RETRY_WAIT
`defer_reason='BUDGET'`, operation unchanged, never NEEDS_RECONCILIATION, and
the next claim re-admits it. Test 2 is greenable without touching JobService.

**The PENDING_SUBMIT arm is not expressible — and the state cannot reach a
dispatch at all.** Four independent JobService invariants, all at `dde40b2`:

- `_IN_FLIGHT_OPERATIONS` includes `PENDING_SUBMIT` (`core/jobs.py:49-54`);
- `_apply_defer` quarantines any job with an in-flight operation — a BUDGET
  defer of a `PENDING_SUBMIT` job moves it to **NEEDS_RECONCILIATION**, exactly
  what the requirement forbids (`core/jobs.py:961-963`);
- `claim` quarantines every due RETRY_WAIT / candidate QUEUED job with an
  in-flight operation before dispatch (`core/jobs.py:859-862`, `:876-878`), and
  `requeue_expired` does the same for expired RUNNING jobs
  (`core/jobs.py:1188-1206`) — so a `PENDING_SUBMIT` job can never be claimed;
  the runtime's dispatch path never sees one;
- `finish` records no outcome (Succeeded/RetryLater/Failed/WaitExternal/
  Deferred→defer) while a `PENDING_SUBMIT` operation exists
  (`core/jobs.py:1084-1093`, `:1112-1130`) — so no legitimate flow re-enters
  the pool owning one.

Consequences: (a) test 1 as specified can be red on `dde40b2` (it was) but can
never go green without a design change — even a hypothetical runtime-side defer
that bypassed the quarantine would be quarantined by the very next claim scan,
so "defers as BUDGET and retries later" cannot hold; (b) the PENDING_SUBMIT
defect Codex's probe demonstrated exists only outside the service contract (the
check report says: "base/HEAD in-memory probes using stub persistence") — the
probe hand-seeded a state JobService can never produce. **The live A3R-6 money
hole is the NOT_FOUND rearm dispatch**, which was reachable and gate-skipped
(before `3020124`; test 2). PENDING_SUBMIT is already protected upstream: it
cannot dispatch, so no paid submit can begin above cap through it; every route
from a `PENDING_SUBMIT` operation back to a submission passes through
reconciliation (404 → `NOT_FOUND`) and then a gated dispatch.

### The derived skip set (applied as `3020124`)

§3.2 groups rearm and submit with admission. The state machine's static
`ALLOWED_MOVES` cannot alone yield the admission set: the rearm edges into
`PENDING_SUBMIT` are deliberately not in the map (`NOT_FOUND: frozenset()`,
`provider_ops.py:75`) — they live in the kind-guarded resubmit functions
(`resubmit_allowed_v3` admits **NOT_FOUND only**, `provider_ops.py:632`;
`resubmit_allowed` adds `REFUSED_PRELAUNCH`, llm.subscription only). So the
drift-proof derivation is a single source beside the guard:

- export `V3_REARM_ADMITS = frozenset({ProviderOperationState.NOT_FOUND})` from
  `provider_ops.py`; `resubmit_allowed_v3`'s guard consumes it;
- the runtime replaces `_owns_operation(job)` (existence) with a state-aware
  check: **gate applies iff no operation, or the operation's state is in
  `{PENDING_SUBMIT} ∪ V3_REARM_ADMITS`** — i.e. skip only for observation
  (`SUBMITTED`/`RUNNING`) and settlement (terminal states).
- `REFUSED_PRELAUNCH` stays in the skip set: its rearm is the unmetered
  llm.subscription path (`UNMETERED_OPERATION_KINDS`, `contracts/cost.py:100`),
  no reservation, no charge.

### The rulings

- **Ruling A (chosen, recommended):** fix the gate-applies set to {no
  operation, NOT_FOUND} as in §4 — runtime-only, closes the live hole; test 2
  and test 4 (written on `wip/a3r6-red-evidence`) are the acceptance tests;
  test 1 is withdrawn as specing an unreachable state with a refusal contract
  the service cannot express.
- **Ruling B (not taken):** also gate `PENDING_SUBMIT` at the runtime as
  defense-in-depth. This requires the design change: `_apply_defer` must
  BUDGET-defer a PENDING_SUBMIT job without quarantine, and `claim`'s in-flight
  scan must not re-quarantine it on retry — touching the A0 ambiguous-effect
  discipline and its reconciler interplay on a money path. That is a spec +
  Codex-critique change (Medium/Large), not this Small fix.

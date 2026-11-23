# A4 VERIFY FIX: DONE

Worktree `/root/AIVORA/drama-box/.scratch/a0d-gateway`, branch `feat/a0d-gateway`.
Two commits on top of `e8ceefd`, one per failure, both test-side; production code untouched:

| Commit | Failure | File |
|---|---|---|
| `b70ad2e` | F2 (contract, `test_job_specs`) | `microdrama/tests/integration/v3/conftest.py` (+30, new) |
| `ec6b96c` | F1 (unit, `test_l1_l2_shot_scoped…`) | `microdrama/tests/unit/rendering/test_t031_h2b_lf_luna.py` (+19/−6) |

Both reds pass alone at HEAD; both are state/order problems, not straight code regressions.
Worktree left clean; nothing staged from `.venv`; no pushes/merges; instrumentation used during
diagnosis was fully reverted before committing (`git diff` shows only the fix).

---

## F2 — `tests/contract/contracts/test_states_routes_jobs.py::test_job_specs`

**Symptom (chain red line).** dramabox-a4 verify command 4 at `e8ceefd`:
`assert len(JOB_SPECS_BY_TYPE) == len(JOB_SPECS)` → `30 == 23`; run ended `1 failed, 811 passed
in 756.20s` (`~/.cache/ai-route/chains/dramabox-a4.json`, verify_last).

**Root cause.** The verify step runs `tests/integration/v3` and `tests/contract` in ONE pytest
process (chains/a4.toml). Seven test-only job types are registered into the process-global
canonical map `microdrama.contracts.jobs.JOB_SPECS_BY_TYPE` (dict mutation) and never
unregistered:

- `worker_children.install_test_job_types()` → `at8.sleep.production`, `at8.ok.production`,
  `at8.ok.publication`, `at8.ok.community`, `at18.paid.unit` (5; provenance `git log -S`:
  A3 P5 `b727387`, A3 P6 `86f6e2e`)
- `test_runtime_lanes.py::_register_signal_type()` → `at8.signal` (A3 P5 `b727387`)
- `test_runtime_lanes.py::_d7_register_type()` → `at8.render.gate` (A3 P6 `86f6e2e`)

5 + 2 = 7 — exactly the 30 vs 23 delta. `core.jobs` re-exports the same dict object, so the
leak reaches the contract test however it imports the name. The registry itself is
self-consistent at import (`JOB_SPECS_BY_TYPE` derives from the 23-entry canonical tuple);
`test_job_specs` pins no explicit job list, so nothing needed extending. The registry didn't
disagree with itself — the lanes were dirtying it mid-process.

**Commit that turned it red.** None on the A3/A4 line: the leaked registrations date from A3 P5
`b727387` / P6 `86f6e2e` (18 Nov); the A4 chain is simply the first verify to run
integration+contract in one process, which made the pre-existing leak visible.

**Fix: test-side (production untouched).** New `tests/integration/v3/conftest.py`: an autouse
fixture snapshots `JOB_SPECS_BY_TYPE` before every test and restores it afterwards (in-place
`clear()/update()`, preserving object identity; every consumer in these lanes self-registers per
test, so nothing can starve). The contract assertion is untouched; the staging/fence/paid guards
are untouched.

**Red → green.**
- Red: chain verify at `e8ceefd` — `1 failed, 811 passed in 756.20s`, `test_job_specs` `30 == 23`.
- Green: identical command on `e8ceefd` + `b70ad2e` — `tests/integration/v3 tests/contract`
  **812 passed in 802.92s (13:22)**.
- Green (final, at HEAD `ec6b96c`): `tests/contract` alone **478 passed in 324.71s (5:24)**.

---

## F1 — `tests/unit/rendering/test_t031_h2b_lf_luna.py::test_l1_l2_shot_scoped_costume_change_stages_and_binds`

**Symptom (gate red line).** A3 ship-head gate `a3-gate2` at `3020124`: `1 failed, 3,259 passed
in 3644.15s (1:00:44)` — preserved log:
`/root/AIVORA/drama-box/.scratch/a2-gate/.scratch/gate/check.log` (lines 301–531).

**Root cause (from the gate traceback, not from the brief's guess).** The failure is NOT at the
first execute — the gate log shows `assert first["execution_state"] != "FAILED"` (test line 412)
passed, and the raise happens at the test's bind REPLAY, test line 593:

```
request = world._native.request(sample, acquisition, sample["reservation_id"])
bound   = world._native.bind(sample, acquisition, request)
→ experimental_world.py:837  with self._scope(acquisition):
→ experimental_world.py:697  EffectDenied: native staging requires the current canonical
                             sample job/hold
```

The replay picked its acquisition with:

```sql
SELECT a.* FROM benchmark_acquisitions a
JOIN benchmark_uploads u ON u.acquisition_id=a.acquisition_id
WHERE a.experiment_id=%s AND u.state='VERIFIED'
LIMIT 1              -- no ORDER BY
```

Two generations qualify (the CLOSED screen generation and the full phase's own ACTIVE one —
`upload_posts == 10`, five VERIFIED uploads each). With no ORDER BY the pick is planner/
heap-dependent: when it lands on the screen generation, `_scope` rightly refuses — its guard
demands the acquisition that owns the dispatch slot's CURRENT canonical sample (job/hold
non-null). Instrumented runs at HEAD (temporary debug, reverted) show the replay-time state:
slot holds `S08-R1` (SUBMITTED, linked to the ACTIVE full acquisition, job+hold set) and the
pick landed on the full acquisition → pass. The gate run is the observed instance of the pick
landing on the wrong (closed) acquisition.

**Commit that turned it red.** None. Evidence:

- `git log --stat 86f6e2e..3020124`: A3R-1..6 touched only `core/jobs.py`, `workers/runtime.py`,
  `core/v3_recovery.py`, `core/v3_tracks.py`, `core/provider_ops.py` + integration tests — never
  this test, `_scope`, or the benchmark staging path. The A4 range adds only additive
  `pipeline/world.py` wiring (222c0fc).
- Both the arbitrary query and the `_scope` guard shipped together in `7060e02` (HCF F5,
  2026-11-11; `git log -S` on the query string and the guard message). The fixture has been
  nondeterministic since 11 Nov; the gate run is its first observed flip.
- At HEAD the test is green in every observation: alone (×7), full `tests/unit`
  (3,260 passed, 1:02:30), rendering prefix (311), pipeline+budget chunk (338), chunkA core/
  editing/api/qa/analytics (845), chunkB publishing/community/references/registry/llm/
  memberships (912). The chunks also rule out a single-directory polluter: every pre-rendering
  directory combination tried is green, so no pollution-based fix exists to make.

**Fix: test-side (production untouched; the guard is correct).** The replay now selects the
acquisition through the SAME slot → sample → acquisition row-set `_scope` itself accepts
(`benchmark_dispatch_slots` → sample with `job_id`/`reservation_id` non-null → acquisition).
Deterministic by construction (one slot row, one current sample), and if the slot ever held no
such sample the assert now says exactly that instead of tripping the guard. Comment beside the
query cites the guard (L-1/L-2), the two-qualification situation and the `3020124` gate
incident. No paid-effect/staging/fence guard loosened — NEEDS RULING not required: the evidence
is decisive, and the "fix would loosen a guard" test fails (the guard still refuses exactly
what it refused; the fixture just stops feeding it a closed acquisition).

**Red → green.**
- Red: a2-gate check.log at `3020124` — traceback quoted above, `1 failed, 3,259 passed`.
- Green: fixed file at HEAD — `tests/unit/rendering/test_t031_h2b_lf_luna.py` **7 passed in
  81.39s**; full `tests/unit` at `e8ceefd` + `b70ad2e` (pre-F1 commit, same production tree) —
  **3,260 passed in 3750.18s (1:02:30)**.
- Green (final, at HEAD `ec6b96c`): `tests/unit/rendering` **523 passed in 701.53s (11:41)**.

---

## End-of-work counts (all at HEAD `ec6b96c` unless noted)

| Run | Result |
|---|---|
| `make lint` | All checks passed; 679 files already formatted |
| `tests/unit/rendering` | 523 passed (11:41 — slightly over the 10-min guidance; run solo at CPUQuota 45%) |
| `tests/contract` | 478 passed (5:24) |
| `tests/unit` (full, at `e8ceefd`+`b70ad2e`) | 3,260 passed (1:02:30) |
| `tests/integration/v3 tests/contract` (combined, at `e8ceefd`+`b70ad2e`) | 812 passed (13:22) |
| `tests/unit/rendering/test_t031_h2b_lf_luna.py` (fixed file) | 7 passed (81s) |

Environment for every pytest run: real ephemeral PostgreSQL (per-test fresh DB from the migrated
template), `MICRODRAMA_EXECUTION_MODE=OFFLINE_MOCK`,
`MICRODRAMA_PAID_REQUESTS_ENABLED=false`, `MICRODRAMA_CLOUD_RESOURCES_ENABLED=false`,
`MICRODRAMA_PUBLIC_ACTIONS_ENABLED=false`, `env PATH="/usr/sbin:$PATH"`,
`systemd-run --scope -p CPUQuota=45% --quiet`, per-run `--basetemp` under `/tmp/claude-0/`.
Offline only; no pushes, merges, rm, stash or service restarts.

## Notes for the resumed chain

- The chain's verify command 3 (full `tests/unit`) already validated green on the production
  tree this session; command 4 (combined integration+contract) validated green with the F2 fix.
  The runner can resume verify at `ec6b96c`.
- Residual honesty note for F1: the flip was observed once (gate) and never locally (7 green
  runs at HEAD). The fix removes the nondeterminism by construction (slot-linked pick) rather
  than by re-running luck; if verify2 ever re-trips on this node id, that would be NEW evidence,
  not this fix failing.

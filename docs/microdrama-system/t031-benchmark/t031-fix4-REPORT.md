T031 FIX4: DONE

Worktree `/root/AIVORA/drama-box/.scratch/t031-fix4`, branch `feat/t031-fix4`,
base `c3bc5b0` (= `feat/microdrama-m0-m4` tip at launch); commits `0fdb1a1` (P1+P3
tool package) and `8cf12d2` (P2 CLI package). All DB evidence below was read
read-only from the paid DB; no write, no RunPod call, no credential value printed.

## Root cause (P1), with evidence

**The exact failing call:** `_SealedNativeInputs.request` constructing
`RenderRequest(...)` — `src/microdrama/pipeline/experimental_world.py:992` — inside
`BenchmarkService._claim_sample` (`benchmark_service.py:1466`). The model validator
`RenderRequest._rules` (`src/microdrama/contracts/cost.py:672-673`) raises the plain
`ValueError`:

```
IMP-01: later-episode render requires the episode-one identity lock
```

pydantic wraps it in `pydantic_core._pydantic_core.ValidationError`, a **`ValueError`
subclass**, which propagates out of `execute` (its `except BaseException` marks the
experiment FAILED and sweeps the pod, `benchmark_service.py:1393-1399`) into the CLI's
masked `except (OSError, ValueError)` (`pipeline/benchmark.py:338` pre-fix) — printed
as `benchmark refused: invalid or unavailable local input`, exit 2.

**Why the rule fired:** `tools/t031_prepare_run.py register` seeded the benchmark
episode with `seed_episode(tx, season, number=2)` (pre-fix line 518). The paid episode
row holds `episode_number=2, identity_lock_id=NULL`; IMP-01 requires the episode-one
identity lock for any episode > 1. The canary episode (`1c0ffee0-…cafe`) is number 1,
which is why every earlier offline suite (composed harness default
`episode_number=1`) and the canary never hit it.

**DB evidence (experiment 24ff8cbc…, acquisition 112a5ec5…, lease b50003cb…):**

| Fact | Row | Meaning |
|---|---|---|
| `cold_start_ms 458053` marker persisted | `benchmark_samples.coverage` → `t031_acquisitions.<acq>` | `wait_ready` finished 01:23:09.31 + 458.053 s = **01:30:47.37** |
| `PromptManifest` row written 01:30:47.599248 | `v2_contract_documents` (record 7afd72d4-…) | `_SealedNativeInputs.manifest()` completed inside the claim |
| `pod_lease.release_started` 01:30:47.767549 | `domain_events` seq 3 | the exception surfaced ~0.17 s after the manifest write |
| all 24 samples `PLANNED`, `request` NULL, `reservation_id` NULL | `benchmark_samples` | the claim transaction rolled back before its UPDATE |
| `benchmark_uploads` empty; no `t031_live_schema` coverage | — | staging/attestation never reached |
| `episodes`: `episode_number=2, identity_lock_id=NULL` | episode b1e8e37b… | the IMP-01 precondition |
| driver log lines 7-9 (`screen-driver.log`) | 01:23:05 start → 01:30:54 `rc=2` masked | the only CLI output; no traceback existed anywhere |

Offline reproduction (before any fix): constructing `RenderRequest(episode_number=2,
identity_lock_id=None, …)` raises `ValidationError` (isinstance of `ValueError`) with
exactly `IMP-01: later-episode render requires the episode-one identity lock`. Every
other `_rules` clause passes with the paid values (attempt 1, duration ≈ 5,200 ms ≤ 15 s,
manifest id+hash paired), and the remaining window (policy re-validate → controls →
constructor) raises no other OSError/ValueError — so IMP-01 is the sole candidate that
matches every DB fact.

## Fixes

### P1 — render-eligible episode seed (`tools/t031_prepare_run.py`)

- `register` now seeds `seed_episode(tx, season, number=1)` (the spec's "dedicated T031
  benchmark episode" — a FIRST episode; IMP-01 does not apply, and no synthetic identity
  lock is invented through the approval machinery: `identity_locks`/`approval_events`
  are append-only production flow, empty on the paid DB) — `tools/t031_prepare_run.py:601`.
- The replay drift gate freezes the episode row shape: `episode_number=1` and
  `identity_lock_id IS NULL` (`tools/t031_prepare_run.py:503`). The paid DB's pre-fix
  shape (number 2) is refused by name with the one-line operator remedy (`UPDATE
  episodes SET episode_number=1, identity_lock_id=NULL WHERE
  id='<BENCHMARK_EPISODE_ID>'`), also documented in the tool's module help.

### P2 — the masked branch names the failure (`src/microdrama/pipeline/benchmark.py`)

- stderr keeps the user-facing refusal and appends only the exception's class name and
  module (`benchmark.py:407`): `benchmark refused: invalid or unavailable local input
  (ValidationError in pydantic_core._pydantic_core)`.
- The full traceback is written, redacted, to
  `$MICRODRAMA_OBJECT_STORE_ROOT/../t031-debug/<utc>-<command>.log`, mode 0600 (dir
  0700), best effort: an unset root or unwritable path changes neither the exit code
  nor the message (`_write_debug_traceback`, `benchmark.py:163`).
- `_redact_debug_text` (`benchmark.py:155`) strips DSNs (`postgres(ql)?://…`), bearer
  tokens and Authorization headers (whole header value — schemes like `Basic` carry
  spaces), and `credref:` locators plus the `.secrets/` store paths they resolve to.
  Rendered traceback source lines are the operator's own code and are kept (the
  redactor's contract is the named secret shapes — NEEDS RULING 2).

### P3 — the R5d budget seed split (`tools/t031_prepare_run.py`)

- New constants `SEED_GPU_GENERATION_MICRO_USD = 6_000_000`,
  `SEED_CPU_STORAGE_TRANSFER_MICRO_USD = 2_000_000`,
  `SEED_RECOVERY_HEADROOM_MICRO_USD = 1_000_000` (`t031_prepare_run.py:79-81`; total
  9,000,000 unchanged): storage ≥ the frozen authorization's
  `max_storage_exposure_micro_usd` ($2.00), recovery ≥ the 500,000 shutdown reserve
  plus headroom, GPU the compute remainder — the same shape the operator applied live
  via `BudgetService.transfer` on 23 Nov (the live account now holds exactly 6M/2M/1M,
  verified read-only).
- The replay gate freezes the split (`t031_prepare_run.py:528`); an old-seed account
  (all 9,000,000 in GPU_GENERATION) is refused with the exact transfer remedy in the
  refusal and the tool help. The live post-transfer account passes the gate unchanged.

## Tests

New: 4 in `tests/unit/pipeline/test_t031_r5d_prepare_run.py`, 11 in
`tests/unit/pipeline/test_t031_fix4_cli_mask.py`.

Red proof (captured against the temporarily-reverted seed, before restoring the fix):

- `test_fix4_register_seeds_a_render_eligible_episode` failed `assert 2 == 1`
  (then, with the row fixed, the exact paid-run `RenderRequest` call constructs).
- `test_fix4_register_seed_admits_a_screen_acquisition` failed with
  `BudgetExhausted: recovery headroom cannot cover the spill without breaching the
  shutdown reserve` — the exact typed refusal the paid run printed at 01:20Z.
- `test_fix4_old_seed_account_is_named_drift_with_the_transfer_remedy` failed (no
  refusal existed).

Green after the fix (counts):

- whole r5d file: 20 passed;
- fix4 CLI mask file: 11 passed;
- full t031+benchmark targeted set (`-k "t031 or benchmark"`): **268 passed**;
- `make check` lanes with the final diff: contracts-check + lint `All checks
  passed!`, unit **3158 passed**, contract **462 passed**, integration **279
  passed** (see AT-4);
- `make pilot`: exit 0 (mock report, no real money).

## Acceptance tests

- **AT-1** ✅ `test_fix4_register_seeds_a_render_eligible_episode` names
  `_SealedNativeInputs.request` → `RenderRequest(...)` in its docstring and asserts on
  the seeded row's own `episode_number`/`identity_lock_id`; the DB-evidence table above
  matches the call (manifest write → release_started 0.17 s gap; claim rolled back).
- **AT-2** ✅ `test_masked_branch_names_class_and_module_and_writes_redacted_log`
  (class/module on stderr, one `<utc>-status.log`, mode 0600, all four redaction
  shapes, no secret on stderr or in the log) + the real-pydantic-ValidationError
  variant + best-effort and no-root cases (11 tests).
- **AT-3** ✅ `test_fix4_register_seed_admits_a_screen_acquisition` (fresh
  register+author+prepare+seal, then the admission COMPUTE+STORAGE pair at the live
  quote shape — green now, `BudgetExhausted` before) and
  `test_fix4_old_seed_account_is_named_drift_with_the_transfer_remedy`
  (old seed refuses on drift, rows untouched).
- **AT-4** ✅ with one recorded caveat. The single-invocation solo `make check`
  (1h50m, host load average 30 from other sessions' suites, lane under CPUQuota 45%)
  passed contracts-check, lint, unit (3158) and contract (462); its integration lane
  failed ONE test — `test_repair_media_chain.py::test_caption_defect_
  rebuilds_outputs_then_resolves_and_reopens` — with pytest-timeout >300 s. That test
  has no coupling to this diff (media repair chain vs benchmark CLI/tool), **passes
  alone** (134.6 s), and the lane re-run solo then passed **279/279** (38.5 min). The
  two earlier duplicate check units (a harness-killed client whose systemd unit
  survived; `systemctl stop` is hard-blocked in this session) each lost exactly one
  test to the other's contention — both explained by interference, both green on solo
  re-runs. Card candidate: the 300 s per-test timeout is too tight for the heavy
  media tests under CPUQuota on a loaded host.

## Re-run plan

A fresh experiment (new id) with the fix, on the same paid DB/episode/account rows.

**One-time operator remedy on the paid DB** (the only paid-DB write; the register
replay gate refuses until it is applied — the refusal prints the same line):

```sql
UPDATE episodes SET episode_number=1 WHERE id='b1e8e37b-f916-58b1-9429-968674df010d';
-- identity_lock_id is already NULL; the row keeps its id (deterministic
-- BENCHMARK_EPISODE_ID), so the terminal FAILED experiment 24ff8cbc… stays intact.
```

No budget remedy is needed: the orchestrator's 23 Nov live transfer already moved the
account to exactly the new seed (GPU 6,000,000 / CPU_STORAGE_TRANSFER 2,000,000 /
RECOVERY_HEADROOM 1,000,000 — verified read-only), so `register` replay passes the new
split gate.

**Prep steps, in runbook order (§7):**

1. Clear the dead acquisition's finality first (canonical blockers gate the next
   admission): R5f per-pod procedure for pod `64gt4hb1sdjnoz` — billing ingest, the
   operator's console invoice capture + `tools/t031_billing_verify.py`, then
   `benchmark sweep` on the OLD experiment id.
2. `t031_prepare_run.py register` — replays (`register: replayed`), now passing the
   episode and split gates.
3. `t031_prepare_run.py author --experiment-id <NEW-UUID> …` — re-derives plan.json /
   seal.json / authorization.draft.json bound to the new experiment id (episode id
   unchanged). The old experiment's documents stay on disk untouched.
4. `benchmark prepare --plan` / `benchmark seal --manifest` with the NEW documents.
5. Operator captures a fresh A40-secure quote (≤ 2 h window) → `t031_prepare_run.py
   quote` → sign the authorization per the runbook → `t031_prepare_run.py verify` PASS.
6. `benchmark execute --phase screen` with the new experiment id.

**Not redone:** migrations (0026 applied), assets/rights/preset/credential rows
(frozen, replay-checked), the episode/account remedy above (once).

**If anything raises OSError/ValueError again:** stderr now names the exception class
and module, and the full redacted traceback is in
`/var/lib/microdrama/t031-debug/<utc>-<command>.log` (0600) — attach both to the next
fix brief instead of the bare masked line.

## NEEDS RULING

1. **The episode renumber UPDATE** is a paid-DB write outside any tool (named in the
   drift refusal and the tool help). Default: apply it (one row, id-stable, the old
   experiment is terminal). The alternative — keeping episode 2 and seeding a real
   identity lock through the approval/release flow — was not built: `identity_locks`
   is append-only production machinery (approval event + release package hash +
   reference versions) and inventing a synthetic lock is a heavier, riskier change
   than the fixture renumber. Ruling wanted only if the operator objects to the UPDATE.
2. **Known boundary of the debug log (P2):** the 0600 log keeps the full traceback,
   whose rendered source lines and pydantic `input_value=` echoes can contain operator
   code and non-secret input values. Only the named secret shapes (DSN, bearer/
   Authorization, credref locator, `.secrets/` paths) are redacted — that is the
   brief's redaction contract, stated here so it is a ruling, not a surprise.

**Candidate cards (not built, outside this fix's scope):** (a) admission/preflight
could check episode render-eligibility (IMP-01) BEFORE the pod create — this run paid
one boot (~7.7 min A40 ≈ 75,600 µUSD) for an episode that could never dispatch; (b)
the 300 s per-test pytest-timeout is too tight for heavy media tests under CPUQuota on
a loaded host (this fix4's only red, twice).

## Resume here

- DONE: both commits on `feat/t031-fix4` (`0fdb1a1` tool P1+P3, `8cf12d2` CLI P2),
  tree clean; every acceptance test green; the integration lane re-run solo green
  (279/279). Nothing left in the worktree.
- Next for the operator: NEEDS RULING 1 (apply the one-line episode renumber, or
  object), then the Re-run plan above (start at the R5f finality step for the dead
  pod). File cards (a) and (b) in Mission Control.

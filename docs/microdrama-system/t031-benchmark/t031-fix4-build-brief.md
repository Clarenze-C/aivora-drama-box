# Build brief: T031 fix4: the screen run's masked "invalid or unavailable local input" + the R5d budget seed

Written by the Opus orchestrator on 23 Nov 2026. Runner: ai-chain `dramabox-t031-fix4`. Builder: GLM-5.3. Size M. This is a
money path, so it gets one Codex review.

## What happened (the first paid T031 screen run, 23 Nov)

- Experiment `24ff8cbc-02a4-4562-838e-772c3890614a`, acquisition `112a5ec5-1996-5913-8a25-6e3a978cd2b1`, lease
  `b50003cb-fa50-425b-882d-2b976c94b375`. `benchmark execute --phase screen` started 01:23:05Z.
- The pod booted: coverage `t031_acquisitions.<acq>`: `provision_ms 186000`, `cold_start_ms 458053`.
- At 01:30:54Z the CLI printed `benchmark refused: invalid or unavailable local input` (exit 2). That is the masked
  `except (OSError, ValueError)` branch at `src/microdrama/pipeline/benchmark.py:337-340`. Note that a pydantic
  `ValidationError` is a `ValueError`.
- Experiment state `FAILED`, `cleanup_state VERIFIED`, acquisition `CLEANUP_PENDING`. No sample submitted, no
  `t031_live_schema` recorded, no incident row. The pod is gone (RunPod lists no pods).
- Earlier, the first `execute` (01:20Z) was refused at admission with `BUDGET_EXHAUSTED`. Cause:
  `tools/t031_prepare_run.py register` (about `:530-545`) seeds the benchmark account like the canary, with all 9,000,000 in
  `GPU_GENERATION` and 0 in `CPU_STORAGE_TRANSFER`/`RECOVERY_HEADROOM`. Benchmark admission also reserves storage, which
  spills into recovery (`budget/ledger.py:425-432`). The orchestrator fixed the live account through
  `BudgetService.transfer`: GPU → storage 2,000,000, GPU → recovery 1,000,000.

## Do

1. **Root cause (P1).** Find which `OSError`/`ValueError` ended the run, using:
   - **read-only** queries on the paid DB (DSN in `/root/AIVORA/drama-box/microdrama/out/canary-db.json`; read it in Python,
     never print it): `benchmark_*`, leases, provider operations, events, coverage for the ids above;
   - code reading along the execute path after the pod reached ready: `experiment_world.py` `wait_ready` → the live schema
     check (RR-T8) → staging/uploads (RR-T15) → submission, plus the local inputs it reads (object store root
     `/var/lib/microdrama/t031-objects`, `/root/.secrets/drama-box/t031-run/*.json`, the sealed plan/seal).

   Look for where a live response, a local file or a stored row can raise `OSError`/`ValueError`. Reproduce it in an
   offline test that fails (red) **before** you fix it. If the cause can't be pinned offline, say so under NEEDS RULING, and
   do step 3 anyway, so the next run names it.
2. **Fix (P1)**, tests first, in the smallest change. Behaviour outside the defect stays the same.
3. **Diagnosability (P2).** In the masked branch, keep the user-facing message, but append the exception's class name and
   module, which are not values (e.g. `(ValidationError in microdrama.rendering.x)`). Also write the full traceback to
   `$MICRODRAMA_OBJECT_STORE_ROOT/../t031-debug/<utc>-<command>.log` (mode 0600). Before writing, redact anything matching a
   DSN, a bearer/token header or a `credref` locator path value. Add a test showing that a secret-looking value in an
   exception message never reaches stderr or the log unredacted.
4. **R5d budget seed (P3).** `register` must seed the benchmark account so that benchmark admission works: allocate from the
   §4 envelope of `T031-run-readiness-spec.md` into `GPU_GENERATION`, `CPU_STORAGE_TRANSFER` (≥ the authorization's
   `max_storage_exposure_micro_usd`) and `RECOVERY_HEADROOM` (≥ the shutdown reserve, plus room), summing to the same total.
   Test: a fresh `register` + `author` + `prepare` + `seal` + admission (offline fakes) admits a screen acquisition, which
   it did not before (red → green). Existing accounts with the old seed keep working through drift refusal. Document the
   transfer remedy in the tool's help text.

## Where and rules

- Worktree (cwd) `/root/AIVORA/drama-box/.scratch/t031-fix4`, branch `feat/t031-fix4`, created from `feat/microdrama-m0-m4`
  by the launcher. Record the base. One commit per package. Write `## Resume here` early and keep it current.
- **Money-path hard rules:** never run `benchmark execute/resume/reconcile/sweep/record-screening` against the paid DB, never
  write to the paid DB, never call RunPod or any paid API, never print credential values or the DSN. Tests use their own
  test Postgres, as the existing T031 tests do.
- Offline test env as in `docs/microdrama-system/v3-workflow/v3-integrate-build-brief.md` `## Rules`; `--basetemp
  /tmp/claude-0/t031-fix4-<lane>-basetemp`; no `rm`, no stash, no push.
- Targeted tests while working: the new tests plus `tests/unit/**/test_t031_*` and any test file for a module you change.
  At the end, once: `make check`.

## Acceptance tests

- **AT-1** P1's red→green test names the exact failing call, and the report cites the DB evidence that matches it.
- **AT-2** P2: the CLI's masked branch prints the exception class/module; the debug log exists with mode 0600; the
  redaction test passes.
- **AT-3** P3: the register → admission test passes; the old-seed path still refuses on drift.
- **AT-4** `make check` passes (last line `make check: all offline checks passed`); `make pilot` passes.

## Report

`/root/AIVORA/drama-box/docs/microdrama-system/t031-benchmark/t031-fix4-REPORT.md` (main checkout, not committed). The first
line must be exactly `T031 FIX4: DONE` or `T031 FIX4: NEEDS RULING`. Sections:
- root cause with evidence;
- the fix per package, with file:line;
- tests, with counts;
- AT-1…AT-4;
- **"Re-run plan"**: what the orchestrator must do to run a fresh experiment (new id) with the fix, and which prep steps
  must be redone;
- NEEDS RULING;
- `## Resume here`.

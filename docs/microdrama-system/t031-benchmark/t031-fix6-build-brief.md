# T031 fix6: wind-down paths for the two parked experiments, plus a guard on the CLI sweep (one scoped round, money path)

Orchestrator: Opus, 25 Nov 2026 ~06:50Z. The operator chose "Queue fix6 round" (25 Nov ~06:45Z).

- Worktree: `/root/AIVORA/drama-box/.scratch/t031-fix4`, branch `feat/t031-fix4`.
- Base: `44b6f4b` (fix5c). Check it with `git rev-parse HEAD` and record it as the base.

## Why (facts, 25 Nov)

**Run 3 (experiment `d78f5b77`)**
- The pod booted, and S01-R1 was submitted at 01:12:31Z.
- The orchestrator's drive loop then ran the operator CLI `benchmark sweep` while the phase was SCREEN_RUNNING. The sweep
  terminated the live pod at 01:13:04Z.
- State now:
  - experiment NEEDS_RECONCILIATION;
  - acquisition CLEANUP_PENDING, with termination verified;
  - S01-R1's provider operation still `SUBMITTED`.
- `unresolved_items` returns U3p "operation SUBMITTED in flight" and U2 "cleanup pending; terminal lease awaits
  acquisition finalization".
- `benchmark resolve --sample-id S01-R1` refuses with `CONFLICT: only an UNKNOWN operation can be operator-resolved`
  (`rendering/comfy_jobs.py:1192/1208`).
- So nothing can wind this experiment down, and its compute and storage holds stay ACTIVE forever.

**Experiment `cbbc3794` (23 Nov), pod `h876namm3nncv3`**
- The lease's `terminate_verified_at` is 15:59:49.867Z: pre-fix5c F5 data, the sweep start recorded as termination.
- RunPod's billing API reports two buckets: 15:00–16:00 for 8,918 µUSD and 16:00–17:00 for 37,849 µUSD of GPU.
- The ledger ingested only the 15:00 bucket, so the per-pod verification (46,767 µUSD from RunPod) can never match.
- The experiment stays PENDING_PROVIDER_FINALITY with its holds ACTIVE.

**Effect:** these two experiments hold the whole $4 CPU_STORAGE_TRANSFER pot (two ACTIVE $2 storage reservations). No
new experiment can be admitted.

## What to build: three items, the smallest diff each

Reuse the existing reconcile, resolve, sweep and billing code. No new design, no migration, no new CLI command unless an
item says so.

**F1: a SUBMITTED operation whose source is verified gone becomes operator-resolvable.**
- When a sample's operation is `SUBMITTED` and its acquisition's pod has a verified termination (the lease's
  `terminate_verified_at` is set, cleanup VERIFIED, so the source is gone), the existing resolution path must apply:
  - either `reconcile` moves that operation to `UNKNOWN`, with its audit;
  - or `resolve_sample` accepts it, as the `VERIFIED_SOURCE_GONE` case of its R7 matrix.
- Pick the smaller one and say which.
- **Test** (`microdrama/tests/unit/pipeline/test_t031_fix6_*.py`), from exactly the run-3 state above (SCREEN_RUNNING →
  sweep-terminated pod → NEEDS_RECONCILIATION, sample SUBMITTED):
  - `resolve --sample-id` with actor, reason and evidence sha succeeds;
  - the sample goes FAILED and the experiment FAILED (§7.4 fail-fast);
  - after the billing for that pod is ingested and verified, a CLI sweep brings the experiment to BILLED;
  - its compute and storage reservations are no longer ACTIVE: the holds are released or settled.
- **Negative test:** a SUBMITTED operation whose pod is still bound and live is still refused.

**F2: provider-billed hours after a too-early stored termination are ingested, not dropped.**
- For a terminated lease, billing ingestion takes every provider-reported bucket for that pod that starts before the
  provider stopped billing it, including buckets that start after the stored `terminate_verified_at`.
- Anchors: `budget/billing.py:987` (window end `COALESCE(compute_window_end_at, stop_verified_at,
  terminate_verified_at)`) and `:1146`.
- Record one audit or incident row per such pod, e.g. `PROVIDER_BILLED_AFTER_TERMINATION`, with both instants.
- Do not rewrite `terminate_verified_at`.
- No double counting when the same bucket is ingested again by the scoped pass or the full sweep.
- **Test:**
  - a lease terminated at hh:59:49.867 has provider buckets for hh and hh+1;
  - both are ingested and the incident is recorded;
  - `tools/t031_billing_verify.py` for the period hh..hh+2 with the summed amount verifies (MATCHED);
  - the experiment reaches BILLED and its holds are released;
  - re-ingesting adds nothing.

**F3: the operator CLI sweep never terminates a running phase's pod.**
- `benchmark sweep` from the CLI (the path where `sweep()` builds its own world, `world is None`) must not stop or
  terminate an `ACTIVE` acquisition when both hold:
  - the experiment is in a running phase (SCREEN_RUNNING or FULL_RUNNING);
  - the acquisition's coordinator lease is still live.
- It still runs the billing-only scoped janitor pass, and it reports that it skipped the acquisition and why.
- Flows that pass their own world are unchanged: resume's owed cleanup, reconcile's fenced recovery and `_finish_phase`.
- Only if it's small: an explicit audited override flag. If you add one, it must require an actor and a reason.
- **Test:** SCREEN_RUNNING, an ACTIVE acquisition and a live coordinator lease → CLI sweep → no stop or terminate call on
  the fake provider, and the pod stays bound. Existing sweep tests stay green.

## Out of scope

- fix5c's three open check findings (card #518).
- Any change to the drive scripts.
- Correcting the paid database: the orchestrator does the wind-down afterwards, with the CLI.

## Rules

- **Tests:** red first, then green. Each new test must FAIL on `44b6f4b`; record the red message in the report.
  - While working, run only the new test files, the fix5/fix5b/fix5c test files, and the janitor, billing, lease and
    benchmark-service unit tests they touch.
  - **Do NOT run `make check`.** The chain's verify step runs it after you.
  - basetemp: `/tmp/claude-0/t031-fix6-basetemp`, an absolute path.
- **No regressions:** every fix5, fix5b and fix5c test still passes.
- **Commit:** one commit, `fix(microdrama): t031 fix6 - wind-down paths for parked experiments + CLI sweep guard`.
- **Safety (unchanged):**
  - offline/mock only; never call RunPod or any paid API;
  - never run `benchmark execute|resume|reconcile|resolve|sweep|record-screening` against the paid DB, and never connect
    to or write the paid DB;
  - never print env, `.env` files, keys, tokens, DSNs or auth headers;
  - no `rm`, no stash, no push;
  - change only files under `microdrama/`.

## Report

Write `/root/AIVORA/drama-box/docs/microdrama-system/t031-benchmark/t031-fix6-REPORT.md` (main checkout, not committed).

- **First line:** `T031 FIX6: DONE` (or `T031 FIX6: NEEDS RULING` plus why).
- **Then:**
  - the base and head SHAs;
  - for each item: what changed (file:line), the red message and the green test name;
  - for F1, which of the two options you took;
  - for F2, the incident kind's name;
  - the exact CLI sequence the orchestrator should run to wind down `d78f5b77` and `cbbc3794` on the paid DB afterwards;
  - any open question.

Keep it under one page.

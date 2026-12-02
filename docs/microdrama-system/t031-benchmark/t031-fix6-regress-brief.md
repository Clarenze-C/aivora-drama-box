# T031 fix6: one regression that `make check` found (money path, smallest fix)

Orchestrator: Opus, 25 Nov 2026 ~18:05Z, under the operator's full autonomy.

- **Worktree:** `/root/AIVORA/drama-box/.scratch/t031-fix4`, branch `feat/t031-fix4`.
- **Base:** HEAD should be `9f45eec` (fix6). Check it with `git rev-parse HEAD` and record it.

## The red

The chain's verify ran `make check` on `9f45eec`. Result: `1 failed, 3206 passed`.

```
FAILED tests/unit/pipeline/test_t031_fix5_rehearse.py::test_fix5_rehearsal_passes_end_to_end_on_a_register_built_paid_db
rehearsal: FAILED at step 'billing-settle': RuntimeError in builtins
rehearsal: billing_state=PENDING_PROVIDER_FINALITY
```

- The steps before it passed: register, verify, providers, execute-screen, and screen-review (cleanup VERIFIED, three
  samples SUCCEEDED).
- The test passed on fix5c (`44b6f4b`), whose `make check` was green. Confirm both:
  - red on `9f45eec`;
  - green on a `git archive 44b6f4b` export, the same method as the fix6 report.
- The full log is
  `/root/AIVORA/drama-box/docs/microdrama-system/t031-benchmark/chains/t031-fix6/VERIFY-build.log`, lines 300–375.
  Never print DSNs.

**Why it matters.** This rehearsal is T031 run 4's pre-flight gate, run against a scratch copy of the paid DB. Run 4
cannot start while it fails.

## Where to look (diagnose; this is not a prescription)

The fix6 changes are the likely cause (`t031-fix6-REPORT.md`):
- F2 widened a terminated pod's billing request, from its creation to the last closed hour
  (`runpod_billing.py:151`, `janitor.py:1440`).
- F2 also stopped the lease from going BILLED while a provider-billed hour after termination is unverified
  (`billing.py:1196`, `:1268`).
- The verifier query now carries each bucket's own window (`billing.py:744`).
- Open question 1 changed a fix5 *unit* fake to serve the pod's single hourly bucket. The rehearsal uses its own
  `fake-in-memory-transport` for RunPod, which may still echo the asked window as one bucket.
- The rehearsal's billing step may verify a period that no longer matches the stored buckets.
- Its fake clock may not pass `next_ingest_at` / `next_finality_check_at`.

## Fix rules

- **Root-cause it.**
  - If production code is wrong, fix production code.
  - If the rehearsal's harness or fake encodes behaviour real RunPod doesn't have, fix the fake to behave like RunPod
    (per-pod hourly buckets) and say why. That includes a window echoed as one bucket, or a period that ignores the
    stored buckets.
- **Never weaken fix6:**
  - no path where a provider-billed hour after the stored termination is dropped;
  - no lease BILLED while such an hour is unverified;
  - no double count on re-ingest;
  - F1 and F3 unchanged;
  - no fix6 test assertion loosened.
- **Rehearsal end state stays strict.** It must still end with `billing_state` BILLED, its holds released, and the
  source DB unchanged. Do not relax the rehearsal's assertions to accept `PENDING_PROVIDER_FINALITY`.
- **Smallest diff. One commit:** `fix(microdrama): t031 fix6 - rehearsal billing-settle regression`.

## Tests

Run only these:
- the failing rehearsal test;
- the 11 fix6 tests (`test_t031_fix6_*.py`);
- every fix4, fix5, fix5b and fix5c test file;
- `tests/unit/budget` billing files;
- the rendering janitor and lease unit tests.

Rules:
- Run under `systemd-run -p CPUQuota=45%`, with basetemp `/tmp/claude-0/t031-fix6r-basetemp`.
- **Do NOT run `make check`:** the chain's verify runs it after you.
- Add a red-then-green test only if the root cause is in production code and no existing test pins it.

## Safety (unchanged)

- offline/mock only; never call RunPod or any paid API;
- never connect to or write the paid DB; never run `benchmark execute|resume|reconcile|resolve|sweep|record-screening`
  against it;
- never print env, `.env` files, keys, tokens, DSNs or auth headers;
- no `rm`, no stash, no push;
- change only files under `microdrama/`.

## Report

Write `/root/AIVORA/drama-box/docs/microdrama-system/t031-benchmark/t031-fix6-regress-REPORT.md` (main checkout, not
committed).

- **First line:** `T031 FIX6 REGRESSION: FIXED`, or `T031 FIX6 REGRESSION: NEEDS RULING` plus why.
- **Then, under half a page:**
  - the base and head SHAs;
  - the root cause (file:line), and whether it was production code or the harness;
  - the change (file:line);
  - red on `9f45eec`, green after, and the test lists with pass counts;
  - whether the wind-down sequence in `t031-fix6-REPORT.md` changes.

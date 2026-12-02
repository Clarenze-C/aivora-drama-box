# T031 fix5b: restore termination recovery in the scoped billing pass (ONE finding)

Orchestrator: Opus, 24 Nov 2026. The operator approved ONE extra fix round for this single finding ("One more fix round",
24 Nov 07:10Z). It is an exception to the round budget, on a money path. Fix exactly this finding. Nothing else.

- Worktree `/root/AIVORA/drama-box/.scratch/t031-fix4`, branch `feat/t031-fix4`.
- Base: `32beb3e`. Check with `git rev-parse HEAD` and record it as the base.

## The finding (Codex check of chain `dramabox-t031-fix5`, `chains/t031-fix5/CHECK.md`)

> [BLOCKING][prod] `microdrama/src/microdrama/rendering/janitor.py:213`: the scoped pass drops termination recovery for the
> experiment's own terminal leases. If a late RunPod pod is attached to a RELEASED lease and termination fails, subsequent
> `benchmark sweep` runs replay the recorded shutdown without retrying termination. Storage charges keep accruing and
> cleanup is unverified.

## Context: what the last fix round did (`32beb3e`, see `chains/t031-fix5/FIX1_FINAL.md`)

- `ingest_provider_billing` (`pipeline/experimental_world.py`) no longer runs the janitor's full `sweep()`.
- It resolves this experiment's own lease ids from `benchmark_acquisitions` and calls the new `Janitor.sweep_billing(lease_ids)`.
- `sweep_billing` runs only the billing-ingestion and terminal-settlement phases, with both SQL selections restricted to
  those lease ids (`AND l.id = ANY(%s)`).
- That closed the original finding: a sweep for one experiment must never touch another experiment's leases (for example,
  marking another experiment's stale lease RELEASING). It also dropped the termination-recovery phase, and that is this
  finding.

## Required

1. **Termination recovery in the scoped pass.** `Janitor.sweep_billing(lease_ids)` (or the scoped path it belongs to)
   also runs the janitor's termination-recovery logic, restricted to the same lease ids.
   - Reuse the existing full-sweep phase. Don't write a second implementation.
   - Recovery means: for a lease in a terminal or releasing state that has an attached provider pod whose termination is
     not confirmed, retry termination through the provider seam, and record the outcome the same way the full sweep does.
   - A later sweep must keep retrying until termination is confirmed. Cleanup must not be reported as verified before that.
2. **Order.** Recovery runs before billing ingestion and terminal settlement. A pod still running must never be settled
   as if it were cleaned up.
3. **Scope invariant.** Keep it intact: no SQL in the scoped pass may select or update a lease outside `lease_ids`, and
   no other experiment's lease may change state.
4. **No regressions** to the three fixes in `32beb3e`:
   - the scoped billing pass (`experimental_world.py` ~746);
   - the pre-pod `validate_api_graph` dry-run (~1538);
   - the pre-pod `input-bytes` step (~668).

## Tests (red first, then green; one commit for the package)

- New tests in `microdrama/tests/unit/pipeline/test_t031_fix5_billing_finality.py`, or a sibling file `test_t031_fix5b_*.py`:
  - (a) **Retry until confirmed.** A late pod is attached to this experiment's RELEASED lease. The first scoped sweep's
    termination fails (fake provider). The second scoped sweep retries termination, and cleanup is unverified until it
    succeeds. This test must FAIL on `32beb3e`; record the failure message in the report.
  - (b) **Scope invariant.** The same setup with a second experiment holding a stale lease and a late pod. The scoped
    sweep for experiment 1 leaves experiment 2's lease and pod untouched: no termination call, no state change.
  - (c) **Order.** Recovery runs before settlement in one pass. A lease whose pod is still running is not settled as clean.
- While working, run only the targeted tests: the fix5 test files, and the janitor and rendering unit tests that cover
  `sweep()` / `sweep_billing`. Find them with grep.
- **Do NOT run `make check`.** The chain runner's verify step runs the full suite after your build.
- basetemp: `/tmp/claude-0/t031-fix5b-basetemp`, an absolute path.

## Safety (unchanged from fix5)

- Offline/mock only. Never call RunPod or any paid API.
- Never run `benchmark execute|resume|reconcile|sweep|record-screening`, and never connect to or write the paid DB.
- Never print env, `.env` files, keys, tokens, DSNs or auth headers.
- No `rm`, no stash, no push. Commit with a WIP commit if you need to set work aside.
- Scope: change only files under `microdrama/`.

## Report

Write `/root/AIVORA/drama-box/docs/microdrama-system/t031-benchmark/t031-fix5b-REPORT.md` (main checkout, not committed).

- **First line:** `T031 FIX5B: DONE` (or `T031 FIX5B: NEEDS RULING` plus why).
- **Then:**
  - base and head SHAs;
  - what changed, with file:line;
  - the red failure messages and the green results of the targeted tests;
  - any open question.

Keep it under one page.

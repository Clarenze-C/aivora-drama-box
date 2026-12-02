T031 NONCE: DONE

Commit `810895d` on `feat/t031-fix4` (one commit, no push). Tests: 23 passed, 0 failed (`tests/unit/pipeline/test_t031_r5d_prepare_run.py`; 2 new tests were red first — `unrecognized arguments: --experiment-nonce`). Ruff check + format clean.

`experiment_nonce` consumers (grep of `src/` + `tools/`):
1. `BenchmarkPlan.experiment_nonce` — `src/microdrama/pipeline/benchmark_authorization.py:117`: `max_length=128`, default `""`, no pattern; part of `plan_sha256` (only `experiment_id` excluded).
2. `BenchmarkRepository.prepare` — `src/microdrama/rendering/benchmark_experiments.py:1004`: dedupe digest pops only `experiment_id` (so the nonce gates aliasing); the plan (nonce included) is stored as JSONB.
3. `seal.json` / `authorization.draft.json` — carry no nonce field; both bind `plan_sha256`, so a new nonce flows into them transitively (`seal` compares it to the stored row).
4. `verify` — `cmd_verify` → `benchmark preflight` recomputes `plan_sha256` from the stored plan; no direct nonce read. No other reader exists (only hits: two existing tests that already pin nonce→hash).

New behaviour: `--experiment-nonce` on `author` (default `"t031-benchmark-2026-11"`, byte-identical when omitted — proven by a byte-for-byte test); `>128` chars refused without echoing; docstring + help state the re-run rule.

Nothing needs a ruling. Next re-run: `author --experiment-id <NEW> --experiment-nonce t031-benchmark-2026-11-rerun ...`, then `prepare`/`seal`/`verify` as before.

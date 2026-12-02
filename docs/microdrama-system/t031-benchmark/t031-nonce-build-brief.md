# Build brief: T031 `author --experiment-nonce` (re-run after a terminal experiment)

Written by the Opus orchestrator on 23 Nov 2026. Builder: GLM-5.3-Flash (`build-flash`). Size S. Money path, offline only.

## Why

The paid screen run 1 (experiment `24ff8cbc…`) is terminal FAILED (root cause fixed by fix4, `be24056`). The re-run
needs a fresh experiment. `tools/t031_prepare_run.py author --experiment-id <NEW>` writes a plan that differs from the
old one only in `experiment_id`. `BenchmarkRepository.prepare` (`src/microdrama/rendering/benchmark_experiments.py:1004`)
hashes the plan **without** `experiment_id` and returns any existing experiment with the same
`(episode_id, plan_sha256)` as an alias. So `prepare` hands back the old FAILED experiment, and `seal` for the new id
says NOT_FOUND. The plan's `experiment_nonce` exists to tell runs apart, but `author` hardcodes it to
`"t031-benchmark-2026-11"` (`tools/t031_prepare_run.py:940`).

## Do

1. Add `--experiment-nonce` to the `author` subcommand. The default is exactly `"t031-benchmark-2026-11"`, so the
   output is byte-identical when the flag is omitted. Validate it against whatever constraints `BenchmarkPlan` puts on
   `experiment_nonce` (read the model). Thread it into the plan in place of the literal.
2. Read every consumer of `experiment_nonce` (grep `src/` and `tools/`): seeds, the seal, the authorization, the
   quote/verify path. Make sure a non-default nonce flows consistently through all three authored documents
   (`plan.json`, `seal.json`, `authorization.draft.json`) and through `verify`. List the consumers in your final message.
3. In the `author` help text and the module docstring, say: a re-run after a terminal experiment on the same episode
   needs a new `--experiment-nonce`, because `prepare` dedupes on `(episode, plan hash without experiment_id)`.
4. Tests, red before the fix where possible, in the existing T031 prepare-run test file
   (`tests/unit/pipeline/test_t031_r5d_prepare_run.py`, using its test Postgres fixtures):
   - with the default nonce, two `author` runs with different experiment ids alias in `prepare` (pins today's
     behaviour);
   - with a different nonce, `prepare` creates a second experiment, and `seal` with its own `seal.json` succeeds;
   - with the flag omitted, the output bytes equal those authored with the explicit default.

## Where and rules

- cwd `/root/AIVORA/drama-box/.scratch/t031-fix4` (branch `feat/t031-fix4`, HEAD `be24056`). One commit. No push, no
  stash, no `rm`.
- **Money path:** never touch the paid DB (`out/canary-db.json` DSN), never run `benchmark execute/resume/reconcile/
  sweep/record-screening`, never call RunPod or any paid API, never print credentials or the DSN. Tests use their own
  test Postgres, like the existing T031 tests.
- Offline env: `MICRODRAMA_EXECUTION_MODE=OFFLINE_MOCK MICRODRAMA_PAID_REQUESTS_ENABLED=false
  MICRODRAMA_CLOUD_RESOURCES_ENABLED=false MICRODRAMA_PUBLIC_ACTIONS_ENABLED=false PATH=/usr/sbin:$PATH`, from
  `microdrama/`, `PYTHONPATH=src .venv/bin/python -m pytest -p no:cacheprovider --basetemp
  /tmp/claude-0/t031-nonce-basetemp`.
- Run only the targeted tests: `tests/unit/pipeline/test_t031_r5d_prepare_run.py` plus any test file for a module you
  change. Then `.venv/bin/ruff check` and `.venv/bin/ruff format --check` on the changed files. No `make check`.

## Final message

First line exactly `T031 NONCE: DONE` or `T031 NONCE: NEEDS RULING`. Then the commit SHA, the test counts (passed or
failed), the `experiment_nonce` consumers, and anything that needs a ruling. Under 20 lines.

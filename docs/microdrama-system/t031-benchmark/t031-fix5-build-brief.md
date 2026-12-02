# Build brief: T031 fix5. T014 template mapping, pre-pod claim check, paid-path rehearsal, billing finality

Written by the Opus orchestrator on 23 Nov 2026. Runner: ai-chain `dramabox-t031-fix5`. Builder: GLM-5.3. Size L. This is
a money path, so it gets one Codex review.

## What happened

Both paid screen runs failed **after the pod was ready**, on data defects that the offline suites never reached. The
suites seed their own fixtures, not the rows `tools/t031_prepare_run.py register` writes.

- Run 1 (`24ff8cbc…`): IMP-01, because the episode was seeded as number 2. Fixed by fix4 (`be24056`); see
  `t031-fix4-REPORT.md`.
- Run 2 (`cbbc3794-c779-425c-99a1-4484fcb5edb9`, fix4 code at `810895d`): `execute` started 15:55:03Z. The pod booted
  (`gpu_ms 283600`), then the CLI printed `benchmark refused: NOT_FOUND: preset is not mapped to a workflow template
  (T014 registry)` (exit 2) at 15:59:50Z. That error is raised at `src/microdrama/rendering/comfy_jobs.py:508`. The
  preset is `pika-flex-ref2va-480p-candidate` (`tools/t031_prepare_run.py:79`). The experiment is FAILED with cleanup
  VERIFIED, acquisition `a3d91211-b1ec-5a3d-bc6b-db0f95fbc315` is CLEANUP_PENDING, and there are no incidents. RunPod
  lists no pods.
- Both FAILED experiments still hold 2,895,440 µUSD each (storage 2,000,000 + GPU 895,440) with billing
  `PENDING_PROVIDER_FINALITY`. For run 1's pod `64gt4hb1sdjnoz`, `benchmark sweep` ingested no billing: there is no
  `runpod_billing_buckets` row for it. RunPod's billing API shows the pod's 01:00–02:00Z bucket at $0.0765027 total. The
  orchestrator worked around the held budget with an audited `BudgetService.transfer` (GPU → CPU_STORAGE_TRANSFER,
  2,000,000).

## Do (one commit per package; write `## Resume here` early and keep it current)

1. **P1: the T014 mapping (root cause).** Find why the paid preset has no workflow template mapping:
   - registry contents and lookup key at `comfy_jobs.py:~480-510`;
   - what `register` writes, and what the canary had.

   Fix it in the smallest correct place, so that `register` (or the registry) maps the preset to the pinned Pika H3
   Flex workflow template that the seal and the schema capture
   (`docs/microdrama-system/t031-benchmark/schema-capture-20261116/`) describe. Write a red→green test that uses the
   rows `register` actually writes. Existing paid-DB rows must work through a register replay, or through a one-line
   remedy named in the drift refusal (as fix4 did).
2. **P2: pre-pod claim check.** In `benchmark execute`, **before** any acquisition or pod create, dry-run every
   local-only step that a screen sample's claim and dispatch perform after the pod is ready:
   - the `RenderRequest` construction (fix4's IMP-01 path);
   - the policy re-validation;
   - the controls/reference resolution;
   - the T014 workflow-template resolution and workflow build;
   - any other step that needs no pod.

   If any step raises, refuse with a typed error naming the step and the sample, and create nothing. Tests must show
   that the two observed defects (IMP-01 episode 2, an unmapped preset) are refused **before** `create_pod` is called,
   with zero provider calls.
3. **P3: the paid-path rehearsal (the gate the orchestrator runs before every paid execute).** Build
   `tools/t031_rehearse.py`:
   - copy the paid DB read-only into a fresh scratch database (`pg_dump`, then restore into a new DB on the test
     cluster), with dump files mode 0600 under `/root/.secrets/drama-box/t031-run/rehearsal/`;
   - on the copy, run `register` (replay), then `author` for a rehearsal experiment (new UUID and nonce), then
     `prepare`, `seal`, `quote`, `verify` and `execute --phase screen`;
   - drive the same `resume`/`reconcile`/`sweep` loop to `SCREEN_REVIEW` with cleanup VERIFIED, all on the **composed
     production path** with fake RunPod and fake Comfy providers (reuse the existing T031 composed-harness fakes).

   The provider fakes must be the only providers it can reach:
   - assert `OFFLINE_MOCK`/fake wiring;
   - no network to RunPod, Pika or Comfy;
   - never write to the paid DB.

   Exit 0 means the three screen samples reach SUBMITTED, then outputs, then SCREEN_REVIEW. On failure it prints the
   failing step, exception class/module and a redacted traceback (reuse fix4's redactor). Test: on a DB built by today's
   `register`, the rehearsal fails red before P1 and passes green after P1. Document the usage in the module help and
   in `PAID-RUN-SHEET.md` as a new step before step 11.
4. **P4: billing finality for a FAILED experiment's pod.** Find, with read-only paid-DB queries and code reading, why
   `sweep` ingested no `runpod_billing_buckets` row for `64gt4hb1sdjnoz`. Read `providers/runpod_billing.py:~94-130`,
   `runpod_billing_ingest_backoff`, and the benchmark acquisition → lease → pod-id link. Fix it so that, for a terminal
   experiment with verified cleanup:
   - the live `sweep` ingests the pod's provider billing buckets;
   - `tools/t031_billing_verify.py` then verifies the period (amount = the evidence total, half-up µUSD);
   - the experiment's holds settle to the billed amount and release the rest. Settlement goes through the existing
     ledger paths; no hand edits.

   Write offline tests with a fake billing API. If the root cause needs a live call to confirm, say so under NEEDS
   RULING and give the exact orchestrator commands. Never call RunPod.

## Where and rules

- Worktree (cwd) `/root/AIVORA/drama-box/.scratch/t031-fix4`, branch `feat/t031-fix4` (HEAD `810895d` = fix4 + the
  `--experiment-nonce` fix). Record the base. Its migrations end at `0026`, matching the paid DB. **Add no migration.**
  If one seems needed, stop with NEEDS RULING.
- **Money-path hard rules:**
  - never run `benchmark execute/resume/reconcile/sweep/record-screening` against the paid DB;
  - never write to the paid DB (DSN in `/root/AIVORA/drama-box/microdrama/out/canary-db.json`; read it in Python, never
    print it); read-only queries and `pg_dump` are allowed;
  - never call RunPod or any paid API;
  - never print credential values or the DSN.
- Offline env and safety rules as in fix4 (`t031-fix4-build-brief.md` `## Where and rules`); basetemp
  `/tmp/claude-0/t031-fix5-<lane>-basetemp`. No `rm`, no stash, no push.
- Targeted tests while working: the new tests plus `tests/unit/**/test_t031_*`, `tests/unit/pipeline/test_t031_*` and
  the test files of changed modules. At the end, once: `make check`. Also run the rehearsal itself once on a fresh
  pg_dump copy of the paid DB, and paste its last lines into the report.

## Acceptance tests

- **AT-1** P1: a red→green test on register-written rows; the report names the exact missing mapping and the fix,
  with file:line.
- **AT-2** P2: IMP-01 and an unmapped preset are both refused before `create_pod`, with zero provider calls.
- **AT-3** P3: the rehearsal on a copy of today's paid DB exits 0 at SCREEN_REVIEW, and on the pre-P1 code it fails at
  the T014 step. No network calls (test-enforced).
- **AT-4** P4: an offline test where a FAILED experiment's pod billing is ingested by sweep, verified, and its holds
  settle and release; the report gives the root cause of the missing ingest, with evidence.
- **AT-5** `make check` passes (last line `make check: all offline checks passed`); `make pilot` passes.

## Report

`/root/AIVORA/drama-box/docs/microdrama-system/t031-benchmark/t031-fix5-REPORT.md` (main checkout, not committed). The
first line must be exactly `T031 FIX5: DONE` or `T031 FIX5: NEEDS RULING`. Sections:
- root causes (P1, P4) with evidence;
- fixes per package, with file:line;
- tests, with counts;
- AT-1…AT-5;
- the rehearsal output on the paid-DB copy;
- **"Re-run plan"**: the exact commands, including the rehearsal, to finalize the two FAILED experiments' billing and
  to run a fresh experiment (new id and nonce);
- NEEDS RULING;
- `## Resume here`.

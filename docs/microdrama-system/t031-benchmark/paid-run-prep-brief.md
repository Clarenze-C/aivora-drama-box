# T031 paid run: OFFLINE prep (runbook steps 2–7) + run sheet

Written by the Opus orchestrator on 23 Nov 2026. Builder: GLM-5.3 (headless). Size S.

**The operator has approved the paid T031 run (23 Nov).** This job does only the OFFLINE preparation; the orchestrator does
every paid step itself. Normative runbook: `docs/microdrama-system/T031-run-readiness-spec.md` §7 (steps 1–19), §3 R5d, §4.
Fact map: `t031-benchmark/paid-run-factmap.md`. Authorization rules: `T031-authorization-packet.md`.

## HARD RULES (money path)

- **NEVER run** `benchmark execute`, `resume`, `reconcile`, `sweep`, `record-screening`, or anything that creates, starts or
  stops a pod, or calls RunPod, Pika or any paid API. Never call the RunPod MCP. If a step seems to need one of these,
  stop and write NEEDS RULING.
- **NEVER sign** the authorization. You produce `authorization.draft.json` only after the orchestrator supplies a quote, so
  you **don't** run steps 8–10.
- Never print, cat, echo or copy credential values: `/root/.secrets/drama-box/*.key|*.token`, `~/.claude/.env`, env dumps,
  auth headers. Pass credentials only as `credref:` names or file paths.
- No `rm`, no `git` writes in the main checkout except the files named below, no stash, no push.
- Use paid-mode env (`MICRODRAMA_EXECUTION_MODE=PAID_BENCHMARK`, `…PAID_REQUESTS_ENABLED=true`,
  `…CLOUD_RESOURCES_ENABLED=true`) **only** if `benchmark prepare` / `benchmark seal` refuse without it; record which ones
  needed it. Keep `MICRODRAMA_PUBLIC_ACTIONS_ENABLED=false` always.

## Where

- cwd `/root/AIVORA/drama-box/microdrama` (main checkout, branch `feat/microdrama-m0-m4`, which holds T031 R5 `34185eb` + the
  reaper `66211ed`). Python: `PYTHONPATH=src .venv/bin/python`.
- Paid DB: the canary loopback cluster. `tools/canary_db.py status` says UP; the DSN is in `out/canary-db.json`. It still
  holds the 5 Nov canary's rows (run 14, BILLED). **Do not reset or rebuild it.** If the canary's rows block the
  benchmark's registration or admission, stop and write NEEDS RULING, naming the blocker.
- Image: `ghcr.io/clarenze-c/drama-pika-h3-flex@sha256:4438f721…` (full digest in
  `deployment/pika-h3-flex/BUILD_EVIDENCE.md`). Pinned schema capture: `t031-benchmark/schema-capture-20261116/`
  (`capture-record.json`, `node_schema_sha256 3fbd5a9a…`). Runbook step 4 is DONE by that capture. Use it; don't pull or run
  the image.
- Credrefs: `credref:runpod-drama-box-canary` → `/root/.secrets/drama-box/runpod-canary.key`; the Comfy gateway token →
  `/root/.secrets/drama-box/comfy-canary.token` (names per `T031-authorization-packet.md`).
- Inputs: `t031-benchmark/{shots.csv,trials.csv,references-r1-manifest.jsonl,references-r2-manifest.jsonl,voices-manifest.json}`.
- Output directory for every authored file: `/root/.secrets/drama-box/t031-run/` (create it, mode 0700). The authored
  documents bind credential paths, so they live outside the repo.

## Do (runbook §7)

1. Step 2: `tools/canary_db.py status` (and `up` only if it is down).
2. Step 3: `tools/t031_prepare_run.py register …` (read `--help` and the tool source for each argument).
3. Step 5: `t031_prepare_run.py author …` → `plan.json` + `seal.json`. A new `--experiment-id` (UUID4; record it). Choose
   `--eligible-until` and `--hard-stop-utc` so screen + Pass A + per-pod billing verification + full fit with margin: at
   least **2026-11-26T12:00Z**, within whatever maxima the code enforces. `--operator` and `--provider-account-ref` must
   match what the canary authorization (`/root/.secrets/drama-box/t031-canary-auth.json`) used; read the fields by name,
   never print secrets. `--change-ref T031-paid-benchmark-20261123`. Use the spec's `--boot-budget-ms` default.
4. Step 6: `benchmark prepare --plan plan.json`. Step 7: `benchmark seal --manifest seal.json`.
5. Dry-check the rest without spending: confirm that `t031_prepare_run.py quote --help` and `verify --help` accept what the
   run sheet will pass. Don't run `quote`/`verify`.

## Deliverable: the run sheet

`/root/AIVORA/drama-box/docs/microdrama-system/t031-benchmark/PAID-RUN-SHEET.md` (no secrets in it; paths only). First line
exactly `T031 PREP: DONE` or `T031 PREP: NEEDS RULING`. Contents:
- the experiment id, the DB DSN host:port (no password), every authored file path with its sha256, and the outcome of each
  step 2–7;
- **exact, copy-pasteable commands** for runbook steps 8–19 with every id and path filled in. That includes the env
  preamble, and the `quote --fields` JSON shape, with the field names and units the tool expects (µUSD per hour divisible by
  3600, `allowed_gpu_types`, etc.; see the gotchas in `T031-authorization-packet.md` / `T031-canary-closeout.md`), with
  placeholders only for the live quote values;
- what the operator must still do by hand (Pass A; the console billing evidence), and what file format each one needs;
- NEEDS RULING items, or "none".

**Final message:** the first line of the run sheet, the experiment id, and the run sheet path.

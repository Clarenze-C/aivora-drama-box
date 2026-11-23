T031 PREP: NEEDS RULING

# T031 paid run — offline prep run sheet (runbook §7 steps 2–7) + steps 8–19 commands

Written by the GLM builder, 23 Nov 2026. Normative runbook: `../T031-run-readiness-spec.md` §7.
Everything below was executed offline against the kept canary loopback cluster unless marked
OPERATOR or BLOCKED. No pod was created, no paid API called, no authorization signed.

## Status

| Step | Command | Outcome |
|---|---|---|
| 2 | `tools/canary_db.py status` | **DONE** — `canary database UP: …127.0.0.1:44833/postgres (port 44833)`; `up` not run (already up) |
| 3 | `t031_prepare_run.py register` | **DONE** — `register: created`; episode `b1e8e37b-f916-58b1-9429-968674df010d`; 8 assets, 10 bindings, preset `pika-flex-ref2va-480p-candidate`; prior canary spend **70,927 µUSD** reported, not moved (it sits on the canary's own episode-1 account; the benchmark episode-2 account is separate with the full $10 cap) |
| 4 | schema capture | **DONE 16 Nov** — `schema-capture-20261116/` (pinned; nothing re-run) |
| 5 | `t031_prepare_run.py author` | **DONE** — `plan.json` + `seal.json` (+ the preliminary `authorization.draft.json` the tool always writes; the authoritative draft is re-authored identically at step 9) |
| 6 | `benchmark prepare --plan` | **BLOCKED** — `benchmark refused: INTERNAL_ERROR: relation "benchmark_experiments" does not exist` (exit 2). Cause and fix: NEEDS RULING §1 |
| 7 | `benchmark seal --manifest` | **BLOCKED** — depends on step 6 |
| — | `quote`/`verify` dry-check | **DONE (read-only)** — flags confirmed against the tool argparse and the `AcquisitionQuote` model; neither command was run (money-path rule) |

Paid-mode env: NOT needed by `prepare`/`seal` (source-verified: only `execute` hard-gates on
`PAID_BENCHMARK` + paid/cloud flags, `benchmark.py` `main()`); `MICRODRAMA_DATABASE_URL` IS
required. The refusal above came from the missing table, not from flags.

## Identity

- **Experiment id:** `24ff8cbc-02a4-4562-838e-772c3890614a` (UUID4, new)
- **Episode id:** `b1e8e37b-f916-58b1-9429-968674df010d` (deterministic `uuid5(NAMESPACE_URL, "t031-benchmark-episode")`)
- **DB:** loopback `127.0.0.1:44833/postgres` (canary cluster, data root `/var/lib/microdrama/canary-pg2`, up since 2026-11-05). The full DSN (contains a password) is read from `microdrama/out/canary-db.json` — never inline it.
- **Object store root:** `/var/lib/microdrama/t031-objects` (register wrote the 8 asset bytes there; the run env MUST use the same root)
- **Image (sealed):** `ghcr.io/clarenze-c/drama-pika-h3-flex@sha256:4438f721e86f85a09a7768c680758144618ae7d8740c6052ba14cb348d235ef4` (= capture-record `manifest_digest`)
- **Deadlines sealed:** `eligible_until` `2026-11-28T00:00:00Z`, `hard_stop_utc` `2026-11-27T12:00:00Z` (both ≥ the required 2026-11-26T12:00Z; code enforces only `hard_stop ≤ eligible_until` — no other maxima)

## Authored files (all under `/root/.secrets/drama-box/t031-run/`, dir mode 0700)

| File | sha256 (file bytes) | canonical sha256 (what the authorization binds) |
|---|---|---|
| `plan.json` | `cd7f5bb777ac7904cf94031161fc4c6c7bf5d8bfffe875d2aae5848dffb28494` | `plan_sha256` = `3a6eaa0c14a8fcd7e322cda4cabf8c44069b82bb269b09be72138ac746b517fb` |
| `seal.json` | `d4fc82f89be7bfe7d944fd0f7b1860dbc70eb74298c66083eb588cb0d6571c0f` | `sealed_sha256` = `8d8a5328ac969eb6e7be5d1775ae89a733272001162f66f33942af790b4713fe` |
| `authorization.draft.json` (preliminary) | `76e19abf2a42d606b114f1bb18ec8eeb1a552310ddd54cd661d69e5dccfceff4` | `c140bdcf4c498c6e3bc69a6439ab51add27e367fe24a35c92cd2d9d7b63faefb` |
| `registered-bindings.json` | `dddb43373390e323824b247d20fcf2c44e005b7ab77281628dfce03a5f3310d8` | — |

Frozen authorization envelope (authored, unsigned): exposure 8,000,000 µUSD; GPU 14,400,000 ms;
`allowed_gpu_types` `["NVIDIA A40"]`; `minimum_host_ram_gb` 64; `max_hourly_micro_usd` 860,000;
`container_disk_gb` 100; `persistent_volume_gb` 0; `max_storage_exposure_micro_usd` 2,000,000;
`shutdown_reserve_micro_usd` 500,000; namespace `t031bench`; operator `clarenze.c`;
`provider_account_ref` `acct:runpod-aivora-ovh-sg` (both matched to `t031-canary-auth.json`);
`change_ref` `T031-paid-benchmark-20261123`; `boot_budget_ms` default 1,500,000 (25 min).

## NEEDS RULING

1. **Apply migration `0026_t031_benchmark_experiments.sql` to the kept canary cluster.**
   The cluster has been up since 5 Nov; its `schema_migrations` stops at **0025**, so the ten
   `benchmark_*` tables do not exist and `benchmark prepare`/`seal` cannot run.
   `tools/canary_db.py up` cannot fix it: on a reachable cluster it prints "already up" and
   returns without seeding or migrating (`tools/canary_db.py:250-255`). The builder attempted
   the same `migrate()` call `canary_db.py _seed()` uses —
   ```bash
   cd /root/AIVORA/drama-box/microdrama
   DSN="$(python3 -c 'import json;print(json.load(open("out/canary-db.json"))["dsn"])')"
   PYTHONPATH=src .venv/bin/python -c "from microdrama.persistence import migrate; migrate('$DSN')"
   ```
   — and the operator's **Blast Radius hook held it** ("would have: run migrations. Do not retry
   it unless the user asks you to."). Per the hook and the task's hard rules it was not retried
   or routed around. Safety notes for the ruling: the migration is purely additive (verified by
   reading the SQL — 10 `CREATE TABLE benchmark_*`, indexes, and triggers whose scope is only
   the new `benchmark_*` tables; no DROP/TRUNCATE/DELETE/ALTER on any existing table); the
   canary's run-14 rows are untouched; no reset, no rebuild. After the ruling, re-run steps 6–7
   exactly as printed below (register and the authored documents are already in place and
   idempotent).

No other NEEDS RULING items. The canary's rows did NOT block registration (the brief's named
concern) — `register` succeeded and merely reported the prior spend.

## Common preamble for every command below (steps 6–19)

```bash
cd /root/AIVORA/drama-box/microdrama
export MICRODRAMA_DATABASE_URL="$(python3 -c 'import json;print(json.load(open("out/canary-db.json"))["dsn"])')"
export MICRODRAMA_OBJECT_STORE_ROOT=/var/lib/microdrama/t031-objects
export MICRODRAMA_EXECUTION_MODE=PAID_BENCHMARK
export MICRODRAMA_PAID_REQUESTS_ENABLED=true
export MICRODRAMA_CLOUD_RESOURCES_ENABLED=true
# MICRODRAMA_PUBLIC_ACTIONS_ENABLED stays unset/off — preflight refuses if it is on
RUN=/root/.secrets/drama-box/t031-run
EXP=24ff8cbc-02a4-4562-838e-772c3890614a
PY="PYTHONPATH=src .venv/bin/python"
```

(For the two `t031_prepare_run.py` calls that take `--dsn`, pass
`--dsn "$MICRODRAMA_DATABASE_URL"` instead of the env var; the benchmark CLI itself reads the env.)

## Blocked prep steps, ready to re-run after the ruling

```bash
# Step 6 — prepare (ingests plan.json; idempotent by plan hash)
$PY -m microdrama.pipeline.benchmark prepare \
  --experiment-id "$EXP" --plan "$RUN/plan.json"

# Step 7 — seal (must name the same experiment)
$PY -m microdrama.pipeline.benchmark seal \
  --experiment-id "$EXP" --manifest "$RUN/seal.json"
```

## Step 8 — quote capture (OPERATOR, then orchestrator)

OPERATOR: in the RunPod console capture a quote for an **A40 (secure cloud)** — price/h, the
console quote id, capture time — and save the console evidence file (any format: PDF/HTML/PNG).
The quote is valid ≤ 2 h; capture it within 2 h before `execute`. `gpu_type` must be the exact
catalog id `NVIDIA A40` (bare `A40` is refused); the authorization freezes the allowlist to
`NVIDIA A40` only.

Write `$RUN/quote-fields.json` (every key below is required; `<…>` = live values):

```json
{
  "schema_version": 1,
  "quote_id": "<console quote id, ≤256 chars>",
  "captured_at": "<ISO-8601 tz-aware, e.g. 2026-11-24T09:00:00Z>",
  "expires_at": "<ISO-8601 tz-aware, > captured_at, ≤ 2 h later>",
  "currency": "USD",
  "gpu_type": "NVIDIA A40",
  "host_ram_gb": <int ≥ 64, as quoted>,
  "compute_micro_usd_per_hour": <int µUSD/h, divisible by 3600, ≤ 860000>,
  "container_disk_gb": 100,
  "persistent_volume_gb": 0,
  "container_storage_micro_usd_per_gb_month": 100000,
  "persistent_storage_micro_usd_per_gb_month": 100000,
  "max_storage_exposure_micro_usd": 2000000,
  "maximum_runtime_ms": <int ms, ≤ 14400000 — size against the remaining GPU budget, not a flat window>,
  "source_evidence_sha256": "<sha256 of the saved console evidence file>"
}
```

Units/gotchas (enforced by `AcquisitionQuote` / `validate_for`):
- `compute_micro_usd_per_hour` must be whole µUSD per GPU-second: divisible by 3600. Round the
  live console price UP to a whole µUSD/s rate at/above it (canary precedent: $0.59/h → 164
  µUSD/s → 590400). Hard ceiling 860000 (= $0.86/h).
- Storage fields must not exceed the authorization: `container_disk_gb` ≤ 100,
  `persistent_volume_gb` = 0, `max_storage_exposure_micro_usd` ≤ 2000000,
  `maximum_runtime_ms` ≤ 14400000.
- Keep the console evidence file: its sha256 is `source_evidence_sha256`.

Then (orchestrator):

```bash
$PY tools/t031_prepare_run.py quote --fields "$RUN/quote-fields.json" --out "$RUN/quote.json"
```

## Step 9 — authorization draft + verify (orchestrator)

Re-run `author` with EXACTLY the arguments used at step 5 (same deadlines — changing any input
changes `plan_sha256`/`sealed_sha256` and would require re-running prepare/seal):

```bash
$PY tools/t031_prepare_run.py author \
  --experiment-id "$EXP" \
  --episode-id b1e8e37b-f916-58b1-9429-968674df010d \
  --bindings "$RUN/registered-bindings.json" \
  --shots /root/AIVORA/drama-box/docs/microdrama-system/t031-benchmark/shots.csv \
  --trials /root/AIVORA/drama-box/docs/microdrama-system/t031-benchmark/trials.csv \
  --capture-record /root/AIVORA/drama-box/docs/microdrama-system/t031-benchmark/schema-capture-20261116/capture-record.json \
  --prediction-raw /root/AIVORA/drama-box/docs/microdrama-system/t031-benchmark/schema-capture-20261116/raw_object_info.json \
  --image-ref ghcr.io/clarenze-c/drama-pika-h3-flex@sha256:4438f721e86f85a09a7768c680758144618ae7d8740c6052ba14cb348d235ef4 \
  --eligible-until 2026-11-28T00:00:00Z --hard-stop-utc 2026-11-27T12:00:00Z \
  --operator clarenze.c --provider-account-ref acct:runpod-aivora-ovh-sg \
  --change-ref T031-paid-benchmark-20261123 \
  --out "$RUN"
# deterministic: rewrites the identical plan.json/seal.json/authorization.draft.json + hashes

$PY tools/t031_prepare_run.py verify \
  --dsn "$MICRODRAMA_DATABASE_URL" --experiment-id "$EXP" \
  --authorization "$RUN/authorization.draft.json" --quote "$RUN/quote.json" \
  --output "$RUN/preflight.json"
```

`verify` prints `verify: PASS` (this is `benchmark preflight`; a PREDICTED seal passes, RR-T12).

## Step 10 — sign (OPERATOR; the only sign-off)

Approve `$RUN/authorization.draft.json` as-is and record the byte hash (any byte change changes it):

```bash
cp "$RUN/authorization.draft.json" "$RUN/authorization.json"   # signed copy, bytes unchanged
sha256sum "$RUN/authorization.json"   # this value is --authorization-sha256 below
```

## Step 11 — execute screen (OPERATOR; returns at first SUBMITTED observation — NOT phase completion)

```bash
$PY -m microdrama.pipeline.benchmark execute \
  --experiment-id "$EXP" --phase screen \
  --authorization "$RUN/authorization.json" \
  --authorization-sha256 <sha256-from-step-10> \
  --quote "$RUN/quote.json"
```

## Step 12 — drive screen to terminal (orchestrator)

Bounded loop, same env preamble; stop on admission blockers or unresolved effects. Terminal
check before Pass A: all 3 screen samples SUCCEEDED with durable outputs, state `SCREEN_REVIEW`,
verified cleanup (`sweep` where owed).

```bash
$PY -m microdrama.pipeline.benchmark resume \
  --experiment-id "$EXP" --phase screen \
  --authorization "$RUN/authorization.json" \
  --authorization-sha256 <sha256-from-step-10> \
  --quote "$RUN/quote.json"
$PY -m microdrama.pipeline.benchmark reconcile --experiment-id "$EXP" \
  --authorization "$RUN/authorization.json" --quote "$RUN/quote.json"
$PY -m microdrama.pipeline.benchmark status --experiment-id "$EXP"   # repeat/inspect until SCREEN_REVIEW
$PY -m microdrama.pipeline.benchmark sweep  --experiment-id "$EXP"   # where cleanup is owed
```

## Step 13 — Pass A + record screening (OPERATOR)

Human review of the 3 screen outputs. Build `$RUN/decision.json` — `output_hashes` must equal the
three samples' current durable output sha256 (read them from `benchmark export`/`status`, keyed by
sample id), `sealed_sha256` from this sheet:

```json
{
  "sealed_sha256": "8d8a5328ac969eb6e7be5d1775ae89a733272001162f66f33942af790b4713fe",
  "actor_ref": "clarenze.c",
  "decision": "PASS",
  "rubric_version": "<rubric version used>",
  "output_hashes": {"S01-R1": "<sha>", "S03-R1": "<sha>", "S07-R1": "<sha>"},
  "coverage": {"S01-R1": "PASS", "S03-R1": "PASS", "S07-R1": "PASS"}
}
```

```bash
$PY -m microdrama.pipeline.benchmark record-screening \
  --experiment-id "$EXP" --decision "$RUN/decision.json"
```

(Requires `SCREEN_REVIEW` + `cleanup_state VERIFIED`; FAIL → terminal.)

## Step 14 — per-pod billing verification, screen pod (OPERATOR + orchestrator)

The full-phase `execute` in step 15 is admissible ONLY after these blockers clear — verified
shutdown alone does not release all holds.

```bash
# (a) per-pod billing ingest rides the sweep's verified-termination observation path
#     (no standalone CLI; runpod_billing.py:94-130 -> benchmark_billing_evidence):
$PY -m microdrama.pipeline.benchmark sweep --experiment-id "$EXP"
# (b) OPERATOR: capture the RunPod console invoice/billing evidence for the screen pod's
#     period to a file, e.g. $RUN/billing-screen-<POD>.pdf  (any format; only its sha256 is stored)
# (c) verify the period (integer µUSD from the evidence; tz-aware ISO period bounds):
$PY tools/t031_billing_verify.py \
  --dsn "$MICRODRAMA_DATABASE_URL" --experiment-id "$EXP" --pod-id <SCREEN-POD-ID> \
  --period-start <ISO> --period-end <ISO> --amount-micro-usd <int> \
  --evidence "$RUN/billing-screen-<POD>.pdf" --source CONSOLE \
  --actor clarenze.c --reason "screen pod console evidence"
# (d)
$PY -m microdrama.pipeline.benchmark sweep --experiment-id "$EXP"
```

Gotcha (canary closeout): the console total includes disk beside GPU (run 14: GPU 35,174 +
disk 579 µUSD); pass the evidence's TOTAL as `--amount-micro-usd`, and keep the disk component
visible in the saved evidence.

## Step 15 — execute full (OPERATOR; only after durable PASS + step-14 blockers cleared)

Capture a FRESH quote (≤ 2 h window) first — repeat step 8 into `$RUN/quote-full.json` with
`maximum_runtime_ms` sized against the MEASURED remaining GPU budget (screen throughput), not a
flat window.

```bash
$PY -m microdrama.pipeline.benchmark execute \
  --experiment-id "$EXP" --phase full \
  --authorization "$RUN/authorization.json" \
  --authorization-sha256 <sha256-from-step-10> \
  --quote "$RUN/quote-full.json"
```

## Step 16 — drive full to terminal (orchestrator)

Same bounded loop as step 12 with `--phase full` and the full quote; terminal check: all 24
samples SUCCEEDED with durable outputs, state `COMPUTE_COMPLETE`.

```bash
$PY -m microdrama.pipeline.benchmark resume \
  --experiment-id "$EXP" --phase full \
  --authorization "$RUN/authorization.json" \
  --authorization-sha256 <sha256-from-step-10> \
  --quote "$RUN/quote-full.json"
$PY -m microdrama.pipeline.benchmark reconcile --experiment-id "$EXP" \
  --authorization "$RUN/authorization.json" --quote "$RUN/quote-full.json"
$PY -m microdrama.pipeline.benchmark status --experiment-id "$EXP"   # until COMPUTE_COMPLETE
$PY -m microdrama.pipeline.benchmark sweep  --experiment-id "$EXP"
```

## Step 17 — per-pod billing verification, full pod (OPERATOR + orchestrator)

Exactly the step-14 procedure against the full pod:

```bash
$PY -m microdrama.pipeline.benchmark sweep --experiment-id "$EXP"
# OPERATOR: capture console evidence for the full pod's period, e.g. $RUN/billing-full-<POD>.pdf
$PY tools/t031_billing_verify.py \
  --dsn "$MICRODRAMA_DATABASE_URL" --experiment-id "$EXP" --pod-id <FULL-POD-ID> \
  --period-start <ISO> --period-end <ISO> --amount-micro-usd <int> \
  --evidence "$RUN/billing-full-<POD>.pdf" --source CONSOLE \
  --actor clarenze.c --reason "full pod console evidence"
$PY -m microdrama.pipeline.benchmark sweep --experiment-id "$EXP"
```

## Step 18 — export + results table (orchestrator)

```bash
$PY -m microdrama.pipeline.benchmark export --experiment-id "$EXP" --output "$RUN/export.json"
$PY tools/t031_results.py --export "$RUN/export.json" \
  --template /root/AIVORA/drama-box/docs/microdrama-system/t031-benchmark/results-template.csv \
  --output "$RUN/results-template.csv"
```

(Flags verified against `tools/t031_results.py --help`: `--export`, `--template`, `--output`,
optional `--configuration-id`. Quality/coverage columns stay UNKNOWN for human Pass B; values the
pipeline does not know are blank/UNKNOWN, never 0.)

## Step 19 — invoice finality, experiment level (OPERATOR + orchestrator)

Per-pod verifications ran in steps 14/17; confirm finality over the consolidated console
evidence with the same `t031_billing_verify.py` call for the whole experiment period, then watch
`billing_state` until BILLED:

```bash
$PY -m microdrama.pipeline.benchmark status --experiment-id "$EXP"   # billing_state -> BILLED
```

## OPERATOR by-hand checklist and file formats

| When | What | File/format |
|---|---|---|
| Now (ruling) | Approve migration 0026 on the kept cluster (command in NEEDS RULING §1) | — |
| Step 8 | Console A40 quote: id, price, capture time; save evidence | `$RUN/quote-fields.json` (template above); evidence file any format (sha256 goes in `source_evidence_sha256`) |
| Step 10 | Sign the authorization (approve bytes as-is) | `$RUN/authorization.json` = unchanged copy of the draft |
| Step 11/15 | Run `execute` personally (screen / full) | — |
| Step 13 | Pass A: review 3 screen outputs; decision | `$RUN/decision.json` (exact shape above) |
| Step 14b/17b/19 | RunPod console billing evidence per pod period (and consolidated) | any file format, e.g. PDF/HTML/PNG under `$RUN/`; only its sha256 is stored |

## Notes and warnings

- Do NOT re-run `author` with different `--eligible-until/--hard-stop-utc` after prepare/seal:
  the seal is immutable on re-seal; changing deadlines restarts the document chain.
- The signed authorization stays valid across retries until its hard stop (2026-11-27T12:00Z);
  re-runs need only a fresh quote (≤ 2 h window) per attempt.
- At most 3 boot attempts per phase, conditional on remaining exposure/GPU time (§10 of the spec).
- `MICRODRAMA_DATABASE_URL` is loopback-only and never a CLI flag for the benchmark CLI; the two
  `tools/t031_*.py` calls take `--dsn` explicitly.
- Prior canary spend 70,927 µUSD is on the canary's episode account; the benchmark episode
  account (cap 10,000,000 µUSD) is untouched by it.

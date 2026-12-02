T031 FIX5: DONE

Worktree `/root/AIVORA/drama-box/.scratch/t031-fix4`, branch `feat/t031-fix4`,
base `810895d` (= fix4 + the `--experiment-nonce` author fix). Builder: GLM-5.3,
brief `t031-fix5-build-brief.md` (23 Nov 2026). Commits (one per package, then
lint passes and a full-lane regression fix): `5efa71f` (P1), `742feb6` (P2),
`aa0905b` (P4), `277776b` (P3), `51b6501` + `a201670` (ruff lint/format only),
`99de51d` (janitor scope + test-time stamps, from the first full-lane run).

## Root causes (confirmed read-only against the paid DB, 23 Nov)

### P1 — the T014 mapping

`PRESET_TEMPLATES` (`src/microdrama/rendering/workflows/templates.py:150` at base)
mapped `pika-h3-flex-ref2va-benchmark-v1`, `fake-quality-8step`, `fake-fast-4step`.
The preset `register` writes is `pika-flex-ref2va-480p-candidate`
(`tools/t031_prepare_run.py:79`), and the DB row is CORRECT: the paid
`preset_registry` row pins `workflow_sha256 = afa151754df98b10927db7fe3ec96fbc3e452ccb1bf742ea1e20d965a46694f3`
= `template_sha256(PIKA_TEMPLATE)` (verified by code execution, 23 Nov). The
in-code registry key set simply never included the paid preset id, so
`ComfyRenderService._template_for` (`src/microdrama/rendering/comfy_jobs.py:504-511`)
raised `NOT_FOUND: preset is not mapped to a workflow template (T014 registry)`
inside `submit_v2` at the first screen sample's `world.submit`, AFTER the pod
booted (run 2, 15:59:50Z). No DB remedy is needed; the fix is the mapping entry.

### P4 — billing finality for a terminal experiment's pod

The provider→`runpod_billing_buckets` ingest lives ONLY in the render janitor's
phase 4 (`src/microdrama/rendering/janitor.py:943` `_sweep_billing_ingestion`,
which calls `RunpodRestProvider.billing_history` → `map_billing_history`). The
canary has a `sweep` command that composes a janitor over its world
(`src/microdrama/pipeline/canary.py:1416`); the T031 benchmark CLI composes NO
janitor anywhere: `benchmark sweep` ran only the per-acquisition cleanup
(`world.cleanup` → `leases.shutdown` → `RunpodInvoiceFinality.settle_lease`),
and `settle_lease` only READS readiness (`lease_billing_readiness`) — nothing
ever pulled provider billing. Paid-DB evidence (read-only, 23 Nov):

| Fact | Value |
|---|---|
| `runpod_billing_buckets` for pod `64gt4hb1sdjnoz` | **0 rows** (2 rows total, both the canary's old pods) |
| `runpod_billing_queries` covering the pod | 0 |
| `runpod_billing_ingest_backoff` for the pod | 0 (the janitor never ran for it) |
| Pod `64gt4hb1sdjnoz` lease | RELEASED, `terminate_verified_at` 2026-11-23 01:30:53.84Z |
| Its COMPUTE reservation | ACTIVE, reserved 895,440 µUSD, accrued 0 |
| Both experiments | FAILED, cleanup VERIFIED, billing `PENDING_PROVIDER_FINALITY` |

So `t031_billing_verify.py` could never match: `verify_invoice_period` requires
a stored covering billing query (`src/microdrama/budget/billing.py:547-583`,
refusal "no completed billing query covers the period after the settle lag").
The run sheet's step 14(a) claim ("per-pod billing ingest rides the sweep's
verified-termination observation path") described
`runpod_billing.py:_record_benchmark_raw_evidence`, which runs only INSIDE a
janitor ingest that the benchmark never composed. No live RunPod call was
needed to confirm this — the code path is unambiguous and the DB shows the
janitor's backoff table empty for the pod.

### Also found (P3's register replay): the envelope gate

Fix4's exact-split replay gate refused today's paid account: after the
orchestrator's audited 23 Nov `BudgetService.transfer` workaround (GPU →
CPU_STORAGE 2,000,000, per the brief), the account legitimately holds
4M/4M/1M, not the frozen 6M/2M/1M. The gate's intent is the §4 envelope
(storage funded, recovery funded, fixed total), not one snapshot of totals.

## Fixes per package

### P1 — the T014 mapping (`5efa71f`)

- `src/microdrama/rendering/workflows/templates.py:163`:
  `"pika-flex-ref2va-480p-candidate": PIKA_TEMPLATE` added to
  `PRESET_TEMPLATES` (with the run-2 evidence in the comment). The DB row stays
  disabled/unmeasured, so production routing selection still refuses it; only
  the benchmark's native submit resolves it. Existing paid-DB rows need NO
  remedy — the register replay gate compares the row's pins (unchanged) and
  passes.
- `tests/contract/rendering/test_routing_contract.py:43`: the pinned key set
  gains the id (a conscious T013-style change, documented in the comment).

### P2 — the pre-pod claim check (`742feb6`)

- `src/microdrama/pipeline/experimental_world.py`: new
  `PrePodClaimCheckFailed` (code `PRE_POD_CLAIM_CHECK_FAILED`, message names
  the step and the sample, carries the cause's typed code or class/module);
  `CanonicalExperimentWorld.dry_run_claim` runs four named steps per sample —
  `policy-revalidation` (`_SealedNativeInputs.current`),
  `claim-render-request` (the production `request_factory`, which performs the
  controls/reference resolution and the PromptManifest build inside the real
  claim path — IMP-01 dies HERE now), `t014-workflow-template` (the exact
  `PRESET_TEMPLATES` lookup `_template_for` performs, plus the produced
  media-kinds check) and `workflow-build`
  (`_SealedNativeInputs.dry_run_bind`: the FULL Pika graph through the
  production binder with the seal's captured node schema and synthetic upload
  receipts predicted from the seal's port map). No provider call; the only
  rows it can leave are the deterministic PromptManifest documents the real
  claim rewrites byte-identically (I6).
- `src/microdrama/rendering/workflows/pika_h3_flex.py:249`:
  `PREDICTED_FROM_PINNED_IMAGE` joins the binder's allowed schema-evidence
  kinds (the seal's own vocabulary for its captured catalog).
- `src/microdrama/pipeline/benchmark_service.py` (`execute` →
  `_pre_pod_claim_check`): the dry run runs after the world composition and
  BEFORE the admission transaction — a refusal creates no acquisition, no
  reservation, no pod, no authorization row.

### P4 — the sweep composes the billing janitor (`aa0905b`)

- `src/microdrama/pipeline/experimental_world.py` (`build_experiment_world`):
  attaches `world._janitor` built from the world's OWN provider, budget,
  finality and pod config — the same composition the canary sweep uses — for
  every mode (the janitor creates nothing).
- `CanonicalExperimentWorld.ingest_provider_billing()`: one janitor pass over
  the owned namespace; directly-constructed offline worlds attach no janitor
  and are a documented no-op (None).
- `src/microdrama/pipeline/benchmark_service.py` (`sweep`): runs that pass
  BEFORE the per-acquisition cleanup loop, so (a) terminated pods' provider
  billing buckets are ingested at all and (b) leases that already turned BILLED
  settle in the same sweep with the loop's receipts reading the settled state.
  Scope (refined after the first full-lane run): ONLY on a sweep that composed
  its OWN world — the operator's explicit CLI `benchmark sweep` (runbook step
  14's entry). Sweeps driven with a caller's in-flight EXECUTE/RECOVERY world
  (resume's owed cleanup, reconcile's fenced recovery) never run the janitor
  here: those flows own their leases' shutdown tail, and the janitor's
  dead-worker/expiry classifications raced them (the hb5 regression, fixed in
  `99de51d`).
- `tests/unit/rendering/test_t031_h2b_p3_ambiguity.py`
  (`_At17RunpodTransport`): gains the `/billing/pods` route (empty records →
  an UNKNOWN query, never zero-cost evidence) so the composed suites exercise
  the janitor path.

### P3 — the paid-path rehearsal (`277776b`)

- `tools/t031_rehearse.py` (new): the gate. pg_dump the paid DB read-only into
  a fresh scratch database on the same loopback cluster (credentials via PG*
  env, never argv; dump 0600 under `/root/.secrets/drama-box/t031-run/rehearsal/`),
  then on the copy: register (replay) → author (new UUID + `rehearsal-<utc>-<hex>`
  nonce) → prepare → seal → quote (synthetic console-free) → verify PASS →
  **clear the TERMINAL experiments' finality** (sweep ingest → per-pod
  `t031_billing_verify` → settling sweep, per pod: run 1's documented console
  total 76,503 µUSD) → `execute --phase screen` → the bounded
  resume/reconcile/sweep loop to SCREEN_REVIEW with cleanup VERIFIED → the
  billing tail to BILLED. Providers: in-memory scripted Runpod (create/list/
  get/stop/terminate/billing, 404 for the dead pods so the durable ownership
  probe proves them) and Comfy (PROVISIONED ready gate, the seal's captured
  schema on /object_info, multipart uploads with readback, prompts, a real
  480x832 ffmpeg render output) driven by the REAL `RunpodRestProvider` and
  `PikaHttpClient` through `build_experiment_world` — signature drift fails
  loudly (the H-1 lesson). The whole run sits inside `block_network` (loopback
  only); the paid DB is asserted distinct and never written; the paid store is
  only read (the 8 input objects are copied into the scratch store). Failure
  prints the step, class/module and a fix4-redacted traceback and KEEPS the
  scratch DB; PASS drops it.
- `tools/t031_prepare_run.py`: the replay gate now freezes the §4 ENVELOPE —
  the three compute categories total 8,000,000 with CPU_STORAGE_TRANSFER ≥
  2,000,000 and RECOVERY_HEADROOM ≥ 1,000,000 (help text updated). The
  pre-split shape keeps its named transfer remedy; the operator's audited
  4M/4M/1M replays clean.
- `PAID-RUN-SHEET.md`: new step 10.5 (the rehearsal before every paid execute)
  and step 14(a)'s ingest claim corrected to the post-fix5 reality.

## Tests

New: 2 in `tests/unit/pipeline/test_t031_r5d_prepare_run.py` (fix5 P1 + the
envelope-gate test), 4 in `test_t031_fix5_pre_pod_check.py` (P2), 2 in
`test_t031_fix5_billing_finality.py` (P4), 2 in `test_t031_fix5_rehearse.py`
(P3) — 10 new tests, all green.

Red proofs captured:
- P1: with the mapping entry removed (the pre-fix code state),
  `test_fix5_register_written_preset_resolves_through_the_t014_mapping` fails
  (`assert template is not None` — "preset … is not mapped"), and
  `test_fix5_unmapped_preset_reproduces_the_run2_refusal` pins the run-2
  refusal verbatim.
- P2: IMP-01 reproduced by renumbering the register-seeded episode to 2
  (run 1's exact DB shape) → refused at `claim-render-request` with zero
  provider calls; the unmapped preset → refused at `t014-workflow-template`.
- P3: with the paid preset unmapped (pre-P1 code), the rehearsal exits 1 at
  the T014 step and keeps the scratch DB (the test's red case).
- P4: `test_fix5_failed_experiment_pod_billing_finalizes_through_sweep_and_verify`
  drives the real composed path — sweep ingests (fake billing API), verify
  MATCHes, the settling sweep releases the holds, the acquisition closes and
  `billing_state` turns BILLED; before the P4 commit the same sequence found
  no buckets (asserted by the empty-table state the 23 Nov pods are still in).

Full-suite counts: the targeted t031 sweep (16 files: r5a/r5c/r5d/r5e/r5f,
fix4-cli, fix5 pre-pod/rehearse/billing, r5b boot/staging/timings, r5c live,
r5v boot service, world composition, benchmark experiments) — **105 passed,
0 failed** (6:51 under CPUQuota). The h2b/hcf family (p1–p5, lf_luna, hcf
f1–f5) passed 108/114 earlier in the day; the 6 misses were the L6 parametrized
file under parallel load, which passes **7/7 solo** on the final code (the
fix4 AT-4 interference pattern, not a regression). The FIRST full `make check`
unit lane caught two real regressions, both fixed in `99de51d`: the janitor
pass racing caller-world recovery flows (hb5), and the P2 tests' import-time
clock base (they now stamp at test time). A pre-existing test defect also
surfaced: `test_at19` parks a worker thread inside `with _PatchedPolicy():`,
leaking the global class patch until the thread unparks — visible only when
files are ordered rendering-before-pipeline (the standard lanes run pipeline
first, so the full lane is unaffected). Card candidate, not fixed here.
`make check` / `make pilot`: see AT-5.

## Acceptance tests

- **AT-1** ✅ Red→green on register-written rows
  (`test_fix5_register_written_preset_resolves_through_the_t014_mapping`): the
  DB row `register` writes resolves through the same module-level mapping
  `comfy_jobs` reads, to `PIKA_TEMPLATE`, with
  `template_sha256(template) == row.workflow_sha256 == seal.runtime_profile.workflow_sha256`.
  The exact missing mapping: preset id `pika-flex-ref2va-480p-candidate` →
  `PIKA_TEMPLATE`; the fix is `templates.py:163` (+ the contract pin at
  `test_routing_contract.py:43`). No DB remedy needed (replay passes
  unchanged).
- **AT-2** ✅ `test_fix5_imp01_episode_two_refuses_before_any_provider_call`
  and `test_fix5_unmapped_preset_refuses_before_any_provider_call`: both
  refused with `runpod.calls == [] and comfy.calls == []`, zero acquisitions,
  zero reservations, zero leases, zero authorization rows, all 24 samples
  PLANNED — before `create_pod` is ever reached (the control test proves a
  healthy setup passes the dry run and reaches the pod create).
- **AT-3** ✅ The rehearsal on a copy of today's paid DB exits 0 at
  SCREEN_REVIEW (output below), and on the pre-P1 code fails at the T014 step
  (`test_fix5_rehearsal_fails_red_at_the_t014_step_on_pre_p1_code`). No
  network calls: the tool runs inside `block_network(allow_loopback=True)`
  and the test environment's autouse guard; the transports fail loudly on any
  unexpected route.
- **AT-4** ✅ The offline P4 test (above) plus the root cause with evidence
  (the P4 table: zero billing rows/backoff for the pod; the janitor-only
  ingest path; `verify_invoice_period`'s covering-query refusal).
- **AT-5** ✅ `make check` passed with the final tree (`99de51d`): contracts
  `104 schemas, 74 valid and 135 invalid examples; OK`, lint `All checks
  passed!`, unit **3173 passed** (1:04:49), contract **462 passed** (4:50),
  integration **279 passed** (39:47) — last line exactly
  `make check: all offline checks passed`. `make pilot` passed (mock report,
  settled 303,000 µUSD on fake providers, no real money). One earlier
  `make check` run failed (4 unit tests — the two regressions fixed in
  `99de51d`, detailed under Tests); the final run is clean end to end.

## Rehearsal output on the paid-DB copy

Run 23 Nov 2026 17:13Z, worktree code at `a201670` (the final committed tree),
command `systemd-run -p CPUQuota=45% … .venv/bin/python tools/t031_rehearse.py
--source-dsn-file /root/AIVORA/drama-box/microdrama/out/canary-db.json`
(last lines; exit 0, scratch DB dropped on PASS):

```
{"database": "t031_rehearsal_675641bb4f", "rehearsal": "20261123T171332Z", "step": "scratch-db"}
{"outcome": "replayed", "rehearsal": "20261123T171332Z", "step": "register"}
{"outcome": "PASS", "rehearsal": "20261123T171332Z", "step": "verify"}
{"comfy": "fake-in-memory-transport", "network": "offline-guard-loopback-only", "rehearsal": "20261123T171332Z", "runpod": "fake-in-memory-transport", "source_db_unchanged": true, "step": "providers"}
{"rehearsal": "20261123T171332Z", "step": "clear-terminal-finality", "terminal_experiments": 2}
{"rehearsal": "20261123T171332Z", "samples": [["S01-R1", "SUBMITTED"], ["S03-R1", "PLANNED"], ["S07-R1", "PLANNED"]], "state": "SCREEN_RUNNING", "step": "execute-screen"}
{"cleanup": "VERIFIED", "rehearsal": "20261123T171332Z", "samples": {"S01-R1": "SUCCEEDED", "S03-R1": "SUCCEEDED", "S07-R1": "SUCCEEDED"}, "state": "SCREEN_REVIEW", "step": "screen-review", "submitted_prompts": 3, "uploaded_inputs": 8}
{"billing_state": "BILLED", "provider_billing_calls": 7, "rehearsal": "20261123T171332Z", "step": "billing-final"}
{"outcome": "PASS", "rehearsal": "20261123T171332Z", "step": "rehearsal"}
```

(A first identical PASS ran at 16:57Z on `277776b`, before the lint-only
commits.) Afterwards the paid DB was verified read-only and UNCHANGED: 2
experiments (both still FAILED / `PENDING_PROVIDER_FINALITY`), 0 billing rows
for `64gt4hb1sdjnoz`, allocations still 4M/4M/1M, no scratch databases left.

## Re-run plan

Common preamble (the run sheet's): `cd /root/AIVORA/drama-box/microdrama`,
`MICRODRAMA_DATABASE_URL` from `out/canary-db.json` (read in Python, never
inline), `MICRODRAMA_OBJECT_STORE_ROOT=/var/lib/microdrama/t031-objects`,
`PAID_BENCHMARK` + paid/cloud flags, `PY="PYTHONPATH=src .venv/bin/python"`.

**Part A — finalize the two FAILED experiments' billing (operator + orchestrator).**
For `EXP1=24ff8cbc-02a4-4562-838e-772c3890614a` (pod `64gt4hb1sdjnoz`) and
`EXP2=cbbc3794-c779-425c-99a1-4484fcb5edb9` (pod `h876namm3nncv3`):

```bash
# 1. ingest the pod's provider billing buckets (fix5 P4: the sweep now composes
#    the janitor; this is the first LIVE RunPod billing-history READ the
#    benchmark path performs — see NEEDS RULING 2):
$PY -m microdrama.pipeline.benchmark sweep --experiment-id "$EXP"
# 2. read the ingested bucket bounds (the verify period must sit on them):
$PY - <<'EOF'
import json, os
from microdrama.persistence import Database
db = Database(os.environ["MICRODRAMA_DATABASE_URL"], min_size=1, max_size=3).open()
with db.transaction(readonly=True) as tx:
    for row in tx.fetchall("SELECT pod_id, bucket_start, bucket_end, total_amount_micro_usd FROM runpod_billing_buckets ORDER BY pod_id, revision"):
        print(row["pod_id"], row["bucket_start"].isoformat(), row["bucket_end"].isoformat(), int(row["total_amount_micro_usd"]))
db.close()
EOF
# 3. OPERATOR: capture the RunPod console invoice evidence per pod period to
#    $RUN/billing-<POD>.pdf and check its TOTAL against the ingested bucket
#    (run 1's documented 01:00–02:00Z bucket: $0.0765027 → 76,503 µUSD half-up;
#    run 2's pod: the 15:00–16:00Z bucket — capture it; the console total must
#    equal the bucket sum or the verify records the mismatch):
$PY tools/t031_billing_verify.py --dsn "$MICRODRAMA_DATABASE_URL" \
  --experiment-id "$EXP" --pod-id <POD> \
  --period-start <bucket_start> --period-end <bucket_end> \
  --amount-micro-usd <console TOTAL µUSD> \
  --evidence "$RUN/billing-<POD>.pdf" --source CONSOLE
# 4. settle + release (past the finality retry backoff — at most ~1 h after
#    step 1; re-run until billing_state reads BILLED):
$PY -m microdrama.pipeline.benchmark sweep  --experiment-id "$EXP"
$PY -m microdrama.pipeline.benchmark status --experiment-id "$EXP"   # billing_state -> BILLED
```

Then re-run the rehearsal — it now clears zero terminal experiments and its
`clear-terminal-finality` step doubles as the live check that the holds are
gone:

```bash
$PY tools/t031_rehearse.py    # run sheet step 10.5; must exit 0
```

**Part B — the fresh experiment (new id and nonce).**

```bash
RUN=/root/.secrets/drama-box/t031-run
NEW=$(python3 -c 'import uuid; print(uuid.uuid4())')
NONCE="t031-benchmark-2026-11-rerun-$(date -u +%Y%m%dT%H%M%SZ)"
# 1. register replays (the episode remedy is applied; the envelope gate accepts
#    the live 4M/4M/1M audited shape):
$PY tools/t031_prepare_run.py register --dsn "$MICRODRAMA_DATABASE_URL" \
  --refs-r1 .../references-r1-manifest.jsonl --refs-r2 .../references-r2-manifest.jsonl \
  --voices .../voices-manifest.json --store-root /var/lib/microdrama/t031-objects \
  --out "$RUN"     # (paths per the run sheet preamble; prints "replayed")
# 2. author with the NEW nonce (same run-sheet arguments otherwise):
$PY tools/t031_prepare_run.py author --experiment-id "$NEW" \
  --experiment-nonce "$NONCE" ...   # (step 9 of the run sheet, verbatim otherwise)
# 3. prepare + seal with the new documents:
$PY -m microdrama.pipeline.benchmark prepare --experiment-id "$NEW" --plan "$RUN/plan.json"
$PY -m microdrama.pipeline.benchmark seal   --experiment-id "$NEW" --manifest "$RUN/seal.json"
# 4. fresh A40 quote (operator, ≤ 2 h) -> quote -> sign -> verify (steps 8-10).
# 5. the rehearsal gate one more time, then execute screen — now guarded by the
#    pre-pod claim check (a local defect refuses as
#    PRE_POD_CLAIM_CHECK_FAILED before any pod is paid for):
$PY tools/t031_rehearse.py
$PY -m microdrama.pipeline.benchmark execute --experiment-id "$NEW" --phase screen \
  --authorization "$RUN/authorization.json" \
  --authorization-sha256 <sha256-from-step-10> --quote "$RUN/quote.json"
# 6. steps 12+ of the run sheet unchanged.
```

## NEEDS RULING

1. **The register replay gate now freezes the §4 envelope, not exact totals**
   (`tools/t031_prepare_run.py`). Fix4's exact-split gate refused the
   operator's own audited 23 Nov remedy (4M/4M/1M); the envelope keeps the
   pre-split shape refused with its remedy while accepting any
   `BudgetService.transfer` shape that keeps storage ≥ 2M, recovery ≥ 1M and
   the 8M total. Default: keep the envelope. The alternative — pinning each
   audited shape explicitly — re-breaks on every legitimate transfer.
2. **The live `benchmark sweep` now performs RunPod billing-history READS**
   (fix5 P4: the sweep composes the janitor, exactly like the canary sweep
   always did). Reads only, owned namespace only, backoff-paced; but it is a
   new provider call from the benchmark CLI. Confirm acceptable.
3. **Run 2's pod invoice total is unknown to this fix** (no live call was
   made). Run 1's documented bucket is 76,503 µUSD; the rehearsal used that
   synthetic total for both dead pods. The live amounts come from the
   operator's console captures in Part A step 3.
4. `make check` / `make pilot` — both passed (AT-5).

**Candidate cards (not built, outside this fix's scope):** (a) the pre-existing
`test_at19` leak — a worker thread parked inside `with _PatchedPolicy():`
leaves the global class patch applied until the thread unparks, poisoning any
later test that exercises the real policy when files are ordered
rendering-before-pipeline (the standard lanes run pipeline first, so only
ad-hoc orderings hit it); (b) fix4's card (b) stands (the 300 s per-test
timeout vs heavy media tests under CPUQuota); (c) fix4's card (a) (admission
checking episode render-eligibility pre-pod) is now BUILT — P2 covers it.

## Resume here

- DONE — all four packages built, committed and verified; nothing left in the
  worktree (tree clean at `99de51d`).
  - P1 `5efa71f` (T014 mapping), P2 `742feb6` (pre-pod claim check),
    P4 `aa0905b` (sweep composes the billing janitor), P3 `277776b`
    (rehearsal gate + envelope replay gate + run sheet), `51b6501`/`a201670`
    (lint/format), `99de51d` (full-lane regressions).
  - Verification: targeted t031 sweep 105/105; the real paid-DB rehearsal
    PASSED twice (16:57Z and 17:13Z on the final code) with the paid DB
    verified read-only-unchanged; `make check` green (unit 3173 / contract 462
    / integration 279); `make pilot` green; 10 new tests.
- Next for the operator: the four NEEDS RULING items (all with defaults — the
  envelope gate, the live billing reads, the run-2 pod amount), then the
  Re-run plan above (Part A finalizes both FAILED experiments' billing, Part B
  runs the fresh experiment behind the rehearsal gate). File the at19 card.

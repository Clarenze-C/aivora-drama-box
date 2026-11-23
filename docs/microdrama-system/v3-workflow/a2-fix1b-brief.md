# A2 fix 1b (GLM, Small): two money-path leftovers from the Codex check, plus the slow caption test

Orchestrator: Opus, 17 Nov 2026. **Operator-approved: Small fix, no further Codex round; Opus verifies
from your red and green lines.** Source: `codex-check-a2-fix1.md` (checked at `2d7ee72`; both items
still apply at HEAD). Binding: `LOCK-ORDER.md` v1.3, `a2-build-brief.md` test rules.

## Where

Worktree `/root/AIVORA/drama-box/.scratch/a0d-gateway`, branch `feat/a0d-gateway`, base **`3b5cb33`**
(A2 fix1 and V1-LOCKFIX done). Commit on top; never amend; never stage the `.venv` symlink; stage
your own paths by name. **If `a2-fix1b-REPORT.md` exists, resume from its "Resume here".** Write it
first and update it before every commit. No migrations.

## Items

| Id | Defect | Fix |
|---|---|---|
| A2R-1 residual | Ingestion's advisory plan (`budget/billing.py`, the plan built around `:303–327`) never takes verification's per-Pod guard `(451050, "{provider_account_ref}:{pod_id}")`. Ingestion can therefore add a missing bucket after verification's final revalidation, and verification persists a false `MISMATCHED` (bucket sum 500 against invoice 600, while the current sum is 600). | Add the per-Pod guard for every Pod in the ingested buckets to ingestion's upfront plan, through the same `_plan_billing_advisories` call so the family's sort order holds. Do not add a separate lock call. |
| A2FIX1-M1 | `budget/reports.py:385` counts every unreserved charge (`OR c.reservation_id IS NULL`), including `CREDIT`. One unreserved `CREDIT 100` shows as provider settled 100; the ledger says settled 0 and credits 100 (`budget/ledger.py:507–511`). | Exclude `CREDIT` from provider spend aggregation, including the unreserved branch. Credits stay visible wherever the API already reports them. |
| Slow caption test (parked ffmpeg flake) | `tests/integration/pipeline/test_repair_media_chain.py::test_caption_defect_rebuilds_outputs_then_resolves_and_reopens` takes about 277 s under `CPUQuota=45%` on the pre-A2 base, against a 300 s pytest timeout. It timed out in the gate. | Measure where the time goes. Cut the runtime well under the timeout (target: under 120 s under the quota) **without weakening any assertion**, for example with smaller or shorter fixture media. Raise the timeout only if shrinking is impossible, and say why. Test-only change. |

## Rules

- **Tests first, each red at `3b5cb33`, on real PostgreSQL:**
  - **A2R-1 residual:** a race on two connections with a bounded `lock_timeout`, retries
    disabled (the `_bounded_races` fixture), and the start barrier before the first lock.
    Verification holds its plan through revalidation while ingestion adds the middle bucket.
    - Red: `MISMATCHED` persisted while the current sum equals the invoice.
    - Green: ingestion waits on the guard, and verification sees either the old or the new set consistently.
  - **A2FIX1-M1:** a Costs API test with one unreserved `CREDIT 100`.
    - Red: settled 100.
    - Green: accrued 0 and settled 0.
  - **Caption test:** record its duration before and after.
- Then run these green with the tracer in enforce mode:
  - `tests/integration/v3/test_budget_concurrency.py`;
  - `tests/integration/v3/test_cost_ledger.py`;
  - `tests/unit/budget`;
  - the caption test's file.
- Offline env vars, `env PATH="/usr/sbin:$PATH"`, `systemd-run --scope -p CPUQuota=45% --quiet`, and
  `--basetemp=/tmp/claude-0/a2-fix1b-basetemp`. Each command under 10 minutes. `make lint` before
  every commit. No full `make check`: the orchestrator runs the gate.
- Offline only. No pushes, merges, `rm`, stash or service restarts. Never print environment
  variables, keys or tokens. At the z.ai limit, commit green work and update "Resume here".

## Report

`/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/a2-fix1b-REPORT.md`, with:
- one row per item: commit, red and green lines, node ids;
- the caption test's durations before and after;
- deviations;
- "Resume here".

Top marker when done: `A2 FIX1B: ALL DONE`. Final message: one line per item, then the node-id list.

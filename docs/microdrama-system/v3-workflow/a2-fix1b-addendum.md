# A2 fix 1b (Small, GLM): the two BLOCKING items left open after the Codex check

Orchestrator: Opus, 17 Nov 2026. Source: `codex-check-a2-fix1.md` at `2d7ee72`. **Draft. It runs only
if the operator approves it.** If approved, it goes into `v1-lockfix-brief.md` as Part 0, done
before K1. No further Codex round: Opus verifies it from the red and green lines.

| Id | Defect | Fix |
|---|---|---|
| A2R-1 residual | Ingestion's advisory plan (`budget/billing.py` around `:303–327`) never takes verification's per-Pod guard `(451050, "{provider_account_ref}:{pod_id}")`. Ingestion can therefore add a missing bucket after verification's final revalidation, and verification then persists a false `MISMATCHED` (bucket sum 500 against invoice 600, while the current sum is 600). | Add the per-Pod guard for every Pod in the ingested buckets to ingestion's upfront plan, through the same `_plan_billing_advisories` call so the family's sort order holds. Do not add a separate lock call. |
| A2FIX1-M1 | `budget/reports.py:385` counts every unreserved charge (`OR c.reservation_id IS NULL`), including `CREDIT`. One unreserved `CREDIT 100` shows as settled 100; the ledger says settled 0 and credits 100 (`budget/ledger.py:507–511`). | Exclude `CREDIT` from provider spend aggregation, including the unreserved branch. Credits stay visible wherever the API already reports them. |

Tests first, each red at `2d7ee72`, on real PostgreSQL:
- **A2R-1 residual:** a race on two connections with a bounded `lock_timeout`, start barrier before
  the first lock. Verification holds its plan through revalidation, and ingestion adds the middle
  bucket. Red: `MISMATCHED` persisted while the current sum equals the invoice. Green: ingestion
  waits on the guard, and verification sees either the old or the new set consistently.
- **A2FIX1-M1:** a Costs API test with one unreserved `CREDIT 100`. Red: settled 100. Green: settled 0
  and accrued 0.
- Re-run the A-T10 race file and `test_cost_ledger.py` green with the tracer in enforce mode.

One commit, `fix(microdrama): A2 fix1b - ingestion takes the per-Pod guard; credits excluded from
provider spend`. Record the red and green lines and node ids in `v1-lockfix-REPORT.md` under "Part 0".

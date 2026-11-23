I could not save `codex-check-a2-fix1.md` because this session’s filesystem is read-only. The report follows.

**Verdict: OPEN — A2R-1 remains open; new BLOCKING regression A2FIX1-M1.**

Checked commit `2d7ee72466d2d7d03a3c23447248c02bf87fce25`. All references below are at that commit. The unrelated working-tree edit was excluded.

**A2R-1 — OPEN**

`budget/billing.py:701–721` revalidates bucket revisions, allocations and membership after acquiring the plan. Changed snapshots restart; `:909–916` bounds outer restarts and preserves the retryable error on exhaustion. The original false comment is replaced at `:826`.

However, the bucket set remains unprotected after revalidation. Verification locks only known bucket identities (`:632`) plus its per-Pod guard (`:669`). Ingestion’s plan (`:303–327`) never acquires that per-Pod guard.

An in-memory execution of the committed verification body reproduced:

- Existing first/last buckets total 500.
- After revalidation, ingestion adds the missing middle bucket for 100 using a disjoint advisory plan; recovery-only allocations require no season mutex.
- Verification persists `MISMATCHED`, bucket sum 500, against invoice 600, although the current bucket sum is 600.

**Minimal fix:** include the same per-Pod guard in ingestion’s upfront advisory plan, preserving lock order, so membership cannot change between verification’s final revalidation and evidence persistence.

**A2R-2 — CLOSED**

Reconciliation and recovery derive linked attribution from reservation identity and require valid explicit attribution for unreserved V3 postings:

- `budget/service.py:1112–1169`, `:1302–1356`: step/envelope locks and ledger mirrors.
- `:1584–1619`: linked derivation; missing, invalid or conflicting explicit steps refuse.
- `rendering/leases.py:610–615`, `:648`: settlement reads and carries the reservation’s step.
- `rendering/comfy_jobs.py:277–283`, `:1387`, `:1423`, `:1471`: settlement builders carry immutable reservation attribution.
- `tests/integration/v3/test_budget_concurrency.py:1389`, `:1405–1410`: recovery race targets V3 with explicit `step_05`.

Eleven focused attribution assertions passed in memory.

**A2R-3 — CLOSED**

`contracts/cost.py:218–220` omits `step_key` when `None`. Admission uses this helper at `budget/service.py:544`; replay compares the stored hash at `:615–622`.

The replay test seeds the historical representation directly at `tests/unit/budget/test_reservation_replay_hash.py:46–56`, rather than calling the new hash helper.

Independently loading the actual pre-A2 model from `307a81e` confirmed the committed base example retains this hash:

`029705dc5882230aa01d9f58846bcdfe94b2b850d6ffb4d6df5191177e5ff154`

Distinct V3 steps also produced distinct hashes.

**A2R-4 — CLOSED for the original adjustment/replacement finding**

The query at `budget/reports.py:379–389` passes both required scenarios when compared with the actual `Ledger.apply_receipt` body:

| Receipt | Ledger and panel accrued / settled |
|---|---:|
| ACCRUAL 400 | 400 / 0 |
| ADJUSTMENT +100 | 500 / 0 |
| SETTLEMENT 600 | 0 / 600 |
| Later ADJUSTMENT +50 | 0 / 650 |

A separate regression introduced by this fix follows.

**A2FIX1-M1 — NEW BLOCKING — Unreserved credits inflate provider settled spend**

`budget/reports.py:385` includes every unreserved charge through `OR c.reservation_id IS NULL`, including `CREDIT`.

`Ledger.apply_receipt` records credits separately and leaves accrued/settled spend unchanged (`budget/ledger.py:507–511`). Unreserved credits are accepted through the episode-scoped posting path (`budget/service.py:1393–1431`, `:1573–1577`).

Executing the old and new provider queries with one unreserved `CREDIT 100` produced:

- `825bf0f`: accrued 0, settled 0.
- `2d7ee72`: accrued 0, settled **100**.
- Actual ledger: credits 100, accrued 0, settled **0**.

**Minimal fix:** exclude `CREDIT` from provider spend aggregation, including the unreserved branch.

**Validation performed**

Static inspection of the specified commits and relevant callers; commit-loaded hash and attribution probes; committed verification-body probes for revision restart, retry exhaustion and new-bucket insertion; actual ledger-body comparisons against provider SQL executed in SQLite memory, adapting only PostgreSQL casts/placeholders.

No PostgreSQL integration suite, provider calls or filesystem writes were performed. These probes do not replace the orchestrator’s PostgreSQL validation.
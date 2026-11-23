**OPEN — A3R-6 remains open: its fix introduces an admission bypass.**

Reviewed `86f6e2e..dde40b2`. `git diff HEAD` contains no tracked changes. Paths below are relative to `microdrama/`.

- **A3R-1 — CLOSED** — `src/microdrama/core/v3_tracks.py:1758`: own marks use natural scope identity consistently. Base/HEAD probes confirm correct season, episode and extension bumps; added tests assert fence metadata and exactly one display revision.
- **A3R-2 — CLOSED** — `src/microdrama/core/jobs.py:1003`, `:1052`: heartbeat and lease guard independently refuse ownership loss before mutation. Both allowed the same probes at base. The new test verifies heartbeat refusal; its guarded-write coverage gap is a Card.
- **A3R-3 — CLOSED** — `src/microdrama/core/jobs.py:1535`: linked operations are locked and validated; terminal replay repairs evidence without repeating transitions. Base raises SUCCEEDED→SUCCEEDED; HEAD reaches settlement after commit. The added replay and foreign-linkage tests target those failures.
- **A3R-4 — CLOSED** — `src/microdrama/core/v3_recovery.py:141`, `:247`: stale/cancelled-scope reconciliation and flagged closed jobs remain recoverable. Probes confirm settlement, preserved job status and disappearance after accounting completes. Added tests cover stale NR and quarantined-success closure.
- **A3R-5 — CLOSED** — `src/microdrama/core/v3_recovery.py:106`: ACTIVE/EXPIRED reservation state retains accounting independently of `submitted_at`. The FAILED/no-submission-timestamp probe is forgotten at base and retained at HEAD; the added test exercises that case.
- **A3R-6 — REGRESSED / OPEN** — `src/microdrama/workers/runtime.py:295`: operation existence bypasses D-7 for **all states**, including `NOT_FOUND` rearm and `PENDING_SUBMIT` submission. Probes show both dispatch their handlers with zero forecast-gate calls despite an over-cap gate. These are new-work admission paths explicitly covered by the finding’s requirement. The added test correctly fails before the fix and proves polling remains available, but does not protect rearm/submission admission.

**Pending rulings:** none.

**Flakes:** load attribution is unproven. `tests/integration/v3/test_runtime_lanes.py:138` assumes production has reached RUNNING when publication finishes, without synchronizing production startup. Ordinary scheduling can violate that assertion. A test scheduling defect is plausible; the report supplies no traceback establishing a production defect.

**Migration 0035:** byte-identical to `86f6e2e`. Migrations 0001–0034 are also byte-identical to both `86f6e2e` and the original review base `7d580fc`. No changed migration SQL requires assessment.

**Cards**

- Carry forward the report’s A3R-7–A3R-15 and remaining Minor cards.
- `tests/integration/v3/test_runtime_lanes.py:479`: heartbeat refusal re-raises before `lease_guard`; the guarded-write assertion is vacuous.
- `tests/integration/v3/test_fence.py:1117`: recovery settlers record callback invocation without completing accounting; durable completion assertions remain test-oracle work.

**Validation:** static review of all six changed files and nine added tests; base/HEAD in-memory probes using stub persistence; separate ownership-guard probes; recovery replay, linkage, post-commit settlement and completion probes; migration byte comparisons; `git diff --check` passed. No pytest, integration or race tests were run. Builder gate receipts were not independently reverified.
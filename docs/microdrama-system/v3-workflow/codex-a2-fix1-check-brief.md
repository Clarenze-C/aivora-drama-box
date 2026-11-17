# Codex check (effort high): A2 fix round 1, BLOCKING findings A2R-1..A2R-4 only

Orchestrator: Opus, 17 Nov 2026. Round-budget step 3: a **check of the fixed BLOCKING findings only**.
This is not a fresh review. Do not raise new findings outside the four below, unless a fix commit
introduced a new defect that would lose or misstate money. Report anything like that as a new BLOCKING finding.

## Scope

- Repo: `/root/AIVORA/drama-box/.scratch/a0d-gateway` (branch `feat/a0d-gateway`). Read-only.
- Check the code at **`2d7ee72`**, not the working tree. The working tree has an unrelated
  uncommitted test edit.
- Fix commits: `825bf0f..2d7ee72`. The ones that matter: `dc87070` (A2R-1), `d3d0891` +
  `f5a2f6e` (A2R-2), `4f7da45` (A2R-3, A2R-4). The later commits (`99810d5`, `1838625`, `2d7ee72`)
  matter only where they touch the same code paths.
- Your original findings: `/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/codex-review-a2.md`.
- The rulings GLM built to: the table in
  `/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/a2-fix1-brief.md`.
- GLM's record: `/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/a2-fix1-REPORT.md`
  (findings table: red and green lines, node ids).
- The orchestrator re-runs the node ids on real PostgreSQL. **Do not run the integration suite.**
  Use static reading, in-memory probes and unit tests only.

## Per finding: closed or open

1. **A2R-1.** Does `verify_invoice_period` revalidate the planning snapshot (revisions,
   allocations, bucket set) after the whole plan is held? Does it restart on a change, with
   bounded restarts and the retryable error on exhaustion? Is the false comment gone? Can a
   concurrent ingestion still produce a false `MISMATCHED`?
2. **A2R-2.** Does every posting path now carry a valid step? The paths: `resolve_billing_recovery`,
   reconciliation (CPU / disk / GPU without a linked reservation), `rendering/leases.py` settlement,
   and the `rendering/comfy_jobs.py` settlement builders.
   - Linked postings must derive the step from the reservation's immutable identity.
   - An unreserved V3 posting with no derivable attribution must be refused, not posted stepless.
   - Is the A-T10 recovery race back on a V3 target?
3. **A2R-3.** Is a stepless V1 request hashed exactly as before A2, with `step_key` omitted when
   it is `None`? Does the replay test really use a pre-A2 hash, not one recomputed by the new code?
4. **A2R-4.** Do provider totals follow `Ledger.apply_receipt`?
   - Your 400 / +100 / settle 600 case must give panel accrued 0 and settled 600.
   - An adjustment after settlement must be additive.

## Output

Write `/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/codex-check-a2-fix1.md`:
- verdict **CLOSED** (all four closed) or **OPEN** (list which);
- one block per finding: closed or open, the evidence (`file:line` at `2d7ee72`), and for an open
  finding the minimal fix;
- any new money-loss defect a fix commit introduced (BLOCKING only), in the same format;
- the validation you performed.

Never print environment variables, keys or tokens.

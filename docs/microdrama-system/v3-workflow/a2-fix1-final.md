**A2 FIX1: ALL DONE** — `feat/a0d-gateway` at `868840c`, working tree clean (only the never-staged `.venv` symlink untracked).

One line per finding:

- **A2R-1** — DONE `dc87070` (session 1): plan-snapshot revalidation under the held plan; the Codex check's per-Pod-guard residual stays with the operator's fix1b draft.
- **A2R-2** — DONE `f5a2f6e`(+`d3d0891`) + the round's own regression repaired in `868840c` (the reassignment never re-bills an attributed interval).
- **A2R-3** — DONE `4f7da45`: stepless v1 keeps the historical canonical hash (pre-A2 reservation replays).
- **A2R-4** — DONE `4f7da45`: provider totals follow `apply_receipt` (accrued exposure replaced by settlement; additive after).
- **A2R-5** — DONE `99810d5` + `bc1d1c9` (the same principle applied to the research path, found in final verification).
- **A2R-6** — DONE `2d7ee72`: LOCK-ORDER v1.3 rank-7b conformance (`ORDER BY`s, per-season blocks, same-identity tracer; corrected inventory; V1 changes listed, no byte-identical claim).
- **A2R-7** — DONE `4f7da45`: amendment-aware allowance on the effective cap.
- **A2R-8** — DONE `99810d5`: attribution totals enforced across calls.
- **A2R-9** — DONE `4f7da45`: all-unknown estimates report `None`, never 0.
- **A2R-10** — DONE `1838625`: the STORY LOCK helper requires the approved binding inputs.
- **A2R-11** — DONE `2d7ee72`: registry entries match the ruled paths and shapes; K1b/K3 renamed; K3 not shadowed.
- **A2R-12** — DONE `2d7ee72`: composite identities, schema-qualified normalization, LO-4, within-family 7b comparison.
- **A2R-13** — DONE `2d7ee72`: same-identity re-entrancy only; LO-C6 body test vs the registry.
- **A2R-14** — DONE `2d7ee72`: bounded `lock_timeout`s, translated deadlocks, both racers succeed, direct `_verify_invoice` race, V3 recovery, multi-bucket real charges.
- **A2R-15** — DONE `657fa03`: the four-level admission matrix, multi-step reduction/Σ-break/partial/rogue-value, authority/V1 negatives on otherwise-valid no-op witnesses, and the four strong oracles (float witness on jsonb, NOWAIT inside the open tx, run_after change; forged-xact in `2d7ee72`).
- **Minor 0034:167** — DONE `2d7ee72`: first-amendment `old_effective` vs the base cap, `amendment_revision` vs the tip.

Node ids (A2R-15 + residuals): `test_budget_hierarchy.py::test_admission_matrix_four_distinct_refusals`, `::test_valid_multi_step_reduction_commits_and_bounds_hold`, `::test_amendment_authority_negatives_via_direct_sql`, `::test_mismatched_scope_decision_locks_nothing_and_is_refused`, `::test_amendment_wakes_budget_jobs_and_replays`, `::test_direct_sql_negatives_part_1`; `tests/unit/budget/test_budget_research_reports.py::test_research_allocation_foreign_target_is_refused_without_being_locked`; oracle for `868840c`: `tests/unit/rendering/test_t031_hcf_f1_receipts.py::test_hc2_incident_path_bills_discovered_pod_once_as_adjustments`.

Verification at `868840c` (real PostgreSQL, tracer enforce): unit/budget + tracer 264 · unit/qa 186 · unit/rendering 521 · integration/persistence 155 · integration/v3 228 (A-T9 22) · `make contracts-check` OK · `make lint` clean. Red evidence kept on `wip/a2-fix1-red-a15` (plain-base run + eight single-site reverts, five tests red each at its own removed protection).

Two things for the operator: the Codex check's two BLOCKING items (A2R-1 per-Pod guard, A2FIX1-M1 credits) remain open in the **draft** `a2-fix1b-addendum.md` — not this round; and session 1's `f5a2f6e` is import-broken standalone (hygiene note in deviations, no rewrite).

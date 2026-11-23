**A4 VERIFY FIX: DONE** — report at `docs/microdrama-system/v3-workflow/a4-verify-fix-REPORT.md` (uncommitted, as instructed). Worktree clean; the runner can resume the chain at verify.

**Commits** (on `feat/a0d-gateway`, on top of `e8ceefd`):
- `b70ad2e` — F2: new `tests/integration/v3/conftest.py`, autouse fixture restores the canonical `JOB_SPECS_BY_TYPE` after every v3-lane test (object identity preserved; nothing self-registers-cross-test, so nothing can starve).
- `ec6b96c` — F1: the bind replay in `test_t031_h2b_lf_luna.py` now picks the acquisition through the same slot→sample→acquisition join `_scope` accepts, instead of an unordered `LIMIT 1` over two qualifying generations.

**Node ids:**
- `tests/contract/contracts/test_states_routes_jobs.py::test_job_specs`
- `tests/unit/rendering/test_t031_h2b_lf_luna.py::test_l1_l2_shot_scoped_costume_change_stages_and_binds`

**Counts** (final, at `ec6b96c` unless noted): lint clean (679 files) · `tests/unit/rendering` **523 passed** (11:41) · `tests/contract` **478 passed** (5:24) · full `tests/unit` at `e8ceefd`+`b70ad2e` **3,260 passed** (1:02:30) · combined `tests/integration/v3 + tests/contract` **812 passed** (13:22) · fixed F1 file **7 passed** (81s).

Key findings worth your attention:
- **Neither red was a code regression.** F2: 7 A-T8/A-T18 test job types (A3 P5 `b727387` / P6 `86f6e2e`) leak into the process-global registry; A4's verify is just the first to run integration+contract in one process. F1: the gate's own preserved log (`a2-gate/.scratch/gate/check.log`) shows the failure at the test's bind **replay** (line 593), not the first execute — the unordered acquisition pick handed the replay the CLOSED screen generation once, and the staging guard rightly refused. Both the pick and the guard date from `7060e02` (11 Nov); no commit in the suspect range touched this test, `_scope`, or the staging path.
- Both fixes are test-side; no paid-effect, staging or fence guard was touched, so no NEEDS RULING was required.

**T031 FIX4: DONE** — report at `/root/AIVORA/drama-box/docs/microdrama-system/t031-benchmark/t031-fix4-REPORT.md` (untracked, per brief).

**Root cause (AT-1)** — the paid run died at the exact call `_SealedNativeInputs.request` → `RenderRequest(...)` (`experimental_world.py:992`): `register` had seeded the benchmark episode as `episode_number=2` with `identity_lock_id=NULL`, so `RenderRequest._rules` (`contracts/cost.py:672`) raised plain `ValueError` **IMP-01**, wrapped in a `ValidationError` (a `ValueError`) that the CLI's masked branch swallowed. DB evidence matches perfectly: readiness marker 01:30:47.37 → manifest row 01:30:47.599 → `release_started` 01:30:47.767, all samples still PLANNED, uploads empty.

**Fixes**
- **P1** — `register` seeds a first episode (`number=1`, `t031_prepare_run.py:601`); the pre-fix shape is named drift with the one-line renumber remedy.
- **P2** — the masked branch now prints the class/module (`benchmark.py:407`) and writes a redacted 0600 traceback to `…/t031-debug/<utc>-<command>.log`, best-effort (`benchmark.py:155,163`).
- **P3** — the R5d split seed GPU 6M / storage 2M / recovery 1M (`t031_prepare_run.py:79-81`), matching the operator's live transfer exactly; old-seed accounts refuse on drift with the transfer remedy.

**Tests (AT-2/AT-3)** — 4 new r5d tests + 11 CLI-mask tests; red proof captured the exact paid `BudgetExhausted` spill refusal and `assert 2 == 1`. Green: r5d 20, mask 11, targeted t031+benchmark set 268, unit 3158, contract 462, integration 279 (AT-4: the one invocation's single integration red was a >300 s timeout on an unrelated media test under host load 30 — passes alone at 134.6 s, lane re-run solo 279/279; receipt recorded in the report). `make pilot` exit 0. Two commits: `0fdb1a1` (tool P1+P3), `8cf12d2` (CLI P2); worktree clean.

**For the operator** — NEEDS RULING 1: apply the one-line episode renumber on the paid DB (the drift gate prints it) before the re-run; the Re-run plan starts with the R5f finality step for pod `64gt4hb1sdjnoz`. Two card candidates filed in the report (pre-pod IMP-01 eligibility check; media-test timeout vs CPUQuota).

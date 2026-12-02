T031 FIX6 REGRESSION: FIXED

- **Base:** `9f45eec7e60b037320f95e85a2e7a6e450530167` · **Head:** `384b69c747b24a5073e7b22d8bb3b1fdfff68227` (`feat/t031-fix4`, one commit, tree clean, not pushed). One file: `microdrama/tools/t031_rehearse.py`.
- **Root cause: the harness, not production code.** `RehearsalRunpodTransport` answered every `/billing/pods` query with ONE bucket equal to the asked window (`tools/t031_rehearse.py:237-267` on `9f45eec`). Fix6 F2 (`janitor.py:1440`) runs a terminated pod's request through the last closed hour. The ingest sweep and the settle sweep sit 20 fake minutes apart, so the second request was an hour wider and the fake returned a second, longer bucket for the same hour: a new identity nothing verified. `_lease_readiness_in_transaction` then correctly refuses BILLED (`billing.py:1367`).
- **Why fix5c passed and a solo run passed:** the rehearsal stamps its clock from `_utcnow()`. The window widens only when an hour boundary falls between the two sweeps' `now − 15 min`. On `9f45eec` the test fails when the pod terminates under 15 minutes into a clock hour, or in the hour's last 5 minutes (7 of 12 phases); fix5c never widens. The chain ran at 17:12:33Z. My first solo runs (19:42Z) passed.
- **Change (harness only):**
  - The fake answers like RunPod: the pod's fixed hourly records, one per clock hour its billed life touches, the frozen total split over them. A query gets the records its window overlaps, with a resolved window that starts on the hour (`:122-132`, `:199-281`, `:315`, `:322`, `:331-332`). A wider request returns the same records, so the re-ingest replays them.
  - The billing tail verifies one period over every stored bucket of the pod, not an arbitrary `LIMIT 1` row (`:1088-1096`, `:1117-1119`). It differs only when the pod's life straddles an hour boundary.
  - The dead-experiment branch of the fake is unchanged.

| `test_t031_fix5_rehearse.py`, unmodified, on `git archive` exports, real clock 20:55–20:57Z | Result |
|---|---|
| `9f45eec` (stamp `20261125T205540Z`) | `1 failed, 1 passed`: `FAILED at step 'billing-settle'`, `billing_state=PENDING_PROVIDER_FINALITY` — the chain's failure |
| `44b6f4b` (fix5c) | `2 passed` |
| `384b69c` | `2 passed` |

Pinned to the failing phases (pod created at minute 12:33 and 55:30): `9f45eec` `1 failed, 1 passed` both times; `44b6f4b` `2 passed`; `384b69c` `2 passed` at 00:30, 12:33, 14:40, 55:30, 59:30 and across the hour boundary.

- **Tests, all passed** (`systemd-run -p CPUQuota=45%`, basetemp `/tmp/claude-0/t031-fix6r-basetemp`):
  - Rehearsal file 2; the 11 fix6 tests 11; every fix4, fix5, fix5b and fix5c file 43 (one session of 54).
  - `tests/unit/budget` billing files 65: 20 in the three `*billing*` files and 45 in the four T045 billing files.
  - Rendering janitor and lease files 82: `test_lease_*` 37, `test_t045_billing_ingestion` / `_finality_port` / `_storage_ownership` 45.
  - `make lint` clean. `make check` not run. No new test: the root cause is in the harness.
  - These sessions ran before the commit. The committed tree differs by one comment line; its rehearsal file was re-run (`2 passed`, above).
- **Fix6 not weakened:** production code and every test file are untouched. The rehearsal still ends BILLED or fails.
- **Wind-down in `t031-fix6-REPORT.md`: unchanged.** It drives the real CLI against real RunPod data; this commit touches only the rehearsal's fake.

**Notes for the orchestrator**

- Run that wind-down before the live rehearsal. `_clear_terminal_finality` uses the unchanged dead-pod fake and verifies one stored bucket per pod. The fix6 report's open question 2 says the paid DB holds two real buckets for pod `h876namm3nncv3`; the second would stay unverified and the step would raise. This is read from code and that report, not checked against the paid DB.
- Card candidates: pin the rehearsal test's clock, which is wall-clock dependent by construction; make the dead-pod branch hourly as well.
- Evidence: `/tmp/claude-0/t031-fix6r-logs/` (`summary.txt`, per-run logs and junit XML, the scratch plugin and phase scripts).

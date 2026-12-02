T031 FIX6 REGRESSION: FIXED

The failure was in the rehearsal's harness, not in production code. It is fixed in one commit, `384b69c747b24a5073e7b22d8bb3b1fdfff68227` on `feat/t031-fix4` (base `9f45eec7e60b037320f95e85a2e7a6e450530167`, tree clean, not pushed). Only `microdrama/tools/t031_rehearse.py` changed.

## Root cause: the harness
- **The defect:** `RehearsalRunpodTransport` answered every `/billing/pods` query with one bucket equal to the asked window (`tools/t031_rehearse.py:237-267` on `9f45eec`).
- **The trigger:** fix6 F2 (`janitor.py:1440`) runs a terminated pod's request through the last closed hour. The ingest sweep and the settle sweep sit 20 fake minutes apart, so the second request was an hour wider.
- **The effect:** the fake returned a second, longer bucket for the same hour. Nothing verified it, so `_lease_readiness_in_transaction` (`billing.py:1367`) correctly refused BILLED.
- **Why it looked like a one-off:** the rehearsal stamps its clock from `_utcnow()`. On `9f45eec` the test fails only when the pod terminates under 15 minutes into a clock hour, or in the hour's last 5 minutes (7 of 12 phases). The chain ran at 17:12:33Z; my first solo runs at 19:42Z passed.

## The change (harness only)
- **The fake now answers like RunPod.** It serves the pod's fixed hourly records, one per clock hour the pod's billed life touches, with the frozen total split over them. A query gets the records its window overlaps. A wider request returns the same records, so the re-ingest replays them (`:122-132`, `:199-281`, `:315`, `:322`, `:331-332`).
- **The billing tail verifies one period over every stored bucket of the pod**, not an arbitrary `LIMIT 1` row (`:1088-1096`, `:1117-1119`). This goes slightly beyond the smallest diff: it only matters when the pod's life straddles an hour boundary, where it avoids a rare spurious MISMATCH.
- **The dead-experiment branch is unchanged.**

## Red and green
The unmodified `test_t031_fix5_rehearse.py`, on `git archive` exports, real clock 20:55–20:57Z:

| Tree | Result |
|---|---|
| `9f45eec` | `1 failed, 1 passed`: `FAILED at step 'billing-settle'`, `billing_state=PENDING_PROVIDER_FINALITY` |
| `44b6f4b` (fix5c) | `2 passed` |
| `384b69c` | `2 passed` |

With a scratch plugin pinning the clock to the failing phases (pod created at minute 12:33 and 55:30): `9f45eec` fails both times, `44b6f4b` passes, and `384b69c` passes. `384b69c` also passes at 00:30, 14:40, 59:30 and across the hour boundary.

## Tests (all passed, `make check` not run)
- **Pipeline files:** 54 passed in one session: rehearsal file 2, fix6 tests 11, fix4/fix5/fix5b/fix5c files 43.
- **`tests/unit/budget`:** 65 passed: 20 in the three `*billing*` files and 45 in the four T045 billing files, which I added.
- **Rendering janitor and lease files:** 82 passed.
- **Lint:** `make lint` is clean.
- **Before the commit:** these sessions ran on the pre-commit tree, which differs by one comment line. The rehearsal file was re-run on the committed tree (2 passed).
- **No new test:** the root cause is in the harness, per your rule.

Fix6 is not weakened: production code and every test file are untouched, and the rehearsal still ends BILLED or fails. The wind-down sequence in `t031-fix6-REPORT.md` does not change.

## Notes
- **Run the fix6 wind-down before the live rehearsal.** `_clear_terminal_finality` uses the unchanged dead-pod fake and verifies one stored bucket per pod. The fix6 report says the paid DB holds two real buckets for pod `h876namm3nncv3`; the second would stay unverified and the step would raise. This is read from code and that report; I did not touch the paid DB.
- **Card candidates:**
  - Pin the rehearsal test's clock; it is wall-clock dependent by construction.
  - Make the dead-pod branch hourly as well.

Report: `/root/AIVORA/drama-box/docs/microdrama-system/t031-benchmark/t031-fix6-regress-REPORT.md` (not committed). Logs and junit XML: `/tmp/claude-0/t031-fix6r-logs/`.

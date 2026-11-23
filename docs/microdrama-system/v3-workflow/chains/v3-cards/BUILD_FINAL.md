All eleven items are done. Final state:

**`feat/v3-cards` — 13 commits on `d62705e`, working tree clean, report written** (`docs/microdrama-system/v3-workflow/v3-cards-REPORT.md`, first line `V3 CARDS: DONE`).

| Item | Card | Commit | What landed |
|---|---|---|---|
| C1 | #472 BLOCKING | `5dfd082` | `JobService.retry_failed` (V3 replacement job at the current fence, idempotent), Retry form + route on the recovery screen, discovery covers ordinary FAILED jobs' unsettled reservations |
| C2 | #475 BLOCKING | `fb44a46` | Every post-ambiguity attempt flagged until a definitive outcome; migration `0070` drops the one-flag unique index (retry *count* still capped; provability trigger kept) — the one unavoidable migration, 0070–0079 range, reason in the report |
| C3 | #466 | `89a1d22` | Extension rewinds resolve against `REWIND_EXTENSION_KEY` only → typed `NotAvailable`, never `KeyError` |
| C4 | #467/#423 | `05ad520` | Test-only startup barrier (the durable claim); **AT-8 ×20: 20 passed, 0 failed**; no production race found |
| C5 | #473 | `2c24c5a` | Unopened tabs' progress is indeterminate; current/done tabs keep the live aggregate |
| C6 | #474 | `94612bb` + `72868ae` | Nine progress contracts in `ALL_MODELS` + generated via `make contracts`; the sweep caught the `CORE_PAYLOADS==75` ratchet → 84, re-run green |
| C7–C10 | #476a–d | `e183a1b`/`56d515e`/`f585708`/`dc13572` | Render validates against the registered schema; SLO unavailable is all-or-none (+ scheduler emits the clean form); CLI's named credential error (exit 2, no traceback); `ok is True` |
| C11 | #476e | `130947a` | Concurrent-sender proof uses two real `python -m microdrama.notifications` processes |

**Full sweep (once, at the end, under `CPUQuota=45%`):** lint clean · unit **3347 passed** · pipeline **53 passed** · v3 **529 passed** · contract **484 passed** (the leg's single failure was the C6 ratchet pin, fixed in `72868ae` and re-run green — recorded honestly in the report).

**NEEDS RULING: none.** Two notes for the accept read: the C10 commit message lost a backticked snippet to shell command substitution (diff is correct), and the first unit-sweep run was killed at the default 10-min background limit (~26% through, under quota) — restarted with the 2-hour timeout and completed clean. Not pushed; the runner pushes.

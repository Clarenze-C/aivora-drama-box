# STOP FOR OPERATOR — dramabox-t031-fix6 (drama-box)
Recommendation: operator decides (safety path)
Range: 44b6f4bc52..c7225ea768

| step | start UTC | dur | exit | tries |
|---|---|---|---|---|
| preflight | 2026-11-25T06:52:31Z | 0s | 0 | 0 |
| build | 2026-11-25T06:52:31Z | 35737s | 0 | 1 |
| verify | 2026-11-25T20:59:06Z | 6298s | 0 | 0 |
| scope | 2026-11-25T22:44:03Z | 0s | 0 | 0 |
| review | 2026-11-25T22:44:03Z | 234s | 0 | 1 |
| fix | 2026-11-25T22:47:58Z | 45556s | 0 | 2 |
| verify2 | 2026-11-26T11:27:14Z | 6916s | 0 | 0 |
| scope2 | 2026-11-26T13:22:30Z | 0s | 0 | 0 |
| check | 2026-11-26T13:22:30Z | 230s | 0 | 1 |
| report | 2026-11-26T13:26:20Z | 0s |  | 0 |

Verify (last line per command):
- `head -1 /root/AIVORA/drama-box/docs/microdrama-system/t031-benchmark/t031-fix6-REPORT.md | grep -qE 'T031 FIX6: DONE'` → exit 0: make: *** [Makefile:45: test-unit] Error 1
- `cd microdrama && env MICRODRAMA_EXECUTION_MODE=OFFLINE_MOCK MICRODRAMA_PAID_REQUESTS_ENABLED=false MICRODRAMA_CLOUD_RESOURCES_ENABLED=false MICRODRAMA_PUBLIC_ACTIONS_ENABLED=false PATH=/usr/sbin:$PATH PYTEST_ADDOPTS='-p no:cacheprovider --basetemp=/tmp/claude-0/t031-fix6-check-basetemp' make check` → exit 0: make check: all offline checks passed
- `cd microdrama && env MICRODRAMA_EXECUTION_MODE=OFFLINE_MOCK MICRODRAMA_PAID_REQUESTS_ENABLED=false MICRODRAMA_CLOUD_RESOURCES_ENABLED=false MICRODRAMA_PUBLIC_ACTIONS_ENABLED=false PATH=/usr/sbin:$PATH make pilot` → exit 0: .venv/bin/python -m microdrama.pipeline.demo
- `head -1 /root/AIVORA/drama-box/docs/microdrama-system/t031-benchmark/t031-fix6-REPORT.md | grep -qE 'T031 FIX6: DONE'` → exit 0: (no output)
- `head -1 /root/AIVORA/drama-box/docs/microdrama-system/t031-benchmark/t031-fix6-REPORT.md | grep -qE 'T031 FIX6: DONE'` → exit 0: (no output)
- `cd microdrama && env MICRODRAMA_EXECUTION_MODE=OFFLINE_MOCK MICRODRAMA_PAID_REQUESTS_ENABLED=false MICRODRAMA_CLOUD_RESOURCES_ENABLED=false MICRODRAMA_PUBLIC_ACTIONS_ENABLED=false PATH=/usr/sbin:$PATH PYTEST_ADDOPTS='-p no:cacheprovider --basetemp=/tmp/claude-0/t031-fix6-check-basetemp' make check` → exit 0: make check: all offline checks passed
- `head -1 /root/AIVORA/drama-box/docs/microdrama-system/t031-benchmark/t031-fix6-REPORT.md | grep -qE 'T031 FIX6: DONE'` → exit 0: (no output)
- `cd microdrama && env MICRODRAMA_EXECUTION_MODE=OFFLINE_MOCK MICRODRAMA_PAID_REQUESTS_ENABLED=false MICRODRAMA_CLOUD_RESOURCES_ENABLED=false MICRODRAMA_PUBLIC_ACTIONS_ENABLED=false PATH=/usr/sbin:$PATH PYTEST_ADDOPTS='-p no:cacheprovider --basetemp=/tmp/claude-0/t031-fix6-check-basetemp' make check` → exit 0: make check: all offline checks passed
- `cd microdrama && env MICRODRAMA_EXECUTION_MODE=OFFLINE_MOCK MICRODRAMA_PAID_REQUESTS_ENABLED=false MICRODRAMA_CLOUD_RESOURCES_ENABLED=false MICRODRAMA_PUBLIC_ACTIONS_ENABLED=false PATH=/usr/sbin:$PATH make pilot` → exit 0: .venv/bin/python -m microdrama.pipeline.demo

Blocking findings fixed: 6
- [fixed] - [BLOCKING][prod] microdrama/src/microdrama/pipeline/benchmark_service.py:3505 — F1 treats `VERIFIED_SOURCE_GONE` as proof of termination. The recovery binder also returns that result for a podless lease with no-create evidence. A `SUBMITTED` row in that state can now be failed without a verified termination or verified cleanup.
- [fixed] - [BLOCKING][prod] microdrama/src/microdrama/budget/billing.py:1268 — F2 extends billing coverage only after the late bucket is stored. If the 15:00 bucket is verified while the 16:00 bucket is still open, readiness returns `BILLED` and permits settlement and storage release. Both ingestion paths then exclude the ordinary settled reservation, so the late bucket is dropped.
- [fixed] - [BLOCKING][prod] microdrama/src/microdrama/budget/billing.py:1036 — F2 extends the terminating lease’s window only for allocation. On a warm-transferred pod, the budget posting still checks the stored window and falls back to the root lease. A late GPU charge for the receiving episode posts without its reservation and is omitted from that lease’s settlement total.
- [fixed] - [BLOCKING][prod] microdrama/src/microdrama/pipeline/benchmark_service.py:1880 — F3 checks the acquisition token and ignores the dispatch-slot token. `_advance` clears the slot when the drive returns but leaves the acquisition timestamp live. A plain sweep therefore skips an idle acquisition and can leave its pod billing for the remainder of the hour.
- [fixed] - [BLOCKING][prod] microdrama/src/microdrama/pipeline/benchmark_service.py:2265 — F3 runs the deadline fence before applying the CLI guard. A plain sweep can revoke a live coordinator and terminate its running phase’s pod without the audited override. The brief preserves fenced recovery for caller-supplied worlds.
- [fixed] - [BLOCKING][prod] microdrama/src/microdrama/pipeline/benchmark_service.py:2272 — F3 gates its fresh check on the pre-janitor snapshot. An acquisition that becomes `ACTIVE` while the billing pass runs bypasses the guard and can be terminated under its live coordinator. The guard also leaves a gap between checking ownership and starting shutdown.
Blocking findings still open: 2
- [open] - [BLOCKING][prod] microdrama/src/microdrama/budget/billing.py:1278 — The new finality guard accepts `REPLAYED` as proof that RunPod answered for the late hour. The janitor also records `REPLAYED` for an empty response that the billing mapper classifies as `UNKNOWN`. With the first hour invoice-verified, that response can trigger settlement and storage release. Both ingestion paths then skip the reservation when the late charge appears.
- [open] - [BLOCKING][prod] microdrama/src/microdrama/pipeline/benchmark_service.py:2272 — F3 still leaves a gap between the guard and shutdown. If the fresh read sees `ADMITTED_WITHOUT_JOB` while the coordinator finishes booting an already-bound pod, the guard returns without claiming cleanup. The coordinator can then mark the acquisition `ACTIVE` before shutdown, and the plain sweep terminates its pod without the audited override.
Card candidates (2) — every SHOULD-FIX, NIT and test finding from both reviews:
- - [BLOCKING][test] microdrama/tests/unit/pipeline/test_t031_fix6_f3_cli_sweep_guard.py:69 — The test treats a leftover acquisition timestamp after `execute` returns as a live coordinator, so it passes by exercising the idle-cleanup regression. The base log records 7 failures and 4 passes across the 11 new tests. The `384b69c747` verify log confirms all 11 pass on head and both offline gates exited 0. The requirement that every new test fail on base is unmet.
- - [SHOULD-FIX][test] microdrama/tests/unit/pipeline/test_t031_fix6_f2_billed_after_termination.py:254 — The full janitor sweep runs immediately after the scoped sweep at the same fake time. The scoped pass renews the shared ingest backoff, so the unchanged ledger assertion does not exercise a second provider response through the full sweep.
Exit-75 refusals: 1
Outputs:
- BUILD_FINAL.md: /root/AIVORA/drama-box/docs/microdrama-system/t031-benchmark/chains/t031-fix6/BUILD_FINAL.md
- CHECK.md: /root/AIVORA/drama-box/docs/microdrama-system/t031-benchmark/chains/t031-fix6/CHECK.md
- CHECK_PROMPT.md: /root/AIVORA/drama-box/docs/microdrama-system/t031-benchmark/chains/t031-fix6/CHECK_PROMPT.md
- FIX1_FINAL.md: /root/AIVORA/drama-box/docs/microdrama-system/t031-benchmark/chains/t031-fix6/FIX1_FINAL.md
- FIX_BRIEF.md: /root/AIVORA/drama-box/docs/microdrama-system/t031-benchmark/chains/t031-fix6/FIX_BRIEF.md
- REPORT.md: /root/AIVORA/drama-box/docs/microdrama-system/t031-benchmark/chains/t031-fix6/REPORT.md
- REVIEW.md: /root/AIVORA/drama-box/docs/microdrama-system/t031-benchmark/chains/t031-fix6/REVIEW.md
- REVIEW_PROMPT.md: /root/AIVORA/drama-box/docs/microdrama-system/t031-benchmark/chains/t031-fix6/REVIEW_PROMPT.md

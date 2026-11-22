# SHIP — dramabox-v3-cards (drama-box)
Recommendation: accept
Range: d62705efa4..825ba4d2a7

| step | start UTC | dur | exit | tries |
|---|---|---|---|---|
| preflight | 2026-11-21T09:26:38Z | 0s | 0 | 0 |
| build | 2026-11-21T09:26:38Z | 8777s | 0 | 1 |
| verify | 2026-11-21T11:52:54Z | 5834s | 0 | 0 |
| scope | 2026-11-21T13:30:08Z | 0s | 0 | 0 |
| review | 2026-11-21T13:30:08Z | 244s | 0 | 1 |
| fix | 2026-11-21T13:34:12Z | 4498s | 0 | 1 |
| verify2 | 2026-11-21T14:49:11Z | 5892s | 0 | 0 |
| scope2 | 2026-11-21T16:27:23Z | 0s | 0 | 0 |
| check | 2026-11-21T16:27:23Z | 46s | 0 | 1 |
| report | 2026-11-21T16:28:09Z | 0s |  | 0 |

Verify (last line per command):
- `head -3 /root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/v3-cards-REPORT.md | grep -q 'V3 CARDS: DONE'` → exit 0: (no output)
- `cd microdrama && make lint` → exit 0: 708 files already formatted
- `cd microdrama && env MICRODRAMA_EXECUTION_MODE=OFFLINE_MOCK MICRODRAMA_PAID_REQUESTS_ENABLED=false MICRODRAMA_CLOUD_RESOURCES_ENABLED=false MICRODRAMA_PUBLIC_ACTIONS_ENABLED=false PATH=/usr/sbin:$PATH .venv/bin/python -m pytest -q -p no:cacheprovider --basetemp=/tmp/claude-0/v3-cards-chain-verify-unit-basetemp tests/unit` → exit 0: 3347 passed, 2 warnings in 3548.05s (0:59:08)
- `cd microdrama && env MICRODRAMA_EXECUTION_MODE=OFFLINE_MOCK MICRODRAMA_PAID_REQUESTS_ENABLED=false MICRODRAMA_CLOUD_RESOURCES_ENABLED=false MICRODRAMA_PUBLIC_ACTIONS_ENABLED=false PATH=/usr/sbin:$PATH .venv/bin/python -m pytest -q -p no:cacheprovider --basetemp=/tmp/claude-0/v3-cards-chain-verify-pipeline-basetemp tests/integration/pipeline` → exit 0: 53 passed in 739.02s (0:12:19)
- `cd microdrama && for i in $(seq 1 20); do env MICRODRAMA_EXECUTION_MODE=OFFLINE_MOCK MICRODRAMA_PAID_REQUESTS_ENABLED=false MICRODRAMA_CLOUD_RESOURCES_ENABLED=false MICRODRAMA_PUBLIC_ACTIONS_ENABLED=false PATH=/usr/sbin:$PATH .venv/bin/python -m pytest -q -p no:cacheprovider --basetemp=/tmp/claude-0/v3-cards-chain-verify-at8-basetemp tests/integration/v3/test_runtime_lanes.py::test_at8_isolation_two_processes_serve_their_own_queues || exit 1; done` → exit 0: 1 passed in 19.20s
- `cd microdrama && env MICRODRAMA_EXECUTION_MODE=OFFLINE_MOCK MICRODRAMA_PAID_REQUESTS_ENABLED=false MICRODRAMA_CLOUD_RESOURCES_ENABLED=false MICRODRAMA_PUBLIC_ACTIONS_ENABLED=false PATH=/usr/sbin:$PATH .venv/bin/python -m pytest -q -p no:cacheprovider --basetemp=/tmp/claude-0/v3-cards-chain-verify-basetemp tests/integration/v3 tests/contract` → exit 0: 1013 passed in 1044.61s (0:17:24)
- `head -3 /root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/v3-cards-REPORT.md | grep -q 'V3 CARDS: DONE'` → exit 0: (no output)
- `head -3 /root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/v3-cards-REPORT.md | grep -q 'V3 CARDS: DONE'` → exit 0: (no output)
- `cd microdrama && make lint` → exit 0: 708 files already formatted
- `head -3 /root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/v3-cards-REPORT.md | grep -q 'V3 CARDS: DONE'` → exit 0: (no output)
- `cd microdrama && make lint` → exit 0: 708 files already formatted
- `cd microdrama && env MICRODRAMA_EXECUTION_MODE=OFFLINE_MOCK MICRODRAMA_PAID_REQUESTS_ENABLED=false MICRODRAMA_CLOUD_RESOURCES_ENABLED=false MICRODRAMA_PUBLIC_ACTIONS_ENABLED=false PATH=/usr/sbin:$PATH .venv/bin/python -m pytest -q -p no:cacheprovider --basetemp=/tmp/claude-0/v3-cards-chain-verify-unit-basetemp tests/unit` → exit 0: 3348 passed, 2 warnings in 3626.03s (1:00:26)
- `head -3 /root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/v3-cards-REPORT.md | grep -q 'V3 CARDS: DONE'` → exit 0: (no output)
- `cd microdrama && make lint` → exit 0: 708 files already formatted
- `cd microdrama && env MICRODRAMA_EXECUTION_MODE=OFFLINE_MOCK MICRODRAMA_PAID_REQUESTS_ENABLED=false MICRODRAMA_CLOUD_RESOURCES_ENABLED=false MICRODRAMA_PUBLIC_ACTIONS_ENABLED=false PATH=/usr/sbin:$PATH .venv/bin/python -m pytest -q -p no:cacheprovider --basetemp=/tmp/claude-0/v3-cards-chain-verify-unit-basetemp tests/unit` → exit 0: 3348 passed, 2 warnings in 3626.03s (1:00:26)
- `cd microdrama && env MICRODRAMA_EXECUTION_MODE=OFFLINE_MOCK MICRODRAMA_PAID_REQUESTS_ENABLED=false MICRODRAMA_CLOUD_RESOURCES_ENABLED=false MICRODRAMA_PUBLIC_ACTIONS_ENABLED=false PATH=/usr/sbin:$PATH .venv/bin/python -m pytest -q -p no:cacheprovider --basetemp=/tmp/claude-0/v3-cards-chain-verify-pipeline-basetemp tests/integration/pipeline` → exit 0: 53 passed in 776.27s (0:12:56)
- `head -3 /root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/v3-cards-REPORT.md | grep -q 'V3 CARDS: DONE'` → exit 0: (no output)
- `cd microdrama && make lint` → exit 0: 708 files already formatted
- `cd microdrama && env MICRODRAMA_EXECUTION_MODE=OFFLINE_MOCK MICRODRAMA_PAID_REQUESTS_ENABLED=false MICRODRAMA_CLOUD_RESOURCES_ENABLED=false MICRODRAMA_PUBLIC_ACTIONS_ENABLED=false PATH=/usr/sbin:$PATH .venv/bin/python -m pytest -q -p no:cacheprovider --basetemp=/tmp/claude-0/v3-cards-chain-verify-unit-basetemp tests/unit` → exit 0: 3348 passed, 2 warnings in 3626.03s (1:00:26)
- `cd microdrama && env MICRODRAMA_EXECUTION_MODE=OFFLINE_MOCK MICRODRAMA_PAID_REQUESTS_ENABLED=false MICRODRAMA_CLOUD_RESOURCES_ENABLED=false MICRODRAMA_PUBLIC_ACTIONS_ENABLED=false PATH=/usr/sbin:$PATH .venv/bin/python -m pytest -q -p no:cacheprovider --basetemp=/tmp/claude-0/v3-cards-chain-verify-pipeline-basetemp tests/integration/pipeline` → exit 0: 53 passed in 776.27s (0:12:56)
- `cd microdrama && for i in $(seq 1 20); do env MICRODRAMA_EXECUTION_MODE=OFFLINE_MOCK MICRODRAMA_PAID_REQUESTS_ENABLED=false MICRODRAMA_CLOUD_RESOURCES_ENABLED=false MICRODRAMA_PUBLIC_ACTIONS_ENABLED=false PATH=/usr/sbin:$PATH .venv/bin/python -m pytest -q -p no:cacheprovider --basetemp=/tmp/claude-0/v3-cards-chain-verify-at8-basetemp tests/integration/v3/test_runtime_lanes.py::test_at8_isolation_two_processes_serve_their_own_queues || exit 1; done` → exit 0: 1 passed in 19.61s
- `head -3 /root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/v3-cards-REPORT.md | grep -q 'V3 CARDS: DONE'` → exit 0: (no output)
- `cd microdrama && make lint` → exit 0: 708 files already formatted
- `cd microdrama && env MICRODRAMA_EXECUTION_MODE=OFFLINE_MOCK MICRODRAMA_PAID_REQUESTS_ENABLED=false MICRODRAMA_CLOUD_RESOURCES_ENABLED=false MICRODRAMA_PUBLIC_ACTIONS_ENABLED=false PATH=/usr/sbin:$PATH .venv/bin/python -m pytest -q -p no:cacheprovider --basetemp=/tmp/claude-0/v3-cards-chain-verify-unit-basetemp tests/unit` → exit 0: 3348 passed, 2 warnings in 3626.03s (1:00:26)
- `cd microdrama && env MICRODRAMA_EXECUTION_MODE=OFFLINE_MOCK MICRODRAMA_PAID_REQUESTS_ENABLED=false MICRODRAMA_CLOUD_RESOURCES_ENABLED=false MICRODRAMA_PUBLIC_ACTIONS_ENABLED=false PATH=/usr/sbin:$PATH .venv/bin/python -m pytest -q -p no:cacheprovider --basetemp=/tmp/claude-0/v3-cards-chain-verify-pipeline-basetemp tests/integration/pipeline` → exit 0: 53 passed in 776.27s (0:12:56)
- `cd microdrama && for i in $(seq 1 20); do env MICRODRAMA_EXECUTION_MODE=OFFLINE_MOCK MICRODRAMA_PAID_REQUESTS_ENABLED=false MICRODRAMA_CLOUD_RESOURCES_ENABLED=false MICRODRAMA_PUBLIC_ACTIONS_ENABLED=false PATH=/usr/sbin:$PATH .venv/bin/python -m pytest -q -p no:cacheprovider --basetemp=/tmp/claude-0/v3-cards-chain-verify-at8-basetemp tests/integration/v3/test_runtime_lanes.py::test_at8_isolation_two_processes_serve_their_own_queues || exit 1; done` → exit 0: 1 passed in 19.61s
- `cd microdrama && env MICRODRAMA_EXECUTION_MODE=OFFLINE_MOCK MICRODRAMA_PAID_REQUESTS_ENABLED=false MICRODRAMA_CLOUD_RESOURCES_ENABLED=false MICRODRAMA_PUBLIC_ACTIONS_ENABLED=false PATH=/usr/sbin:$PATH .venv/bin/python -m pytest -q -p no:cacheprovider --basetemp=/tmp/claude-0/v3-cards-chain-verify-basetemp tests/integration/v3 tests/contract` → exit 0: 1014 passed in 1012.72s (0:16:52)

Blocking findings fixed: 2
- [fixed] - [BLOCKING][prod] microdrama/src/microdrama/core/v3_recovery.py:154 — Ordinary FAILED jobs now enter recovery, but settle_cancelled_operations still rejects failures without outcome.reconciled; a paid recovery pass raises InvalidTransition, leaves reservations unsettled and aborts remaining recovery work.
- [fixed] - [BLOCKING][prod] microdrama/src/microdrama/review/v3_progress.py:421 — Completed and current tabs still receive the entire track’s aggregate, violating C5’s per-stage progress rule; one earlier success plus one queued next-stage job makes both stages show 50%.
Blocking findings still open: 0
Card candidates (1) — every SHOULD-FIX, NIT and test finding from both reviews:
- - [SHOULD-FIX][test] microdrama/tests/integration/v3/test_a6a_at13.py:190 — Starting two processes and checking liveness does not establish concurrent claims; one sender can finish while the other is still initializing, so the test passes without exercising claim contention.
Exit-75 refusals: 0
Outputs:
- BUILD_FINAL.md: /root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/chains/v3-cards/BUILD_FINAL.md
- CHECK.md: /root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/chains/v3-cards/CHECK.md
- CHECK_PROMPT.md: /root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/chains/v3-cards/CHECK_PROMPT.md
- FIX1_FINAL.md: /root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/chains/v3-cards/FIX1_FINAL.md
- FIX_BRIEF.md: /root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/chains/v3-cards/FIX_BRIEF.md
- REPORT.md: /root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/chains/v3-cards/REPORT.md
- REVIEW.md: /root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/chains/v3-cards/REVIEW.md
- REVIEW_PROMPT.md: /root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/chains/v3-cards/REVIEW_PROMPT.md

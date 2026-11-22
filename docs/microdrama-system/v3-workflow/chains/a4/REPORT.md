# SHIP — dramabox-a4 (drama-box)
Recommendation: accept
Range: 3020124e50..a04b62c461

| step | start UTC | dur | exit | tries |
|---|---|---|---|---|
| preflight | 2026-11-18T18:27:44Z | 0s | 0 | 0 |
| build | 2026-11-18T18:27:44Z | 16175s | 0 | 2 |
| verify | 2026-11-19T21:01:50Z | 4098s | 0 | 0 |
| scope | 2026-11-19T22:10:08Z | 0s | 0 | 0 |
| review | 2026-11-19T22:10:08Z | 47150s | 0 | 2 |
| fix | 2026-11-20T18:03:48Z | 2202s | 0 | 1 |
| verify2 | 2026-11-20T18:40:29Z | 4715s | 0 | 0 |
| scope2 | 2026-11-20T20:01:14Z | 0s | 0 | 0 |
| check | 2026-11-20T20:01:14Z | 91s | 0 | 1 |
| report | 2026-11-20T20:02:45Z | 0s |  | 0 |

Verify (last line per command):
- `head -8 /root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/a4-build-REPORT.md | grep -q 'A4: ALL PACKAGES DONE'` → exit 0: 1 failed, 811 passed in 842.29s (0:14:02)
- `cd microdrama && make lint` → exit 0: 679 files already formatted
- `cd microdrama && env MICRODRAMA_EXECUTION_MODE=OFFLINE_MOCK MICRODRAMA_PAID_REQUESTS_ENABLED=false MICRODRAMA_CLOUD_RESOURCES_ENABLED=false MICRODRAMA_PUBLIC_ACTIONS_ENABLED=false PATH=/usr/sbin:$PATH .venv/bin/python -m pytest -q -p no:cacheprovider --basetemp=/tmp/claude-0/a4-chain-verify-unit-basetemp tests/unit` → exit 0: 3260 passed, 2 warnings in 3369.47s (0:56:09)
- `cd microdrama && env MICRODRAMA_EXECUTION_MODE=OFFLINE_MOCK MICRODRAMA_PAID_REQUESTS_ENABLED=false MICRODRAMA_CLOUD_RESOURCES_ENABLED=false MICRODRAMA_PUBLIC_ACTIONS_ENABLED=false PATH=/usr/sbin:$PATH .venv/bin/python -m pytest -q -p no:cacheprovider --basetemp=/tmp/claude-0/a4-chain-verify-basetemp tests/integration/v3 tests/contract` → exit 0: 812 passed in 713.02s (0:11:53)
- `head -8 /root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/a4-build-REPORT.md | grep -q 'A4: ALL PACKAGES DONE'` → exit 0: (no output)
- `head -8 /root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/a4-build-REPORT.md | grep -q 'A4: ALL PACKAGES DONE'` → exit 0: (no output)
- `cd microdrama && make lint` → exit 0: 679 files already formatted
- `head -8 /root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/a4-build-REPORT.md | grep -q 'A4: ALL PACKAGES DONE'` → exit 0: (no output)
- `cd microdrama && make lint` → exit 0: 679 files already formatted
- `cd microdrama && env MICRODRAMA_EXECUTION_MODE=OFFLINE_MOCK MICRODRAMA_PAID_REQUESTS_ENABLED=false MICRODRAMA_CLOUD_RESOURCES_ENABLED=false MICRODRAMA_PUBLIC_ACTIONS_ENABLED=false PATH=/usr/sbin:$PATH .venv/bin/python -m pytest -q -p no:cacheprovider --basetemp=/tmp/claude-0/a4-chain-verify-unit-basetemp tests/unit` → exit 0: 3260 passed, 2 warnings in 3864.08s (1:04:24)
- `head -8 /root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/a4-build-REPORT.md | grep -q 'A4: ALL PACKAGES DONE'` → exit 0: (no output)
- `cd microdrama && make lint` → exit 0: 679 files already formatted
- `cd microdrama && env MICRODRAMA_EXECUTION_MODE=OFFLINE_MOCK MICRODRAMA_PAID_REQUESTS_ENABLED=false MICRODRAMA_CLOUD_RESOURCES_ENABLED=false MICRODRAMA_PUBLIC_ACTIONS_ENABLED=false PATH=/usr/sbin:$PATH .venv/bin/python -m pytest -q -p no:cacheprovider --basetemp=/tmp/claude-0/a4-chain-verify-unit-basetemp tests/unit` → exit 0: 3260 passed, 2 warnings in 3864.08s (1:04:24)
- `cd microdrama && env MICRODRAMA_EXECUTION_MODE=OFFLINE_MOCK MICRODRAMA_PAID_REQUESTS_ENABLED=false MICRODRAMA_CLOUD_RESOURCES_ENABLED=false MICRODRAMA_PUBLIC_ACTIONS_ENABLED=false PATH=/usr/sbin:$PATH .venv/bin/python -m pytest -q -p no:cacheprovider --basetemp=/tmp/claude-0/a4-chain-verify-basetemp tests/integration/v3 tests/contract` → exit 1: 1 failed, 815 passed in 831.89s (0:13:51)

Blocking findings fixed: 4
- [fixed] - [BLOCKING][prod] microdrama/src/microdrama/core/v3_amendments.py:865 — A season mark invokes the cascading season cancellation helper, cancelling jobs in unrelated episodes and extensions outside the confirmed closure; valid queued and running work is lost.
- [fixed] - [BLOCKING][prod] microdrama/src/microdrama/core/v3_amendments.py:729 — Publication invalidation excludes RETRY_WAIT posts, including definitive non-acceptance retries with no submitted_at or external_id; queued submissions retain retryable state after their approval is superseded.
- [fixed] - [BLOCKING][prod] microdrama/src/microdrama/core/v3_amendments.py:448 — An extension amendment marks and bumps both season and extension, but collects only extension approvals for supersession; the affected season’s approvals remain effective.
- [fixed] - [BLOCKING][prod] microdrama/src/microdrama/core/v3_amendments.py:857 — Cancellation sweeps follow scope order rather than global job-ID order; a multi-episode closure can lock a higher job ID before a lower one, violating binding LOCK-ORDER LO-1 and failing the enforced tracer.
Blocking findings still open: 0
Card candidates (1) — every SHOULD-FIX, NIT and test finding from both reviews:
- - [SHOULD-FIX][prod] microdrama/src/microdrama/core/v3_amendments.py:337 — Extension rewind validation accepts season release targets such as NOT_SCHEDULED, then reads the nonexistent extension release_state column; the request raises KeyError instead of a controlled refusal.
Exit-75 refusals: 2
Outputs:
- BUILD_FINAL.md: /root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/chains/a4/BUILD_FINAL.md
- CHECK.md: /root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/chains/a4/CHECK.md
- CHECK_PROMPT.md: /root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/chains/a4/CHECK_PROMPT.md
- FIX1_FINAL.md: /root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/chains/a4/FIX1_FINAL.md
- FIX_BRIEF.md: /root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/chains/a4/FIX_BRIEF.md
- REPORT.md: /root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/chains/a4/REPORT.md
- REVIEW.md: /root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/chains/a4/REVIEW.md
- REVIEW_PROMPT.md: /root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/chains/a4/REVIEW_PROMPT.md

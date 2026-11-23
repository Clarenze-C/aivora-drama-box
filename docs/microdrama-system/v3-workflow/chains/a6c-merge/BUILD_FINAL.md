**A6C MERGE: DONE** — report at `docs/microdrama-system/v3-workflow/a6c-merge-REPORT.md` (main checkout, not committed).

**What happened:**
- Merge `0edddf0` on `feat/v3-integrate2` (`9757d42` + `faffa8d`, base `e871e2e`), tree clean, not pushed.
- One conflict, exactly as predicted: the module docstring in `notifications/sender.py`, where both sides had rewritten the ambiguous-retry sentence. Resolved by keeping both — #475's persistent-duplicate-flag text plus A6c's non-consuming-refusal text. No code line needed manual resolution: v3-cards' `claim_next` and A6c's `persist_outcome`/`_defer_refusal` hunks edit disjoint regions and compose (multiple flagged rows are legal since `0070` dropped the partial unique index).
- `transport.py` auto-merge verified: both A6c's `consumes_attempt` field and C10's `ok is not True` check present.

**Tests (offline env, basetemp per rules):**
- Both red→green tests: **2 passed**
- All six sender/transport-importing test files: **95 passed**
- `make lint`: clean (712 files formatted)
- `tests/unit`: **3352 passed** (1:01:19)
- `tests/integration/v3` + `tests/contract`: **1056 passed** (20:26) — AT-8 wasn't even red, so no waiver needed

**AT-1…AT-4: all PASS.** NEEDS RULING: none. No fix commits.

One operational note, also in the report: the background wrapper around the sweep was killed twice at its 10-minute default time limit, but the `systemd-run` transient service it launched survived both kills — the suites ran to completion uninterrupted, and the counts above are the finished runs.

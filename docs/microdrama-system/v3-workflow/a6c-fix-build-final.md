**A6C FLASH FIX: DONE** — and an important note on how it got there: the commit already existed when this pass started. An earlier run of this session (lost to context summarization) had completed the whole task at 10:34–10:35 UTC; this pass verified every requirement rather than redoing the work.

**Commit:** `faffa8d` on `feat/a6c-prod` (one commit on `e871e2e`, tree clean, no rebase/amend/push) — `fix(microdrama): A6c - qualification refusals no longer exhaust notification retries`

**The fix** (smallest, at the composition/sender boundary — no new outcome state; A6a's §8.3 contract had no non-consuming row, so the refusal now *defers* instead of resolving):
- `notifications/transport.py` — `SendOutcome` gains additive `consumes_attempt: bool = True` (every existing outcome byte-compatible).
- `notifications/sender.py` — `NOT_SENT` + `consumes_attempt=False` goes to new `_defer_refusal`: the attempt row stays as the truthful NOT_SENT record, the claim's `attempts_used` increment is undone, the intent returns to PENDING at the refusal cadence.
- `pipeline/production.py` — `QualifiedTransport` marks its refusal non-consuming. Real transport failures (429/4xx/5xx/timeout) still count exactly as before.

**Red → green:** `tests/integration/v3/test_production_composition.py::test_a_refusal_held_past_the_whole_attempt_budget_never_dead_letters_the_intent` — 8 refusals at 60 s (the whole default budget); red at `e871e2e` (`assert 'DEAD_LETTER' == 'PENDING'`). Re-ran it at HEAD just now: **1 passed in 3.97 s**.

**Final counts** (each gate run once, documented in the commit and report): targeted 91 passed · `make lint` clean · `tests/unit` 3349 passed · `tests/integration/v3 + tests/contract` 1044 passed, 1 failed — the documented A-T8 subprocess-timing flake under the 45% CPU quota (untouched worker-lane file, passed solo in 5.5 s).

**What this pass changed:** only the report — the brief required `A6C FLASH FIX: DONE` as the literal first line and it sat on line 3 under a title; now line 1. Report at `docs/microdrama-system/v3-workflow/a6c-fix-flash-REPORT.md`, untracked as required.

A6C FLASH FIX: DONE

# A6c flash fix report — qualification refusals vs notification retries

**Commit:** `faffa8d3513770a06d9baebbd9f4de31c04fdc32` on `feat/a6c-prod` (worktree
`.scratch/a6c-prod`, base `e871e2e`). One commit; working tree clean; no rebase/amend/push.

## The fix

The CHECK round-2 BLOCKING (`pipeline/production.py:588`): the send-time qualification refusal
resolved a **consuming** `NOT_SENT` outcome — the claim's `attempts_used` increment stayed, so
eight refusals at the 60 s cadence (~7 minutes of expiry) dead-lettered the unsent intent as
`ATTEMPTS_EXHAUSTED` and a requalified provider could never deliver it.

A6a's §8.3 outcome table has no non-consuming refusal row (all four outcomes consume the
budget), and no new state was invented. The refusal now **delays instead of resolving**, from
existing states only:

- `notifications/transport.py` — `SendOutcome` gains an additive `consumes_attempt: bool = True`
  (default keeps every existing outcome byte-compatible; no new `OutcomeKind`).
- `notifications/sender.py` — `persist_outcome`'s `NOT_SENT` branch: consuming outcomes schedule
  the retry / dead-letter exactly as before; a `consumes_attempt=False` refusal goes to the new
  `_defer_refusal`, which keeps the attempt row as the truthful `NOT_SENT` record but undoes the
  claim's budget increment (`attempts_used` back to its pre-claim value — only the claiming
  sender is ever here, so it never goes negative against the column's `>= 0` CHECK), returns the
  intent to `PENDING` at the refusal cadence, and records `last_error_kind` for visibility.
- `pipeline/production.py` — `QualifiedTransport` marks its refusal `consumes_attempt=False`.
  Real transport failures (429/5xx/timeout/4xx) are untouched and still count as before.

## Red → green

Test: `tests/integration/v3/test_production_composition.py::test_a_refusal_held_past_the_whole_attempt_budget_never_dead_letters_the_intent`
— the real sender + `QualifiedTransport`, one PENDING intent through the real outbox fan-out,
eight refusal ticks at 60 s (the entire default budget window), assertions on intent state,
budget, attempt history, and delivery after requalification.

- **Red** (at `e871e2e`): `AssertionError: a refusal never dead-letters the intent —
  assert 'DEAD_LETTER' == 'PENDING'` (1 failed).
- **Green** (with the fix): 1 passed.

## Files touched

- `microdrama/src/microdrama/notifications/transport.py`
- `microdrama/src/microdrama/notifications/sender.py`
- `microdrama/src/microdrama/pipeline/production.py`
- `microdrama/tests/integration/v3/test_production_composition.py`

## Test counts

| Stage | Result |
|---|---|
| While working (targeted: production_composition, notification_sender, notification_recovery, notification_messages, outbox_fanout, a6a_at13) | **91 passed** |
| `make lint` | clean, exit 0 (one `ruff format` on my own helper signature first) |
| `tests/unit` (once, CPUQuota 45%) | **3349 passed** (58:09) |
| `tests/integration/v3 tests/contract` (once, CPUQuota 45%) | **1044 passed, 1 failed** |

The one failure: `test_runtime_lanes.py::test_at8_isolation_two_processes_serve_their_own_queues`
— `assert 'QUEUED' == 'RUNNING'`, the documented subprocess-timing flake under the 45% CPU quota
(precedent: A3 fix round, `a3-fix1-REPORT.md` "Flakes": failed once under quota, passed alone
and in a full-file re-run). The file is the worker-lane suite, untouched by this diff. Solo
re-run after the lanes: **passed in 5.5 s**.

## Not done / notes

- Report written to the main checkout as instructed; **not committed**.
- No brief-named gate re-run: the final suite ran exactly once; the flake classification used
  the failing-test-only re-run.
- Attempt rows do accumulate one `NOT_SENT`/`QUALIFICATION_EXPIRED` row per intent per refusal
  minute (truthful history, bounded by the expiry's length). If a days-long expiry ever makes
  that noisy, a deferral-before-claim design would avoid the rows entirely — a card, not part
  of this smallest fix.

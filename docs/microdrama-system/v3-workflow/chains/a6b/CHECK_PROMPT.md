# Check of fixes: dramabox-a6b

A fix round ran for the findings listed below. This is NOT a fresh review: you check ONLY
whether each listed finding is resolved by the fix diff `01050586d3...f7b813af26`
(read-only; the working directory is the build's worktree).

Findings to check:

```
- [BLOCKING][prod] microdrama/src/microdrama/scheduling/service.py:1297 — A persisted pod ID bypasses ensure_pod, including verification and activation; recovery after binding but before verification can dispatch paid renders against an unverified CLAIMED lease.
- [BLOCKING][prod] microdrama/src/microdrama/scheduling/service.py:1307 — Dispatch still recomputes attempts_used + 1; if a takeover commits attempt 1 between the pending scan and this read, the previous holder dispatches attempt 2 instead of reusing the original identity.
- [BLOCKING][prod] microdrama/src/microdrama/scheduling/service.py:377 — GPU, worker and LLM recovery adapters omit ownership guards; losing the singleton during recovery allows subsequent cleanup or reconciliation actions to start.
- [BLOCKING][prod] microdrama/src/microdrama/rendering/janitor.py:242 — Phase guards leave billing-ingestion, unbound-hold and terminal-settlement loops without per-item checks; ownership lost during one item does not stop later items.
- [BLOCKING][prod] microdrama/src/microdrama/scheduling/service.py:469 — Recovery unconditionally marks returned summaries COMPLETED, including nonzero failures, and discards item errors; unfinished work loses its retry obligation and the tick can report SUCCEEDED.
- [BLOCKING][prod] microdrama/src/microdrama/scheduling/service.py:397 — _render_poll_sweep never populates report.actions["w05"]; every render-poll recovery raises KeyError after sweeping, leaving the intent retryable and repeatedly failing subsequent ticks.
- [BLOCKING][prod] microdrama/src/microdrama/scheduling/metrics.py:44 — Approval selection differs from A4’s authoritative reader: it orders by timestamps and removes superseded decisions before selecting. It can resurrect older approvals or select the wrong decision, corrupting SLO and buffer counts.
- [BLOCKING][prod] microdrama/src/microdrama/scheduling/service.py:1514 — LLM outcomes VANISHED_UNKNOWN and UNREACHABLE are marked COMPLETED, while recognized terminal outcomes never enter tick errors; unresolved reconciliation can therefore produce successful health instead of the required failure classification.
- [BLOCKING][prod] microdrama/src/microdrama/scheduling/service.py:233 — Ownership is not checked after the final action; losing the lock during that action still closes SUCCEEDED and can overwrite the successor tick’s orphan-abort status.
- [BLOCKING][prod] microdrama/src/microdrama/scheduling/service.py:1555 — Buffer measurement uses the execution date instead of the claimed summary date; Wednesday-before-09:00 catch-up emits Tuesday’s summary with Wednesday’s buffer boundary, changing counts and alerts contrary to the claimed-date contract.
```

Verify evidence from the fix round (tail of the verify log):

```

$ cd microdrama && env MICRODRAMA_EXECUTION_MODE=OFFLINE_MOCK MICRODRAMA_PAID_REQUESTS_ENABLED=false MICRODRAMA_CLOUD_RESOURCES_ENABLED=false MICRODRAMA_PUBLIC_ACTIONS_ENABLED=false PATH=/usr/sbin:$PATH .venv/bin/python -m pytest -q -p no:cacheprovider --basetemp=/tmp/claude-0/a6b-chain-verify-unit-basetemp tests/unit
........................................................................ [  2%]
........................................................................ [  4%]
........................................................................ [  6%]
........................................................................ [  8%]
........................................................................ [ 11%]
........................................................................ [ 13%]
........................................................................ [ 15%]
........................................................................ [ 17%]
........................................................................ [ 19%]
........................................................................ [ 22%]
........................................................................ [ 24%]
........................................................................ [ 26%]
........................................................................ [ 28%]
........................................................................ [ 30%]
........................................................................ [ 33%]
........................................................................ [ 35%]
........................................................................ [ 37%]
........................................................................ [ 39%]
........................................................................ [ 41%]
........................................................................ [ 44%]
........................................................................ [ 46%]
........................................................................ [ 48%]
........................................................................ [ 50%]
........................................................................ [ 53%]
........................................................................ [ 55%]
........................................................................ [ 57%]
........................................................................ [ 59%]
........................................................................ [ 61%]
........................................................................ [ 64%]
........................................................................ [ 66%]
........................................................................ [ 68%]
........................................................................ [ 70%]
........................................................................ [ 72%]
........................................................................ [ 75%]
........................................................................ [ 77%]
........................................................................ [ 79%]
........................................................................ [ 81%]
........................................................................ [ 83%]
........................................................................ [ 86%]
........................................................................ [ 88%]
........................................................................ [ 90%]
........................................................................ [ 92%]
........................................................................ [ 94%]
........................................................................ [ 97%]
........................................................................ [ 99%]
....................                                                     [100%]
=============================== warnings summary ===============================
tests/unit/budget/test_t045_invoice_period.py::test_billed_zero_matches_an_empty_query_after_the_lag
  /root/AIVORA/drama-box/.scratch/a6b-scheduler/microdrama/.venv/lib/python3.13/site-packages/pydantic/main.py:520: UserWarning: Pydantic serializer warnings:
    PydanticSerializationUnexpectedValue(Expected `enum` - serialized value may not be as expected [field_name='result_state', input_value='EMPTY', input_type=str])
    return self.__pydantic_serializer__.to_python(

tests/unit/editing/test_creative_derivatives.py::test_poster_asset_persists_lineage_replays_and_projects_into_gate2
  /root/AIVORA/drama-box/.scratch/a6b-scheduler/microdrama/.venv/lib/python3.13/site-packages/pydantic/main.py:520: UserWarning: Pydantic serializer warnings:
    PydanticSerializationUnexpectedValue(Expected `ReleaseSlotPlan` - serialized value may not be as expected [field_name='release_scope', input_value={'slot': {'series_id': UU...'capability_version': 1}, input_type=dict])
    PydanticSerializationUnexpectedValue(Expected `QASummary` - serialized value may not be as expected [field_name='qa', input_value={'blocking_finding_ids': ...ETIC: 'FAKE_SYNTHETIC'>}, input_type=dict])
    return self.__pydantic_serializer__.to_python(

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
3260 passed, 2 warnings in 3771.59s (1:02:51)
[exit 0]

$ cd microdrama && env MICRODRAMA_EXECUTION_MODE=OFFLINE_MOCK MICRODRAMA_PAID_REQUESTS_ENABLED=false MICRODRAMA_CLOUD_RESOURCES_ENABLED=false MICRODRAMA_PUBLIC_ACTIONS_ENABLED=false PATH=/usr/sbin:$PATH .venv/bin/python -m pytest -q -p no:cacheprovider --basetemp=/tmp/claude-0/a6b-chain-verify-basetemp tests/integration/v3 tests/contract
........................................................................ [  8%]
........................................................................ [ 16%]
........................................................................ [ 24%]
........................................................................ [ 32%]
........................................................................ [ 40%]
........................................................................ [ 48%]
........................................................................ [ 57%]
........................................................................ [ 65%]
........................................................................ [ 73%]
........................................................................ [ 81%]
........................................................................ [ 89%]
........................................................................ [ 97%]
...................                                                      [100%]
883 passed in 943.11s (0:15:43)
[exit 0]
```

Report a finding ONLY if:

- a listed finding is NOT resolved by the fix diff (repeat its line, with what still
  fails), or
- the fix diff itself introduced a new defect (a new line, tagged as usual).

Anything else you notice is out of scope here; it becomes a card, not a round.

Severity and scope tags: `[BLOCKING]` = shipped code loses work, gives wrong results, or
breaks a stated rule of the brief; `[SHOULD-FIX]` = real but survivable; `[NIT]` = style;
`[prod]` = shipped code, `[test]` = tests and fixtures.

Output format — EXACTLY this, and nothing after the findings:

```
VERDICT: GO
FINDINGS:
- [BLOCKING][prod] path/to/file.py:120 — what is wrong; how it fails
```

or:

```
VERDICT: GO
FINDINGS: none
```

VERDICT is GO or NO-GO. NO-GO only when at least one `[BLOCKING][prod]` finding is listed.

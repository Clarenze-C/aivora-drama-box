# Check of fixes: dramabox-a6c

A fix round ran for the findings listed below. This is NOT a fresh review: you check ONLY
whether each listed finding is resolved by the fix diff `1b09b8c4cc...e871e2e9e8`
(read-only; the working directory is the build's worktree).

Findings to check:

```
- [BLOCKING][prod] microdrama/src/microdrama/pipeline/production.py:389 — The production worker claims all three queues with an empty handler map; existing V1 jobs, including jobs its scheduler enqueues, permanently fail with NO_HANDLER instead of remaining pending.
- [BLOCKING][prod] microdrama/src/microdrama/pipeline/production.py:527 — Qualification expiry raises an exception that NotificationSender classifies as AMBIGUOUS; two refusals dead-letter an unsent notification, preventing delivery after requalification.
- [BLOCKING][prod] microdrama/src/microdrama/pipeline/production.py:254 — The migration check only detects missing versions; with MICRODRAMA_SKIP_MIGRATE=1, unknown newer migrations and changed checksums pass, allowing production roles to start against an incompatible schema.
- [BLOCKING][prod] microdrama/src/microdrama/config.py:84 — The expected gateway policy identity defaults to None, disabling identity verification; a healthy gateway with a changed policy passes startup while the qualification hash remains unchanged, violating A0 §5.7.
```

Verify evidence from the fix round (tail of the verify log):

```
........................................................................ [ 49%]
........................................................................ [ 51%]
........................................................................ [ 53%]
........................................................................ [ 55%]
........................................................................ [ 58%]
........................................................................ [ 60%]
........................................................................ [ 62%]
........................................................................ [ 64%]
........................................................................ [ 66%]
........................................................................ [ 68%]
........................................................................ [ 70%]
........................................................................ [ 73%]
........................................................................ [ 75%]
........................................................................ [ 77%]
........................................................................ [ 79%]
........................................................................ [ 81%]
........................................................................ [ 83%]
........................................................................ [ 85%]
........................................................................ [ 88%]
........................................................................ [ 90%]
........................................................................ [ 92%]
........................................................................ [ 94%]
........................................................................ [ 96%]
........................................................................ [ 98%]
.....................................                                    [100%]
=============================== warnings summary ===============================
tests/unit/budget/test_t045_invoice_period.py::test_billed_zero_matches_an_empty_query_after_the_lag
  /root/AIVORA/drama-box/.scratch/a6c-prod/microdrama/.venv/lib/python3.13/site-packages/pydantic/main.py:520: UserWarning: Pydantic serializer warnings:
    PydanticSerializationUnexpectedValue(Expected `enum` - serialized value may not be as expected [field_name='result_state', input_value='EMPTY', input_type=str])
    return self.__pydantic_serializer__.to_python(

tests/unit/editing/test_creative_derivatives.py::test_poster_asset_persists_lineage_replays_and_projects_into_gate2
  /root/AIVORA/drama-box/.scratch/a6c-prod/microdrama/.venv/lib/python3.13/site-packages/pydantic/main.py:520: UserWarning: Pydantic serializer warnings:
    PydanticSerializationUnexpectedValue(Expected `ReleaseSlotPlan` - serialized value may not be as expected [field_name='release_scope', input_value={'slot': {'series_id': UU...'capability_version': 1}, input_type=dict])
    PydanticSerializationUnexpectedValue(Expected `QASummary` - serialized value may not be as expected [field_name='qa', input_value={'blocking_finding_ids': ...ETIC: 'FAKE_SYNTHETIC'>}, input_type=dict])
    return self.__pydantic_serializer__.to_python(

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
3349 passed, 2 warnings in 3540.10s (0:59:00)
[exit 0]

$ cd microdrama && env MICRODRAMA_EXECUTION_MODE=OFFLINE_MOCK MICRODRAMA_PAID_REQUESTS_ENABLED=false MICRODRAMA_CLOUD_RESOURCES_ENABLED=false MICRODRAMA_PUBLIC_ACTIONS_ENABLED=false PATH=/usr/sbin:$PATH .venv/bin/python -m pytest -q -p no:cacheprovider --basetemp=/tmp/claude-0/a6c-chain-verify-pipeline-basetemp tests/integration/pipeline
.....................................................                    [100%]
53 passed in 723.72s (0:12:03)
[exit 0]

$ cd microdrama && env MICRODRAMA_EXECUTION_MODE=OFFLINE_MOCK MICRODRAMA_PAID_REQUESTS_ENABLED=false MICRODRAMA_CLOUD_RESOURCES_ENABLED=false MICRODRAMA_PUBLIC_ACTIONS_ENABLED=false PATH=/usr/sbin:$PATH make v3-pilot
.venv/bin/python -m microdrama.pipeline.v3_pilot
[v3-pilot] microdrama V3 shell pilot — OFFLINE_MOCK, test handlers
[v3-pilot] season       {"ok": true, "season_id": "d3e4e4f8-8e93-5db3-b52a-3679dd833b10"} (HUMAN)
[v3-pilot] story_lock   {"ok": true, "action": "APPROVE", "episodes_created": 4} (HUMAN)
[v3-pilot] enqueue      {"ok": true, "jobs": 4} (auto)
[v3-pilot] workers      {"ok": true} (auto)
[v3-pilot] jobs         {"ok": true, "succeeded": 4, "failed": 0, "other": 0} (auto)
[v3-pilot] scheduler    {"ok": true} (auto)
[v3-pilot] outbox       {"ok": true, "dispatched": 24, "intents": 1, "delivered": 1} (auto)
/root/AIVORA/drama-box/.scratch/a6c-prod/microdrama/.venv/lib/python3.13/site-packages/fastapi/testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
  from starlette.testclient import TestClient as TestClient  # noqa
[v3-pilot] shell        {"ok": true, "home_status": 200, "progress_status": 200} (auto)
[v3-pilot] done: 8 stages, 0 failed
[exit 0]

$ cd microdrama && env MICRODRAMA_EXECUTION_MODE=OFFLINE_MOCK MICRODRAMA_PAID_REQUESTS_ENABLED=false MICRODRAMA_CLOUD_RESOURCES_ENABLED=false MICRODRAMA_PUBLIC_ACTIONS_ENABLED=false PATH=/usr/sbin:$PATH .venv/bin/python -m pytest -q -p no:cacheprovider --basetemp=/tmp/claude-0/a6c-chain-verify-basetemp tests/integration/v3 tests/contract
........................................................................ [  6%]
........................................................................ [ 13%]
........................................................................ [ 20%]
........................................................................ [ 27%]
........................................................................ [ 34%]
........................................................................ [ 41%]
........................................................................ [ 48%]
........................................................................ [ 55%]
........................................................................ [ 62%]
........................................................................ [ 68%]
........................................................................ [ 75%]
........................................................................ [ 82%]
........................................................................ [ 89%]
........................................................................ [ 96%]
....................................                                     [100%]
1044 passed in 1138.48s (0:18:58)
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

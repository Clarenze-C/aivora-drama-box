# Check of fixes: dramabox-b2

A fix round ran for the findings listed below. This is NOT a fresh review: you check ONLY
whether each listed finding is resolved by the fix diff `5986b2efd7...c93e464a67`
(read-only; the working directory is the build's worktree).

Findings to check:

```
- [BLOCKING][prod] microdrama/src/microdrama/api/serve.py:65 — The staging app drops the composed B2 services. Intake, reopen, and LOCK decision routes are absent from the running app.
- [BLOCKING][prod] microdrama/src/microdrama/pipeline/handlers.py:648 — The staging worker creates a private, unscripted fake gateway. Calls stay at `ACCEPTED` without a result, so Mode B cannot produce proposals or open LOCK through the normal worker.
- [BLOCKING][prod] microdrama/src/microdrama/core/jobs.py:1552 — The operator’s existing Retry path bypasses the B2 replacement helper. It reuses the failed generation’s LLM call IDs and drops `causation_id`, so it can replay invalid output and loses the notes on a Revise retry.
- [BLOCKING][prod] microdrama/src/microdrama/story_v3/commands.py:281 — Reopen accepts any historical Reject and checks only four active job states. After Reject → Reopen → Revise, a failed or unreconciled regeneration lets the operator reopen and approve the old round before the required work completes.
- [BLOCKING][prod] microdrama/src/microdrama/story_v3/propose.py:327 — LOCK Revise commits and closes the activation with note keys such as `Raise Stakes` or with 17 distinct notes. The regenerated round cannot save either input because `revision_note_refs` requires identifier syntax and caps the list at 16.
- [BLOCKING][prod] microdrama/src/microdrama/story_v3/propose.py:149 — The Revise prompt drops the recorded proposal targets. A note such as “keep this ending” reaches the model without identifying the proposal or ending it applies to.
- [BLOCKING][prod] microdrama/src/microdrama/story_v3/propose.py:138 — Two identical proposal bodies pass validation because the handler gives each slot a different UUID. LOCK opens even though the operator has only one distinct option.
- [BLOCKING][prod] microdrama/src/microdrama/pipeline/handlers.py:661 — The composed handler always supplies `None` as the comparator corpus. Every proposal screens as `UNKNOWN`, so even a match against the configured mock corpus cannot trigger the required repair.
- [BLOCKING][prod] microdrama/src/microdrama/story_v3/propose.py:197 — The handler resolves the code’s prompt version and discards the resolved hash. A queued job can render a different version or hash from its persisted `prompt_ref`, breaking OB-3 replay.
- [BLOCKING][prod] microdrama/src/microdrama/pipeline/handlers.py:645 — The proposal worker omits the V3 admission fence from `LlmStep`. If the content revision moves during an external wait, a late invalid result can start another model attempt for stale work before the completion fence runs.
- [BLOCKING][prod] microdrama/src/microdrama/core/jobs.py:1174 — `finish_in` bypasses the worker name-ownership check. A worker that loses its name lock after LLM settlement can still write the proposal and open LOCK while its old job lease remains unexpired.
- [BLOCKING][prod] microdrama/src/microdrama/review/v3_api.py:264 — The intake form generates a fresh idempotency key on every keyless POST. Resubmitting the same form after a lost response creates a second season and proposal job.
```

Verify evidence from the fix round (tail of the verify log):

```
........................................................................ [ 99%]
...                                                                      [100%]
=============================== warnings summary ===============================
tests/unit/budget/test_t045_invoice_period.py::test_billed_zero_matches_an_empty_query_after_the_lag
  /root/AIVORA/drama-box/.scratch/b2-intake/microdrama/.venv/lib/python3.13/site-packages/pydantic/main.py:520: UserWarning: Pydantic serializer warnings:
    PydanticSerializationUnexpectedValue(Expected `enum` - serialized value may not be as expected [field_name='result_state', input_value='EMPTY', input_type=str])
    return self.__pydantic_serializer__.to_python(

tests/unit/editing/test_creative_derivatives.py::test_poster_asset_persists_lineage_replays_and_projects_into_gate2
  /root/AIVORA/drama-box/.scratch/b2-intake/microdrama/.venv/lib/python3.13/site-packages/pydantic/main.py:520: UserWarning: Pydantic serializer warnings:
    PydanticSerializationUnexpectedValue(Expected `ReleaseSlotPlan` - serialized value may not be as expected [field_name='release_scope', input_value={'slot': {'series_id': UU...'capability_version': 1}, input_type=dict])
    PydanticSerializationUnexpectedValue(Expected `QASummary` - serialized value may not be as expected [field_name='qa', input_value={'blocking_finding_ids': ...ETIC: 'FAKE_SYNTHETIC'>}, input_type=dict])
    return self.__pydantic_serializer__.to_python(

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
3459 passed, 2 warnings in 3873.29s (1:04:33)
[exit 0]

$ cd microdrama && env MICRODRAMA_EXECUTION_MODE=OFFLINE_MOCK MICRODRAMA_PAID_REQUESTS_ENABLED=false MICRODRAMA_CLOUD_RESOURCES_ENABLED=false MICRODRAMA_PUBLIC_ACTIONS_ENABLED=false PATH=/usr/sbin:$PATH .venv/bin/python -m pytest -q -p no:cacheprovider --basetemp=/tmp/claude-0/b2-chain-verify-pipeline-basetemp tests/integration/pipeline
.....................................................                    [100%]
53 passed in 720.89s (0:12:00)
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
/root/AIVORA/drama-box/.scratch/b2-intake/microdrama/.venv/lib/python3.13/site-packages/fastapi/testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
  from starlette.testclient import TestClient as TestClient  # noqa
[v3-pilot] shell        {"ok": true, "home_status": 200, "progress_status": 200} (auto)
[v3-pilot] done: 8 stages, 0 failed
[exit 0]

$ cd microdrama && env MICRODRAMA_EXECUTION_MODE=OFFLINE_MOCK MICRODRAMA_PAID_REQUESTS_ENABLED=false MICRODRAMA_CLOUD_RESOURCES_ENABLED=false MICRODRAMA_PUBLIC_ACTIONS_ENABLED=false PATH=/usr/sbin:$PATH make pilot
.venv/bin/python -m microdrama.pipeline.demo
[mock] microdrama offline pilot demo — OFFLINE_MOCK, all providers fake
[mock] W01   research               OK       (auto)
[mock] GATE1 season_approval        APPROVED (HUMAN)
[mock] W02   compile_season         OK       (auto)
[mock] W03   write_episode          OK       (auto)
[mock] W04   prepare_references     OK       (auto)
[mock] W05   render_shots           OK       (auto)
[mock] W06   assemble_and_variants  OK       (auto)
[mock] W07   qa                     GREEN_WITH_UNKNOWNS (auto)
[mock] W08   gate2_approval         APPROVED (HUMAN)
[mock] W09   publish                OK       (auto)
[mock] W10   community_and_membership OK       (auto)
[mock] W11   analytics              OK       (auto)
[mock] W12   janitors               OK       (auto)
[mock] media exported: 16 file(s) -> out/pilot-demo/media
[mock] report: out/pilot-demo/run-report.json
[mock] settled micro-usd: 303000 (fake providers; no real money)
[exit 0]

$ cd microdrama && env MICRODRAMA_EXECUTION_MODE=OFFLINE_MOCK MICRODRAMA_PAID_REQUESTS_ENABLED=false MICRODRAMA_CLOUD_RESOURCES_ENABLED=false MICRODRAMA_PUBLIC_ACTIONS_ENABLED=false PATH=/usr/sbin:$PATH .venv/bin/python -m pytest -q -p no:cacheprovider --basetemp=/tmp/claude-0/b2-chain-verify-basetemp tests/integration/v3 tests/contract
........................................................................ [  5%]
........................................................................ [ 11%]
........................................................................ [ 17%]
........................................................................ [ 23%]
........................................................................ [ 29%]
........................................................................ [ 35%]
........................................................................ [ 41%]
........................................................................ [ 47%]
........................................................................ [ 53%]
........................................................................ [ 59%]
........................................................................ [ 65%]
........................................................................ [ 71%]
........................................................................ [ 77%]
........................................................................ [ 83%]
........................................................................ [ 89%]
........................................................................ [ 95%]
...................................................                      [100%]
1203 passed in 1284.39s (0:21:24)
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

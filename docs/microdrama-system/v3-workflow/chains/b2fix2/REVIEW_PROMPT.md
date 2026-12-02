# Check of fixes: dramabox-b2fix2

A second, scoped fix round ran for the six findings below. They are the ones Codex's check of chain `dramabox-b2`
left open (`chains/b2/CHECK.md`). This is NOT a fresh review. Check ONLY whether each listed finding is resolved by
the fix diff `c93e464a67...b5f15a43a1`. The diff is read-only, and the working directory is the build's worktree. The fix
brief is `/root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/b2-fix2-build-brief.md`. It states what "fixed" means for each finding, including the Opus ruling on F5: the 16-note cap
is enforced at the Revise command.

Findings to check:

```
- [BLOCKING][prod] microdrama/src/microdrama/pipeline/handlers.py:648 — The gateway still keeps results in worker-local memory. If the staging worker restarts after submitting a proposal call, the replacement worker cannot poll the result. The job enters `NEEDS_RECONCILIATION` and LOCK stays closed.
- [BLOCKING][prod] microdrama/src/microdrama/pipeline/handlers.py:673 — The new admission fence also runs before polling an existing call. When the content revision moves during the wait, the worker cancels the job before collecting the result, leaving the provider operation `SUBMITTED` and its result unsettled.
- [BLOCKING][prod] microdrama/src/microdrama/pipeline/mocks.py:131 — The mock reads the first episode-count phrase anywhere in the request. A valid intake idea containing `requested episode count: 20` with a selected count of 24 produces two 20-episode proposals on all three attempts. The job fails and LOCK stays closed.
- [BLOCKING][prod] microdrama/src/microdrama/pipeline/mocks.py:134 — The two default staging proposals share the same premise, escalation, and ending. Slot numbers make their hashes differ, so LOCK opens with only one substantive option.
- [BLOCKING][prod] microdrama/src/microdrama/story_v3/propose.py:198 — A Revise with 17 notes now completes, but the saved round drops the 17th note reference. Normalized keys such as `raise-stakes` also fail to identify the stored `Raise Stakes` note by its key.
- [BLOCKING][prod] microdrama/src/microdrama/story_v3/propose.py:309 — A targeted Revise call already frozen before the fix re-renders with new target text under the same prompt pin and logical call ID. The request hash changes, so replay fails before polling the existing call.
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
3459 passed, 2 warnings in 3753.84s (1:02:33)
[exit 0]

$ cd microdrama && env MICRODRAMA_EXECUTION_MODE=OFFLINE_MOCK MICRODRAMA_PAID_REQUESTS_ENABLED=false MICRODRAMA_CLOUD_RESOURCES_ENABLED=false MICRODRAMA_PUBLIC_ACTIONS_ENABLED=false PATH=/usr/sbin:$PATH .venv/bin/python -m pytest -q -p no:cacheprovider --basetemp=/tmp/claude-0/b2fix2-chain-verify-pipeline-basetemp tests/integration/pipeline
.....................................................                    [100%]
53 passed in 684.70s (0:11:24)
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

$ cd microdrama && env MICRODRAMA_EXECUTION_MODE=OFFLINE_MOCK MICRODRAMA_PAID_REQUESTS_ENABLED=false MICRODRAMA_CLOUD_RESOURCES_ENABLED=false MICRODRAMA_PUBLIC_ACTIONS_ENABLED=false PATH=/usr/sbin:$PATH .venv/bin/python -m pytest -q -p no:cacheprovider --basetemp=/tmp/claude-0/b2fix2-chain-verify-basetemp tests/integration/v3 tests/contract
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
........................................................................ [ 82%]
........................................................................ [ 88%]
........................................................................ [ 94%]
...............................................................          [100%]
1215 passed in 1262.31s (0:21:02)
[exit 0]
```

Report a finding ONLY if:

- a listed finding is NOT resolved by the fix diff (repeat its line, with what still fails), or
- the fix diff itself introduced a new defect (a new line, tagged as usual).

Anything else you notice is out of scope here; it becomes a card, not a round.

Severity and scope tags:
- `[BLOCKING]` = shipped code loses work, gives wrong results, or breaks a stated rule of the brief;
- `[SHOULD-FIX]` = real but survivable;
- `[NIT]` = style;
- `[prod]` = shipped code;
- `[test]` = tests and fixtures.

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

# Check of fixes: dramabox-b4

A fix round ran for the findings listed below. This is NOT a fresh review: you check ONLY
whether each listed finding is resolved by the fix diff `8ebf1c8114...73cd50e5e1`
(read-only; the working directory is the build's worktree).

Findings to check:

```
- [BLOCKING][prod] microdrama/src/microdrama/llm/step.py:71 — A `PROVIDER_RATE_LIMITED` refusal falls back to `QUOTA_UNREADABLE` and projects `WAITING_QUOTA`. B-T6 explicitly requires `WAITING_PROVIDER`, and the mapped test exercises a connection failure.
- [BLOCKING][prod] microdrama/src/microdrama/pipeline/handlers.py:138 — A crash after the composed gateway accepts a call but before the worker records `SUBMITTED` makes recovery report `NOT_FOUND`. The replacement submits the already accepted call again, violating B-T6’s single-call guarantee.
- [BLOCKING][prod] microdrama/src/microdrama/story_v3/plan_episode.py:350 — Turning the critic off while its call is in flight skips settlement. `finish_in` returns `NEEDS_RECONCILIATION`, but the handler ignores that result and commits the pack, continuity and report as current.
- [BLOCKING][prod] microdrama/src/microdrama/story_v3/episode_join.py:150 — The ledger counts any `SUCCEEDED` job as complete without checking its documents. An operator can resolve a job as `SUCCEEDED` through reconciliation without installing its pack, continuity or report, and a sibling can then enqueue the season critic with that member missing.
- [BLOCKING][prod] microdrama/src/microdrama/story_v3/plan_episode.py:475 — Completion checks the season revision but never rechecks the predecessor used to assemble the candidate. Adjacent members in a scoped round can both succeed while the later pack’s recap and continuity still use the predecessor version that the same round superseded.
- [BLOCKING][prod] microdrama/src/microdrama/story_v3/prompts_b4.py:624 — The frozen critic schema accepts a `MINOR` finding with empty target and evidence. Report validation then raises during completion, failing the job immediately and bypassing the three-attempt repair ladder.
- [BLOCKING][prod] microdrama/src/microdrama/story_v3/episode_assembly.py:168 — The cast index rejects a location key that matches a cast key even though the fields resolve separately. A valid proposal with a character named `market-row` passes Bible generation, then episode one fails before any call because the offline Bible uses `market-row` for its location.
- [BLOCKING][prod] microdrama/src/microdrama/story_v3/episode_critic.py:365 — Whitespace-only dialogue passes the TH, EN and ZH checks. A translator can return a Chinese line containing only a space and the handler will persist it as complete.
- [BLOCKING][prod] microdrama/src/microdrama/story_v3/propose.py:255 — Identical proposals titled `Proposal` and `Proposal I` are accepted as distinct because the optional ordinal changes the comparison shape. This regresses the base behavior and leaves the P0.5 title-decoration requirement unmet.
```

Verify evidence from the fix round (tail of the verify log):

```
tests/unit/editing/test_creative_derivatives.py::test_poster_asset_persists_lineage_replays_and_projects_into_gate2
  /root/AIVORA/drama-box/.scratch/b4-episode/microdrama/.venv/lib/python3.13/site-packages/pydantic/main.py:520: UserWarning: Pydantic serializer warnings:
    PydanticSerializationUnexpectedValue(Expected `ReleaseSlotPlan` - serialized value may not be as expected [field_name='release_scope', input_value={'slot': {'series_id': UU...'capability_version': 1}, input_type=dict])
    PydanticSerializationUnexpectedValue(Expected `QASummary` - serialized value may not be as expected [field_name='qa', input_value={'blocking_finding_ids': ...ETIC: 'FAKE_SYNTHETIC'>}, input_type=dict])
    return self.__pydantic_serializer__.to_python(

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
3484 passed, 2 warnings in 3890.47s (1:04:50)
[exit 0]

$ cd microdrama && env MICRODRAMA_EXECUTION_MODE=OFFLINE_MOCK MICRODRAMA_PAID_REQUESTS_ENABLED=false MICRODRAMA_CLOUD_RESOURCES_ENABLED=false MICRODRAMA_PUBLIC_ACTIONS_ENABLED=false PATH=/usr/sbin:$PATH .venv/bin/python -m pytest -q -p no:cacheprovider --basetemp=/tmp/claude-0/b4-chain-verify-pipeline-basetemp tests/integration/pipeline
.....................................................                    [100%]
53 passed in 760.33s (0:12:40)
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
/root/AIVORA/drama-box/.scratch/b4-episode/microdrama/.venv/lib/python3.13/site-packages/fastapi/testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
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

$ cd microdrama && env MICRODRAMA_EXECUTION_MODE=OFFLINE_MOCK MICRODRAMA_PAID_REQUESTS_ENABLED=false MICRODRAMA_CLOUD_RESOURCES_ENABLED=false MICRODRAMA_PUBLIC_ACTIONS_ENABLED=false PATH=/usr/sbin:$PATH .venv/bin/python -m pytest -q -p no:cacheprovider --basetemp=/tmp/claude-0/b4-chain-verify-basetemp tests/integration/v3 tests/contract
........................................................................ [  4%]
........................................................................ [  8%]
........................................................................ [ 12%]
........................................................................ [ 16%]
........................................................................ [ 20%]
........................................................................ [ 24%]
........................................................................ [ 28%]
........................................................................ [ 32%]
........................................................................ [ 36%]
........................................................................ [ 41%]
........................................................................ [ 45%]
........................................................................ [ 49%]
........................................................................ [ 53%]
........................................................................ [ 57%]
........................................................................ [ 61%]
........................................................................ [ 65%]
........................................................................ [ 69%]
........................................................................ [ 73%]
........................................................................ [ 77%]
........................................................................ [ 82%]
........................................................................ [ 86%]
........................................................................ [ 90%]
........................................................................ [ 94%]
........................................................................ [ 98%]
..........................                                               [100%]
1754 passed in 2071.33s (0:34:31)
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

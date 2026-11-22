# Review: dramabox-v3-cards

You are the reviewer for one build under the operator's round budget (2026-11-17). You get
exactly one review; there is no second full pass, so judge this diff as if it ships next.

Read-only review. Do not modify anything.

- The change to review is `git diff d62705efa4...HEAD` (ai-route passes `--base d62705efa4` and
  appends the diff line; the working directory is the build's worktree, HEAD is 72868ae67f).
- The contract is the build brief at /root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/v3-cards-build-brief.md — its acceptance tests above all, then its
  stated rules and file scope.
- Verify evidence from the build run (tail of the verify log):

```
  /root/AIVORA/drama-box/.scratch/v3-cards/microdrama/.venv/lib/python3.13/site-packages/pydantic/main.py:520: UserWarning: Pydantic serializer warnings:
    PydanticSerializationUnexpectedValue(Expected `enum` - serialized value may not be as expected [field_name='result_state', input_value='EMPTY', input_type=str])
    return self.__pydantic_serializer__.to_python(

tests/unit/editing/test_creative_derivatives.py::test_poster_asset_persists_lineage_replays_and_projects_into_gate2
  /root/AIVORA/drama-box/.scratch/v3-cards/microdrama/.venv/lib/python3.13/site-packages/pydantic/main.py:520: UserWarning: Pydantic serializer warnings:
    PydanticSerializationUnexpectedValue(Expected `ReleaseSlotPlan` - serialized value may not be as expected [field_name='release_scope', input_value={'slot': {'series_id': UU...'capability_version': 1}, input_type=dict])
    PydanticSerializationUnexpectedValue(Expected `QASummary` - serialized value may not be as expected [field_name='qa', input_value={'blocking_finding_ids': ...ETIC: 'FAKE_SYNTHETIC'>}, input_type=dict])
    return self.__pydantic_serializer__.to_python(

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
3347 passed, 2 warnings in 3548.05s (0:59:08)
[exit 0]

$ cd microdrama && env MICRODRAMA_EXECUTION_MODE=OFFLINE_MOCK MICRODRAMA_PAID_REQUESTS_ENABLED=false MICRODRAMA_CLOUD_RESOURCES_ENABLED=false MICRODRAMA_PUBLIC_ACTIONS_ENABLED=false PATH=/usr/sbin:$PATH .venv/bin/python -m pytest -q -p no:cacheprovider --basetemp=/tmp/claude-0/v3-cards-chain-verify-pipeline-basetemp tests/integration/pipeline
.....................................................                    [100%]
53 passed in 739.02s (0:12:19)
[exit 0]

$ cd microdrama && for i in $(seq 1 20); do env MICRODRAMA_EXECUTION_MODE=OFFLINE_MOCK MICRODRAMA_PAID_REQUESTS_ENABLED=false MICRODRAMA_CLOUD_RESOURCES_ENABLED=false MICRODRAMA_PUBLIC_ACTIONS_ENABLED=false PATH=/usr/sbin:$PATH .venv/bin/python -m pytest -q -p no:cacheprovider --basetemp=/tmp/claude-0/v3-cards-chain-verify-at8-basetemp tests/integration/v3/test_runtime_lanes.py::test_at8_isolation_two_processes_serve_their_own_queues || exit 1; done
.                                                                        [100%]
1 passed in 17.98s
.                                                                        [100%]
1 passed in 18.59s
.                                                                        [100%]
1 passed in 19.42s
.                                                                        [100%]
1 passed in 18.71s
.                                                                        [100%]
1 passed in 18.61s
.                                                                        [100%]
1 passed in 19.32s
.                                                                        [100%]
1 passed in 20.79s
.                                                                        [100%]
1 passed in 19.69s
.                                                                        [100%]
1 passed in 19.26s
.                                                                        [100%]
1 passed in 19.48s
.                                                                        [100%]
1 passed in 19.17s
.                                                                        [100%]
1 passed in 18.12s
.                                                                        [100%]
1 passed in 19.69s
.                                                                        [100%]
1 passed in 21.46s
.                                                                        [100%]
1 passed in 18.89s
.                                                                        [100%]
1 passed in 19.96s
.                                                                        [100%]
1 passed in 19.53s
.                                                                        [100%]
1 passed in 20.35s
.                                                                        [100%]
1 passed in 19.07s
.                                                                        [100%]
1 passed in 19.20s
[exit 0]

$ cd microdrama && env MICRODRAMA_EXECUTION_MODE=OFFLINE_MOCK MICRODRAMA_PAID_REQUESTS_ENABLED=false MICRODRAMA_CLOUD_RESOURCES_ENABLED=false MICRODRAMA_PUBLIC_ACTIONS_ENABLED=false PATH=/usr/sbin:$PATH .venv/bin/python -m pytest -q -p no:cacheprovider --basetemp=/tmp/claude-0/v3-cards-chain-verify-basetemp tests/integration/v3 tests/contract
........................................................................ [  7%]
........................................................................ [ 14%]
........................................................................ [ 21%]
........................................................................ [ 28%]
........................................................................ [ 35%]
........................................................................ [ 42%]
........................................................................ [ 49%]
........................................................................ [ 56%]
........................................................................ [ 63%]
........................................................................ [ 71%]
........................................................................ [ 78%]
........................................................................ [ 85%]
........................................................................ [ 92%]
........................................................................ [ 99%]
.....                                                                    [100%]
1013 passed in 1044.61s (0:17:24)
[exit 0]
```

Severity and scope tags (every finding carries both):

- `[BLOCKING]` — shipped code loses work, gives wrong results, or breaks a stated rule of
  the brief. Only these stop the ship.
- `[SHOULD-FIX]` — real, but survivable; it becomes a card, not a round.
- `[NIT]` — style or polish.
- `[prod]` — shipped code. `[test]` — tests and fixtures. A `[BLOCKING][test]` finding does
  NOT block; only `[BLOCKING][prod]` does.

Output format — EXACTLY this, and nothing after the findings:

```
VERDICT: GO
FINDINGS:
- [BLOCKING][prod] path/to/file.py:120 — what is wrong; how it fails
- [SHOULD-FIX][test] path/to/test_x.py:40 — what is missing
```

or, when nothing blocks and nothing needs a card:

```
VERDICT: GO
FINDINGS: none
```

VERDICT is GO or NO-GO. NO-GO only when at least one `[BLOCKING][prod]` finding is listed.
One line per finding; cite path and line; say what is wrong and how it fails.

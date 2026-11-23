# Review: dramabox-a6a

You are the reviewer for one build under the operator's round budget (2026-11-17). You get
exactly one review; there is no second full pass, so judge this diff as if it ships next.

Read-only review. Do not modify anything.

- The change to review is `git diff ec6b96ccc0...HEAD` (ai-route passes `--base ec6b96ccc0` and
  appends the diff line; the working directory is the build's worktree, HEAD is 73cc485150).
- The contract is the build brief at /root/AIVORA/drama-box/docs/microdrama-system/v3-workflow/a6a-build-brief.md — its acceptance tests above all, then its
  stated rules and file scope.
- Verify evidence from the build run (tail of the verify log):

```
........................................................................ [ 74%]
........................................................................ [ 76%]
........................................................................ [ 79%]
........................................................................ [ 81%]
........................................................................ [ 83%]
........................................................................ [ 85%]
........................................................................ [ 87%]
........................................................................ [ 90%]
........................................................................ [ 92%]
........................................................................ [ 94%]
........................................................................ [ 96%]
........................................................................ [ 98%]
.......................................                                  [100%]
=============================== warnings summary ===============================
tests/unit/budget/test_t045_invoice_period.py::test_billed_zero_matches_an_empty_query_after_the_lag
  /root/AIVORA/drama-box/.scratch/a6a-outbox/microdrama/.venv/lib/python3.13/site-packages/pydantic/main.py:520: UserWarning: Pydantic serializer warnings:
    PydanticSerializationUnexpectedValue(Expected `enum` - serialized value may not be as expected [field_name='result_state', input_value='EMPTY', input_type=str])
    return self.__pydantic_serializer__.to_python(

tests/unit/editing/test_creative_derivatives.py::test_poster_asset_persists_lineage_replays_and_projects_into_gate2
  /root/AIVORA/drama-box/.scratch/a6a-outbox/microdrama/.venv/lib/python3.13/site-packages/pydantic/main.py:520: UserWarning: Pydantic serializer warnings:
    PydanticSerializationUnexpectedValue(Expected `ReleaseSlotPlan` - serialized value may not be as expected [field_name='release_scope', input_value={'slot': {'series_id': UU...'capability_version': 1}, input_type=dict])
    PydanticSerializationUnexpectedValue(Expected `QASummary` - serialized value may not be as expected [field_name='qa', input_value={'blocking_finding_ids': ...ETIC: 'FAKE_SYNTHETIC'>}, input_type=dict])
    return self.__pydantic_serializer__.to_python(

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
3279 passed, 2 warnings in 3602.66s (1:00:02)
[exit 0]

$ cd microdrama && env MICRODRAMA_EXECUTION_MODE=OFFLINE_MOCK MICRODRAMA_PAID_REQUESTS_ENABLED=false MICRODRAMA_CLOUD_RESOURCES_ENABLED=false MICRODRAMA_PUBLIC_ACTIONS_ENABLED=false PATH=/usr/sbin:$PATH .venv/bin/python -m pytest -q -p no:cacheprovider --basetemp=/tmp/claude-0/a6a-chain-verify-basetemp tests/integration/v3 tests/contract
........................................................................ [  8%]
........................................................................ [ 16%]
........................................................................ [ 25%]
........................................................................ [ 33%]
.......................................................F................ [ 41%]
........................................................................ [ 50%]
........................................................................ [ 58%]
........................................................................ [ 67%]
........................................................................ [ 75%]
........................................................................ [ 83%]
........................................................................ [ 92%]
...................................................................      [100%]
=================================== FAILURES ===================================
___________ test_at8_isolation_two_processes_serve_their_own_queues ____________

db_dsn = 'user=microdrama dbname=md_t_ccd7bb4618c3 host=127.0.0.1 port=56437'
db = <microdrama.persistence.db.Database object at 0x76e231402150>
world = PipelineWorld(settings=Settings(execution_mode=<ExecutionMode.OFFLINE_MOCK: 'OFFLINE_MOCK'>, paid_requests_enabled=Fal...e object at 0x76e233dd0cd0>, v3_amendments=<microdrama.core.v3_amendments.V3AmendmentService object at 0x76e233d8d2e0>)
tmp_path = PosixPath('/tmp/claude-0/a6a-chain-verify-basetemp/test_at8_isolation_two_process0')

    def test_at8_isolation_two_processes_serve_their_own_queues(db_dsn, db, world, tmp_path) -> None:
        """A production handler sleeping 60 s cannot delay a publication job that is
        due now: a separate ``--queues publication`` process completes it in
        seconds, while the production job is still RUNNING inside its sleeper."""
        sleep_job = _enqueue(db, world, "at8.sleep.production", key="at8-iso-sleep")
        pub_job = _enqueue(db, world, "at8.ok.publication", key="at8-iso-pub")
        prod = _boot(
            db_dsn,
            str(tmp_path / "store"),
            "--queues",
            "production",
            "--name",
            "w-prod",
            env_extra={"MICRODRAMA_TEST_WORKER_SLEEP_MS": "60000"},
        )
        pub = _boot(db_dsn, str(tmp_path / "store"), "--queues", "publication", "--name", "w-pub")
        try:
            elapsed = _wait_status(db, pub_job, JobStatus.SUCCEEDED, timeout=30.0)
            assert elapsed < 30.0  # ≪ the 60 s production handler
>           assert _job(db, sleep_job)["status"] == JobStatus.RUNNING.value
E           AssertionError: assert 'QUEUED' == 'RUNNING'
E             
E             - RUNNING
E             + QUEUED

tests/integration/v3/test_runtime_lanes.py:138: AssertionError
=========================== short test summary info ============================
FAILED tests/integration/v3/test_runtime_lanes.py::test_at8_isolation_two_processes_serve_their_own_queues
1 failed, 858 passed in 761.82s (0:12:41)
[exit 1]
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

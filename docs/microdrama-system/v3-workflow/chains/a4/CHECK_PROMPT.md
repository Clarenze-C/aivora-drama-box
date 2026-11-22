# Check of fixes: dramabox-a4

A fix round ran for the findings listed below. This is NOT a fresh review: you check ONLY
whether each listed finding is resolved by the fix diff `ec6b96ccc0...a04b62c461`
(read-only; the working directory is the build's worktree).

Findings to check:

```
- [BLOCKING][prod] microdrama/src/microdrama/core/v3_amendments.py:865 — A season mark invokes the cascading season cancellation helper, cancelling jobs in unrelated episodes and extensions outside the confirmed closure; valid queued and running work is lost.
- [BLOCKING][prod] microdrama/src/microdrama/core/v3_amendments.py:729 — Publication invalidation excludes RETRY_WAIT posts, including definitive non-acceptance retries with no submitted_at or external_id; queued submissions retain retryable state after their approval is superseded.
- [BLOCKING][prod] microdrama/src/microdrama/core/v3_amendments.py:448 — An extension amendment marks and bumps both season and extension, but collects only extension approvals for supersession; the affected season’s approvals remain effective.
- [BLOCKING][prod] microdrama/src/microdrama/core/v3_amendments.py:857 — Cancellation sweeps follow scope order rather than global job-ID order; a multi-episode closure can lock a higher job ID before a lower one, violating binding LOCK-ORDER LO-1 and failing the enforced tracer.
```

Verify evidence from the fix round (tail of the verify log):

```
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
  /root/AIVORA/drama-box/.scratch/a0d-gateway/microdrama/.venv/lib/python3.13/site-packages/pydantic/main.py:520: UserWarning: Pydantic serializer warnings:
    PydanticSerializationUnexpectedValue(Expected `enum` - serialized value may not be as expected [field_name='result_state', input_value='EMPTY', input_type=str])
    return self.__pydantic_serializer__.to_python(

tests/unit/editing/test_creative_derivatives.py::test_poster_asset_persists_lineage_replays_and_projects_into_gate2
  /root/AIVORA/drama-box/.scratch/a0d-gateway/microdrama/.venv/lib/python3.13/site-packages/pydantic/main.py:520: UserWarning: Pydantic serializer warnings:
    PydanticSerializationUnexpectedValue(Expected `ReleaseSlotPlan` - serialized value may not be as expected [field_name='release_scope', input_value={'slot': {'series_id': UU...'capability_version': 1}, input_type=dict])
    PydanticSerializationUnexpectedValue(Expected `QASummary` - serialized value may not be as expected [field_name='qa', input_value={'blocking_finding_ids': ...ETIC: 'FAKE_SYNTHETIC'>}, input_type=dict])
    return self.__pydantic_serializer__.to_python(

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
3260 passed, 2 warnings in 3864.08s (1:04:24)
[exit 0]

$ cd microdrama && env MICRODRAMA_EXECUTION_MODE=OFFLINE_MOCK MICRODRAMA_PAID_REQUESTS_ENABLED=false MICRODRAMA_CLOUD_RESOURCES_ENABLED=false MICRODRAMA_PUBLIC_ACTIONS_ENABLED=false PATH=/usr/sbin:$PATH .venv/bin/python -m pytest -q -p no:cacheprovider --basetemp=/tmp/claude-0/a4-chain-verify-basetemp tests/integration/v3 tests/contract
........................................................................ [  8%]
........................................................................ [ 17%]
........................................................................ [ 26%]
........................................................................ [ 35%]
............F........................................................... [ 44%]
........................................................................ [ 52%]
........................................................................ [ 61%]
........................................................................ [ 70%]
........................................................................ [ 79%]
........................................................................ [ 88%]
........................................................................ [ 97%]
........................                                                 [100%]
=================================== FAILURES ===================================
___________ test_at8_isolation_two_processes_serve_their_own_queues ____________

db_dsn = 'user=microdrama dbname=md_t_5c819145345d host=127.0.0.1 port=41073'
db = <microdrama.persistence.db.Database object at 0x7360346681d0>
world = PipelineWorld(settings=Settings(execution_mode=<ExecutionMode.OFFLINE_MOCK: 'OFFLINE_MOCK'>, paid_requests_enabled=Fal...e object at 0x73602eff55d0>, v3_amendments=<microdrama.core.v3_amendments.V3AmendmentService object at 0x73602efc1520>)
tmp_path = PosixPath('/tmp/claude-0/a4-chain-verify-basetemp/test_at8_isolation_two_process0')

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
1 failed, 815 passed in 831.89s (0:13:51)
[exit 1]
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

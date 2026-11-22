# Check of fixes: dramabox-a6a

A fix round ran for the findings listed below. This is NOT a fresh review: you check ONLY
whether each listed finding is resolved by the fix diff `73cc485150...dd5bd10262`
(read-only; the working directory is the build's worktree).

Findings to check:

```
- [BLOCKING][prod] microdrama/src/microdrama/notifications/sender.py:239 — A 429 on the flagged ambiguous retry returns the intent to PENDING; its next claim violates notification_attempts_one_duplicate, terminating the sender and leaving the intent outside the dead-letter list.
- [BLOCKING][prod] microdrama/src/microdrama/notifications/sender.py:257 — One timestamp is reused throughout the batch; slow sends backdate subsequent claims and retry deadlines, allowing premature recovery of live attempts and retries before Telegram’s retry_after expires.
- [BLOCKING][prod] microdrama/src/microdrama/notifications/sender.py:344 — A late success can mark an intent DELIVERED while its retry remains CLAIMED; the terminal-row trigger then rejects that retry’s outcome and every subsequent recovery pass, stopping notification processing.
- [BLOCKING][prod] microdrama/src/microdrama/notifications/sender.py:274 — The default sleep function does nothing, and the CLI supplies no replacement; the sender ignores its interval and continuously executes database transactions even when idle.
- [BLOCKING][prod] microdrama/migrations/0040_v3_notifications.sql:131 — Both tables lack the DELETE guards required by A1’s guarded-DDL contract; pending alerts and attempt history can be erased, and test_every_table_refuses_delete will fail.
```

Verify evidence from the fix round (tail of the verify log):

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
3279 passed, 2 warnings in 3322.58s (0:55:22)
[exit 0]

$ cd microdrama && env MICRODRAMA_EXECUTION_MODE=OFFLINE_MOCK MICRODRAMA_PAID_REQUESTS_ENABLED=false MICRODRAMA_CLOUD_RESOURCES_ENABLED=false MICRODRAMA_PUBLIC_ACTIONS_ENABLED=false PATH=/usr/sbin:$PATH .venv/bin/python -m pytest -q -p no:cacheprovider --basetemp=/tmp/claude-0/a6a-chain-verify-basetemp tests/integration/v3 tests/contract
........................................................................ [  8%]
........................................................................ [ 16%]
........................................................................ [ 25%]
........................................................................ [ 33%]
...........................................................F............ [ 41%]
........................................................................ [ 50%]
........................................................................ [ 58%]
........................................................................ [ 66%]
........................................................................ [ 75%]
........................................................................ [ 83%]
........................................................................ [ 91%]
.......................................................................  [100%]
=================================== FAILURES ===================================
___________ test_at8_isolation_two_processes_serve_their_own_queues ____________

db_dsn = 'user=microdrama dbname=md_t_d417c2b073d2 host=127.0.0.1 port=60719'
db = <microdrama.persistence.db.Database object at 0x7bce510dca70>
world = PipelineWorld(settings=Settings(execution_mode=<ExecutionMode.OFFLINE_MOCK: 'OFFLINE_MOCK'>, paid_requests_enabled=Fal...e object at 0x7bce4aa2a7d0>, v3_amendments=<microdrama.core.v3_amendments.V3AmendmentService object at 0x7bce4987b890>)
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
1 failed, 862 passed in 749.21s (0:12:29)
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

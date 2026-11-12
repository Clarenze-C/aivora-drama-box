"""Migration 0027 (A0 §5.5/§5.6): the llm.subscription per-kind CHECK, the jobs deferral
columns and the three LLM record tables with their guards.

Checked against the real migrated database: the closed DeferReason vocabulary at the jobs
write boundary, REFUSED_PRELAUNCH in the provider-operation state CHECK, the unmetered
per-kind linkage for exactly llm.subscription, append-only attempt/quota rows, the integer
guard on the new tables, and the quota-observation exclusivity CHECK.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

import pytest

from microdrama.persistence import Database
from microdrama.persistence.db import jsonb

pytestmark = pytest.mark.db
T0 = datetime(2026, 11, 12, 6, 0, tzinfo=UTC)


def _invocation_row(job_id, **overrides) -> dict:
    row = {
        "id": uuid.uuid4(),
        "logical_call_id": f"call-{uuid.uuid4().hex[:12]}",
        "invocation_id": uuid.uuid4(),
        "job_id": job_id,
        "profile": "story-architect",
        "model": "sonnet",
        "max_budget_microusd": 1_000_000,
        "frozen_call_text": '{"prompt": "thai micro-drama beat sheet"}',
        "frozen_call_sha256": "a" * 64,
        "model_usage": jsonb({}),
        "usage_unavailable": False,
    }
    row.update(overrides)
    return row


def _job(db: Database) -> uuid.UUID:
    from microdrama.contracts.jobs import EpisodeStepInput
    from microdrama.core.jobs import JobService
    from microdrama.testing.fakes import FakeClock, SequentialIds

    jobs = JobService(db, FakeClock(T0), SequentialIds("mig-0027"))
    with db.transaction() as tx:
        return jobs.enqueue(
            tx,
            job_type="qa.technical",
            semantic_key=f"mig27:{uuid.uuid4().hex}",
            payload=EpisodeStepInput(episode_id=uuid.uuid4()),
        ).job_id


def _insert_invocation(db: Database, job_id, **overrides) -> uuid.UUID:
    row = _invocation_row(job_id, **overrides)
    columns = ", ".join(row)
    placeholders = ", ".join(f"%({k})s" for k in row)
    with db.transaction() as tx:
        tx.execute(f"INSERT INTO llm_invocations ({columns}) VALUES ({placeholders})", row)
    return row["invocation_id"]


# --- provider_operations CHECKs ---------------------------------------------------------------


def test_refused_prelaunch_is_an_accepted_provider_operation_state(db: Database) -> None:
    with db.transaction(readonly=True) as tx:
        states = tx.fetchval(
            "SELECT pg_get_constraintdef(oid) FROM pg_constraint "
            "WHERE conrelid = 'provider_operations'::regclass AND conname = 'provider_operations_state_check'"
        )
    assert states is not None
    assert "REFUSED_PRELAUNCH" in states


def test_llm_subscription_may_omit_a_reservation_and_only_it(db: Database) -> None:
    """The 0016 linkage CHECK now admits exactly the four publish kinds plus
    llm.subscription; any other unmetered kind is still refused by the database."""
    with db.transaction(readonly=True) as tx:
        definition = tx.fetchval(
            "SELECT pg_get_constraintdef(oid) FROM pg_constraint "
            "WHERE conrelid = 'provider_operations'::regclass AND conname = 'provider_operations_linked'"
        )
    assert "'llm.subscription'" in definition
    job = _job(db)
    op = {
        "id": uuid.uuid4(),
        "provider": "dramabox-llm-gateway",
        "operation_kind": "llm.subscription",
        "client_token": f"mig27-{uuid.uuid4().hex[:8]}",
        "request_hash": "b" * 64,
        "job_id": job,
        "state": "PENDING_SUBMIT",
        "deadline_at": "2026-11-12T07:00:00+00:00",
    }
    columns = ", ".join(op)
    placeholders = ", ".join(f"%({k})s" for k in op)
    with db.transaction() as tx:
        tx.execute(f"INSERT INTO provider_operations ({columns}) VALUES ({placeholders})", op)
    other = dict(
        op,
        id=uuid.uuid4(),
        operation_kind="llm.invoke",
        client_token=f"mig27-x-{uuid.uuid4().hex[:8]}",
    )
    with pytest.raises(Exception, match="provider_operations_linked"):
        with db.transaction() as tx:
            tx.execute(
                f"INSERT INTO provider_operations ({columns}) VALUES ({placeholders})", other
            )


# --- jobs deferral columns --------------------------------------------------------------------


def test_jobs_carry_the_defer_columns_with_the_closed_vocabulary(db: Database) -> None:
    job = _job(db)
    with pytest.raises(Exception, match="defer_reason"):
        with db.transaction() as tx:
            tx.execute("UPDATE jobs SET defer_reason = 'MADE_UP' WHERE id = %s", (job,))
    with db.transaction() as tx:
        tx.execute(
            "UPDATE jobs SET defer_reason = 'GATEWAY_UNAVAILABLE', consumed_attempt = true "
            "WHERE id = %s",
            (job,),
        )
    with db.transaction(readonly=True) as tx:
        row = tx.fetchone("SELECT defer_reason, consumed_attempt FROM jobs WHERE id = %s", (job,))
    assert row["defer_reason"] == "GATEWAY_UNAVAILABLE" and row["consumed_attempt"] is True


# --- llm_invocations --------------------------------------------------------------------------


def test_an_invocation_row_round_trips_and_keeps_jsonb_integer_only(db: Database) -> None:
    job = _job(db)
    invocation = _insert_invocation(db, job, model_usage=jsonb({"sonnet": 1234}))
    with db.transaction(readonly=True) as tx:
        row = tx.fetchone("SELECT * FROM llm_invocations WHERE invocation_id = %s", (invocation,))
    assert row["outcome"] is None and row["cost_estimate_microusd"] is None
    with pytest.raises(Exception, match="non-integer|non_integer"):
        with db.transaction() as tx:
            tx.execute(
                "UPDATE llm_invocations SET model_usage = '{\"sonnet\": 12.5}'::jsonb "
                "WHERE invocation_id = %s",
                (invocation,),
            )


def test_structured_output_stays_hash_paired(db: Database) -> None:
    job = _job(db)
    with pytest.raises(Exception, match="structured_output"):
        with db.transaction():
            _insert_invocation(
                db, job, structured_output_text='{"beat": 1}', structured_output_sha256=None
            )


def test_invocation_identity_columns_are_immutable(db: Database) -> None:
    job = _job(db)
    invocation = _insert_invocation(db, job)
    with pytest.raises(Exception, match="immutable"):
        with db.transaction() as tx:
            tx.execute(
                'UPDATE llm_invocations SET frozen_call_text = \'{"prompt": "swapped"}\' '
                "WHERE invocation_id = %s",
                (invocation,),
            )


def test_structured_output_is_written_at_settlement_not_immutable(db: Database) -> None:
    """§5.6: the structured output columns are filled when the call settles — the
    frozen identity columns stay immutable, these two must be updatable."""
    job = _job(db)
    invocation = _insert_invocation(db, job)
    with db.transaction() as tx:
        tx.execute(
            "UPDATE llm_invocations SET structured_output_text = %s, "
            "structured_output_sha256 = %s, outcome = 'SUCCEEDED' WHERE invocation_id = %s",
            ('{"line": "เธอ"}', "b" * 64, invocation),
        )
    with db.transaction(readonly=True) as tx:
        row = tx.fetchone(
            "SELECT structured_output_text FROM llm_invocations WHERE invocation_id = %s",
            (invocation,),
        )
    assert row["structured_output_text"] == '{"line": "เธอ"}'


# --- llm_invocation_attempts ------------------------------------------------------------------


def test_attempts_are_unique_per_invocation_and_append_only(db: Database) -> None:
    job = _job(db)
    invocation = _insert_invocation(db, job)
    base = {
        "invocation_id": invocation,
        "attempt": 1,
        "outcome": "REFUSED",
        "launched": False,
        "refusal_reason": "QUOTA_5H",
        "retry_at_ms": 600_000,
        "result_sha256": "c" * 64,
        "ended_at_ms": 1_700_000_000_000,
    }
    columns = ", ".join(base)
    placeholders = ", ".join(f"%({k})s" for k in base)
    with db.transaction() as tx:
        tx.execute(f"INSERT INTO llm_invocation_attempts ({columns}) VALUES ({placeholders})", base)
    with pytest.raises(Exception, match="duplicate key|unique"):  # twice
        with db.transaction() as tx:
            tx.execute(
                f"INSERT INTO llm_invocation_attempts ({columns}) VALUES ({placeholders})", base
            )
    with pytest.raises(Exception, match="append-only"):
        with db.transaction() as tx:
            tx.execute(
                "UPDATE llm_invocation_attempts SET outcome = 'SUCCEEDED' "
                "WHERE invocation_id = %s AND attempt = 1",
                (invocation,),
            )
    with pytest.raises(Exception, match="append-only"):
        with db.transaction() as tx:
            tx.execute(
                "DELETE FROM llm_invocation_attempts WHERE invocation_id = %s", (invocation,)
            )


# --- quota_observations ----------------------------------------------------------------------


def test_quota_observations_need_evidence_or_uncertainty(db: Database) -> None:
    job = _job(db)
    invocation = _insert_invocation(db, job)

    def insert_quotas(row: dict) -> None:
        columns = ", ".join(row)
        placeholders = ", ".join(f"%({k})s" for k in row)
        with db.transaction() as tx:
            tx.execute(f"INSERT INTO quota_observations ({columns}) VALUES ({placeholders})", row)

    base = {
        "invocation_id": invocation,
        "concurrent_jobs_ms": 0,
        "uncertainty": jsonb(["CONCURRENT_USAGE"]),
    }
    insert_quotas(dict(base, attempt=1))  # uncertain observations may omit the bp readings
    with pytest.raises(Exception, match="uncertainty"):
        insert_quotas(dict(base, attempt=2, uncertainty=jsonb([])))
    insert_quotas(  # an empty uncertainty set requires the full readings
        dict(
            base,
            attempt=3,
            uncertainty=jsonb([]),
            five_hour_before_bp=1000,
            five_hour_after_bp=1200,
            five_hour_reset_at_ms=1_700_000_000_000,
            week_before_bp=4300,
            week_after_bp=4400,
            week_reset_at_ms=1_700_100_000_000,
        )
    )

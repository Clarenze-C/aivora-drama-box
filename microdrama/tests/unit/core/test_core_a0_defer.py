"""A0 §5.2 (spec v0.4): the Deferred outcome, claim-aware attempt refunds and the
persisted defer reason.

``defer()`` refunds the claim's attempt increment only when this claim actually
incremented it (the claim records ``consumed_attempt``); the deferral reason is
persisted on the job under migration 0027's closed-vocabulary CHECK; a deferral
while any linked provider operation is in flight quarantines the job exactly as
``finish()`` does. REFUSED_PRELAUNCH and NOT_FOUND are settled, so a deferral
after them is allowed.
"""

from __future__ import annotations

import typing
import uuid
from datetime import UTC, datetime, timedelta

import pytest

from microdrama.contracts.cost import ProviderOperationResult
from microdrama.contracts.enums import DeferReason, JobStatus, Provenance, QueueName
from microdrama.contracts.enums import ProviderOperationState as S
from microdrama.contracts.errors import Conflict, SchemaInvalid
from microdrama.contracts.hashing import canonical_hash
from microdrama.contracts.jobs import EpisodeStepInput
from microdrama.core.jobs import (
    Deferred,
    Failed,
    JobOutcome,
    JobService,
    NeedsReconciliation,
    RetryLater,
    Succeeded,
    WaitExternal,
)
from microdrama.core.provider_ops import begin, record_result
from microdrama.persistence import Database
from microdrama.testing.fakes import FakeClock, SequentialIds

pytestmark = pytest.mark.db
T0 = datetime(2026, 11, 12, 6, 0, tzinfo=UTC)
H = canonical_hash({"frozen_call": "defer fixture"})
LEASE = 60_000


@pytest.fixture
def jobs(db: Database) -> JobService:
    return JobService(db, FakeClock(T0), SequentialIds("a0-defer"))


def _enqueue(jobs: JobService, db: Database, key: str):
    with db.transaction() as tx:
        return jobs.enqueue(
            tx,
            job_type="qa.technical",
            semantic_key=key,
            payload=EpisodeStepInput(episode_id=uuid.uuid4()),
        )


def _row(db: Database, job_id, *columns: str) -> dict:
    with db.transaction(readonly=True) as tx:
        row = tx.fetchone(f"SELECT {', '.join(columns) or '*'} FROM jobs WHERE id = %s", (job_id,))
    assert row is not None
    return dict(row)


def _begin_llm(db: Database, token: str, job_id):
    with db.transaction() as tx:
        return begin(
            tx,
            provider="dramabox-llm-gateway",
            operation_kind="llm.subscription",
            client_token=token,
            request_hash=H,
            deadline_at=T0 + timedelta(minutes=12),
            job_id=job_id,
            now=T0,
        )


def _record(db: Database, operation_id, state: S, **kwargs):
    result = ProviderOperationResult(
        operation_id=operation_id,
        state=state,
        error_code=kwargs.pop("error_code", "X" if state is S.FAILED else None),
        provenance=Provenance.LIVE_PROVIDER,
        **kwargs,
    )
    with db.transaction() as tx:
        return record_result(tx, operation_id, result, now=T0)


# --- the claim records whether it consumed an attempt ----------------------------------------


def test_a_queued_claim_consumes_an_attempt_and_records_it(db, jobs) -> None:
    queued = _enqueue(jobs, db, "a0:defer:queued")
    assert _row(db, queued.job_id, "consumed_attempt")["consumed_attempt"] is False
    claimed = jobs.claim(QueueName.PRODUCTION, worker_id="w", lease_ms=LEASE, now=T0)
    assert claimed.attempt == 1
    assert _row(db, claimed.id, "consumed_attempt")["consumed_attempt"] is True


def test_a_polling_claim_does_not_consume_and_records_that(db, jobs) -> None:
    _enqueue(jobs, db, "a0:defer:poll")
    first = jobs.claim(QueueName.PRODUCTION, worker_id="w", lease_ms=LEASE, now=T0)
    jobs.finish(
        first.id,
        worker_id="w",
        outcome=WaitExternal(external_id="inv-1", poll_after_ms=1_000),
        now=T0,
    )
    poll = jobs.claim(
        QueueName.PRODUCTION, worker_id="w", lease_ms=LEASE, now=T0 + timedelta(seconds=2)
    )
    assert poll.attempt == 1  # unchanged by the poll
    assert _row(db, poll.id, "consumed_attempt")["consumed_attempt"] is False


# --- defer(): claim-aware refund, persisted reason -------------------------------------------


def test_defer_refunds_the_attempt_only_on_an_incrementing_claim(db, jobs) -> None:
    _enqueue(jobs, db, "a0:defer:refund")
    claimed = jobs.claim(QueueName.PRODUCTION, worker_id="w", lease_ms=LEASE, now=T0)
    deferred = jobs.defer(
        claimed.id,
        worker_id="w",
        retry_after_ms=5_000,
        now=T0,
        reason=DeferReason.GATEWAY_UNAVAILABLE,
    )
    assert deferred.status is JobStatus.RETRY_WAIT
    assert deferred.attempt == 0  # the queued claim's increment was refunded
    row = _row(db, claimed.id, "consumed_attempt", "defer_reason")
    assert row["consumed_attempt"] is False and row["defer_reason"] == "GATEWAY_UNAVAILABLE"

    # a polling claim (WAITING_EXTERNAL poll) never incremented: no refund, no double dip
    again = jobs.claim(
        QueueName.PRODUCTION, worker_id="w", lease_ms=LEASE, now=T0 + timedelta(seconds=6)
    )
    jobs.finish(
        again.id,
        worker_id="w",
        outcome=WaitExternal(external_id="inv-1", poll_after_ms=1_000),
        now=T0 + timedelta(seconds=6),
    )
    poll = jobs.claim(
        QueueName.PRODUCTION, worker_id="w", lease_ms=LEASE, now=T0 + timedelta(seconds=8)
    )
    assert poll.attempt == 1
    deferred_poll = jobs.defer(
        poll.id,
        worker_id="w",
        retry_after_ms=5_000,
        now=T0 + timedelta(seconds=8),
        reason=DeferReason.GATEWAY_UNAVAILABLE,
    )
    assert deferred_poll.attempt == 1  # unchanged: this claim consumed nothing


def test_defer_persists_every_reason_of_the_closed_vocabulary(db, jobs) -> None:
    seen: set[str] = set()
    for index, reason in enumerate(DeferReason):
        _enqueue(jobs, db, f"a0:defer:reason:{reason.value}")
        claimed = jobs.claim(
            QueueName.PRODUCTION, worker_id="w", lease_ms=LEASE, now=T0 + timedelta(seconds=index)
        )
        assert claimed is not None
        jobs.defer(
            claimed.id,
            worker_id="w",
            retry_after_ms=1_000,
            now=T0 + timedelta(seconds=index),
            reason=reason,
        )
        seen.add(_row(db, claimed.id, "defer_reason")["defer_reason"])
    assert seen == {reason.value for reason in DeferReason}


def test_the_defer_reason_vocabulary_is_check_constrained_at_the_write_boundary(db, jobs) -> None:
    queued = _enqueue(jobs, db, "a0:defer:check")
    with pytest.raises(Exception, match="defer_reason|check") as refused:
        with db.transaction() as tx:
            tx.execute(
                "UPDATE jobs SET defer_reason = 'NOT_A_REASON' WHERE id = %s", (queued.job_id,)
            )
    assert isinstance(refused.value, BaseException)


def test_defer_reason_is_cleared_when_the_job_is_claimed_again(db, jobs) -> None:
    _enqueue(jobs, db, "a0:defer:clear")
    claimed = jobs.claim(QueueName.PRODUCTION, worker_id="w", lease_ms=LEASE, now=T0)
    jobs.defer(claimed.id, worker_id="w", retry_after_ms=1_000, now=T0, reason=DeferReason.QUOTA_5H)
    assert _row(db, claimed.id, "defer_reason")["defer_reason"] == "QUOTA_5H"
    again = jobs.claim(
        QueueName.PRODUCTION, worker_id="w", lease_ms=LEASE, now=T0 + timedelta(seconds=2)
    )
    assert again.id == claimed.id
    assert _row(db, claimed.id, "defer_reason")["defer_reason"] is None


def test_defer_without_an_explicit_reason_keeps_the_legacy_semantics(db, jobs) -> None:
    """V1 behaviour unchanged: the runtime's RATE_LIMITED throttle path persists the
    legacy reason, refunds the attempt and records the same outcome/error code."""
    _enqueue(jobs, db, "a0:defer:legacy")
    claimed = jobs.claim(QueueName.PRODUCTION, worker_id="w", lease_ms=LEASE, now=T0)
    deferred = jobs.defer(claimed.id, worker_id="w", retry_after_ms=5_000, now=T0)
    row = _row(db, claimed.id, "defer_reason", "error_code", "attempt", "outcome")
    assert deferred.status is JobStatus.RETRY_WAIT and deferred.attempt == 0
    assert row["defer_reason"] == "RATE_LIMITED"
    assert row["error_code"] == "RATE_LIMITED"
    assert row["outcome"]["kind"] == "RATE_DEFERRED"
    assert row["outcome"]["retry_after_ms"] == 5_000


def test_defer_requires_a_lease_and_a_known_reason(db, jobs) -> None:
    _enqueue(jobs, db, "a0:defer:guard")
    claimed = jobs.claim(QueueName.PRODUCTION, worker_id="w", lease_ms=LEASE, now=T0)
    with pytest.raises(Conflict, match="lease lost"):
        jobs.defer(claimed.id, worker_id="other", retry_after_ms=1_000, now=T0)
    with pytest.raises(SchemaInvalid):
        jobs.defer(
            claimed.id,
            worker_id="w",
            retry_after_ms=1_000,
            now=T0,
            reason="NOT_A_REASON",  # type: ignore[arg-type]
        )


# --- deferral vs in-flight operations --------------------------------------------------------


@pytest.mark.parametrize("state", [S.PENDING_SUBMIT, S.SUBMITTED, S.RUNNING, S.UNKNOWN])
def test_defer_with_an_in_flight_operation_quarantines(db, jobs, state) -> None:
    _enqueue(jobs, db, f"a0:defer:inflight:{state.value}")
    claimed = jobs.claim(QueueName.PRODUCTION, worker_id="w", lease_ms=LEASE, now=T0)
    op = _begin_llm(db, f"a0-defer-{state.value}", claimed.id)
    if state is not S.PENDING_SUBMIT:
        _record(db, op.operation_id, state)
    deferred = jobs.defer(
        claimed.id,
        worker_id="w",
        retry_after_ms=5_000,
        now=T0,
        reason=DeferReason.QUOTA_UNREADABLE,
    )
    assert deferred.status is JobStatus.NEEDS_RECONCILIATION
    assert _row(db, claimed.id, "error_code")["error_code"] == "IN_FLIGHT_PROVIDER_OPERATION"


@pytest.mark.parametrize("state", [S.REFUSED_PRELAUNCH, S.NOT_FOUND])
def test_defer_after_a_settled_operation_is_allowed(db, jobs, state) -> None:
    _enqueue(jobs, db, f"a0:defer:settled:{state.value}")
    claimed = jobs.claim(QueueName.PRODUCTION, worker_id="w", lease_ms=LEASE, now=T0)
    op = _begin_llm(db, f"a0-settled-{state.value}", claimed.id)
    if state is S.REFUSED_PRELAUNCH:
        _record(db, op.operation_id, state, launched=False, refusal_reason="QUOTA_5H")
    else:
        _record(db, op.operation_id, S.UNKNOWN)
        _record(db, op.operation_id, S.NOT_FOUND)
    deferred = jobs.defer(
        claimed.id,
        worker_id="w",
        retry_after_ms=5_000,
        now=T0,
        reason=DeferReason.GATEWAY_UNAVAILABLE,
    )
    assert deferred.status is JobStatus.RETRY_WAIT
    assert _row(db, claimed.id, "defer_reason")["defer_reason"] == "GATEWAY_UNAVAILABLE"


# --- the Deferred outcome routes to defer(); the outcome union grows deliberately --------------


def test_finish_with_a_deferred_outcome_routes_to_defer(db, jobs) -> None:
    _enqueue(jobs, db, "a0:defer:outcome")
    claimed = jobs.claim(QueueName.PRODUCTION, worker_id="w", lease_ms=LEASE, now=T0)
    finished = jobs.finish(
        claimed.id,
        worker_id="w",
        outcome=Deferred(reason=DeferReason.QUOTA_5H, retry_after_ms=30_000),
        now=T0,
    )
    assert finished.status is JobStatus.RETRY_WAIT
    row = _row(db, claimed.id, "defer_reason", "attempt", "run_after")
    assert row["defer_reason"] == "QUOTA_5H" and row["attempt"] == 0
    assert row["run_after"] == T0 + timedelta(milliseconds=30_000)


def test_the_outcome_union_is_extended_deliberately() -> None:
    """Deferred joins the stable union; the V1 five are unchanged (spec §5.2)."""
    assert set(typing.get_args(JobOutcome)) == {
        Succeeded,
        WaitExternal,
        RetryLater,
        Failed,
        NeedsReconciliation,
        Deferred,
    }

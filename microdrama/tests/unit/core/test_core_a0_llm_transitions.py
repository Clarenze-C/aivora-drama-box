"""A0 §5.5 (spec v0.4): the llm.subscription kind-limited provider-operation transitions.

REFUSED_PRELAUNCH is a terminal admission refusal reachable from PENDING_SUBMIT, SUBMITTED
and RUNNING only for ``llm.subscription`` and only with ``launched=false`` admission evidence;
``PENDING_SUBMIT -> CANCELLED`` carries the same kind and evidence gate; ``resubmit_allowed``
re-arms NOT_FOUND exactly as before and additionally re-arms REFUSED_PRELAUNCH, evidence-gated.
The unmetered kind list gains ``llm.subscription`` at the application layer and in migration
0016's per-kind CHECK (relaxed by migration 0027).
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

import pytest
from core_support import linked_job, make_reservation

from microdrama.contracts.cost import ProviderOperationResult
from microdrama.contracts.enums import JobStatus, Provenance, QueueName
from microdrama.contracts.enums import ProviderOperationState as S
from microdrama.contracts.errors import Conflict, InvalidTransition, SchemaInvalid
from microdrama.contracts.hashing import canonical_hash
from microdrama.core.jobs import JobService
from microdrama.core.provider_ops import (
    _IN_FLIGHT,
    ALLOWED_MOVES,
    begin,
    load,
    record_result,
    resubmit_allowed,
)
from microdrama.persistence import Database
from microdrama.testing.fakes import FakeClock, SequentialIds

pytestmark = pytest.mark.db
T0 = datetime(2026, 11, 12, 6, 0, tzinfo=UTC)
H = canonical_hash({"frozen_call": "llm logical call fixture"})
LLM_KIND = "llm.subscription"
LLM_PROVIDER = "dramabox-llm-gateway"


def _begin_llm(
    db: Database,
    token: str,
    *,
    job_id=None,
    request_hash: str = H,
    deadline: datetime | None = None,
):
    """begin() for the unmetered llm.subscription kind: no reservation, gateway provider."""
    job = job_id or linked_job(db)
    with db.transaction() as tx:
        return begin(
            tx,
            provider=LLM_PROVIDER,
            operation_kind=LLM_KIND,
            client_token=token,
            request_hash=request_hash,
            deadline_at=deadline or T0 + timedelta(minutes=12),
            job_id=job,
            now=T0,
        )


def _result(
    operation_id,
    state: S,
    *,
    external: str | None = None,
    launched: bool | None = None,
    refusal_reason: str | None = None,
    error_code: str | None = None,
) -> ProviderOperationResult:
    return ProviderOperationResult(
        operation_id=operation_id,
        state=state,
        external_id=external,
        error_code=error_code
        if error_code is not None
        else ("LLM_REFUSED" if state is S.FAILED else None),
        launched=launched,
        refusal_reason=refusal_reason,
        provenance=Provenance.LIVE_PROVIDER,
    )


def _record(
    db: Database, operation_id, result: ProviderOperationResult, now: datetime | None = None
):
    with db.transaction() as tx:
        return record_result(tx, operation_id, result, now=now or T0)


def _refused_result(operation_id, *, launched=False, reason="QUOTA_5H"):
    return _result(
        operation_id,
        S.REFUSED_PRELAUNCH,
        launched=launched,
        refusal_reason=reason,
    )


# --- the unmetered kind, both layers --------------------------------------------------------


def test_llm_subscription_begins_without_a_reservation(db: Database) -> None:
    """Application guard passes (UNMETERED_OPERATION_KINDS) and migration 0027's relaxed
    per-kind CHECK accepts the row: no reservation, job linkage still mandatory."""
    op = _begin_llm(db, "a0-llm-begin")
    assert op.state is S.PENDING_SUBMIT
    assert op.reservation_id is None and op.operation_kind == LLM_KIND
    with db.transaction(readonly=True) as tx:
        row = tx.fetchone(
            "SELECT reservation_id, job_id FROM provider_operations WHERE id = %s",
            (op.operation_id,),
        )
    assert row["reservation_id"] is None and row["job_id"] is not None


def test_a_paid_kind_still_needs_a_reservation(db: Database) -> None:
    """The llm.subscription exemption is exactly that kind: a metered kind without a
    reservation is still refused by the application guard before any SQL runs."""
    job = linked_job(db)
    with pytest.raises(SchemaInvalid, match="budget reservation"), db.transaction() as tx:
        begin(
            tx,
            provider="fake-comfy",
            operation_kind="comfy.queue_prompt",
            client_token="a0-paid-no-reservation",
            request_hash=H,
            deadline_at=T0 + timedelta(minutes=10),
            job_id=job,
            now=T0,
        )


def test_job_linkage_stays_mandatory_for_llm_subscription(db: Database) -> None:
    with pytest.raises(SchemaInvalid), db.transaction() as tx:
        begin(
            tx,
            provider=LLM_PROVIDER,
            operation_kind=LLM_KIND,
            client_token="a0-llm-no-job",
            request_hash=H,
            deadline_at=T0 + timedelta(minutes=10),
            job_id=None,
            now=T0,
        )


# --- REFUSED_PRELAUNCH: kind- and evidence-gated --------------------------------------------


@pytest.mark.parametrize("source", [S.PENDING_SUBMIT, S.SUBMITTED, S.RUNNING])
def test_refused_prelaunch_is_recordable_from_in_flight_states_for_llm(db, source) -> None:
    op = _begin_llm(db, f"a0-rp-{source.value}")
    if source is not S.PENDING_SUBMIT:
        _record(
            db, op.operation_id, _result(op.operation_id, source, external=str(op.operation_id))
        )
    recorded = _record(db, op.operation_id, _refused_result(op.operation_id))
    assert recorded.state is S.REFUSED_PRELAUNCH
    with db.transaction(readonly=True) as tx:
        row = tx.fetchone(
            "SELECT last_result FROM provider_operations WHERE id = %s", (op.operation_id,)
        )
    assert row["last_result"]["launched"] is False
    assert row["last_result"]["refusal_reason"] == "QUOTA_5H"


@pytest.mark.parametrize("source", [S.PENDING_SUBMIT, S.SUBMITTED, S.RUNNING])
def test_refused_prelaunch_is_refused_for_a_paid_kind(db: Database, source) -> None:
    """The static move exists, but record_result refuses it for every kind except
    llm.subscription: a paid operation can never carry an admission refusal."""
    job = linked_job(db)
    with db.transaction() as tx:
        op = begin(
            tx,
            provider="fake-comfy",
            operation_kind="comfy.queue_prompt",
            client_token=f"a0-rp-paid-{source.value}",
            request_hash=H,
            deadline_at=T0 + timedelta(minutes=10),
            job_id=job,
            now=T0,
            reservation_id=make_reservation(db),
        )
    if source is not S.PENDING_SUBMIT:
        _record(db, op.operation_id, _result(op.operation_id, source))
    with pytest.raises(InvalidTransition, match="llm.subscription"):
        with db.transaction() as tx:
            record_result(tx, op.operation_id, _refused_result(op.operation_id), now=T0)
    with db.transaction(readonly=True) as tx:
        assert load(tx, op.operation_id).state is source


def test_refused_prelaunch_requires_launched_false_and_a_reason(db: Database) -> None:
    """The evidence contract is enforced where the result is built: a REFUSED_PRELAUNCH
    result cannot even be constructed without launched=false and a refusal reason."""
    from pydantic import ValidationError

    op = _begin_llm(db, "a0-rp-evidence")
    with pytest.raises(ValidationError, match="launched"):
        _refused_result(op.operation_id, launched=None)
    with pytest.raises(ValidationError, match="launched"):
        _refused_result(op.operation_id, launched=True)
    with pytest.raises(ValidationError, match="refusal reason"):
        _refused_result(op.operation_id, reason=None)
    with db.transaction(readonly=True) as tx:
        assert load(tx, op.operation_id).state is S.PENDING_SUBMIT  # nothing was written


def test_refused_prelaunch_is_terminal_and_not_in_flight(db: Database) -> None:
    op = _begin_llm(db, "a0-rp-terminal")
    _record(db, op.operation_id, _refused_result(op.operation_id))
    for target in (S.SUBMITTED, S.RUNNING, S.SUCCEEDED, S.FAILED):
        with pytest.raises(InvalidTransition), db.transaction() as tx:
            record_result(tx, op.operation_id, _result(op.operation_id, target), now=T0)
    with pytest.raises(InvalidTransition), db.transaction() as tx:  # not even to itself
        record_result(tx, op.operation_id, _refused_result(op.operation_id), now=T0)
    assert S.REFUSED_PRELAUNCH not in _IN_FLIGHT
    assert ALLOWED_MOVES[S.REFUSED_PRELAUNCH] == frozenset()


def test_a_refused_prelaunch_operation_blocks_a_new_token_on_the_job(db: Database) -> None:
    """Like NOT_FOUND: the refusal must be re-armed (same token) or the job settled
    before a second logical call starts on the same job."""
    job = linked_job(db)
    first = _begin_llm(db, "a0-rp-block", job_id=job)
    _record(db, first.operation_id, _refused_result(first.operation_id))
    with pytest.raises(Conflict, match="REFUSED_PRELAUNCH"), db.transaction() as tx:
        begin(
            tx,
            provider=LLM_PROVIDER,
            operation_kind=LLM_KIND,
            client_token="a0-rp-block-second",
            request_hash=H,
            deadline_at=T0 + timedelta(minutes=10),
            job_id=job,
            now=T0,
        )


def test_a_job_with_only_a_refused_prelaunch_operation_is_claimable(db: Database) -> None:
    """REFUSED_PRELAUNCH is settled: a due claim of the owning job is not quarantined
    (only in-flight operations quarantine), so the handler can re-arm and resubmit."""
    jobs = JobService(db, FakeClock(T0), SequentialIds("a0-rp-claim"))
    with db.transaction() as tx:
        from microdrama.contracts.jobs import EpisodeStepInput

        queued = jobs.enqueue(
            tx,
            job_type="qa.technical",
            semantic_key="a0:rp:claim",
            payload=EpisodeStepInput(episode_id=uuid.uuid4()),
        )
    op = _begin_llm(db, "a0-rp-claim", job_id=queued.job_id)
    _record(db, op.operation_id, _refused_result(op.operation_id))
    claimed = jobs.claim(QueueName.PRODUCTION, worker_id="w", lease_ms=60_000, now=T0)
    assert claimed is not None and claimed.id == queued.job_id
    assert claimed.status is JobStatus.RUNNING


# --- resubmit_allowed: NOT_FOUND unchanged, REFUSED_PRELAUNCH evidence-gated -----------------


def test_refused_prelaunch_is_rearmed_with_admission_evidence(db: Database) -> None:
    op = _begin_llm(db, "a0-rp-rearm")
    _record(db, op.operation_id, _refused_result(op.operation_id))
    new_deadline = T0 + timedelta(hours=1)
    with db.transaction() as tx:
        again = resubmit_allowed(tx, op.operation_id, deadline_at=new_deadline, now=T0)
    assert again.state is S.PENDING_SUBMIT and again.attempt == 2
    assert again.deadline_at == new_deadline
    assert again.client_token == "a0-rp-rearm"  # same token: the gateway dedupes


def test_refused_prelaunch_rearm_is_refused_without_launched_false_evidence(db: Database) -> None:
    """A REFUSED_PRELAUNCH row whose last_result does not prove launched=false (written
    outside the typed path, e.g. by an operator) cannot be re-armed."""
    op = _begin_llm(db, "a0-rp-rearm-bad")
    _record(db, op.operation_id, _refused_result(op.operation_id))
    with db.transaction() as tx:  # strip the evidence, keep the state
        tx.execute(
            "UPDATE provider_operations SET last_result = jsonb_set(last_result, '{launched}', 'true') "
            "WHERE id = %s",
            (op.operation_id,),
        )
    with pytest.raises(InvalidTransition, match="launched=false"), db.transaction() as tx:
        resubmit_allowed(tx, op.operation_id, now=T0)
    with pytest.raises(InvalidTransition), db.transaction() as tx:
        tx.execute(
            "UPDATE provider_operations SET last_result = NULL WHERE id = %s", (op.operation_id,)
        )
        resubmit_allowed(tx, op.operation_id, now=T0)


def test_refused_prelaunch_rearm_is_refused_for_a_paid_kind(db: Database) -> None:
    job = linked_job(db)
    with db.transaction() as tx:
        op = begin(
            tx,
            provider="fake-comfy",
            operation_kind="comfy.queue_prompt",
            client_token="a0-rp-rearm-paid",
            request_hash=H,
            deadline_at=T0 + timedelta(minutes=10),
            job_id=job,
            now=T0,
            reservation_id=make_reservation(db),
        )
    with db.transaction() as tx:  # force the state the kind gate refuses to reach
        tx.execute(
            "UPDATE provider_operations SET state = 'REFUSED_PRELAUNCH', "
            'last_result = \'{"launched": false, "refusal_reason": "QUOTA_5H"}\'::jsonb WHERE id = %s',
            (op.operation_id,),
        )
    with pytest.raises(InvalidTransition, match="llm.subscription"), db.transaction() as tx:
        resubmit_allowed(tx, op.operation_id, now=T0)


def test_not_found_rearm_keeps_its_paid_restrictions(db: Database) -> None:
    """The NOT_FOUND route is unchanged by A0: re-arm without a deadline keeps the old
    deadline; the state must be exactly NOT_FOUND."""
    op = _begin_llm(db, "a0-nf-rearm")
    _record(db, op.operation_id, _result(op.operation_id, S.UNKNOWN))
    _record(db, op.operation_id, _result(op.operation_id, S.NOT_FOUND))
    with db.transaction() as tx:
        again = resubmit_allowed(tx, op.operation_id, now=T0)
    assert again.state is S.PENDING_SUBMIT and again.attempt == 2
    assert again.deadline_at == T0 + timedelta(minutes=12)  # the original deadline stands


# --- PENDING_SUBMIT -> CANCELLED: kind- and evidence-gated -----------------------------------


def test_pending_submit_to_cancelled_needs_the_llm_kind_and_no_launch_evidence(
    db: Database,
) -> None:
    op = _begin_llm(db, "a0-cancel-llm")
    cancelled = _record(
        db,
        op.operation_id,
        _result(op.operation_id, S.CANCELLED, launched=False, error_code="CANCELLED"),
    )
    assert cancelled.state is S.CANCELLED

    job = linked_job(db)
    with db.transaction() as tx:
        paid = begin(
            tx,
            provider="fake-comfy",
            operation_kind="comfy.queue_prompt",
            client_token="a0-cancel-paid",
            request_hash=H,
            deadline_at=T0 + timedelta(minutes=10),
            job_id=job,
            now=T0,
            reservation_id=make_reservation(db),
        )
    with pytest.raises(InvalidTransition, match="llm.subscription"), db.transaction() as tx:
        record_result(
            tx, paid.operation_id, _result(paid.operation_id, S.CANCELLED, launched=False), now=T0
        )


def test_pending_submit_to_cancelled_is_refused_without_launch_evidence(db: Database) -> None:
    op = _begin_llm(db, "a0-cancel-evidence")
    with pytest.raises(SchemaInvalid, match="launched"), db.transaction() as tx:
        record_result(tx, op.operation_id, _result(op.operation_id, S.CANCELLED), now=T0)
    with pytest.raises(SchemaInvalid, match="launched"), db.transaction() as tx:
        record_result(
            tx, op.operation_id, _result(op.operation_id, S.CANCELLED, launched=True), now=T0
        )


def test_submitted_to_cancelled_still_works_without_evidence(db: Database) -> None:
    """Cancellation after a confirmed launch keeps its existing shape: launched evidence
    is only required on the PENDING_SUBMIT edge."""
    op = _begin_llm(db, "a0-cancel-after-launch")
    _record(db, op.operation_id, _result(op.operation_id, S.SUBMITTED, external="inv-1"))
    cancelled = _record(db, op.operation_id, _result(op.operation_id, S.CANCELLED))
    assert cancelled.state is S.CANCELLED

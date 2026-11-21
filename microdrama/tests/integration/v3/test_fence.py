"""A-T12a (A3): the revision fence — scopes, admission, quarantine, the collector.

The two-connection amendment races live in ``test_lock_order.py`` (§7's competing
tests); this file proves the fence's own behaviours: the §3.3 scope resolution, the
enqueue front door (N3-4), the claim admission arm (OQ-2's plain reads), the
fenced-mutation rejection of a pre-cancelled scope, stale-result quarantine with
money accounted normally (§3.4), the one-transaction collector (N3-6), the
recovery arm without a worker lease (N3-3), the paid submit admission seam
(N3R3-2) and the V3 reconciliation arm (N3R3-1).
"""

from __future__ import annotations

import uuid
from uuid import UUID

import pytest

from microdrama.contracts.cost import ProviderOperationResult
from microdrama.contracts.enums import (
    JobStatus,
    Provenance,
    ProviderOperationState,
    QueueName,
)
from microdrama.contracts.errors import (
    Conflict,
    InvalidTransition,
    NotAvailable,
    SchemaInvalid,
    StaleRevision,
)
from microdrama.contracts.hashing import canonical_hash
from microdrama.contracts.jobs import JOB_SPECS_BY_TYPE, JobSpec
from microdrama.contracts.principals import Principal, PrincipalKind
from microdrama.contracts.v3 import V3ScopedStepInput
from microdrama.core import provider_ops
from microdrama.core.jobs import (
    LlmLeaseLost,
    NeedsReconciliation,
    WaitExternal,
)
from microdrama.core.provider_ops import begin_v3, resubmit_allowed_v3
from microdrama.core.v3_collect import collect_paid_result, paid_submit_admission
from microdrama.core.v3_tracks import (
    FenceScope,
    ScopeCancelled,
    StaleContentRevision,
    fence,
    fence_classify,
)
from microdrama.persistence.db import Database, insert_row, jsonb
from microdrama.testing.seed import season_scope

pytestmark = pytest.mark.db

_TEST_TYPE = "v3.fence.step"


@pytest.fixture(autouse=True)
def _test_job_spec():
    """A test-registered V3 job type (V3 job types are distinct and registered
    per phase; A3's tests register their own)."""
    spec = JobSpec(
        _TEST_TYPE,
        QueueName.PRODUCTION,
        "v3fence",
        V3ScopedStepInput,
        True,
        description="A3 fence test step",
    )
    JOB_SPECS_BY_TYPE[_TEST_TYPE] = spec
    yield spec
    JOB_SPECS_BY_TYPE.pop(_TEST_TYPE, None)


@pytest.fixture
def world(db: Database, offline_settings, tmp_path):
    from microdrama.pipeline.world import build_pipeline_world

    return build_pipeline_world(offline_settings, db)


_OWNER_SEQ = iter(range(30_000))


def _seed_scope(db: Database, world, *, with_episode: bool = True) -> dict:
    n = next(_OWNER_SEQ)
    principal = world.human_owner(f"v3-fence-{n}", "pw-fence-01-ab")
    with db.transaction(readonly=True) as rtx:
        owner = rtx.fetchone(
            "SELECT owner_id FROM human_sessions WHERE id = %s", (principal.session_id,)
        )["owner_id"]
    with db.transaction() as tx:
        season_id = uuid.uuid4()
        episode_id = uuid.uuid4() if with_episode else None
        insert_row(
            tx,
            "seasons",
            {
                "id": season_id,
                "state": "PROPOSED",
                "title_th": "v3",
                "title_en": "v3",
                "approved_scope_hash": canonical_hash(season_scope()),
                "workflow_version": "v3",
            },
        )
        insert_row(
            tx,
            "season_owners",
            {"season_id": season_id, "owner_id": owner, "source": "CREATOR_AT_CREATION"},
        )
        insert_row(
            tx,
            "season_tracks",
            {
                "id": uuid.uuid4(),
                "season_id": season_id,
                "planning_state": "PLANNED",
                "release_state": "NOT_SCHEDULED",
            },
        )
        if episode_id is not None:
            insert_row(
                tx,
                "episodes",
                {
                    "id": episode_id,
                    "season_id": season_id,
                    "episode_number": 1,
                    "state": "PLANNED",
                    "approved_scope_hash": canonical_hash(season_scope()),
                },
            )
            insert_row(
                tx,
                "episode_tracks",
                {
                    "id": uuid.uuid4(),
                    "episode_id": episode_id,
                    "production_state": "PLANNED",
                    "release_state": "UNSCHEDULED",
                },
            )
    return {"season_id": season_id, "episode_id": episode_id, "principal": principal}


def _seed_extension(db: Database, season_id: UUID) -> UUID:
    with db.transaction() as tx:
        extension_id = uuid.uuid4()
        insert_row(
            tx,
            "season_extensions",
            {
                "id": extension_id,
                "season_id": season_id,
                "episode_start": 5,
                "episode_end": 8,
                "planning_state": "PLANNED",
                "revision": 0,
                "content_revision": 0,
            },
        )
        return extension_id


def _scope_of(
    scope: dict, *, shape: str = "episode", extension_id: UUID | None = None
) -> FenceScope:
    return FenceScope(
        season_id=scope["season_id"],
        episode_id=scope["episode_id"] if shape == "episode" else None,
        extension_id=extension_id,
        track="planning",
    )


def _payload(scope: dict, *, revision: int = 0, extension_id: UUID | None = None):
    return V3ScopedStepInput(
        season_id=scope["season_id"],
        episode_id=scope["episode_id"] if extension_id is None else None,
        extension_id=extension_id,
        track="planning" if scope["episode_id"] is None or extension_id else "production",
        expected_content_revision=revision,
    )


def _enqueue(
    db: Database,
    world,
    scope: dict,
    *,
    revision: int = 0,
    key: str | None = None,
    extension_id: UUID | None = None,
):
    payload = _payload(scope, revision=revision, extension_id=extension_id)
    key = key or f"fence:{uuid.uuid4().hex[:10]}"
    with db.transaction() as tx:
        return world.jobs.enqueue(
            tx,
            job_type=_TEST_TYPE,
            semantic_key=key,
            payload=payload,
            season_id=scope["season_id"],
            episode_id=payload.episode_id,
            extension_id=extension_id,
            track=payload.track,
            logical_work_id=key,
        )


def _bump(db: Database, table: str, where_col: str, where_val: UUID, *, amount: int = 1) -> None:
    with db.transaction() as tx:
        tx.execute(
            f"UPDATE {table} SET content_revision = content_revision + %s "  # noqa: S608
            f"WHERE {where_col} = %s",
            (amount, where_val),
        )


def _cancel_scope(db: Database, scope: dict, *, season: bool = True, episode: bool = False) -> None:
    with db.transaction() as tx:
        if season:
            tx.execute(
                "UPDATE season_tracks SET cancelled_at = now() WHERE season_id = %s",
                (scope["season_id"],),
            )
        if episode and scope["episode_id"] is not None:
            tx.execute(
                "UPDATE episode_tracks SET cancelled_at = now() WHERE episode_id = %s",
                (scope["episode_id"],),
            )


def _begin_op(db: Database, world, job_id: UUID, *, state=ProviderOperationState.SUBMITTED) -> UUID:
    token = f"fence-op:{job_id}"
    with db.transaction() as tx:
        op = provider_ops.begin(
            tx,
            provider="llm-gateway",
            operation_kind="llm.subscription",
            client_token=token,
            request_hash="a" * 64,
            job_id=job_id,
            deadline_at=world.fakes.clock.now(),
            now=world.fakes.clock.now(),
        )
        if state is not ProviderOperationState.PENDING_SUBMIT:
            provider_ops.record_result(
                tx,
                op.operation_id,
                ProviderOperationResult(
                    operation_id=op.operation_id,
                    state=state,
                    provenance=Provenance.LIVE_PROVIDER,
                ),
                now=world.fakes.clock.now(),
            )
        return op.operation_id


def _seed_invocation(db: Database, job_id: UUID, operation_id: UUID, scope: dict) -> str:
    """The llm_invocations row a real LlmStep begin writes (A0 §5.6), so the
    cancel-forwarding and recovery paths see the invocation identity."""
    invocation_id = uuid.uuid4()
    with db.transaction() as tx:
        insert_row(
            tx,
            "llm_invocations",
            {
                "id": uuid.uuid4(),
                "logical_call_id": f"fence-logical:{job_id}",
                "invocation_id": invocation_id,
                "operation_id": operation_id,
                "job_id": job_id,
                "season_id": scope["season_id"],
                "episode_id": scope["episode_id"],
                "profile": "fence",
                "model": "fake-model",
                "max_budget_microusd": 1_000_000,
                "frozen_call_text": "frozen",
                "frozen_call_sha256": "a" * 64,
                "policy_identity": "fake-identity",
            },
        )
    return str(invocation_id)


def _result(operation_id: UUID, state=ProviderOperationState.SUCCEEDED) -> ProviderOperationResult:
    return ProviderOperationResult(
        operation_id=operation_id,
        state=state,
        provenance=Provenance.LIVE_PROVIDER,
    )


def _principal() -> Principal:
    return Principal(principal_id="svc:fence-reconciler", kind=PrincipalKind.SCHEDULER)


# --- §3.1: the helper itself ----------------------------------------------------------------------


def test_fence_admits_current_rejects_stale_and_cancelled(db, world) -> None:
    scope = _seed_scope(db, world)
    with db.transaction() as tx:
        assert fence(tx, _scope_of(scope), expected=0) == 0
    _bump(db, "episode_tracks", "episode_id", scope["episode_id"])
    with db.transaction() as tx, pytest.raises(StaleContentRevision):
        fence(tx, _scope_of(scope), expected=0)
    # N3-4: cancellation refuses INDEPENDENTLY of revision equality — the track is
    # at the expected revision, but cancelled_at is set.
    _cancel_scope(db, scope, season=False, episode=True)
    with db.transaction() as tx, pytest.raises(ScopeCancelled):
        fence(tx, _scope_of(scope), expected=1)
    # an ancestor cancellation refuses a season-scope job at the right revision
    season_only = _seed_scope(db, world, with_episode=False)
    _cancel_scope(db, season_only, season=True)
    with db.transaction() as tx, pytest.raises(ScopeCancelled):
        fence(tx, _scope_of(season_only, shape="season"), expected=0)
    # a fence value from the future is corruption: refuse, never classify
    fresh = _seed_scope(db, world, with_episode=False)
    with db.transaction() as tx, pytest.raises(Conflict):
        fence(tx, _scope_of(fresh, shape="season"), expected=99)


def test_fence_classify_classifies_instead_of_raising(db, world) -> None:
    scope = _seed_scope(db, world)
    with db.transaction() as tx:
        assert fence_classify(tx, _scope_of(scope), expected=0) == "current"
    _bump(db, "episode_tracks", "episode_id", scope["episode_id"])
    with db.transaction() as tx:
        assert fence_classify(tx, _scope_of(scope), expected=0) == "stale"
    _cancel_scope(db, scope, season=False, episode=True)
    with db.transaction() as tx:
        assert fence_classify(tx, _scope_of(scope), expected=1) == "cancelled"


# --- §3.3: scope resolution ----------------------------------------------------------------------


def test_season_bump_alone_does_not_stale_episode_work(db, world) -> None:
    """§3.3: an episode job fences on the EPISODE track; the season lock is the
    cancellation-check ancestor only. A season-scope bump leaves episode work
    current by design."""
    scope = _seed_scope(db, world)
    _bump(db, "season_tracks", "season_id", scope["season_id"])
    with db.transaction() as tx:
        assert fence_classify(tx, _scope_of(scope), expected=0) == "current"
    _bump(db, "episode_tracks", "episode_id", scope["episode_id"])
    with db.transaction() as tx:
        assert fence_classify(tx, _scope_of(scope), expected=0) == "stale"


def test_extension_scope_fences_on_the_extension_row(db, world) -> None:
    scope = _seed_scope(db, world, with_episode=False)
    extension_id = _seed_extension(db, scope["season_id"])
    ext_scope = _scope_of(scope, shape="extension", extension_id=extension_id)
    with db.transaction() as tx:
        assert fence_classify(tx, ext_scope, expected=0) == "current"
    _bump(db, "season_tracks", "season_id", scope["season_id"])
    with db.transaction() as tx:
        # the ancestor moved, the extension fence did not: extension work stays current
        assert fence_classify(tx, ext_scope, expected=0) == "current"
    _bump(db, "season_extensions", "id", extension_id)
    with db.transaction() as tx:
        assert fence_classify(tx, ext_scope, expected=0) == "stale"


# --- §3.2 enqueue: the front door ----------------------------------------------------------------


def test_enqueue_refuses_stale_and_cancelled_before_any_write(db, world) -> None:
    scope = _seed_scope(db, world)
    _bump(db, "episode_tracks", "episode_id", scope["episode_id"])
    with pytest.raises(StaleContentRevision), db.transaction() as tx:
        world.jobs.enqueue(
            tx,
            job_type=_TEST_TYPE,
            semantic_key="fence:stale",
            payload=_payload(scope, revision=0),
            season_id=scope["season_id"],
            episode_id=scope["episode_id"],
            track="production",
            logical_work_id="fence:stale",
        )
    with db.transaction(readonly=True) as tx:
        assert tx.fetchval("SELECT count(*) FROM jobs WHERE semantic_key = 'fence:stale'") == 0
    # N3-4: enqueue after a committed cancellation sweep cannot pass on revision
    # equality — no job row exists.
    _cancel_scope(db, scope, season=True)
    with pytest.raises(ScopeCancelled), db.transaction() as tx:
        world.jobs.enqueue(
            tx,
            job_type=_TEST_TYPE,
            semantic_key="fence:cancelled",
            payload=_payload(scope, revision=1),
            season_id=scope["season_id"],
            episode_id=scope["episode_id"],
            track="production",
            logical_work_id="fence:cancelled",
        )
    with db.transaction(readonly=True) as tx:
        assert tx.fetchval("SELECT count(*) FROM jobs WHERE semantic_key = 'fence:cancelled'") == 0


def test_enqueue_admits_current_and_replays(db, world) -> None:
    scope = _seed_scope(db, world)
    first = _enqueue(db, world, scope, key="fence:current", revision=0)
    assert first.created
    replay = _enqueue(db, world, scope, key="fence:current", revision=0)
    assert not replay.created and replay.job_id == first.job_id


def test_enqueue_requires_a_wellformed_fence_value(db, world) -> None:
    scope = _seed_scope(db, world)
    payload = _payload(scope, revision=0).model_copy(update={"expected_content_revision": -1})
    with pytest.raises(SchemaInvalid), db.transaction() as tx:
        world.jobs.enqueue(
            tx,
            job_type=_TEST_TYPE,
            semantic_key="fence:malformed",
            payload=payload,
            season_id=scope["season_id"],
            episode_id=scope["episode_id"],
            track="production",
            logical_work_id="fence:malformed",
        )


# --- §3.2 claim: the admission arm ---------------------------------------------------------------


def test_claim_admission_finishes_stale_candidates_without_running_the_handler(db, world) -> None:
    scope = _seed_scope(db, world)
    enqueued = _enqueue(db, world, scope, key="fence:claim-stale", revision=0)
    _bump(db, "episode_tracks", "episode_id", scope["episode_id"])
    claimed = world.jobs.claim("production", worker_id="w-fence", lease_ms=60_000)
    assert claimed is None or claimed.id != enqueued.job_id
    job = world.jobs.get(enqueued.job_id)
    assert job.status is JobStatus.CANCELLED
    assert job.error_code == "STALE_CONTENT"
    assert job.outcome["reason"] == "stale_content_revision"
    assert job.outcome["expected"] == 0 and job.outcome["actual"] == 1


def test_claim_admission_refuses_cancelled_scope_candidates(db, world) -> None:
    scope = _seed_scope(db, world)
    enqueued = _enqueue(db, world, scope, key="fence:claim-cancelled", revision=0)
    _cancel_scope(db, scope, season=True)
    claimed = world.jobs.claim("production", worker_id="w-fence", lease_ms=60_000)
    assert claimed is None or claimed.id != enqueued.job_id
    job = world.jobs.get(enqueued.job_id)
    assert job.status is JobStatus.CANCELLED
    assert job.error_code == "SCOPE_CANCELLED"


def test_claim_leases_current_and_waiting_external_normally(db, world) -> None:
    scope = _seed_scope(db, world)
    enqueued = _enqueue(db, world, scope, key="fence:claim-ok", revision=0)
    claimed = world.jobs.claim("production", worker_id="w-fence", lease_ms=60_000)
    assert claimed is not None and claimed.id == enqueued.job_id
    world.jobs.finish(
        claimed.id,
        worker_id="w-fence",
        outcome=WaitExternal(external_id="ext-1", poll_after_ms=0),
    )
    # a WAITING_EXTERNAL poll leases normally even while its scope moved: polling
    # is observation; the result is fenced at collection (§3.2).
    _bump(db, "episode_tracks", "episode_id", scope["episode_id"])
    poll = world.jobs.claim("production", worker_id="w-fence", lease_ms=60_000)
    assert poll is not None and poll.id == enqueued.job_id


def test_first_fenced_mutation_after_premature_admission_raises_scope_cancelled(db, world) -> None:
    """N3-4 admission-first: a job admitted before the sweep commits leases and
    may run — but its first fenced mutation raises ScopeCancelled, never a write."""
    scope = _seed_scope(db, world)
    _enqueue(db, world, scope, key="fence:pre-cancel", revision=0)
    claimed = world.jobs.claim("production", worker_id="w-fence", lease_ms=60_000)
    assert claimed is not None
    # the sweep commits while the handler runs
    _cancel_scope(db, scope, season=True)
    with pytest.raises(ScopeCancelled), db.transaction() as tx:
        fence(tx, _scope_of(scope), expected=0)
    # never a write: no provider operation was begun for the handler
    with db.transaction(readonly=True) as tx:
        assert (
            tx.fetchval("SELECT count(*) FROM provider_operations WHERE job_id = %s", (claimed.id,))
            == 0
        )


# --- §3.4 + N3-6: the collector -------------------------------------------------------------------


class _FakeAsset:
    def __init__(self, key: str) -> None:
        self.asset_id = uuid.uuid4()
        self.object_key = f"v3/{key}.bin"
        self.sha256 = "c" * 64


def _collect(
    db,
    world,
    job_id,
    operation_id,
    *,
    worker_id: str | None = "w-fence",
    settle_calls: list | None = None,
    accept_calls: list | None = None,
    persist_raises: bool = False,
    prepared_count: int = 1,
):
    def persist(tx, item):
        if persist_raises:
            raise RuntimeError("injected mid-transaction failure")
        return _FakeAsset(f"out-{item}")

    def accept(tx, job_row, assets):
        if accept_calls is not None:
            accept_calls.append([str(a.asset_id) for a in assets])
        tx.execute(
            "INSERT INTO jobs (id, job_type, queue, semantic_key, input_hash, input, status) "
            "VALUES (%s, 'v3.fence.accepted', 'production', %s, %s, %s, 'QUEUED') "
            "ON CONFLICT DO NOTHING",
            (uuid.uuid4(), f"accepted:{job_id}", "d" * 64, jsonb({"mark": str(job_row["id"])})),
        )

    def settle():
        if settle_calls is not None:
            settle_calls.append(operation_id)

    return collect_paid_result(
        world.db,
        jobs=world.jobs,
        job_id=job_id,
        operation_id=operation_id,
        result=_result(operation_id),
        now=world.fakes.clock.now(),
        prepared=list(range(prepared_count)),
        persist=persist,
        accept=accept,
        settle=settle,
        worker_id=worker_id,
        receipt_refs=[],
    )


def _seed_collectable_job(db, world, scope: dict, *, with_op: bool = True):
    enqueued = _enqueue(db, world, scope, key=f"fence:collect:{uuid.uuid4().hex[:6]}")
    claimed = world.jobs.claim("production", worker_id="w-fence", lease_ms=300_000)
    assert claimed is not None and claimed.id == enqueued.job_id
    operation_id = _begin_op(db, world, enqueued.job_id) if with_op else None
    return enqueued.job_id, operation_id, claimed


def test_stale_result_quarantined_money_normal_no_installation(db, world) -> None:
    scope = _seed_scope(db, world)
    job_id, operation_id, _claimed = _seed_collectable_job(db, world, scope)
    # the amendment lands while the operation ran: the fence moved
    _bump(db, "episode_tracks", "episode_id", scope["episode_id"])
    settle_calls: list = []
    accept_calls: list = []
    collected = _collect(
        db, world, job_id, operation_id, settle_calls=settle_calls, accept_calls=accept_calls
    )
    assert collected.classification == "stale"
    assert collected.installed is False
    assert accept_calls == []  # never installed
    assert settle_calls == [operation_id]  # money accounted normally (§3.4)
    with db.transaction(readonly=True) as tx:
        evidence = tx.fetchone("SELECT * FROM stale_artifacts WHERE job_id = %s", (job_id,))
        assert evidence is not None
        assert evidence["reason"] == "stale_content_revision"
        assert evidence["expected_content_revision"] == 0
        assert evidence["actual_content_revision"] == 1
        assert evidence["artifact_refs"] and evidence["artifact_refs"][0]["sha256"] == "c" * 64
        # no continuation is enqueued from quarantined work
        assert (
            tx.fetchval(
                "SELECT count(*) FROM jobs WHERE semantic_key = %s", (f"accepted:{job_id}",)
            )
            == 0
        )


def test_current_result_with_live_lease_installs(db, world) -> None:
    scope = _seed_scope(db, world)
    job_id, operation_id, _claimed = _seed_collectable_job(db, world, scope)
    accept_calls: list = []
    settle_calls: list = []
    collected = _collect(
        db, world, job_id, operation_id, accept_calls=accept_calls, settle_calls=settle_calls
    )
    assert collected.classification == "current"
    assert collected.installed is True
    assert len(accept_calls) == 1
    assert settle_calls == [operation_id]
    with db.transaction(readonly=True) as tx:
        assert tx.fetchval("SELECT count(*) FROM stale_artifacts WHERE job_id = %s", (job_id,)) == 0


def test_collector_rolls_back_whole_on_injected_midtransaction_failure(db, world) -> None:
    scope = _seed_scope(db, world)
    job_id, operation_id, _claimed = _seed_collectable_job(db, world, scope)
    with pytest.raises(RuntimeError):
        _collect(db, world, job_id, operation_id, persist_raises=True)
    with db.transaction(readonly=True) as tx:
        # N3-6: registration, result, quarantine and acceptance are ONE transaction
        assert (
            tx.fetchval("SELECT state FROM provider_operations WHERE id = %s", (operation_id,))
            == "SUBMITTED"
        )
        assert tx.fetchval("SELECT count(*) FROM stale_artifacts WHERE job_id = %s", (job_id,)) == 0
        assert (
            tx.fetchval(
                "SELECT count(*) FROM jobs WHERE semantic_key = %s", (f"accepted:{job_id}",)
            )
            == 0
        )


def test_crash_between_result_and_settlement_rederives_settlement_once(db, world) -> None:
    scope = _seed_scope(db, world)
    job_id, operation_id, _claimed = _seed_collectable_job(db, world, scope)
    # first pass: the result transaction commits; the worker dies BEFORE settle
    # (settle_calls=None models the crash — nothing after the commit ran)
    first = _collect(db, world, job_id, operation_id)
    assert first.operation_state == "SUCCEEDED"
    settle_calls: list = []
    accept_calls: list = []
    # the next pass re-collects (terminal replay) and settlement re-derives once
    second = _collect(
        db, world, job_id, operation_id, settle_calls=settle_calls, accept_calls=accept_calls
    )
    assert second.operation_state == "SUCCEEDED"
    assert second.installed is False  # a replay never re-installs
    assert accept_calls == []
    assert settle_calls == [operation_id]
    with db.transaction(readonly=True) as tx:
        assert tx.fetchval("SELECT count(*) FROM stale_artifacts WHERE job_id = %s", (job_id,)) == 0


def test_recovery_collection_needs_no_lease_and_quarantines(db, world) -> None:
    """The recovery arm of the same collector: no worker lease required (§3.2),
    classification through fence_classify, quarantine committed without
    installation — settle still runs (money normal)."""
    scope = _seed_scope(db, world)
    job_id, operation_id, _claimed = _seed_collectable_job(db, world, scope)
    _bump(db, "episode_tracks", "episode_id", scope["episode_id"])
    settle_calls: list = []
    accept_calls: list = []
    collected = _collect(
        db,
        world,
        job_id,
        operation_id,
        worker_id=None,
        settle_calls=settle_calls,
        accept_calls=accept_calls,
    )
    assert collected.classification == "stale"
    assert collected.installed is False
    assert accept_calls == []
    assert settle_calls == [operation_id]


def test_current_collection_with_lost_lease_stops_without_finishing(db, world) -> None:
    scope = _seed_scope(db, world)
    job_id, operation_id, _claimed = _seed_collectable_job(db, world, scope)
    # the lease is revoked (a cancellation won the race) before collection
    world.jobs.cancel(job_id, reason="won the race")
    with pytest.raises(LlmLeaseLost):
        _collect(db, world, job_id, operation_id, worker_id="w-fence")
    # stop-without-finish: the operation stays as it was, nothing collected
    with db.transaction(readonly=True) as tx:
        assert (
            tx.fetchval("SELECT state FROM provider_operations WHERE id = %s", (operation_id,))
            == "SUBMITTED"
        )


# --- §3.2: the paid submit admission seam (N3R3-2) ------------------------------------------------


def _seed_paid_scaffold(db: Database, scope: dict) -> UUID:
    """An EPISODE budget account + ACTIVE reservation for paid-path tests."""
    with db.transaction() as tx:
        account_id = uuid.uuid4()
        insert_row(
            tx,
            "budget_accounts",
            {
                "id": account_id,
                "scope_kind": "EPISODE",
                "season_id": scope["season_id"],
                "episode_id": scope["episode_id"],
                "cap_micro_usd": 10_000_000,
            },
        )
        # 0033: a V3 reservation names a budgeted step of its account kind
        tx.execute(
            "INSERT INTO budget_steps (season_id, step_key, cap_micro_usd) "
            "VALUES (%s, 'step_06', 10000000) ON CONFLICT (season_id, step_key) DO NOTHING",
            (scope["season_id"],),
        )
        reservation_id = uuid.uuid4()
        insert_row(
            tx,
            "reservations",
            {
                "id": reservation_id,
                "account_id": account_id,
                "request_id": uuid.uuid4(),
                "semantic_key": f"fence-res:{reservation_id}",
                "request_hash": "b" * 64,
                "category": "GPU_GENERATION",
                "queue": "production",
                "step_key": "step_06",
                "provider": "runpod",
                "operation_kind": "render.comfy",
                "price": {"unit_micro_usd": 1, "units": "gpu.second", "schema_version": "1.0"},
                "ceilings": {"timeout_ms": 60000, "max_units": 10, "schema_version": "1.0"},
                "reserved_micro_usd": 1_000_000,
                "state": "ACTIVE",
                "expires_at": tx.fetchval("SELECT now() + interval '1 hour'"),
            },
        )
        return reservation_id


def test_paid_submit_admission_orders_fence_then_lease_then_v3_begin(db, world) -> None:
    scope = _seed_scope(db, world)
    reservation_id = _seed_paid_scaffold(db, scope)
    job_id, _op, _claimed = _seed_collectable_job(db, world, scope, with_op=False)
    now = world.fakes.clock.now()
    with db.transaction() as tx:
        paid_submit_admission(
            tx, job_row=world.jobs.get(job_id), worker_id="w-fence", jobs=world.jobs, now=now
        )
        op = begin_v3(
            tx,
            provider="runpod",
            operation_kind="render.comfy",
            client_token=f"paid:{job_id}",
            request_hash="e" * 64,
            job_id=job_id,
            deadline_at=now,
            now=now,
            reservation_id=reservation_id,
        )
        assert op.state is ProviderOperationState.PENDING_SUBMIT
    # stale scope: the seam refuses BEFORE any begin — no provider call, no money
    other_scope = _seed_scope(db, world)
    other_job, _op2, _c2 = _seed_collectable_job(db, world, other_scope, with_op=False)
    _bump(db, "episode_tracks", "episode_id", other_scope["episode_id"])
    with pytest.raises(StaleContentRevision), db.transaction() as tx:
        paid_submit_admission(
            tx, job_row=world.jobs.get(other_job), worker_id="w-fence", jobs=world.jobs, now=now
        )
    with db.transaction(readonly=True) as tx:
        assert (
            tx.fetchval("SELECT count(*) FROM provider_operations WHERE job_id = %s", (other_job,))
            == 0
        )


def test_begin_v3_refuses_an_inactive_reservation_atomically(db, world) -> None:
    scope = _seed_scope(db, world)
    reservation_id = _seed_paid_scaffold(db, scope)
    job_id, _op, _claimed = _seed_collectable_job(db, world, scope, with_op=False)
    with db.transaction() as tx:
        tx.execute(
            "UPDATE reservations SET state = 'RELEASED', closed_at = now(), "
            "closed_reason = 'test release' WHERE id = %s",
            (reservation_id,),
        )
    now = world.fakes.clock.now()
    with pytest.raises(Conflict), db.transaction() as tx:
        paid_submit_admission(
            tx, job_row=world.jobs.get(job_id), worker_id="w-fence", jobs=world.jobs, now=now
        )
        begin_v3(
            tx,
            provider="runpod",
            operation_kind="render.comfy",
            client_token=f"paid2:{job_id}",
            request_hash="e" * 64,
            job_id=job_id,
            deadline_at=now,
            now=now,
            reservation_id=reservation_id,
        )
    with db.transaction(readonly=True) as tx:
        # the eligibility refusal rolled the INSERT back whole (N3R3-2)
        assert (
            tx.fetchval(
                "SELECT count(*) FROM provider_operations WHERE client_token = %s",
                (f"paid2:{job_id}",),
            )
            == 0
        )


def test_resubmit_allowed_v3_rearms_not_found_with_own_eligibility(db, world) -> None:
    scope = _seed_scope(db, world)
    reservation_id = _seed_paid_scaffold(db, scope)
    job_id, _op, _claimed = _seed_collectable_job(db, world, scope, with_op=False)
    now = world.fakes.clock.now()
    with db.transaction() as tx:
        op = begin_v3(
            tx,
            provider="runpod",
            operation_kind="render.comfy",
            client_token=f"rearm:{job_id}",
            request_hash="f" * 64,
            job_id=job_id,
            deadline_at=now,
            now=now,
            reservation_id=reservation_id,
        )
        provider_ops.record_result(
            tx,
            op.operation_id,
            ProviderOperationResult(
                operation_id=op.operation_id,
                state=ProviderOperationState.NOT_FOUND,
                error_code="PROVIDER_NO_RECORD",
                provenance=Provenance.LIVE_PROVIDER,
            ),
            now=now,
        )
    with db.transaction() as tx:
        rearmed = resubmit_allowed_v3(tx, op.operation_id, now=now, deadline_at=now)
        assert rearmed.state is ProviderOperationState.PENDING_SUBMIT
        assert rearmed.attempt == 2
    # an ineligible reservation refuses the rearm and rolls it back
    with db.transaction() as tx:
        tx.execute(
            "UPDATE reservations SET state = 'RELEASED', closed_at = now(), "
            "closed_reason = 'test release' WHERE id = %s",
            (reservation_id,),
        )
    with pytest.raises(Conflict), db.transaction() as tx:
        resubmit_allowed_v3(tx, op.operation_id, now=now, deadline_at=now)
    with db.transaction(readonly=True) as tx:
        assert (
            tx.fetchval("SELECT state FROM provider_operations WHERE id = %s", (op.operation_id,))
            == "PENDING_SUBMIT"
        )


# --- §3.2: the V3 reconciliation arm (N3R3-1) -------------------------------------------------------


def _quarantined_reconciliation_job(db, world, scope: dict) -> tuple[UUID, UUID]:
    job_id, operation_id, _claimed = _seed_collectable_job(db, world, scope)
    now = world.fakes.clock.now()
    with db.transaction() as tx:
        provider_ops.record_result(tx, operation_id, _result(operation_id), now=now)
    world.jobs.finish(
        job_id, worker_id="w-fence", outcome=NeedsReconciliation(detail="test quarantine")
    )
    return job_id, operation_id


def test_stale_needs_reconciliation_resolves_quarantined_and_refuses_resume(db, world) -> None:
    scope = _seed_scope(db, world)
    job_id, _operation_id = _quarantined_reconciliation_job(db, world, scope)
    _bump(db, "episode_tracks", "episode_id", scope["episode_id"])
    with pytest.raises(InvalidTransition):
        world.jobs.resolve_reconciliation(
            job_id, actor=_principal(), resolution="RESUME", evidence="stale resume refused"
        )
    resolved = world.jobs.resolve_reconciliation(
        job_id, actor=_principal(), resolution="SUCCEEDED", evidence="recorded success"
    )
    assert resolved.status is JobStatus.SUCCEEDED
    assert resolved.outcome["quarantined"] is True
    with db.transaction(readonly=True) as tx:
        assert tx.fetchval("SELECT count(*) FROM stale_artifacts WHERE job_id = %s", (job_id,)) == 1


def test_current_needs_reconciliation_resumes_like_v1(db, world) -> None:
    scope = _seed_scope(db, world)
    job_id, _operation_id = _quarantined_reconciliation_job(db, world, scope)
    resumed = world.jobs.resolve_reconciliation(
        job_id,
        actor=_principal(),
        resolution="RESUME",
        evidence="resume",
        worker_id="w-resume",
        lease_ms=60_000,
    )
    assert resumed.status is JobStatus.RUNNING
    assert resumed.lease_owner == "w-resume"


# --- §4/§4.1: cancellation and cancelled-operation recovery (A-T12a's corrected row) --------------


def test_cancel_in_joins_the_caller_transaction_and_revokes_the_lease(db, world) -> None:
    scope = _seed_scope(db, world)
    job_id, _operation_id, _claimed = _seed_collectable_job(db, world, scope)
    with db.transaction() as tx:
        cancelled = world.jobs.cancel_in(tx, job_id, reason="amendment sweep")
    assert cancelled.status is JobStatus.CANCELLED
    assert cancelled.lease_owner is None
    # the stale worker stops under the lease guard: finish/heartbeat refused
    with pytest.raises(Conflict):
        world.jobs.heartbeat(job_id, worker_id="w-fence", lease_ms=60_000)
    with pytest.raises(Conflict):
        world.jobs.finish(job_id, worker_id="w-fence", outcome=NeedsReconciliation(detail="x"))
    # the external operation is untouched (§4: exposure and receipts retained)
    with db.transaction(readonly=True) as tx:
        assert (
            tx.fetchval(
                "SELECT count(*) FROM provider_operations WHERE job_id = %s "
                "AND state = 'SUBMITTED'",
                (job_id,),
            )
            == 1
        )


def test_cancel_in_needs_reconciliation_jobs_are_never_cancelled(db, world) -> None:
    scope = _seed_scope(db, world)
    job_id, _operation_id = _quarantined_reconciliation_job(db, world, scope)
    with pytest.raises(InvalidTransition), db.transaction() as tx:
        world.jobs.cancel_in(tx, job_id, reason="sweep must skip me")


def test_settle_cancelled_operations_paid_arm_stays_cancelled_with_evidence(db, world) -> None:
    from microdrama.core.jobs import JobService  # noqa: F401 - the arm's home

    scope = _seed_scope(db, world)
    job_id, operation_id, _claimed = _seed_collectable_job(db, world, scope)
    with db.transaction() as tx:
        world.jobs.cancel_in(tx, job_id, reason="operator cancelled the season episode")
    settle_calls: list[UUID] = []

    def settler() -> None:
        settle_calls.append(operation_id)

    result = _result(operation_id)
    with db.transaction() as tx:
        settled = world.jobs.settle_cancelled_operations(
            tx,
            job_id=job_id,
            results=[result],
            actor=_principal(),
            evidence="provider answered SUCCEEDED after the cancel",
        )
    settler()  # money posts after commit (exactly-once per canonical receipt)
    assert settled.status is JobStatus.CANCELLED  # stays CANCELLED (§4.1)
    assert settled.outcome["settled_after_cancel"]["states"] == ["SUCCEEDED"]
    assert settle_calls == [operation_id]
    with db.transaction(readonly=True) as tx:
        evidence = tx.fetchone("SELECT * FROM stale_artifacts WHERE job_id = %s", (job_id,))
        assert evidence is not None
        # the scope was NOT cancelled (job-only cancel at unchanged revision): the
        # N3-4 equal-revision cancellation case
        assert evidence["reason"] == "cancelled_operation_result"
        assert evidence["expected_content_revision"] == evidence["actual_content_revision"]


def test_settle_cancelled_operations_paid_pending_submit_uses_not_found_only(db, world) -> None:
    """A0 restricts PENDING_SUBMIT→CANCELLED to llm.subscription: the paid arm's
    PENDING_SUBMIT settles NOT_FOUND with no-execution evidence, and records its
    actual state when the provider found the work."""
    scope = _seed_scope(db, world)
    job_id, _operation_id, _claimed = _seed_collectable_job(db, world, scope, with_op=False)
    reservation_id = _seed_paid_scaffold(db, scope)
    now = world.fakes.clock.now()
    with db.transaction() as tx:
        op = begin_v3(
            tx,
            provider="runpod",
            operation_kind="render.comfy",
            client_token=f"pend:{job_id}",
            request_hash="9" * 64,
            job_id=job_id,
            deadline_at=now,
            now=now,
            reservation_id=reservation_id,
        )
    with db.transaction() as tx:
        world.jobs.cancel_in(tx, job_id, reason="cancelled before dispatch")
    not_found = ProviderOperationResult(
        operation_id=op.operation_id,
        state=ProviderOperationState.NOT_FOUND,
        error_code="PROVIDER_NO_RECORD",
        provenance=Provenance.LIVE_PROVIDER,
    )
    with db.transaction() as tx:
        settled = world.jobs.settle_cancelled_operations(
            tx, job_id=job_id, results=[not_found], actor=_principal(), evidence="never launched"
        )
    assert settled.outcome["settled_after_cancel"]["states"] == ["NOT_FOUND"]


def test_recovery_discovery_and_completion_predicate(db, world) -> None:
    """§4.1 discovery: unresolved operations of CANCELLED jobs, terminal-with-
    incomplete-aftermath (the crash window an in-flight-only scan never re-sees),
    and idempotent retry until complete (N3R2-4/N3R4-1)."""
    from microdrama.core.v3_recovery import discover_recovery_candidates

    scope = _seed_scope(db, world)
    job_id, operation_id, _claimed = _seed_collectable_job(db, world, scope)
    with db.transaction() as tx:
        world.jobs.cancel_in(tx, job_id, reason="cancelled mid-flight")
    with db.transaction(readonly=True) as tx:
        candidates = discover_recovery_candidates(tx)
    mine = [c for c in candidates if c.job_id == job_id]
    assert mine and mine[0].unresolved is True
    # settle through the paid arm: the aftermath completes and the pass forgets it
    with db.transaction() as tx:
        world.jobs.settle_cancelled_operations(
            tx,
            job_id=job_id,
            results=[_result(operation_id)],
            actor=_principal(),
            evidence="pass settle",
        )
    with db.transaction(readonly=True) as tx:
        assert [c for c in discover_recovery_candidates(tx) if c.job_id == job_id] == []


def test_recovery_rediscovery_after_crash_between_result_and_aftermath(db, world) -> None:
    """N3R4-1: the durable completion predicate retries idempotently — a crash
    after the result commit but before the job's aftermath is rediscovered."""
    from microdrama.core.v3_recovery import discover_recovery_candidates

    scope = _seed_scope(db, world)
    job_id, operation_id, _claimed = _seed_collectable_job(db, world, scope)
    with db.transaction() as tx:
        world.jobs.cancel_in(tx, job_id, reason="cancelled mid-flight")
    # the provider result lands (the worker's last committed transaction) but the
    # aftermath never runs — the crash window
    with db.transaction() as tx:
        provider_ops.record_result(
            tx, operation_id, _result(operation_id), now=world.fakes.clock.now()
        )
    with db.transaction(readonly=True) as tx:
        candidates = [c for c in discover_recovery_candidates(tx) if c.job_id == job_id]
    assert candidates and candidates[0].unresolved is False
    assert candidates[0].needs_evidence is True  # the SUCCEEDED result is uninstalled
    assert candidates[0].needs_job_aftermath is True  # settled_after_cancel not recorded


def _seed_paid_recovery_job(db, world, scope: dict, *, stale: bool = False, end: str = "nr"):
    """A claimed V3 job carrying a durable paid operation (``render.comfy``) under
    an ACTIVE reservation. ``stale`` bumps the episode fence past the job's
    expected revision. ``end='nr'`` quarantines the job NEEDS_RECONCILIATION
    (the §4.1 stale population); ``end='cancelled'`` cancels it mid-flight (the
    §4.1 CANCELLED population — the sweep never cancels an NR job)."""
    enqueued = _enqueue(db, world, scope, key=f"fence:paidrec:{uuid.uuid4().hex[:6]}")
    claimed = world.jobs.claim("production", worker_id="w-fence", lease_ms=300_000)
    assert claimed is not None and claimed.id == enqueued.job_id
    reservation_id = _seed_paid_scaffold(db, scope)
    now = world.fakes.clock.now()
    with db.transaction() as tx:
        op = begin_v3(
            tx,
            provider="runpod",
            operation_kind="render.comfy",
            client_token=f"paidrec:{enqueued.job_id}",
            request_hash="7" * 64,
            job_id=enqueued.job_id,
            deadline_at=now,
            now=now,
            reservation_id=reservation_id,
        )
    if end == "cancelled":
        with db.transaction() as tx:
            world.jobs.cancel_in(tx, enqueued.job_id, reason="cancelled mid paid unit")
        return enqueued.job_id, op.operation_id, reservation_id
    if stale:
        _bump(db, "episode_tracks", "episode_id", scope["episode_id"])
    world.jobs.finish(
        enqueued.job_id,
        worker_id="w-fence",
        outcome=NeedsReconciliation(detail="crash mid paid unit"),
    )
    return enqueued.job_id, op.operation_id, reservation_id


def test_settle_cancelled_terminal_replay_settles_again_after_crash_before_money(db, world) -> None:
    """A3R-3: the settlement transaction committed but the money settler died.
    Rediscovery finds the still-ACTIVE reservation; the arm recognizes the
    already-recorded terminal result — no SUCCEEDED->SUCCEEDED transition —
    repairs its evidence/aftermath and re-runs the idempotent money settlement."""
    from microdrama.core.v3_recovery import run_recovery_pass

    scope = _seed_scope(db, world)
    job_id, operation_id, _reservation = _seed_paid_recovery_job(db, world, scope, end="cancelled")
    # pass A: the settlement transaction commits; the settler never runs (crash)
    with db.transaction() as tx:
        world.jobs.settle_cancelled_operations(
            tx,
            job_id=job_id,
            results=[_result(operation_id)],
            actor=_principal(),
            evidence="settled before the crash",
        )
    probe_calls: list[UUID] = []
    settle_calls: list[UUID] = []

    def probe(candidate):  # noqa: ANN001
        probe_calls.append(candidate.operation_id)
        return _result(candidate.operation_id)

    def settler(candidate):  # noqa: ANN001
        settle_calls.append(candidate.operation_id)

    dispositions = run_recovery_pass(
        world.db,
        jobs=world.jobs,
        clock=world.fakes.clock,
        paid_probe=probe,
        paid_settler=settler,
    )
    assert "paid:settled:SUCCEEDED" in dispositions
    assert probe_calls == [operation_id]
    assert settle_calls == [operation_id]  # the money re-ran after the replay commit
    with db.transaction(readonly=True) as tx:
        assert tx.fetchval("SELECT count(*) FROM stale_artifacts WHERE job_id = %s", (job_id,)) == 1
        assert (
            tx.fetchval("SELECT state FROM provider_operations WHERE id = %s", (operation_id,))
            == "SUCCEEDED"
        )
    assert world.jobs.get(job_id).status is JobStatus.CANCELLED


def test_settle_cancelled_validates_the_linked_operation(db, world) -> None:
    """A3R-3: the arm locks and validates each result's operation against the
    supplied job — a result for ANOTHER job's operation is refused before any
    write (no cross-job transition, no cross-job evidence)."""
    scope_a = _seed_scope(db, world)
    job_a, op_a, _claimed = _seed_collectable_job(db, world, scope_a)
    scope_b = _seed_scope(db, world)
    job_b, _op_b, _claimed_b = _seed_collectable_job(db, world, scope_b, with_op=False)
    with db.transaction() as tx:
        world.jobs.cancel_in(tx, job_b, reason="cancelled job B")
    with pytest.raises(SchemaInvalid), db.transaction() as tx:
        world.jobs.settle_cancelled_operations(
            tx,
            job_id=job_b,
            results=[_result(op_a)],
            actor=_principal(),
            evidence="a result that belongs to job A",
        )
    with db.transaction(readonly=True) as tx:
        # job A's operation is untouched and no evidence was invented for job B
        assert (
            tx.fetchval("SELECT state FROM provider_operations WHERE id = %s", (op_a,))
            == "SUBMITTED"
        )
        assert tx.fetchval("SELECT count(*) FROM stale_artifacts WHERE job_id = %s", (job_b,)) == 0


def test_recovery_pass_settles_stale_needs_reconciliation_paid(db, world) -> None:
    """A3R-4: a stale NEEDS_RECONCILIATION paid operation is probed and settled
    through the observation-only arm (routed in before RESUME/admission,
    N3R3-1): evidence and money land, the job STAYS NEEDS_RECONCILIATION for the
    operator's resolution."""
    from microdrama.core.v3_recovery import run_recovery_pass

    scope = _seed_scope(db, world)
    job_id, operation_id, _reservation = _seed_paid_recovery_job(db, world, scope, stale=True)
    probe_calls: list[UUID] = []
    settle_calls: list[UUID] = []

    def probe(candidate):  # noqa: ANN001
        probe_calls.append(candidate.operation_id)
        return _result(candidate.operation_id)

    def settler(candidate):  # noqa: ANN001
        settle_calls.append(candidate.operation_id)

    dispositions = run_recovery_pass(
        world.db,
        jobs=world.jobs,
        clock=world.fakes.clock,
        paid_probe=probe,
        paid_settler=settler,
    )
    assert "paid:settled:SUCCEEDED" in dispositions
    assert probe_calls == [operation_id]  # probed, not skipped
    assert settle_calls == [operation_id]
    job = world.jobs.get(job_id)
    assert job.status is JobStatus.NEEDS_RECONCILIATION  # the arm never resolves the job
    with db.transaction(readonly=True) as tx:
        assert (
            tx.fetchval("SELECT state FROM provider_operations WHERE id = %s", (operation_id,))
            == "SUCCEEDED"
        )
        evidence = tx.fetchone("SELECT * FROM stale_artifacts WHERE job_id = %s", (job_id,))
        assert evidence is not None
        assert evidence["reason"] == "stale_content_revision"


def test_recovery_pass_completes_accounting_after_quarantined_closure(db, world) -> None:
    """A3R-4: ``resolve_reconciliation(SUCCEEDED)`` closed a stale job while its
    reservation stayed ACTIVE and no money settled — discovery keeps the
    quarantined closure accountable until the idempotent settlement completes."""
    from microdrama.core.v3_recovery import run_recovery_pass

    scope = _seed_scope(db, world)
    job_id, operation_id, _reservation = _seed_paid_recovery_job(db, world, scope, stale=True)
    with db.transaction() as tx:
        provider_ops.record_result(
            tx, operation_id, _result(operation_id), now=world.fakes.clock.now()
        )
    resolved = world.jobs.resolve_reconciliation(
        job_id, actor=_principal(), resolution="SUCCEEDED", evidence="stale success recorded"
    )
    assert resolved.status is JobStatus.SUCCEEDED
    assert resolved.outcome["quarantined"] is True
    probe_calls: list[UUID] = []
    settle_calls: list[UUID] = []

    def probe(candidate):  # noqa: ANN001
        probe_calls.append(candidate.operation_id)
        return _result(candidate.operation_id)

    def settler(candidate):  # noqa: ANN001
        settle_calls.append(candidate.operation_id)

    dispositions = run_recovery_pass(
        world.db,
        jobs=world.jobs,
        clock=world.fakes.clock,
        paid_probe=probe,
        paid_settler=settler,
    )
    assert "paid:settled:SUCCEEDED" in dispositions
    assert probe_calls == [operation_id]
    assert settle_calls == [operation_id]  # the accounting the closure never ran
    with db.transaction(readonly=True) as tx:
        assert tx.fetchval("SELECT count(*) FROM stale_artifacts WHERE job_id = %s", (job_id,)) == 1
    assert world.jobs.get(job_id).status is JobStatus.SUCCEEDED  # stays closed


def test_recovery_keeps_unsubmitted_paid_failure_until_accounting_completes(db, world) -> None:
    """A3R-5: a legal PENDING_SUBMIT→FAILED result (lost submit acknowledgement,
    authoritative failure evidence with usage) never sets ``submitted_at``; the
    completion predicate is derived from the RESERVATION, so the ACTIVE hold
    keeps the recovery item discoverable until the settler closes it."""
    from microdrama.core.v3_recovery import run_recovery_pass

    scope = _seed_scope(db, world)
    job_id, operation_id, _reservation = _seed_paid_recovery_job(db, world, scope, end="cancelled")
    failed = ProviderOperationResult(
        operation_id=operation_id,
        state=ProviderOperationState.FAILED,
        error_code="PROVIDER_FAILED_WITH_USAGE",
        provenance=Provenance.LIVE_PROVIDER,
    )
    with db.transaction() as tx:
        world.jobs.settle_cancelled_operations(
            tx,
            job_id=job_id,
            results=[failed],
            actor=_principal(),
            evidence="authoritative failure with usage",
        )
    with db.transaction(readonly=True) as tx:
        assert (
            tx.fetchval(
                "SELECT submitted_at FROM provider_operations WHERE id = %s", (operation_id,)
            )
            is None
        )  # FAILED is not a submission state: the old predicate's blind spot
    settle_calls: list[UUID] = []

    def probe(candidate):  # noqa: ANN001
        return ProviderOperationResult(
            operation_id=candidate.operation_id,
            state=ProviderOperationState.FAILED,
            error_code="PROVIDER_FAILED_WITH_USAGE",
            provenance=Provenance.LIVE_PROVIDER,
        )

    def settler(candidate):  # noqa: ANN001
        settle_calls.append(candidate.operation_id)

    dispositions = run_recovery_pass(
        world.db,
        jobs=world.jobs,
        clock=world.fakes.clock,
        paid_probe=probe,
        paid_settler=settler,
    )
    assert "paid:settled:FAILED" in dispositions
    assert settle_calls == [operation_id]  # the usage charge finally settles
    assert world.jobs.get(job_id).status is JobStatus.CANCELLED


def test_recovery_pass_settles_an_ordinary_failed_paid_job(db, world) -> None:
    """The v3-cards fix-round BLOCKING finding: discovery now admits ORDINARY
    FAILED jobs (C1/#472), so the paid arm must settle the population its own
    sweep feeds it — before the guard was widened the pass raised
    InvalidTransition on the first ordinary failure, left its reservation held
    and aborted every remaining candidate."""
    from microdrama.core.v3_recovery import run_recovery_pass

    # candidate 2 first: the §4.1 CANCELLED population is the remaining
    # recovery work the abort used to strand (its helper claims a job, so it
    # must run while no other claimable job is queued)
    other = _seed_scope(db, world)
    cancelled_job, cancelled_op, _res = _seed_paid_recovery_job(db, world, other, end="cancelled")
    # candidate 1: the ORDINARY FAILED job — a terminal failure whose operation
    # is FAILED with the reservation still ACTIVE (A3R-5's failed-with-usage
    # hold) and an outcome carrying no reconciliation marker
    scope = _seed_scope(db, world)
    enqueued = _enqueue(db, world, scope, key=f"fence:ordfail:{uuid.uuid4().hex[:6]}")
    reservation_id = _seed_paid_scaffold(db, scope)
    now = world.fakes.clock.now()
    with db.transaction() as tx:
        op = begin_v3(
            tx,
            provider="runpod",
            operation_kind="render.comfy",
            client_token=f"ordfail:{enqueued.job_id}",
            request_hash="9" * 64,
            job_id=enqueued.job_id,
            deadline_at=now,
            now=now,
            reservation_id=reservation_id,
        )
        provider_ops.record_result(
            tx,
            op.operation_id,
            ProviderOperationResult(
                operation_id=op.operation_id,
                state=ProviderOperationState.FAILED,
                error_code="PROVIDER_FAILED_WITH_USAGE",
                provenance=Provenance.LIVE_PROVIDER,
            ),
            now=now,
        )
        tx.execute(
            "UPDATE jobs SET status = 'FAILED', defer_reason = NULL WHERE id = %s",
            (enqueued.job_id,),
        )
    settle_calls: list[UUID] = []

    def probe(candidate):  # noqa: ANN001
        if candidate.operation_state == "FAILED":
            return ProviderOperationResult(
                operation_id=candidate.operation_id,
                state=ProviderOperationState.FAILED,
                error_code="PROVIDER_FAILED_WITH_USAGE",
                provenance=Provenance.LIVE_PROVIDER,
            )
        return _result(candidate.operation_id)

    def settler(candidate):  # noqa: ANN001
        settle_calls.append(candidate.operation_id)

    dispositions = run_recovery_pass(
        world.db,
        jobs=world.jobs,
        clock=world.fakes.clock,
        paid_probe=probe,
        paid_settler=settler,
    )
    # the ordinary failure settled through the arm: the recorded terminal state
    # recognized idempotently, money posted after the commit — and the job
    # STAYS FAILED with no settled_after_cancel aftermath (that predicate is
    # the CANCELLED population's alone, N3R4-1)
    assert "paid:settled:FAILED" in dispositions
    assert op.operation_id in settle_calls
    job = world.jobs.get(enqueued.job_id)
    assert job.status is JobStatus.FAILED
    assert "settled_after_cancel" not in (job.outcome or {})
    # the pass continued past the ordinary failure and settled the remaining work
    assert "paid:settled:SUCCEEDED" in dispositions
    assert cancelled_op in settle_calls
    assert world.jobs.get(cancelled_job).status is JobStatus.CANCELLED


def test_settle_under_recovery_llm_arm_never_installs_or_rearms(db, world) -> None:
    """§4.1's LLM arm: settlement-only through settle_under_recovery — a DONE
    answer settles SUCCEEDED with quarantine evidence (job stays CANCELLED,
    settled_after_cancel recorded); a NOT_FOUND operation is recorded and left,
    never rearmed (N3R2-1)."""
    from microdrama.llm.cancel_outbox import settle_llm_under_recovery

    scope = _seed_scope(db, world)
    job_id, operation_id, _claimed = _seed_collectable_job(db, world, scope)
    invocation = _seed_invocation(db, job_id, operation_id, scope)
    with db.transaction() as tx:
        world.jobs.cancel_in(tx, job_id, reason="cancelled while the gateway ran")
    from microdrama.testing.fakes.llm_gateway import FakeLlmGatewayClient

    fake = FakeLlmGatewayClient()
    done_record = {
        "state": "DONE",
        "result": fake.succeeded_result(invocation, {"line": "ผมไม่ได้โกหก"}),
        "attempts": [{"attempt": 1, "launched": True}],
    }
    disposition = settle_llm_under_recovery(
        world.db,
        job_id=job_id,
        operation_id=operation_id,
        invocation_id=invocation,
        record=done_record,
        clock=world.fakes.clock,
    )
    assert disposition == "settled:SUCCEEDED"
    job = world.jobs.get(job_id)
    assert job.status is JobStatus.CANCELLED  # stays CANCELLED
    assert job.outcome["settled_after_cancel"]["state"] == "SUCCEEDED"
    with db.transaction(readonly=True) as tx:
        evidence = tx.fetchone("SELECT * FROM stale_artifacts WHERE job_id = %s", (job_id,))
        assert evidence is not None
        assert evidence["reason"] == "cancelled_operation_result"
        assert evidence["artifact_refs"][0]["kind"] == "llm.structured_output"
    # NOT_FOUND in recovery is recorded and left, never rearmed: a 404 settles
    # a never-launched PENDING_SUBMIT to NOT_FOUND (authoritative no-execution
    # evidence), and a later pass over the terminal NOT_FOUND leaves it —
    # recovery structurally never rearms (N3R2-1).
    not_found_job = _enqueue(db, world, scope, key="fence:nf-left").job_id
    claimed_nf = world.jobs.claim("production", worker_id="w-fence", lease_ms=300_000)
    assert claimed_nf is not None and claimed_nf.id == not_found_job
    not_found_op = _begin_op(db, world, not_found_job, state=ProviderOperationState.PENDING_SUBMIT)
    invocation2 = _seed_invocation(db, not_found_job, not_found_op, scope)
    with db.transaction() as tx:
        world.jobs.cancel_in(tx, not_found_job, reason="cancelled")
    first = settle_llm_under_recovery(
        world.db,
        job_id=not_found_job,
        operation_id=not_found_op,
        invocation_id=invocation2,
        record=None,
        clock=world.fakes.clock,
    )
    assert first == "settled:NOT_FOUND"
    disposition2 = settle_llm_under_recovery(
        world.db,
        job_id=not_found_job,
        operation_id=not_found_op,
        invocation_id=invocation2,
        record=None,
        clock=world.fakes.clock,
    )
    assert disposition2 == "not_found_left"
    with db.transaction(readonly=True) as tx:
        state = tx.fetchval("SELECT state FROM provider_operations WHERE id = %s", (not_found_op,))
    assert state == "NOT_FOUND"  # never rearmed


def test_adopt_confirmed_cancels_extends_to_v3_evidence_and_unknown(db, world) -> None:
    """The A0 consumer's A3 extension: UNKNOWN operations join the scan; a 404
    settles PENDING_SUBMIT NOT_FOUND; the completion race appends the V3
    evidence row beside the preserved AD-11 settlement."""
    from microdrama.llm.cancel_outbox import adopt_confirmed_cancels
    from microdrama.testing.fakes.llm_gateway import FakeLlmGatewayClient

    gateway = FakeLlmGatewayClient()
    scope = _seed_scope(db, world)
    # a completion race: the job is cancelled but the gateway finished the work
    job_id, operation_id, _claimed = _seed_collectable_job(db, world, scope)
    invocation = _seed_invocation(db, job_id, operation_id, scope)
    with db.transaction() as tx:
        world.jobs.cancel_in(tx, job_id, reason="cancelled just too late")
    record = gateway.script_invocation(
        invocation,
        state="DONE",
        result=gateway.succeeded_result(invocation, {"line": "สายเกินไป"}),
    )
    record.attempts = [{"attempt": 1, "launched": True}]
    adopted = adopt_confirmed_cancels(world.db, gateway, clock=world.fakes.clock)
    assert adopted == 1
    with db.transaction(readonly=True) as tx:
        op_state = tx.fetchval(
            "SELECT state FROM provider_operations WHERE id = %s", (operation_id,)
        )
        assert op_state == "SUCCEEDED"  # settled to what actually happened (AD-11)
        evidence = tx.fetchone("SELECT * FROM stale_artifacts WHERE job_id = %s", (job_id,))
        assert evidence is not None  # ... and the result became quarantine evidence
        assert evidence["reason"] == "cancelled_operation_result"


# --- §6/§6.1: the commands (A-T12a's command rows) ------------------------------------------------


def _seed_scope_with_jobs(db, world, *, tracks=("planning", "production")) -> dict:
    scope = _seed_scope(db, world)
    scope["jobs"] = {}
    if "planning" in tracks:
        season_scope = {**scope, "episode_id": None}
        scope["jobs"]["planning"] = _enqueue(
            db, world, season_scope, key=f"cmd-plan:{uuid.uuid4().hex[:6]}"
        ).job_id
    if "production" in tracks:
        scope["jobs"]["production"] = _enqueue(
            db, world, scope, key=f"cmd-prod:{uuid.uuid4().hex[:6]}"
        ).job_id
    return scope


def test_cancel_season_marks_tracks_sweeps_jobs_and_replays(db, world) -> None:
    scope = _seed_scope_with_jobs(db, world)
    result = world.v3_tracks.cancel_season(
        scope["principal"],
        season_id=scope["season_id"],
        expected_revision=0,
        reason="the concept is dead",
        idempotency_key="cancel-season-1",
    )
    assert set(result["cancelled_jobs"]) == {str(j) for j in scope["jobs"].values()}
    with db.transaction(readonly=True) as tx:
        season = tx.fetchone(
            "SELECT * FROM season_tracks WHERE season_id = %s", (scope["season_id"],)
        )
        assert season["cancelled_at"] is not None
        assert season["revision"] == 1
        assert (
            tx.fetchval(
                "SELECT count(*) FROM episode_tracks WHERE cancelled_at IS NOT NULL "
                "AND episode_id = %s",
                (scope["episode_id"],),
            )
            == 1
        )
        statuses = {
            row["id"]: row["status"]
            for row in tx.fetchall(
                "SELECT id::text AS id, status FROM jobs WHERE season_id = %s",
                (scope["season_id"],),
            )
        }
        assert all(s == "CANCELLED" for s in statuses.values())
        events = [
            e["event_type"]
            for e in tx.fetchall(
                "SELECT event_type FROM domain_events WHERE aggregate_id = %s ORDER BY sequence",
                (scope["season_id"],),
            )
        ]
        assert events.count("track.cancelled") == 2  # the season + the episode
    # replay identity: the same idempotency key returns the stored response
    replay = world.v3_tracks.cancel_season(
        scope["principal"],
        season_id=scope["season_id"],
        expected_revision=0,
        reason="the concept is dead",
        idempotency_key="cancel-season-1",
    )
    assert replay["replayed"] is True


def test_cancel_season_negatives(db, world) -> None:
    scope = _seed_scope_with_jobs(db, world)
    machine = Principal(principal_id="svc:cancel-test", kind=PrincipalKind.SCHEDULER)
    from microdrama.contracts.errors import NotFound, Unauthorized

    with pytest.raises(Unauthorized):
        world.v3_tracks.cancel_season(
            machine,
            season_id=scope["season_id"],
            expected_revision=0,
            reason="svc",
            idempotency_key="neg-1",
        )
    stranger = world.human_owner("v3-fence-stranger", "pw-stranger-012")
    with pytest.raises(NotFound):
        world.v3_tracks.cancel_season(
            stranger,
            season_id=scope["season_id"],
            expected_revision=0,
            reason="not mine",
            idempotency_key="neg-2",
        )
    with pytest.raises(StaleRevision):
        world.v3_tracks.cancel_season(
            scope["principal"],
            season_id=scope["season_id"],
            expected_revision=9,
            reason="stale",
            idempotency_key="neg-3",
        )
    with db.transaction(readonly=True) as tx:
        assert tx.fetchval("SELECT count(*) FROM season_tracks WHERE cancelled_at IS NOT NULL") == 0


def test_cancel_episode_scope_separation_and_sweep_enumeration(db, world) -> None:
    scope = _seed_scope_with_jobs(db, world, tracks=("production",))
    production_job = scope["jobs"]["production"]
    # the seeded episode job is the only claimable one: drive it to
    # NEEDS_RECONCILIATION — the sweep must enumerate ONLY the cancellable
    # statuses and never cancel it (§6.1)
    claimed = world.jobs.claim("production", worker_id="w-fence", lease_ms=60_000)
    assert claimed is not None and claimed.id == production_job
    _begin_op(db, world, production_job)
    world.jobs.finish(
        production_job,
        worker_id="w-fence",
        outcome=NeedsReconciliation(detail="in flight"),
    )
    # a fresh episode job (QUEUED — swept) and a season-scoped planning job
    # (QUEUED — out of the episode scope, untouched)
    episode_job = _enqueue(db, world, scope, key=f"cmd-ep:{uuid.uuid4().hex[:6]}").job_id
    season_scope = {**scope, "episode_id": None}
    season_job = _enqueue(db, world, season_scope, key=f"cmd-season:{uuid.uuid4().hex[:6]}").job_id
    result = world.v3_tracks.cancel_episode(
        scope["principal"],
        episode_id=scope["episode_id"],
        expected_revision=0,
        reason="reshoot everything",
        idempotency_key="cancel-ep-1",
    )
    assert result["cancelled_jobs"] == [str(episode_job)]
    assert world.jobs.get(production_job).status is JobStatus.NEEDS_RECONCILIATION
    with db.transaction(readonly=True) as tx:
        # the season track and its planning job are untouched
        assert (
            tx.fetchval(
                "SELECT cancelled_at FROM season_tracks WHERE season_id = %s",
                (scope["season_id"],),
            )
            is None
        )
        assert tx.fetchval("SELECT status FROM jobs WHERE id = %s", (season_job,)) == "QUEUED"


def _rewind(
    db,
    world,
    scope,
    *,
    to,
    ref,
    coordinator=None,
    episode_id=None,
    extension_id=None,
    expected_revision=0,
    bumps=None,
):
    from microdrama.core.v3_tracks import AmendmentCoordinator

    coord = coordinator or AmendmentCoordinator(impact_sha256="b" * 64)
    with db.transaction() as tx:
        return world.v3_tracks.rewind_for_amendment(
            tx,
            season_id=scope["season_id"],
            to=to,
            amendment_ref=ref,
            coordinator=coord,
            episode_id=episode_id,
            extension_id=extension_id,
            expected_revision=expected_revision,
            content_bumps=bumps,
        )


def test_rewind_every_legal_edge_and_the_rejections(db, world) -> None:
    from microdrama.core.v3_tracks import REWIND_EDGES

    scope = _seed_scope(db, world)
    # drive the season planning chain forward through every source state and
    # rewind each legal edge in turn
    chain = [
        "IDEA",
        "PROPOSED",
        "LOCKED",
        "BIBLE",
        "PLANNED",
        "STORY_LOCKED",
        "CASTING",
        "CAST_LOCKED",
    ]
    with db.transaction() as tx:
        for state in chain:
            tx.execute(
                "UPDATE season_tracks SET planning_state = %s WHERE season_id = %s",
                (state, scope["season_id"]),
            )
    edges = REWIND_EDGES[("season", "planning_state")]
    revision = 0
    step = 0
    for source in [
        "CAST_LOCKED",
        "CASTING",
        "STORY_LOCKED",
        "PLANNED",
        "BIBLE",
        "LOCKED",
        "PROPOSED",
    ]:
        with db.transaction() as tx:
            tx.execute(
                "UPDATE season_tracks SET planning_state = %s, revision = %s WHERE season_id = %s",
                (source, revision, scope["season_id"]),
            )
        result = _rewind(
            db,
            world,
            scope,
            to=edges[source],
            ref=f"amend-{step}",
            expected_revision=revision,
        )
        assert result["to"] == edges[source]
        revision += 1
        step += 1
    # rejected targets: NOT_AVAILABLE before any write
    for bad in ("CAST_LOCKED", "RELEASING", "COMPLETE", "UNSCHEDULED"):
        with pytest.raises(NotAvailable):
            _rewind(db, world, scope, to=bad, ref="amend-bad")
    with db.transaction(readonly=True) as tx:
        assert (
            tx.fetchval(
                "SELECT planning_state FROM season_tracks WHERE season_id = %s",
                (scope["season_id"],),
            )
            == "IDEA"
        )
        assert (
            tx.fetchval("SELECT count(*) FROM domain_events WHERE event_type = 'track.rewound'")
            == step
        )


def test_rewind_episode_and_release_edges_plus_rejections(db, world) -> None:
    scope = _seed_scope(db, world)
    # episode release: SCHEDULED -> UNSCHEDULED; PUBLISHING -> SCHEDULED
    with db.transaction() as tx:
        tx.execute(
            "UPDATE episode_tracks SET release_state = 'SCHEDULED' WHERE episode_id = %s",
            (scope["episode_id"],),
        )
    result = _rewind(
        db,
        world,
        scope,
        to="UNSCHEDULED",
        ref="amend-ep-rel",
        episode_id=scope["episode_id"],
    )
    assert result["scope"] == "episode"
    with db.transaction() as tx:
        tx.execute(
            "UPDATE episode_tracks SET release_state = 'PUBLISHING' WHERE episode_id = %s",
            (scope["episode_id"],),
        )
    _rewind(
        db,
        world,
        scope,
        to="SCHEDULED",
        ref="amend-ep-rel2",
        episode_id=scope["episode_id"],
        expected_revision=1,
    )
    # published media is immutable: PUBLISHED_VERIFIED is refused before any write
    with db.transaction() as tx:
        tx.execute(
            "UPDATE episode_tracks SET release_state = 'PUBLISHED_VERIFIED' WHERE episode_id = %s",
            (scope["episode_id"],),
        )
    with pytest.raises(NotAvailable):
        _rewind(
            db, world, scope, to="SCHEDULED", ref="amend-ep-rel3", episode_id=scope["episode_id"]
        )
    # episode production: RENDERING -> DIRECTED; APPROVED as a target is refused
    with db.transaction() as tx:
        tx.execute(
            "UPDATE episode_tracks SET production_state = 'RENDERING' WHERE episode_id = %s",
            (scope["episode_id"],),
        )
    _rewind(
        db,
        world,
        scope,
        to="DIRECTED",
        ref="amend-ep-prod",
        episode_id=scope["episode_id"],
        expected_revision=2,
    )
    with db.transaction() as tx:
        tx.execute(
            "UPDATE episode_tracks SET production_state = 'AWAITING_REVIEW' WHERE episode_id = %s",
            (scope["episode_id"],),
        )
    with pytest.raises(NotAvailable):
        _rewind(db, world, scope, to="APPROVED", ref="amend-ep-ap", episode_id=scope["episode_id"])
    # an episode-scoped PLANNING rewind is rejected outright (no such column)
    with pytest.raises(NotAvailable):
        _rewind(db, world, scope, to="BIBLE", ref="amend-ep-plan", episode_id=scope["episode_id"])
    # the season release chain: LAUNCH_APPROVED -> CALENDAR_PROPOSED; at/past
    # RELEASING nothing rewinds
    season_scope = {**scope, "episode_id": None}
    with db.transaction() as tx:
        tx.execute(
            "UPDATE season_tracks SET release_state = 'LAUNCH_APPROVED' WHERE season_id = %s",
            (scope["season_id"],),
        )
    _rewind(db, world, scope, to="CALENDAR_PROPOSED", ref="amend-season-rel")
    with db.transaction() as tx:
        tx.execute(
            "UPDATE season_tracks SET release_state = 'RELEASING' WHERE season_id = %s",
            (scope["season_id"],),
        )
    with pytest.raises(NotAvailable):
        _rewind(db, world, scope, to="CALENDAR_PROPOSED", ref="amend-season-rel2")
    del season_scope


def test_rewind_extension_chain_and_closed_extension(db, world) -> None:
    scope = _seed_scope(db, world, with_episode=False)
    extension_id = _seed_extension(db, scope["season_id"])
    with db.transaction() as tx:
        tx.execute(
            "UPDATE season_extensions SET planning_state = 'STORY_LOCKED' WHERE id = %s",
            (extension_id,),
        )
    result = _rewind(db, world, scope, to="PLANNED", ref="amend-ext", extension_id=extension_id)
    assert result["scope"] == "extension"
    # a closed extension is never re-opened
    with db.transaction() as tx:
        tx.execute(
            "UPDATE season_extensions SET planning_state = 'PLANNED', closed_at = now() "
            "WHERE id = %s",
            (extension_id,),
        )
    with pytest.raises(NotAvailable):
        _rewind(db, world, scope, to="BIBLE", ref="amend-ext2", extension_id=extension_id)
    # an episode-scoped target on an extension scope is refused
    with pytest.raises(NotAvailable):
        _rewind(db, world, scope, to="DRAFTING", ref="amend-ext3", extension_id=extension_id)


def test_rewind_bumps_marked_scopes_and_fences_their_work(db, world) -> None:
    scope = _seed_scope(db, world)
    plan_scope = {**scope, "episode_id": None}
    plan_job = _enqueue(db, world, plan_scope, key=f"rw-plan:{uuid.uuid4().hex[:6]}", revision=0)
    prod_job = _enqueue(db, world, scope, key=f"rw-prod:{uuid.uuid4().hex[:6]}", revision=0)
    with db.transaction() as tx:
        tx.execute(
            "UPDATE season_tracks SET planning_state = 'PLANNED' WHERE season_id = %s",
            (scope["season_id"],),
        )
    result = _rewind(
        db,
        world,
        scope,
        to="BIBLE",
        ref="amend-fence",
        bumps=[{"kind": "episode", "id": scope["episode_id"]}],
    )
    assert result["content_revision_bumped"] is False  # the season scope was not marked
    # the marked episode's fence moved: its job was swept; the season's stayed
    assert world.jobs.get(prod_job.job_id).status is JobStatus.CANCELLED
    assert world.jobs.get(plan_job.job_id).status is JobStatus.QUEUED
    with db.transaction(readonly=True) as tx:
        assert (
            tx.fetchval(
                "SELECT content_revision FROM episode_tracks WHERE episode_id = %s",
                (scope["episode_id"],),
            )
            == 1
        )
        assert (
            tx.fetchval(
                "SELECT content_revision FROM season_tracks WHERE season_id = %s",
                (scope["season_id"],),
            )
            == 0
        )
        # the unmarked scope's work is NOT fenced: its job enqueues at revision 0
        assert (
            tx.fetchval(
                "SELECT count(*) FROM stale_artifacts WHERE job_id = %s", (prod_job.job_id,)
            )
            == 0
        )
    # semantic replay: the same amendment edge replays idempotently
    replay = _rewind(db, world, scope, to="BIBLE", ref="amend-fence", expected_revision=1)
    assert replay["replayed"] is True


def test_rewind_own_season_mark_bumps_and_fences_the_season_scope(db, world) -> None:
    """A3R-1: a mark on the rewound scope's own natural identity (``season_id``
    for a season-scope rewind) bumps the season's content_revision exactly once,
    advances the display revision exactly once and fences the scope's work — the
    mark is compared with the scope identity, never with the track-row UUID."""
    scope = _seed_scope(db, world)
    plan_scope = {**scope, "episode_id": None}
    plan_job = _enqueue(db, world, plan_scope, key=f"rw-own-s:{uuid.uuid4().hex[:6]}")
    result = _rewind(
        db,
        world,
        plan_scope,
        to="BIBLE",
        ref="amend-own-season",
        bumps=[{"kind": "season", "id": scope["season_id"]}],
    )
    assert result["content_revision_bumped"] is True
    # the own mark fenced the season scope's work: its job no longer passes the fence
    assert world.jobs.get(plan_job.job_id).status is JobStatus.CANCELLED
    with db.transaction(readonly=True) as tx:
        track = tx.fetchone(
            "SELECT content_revision, revision FROM season_tracks WHERE season_id = %s",
            (scope["season_id"],),
        )
        # content bumped exactly once; the display revision advanced exactly once
        assert track["content_revision"] == 1
        assert track["revision"] == 1
        rewound = tx.fetchone(
            "SELECT payload FROM domain_events WHERE event_type = 'track.rewound' "
            "AND aggregate_id = %s",
            (scope["season_id"],),
        )
        assert rewound["payload"]["content_revision_before"] == 0
        assert rewound["payload"]["content_revision_after"] == 1


def test_rewind_own_episode_mark_bumps_once_and_reports_the_fence(db, world) -> None:
    """A3R-1 (episode arm): the own-episode mark bumps the episode fence exactly
    once, advances the episode's display revision EXACTLY once (not twice) and
    the rewind's fence metadata follows the mark."""
    scope = _seed_scope(db, world)
    prod_job = _enqueue(db, world, scope, key=f"rw-own-e:{uuid.uuid4().hex[:6]}")
    with db.transaction() as tx:
        tx.execute(
            "UPDATE episode_tracks SET production_state = 'DIRECTED' WHERE episode_id = %s",
            (scope["episode_id"],),
        )
    result = _rewind(
        db,
        world,
        scope,
        to="PLANNED",
        ref="amend-own-episode",
        episode_id=scope["episode_id"],
        bumps=[{"kind": "episode", "episode_id": scope["episode_id"]}],
    )
    assert result["content_revision_bumped"] is True
    assert world.jobs.get(prod_job.job_id).status is JobStatus.CANCELLED
    with db.transaction(readonly=True) as tx:
        track = tx.fetchone(
            "SELECT content_revision, revision FROM episode_tracks WHERE episode_id = %s",
            (scope["episode_id"],),
        )
        assert track["content_revision"] == 1
        assert track["revision"] == 1  # the display revision advanced exactly once
        rewound = tx.fetchone(
            "SELECT payload FROM domain_events WHERE event_type = 'track.rewound' "
            "AND aggregate_id = %s",
            (scope["episode_id"],),
        )
        assert rewound["payload"]["content_revision_before"] == 0
        assert rewound["payload"]["content_revision_after"] == 1


def test_rewind_refuses_noncoordinator_callers(db, world) -> None:
    scope = _seed_scope(db, world)
    # even the season's own owner is a non-coordinator caller (OQ-4)
    human = scope["principal"]
    from microdrama.core.v3_tracks import AmendmentCoordinator

    with pytest.raises(NotAvailable), db.transaction() as tx:
        world.v3_tracks.rewind_for_amendment(
            tx,
            season_id=scope["season_id"],
            to="IDEA",
            amendment_ref="x",
            coordinator=human,
            expected_revision=0,
        )
    # a malformed coordinator context is refused before anything is read
    with pytest.raises(SchemaInvalid):
        AmendmentCoordinator(impact_sha256="short")
    with db.transaction(readonly=True) as tx:
        assert (
            tx.fetchval("SELECT count(*) FROM domain_events WHERE event_type = 'track.rewound'")
            == 0
        )

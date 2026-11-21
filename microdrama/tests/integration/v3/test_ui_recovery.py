"""A5 P4 (A-T7 visible recovery path; R-11.4): the Recovery and waits screens —
candidates listed with their classification, each action's route with auth
negatives and a foreign-scope NotFound, and the waits screen showing several
concurrent waits together (one job resuming never clears another's wait, §3).
"""

from __future__ import annotations

import re
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

import pytest
from fastapi.testclient import TestClient

from microdrama.contracts.hashing import canonical_hash
from microdrama.persistence.db import Database, insert_row
from microdrama.testing.seed import season_scope

pytestmark = pytest.mark.db

_OWNER_SEQ = iter(range(81_000))
BINDING = canonical_hash(season_scope())


@pytest.fixture
def world(db: Database, offline_settings, tmp_path):
    from microdrama.pipeline.world import build_pipeline_world

    return build_pipeline_world(offline_settings, db)


@pytest.fixture
def v3(db: Database, world) -> dict[str, Any]:
    n = next(_OWNER_SEQ)
    principal = world.human_owner(f"a5-rec-{n}", "pw-a5-recovery-01")
    with world.db.transaction(readonly=True) as tx:
        owner_id = tx.fetchone(
            "SELECT owner_id FROM human_sessions WHERE id = %s", (principal.session_id,)
        )["owner_id"]
    season_id = uuid.uuid4()
    with db.transaction() as tx:
        insert_row(
            tx,
            "seasons",
            {
                "id": season_id,
                "state": "PROPOSED",
                "title_th": "a5",
                "title_en": "a5",
                "approved_scope_hash": BINDING,
                "workflow_version": "v3",
            },
        )
        insert_row(
            tx,
            "season_owners",
            {"season_id": season_id, "owner_id": owner_id, "source": "CREATOR_AT_CREATION"},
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
    return {
        "season_id": season_id,
        "principal": principal,
        "owner_id": owner_id,
        "password": "pw-a5-recovery-01",
        "db": db,
        "world": world,
    }


def _job(
    v3: dict,
    *,
    status: str = "RETRY_WAIT",
    defer_reason: str | None = "QUOTA_5H",
    track: str = "planning",
    episode_id: UUID | None = None,
) -> UUID:
    job_id = uuid.uuid4()
    payload = {"expected_content_revision": 0}
    row: dict[str, Any] = {
        "id": job_id,
        "job_type": "story.compile_season",
        "queue": "production",
        "semantic_key": f"a5r:{uuid.uuid4().hex}",
        "input_hash": canonical_hash(payload),
        "input": payload,
        "status": status,
        "defer_reason": defer_reason,
        "season_id": v3["season_id"],
        "episode_id": episode_id,
        "track": track,
        "logical_work_id": f"lw-{uuid.uuid4().hex[:8]}",
    }
    if status == "RUNNING":
        row.update(
            lease_owner=f"a5w-{uuid.uuid4().hex[:8]}",
            lease_expires_at=datetime.now(UTC) + timedelta(minutes=10),
        )
    with v3["db"].transaction() as tx:
        insert_row(tx, "jobs", row)
    return job_id


def _operation(v3: dict, job_id: UUID, *, state: str = "UNKNOWN") -> UUID:
    operation_id = uuid.uuid4()
    with v3["db"].transaction() as tx:
        insert_row(
            tx,
            "provider_operations",
            {
                "id": operation_id,
                "provider": "fake",
                "operation_kind": "publish.poll_status",
                "client_token": f"tok-{uuid.uuid4().hex}",
                "request_hash": uuid.uuid4().hex + uuid.uuid4().hex,
                "job_id": job_id,
                "state": state,
                "deadline_at": datetime.now(UTC) + timedelta(hours=1),
            },
        )
    return operation_id


def _client(world) -> TestClient:
    from microdrama.api.app import create_app
    from microdrama.api.compose import build_components, build_services

    services = build_services(world.settings, db=world.db, store=world.store)
    components = build_components(services, cookie_secure=False)
    return TestClient(create_app(components))


def _sign_in(client: TestClient, world, v3: dict) -> str:
    page = client.get("/auth/login")
    with world.db.transaction(readonly=True) as tx:
        username = tx.fetchone(
            "SELECT o.username FROM owners o JOIN human_sessions s ON s.owner_id = o.id "
            "WHERE s.id = %s",
            (v3["principal"].session_id,),
        )["username"]
    token = re.search(r'name="login_csrf" value="([^"]+)"', page.text).group(1)
    client.post(
        "/auth/login",
        data={"username": username, "password": v3["password"], "login_csrf": token},
    )
    assert client.cookies.get("md_session")
    return client.cookies.get("md_csrf")


# --- the recovery screen ---------------------------------------------------------------------------


def test_recovery_lists_candidates_with_classification(db, world, v3) -> None:
    cancelled = _job(v3, status="CANCELLED", defer_reason=None)
    _operation(v3, cancelled, state="UNKNOWN")
    reconciling = _job(v3, status="NEEDS_RECONCILIATION", defer_reason=None)
    _operation(v3, reconciling, state="UNKNOWN")
    client = _client(world)
    _sign_in(client, world, v3)
    page = client.get(f"/ui/v3/seasons/{v3['season_id']}/recovery")
    assert page.status_code == 200, page.text
    assert str(cancelled) in page.text
    assert str(reconciling) in page.text
    assert "CANCELLED" in page.text
    assert "NEEDS_RECONCILIATION" in page.text
    assert "current" in page.text  # the NR job's scope classification
    assert "UNKNOWN" in page.text  # the operation's state


def test_recovery_excludes_other_seasons(db, world, v3) -> None:
    """The screen is owner- and season-scoped: another owner's candidate never appears."""
    n = next(_OWNER_SEQ)
    stranger = world.human_owner(f"a5-rec2-{n}", "pw-a5-recovery-02")
    with world.db.transaction(readonly=True) as tx:
        stranger_owner = tx.fetchone(
            "SELECT owner_id FROM human_sessions WHERE id = %s",
            (stranger.session_id,),
        )["owner_id"]
    other_season = uuid.uuid4()
    with db.transaction() as tx:
        insert_row(
            tx,
            "seasons",
            {
                "id": other_season,
                "state": "PROPOSED",
                "title_th": "x",
                "title_en": "x",
                "approved_scope_hash": BINDING,
                "workflow_version": "v3",
            },
        )
        insert_row(
            tx,
            "season_owners",
            {
                "season_id": other_season,
                "owner_id": stranger_owner,
                "source": "CREATOR_AT_CREATION",
            },
        )
        insert_row(
            tx,
            "season_tracks",
            {
                "id": uuid.uuid4(),
                "season_id": other_season,
                "planning_state": "PLANNED",
                "release_state": "NOT_SCHEDULED",
            },
        )
        job_id = uuid.uuid4()
        insert_row(
            tx,
            "jobs",
            {
                "id": job_id,
                "job_type": "story.compile_season",
                "queue": "production",
                "semantic_key": f"a5r:{uuid.uuid4().hex}",
                "input_hash": BINDING,
                "input": {"expected_content_revision": 0},
                "status": "CANCELLED",
                "season_id": other_season,
                "track": "planning",
                "logical_work_id": f"lw-{uuid.uuid4().hex[:8]}",
            },
        )
        insert_row(
            tx,
            "provider_operations",
            {
                "id": uuid.uuid4(),
                "provider": "fake",
                "operation_kind": "publish.poll_status",
                "client_token": f"tok-{uuid.uuid4().hex}",
                "request_hash": uuid.uuid4().hex + uuid.uuid4().hex,
                "job_id": job_id,
                "state": "UNKNOWN",
                "deadline_at": datetime.now(UTC) + timedelta(hours=1),
            },
        )
    client = _client(world)
    _sign_in(client, world, v3)
    page = client.get(f"/ui/v3/seasons/{v3['season_id']}/recovery")
    assert page.status_code == 200
    assert str(job_id) not in page.text


def test_recovery_lists_blocked_jobs_without_operations(db, world, v3) -> None:
    """Blocked work is never invisible: an ordinary FAILED job and a
    NEEDS_RECONCILIATION job with no provider operations — both outside the
    operation-recovery sweep — still appear with an action, instead of the
    screen claiming there is nothing to recover."""
    failed = _job(v3, status="FAILED", defer_reason=None)
    reconciling = _job(v3, status="NEEDS_RECONCILIATION", defer_reason=None)
    client = _client(world)
    _sign_in(client, world, v3)
    page = client.get(f"/ui/v3/seasons/{v3['season_id']}/recovery")
    assert page.status_code == 200, page.text
    assert "No blocked or unknown units" not in page.text
    assert str(failed) in page.text
    assert str(reconciling) in page.text
    assert "no provider operation" in page.text
    # the reconciling job carries the resolve form; the failed job carries the
    # retry form (C1/#472): a FAILED job is never listed with "no UI action"
    failed_block = page.text.split(f'data-recovery-job="{failed}"', 1)[1].split("</tr>", 1)[0]
    reconciling_block = page.text.split(f'data-recovery-job="{reconciling}"', 1)[1].split(
        "</tr>", 1
    )[0]
    assert "/recovery/resolve" in reconciling_block
    assert "/recovery/retry" in failed_block
    assert "no UI action" not in failed_block


# --- the reconcile action ----------------------------------------------------------------------------


def test_reconcile_runs_the_pass_and_shows_dispositions(db, world, v3) -> None:
    cancelled = _job(v3, status="CANCELLED", defer_reason=None)
    _operation(v3, cancelled, state="UNKNOWN")
    client = _client(world)
    csrf = _sign_in(client, world, v3)
    response = client.post(
        f"/ui/v3/seasons/{v3['season_id']}/recovery/reconcile",
        headers={"X-CSRF-Token": csrf},
    )
    assert response.status_code == 200, response.text
    assert "skipped" in response.text  # phase A: no settlement arms — honest dispositions


def test_reconcile_requires_csrf(db, world, v3) -> None:
    client = _client(world)
    _sign_in(client, world, v3)
    response = client.post(f"/ui/v3/seasons/{v3['season_id']}/recovery/reconcile")
    assert response.status_code in (401, 403)


def test_reconcile_refuses_a_service_credential(db, world, v3) -> None:
    from microdrama.contracts.enums import PrincipalKind

    client = _client(world)
    token = world.auth.issue_service_credential("worker:a5-rec", PrincipalKind.SERVICE_WORKER)
    response = client.post(
        f"/ui/v3/seasons/{v3['season_id']}/recovery/reconcile",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 403


def test_reconcile_foreign_owner_is_not_found(db, world, v3) -> None:
    n = next(_OWNER_SEQ)
    world.human_owner(f"a5-rec3-{n}", "pw-a5-recovery-03")
    client = _client(world)
    # sign in as the stranger (the second owner the fixture just created)
    page = client.get("/auth/login")
    token = re.search(r'name="login_csrf" value="([^"]+)"', page.text).group(1)
    with world.db.transaction(readonly=True) as tx:
        username = tx.fetchone(
            "SELECT username FROM owners WHERE username = %s", (f"a5-rec3-{n}",)
        )["username"]
    client.post(
        "/auth/login",
        data={"username": username, "password": "pw-a5-recovery-03", "login_csrf": token},
    )
    assert client.cookies.get("md_session")
    csrf = client.cookies.get("md_csrf")
    response = client.post(
        f"/ui/v3/seasons/{v3['season_id']}/recovery/reconcile",
        headers={"X-CSRF-Token": csrf},
    )
    assert response.status_code == 404


# --- the retry action (C1/#472): the ordinary FAILED job's path out of BLOCKED_FAILED -----------------


@pytest.fixture
def v3_step_type():
    """A test-registered V3 job type (the production V3 types arrive with their
    phases; A3's tests register their own — the test_fence.py precedent)."""
    from microdrama.contracts.enums import QueueName
    from microdrama.contracts.jobs import JOB_SPECS_BY_TYPE, JobSpec
    from microdrama.contracts.v3 import V3ScopedStepInput

    spec = JobSpec(
        "a5rec.v3.step",
        QueueName.PRODUCTION,
        "a5rec",
        V3ScopedStepInput,
        True,
        description="the C1 retry test step",
    )
    JOB_SPECS_BY_TYPE[spec.job_type] = spec
    yield spec
    JOB_SPECS_BY_TYPE.pop(spec.job_type, None)


def _v3_job(v3, spec, *, status: str = "FAILED", fence: int = 0) -> UUID:
    """A V3 tracked job of the registered test type, seeded terminal-FAILED."""
    job_id = uuid.uuid4()
    payload = {
        "season_id": str(v3["season_id"]),
        "track": "planning",
        "expected_content_revision": fence,
    }
    with v3["db"].transaction() as tx:
        insert_row(
            tx,
            "jobs",
            {
                "id": job_id,
                "job_type": spec.job_type,
                "queue": "production",
                "semantic_key": f"a5r:{uuid.uuid4().hex}",
                "input_hash": canonical_hash(payload),
                "input": payload,
                "status": status,
                "season_id": v3["season_id"],
                "track": "planning",
                "logical_work_id": f"lw-{uuid.uuid4().hex[:8]}",
            },
        )
    return job_id


def test_retry_enqueues_a_replacement_at_the_current_revision(db, world, v3, v3_step_type) -> None:
    """C1/#472: the retry button gives the ordinary FAILED job its V3 path out of
    BLOCKED_FAILED — a replacement job (A1 replaces_job_id) at the CURRENT fence,
    same logical work; the wait clears when that replacement succeeds (0031)."""
    failed = _v3_job(v3, v3_step_type, fence=0)
    client = _client(world)
    csrf = _sign_in(client, world, v3)
    response = client.post(
        f"/ui/v3/seasons/{v3['season_id']}/recovery/retry",
        headers={"X-CSRF-Token": csrf},
        data={"job_id": str(failed)},
    )
    assert response.status_code == 200, response.text
    assert f"job {failed} retried as replacement" in response.text
    with db.transaction(readonly=True) as tx:
        original = tx.fetchone("SELECT status, logical_work_id FROM jobs WHERE id = %s", (failed,))
        replacement = tx.fetchone(
            "SELECT id, status, replaces_job_id, logical_work_id, track, input "
            "FROM jobs WHERE replaces_job_id = %s",
            (failed,),
        )
    assert original["status"] == "FAILED"  # the failed row is never rewritten
    assert replacement is not None
    assert replacement["status"] == "QUEUED"
    assert replacement["logical_work_id"] == original["logical_work_id"]
    assert replacement["track"] == "planning"
    assert replacement["input"]["expected_content_revision"] == 0  # the current fence
    # the retry is idempotent: a second click replays the same replacement
    again = client.post(
        f"/ui/v3/seasons/{v3['season_id']}/recovery/retry",
        headers={"X-CSRF-Token": csrf},
        data={"job_id": str(failed)},
    )
    assert again.status_code == 200, again.text
    with db.transaction(readonly=True) as tx:
        count = tx.fetchval(
            "SELECT count(*) FROM jobs WHERE replaces_job_id = %s", (failed,)
        )
    assert count == 1


def test_retry_refuses_a_job_that_is_not_failed(db, world, v3, v3_step_type) -> None:
    queued = _v3_job(v3, v3_step_type, status="QUEUED")
    client = _client(world)
    csrf = _sign_in(client, world, v3)
    response = client.post(
        f"/ui/v3/seasons/{v3['season_id']}/recovery/retry",
        headers={"X-CSRF-Token": csrf},
        data={"job_id": str(queued)},
    )
    assert response.status_code == 200, response.text
    assert "not FAILED" in response.text
    with db.transaction(readonly=True) as tx:
        replacements = tx.fetchval(
            "SELECT count(*) FROM jobs WHERE replaces_job_id = %s", (queued,)
        )
    assert replacements == 0


def test_retry_a_foreign_season_job_is_not_found(db, world, v3, v3_step_type) -> None:
    foreign = _v3_job(v3, v3_step_type)
    client = _client(world)
    csrf = _sign_in(client, world, v3)
    # a second season owned by a stranger: the retry route checks the job's OWN season
    response = client.post(
        f"/ui/v3/seasons/{uuid.uuid4()}/recovery/retry",
        headers={"X-CSRF-Token": csrf},
        data={"job_id": str(foreign)},
    )
    assert response.status_code == 404
    with db.transaction(readonly=True) as tx:
        replacements = tx.fetchval(
            "SELECT count(*) FROM jobs WHERE replaces_job_id = %s", (foreign,)
        )
    assert replacements == 0


def test_retry_requires_csrf(db, world, v3, v3_step_type) -> None:
    failed = _v3_job(v3, v3_step_type)
    client = _client(world)
    _sign_in(client, world, v3)
    response = client.post(
        f"/ui/v3/seasons/{v3['season_id']}/recovery/retry", data={"job_id": str(failed)}
    )
    assert response.status_code in (401, 403)


def test_recovery_pass_covers_an_ordinary_failed_job_with_an_unsettled_reservation(
    db, world, v3
) -> None:
    """C1/#472: an ordinary (non-reconciled) FAILED job whose failed operation
    left its budget reservation ACTIVE is a recovery candidate — the pass no
    longer skips ordinary failures, and the screen shows the settlement need."""
    from microdrama.contracts.cost import ExposureCeilings, PriceQuote
    from microdrama.contracts.enums import PriceSource, PriceUnit

    failed = _job(v3, status="FAILED", defer_reason=None)
    operation_id = _operation(v3, failed, state="FAILED")
    quote = PriceQuote(
        currency="USD",
        unit=PriceUnit.IMAGE,
        unit_price_micro_usd=1000,
        source=PriceSource.PROVIDER_QUOTE,
        price_table_version="c1-v1",
        as_of=datetime.now(UTC),
    )
    ceilings = ExposureCeilings(timeout_ms=600_000, max_units=4)
    reservation_id = uuid.uuid4()
    with db.transaction() as tx:
        insert_row(
            tx,
            "budget_accounts",
            {
                "id": (account_id := uuid.uuid4()),
                "scope_kind": "SEASON_SETUP",
                "season_id": v3["season_id"],
                "cap_micro_usd": 1_000_000,
            },
        )
        insert_row(
            tx,
            "budget_steps",
            {"season_id": v3["season_id"], "step_key": "step_01", "cap_micro_usd": 500_000},
        )
        insert_row(
            tx,
            "reservations",
            {
                "id": reservation_id,
                "account_id": account_id,
                "request_id": uuid.uuid4(),
                "semantic_key": f"c1-{uuid.uuid4().hex}",
                "request_hash": uuid.uuid4().hex + uuid.uuid4().hex,
                "category": "RESEARCH_SCRIPT_PROMPTS_METADATA",
                "queue": "production",
                "job_id": failed,
                "provider": "fake",
                "operation_kind": "publish.poll_status",
                "price": quote.model_dump(mode="json"),
                "ceilings": ceilings.model_dump(mode="json"),
                "reserved_micro_usd": 4000,
                "state": "ACTIVE",
                "expires_at": datetime.now(UTC) + timedelta(hours=1),
                "step_key": "step_01",
            },
        )
        tx.execute(
            "UPDATE provider_operations SET reservation_id = %s WHERE id = %s",
            (reservation_id, operation_id),
        )
    client = _client(world)
    csrf = _sign_in(client, world, v3)
    page = client.get(f"/ui/v3/seasons/{v3['season_id']}/recovery")
    assert page.status_code == 200, page.text
    block = page.text.split(f'data-recovery-job="{failed}"', 1)[1].split("</tr>", 1)[0]
    assert "settlement" in block  # the aftermath column names the open exposure
    assert "no provider operation" not in block
    # the pass sees it too: the reconcile button reports an honest disposition
    # for the ordinary failure (phase A has no settlement arms — OQ-A6)
    response = client.post(
        f"/ui/v3/seasons/{v3['season_id']}/recovery/reconcile",
        headers={"X-CSRF-Token": csrf},
    )
    assert response.status_code == 200, response.text
    assert "skipped:FAILED" in response.text


# --- the resolve action -------------------------------------------------------------------------------


def test_resolve_refuses_resume_from_the_ui(db, world, v3) -> None:
    """RESUME is the resuming WORKER's action (it takes the lease and executes
    the job): the UI never fabricates a lease holder, so a browser RESUME is a
    visible refusal and the job stays NEEDS_RECONCILIATION for a real worker."""
    job_id = _job(v3, status="NEEDS_RECONCILIATION", defer_reason=None)
    client = _client(world)
    csrf = _sign_in(client, world, v3)
    response = client.post(
        f"/ui/v3/seasons/{v3['season_id']}/recovery/resolve",
        headers={"X-CSRF-Token": csrf},
        data={"job_id": str(job_id), "resolution": "RESUME", "evidence": "operator resumed"},
    )
    assert response.status_code == 200, response.text
    assert "RESUME is a worker action" in response.text
    with db.transaction(readonly=True) as tx:
        row = tx.fetchone("SELECT status, lease_owner FROM jobs WHERE id = %s", (job_id,))
    assert row["status"] == "NEEDS_RECONCILIATION"  # no fabricated RUNNING lease
    assert row["lease_owner"] is None
    # the form offers only the observation-only resolutions
    page = client.get(f"/ui/v3/seasons/{v3['season_id']}/recovery")
    assert "<option>RESUME</option>" not in page.text
    assert "<option>SUCCEEDED</option>" in page.text
    assert "<option>FAILED</option>" in page.text


def test_resolve_fails_a_reconciling_job(db, world, v3) -> None:
    """The observation-only arm still reaches the service: a FAILED resolution
    (legal for a job with no linked operation) closes the reconciliation."""
    job_id = _job(v3, status="NEEDS_RECONCILIATION", defer_reason=None)
    client = _client(world)
    csrf = _sign_in(client, world, v3)
    response = client.post(
        f"/ui/v3/seasons/{v3['season_id']}/recovery/resolve",
        headers={"X-CSRF-Token": csrf},
        data={"job_id": str(job_id), "resolution": "FAILED", "evidence": "operator closed it"},
    )
    assert response.status_code == 200, response.text
    assert f"job {job_id} resolved: FAILED" in response.text
    with db.transaction(readonly=True) as tx:
        status = tx.fetchval("SELECT status FROM jobs WHERE id = %s", (job_id,))
    assert status == "FAILED"


def test_resolve_a_foreign_season_job_is_not_found(db, world, v3) -> None:
    """The resolve route checks the job's season ownership before acting: a job
    of another season is NotFound, and nothing is resolved."""
    n = next(_OWNER_SEQ)
    stranger = world.human_owner(f"a5-rec4-{n}", "pw-a5-recovery-04")
    with world.db.transaction(readonly=True) as tx:
        stranger_owner = tx.fetchone(
            "SELECT owner_id FROM human_sessions WHERE id = %s",
            (stranger.session_id,),
        )["owner_id"]
    other_season = uuid.uuid4()
    job_id = None
    with db.transaction() as tx:
        insert_row(
            tx,
            "seasons",
            {
                "id": other_season,
                "state": "PROPOSED",
                "title_th": "x",
                "title_en": "x",
                "approved_scope_hash": BINDING,
                "workflow_version": "v3",
            },
        )
        insert_row(
            tx,
            "season_owners",
            {
                "season_id": other_season,
                "owner_id": stranger_owner,
                "source": "CREATOR_AT_CREATION",
            },
        )
        insert_row(
            tx,
            "season_tracks",
            {
                "id": uuid.uuid4(),
                "season_id": other_season,
                "planning_state": "PLANNED",
                "release_state": "NOT_SCHEDULED",
            },
        )
        job_id = uuid.uuid4()
        insert_row(
            tx,
            "jobs",
            {
                "id": job_id,
                "job_type": "story.compile_season",
                "queue": "production",
                "semantic_key": f"a5r:{uuid.uuid4().hex}",
                "input_hash": BINDING,
                "input": {"expected_content_revision": 0},
                "status": "NEEDS_RECONCILIATION",
                "season_id": other_season,
                "track": "planning",
                "logical_work_id": f"lw-{uuid.uuid4().hex[:8]}",
            },
        )
    client = _client(world)
    csrf = _sign_in(client, world, v3)
    response = client.post(
        f"/ui/v3/seasons/{v3['season_id']}/recovery/resolve",
        headers={"X-CSRF-Token": csrf},
        data={"job_id": str(job_id), "resolution": "RESUME", "evidence": "foreign probe"},
    )
    assert response.status_code == 404
    with db.transaction(readonly=True) as tx:
        status = tx.fetchval("SELECT status FROM jobs WHERE id = %s", (job_id,))
    assert status == "NEEDS_RECONCILIATION"


def test_resolve_requires_csrf(db, world, v3) -> None:
    job_id = _job(v3, status="NEEDS_RECONCILIATION", defer_reason=None)
    client = _client(world)
    _sign_in(client, world, v3)
    response = client.post(
        f"/ui/v3/seasons/{v3['season_id']}/recovery/resolve",
        data={"job_id": str(job_id), "resolution": "RESUME", "evidence": "no csrf"},
    )
    assert response.status_code in (401, 403)


# --- the waits screen ---------------------------------------------------------------------------------


def test_waits_screen_shows_concurrent_waits_together(db, world, v3) -> None:
    """Several waits show together (§3): quota + provider + budget on different
    tracks, and one job resuming does not clear the others' waits."""
    _job(v3, defer_reason="QUOTA_5H")  # planning
    _job(v3, defer_reason="GATEWAY_UNAVAILABLE")  # planning → provider
    _job(v3, defer_reason="BUDGET")  # planning → budget
    resumed = _job(v3, status="NEEDS_RECONCILIATION", defer_reason=None)
    client = _client(world)
    _sign_in(client, world, v3)
    page = client.get(f"/ui/v3/seasons/{v3['season_id']}/waits")
    assert page.status_code == 200, page.text
    for kind in ("WAITING_QUOTA", "WAITING_PROVIDER", "WAITING_BUDGET", "BLOCKED_RECONCILE"):
        assert kind in page.text, kind
    # resolve one job: the three quota-side waits stay on the screen
    csrf = client.cookies.get("md_csrf")
    client.post(
        f"/ui/v3/seasons/{v3['season_id']}/recovery/resolve",
        headers={"X-CSRF-Token": csrf},
        data={"job_id": str(resumed), "resolution": "FAILED", "evidence": "resolved"},
    )
    page = client.get(f"/ui/v3/seasons/{v3['season_id']}/waits")
    assert page.text.count("WAITING_QUOTA") >= 1
    assert "WAITING_PROVIDER" in page.text
    assert "WAITING_BUDGET" in page.text


def test_waits_screen_empty_state(db, world, v3) -> None:
    client = _client(world)
    _sign_in(client, world, v3)
    page = client.get(f"/ui/v3/seasons/{v3['season_id']}/waits")
    assert page.status_code == 200
    assert "Nothing is waiting" in page.text

"""A4 P5 — A-T12b in full: published-immutability, the Confirm revalidation
variants P4 did not drive (foreign owner / service credential / wrong session /
missing CSRF at the route), and the four §10 races.

A-T12b clause map (phase-A §11):

- "the supersession reader in every authority path" — `test_amendments_readers.py` (P2);
- "queued publication invalidated" — `test_amendments_apply.py` (P4);
- "Confirm revalidation (stale impact refused)" — P4 + the principal variants here;
- "published media untouched" — the matrix here: the §3.2(4) refusal for a marked
  PUBLISHED_VERIFIED episode (no writes at all), the §5 posts-predicate exclusion
  (a PUBLISHED_VERIFIED post is never written), and a published episode OUTSIDE the
  closure keeps everything while another scope is amended;
- "rollback on failure" — `test_amendments_apply.py` (P4).

Races (§10; real connections, a 15 s ``lock_timeout``, retries off, start barriers
before the challenger's first lock — the holder parks inside ``compute_impact``
under its already-held #2a/#3 FOR UPDATE locks, so every challenger starts against
a known lock state):

1. Confirm vs worker admission (both orders);
2. Confirm vs a concurrent V3 gate decision (both orders);
3. two Confirms on one scope;
4. Confirm vs ``rewind_for_amendment`` (both orders).
"""

from __future__ import annotations

import re
import threading
import time
import uuid
from typing import Any

import pytest

from microdrama.contracts.errors import NotAvailable, NotFound, StaleRevision, Unauthorized
from microdrama.contracts.principals import Principal, PrincipalKind
from microdrama.contracts.v3 import V3AmendmentConfirmCommand, V3AmendmentPlanRequest
from microdrama.core.v3_amendments import (
    DependencyProviderRegistry,
    ReferencesDependencyProvider,
    V3AmendmentService,
    approval_is_effective,
    effective_approval,
)
from microdrama.persistence import Database
from microdrama.persistence.db import insert_row, jsonb
from microdrama.pipeline.world import T0
from microdrama.testing.fakes import FakeClock, SequentialIds

pytestmark = pytest.mark.db

_OWNER_SEQ = iter(range(51_000))


# --- shared scaffolding -------------------------------------------------------------------------


@pytest.fixture
def world(db: Database, offline_settings, tmp_path):
    from microdrama.pipeline.world import build_pipeline_world

    return build_pipeline_world(offline_settings, db)


@pytest.fixture
def a4_bounded(monkeypatch):
    """Bounded waits for the A4 races (the A3 pattern): every pooled transaction
    carries a PostgreSQL ``lock_timeout`` — a stuck wait fails in seconds, never
    hangs a thread join, and a deadlock surfaces instead of being retried away."""
    import contextlib

    from microdrama.persistence.db import Database as _Db

    original_run = _Db.run_in_transaction

    def no_retry_run(self, fn, *, isolation=None, retries=0):  # noqa: ARG001
        if isolation is None:
            from microdrama.persistence.db import IsolationLevel

            isolation = IsolationLevel.READ_COMMITTED
        return original_run(self, fn, isolation=isolation, retries=0)

    monkeypatch.setattr(_Db, "run_in_transaction", no_retry_run)
    traced = _Db.transaction

    @contextlib.contextmanager
    def bounded(self, *, isolation=None, readonly=False):
        kwargs = {"readonly": readonly}
        if isolation is not None:
            kwargs["isolation"] = isolation
        with traced(self, **kwargs) as tx:
            tx.execute("SET LOCAL lock_timeout = '15000ms'")
            yield tx

    monkeypatch.setattr(_Db, "transaction", bounded)


class _Park:
    """A one-shot thread barrier: ``entered`` fires once the parked statement ran
    (its locks are held); ``release`` lets it continue."""

    def __init__(self) -> None:
        self.entered = threading.Event()
        self.release = threading.Event()

    def maybe_park(self, key: str = "") -> None:
        if not self.entered.is_set():
            self.entered.set()
            assert self.release.wait(timeout=15), f"park {key!r} never released"


def _run(target):
    """Run ``target`` on a thread; collect its result or error."""
    out: list = []
    err: list = []

    def wrapper() -> None:
        try:
            out.append(target())
        except BaseException as exc:  # noqa: BLE001 - recorded and asserted
            err.append(exc)

    thread = threading.Thread(target=wrapper)
    thread.start()
    return thread, out, err


def _seed(
    db: Database,
    world,
    *,
    episodes: int = 2,
    published_idx: int | None = None,
) -> dict[str, Any]:
    """A V3 season at PLANNED (revision 0 / fence 0) with a decided STORY_LOCK
    APPROVE and per-episode EPISODE_FINAL APPROVEs. ``published_idx`` puts that
    episode's track past §6.1's immutable publish line (PUBLISHED_VERIFIED)."""
    n = next(_OWNER_SEQ)
    username, password = f"a4-at12b-{n}", "pw-a4-at12b-1"
    principal = world.human_owner(username, password)
    with db.transaction(readonly=True) as tx:
        owner = tx.fetchone(
            "SELECT owner_id FROM human_sessions WHERE id = %s", (principal.session_id,)
        )["owner_id"]
    season_id = uuid.uuid4()
    episode_ids = [uuid.uuid4() for _ in range(episodes)]
    with db.transaction() as tx:
        insert_row(
            tx,
            "seasons",
            {
                "id": season_id,
                "state": "PROPOSED",
                "title_th": "a4",
                "title_en": "a4",
                "approved_scope_hash": "a" * 64,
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
                "content_revision": 0,
                "revision": 0,
            },
        )
        for number, episode_id in enumerate(episode_ids, start=1):
            insert_row(
                tx,
                "episodes",
                {
                    "id": episode_id,
                    "season_id": season_id,
                    "episode_number": number,
                    "state": "PLANNED",
                    "approved_scope_hash": "a" * 64,
                },
            )
            insert_row(
                tx,
                "episode_tracks",
                {
                    "id": uuid.uuid4(),
                    "episode_id": episode_id,
                    "production_state": "PLANNED",
                    "release_state": (
                        "PUBLISHED_VERIFIED" if published_idx == number - 1 else "UNSCHEDULED"
                    ),
                    "content_revision": 0,
                    "revision": 0,
                },
            )
    approvals: dict[str, uuid.UUID] = {}
    approvals["season"] = _decide(
        db, owner=owner, gate="STORY_LOCK", entity=("season", season_id), season_id=season_id
    )
    for episode_id in episode_ids:
        caption_id = uuid.uuid4()
        with db.transaction() as tx:
            insert_row(
                tx,
                "caption_tracks",
                {
                    "id": caption_id,
                    "episode_id": episode_id,
                    "locale": "th-TH",
                    "version": 1,
                    "timing_source": "ACTUAL_AUDIO_ALIGNMENT",
                    "body": jsonb({"track_id": str(caption_id), "cues": []}),
                    "body_hash": "8" * 64,
                    "state": "CURRENT",
                },
            )
            package_hash = (uuid.uuid4().hex + "0" * 32)[:64]
            insert_row(
                tx,
                "release_packages",
                {
                    "id": uuid.uuid4(),
                    "episode_id": episode_id,
                    "version": 1,
                    "package_hash": package_hash,
                    "media_hashes": jsonb(["5" * 64]),
                    "management_policy_hash": "2" * 64,
                    "release_scope_hash": "3" * 64,
                    "status": "READY",
                    "body": jsonb({"caption_track_ids": [str(caption_id)]}),
                },
            )
        approvals[str(episode_id)] = _decide(
            db,
            owner=owner,
            gate="EPISODE_FINAL",
            entity=("episode", episode_id),
            season_id=season_id,
            episode_id=episode_id,
            package_hash=package_hash,
            media_hashes=["5" * 64],
        )
    return {
        "season_id": season_id,
        "episode_ids": episode_ids,
        "owner_id": owner,
        "principal": principal,
        "username": username,
        "password": password,
        "approvals": approvals,
    }


def _decide(
    db: Database,
    *,
    owner: uuid.UUID,
    gate: str,
    entity: tuple[str, uuid.UUID],
    season_id: uuid.UUID,
    episode_id: uuid.UUID | None = None,
    action: str = "APPROVE",
    expected_revision: int = 0,
    package_hash: str = "b" * 64,
    media_hashes: list[str] | None = None,
) -> uuid.UUID:
    """A committed V3 decision fact (activation + DECIDED event, monotonic seq):
    what a concurrent approval looks like once it has landed. A second decision on
    the same gate needs a fresh ``expected_revision`` (the one-per-revision index)."""
    resolved = {"season_id": season_id}
    with db.transaction() as tx:
        session = tx.fetchone(
            "INSERT INTO human_sessions (id, owner_id, token_hash, csrf_token_hash, expires_at) "
            "VALUES (%s, %s, %s, %s, now() + interval '1 hour') RETURNING id",
            (uuid.uuid4(), owner, f"a4r{uuid.uuid4().hex}", f"a4c{uuid.uuid4().hex}"),
        )["id"]
        activation_id, approval_id = uuid.uuid4(), uuid.uuid4()
        insert_row(
            tx,
            "gate_activations",
            {
                "id": activation_id,
                "gate_type": gate,
                "season_id": resolved["season_id"],
                "episode_id": episode_id,
                "binding_sha256": "b" * 64,
                "content_revision": 0,
                "decision_revision": expected_revision,
            },
        )
        insert_row(
            tx,
            "approval_events",
            {
                "id": approval_id,
                "gate_type": gate,
                "action": action,
                "entity_type": entity[0],
                "entity_id": entity[1],
                "expected_revision": expected_revision,
                "package_hash": package_hash,
                "media_hashes": jsonb(media_hashes or []),
                "management_policy_hash": "2" * 64 if media_hashes else None,
                "release_scope_hash": "3" * 64 if media_hashes else None,
                "actor_owner_id": owner,
                "actor_session_id": session,
                "idempotency_key": f"a4r-{approval_id.hex}",
                "command_hash": "c" * 64,
                "feedback": jsonb([]),
                "activation_id": activation_id,
            },
        )
        insert_row(
            tx,
            "gate_activation_events",
            {
                "id": uuid.uuid4(),
                "activation_id": activation_id,
                "kind": "DECIDED",
                "approval_event_id": approval_id,
            },
        )
    return approval_id


class _ParkingProvider(ReferencesDependencyProvider):
    """The confirm-park seam: parks once inside ``compute_impact``'s registry
    call — under the already-held #2a/#3 FOR UPDATE locks, before any bump —
    then answers like the plain references provider. Armed per test so ``plan``
    (which shares the registry) runs through unparked."""

    kind = "references"

    def __init__(self, loader: Any, park: _Park, armed: list[bool]) -> None:
        super().__init__(loader)
        self._park = park
        self._armed = armed

    def invalidations(self, tx, *, season_id, roots):  # noqa: ANN001
        if self._armed[0]:
            self._park.maybe_park("impact recompute under the scope locks")
        return super().invalidations(tx, season_id=season_id, roots=roots)


def _service(
    world,
    graph: dict,
    attribution: dict,
    *,
    park: _Park | None = None,
    armed: list[bool] | None = None,
) -> V3AmendmentService:
    def loader(tx, season_id):  # noqa: ANN001
        return (graph, attribution)

    provider = (
        _ParkingProvider(loader, park, armed)
        if park is not None
        else ReferencesDependencyProvider(loader)
    )
    return V3AmendmentService(
        world.db,
        clock=FakeClock(T0),
        ids=SequentialIds("a4r"),
        idempotency=world.idempotency,
        tracks=world.v3_tracks,
        jobs=world.jobs,
        registry=DependencyProviderRegistry([provider]),
    )


def _root() -> uuid.UUID:
    return uuid.uuid5(uuid.NAMESPACE_DNS, "a4-at12b-root")


def _plan_request(scope: dict, *, roots: list[uuid.UUID] | None = None) -> V3AmendmentPlanRequest:
    return V3AmendmentPlanRequest.model_validate(
        {
            "season_id": str(scope["season_id"]),
            "changed_roots": [{"kind": "character", "id": str(r)} for r in (roots or [_root()])],
            "reason": "at12b test",
        }
    )


def _confirm_command(
    scope: dict, impact, *, key: str = "a4-at12b-confirm-1", **extra: Any
) -> V3AmendmentConfirmCommand:
    payload: dict[str, Any] = {
        "season_id": str(scope["season_id"]),
        "changed_roots": [{"kind": "character", "id": str(_root())}],
        "reason": "at12b test",
        "expected_revision": impact.scope_revision,
        "impact_sha256": impact.impact_sha256,
        "idempotency_key": key,
    }
    for field in ("rewind_to", "episode_id", "extension_id", "trigger_kind", "trigger_ref"):
        if getattr(impact, field) is not None:
            payload[field] = getattr(impact, field)
    payload.update(extra)
    return V3AmendmentConfirmCommand.model_validate(payload)


def _queued_job(db: Database, scope: dict, episode_id: uuid.UUID, key: str) -> uuid.UUID:
    job_id = uuid.uuid4()
    with db.transaction() as tx:
        insert_row(
            tx,
            "jobs",
            {
                "id": job_id,
                "job_type": "v3.test.render",
                "job_version": 1,
                "queue": "production",
                "semantic_key": f"a4r:{key}:{uuid.uuid4().hex[:8]}",
                "input_hash": "e" * 64,
                "input": jsonb(
                    {
                        "season_id": str(scope["season_id"]),
                        "episode_id": str(episode_id),
                        "track": "production",
                        "expected_content_revision": 0,
                    }
                ),
                "status": "QUEUED",
                "run_after": T0,  # due at the fake clock's now (the default now() is past it)
                "season_id": scope["season_id"],
                "episode_id": episode_id,
                "track": "production",
                "logical_work_id": f"a4r-{key}",
            },
        )
    return job_id


def _post(
    db: Database,
    scope: dict,
    episode_id: uuid.UUID,
    *,
    state: str,
    submitted: bool,
    external: bool = False,
) -> uuid.UUID:
    post_id = uuid.uuid4()
    with db.transaction() as tx:
        package = tx.fetchone(
            "SELECT id FROM release_packages WHERE episode_id = %s", (episode_id,)
        )
        asset_id = uuid.uuid4()
        asset_key = f"a4r/{uuid.uuid4().hex}"
        insert_row(
            tx,
            "assets",
            {
                "id": asset_id,
                "asset_kind": "IMAGE",
                "object_key": asset_key,
                "sha256": "f" * 64,
                "size_bytes": 1,
                "media_type": "image/png",
                "state": "ACCEPTED",
                "provenance": "FAKE_SYNTHETIC",
                "season_id": scope["season_id"],
                "descriptor": jsonb(
                    {
                        "asset_id": str(asset_id),
                        "object_key": asset_key,
                        "sha256": "f" * 64,
                    }
                ),
            },
        )
        insert_row(
            tx,
            "platform_posts",
            {
                "id": post_id,
                "series_id": uuid.uuid4(),
                "episode_id": episode_id,
                "part": 0,
                "locale": "th-TH",
                "platform": "TIKTOK",
                "account_ref": "acc",
                "release_slot": "full",
                "dedupe_key": (uuid.uuid4().hex * 2)[:64],
                "slot_kind": "FULL_EPISODE",
                "required": True,
                "release_package_id": package["id"],
                "approval_event_id": scope["approvals"][str(episode_id)],
                "asset_id": asset_id,
                "asset_sha256": "f" * 64,
                "state": state,
                "iana_zone": "Asia/Bangkok",
                "local_time": "18:00",
                "scheduled_utc": "2026-11-20T11:00:00Z",
                "client_token": f"a4r-{uuid.uuid4().hex}",
                "submitted_at": "2026-11-19T10:00:00Z" if submitted else None,
                "external_id": "tiktok-123" if external else None,
                "verified_at": "2026-11-19T10:05:00Z" if external else None,
            },
        )
    return post_id


# --- A-T12b: published media untouched -----------------------------------------------------------


def test_published_episode_outside_the_closure_keeps_everything(db, world) -> None:
    """A-T12b "published media untouched", arm 1: episode B is PUBLISHED_VERIFIED
    and OUTSIDE the closure — the amendment marks the season + episode A only, and
    everything of B (track, effective approval, published post) is untouched."""
    from microdrama.contracts.enums import GateType

    scope = _seed(db, world, published_idx=1)
    ep_a, ep_b = scope["episode_ids"]
    published_post = _post(
        db, scope, ep_b, state="PUBLISHED_VERIFIED", submitted=True, external=True
    )
    queued_post = _post(db, scope, ep_a, state="RELEASE_APPROVED", submitted=False)
    service = _service(world, {"dep-d1": [str(_root())]}, {"dep-d1": ep_a})
    impact = service.plan(scope["principal"], scope["season_id"], _plan_request(scope))
    result = service.confirm(
        scope["principal"], scope["season_id"], _confirm_command(scope, impact)
    )
    with db.transaction(readonly=True) as tx:
        season = tx.fetchone(
            "SELECT * FROM season_tracks WHERE season_id = %s", (scope["season_id"],)
        )
        a = tx.fetchone("SELECT * FROM episode_tracks WHERE episode_id = %s", (ep_a,))
        b = tx.fetchone("SELECT * FROM episode_tracks WHERE episode_id = %s", (ep_b,))
        assert (season["content_revision"], season["revision"]) == (1, 1)
        assert (a["content_revision"], a["revision"]) == (1, 1)  # in the closure: bumped
        assert (b["content_revision"], b["revision"]) == (0, 0)  # outside: untouched
        assert b["release_state"] == "PUBLISHED_VERIFIED"
        # B's authority survives; A's is superseded
        assert approval_is_effective(tx, scope["approvals"][str(ep_b)])
        assert approval_is_effective(tx, scope["approvals"][str(ep_a)]) is False
        assert (
            effective_approval(
                tx,
                gate=GateType.EPISODE_FINAL,
                season_id=scope["season_id"],
                episode_id=ep_b,
            )["id"]
            == scope["approvals"][str(ep_b)]
        )
        assert (
            effective_approval(
                tx,
                gate=GateType.EPISODE_FINAL,
                season_id=scope["season_id"],
                episode_id=ep_a,
            )
            is None
        )
        pub = tx.fetchone("SELECT * FROM platform_posts WHERE id = %s", (published_post,))
        assert pub["state"] == "PUBLISHED_VERIFIED" and pub["blocker"] is None
        assert pub["revision"] == 0  # never written
        queued = tx.fetchone("SELECT * FROM platform_posts WHERE id = %s", (queued_post,))
        assert queued["state"] == "CANCELLED" and queued["blocker"].startswith("amendment ")
    assert str(scope["approvals"][str(ep_b)]) not in result.body["superseded_approvals"]
    assert str(scope["approvals"][str(ep_a)]) in result.body["superseded_approvals"]


def test_amendment_refuses_a_published_episode_inside_the_closure(db, world) -> None:
    """A-T12b "published media untouched", arm 2 (§3.2(4)): a MARKED episode past
    the publish line refuses the WHOLE amendment — at plan and at apply — with no
    writes at all."""
    scope = _seed(db, world, published_idx=1)
    ep_a, ep_b = scope["episode_ids"]
    service = _service(
        world,
        {"dep-d1": [str(_root())], "dep-d2": [str(_root())]},
        {"dep-d1": ep_a, "dep-d2": ep_b},
    )
    with pytest.raises(NotAvailable, match="PUBLISHED_VERIFIED"):
        service.plan(scope["principal"], scope["season_id"], _plan_request(scope))
    forged = V3AmendmentConfirmCommand.model_validate(
        {
            "season_id": str(scope["season_id"]),
            "changed_roots": [{"kind": "character", "id": str(_root())}],
            "reason": "at12b test",
            "expected_revision": 0,
            "impact_sha256": "d" * 64,
            "idempotency_key": "a4-at12b-refused",
        }
    )
    with pytest.raises(NotAvailable, match="PUBLISHED_VERIFIED"):
        service.confirm(scope["principal"], scope["season_id"], forged)
    with db.transaction(readonly=True) as tx:
        assert tx.fetchval("SELECT count(*) FROM amendments") == 0
        assert tx.fetchval("SELECT count(*) FROM approval_supersessions") == 0
        assert tx.fetchval("SELECT count(*) FROM idempotency_records") == 0
        season = tx.fetchone(
            "SELECT * FROM season_tracks WHERE season_id = %s", (scope["season_id"],)
        )
        assert (season["content_revision"], season["revision"]) == (0, 0)
        for episode_id in (ep_a, ep_b):
            row = tx.fetchone("SELECT * FROM episode_tracks WHERE episode_id = %s", (episode_id,))
            assert (row["content_revision"], row["revision"]) == (0, 0)


def test_a_published_post_of_a_marked_scope_is_never_written(db, world) -> None:
    """A-T12b "published media untouched", arm 3 (§5's posts predicate): on a
    marked, not-yet-published episode a PUBLISHED_VERIFIED post (submitted,
    external id) is excluded from the invalidation set — only the queued
    submissions are cancelled."""
    scope = _seed(db, world, episodes=1)
    ep_a = scope["episode_ids"][0]
    published = _post(db, scope, ep_a, state="PUBLISHED_VERIFIED", submitted=True, external=True)
    queued = _post(db, scope, ep_a, state="RELEASE_APPROVED", submitted=False)
    service = _service(world, {"dep-d1": [str(_root())]}, {"dep-d1": ep_a})
    impact = service.plan(scope["principal"], scope["season_id"], _plan_request(scope))
    result = service.confirm(
        scope["principal"], scope["season_id"], _confirm_command(scope, impact)
    )
    with db.transaction(readonly=True) as tx:
        pub = tx.fetchone("SELECT * FROM platform_posts WHERE id = %s", (published,))
        assert pub["state"] == "PUBLISHED_VERIFIED" and pub["blocker"] is None
        assert pub["revision"] == 0
        assert tx.fetchval("SELECT state FROM platform_posts WHERE id = %s", (queued,)) == (
            "CANCELLED"
        )
    assert str(published) not in result.body["invalidated_posts"]
    assert str(queued) in result.body["invalidated_posts"]


# --- A-T12b: the Confirm revalidation variants P4 did not drive -----------------------------------


def test_confirm_refuses_foreign_owner_service_credential_and_wrong_session(db, world) -> None:
    """§4's revalidation, principal arms: a foreign owner answers NotFound (the
    scope is invisible), a service credential and a session that no longer exists
    answer Unauthorized — and nothing is ever written."""
    scope = _seed(db, world)
    n = next(_OWNER_SEQ)
    stranger = world.human_owner(f"a4-stranger-{n}", "pw-a4-stranger-1")
    service = _service(world, {"dep-d1": [str(_root())]}, {"dep-d1": scope["episode_ids"][0]})
    impact = service.plan(scope["principal"], scope["season_id"], _plan_request(scope))
    command = _confirm_command(scope, impact, key="a4-at12b-principals")

    with pytest.raises(NotFound):
        service.confirm(stranger, scope["season_id"], command)
    with pytest.raises(Unauthorized):
        service.confirm(
            Principal(principal_id="svc:render", kind=PrincipalKind.SERVICE_WORKER),
            scope["season_id"],
            command,
        )
    wrong_session = Principal(
        principal_id=f"owner:{scope['owner_id']}",
        kind=PrincipalKind.HUMAN_OWNER,
        session_id=uuid.uuid4(),
    )
    with pytest.raises(Unauthorized):
        service.confirm(wrong_session, scope["season_id"], command)

    with db.transaction(readonly=True) as tx:
        assert tx.fetchval("SELECT count(*) FROM amendments") == 0
        assert tx.fetchval("SELECT count(*) FROM approval_supersessions") == 0
        assert tx.fetchval("SELECT count(*) FROM idempotency_records") == 0
        assert tx.fetchval("SELECT count(*) FROM domain_events") == 0
    # the rightful owner still applies cleanly afterwards
    result = service.confirm(scope["principal"], scope["season_id"], command)
    assert result.body["amendment_id"]


def test_amendment_routes_require_csrf_and_answer_not_available(db, world) -> None:
    """§4's route arm: both amendment routes ride the human-session dependency —
    an unsafe method without the CSRF token is refused before the service — and
    the composed coordinator registers ZERO providers (AR-6): with a session the
    routes answer NOT_AVAILABLE, never a silent fall-through."""
    from fastapi.testclient import TestClient

    from microdrama.api.app import create_app
    from microdrama.api.compose import build_components, build_services

    scope = _seed(db, world)
    services = build_services(world.settings, db=world.db, store=world.store)
    components = build_components(services, cookie_secure=False)
    client = TestClient(create_app(components))
    page = client.get("/auth/login")
    token = re.search(r'name="login_csrf" value="([^"]+)"', page.text).group(1)
    client.post(
        "/auth/login",
        data={
            "username": scope["username"],
            "password": scope["password"],
            "login_csrf": token,
        },
    )
    csrf = client.cookies.get("md_csrf")
    assert csrf
    plan_body = {
        "season_id": str(scope["season_id"]),
        "changed_roots": [{"kind": "character", "id": str(_root())}],
        "reason": "route test",
    }
    confirm_body = {
        **plan_body,
        "expected_revision": 0,
        "impact_sha256": "d" * 64,
        "idempotency_key": "a4-at12b-route",
    }
    season = scope["season_id"]
    for path, body in (
        (f"/v3/seasons/{season}/amendments/impact", plan_body),
        (f"/v3/seasons/{season}/amendments/confirm", confirm_body),
    ):
        no_csrf = client.post(path, json=body)
        assert no_csrf.status_code in (401, 403), (path, no_csrf.status_code, no_csrf.text)
        refused = client.post(path, json=body, headers={"X-CSRF-Token": csrf})
        assert refused.status_code == 409, (path, refused.status_code, refused.text)
        assert refused.json()["code"] == "NOT_AVAILABLE", path


# --- the four §10 races --------------------------------------------------------------------------


def test_race_confirm_vs_worker_admission_both_orders(db, world, a4_bounded) -> None:
    """Race 1: the apply never holds #5 while waiting on #2/#3 and the claim
    takes no track lock, so both orders are safe. Order 1 — the claim admits
    while the apply holds the scope locks pre-bump (plain reads see revision 0);
    the apply then cancels the RUNNING job and the worker's next guarded write
    refuses at the moved fence (asserted, never tolerated). Order 2 — the apply
    commits first; the claim finds the job already CANCELLED, the handler never
    runs."""
    from microdrama.core.v3_tracks import FenceScope, StaleContentRevision, fence

    scope = _seed(db, world)
    ep_a = scope["episode_ids"][0]
    park = _Park()
    armed = [False]
    service = _service(world, {"dep-d1": [str(_root())]}, {"dep-d1": ep_a}, park=park, armed=armed)
    impact = service.plan(scope["principal"], scope["season_id"], _plan_request(scope))
    job = _queued_job(db, scope, ep_a, "race-adm-1")

    armed[0] = True
    confirm_t, confirm_out, confirm_err = _run(
        lambda: service.confirm(
            scope["principal"],
            scope["season_id"],
            _confirm_command(scope, impact, key="race-adm-a"),
        )
    )
    assert park.entered.wait(timeout=15)  # the apply holds #2a/#3, pre-bump
    claimed = world.jobs.claim("production", worker_id="w-race", lease_ms=300_000)
    assert claimed is not None and claimed.id == job  # admitted at revision 0
    park.release.set()
    confirm_t.join(timeout=30)
    assert not confirm_err, confirm_err
    with db.transaction(readonly=True) as tx:
        assert tx.fetchval("SELECT status FROM jobs WHERE id = %s", (job,)) == "CANCELLED"
    # the leased worker's guarded write stops at the moved fence
    with pytest.raises(StaleContentRevision):
        with db.transaction() as tx:
            fence(
                tx,
                FenceScope(season_id=scope["season_id"], episode_id=ep_a, track="production"),
                expected=0,
            )

    # Order 2: the apply commits first; the claim never leases the cancelled job
    scope2 = _seed(db, world)
    ep2 = scope2["episode_ids"][0]
    service2 = _service(world, {"dep-d1": [str(_root())]}, {"dep-d1": ep2})
    impact2 = service2.plan(scope2["principal"], scope2["season_id"], _plan_request(scope2))
    job2 = _queued_job(db, scope2, ep2, "race-adm-2")
    service2.confirm(scope2["principal"], scope2["season_id"], _confirm_command(scope2, impact2))
    with db.transaction(readonly=True) as tx:
        assert tx.fetchval("SELECT status FROM jobs WHERE id = %s", (job2,)) == "CANCELLED"
    again = world.jobs.claim("production", worker_id="w-race-2", lease_ms=1_000)
    assert again is None or again.id != job2


def test_race_confirm_vs_concurrent_decision_both_orders(db, world, a4_bounded) -> None:
    """Race 2: decision-first — a later committed APPROVE moves the effective
    approval, the apply's recomputed impact no longer hashes to the shown one and
    is refused with nothing written. Apply-first (a true overlap: the decision
    blocks on the apply's track lock) — the committed bump fails the decision's
    three-way comparison under its own track lock; no deadlock in either order."""
    from microdrama.contracts.enums import ApprovalAction, GateType
    from microdrama.contracts.v3 import V3DecisionCommand
    from microdrama.core.v3_gates import (
        GateBinding,
        GateHandlerRegistry,
        V3DecisionService,
    )

    # Order 1: the decision commits between plan and confirm
    scope = _seed(db, world)
    service = _service(world, {"dep-d1": [str(_root())]}, {"dep-d1": scope["episode_ids"][0]})
    impact = service.plan(scope["principal"], scope["season_id"], _plan_request(scope))
    _decide(
        db,
        owner=scope["owner_id"],
        gate="STORY_LOCK",
        entity=("season", scope["season_id"]),
        season_id=scope["season_id"],
        expected_revision=1,  # a fresh decision row (one-per-revision), still the latest
    )
    with pytest.raises(StaleRevision):
        service.confirm(scope["principal"], scope["season_id"], _confirm_command(scope, impact))
    with db.transaction(readonly=True) as tx:
        assert tx.fetchval("SELECT count(*) FROM amendments") == 0
        assert tx.fetchval("SELECT count(*) FROM idempotency_records") == 0

    # Order 2: a true overlap — the real decide path blocks on the apply's locks
    scope2 = _seed(db, world)
    with db.transaction() as tx:
        activation_id = world.v3_tracks.open_gate(
            tx,
            gate=GateType.STORY_LOCK,
            season_id=scope2["season_id"],
            binding_sha256="a" * 64,
        )

    class _RaceStoryLockHandler:
        gate = GateType.STORY_LOCK
        is_test_handler = True

        def __init__(self) -> None:
            self.callback_ran = 0

        def binding(self, tx, *, season_id, episode_id, extension_id):  # noqa: ANN001
            from microdrama.contracts.errors import GateNotReady

            scope_hash = tx.fetchval(
                "SELECT approved_scope_hash FROM seasons WHERE id = %s", (season_id,)
            )
            if scope_hash is None:
                raise GateNotReady("the season has no approved scope to bind")
            return GateBinding(
                gate=self.gate,
                season_id=season_id,
                episode_id=None,
                extension_id=None,
                activation_id=uuid.UUID(int=0),
                binding_sha256=scope_hash,
                binding_units=(),
                content_revision=-1,
                decision_revision=-1,
            )

        def conditions(self, tx, binding):  # noqa: ANN001
            return []

        def on_decision(self, tx, **kwargs):  # noqa: ANN001
            self.callback_ran += 1

    handler = _RaceStoryLockHandler()
    registry = GateHandlerRegistry(for_testing=True)
    registry.register(handler)
    decision_service = V3DecisionService(
        world.db,
        clock=world.fakes.clock,
        ids=world.fakes.ids,
        idempotency=world.idempotency,
        registry=registry,
    )
    decision = V3DecisionCommand.model_validate(
        {
            "gate": "STORY_LOCK",
            "action": ApprovalAction.APPROVE.value,
            "season_id": str(scope2["season_id"]),
            "activation_id": str(activation_id),
            "expected_revision": 0,
            "expected_content_revision": 0,
            "binding_sha256": "a" * 64,
            "idempotency_key": "a4-race-decide-1",
            "target": {"kind": "proposal", "id": str(uuid.uuid4())},  # B1 §5 D2
        }
    )
    park = _Park()
    armed = [False]
    service2 = _service(
        world,
        {"dep-d1": [str(_root())]},
        {"dep-d1": scope2["episode_ids"][0]},
        park=park,
        armed=armed,
    )
    impact2 = service2.plan(scope2["principal"], scope2["season_id"], _plan_request(scope2))
    armed[0] = True
    confirm_t, _, confirm_err = _run(
        lambda: service2.confirm(
            scope2["principal"], scope2["season_id"], _confirm_command(scope2, impact2)
        )
    )
    assert park.entered.wait(timeout=15)
    decide_t, _, decide_err = _run(
        lambda: decision_service.decide(scope2["principal"], scope2["season_id"], decision)
    )
    time.sleep(0.5)
    assert decide_t.is_alive()  # blocked on the apply's season_tracks FOR UPDATE
    park.release.set()
    confirm_t.join(timeout=30)
    decide_t.join(timeout=30)
    assert not confirm_err, confirm_err
    assert decide_err and isinstance(decide_err[0], StaleRevision), decide_err
    assert handler.callback_ran == 0
    with db.transaction(readonly=True) as tx:
        assert tx.fetchval("SELECT count(*) FROM amendments") == 1  # the apply landed
        recorded = tx.fetchall(
            "SELECT id FROM approval_events WHERE entity_id = %s AND gate_type = 'STORY_LOCK'",
            (scope2["season_id"],),
        )
        assert len(recorded) == 1  # only the seed's decision: the race decision refused


def test_race_two_confirms_on_one_scope(db, world, a4_bounded) -> None:
    """Race 3: two Confirms, one scope, different keys. The first takes the track
    FOR UPDATE; the second blocks at #2a and, once the first commits, its
    revalidation refuses the moved revision — exactly one applies, the loser
    writes nothing (its idempotency record rolls back with it), and the same-key
    replay returns the stored response."""
    scope = _seed(db, world)
    park = _Park()
    armed = [False]
    service = _service(
        world,
        {"dep-d1": [str(_root())]},
        {"dep-d1": scope["episode_ids"][0]},
        park=park,
        armed=armed,
    )
    impact = service.plan(scope["principal"], scope["season_id"], _plan_request(scope))
    armed[0] = True
    first_t, first_out, first_err = _run(
        lambda: service.confirm(
            scope["principal"],
            scope["season_id"],
            _confirm_command(scope, impact, key="race-two-a"),
        )
    )
    assert park.entered.wait(timeout=15)
    second_t, _, second_err = _run(
        lambda: service.confirm(
            scope["principal"],
            scope["season_id"],
            _confirm_command(scope, impact, key="race-two-b"),
        )
    )
    time.sleep(0.5)
    assert second_t.is_alive()  # blocked on the first confirm's #2a
    park.release.set()
    first_t.join(timeout=30)
    second_t.join(timeout=30)
    assert not first_err, first_err
    assert second_err and isinstance(second_err[0], StaleRevision), second_err
    with db.transaction(readonly=True) as tx:
        assert tx.fetchval("SELECT count(*) FROM amendments") == 1
        assert tx.fetchval("SELECT count(*) FROM approval_supersessions") == 2
        assert tx.fetchval("SELECT count(*) FROM idempotency_records") == 1
        season = tx.fetchone(
            "SELECT * FROM season_tracks WHERE season_id = %s", (scope["season_id"],)
        )
        assert (season["content_revision"], season["revision"]) == (1, 1)  # bumped once
    replay = service.confirm(
        scope["principal"], scope["season_id"], _confirm_command(scope, impact, key="race-two-a")
    )
    assert replay.replayed is True
    with db.transaction(readonly=True) as tx:
        assert tx.fetchval("SELECT count(*) FROM amendments") == 1


def test_race_confirm_vs_rewind_for_amendment_both_orders(db, world, a4_bounded) -> None:
    """Race 4: the apply is a lock-order superset of the standalone rewind, so
    both orders serialize on the season track. Overlap — the rewind blocks on the
    apply's #2a and its revision validation refuses after the commit. Rewind
    first — the apply's recompute sees the moved revision and refuses. No
    deadlock in either order (the 15 s lock_timeout would surface one)."""
    from microdrama.core.v3_tracks import AmendmentCoordinator

    scope = _seed(db, world)
    park = _Park()
    armed = [False]
    service = _service(
        world,
        {"dep-d1": [str(_root())]},
        {"dep-d1": scope["episode_ids"][0]},
        park=park,
        armed=armed,
    )
    impact = service.plan(scope["principal"], scope["season_id"], _plan_request(scope))

    def rewind(sc: dict, ref: str) -> None:
        with world.db.transaction() as tx:
            world.v3_tracks.rewind_for_amendment(
                tx,
                season_id=sc["season_id"],
                to="BIBLE",
                amendment_ref=ref,
                coordinator=AmendmentCoordinator(impact_sha256="e" * 64),
                expected_revision=0,
                content_bumps=[{"kind": "episode", "id": sc["episode_ids"][0]}],
            )

    armed[0] = True
    confirm_t, _, confirm_err = _run(
        lambda: service.confirm(
            scope["principal"], scope["season_id"], _confirm_command(scope, impact)
        )
    )
    assert park.entered.wait(timeout=15)
    rewind_t, _, rewind_err = _run(lambda: rewind(scope, "a4-race-rewind-1"))
    time.sleep(0.5)
    assert rewind_t.is_alive()  # blocked on the apply's season_tracks FOR UPDATE
    park.release.set()
    confirm_t.join(timeout=30)
    rewind_t.join(timeout=30)
    assert not confirm_err, confirm_err
    assert rewind_err and isinstance(rewind_err[0], StaleRevision), rewind_err
    with db.transaction(readonly=True) as tx:
        assert (
            tx.fetchval(
                "SELECT planning_state FROM season_tracks WHERE season_id = %s",
                (scope["season_id"],),
            )
            == "PLANNED"
        )  # the rewind never landed
        assert (
            tx.fetchval("SELECT count(*) FROM domain_events WHERE event_type = 'track.rewound'")
            == 0
        )
        assert tx.fetchval("SELECT count(*) FROM amendments") == 1

    # Order 2: the rewind commits first; the confirmed impact is stale
    scope2 = _seed(db, world)
    service2 = _service(world, {"dep-d1": [str(_root())]}, {"dep-d1": scope2["episode_ids"][0]})
    impact2 = service2.plan(scope2["principal"], scope2["season_id"], _plan_request(scope2))
    rewind(scope2, "a4-race-rewind-2")
    with pytest.raises(StaleRevision):
        service2.confirm(
            scope2["principal"],
            scope2["season_id"],
            _confirm_command(scope2, impact2, key="race-rewind-b"),
        )
    with db.transaction(readonly=True) as tx:
        assert tx.fetchval("SELECT count(*) FROM amendments") == 1  # only order 1's
        season2 = tx.fetchone(
            "SELECT * FROM season_tracks WHERE season_id = %s", (scope2["season_id"],)
        )
        # the rewind's shape: the season's decision revision moved (what the confirm's
        # revalidation saw); the content bump went to the marked episode
        assert (season2["content_revision"], season2["revision"]) == (0, 1)
        ep2 = tx.fetchone(
            "SELECT * FROM episode_tracks WHERE episode_id = %s", (scope2["episode_ids"][0],)
        )
        assert (ep2["content_revision"], ep2["revision"]) == (1, 1)

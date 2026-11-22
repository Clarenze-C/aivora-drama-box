"""A-T15 production composition cases (A6c §2–§5): the qualification gate, the
production world, and the four roles' fail-closed startup.

Subprocess cases copy the A-T8 `_boot` pattern (tests/integration/v3/
test_runtime_lanes.py — v3-cards' file, never edited here): children run the
real CLI parsing and the real role checks against the shared test database.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from microdrama.config import Settings
from microdrama.persistence.db import Database

pytestmark = pytest.mark.db

NOW = datetime(2026, 11, 21, 12, 0, tzinfo=UTC)

_SRC = str(Path(__file__).resolve().parents[3] / "src")


def _child_env(dsn: str, store_root: str, **extra: str) -> dict:
    env = {
        "PATH": os.environ.get("PATH", ""),
        "PYTHONPATH": _SRC,
        "MICRODRAMA_DATABASE_URL": dsn,
        "MICRODRAMA_OBJECT_STORE_ROOT": store_root,
    }
    env.update(extra)
    return env


def _boot(module: str, dsn: str, store_root: str, *argv: str, env_extra: dict | None = None):
    """The lanes `_boot` pattern: the real CLI in a real subprocess."""
    return subprocess.Popen(  # noqa: S603 - fixed argv, test-owned interpreter
        [sys.executable, "-m", module, *argv],
        env=_child_env(dsn, store_root, **(env_extra or {})),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )


def _run(module: str, dsn: str, store_root: str, *argv: str, env_extra: dict | None = None):
    proc = _boot(module, dsn, store_root, *argv, env_extra=env_extra)
    out, err = proc.communicate(timeout=60)
    return proc.returncode, out, err


def _llm_settings(**extra) -> Settings:
    return Settings(
        execution_mode="PAID_BENCHMARK",
        paid_requests_enabled=True,
        llm_route="subscription",
        **extra,
    )


def _telegram_settings(**extra) -> Settings:
    return Settings(
        execution_mode="CONTROLLED_ACCOUNT_TEST",
        public_actions_enabled=True,
        notification_transport="telegram",
        **extra,
    )


def _qualify(
    db: Database,
    *,
    provider: str,
    configuration_hash: str,
    qualified_at: datetime,
    expires_at: datetime,
    evidence: str = "A0-LIVE-REPORT.md",
) -> None:
    with db.transaction() as tx:
        tx.execute(
            "INSERT INTO provider_qualifications (id, provider, configuration_hash, "
            "evidence_ref, qualified_at, expires_at) VALUES (%s, %s, %s, %s, %s, %s)",
            (uuid.uuid4(), provider, configuration_hash, evidence, qualified_at, expires_at),
        )


# --- enablement: what the composition demands a qualification for -------------------------


def test_no_provider_is_enabled_under_offline_settings(db: Database, offline_settings) -> None:
    """With every effect switch off, no provider is enabled and zero rows are the
    correct skeleton state (phase-G §0) — the gate demands nothing."""
    from microdrama.pipeline.production import enabled_providers, qualification_missing

    assert enabled_providers(offline_settings) == ()
    with_offline = offline_settings.model_copy(update={"llm_route": "subscription"})
    # the route alone does not enable the gateway: A0 §5.7 needs the paid effect too
    assert enabled_providers(with_offline) == ()
    assert qualification_missing(db, offline_settings, now=NOW) == []


def test_llm_gateway_and_telegram_enablement_and_config_identity() -> None:
    """The two providers with production forms in this tree, their enablement
    conditions and their configuration-hash inputs (A6c note §4)."""
    from microdrama.pipeline.production import (
        PROVIDER_LLM_GATEWAY,
        PROVIDER_TELEGRAM,
        configuration_hash,
        enabled_providers,
    )

    llm = _llm_settings()
    names = [p.name for p in enabled_providers(llm)]
    assert names == [PROVIDER_LLM_GATEWAY]
    # the effect flag off (or the legacy route) means not enabled — merely disabled
    assert enabled_providers(llm.model_copy(update={"paid_requests_enabled": False})) == ()
    assert enabled_providers(llm.model_copy(update={"llm_route": "legacy"})) == ()

    telegram = _telegram_settings()
    assert [p.name for p in enabled_providers(telegram)] == [PROVIDER_TELEGRAM]
    # the fake transport is not the live provider
    assert enabled_providers(telegram.model_copy(update={"notification_transport": "fake"})) == ()

    # the configuration identity covers the composed parameters that select the
    # provider — a change is a different identity (never silently re-qualified)
    h1 = configuration_hash(PROVIDER_LLM_GATEWAY, llm)
    h2 = configuration_hash(
        PROVIDER_LLM_GATEWAY,
        llm.model_copy(update={"llm_gateway_socket": "/other/gw.sock"}),
    )
    assert h1 != h2 and len(h1) == 64
    t1 = configuration_hash(PROVIDER_TELEGRAM, telegram)
    t2 = configuration_hash(
        PROVIDER_TELEGRAM,
        telegram.model_copy(
            update={"notification_chat_id_path": telegram.notification_chat_id_path.parent / "x"}
        ),
    )
    assert t1 != t2 and len(t1) == 64


# --- the reader: current / expired / missing ----------------------------------------------


def test_current_qualification_passes(db: Database) -> None:
    from microdrama.pipeline.production import (
        PROVIDER_LLM_GATEWAY,
        configuration_hash,
        qualification_missing,
        qualification_status,
    )

    settings = _llm_settings()
    h = configuration_hash(PROVIDER_LLM_GATEWAY, settings)
    _qualify(
        db,
        provider=PROVIDER_LLM_GATEWAY,
        configuration_hash=h,
        qualified_at=NOW - timedelta(days=1),
        expires_at=NOW + timedelta(days=30),
    )
    assert qualification_status(db, PROVIDER_LLM_GATEWAY, h, now=NOW) == "current"
    assert qualification_missing(db, settings, now=NOW) == []


def test_missing_qualification_refused_with_the_named_piece(db: Database) -> None:
    from microdrama.pipeline.production import (
        PROVIDER_LLM_GATEWAY,
        configuration_hash,
        qualification_missing,
        qualification_status,
    )

    settings = _llm_settings()
    h = configuration_hash(PROVIDER_LLM_GATEWAY, settings)
    assert qualification_status(db, PROVIDER_LLM_GATEWAY, h, now=NOW) == "missing"
    missing = qualification_missing(db, settings, now=NOW)
    assert missing == [f"provider {PROVIDER_LLM_GATEWAY}: qualification missing"]


def test_expired_qualification_refused_exactly_like_a_missing_one(db: Database) -> None:
    """A-T15 clause: expired refused. Supersession by insertion: the identity's
    LATEST row governs, so an older still-current row cannot excuse a newer
    expired one."""
    from microdrama.pipeline.production import (
        PROVIDER_LLM_GATEWAY,
        configuration_hash,
        qualification_missing,
        qualification_status,
    )

    settings = _llm_settings()
    h = configuration_hash(PROVIDER_LLM_GATEWAY, settings)
    _qualify(
        db,
        provider=PROVIDER_LLM_GATEWAY,
        configuration_hash=h,
        qualified_at=NOW - timedelta(days=10),
        expires_at=NOW + timedelta(days=90),  # older, still current...
    )
    _qualify(
        db,
        provider=PROVIDER_LLM_GATEWAY,
        configuration_hash=h,
        qualified_at=NOW - timedelta(days=1),
        expires_at=NOW - timedelta(hours=1),  # ...but superseded by an expired row
    )
    assert qualification_status(db, PROVIDER_LLM_GATEWAY, h, now=NOW) == "expired"
    assert qualification_missing(db, settings, now=NOW) == [
        f"provider {PROVIDER_LLM_GATEWAY}: qualification expired"
    ]


def test_boundary_currency_window_is_inclusive_of_qualified_at_exclusive_of_expires_at(
    db: Database,
) -> None:
    from microdrama.pipeline.production import PROVIDER_LLM_GATEWAY, qualification_status

    h = "a" * 64
    _qualify(
        db,
        provider=PROVIDER_LLM_GATEWAY,
        configuration_hash=h,
        qualified_at=NOW,
        expires_at=NOW + timedelta(seconds=1),
    )
    assert qualification_status(db, PROVIDER_LLM_GATEWAY, h, now=NOW) == "current"
    assert qualification_status(db, PROVIDER_LLM_GATEWAY, h, now=NOW + timedelta(seconds=1)) == (
        "expired"
    )


def test_wrong_configuration_hash_is_a_missing_identity(db: Database) -> None:
    """A row bound to a different configuration does not qualify this one: the
    composition changed since the evidence was recorded."""
    from microdrama.pipeline.production import (
        PROVIDER_LLM_GATEWAY,
        configuration_hash,
        qualification_missing,
        qualification_status,
    )

    settings = _llm_settings()
    h = configuration_hash(PROVIDER_LLM_GATEWAY, settings)
    _qualify(
        db,
        provider=PROVIDER_LLM_GATEWAY,
        configuration_hash="e" * 64,  # the qualified configuration, not this one
        qualified_at=NOW - timedelta(days=1),
        expires_at=NOW + timedelta(days=30),
    )
    assert qualification_status(db, PROVIDER_LLM_GATEWAY, h, now=NOW) == "missing"
    assert qualification_missing(db, settings, now=NOW) == [
        f"provider {PROVIDER_LLM_GATEWAY}: qualification missing"
    ]


def test_telegram_uses_the_same_gate(db: Database) -> None:
    from microdrama.pipeline.production import (
        PROVIDER_TELEGRAM,
        configuration_hash,
        qualification_missing,
    )

    settings = _telegram_settings()
    assert qualification_missing(db, settings, now=NOW) == [
        f"provider {PROVIDER_TELEGRAM}: qualification missing"
    ]
    _qualify(
        db,
        provider=PROVIDER_TELEGRAM,
        configuration_hash=configuration_hash(PROVIDER_TELEGRAM, settings),
        qualified_at=NOW - timedelta(hours=1),
        expires_at=NOW + timedelta(days=7),
    )
    assert qualification_missing(db, settings, now=NOW) == []


def test_unenabled_provider_is_merely_disabled_even_with_an_expired_row(db: Database) -> None:
    """The switch-off arm of the matrix (G §3.1 generalises it): a provider the
    composition does not enable is never a startup failure, whatever rows say."""
    from microdrama.pipeline.production import (
        PROVIDER_LLM_GATEWAY,
        configuration_hash,
        enabled_providers,
        qualification_missing,
    )

    settings = _llm_settings()
    h = configuration_hash(PROVIDER_LLM_GATEWAY, settings)
    _qualify(
        db,
        provider=PROVIDER_LLM_GATEWAY,
        configuration_hash=h,
        qualified_at=NOW - timedelta(days=10),
        expires_at=NOW - timedelta(days=1),
    )
    disabled = settings.model_copy(update={"paid_requests_enabled": False})
    assert enabled_providers(disabled) == ()
    assert qualification_missing(db, disabled, now=NOW) == []


# --- the dispatch seam (defense in depth; the A3 D-7 gate shape) ---------------------------


def test_dispatch_blockers_name_an_expired_provider(db: Database) -> None:
    """A row that expired after startup refuses dispatch (A6c note §5.2): the
    same named-piece list, evaluated live on the dispatch transaction."""
    from microdrama.pipeline.production import (
        PROVIDER_LLM_GATEWAY,
        configuration_hash,
        qualification_dispatch_blockers,
    )

    settings = _llm_settings()
    h = configuration_hash(PROVIDER_LLM_GATEWAY, settings)
    with db.transaction(readonly=True) as tx:
        assert qualification_dispatch_blockers(tx, settings, now=NOW) == [
            f"provider {PROVIDER_LLM_GATEWAY}: qualification missing"
        ]
    _qualify(
        db,
        provider=PROVIDER_LLM_GATEWAY,
        configuration_hash=h,
        qualified_at=NOW - timedelta(days=1),
        expires_at=NOW + timedelta(days=30),
    )
    with db.transaction(readonly=True) as tx:
        assert qualification_dispatch_blockers(tx, settings, now=NOW) == []


# --- P3: build_production_world (phase-A §2.7; A6c note §3) --------------------------------


def test_production_world_builds_the_durable_services_and_names_the_absent(
    db: Database, offline_settings, tmp_path
) -> None:
    from microdrama.pipeline.production import build_production_world

    settings = offline_settings.model_copy(update={"object_store_root": tmp_path / "store"})
    world = build_production_world(settings, db)
    assert world.db is db
    # the durable services the four roles share exist…
    for service in (
        world.jobs,
        world.idempotency,
        world.budget,
        world.auth,
        world.review,
        world.v3_decision,
        world.v3_tracks,
        world.v3_amendments,
        world.analytics,
        world.workers_janitor,
        world.limiter,
        world.llm_reconciler,
    ):
        assert service is not None
    # …and what has no production form in this tree is absent and named absent
    assert "research" in world.absent_capabilities
    assert "rendering" in world.absent_capabilities
    assert "publishing_adapters" in world.absent_capabilities
    with pytest.raises(AttributeError):
        _ = world.research  # noqa: B018 - the refusal IS the assertion
    # the serve composition's Services value is wired from the same world
    assert world.services.db is db
    assert world.services.review is world.review


def test_production_world_refuses_an_enabled_provider_without_a_current_row(
    db: Database, tmp_path
) -> None:
    """The startup gate inside the composition (A6c note §5.1): the world itself
    refuses to build — no role can serve around a missing qualification."""
    from microdrama.pipeline.production import ProductionStartupRefused, build_production_world

    settings = _telegram_settings(object_store_root=tmp_path / "store")
    with pytest.raises(ProductionStartupRefused) as refused:
        build_production_world(settings, db)
    assert refused.value.pieces == ["provider telegram: qualification missing"]


def test_production_world_runs_the_qualification_gate_with_a_current_row(
    db: Database, tmp_path
) -> None:
    from microdrama.pipeline.production import (
        PROVIDER_TELEGRAM,
        build_production_world,
        configuration_hash,
    )

    settings = _telegram_settings(object_store_root=tmp_path / "store")
    _qualify(
        db,
        provider=PROVIDER_TELEGRAM,
        configuration_hash=configuration_hash(PROVIDER_TELEGRAM, settings),
        qualified_at=datetime.now(UTC) - timedelta(hours=1),
        expires_at=datetime.now(UTC) + timedelta(days=7),
    )
    world = build_production_world(settings, db)  # the real clock is inside the window
    assert world.settings is settings


# --- P3: role dependencies (spec §9.2.2–9.2.3) ---------------------------------------------


def test_role_dependency_matrix(db: Database, offline_settings, tmp_path) -> None:
    """The matrix per role (A6c note §2): the store is serve/worker only, the
    gateway is worker only and only when LlmStep is enabled, and neither is a
    scheduler or sender dependency."""
    from microdrama.pipeline.production import check_role_dependencies

    store = tmp_path / "store"
    store.mkdir()
    present = offline_settings.model_copy(update={"object_store_root": store})
    assert check_role_dependencies(db, present, role="serve") == []
    assert check_role_dependencies(db, present, role="worker") == []
    assert check_role_dependencies(db, present, role="scheduler") == []
    assert check_role_dependencies(db, present, role="sender") == []

    missing_store = offline_settings.model_copy(update={"object_store_root": tmp_path / "nope"})
    for role in ("serve", "worker"):
        pieces = check_role_dependencies(db, missing_store, role=role)
        assert len(pieces) == 1 and pieces[0].startswith("object store root")
    # the scheduler/sender never depend on the object store
    assert check_role_dependencies(db, missing_store, role="scheduler") == []
    assert check_role_dependencies(db, missing_store, role="sender") == []

    # the gateway: a worker piece only when LlmStep is enabled (A0 §5.7), and
    # never a serve piece
    llm = _llm_settings(object_store_root=store)
    worker_pieces = check_role_dependencies(db, llm, role="worker")
    assert len(worker_pieces) == 1 and worker_pieces[0].startswith("llm gateway")
    assert check_role_dependencies(db, llm, role="serve") == []
    assert check_role_dependencies(db, llm, role="scheduler") == []


def _fresh_stale_db(server_dsn: str) -> str:
    import psycopg

    from microdrama.persistence import migrate

    name = f"md_a6c_{uuid.uuid4().hex[:10]}"
    with psycopg.connect(server_dsn, autocommit=True) as conn:
        conn.execute(f'CREATE DATABASE "{name}"')
    dsn = psycopg.conninfo.make_conninfo(server_dsn, dbname=name)
    migrate(dsn, target="0036")
    return dsn


def test_migrations_head_check_names_missing_versions(db_dsn: str, tmp_path) -> None:
    store = tmp_path / "store"
    store.mkdir()
    dsn = _fresh_stale_db(db_dsn)
    code, out, err = _run(
        "microdrama.api.worker",
        dsn,
        str(store),
        "--composition",
        "production",
        "--once",
        env_extra={"MICRODRAMA_SKIP_MIGRATE": "1"},
    )
    assert code == 2
    assert "migrations not at head" in err
    assert "0060" in err, "the missing versions are named"


# --- P3: the serve and worker entry points (subprocess; the _boot pattern) ------------------


def test_worker_production_boots_and_drains_to_idle(db_dsn, tmp_path) -> None:
    from microdrama.persistence import migrate

    migrate(db_dsn)
    store = tmp_path / "store"
    store.mkdir()
    code, out, err = _run(
        "microdrama.api.worker", db_dsn, str(store), "--composition", "production", "--once"
    )
    assert code == 0, err
    report = json.loads(out.strip().splitlines()[-1])
    assert report["worker"] == "production-worker"
    assert report["mode"] == "OFFLINE_MOCK"  # honest skeleton: nothing enabled


def test_worker_production_refuses_the_test_world_seam(db_dsn, tmp_path) -> None:
    """Phase-A §2.7: production never reads the test seam — and says so loudly
    instead of silently ignoring it."""
    from microdrama.persistence import migrate

    migrate(db_dsn)
    store = tmp_path / "store"
    store.mkdir()
    code, out, err = _run(
        "microdrama.api.worker",
        db_dsn,
        str(store),
        "--composition",
        "production",
        "--once",
        env_extra={"MICRODRAMA_TEST_WORKER_WORLD": "microdrama.testing.worker_children:factory"},
    )
    assert code == 2
    assert "MICRODRAMA_TEST_WORKER_WORLD" in err
    assert "refused" in err


def test_worker_production_fails_closed_per_dependency(db_dsn, tmp_path) -> None:
    from microdrama.persistence import migrate

    migrate(db_dsn)
    store = tmp_path / "store"
    store.mkdir()
    # the object store is missing: named, exit 2
    code, out, err = _run(
        "microdrama.api.worker",
        db_dsn,
        str(tmp_path / "nope"),
        "--composition",
        "production",
        "--once",
    )
    assert code == 2
    assert "object store root" in err
    # the database is unreachable: named, exit 2
    code, out, err = _run(
        "microdrama.api.worker",
        "postgresql://nobody@127.0.0.1:1/nothing",
        str(store),
        "--composition",
        "production",
        "--once",
    )
    assert code == 2
    assert "database unreachable" in err


def test_worker_production_gateway_dependency_only_when_llm_is_enabled(db_dsn, tmp_path) -> None:
    from microdrama.persistence import migrate

    migrate(db_dsn)
    store = tmp_path / "store"
    store.mkdir()
    llm_env = {
        "MICRODRAMA_EXECUTION_MODE": "PAID_BENCHMARK",
        "MICRODRAMA_PAID_REQUESTS_ENABLED": "true",
        "MICRODRAMA_LLM_ROUTE": "subscription",
    }
    code, out, err = _run(
        "microdrama.api.worker",
        db_dsn,
        str(store),
        "--composition",
        "production",
        "--once",
        env_extra=llm_env,
    )
    assert code == 2
    assert "llm gateway" in err, "the gateway is a worker startup dependency when LlmStep is on"


def test_serve_production_fails_closed_on_dependencies(db_dsn, tmp_path) -> None:
    from microdrama.persistence import migrate

    migrate(db_dsn)
    store = tmp_path / "store"
    store.mkdir()
    code, out, err = _run(
        "microdrama.api.serve",
        db_dsn,
        str(tmp_path / "nope"),
        "serve",
        "--composition",
        "production",
    )
    assert code == 2
    assert "object store root" in err
    code, out, err = _run(
        "microdrama.api.serve",
        "postgresql://nobody@127.0.0.1:1/nothing",
        str(store),
        "serve",
        "--composition",
        "production",
    )
    assert code == 2
    assert "database unreachable" in err


def test_serve_production_serves_the_shell_app(db: Database, offline_settings, tmp_path) -> None:
    from fastapi.testclient import TestClient

    from microdrama.api.app import create_app
    from microdrama.pipeline.production import build_production_world, production_components

    settings = offline_settings.model_copy(update={"object_store_root": tmp_path / "store"})
    world = build_production_world(settings, db)
    _boot_scheduler_ticks(db, age_s=30)  # P5: readiness consumes scheduler freshness
    client = TestClient(create_app(production_components(world)), raise_server_exceptions=False)
    health = client.get("/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"
    ready = client.get("/ready")
    assert ready.status_code == 200
    assert ready.json()["ready"] is True


# --- P3: staging is unchanged (no-flag paths byte-identical in behaviour) --------------------


def test_worker_without_the_flag_still_runs_the_staging_test_world(db_dsn, db, tmp_path) -> None:
    """The A-T8 lanes behaviour on the no-flag path: the test seam is honoured
    exactly as before (this is staging, OFFLINE_MOCK)."""
    from microdrama.persistence import migrate
    from microdrama.testing import worker_children

    migrate(db_dsn)
    worker_children.install_test_job_types()
    code, out, err = _run(
        "microdrama.api.worker",
        db_dsn,
        str(tmp_path / "store"),
        "--once",
        env_extra={"MICRODRAMA_TEST_WORKER_WORLD": "microdrama.testing.worker_children:factory"},
    )
    assert code == 0, err
    report = json.loads(out.strip().splitlines()[-1])
    assert report["worker"] == "staging-worker"


def test_serve_without_the_flag_keeps_the_staging_guard(monkeypatch, tmp_path) -> None:
    from microdrama.api import serve

    monkeypatch.setenv("MICRODRAMA_DATABASE_URL", "postgresql://x/y")
    monkeypatch.setenv("MICRODRAMA_OBJECT_STORE_ROOT", str(tmp_path))
    monkeypatch.setenv("MICRODRAMA_EXECUTION_MODE", "PAID_BENCHMARK")
    with pytest.raises(SystemExit) as caught:
        serve.main(["serve"])
    assert caught.value.code == 2
    # and the flag's own parsing: an unknown composition is a usage error
    with pytest.raises(SystemExit) as caught:
        serve.main(["--composition", "staging", "serve"])
    assert caught.value.code == 2


# --- P4: the scheduler role (spec §9.2.1–9.2.2: DB + head only; never its own health) --------


def test_scheduler_production_cold_boot_without_its_own_health(db_dsn, tmp_path) -> None:
    """A-T15: the loneliest cold boot still fires — no scheduler_ticks row, stale
    ticks and absent metrics can never refuse the scheduler's startup. The
    scheduler also has NO object-store dependency (no root configured)."""
    from microdrama.persistence import migrate

    migrate(db_dsn)
    # a stale successful tick from two days ago: health is unhealthy, startup does not care
    import psycopg

    with psycopg.connect(db_dsn) as conn:
        conn.execute(
            "INSERT INTO scheduler_ticks (id, started_at, finished_at, host, pid, status) "
            "VALUES (%s, now() - interval '2 days', now() - interval '2 days', 'a6c-host', 42, "
            "'SUCCEEDED')",
            (uuid.uuid4(),),
        )
    env = {"MICRODRAMA_EXECUTION_MODE": "OFFLINE_MOCK"}
    child = subprocess.Popen(  # noqa: S603 - fixed argv, test-owned interpreter
        [sys.executable, "-m", "microdrama.scheduling", "--composition", "production"],
        env=_child_env(db_dsn, str(tmp_path / "unused"), **env),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    out, err = child.communicate(timeout=90)
    assert child.returncode == 0, err
    report = json.loads(out.strip().splitlines()[-1])
    assert report["errors"] == []
    with psycopg.connect(db_dsn) as conn:
        status = conn.execute(
            "SELECT status FROM scheduler_ticks ORDER BY started_at DESC LIMIT 1"
        ).fetchone()[0]
    assert status == "SUCCEEDED"


def test_scheduler_production_fails_closed_on_head(db_dsn, tmp_path) -> None:
    dsn = _fresh_stale_db(db_dsn)
    code, out, err = _run(
        "microdrama.scheduling",
        dsn,
        str(tmp_path / "unused"),
        "--composition",
        "production",
        env_extra={"MICRODRAMA_SKIP_MIGRATE": "1"},
    )
    assert code == 2
    assert "migrations not at head" in err


def test_scheduler_no_flag_path_is_unchanged(db_dsn, tmp_path) -> None:
    """The no-flag path keeps today's shape: one-shot, the offline world build,
    `fire()` with no restriction — the staging composition."""
    from microdrama.persistence import migrate

    migrate(db_dsn)
    code, out, err = _run("microdrama.scheduling", db_dsn, str(tmp_path / "store"))
    assert code == 0, err
    report = json.loads(out.strip().splitlines()[-1])
    assert report["errors"] == []


def test_scheduler_production_fires_only_the_durable_trigger_set() -> None:
    """The production selection (A6c note §3): the registry is untouched; the
    composition fires every catalog trigger except the render/GPU-provider-bound
    ones (absent until D)."""
    from microdrama.pipeline.production import production_triggers
    from microdrama.scheduling.registry import default_catalog

    catalog_ids = {s.schedule_id for s in default_catalog().schedules}
    excluded = catalog_ids - set(production_triggers())
    assert excluded == {"w05-render-dispatch", "w05-render-poll", "w12-gpu-janitor"}
    assert "v3-daily-summary" in production_triggers()
    assert "llm-reconciler" in production_triggers()


# --- P4: the sender role (A6a's explicit A6c hook, replaced) --------------------------------


def test_sender_production_runs_with_the_fake_transport_under_offline_env(db_dsn, tmp_path) -> None:
    """The production sender wiring under the offline env: the fake transport is
    selected (no provider enabled), no credential read, no network — one tick."""
    from microdrama.persistence import migrate

    migrate(db_dsn)
    token = tmp_path / "token"  # deliberately absent: nothing may read it
    code, out, err = _run(
        "microdrama.notifications",
        db_dsn,
        str(tmp_path / "unused"),
        "--composition",
        "production",
        "--once",
        env_extra={
            "MICRODRAMA_NOTIFICATION_TOKEN_PATH": str(token),
            "MICRODRAMA_NOTIFICATION_CHAT_ID_PATH": str(tmp_path / "chat"),
        },
    )
    assert code == 0, err
    assert not token.exists()


def test_sender_production_fails_closed_on_head(db_dsn, tmp_path) -> None:
    dsn = _fresh_stale_db(db_dsn)
    code, out, err = _run(
        "microdrama.notifications",
        dsn,
        str(tmp_path / "unused"),
        "--composition",
        "production",
        "--once",
        env_extra={"MICRODRAMA_SKIP_MIGRATE": "1"},
    )
    assert code == 2
    assert "migrations not at head" in err


def test_sender_production_telegram_refuses_without_a_qualification(db_dsn, tmp_path) -> None:
    """The live transport is an enabled provider: the credential pre-check
    passes (files exist), then the qualification gate refuses by name."""
    from microdrama.persistence import migrate

    migrate(db_dsn)
    token = tmp_path / "token"
    token.write_text("test-token\n")
    chat = tmp_path / "chat"
    chat.write_text("100\n")
    code, out, err = _run(
        "microdrama.notifications",
        db_dsn,
        str(tmp_path / "unused"),
        "--composition",
        "production",
        "--once",
        env_extra={
            "MICRODRAMA_EXECUTION_MODE": "CONTROLLED_ACCOUNT_TEST",
            "MICRODRAMA_PUBLIC_ACTIONS_ENABLED": "true",
            "MICRODRAMA_NOTIFICATION_TRANSPORT": "telegram",
            "MICRODRAMA_NOTIFICATION_TOKEN_PATH": str(token),
            "MICRODRAMA_NOTIFICATION_CHAT_ID_PATH": str(chat),
        },
    )
    assert code == 2
    assert "provider telegram: qualification missing" in err


def test_sender_production_telegram_runs_with_a_current_qualification(db_dsn, tmp_path) -> None:
    from microdrama.config import Settings
    from microdrama.persistence import migrate
    from microdrama.pipeline.production import (
        PROVIDER_TELEGRAM,
        configuration_hash,
    )

    migrate(db_dsn)
    token = tmp_path / "token"
    token.write_text("test-token\n")
    chat = tmp_path / "chat"
    chat.write_text("100\n")
    env = {
        "MICRODRAMA_EXECUTION_MODE": "CONTROLLED_ACCOUNT_TEST",
        "MICRODRAMA_PUBLIC_ACTIONS_ENABLED": "true",
        "MICRODRAMA_NOTIFICATION_TRANSPORT": "telegram",
        "MICRODRAMA_NOTIFICATION_TOKEN_PATH": str(token),
        "MICRODRAMA_NOTIFICATION_CHAT_ID_PATH": str(chat),
    }
    settings = Settings.from_env(_child_env(db_dsn, str(tmp_path), **env))
    seed_db = Database(db_dsn).open()
    try:
        _qualify(
            seed_db,
            provider=PROVIDER_TELEGRAM,
            configuration_hash=configuration_hash(PROVIDER_TELEGRAM, settings),
            qualified_at=datetime.now(UTC) - timedelta(hours=1),
            expires_at=datetime.now(UTC) + timedelta(days=7),
        )
    finally:
        seed_db.close()
    # no intents exist, so the live transport is never dialled
    code, out, err = _run(
        "microdrama.notifications",
        db_dsn,
        str(tmp_path / "unused"),
        "--composition",
        "production",
        "--once",
        env_extra=env,
    )
    assert code == 0, err


def test_sender_no_flag_path_is_unchanged(db_dsn, tmp_path) -> None:
    from microdrama.persistence import migrate

    migrate(db_dsn)
    code, out, err = _run("microdrama.notifications", db_dsn, str(tmp_path / "unused"), "--once")
    assert code == 0, err


# --- P4: the sender's dispatch seam (QualifiedTransport) ------------------------------------


class _StubTransport:
    def __init__(self) -> None:
        self.sent: list[str] = []

    def send(self, text: str, deep_link: str, *, possible_duplicate: bool = False):
        from microdrama.notifications.transport import delivered

        self.sent.append(text)
        return delivered(1)


def test_qualified_transport_sends_only_while_the_row_is_current(db: Database, tmp_path) -> None:
    """Defense in depth (A6c note §5.2): the send-time re-check refuses the
    attempt when the row expires after startup — nothing is sent (the inner
    transport is never called), and the refusal is the transport contract's
    NOT_SENT (retryable), never an exception the sender would classify
    AMBIGUOUS."""
    from microdrama.pipeline.production import (
        PROVIDER_TELEGRAM,
        QualifiedTransport,
        configuration_hash,
    )

    settings = _telegram_settings(
        notification_token_path=tmp_path / "token",
        notification_chat_id_path=tmp_path / "chat",
    )
    h = configuration_hash(PROVIDER_TELEGRAM, settings)
    _qualify(
        db,
        provider=PROVIDER_TELEGRAM,
        configuration_hash=h,
        qualified_at=NOW - timedelta(days=1),
        expires_at=NOW + timedelta(days=30),
    )
    stub = _StubTransport()
    now = {"at": NOW}
    wrapped = QualifiedTransport(db, settings, stub, now_fn=lambda: now["at"])
    assert wrapped.send("hello", "https://x").kind == "DELIVERED"
    assert stub.sent == ["hello"]
    # time passes the row's expiry after startup: the send is refused NOT_SENT
    now["at"] = NOW + timedelta(days=31)
    outcome = wrapped.send("again", "https://x")
    assert outcome.kind == "NOT_SENT"
    assert outcome.retry_after_seconds is not None
    assert outcome.error_kind == "QUALIFICATION_EXPIRED"
    assert stub.sent == ["hello"], "the refused send never reached the transport"


# --- P5: serve readiness consumes scheduler freshness (A6b OQ-2; spec §9.2.2) ----------------


def _boot_scheduler_ticks(db: Database, *, status: str = "SUCCEEDED", age_s: int = 30) -> None:
    from datetime import timedelta

    finished = datetime.now(UTC) - timedelta(seconds=age_s)
    with db.transaction() as tx:
        tx.execute(
            "INSERT INTO scheduler_ticks (id, started_at, finished_at, host, pid, status) "
            "VALUES (%s, %s, %s, 'a6c-host', 42, %s)",
            (uuid.uuid4(), finished, finished, status),
        )


def test_production_readiness_reports_scheduler_freshness(
    db: Database, offline_settings, tmp_path
) -> None:
    from fastapi.testclient import TestClient

    from microdrama.api.app import create_app
    from microdrama.pipeline.production import build_production_world, production_components

    settings = offline_settings.model_copy(update={"object_store_root": tmp_path / "store"})
    world = build_production_world(settings, db)
    client = TestClient(create_app(production_components(world)), raise_server_exceptions=False)

    # cold: no SUCCEEDED tick at all → scheduler UNAVAILABLE, ready 503
    ready = client.get("/ready")
    assert ready.status_code == 503
    body = ready.json()
    assert body["scheduler"] == "UNAVAILABLE"
    assert body["ready"] is False

    # a fresh SUCCEEDED tick within 3 × the interval (default 60 s) → OK, ready.
    # (A stale-last-tick case cannot be appended after a fresh one — health reads
    # max(finished_at) — the window semantics are A6b's own metrics tests'.)
    _boot_scheduler_ticks(db, age_s=30)
    ready = client.get("/ready")
    assert ready.status_code == 200
    body = ready.json()
    assert body["scheduler"] == "OK"
    assert body["ready"] is True


def test_staging_readiness_never_reports_or_blocks_on_scheduler(db: Database, tmp_path) -> None:
    """The other end of §9.2.2's rule: staging wires no scheduler probe, so the
    component reads NOT_CONFIGURED and readiness ignores it entirely — no tick
    rows exist and staging /ready is unaffected."""
    from fastapi.testclient import TestClient

    from microdrama.api.app import create_app
    from microdrama.api.compose import build_components, build_services
    from microdrama.config import Settings
    from microdrama.contracts.routes import ComponentState

    services = build_services(Settings(object_store_root=tmp_path / "store"), db)
    components = build_components(services, queue_probe=lambda: ComponentState.OK)
    client = TestClient(create_app(components), raise_server_exceptions=False)
    ready = client.get("/ready")
    assert ready.status_code == 200
    body = ready.json()
    assert body["scheduler"] == "NOT_CONFIGURED"
    assert body["ready"] is True


# --- A6c fix round: the four BLOCKING review findings -----------------------------------------


def _intent_row(db: Database, event_id) -> dict:
    with db.transaction(readonly=True) as tx:
        return dict(
            tx.fetchone("SELECT * FROM notification_intents WHERE event_id=%s", (event_id,))
        )


def test_production_worker_claims_only_queues_its_handlers_cover(
    db: Database, offline_settings, tmp_path
) -> None:
    """[BLOCKING fix] The composed queue claim is filtered by the handler map's
    coverage: with A6c's empty declared set (C/D/F register theirs later) the
    production worker claims NO queue — an existing job on any of the three
    queues (including one the production scheduler enqueues) stays QUEUED,
    never fails NO_HANDLER."""
    from microdrama.contracts.jobs import CommunityEventRef, PlatformPostRef
    from microdrama.pipeline.production import build_production_world
    from microdrama.workers.runtime import counting_handler

    settings = offline_settings.model_copy(update={"object_store_root": tmp_path / "store"})
    world = build_production_world(settings, db)
    with db.transaction() as tx:
        world.jobs.enqueue(
            tx,
            job_type="publish.poll_status",
            semantic_key="a6c-fix:unhandled",
            payload=PlatformPostRef(platform_post_id=uuid.uuid4()),
        )
    # the composition's declared set: empty — nothing is claimable
    runtime = world.runtime()
    cycle = runtime.run_cycle()
    assert cycle.reports == (), "an empty handler map must claim no queue at all"
    with db.transaction(readonly=True) as tx:
        status = tx.fetchval("SELECT status FROM jobs WHERE semantic_key='a6c-fix:unhandled'")
    assert status == "QUEUED", "the unhandled job stays pending, never NO_HANDLER"

    # a handler for one queue's type claims exactly that queue — the other
    # queues' jobs stay pending for the deployment that can run them
    with db.transaction() as tx:
        world.jobs.enqueue(
            tx,
            job_type="community.ingest_event",
            semantic_key="a6c-fix:covered",
            payload=CommunityEventRef(community_event_id=uuid.uuid4()),
        )
    covered = world.runtime({"community.ingest_event": counting_handler({}, "ingest")})
    report = covered.run_cycle()
    assert [(r.job_type, r.action) for r in report.reports] == [
        ("community.ingest_event", "EXECUTED")
    ]
    with db.transaction(readonly=True) as tx:
        status = tx.fetchval("SELECT status FROM jobs WHERE semantic_key='a6c-fix:unhandled'")
    assert status == "QUEUED"


def test_qualification_refusal_at_send_is_not_sent_retryable_never_dead_letter(
    db: Database, tmp_path
) -> None:
    """[BLOCKING fix] The send-time qualification refusal is the transport
    contract's NOT_SENT (definitely nothing was sent): two refusals leave the
    intent PENDING — the dead-letter path is for real ambiguity, never for a
    pre-send refusal — and the notification delivers after requalification."""
    from microdrama.contracts.examples import gate_waiting_payload
    from microdrama.core.clock import SystemClock, UuidIds
    from microdrama.core.events import OutboxDispatcher, append_event
    from microdrama.notifications import DramaboxBotHandler
    from microdrama.notifications.sender import NotificationSender
    from microdrama.notifications.transport import FakeTelegramTransport, delivered
    from microdrama.pipeline.production import (
        PROVIDER_TELEGRAM,
        QualifiedTransport,
        configuration_hash,
    )

    settings = _telegram_settings(
        notification_token_path=tmp_path / "token",
        notification_chat_id_path=tmp_path / "chat",
    )
    h = configuration_hash(PROVIDER_TELEGRAM, settings)
    _qualify(
        db,
        provider=PROVIDER_TELEGRAM,
        configuration_hash=h,
        qualified_at=NOW - timedelta(days=1),
        expires_at=NOW + timedelta(hours=1),
    )
    # one PENDING intent through the real outbox fanout (the A6a pattern)
    with db.transaction() as tx:
        event = append_event(
            tx,
            aggregate_type="season",
            aggregate_id=uuid.uuid4(),
            event_type="gate.waiting",
            payload=gate_waiting_payload().model_dump(mode="json")
            | {"activation_id": str(uuid.uuid4())},
            correlation_id=uuid.uuid4(),
            occurred_at=NOW,
        )
    OutboxDispatcher(
        db, transport="a6c-fix", publish=lambda e: None, handlers=(DramaboxBotHandler(),)
    ).dispatch_pending()

    inner = FakeTelegramTransport([delivered(7)])
    gate_now = {"at": NOW + timedelta(hours=2)}  # past the row's expiry
    transport = QualifiedTransport(db, settings, inner, now_fn=lambda: gate_now["at"])
    sender = NotificationSender(
        db, transport=transport, clock=SystemClock(), ids=UuidIds(), claim_visibility_s=60
    )

    t0 = NOW + timedelta(hours=2)
    sender.tick(t0)  # refusal 1
    sender.tick(t0 + timedelta(seconds=60))  # refusal 2 — dead-lettered before the fix
    row = _intent_row(db, event.event_id)
    assert row["state"] == "PENDING", "a pre-send refusal is retryable, never terminal"
    assert row["dead_letter_reason"] is None
    assert inner.sent == [], "nothing ever reached the transport while refused"

    # requalification (a later, current row): the next tick delivers
    _qualify(
        db,
        provider=PROVIDER_TELEGRAM,
        configuration_hash=h,
        qualified_at=t0,
        expires_at=NOW + timedelta(days=30),
    )
    sender.tick(t0 + timedelta(seconds=120))
    row = _intent_row(db, event.event_id)
    assert row["state"] == "DELIVERED"
    assert len(inner.sent) == 1


def test_a_refusal_held_past_the_whole_attempt_budget_never_dead_letters_the_intent(
    db: Database, tmp_path
) -> None:
    """[BLOCKING fix, check round 2] A qualification refusal resolves no outcome
    budget: eight refusals at the 60-second cadence — the entire default attempt
    window — leave the intent PENDING with attempts_used untouched (the refusal
    rows are recorded as NOT_SENT, but none of them counts), and requalification
    delivers. Before the fix the eighth refusal dead-lettered the unsent intent
    ATTEMPTS_EXHAUSTED, so a requalified provider could never deliver it."""
    from microdrama.contracts.examples import gate_waiting_payload
    from microdrama.core.clock import SystemClock, UuidIds
    from microdrama.core.events import OutboxDispatcher, append_event
    from microdrama.notifications import DramaboxBotHandler
    from microdrama.notifications.sender import NotificationSender
    from microdrama.notifications.transport import FakeTelegramTransport, delivered
    from microdrama.pipeline.production import (
        PROVIDER_TELEGRAM,
        QUALIFICATION_RETRY_AFTER_S,
        QualifiedTransport,
        configuration_hash,
    )

    settings = _telegram_settings(
        notification_token_path=tmp_path / "token",
        notification_chat_id_path=tmp_path / "chat",
    )
    h = configuration_hash(PROVIDER_TELEGRAM, settings)
    _qualify(
        db,
        provider=PROVIDER_TELEGRAM,
        configuration_hash=h,
        qualified_at=NOW - timedelta(days=1),
        expires_at=NOW + timedelta(hours=1),
    )
    with db.transaction() as tx:
        event = append_event(
            tx,
            aggregate_type="season",
            aggregate_id=uuid.uuid4(),
            event_type="gate.waiting",
            payload=gate_waiting_payload().model_dump(mode="json")
            | {"activation_id": str(uuid.uuid4())},
            correlation_id=uuid.uuid4(),
            occurred_at=NOW,
        )
    OutboxDispatcher(
        db, transport="a6c-fix", publish=lambda e: None, handlers=(DramaboxBotHandler(),)
    ).dispatch_pending()

    inner = FakeTelegramTransport([delivered(7)])
    gate_now = {"at": NOW + timedelta(hours=2)}  # past the row's expiry
    transport = QualifiedTransport(db, settings, inner, now_fn=lambda: gate_now["at"])
    sender = NotificationSender(
        db, transport=transport, clock=SystemClock(), ids=UuidIds(), claim_visibility_s=60
    )

    t0 = NOW + timedelta(hours=2)
    for i in range(8):  # the whole default budget: 8 attempts at 60 s ≈ 7 minutes refused
        moment = t0 + timedelta(seconds=60 * i)
        gate_now["at"] = moment
        sender.tick(moment)
    row = _intent_row(db, event.event_id)
    assert row["state"] == "PENDING", "a refusal never dead-letters the intent"
    assert row["dead_letter_reason"] is None
    assert row["attempts_used"] == 0, "a refusal consumes no delivery attempt"
    with db.transaction(readonly=True) as tx:
        refusal_rows = [
            dict(r)
            for r in tx.fetchall(
                "SELECT a.* FROM notification_attempts a JOIN notification_intents i "
                "ON i.id=a.intent_id WHERE i.event_id=%s ORDER BY a.attempt_no",
                (event.event_id,),
            )
        ]
    assert len(refusal_rows) == 8, "every refusal stays visible in the attempt history"
    assert all(
        r["state"] == "NOT_SENT" and r["error_kind"] == "QUALIFICATION_EXPIRED"
        for r in refusal_rows
    )
    assert inner.sent == [], "nothing ever reached the transport while refused"
    assert refusal_rows[0]["retry_after_seconds"] == QUALIFICATION_RETRY_AFTER_S

    # requalification (a later, current row): the next tick delivers
    _qualify(
        db,
        provider=PROVIDER_TELEGRAM,
        configuration_hash=h,
        qualified_at=t0,
        expires_at=NOW + timedelta(days=30),
    )
    gate_now["at"] = t0 + timedelta(seconds=540)
    result = sender.tick(gate_now["at"])
    assert result.sent == 1
    row = _intent_row(db, event.event_id)
    assert row["state"] == "DELIVERED"
    assert len(inner.sent) == 1


def test_skip_migrate_head_check_refuses_unknown_and_changed_migrations(
    db: Database, db_dsn: str, offline_settings, tmp_path
) -> None:
    """[BLOCKING fix] MICRODRAMA_SKIP_MIGRATE=1 skips apply, never verification:
    an applied version this code does not know (a newer schema) and an applied
    migration whose checksum no longer matches the code's bytes are both named
    refusals — a role never starts against an incompatible schema."""
    from microdrama.persistence.db import Database as Db
    from microdrama.pipeline.production import check_role_dependencies

    store = tmp_path / "store"
    store.mkdir()
    settings = offline_settings.model_copy(update={"object_store_root": store})
    assert check_role_dependencies(db, settings, role="worker") == []  # the head baseline

    # a newer schema: an applied version this code does not know
    with db.transaction() as tx:
        tx.execute(
            "INSERT INTO schema_migrations (version, name, checksum) "
            "VALUES ('0099', 'from_newer_code', %s)",
            ("f" * 64,),
        )
    pieces = check_role_dependencies(db, settings, role="worker")
    assert len(pieces) == 1
    assert "migrations not at head" in pieces[0]
    assert "unknown to this code: 0099" in pieces[0]

    # an applied checksum that no longer matches: 0040 is known to this code but
    # unapplied in a 0036 database, so the append-only INSERT records it with a
    # checksum from different bytes (schema_migrations rows are never updated)
    stale_dsn = _fresh_stale_db(db_dsn)
    stale_db = Db(stale_dsn).open()
    try:
        with stale_db.transaction() as tx:
            tx.execute(
                "INSERT INTO schema_migrations (version, name, checksum) "
                "VALUES ('0040', 'v3_notifications', %s)",
                ("d" * 64,),
            )
        pieces = check_role_dependencies(stale_db, settings, role="worker")
    finally:
        stale_db.close()
    assert len(pieces) == 1
    assert "migrations not at head" in pieces[0]
    assert "changed checksums: 0040" in pieces[0]
    assert "missing 0050, 0060" in pieces[0]


def test_production_refuses_an_enabled_gateway_without_the_expected_policy_identity(
    db: Database, tmp_path
) -> None:
    """[BLOCKING fix] A0 §5.7's gate is gateway health WITH the expected policy
    identity: the lenient None pin would pass any healthy-but-changed gateway
    while the qualification hash sits still — the composition refuses to build
    and the worker's startup names the piece, even with a current row."""
    from microdrama.pipeline.production import (
        PROVIDER_LLM_GATEWAY,
        ProductionStartupRefused,
        build_production_world,
        check_role_dependencies,
        configuration_hash,
    )

    settings = _llm_settings(object_store_root=tmp_path / "store")  # the pin defaults to None
    # a current row over the unpinned identity: the qualification gate alone
    # must not excuse the missing pin
    _qualify(
        db,
        provider=PROVIDER_LLM_GATEWAY,
        configuration_hash=configuration_hash(PROVIDER_LLM_GATEWAY, settings),
        qualified_at=NOW - timedelta(days=1),
        expires_at=NOW + timedelta(days=30),
    )
    with pytest.raises(ProductionStartupRefused) as refused:
        build_production_world(settings, db)
    assert any("llm_expected_policy_identity" in p for p in refused.value.pieces)
    pieces = check_role_dependencies(db, settings, role="worker")
    assert len(pieces) == 1 and "llm_expected_policy_identity" in pieces[0]
    # a pinned configuration is refused only by the gateway's own health piece
    pinned = settings.model_copy(update={"llm_expected_policy_identity": "sha256:abc"})
    pieces = check_role_dependencies(db, pinned, role="worker")
    assert len(pieces) == 1 and "llm_expected_policy_identity" not in pieces[0]

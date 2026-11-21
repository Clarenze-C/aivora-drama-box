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

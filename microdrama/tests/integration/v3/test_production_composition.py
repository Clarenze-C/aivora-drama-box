"""A-T15 qualification cases (A6c §5): the provider qualification gate.

The reader's semantics (identity = provider + configuration hash; currency =
qualified_at <= now < expires_at on the identity's greatest (qualified_at, id)
row — supersession by insertion), its composition with the enablement
definitions (A0 §5.7's route/effect conditions for the gateway, A6a's Settings
validator for telegram), and the named-piece failure shape shared by startup
and the dispatch seam.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

import pytest

from microdrama.config import Settings
from microdrama.persistence.db import Database

pytestmark = pytest.mark.db

NOW = datetime(2026, 11, 21, 12, 0, tzinfo=UTC)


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

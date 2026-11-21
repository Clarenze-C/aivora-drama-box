"""The production composition (A6c; phase-A §9.2, §2.7; A0 §5.7).

``build_production_world`` (P3) and the provider qualification gate live here.
The production world composes the durable services the four roles (serve,
worker, scheduler, sender) share over the real database: no fake-provider
world, no test-handler injection, and no provider enabled without a current
qualification. What has no production form in this tree (V3 production
selectors, the C/D/F adapters) is simply absent and named absent — never faked.

The qualification gate composes with — never replaces — the existing gates:
A0's ``require_effect``/route/gateway gate and A6a's Settings validator keep
running first and stay untouched, and the qualification rows add the
operator-approved evidence layer on top (spec §9.2.4). Locks: none —
qualification reads are plain readonly queries and the composition checks run
before any transaction that takes LOCK-ORDER v1.3 ranks (factmap §6 A6c row).
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from typing import Any, Literal

from microdrama.config import Settings
from microdrama.contracts.enums import EffectKind
from microdrama.persistence.db import Database

#: The two providers with production forms in this tree (A6c note §4). Every
#: other provider's production adapter is C/D/F's and is absent here.
PROVIDER_LLM_GATEWAY = "llm-gateway"
PROVIDER_TELEGRAM = "telegram"

QualificationStatus = Literal["current", "expired", "missing"]


def llm_gateway_enabled(settings: Settings) -> bool:
    """A0 §5.7 conditions 1–2 select the gateway into the composition (health
    is the worker role's startup check, checked through the same §5.7 gate)."""
    return settings.effect_allowed(EffectKind.PAID_REQUEST) and settings.llm_route == "subscription"


def telegram_enabled(settings: Settings) -> bool:
    """A6a §7: the live transport is selected by Settings, whose validator
    already refuses it unless the PUBLIC_ACTION effect is allowed."""
    return settings.notification_transport == "telegram"


@dataclass(frozen=True)
class EnabledProvider:
    """One provider the composition enables, with its configuration identity."""

    name: str
    configuration_hash: str


def _sha256_over(config: dict[str, Any]) -> str:
    return hashlib.sha256(
        json.dumps(config, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode(
            "utf-8"
        )
    ).hexdigest()


def llm_gateway_configuration_hash(settings: Settings) -> str:
    """Identity of the gateway configuration the evidence must cover: the route,
    the socket and the pinned policy identity (configuration values only — the
    gateway keeps no secret in Settings)."""
    return _sha256_over(
        {
            "llm_route": settings.llm_route,
            "llm_gateway_socket": settings.llm_gateway_socket,
            "llm_expected_policy_identity": settings.llm_expected_policy_identity,
        }
    )


def telegram_configuration_hash(settings: Settings) -> str:
    """Identity of the live-transport configuration: the transport and its two
    FILE credential paths (A6a §7's never-log discipline is unchanged — paths
    hash, never file contents)."""
    return _sha256_over(
        {
            "notification_transport": settings.notification_transport,
            "notification_token_path": str(settings.notification_token_path),
            "notification_chat_id_path": str(settings.notification_chat_id_path),
        }
    )


_CONFIGURATION_HASH = {
    PROVIDER_LLM_GATEWAY: llm_gateway_configuration_hash,
    PROVIDER_TELEGRAM: telegram_configuration_hash,
}


def configuration_hash(provider: str, settings: Settings) -> str:
    try:
        return _CONFIGURATION_HASH[provider](settings)
    except KeyError:
        raise ValueError(f"unknown provider: {provider!r}") from None


def enabled_providers(settings: Settings) -> tuple[EnabledProvider, ...]:
    """Every provider this composition enables (A6c note §4). Unlisted providers
    have no production form in this tree and are merely absent — the gate
    demands nothing for them."""
    enabled: list[EnabledProvider] = []
    if llm_gateway_enabled(settings):
        enabled.append(
            EnabledProvider(PROVIDER_LLM_GATEWAY, llm_gateway_configuration_hash(settings))
        )
    if telegram_enabled(settings):
        enabled.append(EnabledProvider(PROVIDER_TELEGRAM, telegram_configuration_hash(settings)))
    return tuple(enabled)


def _status_row(tx: Any, provider: str, config_hash: str) -> Any:
    return tx.fetchone(
        "SELECT qualified_at, expires_at FROM provider_qualifications "
        "WHERE provider = %s AND configuration_hash = %s "
        "ORDER BY qualified_at DESC, id DESC LIMIT 1",
        (provider, config_hash),
    )


def qualification_status_tx(
    tx: Any, provider: str, config_hash: str, *, now: Any
) -> QualificationStatus:
    """The identity's qualification on an open transaction: the greatest
    ``(qualified_at, id)`` row for ``(provider, configuration_hash)``
    (supersession by insertion — rows are never updated) must satisfy
    ``qualified_at <= now < expires_at``. An expired qualification is refused
    exactly like a missing one (A-T15). Lock-free plain read."""
    row = _status_row(tx, provider, config_hash)
    if row is None:
        return "missing"
    if row["qualified_at"] <= now < row["expires_at"]:
        return "current"
    return "expired"


def qualification_status(
    db: Database, provider: str, config_hash: str, *, now: Any
) -> QualificationStatus:
    """``qualification_status_tx`` on the database's own read transaction."""
    with db.transaction(readonly=True) as tx:
        return qualification_status_tx(tx, provider, config_hash, now=now)


def _named_pieces(providers: tuple[EnabledProvider, ...], status_of: Any) -> list[str]:
    pieces: list[str] = []
    for provider in providers:
        status = status_of(provider)
        if status != "current":
            pieces.append(f"provider {provider.name}: qualification {status}")
    return pieces


def qualification_missing(db: Database, settings: Settings, *, now: Any) -> list[str]:
    """Startup gate: every enabled provider without a current row yields its
    named piece (spec §9.2.3's list). Empty means the composition may start."""
    return _named_pieces(
        enabled_providers(settings),
        lambda p: qualification_status(db, p.name, p.configuration_hash, now=now),
    )


def qualification_dispatch_blockers(tx: Any, settings: Settings, *, now: Any) -> list[str]:
    """The dispatch seam (defense in depth): the same named-piece list, evaluated
    live on the dispatch transaction (the A3 D-7 ``dispatch_admission`` shape G
    §3.1 later generalises). Only expiry can drift after startup — identity is
    frozen per process because ``Settings`` is immutable."""
    return _named_pieces(
        enabled_providers(settings),
        lambda p: qualification_status_tx(tx, p.name, p.configuration_hash, now=now),
    )


__all__ = [
    "PROVIDER_LLM_GATEWAY",
    "PROVIDER_TELEGRAM",
    "EnabledProvider",
    "QualificationStatus",
    "configuration_hash",
    "enabled_providers",
    "llm_gateway_configuration_hash",
    "llm_gateway_enabled",
    "qualification_dispatch_blockers",
    "qualification_missing",
    "qualification_status",
    "qualification_status_tx",
    "telegram_configuration_hash",
    "telegram_enabled",
]

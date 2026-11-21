"""Runtime configuration and the external-effect switchboard.

Default execution mode is OFFLINE_MOCK (SPEC §12): paid requests, cloud resource
creation and public actions are disabled and *cannot* be enabled in that mode.
Any code path that would cause such an effect must call
``Settings.require_effect`` first; it raises ``EffectDenied`` unless the mode
and the explicit switch both allow it.

Settings never carry secret values. Credentials are referenced by name through
the credential-reference registry (T006) and resolved only at the edge.
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from microdrama.contracts.enums import EffectKind, ExecutionMode
from microdrama.contracts.errors import EffectDenied

ENV_PREFIX = "MICRODRAMA_"

_EFFECT_FLAG = {
    EffectKind.PAID_REQUEST: "paid_requests_enabled",
    EffectKind.CLOUD_RESOURCE: "cloud_resources_enabled",
    EffectKind.PUBLIC_ACTION: "public_actions_enabled",
}

# Which effects each non-mock mode may ever enable. Enabling still requires the
# explicit switch; the mode only bounds what the switch may turn on.
_MODE_ALLOWS: dict[ExecutionMode, frozenset[EffectKind]] = {
    ExecutionMode.OFFLINE_MOCK: frozenset(),
    ExecutionMode.PAID_BENCHMARK: frozenset({EffectKind.PAID_REQUEST, EffectKind.CLOUD_RESOURCE}),
    ExecutionMode.CONTROLLED_ACCOUNT_TEST: frozenset({EffectKind.PUBLIC_ACTION}),
    ExecutionMode.PRODUCTION: frozenset(EffectKind),
}


class Settings(BaseModel):
    """Process configuration. Immutable once constructed."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    execution_mode: ExecutionMode = ExecutionMode.OFFLINE_MOCK
    paid_requests_enabled: bool = False
    cloud_resources_enabled: bool = False
    public_actions_enabled: bool = False
    # A0 §5.7: "subscription" routes LLM calls through LlmStep and the host
    # gateway (composition-gated); "legacy" keeps the synchronous LLMProvider path.
    llm_route: Literal["legacy", "subscription"] = "legacy"

    database_url: str | None = None
    redis_url: str | None = None
    object_store_root: Path | None = None
    # Name of a credential reference (never a secret value) used to sign
    # review-session cookies; resolved by the credential store at startup.
    session_secret_ref: str = "credref:review-session-hmac"

    episode_cap_micro_usd: int = Field(default=10_000_000, ge=0, strict=True)

    # --- A6a (spec §8.2–8.5): the Dramabox Bot sender's configuration ------------------------
    # The fake transport is the default everywhere; the live Telegram transport
    # needs the public-effect switch (never available in OFFLINE_MOCK).
    notification_transport: Literal["fake", "telegram"] = "fake"
    notification_token_path: Path = Path("/root/.secrets/drama-box/dramabox-bot.token")
    notification_chat_id_path: Path = Path("/root/.secrets/drama-box/dramabox-bot.chat_id")
    notification_deep_link_base: str = "https://dramabox.aivora.agency"
    notification_send_timeout_s: int = Field(default=10, ge=1, strict=True)
    notification_max_attempts: int = Field(default=8, ge=1, strict=True)
    notification_ambiguous_retry_delay_s: int = Field(default=60, ge=0, strict=True)
    notification_claim_visibility_s: int = Field(default=60, ge=1, strict=True)
    notification_tick_interval_s: float = Field(default=30.0, gt=0, strict=True)

    # --- A6c (spec §9.2; A0 §4.1): the production composition parameters ----------------------
    # The gateway socket defaults to A0's deployment path; the expected policy
    # identity pins the gateway's configured identity (None = no pin, the same
    # lenient default require_llm_route allows — the PRODUCTION composition
    # refuses an enabled gateway without a pin; pipeline/production.py). Both
    # feed the gateway provider's configuration-hash identity.
    llm_gateway_socket: str = "/run/dramabox-llm/gw.sock"
    llm_expected_policy_identity: str | None = None
    # A6b §6 / OQ-2: the health interval A6b injected as a parameter — the host
    # timer's cadence (default 60 s); serve readiness consumes it as 3 × this.
    scheduler_health_interval_s: int = Field(default=60, ge=1, strict=True)

    @model_validator(mode="after")
    def _effects_bounded_by_mode(self) -> Settings:
        allowed = _MODE_ALLOWS[self.execution_mode]
        for effect, flag in _EFFECT_FLAG.items():
            if getattr(self, flag) and effect not in allowed:
                raise ValueError(
                    f"{flag}=true is not permitted in execution_mode={self.execution_mode.value}"
                )
        if self.episode_cap_micro_usd > 10_000_000:
            raise ValueError(
                "episode cap may not exceed the confirmed US$10 (10,000,000 micro-USD)"
            )
        if self.notification_transport == "telegram" and not self.effect_allowed(
            EffectKind.PUBLIC_ACTION
        ):
            # A0D's validator precedent: refuse at construction, by name — a live
            # send is a public effect and OFFLINE_MOCK never allows it
            raise ValueError(
                "notification_transport='telegram' requires public_actions_enabled in an "
                "execution mode that allows PUBLIC_ACTION (a live send is a public effect)"
            )
        if self.notification_claim_visibility_s <= self.notification_send_timeout_s:
            raise ValueError(
                "notification_claim_visibility_s must exceed notification_send_timeout_s "
                "(recovery must never steal an attempt from a live sender)"
            )
        return self

    @property
    def is_offline_mock(self) -> bool:
        return self.execution_mode is ExecutionMode.OFFLINE_MOCK

    def effect_allowed(self, effect: EffectKind) -> bool:
        return effect in _MODE_ALLOWS[self.execution_mode] and bool(
            getattr(self, _EFFECT_FLAG[effect])
        )

    def require_effect(self, effect: EffectKind, *, what: str) -> None:
        """Raise ``EffectDenied`` unless ``effect`` is explicitly enabled."""
        if not self.effect_allowed(effect):
            raise EffectDenied(
                f"{effect.value} denied for {what!r} in execution_mode={self.execution_mode.value}"
            )

    @classmethod
    def from_env(cls, environ: Mapping[str, str] | None = None) -> Settings:
        env = os.environ if environ is None else environ

        def flag(name: str) -> bool:
            raw = env.get(ENV_PREFIX + name, "false").strip().lower()
            if raw not in {"true", "false", "1", "0", "yes", "no"}:
                raise ValueError(f"{ENV_PREFIX}{name} must be a boolean, got {raw!r}")
            return raw in {"true", "1", "yes"}

        values: dict[str, object] = {
            "execution_mode": env.get(ENV_PREFIX + "EXECUTION_MODE", ExecutionMode.OFFLINE_MOCK),
            "paid_requests_enabled": flag("PAID_REQUESTS_ENABLED"),
            "cloud_resources_enabled": flag("CLOUD_RESOURCES_ENABLED"),
            "public_actions_enabled": flag("PUBLIC_ACTIONS_ENABLED"),
            # A0 §5.7: the subscription route is opt-in; the legacy synchronous
            # LLMProvider path remains the default
            "llm_route": env.get(ENV_PREFIX + "LLM_ROUTE", "legacy"),
        }
        for key in ("DATABASE_URL", "REDIS_URL", "OBJECT_STORE_ROOT", "SESSION_SECRET_REF"):
            if (value := env.get(ENV_PREFIX + key)) is not None:
                values[key.lower()] = value
        # A6a: the sender's knobs (FILE credential paths, never secret values in env)
        values["notification_transport"] = env.get(ENV_PREFIX + "NOTIFICATION_TRANSPORT", "fake")
        for key in (
            "NOTIFICATION_TOKEN_PATH",
            "NOTIFICATION_CHAT_ID_PATH",
            "NOTIFICATION_DEEP_LINK_BASE",
        ):
            if (value := env.get(ENV_PREFIX + key)) is not None:
                values[key.lower()] = value
        for key in (
            "NOTIFICATION_SEND_TIMEOUT_S",
            "NOTIFICATION_MAX_ATTEMPTS",
            "NOTIFICATION_AMBIGUOUS_RETRY_DELAY_S",
            "NOTIFICATION_CLAIM_VISIBILITY_S",
            "NOTIFICATION_TICK_INTERVAL_S",
        ):
            raw = env.get(ENV_PREFIX + key)
            if raw is None:
                continue
            values[key.lower()] = float(raw) if key.endswith("_INTERVAL_S") else int(raw)
        # A6c: the production composition's gateway parameters
        for key in ("LLM_GATEWAY_SOCKET", "LLM_EXPECTED_POLICY_IDENTITY"):
            if (value := env.get(ENV_PREFIX + key)) is not None:
                values[key.lower()] = value
        # A6c (A6b OQ-2): the scheduler health interval
        if (raw := env.get(ENV_PREFIX + "SCHEDULER_HEALTH_INTERVAL_S")) is not None:
            values["scheduler_health_interval_s"] = int(raw)
        return cls.model_validate(values)

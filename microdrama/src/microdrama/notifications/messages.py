"""Message rendering for the Dramabox Bot (A6a §7; spec §8.5).

Every registered bot event renders exactly one deep link on the configurable base
URL and **no approval affordances** — the transport sends plain text only (no
``reply_markup``, no inline keyboards, no callback data; structurally impossible
through this code path). The ops edge events render nothing: they are not bot
events. Rendering works from the registered payload shape (event type + payload
dict), so the sender needs no reconstructed event object.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any
from urllib.parse import quote

from microdrama.contracts.v3 import BOT_EVENT_TYPES, NOTIFICATION_EVENT_SCHEMAS

#: The offline default; A6c's production composition sets the real origin.
DEFAULT_DEEP_LINK_BASE = "https://dramabox.aivora.agency"

_TITLES = {
    "gate.waiting": "Gate waiting",
    "picks.waiting": "Picks needed",
    "review.ready": "Review ready",
    "release.published": "Published",
    "release.failed": "Release failed",
    "release.partial": "Release partial",
    "track.wait_started": "Work waiting",
    "track.blocked": "Blocked",
    "budget.threshold_reached": "Budget threshold",
    "buffer.low": "Buffer low",
    "slo.below": "Below SLO",
    "summary.daily": "Daily summary",
}


@dataclass(frozen=True)
class RenderedMessage:
    """What the sender hands the transport: text plus the one deep link."""

    text: str
    deep_link: str


class MessageRenderError(ValueError):
    """A registered bot event whose payload does not fit its registered schema."""


def deep_link_path(event_type: str, payload: dict[str, Any]) -> str:
    """The per-event path the deep link points at, from the payload's scope."""
    if event_type == "gate.waiting":
        return f"/gates/{payload.get('activation_id')}"
    if event_type in ("summary.daily", "buffer.low", "slo.below"):
        path = str(payload.get("link_path") or "")
        if not path.startswith("/"):
            raise MessageRenderError(f"{event_type} carries its link_path")
        return path
    if event_type == "release.published":
        return f"/episodes/{payload.get('episode_id')}"
    if event_type == "track.wait_started" and payload.get("scope") == "route:dramabox-llm":
        return "/llm-route"
    episode = payload.get("episode_id")
    if episode:
        return f"/episodes/{episode}"
    return f"/seasons/{payload.get('season_id')}"


def render_message(
    event_type: str, payload: dict[str, Any], *, base_url: str = DEFAULT_DEEP_LINK_BASE
) -> RenderedMessage:
    """Render one bot event; a non-bot event raises (the handler never routes it here).

    C7 (#476a): the payload is validated against the event's REGISTERED schema
    before anything is built from it — a payload that does not fit (an empty
    ``gate.waiting`` dict) is a visible :class:`MessageRenderError` (the sender
    records FAILED_PERMANENT/RENDER_INVALID), never a rendered ``/gates/None``
    link marked DELIVERED.
    """
    if event_type not in BOT_EVENT_TYPES:
        raise MessageRenderError(f"not a bot event: {event_type}")
    schema = NOTIFICATION_EVENT_SCHEMAS.get(event_type)
    if schema is not None:
        try:
            schema.model_validate(payload)
        except ValueError as exc:
            errors = getattr(exc, "errors", None)
            where = ""
            if callable(errors):
                first = errors()[0]
                where = " at " + ".".join(str(part) for part in first.get("loc", ()))
            raise MessageRenderError(
                f"{event_type} payload fails its registered schema{where}"
            ) from exc
    title = _TITLES.get(event_type, "Notification")
    base = base_url.rstrip("/")
    link = base + quote(deep_link_path(event_type, payload), safe="/?=&")
    text = f"{title} — {event_type}\n{link}"
    return RenderedMessage(text=text, deep_link=link)

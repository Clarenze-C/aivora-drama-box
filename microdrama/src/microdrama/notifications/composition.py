"""The dispatcher composition and the required-consumers rule (A6a §2; spec §8.1).

Every production dispatcher registers the required consumers — A0's
``llm_gateway_cancel`` (still a publish wrapper, byte-identical flow) and the
Dramabox Bot handler. ``build_v3_dispatcher`` is the one builder the offline
composed app (A6a) and the production composition (A6c) share: it asserts the
required set at composition time — a missing consumer is a ``PolicyDenied`` naming
it, never a silent gap — and freezes the handler list.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence

from microdrama.contracts.errors import PolicyDenied
from microdrama.contracts.events import DomainEvent
from microdrama.core.events import OutboxDispatcher, OutboxHandler
from microdrama.persistence.db import Database

#: The consumers every composed dispatcher must register (spec §8.1).
REQUIRED_CONSUMERS: tuple[str, ...] = ("llm_gateway_cancel", "dramabox_bot")


def assert_required_consumers(
    *, handlers: Sequence[OutboxHandler], publish_consumers: Sequence[str] = ()
) -> None:
    """Fail closed when the composition misses a required consumer."""
    registered = {*publish_consumers, *(handler.consumer_name for handler in handlers)}
    missing = [consumer for consumer in REQUIRED_CONSUMERS if consumer not in registered]
    if missing:
        raise PolicyDenied(
            "dispatcher composition misses required consumers: " + ", ".join(missing)
        )


def build_v3_dispatcher(
    db: Database,
    *,
    transport: str,
    publish: Callable[[DomainEvent], None],
    handlers: Sequence[OutboxHandler] = (),
    publish_consumers: Sequence[str] = (),
) -> OutboxDispatcher:
    """Build the composed dispatcher: required consumers asserted, list frozen.

    ``publish_consumers`` names the consumers the publish callable covers (A0's
    ``route_llm_cancel(client, default_publish)`` is declared as
    ``publish_consumers=("llm_gateway_cancel",)`` — its flow is unchanged).
    """
    assert_required_consumers(handlers=handlers, publish_consumers=publish_consumers)
    dispatcher = OutboxDispatcher(db, transport=transport, publish=publish, handlers=handlers)
    dispatcher.freeze()
    return dispatcher

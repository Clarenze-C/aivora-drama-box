"""``python -m microdrama.notifications`` — the sender process (A6a §6; spec §8.2).

Deployment: a systemd service (or supervisor loop) runs ``--interval`` (default
30 s, one bounded tick per interval); ``--once`` runs a single tick and exits —
recovery first, then claims, sends outside any transaction, persists outcomes.
The process is stateless apart from the ``notification_*`` rows, and it is a
process, never a queue lane (spec §4): the per-queue worker set is untouched.

The offline composition is the default (fake transport — no credential read, no
network). ``--composition production`` is A6c's wiring: the sender role checks
(DB at the migration head) and the qualification gate for the live transport
(``pipeline.production.production_sender_transport``).
"""

from __future__ import annotations

import argparse
import os
import sys

from microdrama.config import Settings
from microdrama.persistence import Database, migrate


def build_sender(db: Database, settings: Settings, *, composition: str = "offline"):
    """The composition hook: offline (fake transport) | production (A6c)."""
    from microdrama.core.clock import SystemClock, UuidIds
    from microdrama.notifications.sender import NotificationSender
    from microdrama.notifications.transport import build_transport

    if composition == "offline":
        transport = build_transport(settings)
    elif composition == "production":
        # A6c (spec §9.2): the qualified production composition — the sender's
        # role checks and the live transport's qualification gate live in the
        # composition module; the fake transport stays the default and needs
        # no qualification
        from microdrama.pipeline.production import production_sender_transport

        transport = production_sender_transport(db, settings)
    else:
        raise SystemExit(f"unknown composition: {composition}")
    return NotificationSender(
        db,
        transport=transport,
        clock=SystemClock(),
        ids=UuidIds(),
        send_timeout_s=settings.notification_send_timeout_s,
        max_attempts=settings.notification_max_attempts,
        ambiguous_retry_delay_s=settings.notification_ambiguous_retry_delay_s,
        claim_visibility_s=settings.notification_claim_visibility_s,
        deep_link_base=settings.notification_deep_link_base,
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="microdrama.notifications")
    parser.add_argument("--once", action="store_true", help="one tick (recovery + batch), exit")
    parser.add_argument(
        "--interval",
        type=float,
        default=None,
        help="tick interval seconds (default: settings.notification_tick_interval_s)",
    )
    parser.add_argument(
        "--composition",
        default="offline",
        help="offline (default; fake transport) | production (A6c)",
    )
    args = parser.parse_args(argv)

    dsn = os.environ.get("MICRODRAMA_DATABASE_URL")
    if not dsn:
        print("MICRODRAMA_DATABASE_URL is required", file=sys.stderr)
        return 2
    settings = Settings.from_env()
    if settings.notification_transport == "telegram":
        # C9 (#476c): the concise, named startup error the brief requires — one
        # stderr line naming the offending path (never its content), exit 2,
        # before any pool opens; no traceback
        from microdrama.notifications.credentials import (
            NotificationCredentialsError,
            load_bot_credentials,
        )

        try:
            load_bot_credentials(
                settings.notification_token_path, settings.notification_chat_id_path
            )
        except NotificationCredentialsError as exc:
            print(f"notification sender startup failed: {exc}", file=sys.stderr)
            return 2
    db = Database(dsn, min_size=1, max_size=4).open()
    try:
        # A6c: honoured exactly as serve/worker honour it, so the production
        # arm's migrations-at-head check is reachable (a skipped migrate against
        # a stale database fails closed by name instead of silently migrating)
        if os.environ.get("MICRODRAMA_SKIP_MIGRATE") != "1":
            migrate(dsn)
        sender = build_sender(db, settings, composition=args.composition)
        if args.once:
            sender.tick()
            return 0
        interval = (
            args.interval if args.interval is not None else settings.notification_tick_interval_s
        )
        sender.run(interval_s=interval)  # the wait is process-side, never in a transaction
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())

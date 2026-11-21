"""``python -m microdrama.scheduling`` — fire due schedules once and exit.

Deployment: a systemd timer/service (or supervisor loop) runs this every
minute. One-shot by design — no background threads; the process is stateless
apart from ``schedule_state`` rows. Requires MICRODRAMA_DATABASE_URL.

Live provider wiring arrives with T031/T032; until then firing runs the
composed offline-pilot world (which refuses every paid/public effect), so the
timer can be deployed safely before live qualification.

A6c (spec §9.2.1): ``--composition production`` fires the production
composition instead — the production world over the real database (storeless:
the object store is a serve/worker dependency, never the scheduler's), with
only the DB + migrations-head role check, firing the durable trigger set
(``pipeline.production.production_triggers``; the render/GPU-provider-bound
triggers are absent until D). The scheduler NEVER depends on its own health
(spec §9.2.2): the loneliest cold boot — no tick rows, stale ticks, absent
metrics — still fires. The no-flag path keeps today's offline behaviour
exactly.
"""

from __future__ import annotations

import argparse
import json
import os
import sys

from microdrama.config import Settings
from microdrama.persistence import Database, migrate


def _fire_production(settings: Settings, dsn: str) -> int:
    from microdrama.pipeline.production import (
        ProductionStartupRefused,
        build_production_world,
        fail_closed,
        prepare_production_role,
        production_triggers,
    )
    from microdrama.scheduling import TriggerScheduler, default_catalog

    role = "scheduler"
    db = prepare_production_role(
        dsn, settings, role=role, skip_migrate=os.environ.get("MICRODRAMA_SKIP_MIGRATE") == "1"
    )
    try:
        try:
            world = build_production_world(settings, db, with_store=False)
        except ProductionStartupRefused as refused:
            fail_closed(role, refused.pieces)
        scheduler = TriggerScheduler(world, default_catalog())
        report = scheduler.fire(now=world.clock.now(), only=production_triggers())
        print(json.dumps(report.as_dict(), default=str))
        return 0
    finally:
        db.close()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="microdrama.scheduling",
        description="Fire due schedules once and exit (the deployment timer's one-shot).",
    )
    parser.add_argument(
        "--composition",
        default="offline",
        choices=["offline", "production"],
        help="offline (default; the composed offline-pilot world) | production (A6c)",
    )
    args = parser.parse_args(argv)

    dsn = os.environ.get("MICRODRAMA_DATABASE_URL")
    if not dsn:
        print("MICRODRAMA_DATABASE_URL is required", file=sys.stderr)
        return 2
    settings = Settings.from_env()
    if args.composition == "production":
        return _fire_production(settings, dsn)

    db = Database(dsn, min_size=1, max_size=4).open()
    try:
        migrate(dsn)
        from microdrama.core.clock import SystemClock
        from microdrama.pipeline.world import build_pipeline_world
        from microdrama.scheduling import TriggerScheduler, default_catalog

        # The deployment timer runs on the wall clock: every invocation fires
        # against real time, so repeated invocations keep advancing due work
        # (F01 — the fixed demo T0 made every fresh process re-fire the same
        # instant and never progress past the first firing).
        world = build_pipeline_world(settings, db, clock=SystemClock(), seed_registries=False)
        scheduler = TriggerScheduler(world, default_catalog())
        report = scheduler.fire()
        print(json.dumps(report.as_dict(), default=str))
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())

"""``python -m microdrama.api.worker`` — the staging worker + janitor loop (T046).

Runs the composed world's lane deployments (production/publication/community
queues, shared rate limiter, T028 semantics) on the wall clock, independently
of the API process, plus the workers janitor sweep on a slow cadence. The
OFFLINE_MOCK composition refuses every paid/public/cloud effect, so this loop
is safe unattended: it drains durable work (research/enrichment/rearm jobs,
scheduling drains) and keeps stale jobs honest without any provider traffic.

``--once``: drain until idle, sweep the janitor once, print a JSON report and
exit (the drill/cron shape). ``--janitor-only``: one sweep and exit.

A3 §5.1 per-queue workers: ``--queues`` restricts the composed deployment to
the chosen queues (CSV of ``production``/``publication``/``community``; an
unknown name exits 2) and ``--name`` names the process (default
``worker-<queues joined by '+'>``). With either flag the process takes the
session-level name lock on a dedicated connection and leases under
``<name>#<incarnation>``: a duplicate name exits 2, and a lost name (the lock
connection dropped under a blocked handler) makes the worker exit non-zero
before any new claim or guarded write rather than run unowned. Without either
flag the entry point is byte-identical to the pre-A3 staging worker
(``staging-worker``, no lock, no incarnation).
"""

from __future__ import annotations

import argparse
import json
import os
import signal
import sys
import time
from datetime import UTC, datetime

from microdrama.config import Settings
from microdrama.contracts.enums import ExecutionMode, QueueName

_STOP = False


def _handle_term(_signum, _frame) -> None:
    global _STOP
    _STOP = True


def _world(settings: Settings, dsn: str):
    """The composed world — or, when the guarded test seam is set, the test
    factory's (world, db, handlers) (A3 §5.1 N3-10: honoured only under
    OFFLINE_MOCK, which the caller has already enforced; production never
    reads it, and the factory registers no production handler)."""
    from microdrama.core.clock import SystemClock, UuidIds
    from microdrama.persistence import Database, migrate
    from microdrama.pipeline.world import build_pipeline_world

    factory_ref = os.environ.get("MICRODRAMA_TEST_WORKER_WORLD")
    if factory_ref:
        import importlib

        module, _, attr = factory_ref.partition(":")
        factory = getattr(importlib.import_module(module), attr)
        return factory(settings, dsn)  # (world, db, handlers, declared v3 types)

    if os.environ.get("MICRODRAMA_SKIP_MIGRATE") != "1":
        migrate(dsn)
    db = Database(dsn, min_size=1, max_size=4).open()
    world = build_pipeline_world(settings, db, clock=SystemClock(), ids=UuidIds())
    return world, db, None, frozenset()


def _report(world, cycles: int, sweeps: int, worker_name: str = "staging-worker") -> dict:
    return {
        "worker": worker_name,
        "cycles": cycles,
        "janitor_sweeps": sweeps,
        "at": datetime.now(UTC).isoformat(),
        "mode": world.settings.execution_mode.value,
    }


def _parse_queues(raw: str | None) -> tuple[QueueName, ...] | None:
    """CSV → validated queue names in the caller's order; None keeps all three.

    An unknown name is a usage error: print it and exit 2.
    """
    if raw is None:
        return None
    queues: list[QueueName] = []
    for token in raw.split(","):
        name = token.strip()
        if not name:
            continue
        try:
            queues.append(QueueName(name))
        except ValueError:
            print(
                f"unknown queue {name!r}; --queues accepts only "
                f"{', '.join(q.value for q in QueueName)}",
                file=sys.stderr,
            )
            raise SystemExit(2) from None
    if not queues:
        print("--queues needs at least one queue name", file=sys.stderr)
        raise SystemExit(2)
    if len(set(queues)) != len(queues):
        print("--queues names a queue twice", file=sys.stderr)
        raise SystemExit(2)
    return tuple(queues)


def _run_production(args: argparse.Namespace, settings: Settings, dsn: str, queues) -> int:
    """A6c (spec §9.2.1): the production worker beside staging. Fail-closed
    role dependencies (DB, migrations head, object store, the gateway when
    LlmStep is enabled), the test seam refused loudly (phase-A §2.7), the
    production world's handler set (empty until C/D/F) and the qualification
    dispatch gate. The A3 per-queue identity composes the same way."""
    from microdrama.pipeline.production import (
        ProductionStartupRefused,
        build_production_world,
        fail_closed,
        prepare_production_role,
    )

    if os.environ.get("MICRODRAMA_TEST_WORKER_WORLD"):
        print(
            "production composition refused: MICRODRAMA_TEST_WORKER_WORLD is set — "
            "test handlers never run in a production world",
            file=sys.stderr,
        )
        return 2
    role = "worker"
    db = prepare_production_role(
        dsn, settings, role=role, skip_migrate=os.environ.get("MICRODRAMA_SKIP_MIGRATE") == "1"
    )
    worker_name = "production-worker"
    incarnation = None
    name_lock = None
    try:
        try:
            world = build_production_world(settings, db)
        except ProductionStartupRefused as refused:
            fail_closed(role, refused.pieces)
        if args.queues is not None or args.name is not None:
            from microdrama.workers.name_lock import (
                WorkerNameHeld,
                WorkerNameLock,
                mint_incarnation,
            )

            if args.name is not None:
                worker_name = args.name
            else:
                joined = "+".join(q.value for q in (queues or ()))
                worker_name = f"worker-{joined}" if joined else "worker-all"
            incarnation = mint_incarnation()
            try:
                name_lock = WorkerNameLock.acquire(dsn, worker_name)
            except WorkerNameHeld as held:
                print(str(held), file=sys.stderr)
                return 2
        runtime = world.runtime(
            name=worker_name, queues=queues, incarnation=incarnation, name_lock=name_lock
        )
        janitor = world.workers_janitor

        def sweep() -> dict:
            return janitor.sweep().to_dict()

        if args.janitor_only:
            print(json.dumps(sweep(), default=str))
            return 0

        from microdrama.workers.name_lock import WorkerOwnershipLost

        signal.signal(signal.SIGTERM, _handle_term)
        signal.signal(signal.SIGINT, _handle_term)
        cycles = 0
        sweeps = 0
        try:
            while not _STOP:
                cycle = runtime.run_cycle()
                cycles += 1
                if cycles % args.janitor_every == 0:
                    print(json.dumps({"janitor": sweep()}, default=str))
                    sweeps += 1
                all_idle = len(cycle.idle_queues) == len(runtime._deployment.slots)  # noqa: SLF001
                if args.once:
                    if all_idle:
                        break
                    continue
                if all_idle:
                    time.sleep(args.idle_sleep)
        except WorkerOwnershipLost as lost:
            print(f"worker {worker_name!r} lost its name lock: {lost}", file=sys.stderr)
            return 3
        if args.once:
            final = sweep()
            sweeps += 1
            print(
                json.dumps(
                    {**_report(world, cycles, sweeps, worker_name), "last_janitor": final},
                    default=str,
                )
            )
        else:
            print(json.dumps(_report(world, cycles, sweeps, worker_name), default=str))
        return 0
    finally:
        if name_lock is not None:
            name_lock.close()
        db.close()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="microdrama.api.worker")
    parser.add_argument("--once", action="store_true", help="drain to idle, sweep, exit")
    parser.add_argument("--janitor-only", action="store_true", help="one janitor sweep, exit")
    parser.add_argument("--idle-sleep", type=float, default=2.0)
    parser.add_argument("--janitor-every", type=int, default=25, help="sweep every N cycles")
    parser.add_argument(
        "--queues",
        help="serve only these queues (CSV of production,publication,community)",
    )
    parser.add_argument("--name", help="worker name (default worker-<queues joined by '+'>)")
    parser.add_argument(
        "--composition",
        default="offline",
        choices=["offline", "production"],
        help="offline (default; the staging OFFLINE_MOCK composition) | production (A6c)",
    )
    args = parser.parse_args(argv)
    queues = _parse_queues(args.queues)

    dsn = os.environ.get("MICRODRAMA_DATABASE_URL")
    if not dsn:
        print("MICRODRAMA_DATABASE_URL is required", file=sys.stderr)
        return 2
    settings = Settings.from_env()
    if args.composition == "production":
        # spec §9.2.1: selection on the worker role; the production path has
        # its own fail-closed checks and never touches the staging guard
        return _run_production(args, settings, dsn, queues)
    if settings.execution_mode is not ExecutionMode.OFFLINE_MOCK:
        print("staging worker runs the OFFLINE_MOCK composition only", file=sys.stderr)
        return 2

    # A3 §5.1: the per-queue identity — name lock + incarnation — activates only
    # when a flag is passed; the no-flag entry point stays byte-identical.
    worker_name = "staging-worker"
    incarnation = None
    name_lock = None
    if args.queues is not None or args.name is not None:
        from microdrama.workers.name_lock import (
            WorkerNameHeld,
            WorkerNameLock,
            mint_incarnation,
        )

        if args.name is not None:
            worker_name = args.name
        else:
            joined = "+".join(q.value for q in (queues or ()))
            worker_name = f"worker-{joined}" if joined else "worker-all"
        incarnation = mint_incarnation()
        try:
            name_lock = WorkerNameLock.acquire(dsn, worker_name)
        except WorkerNameHeld as held:
            print(str(held), file=sys.stderr)
            return 2

    world, db, test_handlers, test_v3_types = _world(settings, dsn)
    try:
        from microdrama.workers.name_lock import WorkerOwnershipLost

        if test_handlers is not None:
            handlers = test_handlers
        else:
            from microdrama.pipeline.handlers import build_handlers

            handlers = build_handlers(world)
        runtime = world.runtime(
            handlers,
            name=worker_name,
            queues=queues,
            incarnation=incarnation,
            name_lock=name_lock,
            v3_job_types=test_v3_types,
        )
        janitor = world.workers_janitor

        def sweep() -> dict:
            return janitor.sweep().to_dict()

        if args.janitor_only:
            print(json.dumps(sweep(), default=str))
            return 0

        signal.signal(signal.SIGTERM, _handle_term)
        signal.signal(signal.SIGINT, _handle_term)
        cycles = 0
        sweeps = 0
        try:
            while not _STOP:
                cycle = runtime.run_cycle()
                cycles += 1
                if cycles % args.janitor_every == 0:
                    print(json.dumps({"janitor": sweep()}, default=str))
                    sweeps += 1
                all_idle = len(cycle.idle_queues) == len(runtime._deployment.slots)  # noqa: SLF001
                if args.once:
                    if all_idle:
                        break
                    continue
                if all_idle:
                    time.sleep(args.idle_sleep)
        except WorkerOwnershipLost as lost:
            # Never run unowned: the name was lost under this process, so stop
            # before any further claim or guarded write (A3 §5.1, N3R3-3).
            print(f"worker {worker_name!r} lost its name lock: {lost}", file=sys.stderr)
            return 3
        if args.once:
            final = sweep()
            sweeps += 1
            print(
                json.dumps(
                    {**_report(world, cycles, sweeps, worker_name), "last_janitor": final},
                    default=str,
                )
            )
        else:
            print(json.dumps(_report(world, cycles, sweeps, worker_name), default=str))
        return 0
    finally:
        if name_lock is not None:
            name_lock.close()
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())

"""Test-only worker children for A-T8/A-T18 (A3 §5.1, N3-10).

The bare CLI composes fixed production handlers, so parent-process fake
registration cannot reach CLI subprocesses. This module is the guarded test
seam the CLI honours through ``MICRODRAMA_TEST_WORKER_WORLD``: a world factory
(plus the test handlers it registers) that boots children with the REAL
argument parsing, name lock, runtime loop, janitor and SIGTERM handling against
the shared test database. It is honoured only in OFFLINE_MOCK (the CLI refuses
every other mode before reading it) and registers no production handler.

Environment the parent sets per child:

- ``MICRODRAMA_TEST_WORKER_SLEEP_MS`` — the sleep handler's duration (default
  60000): a blocked handler that outlives the name-lock connection on purpose.
"""

from __future__ import annotations

import os
import time
from typing import Any

from microdrama.config import Settings
from microdrama.contracts.enums import QueueName
from microdrama.contracts.primitives import ContractModel
from microdrama.persistence.db import Database


class TestStepInput(ContractModel):
    """The minimal closed payload every A-T8/A-T18 test step carries."""

    note: str = ""


#: The fixed A-T8 job-type catalog (V1-scoped: no season/episode, so the
#: workflow guard never refuses them). Distinct per queue so the isolation
#: proof places work on exactly the lane it probes.
SLEEP_PRODUCTION = "at8.sleep.production"
OK_PRODUCTION = "at8.ok.production"
OK_PUBLICATION = "at8.ok.publication"
OK_COMMUNITY = "at8.ok.community"


def _sleep_ms() -> int:
    return max(0, int(os.environ.get("MICRODRAMA_TEST_WORKER_SLEEP_MS", "60000")))


def _sleep_handler(context: Any) -> Any:
    from microdrama.core.jobs import Succeeded

    ms = _sleep_ms()
    time.sleep(ms / 1000)
    return Succeeded(result={"slept_ms": ms})


def _ok_handler(context: Any) -> Any:  # noqa: ARG001
    from microdrama.core.jobs import Succeeded

    return Succeeded(result={"ok": True})


def install_test_job_types() -> None:
    """Idempotently register the A-T8 catalog (enqueue/claim validate specs)."""
    from microdrama.contracts.jobs import JobSpec
    from microdrama.core.jobs import JOB_SPECS_BY_TYPE

    for job_type, queue in (
        (SLEEP_PRODUCTION, QueueName.PRODUCTION),
        (OK_PRODUCTION, QueueName.PRODUCTION),
        (OK_PUBLICATION, QueueName.PUBLICATION),
        (OK_COMMUNITY, QueueName.COMMUNITY),
    ):
        JOB_SPECS_BY_TYPE[job_type] = JobSpec(
            job_type,
            queue,
            "at8",
            TestStepInput,
            False,
            description="A-T8 test-only worker child step",
        )


def factory(settings: Settings, dsn: str):  # noqa: ANN201 - the CLI seam contract
    """The ``MICRODRAMA_TEST_WORKER_WORLD`` target: (world, db, handlers).

    Builds the same composed pipeline world the real CLI builds (real
    migrations guard respected by the caller), on the wall clock, with the
    A-T8 test handlers installed — never a production handler.
    """
    from microdrama.core.clock import SystemClock, UuidIds
    from microdrama.pipeline.world import build_pipeline_world

    install_test_job_types()
    db = Database(dsn, min_size=1, max_size=4).open()
    world = build_pipeline_world(settings, db, clock=SystemClock(), ids=UuidIds())
    handlers = {
        SLEEP_PRODUCTION: _sleep_handler,
        OK_PRODUCTION: _ok_handler,
        OK_PUBLICATION: _ok_handler,
        OK_COMMUNITY: _ok_handler,
    }
    return world, db, handlers


__all__ = [
    "OK_COMMUNITY",
    "OK_PRODUCTION",
    "OK_PUBLICATION",
    "SLEEP_PRODUCTION",
    "TestStepInput",
    "factory",
    "install_test_job_types",
]

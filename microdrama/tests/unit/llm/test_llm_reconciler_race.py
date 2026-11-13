"""A0-D fix1 AD-5 / AD-12: the two-connection reconciler/janitor race on real
PostgreSQL, and the shipped reconciler CLI entry point.

The race test runs the janitor (``requeue_expired``) on its own connection
with its own advancing clock while the reconciler resolves the same job on
another connection: whatever the interleaving, settled work is never
FAILED/LEASE_EXPIRED and the op/job pair is never torn (the settlement and the
job outcome land in one fenced transaction).
"""

from __future__ import annotations

import threading
import time

import pytest
from llm_world import LlmWorld, make_llm_handler

from microdrama.core.clock import UuidIds
from microdrama.core.jobs import JobService
from microdrama.llm.reconciler import LlmReconciler
from microdrama.persistence import Database
from microdrama.testing.fakes.common import FakeClock
from microdrama.testing.fakes.llm_gateway import FakeLlmGatewayClient

pytestmark = pytest.mark.db


def test_ad5_the_reconciler_survives_a_janitor_storm(llm_world):
    from microdrama.contracts.enums import Provenance

    world: LlmWorld = llm_world
    job_id = world.enqueue_llm_job()
    call = world.call_for(job_id)
    world.client.script_invocation(call.invocation_id, state="ACCEPTED")
    world.runtime(make_llm_handler(world)).run_cycle()  # SUBMITTED → WAITING_EXTERNAL
    with world.db.transaction() as tx:
        # the mid-poll crash shape: RUNNING with an expired lease (in the
        # world's fake time), at max attempts
        tx.execute(
            "UPDATE jobs SET status = 'RUNNING', lease_owner = 'worker-1', "
            "lease_expires_at = %s, attempt = max_attempts WHERE id = %s",
            (
                world.clock.now(),
                job_id,
            ),
        )
    record = world.client.script[call.invocation_id]
    record.state = "DONE"
    record.result = FakeLlmGatewayClient.succeeded_result(
        call.invocation_id, {"line": "แข่งกัน", "confidence": 0.5}
    )

    janitor_clock = FakeClock(world.clock.now())
    janitor_db = Database(world.db.dsn, min_size=1, max_size=2).open()
    janitor = JobService(janitor_db, janitor_clock, UuidIds())
    stop = threading.Event()
    storm_failures: list[str] = []

    def storm() -> None:
        while not stop.is_set():
            janitor_clock.advance(ms=250)
            janitor.requeue_expired()
            row = world.job_row(job_id)
            if row["status"] == "FAILED":
                storm_failures.append(str(row["error_code"]))
            time.sleep(0.02)

    reconciler = LlmReconciler(
        world.jobs,
        world.db,
        world.client,
        world.clock,
        lease_ms=200,
        provenance=Provenance.FAKE_SYNTHETIC,
    )
    thread = threading.Thread(target=storm)
    thread.start()
    try:
        settled = False
        deadline = time.monotonic() + 20
        while time.monotonic() < deadline:
            actions = [a.action for a in reconciler.reconcile_due()]
            row = world.job_row(job_id)
            assert row["status"] != "FAILED", f"the janitor killed settled work: {row}"
            if "DONE_SETTLED" in actions:
                settled = True
                break
            time.sleep(0.02)
        assert settled, "the reconciler never settled under the storm"
        row = world.job_row(job_id)
        # one fenced transaction: the op is terminal AND the job left RUNNING
        assert world.op_row(job_id)["state"] == "SUCCEEDED"
        assert row["status"] == "WAITING_EXTERNAL"
    finally:
        stop.set()
        thread.join(timeout=10)
        janitor_db.close()
    assert not storm_failures
    # and the handler adopts the result afterwards, at max attempts
    world.clock.advance(ms=5_000)
    world.runtime(make_llm_handler(world)).run_cycle()
    assert world.job_row(job_id)["status"] == "SUCCEEDED"


def test_ad12_the_shipped_cli_entry_point_runs(db_dsn, tmp_path):
    """AD-12: ``python -m microdrama.llm.reconciler`` opens its pool and exits
    cleanly on an empty database (it used to fail with PoolClosed before ever
    connecting)."""
    from microdrama.llm import reconciler as module

    code = module.main(["--database-url", db_dsn, "--socket", str(tmp_path / "absent.sock")])
    assert code == 0

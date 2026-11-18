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
- ``MICRODRAMA_TEST_CRASH_AT`` — the paid unit dies via ``os._exit(1)`` right
  after the named step commits: ``begin`` / ``accept`` / ``result`` / ``collect``.
- ``MICRODRAMA_TEST_PARK_AT`` (+ ``MICRODRAMA_TEST_PARK_SECONDS``) — the paid
  unit parks (a durable journal marker + a sleep) between the named step and
  the next one, for a parent-side SIGKILL or an in-test cancellation race;
  seconds 0 raises :class:`ParkPoint` instead of sleeping (in-process use).
- ``MICRODRAMA_TEST_SCENARIO`` — ``unknown`` makes the provider's submit
  ambiguous (never journaled): the operation records UNKNOWN without an
  external id and stays UNKNOWN for the operator.
"""

from __future__ import annotations

import hashlib
import os
import time
import uuid
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from typing import Any
from uuid import UUID, uuid5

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

#: The A-T18 generic paid unit (A3 §9): a tracked production job whose handler
#: drives reserve → fenced begin_v3 → submit → poll → collect → settle. It is a
#: V3-era type the test deployment DECLARES (``v3_job_types``), so A1 §7 lets
#: this deployment's own handler serve it.
PAID_UNIT = "at18.paid.unit"

#: The stable namespace for the durable provider journal (domain_events rows of
#: aggregate_type 'fake_generation'): submit counts survive child death.
JOURNAL_NS = UUID("a7180000-0000-4000-8000-000000000018")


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


# --- A-T18: the durable journal provider ------------------------------------------------------


def _token_of(op_row: Any) -> str:
    return op_row["client_token"] if isinstance(op_row, dict) else op_row.client_token


def _journal_aggregate(token: str) -> UUID:
    return uuid5(JOURNAL_NS, f"gen:{token}")


def _journal_append(db: Database, aggregate: UUID, event: str, payload: dict) -> None:
    from microdrama.core.events import append_event

    with db.transaction() as tx:
        append_event(
            tx,
            aggregate_type="fake_generation",
            aggregate_id=aggregate,
            event_type=event,
            payload=payload,
            correlation_id=aggregate,
            occurred_at=datetime.now(UTC),
        )


def _journal_rows(db: Database, aggregate: UUID) -> list[dict]:
    with db.transaction(readonly=True) as tx:
        rows = tx.fetchall(
            "SELECT event_type, payload FROM domain_events WHERE aggregate_type = 'fake_generation' "
            "AND aggregate_id = %s ORDER BY sequence",
            (aggregate,),
        )
    return [{"event": r["event_type"], **r["payload"]} for r in rows]


class JournalGenerationProvider:
    """A GenerationProvider whose journal is the ``domain_events`` table: what
    the provider saw survives process death, and recovery decides on the
    journal — never on the stable client token alone (A-T18, N3-10)."""

    provider_id = "fake-gen-journal"

    def __init__(self, db: Database, *, scenario: str = "normal", clock=None) -> None:
        self._db = db
        self._scenario = scenario
        self._clock = clock or (lambda: datetime.now(UTC))

    def _result(self, op_row: Any, state: str, *, external_id: str | None = None):
        from microdrama.contracts.cost import ProviderOperationResult
        from microdrama.contracts.enums import Provenance, ProviderOperationState

        operation_id = op_row["id"] if isinstance(op_row, dict) else op_row.operation_id
        return ProviderOperationResult(
            operation_id=UUID(operation_id) if isinstance(operation_id, str) else operation_id,
            state=ProviderOperationState(state),
            external_id=external_id,
            provenance=Provenance.FAKE_SYNTHETIC,
        )

    def _external_id(self, token: str) -> str:
        return "at18-" + hashlib.sha256(token.encode()).hexdigest()[:24]

    def submit(self, op_row: Any, request: Any) -> Any:
        from microdrama.contracts.errors import NeedsReconciliation

        token = _token_of(op_row)
        if self._scenario == "unknown":  # the transport died: nothing journaled
            raise NeedsReconciliation(
                "ambiguous submit: the provider never answered", client_token=token
            )
        rows = _journal_rows(self._db, _journal_aggregate(token))
        if any(r["event"] == "gen.submitted" for r in rows):  # a replay, not a submit
            return self._result(
                op_row, rows[-1].get("state", "SUBMITTED"), external_id=self._external_id(token)
            )
        _journal_append(
            self._db,
            _journal_aggregate(token),
            "gen.submitted",
            {"client_token": token, "state": "SUBMITTED", "external_id": self._external_id(token)},
        )
        return self._result(op_row, "SUBMITTED", external_id=self._external_id(token))

    def reconcile(self, op_row: Any) -> Any:
        """Journal evidence by client token: NOT_FOUND = the provider never saw it."""
        from microdrama.contracts.enums import ProviderOperationState

        token = _token_of(op_row)
        rows = _journal_rows(self._db, _journal_aggregate(token))
        submitted = [r for r in rows if r["event"] == "gen.submitted"]
        if not submitted:
            return self._result(op_row, ProviderOperationState.NOT_FOUND.value)
        return self._result(op_row, "SUBMITTED", external_id=self._external_id(token))

    def status(self, op_row: Any) -> Any:
        """Deterministic completion: the unit succeeds on its first poll."""
        from microdrama.contracts.cost import ProviderOperationResult
        from microdrama.contracts.enums import (
            BudgetCategory,
            PriceUnit,
            Provenance,
            ProviderOperationState,
            ReceiptKind,
        )
        from microdrama.contracts.providers import OutputRef
        from microdrama.testing.fakes.common import synthetic_receipt

        token = _token_of(op_row)
        operation_id = op_row["id"] if isinstance(op_row, dict) else op_row.operation_id
        payload = b"at18-paid-unit-payload"
        output = OutputRef(
            name="unit.png",
            media_type="image/png",
            provider_ref=f"at18/{token}.png",
            sha256=hashlib.sha256(payload).hexdigest(),
            size_bytes=len(payload),
            complete=True,
        )
        reservation_id = (
            UUID(str(op_row["reservation_id"])) if op_row.get("reservation_id") else None
        )
        # the receipt is DETERMINISTIC per token (observed_at derived from it):
        # a replayed status() produces the byte-identical receipt, so recovery
        # settlement is idempotent per canonical receipt
        observed = datetime(2026, 1, 1, tzinfo=UTC) + timedelta(
            seconds=int(hashlib.sha256(token.encode()).hexdigest()[:8], 16) % (180 * 24 * 3600)
        )
        receipt = synthetic_receipt(
            provider=self.provider_id,
            provider_receipt_id=f"{token}:settle",
            kind=ReceiptKind.SETTLEMENT,
            category=BudgetCategory.GPU_GENERATION,
            unit=PriceUnit.GPU_SECOND,
            units=1,
            amount_micro_usd=500_000,
            observed_at=observed,
            reservation_id=reservation_id,
        ).model_copy(update={"step_key": "step_06"})  # the hold's step (N2-8)
        return ProviderOperationResult(
            operation_id=UUID(operation_id) if isinstance(operation_id, str) else operation_id,
            state=ProviderOperationState.SUCCEEDED,
            external_id=self._external_id(token),
            outputs=[output],
            usage=[receipt],
            provenance=Provenance.FAKE_SYNTHETIC,
        )

    def fetch_output(self, output: Any) -> bytes:  # noqa: ARG002
        return b"at18-paid-unit-payload"


# --- A-T18: the paid unit step -----------------------------------------------------------------


class ParkPoint(Exception):
    """The step parked at a named boundary for the test to drive the race."""


def persist_asset(db: Database, *, season_id=None, episode_id=None):
    """The collector's ``persist``: register the provider output as a
    PROVISIONAL asset row (scoped to the unit's season/episode), idempotent on
    the object key."""

    def persist(tx, output):  # noqa: ANN001, ANN202
        from microdrama.persistence.db import insert_row

        existing = tx.fetchone(
            "SELECT id FROM assets WHERE object_key = %s", (output.provider_ref,)
        )
        if existing is not None:
            row = tx.fetchone(
                "SELECT id, object_key, sha256 FROM assets WHERE object_key = %s",
                (output.provider_ref,),
            )
            return SimpleNamespace(
                asset_id=row["id"], object_key=row["object_key"], sha256=row["sha256"]
            )
        asset_id = uuid.uuid4()
        insert_row(
            tx,
            "assets",
            {
                "id": asset_id,
                "asset_kind": "IMAGE",
                "object_key": output.provider_ref,
                "sha256": output.sha256,
                "size_bytes": output.size_bytes,
                "media_type": output.media_type,
                "state": "PROVISIONAL",
                "provenance": "FAKE_SYNTHETIC",
                "season_id": season_id,
                "episode_id": episode_id,
                "descriptor": {
                    "schema_version": "1.0",
                    "asset_id": str(asset_id),
                    "kind": "IMAGE",
                    "object_key": output.provider_ref,
                    "sha256": output.sha256,
                    "media_type": output.media_type,
                },
            },
        )
        return SimpleNamespace(
            asset_id=asset_id, object_key=output.provider_ref, sha256=output.sha256
        )

    return persist


def settle_usage(world, result_holder: dict, *, crash_at: str | None = None):
    """The collector's ``settle``: post the receipt exactly once (the canonical
    receipt id is stable per operation, so record_usage is idempotent). A-T18
    boundary (3) dies HERE — after the collector's result commit, before the
    receipt/settle — when ``crash_at`` is 'result'."""

    def settle() -> None:
        point = crash_at or os.environ.get("MICRODRAMA_TEST_CRASH_AT")
        if point == "result":
            os._exit(1)  # noqa: PLW0213 - the deliberate child death
        receipt = result_holder.get("receipt")
        if receipt is None:
            return
        world.budget.record_usage(receipt)

    return settle


def paid_unit_step(
    world,  # noqa: ANN001
    *,
    scenario: str | None = None,
    crash_at: str | None = None,
    park_at: str | None = None,
    park_seconds: float | None = None,
):
    """The A-T18 generic paid unit: reserve → fenced begin_v3 → submit → poll →
    collect → settle → finish, recovery-aware on re-run (the durable operation
    plus journal evidence decide — never a blind resubmit)."""

    def handler(context: Any) -> Any:
        try:
            return _run(context)
        except ParkPoint:
            raise
        except BaseException as exc:  # noqa: BLE001 - journaled for the test's diagnosis
            _journal_append(
                world.db,
                uuid5(JOURNAL_NS, f"err:{context.job.id}"),
                "gen.error",
                {"error": repr(exc)[:400]},
            )
            raise

    def _run(context: Any) -> Any:
        from microdrama.contracts.cost import BudgetReservationRequest, ExposureCeilings
        from microdrama.contracts.enums import (
            BudgetCategory,
            BudgetScopeKind,
            PriceUnit,
            ProviderOperationState,
            QueueName,
        )
        from microdrama.contracts.errors import NeedsReconciliation
        from microdrama.core import provider_ops
        from microdrama.core.jobs import LlmNeedsReconciliation, Succeeded
        from microdrama.core.v3_collect import collect_paid_result, paid_submit_admission
        from microdrama.testing.fakes import fake_price_quote

        env_scenario = scenario or os.environ.get("MICRODRAMA_TEST_SCENARIO", "normal")
        env_crash = crash_at or os.environ.get("MICRODRAMA_TEST_CRASH_AT")
        env_park = park_at or os.environ.get("MICRODRAMA_TEST_PARK_AT")
        env_park_s = park_seconds
        if env_park_s is None:
            env_park_s = float(os.environ.get("MICRODRAMA_TEST_PARK_SECONDS", "0"))
        provider = JournalGenerationProvider(
            world.db, scenario=env_scenario, clock=world.fakes.clock.now
        )

        db, jobs, budget = world.db, world.jobs, world.budget
        job = context.job
        token = f"at18:{job.id}"
        # the WORLD clock (the child runs the wall clock; in-process tests run
        # the fake clock) — every guard validates against the same instant
        now = world.fakes.clock.now()

        def mark(point: str) -> None:
            if env_park == point:
                _journal_append(
                    db, uuid5(JOURNAL_NS, f"park:{job.id}"), "gen.parked", {"point": point}
                )
                if env_park_s and env_park_s > 0:
                    time.sleep(env_park_s)
                else:
                    raise ParkPoint(point)
            if env_crash == point:
                os._exit(1)  # noqa: PLW0213 - the deliberate child death

        # 1. the hold — idempotent on the stable request identity
        price = fake_price_quote(unit=PriceUnit.GPU_SECOND)
        reservation = budget.reserve(
            BudgetReservationRequest(
                request_id=uuid5(JOURNAL_NS, f"hold:{token}"),
                semantic_key=f"at18-hold:{job.id}",
                scope_kind=BudgetScopeKind.EPISODE,
                episode_id=job.episode_id,
                season_id=job.season_id,
                category=BudgetCategory.GPU_GENERATION,
                queue=QueueName.PRODUCTION,
                provider=provider.provider_id,
                operation_kind="render.comfy",
                price=price,
                ceilings=ExposureCeilings(timeout_ms=60_000, max_units=1),
                worst_case_micro_usd=1_000_000,
                expires_at=price.as_of + timedelta(days=90),
                step_key="step_06",
            )
        )

        # 2. the durable operation under the fenced admission seam
        with db.transaction() as tx:
            job_row = tx.fetchone("SELECT * FROM jobs WHERE id = %s", (job.id,))
            paid_submit_admission(tx, job_row=job_row, worker_id=context.worker_id, jobs=jobs)
            op_row = tx.fetchone(
                "SELECT * FROM provider_operations WHERE job_id = %s ORDER BY created_at LIMIT 1",
                (job.id,),
            )
            if op_row is None:
                operation = provider_ops.begin_v3(
                    tx,
                    provider=provider.provider_id,
                    operation_kind="render.comfy",
                    client_token=token,
                    request_hash=hashlib.sha256(token.encode()).hexdigest(),
                    job_id=job.id,
                    deadline_at=now + timedelta(minutes=30),
                    now=now,
                    reservation_id=reservation.id,
                    episode_id=job.episode_id,
                )
                op_row = tx.fetchone(
                    "SELECT * FROM provider_operations WHERE id = %s", (operation.operation_id,)
                )
            elif op_row["state"] == "UNKNOWN":
                # UNKNOWN without a recoverable external id: the operator owns
                # it; never a blind resubmit (A-T18)
                raise LlmNeedsReconciliation(
                    invocation_id=str(op_row["id"]),
                    detail="operation UNKNOWN without a recoverable external id",
                )
        mark("begin")

        # 3. submit — or adopt the journal evidence when the provider already
        #    accepted (crash window 2): exactly one accepted submission, ever
        if op_row["state"] == "PENDING_SUBMIT":
            evidence = provider.reconcile(op_row)
            if evidence.state is ProviderOperationState.NOT_FOUND:
                request = SimpleNamespace(client_token=token)  # the provider's key
                try:
                    result = provider.submit(op_row, request)
                except NeedsReconciliation:
                    with db.transaction() as tx:
                        provider_ops.record_result(
                            tx,
                            op_row["id"],
                            provider._result(op_row, "UNKNOWN"),  # noqa: SLF001
                            now=now,
                        )
                    raise LlmNeedsReconciliation(
                        invocation_id=str(op_row["id"]),
                        detail="ambiguous submit; the provider never journaled it",
                    ) from None
                mark("accept")
                with db.transaction() as tx:
                    provider_ops.record_result(tx, op_row["id"], result, now=now)
            else:
                mark("accept")
                with db.transaction() as tx:
                    provider_ops.record_result(tx, op_row["id"], evidence, now=now)
        mark("submitted")

        # 4. the result — the COLLECTOR records it inside its one transaction
        # (an already-SUCCEEDED op, on recovery, takes the collector's replay
        # path: no re-record, no re-install, settlement re-derived)
        result = provider.status(op_row)

        # 5. the one collector transaction + the after-commit settlement
        def accept(tx, job_row, assets):  # noqa: ANN001, ANN202
            for asset in assets:
                tx.execute("UPDATE assets SET state = 'ACCEPTED' WHERE id = %s", (asset.asset_id,))

        settled = settle_usage(world, {"receipt": (result.usage or [None])[0]})
        collected = collect_paid_result(
            db,
            jobs=jobs,
            job_id=job.id,
            operation_id=op_row["id"],
            result=result,
            now=now,
            prepared=list(result.outputs),
            persist=persist_asset(db, season_id=job.season_id, episode_id=job.episode_id),
            accept=accept,
            settle=settled,
            worker_id=context.worker_id,
            receipt_refs=[{"kind": "usage", "id": r.receipt_id} for r in result.usage],
        )
        mark("collect")
        return Succeeded(result={"operation": str(op_row["id"]), "installed": collected.installed})

    return handler


def install_test_job_types() -> None:
    """Idempotently register the A-T8/A-T18 catalog (enqueue/claim validate specs)."""
    from microdrama.contracts.jobs import JobSpec
    from microdrama.contracts.v3 import V3ScopedStepInput
    from microdrama.core.jobs import JOB_SPECS_BY_TYPE

    for job_type, queue, paid in (
        (SLEEP_PRODUCTION, QueueName.PRODUCTION, False),
        (OK_PRODUCTION, QueueName.PRODUCTION, False),
        (OK_PUBLICATION, QueueName.PUBLICATION, False),
        (OK_COMMUNITY, QueueName.COMMUNITY, False),
    ):
        JOB_SPECS_BY_TYPE[job_type] = JobSpec(
            job_type,
            queue,
            "at8",
            TestStepInput,
            paid,
            description="A-T8 test-only worker child step",
        )
    # A-T18: a TRACKED paid job — the payload carries the fence input (0035)
    JOB_SPECS_BY_TYPE[PAID_UNIT] = JobSpec(
        PAID_UNIT,
        QueueName.PRODUCTION,
        "at18",
        V3ScopedStepInput,
        True,
        description="A-T18 test-only paid unit step",
    )


def factory(settings: Settings, dsn: str):  # noqa: ANN201 - the CLI seam contract
    """The ``MICRODRAMA_TEST_WORKER_WORLD`` target: (world, db, handlers, v3 types).

    Builds the same composed pipeline world the real CLI builds (real
    migrations guard respected by the caller), on the wall clock, with the
    A-T8/A-T18 test handlers installed — never a production handler. The
    returned v3 type set is what the deployment DECLARES it serves (A1 §7).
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
        PAID_UNIT: paid_unit_step(world),
    }
    return world, db, handlers, frozenset({PAID_UNIT})


__all__ = [
    "JOURNAL_NS",
    "OK_COMMUNITY",
    "OK_PRODUCTION",
    "OK_PUBLICATION",
    "PAID_UNIT",
    "SLEEP_PRODUCTION",
    "JournalGenerationProvider",
    "ParkPoint",
    "TestStepInput",
    "factory",
    "install_test_job_types",
    "paid_unit_step",
    "persist_asset",
    "settle_usage",
]

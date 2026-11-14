"""The A0 test world: the real JobService, the real WorkerRuntime, a real test V3
handler that calls ``LlmStep.ensure``, and the fake gateway client (§5.8) in
place of the host service. Real PostgreSQL; no sockets, no models, no network.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from microdrama.config import Settings
from microdrama.contracts.enums import ExecutionMode, Provenance, QueueName
from microdrama.contracts.jobs import EpisodeStepInput
from microdrama.core.clock import UuidIds
from microdrama.core.jobs import (
    Failed,
    JobService,
    LlmBlocked,
    LlmCancelled,
    LlmDeferred,
    LlmLeaseLost,
    LlmNeedsReconciliation,
    LlmWait,
    Succeeded,
)
from microdrama.llm.step import FrozenLlmCall, LlmCallFailed, LlmStep
from microdrama.persistence import Database
from microdrama.testing.fakes.common import FakeClock
from microdrama.testing.fakes.llm_gateway import FakeLlmGatewayClient
from microdrama.workers import QueueSlots, WorkerDeployment, WorkerRuntime

T0 = datetime(2026, 11, 12, 8, 0, tzinfo=UTC)

#: fractional JSON-schema bounds: arbitrary JSON must round-trip byte-exactly
#: as TEXT (A0R-10 / A0-10)
SCHEMA_TEXT = (
    '{"properties": {"confidence": {"type": "number", "minimum": 0.25, "maximum": 0.75},'
    ' "line": {"type": "string"}}, "required": ["line"], "type": "object"}'
)


class LlmWorld:
    def __init__(self, db: Database) -> None:
        self.db = db
        self.clock = FakeClock(T0)
        self.jobs = JobService(db, self.clock, UuidIds())
        self.client = FakeLlmGatewayClient()
        self.settings = Settings(
            execution_mode=ExecutionMode.PAID_BENCHMARK,
            paid_requests_enabled=True,
            llm_route="subscription",
        )
        self.step = LlmStep(
            self.jobs,
            db,
            self.client,
            self.clock,
            self.settings,
            expected_policy_identity="fake-identity",
            provenance=Provenance.FAKE_SYNTHETIC,
        )
        self._counter = 0

    # -- jobs --------------------------------------------------------------------------------

    def enqueue_llm_job(self) -> uuid.UUID:
        self._counter += 1
        episode = uuid.uuid4()
        with self.db.transaction() as tx:
            result = self.jobs.enqueue(
                tx,
                job_type="qa.technical",
                semantic_key=f"llm-a0:{self._counter}:{uuid.uuid4().hex[:8]}",
                payload=EpisodeStepInput(episode_id=episode),
                episode_id=episode,
            )
        return result.job_id

    def job_row(self, job_id: uuid.UUID) -> dict:
        with self.db.transaction(readonly=True) as tx:
            row = tx.fetchone("SELECT * FROM jobs WHERE id = %s", (job_id,))
        assert row is not None
        return dict(row)

    def op_row(self, job_id: uuid.UUID) -> dict:
        with self.db.transaction(readonly=True) as tx:
            row = tx.fetchone(
                "SELECT * FROM provider_operations WHERE job_id = %s ORDER BY created_at DESC",
                (job_id,),
            )
        assert row is not None
        return dict(row)

    def invocation_row(self, logical_call_id: str) -> dict:
        with self.db.transaction(readonly=True) as tx:
            row = tx.fetchone(
                "SELECT * FROM llm_invocations WHERE logical_call_id = %s", (logical_call_id,)
            )
        assert row is not None
        return dict(row)

    # -- runtime -------------------------------------------------------------------------------

    def runtime(self, handler, *, name: str = "worker-1", lease_ms: int = 300_000) -> WorkerRuntime:
        deployment = WorkerDeployment(
            name=name,
            slots=(QueueSlots(QueueName.PRODUCTION, 1),),
            handlers={"qa.technical": handler},
            lease_ms=lease_ms,
        )
        return WorkerRuntime(self.jobs, self.db, self.clock, deployment)

    def call_for(self, job_id, key: str = "llm-v3") -> FrozenLlmCall:
        return FrozenLlmCall(
            logical_call_id=f"{key}:{job_id}",
            profile="dramabox-llm",
            model="sonnet",
            prompt_text="write one thai micro-drama log line",
            schema_text=SCHEMA_TEXT,
            max_budget_microusd=1_000_000,
            deadline_s=60,
            policy_identity="fake-identity",
        )


def make_llm_handler(world: LlmWorld, *, key: str = "llm-v3"):
    """A real V3 handler: every claim drives the step; the §5.2 signals propagate
    to the runtime, everything else becomes an ordinary outcome."""

    def handler(ctx):
        call = world.call_for(ctx.job.id, key=key)
        try:
            done = world.step.ensure(ctx, call)
        except (
            LlmWait,
            LlmDeferred,
            LlmBlocked,
            LlmLeaseLost,
            LlmCancelled,
            LlmNeedsReconciliation,
        ):
            raise  # the runtime translates these (§5.2)
        except LlmCallFailed as exc:
            return Failed(error_code=exc.outcome, detail="the llm call failed")
        # the structured output is carried as canonical TEXT (A0R-10): jobs.outcome
        # is integer-guarded JSONB and must never hold fractional numbers
        return Succeeded(result={"structured_output_text": done.structured_output_text})

    return handler


__all__ = ["SCHEMA_TEXT", "LlmWorld", "make_llm_handler"]

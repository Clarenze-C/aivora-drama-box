"""The worker runtime: reserved concurrency, shared throttles, GPU ownership (T028).

Builds on the frozen ``JobService`` (durable jobs, leased claims, typed
outcomes) and the frozen ``JOB_SPECS`` routing — this module never chooses a
queue for a job and never re-implements a gate. Truth rules (IMP-06, MD-013):

- **Reserved concurrency per queue.** One ``run_cycle`` visits every queue the
  deployment serves and executes at most ``slots`` jobs per queue. A comment
  flood can fill the community slots of every cycle; the publication and
  production slots are structurally separate and are visited in the same
  cycle, so due releases keep moving (AT-08). Slots are admission counts, not
  threads — the runtime is single-threaded and synchronous by house rule.
- **The shared limiter gates provider-bound job types before the handler.**
  A ``bindings`` entry maps a job type to the job-input field carrying its
  shared-bucket key. A denial finishes the job as ``RetryLater`` with the
  limiter's own ``retry_after_ms`` — the handler never runs, and the next
  claim re-acquires from scratch: a retry cannot bypass the limiter. (By
  frozen ``JobService`` semantics each re-claim consumes an attempt —
  deployments size ``max_attempts`` so a rate wait cannot exhaust a healthy
  job; that truth is pinned in tests, not hidden.)
- **Initial one-episode GPU ownership.** While a lease-held ``render.shot``
  for an episode is RUNNING, another render for the same episode defers — one
  episode owns the pipeline's GPU window at a time (the rendering lane's
  pod-lease ownership sits underneath as the paid-side backstop).
- **Crashes resume without duplicate effects.** A worker that dies mid-job
  leaves the lease to expire; the janitor requeues it, and job semantic keys
  plus handler idempotency keep the effect once. The runtime never repeats an
  ambiguous provider operation itself — that is NEEDS_RECONCILIATION
  territory, owned by the frozen job service.
- **Capability pinning decision (open item from the T025/T026 wave):**
  ``CommunityProvider`` has no capability surface, so the runtime does NOT
  invent one. Community job admission stays exactly what the frozen specs and
  the community service's own policy gates allow; real platform COMMENT_*
  capability pinning waits for T032's account qualification, where capability
  evidence exists. Recorded here so the decision is findable.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any
from uuid import UUID

from microdrama.contracts.enums import DeferReason, JobStatus, ProviderOperationState, QueueName
from microdrama.contracts.errors import DuplicateSemanticKey, MicrodramaError, SchemaInvalid
from microdrama.contracts.infra import Clock, RateLimiter
from microdrama.core.jobs import (
    Deferred,
    Failed,
    Job,
    JobContext,
    JobOutcome,
    JobService,
    LlmBlocked,
    LlmCancelled,
    LlmDeferred,
    LlmLeaseLost,
    LlmNeedsReconciliation,
    LlmWait,
    NeedsReconciliation,
    RetryLater,
    Succeeded,
    WaitExternal,
)
from microdrama.core.provider_ops import V3_REARM_ADMITS
from microdrama.core.v3_tracks import ScopeCancelled, StaleContentRevision
from microdrama.persistence.db import Database, Tx
from microdrama.workers.name_lock import WorkerOwnershipLost, lease_identity

# Job types whose paid GPU work makes episodes mutually exclusive initially.
GPU_EXCLUSIVE_TYPES: frozenset[str] = frozenset({"render.shot"})

#: A3R-6 (ruling A): the operation states whose next dispatch BEGINS new paid
#: work — a pending submit, or a source state the V3 paid rearm admits (a
#: settled NOT_FOUND re-enters dispatch through the reconciler→janitor requeue
#: lane as a rearm). Built from the same ``V3_REARM_ADMITS`` that
#: ``resubmit_allowed_v3``'s guard consumes, so the admission gate cannot
#: drift from the rearm's own admission set (a3r6-fix-REPORT.md §4).
_V3_ADMITS_DISPATCH = frozenset({ProviderOperationState.PENDING_SUBMIT}) | V3_REARM_ADMITS

#: A handler receives the claimed job with its validated input and returns a
#: typed outcome for the frozen job service to record (same shape T027 uses).
Handler = Callable[["JobContext"], "JobOutcome"]


@dataclass(frozen=True)
class QueueSlots:
    """Reserved concurrency for one queue inside one deployment."""

    queue: QueueName
    slots: int

    def __post_init__(self) -> None:
        if self.slots < 1:
            raise SchemaInvalid("a queue reservation needs at least one slot")


#: Job types whose provider calls make them subject to shared-bucket admission
#: in the composed runtime (build-review F04): every publication submit/poll and
#: community action spends one shared per-account allowance. A composed
#: deployment that serves one of these types without a binding cannot enforce
#: the quota and refuses to build — an unbound limiter is decoration, not a limit.
PROVIDER_BOUND_TYPES: frozenset[str] = frozenset(
    {
        "publish.submit_slot",
        "publish.poll_status",
        "publish.reconcile_slot",
        "community.ingest_event",
        "community.respond",
        "community.deliver_dm",
        "community.optimize_metadata",
    }
)

#: How a deployment derives a job's shared-bucket key: the input field that
#: carries it, or a callable over the claimed job (for keys composed from
#: several fields, e.g. provider:account).
KeyBinding = "str | Callable[[Job], str]"


@dataclass(frozen=True)
class WorkerDeployment:
    """Deployment definition the integrator owns: queues, slots, handlers, bindings.

    ``name`` identifies the worker process in leases. Handlers are frozen
    job-type callables (e.g. T027's ``analytics_handlers``); ``bindings`` maps
    a job type to its shared limiter key: either the input field that carries
    the key, or a callable over the claimed job (e.g. composing
    ``provider:account`` from a slot's platform and account). A deployment that
    serves a PROVIDER_BOUND type must bind it — building refuses otherwise.
    """

    name: str
    slots: tuple[QueueSlots, ...]
    handlers: Mapping[str, Handler]
    limiter: RateLimiter | None = None
    bindings: Mapping[str, KeyBinding] = field(default_factory=dict)
    lease_ms: int = 300_000
    #: A3 §5.1/§9 (A-T18): the V3-era types this deployment explicitly serves.
    #: A1 §7 still refuses every OTHER v3-workflow job (a V3 job never runs a
    #: V1 handler); an empty set — the default — keeps A1 §7's refusal
    #: unconditional, so every V1 composition's behaviour is unchanged.
    v3_job_types: frozenset[str] = frozenset()
    #: A3 D-7: an optional pre-dispatch gate evaluated live on every admission
    #: (never cached): non-empty blockers defer the job with
    #: ``DeferReason.BUDGET`` (the waiting view's WAITING_BUDGET) without
    #: running the handler. The production composition registers none (A6's).
    dispatch_admission: Callable[[Tx, Job], list[str]] | None = None

    def __post_init__(self) -> None:
        if self.limiter is None:
            return
        unbound = PROVIDER_BOUND_TYPES & set(self.handlers) - set(self.bindings)
        if unbound:
            raise SchemaInvalid(
                "a limiter is configured but provider-bound job types have no "
                "shared-bucket bindings; their quota would not be enforced",
                job_types=sorted(unbound),
            )

    def slots_for(self, queue: QueueName) -> int:
        for slot in self.slots:
            if slot.queue is queue:
                return slot.slots
        return 0


@dataclass(frozen=True)
class RunReport:
    """What one execution did — evidence for tests and operators."""

    queue: QueueName
    job_id: UUID
    job_type: str
    action: str  # EXECUTED | FAILED | RATE_DEFERRED | GPU_DEFERRED
    detail: str = ""


@dataclass(frozen=True)
class CycleReport:
    """One pass over every reserved queue."""

    reports: tuple[RunReport, ...] = ()
    idle_queues: tuple[QueueName, ...] = ()


class WorkerRuntime:
    """Claim→throttle→execute→finish for one deployment.

    A3 §5.1 (N3R3-3): a deployment may carry an ``incarnation`` token and the
    process's ``name_lock``. The token makes every lease identity
    process-unique (``<name>#<token>``), so a disconnected old process can
    never act on its same-name replacement's leases; the name lock is checked
    before every new claim and every guarded write, and a lost check raises
    ``WorkerOwnershipLost`` — the worker exits rather than run unowned.
    """

    def __init__(
        self,
        jobs: JobService,
        db: Database,
        clock: Clock,
        deployment: WorkerDeployment,
        *,
        incarnation: str | None = None,
        name_lock: Any | None = None,
    ) -> None:
        self._jobs = jobs
        self._db = db
        self._clock = clock
        self._deployment = deployment
        self._lease_identity = lease_identity(deployment.name, incarnation)
        # B1 §6 (B1-11): the deployment's immutable handler-availability set —
        # frozen once at startup and passed into every claim, so unavailable
        # B1-registry types (story_v3.* on a track) are excluded from candidate
        # selection before any candidate row is locked.
        self._handler_job_types = frozenset(deployment.handlers)
        self._name_lock = name_lock
        if name_lock is not None:
            # A3R-2: propagate the ownership validator into every handler-facing
            # guarded mutation (``lease_guard``) and ``heartbeat`` — the runtime's
            # own boundary checks cannot fence a write made inside the handler.
            jobs.bind_ownership_validator(self._check_ownership)

    # --- ownership (A3 §5.1, N3R3-3) ----------------------------------------------------

    def _check_ownership(self) -> None:
        """Stop before any new claim or guarded write once the name is lost."""
        if self._name_lock is not None:
            self._name_lock.check()

    # --- cycles -------------------------------------------------------------------------

    def run_cycle(self, *, now: datetime | None = None) -> CycleReport:
        """Every reserved queue gets its slots this cycle, in declaration order.

        This is the anti-starvation guarantee: a deep community backlog cannot
        push a due publication job behind it, because each cycle serves every
        queue's reservation before the next cycle starts.
        """
        instant = now or self._clock.now()
        reports: list[RunReport] = []
        idle: list[QueueName] = []
        for slot in self._deployment.slots:
            served = 0
            for _ in range(slot.slots):
                self._check_ownership()
                job = self._jobs.claim(
                    slot.queue,
                    worker_id=self._lease_identity,
                    lease_ms=self._deployment.lease_ms,
                    now=instant,
                    handler_job_types=self._handler_job_types,
                )
                if job is None:
                    break
                reports.append(self._execute(job, now=instant))
                served += 1
            if served == 0:
                idle.append(slot.queue)
        return CycleReport(reports=tuple(reports), idle_queues=tuple(idle))

    def run_cycles(
        self, *, max_cycles: int = 100, now: datetime | None = None
    ) -> list[CycleReport]:
        """Run cycles until every queue is idle or ``max_cycles`` is reached."""
        cycles: list[CycleReport] = []
        for _ in range(max_cycles):
            cycle = self.run_cycle(now=now)
            cycles.append(cycle)
            if len(cycle.idle_queues) == len(self._deployment.slots):
                break
        return cycles

    # --- execution ------------------------------------------------------------------------

    def _execute(self, job: Job, *, now: datetime) -> RunReport:
        defer = self._throttle(job)
        if defer is None and self._episode_gpu_busy(job):
            defer = RetryLater(error_code="GPU_EPISODE_BUSY", retry_after_ms=5_000)
        if defer is not None:
            action = "GPU_DEFERRED" if defer.error_code == "GPU_EPISODE_BUSY" else "RATE_DEFERRED"
            if defer.error_code == "RATE_LIMITED":
                # A rate wait is not a transport failure: returning the job to
                # RETRY_WAIT without restoring the attempt would let healthy
                # work silently exhaust its attempt allowance on quota waits
                # (build-review F04).
                self._check_ownership()
                self._jobs.defer(
                    job.id,
                    worker_id=self._lease_identity,
                    retry_after_ms=defer.retry_after_ms,
                    now=now,
                )
            else:
                self._finish(job, defer, now=now)
            return RunReport(job.queue, job.id, job.job_type, action, defer.error_code)
        handler = self._deployment.handlers.get(job.job_type)
        # A3R-6 (ruling A): the forecast gate is an ADMISSION gate (§3.2's
        # split) — it is evaluated only for a dispatch that may BEGIN new paid
        # work: no provider operation yet, or one in ``_V3_ADMITS_DISPATCH``
        # (a pending submit, or the settled NOT_FOUND operation whose next
        # dispatch is the rearm). Every other state is observation
        # (SUBMITTED/RUNNING), settlement (the terminal states) or
        # REFUSED_PRELAUNCH (its rearm is the unmetered llm.subscription path):
        # a new-admission budget refusal must never block it — deferring it
        # would push the job into NEEDS_RECONCILIATION and strand the paid
        # unit from its handler.
        blockers = (
            []
            if self._deployment.dispatch_admission is None or not self._begins_paid_work(job)
            else self._dispatch_blockers(job)
        )
        if blockers:
            # A3 D-7: the composition's pre-dispatch gate refuses dispatch with
            # live-evaluated blockers (never cached); the job defers BUDGET —
            # the waiting view's WAITING_BUDGET — and the handler never runs.
            self._check_ownership()
            self._jobs.defer(
                job.id,
                worker_id=self._lease_identity,
                retry_after_ms=60_000,
                now=now,
                reason=DeferReason.BUDGET,
            )
            return RunReport(
                job.queue, job.id, job.job_type, "BUDGET_DEFERRED", "; ".join(blockers)[:500]
            )
        if self._workflow_refused(job):
            # A1 §7: unsupported V3 execution refuses before any effect — a V3 job
            # never runs a V1 handler (V3 job types are distinct, registered per
            # phase). A3 §5.1/§9: a deployment may explicitly declare the V3-era
            # types it serves (``v3_job_types``) — undeclared V3 execution still
            # refuses exactly as A1 §7 ruled.
            outcome = Failed(
                error_code="WORKFLOW_MISMATCH",
                detail=f"job {job.id} belongs to a v3 season; no v1 handler may run it",
            )
        elif handler is None:
            outcome = Failed(
                error_code="NO_HANDLER",
                detail=f"deployment {self._deployment.name} has no handler for {job.job_type}",
            )
        else:
            context = self._jobs.context(job, self._lease_identity)
            try:
                outcome = handler(context)
            # A0 §5.2: signals are translated before generic exception handling —
            # a MicrodramaError raised by the step is still an attempt failure below.
            except LlmWait as signal:
                outcome = WaitExternal(
                    external_id=signal.external_id, poll_after_ms=signal.poll_after_ms
                )
            except LlmDeferred as signal:
                outcome = Deferred(reason=signal.reason, retry_after_ms=signal.retry_after_ms)
            except LlmBlocked as signal:
                outcome = Failed(error_code="LLM_BLOCKED", detail=signal.detail[:500])
            except LlmCancelled:
                # §5.1: the gateway confirmed the cancellation
                outcome = Failed(error_code="CANCELLED", detail="llm invocation cancelled")
            except LlmNeedsReconciliation as signal:
                outcome = NeedsReconciliation(
                    detail=signal.detail[:500], external_id=signal.invocation_id
                )
            except LlmLeaseLost:
                # Stop every guarded write and never finish: the durable operation stays
                # in flight; the janitor quarantines the expired job and the reconciler
                # resolves it under its own authority (A0 §5.1 lease-loss contract).
                return RunReport(
                    job.queue,
                    job.id,
                    job.job_type,
                    "LEASE_LOST",
                    "no finish; left for reconciliation",
                )
            except WorkerOwnershipLost:
                # A3R-2: the ownership check inside a handler-facing guarded
                # mutation or heartbeat fired — stop IMMEDIATELY, never a Failed
                # attempt, never a finish; the process exits non-zero at the run
                # loop rather than run unowned (A3 §5.1's N3R3-3 discipline).
                raise
            except (StaleContentRevision, ScopeCancelled) as error:
                # A3 §3.2: an admission seam (enqueue/claim pre-checks shrank the
                # window; the submit/collect seam closed it) rejected this dispatch —
                # the job finishes CANCELLED with the fence's own error code, never
                # a generic Failed.
                self._check_ownership()
                self._jobs.finish_admission_cancelled(
                    job.id,
                    worker_id=self._lease_identity,
                    error_code=(
                        "STALE_CONTENT"
                        if isinstance(error, StaleContentRevision)
                        else "SCOPE_CANCELLED"
                    ),
                    reason=error.code.lower(),
                    now=now,
                )
                return RunReport(job.queue, job.id, job.job_type, "CANCELLED", error.code)
            except MicrodramaError as error:
                outcome = Failed(error_code=error.code, detail=error.message)
            except Exception as error:  # a handler bug fails the attempt, never the worker
                outcome = Failed(error_code=type(error).__name__, detail=str(error)[:500])
        if isinstance(outcome, Deferred):
            # A0 §5.2: a deferral is handled before ordinary completion — it never
            # reaches finish(), whose in-flight rules would quarantine instead.
            self._check_ownership()
            self._jobs.defer(
                job.id,
                worker_id=self._lease_identity,
                retry_after_ms=outcome.retry_after_ms,
                now=now,
                reason=outcome.reason,
            )
            return RunReport(job.queue, job.id, job.job_type, "RATE_DEFERRED", outcome.reason.value)
        self._finish(job, outcome, now=now)
        if isinstance(outcome, Failed):
            action, detail = "FAILED", outcome.error_code
        elif isinstance(outcome, RetryLater):
            action, detail = "RATE_DEFERRED", outcome.error_code
        else:
            action, detail = "EXECUTED", type(outcome).__name__
        return RunReport(job.queue, job.id, job.job_type, action, detail)

    def _workflow_refused(self, job: Job) -> bool:
        """A1 §7: a V3 job must never run a V1 handler (plain read, no lock).

        A3 §5.1/§9: a job type the deployment explicitly declared (``v3_job_types``)
        is served by THIS deployment's own handler, so A1 §7's fallthrough refusal
        does not apply to it; every undeclared v3-workflow job still refuses."""
        from microdrama.core.workflow import season_workflow_version

        if job.job_type in self._deployment.v3_job_types:
            return False
        if job.season_id is None and job.episode_id is None:
            return False
        with self._db.transaction(readonly=True) as tx:
            version = season_workflow_version(
                tx, season_id=job.season_id, episode_id=job.episode_id
            )
        return version is not None and version != "v1"

    def _begins_paid_work(self, job: Job) -> bool:
        """A3R-6 (ruling A): does this dispatch BEGIN new paid work under §3.2's
        split? True when the job owns no provider operation yet (a fresh
        admission), or when its operation's state is in ``_V3_ADMITS_DISPATCH``
        (a PENDING_SUBMIT submit, or a settled NOT_FOUND operation whose next
        dispatch re-arms it through ``resubmit_allowed_v3``). Every other state
        — SUBMITTED/RUNNING observation, the terminal settlements, or
        REFUSED_PRELAUNCH whose rearm is the unmetered llm.subscription path —
        is observation/settlement of EXISTING paid work: the admission gate
        does not apply to it (a V3 step owns one durable operation per job,
        the ``client_token`` identity)."""
        with self._db.transaction(readonly=True) as tx:
            row = tx.fetchone(
                "SELECT state FROM provider_operations WHERE job_id = %s LIMIT 1", (job.id,)
            )
            return row is None or ProviderOperationState(row["state"]) in _V3_ADMITS_DISPATCH

    def _dispatch_blockers(self, job: Job) -> list[str]:
        """A3 D-7: the pre-dispatch gate, evaluated live on every admission."""
        gate = self._deployment.dispatch_admission
        if gate is None:
            return []
        with self._db.transaction(readonly=True) as tx:
            return list(gate(tx, job))

    def _throttle(self, job: Job) -> RetryLater | None:
        """Shared-bucket admission for bound job types; None means run."""
        if self._deployment.limiter is None:
            return None
        binding = self._deployment.bindings.get(job.job_type)
        if binding is None:
            return None
        if callable(binding):
            key = binding(job)
        else:
            key = str(job.input.get(binding, "")) if isinstance(job.input, dict) else ""
        if not key:
            raise SchemaInvalid(
                "limiter binding produced an empty shared-bucket key",
                job_type=job.job_type,
                field=binding if not callable(binding) else "<resolver>",
            )
        decision = self._deployment.limiter.try_acquire(key)
        if decision.allowed:
            return None
        return RetryLater(
            error_code="RATE_LIMITED",
            retry_after_ms=decision.retry_after_ms or 1_000,
        )

    def _episode_gpu_busy(self, job: Job) -> bool:
        """True while another lease-held render of the same episode is RUNNING."""
        if job.job_type not in GPU_EXCLUSIVE_TYPES or job.episode_id is None:
            return False
        with self._db.transaction(readonly=True) as tx:
            other = tx.fetchone(
                "SELECT id FROM jobs WHERE job_type = %s AND episode_id = %s "
                "AND status = %s AND id <> %s LIMIT 1",
                (job.job_type, job.episode_id, JobStatus.RUNNING.value, job.id),
            )
        return other is not None

    def _finish(self, job: Job, outcome: JobOutcome, *, now: datetime) -> None:
        self._check_ownership()
        self._jobs.finish(job.id, worker_id=self._lease_identity, outcome=outcome, now=now)


# --- helper handlers for deployments ----------------------------------------------------


def counting_handler(counter: dict[str, int], key: str) -> Handler:
    """A deterministic handler that records executions per key (tests/AT-08)."""

    def handle(context: JobContext) -> JobOutcome:
        counter[key] = counter.get(key, 0) + 1
        return Succeeded(result={"key": key})

    return handle


def effect_once_handler(
    db: Database,
    *,
    table: str,
    effect_key_column: str,
    effect_key: str,
) -> Handler:
    """A handler whose durable effect happens exactly once per key (crash tests).

    The effect row is UNIQUE on its key: the first run inserts it, any replay
    after a crash-resume sees the row and reports ``replayed`` — duplicate
    effects are structurally impossible, exactly like the real lanes' semantic
    keys.
    """

    def handle(context: JobContext) -> JobOutcome:
        from microdrama.persistence.db import insert_row

        try:
            with db.transaction() as tx:
                insert_row(
                    tx,
                    table,
                    {"id": context.job.id, effect_key_column: effect_key},
                    returning="id",
                )
        except DuplicateSemanticKey:
            return Succeeded(result={"effect": effect_key, "replayed": True})
        return Succeeded(result={"effect": effect_key, "replayed": False})

    return handle


__all__ = [
    "GPU_EXCLUSIVE_TYPES",
    "PROVIDER_BOUND_TYPES",
    "CycleReport",
    "QueueSlots",
    "RunReport",
    "WorkerDeployment",
    "WorkerRuntime",
    "counting_handler",
    "effect_once_handler",
]

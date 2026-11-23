"""Durable job queue on the ``jobs`` table: semantic-key enqueue, leased claims, typed outcomes.

Invariants:
- A job type, its queue and its input model come from ``contracts.jobs.JOB_SPECS``; callers cannot
  choose a queue, and input is validated against the spec's model before it is stored.
- Enqueue is idempotent on ``semantic_key``: the same type and input return the existing job; a
  different type or input is ``IdempotencyConflict``.
- A claim is one transaction that locks the row with ``FOR UPDATE SKIP LOCKED``. Two claimers never
  receive the same job. A QUEUED claim increments ``attempt``; polling a WAITING_EXTERNAL job does not.
- Only the worker holding an unexpired lease can finish, heartbeat or write a job's outcome.
- Every state change and its ``job.*`` outbox event commit in one transaction.
- Ambiguous external work is never blindly requeued: an expired lease with an in-flight
  provider operation goes to NEEDS_RECONCILIATION. Only an explicit reconciliation with evidence
  can resolve it, and never directly to SUCCEEDED from an automatic path.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any
from uuid import UUID

from microdrama.contracts.cost import ProviderOperationState
from microdrama.contracts.enums import DeferReason, JobStatus, QueueName
from microdrama.contracts.errors import (
    Conflict,
    IdempotencyConflict,
    InvalidTransition,
    NotFound,
    SchemaInvalid,
    Unauthorized,
)
from microdrama.contracts.hashing import canonical_hash
from microdrama.contracts.infra import Clock, IdGenerator
from microdrama.contracts.jobs import JOB_SPECS_BY_TYPE
from microdrama.contracts.primitives import ContractModel
from microdrama.contracts.principals import Principal
from microdrama.contracts.routes import JobStatusView
from microdrama.contracts.states import JOB_TRANSITIONS
from microdrama.core.auth import OWNER_OR_OPERATOR_KINDS, require_principal_kind
from microdrama.core.events import append_event
from microdrama.core.workflow import WorkflowMismatch, require_job_workflow
from microdrama.persistence.db import Database, Tx, jsonb, update_with_revision

_MAX_TEXT = 2000
_MAX_LEASE_MS = 24 * 60 * 60 * 1000
_IN_FLIGHT_OPERATIONS = (
    ProviderOperationState.PENDING_SUBMIT.value,
    ProviderOperationState.SUBMITTED.value,
    ProviderOperationState.RUNNING.value,
    ProviderOperationState.UNKNOWN.value,
)
#: A3R-3: the terminal operation states an already-recorded result may carry —
#: the settlement arm recognizes them instead of repeating the transition.
_TERMINAL_OPERATIONS = frozenset(
    {
        ProviderOperationState.SUCCEEDED.value,
        ProviderOperationState.FAILED.value,
        ProviderOperationState.CANCELLED.value,
        ProviderOperationState.NOT_FOUND.value,
        ProviderOperationState.REFUSED_PRELAUNCH.value,
    }
)


# --- outcomes a handler returns ---------------------------------------------------------


@dataclass(frozen=True)
class Succeeded:
    result: dict[str, Any]


@dataclass(frozen=True)
class WaitExternal:
    external_id: str
    poll_after_ms: int


@dataclass(frozen=True)
class RetryLater:
    error_code: str
    retry_after_ms: int


@dataclass(frozen=True)
class Failed:
    error_code: str
    detail: str = ""


@dataclass(frozen=True)
class Deferred:
    """An attempt-preserving wait with a closed-vocabulary reason (A0 §5.2).

    Handled before ordinary completion: it maps to ``JobService.defer()``, which refunds
    the claim's attempt increment only when this claim incremented it, and persists the
    reason on ``jobs.defer_reason``. Never returned while a linked provider operation is
    still in flight — ``defer()`` quarantines such a job instead.
    """

    reason: DeferReason
    retry_after_ms: int


@dataclass(frozen=True)
class NeedsReconciliation:
    detail: str
    external_id: str | None = None


JobOutcome = Succeeded | WaitExternal | RetryLater | Failed | NeedsReconciliation | Deferred


# --- handler signals (A0 §5.2; shared with phase A) --------------------------------------
#
# A handler may raise these instead of returning an outcome. The worker runtime
# translates them BEFORE generic exception handling; a plain ``MicrodramaError`` from a
# handler is still an attempt failure, never a signal.


class LlmWait(Exception):
    """The step submitted durable external work; translate to ``WaitExternal``."""

    def __init__(self, external_id: str, poll_after_ms: int) -> None:
        super().__init__(external_id)
        self.external_id = external_id
        self.poll_after_ms = poll_after_ms


class LlmDeferred(Exception):
    """The step hit a wait with a closed-vocabulary reason; translate to ``Deferred``."""

    def __init__(self, reason: DeferReason, retry_after_ms: int) -> None:
        super().__init__(reason.value)
        self.reason = reason
        self.retry_after_ms = retry_after_ms


class LlmBlocked(Exception):
    """The step settled its operation and then hit a hard block; ``Failed('LLM_BLOCKED')``."""

    def __init__(self, detail: str = "") -> None:
        super().__init__(detail)
        self.detail = detail


class LlmCancelled(Exception):
    """The invocation was cancelled (A0 §5.1); translate to ``Failed('CANCELLED')``."""

    def __init__(self, invocation_id: str) -> None:
        super().__init__(invocation_id)
        self.invocation_id = invocation_id


class LlmNeedsReconciliation(Exception):
    """The launch outcome is ambiguous (A0 §5.1); translate to NeedsReconciliation."""

    def __init__(self, invocation_id: str, detail: str = "") -> None:
        super().__init__(detail or invocation_id)
        self.invocation_id = invocation_id
        self.detail = detail


class LlmLeaseLost(Exception):
    """The lease guard refused a guarded write: stop writing and never finish.

    The durable operation stays in flight; the janitor quarantines the job and the
    reconciler resolves it under its own authority (A0 §5.1/§5.3)."""


# --- views ------------------------------------------------------------------------------


@dataclass(frozen=True)
class Job:
    id: UUID
    job_type: str
    job_version: int
    queue: QueueName
    semantic_key: str
    input_hash: str
    input: dict[str, Any] = field(repr=False)
    status: JobStatus
    priority: int
    attempt: int
    max_attempts: int
    run_after: datetime
    lease_owner: str | None
    lease_expires_at: datetime | None
    heartbeat_at: datetime | None
    external_id: str | None
    outcome: dict[str, Any] | None
    error_code: str | None
    season_id: UUID | None
    episode_id: UUID | None
    correlation_id: UUID | None
    causation_id: UUID | None
    created_at: datetime
    updated_at: datetime
    revision: int
    # A1 §2.4 (N1-9): the V3 work-scope identity — NULL for every V1 job.
    track: str | None = None
    extension_id: UUID | None = None
    logical_work_id: str | None = None
    replaces_job_id: UUID | None = None


@dataclass(frozen=True)
class JobContext:
    job: Job
    worker_id: str
    payload: ContractModel


@dataclass(frozen=True)
class EnqueueResult:
    job_id: UUID
    created: bool


def _job(row: Mapping[str, Any]) -> Job:
    return Job(
        id=row["id"],
        job_type=row["job_type"],
        job_version=row["job_version"],
        queue=QueueName(row["queue"]),
        semantic_key=row["semantic_key"],
        input_hash=row["input_hash"],
        input=row["input"],
        status=JobStatus(row["status"]),
        priority=row["priority"],
        attempt=row["attempt"],
        max_attempts=row["max_attempts"],
        run_after=row["run_after"],
        lease_owner=row["lease_owner"],
        lease_expires_at=row["lease_expires_at"],
        heartbeat_at=row["heartbeat_at"],
        external_id=row["external_id"],
        outcome=row["outcome"],
        error_code=row["error_code"],
        season_id=row["season_id"],
        episode_id=row["episode_id"],
        correlation_id=row["correlation_id"],
        causation_id=row["causation_id"],
        created_at=row["created_at"],
        updated_at=row["updated_at"],
        revision=row["revision"],
        track=row.get("track"),
        extension_id=row.get("extension_id"),
        logical_work_id=row.get("logical_work_id"),
        replaces_job_id=row.get("replaces_job_id"),
    )


# --- validation helpers -----------------------------------------------------------------


def _aware(value: datetime, name: str) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise SchemaInvalid(f"{name} must be timezone-aware")
    return value


def _text(value: object, name: str, *, limit: int = _MAX_TEXT) -> str:
    if not isinstance(value, str) or not value.strip() or len(value) > limit:
        raise SchemaInvalid(f"{name} must be a non-empty string of at most {limit} characters")
    return value


def _whole(value: object, name: str, *, minimum: int = 0) -> int:
    if not isinstance(value, int) or isinstance(value, bool) or value < minimum:
        raise SchemaInvalid(f"{name} must be an integer >= {minimum}")
    return value


def _lease_ms(value: object) -> int:
    lease = _whole(value, "lease_ms", minimum=1)
    if lease > _MAX_LEASE_MS:
        raise SchemaInvalid("lease_ms may not exceed 24 hours")
    return lease


def _worker(value: object) -> str:
    return _text(value, "worker_id", limit=200)


def _queue(value: QueueName | str) -> QueueName:
    try:
        return QueueName(value)
    except ValueError as exc:
        raise SchemaInvalid(f"unknown queue {value!r}") from exc


def _check_transition(current: JobStatus, target: JobStatus) -> None:
    if target not in JOB_TRANSITIONS.get(current, frozenset()):
        raise InvalidTransition(
            f"job {current.value} -> {target.value} is not allowed",
            from_state=current.value,
            to_state=target.value,
        )


def _finish_plan(
    row: Mapping[str, Any], outcome: JobOutcome, now: datetime
) -> tuple[JobStatus, dict[str, Any]]:
    """Target status and column changes for each handler outcome."""
    if isinstance(outcome, Succeeded):
        if not isinstance(outcome.result, dict):
            raise SchemaInvalid("Succeeded.result must be a JSON object")
        return JobStatus.SUCCEEDED, {
            "error_code": None,
            "outcome": {"kind": "SUCCEEDED", "result": outcome.result},
        }
    if isinstance(outcome, WaitExternal):
        external = _text(outcome.external_id, "external_id", limit=500)
        poll = _whole(outcome.poll_after_ms, "poll_after_ms")
        return JobStatus.WAITING_EXTERNAL, {
            "external_id": external,
            "run_after": now + timedelta(milliseconds=poll),
            "outcome": {"kind": "WAITING_EXTERNAL", "external_id": external, "poll_after_ms": poll},
        }
    if isinstance(outcome, RetryLater):
        code = _text(outcome.error_code, "error_code", limit=200)
        delay = _whole(outcome.retry_after_ms, "retry_after_ms")
        if row["attempt"] < row["max_attempts"]:
            return JobStatus.RETRY_WAIT, {
                "error_code": code,
                "run_after": now + timedelta(milliseconds=delay),
                "outcome": {"kind": "RETRY_LATER", "error_code": code, "retry_after_ms": delay},
            }
        final = f"MAX_ATTEMPTS:{code}"
        return JobStatus.FAILED, {
            "error_code": final,
            "outcome": {"kind": "FAILED", "error_code": final},
        }
    if isinstance(outcome, Failed):
        code = _text(outcome.error_code, "error_code", limit=200)
        detail = outcome.detail[:_MAX_TEXT] if isinstance(outcome.detail, str) else ""
        return JobStatus.FAILED, {
            "error_code": code,
            "outcome": {"kind": "FAILED", "error_code": code, "detail": detail},
        }
    if isinstance(outcome, NeedsReconciliation):
        detail = _text(outcome.detail, "detail")
        changes: dict[str, Any] = {
            "error_code": "NEEDS_RECONCILIATION",
            "outcome": {"kind": "NEEDS_RECONCILIATION", "detail": detail},
        }
        if outcome.external_id is not None:
            changes["external_id"] = _text(outcome.external_id, "external_id", limit=500)
        return JobStatus.NEEDS_RECONCILIATION, changes
    raise SchemaInvalid(f"unknown job outcome {type(outcome).__name__}")


def _linked_ops(tx: Tx, job_id: UUID, *, in_flight_only: bool) -> list[dict[str, Any]]:
    """Provider operations linked to a job (``provider_operations.job_id``), oldest first."""
    if in_flight_only:
        return tx.fetchall(
            "SELECT id, state FROM provider_operations WHERE job_id = %s AND state = ANY(%s) "
            "ORDER BY created_at, id",
            (job_id, list(_IN_FLIGHT_OPERATIONS)),
        )
    return tx.fetchall(
        "SELECT id, state, last_result FROM provider_operations WHERE job_id = %s "
        "ORDER BY created_at, id",
        (job_id,),
    )


def _ops_summary(rows: list[dict[str, Any]]) -> str:
    return ", ".join(f"{row['id']}={row['state']}" for row in rows)


class JobService:
    """Durable job operations. Each method runs in its own transaction unless given ``tx``."""

    def __init__(self, db: Database, clock: Clock, ids: IdGenerator) -> None:
        self._db = db
        self._clock = clock
        self._ids = ids
        # A3 §5.1 (A3R-2): the worker runtime's name-ownership check, injected by
        # ``bind_ownership_validator`` — checked inside every handler-facing
        # guarded mutation and heartbeat BEFORE the write, so a process that lost
        # its name (dedicated lock connection dead, a same-name replacement
        # running) cannot act on its own still-unexpired incarnation lease.
        self._ownership_validator: Callable[[], None] | None = None

    def bind_ownership_validator(self, validator: Callable[[], None]) -> None:
        """Register the runtime's name-ownership check (A3R-2). Binding a second,
        DIFFERENT validator is refused: a shared service must never validate one
        process's writes against another process's name lock."""
        if self._ownership_validator is not None and self._ownership_validator != validator:
            raise Conflict("an ownership validator is already bound to this job service")
        self._ownership_validator = validator

    def _check_ownership(self) -> None:
        if self._ownership_validator is not None:
            self._ownership_validator()

    # -- internals --------------------------------------------------------------------

    def _now(self, now: datetime | None) -> datetime:
        return _aware(now, "now") if now is not None else self._clock.now()

    @staticmethod
    def _lock(tx: Tx, job_id: UUID) -> dict[str, Any]:
        row = tx.fetchone("SELECT * FROM jobs WHERE id = %s FOR UPDATE", (job_id,))
        if row is None:
            raise NotFound(f"job {job_id} not found")
        return row

    @staticmethod
    def _emit(
        tx: Tx, row: Mapping[str, Any], event_type: str, now: datetime, payload: dict
    ) -> None:
        append_event(
            tx,
            aggregate_type="job",
            aggregate_id=row["id"],
            event_type=event_type,
            payload=payload,
            correlation_id=row["correlation_id"] or row["id"],
            causation_id=row["causation_id"],
            occurred_at=now,
        )

    def _move(
        self,
        tx: Tx,
        row: Mapping[str, Any],
        target: JobStatus,
        *,
        now: datetime,
        changes: dict[str, Any],
        event: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Apply a validated status change: clear the lease, bump revision, emit ``job.<status>``."""
        current = JobStatus(row["status"])
        _check_transition(current, target)
        values: dict[str, Any] = {
            "status": target.value,
            "lease_owner": None,
            "lease_expires_at": None,
            "heartbeat_at": None,
        }
        values.update(changes)
        updated = update_with_revision(tx, "jobs", row["id"], row["revision"], values, now=now)
        payload = {
            "from": current.value,
            "to": target.value,
            "attempt": row["attempt"],
            "error_code": updated["error_code"],
        }
        payload.update(event or {})
        self._emit(tx, row, f"job.{target.value.lower()}", now, payload)
        return updated

    # -- enqueue ----------------------------------------------------------------------

    def enqueue(
        self,
        tx: Tx,
        *,
        job_type: str,
        semantic_key: str,
        payload: ContractModel,
        episode_id: UUID | None = None,
        season_id: UUID | None = None,
        correlation_id: UUID | None = None,
        causation_id: UUID | None = None,
        run_after: datetime | None = None,
        max_attempts: int = 3,
        priority: int = 100,
        track: str | None = None,
        extension_id: UUID | None = None,
        logical_work_id: str | None = None,
        replaces_job_id: UUID | None = None,
    ) -> EnqueueResult:
        """Insert a durable job inside ``tx``, or return the existing job for ``semantic_key``."""
        spec = JOB_SPECS_BY_TYPE.get(job_type)
        if spec is None:
            raise SchemaInvalid(f"unknown job type {job_type!r}")
        if type(payload) is not spec.input_model:
            raise SchemaInvalid(
                f"{job_type} expects {spec.input_model.__name__}, got {type(payload).__name__}"
            )
        key = _text(semantic_key, "semantic_key", limit=400)
        attempts = _whole(max_attempts, "max_attempts", minimum=1)
        if attempts > 10:
            raise SchemaInvalid("max_attempts may not exceed 10")
        _whole(priority, "priority")
        now = self._clock.now()
        when = _aware(run_after, "run_after") if run_after is not None else now
        # A payload that names its episode links the job to it, so episode-scoped recovery
        # (the outcome clearance check) sees the job even when the caller omits episode_id.
        episode_id = episode_id or getattr(payload, "episode_id", None)
        input_hash = canonical_hash(payload)
        # A1 §2.4 (N1-9/N1R-5): the typed work scope, validated inside the caller's
        # transaction against the RESOLVED season's workflow version. The episode's
        # season is resolved WITHOUT refusing here — A1V-4: the V1 replay rule
        # (same key + type + input hash returns the stored job) must not be
        # preceded by ancestry refusals.
        resolved_season_id = season_id
        episode_season = None
        if episode_id is not None:
            episode_season = tx.fetchval(
                "SELECT season_id FROM episodes WHERE id = %s", (episode_id,)
            )
            # An unresolvable episode keeps V1's exact behaviour (the job persists
            # with its episode id; the workflow check is a version check, never an
            # existence check).
            resolved_season_id = resolved_season_id or episode_season
        is_v3 = False
        if resolved_season_id is not None:
            version = tx.fetchval(
                "SELECT workflow_version FROM seasons WHERE id = %s", (resolved_season_id,)
            )
            is_v3 = version == "v3"
        if not (is_v3 or track is not None):
            # V1 scope (or unresolvable): the pre-A1 replay identity — type and
            # input hash only, whatever explicit scope arguments the replay carries
            # (A1V-4). A concurrent insert still lands in the post-insert
            # comparison below, which applies the same V1 rule.
            existing = tx.fetchone(
                "SELECT id, job_type, input_hash FROM jobs WHERE semantic_key = %s", (key,)
            )
            if existing is not None:
                if existing["job_type"] != spec.job_type or existing["input_hash"] != input_hash:
                    raise IdempotencyConflict(
                        "semantic key was already used for a different job or input",
                        semantic_key=key,
                    )
                return EnqueueResult(job_id=existing["id"], created=False)
        # Fresh work (or tracked/V3): the ancestry guard keeps its integrity role.
        if (
            episode_id is not None
            and season_id is not None
            and episode_season is not None
            and str(episode_season) != str(season_id)
        ):
            raise Conflict(
                "the episode does not belong to the named season",
                episode_id=str(episode_id),
            )
        if is_v3 and track is None:
            # A1V-4: work on a v3 season is TRACKED work — the fence and the
            # track_waits projection ride the track columns. An untracked enqueue
            # against a resolved v3 season would admit closed V1 payloads with
            # neither; refused before any write.
            raise WorkflowMismatch(
                "work on a v3 season is tracked work; supply the track, logical "
                "work id and content fence (v3 job types ship with their phases)",
                expected="v3",
            )
        if track is not None:
            if track not in ("planning", "production", "release"):
                raise SchemaInvalid("track must be planning, production or release")
            if not is_v3:
                raise WorkflowMismatch(
                    "a tracked job belongs to a v3 season; this scope is not one",
                    expected="v3",
                )
            if season_id is None:
                raise SchemaInvalid("a tracked job names its season")
            if logical_work_id is None:
                raise SchemaInvalid("a tracked job carries its logical work id")
            if extension_id is not None:
                ext_season = tx.fetchval(
                    "SELECT season_id FROM season_extensions WHERE id = %s", (extension_id,)
                )
                if ext_season is None or str(ext_season) != str(season_id):
                    raise Conflict(
                        "the extension does not belong to this job's season",
                        extension_id=str(extension_id),
                    )
                if track != "planning":
                    raise Conflict("extension work rides the planning track only")
            if replaces_job_id is not None:
                replaced = tx.fetchone(
                    "SELECT season_id, episode_id, extension_id, track, logical_work_id, "
                    "created_at FROM jobs WHERE id = %s",
                    (replaces_job_id,),
                )
                if replaced is None:
                    raise Conflict(
                        "the replaced job does not exist", replaces_job_id=str(replaces_job_id)
                    )
                if (
                    str(replaced["season_id"]) != str(season_id)
                    or (replaced["episode_id"] is None) != (episode_id is None)
                    or (
                        replaced["episode_id"] is not None
                        and episode_id is not None
                        and str(replaced["episode_id"]) != str(episode_id)
                    )
                    or ((replaced["extension_id"] is None) != (extension_id is None))
                    or (
                        replaced["extension_id"] is not None
                        and extension_id is not None
                        and str(replaced["extension_id"]) != str(extension_id)
                    )
                    or replaced["track"] != track
                    or replaced["logical_work_id"] != logical_work_id
                ):
                    raise Conflict(
                        "the replaced job must share the new job's scope, track and logical work",
                        replaces_job_id=str(replaces_job_id),
                    )
            if "expected_content_revision" not in payload.model_dump(mode="json"):
                raise SchemaInvalid(
                    "a tracked job's payload carries its expected_content_revision fence"
                )
            # A3 §3.2 (the front door): the admission fence BEFORE the INSERT,
            # SHARE held through it inside this caller-owned transaction. Every
            # continuation reaches the fence through this one seam, because every
            # enqueue does. A cancelled scope or ancestor refuses here too (N3-4)
            # — a concurrent enqueue after a cancellation sweep cannot pass on
            # revision equality.
            from microdrama.core.v3_tracks import FenceScope, fence

            fence_expected = payload.model_dump(mode="json")["expected_content_revision"]
            if (
                not isinstance(fence_expected, int)
                or isinstance(fence_expected, bool)
                or fence_expected < 0
            ):
                raise SchemaInvalid(
                    "a tracked job's expected_content_revision fence is a non-negative integer"
                )
            fence(
                tx,
                FenceScope(
                    season_id=season_id,
                    episode_id=episode_id,
                    extension_id=extension_id,
                    track=track,
                ),
                expected=fence_expected,
            )
        job_id = self._ids.new_id()

        inserted = tx.fetchone(
            "INSERT INTO jobs (id, job_type, job_version, queue, semantic_key, input_hash, input, "
            "status, priority, attempt, max_attempts, run_after, season_id, episode_id, "
            "correlation_id, causation_id, created_at, updated_at, track, extension_id, "
            "logical_work_id, replaces_job_id) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s, 'QUEUED', %s, 0, %s, %s, %s, %s, %s, %s, %s, %s, "
            "%s, %s, %s, %s) "
            "ON CONFLICT (semantic_key) DO NOTHING "
            "RETURNING id, correlation_id, causation_id",
            (
                job_id,
                spec.job_type,
                spec.version,
                spec.queue.value,
                key,
                input_hash,
                jsonb(payload.model_dump(mode="json")),
                priority,
                attempts,
                when,
                season_id,
                episode_id,
                correlation_id or self._ids.new_id(),
                causation_id,
                now,
                now,
                track,
                extension_id,
                logical_work_id,
                replaces_job_id,
            ),
        )
        if inserted is not None:
            self._emit(
                tx,
                {
                    "id": job_id,
                    "correlation_id": inserted["correlation_id"],
                    "causation_id": inserted["causation_id"],
                },
                "job.enqueued",
                now,
                {"job_type": spec.job_type, "queue": spec.queue.value, "to": "QUEUED"},
            )
            return EnqueueResult(job_id=job_id, created=True)

        existing = tx.fetchone(
            "SELECT id, job_type, input_hash, season_id, episode_id, extension_id, track, "
            "logical_work_id, replaces_job_id FROM jobs WHERE semantic_key = %s",
            (key,),
        )
        if existing is None:  # pragma: no cover - only if a concurrent delete were possible
            raise Conflict("semantic key changed during enqueue; retry")
        if existing["job_type"] != spec.job_type or existing["input_hash"] != input_hash:
            raise IdempotencyConflict(
                "semantic key was already used for a different job or input",
                semantic_key=key,
            )
        # A1 §2.4 (N1R-5/N1R3-4): the COMPLETE work-scope replay comparison applies to
        # resolved V3 work only (track set / resolved season 'v3') — the same semantic
        # key re-used for a different V3 work scope conflicts exactly as a different
        # input does. The V1 rule above stays type/input-hash only.
        if track is not None or is_v3:
            same_scope = (
                (existing["season_id"] is None) == (season_id is None)
                and (existing["season_id"] is None or str(existing["season_id"]) == str(season_id))
                and (existing["episode_id"] is None) == (episode_id is None)
                and (
                    existing["episode_id"] is None or str(existing["episode_id"]) == str(episode_id)
                )
                and (existing["extension_id"] is None) == (extension_id is None)
                and (
                    existing["extension_id"] is None
                    or str(existing["extension_id"]) == str(extension_id)
                )
                and existing["track"] == track
                and existing["logical_work_id"] == logical_work_id
                and (existing["replaces_job_id"] is None) == (replaces_job_id is None)
                and (
                    existing["replaces_job_id"] is None
                    or str(existing["replaces_job_id"]) == str(replaces_job_id)
                )
            )
            if not same_scope:
                raise IdempotencyConflict(
                    "semantic key was already used for a different v3 work scope",
                    semantic_key=key,
                )
        return EnqueueResult(job_id=existing["id"], created=False)

    # -- claim / heartbeat / lease ----------------------------------------------------

    def _quarantine(
        self,
        tx: Tx,
        row: Mapping[str, Any],
        *,
        ops: list[dict[str, Any]],
        now: datetime,
        attempted: str,
    ) -> dict[str, Any]:
        """Move a job with in-flight provider work straight to NEEDS_RECONCILIATION.

        The edges QUEUED -> NEEDS_RECONCILIATION, RETRY_WAIT -> NEEDS_RECONCILIATION and
        RUNNING -> NEEDS_RECONCILIATION are all in ``JOB_TRANSITIONS``. A quarantined job that never
        ran therefore emits only ``job.needs_reconciliation``: no ``job.running``, no lease, and no
        attempt consumed. No handler runs.
        """
        detail = (
            f"{attempted} refused: provider operations still in flight "
            f"({_ops_summary(ops)}); reconcile them before the job runs or finishes"
        )
        outcome = {
            "kind": "NEEDS_RECONCILIATION",
            "detail": detail,
            "attempted": attempted,
            "operations": [{"id": str(op["id"]), "state": op["state"]} for op in ops],
        }
        return self._move(
            tx,
            row,
            JobStatus.NEEDS_RECONCILIATION,
            now=now,
            changes={"error_code": "IN_FLIGHT_PROVIDER_OPERATION", "outcome": outcome},
            event={"attempted": attempted},
        )

    def _refuse_stale_admission(self, tx: Tx, row: Mapping[str, Any], *, now: datetime) -> bool:
        """A3 §3.2, the claim admission arm — plain reads, never a lock (OQ-2: the
        claim already holds the job row FOR UPDATE, so a track lock there would
        order #5 before #2/3, the inversion the spec's lock table forbids;
        correctness is anchored at the mutation fence). A cancelled-scope or stale
        QUEUED candidate is finished ``CANCELLED`` and the next candidate is
        considered — the handler never runs. WAITING_EXTERNAL candidates lease
        normally: polling is observation, its result is fenced at collection."""
        from microdrama.core.v3_tracks import (
            current_revision,
            expected_revision_of,
            resolve_fence_scope,
            scope_cancelled,
        )

        try:
            scope = resolve_fence_scope(row)
            if scope is None:
                return False
            expected = expected_revision_of(row)
        except SchemaInvalid:
            return (
                False  # a malformed fence cannot happen past 0035; the mutation fence still guards
            )
        if scope_cancelled(tx, scope):
            self._move(
                tx,
                row,
                JobStatus.CANCELLED,
                now=now,
                changes={
                    "error_code": "SCOPE_CANCELLED",
                    "outcome": {"kind": "CANCELLED", "reason": "scope_cancelled"},
                },
                event={"reason": "scope_cancelled"},
            )
            return True
        actual = current_revision(tx, scope)
        if actual > expected:
            self._move(
                tx,
                row,
                JobStatus.CANCELLED,
                now=now,
                changes={
                    "error_code": "STALE_CONTENT",
                    "outcome": {
                        "kind": "CANCELLED",
                        "reason": "stale_content_revision",
                        "expected": expected,
                        "actual": actual,
                    },
                },
                event={
                    "reason": "stale_content_revision",
                    "expected": expected,
                    "actual": actual,
                },
            )
            return True
        return False

    def claim(
        self,
        queue: QueueName | str,
        *,
        worker_id: str,
        lease_ms: int,
        now: datetime | None = None,
        handler_job_types: frozenset[str] | None = None,
    ) -> Job | None:
        """Lease the highest-priority due job on ``queue``; None when nothing is due.

        A due QUEUED or RETRY_WAIT job that has a provider operation still in flight is never
        leased: it moves to NEEDS_RECONCILIATION and the next candidate is considered. A
        WAITING_EXTERNAL poll is not blocked: polling is itself the reconciliation step.

        B1 §6 (B1-11): ``handler_job_types`` is the deployment's immutable
        handler-availability set (the handler-registered job types, built once per
        worker at startup). When given, candidate selection excludes unavailable
        B1-registry types (``story_v3.*`` with ``track IS NOT NULL``) BEFORE any
        candidate row is locked: a skipped head stays QUEUED with attempts/events
        and ``run_after`` untouched. The rule applies only to B1-registry types —
        legacy unknown-handler behaviour is preserved byte-identically (a V1 job
        with no handler still claims and fails ``NO_HANDLER`` in the runtime);
        without the set nothing is filtered at all.
        """
        target_queue = _queue(queue)
        worker = _worker(worker_id)
        lease = _lease_ms(lease_ms)
        instant = self._now(now)
        lease_until = instant + timedelta(milliseconds=lease)
        with self._db.transaction() as tx:
            due_retries = tx.fetchall(
                "SELECT * FROM jobs WHERE queue = %s AND status = 'RETRY_WAIT' AND run_after <= %s "
                "ORDER BY run_after FOR UPDATE SKIP LOCKED",
                (target_queue.value, instant),
            )
            for retry in due_retries:
                ops = _linked_ops(tx, retry["id"], in_flight_only=True)
                if ops:
                    self._quarantine(tx, retry, ops=ops, now=instant, attempted="claim")
                else:
                    self._move(tx, retry, JobStatus.QUEUED, now=instant, changes={})

            candidate_sql = (
                "SELECT * FROM jobs WHERE queue = %s AND status IN ('QUEUED', 'WAITING_EXTERNAL') "
                "AND run_after <= %s"
            )
            candidate_args: list[object] = [target_queue.value, instant]
            if handler_job_types is not None:
                # B1-11: exclude unavailable story_v3.* candidates in the WHERE —
                # before the FOR UPDATE row lock, so a skipped head is never locked.
                candidate_sql += (
                    " AND (job_type NOT LIKE 'story_v3.%%' OR track IS NULL "
                    "OR job_type = ANY(%s))"
                )
                candidate_args.append(list(handler_job_types))
            candidate_sql += (
                " ORDER BY priority, run_after, created_at LIMIT 1 FOR UPDATE SKIP LOCKED"
            )
            while True:
                row = tx.fetchone(candidate_sql, tuple(candidate_args))
                if row is None:
                    return None
                if row["status"] == JobStatus.QUEUED.value:
                    ops = _linked_ops(tx, row["id"], in_flight_only=True)
                    if ops:
                        self._quarantine(tx, row, ops=ops, now=instant, attempted="claim")
                        continue
                    if self._refuse_stale_admission(tx, row, now=instant):
                        continue
                break
            _check_transition(JobStatus(row["status"]), JobStatus.RUNNING)
            from_queued = row["status"] == JobStatus.QUEUED.value
            attempt = row["attempt"] + 1 if from_queued else row["attempt"]
            values = {
                "status": JobStatus.RUNNING.value,
                "lease_owner": worker,
                "lease_expires_at": lease_until,
                "heartbeat_at": instant,
                "attempt": attempt,
                # A0 §5.2: the claim records whether it consumed an attempt, so a later
                # Deferred can refund exactly an incrementing claim (a WAITING_EXTERNAL
                # poll consumes none), and a stale defer_reason never survives the claim.
                "consumed_attempt": from_queued,
                "defer_reason": None,
            }
            updated = update_with_revision(
                tx, "jobs", row["id"], row["revision"], values, now=instant
            )
            self._emit(
                tx,
                row,
                "job.claimed",
                instant,
                {
                    "from": row["status"],
                    "to": JobStatus.RUNNING.value,
                    "attempt": attempt,
                    "worker_id": worker,
                },
            )
            return _job(updated)

    def defer(
        self,
        job_id: UUID,
        *,
        worker_id: str,
        retry_after_ms: int,
        now: datetime | None = None,
        reason: DeferReason = DeferReason.RATE_LIMITED,
    ) -> Job:
        """Return a RUNNING job to RETRY_WAIT WITHOUT consuming a transport attempt.

        The admission path for shared-quota waits (build-review F04): claiming
        had already incremented ``attempt``; a rate wait is not a transport
        failure, so the increment is restored — healthy work can never silently
        exhaust its attempt allowance on quota waits. Only the lease holder may
        defer, and only a RUNNING job; the durable event records the deferral.

        A0 §5.2: the refund happens only when this claim actually incremented
        ``attempt`` (the claim records ``consumed_attempt``; a WAITING_EXTERNAL
        polling claim does not), and the closed-vocabulary ``reason`` is persisted
        on ``jobs.defer_reason`` (migration 0027 CHECK). A deferral while any
        linked provider operation is still in flight is refused: the job moves to
        NEEDS_RECONCILIATION exactly as ``finish`` does — REFUSED_PRELAUNCH and
        NOT_FOUND are settled, so a deferral after them is allowed.
        """
        worker = _worker(worker_id)
        delay = _whole(retry_after_ms, "retry_after_ms")
        if not isinstance(reason, DeferReason):
            raise SchemaInvalid(f"reason must be a DeferReason, got {reason!r}")
        instant = self._now(now)
        with self._db.transaction() as tx:
            row = self._lock(tx, job_id)
            if not self._holds_lease(row, worker, instant):
                raise Conflict("lease lost", job_id=str(job_id), status=row["status"])
            return _job(self._apply_defer(tx, row, delay, reason, instant))

    def _apply_defer(
        self,
        tx: Tx,
        row: Mapping[str, Any],
        delay: int,
        reason: DeferReason,
        instant: datetime,
    ) -> dict[str, Any]:
        """The deferral plan on an already-locked, lease-verified job row."""
        job_id = row["id"]
        in_flight = _linked_ops(tx, job_id, in_flight_only=True)
        if in_flight:
            return self._quarantine(tx, row, ops=in_flight, now=instant, attempted="defer")
        refund = bool(row["consumed_attempt"])
        changes: dict[str, Any] = {
            "error_code": "RATE_LIMITED",
            "run_after": instant + timedelta(milliseconds=delay),
            "defer_reason": reason.value,
            "consumed_attempt": False,
            "outcome": {"kind": "RATE_DEFERRED", "retry_after_ms": delay},
        }
        if refund:
            changes["attempt"] = max(0, int(row["attempt"]) - 1)
        return self._move(
            tx,
            row,
            JobStatus.RETRY_WAIT,
            now=instant,
            changes=changes,
            event={
                "rate_deferred": True,
                "attempt_refunded": refund,
                "defer_reason": reason.value,
            },
        )

    def heartbeat(
        self,
        job_id: UUID,
        *,
        worker_id: str,
        lease_ms: int,
        now: datetime | None = None,
    ) -> Job:
        """Extend a live lease. An expired lease cannot be revived.

        A3R-2: a bound ownership validator is checked BEFORE the write — a
        process that lost its worker name never extends a lease, even one its
        unexpired incarnation still matches."""
        worker = _worker(worker_id)
        lease = _lease_ms(lease_ms)
        instant = self._now(now)
        self._check_ownership()
        with self._db.transaction() as tx:
            row = self._lock(tx, job_id)
            if not self._holds_lease(row, worker, instant):
                raise Conflict("lease lost", job_id=str(job_id))
            updated = update_with_revision(
                tx,
                "jobs",
                job_id,
                row["revision"],
                {
                    "lease_expires_at": instant + timedelta(milliseconds=lease),
                    "heartbeat_at": instant,
                },
                now=instant,
            )
            return _job(updated)

    @staticmethod
    def _holds_lease(row: Mapping[str, Any], worker: str, instant: datetime) -> bool:
        return (
            row["status"] == JobStatus.RUNNING.value
            and row["lease_owner"] == worker
            and row["lease_expires_at"] is not None
            and row["lease_expires_at"] > instant
        )

    def lease_guard(
        self,
        tx: Tx,
        job_id: UUID,
        *,
        worker_id: str,
        now: datetime | None = None,
    ) -> None:
        """Prove inside ``tx`` that the worker still holds the lease.

        Takes a shared row lock, so a concurrent ``requeue_expired`` (which needs an exclusive
        lock) waits for ``tx`` to finish. Call it in the same transaction as any provider-operation
        ``begin``, so an ambiguous external submission is always visible to recovery. It must wrap
        ``record_result`` too: an operation may only be settled by the worker that still holds the
        lease that authorised it, so a zombie worker cannot report results after expiry.

        A3R-2: a bound ownership validator runs BEFORE the lock and the write —
        after the runtime's dedicated name-lock connection died, an unexpired
        incarnation lease alone never authorises the old process's guarded
        mutations; the incarnation comparison itself stays here, under the row
        lock.
        """
        self._check_ownership()
        worker = _worker(worker_id)
        instant = self._now(now)
        row = tx.fetchone(
            "SELECT * FROM jobs WHERE id = %s FOR SHARE",
            (job_id,),
        )
        if row is None:
            raise NotFound(f"job {job_id} not found")
        if not self._holds_lease(row, worker, instant):
            raise Conflict("lease lost", job_id=str(job_id))

    # -- finish -----------------------------------------------------------------------

    def finish(
        self,
        job_id: UUID,
        *,
        worker_id: str,
        outcome: JobOutcome,
        now: datetime | None = None,
    ) -> Job:
        """Record the handler's outcome. Only the lease holder may finish; others get Conflict.

        Provider operations linked to the job decide what the outcome may be. While any of them is
        in flight, Succeeded, RetryLater and Failed are not recorded: the job moves to
        NEEDS_RECONCILIATION with a detail that names the operations. WaitExternal is allowed only
        when every in-flight operation is SUBMITTED or RUNNING; a PENDING_SUBMIT or UNKNOWN one
        also moves the job to NEEDS_RECONCILIATION.
        """
        worker = _worker(worker_id)
        instant = self._now(now)
        if isinstance(outcome, Deferred):
            # A0 §5.2: Deferred is handled before ordinary completion — it is a deferral,
            # not a finish, and routes through the claim-aware refund in defer().
            return self.defer(
                job_id,
                worker_id=worker,
                retry_after_ms=outcome.retry_after_ms,
                now=now,
                reason=outcome.reason,
            )
        with self._db.transaction() as tx:
            row = self._lock(tx, job_id)
            if not self._holds_lease(row, worker, instant):
                raise Conflict("lease lost", job_id=str(job_id), status=row["status"])
            return _job(self._apply_finish(tx, row, outcome, instant))

    def _apply_finish(
        self,
        tx: Tx,
        row: Mapping[str, Any],
        outcome: JobOutcome,
        instant: datetime,
    ) -> dict[str, Any]:
        """The finish plan on an already-locked, lease-verified job row. The
        in-flight rules are evaluated AFTER any operation settlement the caller
        made in the same transaction (A0-D fix1 AD-5)."""
        job_id = row["id"]
        target, changes = _finish_plan(row, outcome, instant)
        in_flight = _linked_ops(tx, job_id, in_flight_only=True)
        if isinstance(outcome, NeedsReconciliation):
            blocking: list[dict[str, Any]] = []
        elif isinstance(outcome, WaitExternal):
            blocking = [
                op
                for op in in_flight
                if op["state"]
                in (
                    ProviderOperationState.PENDING_SUBMIT.value,
                    ProviderOperationState.UNKNOWN.value,
                )
            ]
        else:
            blocking = in_flight
        if blocking:
            return self._quarantine(
                tx, row, ops=blocking, now=instant, attempted=type(outcome).__name__
            )
        return self._move(tx, row, target, now=instant, changes=changes)

    def finish_with_operation(
        self,
        job_id: UUID,
        *,
        worker_id: str,
        outcome: JobOutcome,
        operation_result: Any | None = None,
        mirror: Any = None,
        now: datetime | None = None,
    ) -> Job:
        """Settle a provider operation AND record the job outcome in ONE
        transaction (A0 §5.3, A0-D fix1 AD-5): the job row is locked and the
        caller's lease re-verified BEFORE the operation row is touched, so a
        janitor that expires the lease mid-settlement can never observe a job
        whose operation was already settled — either the whole settlement lands
        under a valid lease, or nothing is written and Conflict is raised.
        ``operation_result`` (a ProviderOperationResult) is recorded first;
        ``mirror(tx)`` may persist invocation records in the same transaction;
        then the outcome is applied exactly as ``finish``/``defer`` would
        (with the in-flight rules evaluated against the settled state)."""
        from microdrama.core import provider_ops as _provider_ops

        worker = _worker(worker_id)
        instant = self._now(now)
        with self._db.transaction() as tx:
            row = self._lock(tx, job_id)  # job lock BEFORE the operation lock
            if not self._holds_lease(row, worker, instant):
                raise Conflict("lease lost", job_id=str(job_id), status=row["status"])
            if operation_result is not None:
                _provider_ops.record_result(
                    tx, operation_result.operation_id, operation_result, now=instant
                )
            if mirror is not None:
                mirror(tx)
            if isinstance(outcome, Deferred):
                updated = self._apply_defer(
                    tx, row, outcome.retry_after_ms, outcome.reason, instant
                )
            else:
                updated = self._apply_finish(tx, row, outcome, instant)
            return _job(updated)

    # -- recovery ---------------------------------------------------------------------

    def requeue_expired(self, now: datetime | None = None) -> int:
        """Recover RUNNING jobs whose lease expired. Returns how many changed."""
        instant = self._now(now)
        changed = 0
        with self._db.transaction() as tx:
            expired = tx.fetchall(
                "SELECT * FROM jobs WHERE status = 'RUNNING' AND lease_expires_at <= %s "
                "ORDER BY lease_expires_at FOR UPDATE SKIP LOCKED",
                (instant,),
            )
            for row in expired:
                in_flight = tx.fetchone(
                    "SELECT 1 AS present FROM provider_operations WHERE job_id = %s "
                    "AND state = ANY(%s) LIMIT 1",
                    (row["id"], list(_IN_FLIGHT_OPERATIONS)),
                )
                if in_flight is not None:
                    self._move(
                        tx,
                        row,
                        JobStatus.NEEDS_RECONCILIATION,
                        now=instant,
                        changes={
                            "error_code": "LEASE_EXPIRED",
                            "outcome": {
                                "kind": "NEEDS_RECONCILIATION",
                                "detail": "lease expired with an external operation in flight",
                            },
                        },
                    )
                elif row["attempt"] < row["max_attempts"]:
                    self._move(tx, row, JobStatus.QUEUED, now=instant, changes={})
                else:
                    self._move(
                        tx,
                        row,
                        JobStatus.FAILED,
                        now=instant,
                        changes={
                            "error_code": "LEASE_EXPIRED",
                            "outcome": {"kind": "FAILED", "error_code": "LEASE_EXPIRED"},
                        },
                    )
                changed += 1
        return changed

    def resolve_reconciliation(
        self,
        job_id: UUID,
        *,
        actor: Principal,
        resolution: str,
        evidence: str,
        now: datetime | None = None,
        worker_id: str | None = None,
        lease_ms: int | None = None,
    ) -> Job:
        """Resolve a NEEDS_RECONCILIATION job with written evidence. ``actor`` must be an owner
        session or an operator; models and webhooks are refused before anything is read.

        - ``RESUME``: no precondition. The resuming worker (``worker_id``, ``lease_ms``) becomes the
          lease holder, and its own ``finish`` is subject to the in-flight rules again.
        - ``SUCCEEDED``: every provider operation linked to the job must be a recorded success
          (``record_result``, state SUCCEEDED, with ``last_result``), and there must be at least one.
          A job with no linked operation can only be resumed or failed.
        - ``FAILED``: refused while any linked operation is still in flight.
        """
        require_principal_kind(
            actor,
            OWNER_OR_OPERATOR_KINDS,
            action="resolve a job's reconciliation",
            error=Unauthorized,
        )
        if resolution not in ("RESUME", "SUCCEEDED", "FAILED"):
            raise SchemaInvalid("resolution must be RESUME, SUCCEEDED or FAILED")
        proof = _text(evidence, "evidence")
        instant = self._now(now)
        with self._db.transaction() as tx:
            # A3 §3.2 (the reconciliation row): for V3 rows the ordered scope lock
            # is `fence_classify` SHARE, taken BEFORE the job lock (track before
            # job, §7) under the audited principal — a stale job is
            # reconciliation's NORMAL input, so the entry lock classifies instead
            # of rejecting it before the resolution could record anything
            # (N3R3-1). V1 rows (track IS NULL) keep A1's refusal path exactly.
            from microdrama.core.v3_tracks import (
                current_revision,
                expected_revision_of,
                fence_classify,
                record_stale,
                resolve_fence_scope,
            )

            peek = tx.fetchone(
                "SELECT track, season_id, episode_id, extension_id, input FROM jobs WHERE id = %s",
                (job_id,),
            )
            if peek is None:
                raise NotFound(f"job {job_id} not found")
            scope = resolve_fence_scope(peek)
            classification: str | None = None
            if scope is not None:
                classification = fence_classify(tx, scope, expected=expected_revision_of(peek))
            row = self._lock(tx, job_id)
            if scope is None:
                # A1 §7: the reconciliation resolver is a V1 execution path; a
                # job without a work scope is never resumed or failed through
                # the V3 arm (the _w05 resolution path).
                require_job_workflow(
                    tx,
                    season_id=row["season_id"],
                    episode_id=row["episode_id"],
                    expected="v1",
                )
            if row["status"] != JobStatus.NEEDS_RECONCILIATION.value:
                raise InvalidTransition(
                    f"job is {row['status']}, not NEEDS_RECONCILIATION",
                    status=row["status"],
                )
            ops = _linked_ops(tx, job_id, in_flight_only=False)
            event = {
                "resolution": resolution,
                "evidence": proof,
                "actor_kind": actor.kind.value,
            }
            quarantined = scope is not None and classification != "current"
            if resolution == "RESUME" and quarantined:
                # N3-3: a resumed stale handler could only re-hit the fence at its
                # first mutation — admission in disguise. A stale job's work
                # continues, when justified, through a replacement job enqueued at
                # the current revision (A1 replaces_job_id), which passes its own
                # admission fence.
                raise InvalidTransition(
                    "RESUME is not offered to a stale or cancelled-scope job; resolve "
                    "its operations observation-only (SUCCEEDED records quarantine "
                    "evidence, FAILED closes them) or enqueue a replacement at the "
                    "current revision",
                    status=row["status"],
                )
            if resolution == "RESUME":
                worker = _worker(worker_id)
                lease = _lease_ms(lease_ms)
                updated = self._move(
                    tx,
                    row,
                    JobStatus.RUNNING,
                    now=instant,
                    changes={
                        "lease_owner": worker,
                        "lease_expires_at": instant + timedelta(milliseconds=lease),
                        "heartbeat_at": instant,
                        # A0-D fix1 AD-4/AD-5: a resume is not a claim — nothing
                        # was consumed, so a later deferral under this lease must
                        # not refund an attempt that a real claim never burned
                        "consumed_attempt": False,
                    },
                    event=event,
                )
            elif resolution == "SUCCEEDED":
                if not ops:
                    raise InvalidTransition(
                        "cannot resolve as SUCCEEDED: no provider operation is linked to the job; "
                        "resume it or fail it",
                    )
                not_recorded = [
                    op
                    for op in ops
                    if op["state"] != ProviderOperationState.SUCCEEDED.value
                    or op["last_result"] is None
                ]
                if not_recorded:
                    raise InvalidTransition(
                        "cannot resolve as SUCCEEDED: linked provider operations are not all "
                        f"recorded successes ({_ops_summary(not_recorded)})",
                    )
                if quarantined:
                    # A3 §3.2/OQ-3: a stale (or cancelled-scope) job's recorded
                    # successes are certified as evidence — quarantine and
                    # accounting commit WITHOUT installation (the existing
                    # NEEDS_RECONCILIATION→SUCCEEDED transition is legal), so the
                    # replacement work continues from a clean authority.
                    expected = expected_revision_of(row)
                    actual = current_revision(tx, scope)
                    reason = (
                        "stale_content_revision"
                        if classification == "stale"
                        else "cancelled_operation_result"
                    )
                    for op in ops:
                        last = op["last_result"] or {}
                        outputs = last.get("outputs") or [] if isinstance(last, Mapping) else []
                        record_stale(
                            tx,
                            job_row=row,
                            operation_id=op["id"],
                            artifact_refs=[
                                {
                                    "kind": "provider_output",
                                    "id": str(out.get("name") or op["id"]),
                                    "object_key": out.get("provider_ref"),
                                    "sha256": out.get("sha256"),
                                }
                                for out in outputs
                                if isinstance(out, Mapping)
                            ],
                            receipt_refs=[],
                            expected=expected,
                            actual=actual,
                            reason=reason,
                            now=instant,
                        )
                outcome = {
                    "kind": "SUCCEEDED",
                    "reconciled": True,
                    "evidence": proof,
                    "operations": [str(op["id"]) for op in ops],
                }
                if quarantined:
                    outcome["quarantined"] = True
                updated = self._move(
                    tx,
                    row,
                    JobStatus.SUCCEEDED,
                    now=instant,
                    changes={"error_code": None, "outcome": outcome},
                    event=event,
                )
            else:
                in_flight = [op for op in ops if op["state"] in _IN_FLIGHT_OPERATIONS]
                if in_flight:
                    raise InvalidTransition(
                        "cannot resolve as FAILED while provider operations are in flight "
                        f"({_ops_summary(in_flight)})",
                    )
                updated = self._move(
                    tx,
                    row,
                    JobStatus.FAILED,
                    now=instant,
                    changes={
                        "error_code": "RECONCILED_FAILED",
                        "outcome": {"kind": "FAILED", "reconciled": True, "evidence": proof},
                    },
                    event=event,
                )
            return _job(updated)

    def retry_failed(
        self,
        job_id: UUID,
        *,
        actor: Principal,
    ) -> EnqueueResult:
        """C1 (#472): the operator's retry for an ordinary terminal-failed V3 job.

        The V3-sanctioned path out of ``BLOCKED_FAILED`` (resolve_reconciliation's
        own refusal names it): a **replacement job** enqueued at the CURRENT
        content revision — same job type, work scope and logical work, linked
        through ``replaces_job_id`` — which passes its own admission fence; the
        failed row itself is never rewritten. Idempotent per (failed job,
        current revision): a repeated retry replays the same replacement.

        ``actor`` must be an owner session or an operator. A V1 job (no work
        scope) is refused: V1 re-enqueue stays with its own callers.
        """
        require_principal_kind(
            actor,
            OWNER_OR_OPERATOR_KINDS,
            action="retry a failed job",
            error=Unauthorized,
        )
        with self._db.transaction() as tx:
            row = tx.fetchone(
                "SELECT id, job_type, status, priority, max_attempts, input, season_id, "
                "episode_id, extension_id, track, logical_work_id, correlation_id "
                "FROM jobs WHERE id = %s",
                (job_id,),
            )
            if row is None:
                raise NotFound(f"job {job_id} not found")
            if row["track"] is None:
                raise WorkflowMismatch(
                    "retry-from-failure is the V3 replacement arm; this job carries no "
                    "work scope (V1 jobs re-enqueue through their own callers)",
                    expected="v3",
                )
            if row["status"] != JobStatus.FAILED.value:
                raise InvalidTransition(f"job is {row['status']}, not FAILED", status=row["status"])
            from microdrama.core.v3_tracks import current_revision, resolve_fence_scope

            current = current_revision(tx, resolve_fence_scope(row))
            spec = JOB_SPECS_BY_TYPE.get(row["job_type"])
            if spec is None:
                raise SchemaInvalid(f"unknown job type {row['job_type']!r}")
            try:
                payload = spec.input_model.model_validate(
                    {**row["input"], "expected_content_revision": current}
                )
            except ValueError as exc:
                raise SchemaInvalid(
                    "the stored payload does not rebuild against its job type's contract "
                    f"({row['job_type']}): {exc}"
                ) from exc
            return self.enqueue(
                tx,
                job_type=row["job_type"],
                semantic_key=f"retry:{job_id}:{current}",
                payload=payload,
                season_id=row["season_id"],
                episode_id=row["episode_id"],
                extension_id=row["extension_id"],
                correlation_id=row["correlation_id"],
                track=row["track"],
                logical_work_id=row["logical_work_id"],
                replaces_job_id=job_id,
                max_attempts=row["max_attempts"],
                priority=row["priority"],
            )

    def settle_cancelled_operations(
        self,
        tx: Tx,
        *,
        job_id: UUID,
        results: list[Any],
        actor: Principal,
        evidence: str,
        now: datetime | None = None,
        artifact_refs_by_operation: dict[UUID, list[dict[str, Any]]] | None = None,
    ) -> Job:
        """A3 §4.1's paid settlement arm — an explicit settlement body over
        provider evidence, NOT a lift from ``resolve_reconciliation`` (which only
        checks recorded operations and changes job status).

        Served populations (A3R-4): **CANCELLED** jobs (§4.1's original arm — the
        settlement is written to ``outcome.settled_after_cancel = {state, at}``,
        no status transition, ``J.CANCELLED``'s empty transition set stands);
        **stale or cancelled-scope NEEDS_RECONCILIATION** jobs (routed in before
        RESUME/admission, N3R3-1 — operations and evidence settle, the job STAYS
        NEEDS_RECONCILIATION for the operator's resolution); and
        **recovery-closed** jobs (a quarantined SUCCEEDED or reconciled FAILED
        resolution whose accounting item survived the closure — N3R4-1's separate
        predicates: only CANCELLED jobs take ``settled_after_cancel``), and —
        C1 (#472) — **ordinary FAILED** jobs: a terminal failure whose operation
        left an unsettled reservation settles through the same observation-only
        arm (evidence and accounting; the job STAYS FAILED, no aftermath). A
        CURRENT NEEDS_RECONCILIATION job is refused: it resumes through the
        operator (A0), and its operations stay with the resumed worker / the A0
        reconciler.

        Per-kind legal transitions through ``record_result`` only: SUBMITTED /
        RUNNING → SUCCEEDED / FAILED / CANCELLED per the provider's authoritative
        answer. **PENDING_SUBMIT uses NOT_FOUND only with authoritative
        no-execution evidence; work the provider found records its actual state**
        — the paid PENDING_SUBMIT→CANCELLED edge is not legal (A0 restricts it to
        ``llm.subscription``). UNKNOWN without recoverable external evidence is
        not settled here at all — leave it out of ``results`` and it stays UNKNOWN
        for the operator, exposure held.

        A3R-3: each result's operation is locked and validated against this job
        BEFORE any write; an already-recorded terminal result is recognized —
        evidence and aftermath are repaired idempotently WITHOUT repeating the
        transition (a crash after the settlement commit, before the money, must
        never die on SUCCEEDED→SUCCEEDED), and no terminal transition is widened.
        Contradictory evidence (a probe naming a different terminal state than
        the recorded one) is refused.

        Permission (N3-3): observation/settlement only — evidence and accounting,
        never create/rearm/submit/install/enqueue. Locks (§7): #2/#3
        ``fence_classify`` SHARE → #5 job FOR UPDATE → #6c operation UPDATE →
        evidence writes. Money settles after commit (the recovery pass invokes
        its settler outside this tx — LO-2 keeps the 6b advisories ahead of any
        6c lock).
        """
        require_principal_kind(
            actor,
            OWNER_OR_OPERATOR_KINDS,
            action="settle a cancelled job's operations",
            error=Unauthorized,
        )
        proof = _text(evidence, "evidence")
        instant = self._now(now)
        from microdrama.core.v3_tracks import (
            current_revision,
            expected_revision_of,
            fence_classify,
            record_stale,
            resolve_fence_scope,
        )

        job_row = tx.fetchone("SELECT * FROM jobs WHERE id = %s", (job_id,))
        if job_row is None:
            raise NotFound(f"job {job_id} not found")
        scope = resolve_fence_scope(job_row)
        if scope is None:
            raise WorkflowMismatch(
                "settle_cancelled_operations is the V3 recovery arm; this job has no work scope",
                expected="v3",
            )
        classification = fence_classify(tx, scope, expected=expected_revision_of(job_row))
        row = self._lock(tx, job_id)
        if row["status"] == JobStatus.NEEDS_RECONCILIATION.value:
            if classification == "current":
                raise InvalidTransition(
                    "settle_cancelled_operations serves stale or cancelled-scope "
                    "NEEDS_RECONCILIATION jobs; a current one resumes through RESUME",
                    status=row["status"],
                )
        elif row["status"] == JobStatus.SUCCEEDED.value:
            if not (row["outcome"] or {}).get("quarantined"):
                raise InvalidTransition(
                    "settle_cancelled_operations serves recovery-closed jobs; this "
                    "SUCCEEDED job was not quarantined by reconciliation",
                    status=row["status"],
                )
        elif row["status"] == JobStatus.FAILED.value:
            # C1 (#472): an ORDINARY FAILED job is served too — a terminal
            # failure whose operation left an unsettled reservation (A3R-5's
            # failed-with-usage hold) settles here; the job STAYS FAILED and
            # takes no ``settled_after_cancel`` aftermath (that predicate is
            # the CANCELLED population's alone, N3R4-1).
            pass
        elif row["status"] != JobStatus.CANCELLED.value:
            raise InvalidTransition(
                "settle_cancelled_operations serves CANCELLED jobs and the §4.1 "
                f"stale recovery populations; this one is {row['status']}",
                status=row["status"],
            )
        from microdrama.core import provider_ops as _provider_ops

        refs_map = artifact_refs_by_operation or {}
        settled_states: list[str] = []
        for result in results:
            # A3R-3: lock and validate the linked operation before any write
            linked = tx.fetchone(
                "SELECT job_id, state FROM provider_operations WHERE id = %s FOR UPDATE",
                (result.operation_id,),
            )
            if linked is None:
                raise NotFound(f"provider operation {result.operation_id} not found")
            if str(linked["job_id"]) != str(job_id):
                raise SchemaInvalid(
                    "the result's operation belongs to another job",
                    operation_id=str(result.operation_id),
                )
            recorded_state: ProviderOperationState
            if linked["state"] in _TERMINAL_OPERATIONS:
                # A3R-3: an already-recorded terminal result — the settlement
                # transaction committed and the crash lost the money/aftermath.
                # Repair without repeating the transition; contradictory probe
                # evidence against the recorded terminal state is refused.
                if linked["state"] != result.state.value:
                    raise Conflict(
                        "provider evidence contradicts the recorded terminal state "
                        f"({linked['state']}); refusing to re-settle",
                        operation_id=str(result.operation_id),
                    )
                recorded_state = ProviderOperationState(linked["state"])
            else:
                recorded_state = _provider_ops.record_result(
                    tx, result.operation_id, result, now=instant
                ).state
            settled_states.append(recorded_state.value)
            # a result that is not installed (this path never installs) appends
            # its evidence row: a SUCCEEDED result on a cancelled scope is
            # quarantined (§4.1); a result that produced nothing (FAILED /
            # CANCELLED / NOT_FOUND) records no artifact evidence. The reason is
            # the cancellation path whenever the scope itself is cancelled OR the
            # job alone was cancelled at an unchanged revision (the N3-4 equal-
            # revision case the 0035 CHECK admits); strict-inequality evidence is
            # the revision race only. record_stale is idempotent on
            # (job_id, operation_id): a terminal replay repairs missing evidence.
            if recorded_state is ProviderOperationState.SUCCEEDED:
                record_stale(
                    tx,
                    job_row=row,
                    operation_id=result.operation_id,
                    artifact_refs=refs_map.get(result.operation_id, []),
                    receipt_refs=[],
                    expected=expected_revision_of(row),
                    actual=current_revision(tx, scope),
                    reason=(
                        "cancelled_operation_result"
                        if classification != "stale"
                        else "stale_content_revision"
                    ),
                    now=instant,
                )
        if row["status"] != JobStatus.CANCELLED.value:
            # The stale NR / recovery-closed populations: observation/settlement
            # only — the job's own resolution stays with the audited operator
            # command (``resolve_reconciliation``) or is already closed; no
            # ``settled_after_cancel`` aftermath (that predicate describes the
            # CANCELLED population alone, N3R4-1).
            final = tx.fetchone("SELECT * FROM jobs WHERE id = %s", (job_id,))
            return _job(final)
        outcome = dict(row["outcome"] or {})
        outcome["settled_after_cancel"] = {
            "states": settled_states,
            "at": instant.isoformat(),
            "evidence": proof,
            "actor_kind": actor.kind.value,
        }
        tx.execute(
            "UPDATE jobs SET outcome = %s, updated_at = %s WHERE id = %s",
            (jsonb(outcome), instant, job_id),
        )
        final = tx.fetchone("SELECT * FROM jobs WHERE id = %s", (job_id,))
        append_event(
            tx,
            aggregate_type="job",
            aggregate_id=job_id,
            event_type="job.settled_after_cancel",
            payload={"states": settled_states, "evidence": proof},
            correlation_id=row["correlation_id"] or job_id,
            causation_id=row["causation_id"],
            occurred_at=instant,
        )
        return _job(final)

    def finish_admission_cancelled(
        self,
        job_id: UUID,
        *,
        worker_id: str,
        error_code: str,
        reason: str,
        now: datetime | None = None,
    ) -> Job:
        """A3 §3.2: finish a leased job CANCELLED with the fence's own error code
        (``STALE_CONTENT`` / ``SCOPE_CANCELLED``) — never a generic Failed. The
        fence rejection was already proven under the seam's own ordered locks; this
        only records the control-flow consequence on the job row (job lock only,
        no track lock)."""
        worker = _worker(worker_id)
        code = _text(error_code, "error_code", limit=200)
        why = _text(reason, "reason")
        instant = self._now(now)
        with self._db.transaction() as tx:
            row = self._lock(tx, job_id)
            if not self._holds_lease(row, worker, instant):
                raise Conflict("lease lost", job_id=str(job_id), status=row["status"])
            updated = self._move(
                tx,
                row,
                JobStatus.CANCELLED,
                now=instant,
                changes={
                    "error_code": code,
                    "outcome": {"kind": "CANCELLED", "reason": why},
                },
                event={"reason": why, "error_code": code},
            )
            return _job(updated)

    def cancel(self, job_id: UUID, *, reason: str, now: datetime | None = None) -> Job:
        """``cancel_in`` in its own transaction — byte-identical behaviour for
        every existing caller (A3 §4 makes ``cancel`` the three-line wrapper)."""
        with self._db.transaction() as tx:
            return self.cancel_in(tx, job_id, reason=reason, now=now)

    def cancel_in(self, tx: Tx, job_id: UUID, *, reason: str, now: datetime | None = None) -> Job:
        """``cancel()`` on the caller's transaction (spec §7.4), so cancelling
        joins the amendment / cancel-season transaction. Identical semantics to
        ``cancel()``.

        Cancelling does not itself touch external work. A provider operation still in flight for
        this job (PENDING_SUBMIT, SUBMITTED, RUNNING or UNKNOWN) is left as it is: it is not
        cancelled, resubmitted or refunded here. It stays for the authorised reconciliation
        path (A3 §4.1), and its budget reservation stays open until that settles it. A RUNNING
        holder loses its lease (``_move`` clears it) and its later ``finish`` is refused with
        ``Conflict``. The transition map refuses terminal states and NEEDS_RECONCILIATION:
        a quarantined job is never cancelled — its operations still need the authorised
        reconciliation path (AR-4).

        A0 §5.4 (cancellation forwarding): for jobs with an in-flight ``llm.subscription``
        operation, the same transaction persists ``llm_invocations.cancel_requested_at_ms``
        and emits the domain event ``llm.cancel_requested``; the outbox consumer
        ``llm_gateway_cancel`` POSTs the cancel to the gateway and retries until
        acknowledged. The operation's own ``CANCELLED`` is recorded only after the gateway
        confirms (by the step or the reconciler observing it).
        """
        why = _text(reason, "reason")
        instant = self._now(now)
        row = self._lock(tx, job_id)
        forwarded = self._forward_llm_cancellation(tx, row, why=why, instant=instant)
        updated = self._move(
            tx,
            row,
            JobStatus.CANCELLED,
            now=instant,
            changes={
                "error_code": "CANCELLED",
                "outcome": {"kind": "CANCELLED", "reason": why},
            },
            event={"reason": why},
        )
        for item in forwarded:
            append_event(
                tx,
                aggregate_type="job",
                aggregate_id=job_id,
                event_type="llm.cancel_requested",
                payload={"reason": why, **item},
                correlation_id=updated["correlation_id"] or job_id,
                causation_id=updated["causation_id"],
                occurred_at=instant,
            )
        return _job(updated)

    @staticmethod
    def _forward_llm_cancellation(
        tx: Tx, row: Mapping[str, Any], *, why: str, instant: datetime
    ) -> list[dict[str, Any]]:
        """A0 §5.4, extracted so both entry points (``cancel`` / ``cancel_in``)
        forward identically: an amendment-driven cancel requests the gateway
        cancel too — appended in the caller's transaction, posted by the outbox
        consumer after commit."""
        llm_ops = tx.fetchall(
            # A0-D fix1 AD-3: a pending-submit crash never wrote external_id;
            # the invocation id is recovered through llm_invocations.operation_id
            # (written in the same transaction as the operation's begin)
            "SELECT po.id, COALESCE(po.external_id, li.invocation_id::text) AS invocation_id "
            "FROM provider_operations po "
            "LEFT JOIN llm_invocations li ON li.operation_id = po.id "
            "WHERE po.job_id = %s AND po.operation_kind = 'llm.subscription' "
            "AND po.state IN ('PENDING_SUBMIT','SUBMITTED','RUNNING','UNKNOWN')",
            (row["id"],),
        )
        forwarded = []
        for op in llm_ops:
            if op["invocation_id"] is None:
                continue
            tx.execute(
                "UPDATE llm_invocations SET cancel_requested_at_ms = %s "
                "WHERE invocation_id = %s AND cancel_requested_at_ms IS NULL",
                (int(instant.timestamp() * 1000), UUID(op["invocation_id"])),
            )
            forwarded.append({"invocation_id": op["invocation_id"], "operation_id": str(op["id"])})
        return forwarded

    # -- reads ------------------------------------------------------------------------

    def get(self, job_id: UUID) -> Job:
        with self._db.transaction(readonly=True) as tx:
            row = tx.fetchone("SELECT * FROM jobs WHERE id = %s", (job_id,))
        if row is None:
            raise NotFound(f"job {job_id} not found")
        return _job(row)

    def status_view(self, job_id: UUID) -> JobStatusView:
        job = self.get(job_id)
        return JobStatusView(
            job_id=job.id,
            job_type=job.job_type,
            queue=job.queue,
            status=job.status,
            attempt=job.attempt,
            external_id=job.external_id,
            error_code=job.error_code,
            created_at=job.created_at,
            updated_at=job.updated_at,
        )

    @staticmethod
    def context(job: Job, worker_id: str) -> JobContext:
        """Pair a claimed job with its validated input model (what a handler receives)."""
        spec = JOB_SPECS_BY_TYPE.get(job.job_type)
        if spec is None:
            raise SchemaInvalid(f"unknown job type {job.job_type!r}")
        return JobContext(
            job=job,
            worker_id=worker_id,
            payload=spec.input_model.model_validate(job.input),
        )


__all__ = [
    "Deferred",
    "EnqueueResult",
    "Failed",
    "Job",
    "JobContext",
    "JobOutcome",
    "JobService",
    "LlmBlocked",
    "LlmCancelled",
    "LlmNeedsReconciliation",
    "LlmDeferred",
    "LlmLeaseLost",
    "LlmWait",
    "NeedsReconciliation",
    "RetryLater",
    "Succeeded",
    "WaitExternal",
]

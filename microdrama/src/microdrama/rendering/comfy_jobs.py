"""ComfyUI job submission, progress and recovery adapter (T013, AT-04).

One ``render.shot`` job drives one paid ComfyUI prompt attempt through this service:

    reserve_attempt → submit (validate+bind → durable begin → queue_prompt → persist
    prompt_id) → poll (websocket progress → history/status → verified outputs → durable
    assets → settle)

Recovery rules this module is built on:

- The durable ``provider_operations`` row is the source of truth. ``prompt_id`` is
  persisted as ``external_id`` in the same transaction that records SUBMITTED, so a
  reconnect re-attaches to the running/completed prompt by id instead of re-rendering
  it. ``jobs.input`` carries the ``RenderRequest``; poll never needs in-memory state.
- A crash between ``queue_prompt`` and the persist leaves PENDING_SUBMIT with no
  prompt id. Past its deadline that is genuinely ambiguous (the prompt may be running),
  so the operation goes UNKNOWN and the caller receives ``NeedsReconciliation`` —
  never a blind resubmission.
- ``executed``/``progress`` websocket events only ever move the operation to RUNNING.
  Completion requires a history entry that is completed with outputs, and the fetched
  bytes must be a complete, probing, checksummed media file registered durably
  (``comfy_assets``) before SUCCEEDED is recorded.
- Every attempt is paid: a real ``BudgetService.reserve`` (worst case from the
  configured price) happens before dispatch, and terminal attempts settle their
  observed execution seconds — failures included. Failed attempts keep their charges;
  only a refusal that never dispatched releases its unused hold.
"""

from __future__ import annotations

import threading
from collections.abc import Callable, Mapping
from contextlib import nullcontext
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid5

from pydantic import ValidationError

from microdrama.budget import BudgetService, Reservation, ReservationState, policy
from microdrama.config import Settings
from microdrama.contracts.cost import (
    BudgetReservationRequest,
    ExposureCeilings,
    OutputRef,
    PriceQuote,
    ProviderOperation,
    ProviderOperationResult,
    RenderRequest,
    UsageReceipt,
    validate_render_request_prompt_binding,
)
from microdrama.contracts.enums import (
    BudgetCategory,
    BudgetScopeKind,
    CostBasis,
    PriceSource,
    PriceUnit,
    Provenance,
    ProviderOperationState,
    QueueName,
    ReceiptKind,
)
from microdrama.contracts.errors import (
    Conflict,
    IdempotencyConflict,
    MicrodramaError,
    NeedsReconciliation,
    NotFound,
    ProviderError,
    SchemaInvalid,
    ServiceUnavailable,
    UnknownPrice,
    UnsupportedControl,
)
from microdrama.contracts.hashing import canonical_hash, sha256_hex
from microdrama.contracts.infra import Clock, IdGenerator, ObjectStore
from microdrama.contracts.media import AssetDescriptor
from microdrama.contracts.providers import ComfyClient, ComfyOutputFile, ComfyProgressEvent
from microdrama.contracts.v2 import PromptManifest, verify_v2_record_hash
from microdrama.core.events import append_event, list_events
from microdrama.core.provider_ops import begin, needs_reconcile, record_result
from microdrama.persistence.db import Database, Tx
from microdrama.rendering.comfy_assets import persist_output, prepare_output
from microdrama.rendering.comfy_graph import validate_api_graph
from microdrama.rendering.leases import RENDERING_NAMESPACE
from microdrama.rendering.workflows import (
    PRESET_TEMPLATES,
    WorkflowTemplate,
    bind_workflow,
    semantic_template_sha256,
)
from microdrama.rendering.workflows.binding import BoundWorkflow
from microdrama.rendering.workflows.v2_binding import verify_bound_v2_workflow

#: Durable operation kind for one paid prompt submission (matches the frozen contract
#: example ``contracts.examples.provider_operation``).
RENDER_OPERATION_KIND = "comfy.queue_prompt"

#: The job type whose input model is ``RenderRequest`` (contracts.JOB_SPECS).
RENDER_JOB_TYPE = "render.shot"

MOCK_PRICE_AS_OF = datetime(2026, 10, 20, tzinfo=UTC)

_TERMINAL = frozenset(
    {
        ProviderOperationState.SUCCEEDED,
        ProviderOperationState.FAILED,
        ProviderOperationState.CANCELLED,
    }
)
_PROGRESS_EVENTS = frozenset({"executing", "progress"})
_DISPATCHABLE = frozenset({ProviderOperationState.PENDING_SUBMIT})


def mock_render_price() -> PriceQuote:
    """The OFFLINE_MOCK synthetic GPU-second price for one prompt attempt.

    Matches the T007 fake price table (GPU_SECOND = 250 micro-USD), the same synthetic
    source the pod lease uses, so fake billing and the mock reservation agree. The
    budget service refuses this price source outside OFFLINE_MOCK.
    """
    return PriceQuote(
        currency="USD",
        unit=PriceUnit.GPU_SECOND,
        unit_price_micro_usd=250,
        source=PriceSource.FAKE_SYNTHETIC,
        price_table_version="microdrama-mock-render-v1",
        as_of=MOCK_PRICE_AS_OF,
    )


@dataclass(frozen=True)
class ComfyRenderConfig:
    """Module-local configuration for ComfyUI attempts (T006 registries feed the price).

    ``price`` is the configured GPU-second quote for a prompt attempt; ``None`` means
    unknown and blocks every paid dispatch. ``required_media_kinds`` is what counts as a
    complete attempt: an attempt whose history lacks any of them is a failure, however
    many sampler steps executed.

    T045-FIX B-B1: ``lease_covered`` marks a render whose GPU time is paid by the Pod
    lease's BILLED settlement (the provider invoice bucket). The attempt hold still
    reserves at the real quote (the exposure ceiling stays enforced), but it settles at
    ZERO charge — the prompt's GPU time must never be counted a second time on top of
    the Pod invoice. A non-covered config keeps the measured per-second settlement
    (the offline/pilot path is unchanged).
    """

    price: PriceQuote | None
    timeout_ms: int = 600_000
    poll_after_ms: int = 1_000
    required_media_kinds: tuple[str, ...] = ("video",)
    lease_covered: bool = False
    # T045-FIX B-S10 + F-4: True only on the canary path, where retries within
    # max_attempts reuse the prompt's single shared hold - a FAILED attempt leaves
    # that hold ACTIVE for the retry, and the prompt-end path settles it at zero
    # when no retry follows. Production routing gives every attempt its own hold,
    # so its FAILED lease-covered attempts settle at once, as before.
    retry_reuses_hold: bool = False

    @classmethod
    def for_mock(cls) -> ComfyRenderConfig:
        return cls(price=mock_render_price())


@dataclass(frozen=True)
class ComfyAttemptStatus:
    """What one attempt looks like right now. ``assets`` is empty until SUCCEEDED."""

    operation_id: UUID
    reservation_id: UUID
    state: ProviderOperationState
    prompt_id: str | None = None
    progress: ComfyProgressEvent | None = None
    assets: tuple[AssetDescriptor, ...] = ()
    error_code: str | None = None
    settled_micro_usd: int = 0
    replayed: bool = False
    # T031 R5b (R5C-12): genuine sampler timing evidence carried through the
    # transport when the provider history has it; None otherwise.
    sampler_ms: int | None = None


def render_client_token(semantic_key: str) -> str:
    """Deterministic idempotency token for one attempt (retries can never fork prompts)."""
    return f"md-comfy-{sha256_hex(semantic_key.encode('utf-8'))[:24]}"


FIRST_SEND_CLAIMED_EVENT = "provider_operation.first_send_claimed"


def _claim_first_send(tx: Tx, operation_id: UUID, *, now: datetime, correlation_id: UUID) -> bool:
    """HB-7 (SC2-1): atomically consume the operation's exclusive first-send
    right. Returns True for the caller that appended the claim; False when a
    claim already exists (a paused original, a takeover, any replay). Called
    under the operation row lock inside the begin transaction."""
    from microdrama.core.events import list_events

    for event in list_events(tx, operation_id):
        if event.event_type == FIRST_SEND_CLAIMED_EVENT:
            return False
    append_event(
        tx,
        aggregate_type="provider_operation",
        aggregate_id=operation_id,
        event_type=FIRST_SEND_CLAIMED_EVENT,
        payload={"claimed_at": now.isoformat()},
        correlation_id=correlation_id,
        occurred_at=now,
    )
    return True


def render_client_id(semantic_key: str) -> str:
    """Deterministic websocket client id, so reconnects are recognisable server-side."""
    return f"md-render-{sha256_hex(semantic_key.encode('utf-8'))[:12]}"


def render_id_for(semantic_key: str) -> UUID:
    """Deterministic render id: the same logical attempt always has the same identity."""
    return uuid5(RENDERING_NAMESPACE, f"render:{semantic_key}")


def _ceil_div(value: int, divisor: int) -> int:
    return -(-value // divisor)


class ComfyRenderService:
    """Drives paid ComfyUI prompt attempts against an injected ``ComfyClient``.

    The client is the T007 fake offline; a live HTTP/websocket adapter may only be wired
    in after T031 records rights/cost/quality evidence. No network code exists in this
    module.
    """

    def __init__(
        self,
        db: Database,
        budget: BudgetService,
        client: ComfyClient,
        clock: Clock,
        ids: IdGenerator,
        settings: Settings,
        config: ComfyRenderConfig,
        store: ObjectStore,
    ) -> None:
        self._db = db
        self._budget = budget
        self._client = client
        self._clock = clock
        self._ids = ids
        self._settings = settings
        self._config = config
        self._store = store
        self._id_lock = threading.Lock()

    # --- plumbing ---------------------------------------------------------------------

    def _now(self) -> datetime:
        now = self._clock.now()
        if now.tzinfo is None or now.utcoffset() is None:
            raise Conflict("clock must return a timezone-aware instant")
        return now

    @property
    def provenance(self) -> Provenance:
        if self._settings.is_offline_mock:
            return Provenance.FAKE_SYNTHETIC
        return Provenance.LIVE_PROVIDER

    def _load_row(self, operation_id: UUID) -> dict[str, Any]:
        with self._db.transaction(readonly=True) as tx:
            row = tx.fetchone("SELECT * FROM provider_operations WHERE id = %s", (operation_id,))
        if row is None:
            raise NotFound("comfy operation not found", operation_id=str(operation_id))
        return row

    def _reservation_step(self, reservation_id: UUID | None) -> str | None:
        """A2R-2: a linked settlement's step, from the reservation's immutable
        identity (a plain read — step_key never changes; None for v1 holds)."""
        if reservation_id is None:
            return None
        with self._db.transaction(readonly=True) as tx:
            return tx.fetchval("SELECT step_key FROM reservations WHERE id = %s", (reservation_id,))

    @staticmethod
    def _op(row: Mapping[str, Any]) -> ProviderOperation:
        return ProviderOperation(
            operation_id=row["id"],
            provider=row["provider"],
            operation_kind=row["operation_kind"],
            client_token=row["client_token"],
            request_sha256=row["request_hash"],
            job_id=row["job_id"],
            reservation_id=row["reservation_id"],
            state=ProviderOperationState(row["state"]),
            external_id=row["external_id"],
            attempt=row["attempt"],
            submitted_at=row["submitted_at"],
            deadline_at=row["deadline_at"],
        )

    def _request_for(self, tx: Tx, job_id: UUID) -> RenderRequest:
        """The durable job input is the request of record for this attempt."""
        row = tx.fetchone("SELECT job_type, input FROM jobs WHERE id = %s", (job_id,))
        if row is None:
            raise NotFound("render job not found", job_id=str(job_id))
        if row["job_type"] != RENDER_JOB_TYPE:
            raise Conflict(
                "provider operation is not linked to a render.shot job",
                job_type=row["job_type"],
            )
        return RenderRequest.model_validate(row["input"])

    def _request_for_row(self, row: Mapping[str, Any]) -> RenderRequest:
        with self._db.transaction(readonly=True) as tx:
            return self._request_for(tx, row["job_id"])

    def _assets_for(self, op_row: Mapping[str, Any]) -> tuple[AssetDescriptor, ...]:
        with self._db.transaction(readonly=True) as tx:
            rows = tx.fetchall(
                "SELECT descriptor FROM assets WHERE generation_key = %s ORDER BY id",
                (op_row["request_hash"],),
            )
        return tuple(AssetDescriptor.model_validate(row["descriptor"]) for row in rows)

    def _settled_amount(self, reservation_id: UUID) -> int:
        with self._db.transaction(readonly=True) as tx:
            row = tx.fetchone(
                "SELECT COALESCE(SUM(amount_micro_usd), 0)::bigint AS amount FROM charges "
                "WHERE reservation_id = %s AND kind IN ('ACCRUAL', 'ADJUSTMENT', 'SETTLEMENT')",
                (reservation_id,),
            )
        assert row is not None
        return int(row["amount"])

    def _status(
        self,
        op_row: Mapping[str, Any],
        *,
        progress: ComfyProgressEvent | None = None,
        replayed: bool = False,
        sampler_ms: int | None = None,
    ) -> ComfyAttemptStatus:
        return ComfyAttemptStatus(
            operation_id=op_row["id"],
            reservation_id=op_row["reservation_id"],
            state=ProviderOperationState(op_row["state"]),
            prompt_id=op_row["external_id"],
            progress=progress,
            assets=self._assets_for(op_row),
            error_code=(op_row["last_result"] or {}).get("error_code"),
            settled_micro_usd=self._settled_amount(op_row["reservation_id"]),
            replayed=replayed,
            sampler_ms=sampler_ms,
        )

    # --- reservation -------------------------------------------------------------------

    def reserve_attempt(self, *, episode_id: UUID, semantic_key: str) -> Reservation:
        """Hold the attempt's worst-case exposure before anything is dispatched.

        Follows the pod-lease house pattern (``leases._reserve_for_lease``): a typed
        ``UnknownPrice`` with no hold when the price is unknown, worst case from the
        configured GPU-second price bounded by the attempt timeout, idempotent on the
        attempt's semantic key with adoption of a committed hold after a crash.
        """
        if self._config.price is None:
            raise UnknownPrice(
                "render attempt price is unknown; paid dispatch blocked",
                operation_kind=RENDER_OPERATION_KIND,
            )
        request = self._reservation_request(episode_id=episode_id, semantic_key=semantic_key)
        try:
            return self._budget.reserve(request)
        except (IdempotencyConflict, Conflict):
            adopted = self._adopt_reservation(semantic_key)
            if adopted is None:
                raise
            return adopted

    def _reservation_request(
        self, *, episode_id: UUID, semantic_key: str
    ) -> BudgetReservationRequest:
        price = self._config.price
        assert price is not None  # reserve_attempt already refused None
        timeout = self._config.timeout_ms
        units = max(1, _ceil_div(timeout, 1000))
        return BudgetReservationRequest(
            request_id=uuid5(RENDERING_NAMESPACE, f"render-attempt:{semantic_key}"),
            semantic_key=semantic_key,
            scope_kind=BudgetScopeKind.EPISODE,
            episode_id=episode_id,
            season_id=None,
            category=BudgetCategory.GPU_GENERATION,
            queue=QueueName.PRODUCTION,
            job_id=None,
            provider=self._client.provider_id,
            operation_kind=RENDER_OPERATION_KIND,
            price=price,
            ceilings=ExposureCeilings(timeout_ms=timeout, max_units=units),
            worst_case_micro_usd=price.unit_price_micro_usd * units,
            is_shutdown_or_cleanup=False,
            expires_at=self._now() + timedelta(milliseconds=timeout),
        )

    def _adopt_reservation(self, semantic_key: str) -> Reservation | None:
        """Adopt a committed hold left by a crash between reserve and dispatch."""
        with self._db.transaction(readonly=True) as tx:
            row = tx.fetchone("SELECT * FROM reservations WHERE semantic_key = %s", (semantic_key,))
        if row is None:
            return None
        expected = self._reservation_request(
            episode_id=row["episode_id"], semantic_key=semantic_key
        )
        if (
            row["operation_kind"] != RENDER_OPERATION_KIND
            or row["provider"] != self._client.provider_id
            or row["state"] != ReservationState.ACTIVE.value
            or row["reserved_micro_usd"] != expected.worst_case_micro_usd
        ):
            return None
        return Reservation(
            id=row["id"],
            account_id=row["account_id"],
            category=BudgetCategory(row["category"]),
            semantic_key=row["semantic_key"],
            state=ReservationState(row["state"]),
            reserved_micro_usd=row["reserved_micro_usd"],
            accrued_micro_usd=row["accrued_micro_usd"],
            settled_micro_usd=row["settled_micro_usd"],
            replayed=True,  # the retry found its own committed hold: a replay, not a new one
        )

    def _verify_reservation(self, request: RenderRequest) -> None:
        """The attempt must already hold its own reservation for this exact attempt."""
        with self._db.transaction(readonly=True) as tx:
            row = tx.fetchone("SELECT * FROM reservations WHERE id = %s", (request.reservation_id,))
        if row is None:
            raise NotFound(
                "render attempt reservation not found; reserve before dispatch",
                reservation_id=str(request.reservation_id),
            )
        if row["state"] != ReservationState.ACTIVE.value:
            raise Conflict(
                "render attempt reservation is not ACTIVE",
                reservation_id=str(request.reservation_id),
                state=row["state"],
            )
        if (
            row["operation_kind"] != RENDER_OPERATION_KIND
            or row["provider"] != self._client.provider_id
            or row["semantic_key"] != request.semantic_key
            or row["episode_id"] != request.episode_id
        ):
            raise Conflict(
                "reservation does not belong to this render attempt",
                reservation_id=str(request.reservation_id),
                operation_kind=row["operation_kind"],
            )

    # --- submission ----------------------------------------------------------------------

    def adopt_reserved_attempt(self, request: RenderRequest, reservation_id: UUID) -> Reservation:
        """Adopt the exact durable benchmark hold without making a second reservation."""
        if request.reservation_id != reservation_id or request.attempt_number != 1:
            raise Conflict("benchmark adoption requires its fixed first-attempt reservation")
        self._verify_reservation(request)
        with self._db.transaction(readonly=True) as tx:
            row = tx.fetchone(
                "SELECT r.*, a.episode_id account_episode_id FROM reservations r JOIN budget_accounts a ON a.id=r.account_id WHERE r.id=%s",
                (reservation_id,),
            )
            owned = tx.fetchone(
                "SELECT s.job_id FROM benchmark_samples s JOIN benchmark_reservation_links l ON l.reservation_id=s.reservation_id WHERE s.reservation_id=%s AND l.sample_id=s.sample_id AND l.experiment_id=s.experiment_id AND l.purpose='PROMPT'",
                (reservation_id,),
            )
        expected = self._reservation_request(
            episode_id=request.episode_id, semantic_key=request.semantic_key
        )
        if (
            row is None
            or owned is None
            or owned["job_id"] is None
            or any(
                (
                    row["account_episode_id"] != request.episode_id,
                    row["reserved_micro_usd"] != expected.worst_case_micro_usd,
                    row["expires_at"] <= self._now(),
                    row["job_id"] is not None and row["job_id"] != owned["job_id"],
                )
            )
        ):
            raise Conflict(
                "pre-reserved prompt hold size, account, expiry or sample ownership differs"
            )
        self._verify_job(owned["job_id"], request)
        return Reservation(
            id=row["id"],
            account_id=row["account_id"],
            category=BudgetCategory(row["category"]),
            semantic_key=row["semantic_key"],
            state=ReservationState(row["state"]),
            reserved_micro_usd=row["reserved_micro_usd"],
            accrued_micro_usd=row["accrued_micro_usd"],
            settled_micro_usd=row["settled_micro_usd"],
            replayed=True,
        )

    def _template_for(self, request: RenderRequest) -> WorkflowTemplate:
        template = PRESET_TEMPLATES.get(request.preset_id)
        if template is None:
            raise NotFound(
                "preset is not mapped to a workflow template (T014 registry)",
                preset_id=request.preset_id,
            )
        return template

    def submit(
        self,
        request: RenderRequest,
        *,
        job_id: UUID,
        send_authorizer: Callable[[Any], None] | None = None,
    ) -> ComfyAttemptStatus:
        """Validate, bind, durably begin and dispatch one paid prompt attempt.

        Replays are safe: if a durable operation already exists for this attempt's
        client token, nothing is ever re-queued — the call falls through to the
        recovery poll so a reconnect reattaches to the existing prompt (or replays its
        terminal outcome) instead of re-rendering it. Only the call that creates the
        operation dispatches; job-lease exclusivity (core T004) serializes workers, and
        ``begin``'s advisory locks arbitrate any residual race.

        ``send_authorizer`` (T031 HCF HC-5) is an optional predicate the caller
        supplies; it runs INSIDE the first-send claim's transaction, so the
        right to the first POST is consumed only while the caller's send
        authorization is still valid. A refusal rolls begin and claim back
        whole (nothing consumed, nothing sent).
        """
        if self._config.price is None:
            raise UnknownPrice(
                "render attempt price is unknown; paid dispatch blocked",
                operation_kind=RENDER_OPERATION_KIND,
            )
        # Always: the durable job input is the request of record. A request that
        # differs from its job's input is refused even when an operation already
        # exists, so altered content can never silently ride the original attempt.
        self._verify_job(job_id, request)
        # T045-FIX B-S10: the operation token is per ATTEMPT from the first retry on -
        # a retry within max_attempts is a new attempt with its own token, so it
        # dispatches instead of reattaching to the FAILED operation forever (the
        # prompt's reservation stays per prompt and is reused across attempts). First
        # attempts keep the historical token form, so existing durable rows and crash
        # recovery are unchanged.
        if request.attempt_number > 1:
            token = render_client_token(f"{request.semantic_key}:a{request.attempt_number}")
        else:
            token = render_client_token(request.semantic_key)
        existing = self._find_by_token(token)
        if existing is not None:
            # A durable operation for this attempt already exists: reattach (or replay
            # its terminal outcome) without touching the provider queue. Its
            # reservation may legitimately be terminal already.
            return self.poll(existing["id"])
        try:
            # Reservation validation must precede even the live Comfy object-info GET:
            # graph validation reads the server catalog before prompt submission.
            self._verify_reservation(request)
            template = self._template_for(request)
            bound = bind_workflow(template, request)
            missing = [
                kind
                for kind in self._config.required_media_kinds
                if kind not in template.produced_media_kinds
            ]
            if missing:
                raise UnsupportedControl(
                    "workflow template cannot produce the required output media kinds",
                    required=list(self._config.required_media_kinds),
                    produced=list(template.produced_media_kinds),
                )
            with self._provider_authorization(request, job_id=job_id, operation_id=None):
                node_catalog = self._client.object_info()
            validate_api_graph(bound.graph, node_catalog)
        except MicrodramaError:
            # A request that can never dispatch frees its own unused hold immediately;
            # it would otherwise sit as reserved exposure until expiry.
            self._release_attempt_hold_quietly(request)
            raise
        return self._submit_bound_graph(
            request, bound, job_id=job_id, token=token, send_authorizer=send_authorizer
        )

    def submit_v2(
        self,
        request: RenderRequest,
        bound_workflow: BoundWorkflow,
        *,
        job_id: UUID,
        send_authorizer: Callable[[Any], None] | None = None,
    ) -> ComfyAttemptStatus:
        """Submit a pre-bound semantic graph without the legacy positional binder.

        The V2 manifest locator, source rows, template hashes, semantic input receipts
        and graph request hash are verified before object-info/provider access. All
        operation idempotency, authorization, prompt-ID persistence, polling and output
        recovery then use the same path as V1.
        """
        if request.prompt_manifest_id is None or request.prompt_manifest_sha256 is None:
            raise SchemaInvalid("V2 Comfy submit requires the paired PromptManifest locator")
        if self._config.price is None:
            raise UnknownPrice(
                "render attempt price is unknown; paid dispatch blocked",
                operation_kind=RENDER_OPERATION_KIND,
            )
        try:
            self._verify_job(job_id, request)
            manifest = self._load_current_prompt_manifest(request)
        except MicrodramaError:
            self._release_attempt_hold_quietly(request)
            raise
        token = render_client_token(request.semantic_key)
        existing = self._find_by_token(token)
        if existing is not None:
            # The immutable job input pins the original semantic-template hash. Once
            # an operation exists, a code-map change across restart must not rebuild or
            # compare against today's graph; recover the already queued prompt by ID.
            if existing["job_id"] != job_id or not existing["request_hash"]:
                raise IdempotencyConflict(
                    "V2 operation does not match the durable job of this attempt",
                    operation_id=str(existing["id"]),
                )
            return self.poll(existing["id"])
        try:
            template = self._template_for(request)
            try:
                validate_render_request_prompt_binding(
                    request,
                    prompt_manifest_id=manifest.record_id,
                    prompt_manifest_sha256=manifest.content_sha256,
                    semantic_workflow_sha256=semantic_template_sha256(template),
                )
            except ValueError as exc:
                raise SchemaInvalid(
                    "V2 RenderRequest semantic pin does not match template"
                ) from exc
            verify_bound_v2_workflow(template, request, manifest, bound_workflow)
            self._verify_reservation(request)
            missing = [
                kind
                for kind in self._config.required_media_kinds
                if kind not in template.produced_media_kinds
            ]
            if missing:
                raise UnsupportedControl(
                    "workflow template cannot produce the required output media kinds",
                    required=list(self._config.required_media_kinds),
                    produced=list(template.produced_media_kinds),
                )
            with self._provider_authorization(request, job_id=job_id, operation_id=None):
                node_catalog = self._client.object_info()
            validate_api_graph(bound_workflow.graph, node_catalog)
        except MicrodramaError:
            self._release_attempt_hold_quietly(request)
            raise
        return self._submit_bound_graph(
            request, bound_workflow, job_id=job_id, token=token, send_authorizer=send_authorizer
        )

    def _load_current_prompt_manifest(self, request: RenderRequest) -> PromptManifest:
        """Load the current exact manifest and verify both document and V2 content hashes."""
        assert request.prompt_manifest_id is not None
        assert request.prompt_manifest_sha256 is not None
        with self._db.transaction(readonly=True) as tx:
            row = tx.fetchone(
                "SELECT payload, payload_sha256 FROM v2_contract_documents "
                "WHERE contract_type = 'PromptManifest' AND record_id = %s AND current",
                (request.prompt_manifest_id,),
            )
        if row is None:
            raise NotFound(
                "current PromptManifest not found", record_id=str(request.prompt_manifest_id)
            )
        try:
            manifest = PromptManifest.model_validate(row["payload"])
            verify_v2_record_hash(manifest)
        except (ValueError, ValidationError) as exc:
            raise SchemaInvalid("persisted PromptManifest failed typed/hash validation") from exc
        if canonical_hash(manifest) != row["payload_sha256"]:
            raise Conflict("persisted PromptManifest payload hash failed integrity check")
        if (manifest.record_id, manifest.content_sha256) != (
            request.prompt_manifest_id,
            request.prompt_manifest_sha256,
        ):
            raise Conflict("current PromptManifest differs from the request's exact locator")
        return manifest

    def _submit_bound_graph(
        self,
        request: RenderRequest,
        bound: BoundWorkflow,
        *,
        job_id: UUID,
        token: str,
        send_authorizer: Callable[[Any], None] | None = None,
    ) -> ComfyAttemptStatus:
        """Begin operation, queue the supplied graph and persist its external prompt ID.

        HB-7 (SC2-1): the exclusive first-send right is consumed ATOMICALLY.
        ``begin`` is idempotent on the client token, so an original caller
        paused between begin and POST, a takeover, or any replay re-entering
        the same intent would each find the same PENDING_SUBMIT row and each
        treat it as dispatchable. The claim below - one append-only
        ``first_send_claimed`` event under the operation lock, in the SAME
        transaction as begin - distinguishes CREATION of the intent from
        replay of it: only the caller that appends the claim may POST; every
        later caller finds the claim consumed and raises NeedsReconciliation
        (the send's outcome is uncertain - reconciliation owns it, and no
        second POST ever leaves, I1).

        HC-5 (T031 HCF): when ``send_authorizer`` is supplied it runs inside
        this same transaction, BEFORE the claim is consumed - the right to the
        first POST is consumed only by a caller whose send authorization is
        still valid at claim time. A refusal rolls begin and claim back whole:
        nothing consumed, nothing sent; an effect authorized before fencing
        stays with reconciliation (I2)."""
        now = self._now()
        deadline = now + timedelta(milliseconds=self._config.timeout_ms)
        with self._db.transaction() as tx:
            operation = begin(
                tx,
                provider=self._client.provider_id,
                operation_kind=RENDER_OPERATION_KIND,
                client_token=token,
                request_hash=bound.request_hash,
                deadline_at=deadline,
                job_id=job_id,
                now=now,
                reservation_id=request.reservation_id,
                episode_id=request.episode_id,
            )
            if send_authorizer is not None and operation.state in _DISPATCHABLE:
                send_authorizer(tx)
            if operation.state in _DISPATCHABLE and not _claim_first_send(
                tx, operation.operation_id, now=now, correlation_id=request.reservation_id
            ):
                raise NeedsReconciliation(
                    "the prompt's first-send right was already consumed; the "
                    "send's outcome is owned by reconciliation (never a second POST)",
                    operation_id=str(operation.operation_id),
                )
        if operation.state not in _DISPATCHABLE:
            return self.poll(operation.operation_id)
        try:
            with self._provider_authorization(
                request, job_id=job_id, operation_id=operation.operation_id
            ):
                prompt_id = self._client.queue_prompt(
                    bound.graph, client_id=render_client_id(request.semantic_key)
                )
        except (SchemaInvalid, UnsupportedControl) as exc:
            self._fail_without_dispatch(operation.operation_id, exc)
            raise
        except NeedsReconciliation:
            self._mark_unknown(operation.operation_id, now=self._now())
            raise
        with self._db.transaction() as tx:
            record_result(
                tx,
                operation.operation_id,
                self._result(
                    operation.operation_id,
                    ProviderOperationState.SUBMITTED,
                    external_id=prompt_id,
                ),
                now=self._now(),
            )
        return self.status(operation.operation_id)

    def _find_by_token(self, token: str) -> dict[str, Any] | None:
        with self._db.transaction(readonly=True) as tx:
            return tx.fetchone(
                "SELECT * FROM provider_operations WHERE provider = %s AND client_token = %s",
                (self._client.provider_id, token),
            )

    def _provider_authorization(
        self, request: RenderRequest, *, job_id: UUID, operation_id: UUID | None
    ):
        """Give a live Comfy client the reservation/operation it must authorize per request.

        T007 fakes have no HTTP surface, so they need no authorization context. A live
        client exposes ``authorization_scope`` and refuses any network call outside it.
        """
        scope = getattr(self._client, "authorization_scope", None)
        if scope is None:
            return nullcontext()
        return scope(
            reservation_id=request.reservation_id,
            episode_id=request.episode_id,
            job_id=job_id,
            operation_id=operation_id,
        )

    def _release_attempt_hold_quietly(self, request: RenderRequest) -> None:
        """Release this attempt's hold after a pre-dispatch refusal, when it is ours.

        Best effort and safe: a hold that already moved on (settled, released) or that
        belongs to a different operation kind (for example a pod lease) is never touched.
        """
        with self._db.transaction(readonly=True) as tx:
            row = tx.fetchone(
                "SELECT state, operation_kind, semantic_key FROM reservations WHERE id = %s",
                (request.reservation_id,),
            )
        if (
            row is None
            or row["state"] != ReservationState.ACTIVE.value
            or row["operation_kind"] != RENDER_OPERATION_KIND
            or row["semantic_key"] != request.semantic_key
        ):
            return
        try:
            self._budget.release(
                request.reservation_id,
                reason=f"comfy attempt {request.semantic_key} refused before dispatch",
            )
        except Conflict:
            pass

    def _verify_job(self, job_id: UUID, request: RenderRequest) -> None:
        with self._db.transaction(readonly=True) as tx:
            row = tx.fetchone("SELECT * FROM jobs WHERE id = %s", (job_id,))
        if row is None:
            raise NotFound("render job not found", job_id=str(job_id))
        if row["job_type"] != RENDER_JOB_TYPE:
            raise Conflict(
                "comfy attempts are submitted by render.shot jobs", job_type=row["job_type"]
            )
        if row["input_hash"] != canonical_hash(request):
            raise IdempotencyConflict(
                "the durable job input differs from the submitted request",
                job_id=str(job_id),
            )

    def _result(
        self,
        operation_id: UUID,
        state: ProviderOperationState,
        *,
        external_id: str | None = None,
        error_code: str | None = None,
        outputs: tuple[OutputRef, ...] = (),
        sampler_ms: int | None = None,
    ) -> ProviderOperationResult:
        return ProviderOperationResult(
            operation_id=operation_id,
            state=state,
            external_id=external_id,
            outputs=list(outputs),
            error_code=error_code,
            provenance=self.provenance,
            # R5V-8: sampler evidence rides the durable terminal result.
            sampler_ms=sampler_ms,
        )

    def _fail_without_dispatch(self, operation_id: UUID, exc: Exception) -> None:
        now = self._now()
        with self._db.transaction() as tx:
            row = tx.fetchone(
                "SELECT * FROM provider_operations WHERE id = %s FOR UPDATE", (operation_id,)
            )
            if row is None:
                raise NotFound("comfy operation not found", operation_id=str(operation_id))
            if row["state"] == ProviderOperationState.PENDING_SUBMIT.value:
                record_result(
                    tx,
                    operation_id,
                    self._result(
                        operation_id,
                        ProviderOperationState.FAILED,
                        error_code=getattr(exc, "code", "SUBMIT_REFUSED"),
                    ),
                    now=now,
                )
            reservation_id = row["reservation_id"]
        try:
            self._budget.release(
                reservation_id,
                reason=f"comfy attempt {operation_id} refused before dispatch",
            )
        except Conflict:
            pass  # already closed by an earlier attempt of the same recovery

    def mark_operation_unknown(self, operation_id: UUID) -> None:
        """§5.2 (SC-4): takeover moves an unrefused PENDING_SUBMIT to UNKNOWN.

        Only recovery takeover calls this, and only after proving the
        coordinator token is gone: a live coordinator is never preempted. The
        transition runs under the operation lock and keeps every hold (I2:
        PENDING_SUBMIT alone never proves the send did not happen).
        """
        self._mark_unknown(operation_id, now=self._now())

    def _mark_unknown(self, operation_id: UUID, *, now: datetime) -> None:
        with self._db.transaction() as tx:
            row = tx.fetchone(
                "SELECT state, external_id FROM provider_operations WHERE id = %s FOR UPDATE",
                (operation_id,),
            )
            if row is None:
                raise NotFound("comfy operation not found", operation_id=str(operation_id))
            if row["state"] in (
                ProviderOperationState.PENDING_SUBMIT.value,
                ProviderOperationState.SUBMITTED.value,
                ProviderOperationState.RUNNING.value,
            ):
                # HB-5: a poll-discovered ambiguity on a SUBMITTED/RUNNING
                # operation keeps its durable prompt id - UNKNOWN-with-id stays
                # recoverable by prompt-id poll (§5.1/§5.2); only the outcome
                # becomes uncertain, never the send's positive linkage.
                record_result(
                    tx,
                    operation_id,
                    self._result(
                        operation_id,
                        ProviderOperationState.UNKNOWN,
                        external_id=row["external_id"],
                    ),
                    now=now,
                )

    # --- polling / recovery ----------------------------------------------------------------

    def status(self, operation_id: UUID) -> ComfyAttemptStatus:
        """Pure durable read: no provider calls. For job status views and replays."""
        return self._status(self._load_row(operation_id))

    def poll(self, operation_id: UUID) -> ComfyAttemptStatus:
        """One monitoring step: websocket progress, then history/status recovery.

        Sampler progress and ``executed`` events only prove liveness (they move the
        operation to RUNNING at most). Completion requires a completed history entry
        with outputs whose fetched bytes verify, register and checksum durably. Any
        genuinely ambiguous observation is UNKNOWN plus ``NeedsReconciliation``.
        """
        row = self._load_row(operation_id)
        state = ProviderOperationState(row["state"])
        if state in _TERMINAL:
            self._settle_if_needed(row)
            row = self._load_row(operation_id)
            # R5V-8: the persisted terminal result carries the sampler
            # evidence (written with the completion); a replayed terminal
            # poll reports it again instead of losing it with the transient
            # completion return.
            persisted_sampler = (row["last_result"] or {}).get("sampler_ms")
            return self._status(row, replayed=True, sampler_ms=persisted_sampler)
        if state is ProviderOperationState.UNKNOWN and row["external_id"] is None:
            # H-2 (2026-11-10, GLM harness review): an UNKNOWN submit without a
            # durable prompt id has nothing to re-poll yet - the reconciler
            # adopts the id by deterministic client id first (reconcile_unknown).
            # An UNKNOWN row WITH its prompt id falls through to the guarded
            # history/queue recovery below: it re-polls by durable prompt id and
            # never resubmits blindly.
            raise NeedsReconciliation(
                "attempt outcome is unknown; reconcile before any resubmission",
                operation_id=str(operation_id),
            )

        now = self._now()
        prompt_id = row["external_id"]
        if prompt_id is None:
            # PENDING_SUBMIT: the dispatch has not (visibly) happened yet.
            if needs_reconcile(self._op(row), now=now):
                self._mark_unknown(operation_id, now=now)
                raise NeedsReconciliation(
                    "submission never completed and its deadline passed; the prompt may "
                    "still be running server-side",
                    operation_id=str(operation_id),
                )
            return self._status(row)

        request = self._request_for_row(row)
        with self._provider_authorization(request, job_id=row["job_id"], operation_id=operation_id):
            events = self._client.progress_events(prompt_id)
        progress = events[-1] if events else None
        if state is ProviderOperationState.SUBMITTED and any(
            event.event in _PROGRESS_EVENTS for event in events
        ):
            with self._db.transaction() as tx:
                record_result(
                    tx,
                    operation_id,
                    self._result(
                        operation_id,
                        ProviderOperationState.RUNNING,
                        external_id=prompt_id,
                    ),
                    now=now,
                )
            row = self._load_row(operation_id)

        with self._provider_authorization(request, job_id=row["job_id"], operation_id=operation_id):
            history = self._client.history(prompt_id)
        if history is None:
            with self._provider_authorization(
                request, job_id=row["job_id"], operation_id=operation_id
            ):
                in_queue = self._client.in_queue(prompt_id)
            if in_queue:
                if needs_reconcile(self._op(row), now=self._now()):
                    self._mark_unknown(operation_id, now=self._now())
                    raise NeedsReconciliation(
                        "attempt passed its deadline while queued/running",
                        operation_id=str(operation_id),
                    )
                return self._status(self._load_row(operation_id), progress=progress)
            self._mark_unknown(operation_id, now=self._now())
            raise NeedsReconciliation(
                "the server no longer knows this prompt (restart or eviction)",
                operation_id=str(operation_id),
                prompt_id=prompt_id,
            )

        if history.status_str == "error" or history.error_message:
            return self._finish_failure(
                row, error_code="COMFY_EXECUTION_ERROR", detail=history.error_message or ""
            )
        if not history.completed or not history.outputs:
            # executed events are not saved output; treat as a failed paid attempt
            return self._finish_failure(
                row, error_code="NO_COMPLETE_OUTPUT", detail="history has no complete outputs"
            )
        produced = {output.media_kind for output in history.outputs}
        missing = [kind for kind in self._config.required_media_kinds if kind not in produced]
        if missing:
            return self._finish_failure(
                row,
                error_code="MISSING_REQUIRED_OUTPUT",
                detail=f"required media kinds missing: {','.join(missing)}",
            )

        try:
            assets = self._collect_outputs(row, history.outputs)
        except (ProviderError, NotFound, ServiceUnavailable, Conflict) as exc:
            return self._finish_failure(
                row, error_code="OUTPUT_INCOMPLETE", detail=str(getattr(exc, "message", exc))
            )
        outputs = tuple(
            OutputRef(
                name=f"{output.node_id}:{output.filename}",
                media_type=output.media_kind,
                provider_ref=asset.object_key,
                sha256=asset.sha256,
                size_bytes=asset.size_bytes,
                complete=True,
            )
            for output, asset in zip(history.outputs, assets, strict=True)
        )
        with self._db.transaction() as tx:
            record_result(
                tx,
                operation_id,
                self._result(
                    operation_id,
                    ProviderOperationState.SUCCEEDED,
                    external_id=prompt_id,
                    outputs=outputs,
                    # R5V-8: the sampler evidence persists WITH the terminal
                    # completion, so a replay after an interruption before the
                    # sample projection still recovers it.
                    sampler_ms=history.sampler_ms,
                ),
                now=self._now(),
            )
        self._settle_if_needed(self._load_row(operation_id))
        return self._status(self._load_row(operation_id), sampler_ms=history.sampler_ms)

    def reconcile_unknown(self, operation_id: UUID) -> ComfyAttemptStatus:
        """H-2 (2026-11-10, GLM harness review): the §E provider-operation reconciler.

        An UNKNOWN submit whose prompt id never became durable is reconciled by
        its DETERMINISTIC client id: a read-only queue/history scan adopts the
        prompt id the server did receive, then the normal guarded poll recovers
        the outcome. Never resubmits: no POST leaves this path. Returns the
        status when the operation reaches a state poll can report; raises
        NeedsReconciliation while the outcome stays genuinely ambiguous.
        """
        row = self._load_row(operation_id)
        state = ProviderOperationState(row["state"])
        if state in _TERMINAL:
            return self.poll(operation_id)
        if state is not ProviderOperationState.UNKNOWN:
            return self.poll(operation_id)
        if row["external_id"] is None:
            finder = getattr(self._client, "find_prompt_id_by_client", None)
            if finder is None:
                raise NeedsReconciliation(
                    "the Comfy client cannot reconcile by client id",
                    operation_id=str(operation_id),
                )
            request = self._request_for_row(row)
            with self._provider_authorization(
                request, job_id=row["job_id"], operation_id=operation_id
            ):
                prompt_id = finder(render_client_id(request.semantic_key))
            if not prompt_id:
                raise NeedsReconciliation(
                    "submit outcome is unknown and no prompt by the deterministic "
                    "client id is visible on the queue or in history",
                    operation_id=str(operation_id),
                )
            with self._db.transaction() as tx:
                record_result(
                    tx,
                    operation_id,
                    self._result(
                        operation_id, ProviderOperationState.SUBMITTED, external_id=prompt_id
                    ),
                    now=self._now(),
                )
        return self.poll(operation_id)

    def settle_terminal(self, operation_id: UUID) -> int:
        """§7.1: complete the canonical settlement/release for a terminal
        operation's reservation, from durable state alone (network-free,
        idempotent - the deterministic receipt keys make replays no-ops)."""
        return self._settle_if_needed(self._load_row(operation_id))

    def resolve_unknown_operation(
        self,
        operation_id: UUID,
        *,
        actor_ref: str,
        reason: str,
        evidence_sha256: str,
        forced: bool = False,
    ) -> ComfyAttemptStatus:
        """§7.3 (spec v3): the audited OPERATOR resolution for an UNKNOWN
        render operation.

        Replay before anything else: an already-terminal operation carrying an
        operator resolution with the IDENTICAL actor, reason and evidence SHA
        is a successful replay (a crash between the resolution commit and the
        finalization converges here). A terminal operation WITHOUT an operator
        audit is a Conflict (terminal provenance - reconcile replays it
        terminally); a DIFFERENT attestation is a Conflict.

        A first resolution records the audit event and the terminal FAILED
        transition in ONE transaction under the operation lock (the transition
        commits BEFORE financial finalization, R5), then settles exactly like
        a provider-reported failure. ``forced`` records the R7 override in the
        audit (the caller proves the live-source matrix demanded it).
        """
        if not str(actor_ref or "").strip():
            raise SchemaInvalid("an UNKNOWN-operation resolution requires an actor")
        if not str(reason or "").strip():
            raise SchemaInvalid("an UNKNOWN-operation resolution requires a reason")
        if not (
            isinstance(evidence_sha256, str)
            and len(evidence_sha256) == 64
            and all(c in "0123456789abcdef" for c in evidence_sha256)
        ):
            raise SchemaInvalid("an UNKNOWN-operation resolution requires a sha256 evidence hash")
        row = self._load_row(operation_id)
        state = ProviderOperationState(row["state"])
        if state in _TERMINAL:
            # §7.3 replay: identical operator attestation replays; anything
            # else on a terminal operation is a terminal-provenance conflict.
            with self._db.transaction(readonly=True) as tx:
                events = [
                    event
                    for event in list_events(tx, operation_id)
                    if event.event_type == "provider_operation.operator_resolved"
                ]
            for event in events:
                payload = event.payload or {}
                if (
                    payload.get("actor_ref") == actor_ref.strip()
                    and payload.get("reason") == reason.strip()
                    and payload.get("evidence_sha256") == evidence_sha256
                ):
                    return self._status(row)
            if events:
                raise Conflict(
                    "a different attestation already resolved this operation",
                    operation_id=str(operation_id),
                )
            raise Conflict(
                "the operation is terminal without an operator resolution; "
                "reconcile replays its terminal outcome",
                operation_id=str(operation_id),
                state=row["state"],
            )
        if state is not ProviderOperationState.UNKNOWN:
            raise Conflict(
                "only an UNKNOWN operation can be operator-resolved",
                operation_id=str(operation_id),
                state=row["state"],
            )
        # The audit event and the terminal transition commit together under
        # the operation lock (§7.3 atomicity); the settlement runs after the
        # commit (R5: operator terminal transitions precede financial
        # finalization).
        with self._db.transaction() as tx:
            current = tx.fetchone(
                "SELECT * FROM provider_operations WHERE id = %s FOR UPDATE", (operation_id,)
            )
            if current is None:
                raise NotFound("comfy operation not found", operation_id=str(operation_id))
            if ProviderOperationState(current["state"]) is not ProviderOperationState.UNKNOWN:
                raise Conflict(
                    "only an UNKNOWN operation can be operator-resolved",
                    operation_id=str(operation_id),
                    state=current["state"],
                )
            append_event(
                tx,
                aggregate_type="provider_operation",
                aggregate_id=operation_id,
                event_type="provider_operation.operator_resolved",
                payload={
                    "actor_ref": actor_ref.strip(),
                    "reason": reason.strip(),
                    "evidence_sha256": evidence_sha256,
                    "forced_unrecoverable": bool(forced),
                },
                correlation_id=current["reservation_id"],
                occurred_at=self._now(),
            )
            record_result(
                tx,
                operation_id,
                self._result(
                    operation_id,
                    ProviderOperationState.FAILED,
                    external_id=current["external_id"],
                    error_code="OPERATOR_RESOLVED_UNKNOWN",
                ),
                now=self._now(),
            )
        return self._finish_failure(
            self._load_row(operation_id),
            error_code="OPERATOR_RESOLVED_UNKNOWN",
            detail=reason.strip(),
        )

    def _collect_outputs(
        self, row: Mapping[str, Any], outputs: list[ComfyOutputFile]
    ) -> tuple[AssetDescriptor, ...]:
        """Fetch+verify outside the transaction, then persist durably inside it."""
        request = self._request_for_row(row)
        with self._provider_authorization(request, job_id=row["job_id"], operation_id=row["id"]):
            prepared = [prepare_output(self._client, output) for output in outputs]
        now = self._now()
        assets: list[AssetDescriptor] = []
        with self._db.transaction() as tx:
            for item in prepared:
                assets.append(
                    persist_output(
                        tx,
                        self._store,
                        item,
                        request=request,
                        request_hash=row["request_hash"],
                        provenance=self.provenance,
                        now=now,
                    )
                )
        return tuple(assets)

    def _finish_failure(
        self, row: Mapping[str, Any], *, error_code: str, detail: str
    ) -> ComfyAttemptStatus:
        now = self._now()
        with self._db.transaction() as tx:
            current = tx.fetchone(
                "SELECT * FROM provider_operations WHERE id = %s FOR UPDATE", (row["id"],)
            )
            if current is None:
                raise NotFound("comfy operation not found", operation_id=str(row["id"]))
            if ProviderOperationState(current["state"]) not in _TERMINAL:
                record_result(
                    tx,
                    row["id"],
                    self._result(
                        row["id"],
                        ProviderOperationState.FAILED,
                        external_id=current["external_id"],
                        error_code=error_code,
                    ),
                    now=now,
                )
        # Failed attempts keep their charges: the execution seconds were spent.
        self._settle_if_needed(self._load_row(row["id"]))
        return self._status(self._load_row(row["id"]))

    # --- settlement -------------------------------------------------------------------------

    def _settle_if_needed(self, row: Mapping[str, Any]) -> int:
        """Settle a terminal attempt from durable state alone; idempotent.

        ``observed_at`` and the interval end both come from the operation row's own
        ``updated_at`` (fixed once terminal), so a crash between the terminal transition
        and this settlement replays byte-identically.

        HB-1: an EXPIRED reservation settles through the SAME canonical
        calculation as an ACTIVE one - never a blanket zero write-off. Only a
        lease-covered attempt (the pod lease's invoice bucket is the only GPU
        cost) and a positively-unused hold settle at zero.
        """
        with self._db.transaction(readonly=True) as tx:
            reservation = tx.fetchone(
                "SELECT * FROM reservations WHERE id = %s", (row["reservation_id"],)
            )
        if reservation is None:
            raise NotFound(
                "render attempt reservation not found",
                reservation_id=str(row["reservation_id"]),
            )
        state = reservation["state"]
        if state not in (ReservationState.ACTIVE.value, ReservationState.EXPIRED.value):
            return self._settled_amount(row["reservation_id"])
        # §3.3 (spec v3): an EXPIRED reservation retains its exposure until a
        # settlement reconciles it (canonical expired-accrual policy). Terminal
        # finalization settles that liability through the canonical path below -
        # never reactivates the hold, never releases it, never counts twice.
        if row["submitted_at"] is None:
            # Never dispatched (validation refusal): the hold is positively
            # unused. An ACTIVE hold is released; an EXPIRED one is past
            # release, so its retained exposure closes through the canonical
            # zero settlement instead.
            if state == ReservationState.ACTIVE.value:
                try:
                    self._budget.release(
                        row["reservation_id"],
                        reason=f"comfy attempt {row['id']} never dispatched",
                    )
                except Conflict:
                    pass
                return 0
            self._record_zero_settlement(row)
            return self._settled_amount(row["reservation_id"])
        if self._config.lease_covered:
            # T045-FIX B-S10 + F-4: a FAILED lease-covered attempt must NOT settle
            # the prompt's shared hold while a retry can still reuse it - a settled
            # hold can never dispatch again (provider operations need an ACTIVE
            # reservation). Only the canary reuses holds across retries
            # (retry_reuses_hold); production routing gives every attempt its own
            # hold, so its FAILED lease-covered attempts settle here at once, as
            # before the hold-reuse change. The failed attempt's GPU cost is not
            # forgiven either way: the Pod lease's invoice bucket carries every
            # attempt's execution seconds. An EXPIRED hold can never dispatch
            # again, so the deferral does not apply to it (HB-1).
            if (
                state == ReservationState.ACTIVE.value
                and row["state"] == ProviderOperationState.FAILED.value
                and self._config.retry_reuses_hold
            ):
                return 0
            # T045-FIX B-B1: a render on a leased Runpod Pod is paid once — by the
            # Pod lease's BILLED settlement (the provider invoice bucket). The
            # attempt's hold settles at zero charge on ACTIVE and EXPIRED alike:
            # same deterministic receipt key, zero amount, so the lease's invoice
            # stays the only GPU cost and a replay is still byte-identical.
            self._record_zero_settlement(row)
            return self._settled_amount(row["reservation_id"])
        # HB-1: an independently charged execution settles at the measured
        # seconds and the configured price, whether the hold is still ACTIVE or
        # already EXPIRED-with-exposure (SETTLED_AFTER_EXPIRY closes it).
        price = self._config.price
        if price is None:
            raise UnknownPrice(
                "attempt settled without a configured price; cannot record its cost",
                operation_kind=RENDER_OPERATION_KIND,
            )
        interval_start = row["submitted_at"]
        interval_end = row["updated_at"]
        elapsed_ms = max(0, int((interval_end - interval_start).total_seconds() * 1000))
        units = _ceil_div(elapsed_ms, 1000)
        amount = price.unit_price_micro_usd * units
        mock = self._settings.is_offline_mock
        receipt = UsageReceipt(
            receipt_id=uuid5(RENDERING_NAMESPACE, f"render-settle:{row['id']}"),
            provider=row["provider"],
            provider_receipt_id=f"comfy-settle:{row['id']}",
            kind=ReceiptKind.SETTLEMENT,
            cost_basis=CostBasis.SYNTHETIC_FAKE if mock else CostBasis.PROVIDER_REPORTED,
            reservation_id=row["reservation_id"],
            episode_id=row["episode_id"],
            season_id=None,
            job_id=row["job_id"],
            category=BudgetCategory.GPU_GENERATION,
            amount_micro_usd=amount,
            currency="USD",
            units=units,
            unit=PriceUnit.GPU_SECOND,
            interval_start=interval_start,
            interval_end=interval_end,
            observed_at=interval_end,
            provenance=self.provenance,
            step_key=self._reservation_step(row["reservation_id"]),  # A2R-2: linked
        )
        self._budget.record_usage(receipt)
        return self._settled_amount(row["reservation_id"])

    def _record_zero_settlement(self, row: Mapping[str, Any]) -> None:
        """HB-1: the canonical zero-charge SETTLEMENT — for a lease-covered
        attempt (the pod lease's invoice bucket is the only GPU cost) and for a
        positively-unused EXPIRED hold (nothing executed; the hold is past
        release). Deterministic receipt id: a replay is byte-identical and the
        hold closes exactly once, whatever boundary a later crash hit."""
        interval_start = row["submitted_at"]
        observed_at = row["updated_at"]
        receipt = UsageReceipt(
            receipt_id=uuid5(RENDERING_NAMESPACE, f"render-settle:{row['id']}"),
            provider=row["provider"],
            provider_receipt_id=f"comfy-settle:{row['id']}",
            kind=ReceiptKind.SETTLEMENT,
            cost_basis=(
                CostBasis.SYNTHETIC_FAKE
                if self.provenance is Provenance.FAKE_SYNTHETIC
                else CostBasis.BILLED
            ),
            reservation_id=row["reservation_id"],
            episode_id=row["episode_id"],
            season_id=None,
            job_id=row["job_id"],
            category=BudgetCategory.GPU_GENERATION,
            amount_micro_usd=0,
            currency="USD",
            units=0,
            unit=PriceUnit.GPU_SECOND,
            interval_start=interval_start,
            interval_end=observed_at if interval_start is not None else None,
            observed_at=observed_at,
            provenance=self.provenance,
            step_key=self._reservation_step(row["reservation_id"]),  # A2R-2: linked
        )
        policy.check_receipt_admissible(receipt, self._settings)
        self._budget.record_usage(receipt)

    def settle_open_prompt_hold(
        self, reservation_id: UUID, *, reason: str, now: datetime | None = None
    ) -> bool:
        """T045-FIX F-4 + CR-5: settle a prompt's still-open shared hold at zero charge.

        A FAILED lease-covered attempt on a ``retry_reuses_hold`` config deliberately
        leaves the prompt's hold ACTIVE for the retry (B-S10). When the prompt ends
        without success - attempt cap reached, run stopped, deadline hit - nothing can
        reuse the hold any more and it must not stay reserved past its expiry: post the
        same deterministic zero-charge SETTLEMENT the attempt path posts. The ending's
        ``reason`` is PERSISTED (CR-5): the contract's UsageReceipt carries no
        free-text field, so it rides an append-only ``prompt_hold.zero_settled`` event
        in the SAME transaction as the settlement - a retry that re-runs this method
        replays the receipt and appends nothing. Idempotent: a hold that already moved
        on (settled, released, absent) is a no-op returning False.
        """
        with self._db.transaction(readonly=True) as tx:
            reservation = tx.fetchone("SELECT * FROM reservations WHERE id = %s", (reservation_id,))
        if reservation is None or reservation["state"] != ReservationState.ACTIVE.value:
            return False
        observed_at = now or self._now()
        receipt = UsageReceipt(
            receipt_id=uuid5(RENDERING_NAMESPACE, f"render-settle-prompt-end:{reservation_id}"),
            provider=reservation["provider"],
            provider_receipt_id=f"comfy-settle-prompt-end:{reservation_id}",
            kind=ReceiptKind.SETTLEMENT,
            cost_basis=CostBasis.BILLED,
            reservation_id=reservation_id,
            episode_id=reservation["episode_id"],
            season_id=None,
            job_id=None,
            category=BudgetCategory.GPU_GENERATION,
            amount_micro_usd=0,
            currency="USD",
            units=0,
            unit=PriceUnit.GPU_SECOND,
            # A prompt-end finalization measures no interval (the attempts'
            # own settlements carry their execution windows); leaving both
            # None also never mixes the caller's clock with DB-stamped times.
            interval_start=None,
            interval_end=None,
            observed_at=observed_at,
            provenance=self.provenance,
            step_key=reservation["step_key"],  # A2R-2: the hold's immutable step
        )
        policy.check_receipt_admissible(receipt, self._settings)
        with self._db.transaction() as tx:
            result = self._budget.record_usage_in_transaction(tx, receipt)
            if not result.replayed:
                append_event(
                    tx,
                    aggregate_type="prompt_hold",
                    aggregate_id=uuid5(RENDERING_NAMESPACE, f"prompt-hold-settle:{reservation_id}"),
                    event_type="prompt_hold.zero_settled",
                    payload={
                        "reason": reason,
                        "reservation_id": str(reservation_id),
                        "amount_micro_usd": 0,
                    },
                    correlation_id=reservation_id,
                    occurred_at=observed_at,
                )
        return True


def build_comfy_render_service(
    db: Database,
    budget: BudgetService,
    client: ComfyClient,
    clock: Clock,
    ids: IdGenerator,
    settings: Settings,
    config: ComfyRenderConfig | None,
    store: ObjectStore,
) -> ComfyRenderService:
    """Composition factory for the integrator (route/job registration stays with them).

    Outside OFFLINE_MOCK a missing config means "no known price": the service refuses
    every paid dispatch rather than assuming one.
    """
    if config is None:
        if settings.is_offline_mock:
            config = ComfyRenderConfig.for_mock()
        else:
            config = ComfyRenderConfig(price=None)
    return ComfyRenderService(db, budget, client, clock, ids, settings, config, store)


__all__ = [
    "ComfyAttemptStatus",
    "ComfyRenderConfig",
    "ComfyRenderService",
    "MOCK_PRICE_AS_OF",
    "RENDER_JOB_TYPE",
    "RENDER_OPERATION_KIND",
    "build_comfy_render_service",
    "mock_render_price",
    "render_client_id",
    "render_client_token",
    "render_id_for",
]

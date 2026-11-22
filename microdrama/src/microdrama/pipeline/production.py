"""The production composition (A6c; phase-A §9.2, §2.7; A0 §5.7).

``build_production_world`` (P3) and the provider qualification gate live here.
The production world composes the durable services the four roles (serve,
worker, scheduler, sender) share over the real database: no fake-provider
world, no test-handler injection, and no provider enabled without a current
qualification. What has no production form in this tree (V3 production
selectors, the C/D/F adapters) is simply absent and named absent — never faked.

The qualification gate composes with — never replaces — the existing gates:
A0's ``require_effect``/route/gateway gate and A6a's Settings validator keep
running first and stay untouched, and the qualification rows add the
operator-approved evidence layer on top (spec §9.2.4). Locks: none —
qualification reads are plain readonly queries and the composition checks run
before any transaction that takes LOCK-ORDER v1.3 ranks (factmap §6 A6c row).
"""

from __future__ import annotations

import hashlib
import json
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal, NoReturn

from microdrama.analytics import build_analytics_service
from microdrama.budget import BudgetService
from microdrama.config import Settings
from microdrama.contracts.enums import EffectKind, QueueName
from microdrama.contracts.infra import Clock, IdGenerator
from microdrama.core.auth import AuthService
from microdrama.core.clock import SystemClock, UuidIds
from microdrama.core.idempotency import IdempotencyService
from microdrama.core.jobs import JobService
from microdrama.core.v3_amendments import build_v3_amendment_service
from microdrama.core.v3_gates import build_v3_decision_service
from microdrama.core.v3_tracks import TrackService
from microdrama.llm.gateway_client import LlmGatewayClient
from microdrama.llm.reconciler import LlmReconciler
from microdrama.llm.step import GatewayUnhealthy, LlmRouteDisabled, require_llm_route
from microdrama.persistence import migrate
from microdrama.persistence.db import Database
from microdrama.persistence.object_store import FilesystemObjectStore
from microdrama.review import ReviewService, not_configured_release_conditions
from microdrama.workers import SharedRateLimiter
from microdrama.workers.janitor import build_janitor as build_workers_janitor
from microdrama.workers.pg_limiter import PostgresSharedRateLimiter

#: The two providers with production forms in this tree (A6c note §4). Every
#: other provider's production adapter is C/D/F's and is absent here.
PROVIDER_LLM_GATEWAY = "llm-gateway"
PROVIDER_TELEGRAM = "telegram"

QualificationStatus = Literal["current", "expired", "missing"]

ROLE_SERVE = "serve"
ROLE_WORKER = "worker"
ROLE_SCHEDULER = "scheduler"
ROLE_SENDER = "sender"

#: What has no production form in this tree (A6c note §3): the fake-backed
#: legacy LLM path (research/story/script-maker/intake), fixture-truth-backed
#: editing/QA, the references image/voice generation, rendering
#: (comfy/router/leases/gpu-janitor), the publishing adapters and community.
#: C/D/F ship their adapters; until then these are absent — never faked.
ABSENT_CAPABILITIES = frozenset(
    {
        "research",
        "story",
        "script_maker",
        "intake",
        "references_generation",
        "editing",
        "qa",
        "rendering",
        "gpu_janitor",
        "publishing_adapters",
        "community",
    }
)


def llm_gateway_enabled(settings: Settings) -> bool:
    """A0 §5.7 conditions 1–2 select the gateway into the composition (health
    is the worker role's startup check, checked through the same §5.7 gate)."""
    return settings.effect_allowed(EffectKind.PAID_REQUEST) and settings.llm_route == "subscription"


def telegram_enabled(settings: Settings) -> bool:
    """A6a §7: the live transport is selected by Settings, whose validator
    already refuses it unless the PUBLIC_ACTION effect is allowed."""
    return settings.notification_transport == "telegram"


@dataclass(frozen=True)
class EnabledProvider:
    """One provider the composition enables, with its configuration identity."""

    name: str
    configuration_hash: str


def _sha256_over(config: dict[str, Any]) -> str:
    return hashlib.sha256(
        json.dumps(config, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode(
            "utf-8"
        )
    ).hexdigest()


def llm_gateway_configuration_hash(settings: Settings) -> str:
    """Identity of the gateway configuration the evidence must cover: the route,
    the socket and the pinned policy identity (configuration values only — the
    gateway keeps no secret in Settings)."""
    return _sha256_over(
        {
            "llm_route": settings.llm_route,
            "llm_gateway_socket": settings.llm_gateway_socket,
            "llm_expected_policy_identity": settings.llm_expected_policy_identity,
        }
    )


def telegram_configuration_hash(settings: Settings) -> str:
    """Identity of the live-transport configuration: the transport and its two
    FILE credential paths (A6a §7's never-log discipline is unchanged — paths
    hash, never file contents)."""
    return _sha256_over(
        {
            "notification_transport": settings.notification_transport,
            "notification_token_path": str(settings.notification_token_path),
            "notification_chat_id_path": str(settings.notification_chat_id_path),
        }
    )


_CONFIGURATION_HASH = {
    PROVIDER_LLM_GATEWAY: llm_gateway_configuration_hash,
    PROVIDER_TELEGRAM: telegram_configuration_hash,
}


def configuration_hash(provider: str, settings: Settings) -> str:
    try:
        return _CONFIGURATION_HASH[provider](settings)
    except KeyError:
        raise ValueError(f"unknown provider: {provider!r}") from None


def enabled_providers(settings: Settings) -> tuple[EnabledProvider, ...]:
    """Every provider this composition enables (A6c note §4). Unlisted providers
    have no production form in this tree and are merely absent — the gate
    demands nothing for them."""
    enabled: list[EnabledProvider] = []
    if llm_gateway_enabled(settings):
        enabled.append(
            EnabledProvider(PROVIDER_LLM_GATEWAY, llm_gateway_configuration_hash(settings))
        )
    if telegram_enabled(settings):
        enabled.append(EnabledProvider(PROVIDER_TELEGRAM, telegram_configuration_hash(settings)))
    return tuple(enabled)


def _status_row(tx: Any, provider: str, config_hash: str) -> Any:
    return tx.fetchone(
        "SELECT qualified_at, expires_at FROM provider_qualifications "
        "WHERE provider = %s AND configuration_hash = %s "
        "ORDER BY qualified_at DESC, id DESC LIMIT 1",
        (provider, config_hash),
    )


def qualification_status_tx(
    tx: Any, provider: str, config_hash: str, *, now: Any
) -> QualificationStatus:
    """The identity's qualification on an open transaction: the greatest
    ``(qualified_at, id)`` row for ``(provider, configuration_hash)``
    (supersession by insertion — rows are never updated) must satisfy
    ``qualified_at <= now < expires_at``. An expired qualification is refused
    exactly like a missing one (A-T15). Lock-free plain read."""
    row = _status_row(tx, provider, config_hash)
    if row is None:
        return "missing"
    if row["qualified_at"] <= now < row["expires_at"]:
        return "current"
    return "expired"


def qualification_status(
    db: Database, provider: str, config_hash: str, *, now: Any
) -> QualificationStatus:
    """``qualification_status_tx`` on the database's own read transaction."""
    with db.transaction(readonly=True) as tx:
        return qualification_status_tx(tx, provider, config_hash, now=now)


def _named_pieces(providers: tuple[EnabledProvider, ...], status_of: Any) -> list[str]:
    pieces: list[str] = []
    for provider in providers:
        status = status_of(provider)
        if status != "current":
            pieces.append(f"provider {provider.name}: qualification {status}")
    return pieces


def qualification_missing(db: Database, settings: Settings, *, now: Any) -> list[str]:
    """Startup gate: every enabled provider without a current row yields its
    named piece (spec §9.2.3's list). Empty means the composition may start."""
    return _named_pieces(
        enabled_providers(settings),
        lambda p: qualification_status(db, p.name, p.configuration_hash, now=now),
    )


def qualification_dispatch_blockers(tx: Any, settings: Settings, *, now: Any) -> list[str]:
    """The dispatch seam (defense in depth): the same named-piece list, evaluated
    live on the dispatch transaction (the A3 D-7 ``dispatch_admission`` shape G
    §3.1 later generalises). Only expiry can drift after startup — identity is
    frozen per process because ``Settings`` is immutable."""
    return _named_pieces(
        enabled_providers(settings),
        lambda p: qualification_status_tx(tx, p.name, p.configuration_hash, now=now),
    )


class ProductionStartupRefused(Exception):
    """The composition refuses to build: an enabled provider lacks a current
    qualification row (spec §9.2.4). ``pieces`` carries the named list."""

    def __init__(self, pieces: list[str]) -> None:
        super().__init__("; ".join(pieces))
        self.pieces = pieces


def _handler_queues(handlers: dict[str, Any]) -> frozenset[QueueName]:
    """The queues a handler map actually covers, through the contracts' own
    job-type → queue specs. A deployment that claims a queue its map has no
    handler for fails those jobs NO_HANDLER — a permanent failure — instead of
    leaving them pending for the deployment that can run them (the composition's
    declared set is empty until C/D/F register theirs)."""
    from microdrama.contracts.jobs import JOB_SPECS_BY_TYPE

    return frozenset(
        JOB_SPECS_BY_TYPE[job_type].queue for job_type in handlers if job_type in JOB_SPECS_BY_TYPE
    )


def fail_closed(role: str, missing: list[str]) -> NoReturn:
    """Spec §9.2.3: a missing dependency means exit non-zero with the list —
    production never degrades to the offline composition."""
    print(
        f"production composition refuses to start ({role}): missing: " + "; ".join(missing),
        file=sys.stderr,
    )
    raise SystemExit(2)


def _migration_mismatches(db: Database) -> list[str]:
    """Every way the applied schema can differ from the running code's
    migrations: versions not applied yet, versions this code does not know (a
    newer schema), and applied bytes whose checksum no longer matches.
    ``migrate()`` itself raises on the last two — MICRODRAMA_SKIP_MIGRATE=1
    skips applying, never verification, so the roles never start against an
    incompatible schema."""
    from microdrama.persistence.migrate import discover

    expected = {m.version: m.checksum for m in discover()}
    with db.transaction(readonly=True) as tx:
        applied = {
            row["version"]: row["checksum"]
            for row in tx.fetchall("SELECT version, checksum FROM schema_migrations")
        }
    pieces: list[str] = []
    if missing := sorted(set(expected) - set(applied)):
        pieces.append(f"missing {', '.join(missing)}")
    if unknown := sorted(set(applied) - set(expected)):
        pieces.append(f"unknown to this code: {', '.join(unknown)}")
    if changed := sorted(v for v in set(expected) & set(applied) if expected[v] != applied[v]):
        pieces.append(f"changed checksums: {', '.join(changed)}")
    return pieces


def check_role_dependencies(db: Database, settings: Settings, *, role: str) -> list[str]:
    """The role-specific dependency matrix (spec §9.2.2; A6c note §2), evaluated
    on an open database. Returns the named missing pieces; empty means served."""
    pieces: list[str] = []
    try:
        with db.transaction(readonly=True) as tx:
            tx.fetchval("SELECT 1")
    except Exception as exc:  # noqa: BLE001 - named, never a traceback
        pieces.append(f"database unreachable: {exc}")
        return pieces
    mismatches = _migration_mismatches(db)
    if mismatches:
        pieces.append(f"migrations not at head ({'; '.join(mismatches)})")
    if role in (ROLE_SERVE, ROLE_WORKER):
        root = settings.object_store_root
        if root is None:
            pieces.append("object store root is not configured")
        elif not Path(root).is_dir():
            pieces.append(f"object store root {root} is not an existing directory")
    if role is ROLE_WORKER and llm_gateway_enabled(settings):
        if settings.llm_expected_policy_identity is None:
            # A0 §5.7's gate is gateway health WITH the expected policy identity:
            # the lenient None pin would pass any healthy-but-changed gateway
            # while the qualification hash sits still — the unpinned composition
            # is refused, not silently verified-less.
            pieces.append(
                "llm gateway: llm_expected_policy_identity is not configured "
                "(A0 §5.7 requires the expected policy identity)"
            )
        else:
            client = LlmGatewayClient(settings.llm_gateway_socket)
            try:
                require_llm_route(
                    settings,
                    client,
                    expected_policy_identity=settings.llm_expected_policy_identity,
                )
            except (GatewayUnhealthy, LlmRouteDisabled) as exc:
                pieces.append(f"llm gateway: {exc}")
    return pieces


def prepare_production_role(
    dsn: str, settings: Settings, *, role: str, skip_migrate: bool = False
) -> Database:
    """The production pre-flight every entry point shares: migrate (unless
    skipped), open the pool, run the role's dependency matrix — any failure
    fails closed with the named list (spec §9.2.3)."""
    try:
        if not skip_migrate:
            migrate(dsn)
        db = Database(dsn, min_size=1, max_size=8).open()
    except SystemExit:
        raise
    except Exception as exc:  # noqa: BLE001 - a named exit, never a traceback
        fail_closed(role, [f"database unreachable: {exc}"])
    missing = check_role_dependencies(db, settings, role=role)
    if missing:
        db.close()
        fail_closed(role, missing)
    return db


@dataclass
class ProductionWorld:
    """The durable services the four roles share over the real database (A6c
    note §3). Everything in ``ABSENT_CAPABILITIES`` has no attribute here by
    construction: absent, never faked."""

    settings: Settings
    db: Database
    store: FilesystemObjectStore | None
    clock: Clock
    ids: IdGenerator
    jobs: JobService
    idempotency: IdempotencyService
    budget: BudgetService
    auth: AuthService
    review: ReviewService | None
    v3_decision: Any
    v3_tracks: TrackService
    v3_amendments: Any
    analytics: Any
    workers_janitor: Any
    limiter: SharedRateLimiter
    llm_client: LlmGatewayClient
    llm_reconciler: LlmReconciler
    absent_capabilities: frozenset[str] = ABSENT_CAPABILITIES
    handlers: dict[str, Any] = field(default_factory=dict)

    @property
    def services(self):
        """The serve app's ``api.compose.Services``, wired from this world."""
        from microdrama.api.compose import Services

        return Services(
            settings=self.settings,
            db=self.db,
            clock=self.clock,
            ids=self.ids,
            auth=self.auth,
            jobs=self.jobs,
            idempotency=self.idempotency,
            budget=self.budget,
            store=self.store,
            review=self.review,
            intake=None,
            v3_decision=self.v3_decision,
            v3_tracks=self.v3_tracks,
            v3_amendments=self.v3_amendments,
        )

    def dispatch_admission(self, tx: Any, job: Any) -> list[str]:
        """The qualification dispatch seam (A3 D-7's shape): live-evaluated
        blockers name any enabled provider whose row is no longer current."""
        del job  # the gate is per-provider, not per-job (G §3.1 generalises)
        return qualification_dispatch_blockers(tx, self.settings, now=self.clock.now())

    def runtime(
        self,
        handlers: dict[str, Any] | None = None,
        *,
        name: str = "production-worker",
        queues: tuple[QueueName, ...] | None = None,
        incarnation: str | None = None,
        name_lock: object | None = None,
    ):
        """The production worker runtime: the composed reservation (A3 §5.1
        queue filtering), the durable limiter and the qualification dispatch
        gate. The handler map is the composition's declared set — empty in A6c
        (C/D/F register theirs later) — and the reserved queues are filtered to
        the queues that map covers: an empty map claims no queue, so existing
        jobs (including the scheduler's) stay pending instead of failing
        NO_HANDLER."""
        from microdrama.workers.runtime import QueueSlots, WorkerDeployment, WorkerRuntime

        from .deployments import lane_bindings

        effective_handlers = self.handlers if handlers is None else handlers
        covered = _handler_queues(effective_handlers)
        composed = (
            QueueSlots(QueueName.PRODUCTION, 1),
            QueueSlots(QueueName.PUBLICATION, 1),
            QueueSlots(QueueName.COMMUNITY, 2),
        )
        selected = composed if queues is None else tuple(s for s in composed if s.queue in queues)
        slots = tuple(s for s in selected if s.queue in covered)
        deployment = WorkerDeployment(
            name=name,
            slots=slots,
            handlers=effective_handlers,
            limiter=self.limiter,
            bindings=lane_bindings(self),
            dispatch_admission=self.dispatch_admission,
        )
        return WorkerRuntime(
            self.jobs, self.db, self.clock, deployment, incarnation=incarnation, name_lock=name_lock
        )


def build_production_world(
    settings: Settings,
    db: Database,
    *,
    clock: Clock | None = None,
    ids: IdGenerator | None = None,
    with_store: bool = True,
) -> ProductionWorld:
    """The production composition entry point (phase-A §2.7, A0 §5.7).

    No fake-provider world, no test-handler injection (there is no seam to
    refuse here — the factory parameter simply does not exist; the worker entry
    additionally refuses a set ``MICRODRAMA_TEST_WORKER_WORLD`` loudly), and no
    provider enabled without a current qualification: the gate runs at the end
    of the build and the world refuses to exist otherwise.

    ``with_store=False`` composes the scheduler's storeless world (spec §9.2.2:
    the object store is a serve/worker dependency, never the scheduler's) — no
    store, no review service.
    """
    clock = clock or SystemClock()
    ids = ids or UuidIds()
    store: FilesystemObjectStore | None = None
    if with_store:
        if settings.object_store_root is None:
            raise ValueError("the production composition needs an object store root")
        store = FilesystemObjectStore(settings.object_store_root)
    if settings.llm_route == "subscription" and not llm_gateway_enabled(settings):
        # A0 §5.7: the subscription route without the paid effect is a refused
        # configuration, not a silently-legacy one (mirrors build_pipeline_world)
        raise ValueError(
            "the subscription LLM route needs the paid effect authorised "
            "(PAID_REQUEST with the mode's switch) before it can be composed"
        )
    if llm_gateway_enabled(settings) and settings.llm_expected_policy_identity is None:
        # A0 §5.7's composition gate verifies the gateway's policy identity: an
        # enabled gateway without the pin never composes — the lenient None pass
        # would accept a healthy gateway whose policy changed while the
        # qualification hash (which covers the pin) sat still.
        raise ProductionStartupRefused(
            [
                "llm gateway: llm_expected_policy_identity is not configured "
                "(A0 §5.7 requires the expected policy identity)"
            ]
        )

    from .world import _DatabaseClock

    idempotency = IdempotencyService(db)
    budget = BudgetService(db, clock, ids, settings, idempotency=idempotency)
    jobs = JobService(db, clock, ids)
    auth = AuthService(db, _DatabaseClock(db), ids)
    review = None
    if store is not None:
        review = ReviewService(
            db,
            clock,
            ids,
            jobs=jobs,
            idempotency=idempotency,
            budget=budget,
            store=store,
            release_conditions_fn=not_configured_release_conditions,
            approval_hooks=(),
            identity_lock_hook=None,
        )
    llm_client = LlmGatewayClient(settings.llm_gateway_socket)
    llm_reconciler = LlmReconciler(jobs, db, llm_client, clock)
    tracks = TrackService(
        db, clock=clock, ids=ids, idempotency=idempotency, budget=budget, jobs=jobs
    )
    world = ProductionWorld(
        settings=settings,
        db=db,
        store=store,
        clock=clock,
        ids=ids,
        jobs=jobs,
        idempotency=idempotency,
        budget=budget,
        auth=auth,
        review=review,
        # A1 OQ-5: the normal composition registers ZERO V3 gate handlers —
        # every V3 gate answers NOT_AVAILABLE until its phase ships
        v3_decision=build_v3_decision_service(db, clock=clock, ids=ids, idempotency=idempotency),
        v3_tracks=tracks,
        # A4: the coordinator ships with zero dependency providers — plan and
        # confirm answer NOT_AVAILABLE until F's integration registers loaders
        v3_amendments=build_v3_amendment_service(
            db, clock=clock, ids=ids, idempotency=idempotency, tracks=tracks, jobs=jobs
        ),
        analytics=build_analytics_service(db, clock, ids),
        workers_janitor=build_workers_janitor(db, jobs, budget, clock, ids),
        limiter=PostgresSharedRateLimiter(db, clock),
        llm_client=llm_client,
        llm_reconciler=llm_reconciler,
    )
    pieces = qualification_missing(db, settings, now=clock.now())
    if pieces:
        raise ProductionStartupRefused(pieces)
    return world


#: The provider-bound catalog triggers the production scheduler does NOT fire
#: (absent until D ships their adapters; A6c note §3). The registry itself is
#: untouched — the selection is the composition's.
_PROVIDER_BOUND_TRIGGERS = frozenset({"w05-render-dispatch", "w05-render-poll", "w12-gpu-janitor"})


def production_triggers() -> frozenset[str]:
    """The durable trigger set: every catalog schedule id except the
    render/GPU-provider-bound ones."""
    from microdrama.scheduling.registry import default_catalog

    return frozenset(
        {s.schedule_id for s in default_catalog().schedules} - _PROVIDER_BOUND_TRIGGERS
    )


#: The retry cadence of a qualification refusal at send: the row can be
#: requalified at any moment, so the refused intent is deferred after a minute
#: — without consuming any of its delivery attempts (``consumes_attempt=False``).
QUALIFICATION_RETRY_AFTER_S = 60


class QualifiedTransport:
    """The sender's dispatch seam (A6c note §5.2): every send re-checks the
    enabled providers' qualification currency first; a non-current row refuses
    the attempt — recorded ``NOT_SENT`` (definitely nothing was sent) but
    consuming no attempt budget (``consumes_attempt=False``): the sender
    defers the intent instead of resolving it, so an expiry held for hours
    never dead-letters an unsent notification and it delivers once the row is
    current again. Never a raised exception: the sender classifies unknown
    exceptions AMBIGUOUS, and two ambiguous outcomes dead-letter an intent that
    was never sent. The same shape the worker's ``dispatch_admission`` gate
    gives jobs."""

    def __init__(self, db: Database, settings: Settings, inner: Any, *, now_fn: Any) -> None:
        self._db = db
        self._settings = settings
        self._inner = inner
        self._now_fn = now_fn

    def send(self, text: str, deep_link: str, *, possible_duplicate: bool = False):
        from microdrama.notifications.transport import SendOutcome

        pieces = qualification_missing(self._db, self._settings, now=self._now_fn())
        if pieces:
            return SendOutcome(
                kind="NOT_SENT",
                retry_after_seconds=QUALIFICATION_RETRY_AFTER_S,
                error_kind="QUALIFICATION_EXPIRED",
                error_detail="; ".join(pieces)[:200],
                consumes_attempt=False,
            )
        return self._inner.send(text, deep_link, possible_duplicate=possible_duplicate)


def production_sender_transport(db: Database, settings: Settings):
    """The sender's production arm (A6a's explicit A6c hook): the role checks
    (DB reachable, migrations at the head), the qualification gate for the live
    transport, then the transport Settings selects — the fake transport stays
    the default and needs no qualification. The telegram credential pre-check
    already ran in the entry point before any of this."""
    from microdrama.notifications.transport import build_transport

    try:
        with db.transaction(readonly=True) as tx:
            tx.fetchval("SELECT 1")
    except Exception as exc:  # noqa: BLE001 - a named exit, never a traceback
        fail_closed(ROLE_SENDER, [f"database unreachable: {exc}"])
    mismatches = _migration_mismatches(db)
    if mismatches:
        fail_closed(ROLE_SENDER, [f"migrations not at head ({'; '.join(mismatches)})"])
    pieces = qualification_missing(db, settings, now=SystemClock().now())
    if pieces:
        fail_closed(ROLE_SENDER, pieces)
    transport = build_transport(settings)
    if telegram_enabled(settings):
        transport = QualifiedTransport(db, settings, transport, now_fn=SystemClock().now)
    return transport


def production_components(world: ProductionWorld):
    """The serve app's components from the production world. Unlike staging
    (which wires neither), the production composition wires a queue probe over
    the durable jobs table and the scheduler-freshness probe (A6b §6's
    ``health(now, interval_s)`` on the Settings interval; spec §9.2.2 — serve
    readiness only, never the scheduler's own dependency)."""
    from microdrama.api.compose import build_components
    from microdrama.contracts.routes import ComponentState
    from microdrama.scheduling.metrics import health

    def queue_probe() -> ComponentState:
        with world.db.transaction(readonly=True) as tx:
            tx.fetchone("SELECT id FROM jobs LIMIT 1")
        return ComponentState.OK

    def scheduler_probe() -> ComponentState:
        with world.db.transaction(readonly=True) as tx:
            snapshot = health(
                tx,
                now=world.clock.now(),
                interval_s=world.settings.scheduler_health_interval_s,
            )
        return ComponentState.OK if snapshot["healthy"] else ComponentState.UNAVAILABLE

    return build_components(
        world.services, queue_probe=queue_probe, scheduler_probe=scheduler_probe
    )


__all__ = [
    "ABSENT_CAPABILITIES",
    "PROVIDER_LLM_GATEWAY",
    "PROVIDER_TELEGRAM",
    "EnabledProvider",
    "ProductionStartupRefused",
    "ProductionWorld",
    "QUALIFICATION_RETRY_AFTER_S",
    "QualificationStatus",
    "QualifiedTransport",
    "ROLE_SCHEDULER",
    "ROLE_SENDER",
    "ROLE_SERVE",
    "ROLE_WORKER",
    "build_production_world",
    "check_role_dependencies",
    "configuration_hash",
    "enabled_providers",
    "fail_closed",
    "llm_gateway_configuration_hash",
    "llm_gateway_enabled",
    "prepare_production_role",
    "production_components",
    "production_sender_transport",
    "production_triggers",
    "qualification_dispatch_blockers",
    "qualification_missing",
    "qualification_status",
    "qualification_status_tx",
    "telegram_configuration_hash",
    "telegram_enabled",
]

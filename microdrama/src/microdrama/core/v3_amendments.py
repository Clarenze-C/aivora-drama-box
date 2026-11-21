"""A4: approval supersession, the amendment coordinator and Confirm (spec §7.2–7.3).

Two authority readers first (§7.2), shared by every inventoried approval path:

- ``approval_is_effective(tx, approval_event_id)`` — False iff an
  ``approval_supersessions`` row exists for the id. A V1 approval has no V3 decision
  identity, so 0036's guard makes a supersession row for it impossible: the predicate
  is structurally True for every V1 approval and V1 behaviour is byte-for-byte
  unchanged (phase-A §1: enforcement, not convention).
- ``effective_approval(tx, gate, scope)`` — the scope's LATEST decision, returned iff
  it is an APPROVE that is still effective. A REJECT/REVISE answer, or a superseded
  APPROVE, is no current authority for that gate+scope (spec §7.2: "returns the latest
  non-superseded approval"; a later decision governs even without a supersession row).

Both are plain reads: callers that need serialisation hold the scope's track locks
already, and display-only reads take the mutation fence as their backstop.

The coordinator (§7.3) follows: the ``DependencyProvider`` registry (phase A wraps
``targeted_invalidation`` and ``invalidated_shot_ids``), the closure computation
(OQ-1: every episode track whose work an amendment invalidates is marked), the cost
estimate and ``impact_sha256``. Plan is a pure computation under FOR SHARE of the
scope rows; Confirm — the apply transaction — is §5 of the design note. Phase A's
production composition registers NO providers (the A1 zero-handler pattern): plan and
confirm answer NOT_AVAILABLE before any write until F's integration registers real
loaders through this seam.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol
from uuid import UUID

from microdrama.contracts.enums import GateType
from microdrama.contracts.errors import (
    GateNotReady,
    InvalidTransition,
    NotAvailable,
    NotFound,
    SchemaInvalid,
)
from microdrama.contracts.hashing import canonical_hash
from microdrama.contracts.principals import Principal
from microdrama.contracts.v3 import (
    AffectedScopeModel,
    AmendmentClosure,
    AmendmentCostEstimate,
    AmendmentImpact,
    AmendmentRoot,
    AmendmentTriggerKind,
    InvalidationUnitModel,
    V3AmendmentPlanRequest,
)
from microdrama.core.auth import require_human_owner
from microdrama.core.idempotency import IdempotencyService
from microdrama.core.workflow import require_workflow, season_workflow_version
from microdrama.persistence.db import Database, Tx

#: The V3 season gates whose currently-effective APPROVEs a marked season scope
#: supersedes (SEASON_CONCEPT is V1-only; EPISODE_FINAL belongs to episode scopes).
V3_SEASON_GATES: tuple[GateType, ...] = (
    GateType.STORY_LOCK,
    GateType.CAST_LOCK,
    GateType.TEASER_FINAL,
    GateType.LAUNCH,
)

#: Phase-A placeholder regeneration prices for the cost estimate (micro-USD per
#: invalidated unit). Documented constants — the composition may inject its own map;
#: F/G replace them with the Settings price table. Estimates only: nothing here
#: touches a budget row.
DEFAULT_UNIT_PRICE_MICRO_USD: dict[str, int] = {
    "references": 10_000,
    "shots": 25_000,
}

#: The exact impact-byte schema marker (A4 note §3.4).
_IMPACT_SCHEMA = "md-amendment-impact-v1"

#: §6.1's immutable-release line (published media is immutable, master §12.6.5):
#: a scope at or past these states is never amended, whatever the target.
_IMMUTABLE_FROM: dict[tuple[str, str], tuple[str, ...]] = {
    ("season", "release_state"): ("RELEASING", "COMPLETE"),
    ("episode", "release_state"): ("PUBLISHED_VERIFIED",),
}


def approval_is_effective(tx: Tx, approval_event_id: UUID) -> bool:
    """True iff no supersession row invalidates this approval event.

    One definition, consulted by every authority reader (A4 note §2.1): the readers
    call this predicate, so a superseded approval loses authority in the reader's own
    refusal path — never merely in what a UI shows.
    """
    return bool(
        tx.fetchval(
            "SELECT NOT EXISTS(SELECT 1 FROM approval_supersessions WHERE approval_event_id = %s)",
            (approval_event_id,),
        )
    )


def effective_approval(
    tx: Tx,
    *,
    gate: GateType,
    season_id: UUID,
    episode_id: UUID | None = None,
    extension_id: UUID | None = None,
) -> dict | None:
    """The latest non-superseded APPROVE for ``(gate, scope)``, or None.

    V3: the scope's latest ``DECIDED`` activation fact (ordered by the persisted
    monotonic ``gate_activation_events.seq`` — A1V2-1's rule; ``created_at`` inverts
    against earlier-started transactions and ties fall to random UUIDs). V1: the
    latest approval by ``(created_at, id)``, exactly the order V1 readers use today.
    A latest decision that is not an APPROVE, or an APPROVE a supersession row
    invalidates, answers None.
    """
    version = season_workflow_version(tx, season_id=season_id)
    if version is None:
        return None
    if version == "v3":
        row = tx.fetchone(
            "SELECT a.* FROM gate_activation_events e "
            "JOIN gate_activations g ON g.id = e.activation_id "
            "JOIN approval_events a ON a.id = e.approval_event_id "
            "WHERE g.gate_type = %s AND g.season_id = %s "
            "AND g.episode_id IS NOT DISTINCT FROM %s "
            "AND g.extension_id IS NOT DISTINCT FROM %s "
            "AND e.kind = 'DECIDED' "
            "ORDER BY e.seq DESC LIMIT 1",
            (gate.value, season_id, episode_id, extension_id),
        )
    else:
        entity_type = "episode" if gate is GateType.EPISODE_FINAL else "season"
        entity_id = episode_id if gate is GateType.EPISODE_FINAL else season_id
        row = tx.fetchone(
            "SELECT * FROM approval_events WHERE gate_type = %s AND entity_type = %s "
            "AND entity_id = %s AND activation_id IS NULL "
            "ORDER BY created_at DESC, id DESC LIMIT 1",
            (gate.value, entity_type, entity_id),
        )
    if row is None or row["action"] != "APPROVE":
        return None
    if not approval_is_effective(tx, row["id"]):
        return None
    return dict(row)


# --- the dependency-provider registry (spec §7.3; phase A wraps the two helpers) -------------------


@dataclass(frozen=True)
class InvalidationUnit:
    """One invalidated dependent with its scope attribution (OQ-1)."""

    provider: str
    unit_kind: str
    unit_id: str
    episode_id: UUID | None = None


class DependencyProvider(Protocol):
    """The registry seam: phase A wraps ``targeted_invalidation`` and
    ``invalidated_shot_ids``; later phases register their own loaders here."""

    kind: str

    def invalidations(
        self, tx: Tx, *, season_id: UUID, roots: list[AmendmentRoot]
    ) -> list[InvalidationUnit]: ...


class ReferencesDependencyProvider:
    """Wraps ``references.v2_planning.targeted_invalidation`` (unmodified).

    ``loader(tx, season_id)`` returns ``(dependency_graph, attribution)`` — the
    mapping of dependent id → its source ids, and each unit's episode attribution
    (None = season-level work). Phase A: test-composition seeded; C/F: real loaders.
    """

    kind = "references"

    def __init__(self, loader: Any) -> None:
        self._loader = loader

    def invalidations(
        self, tx: Tx, *, season_id: UUID, roots: list[AmendmentRoot]
    ) -> list[InvalidationUnit]:
        from microdrama.references.v2_planning import targeted_invalidation

        graph, attribution = self._loader(tx, season_id)
        changed = sorted({str(root.id) for root in roots})
        return [
            InvalidationUnit(
                provider=self.kind,
                unit_kind="reference",
                unit_id=unit_id,
                episode_id=attribution.get(unit_id),
            )
            for unit_id in targeted_invalidation(changed, graph)
        ]


class ShotsDependencyProvider:
    """Wraps ``story.directing.invalidated_shot_ids`` (unmodified).

    ``loader(tx, episode_id)`` returns ``(manifest, source_hashes_of)`` — the
    episode's directing manifest and the mapping of root id → changed source hash.
    Every invalidated shot is attributed to that episode (OQ-1's episode bump).
    """

    kind = "shots"

    def __init__(self, loader: Any) -> None:
        self._loader = loader

    def invalidations(
        self, tx: Tx, *, season_id: UUID, roots: list[AmendmentRoot]
    ) -> list[InvalidationUnit]:
        from microdrama.story.directing import invalidated_shot_ids

        episodes = tx.fetchall(
            "SELECT e.id FROM episodes e WHERE e.season_id = %s ORDER BY e.id",
            (season_id,),
        )
        units: list[InvalidationUnit] = []
        for row in episodes:
            manifest, source_hashes_of = self._loader(tx, row["id"])
            hashes = {
                source_hashes_of[str(root.id)] for root in roots if str(root.id) in source_hashes_of
            }
            if not hashes:
                continue
            units.extend(
                InvalidationUnit(
                    provider=self.kind,
                    unit_kind="shot",
                    unit_id=shot_id,
                    episode_id=row["id"],
                )
                for shot_id in invalidated_shot_ids(manifest, hashes)
            )
        return units


class DependencyProviderRegistry:
    """The ordered provider set; empty means the coordinator is unavailable (AR-6)."""

    def __init__(self, providers: list[DependencyProvider] | None = None) -> None:
        self._providers: list[DependencyProvider] = list(providers or [])

    def __bool__(self) -> bool:
        return bool(self._providers)

    def invalidations(
        self, tx: Tx, *, season_id: UUID, roots: list[AmendmentRoot]
    ) -> list[InvalidationUnit]:
        units: list[InvalidationUnit] = []
        for provider in self._providers:
            units.extend(provider.invalidations(tx, season_id=season_id, roots=roots))
        return units


# --- the closure computation (A4 note §3.2–§3.4) --------------------------------------------------


def _scope_track_row(
    tx: Tx, *, season_id: UUID, episode_id: UUID | None, extension_id: UUID | None, lock: str
) -> dict[str, Any]:
    """The scope's track row, in LOCK-ORDER shape: ``season_tracks`` (the ancestor)
    first, then the #2b/#3 scope row, ancestry-constrained (LO-C2). ``lock`` is
    ``UPDATE`` (Confirm's apply), ``SHARE`` or ``NONE`` (plan: a pure display read —
    a readonly transaction cannot take a lock, and correctness is anchored at
    Confirm's recompute under FOR UPDATE, never at plan time)."""
    suffix = {
        "UPDATE": "FOR UPDATE",
        "SHARE": "FOR SHARE",
        "NONE": "",
    }[lock]
    of = " OF se" if lock != "NONE" else ""
    of_et = " OF et" if lock != "NONE" else ""
    season = tx.fetchone(
        f"SELECT * FROM season_tracks WHERE season_id = %s {suffix}",  # noqa: S608
        (season_id,),
    )
    if season is None:
        raise GateNotReady("the season has no workflow track yet")
    if extension_id is not None:
        row = tx.fetchone(
            "SELECT se.* FROM season_extensions se "
            f"WHERE se.id = %s AND se.season_id = %s {suffix}{of}",  # noqa: S608
            (extension_id, season_id),
        )
        if row is None:
            raise NotFound(f"extension {extension_id} not found in this season")
    elif episode_id is not None:
        row = tx.fetchone(
            "SELECT et.* FROM episode_tracks et JOIN episodes e ON e.id = et.episode_id "
            f"WHERE et.episode_id = %s AND e.season_id = %s {suffix}{of_et}",  # noqa: S608
            (episode_id, season_id),
        )
        if row is None:
            raise GateNotReady("the episode has no workflow track in this season")
    else:
        row = season
    return dict(row)


def _effective_season_gate_approvals(
    tx: Tx, season_id: UUID, *, extension_id: UUID | None = None
) -> list[UUID]:
    """The currently-effective APPROVEs of the season's V3 gates (an
    extension-scoped query when the amendment's scope is an extension): the latest
    decision per (gate, scope) that is an APPROVE and not superseded."""
    approvals: list[UUID] = []
    for gate in V3_SEASON_GATES:
        row = effective_approval(tx, gate=gate, season_id=season_id, extension_id=extension_id)
        if row is not None:
            approvals.append(row["id"])
    return approvals


def _effective_episode_approval(tx: Tx, season_id: UUID, episode_id: UUID) -> UUID | None:
    row = effective_approval(
        tx, gate=GateType.EPISODE_FINAL, season_id=season_id, episode_id=episode_id
    )
    return None if row is None else row["id"]


def _cancel_closure_jobs(
    tx: Tx,
    jobs_service: Any,
    *,
    season_id: UUID,
    marks: list[dict[str, Any]],
    amendment_id: UUID,
    now: Any,
) -> list[UUID]:
    """§7.3 step 3's job fence, A3 §6.1's amendment-consumer shape: one
    closure-scoped selection, then ``cancel_in`` per job in GLOBAL id order —
    ``jobs`` is a key-ordered LOCK-ORDER rank, so per-scope sweeps could lock a
    higher id before a lower one (LO-1). The season mark fences the season's
    OWN level only (``episode_id IS NULL AND extension_id IS NULL``), never
    ``cancel_season``'s cascading whole-season sweep: episodes and extensions
    outside the confirmed closure keep their valid queued and running work.
    NEEDS_RECONCILIATION is never selected (§6.1)."""
    from microdrama.core.v3_tracks import CANCELLABLE_STATUSES

    season_marked = any(mark["kind"] == "season" for mark in marks)
    extension_ids = sorted(mark["id"] for mark in marks if mark["kind"] == "extension")
    episode_ids = sorted(mark["id"] for mark in marks if mark["kind"] == "episode")
    scopes: list[str] = []
    params: list[Any] = [season_id, list(CANCELLABLE_STATUSES)]
    if season_marked:
        scopes.append("(episode_id IS NULL AND extension_id IS NULL)")
    if extension_ids:
        scopes.append("extension_id = ANY(%s)")
        params.append(extension_ids)
    if episode_ids:
        scopes.append("episode_id = ANY(%s)")
        params.append(episode_ids)
    if not scopes:
        return []
    rows = tx.fetchall(
        "SELECT id FROM jobs WHERE track IS NOT NULL AND season_id = %s "
        f"AND status = ANY(%s) AND ({' OR '.join(scopes)}) ORDER BY id",  # noqa: S608
        tuple(params),
    )
    cancelled: list[UUID] = []
    for row in rows:
        jobs_service.cancel_in(tx, row["id"], reason=f"amendment {amendment_id}", now=now)
        cancelled.append(row["id"])
    return cancelled


def _rewind_edges_key(scope_kind: str, rewind_to: str) -> tuple[str, str] | None:
    """The §6.1 chain a rewind target belongs to for this scope kind (the target
    sets are disjoint, so the target + scope kind pick the chain unambiguously).
    C3/#466: an extension rewinds the season PLANNING chain only
    (``REWIND_EXTENSION_KEY`` — the apply-side primitive's own rule): the season
    release chain is not the extension's to rewind, and its targets would
    otherwise read the extension row's nonexistent ``release_state`` column."""
    from microdrama.core.v3_tracks import REWIND_EDGES, REWIND_EXTENSION_KEY

    if scope_kind == "extension":
        return (
            REWIND_EXTENSION_KEY
            if rewind_to in REWIND_EDGES[REWIND_EXTENSION_KEY].values()
            else None
        )
    family = "season" if scope_kind == "season" else "episode"
    for key, edges in REWIND_EDGES.items():
        if key[0] == family and rewind_to in edges.values():
            return key
    return None


def compute_impact(
    tx: Tx,
    *,
    season_id: UUID,
    episode_id: UUID | None,
    extension_id: UUID | None,
    trigger_kind: AmendmentTriggerKind,
    trigger_ref: str | None,
    changed_roots: list[AmendmentRoot],
    rewind_to: str | None,
    registry: DependencyProviderRegistry,
    unit_prices: dict[str, int] | None = None,
    lock: str = "SHARE",
) -> AmendmentImpact:
    """The closure, cost estimate and ``impact_sha256`` (A4 note §3.2–§3.4).

    Runs under the caller's scope locks (plan: FOR SHARE; Confirm: FOR UPDATE) —
    the provider reads are plain reads under those locks. ``rewind_to`` is
    validated as a legal §6.1 backward edge of the scope's CURRENT state (A3's
    §6.1 rules, mirrored here so a refusal happens before any hash is shown); the
    published-immutability line refuses the whole amendment, at plan AND apply.
    """
    scope_kind = (
        "extension"
        if extension_id is not None
        else "episode"
        if episode_id is not None
        else "season"
    )
    track = _scope_track_row(
        tx,
        season_id=season_id,
        episode_id=episode_id,
        extension_id=extension_id,
        lock=lock,
    )
    if track.get("cancelled_at") is not None:
        raise InvalidTransition(f"the {scope_kind} scope is cancelled")
    if rewind_to is not None:
        from microdrama.core.v3_tracks import REWIND_EDGES

        edges_key = _rewind_edges_key(scope_kind, rewind_to)
        if edges_key is None:
            raise NotAvailable(
                f"{rewind_to} is not a legal backward edge for this {scope_kind} scope"
            )
        edges = REWIND_EDGES[edges_key]
        # §6.1's immutable line: a release scope at or past the publish line is
        # never amended, whatever the target (A3's rewind rule, mirrored).
        if track.get(edges_key[1]) in _IMMUTABLE_FROM.get(edges_key, ()):
            raise NotAvailable(
                f"{scope_kind} release is {track.get(edges_key[1])}: published media is immutable"
            )
        if edges.get(track[edges_key[1]]) != rewind_to:
            raise InvalidTransition(
                f"the {scope_kind} scope is {track[edges_key[1]]}; {rewind_to} is not "
                "its backward edge"
            )

    # 1. units (the registry; plain reads under the locks)
    units = registry.invalidations(tx, season_id=season_id, roots=changed_roots)

    # 2. affected scopes — OQ-1: every episode whose work the closure invalidates
    episodes = {unit.episode_id for unit in units if unit.episode_id is not None}
    if episode_id is not None:
        episodes.add(episode_id)
    season_marked = scope_kind in ("season", "extension") or any(
        unit.episode_id is None for unit in units
    )
    episode_rows = (
        tx.fetchall(
            "SELECT et.* FROM episode_tracks et JOIN episodes e ON e.id = et.episode_id "
            "WHERE et.episode_id = ANY(%s) AND e.season_id = %s ORDER BY et.id",
            (sorted(episodes), season_id),
        )
        if episodes
        else []
    )
    for row in episode_rows:
        if row["release_state"] in _IMMUTABLE_FROM[("episode", "release_state")]:
            raise NotAvailable(
                f"episode {row['episode_id']} is PUBLISHED_VERIFIED: published media "
                "is immutable; amend without the roots that touch it"
            )
    affected: list[AffectedScopeModel] = []
    if season_marked:
        release = tx.fetchone(
            "SELECT release_state FROM season_tracks WHERE season_id = %s", (season_id,)
        )
        if (
            release is not None
            and release["release_state"] in _IMMUTABLE_FROM[("season", "release_state")]
        ):
            raise NotAvailable(
                f"season release is {release['release_state']}: published media is immutable"
            )
        affected.append(AffectedScopeModel(kind="season", id=season_id))
    if extension_id is not None:
        affected.append(AffectedScopeModel(kind="extension", id=extension_id))
    for row in episode_rows:
        affected.append(AffectedScopeModel(kind="episode", id=row["episode_id"]))

    # 3. superseded approvals: each marked scope's currently-effective APPROVEs.
    # An extension amendment marks BOTH the season and the extension (step 2's
    # affected scopes), so BOTH scopes' approvals are collected — the season's
    # own gates would otherwise stay effective under a bumped season scope.
    superseded: list[UUID] = []
    if season_marked:
        superseded.extend(_effective_season_gate_approvals(tx, season_id))
        if extension_id is not None:
            superseded.extend(
                _effective_season_gate_approvals(tx, season_id, extension_id=extension_id)
            )
    for row in episode_rows:
        approval_id = _effective_episode_approval(tx, season_id, row["episode_id"])
        if approval_id is not None:
            superseded.append(approval_id)
    superseded = sorted(set(str(a) for a in superseded))

    # 4. the deterministic cost estimate
    prices = dict(DEFAULT_UNIT_PRICE_MICRO_USD)
    if unit_prices:
        prices.update(unit_prices)
    unit_counts: dict[str, int] = {}
    for unit in units:
        unit_counts[unit.provider] = unit_counts.get(unit.provider, 0) + 1
    cost = AmendmentCostEstimate(
        units=dict(sorted(unit_counts.items())),
        affected_scopes=len(affected),
        superseded_approvals=len(superseded),
        unit_price_micro_usd=dict(sorted(prices.items())),
        estimated_micro_usd=sum(
            count * prices.get(provider, 0) for provider, count in unit_counts.items()
        ),
    )

    prior = int(
        tx.fetchval(
            "SELECT count(*) FROM amendments WHERE season_id = %s "
            "AND episode_id IS NOT DISTINCT FROM %s AND extension_id IS NOT DISTINCT FROM %s",
            (season_id, episode_id, extension_id),
        )
        or 0
    )
    closure = AmendmentClosure(
        invalidated=sorted(
            (
                InvalidationUnitModel(
                    provider=unit.provider,
                    unit_kind=unit.unit_kind,
                    unit_id=unit.unit_id,
                    episode_id=unit.episode_id,
                )
                for unit in units
            ),
            key=lambda u: (u.provider, u.unit_kind, u.unit_id, str(u.episode_id or "")),
        ),
        affected_scopes=affected,
        superseded_approvals=[UUID(a) for a in superseded],
    )
    impact = AmendmentImpact(
        season_id=season_id,
        episode_id=episode_id,
        extension_id=extension_id,
        scope_revision=int(track["revision"]),
        scope_content_revision=int(track["content_revision"]),
        trigger_kind=trigger_kind,
        trigger_ref=trigger_ref,
        rewind_to=rewind_to,
        changed_roots=sorted(changed_roots, key=lambda r: (r.kind.value, str(r.id))),
        prior_amendments=prior,
        closure=closure,
        cost_estimate=cost,
        impact_sha256="0" * 64,
    )
    return impact.model_copy(update={"impact_sha256": _impact_hash(impact)})


def _impact_hash(impact: AmendmentImpact) -> str:
    """sha256 over the exact canonical bytes (§3.4): every impact field except the
    hash itself, reason excluded (operator prose, not impact)."""
    body = impact.model_dump(mode="json", exclude={"impact_sha256"})
    body["schema"] = _IMPACT_SCHEMA
    return canonical_hash(body)


def impact_hash_of(impact: AmendmentImpact) -> str:
    """The public recompute helper (Confirm revalidates with it under FOR UPDATE)."""
    return _impact_hash(impact)


class V3AmendmentService:
    """Plan (pure) + Confirm (the apply, §5). Commands ride IdempotencyService with
    A1's preflight seam; the §5 lock order is the apply's."""

    def __init__(
        self,
        db: Database,
        *,
        clock: Any,
        ids: Any,
        idempotency: IdempotencyService,
        tracks: Any,
        jobs: Any,
        registry: DependencyProviderRegistry | None = None,
        unit_prices: dict[str, int] | None = None,
    ) -> None:
        self._db = db
        self._clock = clock
        self._ids = ids
        self._idempotency = idempotency
        self._tracks = tracks
        self._jobs = jobs
        self._registry = registry or DependencyProviderRegistry()
        self._unit_prices = unit_prices

    # --- plan: the impact the operator sees (no writes) -----------------------------------

    def plan(
        self, principal: Principal, season_id: UUID, request: V3AmendmentPlanRequest
    ) -> AmendmentImpact:
        from microdrama.review.scope import require_season_access

        require_human_owner(principal)
        if request.season_id != season_id:
            raise SchemaInvalid("the request must name the route's season")
        if not self._registry:
            raise NotAvailable(
                "the amendment coordinator has no dependency providers in this "
                "composition; phase F registers them"
            )
        with self._db.transaction(readonly=True) as tx:
            require_season_access(tx, principal, season_id)
            require_workflow(tx, season_id=season_id, expected="v3")
            return compute_impact(
                tx,
                season_id=season_id,
                episode_id=request.episode_id,
                extension_id=request.extension_id,
                trigger_kind=request.trigger_kind,
                trigger_ref=request.trigger_ref,
                changed_roots=request.changed_roots,
                rewind_to=request.rewind_to,
                registry=self._registry,
                unit_prices=self._unit_prices,
                lock="NONE",
            )

    # --- confirm: the apply transaction (spec §7.3; A4 note §5) ---------------------------

    def confirm(self, principal: Principal, season_id: UUID, command: Any) -> Any:
        """Apply one amendment: everything revalidated inside the single apply
        transaction (§4) — the human session (route + SQL guard), the shown
        ``impact_sha256`` (recomputed under FOR UPDATE; a stale impact is refused),
        and the scope's display revision. Any failure rolls back everything."""
        from microdrama.contracts.v3 import V3AmendmentConfirmCommand

        require_human_owner(principal)
        if not isinstance(command, V3AmendmentConfirmCommand):
            raise SchemaInvalid("a V3AmendmentConfirmCommand is required")
        if command.season_id != season_id:
            raise SchemaInvalid("the command must name the route's season")
        if not self._registry:
            raise NotAvailable(
                "the amendment coordinator has no dependency providers in this "
                "composition; phase F registers them"
            )
        result = self._idempotency.execute(
            scope="v3-amendment-confirm",
            key=command.idempotency_key,
            principal_id=principal.principal_id,
            request_hash=canonical_hash(command),
            action=lambda tx: self._apply(tx, principal=principal, command=command),
            preflight=lambda tx: require_workflow(tx, season_id=season_id, expected="v3"),
        )
        return result

    def _apply(self, tx: Tx, *, principal: Principal, command: Any) -> tuple[int, dict[str, Any]]:
        import uuid

        from microdrama.contracts.errors import StaleRevision
        from microdrama.contracts.v3 import (
            AmendmentAppliedPayload,
            V3AmendmentConfirmCommand,
        )
        from microdrama.core.events import append_event
        from microdrama.core.v3_tracks import AmendmentCoordinator
        from microdrama.persistence.db import insert_row
        from microdrama.persistence.db import jsonb as jsonb_col
        from microdrama.review.scope import require_season_access

        command: V3AmendmentConfirmCommand = command
        season_id = command.season_id
        # owner scope first (N1-6): a foreign scope answers like a missing one
        require_season_access(tx, principal, season_id)

        scope_kind = (
            "extension"
            if command.extension_id is not None
            else "episode"
            if command.episode_id is not None
            else "season"
        )
        # §5 step 3: #2a the season track FOR UPDATE (ancestor of every child scope)
        season = tx.fetchone(
            "SELECT * FROM season_tracks WHERE season_id = %s FOR UPDATE", (season_id,)
        )
        if season is None:
            raise GateNotReady("the season has no workflow track yet")
        if season["cancelled_at"] is not None:
            raise InvalidTransition("a cancelled season cannot be amended")
        if season["release_state"] in _IMMUTABLE_FROM[("season", "release_state")] and (
            scope_kind == "season"
        ):
            raise NotAvailable(
                f"season release is {season['release_state']}: published media is immutable"
            )
        # §5 step 4: the primary scope row FOR UPDATE (LO-C2-constrained)
        scope_row = _scope_track_row(
            tx,
            season_id=season_id,
            episode_id=command.episode_id,
            extension_id=command.extension_id,
            lock="UPDATE",
        )
        if scope_row.get("cancelled_at") is not None:
            raise InvalidTransition(f"the {scope_kind} scope is cancelled")

        # §5 step 5: the impact recomputed under the FOR UPDATE locks — the shown
        # hash and the scope's display revision must both match (§4)
        impact = compute_impact(
            tx,
            season_id=season_id,
            episode_id=command.episode_id,
            extension_id=command.extension_id,
            trigger_kind=command.trigger_kind,
            trigger_ref=command.trigger_ref,
            changed_roots=command.changed_roots,
            rewind_to=command.rewind_to,
            registry=self._registry,
            unit_prices=self._unit_prices,
            lock="UPDATE",
        )
        if int(impact.scope_revision) != int(command.expected_revision):
            raise StaleRevision(
                f"the {scope_kind} scope is at revision {impact.scope_revision}, the "
                f"confirmed impact was computed at {command.expected_revision}",
                current_revision=int(impact.scope_revision),
                expected_revision=int(command.expected_revision),
            )
        if impact.impact_sha256 != command.impact_sha256:
            raise StaleRevision(
                "the confirmed impact is stale: the scope changed after the impact "
                "was shown; plan again and confirm the fresh hash",
                impact_sha256=impact.impact_sha256,
                confirmed_sha256=command.impact_sha256,
            )

        marks = [{"kind": s.kind, "id": s.id} for s in impact.closure.affected_scopes]
        marked_episodes = sorted(
            s.id for s in impact.closure.affected_scopes if s.kind == "episode"
        )
        # §5 step 6: #3 the other marked episodes' tracks FOR UPDATE, id order
        # (the primary episode row is already held)
        others = [e for e in marked_episodes if e != command.episode_id]
        if others:
            tx.fetchall(
                "SELECT et.* FROM episode_tracks et JOIN episodes e ON e.id = et.episode_id "
                "WHERE et.episode_id = ANY(%s) AND e.season_id = %s ORDER BY et.id "
                "FOR UPDATE OF et",
                (others, season_id),
            )

        # §5 step 7: #4 in the rank's table order — seasons KEY SHARE → episodes KEY
        # SHARE → the superseded approvals KEY SHARE → the queued posts FOR UPDATE
        tx.fetchone("SELECT id FROM seasons WHERE id = %s FOR KEY SHARE", (season_id,))
        if marked_episodes:
            tx.fetchall(
                "SELECT id FROM episodes WHERE id = ANY(%s) ORDER BY id FOR KEY SHARE",
                (marked_episodes,),
            )
        superseded = [UUID(str(a)) for a in impact.closure.superseded_approvals]
        if superseded:
            tx.fetchall(
                "SELECT id FROM approval_events WHERE id = ANY(%s) ORDER BY id FOR KEY SHARE",
                (superseded,),
            )
        posts = (
            tx.fetchall(
                "SELECT p.id FROM platform_posts p JOIN episodes e ON e.id = p.episode_id "
                "WHERE e.season_id = %s AND p.state IN "
                "('RELEASE_APPROVED','SCHEDULED','RETRY_WAIT') "
                "AND p.submitted_at IS NULL AND p.external_id IS NULL "
                "AND p.approval_event_id = ANY(%s) ORDER BY p.id FOR UPDATE OF p",
                (season_id, superseded),
            )
            if superseded
            else []
        )

        amendment_id = uuid.uuid4()
        now = self._clock.now()
        correlation = self._ids.new_id()

        # §5 step 8 (§7.3 step 1): bump content_revision (and the display revision,
        # §6.1's "every changed scope advances exactly once") on every marked scope
        cancelled_jobs: list[UUID] = []
        if command.rewind_to is not None:
            # the A3 primitive performs the state edge, the closure's bumps and its
            # own #5 job sweeps (id order); its #2/#2b/#3 acquisitions are held
            # identities — same-identity re-entrancy, the apply's first #5
            rewind = self._tracks.rewind_for_amendment(
                tx,
                season_id=season_id,
                to=command.rewind_to,
                amendment_ref=str(amendment_id),
                coordinator=AmendmentCoordinator(impact_sha256=command.impact_sha256),
                episode_id=command.episode_id,
                extension_id=command.extension_id,
                expected_revision=int(command.expected_revision),
                content_bumps=marks,
                now=now,
                correlation_id=correlation,
            )
            cancelled_jobs = [UUID(j) for j in rewind["cancelled_jobs"]]
        else:
            for mark in sorted(
                marks,
                key=lambda m: (
                    0 if m["kind"] == "season" else 1 if m["kind"] == "extension" else 2,
                    str(m["id"]),
                ),
            ):
                if mark["kind"] == "season":
                    tx.execute(
                        "UPDATE season_tracks SET content_revision = content_revision + 1, "
                        "revision = revision + 1, updated_at = %s WHERE season_id = %s",
                        (now, season_id),
                    )
                elif mark["kind"] == "extension":
                    tx.execute(
                        "UPDATE season_extensions SET content_revision = content_revision + 1, "
                        "revision = revision + 1, updated_at = %s "
                        "WHERE id = %s AND season_id = %s",
                        (now, mark["id"], season_id),
                    )
                else:
                    tx.execute(
                        "UPDATE episode_tracks et SET content_revision = et.content_revision + 1, "
                        "revision = et.revision + 1, updated_at = %s FROM episodes e "
                        "WHERE e.id = et.episode_id AND et.episode_id = %s AND e.season_id = %s",
                        (now, mark["id"], season_id),
                    )

        # §5 step 9 (§7.3 step 2): the supersessions — the amendments row first
        # (its guards judge the session, the ownership and the v3 scope), then one
        # append-only supersession row per invalidated approval
        with_owner = tx.fetchone(
            "SELECT owner_id FROM human_sessions WHERE id = %s", (principal.session_id,)
        )
        insert_row(
            tx,
            "amendments",
            {
                "id": amendment_id,
                "season_id": season_id,
                "episode_id": command.episode_id,
                "extension_id": command.extension_id,
                "trigger_kind": command.trigger_kind.value,
                "trigger_ref": command.trigger_ref,
                "reason": command.reason,
                "changed_roots": jsonb_col(
                    [r.model_dump(mode="json") for r in command.changed_roots]
                ),
                "closure": jsonb_col(
                    {
                        "invalidated": [
                            u.model_dump(mode="json") for u in impact.closure.invalidated
                        ],
                        "affected_scopes": [
                            s.model_dump(mode="json") for s in impact.closure.affected_scopes
                        ],
                        "superseded_approvals": [str(a) for a in superseded],
                    }
                ),
                "cost_estimate": jsonb_col(impact.cost_estimate.model_dump(mode="json")),
                "impact_sha256": command.impact_sha256,
                "scope_revision": int(command.expected_revision),
                "scope_content_revision": int(impact.scope_content_revision),
                "rewind_to": command.rewind_to,
                "confirmed_by_owner_id": with_owner["owner_id"],
                "confirmed_session_id": principal.session_id,
            },
        )
        for approval_id in superseded:
            insert_row(
                tx,
                "approval_supersessions",
                {
                    "id": uuid.uuid4(),
                    "approval_event_id": approval_id,
                    "amendment_id": amendment_id,
                },
            )

        # §5 step 10 (§7.3 step 3): fence — the queued-submission invalidation (a
        # legal ReleaseState edge: RELEASE_APPROVED/SCHEDULED/RETRY_WAIT →
        # CANCELLED, the same edge cancel_slot takes; published and in-flight
        # posts are untouched) and, when the rewind did not already sweep, the
        # §6.1 cancellation sweep over exactly the closure (queued continuations
        # carry the work-scope columns). The posts write itself lives in
        # publishing (its owning module — the core boundary keeps every posts
        # ``state`` edge there); deferred import: publishing.metadata imports
        # this module.
        from microdrama.publishing.service import invalidate_amendment_submissions

        invalidated_posts: list[UUID] = invalidate_amendment_submissions(
            tx, [post["id"] for post in posts], amendment_id=amendment_id, now=now
        )
        if command.rewind_to is None:
            cancelled_jobs.extend(
                _cancel_closure_jobs(
                    tx,
                    self._jobs,
                    season_id=season_id,
                    marks=marks,
                    amendment_id=amendment_id,
                    now=now,
                )
            )

        # §5 step 11 (§7.3 step 4): the event — published media is never in it
        append_event(
            tx,
            aggregate_type="season",
            aggregate_id=season_id,
            event_type="amendment.applied",
            payload=AmendmentAppliedPayload(
                amendment_id=amendment_id,
                season_id=season_id,
                episode_id=command.episode_id,
                extension_id=command.extension_id,
                scope=scope_kind,
                rewind_to=command.rewind_to,
                impact_sha256=command.impact_sha256,
                affected_scopes=impact.closure.affected_scopes,
                superseded_approvals=superseded,
                cancelled_jobs=cancelled_jobs,
                invalidated_posts=invalidated_posts,
                confirmed_by_owner_id=with_owner["owner_id"],
            ).model_dump(mode="json"),
            correlation_id=correlation,
            occurred_at=now,
        )
        return (
            200,
            {
                "amendment_id": str(amendment_id),
                "scope": scope_kind,
                "rewind_to": command.rewind_to,
                "impact_sha256": command.impact_sha256,
                "affected_scopes": [
                    s.model_dump(mode="json") for s in impact.closure.affected_scopes
                ],
                "superseded_approvals": [str(a) for a in superseded],
                "cancelled_jobs": [str(j) for j in cancelled_jobs],
                "invalidated_posts": [str(p) for p in invalidated_posts],
            },
        )


def build_v3_amendment_service(
    db: Database,
    *,
    clock: Any,
    ids: Any,
    idempotency: IdempotencyService,
    tracks: Any,
    jobs: Any,
) -> V3AmendmentService:
    """A4's normal composition: ZERO dependency providers (the A1 zero-handler
    pattern). Plan/Confirm answer NOT_AVAILABLE until F's integration registers
    real loaders; test worlds inject providers explicitly."""
    return V3AmendmentService(
        db, clock=clock, ids=ids, idempotency=idempotency, tracks=tracks, jobs=jobs
    )

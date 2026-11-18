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

from uuid import UUID

from microdrama.contracts.enums import GateType
from microdrama.core.workflow import season_workflow_version
from microdrama.persistence.db import Tx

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


__all__ = ["approval_is_effective", "effective_approval"]

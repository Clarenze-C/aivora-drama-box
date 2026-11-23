"""The workflow discriminator and its guards (A1 §1/§7, migration 0028).

``seasons.workflow_version`` decides which workflow owns a season. Episodes and
jobs derive their version through the season FK — there is no second column.
Every legacy V1 entry point calls ``require_workflow`` before executing, so a V3
row reaching a legacy path is refused with ``WORKFLOW_MISMATCH`` and never
silently processed. Enumeration listings apply the candidate filter
(``workflow_version = 'v1'``) in their selection SQL instead; shared
owner-access helpers stay untouched (spec §1).
"""

from __future__ import annotations

from uuid import UUID

from microdrama.contracts.errors import MicrodramaError, NotFound
from microdrama.persistence.db import Database, Tx


class WorkflowMismatch(MicrodramaError):
    """A row of one workflow version reached a path of the other (HTTP 409)."""

    code = "WORKFLOW_MISMATCH"
    http_status = 409


def season_workflow_version(
    tx: Tx, *, season_id: UUID | None = None, episode_id: UUID | None = None
) -> str | None:
    """The season's workflow version, resolved through the episode FK when needed.

    A plain read with no lock. ``None`` means the season does not exist.
    """
    if season_id is not None:
        row = tx.fetchone("SELECT workflow_version FROM seasons WHERE id = %s", (season_id,))
    elif episode_id is not None:
        row = tx.fetchone(
            "SELECT s.workflow_version FROM episodes e JOIN seasons s ON s.id = e.season_id "
            "WHERE e.id = %s",
            (episode_id,),
        )
    else:
        raise NotFound("a season_id or episode_id is required to resolve the workflow version")
    return None if row is None else row["workflow_version"]


def require_workflow(
    tx: Tx,
    *,
    season_id: UUID | None = None,
    episode_id: UUID | None = None,
    expected: str = "v1",
) -> None:
    """Refuse unless the resolved season runs the expected workflow version.

    Called after owner access at every direct legacy read and decidability
    boundary, before projection or interpretation: a mismatching row raises
    ``WorkflowMismatch`` — never a filtered-away NotFound, which would hide the
    version conflict the spec names. A missing season/episode answers NotFound.
    """
    version = season_workflow_version(tx, season_id=season_id, episode_id=episode_id)
    if version is None:
        scope = f"season {season_id}" if season_id is not None else f"episode {episode_id}"
        raise NotFound(f"{scope} not found")
    if version != expected:
        raise WorkflowMismatch(
            f"this path serves {expected} seasons only; the season runs {version}",
            expected=expected,
            actual=version,
        )


def require_job_workflow(
    tx: Tx,
    *,
    season_id: UUID | None,
    episode_id: UUID | None,
    expected: str = "v1",
) -> None:
    """Guard for job-shaped scope: a job with neither season nor episode passes.

    A V3 job never runs a V1 handler and never resolves through a V1 reconciliation
    path (A1 §7); a legacy job with no scope at all has no workflow to check. An
    UNRESOLVABLE scope (a job naming an episode/season id with no row — V1 tests and
    fixtures carry those) also passes: the workflow check is a version check, never
    an existence check — V1 paths keep their exact behaviour.
    """
    if season_id is None and episode_id is None:
        return
    version = season_workflow_version(tx, season_id=season_id, episode_id=episode_id)
    if version is None:
        return
    if version != expected:
        raise WorkflowMismatch(
            f"this path serves {expected} seasons only; the season runs {version}",
            expected=expected,
            actual=version,
        )


def require_episode_workflow(db: Database, episode_id: UUID, *, expected: str = "v1") -> None:
    """B1 §4 (B1R2-1): a ``tx``-less entry point opens an explicit workflow-check
    transaction before any interpretation or effects — the guard runs inside
    that short transaction, a plain read with no locks (B1 §8's read row)."""
    with db.transaction(readonly=True) as tx:
        require_workflow(tx, episode_id=episode_id, expected=expected)


__all__ = [
    "WorkflowMismatch",
    "require_episode_workflow",
    "require_job_workflow",
    "require_workflow",
    "season_workflow_version",
]

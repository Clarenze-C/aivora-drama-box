"""The V3 story document store and the generation-round store (B1 §2.2/§2.4).

``StoryV3Store`` mirrors ``StoryV2Store``'s **record rules** but not its locking
(OB-2): no seed-0 advisory lock and no document-row ``FOR UPDATE`` — it runs only
on the caller's transaction, which already holds the scope's ``season_tracks``
row FOR UPDATE; the rows are guarded by that L27 row (LOCK-ORDER §3 (v1.4, B)).

The generation-round store is a counter, not a document: rows are created lazily
inside the transaction that first needs the identity, and the advance is a
single ``UPDATE ... +1 RETURNING`` under the same held scope lock (race-free).
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import TypeVar
from uuid import UUID

from microdrama.contracts.errors import Conflict
from microdrama.contracts.hashing import canonical_hash
from microdrama.contracts.v3_story import (
    STORY_V3_RECORD_MODELS,
    V3StoryRecord,
    story_v3_slug,
    verify_v3_record_hash,
)
from microdrama.persistence.db import Database, Tx, insert_row, jsonb

_R = TypeVar("_R", bound=V3StoryRecord)


class StoryV3Store:
    """Persist immutable V3 story revisions in ``v3_story_documents``."""

    def __init__(self, db: Database) -> None:
        self._db = db

    def save_bundle(self, tx: Tx, records: Sequence[V3StoryRecord]) -> None:
        """Append a group atomically on the **caller's** transaction.

        Refuses a duplicate ``(slug, record_id, version)`` (strictly — an
        identical replay is a Conflict too: idempotent replays return their
        stored command/job response before reaching the store), verifies each
        record's canonical hash before write, enforces consecutive versions
        under the caller's held scope-track lock, and flips the predecessor's
        ``current`` flag in the same transaction."""
        ordered = sorted(records, key=lambda record: (story_v3_slug(record), str(record.record_id)))
        if len({(story_v3_slug(r), r.record_id, r.version) for r in ordered}) != len(ordered):
            raise Conflict("V3 story bundle contains duplicate type/id/version")
        for record in ordered:
            verify_v3_record_hash(record)
            self._save_one(tx, record)

    def read(
        self,
        tx: Tx,
        record_type: type[_R],
        record_id: UUID,
        *,
        version: int | None = None,
    ) -> _R | None:
        """The current (or exact) revision, re-validated and hash-re-verified.

        ``None`` when no such row exists. A stored payload that fails its own
        model, or whose stored ``content_sha256`` does not match the recomputed
        canonical hash, is a ``Conflict`` — never silently absent content."""
        slug = _slug_for(record_type)
        if version is None:
            row = tx.fetchone(
                "SELECT payload, content_sha256 FROM v3_story_documents "
                "WHERE contract_type = %s AND record_id = %s AND current",
                (slug, record_id),
            )
        else:
            row = tx.fetchone(
                "SELECT payload, content_sha256 FROM v3_story_documents "
                "WHERE contract_type = %s AND record_id = %s AND version = %s",
                (slug, record_id, version),
            )
        if row is None:
            return None
        record = record_type.model_validate(row["payload"])
        verify_v3_record_hash(record)  # the model's own seal (the excluding hash)
        if canonical_hash(record) != row["content_sha256"]:
            # the column stores the whole-record canonical hash (the V2
            # payload_sha256 convention); the model's content_sha256 is the
            # excluding hash — both must agree with what was stored
            raise Conflict(
                "stored V3 story document hash is invalid",
                contract_type=slug,
                record_id=str(record_id),
            )
        return record

    def _save_one(self, tx: Tx, record: V3StoryRecord) -> None:
        slug = story_v3_slug(record)
        rows = tx.fetchall(
            "SELECT version, content_sha256 FROM v3_story_documents "
            "WHERE contract_type = %s AND record_id = %s ORDER BY version",
            (slug, record.record_id),
        )
        if any(row["version"] == record.version for row in rows):
            raise Conflict(
                "V3 story document version already exists",
                contract_type=slug,
                record_id=str(record.record_id),
                version=record.version,
            )
        latest_version = int(rows[-1]["version"]) if rows else 0
        if record.version != latest_version + 1:
            raise Conflict(
                "V3 story documents must be appended consecutively",
                contract_type=slug,
                record_id=str(record.record_id),
                latest_version=latest_version,
                requested_version=record.version,
            )
        tx.execute(
            "UPDATE v3_story_documents SET current = false "
            "WHERE contract_type = %s AND record_id = %s AND current",
            (slug, record.record_id),
        )
        insert_row(
            tx,
            "v3_story_documents",
            {
                "contract_type": slug,
                "record_id": record.record_id,
                "version": record.version,
                "payload": jsonb(record.model_dump(mode="json")),
                "content_sha256": canonical_hash(record),
                "planning_scope_id": record.planning_scope_id,
                "valid_from": record.valid_from,
                "valid_until": record.valid_until,
                "current": True,
                "created_at": record.created_at,
            },
        )


def _slug_for(record_type: type[V3StoryRecord]) -> str:
    for slug, model in STORY_V3_RECORD_MODELS.items():
        if record_type is model:
            return slug
    raise Conflict(f"{record_type.__name__} is not a registered V3 story record model")


class GenerationRoundStore:
    """The per-scope generation-round identity (PB-2): monotonic, never reset.

    Coordination state, not story content — the caller holds the scope's
    ``season_tracks`` row FOR UPDATE for every mutation here (B1 §8)."""

    def __init__(self, db: Database) -> None:
        self._db = db

    def ensure(self, tx: Tx, planning_scope_id: UUID) -> int:
        """Create the scope's row lazily (first value 1); return the round."""
        tx.execute(
            "INSERT INTO v3_generation_rounds (planning_scope_id, generation_round) "
            "VALUES (%s, 1) ON CONFLICT (planning_scope_id) DO NOTHING",
            (planning_scope_id,),
        )
        current = tx.fetchval(
            "SELECT generation_round FROM v3_generation_rounds WHERE planning_scope_id = %s",
            (planning_scope_id,),
        )
        assert current is not None  # the INSERT/ON CONFLICT just guaranteed it
        return int(current)

    def current(self, tx: Tx, planning_scope_id: UUID) -> int | None:
        row = tx.fetchval(
            "SELECT generation_round FROM v3_generation_rounds WHERE planning_scope_id = %s",
            (planning_scope_id,),
        )
        return None if row is None else int(row)

    def advance(self, tx: Tx, planning_scope_id: UUID) -> int:
        """``+1`` and return the new round — race-free under the held scope
        lock; refuses a scope with no row (``ensure`` first)."""
        advanced = tx.fetchval(
            "UPDATE v3_generation_rounds SET generation_round = generation_round + 1, "
            "updated_at = now() WHERE planning_scope_id = %s RETURNING generation_round",
            (planning_scope_id,),
        )
        if advanced is None:
            raise Conflict(
                "no generation-round row for the scope (ensure it first)",
                planning_scope_id=str(planning_scope_id),
            )
        return int(advanced)

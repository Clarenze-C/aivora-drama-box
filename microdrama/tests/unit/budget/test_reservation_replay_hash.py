"""A2R-3: a stepless (v1) reservation keeps its historical canonical hash.

A reservation created before the ``step_key`` field existed stores a request
hash computed over the pre-A2 payload. The same logical retry after A2 must
replay — the stepless request's canonical representation omits ``step_key``
when it is ``None`` — never ``IdempotencyConflict``.
"""

from __future__ import annotations

import uuid
from datetime import timedelta

import pytest

from microdrama.budget.service import BudgetService
from microdrama.config import Settings
from microdrama.contracts.examples import budget_reservation_request
from microdrama.contracts.hashing import canonical_hash
from microdrama.contracts.season import CostPolicy
from microdrama.persistence.db import Database, insert_row
from microdrama.testing.fakes import FakeClock, SequentialIds
from microdrama.testing.seed import seed_season

from tests.unit.budget import budget_support

pytestmark = pytest.mark.db


def test_pre_a2_reservation_replays_post_a2_without_conflict(db: Database) -> None:
    from microdrama.testing.seed import seed_episode

    from microdrama.testing.seed import seed_job

    with db.transaction() as tx:
        season = seed_season(tx)
        episode = seed_episode(tx, season)
        job_id = seed_job(tx, semantic_key="a2r3-replay")
        budget = BudgetService(
            db, FakeClock(budget_support.T0), SequentialIds(), Settings(), idempotency=None
        )
        account_id = budget.open_episode_account(
            tx, season_id=season, episode_id=episode, policy=CostPolicy()
        )
        # the committed base example, bound to this episode, and the hash a
        # PRE-A2 reservation row carries for it (the payload had no step_key)
        request = budget_reservation_request().model_copy(
            update={"episode_id": episode, "season_id": season, "job_id": job_id}
        )
        pre_a2_hash = canonical_hash(request.model_dump(mode="python", exclude={"step_key"}))
        assert request.step_key is None
        insert_row(
            tx,
            "reservations",
            {
                "id": uuid.uuid4(),
                "account_id": account_id,
                "request_id": request.request_id,
                "semantic_key": request.semantic_key,
                "request_hash": pre_a2_hash,
                "category": request.category.value,
                "queue": request.queue.value,
                "job_id": request.job_id,
                "provider": request.provider,
                "operation_kind": request.operation_kind,
                "price": request.price,
                "ceilings": request.ceilings,
                "is_shutdown_or_cleanup": request.is_shutdown_or_cleanup,
                "reserved_micro_usd": request.worst_case_micro_usd,
                "state": "ACTIVE",
                "expires_at": request.expires_at,
                "season_id": season,
                "episode_id": episode,
                "step_key": None,
            },
        )
    # the same logical retry after A2: a replay, never a conflict
    replayed = budget.reserve(request)
    assert replayed.replayed is True
    assert replayed.reserved_micro_usd == request.worst_case_micro_usd

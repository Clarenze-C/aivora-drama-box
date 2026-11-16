"""Unit tests for the LOCK-ORDER §7 tracer's parsing and rule engine (P0)."""

from __future__ import annotations

import pytest

import lock_tracer as lt


class _Store(lt.TracerStore):
    def __init__(self, mode: str = "record") -> None:
        super().__init__(mode)


class _StubTx:
    """Answers the tracer's plain-read ancestry probes."""

    def __init__(self, seasons: dict[str, str]) -> None:
        self._seasons = seasons

    def fetchone(self, sql: str, params):  # noqa: ANN001, ANN202
        key = str(params[0])
        if "episodes" in sql or "season_extensions" in sql:
            season = self._seasons.get(key)
            return None if season is None else {"season_id": season}
        raise AssertionError(f"unexpected probe: {sql}")


def _trace(mode: str = "record", stub: _StubTx | None = None) -> lt.TxTrace:
    trace = lt.TxTrace(_Store(mode), readonly=False)
    if stub is not None:
        trace.tx = stub  # type: ignore[assignment]
    return trace


def test_row_lock_table_resolution_plain_of_alias_and_skip_locked() -> None:
    trace = _trace()
    trace.observe("SELECT * FROM budget_accounts WHERE id = %s FOR UPDATE", ("a" * 8,))
    trace.observe(
        "SELECT r.* FROM pod_leases l JOIN reservations r ON r.id = l.reservation_id "
        "WHERE l.id = %s FOR UPDATE OF r",
        ("b",),
    )
    trace.observe("SELECT id FROM jobs WHERE id = %s FOR UPDATE SKIP LOCKED", ("c",))
    targets = [(e.target, e.mode, e.waiting) for e in trace.held]
    assert targets == [
        ("budget_accounts", "UPDATE", True),
        ("reservations", "UPDATE", True),
        ("jobs", "UPDATE", False),  # LO-4: non-waiting counts as held only
    ]


def test_advisory_classification_by_seed_and_prefix() -> None:
    trace = _trace()
    trace.observe("SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))", ("md-job:j1",))
    trace.observe("SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))", ("md-reservation:r1",))
    trace.observe("SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))", ("review-intake:X:1",))
    trace.observe("SELECT pg_advisory_xact_lock(hashtextextended(%s, 451046))", ("bucket-1",))
    trace.observe("SELECT pg_advisory_xact_lock(hashtextextended(%s, 451050))", ("acct:pod",))
    trace.observe(
        "SELECT pg_advisory_xact_lock(hashtextextended(%s, 451050))", ("keyframe-preflight:s1",)
    )
    trace.observe("SELECT pg_try_advisory_xact_lock(hashtextextended(%s, 451045))", ("q1",))
    ranks = [(e.target, e.rank, e.waiting) for e in trace.held]
    assert ranks == [
        ("advisory:md-job", lt.RANK_6A, True),
        ("advisory:md-reservation", lt.RANK_6A_RES, True),
        ("advisory:seed0:review-intake", lt.LEAF, True),
        ("seed:451046", (7, 1), True),
        ("seed:451050", (7, 5), True),
        ("advisory:keyframe-preflight", lt.LEAF, True),
        ("seed:451045", (7, 0), False),
    ]


def test_lo1_rank_inversion_detected_and_enforce_raises() -> None:
    trace = _trace(mode="enforce")
    trace.observe("SELECT * FROM reservations WHERE id = %s FOR UPDATE", ("r1",))  # rank (10,3)
    with pytest.raises(lt.LockOrderViolation, match="LO-1"):
        trace.observe("SELECT * FROM jobs WHERE id = %s FOR UPDATE", ("j1",))  # rank (5,0)


def test_lo1_inside_7b_sublevel_order() -> None:
    # C3's shape: a reservation locked before its account's categories, inside
    # one account's 7b chain.
    trace = _trace(mode="enforce")
    trace.observe("SELECT * FROM budget_accounts WHERE id = %s FOR UPDATE", ("a",))
    trace.observe("SELECT * FROM reservations WHERE id = %s FOR UPDATE", ("r1",))
    with pytest.raises(lt.LockOrderViolation, match="LO-1"):
        trace.observe(
            "SELECT * FROM budget_category_allocations WHERE account_id = %s FOR UPDATE", ("a",)
        )


def test_lo1_7b_new_account_opens_fresh_chain() -> None:
    # The expire/ingest shape: A → cats(A) → B → cats(B) — a new account key may
    # follow a prior account's deeper sublevels.
    trace = _trace(mode="enforce")
    trace.observe("SELECT * FROM budget_accounts WHERE id = %s FOR UPDATE", ("a1",))
    trace.observe(
        "SELECT * FROM budget_category_allocations WHERE account_id = %s FOR UPDATE", ("a1",)
    )
    trace.observe("SELECT * FROM reservations WHERE id = %s FOR UPDATE", ("r1",))
    trace.observe("SELECT * FROM budget_accounts WHERE id = %s FOR UPDATE", ("a2",))
    trace.observe(
        "SELECT * FROM budget_category_allocations WHERE account_id = %s FOR UPDATE", ("a2",)
    )
    assert len(trace.held) == 5


def test_lo1_within_family_key_order() -> None:
    trace = _trace(mode="enforce")
    trace.observe("SELECT * FROM season_budget_mutex WHERE season_id = %s FOR UPDATE", ("s2",))
    with pytest.raises(lt.LockOrderViolation, match="key order"):
        trace.observe("SELECT * FROM season_budget_mutex WHERE season_id = %s FOR UPDATE", ("s1",))


def test_lo2_billing_advisory_after_rank7() -> None:
    trace = _trace(mode="enforce")
    trace.observe("SELECT * FROM budget_accounts WHERE id = %s FOR UPDATE", ("a",))
    with pytest.raises(lt.LockOrderViolation, match="LO-2"):
        trace.observe("SELECT pg_advisory_xact_lock(hashtextextended(%s, 451046))", ("b",))


def test_lo2_reentrant_advisory_is_a_noop() -> None:
    trace = _trace()
    trace.observe("SELECT pg_advisory_xact_lock(hashtextextended(%s, 451046))", ("b",))
    trace.observe("SELECT * FROM budget_accounts WHERE id = %s FOR UPDATE", ("a",))
    trace.observe("SELECT pg_advisory_xact_lock(hashtextextended(%s, 451046))", ("b",))
    assert [v.rule for v in _store_violations(trace)] == []


def test_lo3_specific_guard_episode_requires_owning_season_track() -> None:
    stub = _StubTx({"ep-1": "season-9"})
    trace = _trace(mode="enforce", stub=stub)
    trace.observe("SELECT * FROM season_tracks WHERE season_id = %s FOR UPDATE", ("season-OTHER",))
    with pytest.raises(lt.LockOrderViolation, match="LO-3"):
        trace.observe("SELECT * FROM episode_tracks WHERE episode_id = %s FOR UPDATE", ("ep-1",))


def test_lo3_billing_row_requires_its_advisory_key() -> None:
    trace = _trace(mode="enforce")
    trace.observe("SELECT pg_advisory_xact_lock(hashtextextended(%s, 451046))", ("bucket-A",))
    with pytest.raises(lt.LockOrderViolation, match="LO-3"):
        trace.observe(
            "SELECT * FROM runpod_billing_buckets WHERE bucket_identity_sha256 = %s "
            "ORDER BY revision DESC LIMIT 1 FOR UPDATE",
            ("bucket-B",),
        )


def test_lo5_upgrade_refused() -> None:
    trace = _trace(mode="enforce")
    trace.observe("SELECT * FROM reservations WHERE id = %s FOR KEY SHARE", ("r1",))
    with pytest.raises(lt.LockOrderViolation, match="LO-5"):
        trace.observe("SELECT * FROM reservations WHERE id = %s FOR UPDATE", ("r1",))


def test_lo6_own_inserted_row_exempt() -> None:
    trace = _trace(mode="enforce")
    trace.observe(
        "INSERT INTO reservations (id) VALUES (%s) RETURNING *",
        ("r-new",),
        result_row={"id": "r-new"},
    )
    trace.observe("SELECT * FROM reservations WHERE id = %s FOR UPDATE", ("r-new",))
    assert trace.held == []  # both the insert capture and the exempted lock


def test_guarded_6c_row_exempt_from_lo1_both_directions() -> None:
    # LOCK-ORDER §3: a guarded row (L21/L22/L23) may be locked at any point once its
    # guard advisory is held — cycle-safety comes from the guard, not the rank order.
    trace = _trace(mode="enforce")
    trace.observe("SELECT pg_advisory_xact_lock(hashtextextended(%s, 451047))", ("alloc-1",))
    trace.observe("SELECT * FROM budget_accounts WHERE id = %s FOR UPDATE", ("a",))  # 7b
    trace.observe(  # the guarded posting row AFTER rank-7 work: allowed
        "SELECT * FROM runpod_billing_budget_postings WHERE allocation_id=%s FOR UPDATE",
        ("alloc-1",),
    )
    trace.observe(
        "SELECT * FROM budget_category_allocations WHERE account_id = %s FOR UPDATE", ("a",)
    )
    assert len(trace.held) == 4
    # ...but an unguarded 6c row (pod_leases) after rank-7 work is still LO-1:
    with pytest.raises(lt.LockOrderViolation, match="LO-1"):
        trace.observe("SELECT * FROM pod_leases WHERE id = %s FOR UPDATE", ("lease-1",))


def test_leaf_then_ranked_refused() -> None:
    trace = _trace(mode="enforce")
    trace.observe("SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))", ("story-v2:doc:1",))
    with pytest.raises(lt.LockOrderViolation, match="after leaf"):
        trace.observe("SELECT * FROM budget_accounts WHERE id = %s FOR UPDATE", ("a",))


def test_record_mode_never_raises_and_classifies_via_registry() -> None:
    lt.REGISTRY["W-test"] = ["test_record_mode_never_raises"]
    try:
        trace = _trace(mode="record")
        trace.observe("SELECT * FROM reservations WHERE id = %s FOR UPDATE", ("r1",))
        trace.observe("SELECT * FROM jobs WHERE id = %s FOR UPDATE", ("j1",))
        violations = _store_violations(trace)
        assert [v.rule for v in violations] == ["LO-1"]
        assert violations[0].classification == "W-test"
    finally:
        lt.REGISTRY.pop("W-test", None)


def test_sql_function_call_counts_as_declared_sequence() -> None:
    trace = _trace()
    trace.observe(
        "SELECT * FROM md_apply_cap_amendment(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)", (1,) * 11
    )
    assert [e.rank for e in trace.held] == [
        lt.RANK_7A,
        (10, 0),
        (10, 0),
        (10, 0),
        (10, 1),
        (10, 2),
    ]
    assert all(e.kind == "sqlfn" for e in trace.held)


def _store_violations(trace: lt.TxTrace) -> list[lt.Violation]:
    # TxTrace keeps violations only through the store in this build; recover them.
    return (
        trace.store.violations
        and [
            lt.Violation(
                item["rule"],
                item["caller"],
                item["statement"],
                item["detail"],
                item["held"],
                item["classification"],
            )
            for item in trace.store.violations
        ]
        or []
    )
